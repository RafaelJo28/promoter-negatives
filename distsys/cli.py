"""Command line of the distributed runner.

  python -m distsys.cli enqueue --db runs/queue.db [--which all|real|null] [--recipes C D E] [--limit N]
  python -m distsys.cli worker  --db runs/queue.db --results runs/results --arrays data/processed/v2 [--lease 60] [--threads 1]
  python -m distsys.cli status  --db runs/queue.db
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from distsys.jobqueue import JobQueue  # noqa: E402
from distsys.jobs import study_jobs  # noqa: E402


def status_text(queue):
    jobs = queue.all_jobs()
    lines = ["states: " + ", ".join(f"{state} {n}" for state, n in queue.counts().items()), ""]
    lines.append(f"{'job':24s} {'state':9s} {'tries':>5s} {'epoch':>5s} {'val':>7s} {'test':>7s} worker")
    for job in jobs:
        val = f"{job['val_auroc']:.4f}" if job["val_auroc"] is not None else ""
        test = f"{job['test_auroc']:.4f}" if job["test_auroc"] is not None else ""
        epoch = "" if job["last_epoch"] is None else str(job["last_epoch"])
        lines.append(f"{job['job_id']:24s} {job['state']:9s} {job['attempts']:>5d} {epoch:>5s} {val:>7s} {test:>7s} {job['worker'] or ''}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="distsys")
    sub = parser.add_subparsers(dest="command", required=True)
    enqueue = sub.add_parser("enqueue")
    enqueue.add_argument("--db", required=True)
    enqueue.add_argument("--which", default="all", choices=["all", "real", "null"])
    enqueue.add_argument("--recipes", nargs="+", default=["C", "D", "E"])
    enqueue.add_argument("--limit", type=int, default=None, help="only the first N jobs (for trials)")
    worker = sub.add_parser("worker")
    worker.add_argument("--db", required=True)
    worker.add_argument("--results", required=True)
    worker.add_argument("--arrays", required=True)
    worker.add_argument("--lease", type=float, default=60.0)
    worker.add_argument("--threads", type=int, default=1)
    worker.add_argument("--checkpoint-every", type=int, default=1)
    worker.add_argument("--max-attempts", type=int, default=3)
    worker.add_argument("--name", default=None)
    worker.add_argument("--keep-polling", action="store_true", help="do not exit when the queue is empty")
    status = sub.add_parser("status")
    status.add_argument("--db", required=True)
    args = parser.parse_args(argv)

    if args.command == "enqueue":
        Path(args.db).parent.mkdir(parents=True, exist_ok=True)
        jobs = study_jobs(args.which, tuple(args.recipes))
        if args.limit:
            jobs = jobs[:args.limit]
        queue = JobQueue(args.db)
        print(f"{queue.enqueue(jobs)} new jobs enqueued ({len(jobs)} requested)")
    elif args.command == "worker":
        from distsys.worker import default_runner, run_worker
        name = args.name or f"worker-{os.getpid()}"
        done = run_worker(args.db, Path(args.results), name, default_runner(args.arrays, args.checkpoint_every),
                          lease_seconds=args.lease, stop_when_idle=not args.keep_polling, threads=args.threads,
                          max_attempts=args.max_attempts)
        print(f"{name}: committed {done} jobs")
    else:
        print(status_text(JobQueue(args.db)))


if __name__ == "__main__":
    main()
