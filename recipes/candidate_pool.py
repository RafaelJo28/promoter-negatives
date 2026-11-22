"""Matching counts for 601-letter windows, computed in bulk for the Recipe D candidate pool.

Windows are rows of ASCII bytes. Counts are per zone (recipes.features.ZONES) and follow
the column order in COUNT_COLUMNS: G, C, CpG (CG pairs inside the zone), soft-masked letters.
"""
import numpy as np

from recipes.features import WINDOW_LENGTH, ZONES

FEATURE_NAMES = ("g", "c", "cpg", "repeat")
COUNT_COLUMNS = [f"{name}_zone{k}" for name in FEATURE_NAMES for k in (1, 2, 3)]

_A, _C, _G, _T = (ord(letter) for letter in "ACGT")
_FIRST_LOWERCASE_BYTE = ord("a")
_CASE_BIT_MASK = 0xDF


def pool_name(stride, box_caliper):
    """File stem of a candidate pool, e.g. candidate_pool_stride100_box35. box_caliper None means no box filter."""
    box = "all" if box_caliper is None else f"box{round(box_caliper * 100)}"
    return f"candidate_pool_stride{stride}_{box}"


def sequences_to_rows(seqs):
    """Stack equal-length strings into an (n, length) uint8 array."""
    joined = "".join(seqs).encode("ascii")
    return np.frombuffer(joined, dtype=np.uint8).reshape(len(seqs), -1)


def window_zone_counts(rows):
    """Returns (int16 counts (n, 12), bool has_non_acgt (n,)) for an (n, 601) uint8 array."""
    assert rows.shape[1] == WINDOW_LENGTH
    upper = rows & _CASE_BIT_MASK
    is_c = upper == _C
    is_g = upper == _G
    is_acgt = is_c | is_g | (upper == _A) | (upper == _T)
    counts = np.empty((len(rows), 12), dtype=np.int16)
    for k, (start, end) in enumerate(ZONES):
        counts[:, k] = np.count_nonzero(is_g[:, start:end], axis=1)
        counts[:, 3 + k] = np.count_nonzero(is_c[:, start:end], axis=1)
        counts[:, 6 + k] = np.count_nonzero(is_c[:, start:end - 1] & is_g[:, start + 1:end], axis=1)
        counts[:, 9 + k] = np.count_nonzero(rows[:, start:end] >= _FIRST_LOWERCASE_BYTE, axis=1)
    has_non_acgt = ~is_acgt.all(axis=1)
    return counts, has_non_acgt


def counts_to_zone_values(counts):
    """The 12 matched values per window: zone G, C and repeat as fractions, zone CpG as a count."""
    zone_lengths = np.array([end - start for start, end in ZONES], dtype=float)
    values = counts.astype(float)
    for first_column in (0, 3, 9):
        values[:, first_column:first_column + 3] /= zone_lengths
    return values


def zone_value_scale(real_counts):
    """SD of each of the 12 matched values among the real promoters. Distances are measured in these units."""
    return counts_to_zone_values(real_counts).std(axis=0, ddof=1)


def inside_any_promoter_box(counts, promoter_tree, scale, caliper):
    """True where a window, on either strand, is within `caliper` SD of some promoter on all 12 values.

    `promoter_tree` is a scipy cKDTree over the promoters' values divided by `scale`.
    """
    slack = caliper * (1 + 1e-9)
    forward = counts_to_zone_values(counts) / scale
    reverse = counts_to_zone_values(reverse_strand_counts(counts)) / scale
    forward_distance, _ = promoter_tree.query(forward, p=np.inf, distance_upper_bound=slack, workers=4)
    reverse_distance, _ = promoter_tree.query(reverse, p=np.inf, distance_upper_bound=slack, workers=4)
    return np.isfinite(forward_distance) | np.isfinite(reverse_distance)


def reverse_strand_counts(counts):
    """Counts of each window's reverse complement. G and C swap, and zones 1 and 3 swap places."""
    g, c, cpg, repeat = (counts[:, 3 * i:3 * i + 3] for i in range(4))
    return np.hstack([c[:, ::-1], g[:, ::-1], cpg[:, ::-1], repeat[:, ::-1]])
