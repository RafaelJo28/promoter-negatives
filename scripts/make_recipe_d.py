"""Build Recipe D: one natural genomic partner per real promoter (proposal Ch. V B and C).

Usage: python scripts/make_recipe_d.py --tier tier1 [--pool PATH]  (default: the pool named by configs/config.yaml)
Reads:  configs/config.yaml, splits/human_split_v1.csv, hg38, data/processed/tss_exclusions_report.json,
        the candidate pool
Writes: data/processed/recipe_d_<tier>.csv            (neg_id, source_promoter, split, seq, chrom, start, strand)
        data/processed/recipe_d_<tier>_unmatched.csv  (promoters with no partner inside the caliper)
        data/processed/recipe_d_<tier>_report.json
Each partner inherits the split of its promoter. Selection is deterministic, so there is no random seed.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from pyfaidx import Fasta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from recipes import matching as MT  # noqa: E402
from recipes.candidate_pool import (  # noqa: E402
    counts_to_zone_values, pool_name, sequences_to_rows, window_zone_counts, zone_value_scale)
from recipes.recipe_d import NO_PARTNER, PoolIndex, fetch_partner_sequences, select_partners  # noqa: E402
from recipes.windows import load_real_windows  # noqa: E402

OUT = ROOT / "data" / "processed"
EXPECTED_PROMOTERS_IN_SPLIT = 29597
EXPECTED_EPD_ROWS_FOR_EXCLUSION = 29598


def assert_the_two_promoter_counts_are_not_mixed_up(n_promoters):
    report = json.load(open(OUT / "tss_exclusions_report.json"))
    assert n_promoters == EXPECTED_PROMOTERS_IN_SPLIT, f"split has {n_promoters} promoters"
    assert report["epd_rows_read"] == EXPECTED_EPD_ROWS_FOR_EXCLUSION, "TSS exclusion must use all EPDnew rows"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tier", choices=["tier1", "tier2"], required=True)
    ap.add_argument("--pool", default=None, help="default: the pool named by configs/config.yaml")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(ROOT / "configs" / "config.yaml"))
    caliper = cfg["matching"]["caliper_sd"][args.tier]
    real = load_real_windows(ROOT)
    assert_the_two_promoter_counts_are_not_mixed_up(len(real))

    real_counts, _ = window_zone_counts(sequences_to_rows(list(real["seq"])))
    scale = zone_value_scale(real_counts)
    pool_path = args.pool or f"data/processed/{pool_name(cfg['recipe_d']['candidate_stride'], cfg['recipe_d']['candidate_box_caliper_sd'])}.npz"
    pool = np.load(ROOT / pool_path)
    assert np.allclose(pool["scale"], scale), "pool was built with a different promoter scale"

    index = PoolIndex(pool["chrom_index"], pool["start"], pool["counts"], pool["scale"], int(pool["stride"]))
    targets = counts_to_zone_values(real_counts) / scale
    row, strand, distance, n_candidates = select_partners(index, targets, caliper)
    matched = row != NO_PARTNER
    print(f"{args.tier} (caliper {caliper} SD): {int(matched.sum())} of {len(real)} promoters have a partner")

    genome = Fasta(str(ROOT / cfg["paths"]["hg38_fasta"]))
    chrom_names = [str(c) for c in pool["chroms"]]
    sequences = fetch_partner_sequences(genome, chrom_names, pool["chrom_index"], pool["start"], row[matched], strand[matched])
    chosen = pd.DataFrame({
        "neg_id": [f"D{i:05d}" for i in range(int(matched.sum()))],
        "source_promoter": real["epd_name"][matched].to_numpy(),
        "split": real["split"][matched].to_numpy(),
        "seq": sequences,
        "chrom": [chrom_names[pool["chrom_index"][r]] for r in row[matched]],
        "start": pool["start"][row[matched]],
        "strand": np.where(strand[matched] == 1, "+", "-"),
    })
    chosen.to_csv(OUT / f"recipe_d_{args.tier}.csv", index=False)

    gc = real_counts[:, 0:6].sum(axis=1) / 601
    quartile = MT.gc_quartile(gc, MT.gc_quartile_edges(gc))
    unmatched = pd.DataFrame({"epd_name": real["epd_name"][~matched], "split": real["split"][~matched],
                              "gc_quartile": quartile[~matched] + 1, "n_candidates": n_candidates[~matched]})
    unmatched.to_csv(OUT / f"recipe_d_{args.tier}_unmatched.csv", index=False)

    report = {
        "tier": args.tier, "caliper_sd": caliper, "pool": pool_path,
        "n_promoters": int(len(real)), "n_matched": int(matched.sum()),
        "coverage": {"overall": float(matched.mean()), **{f"Q{q + 1}": float(matched[quartile == q].mean()) for q in range(4)}},
        "split_counts": {k: int(v) for k, v in chosen["split"].value_counts().items()},
        "strand_counts": {k: int(v) for k, v in chosen["strand"].value_counts().items()},
        "median_euclidean_distance": float(np.nanmedian(distance)),
    }
    (OUT / f"recipe_d_{args.tier}_report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
