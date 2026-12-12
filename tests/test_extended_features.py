import numpy as np
import pytest

from recipes import matching as MT
from recipes.candidate_pool import sequences_to_rows
from recipes.extended_features import (
    REVERSE_DINUCLEOTIDE_COLUMNS, extra_values, profile_counts, reverse_complement_rows, zone_dinucleotide_counts)
from recipes.windows import COMP


def random_windows(n, seed):
    rng = np.random.default_rng(seed)
    letters = rng.choice(list("ACGTacgt"), size=(n, 601), p=[0.2, 0.3, 0.3, 0.1, 0.02, 0.04, 0.02, 0.02])
    return ["".join(row) for row in letters]


def extra_from_rows(rows):
    return extra_values(zone_dinucleotide_counts(rows), profile_counts(rows))


def last_84_columns_of_composition_features(seqs):
    return MT.composition_features(seqs).to_numpy()[:, 12:]


def test_forward_values_equal_the_classifier_inputs():
    seqs = random_windows(40, seed=1)
    ours = extra_from_rows(sequences_to_rows(seqs))
    assert np.allclose(ours, last_84_columns_of_composition_features(seqs))


def test_reverse_values_equal_the_classifier_inputs_of_the_reverse_complement():
    seqs = random_windows(40, seed=2)
    rows = sequences_to_rows(seqs)
    reverse_seqs = [s.translate(COMP)[::-1] for s in seqs]
    reverse_dinuc = zone_dinucleotide_counts(rows)[:, REVERSE_DINUCLEOTIDE_COLUMNS]
    reverse_profile = profile_counts(reverse_complement_rows(rows))
    ours = extra_values(reverse_dinuc, reverse_profile)
    assert np.allclose(ours, last_84_columns_of_composition_features(reverse_seqs))


def test_windows_with_n_are_refused():
    seqs = random_windows(2, seed=3)
    seqs[0] = "N" + seqs[0][1:]
    with pytest.raises(ValueError):
        zone_dinucleotide_counts(sequences_to_rows(seqs))
