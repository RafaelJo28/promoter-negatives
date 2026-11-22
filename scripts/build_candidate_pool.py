"""Cut hg38 into 601-letter windows and keep the usable Recipe D candidates.

Usage: python scripts/build_candidate_pool.py [--stride S] [--box-caliper C]
       Defaults come from configs/config.yaml (recipe_d.candidate_stride, candidate_box_caliper_sd).
       --box-caliper 0 turns the filter off.
Reads:  configs/config.yaml, splits/human_split_v1.csv, data/raw/hg38.fa,
        data/processed/tss_exclusions.tsv
Writes: data/processed/candidate_pool_stride<S>_<all|box<CC>>.npz  (chrom_index, start, counts, scale)
        data/processed/candidate_pool_stride<S>_<all|box<CC>>_report.json
Windows start at index 0 of each of the 24 main chromosomes, every <stride> letters. The default stride
of 601 gives a non-overlapping tiling, and the leftover tail is dropped. A smaller stride gives
overlapping windows, so overlaps must be prevented when partners are selected.
A window is dropped when its centre lies in a TSS exclusion interval or it holds any non-ACGT letter.
With --box-caliper, a window is also dropped unless some real promoter is within that many SD on all 12
matched values on at least one strand. Sequences are not stored: the 12 matching counts are enough, and
the reverse strand is derived from them (recipes.candidate_pool.reverse_strand_counts).
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
import yaml
from numpy.lib.stride_tricks import sliding_window_view
from pyfaidx import Fasta
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from recipes.candidate_pool import (  # noqa: E402
    COUNT_COLUMNS, counts_to_zone_values, inside_any_promoter_box, pool_name, sequences_to_rows,
    window_zone_counts, zone_value_scale)
from recipes.features import WINDOW_LENGTH  # noqa: E402
from recipes.tss_exclusions import MAIN_CHROMS  # noqa: E402
from recipes.windows import HALF, load_real_windows  # noqa: E402

OUT = ROOT / "data" / "processed"
CHUNK_WINDOWS = 50_000


def read_exclusion_intervals(path):
    by_chrom = {chrom: ([], []) for chrom in MAIN_CHROMS}
    with open(path) as f:
        reader = csv.reader(f, delimiter="\t")
        next(reader)
        for chrom, start, end in reader:
            by_chrom[chrom][0].append(int(start))
            by_chrom[chrom][1].append(int(end))
    return {chrom: (np.array(s), np.array(e)) for chrom, (s, e) in by_chrom.items()}


def centres_inside_intervals(centres, interval_starts, interval_ends):
    position = np.searchsorted(interval_starts, centres, side="right") - 1
    in_interval = position >= 0
    safe_position = np.clip(position, 0, len(interval_ends) - 1)
    return in_interval & (centres < interval_ends[safe_position])


def windows_of_one_chromosome(sequence_bytes, stride, interval_starts, interval_ends, box_filter):
    windows = sliding_window_view(sequence_bytes, WINDOW_LENGTH)[::stride]
    kept_starts, kept_counts = [], []
    stats = {"windows": len(windows), "near_tss": 0, "non_acgt": 0, "outside_box": 0}
    for first in range(0, len(windows), CHUNK_WINDOWS):
        chunk = windows[first:first + CHUNK_WINDOWS]
        starts = (first + np.arange(len(chunk))) * stride
        counts, has_non_acgt = window_zone_counts(chunk)
        near_tss = centres_inside_intervals(starts + HALF, interval_starts, interval_ends)
        stats["near_tss"] += int(near_tss.sum())
        stats["non_acgt"] += int(has_non_acgt.sum())
        usable = ~near_tss & ~has_non_acgt
        if box_filter is not None and usable.any():
            in_box = np.zeros(len(chunk), dtype=bool)
            in_box[usable] = box_filter(counts[usable])
            stats["outside_box"] += int((usable & ~in_box).sum())
            usable &= in_box
        kept_starts.append(starts[usable].astype(np.int32))
        kept_counts.append(counts[usable])
    stats["kept"] = sum(len(s) for s in kept_starts)
    return np.concatenate(kept_starts), np.vstack(kept_counts), stats


def build_promoter_box_filter(caliper):
    real = load_real_windows(ROOT)
    real_counts, _ = window_zone_counts(sequences_to_rows(list(real["seq"])))
    scale = zone_value_scale(real_counts)
    tree = cKDTree(counts_to_zone_values(real_counts) / scale)

    def box_filter(counts):
        return inside_any_promoter_box(counts, tree, scale, caliper)

    return box_filter, scale


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stride", type=int, default=None)
    ap.add_argument("--box-caliper", type=float, default=None)
    args = ap.parse_args()

    cfg = yaml.safe_load(open(ROOT / "configs" / "config.yaml"))
    stride = args.stride or cfg["recipe_d"]["candidate_stride"]
    box_caliper = cfg["recipe_d"]["candidate_box_caliper_sd"] if args.box_caliper is None else args.box_caliper
    box_caliper = box_caliper or None
    stem = pool_name(stride, box_caliper)
    genome = Fasta(str(ROOT / cfg["paths"]["hg38_fasta"]))
    intervals = read_exclusion_intervals(OUT / "tss_exclusions.tsv")
    if box_caliper is None:
        box_filter, scale = None, np.zeros(12)
    else:
        box_filter, scale = build_promoter_box_filter(box_caliper)

    all_chrom_index, all_starts, all_counts, per_chrom = [], [], [], {}
    for chrom_index, chrom in enumerate(MAIN_CHROMS):
        sequence_bytes = np.frombuffer(genome[chrom][:].seq.encode("ascii"), dtype=np.uint8)
        starts, counts, stats = windows_of_one_chromosome(
            sequence_bytes, stride, *intervals[chrom], box_filter)
        per_chrom[chrom] = stats
        all_chrom_index.append(np.full(len(starts), chrom_index, dtype=np.uint8))
        all_starts.append(starts)
        all_counts.append(counts)
        print(f"{chrom:>5}  {stats}", flush=True)

    np.savez_compressed(
        OUT / f"{stem}.npz",
        chrom_index=np.concatenate(all_chrom_index),
        start=np.concatenate(all_starts),
        counts=np.vstack(all_counts),
        scale=scale,
        stride=stride,
        count_columns=np.array(COUNT_COLUMNS),
        chroms=np.array(MAIN_CHROMS),
    )
    totals = {key: sum(s[key] for s in per_chrom.values()) for key in ("windows", "near_tss", "non_acgt", "outside_box", "kept")}
    report = {"stride": stride, "box_caliper": box_caliper, "totals": totals, "per_chromosome": per_chrom}
    (OUT / f"{stem}_report.json").write_text(json.dumps(report, indent=2))
    print("TOTAL", totals)


if __name__ == "__main__":
    main()
