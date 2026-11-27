import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import make_recipe_flank as flank  # noqa: E402


def test_window_is_refused_when_a_known_tss_sits_inside_it_or_it_leaves_the_chromosome():
    known = np.array([1000, 5000])
    assert flank.window_is_clear(3000, known, 10_000)
    assert not flank.window_is_clear(1200, known, 10_000)   # 1000 lies in 900..1500
    assert flank.window_is_clear(1301, known, 10_000)       # window starts at 1001, just past 1000
    assert not flank.window_is_clear(1300, known, 10_000)   # window starts at 1000, so 1000 is inside
    assert not flank.window_is_clear(200, known, 10_000)    # starts below 0
    assert not flank.window_is_clear(9900, known, 10_000)   # ends past the chromosome


def test_flank_centre_lies_in_the_offset_range_and_none_is_returned_when_every_draw_is_blocked():
    rng = np.random.default_rng(0)
    centre = flank.pick_flank_centre(50_000, np.array([], dtype=int), 100_000, rng, 601, 1200)
    assert 601 <= abs(centre - 50_000) <= 1200
    blocked_everywhere = np.arange(0, 100_000, 100)
    assert flank.pick_flank_centre(50_000, blocked_everywhere, 100_000, np.random.default_rng(0), 601, 1200) is None
