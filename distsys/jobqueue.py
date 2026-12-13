"""Job queue of the distributed runner, stored in one SQLite file shared by the coordinator and every worker.

A job is one unit of work named by recipe, seed and stage. A worker claims a queued job and holds a LEASE on it: it must send
a heartbeat before `lease_seconds` pass. A job whose lease ran out goes back to the queue (a worker that died, hung or lost the
disk). A job is tried at most MAX_ATTEMPTS times. Only the first attempt to commit counts: a slow worker that was presumed dead
and finishes late is discarded, and its heartbeat tells it that it lost the lease so it can stop.

Every claim, finish, failure and lease expiry is also written to an `events` table, which the experiments use to measure
recovery time and wasted work.

Restored from git history (commit 0600311^, pipeline/jobqueue.py) and changed: configurable lease, attempt-aware heartbeat
and finish, the winning attempt is stored, events table, WAL mode.
"""
import json
import sqlite3
import time

MAX_ATTEMPTS = 3
QUEUED, RUNNING, FINISHED, FAILED = "queued", "running", "finished", "failed"
BELOW_GATE = "below_gate"  # committed, but a real network under the study's AUROC gate: reported as failed, never rerun

_SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY, recipe TEXT, seed INTEGER, stage TEXT, order_index INTEGER,
    state TEXT, attempts INTEGER DEFAULT 0, worker TEXT, started_at REAL, ended_at REAL,
    heartbeat_at REAL, last_epoch INTEGER, val_auroc REAL, test_auroc REAL, error TEXT, winning_attempt INTEGER,
    payload TEXT
);
CREATE TABLE IF NOT EXISTS events (
    at REAL, job_id TEXT, attempt INTEGER, worker TEXT, event TEXT, detail TEXT
);
"""


def job_id_for(recipe, seed, stage):
    return f"{recipe}_seed{seed}_{stage}"


def interleave_recipes(jobs):
    """Alternate recipes so that a slow or failed worker does not hold back one recipe more than the other."""
    by_recipe = {}
    for job in jobs:
        by_recipe.setdefault(job[0], []).append(job)
    lists = list(by_recipe.values())
    interleaved = []
    for position in range(max((len(items) for items in lists), default=0)):
        for items in lists:
            if position < len(items):
                interleaved.append(items[position])
    return interleaved


class JobQueue:
    def __init__(self, db_path, max_attempts=MAX_ATTEMPTS):
        self.max_attempts = max_attempts
        self.connection = sqlite3.connect(str(db_path), timeout=30, isolation_level=None)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA busy_timeout = 30000")
        self.connection.execute("PRAGMA journal_mode = WAL")
        self.connection.executescript(_SCHEMA)
        self._add_payload_column_to_older_files()

    def _add_payload_column_to_older_files(self):
        columns = [row["name"] for row in self.connection.execute("PRAGMA table_info(jobs)")]
        if "payload" not in columns:
            self.connection.execute("ALTER TABLE jobs ADD COLUMN payload TEXT")

    def close(self):
        self.connection.close()

    def log_event(self, job_id, attempt, worker, event, detail=None, now=None):
        now = time.time() if now is None else now
        self.connection.execute("INSERT INTO events VALUES (?, ?, ?, ?, ?, ?)", (now, job_id, attempt, worker, event, detail))

    def enqueue(self, jobs):
        """jobs: list of (recipe, seed, stage) or (recipe, seed, stage, payload).

        payload is a JSON-able dict the worker needs to run the job (an ISM job's model and sequence); it travels with the job.
        Jobs that are already known are left alone. Returns how many were new.
        """
        start = self.connection.execute("SELECT COALESCE(MAX(order_index), -1) + 1 FROM jobs").fetchone()[0]
        added = 0
        for offset, (recipe, seed, stage, *payload) in enumerate(interleave_recipes(jobs)):
            payload_text = json.dumps(payload[0]) if payload else None
            cursor = self.connection.execute(
                "INSERT OR IGNORE INTO jobs (job_id, recipe, seed, stage, order_index, state, payload) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (job_id_for(recipe, seed, stage), recipe, seed, stage, start + offset, QUEUED, payload_text))
            added += cursor.rowcount
        return added

    def claim_next(self, worker, now=None):
        """The next queued job, now held by `worker`. The returned `attempts` is this claim's attempt number (its fencing token)."""
        now = time.time() if now is None else now
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            row = self.connection.execute("SELECT * FROM jobs WHERE state = ? ORDER BY order_index LIMIT 1", (QUEUED,)).fetchone()
            if row is None:
                self.connection.execute("COMMIT")
                return None
            self.connection.execute(
                "UPDATE jobs SET state = ?, attempts = attempts + 1, worker = ?, started_at = ?, heartbeat_at = ?, error = NULL "
                "WHERE job_id = ?", (RUNNING, worker, now, now, row["job_id"]))
            claimed = dict(self.connection.execute("SELECT * FROM jobs WHERE job_id = ?", (row["job_id"],)).fetchone())
            self.connection.execute("INSERT INTO events VALUES (?, ?, ?, ?, ?, ?)",
                                    (now, claimed["job_id"], claimed["attempts"], worker, "claimed", None))
            self.connection.execute("COMMIT")
        except Exception:
            self.connection.execute("ROLLBACK")
            raise
        return claimed

    def heartbeat(self, job_id, attempt, last_epoch=None, val_auroc=None, now=None):
        """Renews the lease. False means this attempt no longer holds the job (it expired and was given away, or finished elsewhere)."""
        now = time.time() if now is None else now
        cursor = self.connection.execute(
            "UPDATE jobs SET heartbeat_at = ?, last_epoch = COALESCE(?, last_epoch), val_auroc = COALESCE(?, val_auroc) "
            "WHERE job_id = ? AND state = ? AND attempts = ?", (now, last_epoch, val_auroc, job_id, RUNNING, attempt))
        return cursor.rowcount == 1

    def finish(self, job_id, attempt, val_auroc=None, test_auroc=None, now=None, passed_gate=True):
        """True if this attempt is the first to commit the job. A later attempt is discarded (returns False).

        passed_gate=False commits the job as BELOW_GATE instead of FINISHED; either way it is never run again.
        """
        now = time.time() if now is None else now
        state = FINISHED if passed_gate else BELOW_GATE
        cursor = self.connection.execute(
            "UPDATE jobs SET state = ?, ended_at = ?, winning_attempt = ?, val_auroc = COALESCE(?, val_auroc), "
            "test_auroc = COALESCE(?, test_auroc) WHERE job_id = ? AND state NOT IN (?, ?)",
            (state, now, attempt, val_auroc, test_auroc, job_id, FINISHED, BELOW_GATE))
        won = cursor.rowcount == 1
        committed_event = "committed" if passed_gate else "committed_below_gate"
        self.log_event(job_id, attempt, None, committed_event if won else "discarded_duplicate", now=now)
        return won

    def fail_attempt(self, job_id, attempt, error, now=None):
        """Back to the queue, or failed for good after MAX_ATTEMPTS. A stale attempt's failure is ignored."""
        now = time.time() if now is None else now
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            row = self.connection.execute("SELECT state, attempts, worker, last_epoch FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
            if row is None or row["state"] != RUNNING or row["attempts"] != attempt:
                self.connection.execute("COMMIT")
                return False
            next_state = FAILED if row["attempts"] >= self.max_attempts else QUEUED
            self.connection.execute("UPDATE jobs SET state = ?, error = ?, ended_at = CASE WHEN ? = ? THEN ? ELSE ended_at END WHERE job_id = ?",
                                    (next_state, error, next_state, FAILED, now, job_id))
            self.connection.execute("INSERT INTO events VALUES (?, ?, ?, ?, ?, ?)", (now, job_id, attempt, row["worker"], "attempt_failed", f"{error} (last_epoch={row['last_epoch']})"))
            self.connection.execute("COMMIT")
            return True
        except Exception:
            self.connection.execute("ROLLBACK")
            raise

    def requeue_expired(self, lease_seconds, now=None):
        """Gives every job whose lease ran out another chance. Returns the job ids."""
        now = time.time() if now is None else now
        expired = self.connection.execute(
            "SELECT job_id, attempts FROM jobs WHERE state = ? AND heartbeat_at < ?", (RUNNING, now - lease_seconds)).fetchall()
        returned = []
        for row in expired:
            if self.fail_attempt(row["job_id"], row["attempts"], "lease expired: no heartbeat", now):
                returned.append(row["job_id"])
        return returned

    def counts(self):
        counts = {QUEUED: 0, RUNNING: 0, FINISHED: 0, BELOW_GATE: 0, FAILED: 0}
        for row in self.connection.execute("SELECT state, COUNT(*) AS n FROM jobs GROUP BY state"):
            counts[row["state"]] = row["n"]
        return counts

    def all_jobs(self):
        return [dict(r) for r in self.connection.execute("SELECT * FROM jobs ORDER BY order_index")]

    def all_events(self):
        return [dict(r) for r in self.connection.execute("SELECT * FROM events ORDER BY at")]
