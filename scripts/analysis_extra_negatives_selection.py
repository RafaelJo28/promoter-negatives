"""Budget candidate 2: does training on several natural negatives per promoter raise validation AUROC of wide_12? (docs/autonomous_decisions.md A63)

Usage (Phase 2 venv): python scripts/analysis_extra_negatives_selection.py --arrays data/processed/v2/train_arrays_D.npz --name D [--checks-only] [--variant wide_12] [--seeds 3]
Reads:  an arrays npz from scripts/dump_training_arrays.py, splits/human_split_v1.csv, data/processed/recipe_d_v2_tier2.csv and
        data/processed/recipe_d_v2_extra_pass1.csv to pass4.csv (from scripts/make_recipe_d_v2_extra.py)
Writes: data/processed/v2/extra_negatives_selection_<name>.json and prints the step 0 checks, one line per seed and the decision

Step 0 checks the extra windows (overlap with validation and test windows, negatives per promoter by GC quarter). Step a trains on every original training
pair plus every extra window and scores validation only, as the average over all 41 crop shifts, seed by seed against the A60 baseline. Test is never scored.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from analysis_extra_negatives import PROCESSED, load_extra_negatives, load_split, training_set  # noqa: E402
from analysis_position_cnn import VARIANTS  # noqa: E402
from analysis_shift_averaging import decide_adoption  # noqa: E402
from analysis_weight_averaging import BASELINE_VALIDATION_AUROC_BY_SEED  # noqa: E402
from cv_position_cnn import TORCH_THREADS, train_with_early_stopping  # noqa: E402
from explain.tiny_cnn import WINDOW, auroc_shift_averaged  # noqa: E402

EXTRA_PASSES = 4
GC_LETTER_INDICES = (1, 2)  # C and G in the A, C, G, T encoding of models/data.py


def count_overlapping_windows(extra_windows, reference_windows, window_length=WINDOW):
    """Number of extra windows that share at least one letter with any reference window on the same chromosome. Both are tables with chrom and start."""
    overlapping = 0
    for chrom, extra_starts in extra_windows.groupby("chrom")["start"]:
        reference_starts = np.sort(reference_windows.loc[reference_windows["chrom"] == chrom, "start"].to_numpy())
        if len(reference_starts) == 0:
            continue
        positions = np.searchsorted(reference_starts, extra_starts.to_numpy())
        below = reference_starts[np.clip(positions - 1, 0, len(reference_starts) - 1)]
        above = reference_starts[np.clip(positions, 0, len(reference_starts) - 1)]
        nearest_distance = np.minimum(np.abs(extra_starts.to_numpy() - below), np.abs(above - extra_starts.to_numpy()))
        overlapping += int((nearest_distance < window_length).sum())
    return overlapping


def mean_negatives_by_gc_quarter(gc_fractions, negatives_per_promoter):
    """Mean number of negatives per promoter inside each quarter of the promoters' GC fraction (lowest quarter first)."""
    edges = np.quantile(gc_fractions, [0.25, 0.5, 0.75])
    quarter = np.searchsorted(edges, gc_fractions, side="right")
    return [float(np.mean(negatives_per_promoter[quarter == index])) for index in range(4)]


def validation_and_test_windows():
    """Chromosome and start of every original validation and test window: negatives from the Recipe D file, positives from the split file (TSS minus 300)."""
    negatives = pd.read_csv(PROCESSED / "recipe_d_v2_tier2.csv", usecols=["split", "chrom", "start"])
    positives = pd.read_csv(ROOT / "splits" / "human_split_v1.csv", usecols=["split", "chrom", "tss0"])
    positives = positives.assign(start=positives["tss0"] - WINDOW // 2).drop(columns="tss0")
    held_out = pd.concat([negatives, positives])
    return held_out[held_out["split"].isin(["val", "test"])][["chrom", "start"]]


def run_step_zero_checks(data, extra):
    extra_table = pd.concat([pd.read_csv(PROCESSED / f"recipe_d_v2_extra_pass{n}.csv", usecols=["chrom", "start"]) for n in range(1, EXTRA_PASSES + 1)])
    overlapping = count_overlapping_windows(extra_table, validation_and_test_windows())
    train_rows = np.flatnonzero(data["positive_split"] == "train")
    gc_fractions = np.isin(data["positives"][train_rows], GC_LETTER_INDICES).mean(axis=1)
    negatives_per_promoter = np.array([1 + len(extra.get(name, [])) for name in data["positive_name"][train_rows]])
    by_quarter = mean_negatives_by_gc_quarter(gc_fractions, negatives_per_promoter)
    print(f"step 0 (a): {overlapping} of {len(extra_table)} extra windows overlap a validation or test window")
    print("step 0 (b): mean negatives per promoter by GC quarter (lowest to highest): " + ", ".join(f"{value:.2f}" for value in by_quarter))
    return {"extra_windows": len(extra_table), "overlapping_validation_or_test": overlapping, "negatives_per_promoter_by_gc_quarter": by_quarter}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arrays", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--variant", default="wide_12", choices=sorted(VARIANTS))
    parser.add_argument("--seeds", type=int, default=3, choices=range(1, len(BASELINE_VALIDATION_AUROC_BY_SEED) + 1))
    parser.add_argument("--checks-only", action="store_true", help="run step 0 and stop")
    args = parser.parse_args()

    torch.set_num_threads(TORCH_THREADS)
    archive = np.load(ROOT / args.arrays, allow_pickle=True)
    data = {key: archive[key] for key in archive.files}
    extra = load_extra_negatives(EXTRA_PASSES)
    checks = run_step_zero_checks(data, extra)
    if args.checks_only:
        return
    x_train, y_train, negatives_per_promoter = training_set(data, extra, k=EXTRA_PASSES + 1)
    train = (x_train, y_train)
    validation = load_split(data, "val")
    print(f"training on {int((y_train == 1).sum())} promoters and {int((y_train == 0).sum())} negatives ({negatives_per_promoter:.2f} per promoter)", flush=True)
    runs = []
    for seed in range(args.seeds):
        started = time.time()
        model, best_epoch, centred_validation_auroc = train_with_early_stopping(args.variant, seed, train, validation, positive_weight=negatives_per_promoter)
        averaged_validation_auroc = auroc_shift_averaged(model, *validation)
        runs.append({"seed": seed, "best_epoch": best_epoch, "val_auroc_centred": centred_validation_auroc, "val_auroc_averaged": averaged_validation_auroc})
        print(f"seed {seed}: epochs {best_epoch}, validation centred {centred_validation_auroc:.4f}, shift-averaged {averaged_validation_auroc:.4f} "
              f"(baseline {BASELINE_VALIDATION_AUROC_BY_SEED[seed]:.4f}) ({time.time() - started:.0f}s)", flush=True)
    decision = decide_adoption(BASELINE_VALIDATION_AUROC_BY_SEED[:args.seeds], [run["val_auroc_averaged"] for run in runs])
    result = {"variant": args.variant, "negatives_per_promoter": negatives_per_promoter, "step_zero": checks, "runs": runs, "decision": decision}
    (PROCESSED / "v2" / f"extra_negatives_selection_{args.name}.json").write_text(json.dumps(result, indent=2))
    print(f"\nmean gain {decision['mean_gain']:+.4f} over the A60 baseline: adopt = {decision['adopt']}")


if __name__ == "__main__":
    main()
