"""Tiny CNN for the Phase 2 mini run (feasibility check 3). Not the Phase 3 architecture.

Windows are 601 letters (TSS at index 300). Training uses 561-letter crops with a random
shift of up to 20 letters, evaluation uses the fixed centre crop (proposal Ch. V D).
Sequences are stored as base-index arrays (0=A 1=C 2=G 3=T) and one-hot encoded per batch.
"""
import numpy as np
import torch
from sklearn.metrics import roc_auc_score
from torch import nn

WINDOW = 601
CROP = 561
MAX_SHIFT = 20
CENTRE_START = MAX_SHIFT
TSS_INDEX_IN_CROP = 300 - CENTRE_START


class MatmulConv1d(nn.Module):
    """Same-padded stride-1 convolution computed as unfold plus matmul.

    torch's CPU Conv1d on this machine runs at under 1 GFLOP/s (no oneDNN in the arm64
    build), while matmul runs at about 160 GFLOP/s. The maths is identical.
    """

    def __init__(self, in_channels, out_channels, kernel_size):
        super().__init__()
        self.kernel_size = kernel_size
        self.weight = nn.Parameter(torch.empty(out_channels, in_channels * kernel_size))
        self.bias = nn.Parameter(torch.zeros(out_channels))
        nn.init.kaiming_uniform_(self.weight, a=5 ** 0.5)

    def forward(self, x):
        padding = self.kernel_size // 2
        windows = nn.functional.pad(x, (padding, padding)).unfold(2, self.kernel_size, 1)
        windows = windows.permute(0, 2, 1, 3).reshape(x.shape[0], x.shape[2], -1)
        return (windows @ self.weight.t() + self.bias).permute(0, 2, 1)


class TinyPromoterCNN(nn.Module):
    def __init__(self, channels=48):
        super().__init__()
        self.conv1 = MatmulConv1d(4, channels, kernel_size=15)
        self.pool = nn.MaxPool1d(4)
        self.conv2 = MatmulConv1d(channels, channels, kernel_size=9)
        self.head = nn.Linear(2 * channels, 1)

    def forward(self, x):
        h = torch.relu(self.conv1(x))
        h = self.pool(h)
        h = torch.relu(self.conv2(h))
        pooled = torch.cat([h.amax(dim=2), h.mean(dim=2)], dim=1)
        return self.head(pooled)


def one_hot(base_indices):
    """(n, length) uint8 base indices -> (n, 4, length) float32."""
    tensor = torch.from_numpy(np.ascontiguousarray(base_indices)).long()
    return torch.nn.functional.one_hot(tensor, 4).permute(0, 2, 1).float()


def centre_crop(base_indices):
    return base_indices[:, CENTRE_START:CENTRE_START + CROP]


def random_crop(base_indices, rng):
    shifts = rng.integers(0, 2 * MAX_SHIFT + 1, size=len(base_indices))
    return np.stack([row[s:s + CROP] for row, s in zip(base_indices, shifts)])


def predict_logits(model, base_indices, batch_size=512):
    model.eval()
    chunks = []
    with torch.no_grad():
        for start in range(0, len(base_indices), batch_size):
            batch = one_hot(centre_crop(base_indices[start:start + batch_size]))
            chunks.append(model(batch).squeeze(1).numpy())
    return np.concatenate(chunks)


def auroc(model, base_indices, labels):
    return float(roc_auc_score(labels, predict_logits(model, base_indices)))


def train_epoch(model, optimizer, base_indices, labels, rng, batch_size=128, pos_weight=None):
    model.train()
    order = rng.permutation(len(base_indices))
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=None if pos_weight is None else torch.tensor(float(pos_weight)))
    total_loss = 0.0
    for start in range(0, len(order), batch_size):
        picked = order[start:start + batch_size]
        batch_x = one_hot(random_crop(base_indices[picked], rng))
        batch_y = torch.from_numpy(labels[picked]).float()
        optimizer.zero_grad()
        loss = loss_fn(model(batch_x).squeeze(1), batch_y)
        loss.backward()
        optimizer.step()
        total_loss += float(loss) * len(picked)
    return total_loss / len(order)
