"""In-silico mutagenesis importance for the Phase 2 mini run (proposal Ch. V E, Ch. VI E).

For a sequence x and position i, d(i, b) = f(x) - f(x with base b at i), where f is the
model logit. The importance of position i is the mean of d over the three bases b that
differ from the reference letter.
"""
import numpy as np
import torch
from tangermeme.saturation_mutagenesis import saturation_mutagenesis

from explain.tiny_cnn import CROP, centre_crop, one_hot


def hypothetical_contributions(model, base_indices, batch_size=256):
    """Mean-centred ISM scores for all four bases at every position, shape (n, 4, CROP).

    hyp[n, b, i] = f(x with b at i) - mean over the four bases of f(x with that base at i).
    The reference base counts as f(x). At the reference base this equals 0.75 * the
    proposal's importance of position i.
    """
    model.eval()
    x = one_hot(centre_crop(base_indices))
    attr = saturation_mutagenesis(
        model, x, hypothetical=True, batch_size=batch_size, device="cpu", target=0,
    )
    return attr.numpy().astype(np.float32)


def signed_mean_decrease(hyp, base_indices):
    """Proposal importance per position, shape (n, CROP): mean of f(x) - f(x_i->b) over b != reference."""
    reference = centre_crop(base_indices).astype(np.int64)
    at_reference = np.take_along_axis(hyp, reference[:, None, :], axis=1)[:, 0, :]
    return at_reference * (4.0 / 3.0)


def brute_force_importance(model, base_indices_row):
    """Slow reference implementation for one sequence, used to check the fast path."""
    model.eval()
    reference = centre_crop(base_indices_row[None, :])[0]
    with torch.no_grad():
        f0 = float(model(one_hot(reference[None, :])).squeeze())
        importance = np.zeros(CROP, dtype=np.float64)
        for i in range(CROP):
            decreases = []
            for base in range(4):
                if base == reference[i]:
                    continue
                mutated = reference.copy()
                mutated[i] = base
                decreases.append(f0 - float(model(one_hot(mutated[None, :])).squeeze()))
            importance[i] = np.mean(decreases)
    return importance
