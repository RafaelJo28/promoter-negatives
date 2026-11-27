"""Learning curve of wide_12 on Recipe D: validation AUROC against the number of training pairs (docs/autonomous_decisions.md A65).

Usage (Phase 2 venv): python scripts/analysis_learning_curve_wide.py --arrays data/processed/v2/train_arrays_D.npz --name D [--seeds 3]
Reads:  an arrays npz from scripts/dump_training_arrays.py
Writes: data/processed/v2/learning_curve_wide_<name>.json and prints a table and the slope per doubling
Each run trains wide_12 on the first 25%, 50% or 75% of a random order of the training pairs (nested, one order per seed) and scores the validation
split as the average over all 41 crop shifts. The 100% point is the A60 step a result for the same seeds. The test split is never scored.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from analysis_learning_curve import train_pairs  # noqa: E402
from analysis_position_cnn import load_split  # noqa: E402
from analysis_weight_averaging import BASELINE_VALIDATION_AUROC_BY_SEED  # noqa: E402  (A60 step a, full training set, seeds 0 to 2)
from cv_position_cnn import TORCH_THREADS, train_with_early_stopping  # noqa: E402
from explain.tiny_cnn import auroc_shift_averaged  # noqa: E402

FRACTIONS = (0.25, 0.5, 0.75)
STEEP_SLOPE = 0.015
FLAT_SLOPE = 0.008
ORDER_SEED_OFFSET = 1000


def nested_pair_order(n_pairs, seed):
    return np.random.default_rng(ORDER_SEED_OFFSET + seed).permutation(n_pairs)


def subset_arrays(data, positive_rows, negative_rows, order, fraction):
    n_chosen = int(round(fraction * len(order)))
    chosen = np.sort(order[:n_chosen])
    sequences = np.concatenate([data["positives"][positive_rows[chosen]], data["negatives"][negative_rows[chosen]]])
    labels = np.r_[np.ones(n_chosen), np.zeros(n_chosen)].astype(np.float32)
    return sequences, labels, n_chosen


def slope_per_doubling(pair_counts, mean_aurocs):
    """Least-squares slope of AUROC against log2(pairs)."""
    return float(np.polyfit(np.log2(pair_counts), mean_aurocs, 1)[0])


def classify_slope(slope):
    if slope >= STEEP_SLOPE:
        return "steep"
    if slope <= FLAT_SLOPE:
        return "flat"
    return "unclear"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arrays", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--seeds", type=int, default=3, choices=range(1, len(BASELINE_VALIDATION_AUROC_BY_SEED) + 1))
    args = parser.parse_args()

    torch.set_num_threads(TORCH_THREADS)
    archive = np.load(ROOT / args.arrays, allow_pickle=True)
    data = {key: archive[key] for key in archive.files}
    positive_rows, negative_rows = train_pairs(data)
    validation = load_split(data, "val")
    runs = []
    for seed in range(args.seeds):
        order = nested_pair_order(len(positive_rows), seed)
        for fraction in FRACTIONS:
            started = time.time()
            sequences, labels, n_pairs = subset_arrays(data, positive_rows, negative_rows, order, fraction)
            model, best_epoch, _ = train_with_early_stopping("wide_12", seed, (sequences, labels), validation)
            score = auroc_shift_averaged(model, *validation)
            runs.append({"fraction": fraction, "seed": seed, "train_pairs": n_pairs, "best_epoch": best_epoch, "val_auroc_averaged": score})
            print(f"fraction {fraction} seed {seed}: {n_pairs} pairs, epochs {best_epoch}, validation shift-averaged {score:.4f} ({time.time() - started:.0f}s)", flush=True)
    full_pairs = len(positive_rows)
    pair_counts = [int(round(f * full_pairs)) for f in FRACTIONS] + [full_pairs]
    means = [float(np.mean([r["val_auroc_averaged"] for r in runs if r["fraction"] == f])) for f in FRACTIONS]
    means.append(float(np.mean(BASELINE_VALIDATION_AUROC_BY_SEED[:args.seeds])))
    slope = slope_per_doubling(pair_counts, means)
    result = {"runs": runs, "pair_counts": pair_counts, "mean_val_auroc": means, "slope_per_doubling": slope, "reading": classify_slope(slope)}
    (ROOT / "data" / "processed" / "v2" / f"learning_curve_wide_{args.name}.json").write_text(json.dumps(result, indent=2))
    for count, mean in zip(pair_counts, means):
        print(f"  {count:5d} pairs: mean validation AUROC {mean:.4f}")
    print(f"slope {slope:+.4f} per doubling of data: {result['reading']} (steep >= {STEEP_SLOPE}, flat <= {FLAT_SLOPE})")


if __name__ == "__main__":
    main()
