"""Build Recipe D v2: natural genomic partners for the lower-GC promoters, chosen on all 96 composition values.

Usage: python scripts/make_recipe_d_v2.py --tier tier1|tier2 [--balance-rounds N]   (default: config_v2.yaml; 0 = nearest only)
       python scripts/make_recipe_d_v2.py --tier tier2 --shift-gc-sd -0.20   (sensitivity set: G and C targets moved by that
              many SD, written as recipe_d_v2_sensitivity_<tier>.* so the checks can be shown to flag a mismatch)
Reads:  configs/config.yaml, configs/config_v2.yaml, splits/human_split_v1.csv, hg38,
        data/processed/<pool>.npz and <pool>_ext.npz
Writes: data/processed/population_v2.csv                   (epd_name, split, gc, gc_quartile: the promoters under study)
        data/processed/recipe_d_v2_<tier>.csv              (neg_id, source_promoter, split, seq, chrom, start, strand)
        data/processed/recipe_d_v2_<tier>_unmatched.csv
        data/processed/recipe_d_v2_<tier>_report.json
Differences from scripts/make_recipe_d.py: only promoters at or below the GC cutoff are matched, and among the windows inside
the caliper on the 12 matched values the nearest on all 96 composition values (12 matched, 48 zone dinucleotide, 36 profile) is
chosen, after the promoters' targets have been moved against the bias each GC quartile of the previous round left
(recipes/balanced_selection.py). The caliper SD stays the SD among all 29,597 promoters, because the candidate pool was
filtered with it (repeat fractions vary more among low-GC promoters, so a caliper in their own SD could reach windows the pool
dropped). The 84 extra values are standardized by their SD among the promoters under study. Selection is deterministic.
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
from recipes.balanced_selection import select_partners_balanced  # noqa: E402
from recipes.candidate_pool import counts_to_zone_values, sequences_to_rows, window_zone_counts, zone_value_scale  # noqa: E402
from recipes.extended_features import REVERSE_DINUCLEOTIDE_COLUMNS, extra_values  # noqa: E402
from recipes.recipe_d import NO_PARTNER, REVERSE, PoolIndex, fetch_partner_sequences  # noqa: E402
from recipes.windows import load_real_windows  # noqa: E402

OUT = ROOT / "data" / "processed"
CHECK_SAMPLE = 300


def candidate_vectors_function(index, extended, extra_sd):
    """candidate_vectors for select_partners_balanced: the 12 standardized matched values then the 84 standardized extras."""
    def candidate_vectors(rows, strand):
        dinucleotide = extended["zone_dinucleotide"][rows]
        if strand == REVERSE:
            dinucleotide = dinucleotide[:, REVERSE_DINUCLEOTIDE_COLUMNS]
            profile = extended["profile_reverse"][rows]
        else:
            profile = extended["profile_forward"][rows]
        return np.hstack([index.points[strand][rows], extra_values(dinucleotide, profile) / extra_sd])
    return candidate_vectors


def check_stored_values_against_sequences(extended, rows, strands, sequences):
    """The extra values stored for the chosen windows must equal the ones computed from the fetched sequences."""
    pick = np.linspace(0, len(rows) - 1, min(CHECK_SAMPLE, len(rows))).astype(int)
    from_sequences = MT.composition_features([sequences[i] for i in pick]).to_numpy()[:, 12:]
    stored = []
    for i in pick:
        reverse = strands[i] == REVERSE
        dinucleotide = extended["zone_dinucleotide"][rows[i]][None, :]
        if reverse:
            dinucleotide = dinucleotide[:, REVERSE_DINUCLEOTIDE_COLUMNS]
        profile = extended["profile_reverse" if reverse else "profile_forward"][rows[i]][None, :]
        stored.append(extra_values(dinucleotide, profile)[0])
    assert np.allclose(np.array(stored), from_sequences), "stored extra values differ from the chosen sequences"


def prepare_v2(cfg, cfg2):
    """The promoters under study, the candidate pool with its index, and the standardized target vectors (no side effects)."""
    real_all = load_real_windows(ROOT)
    counts_all, _ = window_zone_counts(sequences_to_rows(list(real_all["seq"])))
    gc_all = counts_all[:, 0:6].sum(axis=1) / 601
    cutoff = float(np.quantile(gc_all, cfg2["population"]["gc_percentile_max"] / 100))
    in_population = gc_all <= cutoff
    real = real_all[in_population].reset_index(drop=True)
    counts = counts_all[in_population]
    gc = gc_all[in_population]
    quartile = MT.gc_quartile(gc, MT.gc_quartile_edges(gc))

    pool_stem = cfg2["extended_matching"]["pool"]
    pool = np.load(OUT / f"{pool_stem}.npz")
    extended = dict(np.load(OUT / f"{pool_stem}_ext.npz"))
    assert extended["start_checksum"] == int(pool["start"].astype(np.int64).sum()), "extended file belongs to another pool"
    scale = pool["scale"]
    assert np.allclose(scale, zone_value_scale(counts_all)), "pool was built with a different promoter scale"

    index = PoolIndex(pool["chrom_index"], pool["start"], pool["counts"], scale, int(pool["stride"]))
    targets = counts_to_zone_values(counts) / scale
    extra_targets_raw = MT.composition_features(real["seq"]).to_numpy()[:, 12:]
    extra_sd = extra_targets_raw.std(axis=0, ddof=1)
    target_vectors = np.hstack([targets, extra_targets_raw / extra_sd])
    return {"real": real, "gc": gc, "quartile": quartile, "cutoff": cutoff, "n_all": len(real_all), "pool": pool,
            "pool_stem": pool_stem, "extended": extended, "index": index, "targets": targets, "target_vectors": target_vectors,
            "extra_sd": extra_sd}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tier", choices=["tier1", "tier2"], required=True)
    ap.add_argument("--balance-rounds", type=int, default=None)
    ap.add_argument("--shift-gc-sd", type=float, default=0.0)
    args = ap.parse_args()
    stem = f"recipe_d_v2_sensitivity_{args.tier}" if args.shift_gc_sd else f"recipe_d_v2_{args.tier}"

    cfg = yaml.safe_load(open(ROOT / "configs" / "config.yaml"))
    cfg2 = yaml.safe_load(open(ROOT / "configs" / "config_v2.yaml"))
    caliper = cfg["matching"]["caliper_sd"][args.tier]
    balance = cfg2["extended_matching"]
    rounds = balance["balance_rounds"] if args.balance_rounds is None else args.balance_rounds

    context = prepare_v2(cfg, cfg2)
    real, gc, quartile, cutoff = context["real"], context["gc"], context["quartile"], context["cutoff"]
    pool, pool_stem, extended, index = context["pool"], context["pool_stem"], context["extended"], context["index"]
    targets, target_vectors, extra_sd = context["targets"], context["target_vectors"], context["extra_sd"]
    pd.DataFrame({"epd_name": real["epd_name"], "split": real["split"], "gc": gc, "gc_quartile": quartile + 1}).to_csv(
        OUT / "population_v2.csv", index=False)
    print(f"population: {len(real)} of {context['n_all']} promoters with GC <= {cutoff:.4f}")
    targets[:, :6] += args.shift_gc_sd
    target_vectors[:, :6] += args.shift_gc_sd
    row, strand, distance, n_candidates, history = select_partners_balanced(
        index, targets, caliper, candidate_vectors_function(index, extended, extra_sd), target_vectors, quartile, rounds,
        damping=balance["balance_damping"], tolerance=balance["balance_tolerance"])
    matched = row != NO_PARTNER
    print(f"largest mean bias over quartiles and values, per round: {[round(h, 3) for h in history]}")
    print(f"{args.tier} (caliper {caliper} SD): {int(matched.sum())} of {len(real)} promoters have a partner")

    genome = Fasta(str(ROOT / cfg["paths"]["hg38_fasta"]))
    chrom_names = [str(c) for c in pool["chroms"]]
    sequences = fetch_partner_sequences(genome, chrom_names, pool["chrom_index"], pool["start"], row[matched], strand[matched])
    check_stored_values_against_sequences(extended, row[matched], strand[matched], sequences)
    chosen = pd.DataFrame({
        "neg_id": [f"D{i:05d}" for i in range(int(matched.sum()))],
        "source_promoter": real["epd_name"][matched].to_numpy(),
        "split": real["split"][matched].to_numpy(),
        "seq": sequences,
        "chrom": [chrom_names[pool["chrom_index"][r]] for r in row[matched]],
        "start": pool["start"][row[matched]],
        "strand": np.where(strand[matched] == 1, "+", "-"),
    })
    chosen.to_csv(OUT / f"{stem}.csv", index=False)
    pd.DataFrame({"epd_name": real["epd_name"][~matched], "split": real["split"][~matched],
                  "gc_quartile": quartile[~matched] + 1, "n_candidates": n_candidates[~matched]}).to_csv(
        OUT / f"{stem}_unmatched.csv", index=False)
    report = {
        "tier": args.tier, "caliper_sd": caliper, "shift_gc_sd": args.shift_gc_sd, "gc_cutoff": cutoff, "pool": pool_stem,
        "n_population": int(len(real)), "n_matched": int(matched.sum()),
        "coverage": {"overall": float(matched.mean()), **{f"Q{q + 1}": float(matched[quartile == q].mean()) for q in range(4)}},
        "split_counts": {k: int(v) for k, v in chosen["split"].value_counts().items()},
        "strand_counts": {k: int(v) for k, v in chosen["strand"].value_counts().items()},
        "median_euclidean_distance_96": float(np.nanmedian(distance)),
        "balance_rounds_max": rounds, "balance_damping": balance["balance_damping"], "balance_tolerance": balance["balance_tolerance"],
        "largest_bias_per_round": history,
    }
    (OUT / f"{stem}_report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
