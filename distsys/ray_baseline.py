"""Baseline: the same training jobs as Ray tasks, under the same kills as the runner's fault experiments.

Each job is a Ray task (1 CPU, up to --max-retries retries) that runs distsys.train_job.run_training_job, so the work per job is the
same as on the runner. Every --kill-every seconds on average (exponential gaps, seeded) one Ray worker process that is running a
job is SIGKILLed; Ray notices and runs the task again. Variants:
  retry       no checkpoint: a retried task starts the job from the beginning (plain Ray fault tolerance)
  checkpoint  the task resumes from the job's checkpoint file in a folder all workers share
Writes <out>/ray_<variant>_n<workers>_s<seed>/metrics.json, with weights compared to <out>/reference/metrics.json.

Needs Ray, which the study environment does not have:  ../.venv-ray/bin/python -m distsys.ray_baseline --out runs/sweep ...
"""
import argparse
import json
import random
import shutil
import sys
import time
import uuid
from pathlib import Path

import psutil
import ray

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from distsys.jobqueue import job_id_for  # noqa: E402
from distsys.jobs import extend_jobs, study_jobs  # noqa: E402

TASK_NAME = "train_one_job"


@ray.remote(num_cpus=1)
def train_one_job(recipe, seed, stage, arrays_dir, folder, checkpoint_every):
    """One training job. Records each start in <folder>/starts so the experiment can count attempts."""
    import torch
    from distsys.train_job import run_training_job

    torch.set_num_threads(1)
    job_id = job_id_for(recipe, seed, stage)
    folder = Path(folder)
    (folder / "starts").mkdir(parents=True, exist_ok=True)
    (folder / "starts" / f"{job_id}_{uuid.uuid4().hex[:8]}").touch()
    job = {"recipe": recipe, "seed": seed, "stage": stage, "attempts": 1}
    attempt_dir = folder / "results" / job_id / f"attempt_{uuid.uuid4().hex[:8]}"
    checkpoint_path = folder / "results" / job_id / "checkpoint.pt"
    result = run_training_job(job, attempt_dir, checkpoint_path, arrays_dir, checkpoint_every)
    return job_id, {"weights_sha256": result["weights_sha256"], "test_auroc": result["test_auroc"],
                    "resumed_from_epoch": result["resumed_from_epoch"]}


def job_processes():
    """Ray worker processes that are running a training job right now (Ray names them after the task)."""
    running = []
    for process in psutil.process_iter(["cmdline"]):
        cmdline = process.info["cmdline"] or []
        if cmdline and cmdline[0].startswith(f"ray::{TASK_NAME}"):
            running.append(process)
    return running


def kill_random_job_process(rng):
    """SIGKILLs one Ray worker that runs a job. Returns True if there was one."""
    candidates = job_processes()
    if not candidates:
        return False
    victim = rng.choice(candidates)
    try:
        victim.kill()
    except psutil.NoSuchProcess:
        return False
    return True


def load_reference(out):
    path = Path(out) / "reference" / "metrics.json"
    return json.loads(path.read_text())["jobs"] if path.exists() else None


def run(args):
    out = Path(args.out)
    folder = out / f"ray_{args.variant}_n{args.workers}_s{args.seed}"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    jobs = extend_jobs(study_jobs(which=args.which, recipes=args.recipes), args.jobs)
    checkpoint_every = 1 if args.variant == "checkpoint" else 0
    ray.init(num_cpus=args.workers, include_dashboard=False, logging_level="ERROR",
             runtime_env={"env_vars": {"PYTHONPATH": str(ROOT)}})  # Ray's worker processes import distsys from this repo
    rng = random.Random(args.seed)
    started = time.time()
    max_retries = args.max_attempts - 1  # attempts = first try + retries, as on the runner
    pending = [train_one_job.options(max_retries=max_retries).remote(r, s, st, str(Path(args.arrays).resolve()), str(folder.resolve()),
                                                                           checkpoint_every) for r, s, st in jobs]
    next_kill = started + rng.expovariate(1 / args.kill_every)
    rows, failed, kills = {}, [], 0
    while pending:
        done, pending = ray.wait(pending, num_returns=1, timeout=0.5)
        for reference in done:
            try:
                job_id, row = ray.get(reference)
                rows[job_id] = row
            except Exception as error:  # the task ran out of retries
                failed.append(f"{type(error).__name__}")
        if time.time() >= next_kill:
            kills += kill_random_job_process(rng)
            next_kill = time.time() + rng.expovariate(1 / args.kill_every)
    wall = time.time() - started
    ray.shutdown()
    reference = load_reference(out)
    different = [job_id for job_id, row in rows.items() if reference and row["weights_sha256"] != reference[job_id]["weights_sha256"]]
    starts = len(list((folder / "starts").iterdir()))
    metrics = {"kind": "ray", "variant": args.variant, "ray": ray.__version__, "kill_seed": args.seed, "workers": args.workers,
               "kill_every": args.kill_every, "max_attempts": args.max_attempts, "jobs_total": len(jobs), "jobs_finished": len(rows),
               "jobs_failed": len(failed), "kills": kills, "attempts": starts, "wall_seconds": wall,
               "finished_identical_to_reference": None if reference is None else not different, "different": different, "jobs": rows}
    (folder / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(f"{folder.name}: {len(rows)}/{len(jobs)} finished, {kills} kills, {starts} task starts, wall {wall:.0f} s, "
          f"finished identical to reference: {metrics['finished_identical_to_reference']}", flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="distsys.ray_baseline")
    parser.add_argument("--out", required=True)
    parser.add_argument("--arrays", required=True)
    parser.add_argument("--variant", choices=["retry", "checkpoint"], required=True)
    parser.add_argument("--which", default="null", choices=["real", "null", "all"])
    parser.add_argument("--recipes", nargs="+", default=["C"])
    parser.add_argument("--jobs", type=int, default=12)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--kill-every", type=float, default=60.0)
    parser.add_argument("--max-attempts", type=int, default=20, help="the runner's fault runs allow 20 attempts")
    parser.add_argument("--seed", type=int, default=1)
    run(parser.parse_args(argv))


if __name__ == "__main__":
    main()
