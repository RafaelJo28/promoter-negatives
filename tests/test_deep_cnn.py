import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import analysis_deep_cnn_selection as selection  # noqa: E402
import analysis_position_cnn as position  # noqa: E402
from explain import tiny_cnn  # noqa: E402


def test_deep_model_gives_one_logit_per_window_and_the_declared_layer_sizes():
    model = position.build_model("deep", "deep_12")
    windows = np.random.default_rng(0).integers(0, 4, size=(3, tiny_cnn.CROP), dtype=np.uint8)
    assert model(tiny_cnn.one_hot(windows)).shape == (3, 1)
    assert model.conv1.weight.shape == (64, 4 * 7)
    assert model.conv2.weight.shape == (96, 64 * 5)
    assert model.head.in_features == 2 * 96 * 12


def test_deep_model_with_regions_notices_where_a_motif_sits_and_with_one_region_does_not():
    motif = np.array([2, 1, 3, 0, 2, 2, 1, 3, 0], dtype=np.uint8)
    early = np.zeros((1, tiny_cnn.CROP), dtype=np.uint8)
    late = early.copy()
    early[0, 20:29] = motif
    late[0, 400:409] = motif
    logits = {}
    for bins in (1, 4):
        torch.manual_seed(0)
        model = tiny_cnn.DeepPositionalCNN(channels_1=8, channels_2=8, position_bins=bins).eval()
        with torch.no_grad():
            logits[bins] = (model(tiny_cnn.one_hot(early)).item(), model(tiny_cnn.one_hot(late)).item())
    assert abs(logits[1][0] - logits[1][1]) < 1e-4
    assert abs(logits[4][0] - logits[4][1]) > 1e-3


def test_adoption_needs_the_mean_validation_auroc_to_reach_baseline_plus_margin():
    assert selection.decide_adoption([0.81, 0.81, 0.81], baseline=0.80, margin=0.01)["adopt"] is True
    assert selection.decide_adoption([0.80, 0.81, 0.80], baseline=0.80, margin=0.01)["adopt"] is False
    assert selection.decide_adoption([0.70, 0.90, 0.80], baseline=0.80, margin=0.01)["adopt"] is False


def test_training_helper_builds_the_deep_architecture_when_asked(monkeypatch):
    import cv_position_cnn as cv
    monkeypatch.setattr(cv, "MAX_EPOCHS", 1)
    rng = np.random.default_rng(0)
    windows = rng.integers(0, 4, size=(32, tiny_cnn.WINDOW), dtype=np.uint8)
    labels = np.r_[np.ones(16), np.zeros(16)].astype(np.float32)
    model, best_epoch, score = cv.train_with_early_stopping("deep_12", 0, (windows, labels), (windows, labels), architecture="deep")
    assert isinstance(model, tiny_cnn.DeepPositionalCNN)
    assert best_epoch == 1 and 0.0 <= score <= 1.0
