import numpy as np

from recipes.balanced_selection import group_bias, select_partners_balanced
from recipes.candidate_pool import counts_to_zone_values, sequences_to_rows, window_zone_counts
from recipes.recipe_d import NO_PARTNER, PoolIndex, select_partners


def _same_counts_pool(n_windows, seed):
    rng = np.random.default_rng(seed)
    letters = rng.choice(list("ACGTacgt"), size=(60, 601))
    counts, _ = window_zone_counts(sequences_to_rows(["".join(row) for row in letters]))
    scale = counts_to_zone_values(counts).std(axis=0, ddof=1)
    one = counts[:1]
    pool = np.repeat(one, n_windows, axis=0)
    index = PoolIndex(np.zeros(n_windows, dtype=np.uint8), np.arange(n_windows) * 601, pool, scale, 601)
    return index, counts_to_zone_values(one) / scale


def _skewed_case(n_windows=150, n_targets=100):
    index, target12 = _same_counts_pool(n_windows, seed=1)
    extra = np.random.default_rng(2).exponential(1.0, size=n_windows)

    def candidate_vectors(rows, strand):
        return np.hstack([index.points[strand][rows], extra[rows][:, None]])

    targets = np.repeat(target12, n_targets, axis=0)
    target_vectors = np.hstack([targets, np.full((n_targets, 1), 1.0)])
    return index, targets, candidate_vectors, target_vectors


def test_balancing_reduces_a_bias_the_nearest_window_rule_leaves():
    index, targets, candidate_vectors, target_vectors = _skewed_case()
    groups = np.zeros(len(targets), dtype=int)
    *_, history = select_partners_balanced(index, targets, 0.35, candidate_vectors, target_vectors, groups, iterations=6)
    assert history[0] > 0.1
    assert history[-1] < 0.25 * history[0]


def test_zero_rounds_is_plain_nearest_window_selection():
    index, targets, candidate_vectors, target_vectors = _skewed_case()
    groups = np.zeros(len(targets), dtype=int)
    row, *_ = select_partners_balanced(index, targets, 0.35, candidate_vectors, target_vectors, groups, iterations=0)
    plain, *_ = select_partners(index, targets, 0.35, extra_squared=lambda i, rows, strand: (
        (candidate_vectors(rows, strand)[:, 12:] - target_vectors[i, 12:]) ** 2).sum(axis=1))
    assert (row == plain).all()


def test_the_caliper_box_is_never_widened():
    index, targets, candidate_vectors, target_vectors = _skewed_case()
    far = targets + 50.0
    groups = np.zeros(len(targets), dtype=int)
    row, *_ = select_partners_balanced(index, far, 0.35, candidate_vectors, target_vectors, groups, iterations=2)
    assert (row == NO_PARTNER).all()


def test_group_bias_is_the_mean_difference_inside_each_group_and_zero_for_empty_groups():
    chosen = np.array([[1.0], [3.0], [10.0]])
    targets = np.array([[0.0], [0.0], [4.0]])
    bias = group_bias(chosen, targets, np.array([0, 0, 2]), n_groups=3)
    assert np.allclose(bias, [[2.0], [0.0], [6.0]])


def test_rounds_stop_once_the_bias_is_within_tolerance_and_the_best_round_is_returned():
    index, targets, candidate_vectors, target_vectors = _skewed_case()
    groups = np.zeros(len(targets), dtype=int)
    *_, history = select_partners_balanced(index, targets, 0.35, candidate_vectors, target_vectors, groups, iterations=12,
                                           damping=0.8, tolerance=0.1)
    assert history[-1] <= 0.1
    assert len(history) < 13


def test_initial_taken_blocks_windows_and_is_left_unchanged():
    from recipes.recipe_d import mark_taken
    index, targets, candidate_vectors, target_vectors = _skewed_case()
    taken = np.zeros(index.n_slots, dtype=bool)
    blocked = np.arange(0, 50)
    mark_taken(index, taken, blocked)
    before = taken.copy()
    groups = np.zeros(len(targets), dtype=int)
    row, *_ = select_partners_balanced(index, targets, 0.35, candidate_vectors, target_vectors, groups, iterations=2, initial_taken=taken)
    chosen = row[row != NO_PARTNER]
    assert not np.isin(chosen, blocked).any()
    assert (taken == before).all()
