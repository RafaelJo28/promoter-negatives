"""Where along the window does a promoter differ from its matched negative? (decision support, docs/open_decisions.md D19)

Usage (Phase 2 venv): python scripts/analysis_signal_map.py --arrays data/processed/v2/train_arrays_D.npz --name D [--width 20 --stride 10 --ks 1 3]
Reads:  an arrays npz from scripts/dump_training_arrays.py (601-letter windows, start site at index 300)
Writes: data/processed/v2/signal_map_<name>.json
For every short stretch of the window (default 20 letters, every 10 letters) a logistic regression sees only the counts of 1-letter or
3-letter patterns inside that stretch (4 or 64 numbers). Its test AUROC shows how much a promoter can be told apart from its negative by that
stretch alone. The penalty is fixed (C = 1), no tuning, so the curve cannot be shaped by the choice of settings.
"""
import argparse
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "2")

import numpy as np  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from analysis_position_signal_ladder import kmer_counts_by_region  # noqa: E402

START_SITE_INDEX = 300


def load_full_windows(data, split):
    positives = data["positives"][data["positive_split"] == split]
    negatives = data["negatives"][data["negative_split"] == split]
    return np.concatenate([positives, negatives]), np.r_[np.ones(len(positives)), np.zeros(len(negatives))]


def stretch_auroc(windows, labels, first, last, k):
    features = {s: kmer_counts_by_region(windows[s][:, first:last], k, None) for s in windows}
    scaler = StandardScaler().fit(features["train"])
    model = LogisticRegression(C=1.0, max_iter=3000).fit(scaler.transform(features["train"]), labels["train"])
    return {s: float(roc_auc_score(labels[s], model.decision_function(scaler.transform(features[s])))) for s in ("val", "test")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arrays", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--width", type=int, default=20)
    ap.add_argument("--stride", type=int, default=10)
    ap.add_argument("--ks", type=int, nargs="+", default=[1, 3], help="pattern lengths to count; each must be at most --width")
    args = ap.parse_args()

    archive = np.load(ROOT / args.arrays, allow_pickle=True)
    data = {key: archive[key] for key in archive.files}
    windows, labels = {}, {}
    for split in ("train", "val", "test"):
        windows[split], labels[split] = load_full_windows(data, split)
    length = windows["train"].shape[1]
    rows = []
    for first in range(0, length - args.width + 1, args.stride):
        centre = first + args.width / 2 - START_SITE_INDEX
        row = {"first": first, "centre_relative_to_start_site": centre}
        for k in args.ks:
            scores = stretch_auroc(windows, labels, first, first + args.width, k)
            row[f"val_k{k}"], row[f"test_k{k}"] = scores["val"], scores["test"]
        rows.append(row)
        shown = "  ".join(f"{k}-mers test {row[f'test_k{k}']:.3f}" for k in args.ks)
        print(f"{args.name} letters {first:3d}-{first + args.width:3d} (centre {centre:+6.1f}): {shown}", flush=True)
    out = {"width": args.width, "stride": args.stride, "rows": rows}
    (ROOT / "data" / "processed" / "v2" / f"signal_map_{args.name}.json").write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
