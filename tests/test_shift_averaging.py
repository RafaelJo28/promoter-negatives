import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import analysis_shift_averaging as selection  # noqa: E402
from explain import tiny_cnn  # noqa: E402


def make_small_model_and_windows():
    torch.manual_seed(0)
    model = tiny_cnn.ShallowPositionalCNN(channels=8, kernel_size=7, position_bins=3)
    windows = np.random.default_rng(0).integers(0, 4, size=(6, tiny_cnn.WINDOW), dtype=np.uint8)
    return model, windows


def test_shift_average_equals_the_manual_mean_over_all_forty_one_shifts():
    model, windows = make_small_model_and_windows()
    model.eval()
    manual_probabilities = []
    for shift in range(2 * tiny_cnn.MAX_SHIFT + 1):
        crop = windows[:, shift:shift + tiny_cnn.CROP]
        with torch.no_grad():
            manual_probabilities.append(torch.sigmoid(model(tiny_cnn.one_hot(crop)).squeeze(1)).numpy())
    expected = np.mean(manual_probabilities, axis=0)
    actual = tiny_cnn.predict_probabilities_shift_averaged(model, windows, batch_size=4)
    assert len(manual_probabilities) == 41
    assert np.allclose(actual, expected, atol=1e-6)


def test_shift_average_does_not_depend_on_batch_size():
    model, windows = make_small_model_and_windows()
    small_batches = tiny_cnn.predict_probabilities_shift_averaged(model, windows, batch_size=2)
    one_batch = tiny_cnn.predict_probabilities_shift_averaged(model, windows, batch_size=512)
    assert np.allclose(small_batches, one_batch, atol=1e-6)


def test_the_centre_crop_is_one_of_the_averaged_shifts():
    assert tiny_cnn.CENTRE_START == tiny_cnn.MAX_SHIFT


def test_adoption_needs_a_gain_for_every_seed_and_a_mean_gain_of_at_least_the_threshold():
    centred = [0.780, 0.780, 0.780]
    assert selection.decide_adoption(centred, [0.786, 0.786, 0.786])["adopt"] is True
    assert selection.decide_adoption(centred, [0.784, 0.784, 0.784])["adopt"] is False
    assert selection.decide_adoption(centred, [0.800, 0.800, 0.779])["adopt"] is False
