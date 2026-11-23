"""Train the tiny Phase 2 CNN, either on the true labels or on shuffled labels (null model).

Usage (Phase 2 venv): python scripts/explain_train_mini.py --mode real --max-epochs 20
                      python scripts/explain_train_mini.py --mode null --epochs 8
                      python scripts/explain_train_mini.py --mode real --arrays data/processed/v2/train_arrays_D.npz \
                             --out-dir data/processed/v2/pilot_tiny_D     (CPU preview of feasibility check 2 on Recipe D v2)
Reads:  data/processed/explain_mini/sequences.npz, or the npz named by --arrays (keys positives, positive_split, negatives,
        negative_split, as written by scripts/dump_training_arrays.py)
Writes: <out-dir>/model_<mode>.pt, train_<mode>.json (default out-dir data/processed/explain_mini)
real: the epoch with the best validation AUROC is kept.
null: train labels are shuffled once; training runs for a fixed number of epochs and the
      final weights are kept, because validation labels carry no signal to select on.
Fitting uses the train split only. The test split is scored once at the end.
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

OUT = ROOT / "data" / "processed" / "explain_mini"
SEED = 7
LEARNING_RATE = 2e-3
PATIENCE = 3


def load_split(data, split):
    pos = data["positives"][data["positive_split"] == split]
    neg = data["negatives"][data["negative_split"] == split]
    x = np.concatenate([pos, neg])
    y = np.r_[np.ones(len(pos)), np.zeros(len(neg))].astype(np.float32)
    return x, y


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["real", "null"], required=True)
    parser.add_argument("--max-epochs", type=int, default=20)
    parser.add_argument("--epochs", type=int, default=None, help="null mode: fixed epoch count")
    parser.add_argument("--limit-per-class", type=int, default=None)
    parser.add_argument("--arrays", default=str(OUT / "sequences.npz"))
    parser.add_argument("--out-dir", default=str(OUT))
    args = parser.parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    torch.set_num_threads(5)
    torch.manual_seed(SEED)
    rng = np.random.default_rng(SEED)
    data = np.load(args.arrays, allow_pickle=True)
    x_train, y_train = load_split(data, "train")
    x_val, y_val = load_split(data, "val")
    x_test, y_test = load_split(data, "test")
    if args.limit_per_class:
        half = len(x_train) // 2
        keep = np.r_[np.arange(args.limit_per_class), half + np.arange(args.limit_per_class)]
        x_train, y_train = x_train[keep], y_train[keep]

    fit_labels = y_train
    if args.mode == "null":
        fit_labels = rng.permutation(y_train)
        assert args.epochs, "null mode needs --epochs"

    model = TinyPromoterCNN()
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=1e-2)
    history = []
    best = {"val_auroc": -1.0, "epoch": 0, "state": None}
    max_epochs = args.epochs if args.mode == "null" else args.max_epochs
    for epoch in range(1, max_epochs + 1):
        started = time.time()
        loss = train_epoch(model, optimizer, x_train, fit_labels, rng)
        row = {
            "epoch": epoch,
            "loss": round(loss, 4),
            "train_auroc_true_labels": round(auroc(model, x_train[::4], y_train[::4]), 4),
            "val_auroc_true_labels": round(auroc(model, x_val, y_val), 4),
            "seconds": round(time.time() - started, 1),
        }
        history.append(row)
        print(row, flush=True)
        if args.mode == "real" and row["val_auroc_true_labels"] > best["val_auroc"]:
            best = {"val_auroc": row["val_auroc_true_labels"], "epoch": epoch,
                    "state": {k: v.clone() for k, v in model.state_dict().items()}}
        if args.mode == "real" and epoch - best["epoch"] >= PATIENCE:
            break

    if args.mode == "real":
        model.load_state_dict(best["state"])
    result = {
        "mode": args.mode,
        "kept_epoch": best["epoch"] if args.mode == "real" else max_epochs,
        "n_train": int(len(x_train)),
        "train_auroc_true_labels": round(auroc(model, x_train[::4], y_train[::4]), 4),
        "val_auroc": round(auroc(model, x_val, y_val), 4),
        "test_auroc": round(auroc(model, x_test, y_test), 4),
        "history": history,
    }
    torch.save(model.state_dict(), out_dir / f"model_{args.mode}.pt")
    (out_dir / f"train_{args.mode}.json").write_text(json.dumps(result, indent=2))
    print({k: v for k, v in result.items() if k != "history"})


if __name__ == "__main__":
    main()
