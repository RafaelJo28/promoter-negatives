"""The promoter CNN used for all full runs (Phase 3).

Three convolution blocks, each with batch norm and ReLU, with max pooling after the first two. The head takes the
maximum and the mean of the last block over positions (over the whole window when position_bins is 1, or inside each of
position_bins equal regions so the head also knows where a pattern occurs), applies dropout, and outputs one logit. Input is
(batch, 4, length) one-hot, so the same network scores 561-letter crops and ISM-mutated sequences.
"""
import numpy as np
import torch
from torch import nn

DEFAULT_CHANNELS = (64, 128, 128)
DEFAULT_KERNELS = (15, 9, 7)


class PromoterCNN(nn.Module):
    def __init__(self, channels=DEFAULT_CHANNELS, kernels=DEFAULT_KERNELS, dropout=0.3, position_bins=1):
        super().__init__()
        self.position_bins = position_bins
        layers, in_channels = [], 4
        for block, (out_channels, kernel) in enumerate(zip(channels, kernels)):
            layers += [nn.Conv1d(in_channels, out_channels, kernel, padding=kernel // 2),
                       nn.BatchNorm1d(out_channels), nn.ReLU()]
            if block < len(channels) - 1:
                layers.append(nn.MaxPool1d(4))
            in_channels = out_channels
        self.features = nn.Sequential(*layers)
        self.head = nn.Sequential(nn.Dropout(dropout), nn.Linear(2 * in_channels * position_bins, 1))

    def forward(self, x):
        h = self.features(x)
        pooled = torch.cat([nn.functional.adaptive_max_pool1d(h, self.position_bins).flatten(1),
                            nn.functional.adaptive_avg_pool1d(h, self.position_bins).flatten(1)], dim=1)
        return self.head(pooled).squeeze(1)


def one_hot(bases):
    """(n, length) uint8 base indices to (n, 4, length) float32."""
    tensor = torch.from_numpy(np.ascontiguousarray(bases)).long()
    return nn.functional.one_hot(tensor, 4).permute(0, 2, 1).float()
