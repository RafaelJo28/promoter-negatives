"""Job queue for the distributed pipeline (proposal Ch. VIII B and D), stored in one SQLite file.

A job is one unit of work named by recipe, seed and stage. Workers claim queued jobs, send heartbeats, and
either finish or fail an attempt. A job with no heartbeat for 30 minutes is returned to the queue. A job is tried
at most three times. Only the first attempt to finish counts, so a stale attempt on a slow worker is discarded.
"""
import sqlite3
import time

MAX_ATTEMPTS = 3
STALL_SECONDS = 30 * 60
QUEUED, RUNNING, FINISHED, FAILED = "queued", "running", "finished", "failed"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY, recipe TEXT, seed INTEGER, stage TEXT, order_index INTEGER,
    state TEXT, attempts INTEGER DEFAULT 0, worker TEXT, started_at REAL, ended_at REAL,
    heartbeat_at REAL, last_epoch INTEGER, val_auroc REAL, test_auroc REAL, error TEXT
);
CREATE TABLE IF NOT EXISTS samples (
    taken_at REAL, host TEXT, gpu_util REAL, gpu_memory_mb REAL, disk_free_gb REAL
);
"""


def job_id_for(recipe, seed, stage):
    return f"{recipe}_seed{seed}_{stage}"


def interleave_recipes(jobs):
    """Alternate recipes so a slow or failed server does not hold back one recipe more than the other."""
    by_recipe = {}
    for job in jobs:
        by_recipe.setdefault(job[0], []).append(job)
    lists = list(by_recipe.values())
    interleaved = []
    for position in range(max(len(items) for items in lists)):
        for items in lists:
            if position < len(items):
                interleaved.append(items[position])
    return interleaved


class JobQueue:
    def __init__(self, db_path):
        self.connection = sqlite3.connect(str(db_path), timeout=30, isolation_level=None)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(_SCHEMA)

    def enqueue(self, jobs):
        """jobs: list of (recipe, seed, stage). Already known jobs are left alone."""
        start = self.connection.execute("SELECT COALESCE(MAX(order_index), -1) + 1 FROM jobs").fetchone()[0]
        for offset, (recipe, seed, stage) in enumerate(interleave_recipes(jobs)):
            self.connection.execute(
                "INSERT OR IGNORE INTO jobs (job_id, recipe, seed, stage, order_index, state) VALUES (?, ?, ?, ?, ?, ?)",
                (job_id_for(recipe, seed, stage), recipe, seed, stage, start + offset, QUEUED))

    def claim_next(self, worker, now=None):
        now = time.time() if now is None else now
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            row = self.connection.execute(
                "SELECT * FROM jobs WHERE state = ? ORDER BY order_index LIMIT 1", (QUEUED,)).fetchone()
            if row is None:
                self.connection.execute("COMMIT")
                return None
            self.connection.execute(
                "UPDATE jobs SET state = ?, attempts = attempts + 1, worker = ?, started_at = ?, heartbeat_at = ?, error = NULL "
                "WHERE job_id = ?", (RUNNING, worker, now, now, row["job_id"]))
            claimed = self.connection.execute("SELECT * FROM jobs WHERE job_id = ?", (row["job_id"],)).fetchone()
            self.connection.execute("COMMIT")
        except Exception:
            self.connection.execute("ROLLBACK")
            raise
        return dict(claimed)

    def heartbeat(self, job_id, last_epoch=None, val_auroc=None, now=None):
        now = time.time() if now is None else now
        self.connection.execute(
            "UPDATE jobs SET heartbeat_at = ?, last_epoch = COALESCE(?, last_epoch), val_auroc = COALESCE(?, val_auroc) "
            "WHERE job_id = ? AND state = ?", (now, last_epoch, val_auroc, job_id, RUNNING))

    def finish(self, job_id, val_auroc=None, test_auroc=None, now=None):
        """True if this attempt is the first to finish the job. A later attempt is discarded."""
        now = time.time() if now is None else now
        cursor = self.connection.execute(
            "UPDATE jobs SET state = ?, ended_at = ?, val_auroc = COALESCE(?, val_auroc), test_auroc = COALESCE(?, test_auroc) "
            "WHERE job_id = ? AND state != ?", (FINISHED, now, val_auroc, test_auroc, job_id, FINISHED))
        return cursor.rowcount == 1

    def fail_attempt(self, job_id, attempt, error, now=None):
        """Back to the queue, or failed for good after the third attempt. A stale attempt's failure is ignored."""
        now = time.time() if now is None else now
        row = self.connection.execute("SELECT state, attempts FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        if row is None or row["state"] != RUNNING or row["attempts"] != attempt:
            return
        next_state = FAILED if row["attempts"] >= MAX_ATTEMPTS else QUEUED
        self.connection.execute(
            "UPDATE jobs SET state = ?, error = ?, ended_at = CASE WHEN ? = ? THEN ? ELSE ended_at END WHERE job_id = ?",
            (next_state, error, next_state, FAILED, now, job_id))

    def requeue_stalled(self, now=None, stall_seconds=STALL_SECONDS):
        now = time.time() if now is None else now
        stalled = self.connection.execute(
            "SELECT job_id, attempts FROM jobs WHERE state = ? AND heartbeat_at < ?", (RUNNING, now - stall_seconds)).fetchall()
        for row in stalled:
            self.fail_attempt(row["job_id"], row["attempts"], "stalled: no heartbeat", now)
        return [row["job_id"] for row in stalled]

    def record_sample(self, host, gpu_util, gpu_memory_mb, disk_free_gb, now=None):
        now = time.time() if now is None else now
        self.connection.execute("INSERT INTO samples VALUES (?, ?, ?, ?, ?)", (now, host, gpu_util, gpu_memory_mb, disk_free_gb))

    def all_jobs(self):
        return [dict(r) for r in self.connection.execute("SELECT * FROM jobs ORDER BY order_index")]

    def all_samples(self):
        return [dict(r) for r in self.connection.execute("SELECT * FROM samples ORDER BY taken_at")]
