"""Does giving each training promoter several natural matches (negatives) raise Recipe D's test AUROC? (decision support, D19)

Usage (Phase 2 venv): python scripts/analysis_extra_negatives.py [--ks 1 2 3 5] [--seeds 2]
Reads:  data/processed/v2/train_arrays_D.npz, data/processed/recipe_d_v2_extra_pass<N>.csv (from scripts/make_recipe_d_v2_extra.py)
Writes: data/processed/v2/extra_negatives_result.json and prints a table
For k negatives per training promoter, the training set holds every training promoter with its original partner plus up to k-1 extra matches,
and the loss gives each real promoter the weight (negatives / promoters) so the classes stay balanced. Validation and test sets are the original
one-to-one sets in every run, so scores are comparable. The tiny CNN stops on validation AUROC (patience 4, at most 40 epochs). Pick the best k
by validation AUROC, and read the test AUROC only afterwards.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "5")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from explain.tiny_cnn import TinyPromoterCNN, auroc, train_epoch  # noqa: E402
from models.data import encode_windows  # noqa: E402

LEARNING_RATE = 2e-3
WEIGHT_DECAY = 1e-2
PATIENCE = 4
MAX_EPOCHS = 40
PROCESSED = ROOT / "data" / "processed"


def load_split(data, split):
    positives = data["positives"][data["positive_split"] == split]
    negatives = data["negatives"][data["negative_split"] == split]
    return np.concatenate([positives, negatives]), np.r_[np.ones(len(positives)), np.zeros(len(negatives))].astype(np.float32)


def load_extra_negatives(n_passes):
    """{promoter name: [encoded extra windows, one per pass that found a match]}"""
    extra = {}
    for pass_number in range(1, n_passes + 1):
        table = pd.read_csv(PROCESSED / f"recipe_d_v2_extra_pass{pass_number}.csv", usecols=["source_promoter", "seq"])
        encoded = encode_windows(list(table["seq"]))
        for name, window in zip(table["source_promoter"], encoded):
            extra.setdefault(name, []).append(window)
    return extra


def training_set(data, extra, k):
    positive_rows = np.flatnonzero(data["positive_split"] == "train")
    negative_rows = np.flatnonzero(data["negative_split"] == "train")
    base_negative = {data["negative_source"][r]: data["negatives"][r] for r in negative_rows}
    positives, negatives = [], []
    for r in positive_rows:
        name = data["positive_name"][r]
        positives.append(data["positives"][r])
        negatives.append(base_negative[name])
        negatives.extend(extra.get(name, [])[:k - 1])
    x = np.concatenate([np.array(positives), np.array(negatives)])
    y = np.r_[np.ones(len(positives)), np.zeros(len(negatives))].astype(np.float32)
    return x, y, len(negatives) / len(positives)


def run_one(x_train, y_train, pos_weight, seed, x_val, y_val, x_test, y_test):
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    model = TinyPromoterCNN()
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=WEIGHT_DECAY)
    best = {"val": -1.0, "epoch": 0, "state": None}
    for epoch in range(1, MAX_EPOCHS + 1):
        train_epoch(model, optimizer, x_train, y_train, rng, pos_weight=pos_weight)
        val = auroc(model, x_val, y_val)
        if val > best["val"]:
            best = {"val": val, "epoch": epoch, "state": {key: value.clone() for key, value in model.state_dict().items()}}
        if epoch - best["epoch"] >= PATIENCE:
            break
    model.load_state_dict(best["state"])
    return {"best_epoch": best["epoch"], "val_auroc": best["val"], "test_auroc": auroc(model, x_test, y_test)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ks", type=int, nargs="+", default=[1, 2, 3, 5])
    ap.add_argument("--seeds", type=int, default=2)
    args = ap.parse_args()

    torch.set_num_threads(5)
    archive = np.load(PROCESSED / "v2" / "train_arrays_D.npz", allow_pickle=True)
    data = {key: archive[key] for key in archive.files}  # an npz file re-reads an array on every access, so load each once
    extra = load_extra_negatives(max(args.ks) - 1)
    x_val, y_val = load_split(data, "val")
    x_test, y_test = load_split(data, "test")
    runs = []
    for k in args.ks:
        x_train, y_train, pos_weight = training_set(data, extra, k)
        for seed in range(args.seeds):
            started = time.time()
            result = run_one(x_train, y_train, pos_weight, seed, x_val, y_val, x_test, y_test)
            runs.append({"k": k, "seed": seed, "negatives_per_promoter": pos_weight, **result})
            print(f"k={k} seed {seed}: {int((y_train == 0).sum())} negatives ({pos_weight:.2f} per promoter), epochs {result['best_epoch']}, "
                  f"val {result['val_auroc']:.3f}, test {result['test_auroc']:.3f} ({time.time() - started:.0f}s)", flush=True)
    summary = []
    print("\nRecipe D, tiny CNN: AUROC by negatives per training promoter")
    for k in args.ks:
        chosen = [r for r in runs if r["k"] == k]
        row = {"k": k, "negatives_per_promoter": float(np.mean([r["negatives_per_promoter"] for r in chosen])),
               "val_mean": float(np.mean([r["val_auroc"] for r in chosen])), "test_mean": float(np.mean([r["test_auroc"] for r in chosen])),
               "test_sd": float(np.std([r["test_auroc"] for r in chosen], ddof=1)) if len(chosen) > 1 else 0.0}
        summary.append(row)
        print(f"  k={k}: {row['negatives_per_promoter']:.2f} per promoter  val {row['val_mean']:.3f}  test {row['test_mean']:.3f} +/- {row['test_sd']:.3f}")
    (PROCESSED / "v2" / "extra_negatives_result.json").write_text(json.dumps({"runs": runs, "summary": summary}, indent=2))


if __name__ == "__main__":
    main()
