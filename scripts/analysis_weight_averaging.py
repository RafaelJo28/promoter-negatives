"""Step a of budget candidate 4: does averaging the weights of the last epochs raise validation AUROC? (docs/autonomous_decisions.md A62)

Usage (Phase 2 venv): python scripts/analysis_weight_averaging.py --arrays data/processed/v2/train_arrays_D.npz --name D [--variant wide_12] [--seeds 3]
Reads:  an arrays npz from scripts/dump_training_arrays.py
Writes: data/processed/v2/weight_averaging_selection_<name>.json and prints one line per seed and the decision

Each model is trained with the mean of its last 3 epoch-end weights as the scored model, then scored on the validation split as the average over all
41 crop shifts. It is compared seed by seed with the A60 step a scores of the same seeds. The test split is never scored here.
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
from analysis_shift_averaging import decide_adoption  # noqa: E402
from cv_position_cnn import TORCH_THREADS, train_with_early_stopping  # noqa: E402
from explain.tiny_cnn import auroc_shift_averaged  # noqa: E402

AVERAGED_EPOCHS = 3  # fixed in A62 before running, no grid and no source
# wide_12 validation AUROC averaged over 41 shifts, seeds 0 to 2 (A60 step a, data/processed/v2/shift_averaging_selection_D.json)
BASELINE_VALIDATION_AUROC_BY_SEED = [0.7904263605192405, 0.7989241068363457, 0.7902376631720525]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arrays", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--variant", default="wide_12", choices=sorted(VARIANTS))
    parser.add_argument("--seeds", type=int, default=3, choices=range(1, len(BASELINE_VALIDATION_AUROC_BY_SEED) + 1))
    args = parser.parse_args()

    torch.set_num_threads(TORCH_THREADS)
    archive = np.load(ROOT / args.arrays, allow_pickle=True)
    data = {key: archive[key] for key in archive.files}
    train = load_split(data, "train")
    validation = load_split(data, "val")
    runs = []
    for seed in range(args.seeds):
        started = time.time()
        model, best_epoch, centred_validation_auroc = train_with_early_stopping(args.variant, seed, train, validation, average_last_epochs=AVERAGED_EPOCHS)
        averaged_validation_auroc = auroc_shift_averaged(model, *validation)
        runs.append({"seed": seed, "best_epoch": best_epoch, "val_auroc_centred": centred_validation_auroc, "val_auroc_averaged": averaged_validation_auroc})
        print(f"seed {seed}: epochs {best_epoch}, validation centred {centred_validation_auroc:.4f}, shift-averaged {averaged_validation_auroc:.4f} "
              f"(baseline {BASELINE_VALIDATION_AUROC_BY_SEED[seed]:.4f}) ({time.time() - started:.0f}s)", flush=True)
    decision = decide_adoption(BASELINE_VALIDATION_AUROC_BY_SEED[:args.seeds], [run["val_auroc_averaged"] for run in runs])
    result = {"variant": args.variant, "averaged_epochs": AVERAGED_EPOCHS, "runs": runs, "decision": decision}
    (ROOT / "data" / "processed" / "v2" / f"weight_averaging_selection_{args.name}.json").write_text(json.dumps(result, indent=2))
    print(f"\nmean gain {decision['mean_gain']:+.4f} over the A60 baseline: adopt = {decision['adopt']}")


if __name__ == "__main__":
    main()
