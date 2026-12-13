"""One training job of the study (wide_12 CNN, one recipe, one seed) that can be stopped at any moment and resumed.

`train_checkpointed` is `cv_position_cnn.train_with_early_stopping` (the loop of every network in the study) with one addition:
after each epoch (or every `checkpoint_every` epochs) it writes a checkpoint holding everything the loop needs to carry on:
model weights, optimizer state, the numpy and torch random-number states, the best weights so far, best epoch and best score.
A job resumed from a checkpoint therefore draws the same random numbers as an uninterrupted job and ends with the SAME weights.
The tests prove this bit for bit against the original loop (same machine, same thread count).

Nothing about the science changes: same network, settings, seeds, split and early stopping as `notebooks/train_10_runs.ipynb`.
"""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from analysis_position_cnn import LEARNING_RATE, MAX_EPOCHS, PATIENCE, WEIGHT_DECAY, build_model, load_split  # noqa: E402
from explain.tiny_cnn import auroc, predict_logits, train_epoch  # noqa: E402

from distsys.store import MARKER_NAME, write_marker  # noqa: E402

VARIANT = "wide_12"
ARCHITECTURE = "shallow"
SHUFFLE_SEED_OFFSET = 10_000  # the label permutation of a control uses seed + 10000, as in the notebooks
ARRAYS_FILE = {"C": "train_arrays_C.npz", "D": "train_arrays_D.npz", "E": "train_arrays_E5.npz"}


class LeaseLost(Exception):
    """Raised inside a job when the queue says this attempt no longer owns the job."""


def write_atomically(path, write):
    temporary = Path(str(path) + ".tmp")
    write(temporary)
    os.replace(temporary, path)  # a half-written file never replaces a good one


def state_hash(state_dict):
    """SHA-256 over the weights, in a fixed order. Two models have equal hashes only if every weight is bit-identical."""
    digest = hashlib.sha256()
    for name in sorted(state_dict):
        digest.update(name.encode())
        digest.update(state_dict[name].detach().cpu().contiguous().numpy().tobytes())
    return digest.hexdigest()


def train_checkpointed(seed, train, validation, checkpoint_path=None, checkpoint_every=1, on_epoch=None, variant=VARIANT):
    """Returns (model at its best validation epoch, that epoch, its validation AUROC, info).

    info: {"resumed_from_epoch": 0 or the epoch of the checkpoint it continued from, "epochs_trained_here": epochs this call ran}.
    on_epoch(epoch, validation_auroc) is called after every epoch and may raise (e.g. LeaseLost or a simulated crash).
    """
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    model = build_model(ARCHITECTURE, variant)
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=WEIGHT_DECAY)
    best_score, best_epoch, best_state = -1.0, 0, None
    epoch = 0
    resumed_from = 0
    if checkpoint_path is not None and Path(checkpoint_path).exists():
        checkpoint = torch.load(checkpoint_path, weights_only=False)
        model.load_state_dict(checkpoint["model"])
        optimizer.load_state_dict(checkpoint["optimizer"])
        rng.bit_generator.state = checkpoint["numpy_rng"]
        torch.set_rng_state(checkpoint["torch_rng"])
        best_score, best_epoch, best_state = checkpoint["best_score"], checkpoint["best_epoch"], checkpoint["best_state"]
        epoch = resumed_from = checkpoint["epoch"]
    trained_here = 0
    while epoch < MAX_EPOCHS:
        # the same stop rule as the original loop, tested after each epoch (and so also right after a resume)
        if epoch > 0 and epoch - best_epoch >= PATIENCE:
            break
        epoch += 1
        train_epoch(model, optimizer, train[0], train[1], rng)
        trained_here += 1
        score = auroc(model, *validation)
        if score > best_score:
            best_score, best_epoch = score, epoch
            best_state = {name: tensor.clone() for name, tensor in model.state_dict().items()}
        if checkpoint_path is not None and epoch % checkpoint_every == 0:
            snapshot = {"epoch": epoch, "model": model.state_dict(), "optimizer": optimizer.state_dict(),
                        "numpy_rng": rng.bit_generator.state, "torch_rng": torch.get_rng_state(),
                        "best_score": best_score, "best_epoch": best_epoch, "best_state": best_state}
            write_atomically(checkpoint_path, lambda path: torch.save(snapshot, path))
        if on_epoch is not None:
            on_epoch(epoch, score)
    model.load_state_dict(best_state)
    return model, best_epoch, best_score, {"resumed_from_epoch": resumed_from, "epochs_trained_here": trained_here}


_ARRAY_CACHE = {}


def load_splits(arrays_dir, recipe):
    """{'train': (windows, labels), 'val': ..., 'test': ...} of one recipe's training arrays (cached inside the process)."""
    key = (str(arrays_dir), recipe)
    if key not in _ARRAY_CACHE:
        archive = np.load(Path(arrays_dir) / ARRAYS_FILE[recipe], allow_pickle=True)
        arrays = {name: archive[name] for name in archive.files}
        _ARRAY_CACHE[key] = {split: load_split(arrays, split) for split in ("train", "val", "test")}
    return _ARRAY_CACHE[key]


def run_training_job(job, attempt_dir, checkpoint_path, arrays_dir, checkpoint_every=1, on_epoch=None):
    """The whole job: train (resuming if a checkpoint exists), score the test split once, write outputs, write the marker last.

    stage 'train' is a real network, stage 'null' is a control with the training labels shuffled (validation and test stay real).
    checkpoint_every=0 switches checkpoints off (the baseline "retry from scratch"). Returns the result dict.
    """
    started = time.time()
    attempt_dir = Path(attempt_dir)
    attempt_dir.mkdir(parents=True, exist_ok=True)
    Path(checkpoint_path).parent.mkdir(parents=True, exist_ok=True)
    splits = load_splits(arrays_dir, job["recipe"])
    train_windows, train_labels = splits["train"]
    if job["stage"] == "null":
        train_labels = np.random.default_rng(job["seed"] + SHUFFLE_SEED_OFFSET).permutation(train_labels)
    model, best_epoch, validation_auroc, info = train_checkpointed(
        job["seed"], (train_windows, train_labels), splits["val"], checkpoint_path if checkpoint_every > 0 else None,
        max(checkpoint_every, 1), on_epoch)
    test_windows, test_labels = splits["test"]
    result = {"recipe": job["recipe"], "seed": job["seed"], "stage": job["stage"], "variant": VARIANT, "best_epoch": best_epoch,
              "val_auroc": validation_auroc, "test_auroc": float(roc_auc_score(test_labels, predict_logits(model, test_windows))),
              "weights_sha256": state_hash(model.state_dict()), "attempt": job["attempts"], **info,
              "torch": torch.__version__, "numpy": np.__version__, "threads": torch.get_num_threads(),
              "seconds": round(time.time() - started, 2)}
    write_atomically(attempt_dir / "model.pt", lambda path: torch.save(model.state_dict(), path))
    write_atomically(attempt_dir / "result.json", lambda path: path.write_text(json.dumps(result, indent=2)))
    write_marker(attempt_dir, ("model.pt", "result.json"))  # written last: its presence means the attempt finished
    return result
