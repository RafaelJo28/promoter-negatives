"""Unattended runner experiments on the stand-in data, for any operating system. Safe to stop and start again: a step whose
metrics.json exists is skipped.

  python -m distsys.run_full                          the steps of run_full.ps1 (Rafael's plan, 24 jobs, into runs/full)
  python -m distsys.run_full --plan checkpoint-sweep  checkpoint every 1/2/4 epochs or never x 5 kill seeds, scaling (12 jobs, into runs/sweep)

Run from the repo root, laptop plugged in and otherwise idle (on a Mac: `caffeinate -is python -m distsys.run_full ...`).
The stand-in arrays must exist first: `python -m distsys.make_standin_arrays --out runs/standin`.
"""
import argparse
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ARRAYS = Path("runs") / "standin"
FAULTS = ["--workers", "4", "--kill-every", "60"]


def common_args(out, jobs):
    return ["--out", str(out), "--arrays", str(ARRAYS), "--which", "null", "--recipes", "C", "--jobs", str(jobs), "--lease", "10"]


def full_plan_steps(out):
    """(name, folder that holds the step's metrics.json, experiment arguments), in run order: the steps of run_full.ps1."""
    common = common_args(out, 24)
    steps = [("reference", "reference", ["reference"] + common)]
    for workers in (1, 2, 4, 8):
        steps.append((f"scaling {workers}", f"scale_n{workers}", ["scaling"] + common + ["--workers", str(workers)]))
    for seed in (1, 2, 3):
        seed_args = ["--seed", str(seed)]
        steps.append((f"faults ckpt seed {seed}", f"faults_n4_s{seed}", ["faults"] + common + FAULTS + ["--max-attempts", "20"] + seed_args))
        steps.append((f"faults nockpt seed {seed}", f"faults_nockpt_n4_s{seed}",
                      ["faults"] + common + FAULTS + ["--max-attempts", "20"] + seed_args + ["--no-checkpoint"]))
        steps.append((f"pool seed {seed}", f"pool_n4_faults_s{seed}", ["pool"] + common + FAULTS + seed_args))
    return steps


def sweep_seed_steps(common, seed):
    """Every checkpoint interval (1, 2, 4 epochs, none) under one kill seed, then the plain pool for seeds 1 to 3."""
    seed_args = ["--seed", str(seed), "--max-attempts", "20"]
    steps = []
    for every in (1, 2, 4):
        steps.append((f"faults ckpt every {every} seed {seed}", f"faults_ck{every}_n4_s{seed}",
                      ["faults"] + common + FAULTS + seed_args + ["--checkpoint-every", str(every), "--label", f"faults_ck{every}"]))
    steps.append((f"faults nockpt seed {seed}", f"faults_nockpt_n4_s{seed}", ["faults"] + common + FAULTS + seed_args + ["--no-checkpoint"]))
    if seed <= 3:
        steps.append((f"pool seed {seed}", f"pool_n4_faults_s{seed}", ["pool"] + common + FAULTS + ["--seed", str(seed)]))
    return steps


def checkpoint_sweep_steps(out):
    """Reference, kill seeds 1 to 3, scaling, then kill seeds 4 and 5. A stand-in job stops after about 5 epochs, so an
    interval of 8 epochs would equal no checkpoint. Seeds 4 and 5 come last: a run stopped early still has the core set.
    """
    common = common_args(out, 12)
    steps = [("reference", "reference", ["reference"] + common)]
    for seed in (1, 2, 3):
        steps += sweep_seed_steps(common, seed)
    for workers in (1, 2, 4, 8):
        steps.append((f"scaling {workers}", f"scale_n{workers}", ["scaling"] + common + ["--workers", str(workers)]))
    for seed in (4, 5):
        steps += sweep_seed_steps(common, seed)
    return steps


PLANS = {"full": (Path("runs") / "full", full_plan_steps), "checkpoint-sweep": (Path("runs") / "sweep", checkpoint_sweep_steps)}


def log(log_path, line):
    print(line, flush=True)
    with log_path.open("a") as handle:
        handle.write(line + "\n")


def run_and_log(log_path, arguments):
    """Runs `python -m distsys.experiments <arguments>`, copying its output to the screen and the log file."""
    command = [sys.executable, "-m", "distsys.experiments"] + arguments
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in process.stdout:
        log(log_path, line.rstrip("\n"))
    return process.wait()


def run_step(out, log_path, name, folder, arguments):
    if (out / folder / "metrics.json").exists():
        log(log_path, f"skip {name} (already done)")
        return
    started = time.time()
    log(log_path, f"=== start {name} at {datetime.now():%Y-%m-%d %H:%M:%S}")
    exit_code = run_and_log(log_path, arguments)
    log(log_path, f"=== {name} took {time.time() - started:,.0f} s (exit code {exit_code})")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="distsys.run_full")
    parser.add_argument("--plan", choices=sorted(PLANS), default="full")
    args = parser.parse_args(argv)
    if not (ARRAYS / "train_arrays_C.npz").exists():
        sys.exit(f"{ARRAYS / 'train_arrays_C.npz'} is missing: run `python -m distsys.make_standin_arrays --out {ARRAYS}` first")
    out, plan_steps = PLANS[args.plan]
    out.mkdir(parents=True, exist_ok=True)
    log_path = out.parent / f"{out.name}_log.txt"
    for name, folder, arguments in plan_steps(out):
        run_step(out, log_path, name, folder, arguments)
    run_and_log(log_path, ["summarize", "--out", str(out)])
    log(log_path, f"=== ALL DONE at {datetime.now():%Y-%m-%d %H:%M:%S}. Results: {out / 'summary.md'}")


if __name__ == "__main__":
    main()
