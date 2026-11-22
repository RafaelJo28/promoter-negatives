"""Worker loop: claim a job, run it in its own folder, report the outcome to the queue.

`run_job(job, folder, on_progress)` does the work and returns the result dict. `on_progress(epoch, val_auroc)` sends a
heartbeat. A worker runs one job at a time and survives a failing job. One worker per server container.
"""
import time

from pipeline.jobqueue import JobQueue
from pipeline.store import job_folder, read_result


def run_worker(queue: JobQueue, run_job, worker_id, results_root, stop_when_idle=True, poll_seconds=5, sleep=time.sleep):
    """Returns the number of jobs this worker finished."""
    finished = 0
    while True:
        queue.requeue_stalled()
        job = queue.claim_next(worker_id)
        if job is None:
            if stop_when_idle:
                return finished
            sleep(poll_seconds)
            continue
        folder = job_folder(results_root, job["recipe"], job["seed"], job["stage"])
        job_id, attempt = job["job_id"], job["attempts"]

        existing = read_result(folder)
        if existing is not None:
            queue.finish(job_id, existing.get("val_auroc"), existing.get("test_auroc"))
            continue

        def on_progress(epoch, val_auroc, job_id=job_id):
            queue.heartbeat(job_id, last_epoch=epoch, val_auroc=val_auroc)

        try:
            result = run_job(job, folder, on_progress)
        except Exception as error:  # a failing job must not stop the worker
            queue.fail_attempt(job_id, attempt, f"{type(error).__name__}: {error}")
            continue
        if queue.finish(job_id, result.get("val_auroc"), result.get("test_auroc")):
            finished += 1
