"""Small synthetic training arrays with the same keys and shapes as data/processed/v2/train_arrays_*.npz (random letters, a planted GC bump)."""
import numpy as np


def make_synthetic_arrays(path, pairs_per_split=(240, 80, 80), seed=0):
    rng = np.random.default_rng(seed)
    positives, negatives, positive_split, negative_split = [], [], [], []
    for split, count in zip(("train", "val", "test"), pairs_per_split):
        pos = rng.integers(0, 4, size=(count, 601), dtype=np.uint8)
        neg = rng.integers(0, 4, size=(count, 601), dtype=np.uint8)
        bump = rng.random((count, 120)) < 0.45  # a GC-rich stretch around the start site in the "promoters" only
        pos[:, 250:370] = np.where(bump, rng.integers(1, 3, size=(count, 120), dtype=np.uint8), pos[:, 250:370])
        positives.append(pos)
        negatives.append(neg)
        positive_split += [split] * count
        negative_split += [split] * count
    np.savez(path, positives=np.concatenate(positives), negatives=np.concatenate(negatives),
             positive_split=np.array(positive_split), negative_split=np.array(negative_split))


def make_random_study_model(seed):
    """An untrained network with the study architecture (wide_12) and fixed random weights, so tests run without the trained .pt files."""
    import torch

    from distsys.ism import CHANNELS, KERNEL_SIZE, POSITION_BINS
    from explain.tiny_cnn import ShallowPositionalCNN

    torch.manual_seed(seed)
    model = ShallowPositionalCNN(channels=CHANNELS, kernel_size=KERNEL_SIZE, position_bins=POSITION_BINS)
    model.eval()
    return model
