import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import analysis_learning_curve_wide as curve  # noqa: E402


def test_orders_are_deterministic_per_seed_and_differ_between_seeds():
    assert (curve.nested_pair_order(50, 0) == curve.nested_pair_order(50, 0)).all()
    assert (curve.nested_pair_order(50, 0) != curve.nested_pair_order(50, 1)).any()


def test_smaller_subsets_are_inside_larger_ones_and_stay_paired_and_balanced():
    positives = np.repeat(np.arange(40)[:, None], 5, axis=1).astype(np.uint8)
    negatives = positives + 100
    data = {"positives": positives, "negatives": negatives}
    rows = np.arange(40)
    order = curve.nested_pair_order(40, 0)
    small_x, small_y, small_n = curve.subset_arrays(data, rows, rows, order, 0.25)
    large_x, large_y, large_n = curve.subset_arrays(data, rows, rows, order, 0.5)
    assert (small_n, large_n) == (10, 20)
    small_ids = set(small_x[:small_n, 0].tolist())
    large_ids = set(large_x[:large_n, 0].tolist())
    assert small_ids <= large_ids
    assert (small_x[small_n:, 0] - 100).tolist() == small_x[:small_n, 0].tolist()
    assert small_y.sum() == small_n and len(small_y) == 2 * small_n


def test_slope_per_doubling_recovers_a_known_line_and_the_reading_follows_the_declared_cut_offs():
    counts = [100, 200, 400, 800]
    assert abs(curve.slope_per_doubling(counts, [0.70, 0.72, 0.74, 0.76]) - 0.02) < 1e-9
    assert curve.classify_slope(0.02) == "steep"
    assert curve.classify_slope(0.015) == "steep"
    assert curve.classify_slope(0.008) == "flat"
    assert curve.classify_slope(0.01) == "unclear"
