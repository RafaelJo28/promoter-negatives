"""Which two letters at the start site separate promoters from their negatives? (decision support, docs/open_decisions.md D19)

Usage (Phase 2 venv): python scripts/analysis_start_site_dinucleotide.py --arrays data/processed/v2/train_arrays_D.npz --name D
Reads:  an arrays npz from scripts/dump_training_arrays.py (601-letter windows, start site at index 300)
Prints: how often each of the 16 letter pairs sits at letters 299 and 300 (the two letters either side of the start boundary) in real promoters
        and in their negatives, test set only, and the test AUROC of the single most promoter-like pair.
"""
import argparse
import sys
from itertools import product
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

LETTERS = "ACGT"
FIRST_LETTER_INDEX = 299


def pair_codes(windows):
    return windows[:, FIRST_LETTER_INDEX].astype(int) * 4 + windows[:, FIRST_LETTER_INDEX + 1].astype(int)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arrays", required=True)
    ap.add_argument("--name", required=True)
    args = ap.parse_args()

    archive = np.load(ROOT / args.arrays, allow_pickle=True)
    data = {key: archive[key] for key in archive.files}
    real = pair_codes(data["positives"][data["positive_split"] == "test"])
    other = pair_codes(data["negatives"][data["negative_split"] == "test"])
    print(f"Recipe {args.name}, test set: letters {FIRST_LETTER_INDEX} and {FIRST_LETTER_INDEX + 1} (index 300 is the first letter after the start boundary)")
    print("pair   real promoters   negatives   ratio   AUROC if the score is 'is this pair'")
    rows = []
    for code, pair in enumerate("".join(p) for p in product(LETTERS, repeat=2)):
        real_share, other_share = (real == code).mean(), (other == code).mean()
        auroc = roc_auc_score(np.r_[np.ones(len(real)), np.zeros(len(other))], np.r_[real == code, other == code])
        rows.append((real_share / max(other_share, 1e-9), pair, real_share, other_share, auroc))
    for ratio, pair, real_share, other_share, auroc in sorted(rows, reverse=True):
        print(f"{pair}     {real_share:7.1%}        {other_share:7.1%}    {ratio:5.2f}   {auroc:.3f}")


if __name__ == "__main__":
    main()
