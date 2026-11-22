"""Decision support: does Recipe D fail the composition checks at every promoter GC level, or only for GC-rich promoters?

Usage: python scripts/analysis_gate_by_gc.py [--neg data/processed/recipe_d_tier2.csv]
Reads:  splits/human_split_v1.csv, hg38, the negative CSV (columns source_promoter, split, seq)
Writes: data/processed/gate_by_gc_<neg file stem>.json and prints a table
For each subset of the covered promoters (each GC quartile, Q1+Q2, all) it fits the proposal's composition classifier on the
subset's train split and scores its validation and test splits, and reports the worst dinucleotide |SMD| and the worst |SMD|
of the 16 matched values. Quartile edges come from all real promoters, as in the check itself. Nothing is graded here.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from recipes import matching as MT  # noqa: E402
from recipes.windows import load_real_windows  # noqa: E402

SUBSETS = {"Q1": [0], "Q2": [1], "Q3": [2], "Q4": [3], "Q1+Q2": [0, 1], "all covered": [0, 1, 2, 3]}


def worst_abs_smd(real_table, neg_table, columns):
    comparison = MT.compare_columns(real_table, neg_table, columns)
    name, record = max(comparison.items(), key=lambda item: abs(item[1]["smd"]))
    return abs(record["smd"]), name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--neg", default="data/processed/recipe_d_tier2.csv")
    args = ap.parse_args()

    real_all = load_real_windows(ROOT)[["epd_name", "split", "seq"]]
    neg = pd.read_csv(ROOT / args.neg, usecols=["source_promoter", "split", "seq"])
    gc_all = MT.matching_table(real_all["seq"])
    edges = MT.gc_quartile_edges((gc_all["g"] + gc_all["c"]).to_numpy())

    covered = real_all["epd_name"].isin(neg["source_promoter"]).to_numpy()
    real = real_all[covered].reset_index(drop=True)
    neg = neg.set_index("source_promoter").loc[real["epd_name"]].reset_index()
    real_matched = MT.matching_table(real["seq"])
    quartile = MT.gc_quartile((real_matched["g"] + real_matched["c"]).to_numpy(), edges)
    neg_matched = MT.matching_table(neg["seq"])
    real_dinuc = MT.dinucleotide_table(real["seq"])
    neg_dinuc = MT.dinucleotide_table(neg["seq"])
    real_features = MT.composition_features(real["seq"])
    neg_features = MT.composition_features(neg["seq"])

    out = {}
    print(f"{'subset':12s} {'pairs':>6s} {'train':>6s} {'AUROC':>7s} {'upper95':>8s} {'worst dinuc |SMD|':>22s} {'worst matched |SMD|':>22s}")
    for name, quartiles in SUBSETS.items():
        keep = np.isin(quartile, quartiles)
        clf = MT.composition_classifier(real_features[keep], neg_features[keep], real["split"][keep], neg["split"][keep])
        dinuc_value, dinuc_name = worst_abs_smd(real_dinuc[keep], neg_dinuc[keep], list(real_dinuc.columns))
        matched_value, matched_name = worst_abs_smd(real_matched[keep], neg_matched[keep], MT.MATCHED_VALUES)
        out[name] = {"pairs": int(keep.sum()), "classifier": clf, "worst_dinucleotide": [dinuc_value, dinuc_name],
                     "worst_matched": [matched_value, matched_name]}
        print(f"{name:12s} {int(keep.sum()):>6d} {clf['n_train']:>6d} {clf['auroc']:>7.3f} {clf['auroc_upper_95']:>8.3f} "
              f"{dinuc_value:>8.3f} {dinuc_name:>13s} {matched_value:>8.3f} {matched_name:>13s}")
    path = ROOT / "data" / "processed" / f"gate_by_gc_{Path(args.neg).stem}.json"
    path.write_text(json.dumps(out, indent=2))
    print("written", path)


if __name__ == "__main__":
    main()
