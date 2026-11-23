"""Does telling the CNN where along the window a pattern occurs raise Recipe D's test AUROC? (decision support, docs/open_decisions.md D19)

Usage (Phase 2 venv): python scripts/analysis_position_cnn.py --arrays data/processed/v2/train_arrays_D.npz --name D [--architecture tiny|shallow] [--bins 1 6 12] [--seeds 3]
Reads:  an arrays npz from scripts/dump_training_arrays.py
Writes: data/processed/v2/position_cnn_<architecture>_<name>.json and prints a table
The tiny CNN is trained with position_bins = 1 (pool over the whole window, as in every run so far) and with several bins (pool inside each
equal region of the window). Same training recipe as the earlier tiny-CNN runs: AdamW, random 561-letter crops, early stopping on validation
AUROC (patience 4, at most 40 epochs). Choose by validation AUROC and read the test AUROC afterwards.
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

from explain.tiny_cnn import ShallowPositionalCNN, TinyPromoterCNN, auroc, train_epoch  # noqa: E402

LEARNING_RATE = 2e-3
WEIGHT_DECAY = 1e-2
PATIENCE = 4
MAX_EPOCHS = 40


def load_split(data, split):
    positives = data["positives"][data["positive_split"] == split]
    negatives = data["negatives"][data["negative_split"] == split]
    return np.concatenate([positives, negatives]), np.r_[np.ones(len(positives)), np.zeros(len(negatives))].astype(np.float32)


def build_model(architecture, bins):
    return ShallowPositionalCNN(position_bins=bins) if architecture == "shallow" else TinyPromoterCNN(position_bins=bins)


def run_one(architecture, bins, seed, train, val, test):
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    model = build_model(architecture, bins)
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=WEIGHT_DECAY)
    best = {"val": -1.0, "epoch": 0, "state": None}
    for epoch in range(1, MAX_EPOCHS + 1):
        train_epoch(model, optimizer, train[0], train[1], rng)
        score = auroc(model, *val)
        if score > best["val"]:
            best = {"val": score, "epoch": epoch, "state": {key: value.clone() for key, value in model.state_dict().items()}}
        if epoch - best["epoch"] >= PATIENCE:
            break
    model.load_state_dict(best["state"])
    return {"best_epoch": best["epoch"], "val_auroc": best["val"], "test_auroc": auroc(model, *test)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arrays", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--bins", type=int, nargs="+", default=[1, 6, 12])
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--architecture", choices=["tiny", "shallow"], default="tiny")
    args = ap.parse_args()

    torch.set_num_threads(5)
    archive = np.load(ROOT / args.arrays, allow_pickle=True)
    data = {key: archive[key] for key in archive.files}
    train, val, test = (load_split(data, s) for s in ("train", "val", "test"))
    runs = []
    for bins in args.bins:
        for seed in range(args.seeds):
            started = time.time()
            result = run_one(args.architecture, bins, seed, train, val, test)
            runs.append({"bins": bins, "seed": seed, **result})
            print(f"{args.name} {args.architecture} bins={bins} seed {seed}: epochs {result['best_epoch']}, val {result['val_auroc']:.3f}, "
                  f"test {result['test_auroc']:.3f} ({time.time() - started:.0f}s)", flush=True)
    summary = []
    print(f"\nRecipe {args.name}, tiny CNN: AUROC by number of position bins")
    for bins in args.bins:
        chosen = [r for r in runs if r["bins"] == bins]
        row = {"bins": bins, "val_mean": float(np.mean([r["val_auroc"] for r in chosen])),
               "test_mean": float(np.mean([r["test_auroc"] for r in chosen])),
               "test_sd": float(np.std([r["test_auroc"] for r in chosen], ddof=1)) if len(chosen) > 1 else 0.0}
        summary.append(row)
        print(f"  bins={bins:2d}: val {row['val_mean']:.3f}  test {row['test_mean']:.3f} +/- {row['test_sd']:.3f}")
    (ROOT / "data" / "processed" / "v2" / f"position_cnn_{args.architecture}_{args.name}.json").write_text(json.dumps({"runs": runs, "summary": summary}, indent=2))


if __name__ == "__main__":
    main()
