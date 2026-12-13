"""Sharded ISM gives the same importance profile as the single-process reference in explain/ism_importance.py."""
import numpy as np
import torch

from distsys.ism import chunk_bounds, compute_ism_chunk, ism_jobs, merge_ism_chunks
from distsys.jobqueue import FINISHED, JobQueue
from distsys.worker import run_worker
from explain.ism_importance import brute_force_importance
from explain.tiny_cnn import CROP
from distsys_helpers import make_random_study_model


def random_indices(seed):
    return np.random.default_rng(seed).integers(0, 4, size=601, dtype=np.int64)


def test_chunks_of_any_size_reassemble_into_the_reference_ism_profile():
    model = make_random_study_model(seed=3)
    sequence = random_indices(3)
    reference = brute_force_importance(model, sequence)

    for n_chunks in (1, 7, 10):
        sharded = np.zeros(CROP)
        for start, end in chunk_bounds(n_chunks):
            for position, value in compute_ism_chunk(model, sequence, start, end).items():
                sharded[position] = value
        np.testing.assert_allclose(sharded, reference, rtol=1e-4, atol=1e-6, err_msg=f"{n_chunks} chunks")


def test_chunk_bounds_cover_every_position_once():
    for n_chunks in (1, 7, 10, CROP):
        bounds = chunk_bounds(n_chunks)
        covered = [position for start, end in bounds for position in range(start, end)]
        assert covered == list(range(CROP)) and len(bounds) == n_chunks


def test_ism_jobs_run_on_a_queue_worker_and_merge_into_the_reference_profile(tmp_path):
    models = {"C": make_random_study_model(seed=5), "D": make_random_study_model(seed=6)}
    model_paths = {}
    for name, model in models.items():
        model_paths[name] = tmp_path / f"{name}.pt"
        torch.save(model.state_dict(), model_paths[name])
    indices = random_indices(9)
    sequence = "".join("ACGT"[i] for i in indices)

    queue = JobQueue(tmp_path / "q.db")
    assert queue.enqueue(ism_jobs([{"index": 0, "sequence": sequence}], model_paths, n_chunks=4)) == 8
    committed = run_worker(tmp_path / "q.db", tmp_path / "res", "w1", None, lease_seconds=30, poll_seconds=0.01)

    assert committed == 8 and all(job["state"] == FINISHED for job in queue.all_jobs())
    for name, model in models.items():
        merged = merge_ism_chunks(queue, tmp_path / "res", 0, name)
        np.testing.assert_allclose(merged, brute_force_importance(model, indices), rtol=1e-4, atol=1e-6)
