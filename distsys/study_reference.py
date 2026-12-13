"""Writes <out>/reference/metrics.json from the study's own saved networks, so runner runs on the real arrays are compared with them.

The study's real networks are data/processed/v2/runs/{C,D}_seed*.pt and runs_E5/E5_seed*.pt (repository recipe E = Recipe E5).
A runner job (recipe, seed, 'train') trained on 1 thread gives bit-identical weights to these files (checked for C seed 101).

  python -m distsys.study_reference --out runs/real_C --recipes C --jobs 4   (the networks a run with --which real --recipes C --jobs 4 trains)
"""
import argparse
import json
from pathlib import Path

import torch

from distsys.jobqueue import job_id_for
from distsys.jobs import study_jobs
from distsys.train_job import state_hash

RUNS = Path("data/processed/v2")
SAVED_NETWORK = {"C": "runs/C_seed{seed}", "D": "runs/D_seed{seed}", "E": "runs_E5/E5_seed{seed}"}


def saved_network_row(recipe, seed):
    stem = RUNS / SAVED_NETWORK[recipe].format(seed=seed)
    weights = torch.load(stem.with_suffix(".pt"), weights_only=False)
    summary = json.loads(stem.with_suffix(".json").read_text())
    return {"weights_sha256": state_hash(weights), "test_auroc": summary["test_auroc"], "seconds": summary["seconds"]}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="distsys.study_reference")
    parser.add_argument("--out", required=True)
    parser.add_argument("--recipes", nargs="+", default=["C", "D", "E"])
    parser.add_argument("--jobs", type=int, default=30, help="the first N real jobs, in the order experiments.py takes them")
    args = parser.parse_args(argv)
    jobs = study_jobs(which="real", recipes=tuple(args.recipes))[:args.jobs]
    rows = {job_id_for(recipe, seed, stage): saved_network_row(recipe, seed) for recipe, seed, stage in jobs}
    folder = Path(args.out) / "reference"
    folder.mkdir(parents=True, exist_ok=True)
    metrics = {"kind": "study_networks", "jobs_count": len(rows), "jobs": rows, "source": str(RUNS)}
    (folder / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(f"{len(rows)} study networks written to {folder / 'metrics.json'}")


if __name__ == "__main__":
    main()
