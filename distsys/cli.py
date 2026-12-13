"""Command line of the distributed runner.

  python -m distsys.cli enqueue --db runs/queue.db [--which all|real|null] [--recipes C D E] [--limit N]
  python -m distsys.cli enqueue-ism --db runs/queue.db --model-c C/model.pt --model-d D/model.pt --sequences seqs.json [--chunks 10]
  python -m distsys.cli worker  --db runs/queue.db --results runs/results --arrays data/processed/v2 [--lease 60] [--threads 1]
  python -m distsys.cli queue-server --db runs/queue.db --port 8100 [--host 0.0.0.0]   (then: worker --db http://HOST:8100 ...)
  python -m distsys.cli status  --db runs/queue.db
  python -m distsys.cli serve   --name r1 --port 8001 --model-c C/model.pt --model-d D/model.pt
  python -m distsys.cli lb      --port 8000 --replica http://127.0.0.1:8001 --replica http://127.0.0.1:8002
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from distsys.jobqueue import JobQueue  # noqa: E402
from distsys.jobs import study_jobs  # noqa: E402


def status_text(queue):
    jobs = queue.all_jobs()
    lines = ["states: " + ", ".join(f"{state} {n}" for state, n in queue.counts().items()), ""]
    lines.append(f"{'job':24s} {'state':10s} {'tries':>5s} {'epoch':>5s} {'val':>7s} {'test':>7s} worker")
    for job in jobs:
        val = f"{job['val_auroc']:.4f}" if job["val_auroc"] is not None else ""
        test = f"{job['test_auroc']:.4f}" if job["test_auroc"] is not None else ""
        epoch = "" if job["last_epoch"] is None else str(job["last_epoch"])
        lines.append(f"{job['job_id']:24s} {job['state']:10s} {job['attempts']:>5d} {epoch:>5s} {val:>7s} {test:>7s} {job['worker'] or ''}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="distsys")
    sub = parser.add_subparsers(dest="command", required=True)
    enqueue = sub.add_parser("enqueue")
    enqueue.add_argument("--db", required=True)
    enqueue.add_argument("--which", default="all", choices=["all", "real", "null"])
    enqueue.add_argument("--recipes", nargs="+", default=["C", "D", "E"])
    enqueue.add_argument("--limit", type=int, default=None, help="only the first N jobs (for trials)")
    enqueue_ism = sub.add_parser("enqueue-ism")
    enqueue_ism.add_argument("--db", required=True)
    enqueue_ism.add_argument("--sequences", required=True, help="JSON: list of {'index': int, 'sequence': 'ACGT...'}")
    enqueue_ism.add_argument("--model-c", required=True, help="Recipe C model.pt")
    enqueue_ism.add_argument("--model-d", required=True, help="Recipe D model.pt")
    enqueue_ism.add_argument("--chunks", type=int, default=10, help="position chunks per sequence and model")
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
    worker.add_argument("--send-results", action="store_true",
                        help="with --db http://...: keep results in --results on this machine and send them to the coordinator")
    status = sub.add_parser("status")
    status.add_argument("--db", required=True)
    serve = sub.add_parser("serve")
    serve.add_argument("--name", required=True, help="replica name")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, required=True)
    serve.add_argument("--model-c", required=True, help="Recipe C model.pt")
    serve.add_argument("--model-d", required=True, help="Recipe D model.pt")
    queue_server = sub.add_parser("queue-server")
    queue_server.add_argument("--db", required=True)
    queue_server.add_argument("--host", default="127.0.0.1", help="0.0.0.0 to accept workers on other machines")
    queue_server.add_argument("--port", type=int, required=True)
    queue_server.add_argument("--max-attempts", type=int, default=3)
    queue_server.add_argument("--results", default=None, help="folder for results that workers send (worker --send-results)")
    lb = sub.add_parser("lb")
    lb.add_argument("--host", default="127.0.0.1")
    lb.add_argument("--port", type=int, required=True)
    lb.add_argument("--replica", action="append", required=True, help="replica base URL, repeatable")
    args = parser.parse_args(argv)

    if args.command == "enqueue":
        Path(args.db).parent.mkdir(parents=True, exist_ok=True)
        jobs = study_jobs(args.which, tuple(args.recipes))
        if args.limit:
            jobs = jobs[:args.limit]
        queue = JobQueue(args.db)
        print(f"{queue.enqueue(jobs)} new jobs enqueued ({len(jobs)} requested)")
    elif args.command == "enqueue-ism":
        from distsys.ism import ism_jobs
        Path(args.db).parent.mkdir(parents=True, exist_ok=True)
        sequences = json.loads(Path(args.sequences).read_text())
        jobs = ism_jobs(sequences, {"C": args.model_c, "D": args.model_d}, args.chunks)
        queue = JobQueue(args.db)
        print(f"{queue.enqueue(jobs)} new ISM jobs enqueued ({len(jobs)} requested)")
    elif args.command == "worker":
        from distsys.worker import run_worker
        name = args.name or f"worker-{os.getpid()}"
        done = run_worker(args.db, Path(args.results), name, None, arrays_dir=args.arrays,
                          checkpoint_every=args.checkpoint_every,
                          lease_seconds=args.lease, stop_when_idle=not args.keep_polling, threads=args.threads,
                          max_attempts=args.max_attempts, send_results=args.send_results)
        print(f"{name}: committed {done} jobs")
    elif args.command == "serve":
        from distsys.modelservice import serve
        serve(args.name, args.host, args.port, args.model_c, args.model_d)
    elif args.command == "queue-server":
        from distsys.queueserver import serve as serve_queue
        serve_queue(args.db, args.host, args.port, args.max_attempts, args.results)
    elif args.command == "lb":
        from distsys.loadbalancer import Replica, serve as serve_lb
        replicas = [Replica(f"r{i}", url) for i, url in enumerate(args.replica)]
        serve_lb(args.host, args.port, replicas)
    else:
        print(status_text(JobQueue(args.db)))


if __name__ == "__main__":
    main()
