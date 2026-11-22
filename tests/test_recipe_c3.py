import random
from collections import Counter

from recipes.recipe_c import block_bounds
from recipes.recipe_c3 import make_negative_c3, three_letter_shuffle


def _words(seq, k):
    return Counter(seq[i:i + k] for i in range(len(seq) - k + 1))


def test_three_letter_shuffle_keeps_all_two_and_three_letter_counts_and_the_ends():
    rng = random.Random(1)
    source = random.Random(2)
    seq = "".join(source.choice("ACGT") for _ in range(100))
    shuffled = three_letter_shuffle(seq, rng)
    assert shuffled != seq
    assert _words(shuffled, 3) == _words(seq, 3)
    assert _words(shuffled, 2) == _words(seq, 2)
    assert shuffled[:2] == seq[:2]
    assert shuffled[-2:] == seq[-2:]


def test_make_negative_c3_keeps_blocks_and_mask():
    rng = random.Random(3)
    source = random.Random(4)
    window = "".join(source.choice("ACGTacgt") for _ in range(601))
    negative = make_negative_c3(window, rng)
    assert len(negative) == 601
    assert [c.islower() for c in negative] == [c.islower() for c in window]
    for a, b in block_bounds(601, 100):
        assert _words(negative[a:b].upper(), 3) == _words(window[a:b].upper(), 3)
