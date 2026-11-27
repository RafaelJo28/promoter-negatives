import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from recipes import hadad_negatives as hadad  # noqa: E402


def random_window(rng, length=601):
    return "".join(rng.choice("ACGT") for _ in range(length))


def test_partial_shuffle_keeps_letter_counts_the_last_letter_and_about_two_thirds_of_the_window():
    rng = random.Random(0)
    window = random_window(rng)
    negative = hadad.partial_shuffle(window, rng)
    assert len(negative) == 601
    assert Counter(negative) == Counter(window)
    assert negative[600] == window[600]
    unchanged_chunks = sum(window[i * 24:(i + 1) * 24] == negative[i * 24:(i + 1) * 24] for i in range(25))
    assert unchanged_chunks >= 17


def test_partial_shuffle_changes_exactly_the_chosen_eight_chunks_and_pools_their_letters():
    rng = random.Random(1)
    window = random_window(rng)
    negative = hadad.partial_shuffle(window, rng)
    changed = [i for i in range(25) if window[i * 24:(i + 1) * 24] != negative[i * 24:(i + 1) * 24]]
    assert 7 <= len(changed) <= 8
    pooled_before = Counter("".join(window[i * 24:(i + 1) * 24] for i in changed))
    pooled_after = Counter("".join(negative[i * 24:(i + 1) * 24] for i in changed))
    assert pooled_before == pooled_after


def test_partial_shuffle_keeps_the_lowercase_mask_in_place():
    rng = random.Random(2)
    window = "".join(rng.choice("ACGT") for _ in range(300)) + "".join(rng.choice("acgt") for _ in range(301))
    negative = hadad.partial_shuffle(window, rng)
    assert [letter.islower() for letter in negative] == [letter.islower() for letter in window]


def test_same_seed_gives_the_same_shuffle():
    window = random_window(random.Random(3))
    assert hadad.partial_shuffle(window, random.Random(5)) == hadad.partial_shuffle(window, random.Random(5))


def test_distance_to_nearest_centre_looks_at_both_neighbours():
    assert hadad.distance_to_nearest_centre(500, [100, 520, 900]) == 20
    assert hadad.distance_to_nearest_centre(50, [100, 520]) == 50
    assert hadad.distance_to_nearest_centre(1000, [100, 520]) == 480
    assert hadad.distance_to_nearest_centre(5, []) is None


def test_fragments_keep_600_letters_from_known_centres_and_from_each_other():
    rng = random.Random(4)
    genome = {"chr1": random_window(rng, 20000)}
    known = [3000, 9000]
    taken = list(known)
    centres = []
    for _ in range(8):
        window, centre, strand = hadad.draw_fragment(genome, "chr1", taken, rng)
        assert len(window) == 601
        assert strand in "+-"
        centres.append(centre)
    everything = known + centres
    for i, first in enumerate(everything):
        for second in everything[i + 1:]:
            assert abs(first - second) >= 600
    assert taken == sorted(taken)


def test_fragments_skip_windows_with_unknown_letters():
    rng = random.Random(6)
    genome = {"chr1": "N" * 10000 + random_window(rng, 10000)}
    window, centre, _ = hadad.draw_fragment(genome, "chr1", [], rng)
    assert "N" not in window.upper()
    assert centre >= 10300


def test_draw_fragment_gives_up_when_no_place_is_free():
    rng = random.Random(7)
    genome = {"chr1": random_window(rng, 1000)}
    assert hadad.draw_fragment(genome, "chr1", [500], rng) is None
