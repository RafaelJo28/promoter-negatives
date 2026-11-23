"""Learning curve: how does test AUROC change with the amount of training data? (decision support, docs/open_decisions.md D19 option 1)

Usage (Phase 2 venv): python scripts/analysis_learning_curve.py --arrays data/processed/v2/train_arrays_D.npz --name D --seeds 3
Reads:  an arrays npz from scripts/dump_training_arrays.py
Writes: data/processed/v2/learning_curve_<name>.json and prints a table
Each run trains the tiny CNN on a random share (25, 50, 75 and 100%) of the training promoters, taking each chosen promoter together with its
negative so the classes stay balanced. Validation and test sets are always the full ones. Early stopping on validation AUROC (patience 4, at
most 40 epochs) lets small shares train until they stop improving, so less data is not confused with fewer training steps.
The tiny CNN is not the full-size model, so this is a lower bound on what more data could do for the full-size one.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "5")

import numpy as np  # noqa: E402
import torch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from explain.tiny_cnn import TinyPromoterCNN, auroc, train_epoch  # noqa: E402

FRACTIONS = (0.25, 0.5, 0.75, 1.0)
LEARNING_RATE = 2e-3
WEIGHT_DECAY = 1e-2
PATIENCE = 4
MAX_EPOCHS = 40


def split_arrays(data, split):
    positives = data["positives"][data["positive_split"] == split]
    negatives = data["negatives"][data["negative_split"] == split]
    x = np.concatenate([positives, negatives])
    y = np.r_[np.ones(len(positives)), np.zeros(len(negatives))].astype(np.float32)
    return x, y


def train_pairs(data):
    """(positive rows, negative rows) of the training promoters, in the same promoter order."""
    positive_rows = np.flatnonzero(data["positive_split"] == "train")
    negative_rows = np.flatnonzero(data["negative_split"] == "train")
    negative_by_source = {data["negative_source"][r]: r for r in negative_rows}
    paired_negatives = np.array([negative_by_source[data["positive_name"][r]] for r in positive_rows])
    return positive_rows, paired_negatives


def run_one(data, positive_rows, negative_rows, fraction, seed, x_val, y_val, x_test, y_test):
    rng = np.random.default_rng(seed)
    n_pairs = int(round(fraction * len(positive_rows)))
    chosen = np.sort(rng.choice(len(positive_rows), size=n_pairs, replace=False))
    x_train = np.concatenate([data["positives"][positive_rows[chosen]], data["negatives"][negative_rows[chosen]]])
    y_train = np.r_[np.ones(n_pairs), np.zeros(n_pairs)].astype(np.float32)

    torch.manual_seed(seed)
    model = TinyPromoterCNN()
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=WEIGHT_DECAY)
    best = {"val": -1.0, "epoch": 0, "state": None}
    for epoch in range(1, MAX_EPOCHS + 1):
        train_epoch(model, optimizer, x_train, y_train, rng)
        val = auroc(model, x_val, y_val)
        if val > best["val"]:
            best = {"val": val, "epoch": epoch, "state": {k: v.clone() for k, v in model.state_dict().items()}}
        if epoch - best["epoch"] >= PATIENCE:
            break
    model.load_state_dict(best["state"])
    return {"fraction": fraction, "seed": seed, "train_pairs": n_pairs, "best_epoch": best["epoch"],
            "train_auroc": auroc(model, x_train[::4], y_train[::4]), "val_auroc": best["val"],
            "test_auroc": auroc(model, x_test, y_test)}


def summarize(runs):
    rows = []
    for fraction in FRACTIONS:
        tests = np.array([r["test_auroc"] for r in runs if r["fraction"] == fraction])
        rows.append({"fraction": fraction, "train_pairs": next(r["train_pairs"] for r in runs if r["fraction"] == fraction),
                     "test_mean": float(tests.mean()), "test_sd": float(tests.std(ddof=1)) if len(tests) > 1 else 0.0, "n_runs": len(tests)})
    return rows


def doublings_to_reach(rows, target):
    """Rough straight-line extrapolation of test AUROC against log2(training pairs). None when the curve is flat or falling."""
    x = np.log2([r["train_pairs"] for r in rows])
    y = np.array([r["test_mean"] for r in rows])
    slope = float(np.polyfit(x, y, 1)[0])
    if slope <= 0:
        return slope, None
    return slope, float((target - y[-1]) / slope)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arrays", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--seeds", type=int, default=3)
    args = ap.parse_args()

    torch.set_num_threads(5)
    data = np.load(ROOT / args.arrays, allow_pickle=True)
    positive_rows, negative_rows = train_pairs(data)
    x_val, y_val = split_arrays(data, "val")
    x_test, y_test = split_arrays(data, "test")
    runs = []
    for fraction in FRACTIONS:
        for seed in range(args.seeds):
            started = time.time()
            run = run_one(data, positive_rows, negative_rows, fraction, seed, x_val, y_val, x_test, y_test)
            runs.append(run)
            print(f"{args.name} {int(fraction * 100):3d}% seed {seed}: pairs {run['train_pairs']} epochs {run['best_epoch']} "
                  f"val {run['val_auroc']:.3f} test {run['test_auroc']:.3f} ({time.time() - started:.0f}s)", flush=True)
    rows = summarize(runs)
    slope, doublings = doublings_to_reach(rows, 0.80)
    print(f"\n{args.name}: test AUROC by share of training data")
    for row in rows:
        print(f"  {int(row['fraction'] * 100):3d}%  {row['train_pairs']:5d} pairs  {row['test_mean']:.3f} +/- {row['test_sd']:.3f}  ({row['n_runs']} runs)")
    print(f"  slope {slope:+.3f} AUROC per doubling; doublings of the training data needed to reach 0.80 on a straight line: {doublings}")
    out = {"name": args.name, "settings": {"patience": PATIENCE, "max_epochs": MAX_EPOCHS, "learning_rate": LEARNING_RATE},
           "runs": runs, "summary": rows, "slope_per_doubling": slope, "doublings_to_0.80": doublings}
    (ROOT / "data" / "processed" / "v2" / f"learning_curve_{args.name}.json").write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
