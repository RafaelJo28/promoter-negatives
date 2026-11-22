"""Pilot for Recipe D (proposal Ch. V C, "Pilot and freeze"). Uses the train split only.

Usage: python scripts/run_pilot.py [--pool PATH]  (default: the pool named by configs/config.yaml)
Reads:  configs/config.yaml, splits/human_split_v1.csv, hg38, the candidate pool
Writes: data/processed/pilot_report.json
It does three jobs and never uses Recipe D results to set a limit:
  1. Yardstick: the matching statistics between two random halves of the train promoters. A limit below the
     yardstick is raised to it, rounded up to the next 0.01.
  2. Candidate counts and a trial selection per promoter-GC quartile, at the Tier 1 and Tier 2 calipers.
  3. Sensitivity: the first six criteria applied to a set whose G and C targets are shifted by -0.20 SD.
Train promoters are relabelled 70/15/15 into pseudo train/val/test (by group) so the composition classifier
has held-out data inside the train split.
"""
import argparse
import json
import math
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
from recipes.recipe_d import NO_PARTNER, PoolIndex, count_candidates, fetch_partner_sequences, select_partners  # noqa: E402
from recipes.windows import load_real_windows  # noqa: E402

OUT = ROOT / "data" / "processed"
SEED = 20260123
N_HALVINGS = 200
N_CLASSIFIER_HALVINGS = 20
SHIFT_SD = -0.20
SHIFTED_VALUES = slice(0, 6)


def load_limits(cfg):
    return {name: (pair["tier1"], pair["tier2"]) for name, pair in cfg["matching"]["limits"].items()}


def pseudo_splits_by_group(group_ids, rng):
    groups = np.unique(group_ids)
    rng.shuffle(groups)
    cut_train, cut_val = int(0.70 * len(groups)), int(0.85 * len(groups))
    label = {}
    for position, group in enumerate(groups):
        label[group] = "train" if position < cut_train else ("val" if position < cut_val else "test")
    return np.array([label[g] for g in group_ids])


def random_group_halves(group_ids, rng):
    groups = np.unique(group_ids)
    in_a = set(groups[rng.random(len(groups)) < 0.5].tolist())
    return np.array([g in in_a for g in group_ids])


def round_up_to_hundredth(value):
    return math.ceil(round(value * 100, 9)) / 100


def worst_value(smd_by_name):
    return max(abs(v) for v in smd_by_name.values())


def yardstick(real_table, dinuc_table, features, pseudo_split, group_ids, edges, rng):
    """95th percentile, over random halvings, of the worst value of each criterion between two halves."""
    worst = {"smd_mean": [], "ks": [], "smd_strata": [], "smd_dinuc": [], "composition_auroc_upper": []}
    for repeat in range(N_HALVINGS):
        in_a = random_group_halves(group_ids, rng)
        a, b = real_table[in_a], real_table[~in_a]
        comparison = MT.compare_columns(a, b, MT.MATCHED_VALUES)
        worst["smd_mean"].append(max(abs(v["smd"]) for v in comparison.values()))
        worst["ks"].append(max(v["ks"] for v in comparison.values()))
        worst["smd_strata"].append(worst_value(MT.strata_smd(a, b, edges)))
        dinuc_a, dinuc_b = dinuc_table[in_a], dinuc_table[~in_a]
        worst["smd_dinuc"].append(max(abs(MT.smd_to_real(dinuc_a[c].to_numpy(), dinuc_b[c].to_numpy())) for c in dinuc_table.columns))
        if repeat < N_CLASSIFIER_HALVINGS:
            result = MT.composition_classifier(features[in_a], features[~in_a], pseudo_split[in_a], pseudo_split[~in_a], n_boot=300)
            worst["composition_auroc_upper"].append(result["auroc_upper_95"])
        if (repeat + 1) % 50 == 0:
            print(f"  yardstick halving {repeat + 1}/{N_HALVINGS}", flush=True)
    return {k: {"median": float(np.median(v)), "p95": float(np.percentile(v, 95)), "n": len(v)} for k, v in worst.items()}


def propose_limits(limits, yard):
    """Raise any limit that sits below the yardstick to the yardstick rounded up to 0.01."""
    proposed, changes = {}, []
    for name, (tier1, tier2) in limits.items():
        key = "smd_mean" if name == "smd_cd" else name
        if key not in yard:
            proposed[name] = (tier1, tier2)
            continue
        level = yard[key]["p95"]
        new = []
        for tier, limit in (("tier1", tier1), ("tier2", tier2)):
            raised = round_up_to_hundredth(level) if level > limit else limit
            new.append(raised)
            if raised != limit:
                changes.append({"limit": name, "tier": tier, "from": limit, "to": raised, "yardstick_p95": level})
        proposed[name] = tuple(new)
    return proposed, changes


def quartile_summary(values, quartile):
    summary = {}
    for q in range(4):
        v = values[quartile == q]
        summary[f"Q{q + 1}"] = {"n": int(len(v)), "share_with_any": float((v >= 1).mean()),
                               "share_with_3_or_more": float((v >= 3).mean()), "median": float(np.median(v)),
                               "mean": float(v.mean())}
    return summary


def coverage_summary(partner_row, quartile):
    matched = partner_row != NO_PARTNER
    return {"overall": float(matched.mean()), **{f"Q{q + 1}": float(matched[quartile == q].mean()) for q in range(4)}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", default=None, help="default: the pool named by configs/config.yaml")
    args = ap.parse_args()
    rng = np.random.default_rng(SEED)
    cfg = yaml.safe_load(open(ROOT / "configs" / "config.yaml"))
    limits = load_limits(cfg)
    calipers = cfg["matching"]["caliper_sd"]

    real_all = load_real_windows(ROOT)
    real_counts, _ = window_zone_counts(sequences_to_rows(list(real_all["seq"])))
    scale = zone_value_scale(real_counts)
    pool_path = args.pool or f"data/processed/{pool_name(cfg['recipe_d']['candidate_stride'], cfg['recipe_d']['candidate_box_caliper_sd'])}.npz"
    pool = np.load(ROOT / pool_path)
    assert np.allclose(pool["scale"], scale), "pool was built with a different promoter scale"

    gc_all = real_counts[:, 0:6].sum(axis=1) / 601
    edges_all = MT.gc_quartile_edges(gc_all)
    train_mask = (real_all["split"] == "train").to_numpy()
    train = real_all[train_mask].reset_index(drop=True)
    train_counts = real_counts[train_mask]
    quartile_train = MT.gc_quartile(gc_all[train_mask], edges_all)
    group_ids = train["group_id"].to_numpy()
    pseudo = pseudo_splits_by_group(group_ids, rng)
    print(f"train promoters: {len(train)}   pseudo splits: {dict(zip(*np.unique(pseudo, return_counts=True)))}")

    print("job 1: yardstick", flush=True)
    real_table = MT.matching_table(train["seq"])
    dinuc_table = MT.dinucleotide_table(train["seq"])
    features = MT.composition_features(train["seq"])
    edges_train = MT.gc_quartile_edges((real_table["g"] + real_table["c"]).to_numpy())
    yard = yardstick(real_table, dinuc_table, features, pseudo, group_ids, edges_train, rng)
    proposed, changes = propose_limits(limits, yard)

    print("job 2: candidate counts and trial selection", flush=True)
    index = PoolIndex(pool["chrom_index"], pool["start"], pool["counts"], pool["scale"], int(pool["stride"]))
    targets = counts_to_zone_values(train_counts) / scale
    candidate_counts, trial_coverage = {}, {}
    for tier in ("tier1", "tier2"):
        caliper = calipers[tier]
        row, _, _, n_candidates = select_partners(index, targets, caliper)
        candidate_counts[tier] = quartile_summary(n_candidates, quartile_train)
        trial_coverage[tier] = coverage_summary(row, quartile_train)
        print(f"  {tier} caliper {caliper}: trial coverage {trial_coverage[tier]}", flush=True)

    print("job 3: sensitivity to a -0.20 SD shift in G and C", flush=True)
    shifted = targets.copy()
    shifted[:, SHIFTED_VALUES] += SHIFT_SD
    row, strand, _, _ = select_partners(index, shifted, calipers["tier1"])
    matched = row != NO_PARTNER
    genome = Fasta(str(ROOT / cfg["paths"]["hg38_fasta"]))
    chrom_names = [str(c) for c in pool["chroms"]]
    seqs = fetch_partner_sequences(genome, chrom_names, pool["chrom_index"], pool["start"], row[matched], strand[matched])
    shifted_neg = pd.DataFrame({
        "source_promoter": train["epd_name"][matched].to_numpy(),
        "split": pseudo[matched],
        "seq": seqs,
    })
    real_pilot = pd.DataFrame({"epd_name": train["epd_name"], "split": pseudo, "seq": train["seq"]})
    sensitivity = MT.evaluate_negative_set(real_pilot, shifted_neg, limits, n_boot=300)
    sensitivity_summary = {
        "n_matched": int(matched.sum()),
        "flagged_beyond_tier2": sensitivity["flagged_beyond_tier2"],
        "criteria": sensitivity["criteria"],
        "classifier": sensitivity["classifier"],
    }
    print("  flagged beyond Tier 2:", sensitivity["flagged_beyond_tier2"], flush=True)

    report = {
        "seed": SEED, "pool": pool_path, "n_train_promoters": int(len(train)),
        "yardstick": yard, "limits_in_config": {k: list(v) for k, v in limits.items()},
        "proposed_limits": {k: list(v) for k, v in proposed.items()}, "limit_changes": changes,
        "candidate_counts_per_gc_quartile": candidate_counts, "trial_coverage": trial_coverage,
        "sensitivity_shift_sd": SHIFT_SD, "sensitivity": sensitivity_summary,
    }
    (OUT / "pilot_report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps({k: report[k] for k in ("yardstick", "limit_changes", "trial_coverage", "sensitivity")}, indent=2))


if __name__ == "__main__":
    main()
