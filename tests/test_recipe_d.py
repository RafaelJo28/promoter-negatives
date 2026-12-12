import random

import numpy as np

from recipes.candidate_pool import (
    counts_to_zone_values, reverse_strand_counts, sequences_to_rows, window_zone_counts)
from recipes.recipe_d import NO_PARTNER, REVERSE, PoolIndex, count_candidates, select_partners


def _random_counts(n, seed):
    rng = random.Random(seed)
    seqs = ["".join(rng.choice("ACGTacgt") for _ in range(601)) for _ in range(n)]
    counts, _ = window_zone_counts(sequences_to_rows(seqs))
    return counts


def _index(counts, starts, stride=100, chroms=None):
    scale = counts_to_zone_values(_random_counts(200, 99)).std(axis=0, ddof=1)
    chrom_index = np.zeros(len(counts), dtype=np.uint8) if chroms is None else np.asarray(chroms, dtype=np.uint8)
    return PoolIndex(chrom_index, np.asarray(starts), counts, scale, stride), scale


def _targets(counts, scale):
    return counts_to_zone_values(counts) / scale


def test_every_promoter_finds_its_exact_twin_and_no_window_is_reused():
    counts = _random_counts(60, 1)
    starts = np.arange(60) * 601
    index, scale = _index(counts, starts, stride=601)
    row, strand, distance, _ = select_partners(index, _targets(counts, scale), caliper=0.20)
    assert (row == np.arange(60)).all()
    assert np.allclose(distance, 0)
    assert len(set(row.tolist())) == 60


def test_a_promoter_with_no_window_inside_the_caliper_is_left_unmatched():
    counts = _random_counts(20, 2)
    index, scale = _index(counts, np.arange(20) * 601, stride=601)
    far_target = _targets(counts, scale)[:1] + 50.0
    row, _, _, n_candidates = select_partners(index, far_target, caliper=0.35)
    assert row[0] == NO_PARTNER
    assert n_candidates[0] == 0


def test_a_window_can_be_taken_on_the_reverse_strand():
    counts = _random_counts(20, 3)
    index, scale = _index(counts, np.arange(20) * 601, stride=601)
    reverse_target = _targets(reverse_strand_counts(counts[:1]), scale)
    row, strand, distance, _ = select_partners(index, reverse_target, caliper=0.20)
    assert row[0] == 0
    assert strand[0] == REVERSE
    assert distance[0] < 1e-9


def test_overlapping_windows_are_never_both_chosen():
    counts = np.repeat(_random_counts(1, 4), 3, axis=0)
    starts = np.array([0, 300, 700])
    index, scale = _index(counts, starts, stride=100)
    targets = np.repeat(_targets(counts[:1], scale), 3, axis=0)
    row, _, _, _ = select_partners(index, targets, caliper=0.20)
    chosen = sorted(int(r) for r in row if r != NO_PARTNER)
    chosen_starts = starts[chosen]
    assert len(chosen) == 2
    assert chosen_starts[1] - chosen_starts[0] >= 601


def test_windows_on_different_chromosomes_do_not_block_each_other():
    counts = np.repeat(_random_counts(1, 5), 2, axis=0)
    index, scale = _index(counts, np.array([0, 0]), stride=100, chroms=[0, 1])
    targets = np.repeat(_targets(counts[:1], scale), 2, axis=0)
    row, _, _, _ = select_partners(index, targets, caliper=0.20)
    assert sorted(row.tolist()) == [0, 1]


def test_the_promoter_with_fewest_candidates_chooses_first():
    counts = _random_counts(2, 6)
    shared = counts[:1]
    pool_counts = np.vstack([shared, shared, counts[1:2]])
    index, scale = _index(pool_counts, np.array([0, 601, 1202]), stride=601)
    scarce_target = _targets(counts[1:2], scale)
    plenty_target = _targets(shared, scale)
    # the second target also fits window 2 within a very wide caliper, so it has more candidates
    targets = np.vstack([plenty_target, scarce_target])
    n = count_candidates(index, targets, caliper=0.20)
    assert n[1] <= n[0]
    row, _, _, _ = select_partners(index, targets, caliper=0.20)
    assert row[1] == 2
    assert row[0] in (0, 1)


def test_extra_distance_picks_among_in_caliper_windows_and_never_widens_the_caliper():
    base = _random_counts(1, 7)
    counts = np.repeat(base, 3, axis=0)
    starts = np.array([0, 1202, 2404])
    index, scale = _index(counts, starts, stride=601)
    targets = _targets(base, scale)
    preferred_row = 2
    extra_squared = lambda target_index, rows, strand: np.where(rows == preferred_row, 0.0, 5.0)  # noqa: E731
    row, _, _, _ = select_partners(index, targets, caliper=0.20, extra_squared=extra_squared)
    assert row[0] == preferred_row
    outside = targets + 50.0
    row_outside, _, _, _ = select_partners(index, outside, caliper=0.20, extra_squared=lambda i, rows, s: np.zeros(len(rows)))
    assert row_outside[0] == NO_PARTNER


def test_a_window_marked_taken_is_not_chosen_and_the_next_call_cannot_reuse_a_chosen_one():
    from recipes.recipe_d import mark_taken
    base = _random_counts(1, 8)
    counts = np.repeat(base, 3, axis=0)
    index, scale = _index(counts, np.array([0, 1202, 2404]), stride=601)
    targets = _targets(base, scale)
    taken = np.zeros(index.n_slots, dtype=bool)
    mark_taken(index, taken, [0])
    first, *_ = select_partners(index, targets, caliper=0.20, taken_slot=taken)
    assert first[0] in (1, 2)
    second, *_ = select_partners(index, targets, caliper=0.20, taken_slot=taken)
    assert second[0] in (1, 2) and second[0] != first[0]
    third, *_ = select_partners(index, targets, caliper=0.20, taken_slot=taken)
    assert third[0] == NO_PARTNER
