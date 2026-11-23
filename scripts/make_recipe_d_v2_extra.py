"""Extra natural matches for the Recipe D v2 training promoters (decision support, docs/open_decisions.md D19).

Usage (Phase 1 venv): python scripts/make_recipe_d_v2_extra.py [--passes 4]
Reads:  configs/config.yaml, configs/config_v2.yaml, hg38, the v2 candidate pool, data/processed/recipe_d_v2_tier2.csv
Writes: data/processed/recipe_d_v2_extra_pass<N>.csv  (neg_id, source_promoter, split, seq, chrom, start, strand, extra_pass)
        data/processed/recipe_d_v2_extra_report.json
Each pass gives every covered training promoter one more natural window, chosen exactly as in make_recipe_d_v2.py (same caliper box, nearest on
96 values, bias correction per GC quartile). No window is reused or overlaps the existing partners or an earlier pass, so a later pass may leave
some promoters without a new match. Validation and test promoters keep their single partner and are not touched.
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
sys.path.insert(0, str(ROOT / "scripts"))

import make_recipe_d_v2 as V  # noqa: E402
from recipes.balanced_selection import select_partners_balanced  # noqa: E402
from recipes.recipe_d import NO_PARTNER, fetch_partner_sequences, mark_taken  # noqa: E402

OUT = ROOT / "data" / "processed"


def pool_rows_of_windows(pool, chrom_names, windows):
    """Pool row of each (chrom, start) window in `windows`. The pool is ordered by chromosome then start, so keys are sorted."""
    pool_keys = pool["chrom_index"].astype(np.int64) << 32 | pool["start"].astype(np.int64)
    assert (np.diff(pool_keys) > 0).all(), "pool windows are not sorted"
    chrom_index = {name: i for i, name in enumerate(chrom_names)}
    wanted = np.array([chrom_index[c] << 32 | int(s) for c, s in zip(windows["chrom"], windows["start"])], dtype=np.int64)
    rows = np.searchsorted(pool_keys, wanted)
    assert (pool_keys[rows] == wanted).all(), "an existing partner is not in the pool"
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--passes", type=int, default=4)
    args = ap.parse_args()

    cfg = yaml.safe_load(open(ROOT / "configs" / "config.yaml"))
    cfg2 = yaml.safe_load(open(ROOT / "configs" / "config_v2.yaml"))
    caliper = cfg["matching"]["caliper_sd"]["tier2"]
    balance = cfg2["extended_matching"]

    context = V.prepare_v2(cfg, cfg2)
    real, quartile, pool, extended, index = context["real"], context["quartile"], context["pool"], context["extended"], context["index"]
    chrom_names = [str(c) for c in pool["chroms"]]
    existing = pd.read_csv(OUT / "recipe_d_v2_tier2.csv", usecols=["source_promoter", "split", "chrom", "start", "strand"])

    taken = np.zeros(index.n_slots, dtype=bool)
    mark_taken(index, taken, pool_rows_of_windows(pool, chrom_names, existing))
    selected = np.flatnonzero(((real["split"] == "train") & real["epd_name"].isin(existing["source_promoter"])).to_numpy())
    print(f"{len(selected)} covered training promoters get up to {args.passes} extra matches each", flush=True)

    genome = Fasta(str(ROOT / cfg["paths"]["hg38_fasta"]))
    candidate_vectors = V.candidate_vectors_function(index, extended, context["extra_sd"])
    report = {"passes": []}
    for pass_number in range(1, args.passes + 1):
        row, strand, _, _, history = select_partners_balanced(
            index, context["targets"][selected], caliper, candidate_vectors, context["target_vectors"][selected], quartile[selected],
            balance["balance_rounds"], damping=balance["balance_damping"], tolerance=balance["balance_tolerance"], initial_taken=taken)
        matched = row != NO_PARTNER
        mark_taken(index, taken, row[matched])
        sequences = fetch_partner_sequences(genome, chrom_names, pool["chrom_index"], pool["start"], row[matched], strand[matched])
        V.check_stored_values_against_sequences(extended, row[matched], strand[matched], sequences)
        names = real["epd_name"].to_numpy()[selected][matched]
        pd.DataFrame({
            "neg_id": [f"E{pass_number}_{i:05d}" for i in range(int(matched.sum()))],
            "source_promoter": names, "split": "train", "seq": sequences,
            "chrom": [chrom_names[pool["chrom_index"][r]] for r in row[matched]], "start": pool["start"][row[matched]],
            "strand": np.where(strand[matched] == 1, "+", "-"), "extra_pass": pass_number,
        }).to_csv(OUT / f"recipe_d_v2_extra_pass{pass_number}.csv", index=False)
        by_quartile = {f"Q{q + 1}": float(matched[quartile[selected] == q].mean()) for q in range(4)}
        report["passes"].append({"pass": pass_number, "matched": int(matched.sum()), "of": int(len(selected)),
                                 "by_quartile": by_quartile, "largest_bias_per_round": history})
        print(f"pass {pass_number}: {int(matched.sum())} of {len(selected)} matched, by quartile {by_quartile}, "
              f"bias {[round(h, 3) for h in history]}", flush=True)
    (OUT / "recipe_d_v2_extra_report.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
