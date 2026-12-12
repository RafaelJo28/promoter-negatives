"""Check 1 report: how well does a negative set match the real promoters? (proposal Ch. V C)

Usage: python scripts/check_matching.py --neg data/processed/recipe_c_v1.csv --name C
       python scripts/check_matching.py --neg data/processed/recipe_d_v1.csv --name D \
              --reference data/processed/recipe_c_v1.csv
       python scripts/check_matching.py --neg data/processed/recipe_d_v2_tier2.csv --name D_v2_tier2 \
              --reference data/processed/recipe_c_v1.csv --population data/processed/population_v2.csv
Reads:  configs/config.yaml (matching.limits), splits/human_split_v1.csv, hg38, and the negative CSV(s)
        (columns source_promoter, split, seq)
Writes: data/processed/check1_<name>.json
The verdict is Tier 1, Tier 2, Narrowed claim or Rejected. A promoter without a negative counts against
coverage and is left out of the comparison. --reference adds the C-versus-D criterion.
Recipe C is run with --report-classifier-only: its composition classifier is reported, not graded.
"""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from recipes import metrics as M  # noqa: E402
from recipes.matching import evaluate_negative_set  # noqa: E402
from recipes.windows import load_real_windows  # noqa: E402

NEG_COLUMNS = ["source_promoter", "split", "seq"]


def load_limits():
    cfg = yaml.safe_load(open(ROOT / "configs" / "config.yaml"))
    return {name: (pair["tier1"], pair["tier2"]) for name, pair in cfg["matching"]["limits"].items()}


def trinucleotide_auroc(real_all, neg):
    """Reported, not graded: logistic regression on 64 trinucleotide frequencies, train to test."""
    real = real_all[real_all["epd_name"].isin(neg["source_promoter"])]
    seqs = list(real["seq"]) + list(neg["seq"])
    y = [1] * len(real) + [0] * len(neg)
    split = list(real["split"]) + list(neg["split"])
    return M.lr_auroc(M.kmer_table(seqs, M.TRINUCS), pd.Series(y).to_numpy(), split)


def print_summary(name, result, trinuc):
    print(f"\nrecipe {name}: real promoters covered {result['n_real_covered']}/{result['n_real_all']}   negatives {result['n_neg']}")
    print("coverage:", {k: round(v, 3) for k, v in result["coverage"].items()})
    print("\ncriterion                 worst tier   worst value   where")
    for criterion, w in result["criteria"].items():
        print(f"  {criterion:24s} {w['worst_tier']:>3}      {w['worst_value']:>10.4f}   {w['worst_name']}")
    clf = result["classifier"]
    print(f"\ncomposition classifier (held-out): AUROC {clf['auroc']:.4f}, upper 95% bound {clf['auroc_upper_95']:.4f}")
    if result["classifier_vs_reference"]:
        ref = result["classifier_vs_reference"]
        print(f"  same classifier, real vs reference set: AUROC {ref['auroc']:.4f}, upper {ref['auroc_upper_95']:.4f}")
    print(f"trinucleotide logistic regression (reported only): test AUROC {trinuc['test']:.4f}")
    print(f"\nflagged beyond Tier 2 on the first six criteria: {result['flagged_beyond_tier2']}")
    print(f"VERDICT: {result['verdict']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--neg", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--reference", default=None)
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--population", default=None,
                    help="CSV with an epd_name column: grade only these real promoters, with coverage and GC quartiles inside them")
    ap.add_argument("--report-classifier-only", action="store_true",
                    help="do not grade the composition classifier (the proposal grades it for Recipe D only)")
    args = ap.parse_args()

    real_all = load_real_windows(ROOT)[["epd_name", "split", "seq"]]
    assert real_all["seq"].str.contains("[acgt]").any(), "real windows lost their case"
    neg = pd.read_csv(ROOT / args.neg, usecols=NEG_COLUMNS)
    reference = pd.read_csv(ROOT / args.reference, usecols=NEG_COLUMNS) if args.reference else None
    if args.population:
        population = set(pd.read_csv(ROOT / args.population, usecols=["epd_name"])["epd_name"])
        real_all = real_all[real_all["epd_name"].isin(population)].reset_index(drop=True)
        neg = neg[neg["source_promoter"].isin(population)]
        reference = reference[reference["source_promoter"].isin(population)] if reference is not None else None

    result = evaluate_negative_set(real_all, neg, load_limits(), reference_neg=reference, n_boot=args.n_boot,
                                 grade_classifier=not args.report_classifier_only)
    trinuc = trinucleotide_auroc(real_all, neg)
    result["trinucleotide_logistic_auroc"] = trinuc
    result["name"] = args.name
    out_path = ROOT / "data" / "processed" / f"check1_{args.name}.json"
    out_path.write_text(json.dumps(result, indent=2))
    print_summary(args.name, result, trinuc)
    print(f"full details: {out_path}")


if __name__ == "__main__":
    main()
