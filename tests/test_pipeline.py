import json

import pytest

from pipeline.jobqueue import FAILED, FINISHED, MAX_ATTEMPTS, QUEUED, RUNNING, JobQueue, interleave_recipes
from pipeline.monitor import read_gpu, state_counts, status_text
from pipeline.store import MARKER_NAME, job_folder, marker_is_valid, read_result, write_marker
from pipeline.worker import run_worker


def _queue(tmp_path):
    return JobQueue(tmp_path / "queue.db")


def _jobs(n_per_recipe=3):
    return [(r, seed, "train") for r in ("C", "D") for seed in range(n_per_recipe)]


def _state(queue, job_id):
    return next(j for j in queue.all_jobs() if j["job_id"] == job_id)


def test_recipes_alternate_in_the_queue():
    order = [recipe for recipe, _, _ in interleave_recipes(_jobs())]
    assert order == ["C", "D", "C", "D", "C", "D"]


def test_claims_follow_queue_order_and_two_workers_never_get_the_same_job(tmp_path):
    queue = _queue(tmp_path)
    queue.enqueue(_jobs())
    claimed = [queue.claim_next(f"w{i % 2}") for i in range(6)]
    assert [j["job_id"] for j in claimed] == ["C_seed0_train", "D_seed0_train", "C_seed1_train",
                                             "D_seed1_train", "C_seed2_train", "D_seed2_train"]
    assert queue.claim_next("w0") is None


def test_enqueue_twice_does_not_duplicate(tmp_path):
    queue = _queue(tmp_path)
    queue.enqueue(_jobs())
    queue.enqueue(_jobs())
    assert len(queue.all_jobs()) == 6


def test_a_job_with_no_heartbeat_for_30_minutes_goes_back_to_the_queue(tmp_path):
    queue = _queue(tmp_path)
    queue.enqueue([("C", 1, "train")])
    queue.claim_next("w0", now=1000.0)
    assert queue.requeue_stalled(now=1000.0 + 29 * 60) == []
    assert queue.requeue_stalled(now=1000.0 + 31 * 60) == ["C_seed1_train"]
    assert _state(queue, "C_seed1_train")["state"] == QUEUED


def test_a_heartbeat_keeps_a_job_alive(tmp_path):
    queue = _queue(tmp_path)
    queue.enqueue([("C", 1, "train")])
    queue.claim_next("w0", now=0.0)
    queue.heartbeat("C_seed1_train", last_epoch=3, val_auroc=0.81, now=25 * 60)
    assert queue.requeue_stalled(now=50 * 60) == []
    assert _state(queue, "C_seed1_train")["last_epoch"] == 3


def test_a_job_fails_for_good_after_three_attempts(tmp_path):
    queue = _queue(tmp_path)
    queue.enqueue([("C", 1, "train")])
    for attempt in range(1, MAX_ATTEMPTS + 1):
        job = queue.claim_next("w0")
        assert job["attempts"] == attempt
        queue.fail_attempt("C_seed1_train", attempt, "boom")
    assert _state(queue, "C_seed1_train")["state"] == FAILED
    assert queue.claim_next("w0") is None


def test_only_the_first_attempt_to_finish_counts_and_a_stale_failure_is_ignored(tmp_path):
    queue = _queue(tmp_path)
    queue.enqueue([("C", 1, "train")])
    queue.claim_next("slow", now=0.0)
    queue.requeue_stalled(now=40 * 60)
    queue.claim_next("fast", now=41 * 60)
    assert queue.finish("C_seed1_train", test_auroc=0.9) is True
    assert queue.finish("C_seed1_train", test_auroc=0.1) is False
    queue.fail_attempt("C_seed1_train", 1, "late failure of the first attempt")
    row = _state(queue, "C_seed1_train")
    assert row["state"] == FINISHED
    assert row["test_auroc"] == 0.9


def test_marker_must_exist_and_checksums_must_match(tmp_path):
    folder = job_folder(tmp_path, "C", 1, "train")
    folder.mkdir(parents=True)
    (folder / "result.json").write_text(json.dumps({"test_auroc": 0.9}))
    assert not marker_is_valid(folder)
    assert read_result(folder) is None
    write_marker(folder, ["result.json"])
    assert marker_is_valid(folder)
    assert read_result(folder)["test_auroc"] == 0.9
    (folder / "result.json").write_text(json.dumps({"test_auroc": 0.5}))
    assert not marker_is_valid(folder)


def test_a_truncated_marker_is_not_valid(tmp_path):
    folder = tmp_path / "job"
    folder.mkdir()
    (folder / MARKER_NAME).write_text('{"result.json": "abc')
    assert not marker_is_valid(folder)


def test_worker_finishes_jobs_survives_a_failing_one_and_retries_it(tmp_path):
    queue = _queue(tmp_path)
    queue.enqueue(_jobs(2))
    calls = {"C_seed1_train": 0}

    def run_job(job, folder, on_progress):
        on_progress(1, 0.7)
        if job["job_id"] in calls:
            calls[job["job_id"]] += 1
            if calls[job["job_id"]] == 1:
                raise RuntimeError("container died")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "result.json").write_text(json.dumps({"val_auroc": 0.8, "test_auroc": 0.85}))
        write_marker(folder, ["result.json"])
        return {"val_auroc": 0.8, "test_auroc": 0.85}

    finished = run_worker(queue, run_job, "w0", tmp_path / "results")
    assert finished == 4
    assert all(j["state"] == FINISHED for j in queue.all_jobs())
    assert _state(queue, "C_seed1_train")["attempts"] == 2


def test_worker_does_not_rerun_a_job_whose_result_already_has_a_valid_marker(tmp_path):
    queue = _queue(tmp_path)
    queue.enqueue([("C", 1, "train")])
    folder = job_folder(tmp_path / "results", "C", 1, "train")
    folder.mkdir(parents=True)
    (folder / "result.json").write_text(json.dumps({"val_auroc": 0.8, "test_auroc": 0.9}))
    write_marker(folder, ["result.json"])

    def run_job(job, folder, on_progress):
        raise AssertionError("must not run")

    run_worker(queue, run_job, "w0", tmp_path / "results")
    row = _state(queue, "C_seed1_train")
    assert row["state"] == FINISHED
    assert row["test_auroc"] == 0.9


def test_state_counts_and_status_text(tmp_path):
    queue = JobQueue(tmp_path / "q.db")
    queue.enqueue([("C", 1, "train"), ("D", 1, "train")])
    queue.claim_next("w0")
    counts = state_counts(queue.all_jobs())
    assert counts["running"] == 1 and counts["queued"] == 1
    assert "C_seed1_train" in status_text(queue)


def test_read_gpu_returns_none_without_an_nvidia_gpu():
    def no_gpu(*args, **kwargs):
        raise FileNotFoundError("nvidia-smi")

    assert read_gpu(run=no_gpu) == (None, None)
