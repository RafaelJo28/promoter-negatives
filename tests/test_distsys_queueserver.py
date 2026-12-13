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
