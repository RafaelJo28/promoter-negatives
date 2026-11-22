"""Command line for the distributed pipeline (proposal Ch. VIII). Needs torch for `worker` and `serve`.

  python scripts/run_pipeline.py enqueue                       put the 31 training jobs in the queue
  python scripts/run_pipeline.py worker --worker-id gpu1       take jobs until the queue is empty
  python scripts/run_pipeline.py status                        job states as text
  python scripts/run_pipeline.py status-page --port 8081       the same as a web page
  python scripts/run_pipeline.py sample                        record one GPU and disk sample
  python scripts/run_pipeline.py serve --port 8080             model service for the two median-rule runs
Reads configs/config.yaml. Queue database: <runs>/queue.db. Results: <runs>/<recipe>/<seed>/<stage>/.
"""
import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.jobqueue import JobQueue  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["enqueue", "worker", "status", "status-page", "sample", "serve"])
    ap.add_argument("--runs", default=str(ROOT / "runs"))
    ap.add_argument("--arrays-dir", default=str(ROOT / "data" / "processed"))
    ap.add_argument("--worker-id", default="worker0")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--device", default="auto")
    args = ap.parse_args()

    runs = Path(args.runs)
    runs.mkdir(parents=True, exist_ok=True)
    db_path = runs / "queue.db"
    cfg = yaml.safe_load(open(ROOT / "configs" / "config.yaml"))

    if args.command == "enqueue":
        from pipeline.jobs import training_jobs_from_config
        main_runs, control_runs = training_jobs_from_config(cfg)
        queue = JobQueue(db_path)
        queue.enqueue(main_runs)
        queue.enqueue(control_runs)
        print(f"{len(queue.all_jobs())} jobs in {db_path}")
    elif args.command == "worker":
        from pipeline.jobs import make_run_job
        from pipeline.worker import run_worker
        finished = run_worker(JobQueue(db_path), make_run_job(args.arrays_dir, args.device), args.worker_id, runs)
        print(f"{args.worker_id} finished {finished} jobs")
    elif args.command == "status":
        from pipeline.monitor import status_text
        print(status_text(JobQueue(db_path)))
    elif args.command == "status-page":
        from pipeline.monitor import serve_status_page
        serve_status_page(db_path, args.port)
    elif args.command == "sample":
        from pipeline.monitor import sample_resources
        sample_resources(JobQueue(db_path), path=str(runs))
    elif args.command == "serve":
        from pipeline.service import serve
        seeds = {"C": cfg["models"]["seeds"]["recipe_c"], "D": cfg["models"]["seeds"]["recipe_d"]}
        serve(runs, seeds, port=args.port, device_name="cpu" if args.device == "auto" else args.device)


if __name__ == "__main__":
    main()
