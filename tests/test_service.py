import json

import numpy as np
import pytest

from pipeline.store import job_folder, write_marker

torch = pytest.importorskip("torch")

from models.cnn import PromoterCNN, one_hot  # noqa: E402
from models.data import CROP, WINDOW, centre_crop  # noqa: E402
from pipeline.service import choose_served_run, ism_importance, score_request, validate_sequence  # noqa: E402


def _write_run(root, recipe, seed, test_auroc):
    folder = job_folder(root, recipe, seed, "train")
    folder.mkdir(parents=True)
    (folder / "result.json").write_text(json.dumps({"test_auroc": test_auroc}))
    write_marker(folder, ["result.json"])


def test_median_rule_picks_the_run_closest_to_the_median_not_the_best(tmp_path):
    for seed, auroc in [(1, 0.97), (2, 0.93), (3, 0.88), (4, 0.84), (5, 0.81), (6, 0.70)]:
        _write_run(tmp_path, "C", seed, auroc)
    assert choose_served_run(tmp_path, "C", [1, 2, 3, 4, 5, 6]) == 3


def test_median_rule_breaks_ties_by_the_lower_seed(tmp_path):
    for seed, auroc in [(7, 0.88), (3, 0.92), (5, 0.90), (4, 0.90)]:
        _write_run(tmp_path, "D", seed, auroc)
    assert choose_served_run(tmp_path, "D", [7, 3, 5, 4]) == 4


def test_median_rule_ignores_runs_below_the_gate_and_returns_none_when_none_pass(tmp_path):
    _write_run(tmp_path, "C", 1, 0.79)
    assert choose_served_run(tmp_path, "C", [1]) is None


def test_ism_matches_a_one_position_at_a_time_loop():
    torch.manual_seed(0)
    model = PromoterCNN(channels=(8, 8, 8)).eval()
    bases = np.random.default_rng(0).integers(0, 4, size=WINDOW, dtype=np.uint8)
    score, importance = ism_importance(model, bases, torch.device("cpu"))

    reference = centre_crop(bases[None, :])[0]
    with torch.no_grad():
        f0 = float(model(one_hot(reference[None, :])))
        expected = np.zeros(CROP)
        for i in (0, 100, 280, 560):
            drops = []
            for base in range(4):
                if base == reference[i]:
                    continue
                mutated = reference.copy()
                mutated[i] = base
                drops.append(f0 - float(model(one_hot(mutated[None, :]))))
            expected[i] = np.mean(drops)
    assert score == pytest.approx(f0, abs=1e-5)
    assert importance.shape == (CROP,)
    for i in (0, 100, 280, 560):
        assert importance[i] == pytest.approx(expected[i], abs=1e-5)


@pytest.mark.parametrize("bad", ["ACGT", "A" * 600, "A" * 602, "N" * 601, "A" * 600 + "U", 12345, None])
def test_bad_sequences_are_rejected(bad):
    with pytest.raises(ValueError):
        validate_sequence(bad)


def test_lowercase_is_accepted_and_response_has_both_recipes():
    models = {r: PromoterCNN(channels=(8, 8, 8)).eval() for r in ("C", "D")}
    response = score_request(models, "acgt" * 150 + "a", torch.device("cpu"))
    assert set(response) == {"C", "D"}
    assert len(response["C"]["ism_importance"]) == CROP
    assert 0.0 <= response["D"]["promoter_probability"] <= 1.0
