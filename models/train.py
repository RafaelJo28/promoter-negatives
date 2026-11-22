"""Train one promoter CNN (one recipe, one seed) with per-epoch checkpoints and a marker file written last.

A run that was interrupted continues from its latest checkpoint with the same seed, including optimizer and
random-number state. Fitting uses the train split only. The validation split picks the epoch and stops training.
The test split is scored once, after training, and never influences anything.
"""
import json
import os
import time
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import roc_auc_score
from torch import nn

from models.cnn import PromoterCNN, one_hot
from models.data import centre_crop, load_split, random_crop
from pipeline.store import MARKER_NAME, write_marker

CHECKPOINT_NAME = "checkpoint.pt"
SHUFFLE_SEED_OFFSET = 10_000


def pick_device(requested):
    if requested != "auto":
        return torch.device(requested)
    if torch.cuda.is_available():
        return torch.device("cuda")
    return torch.device("cpu")


def write_atomically(path, write):
    temporary = Path(str(path) + ".tmp")
    write(temporary)
    os.replace(temporary, path)


def predict_logits(model, bases, device, batch_size=512):
    model.eval()
    chunks = []
    with torch.no_grad():
        for start in range(0, len(bases), batch_size):
            batch = one_hot(centre_crop(bases[start:start + batch_size])).to(device)
            chunks.append(model(batch).cpu().numpy())
    return np.concatenate(chunks)


def auroc(model, bases, labels, device):
    return float(roc_auc_score(labels, predict_logits(model, bases, device)))


def train_one_epoch(model, optimizer, bases, labels, rng, batch_size, device):
    model.train()
    loss_fn = nn.BCEWithLogitsLoss()
    order = rng.permutation(len(bases))
    total = 0.0
    for start in range(0, len(order), batch_size):
        picked = order[start:start + batch_size]
        batch_x = one_hot(random_crop(bases[picked], rng)).to(device)
        batch_y = torch.from_numpy(labels[picked]).to(device)
        optimizer.zero_grad()
        loss = loss_fn(model(batch_x), batch_y)
        loss.backward()
        optimizer.step()
        total += loss.item() * len(picked)
    return total / len(order)


def capture_state(model, optimizer, rng, progress):
    return {
        "model": model.state_dict(), "optimizer": optimizer.state_dict(), "progress": progress,
        "numpy_rng": rng.bit_generator.state, "torch_rng": torch.get_rng_state(),
        "cuda_rng": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None,
    }


def restore_state(checkpoint, model, optimizer, rng):
    model.load_state_dict(checkpoint["model"])
    optimizer.load_state_dict(checkpoint["optimizer"])
    rng.bit_generator.state = checkpoint["numpy_rng"]
    torch.set_rng_state(checkpoint["torch_rng"])
    if checkpoint["cuda_rng"] is not None and torch.cuda.is_available():
        torch.cuda.set_rng_state_all(checkpoint["cuda_rng"])
    return checkpoint["progress"]


def train_one_run(arrays_path, run_dir, recipe, seed, max_epochs=30, patience=5, batch_size=256,
                  learning_rate=1e-3, weight_decay=1e-4, label_shuffle=False, device_name="auto", on_epoch=None):
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    if (run_dir / MARKER_NAME).exists():
        return json.load(open(run_dir / "result.json"))

    device = pick_device(device_name)
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    arrays = np.load(arrays_path, allow_pickle=True)
    train_x, train_y = load_split(arrays, "train")
    val_x, val_y = load_split(arrays, "val")
    test_x, test_y = load_split(arrays, "test")
    if label_shuffle:
        train_y = np.random.default_rng(seed + SHUFFLE_SEED_OFFSET).permutation(train_y)

    model = PromoterCNN().to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate, weight_decay=weight_decay)
    progress = {"epochs_done": 0, "best_val": -1.0, "best_epoch": 0, "since_best": 0, "resumes": 0, "history": []}
    best_weights = None
    checkpoint_path = run_dir / CHECKPOINT_NAME
    if checkpoint_path.exists():
        checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)
        progress = restore_state(checkpoint, model, optimizer, rng)
        progress["resumes"] += 1
        best_weights = checkpoint.get("best_weights")

    while progress["epochs_done"] < max_epochs and progress["since_best"] < patience:
        started = time.time()
        loss = train_one_epoch(model, optimizer, train_x, train_y, rng, batch_size, device)
        val_auroc = auroc(model, val_x, val_y, device)
        progress["epochs_done"] += 1
        if val_auroc > progress["best_val"]:
            progress.update(best_val=val_auroc, best_epoch=progress["epochs_done"], since_best=0)
            best_weights = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        else:
            progress["since_best"] += 1
        progress["history"].append({"epoch": progress["epochs_done"], "loss": loss, "val_auroc": val_auroc,
                                    "seconds": round(time.time() - started, 1)})
        state = capture_state(model, optimizer, rng, progress)
        state["best_weights"] = best_weights
        write_atomically(checkpoint_path, lambda path: torch.save(state, path))
        print(f"{recipe} seed {seed} epoch {progress['epochs_done']}: loss {loss:.4f} val AUROC {val_auroc:.4f}", flush=True)
        if on_epoch is not None:
            on_epoch(progress["epochs_done"], val_auroc)

    model.load_state_dict(best_weights)
    result = {
        "recipe": recipe, "seed": seed, "label_shuffle": label_shuffle, "device": str(device),
        "torch": torch.__version__, "epochs_run": progress["epochs_done"], "best_epoch": progress["best_epoch"],
        "val_auroc": progress["best_val"], "test_auroc": auroc(model, test_x, test_y, device),
        "resumes": progress["resumes"], "history": progress["history"],
        "settings": {"max_epochs": max_epochs, "patience": patience, "batch_size": batch_size,
                     "learning_rate": learning_rate, "weight_decay": weight_decay},
    }
    write_atomically(run_dir / "model.pt", lambda path: torch.save(model.state_dict(), path))
    write_atomically(run_dir / "result.json", lambda path: path.write_text(json.dumps(result, indent=2)))
    write_marker(run_dir, ("model.pt", "result.json"))
    return result
