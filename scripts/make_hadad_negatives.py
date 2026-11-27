"""Build the two Hadad-style negative sets (HS partial shuffle, HF random fragment), one per Recipe D promoter (docs/autonomous_decisions.md A68, step 1).

Usage (Phase 1 venv): python scripts/make_hadad_negatives.py
Reads:  configs/config.yaml, splits/human_split_v1.csv, data/raw/hg38.fa, data/processed/recipe_d_v2_tier2.csv (which promoters have a Recipe D partner)
Writes: data/processed/recipe_hadad_shuffle_v1.csv    (neg_id, source_promoter, split, seq)
        data/processed/recipe_hadad_fragment_v1.csv   (neg_id, source_promoter, split, seq, chrom, centre, strand)
        data/processed/recipe_hadad_report.json
Each negative inherits the split of its source promoter. Fragments keep 600 letters from every EPDnew promoter centre (all rows of the split file, not only the covered
ones) and from earlier fragments, and nothing else, as in the original. Promoters are processed in split-file order, so the result is the same on every run.
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from pyfaidx import Fasta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from recipes.features import window_features  # noqa: E402
from recipes.hadad_negatives import CHUNK_SIZE, MIN_CENTRE_DISTANCE, distance_to_nearest_centre, draw_fragment, partial_shuffle  # noqa: E402
from recipes.windows import get_window  # noqa: E402

PROCESSED = ROOT / "data" / "processed"


def sorted_promoter_centres_by_chromosome(split_table):
    centres = {}
    for chromosome, group in split_table.groupby("chrom"):
        centres[chromosome] = sorted(int(position) for position in group["tss0"])
    return centres


def changed_chunk_count(window, negative):
    return sum(window[i * CHUNK_SIZE:(i + 1) * CHUNK_SIZE].upper() != negative[i * CHUNK_SIZE:(i + 1) * CHUNK_SIZE].upper()
               for i in range(len(window) // CHUNK_SIZE))


def build_partial_shuffles(covered, genome, seed):
    rows = []
    for number, promoter in enumerate(covered.itertuples(index=False)):
        window = get_window(genome, promoter.chrom, int(promoter.tss0), promoter.strand)
        rng = random.Random(f"{seed}|HS|{promoter.epd_name}|{promoter.tss0}")
        negative = partial_shuffle(window, rng)
        rows.append({"neg_id": f"HS{number:05d}", "source_promoter": promoter.epd_name, "split": promoter.split, "seq": negative, "source_window": window})
    return rows


def build_fragments(covered, split_table, genome, seed):
    taken_by_chromosome = sorted_promoter_centres_by_chromosome(split_table)
    rows = []
    for number, promoter in enumerate(covered.itertuples(index=False)):
        rng = random.Random(f"{seed}|HF|{promoter.epd_name}|{promoter.tss0}")
        drawn = draw_fragment(genome, promoter.chrom, taken_by_chromosome[promoter.chrom], rng)
        if drawn is None:
            raise SystemExit(f"no free place for a fragment on {promoter.chrom}, promoter {promoter.epd_name}")
        window, centre, strand = drawn
        rows.append({"neg_id": f"HF{number:05d}", "source_promoter": promoter.epd_name, "split": promoter.split, "seq": window,
                     "chrom": promoter.chrom, "centre": centre, "strand": strand})
    return rows


def report_partial_shuffles(rows):
    changed_counts, identical_shares, same_letters, same_last, same_mask = [], [], 0, 0, 0
    for row in rows:
        window, negative = row["source_window"], row["seq"]
        changed_counts.append(changed_chunk_count(window, negative))
        identical_shares.append(sum(a.upper() == b.upper() for a, b in zip(window, negative)) / len(window))
        same_letters += int(Counter(window.upper()) == Counter(negative.upper()))
        same_last += int(window[-1].upper() == negative[-1].upper())
        same_mask += int([x.islower() for x in window] == [x.islower() for x in negative])
    n = len(rows)
    return {"n_negatives": n, "same_letter_counts": same_letters, "last_letter_kept": same_last, "mask_kept": same_mask,
            "changed_chunks": {str(k): v for k, v in sorted(Counter(changed_counts).items())},
            "mean_identical_position_share": float(np.mean(identical_shares)), "identical_to_source": sum(c == 0 for c in changed_counts)}


def report_fragments(rows, split_table, promoter_windows):
    positive_centres = sorted_promoter_centres_by_chromosome(split_table)
    nearest_to_promoter = [distance_to_nearest_centre(row["centre"], positive_centres[row["chrom"]]) for row in rows]
    fragment_centres = {chromosome: sorted(row["centre"] for row in rows if row["chrom"] == chromosome) for chromosome in positive_centres}
    nearest_to_fragment = []
    for row in rows:
        others = [c for c in fragment_centres[row["chrom"]] if c != row["centre"]]
        nearest_to_fragment.append(distance_to_nearest_centre(row["centre"], others))
    fragment_features = [window_features(row["seq"]) for row in rows]
    promoter_features = [window_features(window) for window in promoter_windows]
    return {"n_negatives": len(rows), "with_unknown_letter": sum("N" in row["seq"].upper() for row in rows),
            "closest_to_a_promoter_centre": int(min(nearest_to_promoter)),
            "closest_to_another_fragment": int(min(d for d in nearest_to_fragment if d is not None)),
            "rule_distance": MIN_CENTRE_DISTANCE, "strand_counts": dict(Counter(row["strand"] for row in rows)),
            "mean_gc_fragments": float(np.mean([f["gc"] for f in fragment_features])), "mean_gc_promoters": float(np.mean([f["gc"] for f in promoter_features])),
            "mean_cpg_fragments": float(np.mean([f["cpg"] for f in fragment_features])), "mean_cpg_promoters": float(np.mean([f["cpg"] for f in promoter_features]))}


def main():
    config = yaml.safe_load(open(ROOT / "configs" / "config.yaml"))
    seed = config["project"]["base_seed"]
    genome = Fasta(str(ROOT / config["paths"]["hg38_fasta"]))
    split_table = pd.read_csv(ROOT / "splits" / "human_split_v1.csv")
    covered_names = set(pd.read_csv(PROCESSED / "recipe_d_v2_tier2.csv", usecols=["source_promoter"])["source_promoter"])
    covered = split_table[split_table["epd_name"].isin(covered_names)]
    print(f"{len(covered)} covered promoters")

    shuffle_rows = build_partial_shuffles(covered, genome, seed)
    fragment_rows = build_fragments(covered, split_table, genome, seed)
    promoter_windows = [row["source_window"] for row in shuffle_rows]

    columns = ["neg_id", "source_promoter", "split", "seq"]
    pd.DataFrame(shuffle_rows)[columns].to_csv(PROCESSED / "recipe_hadad_shuffle_v1.csv", index=False)
    pd.DataFrame(fragment_rows)[columns + ["chrom", "centre", "strand"]].to_csv(PROCESSED / "recipe_hadad_fragment_v1.csv", index=False)
    report = {"seed": int(seed), "shuffle": report_partial_shuffles(shuffle_rows), "fragment": report_fragments(fragment_rows, split_table, promoter_windows)}
    (PROCESSED / "recipe_hadad_report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
