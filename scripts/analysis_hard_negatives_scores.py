"""Score the Recipe D validation and test windows with a trained CNN (step 1 of the hard-negatives check, docs/open_decisions.md D19 option A).

Usage (Phase 2 venv): python scripts/analysis_hard_negatives_scores.py [--run data/processed/v2/pilot_promotercnn/D_seed201]
Reads:  the run's model.pt and data/processed/v2/train_arrays_D.npz
Writes: data/processed/v2/hard_negatives_scores.csv  (name, kind, split, source_promoter, logit)
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.cnn import PromoterCNN  # noqa: E402
from models.train import predict_logits  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="data/processed/v2/pilot_promotercnn/D_seed201")
    args = ap.parse_args()

    model = PromoterCNN()
    model.load_state_dict(torch.load(ROOT / args.run / "model.pt", map_location="cpu"))
    model.eval()
    archive = np.load(ROOT / "data" / "processed" / "v2" / "train_arrays_D.npz", allow_pickle=True)
    data = {key: archive[key] for key in archive.files}
    frames = []
    for kind, bases, names, splits, sources in (
            ("positive", data["positives"], data["positive_name"], data["positive_split"], data["positive_name"]),
            ("negative", data["negatives"], data["negative_name"], data["negative_split"], data["negative_source"])):
        held_out = splits != "train"
        logits = predict_logits(model, bases[held_out], "cpu")
        frames.append(pd.DataFrame({"name": names[held_out], "kind": kind, "split": splits[held_out],
                                    "source_promoter": sources[held_out], "logit": logits}))
    table = pd.concat(frames, ignore_index=True)
    table.to_csv(ROOT / "data" / "processed" / "v2" / "hard_negatives_scores.csv", index=False)
    print(table.groupby("kind")["logit"].describe().round(2).to_string())


if __name__ == "__main__":
    main()
