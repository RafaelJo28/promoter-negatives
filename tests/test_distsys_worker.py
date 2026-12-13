"""Worker behaviour with a fake job, and a real kill: a worker process is killed with SIGKILL in the middle of a training job."""
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest
import torch
from distsys_helpers import make_synthetic_arrays

from analysis_position_cnn import load_split
from distsys.jobqueue import BELOW_GATE, FINISHED, JobQueue
from distsys.store import attempt_folder, read_result
from distsys.train_job import state_hash, train_checkpointed
from distsys.worker import committed_result, run_worker

ROOT = Path(__file__).resolve().parents[1]


def fake_runner(calls, fail_first_time_for=None):
    def run(job, attempt_dir, checkpoint_path, on_epoch):
        calls.append((job["job_id"], job["attempts"]))
        if fail_first_time_for == job["job_id"] and job["attempts"] == 1:
            raise RuntimeError("disk full")
        attempt_dir.mkdir(parents=True, exist_ok=True)
        (attempt_dir / "result.json").write_text("{}")
        return {"val_auroc": 0.8, "test_auroc": 0.8}  # above the 0.75 gate: these tests are about retries, not the gate
    return run


def test_worker_finishes_every_job_and_survives_a_failing_one(tmp_path):
    queue = JobQueue(tmp_path / "q.db")
    queue.enqueue([("C", 1, "train"), ("D", 2, "train"), ("C", 3, "train")])
    calls = []
    done = run_worker(tmp_path / "q.db", tmp_path / "res", "w1", fake_runner(calls, "D_seed2_train"), lease_seconds=30, poll_seconds=0.01)
    assert done == 3
    assert all(job["state"] == FINISHED for job in queue.all_jobs())
    assert ("D_seed2_train", 1) in calls and ("D_seed2_train", 2) in calls  # failed once, retried with attempt 2


def test_worker_picks_up_a_job_whose_worker_died(tmp_path):
    queue = JobQueue(tmp_path / "q.db")
    queue.enqueue([("C", 1, "train")])
    queue.claim_next("dead-worker", now=time.time() - 1000)  # claimed long ago, never heard of again
    calls = []
    assert run_worker(tmp_path / "q.db", tmp_path / "res", "w2", fake_runner(calls), lease_seconds=5, poll_seconds=0.01) == 1
    assert calls == [("C_seed1_train", 2)]


def wait_for(condition, timeout, what):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if condition():
            return
        time.sleep(0.1)
    raise AssertionError(f"timed out waiting for {what}")


def test_a_worker_killed_midway_is_replaced_and_the_result_equals_an_unfailed_run(tmp_path):
    arrays_dir = tmp_path / "arrays"
    arrays_dir.mkdir()
    make_synthetic_arrays(arrays_dir / "train_arrays_C.npz", pairs_per_split=(160, 60, 60))
    archive = np.load(arrays_dir / "train_arrays_C.npz", allow_pickle=True)
    arrays = {key: archive[key] for key in archive.files}
    splits = {split: load_split(arrays, split) for split in ("train", "val", "test")}
    torch.set_num_threads(1)
    reference, *_ = train_checkpointed(21, splits["train"], splits["val"])

    db, results = tmp_path / "q.db", tmp_path / "res"
    queue = JobQueue(db)
    queue.enqueue([("C", 21, "train")])
    command = [sys.executable, "-m", "distsys.cli", "worker", "--db", str(db), "--results", str(results), "--arrays", str(arrays_dir),
               "--lease", "3", "--threads", "1"]
    first = subprocess.Popen(command + ["--name", "victim"], cwd=ROOT)
    wait_for(lambda: (queue.all_jobs()[0]["last_epoch"] or 0) >= 2, 300, "the first worker to finish two epochs")
    first.kill()  # SIGKILL: no cleanup, no chance to tell the queue anything
    first.wait()
    assert queue.all_jobs()[0]["state"] == "running"  # the queue does not know yet

    second = subprocess.Popen(command + ["--name", "rescuer"], cwd=ROOT)
    assert second.wait(timeout=600) == 0

    job = queue.all_jobs()[0]
    assert job["state"] == FINISHED and job["winning_attempt"] == 2
    result = committed_result(queue, results, job)
    assert result is not None and result["resumed_from_epoch"] >= 2
    assert result["weights_sha256"] == state_hash(reference.state_dict())  # same weights as a run that never failed
    events = [event["event"] for event in queue.all_events()]
    assert "attempt_failed" in events and events.count("claimed") == 2


def fixed_auroc_runner(test_auroc):
    def run(job, attempt_dir, checkpoint_path, on_epoch):
        attempt_dir.mkdir(parents=True, exist_ok=True)
        return {"val_auroc": test_auroc, "test_auroc": test_auroc}
    return run


def test_a_real_network_under_the_gate_is_kept_as_below_gate_and_never_rerun(tmp_path):
    queue = JobQueue(tmp_path / "q.db")
    queue.enqueue([("C", 1, "train"), ("C", 1, "null")])
    done = run_worker(tmp_path / "q.db", tmp_path / "res", "w1", fixed_auroc_runner(0.74), lease_seconds=30, poll_seconds=0.01)
    states = {job["stage"]: job for job in queue.all_jobs()}
    assert done == 2
    assert states["train"]["state"] == BELOW_GATE and states["train"]["attempts"] == 1
    assert states["null"]["state"] == FINISHED  # label-shuffled controls are not gated
    assert queue.counts()[BELOW_GATE] == 1


def test_a_real_network_exactly_at_the_gate_passes(tmp_path):
    queue = JobQueue(tmp_path / "q.db")
    queue.enqueue([("D", 2, "train")])
    run_worker(tmp_path / "q.db", tmp_path / "res", "w1", fixed_auroc_runner(0.75), lease_seconds=30, poll_seconds=0.01)
    assert queue.all_jobs()[0]["state"] == FINISHED
