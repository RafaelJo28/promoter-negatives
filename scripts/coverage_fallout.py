"""Step 1.8: who is covered by Recipe D and who is not? (proposal Ch. V C, "Promoters without a partner")

Usage: python scripts/coverage_fallout.py --neg data/processed/recipe_d_tier2.csv --name tier2
Reads:  splits/human_split_v1.csv, hg38, the Recipe D CSV
Writes: data/processed/coverage_fallout_<name>.json
It describes the covered and the removed promoters and changes no data. Whether to drop promoters from the
positives, Recipe C and the split is decided from the Check 1 verdict, not here.
"""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from recipes import matching as MT  # noqa: E402
from recipes.windows import load_real_windows  # noqa: E402

OUT = ROOT / "data" / "processed"
SUMMARY_COLUMNS = ["g", "c", "cpg", "repeat"]


def describe(group, table):
    values = table.loc[group.index]
    summary = {"n": int(len(group)), "tata_share": float(group["is_tata"].mean()),
               "split_counts": {k: int(v) for k, v in group["split"].value_counts().items()}}
    summary["gc"] = float((values["g"] + values["c"]).mean())
    summary["cpg_count"] = float(values["cpg"].mean())
    summary["repeat_fraction"] = float(values["repeat"].mean())
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--neg", required=True)
    ap.add_argument("--name", required=True)
    args = ap.parse_args()

    real = load_real_windows(ROOT).reset_index(drop=True)
    neg = pd.read_csv(ROOT / args.neg, usecols=["source_promoter"])
    covered = real["epd_name"].isin(neg["source_promoter"])
    table = MT.matching_table(real["seq"])
    gc = (table["g"] + table["c"]).to_numpy()
    quartile = MT.gc_quartile(gc, MT.gc_quartile_edges(gc))

    result = {
        "name": args.name,
        "covered": describe(real[covered], table),
        "removed": describe(real[~covered], table),
        "coverage_by_gc_quartile": {f"Q{q + 1}": float(covered[quartile == q].mean()) for q in range(4)},
        "coverage_by_tata": {"tata": float(covered[real["is_tata"]].mean()), "non_tata": float(covered[~real["is_tata"]].mean())},
        "coverage_by_split": {s: float(covered[real["split"] == s].mean()) for s in ("train", "val", "test")},
        "tata_promoters_covered": int(covered[real["is_tata"]].sum()),
        "tata_promoters_total": int(real["is_tata"].sum()),
    }
    (OUT / f"coverage_fallout_{args.name}.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
