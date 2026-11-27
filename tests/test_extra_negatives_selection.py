import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import analysis_extra_negatives_selection as selection  # noqa: E402
import cv_position_cnn as cv  # noqa: E402
from explain import tiny_cnn  # noqa: E402


def windows(rows):
    return pd.DataFrame(rows, columns=["chrom", "start"])


def test_overlap_counts_only_windows_within_one_window_length_on_the_same_chromosome():
    extra = windows([("chr1", 1000), ("chr1", 1600), ("chr1", 1601), ("chr1", 5000), ("chr2", 1000)])
    reference = windows([("chr1", 1000), ("chr3", 10)])
    assert selection.count_overlapping_windows(extra, reference, window_length=601) == 2


def test_overlap_finds_a_reference_window_before_and_after_the_extra_window():
    reference = windows([("chr1", 100), ("chr1", 10_000)])
    assert selection.count_overlapping_windows(windows([("chr1", 9_500)]), reference, window_length=601) == 1
    assert selection.count_overlapping_windows(windows([("chr1", 500)]), reference, window_length=601) == 1
    assert selection.count_overlapping_windows(windows([("chr1", 5_000)]), reference, window_length=601) == 0


def test_negatives_by_gc_quarter_reports_the_mean_per_quarter_from_lowest_gc():
    gc = np.arange(8) / 10
    counts = np.array([5, 5, 4, 4, 3, 3, 2, 2])
    assert selection.mean_negatives_by_gc_quarter(gc, counts) == [5.0, 4.0, 3.0, 2.0]


def test_positive_weight_is_passed_to_the_training_loss(monkeypatch):
    monkeypatch.setattr(cv, "MAX_EPOCHS", 1)
    seen = []
    original = cv.train_epoch
    monkeypatch.setattr(cv, "train_epoch", lambda *args, **kwargs: seen.append(kwargs.get("pos_weight")) or original(*args, **kwargs))
    rng = np.random.default_rng(0)
    windows_array = rng.integers(0, 4, size=(24, tiny_cnn.WINDOW), dtype=np.uint8)
    labels = np.r_[np.ones(8), np.zeros(16)].astype(np.float32)
    cv.train_with_early_stopping("base_1", 0, (windows_array, labels), (windows_array, labels), positive_weight=2.0)
    cv.train_with_early_stopping("base_1", 0, (windows_array, labels), (windows_array, labels))
    assert seen == [2.0, None]
