import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import analysis_position_signal_ladder as ladder  # noqa: E402


def brute_force_counts(window, k, width):
    regions = len(window) // width
    counts = {}
    for start in range(regions * width - k + 1):
        key = (start // width, tuple(window[start:start + k]))
        counts[key] = counts.get(key, 0) + 1
    return counts


def test_region_counts_match_a_brute_force_count():
    rng = np.random.default_rng(1)
    windows = rng.integers(0, 4, size=(5, 103), dtype=np.uint8)
    k, width = 3, 25
    counts = ladder.kmer_counts_by_region(windows, k, width)
    for row, window in enumerate(windows):
        expected = brute_force_counts(list(window), k, width)
        for (region, kmer), n in expected.items():
            kmer_id = int(kmer[0]) * 16 + int(kmer[1]) * 4 + int(kmer[2])
            assert counts[row, region * 4 ** k + kmer_id] == n
        assert counts[row].sum() == sum(expected.values())


def test_whole_window_counts_sum_to_the_number_of_kmers():
    windows = np.random.default_rng(2).integers(0, 4, size=(4, 561), dtype=np.uint8)
    assert (ladder.kmer_counts_by_region(windows, 4, None).sum(axis=1) == 561 - 4 + 1).all()


def test_canonical_map_merges_a_kmer_with_its_reverse_complement():
    compressed = ladder.canonical_kmer_map(2)
    assert len(set(compressed)) == 10
    aa, tt, ac, gt, ca = 0 * 4 + 0, 3 * 4 + 3, 0 * 4 + 1, 2 * 4 + 3, 1 * 4 + 0
    assert compressed[aa] == compressed[tt]
    assert compressed[ac] == compressed[gt]
    assert compressed[ac] != compressed[ca]


def test_strand_merged_counts_do_not_change_when_every_window_is_reverse_complemented():
    windows = np.random.default_rng(3).integers(0, 4, size=(6, 200), dtype=np.uint8)
    flipped = 3 - windows[:, ::-1]
    merged = ladder.kmer_counts_by_region(windows, 2, None, canonical=True)
    merged_flipped = ladder.kmer_counts_by_region(flipped, 2, None, canonical=True)
    assert np.array_equal(merged, merged_flipped)
