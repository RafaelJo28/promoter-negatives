"""Dump real promoters and Recipe C negatives as compact base-index arrays for the Phase 2 mini run.

Run with the Phase 1 venv (.venv), because the loader needs pyfaidx and PyYAML.
Reads:  splits/human_split_v1.csv, data/raw/hg38.fa, data/processed/recipe_c_v1.csv
Writes: data/processed/explain_mini/sequences.npz
Letters are stored as 0=A 1=C 2=G 3=T. Windows containing anything else are rejected.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from recipes.windows import load_real_windows  # noqa: E402

OUT = ROOT / "data" / "processed" / "explain_mini"
LETTER_TO_INDEX = np.full(256, 255, dtype=np.uint8)
for index, letter in enumerate("ACGT"):
    LETTER_TO_INDEX[ord(letter)] = index


def encode_windows(seqs):
    joined = "".join(s.upper() for s in seqs).encode("ascii")
    encoded = LETTER_TO_INDEX[np.frombuffer(joined, dtype=np.uint8)]
    assert (encoded != 255).all(), "window contains a letter other than A, C, G, T"
    return encoded.reshape(len(seqs), -1)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    real = load_real_windows(ROOT)
    neg = pd.read_csv(ROOT / "data" / "processed" / "recipe_c_v1.csv", usecols=["neg_id", "source_promoter", "split", "seq"])
    assert (neg["seq"].str.len() == 601).all()

    positives = encode_windows(list(real["seq"]))
    negatives = encode_windows(list(neg["seq"]))
    np.savez_compressed(
        OUT / "sequences.npz",
        positives=positives,
        positive_name=real["epd_name"].to_numpy(),
        positive_split=real["split"].to_numpy(),
        positive_is_tata=real["is_tata"].to_numpy(),
        negatives=negatives,
        negative_name=neg["neg_id"].to_numpy(),
        negative_source=neg["source_promoter"].to_numpy(),
        negative_split=neg["split"].to_numpy(),
    )
    print("positives", positives.shape, "negatives", negatives.shape)
    print(real.groupby("split")["is_tata"].agg(["size", "sum"]))
    print(neg["split"].value_counts())


if __name__ == "__main__":
    main()
