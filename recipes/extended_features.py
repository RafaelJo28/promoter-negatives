"""The 84 composition values of a window beyond the 12 matched ones (proposal Ch. V C, composition-only classifier).

They are 48 zone dinucleotide frequencies and 36 profile values (G fraction, C fraction and CpG count in each of 12 bins of
50 letters). Column order equals the last 84 columns of recipes.matching.composition_features, so a candidate's vector can be
compared with a promoter's.

Candidates are stored as uint8 counts: zone dinucleotide counts for the forward strand only (the reverse strand is a column
permutation of them) and profile counts for both strands (a reverse-strand window's bins start one letter later, so they
cannot be derived exactly).
"""
import numpy as np

from recipes.features import ZONES

N_PROFILE_BINS = 12
PROFILE_BIN = 50
N_ZONE_DINUC = 3 * 16
N_PROFILE = 3 * N_PROFILE_BINS
PAIRS_PER_ZONE = np.array([end - 1 - start for start, end in ZONES], dtype=float)

_BASE_CODE = np.full(256, 255, dtype=np.uint8)
for _code, _letter in enumerate("ACGT"):
    _BASE_CODE[ord(_letter)] = _code
    _BASE_CODE[ord(_letter.lower())] = _code
_COMPLEMENT = np.arange(256, dtype=np.uint8)
for _a, _b in zip("ACGT", "TGCA"):
    _COMPLEMENT[ord(_a)] = ord(_b)
    _COMPLEMENT[ord(_a.lower())] = ord(_b)


def _reverse_dinucleotide_columns():
    """Column k of the reverse strand's counts is column permutation[k] of the forward strand's counts."""
    permutation = np.empty(N_ZONE_DINUC, dtype=np.int64)
    for zone in range(3):
        for first in range(4):
            for second in range(4):
                reverse_column = zone * 16 + first * 4 + second
                forward_zone = 2 - zone
                forward_pair = (3 - second) * 4 + (3 - first)
                permutation[reverse_column] = forward_zone * 16 + forward_pair
    return permutation


REVERSE_DINUCLEOTIDE_COLUMNS = _reverse_dinucleotide_columns()


def reverse_complement_rows(rows):
    """Upper-case reverse complement of an (n, length) uint8 array of letters."""
    return _COMPLEMENT[rows[:, ::-1] & 0xDF]


def zone_dinucleotide_counts(rows):
    """uint8 (n, 48): count of each dinucleotide inside each zone, column = zone * 16 + first * 4 + second."""
    codes = _BASE_CODE[rows]
    if (codes == 255).any():
        raise ValueError("zone_dinucleotide_counts needs windows made only of A, C, G, T")
    pair = codes[:, :-1] * 4 + codes[:, 1:]
    counts = np.empty((len(rows), N_ZONE_DINUC), dtype=np.uint8)
    for zone, (start, end) in enumerate(ZONES):
        for code in range(16):
            counts[:, zone * 16 + code] = np.count_nonzero(pair[:, start:end - 1] == code, axis=1)
    return counts


def profile_counts(rows):
    """uint8 (n, 36): G count, C count and CpG count of each 50-letter bin, in the order g1, c1, cpg1, g2, c2, cpg2, ..."""
    upper = rows[:, :N_PROFILE_BINS * PROFILE_BIN] & 0xDF
    shape = (len(rows), N_PROFILE_BINS, PROFILE_BIN)
    is_c = (upper == ord("C")).reshape(shape)
    is_g = (upper == ord("G")).reshape(shape)
    counts = np.empty((len(rows), N_PROFILE), dtype=np.uint8)
    counts[:, 0::3] = is_g.sum(axis=2)
    counts[:, 1::3] = is_c.sum(axis=2)
    counts[:, 2::3] = (is_c[:, :, :-1] & is_g[:, :, 1:]).sum(axis=2)
    return counts


def extra_values(zone_dinucleotide, profile):
    """float (n, 84) in composition_features order from uint8 zone dinucleotide counts and profile counts."""
    frequencies = zone_dinucleotide.astype(float).reshape(-1, 3, 16) / PAIRS_PER_ZONE[None, :, None]
    profile_values = profile.astype(float)
    profile_values[:, 0::3] /= PROFILE_BIN
    profile_values[:, 1::3] /= PROFILE_BIN
    return np.hstack([frequencies.reshape(len(frequencies), N_ZONE_DINUC), profile_values])
