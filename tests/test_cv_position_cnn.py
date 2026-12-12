import sys
from pathlib import Path

import numpy as np
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import cv_position_cnn as cv  # noqa: E402


def make_groups(n_groups=200, seed=0):
    rng = np.random.default_rng(seed)
    sizes = rng.integers(1, 4, size=n_groups)
    group_ids = np.repeat(np.arange(n_groups), sizes)
    group_is_tata = rng.random(n_groups) < 0.2
    return group_ids, group_is_tata[group_ids]


def test_every_group_lands_in_exactly_one_fold():
    group_ids, is_tata = make_groups()
    folds = cv.assign_folds(group_ids, is_tata, n_folds=5, seed=0)
    for group_id in np.unique(group_ids):
        assert len(np.unique(folds[group_ids == group_id])) == 1


def test_folds_are_balanced_in_size_and_in_tata_count():
    group_ids, is_tata = make_groups()
    folds = cv.assign_folds(group_ids, is_tata, n_folds=5, seed=0)
    largest_group = 3
    sizes = np.bincount(folds, minlength=5)
    tata_counts = np.bincount(folds[is_tata], minlength=5)
    assert sizes.max() - sizes.min() <= 2 * largest_group
    assert tata_counts.max() - tata_counts.min() <= largest_group


def test_same_fold_seed_gives_same_folds_and_another_seed_differs():
    group_ids, is_tata = make_groups()
    first = cv.assign_folds(group_ids, is_tata, n_folds=5, seed=0)
    again = cv.assign_folds(group_ids, is_tata, n_folds=5, seed=0)
    other = cv.assign_folds(group_ids, is_tata, n_folds=5, seed=1)
    assert (first == again).all()
    assert (first != other).any()


def test_validation_split_keeps_groups_whole_and_covers_every_training_pair():
    group_ids, _ = make_groups()
    train_pool = np.arange(len(group_ids))
    train, validation = cv.split_off_validation(train_pool, group_ids, fraction=0.1, seed=0)
    assert set(train) | set(validation) == set(train_pool)
    assert not set(train) & set(validation)
    assert not set(group_ids[train]) & set(group_ids[validation])


def test_stack_pairs_puts_positives_first_then_negatives():
    pairs = cv.Pairs(positives=np.full((4, 3), 1, dtype=np.uint8), negatives=np.full((4, 3), 2, dtype=np.uint8),
                     group_ids=np.arange(4), is_tata=np.zeros(4, dtype=bool))
    sequences, labels = cv.stack_pairs(pairs, np.array([0, 2]))
    assert sequences[:, 0].tolist() == [1, 1, 2, 2]
    assert labels.tolist() == [1.0, 1.0, 0.0, 0.0]


def test_ensemble_of_one_seed_equals_that_seeds_auroc_and_perfect_seeds_stay_perfect():
    labels = np.array([0, 0, 1, 1])
    probabilities = np.array([0.1, 0.2, 0.7, 0.9])
    assert cv.ensemble_auroc(labels, [probabilities]) == 1.0
    assert cv.ensemble_auroc(labels, [probabilities, probabilities ** 2]) == 1.0


def test_centred_test_probabilities_are_the_sigmoid_of_the_centred_logits_and_shift_averaging_differs():
    torch.manual_seed(0)
    model = cv.build_model("shallow", "base_1")
    windows = np.random.default_rng(0).integers(0, 4, size=(5, 601), dtype=np.uint8)
    centred = cv.predict_test_probabilities(model, windows, shift_average=False)
    assert np.allclose(centred, 1 / (1 + np.exp(-cv.predict_logits(model, windows))), atol=1e-6)
    averaged = cv.predict_test_probabilities(model, windows, shift_average=True)
    assert averaged.shape == centred.shape
    assert not np.allclose(averaged, centred, atol=1e-6)


def test_look_up_group_ids_fails_loudly_for_a_promoter_missing_from_the_split_file(tmp_path):
    split_file = tmp_path / "split.csv"
    split_file.write_text("epd_name,group_id\nA_1,0\nB_1,1\n")
    assert cv.look_up_group_ids(np.array(["B_1", "A_1"]), split_file).tolist() == [1, 0]
    with pytest.raises(ValueError, match="missing"):
        cv.look_up_group_ids(np.array(["A_1", "C_1"]), split_file)


def test_run_fold_splits_every_pair_into_train_validation_or_test(monkeypatch):
    monkeypatch.setattr(cv, "MAX_EPOCHS", 2)
    rng = np.random.default_rng(0)
    n_pairs = 60
    pairs = cv.Pairs(positives=rng.integers(0, 4, size=(n_pairs, 601), dtype=np.uint8),
                     negatives=rng.integers(0, 4, size=(n_pairs, 601), dtype=np.uint8),
                     group_ids=np.arange(n_pairs), is_tata=np.zeros(n_pairs, dtype=bool))
    fold_of_pair = cv.assign_folds(pairs.group_ids, pairs.is_tata, n_folds=3, seed=0)
    for shift_average in (False, True):
        result = cv.run_fold(1, pairs, fold_of_pair, "base_1", range(2), validation_fraction=0.2, validation_seed=0, shift_average=shift_average)
        assert result["n_train"] + result["n_validation"] + result["n_test"] == n_pairs
        assert result["n_test"] == int((fold_of_pair == 1).sum())
        assert len(result["runs"]) == 2
        assert 0.0 <= result["ensemble_test_auroc"] <= 1.0
