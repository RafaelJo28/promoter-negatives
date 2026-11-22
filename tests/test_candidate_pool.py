import random

import numpy as np

from recipes.candidate_pool import reverse_strand_counts, sequences_to_rows, window_zone_counts
from recipes.features import ZONES
from recipes.windows import COMP


def _random_window(rng, alphabet="ACGTacgt"):
    return "".join(rng.choice(alphabet) for _ in range(601))


def _reference_counts(seq):
    upper = seq.upper()
    counts = []
    for letter in "GC":
        counts += [upper[a:b].count(letter) for a, b in ZONES]
    counts += [upper[a:b].count("CG") for a, b in ZONES]
    counts += [sum(ch.islower() for ch in seq[a:b]) for a, b in ZONES]
    return counts


def test_counts_match_a_plain_python_reference():
    rng = random.Random(1)
    seqs = [_random_window(rng) for _ in range(20)]
    counts, has_non_acgt = window_zone_counts(sequences_to_rows(seqs))
    assert counts.tolist() == [_reference_counts(s) for s in seqs]
    assert not has_non_acgt.any()


def test_cg_pair_split_across_a_zone_boundary_is_not_counted():
    seq = "A" * 199 + "CG" + "A" * 400
    counts, _ = window_zone_counts(sequences_to_rows([seq]))
    assert counts[0, 6:9].tolist() == [0, 0, 0]


def test_n_in_either_case_is_flagged_and_clean_windows_are_not():
    clean = "ACGT" * 150 + "A"
    with_upper_n = "N" + clean[1:]
    with_lower_n = clean[:300] + "n" + clean[301:]
    _, flags = window_zone_counts(sequences_to_rows([clean, with_upper_n, with_lower_n]))
    assert flags.tolist() == [False, True, True]


def test_box_filter_accepts_a_promoter_twin_on_either_strand_and_rejects_distant_windows():
    from scipy.spatial import cKDTree

    from recipes.candidate_pool import counts_to_zone_values, inside_any_promoter_box

    rng = random.Random(3)
    promoters = [_random_window(rng) for _ in range(50)]
    promoter_counts, _ = window_zone_counts(sequences_to_rows(promoters))
    scale = counts_to_zone_values(promoter_counts).std(axis=0, ddof=1)
    tree = cKDTree(counts_to_zone_values(promoter_counts) / scale)

    twin = promoter_counts[:1]
    rc_twin = reverse_strand_counts(twin)
    all_gc_rich = np.array([[150, 150, 150, 150, 150, 150, 40, 40, 40, 0, 0, 0]], dtype=np.int16)
    result = inside_any_promoter_box(np.vstack([twin, rc_twin, all_gc_rich]), tree, scale, caliper=0.20)
    assert result.tolist() == [True, True, False]


def test_reverse_strand_counts_equal_counts_of_the_reverse_complement():
    rng = random.Random(2)
    seqs = [_random_window(rng) for _ in range(20)]
    reverse_complements = [s.translate(COMP)[::-1] for s in seqs]
    forward_counts, _ = window_zone_counts(sequences_to_rows(seqs))
    direct, _ = window_zone_counts(sequences_to_rows(reverse_complements))
    assert np.array_equal(reverse_strand_counts(forward_counts), direct)
