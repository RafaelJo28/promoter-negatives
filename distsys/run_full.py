"""Full runner experiments on the stand-in data, for any operating system (the same steps as run_full.ps1).

Unattended, about 3 hours on a 16-core machine. Safe to stop and start again: a step whose metrics.json exists is skipped.
Run from the repo root, laptop plugged in and otherwise idle (on a Mac: `caffeinate -is python -m distsys.run_full`).
The stand-in arrays must exist first: `python -m distsys.make_standin_arrays --out runs/standin`.
"""
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

OUT = Path("runs") / "full"
ARRAYS = Path("runs") / "standin"
LOG = Path("runs") / "full_log.txt"
COMMON = ["--out", str(OUT), "--arrays", str(ARRAYS), "--which", "null", "--recipes", "C", "--jobs", "24", "--lease", "10"]
FAULTS = ["--workers", "4", "--kill-every", "60"]


def planned_steps():
    """(name, folder that holds the step's metrics.json, experiment arguments), in run order."""
    steps = [("reference", "reference", ["reference"] + COMMON)]
    for workers in (1, 2, 4, 8):
        steps.append((f"scaling {workers}", f"scale_n{workers}", ["scaling"] + COMMON + ["--workers", str(workers)]))
    for seed in (1, 2, 3):
        seed_args = ["--seed", str(seed)]
        steps.append((f"faults ckpt seed {seed}", f"faults_n4_s{seed}", ["faults"] + COMMON + FAULTS + ["--max-attempts", "20"] + seed_args))
        steps.append((f"faults nockpt seed {seed}", f"faults_nockpt_n4_s{seed}",
                      ["faults"] + COMMON + FAULTS + ["--max-attempts", "20"] + seed_args + ["--no-checkpoint"]))
        steps.append((f"pool seed {seed}", f"pool_n4_faults_s{seed}", ["pool"] + COMMON + FAULTS + seed_args))
    return steps


def log(line):
    print(line, flush=True)
    with LOG.open("a") as handle:
        handle.write(line + "\n")


def run_and_log(arguments):
    """Runs `python -m distsys.experiments <arguments>`, copying its output to the screen and the log file."""
    command = [sys.executable, "-m", "distsys.experiments"] + arguments
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in process.stdout:
        log(line.rstrip("\n"))
    return process.wait()


def run_step(name, folder, arguments):
    if (OUT / folder / "metrics.json").exists():
        log(f"skip {name} (already done)")
        return
    started = time.time()
    log(f"=== start {name} at {datetime.now():%Y-%m-%d %H:%M:%S}")
    exit_code = run_and_log(arguments)
    log(f"=== {name} took {time.time() - started:,.0f} s (exit code {exit_code})")


def main():
    if not (ARRAYS / "train_arrays_C.npz").exists():
        sys.exit(f"{ARRAYS / 'train_arrays_C.npz'} is missing: run `python -m distsys.make_standin_arrays --out {ARRAYS}` first")
    OUT.mkdir(parents=True, exist_ok=True)
    for name, folder, arguments in planned_steps():
        run_step(name, folder, arguments)
    run_and_log(["summarize", "--out", str(OUT)])
    log(f"=== ALL DONE at {datetime.now():%Y-%m-%d %H:%M:%S}. Results: {OUT / 'summary.md'}")


if __name__ == "__main__":
    main()
