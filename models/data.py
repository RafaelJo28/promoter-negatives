"""Sequence arrays for CNN training. Only numpy is needed here, so the dump script can use the Phase 1 venv.

Letters are stored as 0=A 1=C 2=G 3=T. Windows are 601 letters with the TSS at index 300. Training uses
561-letter crops with a random shift of up to 20 letters from the centre, and evaluation uses the fixed
centre crop (proposal Ch. V D).
"""
import numpy as np

WINDOW = 601
CROP = 561
MAX_SHIFT = 20
CENTRE_START = MAX_SHIFT

_LETTER_TO_INDEX = np.full(256, 255, dtype=np.uint8)
for _index, _letter in enumerate("ACGT"):
    _LETTER_TO_INDEX[ord(_letter)] = _index


def encode_windows(seqs):
    """List of equal-length strings to an (n, length) uint8 array. Anything but A, C, G, T is an error."""
    joined = "".join(s.upper() for s in seqs).encode("ascii")
    encoded = _LETTER_TO_INDEX[np.frombuffer(joined, dtype=np.uint8)]
    if (encoded == 255).any():
        raise ValueError("window contains a letter other than A, C, G, T")
    return encoded.reshape(len(seqs), -1)


def centre_crop(bases):
    return bases[:, CENTRE_START:CENTRE_START + CROP]


def random_crop(bases, rng):
    shifts = rng.integers(0, 2 * MAX_SHIFT + 1, size=len(bases))
    return np.stack([row[s:s + CROP] for row, s in zip(bases, shifts)])


def load_split(arrays, split):
    """Positives then negatives of one split, with labels 1 and 0. `arrays` is the dumped npz."""
    positives = arrays["positives"][arrays["positive_split"] == split]
    negatives = arrays["negatives"][arrays["negative_split"] == split]
    bases = np.concatenate([positives, negatives])
    labels = np.r_[np.ones(len(positives)), np.zeros(len(negatives))].astype(np.float32)
    return bases, labels
