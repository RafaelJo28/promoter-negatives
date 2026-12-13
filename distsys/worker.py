"""Worker: claim a job, keep the lease alive from a background thread, run the job, commit the result.

One worker is one process with one torch thread by default (so that N workers use N cores and the scaling numbers are fair).
A worker that dies leaves its checkpoint behind, its lease runs out, and another worker resumes the job with the same seed.
"""
import threading
import time
import traceback
from pathlib import Path

import torch

from distsys.jobqueue import BELOW_GATE, FINISHED
from distsys.queueserver import open_queue
from distsys.store import MARKER_NAME, attempt_folder, job_folder, read_result
from distsys.train_job import LeaseLost, run_training_job

CHECKPOINT_NAME = "checkpoint.pt"
AUROC_GATE = 0.75  # the study's learning gate: configs/config.yaml auroc_gate, decision 12 in docs/decisions.md


class Heartbeat(threading.Thread):
    """Renews the lease every lease_seconds / 3, on its own database connection. `lost` is set if the queue refuses a renewal."""

    def __init__(self, db_path, job_id, attempt, lease_seconds):
        super().__init__(daemon=True)
        self.db_path, self.job_id, self.attempt = db_path, job_id, attempt
        self.interval = max(0.2, lease_seconds / 3)
        self.stop_event = threading.Event()
        self.lost = threading.Event()

    def run(self):
        queue = open_queue(self.db_path)
        try:
            while not self.stop_event.wait(self.interval):
                if not queue.heartbeat(self.job_id, self.attempt):
                    self.lost.set()
                    return
        finally:
            queue.close()

    def stop(self):
        self.stop_event.set()
        self.join(timeout=5)


def default_runner(arrays_dir, checkpoint_every=1):
    def run(job, attempt_dir, checkpoint_path, on_epoch):
        return run_training_job(job, attempt_dir, checkpoint_path, arrays_dir, checkpoint_every, on_epoch)
    return run


def ism_runner():
    """Runner for ISM chunk jobs (recipe == 'ism')."""
    from distsys.ism import run_ism_job

    def run(job, attempt_dir, checkpoint_path, on_epoch):
        return run_ism_job(job, attempt_dir)
    return run


def choose_runner(job, arrays_dir, checkpoint_every):
    if job["recipe"] == "ism":
        return ism_runner()
    return default_runner(arrays_dir, checkpoint_every)


class ResultsSender:
    """For a worker with no shared results folder: keeps results in its own folder and copies them to the coordinator.

    Paths on the coordinator are the same as under the worker's results_root (recipe/seed/stage/...).
    """

    def __init__(self, queue, results_root):
        self.queue, self.results_root = queue, Path(results_root)
        self.sent_checkpoint_mtime = None

    def relative(self, path):
        return Path(path).relative_to(self.results_root).as_posix()

    def fetch_checkpoint(self, checkpoint_path):
        """Puts the coordinator's copy of this job's checkpoint (if any) at checkpoint_path, so the job resumes from it."""
        self.sent_checkpoint_mtime = None
        data = self.queue.download_file(self.relative(checkpoint_path))
        if data is None:
            return
        checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        checkpoint_path.write_bytes(data)
        self.sent_checkpoint_mtime = checkpoint_path.stat().st_mtime

    def send_checkpoint_if_new(self, checkpoint_path):
        if not checkpoint_path.exists() or checkpoint_path.stat().st_mtime == self.sent_checkpoint_mtime:
            return
        self.sent_checkpoint_mtime = checkpoint_path.stat().st_mtime
        self.queue.upload_file(self.relative(checkpoint_path), checkpoint_path.read_bytes())

    def send_attempt(self, attempt_dir):
        """Every file of a finished attempt, the marker last, so the coordinator never holds a marker without its files."""
        files = sorted(path for path in Path(attempt_dir).iterdir() if path.is_file())
        for path in sorted(files, key=lambda path: path.name == MARKER_NAME):
            self.queue.upload_file(self.relative(path), path.read_bytes())


def passes_learning_gate(job, result):
    """Only real networks (stage 'train') are gated; label-shuffled controls and ISM chunks always pass."""
    if job["stage"] != "train" or result.get("test_auroc") is None:
        return True
    return result["test_auroc"] >= AUROC_GATE


def run_worker(db_path, results_root, worker_id, runner, arrays_dir=None, checkpoint_every=1,
               lease_seconds=60.0, stop_when_idle=True, poll_seconds=2.0, threads=1,
               max_jobs=None, sleep=time.sleep, max_attempts=3, send_results=False):
    """Returns the number of jobs this worker committed. runner(job, attempt_dir, checkpoint_path, on_epoch) -> result dict.

    send_results=True (only with a coordinator address as db_path): results_root is this worker's own folder, and
    checkpoints and finished attempts are copied to the coordinator (see ResultsSender).
    """
    torch.set_num_threads(threads)
    queue = open_queue(db_path, max_attempts)
    sender = ResultsSender(queue, results_root) if send_results else None
    committed = 0
    try:
        while max_jobs is None or committed < max_jobs:
            queue.requeue_expired(lease_seconds)
            job = queue.claim_next(worker_id)
            if job is None:
                counts = queue.counts()
                if stop_when_idle and counts["queued"] == 0 and counts["running"] == 0:
                    return committed
                sleep(poll_seconds)
                continue
            job_id, attempt = job["job_id"], job["attempts"]
            attempt_dir = attempt_folder(results_root, job["recipe"], job["seed"], job["stage"], attempt)
            checkpoint_path = job_folder(results_root, job["recipe"], job["seed"], job["stage"]) / CHECKPOINT_NAME
            heartbeat = Heartbeat(db_path, job_id, attempt, lease_seconds)
            heartbeat.start()

            def on_epoch(epoch, validation_auroc, job_id=job_id, attempt=attempt, heartbeat=heartbeat, checkpoint_path=checkpoint_path):
                if heartbeat.lost.is_set():
                    raise LeaseLost(f"{job_id}: attempt {attempt} lost its lease")
                if sender is not None:
                    sender.send_checkpoint_if_new(checkpoint_path)
                queue.heartbeat(job_id, attempt, last_epoch=epoch, val_auroc=validation_auroc)

            try:
                if sender is not None:
                    sender.fetch_checkpoint(checkpoint_path)
                job_runner = runner or choose_runner(job, arrays_dir or "", checkpoint_every)
                result = job_runner(job, attempt_dir, checkpoint_path, on_epoch)
                if sender is not None:
                    sender.send_attempt(attempt_dir)
            except LeaseLost as error:
                queue.log_event(job_id, attempt, worker_id, "lease_lost", str(error))
                continue
            except Exception as error:  # a failing job must not stop the worker
                queue.fail_attempt(job_id, attempt, f"{type(error).__name__}: {error}")
                traceback.print_exc()
                continue
            finally:
                heartbeat.stop()
            if queue.finish(job_id, attempt, result.get("val_auroc"), result.get("test_auroc"),
                            passed_gate=passes_learning_gate(job, result)):
                committed += 1
    finally:
        queue.close()
    return committed


def committed_result(queue, results_root, job):
    """The result.json of the attempt that won, or None (not finished, or its marker does not verify)."""
    if job["state"] not in (FINISHED, BELOW_GATE) or job["winning_attempt"] is None:
        return None
    return read_result(attempt_folder(results_root, job["recipe"], job["seed"], job["stage"], job["winning_attempt"]))
