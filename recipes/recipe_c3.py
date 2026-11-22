"""Recipe C with a three-letter shuffle: a side-measurement variant, never used to train a model.

Same blocks and same repeat mask as Recipe C, but each block keeps all 64 three-letter counts
instead of the 16 two-letter counts. It runs the existing Eulerian shuffle over overlapping letter
pairs, so the pairs of pairs (the three-letter words) are preserved.
"""
from recipes.recipe_c import block_bounds, eulerian_shuffle


def three_letter_shuffle(seq, rng):
    """Random sequence with the same first two letters and the same three-letter counts as seq."""
    if len(seq) < 4:
        return seq
    pairs = [seq[i:i + 2] for i in range(len(seq) - 1)]
    joined = eulerian_shuffle(pairs, rng)
    shuffled_pairs = [joined[i:i + 2] for i in range(0, len(joined), 2)]
    return shuffled_pairs[0] + "".join(pair[1] for pair in shuffled_pairs[1:])


def make_negative_c3(window, rng, block_size=100):
    """Recipe C3 negative for one case-preserving window."""
    upper = window.upper()
    shuffled = "".join(
        three_letter_shuffle(upper[a:b], rng) for a, b in block_bounds(len(window), block_size)
    )
    return "".join(ch.lower() if orig.islower() else ch for ch, orig in zip(shuffled, window))
