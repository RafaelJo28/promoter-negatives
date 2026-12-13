"""Stand-in training arrays for the runner experiments, built only from files that are tracked in the repository.

Real promoters (data/processed/epd_human_positives.csv) against their Recipe C negatives (data/processed/recipe_c_v1.csv), a random
subset of promoters with the size of the study set (9,174 by default), keeping the split column of splits/human_split_v1.csv.
Writes <out>/train_arrays_C.npz with the same keys and shapes as the study's arrays, so `distsys.experiments --arrays <out>` runs on it.

This is NOT the study's training set (Recipe C there is cut down to the promoters that have a Recipe D partner). It has the same
network, the same data size and real DNA, so job times and failure behaviour are realistic. Runner experiments report this openly.
The two CSVs are Git LFS files: run `git lfs pull --include="data/processed/epd_human_positives.csv,data/processed/recipe_c_v1.csv"` first.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.data import encode_windows  # noqa: E402


def build(positives_csv, negatives_csv, split_csv, out_file, pairs=9174, seed=0):
    split = pd.read_csv(split_csv, usecols=["epd_name", "split"])
    positives = pd.read_csv(positives_csv, usecols=["epd_name", "seq"]).merge(split, on="epd_name")
    negatives = pd.read_csv(negatives_csv, usecols=["neg_id", "source_promoter", "split", "seq"])
    keep = sorted(set(positives["epd_name"]) & set(negatives["source_promoter"]))
    chosen = set(np.random.default_rng(seed).choice(keep, size=min(pairs, len(keep)), replace=False))
    positives = positives[positives["epd_name"].isin(chosen)].sort_values("epd_name")
    negatives = negatives[negatives["source_promoter"].isin(chosen)].sort_values("source_promoter")
    assert (positives["seq"].str.len() == 601).all() and (negatives["seq"].str.len() == 601).all()
    assert list(positives["epd_name"]) == list(negatives["source_promoter"]), "every chosen promoter must have exactly one negative"
    assert (positives["split"].to_numpy() == negatives["split"].to_numpy()).all(), "a pair must sit in one split"
    np.savez_compressed(out_file, positives=encode_windows(list(positives["seq"])), positive_name=positives["epd_name"].to_numpy(),
                        positive_split=positives["split"].to_numpy(), negatives=encode_windows(list(negatives["seq"])),
                        negative_name=negatives["neg_id"].to_numpy(), negative_source=negatives["source_promoter"].to_numpy(),
                        negative_split=negatives["split"].to_numpy())
    counts = positives["split"].value_counts().to_dict()
    print(f"pairs {len(positives)}  per split {counts}  wrote {out_file}")
    return counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, help="folder; train_arrays_C.npz is written inside")
    parser.add_argument("--pairs", type=int, default=9174)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    build(ROOT / "data/processed/epd_human_positives.csv", ROOT / "data/processed/recipe_c_v1.csv", ROOT / "splits/human_split_v1.csv",
          out / "train_arrays_C.npz", args.pairs, args.seed)


if __name__ == "__main__":
    main()
