import json

import numpy as np
import pytest

pytest.importorskip("torch")

from models.data import CROP, WINDOW, centre_crop, encode_windows, load_split, random_crop  # noqa: E402
from models.train import CHECKPOINT_NAME, train_one_run  # noqa: E402
from pipeline.store import MARKER_NAME, marker_is_valid, sha256_of  # noqa: E402


def _arrays(path, n_per_split=40, seed=0):
    rng = np.random.default_rng(seed)
    splits = np.array(["train"] * n_per_split + ["val"] * n_per_split + ["test"] * n_per_split)
    positives = rng.integers(0, 4, size=(len(splits), WINDOW), dtype=np.uint8)
    positives[:, 290:296] = [3, 0, 3, 0, 0, 0]
    negatives = rng.integers(0, 4, size=(len(splits), WINDOW), dtype=np.uint8)
    np.savez_compressed(path, positives=positives, positive_split=splits, negatives=negatives, negative_split=splits)
    return path


def test_encode_windows_maps_case_and_rejects_other_letters():
    assert encode_windows(["ACgt", "TTAA"]).tolist() == [[0, 1, 2, 3], [3, 3, 0, 0]]
    with pytest.raises(ValueError):
        encode_windows(["ACGN"])


def test_crops_have_the_evaluation_and_training_shapes():
    bases = np.arange(2 * WINDOW, dtype=np.uint16).reshape(2, WINDOW) % 4
    assert centre_crop(bases).shape == (2, CROP)
    assert random_crop(bases.astype(np.uint8), np.random.default_rng(0)).shape == (2, CROP)


def test_load_split_returns_positives_then_negatives(tmp_path):
    arrays = np.load(_arrays(tmp_path / "a.npz"), allow_pickle=True)
    bases, labels = load_split(arrays, "val")
    assert len(bases) == 80
    assert labels.tolist() == [1.0] * 40 + [0.0] * 40


def test_a_run_writes_its_marker_last_with_matching_checksums(tmp_path):
    arrays = _arrays(tmp_path / "a.npz")
    result = train_one_run(arrays, tmp_path / "run", "X", seed=1, max_epochs=1, patience=1, device_name="cpu")
    marker = json.load(open(tmp_path / "run" / MARKER_NAME))
    assert marker["model.pt"] == sha256_of(tmp_path / "run" / "model.pt")
    assert marker["result.json"] == sha256_of(tmp_path / "run" / "result.json")
    assert marker_is_valid(tmp_path / "run")
    assert 0.0 <= result["test_auroc"] <= 1.0


def test_a_finished_run_is_not_trained_again(tmp_path):
    arrays = _arrays(tmp_path / "a.npz")
    first = train_one_run(arrays, tmp_path / "run", "X", seed=1, max_epochs=1, patience=1, device_name="cpu")
    again = train_one_run(arrays, tmp_path / "run", "X", seed=1, max_epochs=5, patience=5, device_name="cpu")
    assert again["epochs_run"] == first["epochs_run"] == 1


def test_resuming_from_a_checkpoint_gives_the_same_history_as_an_uninterrupted_run(tmp_path):
    arrays = _arrays(tmp_path / "a.npz")
    straight = train_one_run(arrays, tmp_path / "straight", "X", seed=3, max_epochs=2, patience=5, device_name="cpu")

    interrupted_dir = tmp_path / "interrupted"
    train_one_run(arrays, interrupted_dir, "X", seed=3, max_epochs=1, patience=5, device_name="cpu")
    for name in ("model.pt", "result.json", MARKER_NAME):
        (interrupted_dir / name).unlink()
    assert (interrupted_dir / CHECKPOINT_NAME).exists()
    resumed = train_one_run(arrays, interrupted_dir, "X", seed=3, max_epochs=2, patience=5, device_name="cpu")

    assert resumed["resumes"] == 1
    assert resumed["epochs_run"] == 2
    assert [h["val_auroc"] for h in resumed["history"]] == pytest.approx([h["val_auroc"] for h in straight["history"]])
    assert [h["loss"] for h in resumed["history"]] == pytest.approx([h["loss"] for h in straight["history"]])


def test_one_position_bin_is_the_old_global_pooling_and_more_bins_give_one_logit_per_window():
    import torch
    from models.cnn import PromoterCNN
    torch.manual_seed(0)
    x = torch.randn(3, 4, 561)
    plain = PromoterCNN().eval()
    binned = PromoterCNN(position_bins=6).eval()
    assert plain(x).shape == (3,) and binned(x).shape == (3,)
    h = plain.features(x)
    old_pooling = torch.cat([h.amax(dim=2), h.mean(dim=2)], dim=1)
    assert torch.allclose(plain.head(old_pooling).squeeze(1), plain(x), atol=1e-6)
    assert binned.head[1].in_features == 6 * plain.head[1].in_features


def test_shallow_positional_cnn_gives_one_logit_per_window():
    import torch
    from explain.tiny_cnn import ShallowPositionalCNN
    model = ShallowPositionalCNN(channels=8, kernel_size=5, position_bins=4).eval()
    assert model(torch.randn(3, 4, 561)).shape == (3, 1)


def test_shallow_positional_cnn_default_keeps_the_561_letter_crop_and_refuses_an_even_kernel():
    import pytest
    import torch
    from explain.tiny_cnn import ShallowPositionalCNN
    assert ShallowPositionalCNN(position_bins=6).eval()(torch.randn(2, 4, 561)).shape == (2, 1)
    with pytest.raises(AssertionError):
        ShallowPositionalCNN(kernel_size=6)
