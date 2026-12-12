import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import cv_position_cnn as cv  # noqa: E402
from explain import tiny_cnn  # noqa: E402


def small_training_data():
    rng = np.random.default_rng(0)
    windows = rng.integers(0, 4, size=(40, tiny_cnn.WINDOW), dtype=np.uint8)
    labels = np.r_[np.ones(20), np.zeros(20)].astype(np.float32)
    return (windows, labels), (windows[::2], labels[::2])


def test_mean_of_states_is_the_elementwise_mean():
    first = {"w": torch.tensor([1.0, 3.0]), "b": torch.tensor([0.0])}
    second = {"w": torch.tensor([3.0, 5.0]), "b": torch.tensor([2.0])}
    mean = cv.mean_of_states([first, second])
    assert mean["w"].tolist() == [2.0, 4.0]
    assert mean["b"].tolist() == [1.0]


def test_one_epoch_window_gives_exactly_the_raw_weights_result(monkeypatch):
    monkeypatch.setattr(cv, "MAX_EPOCHS", 3)
    train, validation = small_training_data()
    default_model, default_epoch, default_score = cv.train_with_early_stopping("base_1", 0, train, validation)
    one_model, one_epoch, one_score = cv.train_with_early_stopping("base_1", 0, train, validation, average_last_epochs=1)
    assert (default_epoch, default_score) == (one_epoch, one_score)
    for name, tensor in default_model.state_dict().items():
        assert torch.equal(tensor, one_model.state_dict()[name])


def test_averaging_over_epochs_changes_the_kept_weights_but_not_the_first_epoch(monkeypatch):
    monkeypatch.setattr(cv, "MAX_EPOCHS", 1)
    train, validation = small_training_data()
    raw_model, _, raw_score = cv.train_with_early_stopping("base_1", 0, train, validation, average_last_epochs=1)
    averaged_model, _, averaged_score = cv.train_with_early_stopping("base_1", 0, train, validation, average_last_epochs=3)
    assert raw_score == averaged_score
    monkeypatch.setattr(cv, "MAX_EPOCHS", 3)
    raw_three, _, _ = cv.train_with_early_stopping("base_1", 0, train, validation, average_last_epochs=1)
    averaged_three, _, _ = cv.train_with_early_stopping("base_1", 0, train, validation, average_last_epochs=3)
    assert any(not torch.equal(tensor, averaged_three.state_dict()[name]) for name, tensor in raw_three.state_dict().items())


def test_the_averaged_model_is_the_mean_of_the_last_epoch_end_weights(monkeypatch):
    monkeypatch.setattr(cv, "MAX_EPOCHS", 3)
    monkeypatch.setattr(cv, "PATIENCE", 100)
    saved = []
    original_train_epoch = cv.train_epoch

    def recording_train_epoch(model, *args, **kwargs):
        loss = original_train_epoch(model, *args, **kwargs)
        saved.append({name: tensor.clone() for name, tensor in model.state_dict().items()})
        return loss

    monkeypatch.setattr(cv, "train_epoch", recording_train_epoch)
    monkeypatch.setattr(cv, "auroc", lambda model, *data: float(len(saved)))  # the last epoch always scores best
    train, validation = small_training_data()
    model, best_epoch, _ = cv.train_with_early_stopping("base_1", 0, train, validation, average_last_epochs=3)
    assert best_epoch == 3
    expected = cv.mean_of_states(saved)
    for name, tensor in model.state_dict().items():
        assert torch.allclose(tensor, expected[name], atol=1e-7)
