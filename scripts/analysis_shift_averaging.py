"""Step a of budget candidate 3: does averaging the predictions over all training crop shifts raise validation AUROC? (docs/autonomous_decisions.md A60)

Usage (Phase 2 venv): python scripts/analysis_shift_averaging.py --arrays data/processed/v2/train_arrays_D.npz --name D [--variant wide_12] [--seeds 3]
Reads:  an arrays npz from scripts/dump_training_arrays.py
Writes: data/processed/v2/shift_averaging_selection_<name>.json and prints one line per seed and the decision

The same trained model is scored on the validation split twice, on the centred crop and on the average over all 41 shifts. The test split is never
scored here: the decision uses validation only, as declared in A60 before this ran.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from analysis_position_cnn import VARIANTS, load_split  # noqa: E402
from cv_position_cnn import TORCH_THREADS, train_with_early_stopping  # noqa: E402
from explain.tiny_cnn import auroc_shift_averaged  # noqa: E402

ADOPT_MIN_MEAN_GAIN = 0.005


def decide_adoption(centred_scores, averaged_scores):
    """Adopt only if averaging wins for every seed and the mean gain is at least ADOPT_MIN_MEAN_GAIN."""
    gains = [averaged - centred for centred, averaged in zip(centred_scores, averaged_scores)]
    mean_gain = float(np.mean(gains))
    return {"gains": gains, "mean_gain": mean_gain, "adopt": bool(all(gain > 0 for gain in gains) and mean_gain >= ADOPT_MIN_MEAN_GAIN)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arrays", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--variant", default="wide_12", choices=sorted(VARIANTS))
    parser.add_argument("--seeds", type=int, default=3)
    args = parser.parse_args()

    torch.set_num_threads(TORCH_THREADS)
    archive = np.load(ROOT / args.arrays, allow_pickle=True)
    data = {key: archive[key] for key in archive.files}
    train = load_split(data, "train")
    validation = load_split(data, "val")
    runs = []
    for seed in range(args.seeds):
        started = time.time()
        model, best_epoch, centred_validation_auroc = train_with_early_stopping(args.variant, seed, train, validation)
        averaged_validation_auroc = auroc_shift_averaged(model, *validation)
        runs.append({"seed": seed, "best_epoch": best_epoch, "val_auroc_centred": centred_validation_auroc, "val_auroc_averaged": averaged_validation_auroc})
        print(f"seed {seed}: epochs {best_epoch}, validation centred {centred_validation_auroc:.4f}, averaged {averaged_validation_auroc:.4f} ({time.time() - started:.0f}s)", flush=True)
    decision = decide_adoption([run["val_auroc_centred"] for run in runs], [run["val_auroc_averaged"] for run in runs])
    result = {"variant": args.variant, "runs": runs, "decision": decision}
    (ROOT / "data" / "processed" / "v2" / f"shift_averaging_selection_{args.name}.json").write_text(json.dumps(result, indent=2))
    print(f"\nmean gain {decision['mean_gain']:+.4f} (adopt needs a gain for every seed and a mean of at least {ADOPT_MIN_MEAN_GAIN}): adopt = {decision['adopt']}")


if __name__ == "__main__":
    main()
