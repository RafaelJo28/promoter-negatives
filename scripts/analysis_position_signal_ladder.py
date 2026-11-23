"""Where does the position-aware signal come from, and is it an unmatched composition leak? (decision support, docs/open_decisions.md D19)

Usage (Phase 2 venv): python scripts/analysis_position_signal_ladder.py --arrays data/processed/v2/train_arrays_D.npz --name D
Reads:  an arrays npz from scripts/dump_training_arrays.py
Writes: data/processed/v2/position_signal_ladder_<name>.json and prints a table
Every row is a plain logistic regression on the centre 561 letters of each window (standardised features, L2 penalty chosen on validation AUROC
from a fixed list, test AUROC read afterwards). Rows go from "nothing the matching left free" up to "4-letter patterns counted in each region":
  - rows 1 to 3 are controls: the matching target alone, position-blind patterns, and a label-shuffled run (must give about 0.5);
  - the other rows count 1-, 2-, 3- or 4-letter patterns in regions of the window, with or without telling the strands apart;
  - region ablations train on one region only, or on every region except one.
A paired bootstrap over test pairs gives the standard error of each test AUROC.
"""
import argparse
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "2")

import numpy as np  # noqa: E402
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CROP_START = 20
CROP_LENGTH = 561
PENALTY_STRENGTHS = [0.001, 0.003, 0.01, 0.03, 0.1]
BOOTSTRAPS = 500


def load_split(data, split):
    positives = data["positives"][data["positive_split"] == split]
    negatives = data["negatives"][data["negative_split"] == split]
    windows = np.concatenate([positives, negatives])[:, CROP_START:CROP_START + CROP_LENGTH]
    return windows, np.r_[np.ones(len(positives)), np.zeros(len(negatives))]


def canonical_kmer_map(k):
    """For each k-mer id, the id of the smaller of itself and its reverse complement, compressed to 0..n_canonical-1."""
    ids = np.arange(4 ** k)
    reverse = np.zeros_like(ids)
    for position in range(k):
        digit = (ids // 4 ** (k - 1 - position)) % 4
        reverse += (3 - digit) * 4 ** position
    smaller = np.minimum(ids, reverse)
    _, compressed = np.unique(smaller, return_inverse=True)
    return compressed


def kmer_counts_by_region(windows, k, region_width, canonical=False, chunk=1500):
    """float32 (n, regions * kmers): overlapping k-mers counted in the region holding their first letter. Whole-window if region_width is None."""
    length = windows.shape[1]
    width = region_width or length
    regions = length // width if region_width else 1
    usable = regions * width
    kmer_ids = np.zeros((len(windows), usable - k + 1), dtype=np.int32)
    for offset in range(k):
        kmer_ids = kmer_ids * 4 + windows[:, offset:offset + usable - k + 1]
    n_kmers = 4 ** k
    if canonical:
        compressed = canonical_kmer_map(k)
        kmer_ids = compressed[kmer_ids]
        n_kmers = int(compressed.max()) + 1
    region_of_start = np.arange(kmer_ids.shape[1]) // width
    out = np.zeros((len(windows), regions * n_kmers), dtype=np.float32)
    for first in range(0, len(windows), chunk):
        block = kmer_ids[first:first + chunk]
        cell = region_of_start[None, :] * n_kmers + block
        flat = (np.arange(len(block))[:, None] * regions * n_kmers + cell).ravel()
        out[first:first + chunk] = np.bincount(flat, minlength=len(block) * regions * n_kmers).reshape(len(block), -1)
    return out


def fit_by_validation(train_x, train_y, val_x, val_y, test_x, test_y):
    scaler = StandardScaler().fit(train_x)
    train_x, val_x, test_x = scaler.transform(train_x), scaler.transform(val_x), scaler.transform(test_x)
    best = None
    for strength in PENALTY_STRENGTHS:
        model = LogisticRegression(C=strength, max_iter=3000).fit(train_x, train_y)
        score = roc_auc_score(val_y, model.decision_function(val_x))
        if best is None or score > best["val"]:
            best = {"val": float(score), "C": strength, "model": model}
    test_scores = best["model"].decision_function(test_x)
    return {"val": best["val"], "C": best["C"], "test": float(roc_auc_score(test_y, test_scores))}, test_scores


def bootstrap_standard_error(test_y, test_scores, seed=0):
    """Resample test promoters with their partners (rows i and i + n_pairs are one pair)."""
    rng = np.random.default_rng(seed)
    n_pairs = len(test_y) // 2
    estimates = []
    for _ in range(BOOTSTRAPS):
        picked = rng.integers(0, n_pairs, n_pairs)
        rows = np.r_[picked, picked + n_pairs]
        estimates.append(roc_auc_score(test_y[rows], test_scores[rows]))
    return float(np.std(estimates, ddof=1))


def feature_sets(region_widths):
    """{row name: (function windows -> features, description)} in print order."""
    sets = {}
    sets["whole window: GC fraction only"] = lambda w: kmer_counts_by_region(w, 1, None)[:, [1, 2]].sum(axis=1, keepdims=True)
    sets["whole window: 1- and 2-letter patterns"] = lambda w: np.hstack([kmer_counts_by_region(w, 1, None), kmer_counts_by_region(w, 2, None)])
    for k in (3, 4, 5):
        sets[f"whole window: {k}-letter patterns (no position)"] = lambda w, k=k: kmer_counts_by_region(w, k, None)
    for width in region_widths:
        for k in (1, 2, 3, 4):
            if k == 4 and width == 50:
                continue
            sets[f"{k}-letter patterns in regions of {width}"] = lambda w, k=k, width=width: kmer_counts_by_region(w, k, width)
    sets["4-letter patterns in regions of 100, strands merged"] = lambda w: kmer_counts_by_region(w, 4, 100, canonical=True)
    sets["2-letter patterns in regions of 50, strands merged"] = lambda w: kmer_counts_by_region(w, 2, 50, canonical=True)
    return sets


def run_row(features, labels, name):
    result, test_scores = fit_by_validation(features["train"], labels["train"], features["val"], labels["val"], features["test"], labels["test"])
    result["test_se"] = bootstrap_standard_error(labels["test"], test_scores)
    result["n_features"] = int(features["train"].shape[1])
    print(f"{name:58s} {result['n_features']:5d}  val {result['val']:.3f}  test {result['test']:.3f} +/- {result['test_se']:.3f}  (C={result['C']})", flush=True)
    return result


def ablation_rows(windows, labels, region_width=100, k=4):
    """Train on one region only, or on every region except one. Features are the k-mer counts in regions of region_width."""
    full = {s: kmer_counts_by_region(windows[s], k, region_width) for s in windows}
    n_regions = full["train"].shape[1] // 4 ** k
    columns = np.arange(full["train"].shape[1]).reshape(n_regions, 4 ** k)
    rows = {}
    for region in range(n_regions):
        only = columns[region]
        rest = np.delete(columns, region, axis=0).ravel()
        for label, picked in ((f"only region {region + 1}", only), (f"all but region {region + 1}", rest)):
            features = {s: full[s][:, picked] for s in full}
            rows[f"{k}-letter patterns, regions of {region_width}: {label}"] = run_row(features, labels, f"{k}-mers/{region_width}: {label}")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arrays", required=True)
    ap.add_argument("--name", required=True)
    args = ap.parse_args()

    archive = np.load(ROOT / args.arrays, allow_pickle=True)
    data = {key: archive[key] for key in archive.files}
    windows, labels = {}, {}
    for split in ("train", "val", "test"):
        windows[split], labels[split] = load_split(data, split)
    results = {}
    for name, build in feature_sets([50, 100]).items():
        features = {s: build(windows[s]) for s in windows}
        results[name] = run_row(features, labels, name)

    shuffled_labels = dict(labels)
    shuffled_labels["train"] = np.random.default_rng(0).permutation(labels["train"])
    features = {s: kmer_counts_by_region(windows[s], 4, 100) for s in windows}
    results["control: 4-letter patterns in regions of 100, training labels shuffled"] = run_row(
        features, shuffled_labels, "control: training labels shuffled")
    results.update(ablation_rows(windows, labels))
    (ROOT / "data" / "processed" / "v2" / f"position_signal_ladder_{args.name}.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
