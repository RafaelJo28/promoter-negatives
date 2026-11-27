"""Side-by-side summary of the signal maps of the four negative types (docs/autonomous_decisions.md A68 step 5).

Usage: python scripts/summarize_signal_maps.py
Reads:  data/processed/v2/signal_map_{D,C,HS,HF}.json (from scripts/analysis_signal_map.py)
Writes: data/processed/v2/signal_map_summary.json and prints a table.
Per negative type, using the test AUROC of the 3-letter-pattern logistic regression over each 20-letter stretch: the highest stretch and where it is (letters from the
start site), the mean over stretches within 50 letters of the start site, the mean over stretches more than 150 letters away, and the mean over all stretches.
"""
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
NEAR = 50
FAR = 150
NAMES = ("D", "C", "HS", "HF")


def summarize_rows(rows):
    centres = np.array([row["centre_relative_to_start_site"] for row in rows])
    scores = np.array([row["test_k3"] for row in rows])
    best = int(np.argmax(scores))
    return {"highest_stretch_auroc": float(scores[best]), "highest_stretch_centre": float(centres[best]),
            "mean_within_50_of_start": float(scores[np.abs(centres) <= NEAR].mean()),
            "mean_beyond_150_from_start": float(scores[np.abs(centres) > FAR].mean()),
            "mean_all_stretches": float(scores.mean())}


def main():
    folder = ROOT / "data" / "processed" / "v2"
    summary = {name: summarize_rows(json.loads((folder / f"signal_map_{name}.json").read_text())["rows"]) for name in NAMES}
    (folder / "signal_map_summary.json").write_text(json.dumps(summary, indent=2))
    print(f"{'type':5s} {'highest':>8s} {'at':>6s} {'within 50':>10s} {'beyond 150':>11s} {'all':>6s}")
    for name, row in summary.items():
        print(f"{name:5s} {row['highest_stretch_auroc']:8.3f} {row['highest_stretch_centre']:6.0f} {row['mean_within_50_of_start']:10.3f} "
              f"{row['mean_beyond_150_from_start']:11.3f} {row['mean_all_stretches']:6.3f}")


if __name__ == "__main__":
    main()
