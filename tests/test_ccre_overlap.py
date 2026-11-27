import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import analysis_ccre_overlap as overlap  # noqa: E402


def test_touching_follows_half_open_edges():
    interval_starts = np.array([1000])
    interval_ends = np.array([1100])
    window_length = 601
    assert overlap.windows_touching_intervals(np.array([400]), interval_starts, interval_ends, window_length)[0]
    assert not overlap.windows_touching_intervals(np.array([399]), interval_starts, interval_ends, window_length)[0]
    assert overlap.windows_touching_intervals(np.array([1099]), interval_starts, interval_ends, window_length)[0]
    assert not overlap.windows_touching_intervals(np.array([1100]), interval_starts, interval_ends, window_length)[0]


def test_a_long_early_interval_still_covers_a_later_window():
    interval_starts = np.array([0, 10, 20])
    interval_ends = np.array([5000, 15, 25])
    assert overlap.windows_touching_intervals(np.array([4000]), interval_starts, interval_ends, 601)[0]
    assert not overlap.windows_touching_intervals(np.array([6000]), interval_starts, interval_ends, 601)[0]


def test_touching_flags_look_up_each_chromosome_and_class_separately():
    ccres = pd.DataFrame({"chrom": ["chr1", "chr2"], "start": [100, 100], "end": [200, 200], "label": ["PLS,CTCF-bound", "dELS"]})
    ccres["class"] = ccres["label"].str.split(",").str[0]
    flags = overlap.touching_flags(["chr1", "chr2", "chr3"], [150, 150, 150], ccres)
    assert flags.tolist() == [True, True, False]
    assert overlap.touching_flags(["chr1", "chr2"], [150, 150], ccres, "PLS").tolist() == [True, False]


def test_comparison_separates_touching_from_clean_negatives():
    labels = np.array([1, 1, 1, 1, 0, 0, 0, 0])
    probabilities = np.array([0.9, 0.8, 0.7, 0.6, 0.65, 0.2, 0.1, 0.3])
    negative_touching = np.array([True, False, False, False])
    result = overlap.compare_scores_by_overlap(labels, probabilities, negative_touching)
    assert result["n_touching"] == 1 and result["n_clean"] == 3
    assert result["auroc_vs_clean"] == 1.0
    assert result["auroc_vs_touching"] == 0.75
    assert result["mean_score_touching"] > result["mean_score_clean"]
