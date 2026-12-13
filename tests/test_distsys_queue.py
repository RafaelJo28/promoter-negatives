import json

from distsys.jobqueue import FAILED, FINISHED, MAX_ATTEMPTS, QUEUED, RUNNING, JobQueue, interleave_recipes
from distsys.store import MARKER_NAME, marker_is_valid, read_result, write_marker


def make_queue(tmp_path, jobs=None):
    queue = JobQueue(tmp_path / "queue.db")
    queue.enqueue(jobs or [("C", 1, "train"), ("D", 2, "train"), ("C", 3, "train"), ("D", 4, "train")])
    return queue


def test_recipes_alternate():
    order = interleave_recipes([("C", 1, "t"), ("C", 2, "t"), ("D", 3, "t"), ("D", 4, "t")])
    assert [recipe for recipe, _, _ in order] == ["C", "D", "C", "D"]


def test_claims_follow_queue_order_and_two_workers_never_get_the_same_job(tmp_path):
    queue = make_queue(tmp_path)
    other = JobQueue(tmp_path / "queue.db")
    first, second = queue.claim_next("a"), other.claim_next("b")
    assert first["job_id"] != second["job_id"]
    assert (first["recipe"], second["recipe"]) == ("C", "D")


def test_enqueue_twice_does_not_duplicate(tmp_path):
    queue = make_queue(tmp_path)
    assert queue.enqueue([("C", 1, "train")]) == 0
    assert len(queue.all_jobs()) == 4


def test_a_job_whose_lease_ran_out_goes_back_to_the_queue_and_the_old_attempt_learns_it(tmp_path):
    queue = make_queue(tmp_path)
    job = queue.claim_next("a", now=1000)
    assert queue.requeue_expired(lease_seconds=60, now=1030) == []
    assert queue.requeue_expired(lease_seconds=60, now=1100) == [job["job_id"]]
    assert queue.counts()[QUEUED] == 4
    assert queue.heartbeat(job["job_id"], job["attempts"], now=1101) is False  # the old attempt is told it lost the lease


def test_a_heartbeat_keeps_the_lease(tmp_path):
    queue = make_queue(tmp_path)
    job = queue.claim_next("a", now=1000)
    assert queue.heartbeat(job["job_id"], job["attempts"], last_epoch=3, now=1050)
    assert queue.requeue_expired(lease_seconds=60, now=1100) == []


def test_a_job_fails_for_good_after_max_attempts(tmp_path):
    queue = make_queue(tmp_path, [("C", 1, "train")])
    for attempt in range(1, MAX_ATTEMPTS + 1):
        job = queue.claim_next("a")
        assert job["attempts"] == attempt
        queue.fail_attempt(job["job_id"], attempt, "boom")
    assert queue.all_jobs()[0]["state"] == FAILED
    assert queue.claim_next("a") is None


def test_only_the_first_attempt_to_commit_counts_and_a_stale_failure_is_ignored(tmp_path):
    queue = make_queue(tmp_path, [("C", 1, "train")])
    first = queue.claim_next("a", now=0)
    queue.requeue_expired(lease_seconds=10, now=100)
    second = queue.claim_next("b", now=101)
    assert queue.finish(second["job_id"], second["attempts"], 0.9, 0.8) is True
    assert queue.finish(first["job_id"], first["attempts"], 0.9, 0.8) is False  # the slow first worker arrives late
    queue.fail_attempt(first["job_id"], first["attempts"], "late error")
    row = queue.all_jobs()[0]
    assert row["state"] == FINISHED and row["winning_attempt"] == second["attempts"]
    assert [e["event"] for e in queue.all_events()].count("discarded_duplicate") == 1


def test_marker_must_exist_and_checksums_must_match(tmp_path):
    (tmp_path / "result.json").write_text(json.dumps({"test_auroc": 0.8}))
    assert read_result(tmp_path) is None
    write_marker(tmp_path, ("result.json",))
    assert marker_is_valid(tmp_path) and read_result(tmp_path)["test_auroc"] == 0.8
    (tmp_path / "result.json").write_text(json.dumps({"test_auroc": 0.9}))
    assert not marker_is_valid(tmp_path)


def test_a_truncated_marker_is_not_valid(tmp_path):
    (tmp_path / "result.json").write_text("{}")
    write_marker(tmp_path, ("result.json",))
    (tmp_path / MARKER_NAME).write_text('{"result.js')
    assert not marker_is_valid(tmp_path)


def test_the_attempt_limit_can_be_raised_for_fault_experiments(tmp_path):
    queue = JobQueue(tmp_path / "queue.db", max_attempts=5)
    queue.enqueue([("C", 1, "train")])
    for attempt in range(1, 5):
        queue.fail_attempt(queue.claim_next("a")["job_id"], attempt, "boom")
        assert queue.all_jobs()[0]["state"] == QUEUED
    queue.fail_attempt(queue.claim_next("a")["job_id"], 5, "boom")
    assert queue.all_jobs()[0]["state"] == FAILED
