"""The core promise of the distributed runner: a stopped and resumed job ends with exactly the same weights as an uninterrupted one."""
import numpy as np
import pytest
import torch
from distsys_helpers import make_synthetic_arrays

import cv_position_cnn as cv
from analysis_position_cnn import load_split
from distsys.train_job import LeaseLost, state_hash, train_checkpointed

torch.set_num_threads(1)


class SimulatedCrash(Exception):
    pass


@pytest.fixture(scope="module")
def splits(tmp_path_factory):
    path = tmp_path_factory.mktemp("arrays") / "train_arrays_C.npz"
    make_synthetic_arrays(path)
    archive = np.load(path, allow_pickle=True)
    arrays = {key: archive[key] for key in archive.files}
    return {split: load_split(arrays, split) for split in ("train", "val", "test")}


def crash_after(epoch_limit):
    def on_epoch(epoch, score):
        if epoch == epoch_limit:
            raise SimulatedCrash
    return on_epoch


def test_checkpointed_loop_equals_the_original_training_loop_bit_for_bit(splits):
    original, original_epoch, original_score = cv.train_with_early_stopping("wide_12", 7, splits["train"], splits["val"])
    model, epoch, score, info = train_checkpointed(7, splits["train"], splits["val"])
    assert (epoch, score) == (original_epoch, original_score)
    assert state_hash(model.state_dict()) == state_hash(original.state_dict())
    assert info == {"resumed_from_epoch": 0, "epochs_trained_here": info["epochs_trained_here"]}


@pytest.mark.parametrize("crash_epoch,every", [(2, 1), (3, 1), (3, 2), (1, 1)])
def test_a_job_stopped_and_resumed_gives_identical_weights(splits, tmp_path, crash_epoch, every):
    reference, ref_epoch, ref_score, _ = train_checkpointed(11, splits["train"], splits["val"])
    checkpoint = tmp_path / "checkpoint.pt"
    with pytest.raises(SimulatedCrash):
        train_checkpointed(11, splits["train"], splits["val"], checkpoint, every, crash_after(crash_epoch))
    assert checkpoint.exists() or crash_epoch < every
    resumed, epoch, score, info = train_checkpointed(11, splits["train"], splits["val"], checkpoint, every)
    assert (epoch, score) == (ref_epoch, ref_score)
    assert state_hash(resumed.state_dict()) == state_hash(reference.state_dict())
    assert info["resumed_from_epoch"] == (crash_epoch // every) * every


def test_a_job_stopped_twice_still_gives_identical_weights(splits, tmp_path):
    reference, *_ = train_checkpointed(13, splits["train"], splits["val"])
    checkpoint = tmp_path / "checkpoint.pt"
    for crash_epoch in (2, 4):
        with pytest.raises(SimulatedCrash):
            train_checkpointed(13, splits["train"], splits["val"], checkpoint, 1, crash_after(crash_epoch))
    resumed, *_ = train_checkpointed(13, splits["train"], splits["val"], checkpoint, 1)
    assert state_hash(resumed.state_dict()) == state_hash(reference.state_dict())


def test_a_different_seed_gives_different_weights(splits):
    a, *_ = train_checkpointed(1, splits["train"], splits["val"])
    b, *_ = train_checkpointed(2, splits["train"], splits["val"])
    assert state_hash(a.state_dict()) != state_hash(b.state_dict())


def test_lease_lost_stops_the_job(splits, tmp_path):
    def on_epoch(epoch, score):
        raise LeaseLost("gone")
    with pytest.raises(LeaseLost):
        train_checkpointed(3, splits["train"], splits["val"], tmp_path / "c.pt", 1, on_epoch)
