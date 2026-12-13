"""Parallel in-silico mutagenesis: split 561 positions x 3 substitutions across workers.

For one 601-base sequence and one trained model, ISM importance at position i is
mean over the three alternative bases b of f(x) - f(x with b at i).  The 561
crop positions are divided into chunks; each chunk is one queue job.  Workers
compute ISM for their chunk, write a per-chunk result, and the chunks are merged
into one full ISM profile.

Nothing about the science changes: same model, same sequences, same ISM
definition as explain/ism_importance.py.  Only the work is sharded.
"""
import json
import os
import time
from pathlib import Path

import numpy as np
import torch

from explain.tiny_cnn import CROP, ShallowPositionalCNN, centre_crop, one_hot
from distsys.store import attempt_folder, write_marker

VARIANT = "wide_12"
ARCHITECTURE = "shallow"
CHANNELS = 256
POSITION_BINS = 12
KERNEL_SIZE = 7
ALPHABET = "ACGT"


def sequence_to_indices(sequence):
    """601 letters A/C/G/T (any case) to base indices 0-3. Raises ValueError for another length or letter."""
    if len(sequence) != 601:
        raise ValueError(f"sequence must be 601 bases, got {len(sequence)}")
    bad = sorted({base for base in sequence.upper() if base not in ALPHABET})
    if bad:
        raise ValueError(f"sequence contains invalid bases: {bad}")
    return np.array([ALPHABET.index(base) for base in sequence.upper()], dtype=np.int64)


def chunk_bounds(n_chunks):
    """The CROP positions cut into at most n_chunks consecutive [start, end) ranges of equal size (the last may be shorter)."""
    size = -(-CROP // n_chunks)
    return [(start, min(start + size, CROP)) for start in range(0, CROP, size)]


def ism_jobs(sequences, model_paths, n_chunks):
    """Queue jobs (recipe 'ism', seed = sequence index, stage '<model>_pos<start>-<end>', payload) for every sequence x model x chunk.

    sequences: list of {"index": int, "sequence": 601 letters}. model_paths: {"C": path, "D": path}.
    """
    jobs = []
    for entry in sequences:
        sequence_to_indices(entry["sequence"])  # reject a bad sequence at enqueue time, not on a worker
        for model, model_path in model_paths.items():
            for start, end in chunk_bounds(n_chunks):
                payload = {"model": model, "model_path": str(model_path), "sequence": entry["sequence"], "start": start, "end": end}
                jobs.append(("ism", entry["index"], f"{model}_pos{start}-{end}", payload))
    return jobs


def build_ism_model(model_path):
    """Build the CNN architecture and load weights from model.pt."""
    model = ShallowPositionalCNN(channels=CHANNELS, kernel_size=KERNEL_SIZE,
                                 position_bins=POSITION_BINS)
    state = torch.load(model_path, weights_only=False)
    if isinstance(state, dict) and "model" in state:
        state = state["model"]
    model.load_state_dict(state)
    model.eval()
    return model


def compute_ism_chunk(model, base_indices, chunk_start, chunk_end, batch_size=256):
    """ISM importance for crop positions [chunk_start, chunk_end) of one sequence.

    Returns {position: importance} for every position in the chunk.
    """
    model.eval()
    base_indices = np.asarray(base_indices, dtype=np.int64)
    if base_indices.ndim == 1:
        base_indices = base_indices[None, :]  # (1, 601)
    reference = centre_crop(base_indices).astype(np.int64)[0]  # (CROP,)
    with torch.no_grad():
        f0 = float(model(one_hot(reference[None, :])).squeeze())

    importance = {}
    mutants, position_map = [], []
    for i in range(chunk_start, chunk_end):
        ref_base = int(reference[i])
        for alt_base in range(4):
            if alt_base == ref_base:
                continue
            mutated = reference.copy()
            mutated[i] = alt_base
            mutants.append(mutated)
            position_map.append(i - chunk_start)

    with torch.no_grad():
        for bstart in range(0, len(mutants), batch_size):
            batch = mutants[bstart:bstart + batch_size]
            batch_x = one_hot(np.stack(batch))
            logits = model(batch_x).squeeze(1).numpy()
            for j, logit in enumerate(logits):
                pos_idx = position_map[bstart + j]
                importance.setdefault(chunk_start + pos_idx, []).append(f0 - float(logit))

    return {pos: sum(scores) / len(scores) for pos, scores in importance.items()}


def run_ism_job(job, attempt_dir):
    """Runs one ISM chunk job from its payload. Writes ism.npy, positions.npy and result.json to attempt_dir, the marker last."""
    started = time.time()
    attempt_dir = Path(attempt_dir)
    attempt_dir.mkdir(parents=True, exist_ok=True)
    payload = json.loads(job["payload"])
    model = build_ism_model(payload["model_path"])
    base_indices = sequence_to_indices(payload["sequence"])
    importance = compute_ism_chunk(model, base_indices, payload["start"], payload["end"])

    positions = sorted(importance)
    values = np.array([importance[p] for p in positions], dtype=np.float32)
    np.save(attempt_dir / "ism.npy", values)
    np.save(attempt_dir / "positions.npy", np.array(positions, dtype=np.int32))
    result = {
        "recipe": job["recipe"], "seed": job["seed"], "stage": job["stage"], "model": payload["model"],
        "chunk_start": payload["start"], "chunk_end": payload["end"], "n_positions": len(positions),
        "model_path": payload["model_path"], "seconds": round(time.time() - started, 2),
    }
    write_atomically(attempt_dir / "result.json", lambda path: path.write_text(json.dumps(result, indent=2)))
    write_marker(attempt_dir, ("result.json", "ism.npy", "positions.npy"))
    return result


def write_atomically(path, write):
    temporary = Path(str(path) + ".tmp")
    write(temporary)
    os.replace(temporary, path)


def merge_ism_chunks(queue, results_root, sequence_index, model):
    """The full ISM profile (CROP values, by position) of one sequence under one model, from the committed chunk results.

    None while any chunk of it is not finished or its result does not verify.
    """
    from distsys.worker import committed_result

    chunk_jobs = [job for job in queue.all_jobs()
                  if job["recipe"] == "ism" and job["seed"] == sequence_index and job["stage"].startswith(f"{model}_pos")]
    profile = np.full(CROP, np.nan, dtype=np.float32)
    for job in chunk_jobs:
        if committed_result(queue, results_root, job) is None:
            return None
        folder = attempt_folder(results_root, job["recipe"], job["seed"], job["stage"], job["winning_attempt"])
        profile[np.load(folder / "positions.npy")] = np.load(folder / "ism.npy")
    if np.isnan(profile).any():
        return None
    return profile
