"""Step a of budget candidate 1: does the two-convolution position-aware CNN beat wide_12 on validation? (docs/autonomous_decisions.md A61)

Usage (Phase 2 venv): python scripts/analysis_deep_cnn_selection.py --arrays data/processed/v2/train_arrays_D.npz --name D [--seeds 3]
Reads:  an arrays npz from scripts/dump_training_arrays.py
Writes: data/processed/v2/deep_cnn_selection_<name>.json and prints one line per seed and the decision

Each trained model is scored on the validation split only, as the average over all 41 crop shifts (the scoring A60 adopted). The test split is never scored here.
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

from analysis_position_cnn import DEEP_VARIANTS, load_split  # noqa: E402
from cv_position_cnn import TORCH_THREADS, train_with_early_stopping  # noqa: E402
from explain.tiny_cnn import auroc_shift_averaged  # noqa: E402

BASELINE_WIDE_12_VALIDATION_AUROC = 0.7932  # A60 step a, shift-averaged, seeds 0 to 2
ADOPT_MARGIN = 0.01  # the margin used for model variants in A56
COLLAPSE_EPOCH = 3  # a seed whose best epoch is this early or earlier is flagged as a collapsed run


def decide_adoption(averaged_validation_scores, baseline=BASELINE_WIDE_12_VALIDATION_AUROC, margin=ADOPT_MARGIN):
    """Adopt only if the mean validation AUROC reaches baseline + margin."""
    mean_score = float(np.mean(averaged_validation_scores))
    threshold = baseline + margin
    return {"mean_validation_auroc": mean_score, "threshold": threshold, "adopt": bool(mean_score >= threshold)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arrays", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--variant", default="deep_12", choices=sorted(DEEP_VARIANTS))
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
        model, best_epoch, centred_validation_auroc = train_with_early_stopping(args.variant, seed, train, validation, architecture="deep")
        averaged_validation_auroc = auroc_shift_averaged(model, *validation)
        runs.append({"seed": seed, "best_epoch": best_epoch, "collapsed": best_epoch <= COLLAPSE_EPOCH,
                     "val_auroc_centred": centred_validation_auroc, "val_auroc_averaged": averaged_validation_auroc})
        print(f"seed {seed}: epochs {best_epoch}, validation centred {centred_validation_auroc:.4f}, averaged {averaged_validation_auroc:.4f} ({time.time() - started:.0f}s)", flush=True)
    decision = decide_adoption([run["val_auroc_averaged"] for run in runs])
    result = {"variant": args.variant, "runs": runs, "decision": decision}
    (ROOT / "data" / "processed" / "v2" / f"deep_cnn_selection_{args.name}.json").write_text(json.dumps(result, indent=2))
    print(f"\nmean validation AUROC {decision['mean_validation_auroc']:.4f} (adopt needs {decision['threshold']:.4f}): adopt = {decision['adopt']}")


if __name__ == "__main__":
    main()
