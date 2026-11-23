"""Are the Recipe D negatives that a CNN scores as most promoter-like closer to annotated start sites? (step 2 of the hard-negatives check, D19 option A)

Usage (Phase 1 venv): python scripts/analysis_hard_negatives_distance.py
Reads:  data/processed/v2/hard_negatives_scores.csv, data/processed/recipe_d_v2_tier2.csv, configs/config.yaml (EPDnew and GENCODE paths)
Prints: distance from each held-out negative's centre to the nearest known start site (EPDnew or GENCODE v50, any strand), by score group.
Every Recipe D window is at least 1,300 letters (window centre) from any start site by construction, so "near" here means a few kilobases.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy.stats import mannwhitneyu, spearmanr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_tss_exclusions as B  # noqa: E402
from recipes import matching as MT  # noqa: E402

CENTRE_OFFSET = 300


def nearest_start_distance(centres_by_chrom, tss_by_chrom):
    distances = []
    for chrom, centre in centres_by_chrom:
        tss = tss_by_chrom[chrom]
        i = np.searchsorted(tss, centre)
        candidates = [abs(centre - tss[j]) for j in (i - 1, i) if 0 <= j < len(tss)]
        distances.append(min(candidates))
    return np.array(distances)


def main():
    cfg = yaml.safe_load(open(ROOT / "configs" / "config.yaml"))
    epd, _, _ = B.read_epd_tss(ROOT / cfg["paths"]["epdnew_promoters"])
    gencode, _, _ = B.read_gencode_tss(ROOT / cfg["paths"]["gencode_gtf"])
    grouped = B.group_by_chrom(epd | gencode)
    tss_by_chrom = {chrom: np.sort(np.array(values)) for chrom, values in grouped.items() if values}

    scores = pd.read_csv(ROOT / "data/processed/v2/hard_negatives_scores.csv")
    negatives = scores[scores["kind"] == "negative"]
    windows = pd.read_csv(ROOT / "data/processed/recipe_d_v2_tier2.csv", usecols=["neg_id", "chrom", "start", "seq"])
    table = negatives.merge(windows, left_on="name", right_on="neg_id", how="left")
    assert table["chrom"].notna().all(), "a scored negative is missing from the Recipe D file"
    table["distance"] = nearest_start_distance(zip(table["chrom"], table["start"] + CENTRE_OFFSET), tss_by_chrom)
    matching = MT.matching_table(table["seq"])
    table["gc"] = (matching["g"] + matching["c"]).to_numpy()
    table["cpg"] = matching["cpg"].to_numpy()

    cut = table["logit"].quantile(0.90)
    low = table["logit"].quantile(0.50)
    groups = {"top 10% (most promoter-like)": table[table["logit"] >= cut], "middle 40%": table[(table["logit"] >= low) & (table["logit"] < cut)],
              "bottom 50%": table[table["logit"] < low]}
    print(f"{len(table)} held-out negatives scored by the full-size Recipe D model")
    print(f"{'score group':30s} {'n':>5s} {'median km':>10s} {'<3 km':>7s} {'<5 km':>7s} {'median GC':>10s} {'median CpG':>11s}")
    for name, g in groups.items():
        print(f"{name:30s} {len(g):5d} {g['distance'].median() / 1000:10.1f} {(g['distance'] < 3000).mean():7.1%} {(g['distance'] < 5000).mean():7.1%} "
              f"{g['gc'].median():10.3f} {g['cpg'].median():11.1f}")
    rho, p = spearmanr(table["logit"], np.log10(table["distance"]))
    u = mannwhitneyu(groups["top 10% (most promoter-like)"]["distance"], groups["bottom 50%"]["distance"], alternative="less")
    rho_gc, _ = spearmanr(table["logit"], table["gc"])
    print(f"\nSpearman, score against log10(distance to the nearest start site): rho {rho:+.3f} (p {p:.2g})")
    print(f"Mann-Whitney, top 10% closer than bottom 50%: p {u.pvalue:.2g}")
    print(f"Spearman, score against GC fraction: rho {rho_gc:+.3f}")
    out = {"n": int(len(table)), "spearman_score_vs_log_distance": float(rho), "p": float(p), "mannwhitney_top_closer_p": float(u.pvalue),
           "spearman_score_vs_gc": float(rho_gc),
           "groups": {n: {"n": int(len(g)), "median_distance": float(g["distance"].median()), "share_within_3km": float((g["distance"] < 3000).mean()),
                          "share_within_5km": float((g["distance"] < 5000).mean())} for n, g in groups.items()}}
    (ROOT / "data/processed/v2/hard_negatives_distance.json").write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
