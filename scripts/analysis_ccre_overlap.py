"""Diagnostic 1 (docs/autonomous_decisions.md A64): do Recipe D negatives overlap known regulatory elements, and does a trained model score those higher?

Usage (Phase 2 venv): python scripts/analysis_ccre_overlap.py --arrays data/processed/v2/train_arrays_D.npz --negatives data/processed/recipe_d_v2_tier2.csv --name D [--seeds 2]
Reads:  data/raw/ccre/GRCh38-cCREs.bed (ENCODE candidate cis-regulatory elements, registry V3, https://downloads.wenglab.org/Registry-V3/GRCh38-cCREs.bed),
        splits/human_split_v1.csv, the arrays npz, and the Recipe D negative CSV (chrom, start, source_promoter)
Writes: data/processed/v2/ccre_overlap_<name>.json and prints the overlap table and the model-score comparison
Part A needs no model: the share of windows that touch a cCRE, for the real promoters, the Recipe D negatives and random genome windows.
Part B trains wide_12 on the original training split only and scores the validation split (shift-averaged). The test split is never scored.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from pyfaidx import Fasta
from scipy.stats import mannwhitneyu
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from analysis_position_cnn import load_split  # noqa: E402
from cv_position_cnn import TORCH_THREADS, train_with_early_stopping  # noqa: E402
from explain.tiny_cnn import WINDOW, predict_probabilities_shift_averaged  # noqa: E402

CCRE_CLASSES = ("PLS", "pELS", "dELS", "CTCF-only", "DNase-H3K4me3")
RANDOM_WINDOWS = 20000
MAIN_CHROMS = [f"chr{n}" for n in list(range(1, 23)) + ["X", "Y"]]


def windows_touching_intervals(window_starts, interval_starts, interval_ends, window_length=WINDOW):
    """True for each window that shares at least one letter with any interval. Intervals are 0-based half-open and need not be sorted."""
    order = np.argsort(interval_starts)
    starts = interval_starts[order]
    longest_end_so_far = np.maximum.accumulate(interval_ends[order])
    window_starts = np.asarray(window_starts)
    candidates = np.searchsorted(starts, window_starts + window_length, side="left")
    touching = np.zeros(len(window_starts), dtype=bool)
    has_candidates = candidates > 0
    touching[has_candidates] = longest_end_so_far[candidates[has_candidates] - 1] > window_starts[has_candidates]
    return touching


def load_ccres(bed_path):
    table = pd.read_csv(bed_path, sep="\t", header=None, usecols=[0, 1, 2, 5], names=["chrom", "start", "end", "label"])
    table["class"] = table["label"].str.split(",").str[0]
    return table


def touching_flags(chroms, window_starts, ccres, class_name=None):
    """Per-window flag: touches a cCRE (of one class when given), looked up chromosome by chromosome."""
    flags = np.zeros(len(window_starts), dtype=bool)
    chroms = np.asarray(chroms)
    window_starts = np.asarray(window_starts)
    selected = ccres if class_name is None else ccres[ccres["class"] == class_name]
    for chrom, group in selected.groupby("chrom"):
        in_chrom = chroms == chrom
        if in_chrom.any():
            flags[in_chrom] = windows_touching_intervals(window_starts[in_chrom], group["start"].to_numpy(), group["end"].to_numpy())
    return flags


def overlap_shares(chroms, window_starts, ccres):
    shares = {"any": float(touching_flags(chroms, window_starts, ccres).mean())}
    for class_name in CCRE_CLASSES:
        shares[class_name] = float(touching_flags(chroms, window_starts, ccres, class_name).mean())
    return shares


def random_genome_windows(count, seed=0):
    rng = np.random.default_rng(seed)
    fasta = Fasta(str(ROOT / "data" / "raw" / "hg38.fa"))
    lengths = np.array([len(fasta[chrom]) for chrom in MAIN_CHROMS], dtype=float)
    chroms = rng.choice(MAIN_CHROMS, size=count, p=lengths / lengths.sum())
    starts = np.array([rng.integers(0, len(fasta[chrom]) - WINDOW) for chrom in chroms])
    return chroms, starts


def positive_windows(split_csv):
    table = pd.read_csv(split_csv)
    return table, table["tss0"].to_numpy() - WINDOW // 2


def validation_negative_flags(data, negatives_csv, ccres):
    """cCRE-touching flag for each validation negative, in the order load_split returns them."""
    negatives = pd.read_csv(negatives_csv, usecols=["source_promoter", "chrom", "start"])
    assert negatives["source_promoter"].is_unique, "a promoter has two negatives in the CSV"
    by_promoter = negatives.set_index("source_promoter")
    names = data["negative_source"][data["negative_split"] == "val"]
    rows = by_promoter.loc[list(names)]
    return touching_flags(rows["chrom"].to_numpy(), rows["start"].to_numpy(), ccres)


def score_validation_with_trained_models(arrays_path, seeds):
    archive = np.load(arrays_path, allow_pickle=True)
    data = {key: archive[key] for key in archive.files}
    train = load_split(data, "train")
    validation = load_split(data, "val")
    probabilities = []
    for seed in range(seeds):
        model, best_epoch, _ = train_with_early_stopping("wide_12", seed, train, validation)
        probabilities.append(predict_probabilities_shift_averaged(model, validation[0]))
        print(f"seed {seed}: epochs {best_epoch}", flush=True)
    return data, validation[1], probabilities


def compare_scores_by_overlap(labels, probabilities, negative_touching):
    """AUROC of real versus all negatives, versus negatives touching a cCRE, and versus negatives that do not, plus the score gap between the two kinds."""
    is_negative = labels == 0
    positives = probabilities[labels == 1]
    negative_scores = probabilities[is_negative]
    clean = negative_scores[~negative_touching]
    touching = negative_scores[negative_touching]

    def auroc_against(negatives):
        return float(roc_auc_score(np.r_[np.ones(len(positives)), np.zeros(len(negatives))], np.r_[positives, negatives]))

    return {"n_negatives": int(len(negative_scores)), "n_touching": int(len(touching)), "n_clean": int(len(clean)),
            "auroc_all": auroc_against(negative_scores), "auroc_vs_touching": auroc_against(touching), "auroc_vs_clean": auroc_against(clean),
            "mean_score_touching": float(touching.mean()), "mean_score_clean": float(clean.mean()),
            "mann_whitney_p": float(mannwhitneyu(touching, clean, alternative="greater").pvalue)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arrays", required=True)
    parser.add_argument("--negatives", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--ccre-bed", default="data/raw/ccre/GRCh38-cCREs.bed")
    parser.add_argument("--splits", default="splits/human_split_v1.csv")
    parser.add_argument("--seeds", type=int, default=2)
    args = parser.parse_args()

    torch.set_num_threads(TORCH_THREADS)
    ccres = load_ccres(ROOT / args.ccre_bed)
    split_table, positive_starts = positive_windows(ROOT / args.splits)
    negatives = pd.read_csv(ROOT / args.negatives, usecols=["source_promoter", "chrom", "start"])
    covered = split_table[split_table["epd_name"].isin(negatives["source_promoter"])]
    shares = {"real promoters (covered)": overlap_shares(covered["chrom"].to_numpy(), covered["tss0"].to_numpy() - WINDOW // 2, ccres),
              "Recipe D negatives": overlap_shares(negatives["chrom"].to_numpy(), negatives["start"].to_numpy(), ccres),
              "random genome windows": overlap_shares(*random_genome_windows(RANDOM_WINDOWS), ccres)}
    print("share of 601-letter windows touching a cCRE")
    for name, row in shares.items():
        print(f"  {name:28s} " + "  ".join(f"{key} {value:.3f}" for key, value in row.items()))
    data, labels, probabilities = score_validation_with_trained_models(ROOT / args.arrays, args.seeds)
    negative_touching = validation_negative_flags(data, ROOT / args.negatives, ccres)
    per_seed = [compare_scores_by_overlap(labels, p, negative_touching) for p in probabilities]
    for seed, row in enumerate(per_seed):
        print(f"seed {seed}: " + ", ".join(f"{key} {value:.4f}" if isinstance(value, float) else f"{key} {value}" for key, value in row.items()))
    result = {"overlap_shares": shares, "per_seed": per_seed}
    (ROOT / "data" / "processed" / "v2" / f"ccre_overlap_{args.name}.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
