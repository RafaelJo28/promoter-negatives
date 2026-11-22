"""Add the 84 extra composition values to the windows of an existing Recipe D candidate pool.

Usage: python scripts/build_pool_extended_features.py [--pool candidate_pool_stride100_box35]
Reads:  configs/config.yaml, data/raw/hg38.fa, data/processed/<pool>.npz (chrom_index, start)
Writes: data/processed/<pool>_ext.npz  (zone_dinucleotide, profile_forward, profile_reverse, start_checksum)
The windows are the pool's windows, in the pool's order, so row i here is row i of the pool. See recipes/extended_features.py.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import yaml
from numpy.lib.stride_tricks import sliding_window_view
from pyfaidx import Fasta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from recipes.extended_features import (  # noqa: E402
    N_PROFILE, N_ZONE_DINUC, profile_counts, reverse_complement_rows, zone_dinucleotide_counts)
from recipes.features import WINDOW_LENGTH  # noqa: E402

OUT = ROOT / "data" / "processed"
CHUNK_WINDOWS = 50_000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", default="candidate_pool_stride100_box35")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(ROOT / "configs" / "config.yaml"))
    genome = Fasta(str(ROOT / cfg["paths"]["hg38_fasta"]))
    pool = np.load(OUT / f"{args.pool}.npz")
    chrom_index, start, chroms = pool["chrom_index"], pool["start"], [str(c) for c in pool["chroms"]]
    n = len(start)
    zone_dinucleotide = np.empty((n, N_ZONE_DINUC), dtype=np.uint8)
    profile_forward = np.empty((n, N_PROFILE), dtype=np.uint8)
    profile_reverse = np.empty((n, N_PROFILE), dtype=np.uint8)

    for ci, chrom in enumerate(chroms):
        pool_rows = np.flatnonzero(chrom_index == ci)
        sequence_bytes = np.frombuffer(genome[chrom][:].seq.encode("ascii"), dtype=np.uint8)
        windows = sliding_window_view(sequence_bytes, WINDOW_LENGTH)
        for first in range(0, len(pool_rows), CHUNK_WINDOWS):
            rows_in_pool = pool_rows[first:first + CHUNK_WINDOWS]
            letters = windows[start[rows_in_pool]]
            zone_dinucleotide[rows_in_pool] = zone_dinucleotide_counts(letters)
            profile_forward[rows_in_pool] = profile_counts(letters)
            profile_reverse[rows_in_pool] = profile_counts(reverse_complement_rows(letters))
        print(f"{chrom:>5}  {len(pool_rows)} windows", flush=True)

    np.savez_compressed(OUT / f"{args.pool}_ext.npz", zone_dinucleotide=zone_dinucleotide, profile_forward=profile_forward,
                        profile_reverse=profile_reverse, start_checksum=int(start.astype(np.int64).sum()))
    print("written", OUT / f"{args.pool}_ext.npz", "rows", n)


if __name__ == "__main__":
    main()
