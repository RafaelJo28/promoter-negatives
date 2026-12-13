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
POSITIONS_PER_CHUNK = 56  # 561 / 10 ~= 56 positions per worker chunk


def ism_job_id(sequence_index, chunk_start, chunk_end):
    return f"ism_seq{sequence_index}_pos{chunk_start}-{chunk_end}"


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


def run_ism_job(job, attempt_dir, checkpoint_path, arrays_dir, on_epoch=None):
    """Run one ISM chunk job.

    job: {"recipe": "ism", "seed": sequence_index, "stage": "pos_START_END",
          "model_path": ..., "sequence": base_indices (601,) or None}
    Writes result.json + ism.npy to attempt_dir, marker last.
    """
    started = time.time()
    attempt_dir = Path(attempt_dir)
    attempt_dir.mkdir(parents=True, exist_ok=True)

    _, stage = job["stage"].split("_", 1) if "_" in job["stage"] else ("", job["stage"])
    chunk_start, chunk_end = (int(x) for x in stage.split("-"))

    model_path = job["model_path"]
    model = build_ism_model(model_path)

    sequence = job.get("sequence")
    if sequence is None:
        raise ValueError("ISM job needs a 'sequence' (601 base indices)")
    base_indices = np.asarray(sequence, dtype=np.int64)

    importance = compute_ism_chunk(model, base_indices, chunk_start, chunk_end)

    positions = sorted(importance)
    values = np.array([importance[p] for p in positions], dtype=np.float32)
    np.save(attempt_dir / "ism.npy", values)
    np.save(attempt_dir / "positions.npy", np.array(positions, dtype=np.int32))
    result = {
        "recipe": job["recipe"], "seed": job["seed"], "stage": job["stage"],
        "chunk_start": chunk_start, "chunk_end": chunk_end,
        "n_positions": len(positions),
        "model_path": model_path,
        "seconds": round(time.time() - started, 2),
    }
    write_atomically(attempt_dir / "result.json",
                     lambda path: path.write_text(json.dumps(result, indent=2)))
    write_marker(attempt_dir, ("result.json", "ism.npy", "positions.npy"))
    return result


def write_atomically(path, write):
    temporary = Path(str(path) + ".tmp")
    write(temporary)
    import os
    os.replace(temporary, path)


def merge_ism_chunks(results_root, sequence_index, n_chunks):
    """Merge per-chunk ISM results into one full profile (position -> importance).

    Only chunks with a valid marker are included.  Returns (positions, importance)
    sorted by position, or None if any chunk is missing/invalid.
    """
    from distsys.store import read_result, marker_is_valid, attempt_folder

    all_positions, all_values = [], []
    for chunk in range(n_chunks):
        chunk_start = chunk * POSITIONS_PER_CHUNK
        chunk_end = min(chunk_start + POSITIONS_PER_CHUNK, CROP)
        # recipe="ism", seed=sequence_index, stage="pos_START_END"
        folder = attempt_folder(results_root, "ism", sequence_index,
                                f"pos_{chunk_start}-{chunk_end}", 1)
        if not marker_is_valid(folder):
            return None
        result = read_result(folder)
        positions = np.load(folder / "positions.npy")
        values = np.load(folder / "ism.npy")
        all_positions.append(positions)
        all_values.append(values)

    positions = np.concatenate(all_positions)
    values = np.concatenate(all_values)
    order = np.argsort(positions)
    return positions[order], values[order]