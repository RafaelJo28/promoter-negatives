"""Dump real promoters and one negative set as base-index arrays for CNN training.

Usage: python scripts/dump_training_arrays.py --neg data/processed/recipe_c_v1.csv --out data/processed/train_arrays_C.npz
       python scripts/dump_training_arrays.py --neg data/processed/recipe_d_v1.csv --class1-csv data/processed/recipe_c_v1.csv \
              --out data/processed/train_arrays_F.npz        (fingerprint test: C as class 1, D as class 0)
       python scripts/dump_training_arrays.py --neg data/processed/recipe_c_v1.csv --only-promoters-of data/processed/recipe_d_v2_tier2.csv \
              --out data/processed/v2/train_arrays_C.npz     (Recipe C cut down to the promoters that have a Recipe D v2 partner)
Reads:  splits/human_split_v1.csv, hg38, the negative CSV (columns neg_id, source_promoter, split, seq)
Writes: the npz named by --out. Only promoters that have a negative are kept, so both classes cover the same promoters.
With --class1-csv, that negative set replaces the real promoters as class 1 and no promoter sequence is involved.
Run with the Phase 1 venv (.venv), because the loader needs pyfaidx and PyYAML.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.data import encode_windows  # noqa: E402
from recipes.windows import load_real_windows  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--neg", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--class1-csv", default=None)
    ap.add_argument("--only-promoters-of", default=None,
                    help="CSV with a source_promoter column (a Recipe D build): keep only those promoters in --neg")
    args = ap.parse_args()

    neg = pd.read_csv(ROOT / args.neg, usecols=["neg_id", "source_promoter", "split", "seq"])
    assert (neg["seq"].str.len() == 601).all()
    if args.only_promoters_of:
        covered = set(pd.read_csv(ROOT / args.only_promoters_of, usecols=["source_promoter"])["source_promoter"])
        neg = neg[neg["source_promoter"].isin(covered)]
    if args.class1_csv:
        class1 = pd.read_csv(ROOT / args.class1_csv, usecols=["neg_id", "source_promoter", "split", "seq"])
        class1 = class1[class1["source_promoter"].isin(neg["source_promoter"])]
        real = pd.DataFrame({"epd_name": class1["neg_id"], "split": class1["split"], "seq": class1["seq"],
                             "is_tata": False})
    else:
        real = load_real_windows(ROOT)
        real = real[real["epd_name"].isin(neg["source_promoter"])]

    np.savez_compressed(
        ROOT / args.out,
        positives=encode_windows(list(real["seq"])),
        positive_name=real["epd_name"].to_numpy(),
        positive_split=real["split"].to_numpy(),
        positive_is_tata=real["is_tata"].to_numpy(),
        negatives=encode_windows(list(neg["seq"])),
        negative_name=neg["neg_id"].to_numpy(),
        negative_source=neg["source_promoter"].to_numpy(),
        negative_split=neg["split"].to_numpy(),
    )
    print(f"positives {len(real)}   negatives {len(neg)}   wrote {args.out}")


if __name__ == "__main__":
    main()
