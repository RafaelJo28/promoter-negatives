"""Workers that reach the job queue over HTTP, through a coordinator that may crash and come back."""
import json
import threading
import time
import urllib.error
import urllib.request

import pytest

from distsys.jobqueue import FINISHED, JobQueue
from distsys.queueserver import RemoteJobQueue, make_server, open_queue
from distsys.worker import run_worker


def start_coordinator(db_path, port=0):
    server = make_server(db_path, "127.0.0.1", port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def stop(server):
    server.shutdown()
    server.server_close()


def slow_runner(calls, seconds=0.0, fail_first_time_for=None):
    def run(job, attempt_dir, checkpoint_path, on_epoch):
        calls.append((job["job_id"], job["attempts"]))
        if fail_first_time_for == job["job_id"] and job["attempts"] == 1:
            raise RuntimeError("disk full")
        time.sleep(seconds)
        attempt_dir.mkdir(parents=True, exist_ok=True)
        return {"val_auroc": 0.8, "test_auroc": 0.8}
    return run


def test_open_queue_picks_the_remote_queue_for_a_url_and_the_file_otherwise(tmp_path):
    assert isinstance(open_queue("http://127.0.0.1:1"), RemoteJobQueue)
    local = open_queue(tmp_path / "q.db")
    assert isinstance(local, JobQueue)
    local.close()


def test_a_worker_over_http_finishes_every_job_and_retries_a_failing_one(tmp_path):
    JobQueue(tmp_path / "q.db").enqueue([("C", 1, "train"), ("D", 2, "train"), ("C", 3, "train")])
    server, url = start_coordinator(tmp_path / "q.db")
    calls = []
    try:
        done = run_worker(url, tmp_path / "res", "w1", slow_runner(calls, fail_first_time_for="D_seed2_train"),
                          lease_seconds=30, poll_seconds=0.01)
    finally:
        stop(server)
    assert done == 3
    assert all(job["state"] == FINISHED for job in JobQueue(tmp_path / "q.db").all_jobs())
    assert ("D_seed2_train", 2) in calls


def test_workers_keep_going_when_the_coordinator_crashes_and_comes_back(tmp_path):
    queue = JobQueue(tmp_path / "q.db")
    queue.enqueue([("C", seed, "train") for seed in range(1, 7)])
    server, url = start_coordinator(tmp_path / "q.db")
    port = server.server_address[1]
    outcome = {}
    worker = threading.Thread(target=lambda: outcome.setdefault("done", run_worker(
        url, tmp_path / "res", "w1", slow_runner([], seconds=0.4), lease_seconds=30, poll_seconds=0.01)))
    worker.start()
    deadline = time.time() + 30
    while queue.counts()["finished"] < 2 and time.time() < deadline:
        time.sleep(0.05)
    stop(server)  # the coordinator is gone; the worker's calls fail and are retried
    time.sleep(2.0)
    restarted, _ = start_coordinator(tmp_path / "q.db", port)  # a new process would read the same file
    try:
        worker.join(timeout=60)
    finally:
        stop(restarted)
    assert outcome.get("done") == 6
    assert all(job["state"] == FINISHED and job["attempts"] == 1 for job in queue.all_jobs())


def test_only_worker_methods_can_be_called_over_the_network(tmp_path):
    server, url = start_coordinator(tmp_path / "q.db")
    try:
        request = urllib.request.Request(url + "/call/enqueue", data=json.dumps({"jobs": [["C", 1, "train"]]}).encode(), method="POST")
        with pytest.raises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(request, timeout=5)
        assert error.value.code == 404
    finally:
        stop(server)
    assert JobQueue(tmp_path / "q.db").all_jobs() == []


def test_a_file_path_outside_the_results_folder_is_refused(tmp_path):
    server = make_server(tmp_path / "q.db", "127.0.0.1", 0, results_root=tmp_path / "results")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    remote = RemoteJobQueue(f"http://127.0.0.1:{server.server_address[1]}", retry_seconds=2)
    try:
        remote.upload_file("C/1/train/attempt_1/result.json", b"{}")
        assert remote.download_file("C/1/train/attempt_1/result.json") == b"{}"
        with pytest.raises(urllib.error.HTTPError):
            remote.upload_file("../escaped.txt", b"x")
        assert not (tmp_path / "escaped.txt").exists()
        assert remote.download_file("C/1/train/missing.json") is None
    finally:
        stop(server)


def wait_for(condition, timeout, what):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if condition():
            return
        time.sleep(0.1)
    raise AssertionError(f"timed out waiting for {what}")


def test_workers_without_a_shared_folder_resume_a_killed_job_from_the_coordinators_checkpoint(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    import numpy as np
    import torch
    from distsys_helpers import make_synthetic_arrays

    from analysis_position_cnn import load_split
    from distsys.train_job import state_hash, train_checkpointed
    from distsys.worker import committed_result

    arrays_dir = tmp_path / "arrays"
    arrays_dir.mkdir()
    make_synthetic_arrays(arrays_dir / "train_arrays_C.npz", pairs_per_split=(160, 60, 60))
    archive = np.load(arrays_dir / "train_arrays_C.npz", allow_pickle=True)
    splits = {split: load_split({key: archive[key] for key in archive.files}, split) for split in ("train", "val", "test")}
    torch.set_num_threads(1)
    reference, *_ = train_checkpointed(21, splits["train"], splits["val"])

    queue = JobQueue(tmp_path / "q.db")
    queue.enqueue([("C", 21, "train")])
    server = make_server(tmp_path / "q.db", "127.0.0.1", 0, results_root=tmp_path / "coordinator_results")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}"
    root = Path(__file__).resolve().parents[1]

    def worker_command(name):
        return [sys.executable, "-m", "distsys.cli", "worker", "--db", url, "--results", str(tmp_path / f"disk_of_{name}"),
                "--arrays", str(arrays_dir), "--lease", "3", "--threads", "1", "--send-results", "--name", name]
    try:
        first = subprocess.Popen(worker_command("victim"), cwd=root)
        wait_for(lambda: (queue.all_jobs()[0]["last_epoch"] or 0) >= 2, 300, "the first worker to finish two epochs")
        first.kill()
        first.wait()
        second = subprocess.Popen(worker_command("rescuer"), cwd=root)
        assert second.wait(timeout=600) == 0
    finally:
        stop(server)

    job = queue.all_jobs()[0]
    result = committed_result(queue, tmp_path / "coordinator_results", job)
    assert job["state"] == FINISHED and job["winning_attempt"] == 2
    assert result is not None and result["resumed_from_epoch"] >= 2  # resumed from the checkpoint the coordinator held
    assert result["weights_sha256"] == state_hash(reference.state_dict())
    assert not (tmp_path / "disk_of_rescuer" / "C" / "21" / "train" / "attempt_1").exists()  # nothing shared between the two
