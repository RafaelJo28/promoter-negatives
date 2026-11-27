"""The two negative types of Hadad et al. (2026), rebuilt for our promoters (docs/autonomous_decisions.md A68).

Partial shuffle (HS): the 601-letter window is cut into 25 chunks of 24 letters, with the last letter left over. Eight chunks are chosen at random, their letters are pooled and
shuffled across those eight places, and the other 17 chunks and the last letter stay as they were. This is the rule seen in 75% of Hadad's published human negatives
(scripts/analysis_hadad_shuffle_rule.py). The lowercase (repeat) mask of the window stays at the same places, as in Recipe C.

Random fragment (HF): a random centre on the same chromosome, at least 600 letters from every known promoter centre and from every fragment chosen before it. Nothing else
is matched. The strand is chosen at random because the paper does not say which strand is read.
"""
import bisect

from recipes.windows import get_window

CHUNK_SIZE = 24
CHUNKS_SHUFFLED = 8
MIN_CENTRE_DISTANCE = 600
MAX_DRAWS = 2000


def partial_shuffle(window, rng, chunks_shuffled=CHUNKS_SHUFFLED, chunk_size=CHUNK_SIZE):
    """The window with the letters of `chunks_shuffled` random chunks pooled and shuffled over those chunks. The repeat mask keeps its places."""
    letters = list(window.upper())
    n_chunks = len(window) // chunk_size
    chosen_chunks = sorted(rng.sample(range(n_chunks), chunks_shuffled))
    positions = [position for chunk in chosen_chunks for position in range(chunk * chunk_size, (chunk + 1) * chunk_size)]
    pooled_letters = [letters[position] for position in positions]
    rng.shuffle(pooled_letters)
    for position, letter in zip(positions, pooled_letters):
        letters[position] = letter
    return "".join(letter.lower() if original.islower() else letter for letter, original in zip(letters, window))


def distance_to_nearest_centre(centre, sorted_centres):
    """Smallest distance from `centre` to a centre in the sorted list, or None when the list is empty."""
    position = bisect.bisect_left(sorted_centres, centre)
    neighbours = sorted_centres[max(0, position - 1):position + 1]
    return min((abs(centre - other) for other in neighbours), default=None)


def draw_fragment(genome, chromosome, taken_centres, rng, half=300):
    """A fragment window and its centre. `taken_centres` (sorted, one chromosome) gains the new centre. Returns None after MAX_DRAWS failed draws."""
    chromosome_length = len(genome[chromosome])
    for _ in range(MAX_DRAWS):
        centre = rng.randrange(half, chromosome_length - half)
        nearest = distance_to_nearest_centre(centre, taken_centres)
        if nearest is not None and nearest < MIN_CENTRE_DISTANCE:
            continue
        strand = rng.choice("+-")
        window = get_window(genome, chromosome, centre, strand)
        if window is None or "N" in window.upper():
            continue
        bisect.insort(taken_centres, centre)
        return window, centre, strand
    return None
