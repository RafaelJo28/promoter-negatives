import random

import numpy as np
import pandas as pd
import pytest

from recipes.matching import (
    DINUCS, MATCHED_VALUES, composition_classifier, composition_features, dinucleotide_table,
    evaluate_negative_set, gc_quartile, grade_at_least, grade_at_most, is_narrowable, matching_table,
    profile_table, smd_to_real, verdict)

LIMITS = {
    "smd_mean": (0.05, 0.10), "smd_cd": (0.05, 0.10), "ks": (0.04, 0.08), "smd_strata": (0.10, 0.20),
    "smd_dinuc": (0.10, 0.20), "composition_auroc_upper": (0.52, 0.55),
    "coverage_overall": (0.90, 0.70), "coverage_per_quartile": (0.70, 0.50),
}


def _random_window(rng):
    return "".join(rng.choice("ACGTacgt") for _ in range(601))


def _record(criterion, name, tier):
    return {"criterion": criterion, "name": name, "value": 0.0, "tier": tier,
            "narrowable": is_narrowable(criterion, name)}


def test_matching_table_matches_plain_python_values():
    rng = random.Random(1)
    seq = _random_window(rng)
    row = matching_table([seq]).iloc[0]
    upper = seq.upper()
    assert row["g"] == pytest.approx(upper.count("G") / 601)
    assert row["c"] == pytest.approx(upper.count("C") / 601)
    assert row["cpg"] == upper.count("CG")
    assert row["repeat"] == pytest.approx(sum(ch.islower() for ch in seq) / 601)
    assert row["g_zone2"] == pytest.approx(upper[200:401].count("G") / 201)
    assert row["cpg_zone3"] == upper[401:601].count("CG")
    assert list(matching_table([seq]).columns) == MATCHED_VALUES


def test_full_window_cpg_counts_pairs_that_cross_zone_edges():
    seq = "A" * 199 + "CG" + "A" * 400
    row = matching_table([seq]).iloc[0]
    assert row["cpg"] == 1
    assert row["cpg_zone1"] == row["cpg_zone2"] == 0


def test_dinucleotide_frequencies_sum_to_one_in_every_region():
    rng = random.Random(2)
    table = dinucleotide_table([_random_window(rng) for _ in range(5)])
    assert table.shape == (5, 64)
    for region in ("", "_zone1", "_zone2", "_zone3"):
        columns = [f"{d}{region}" for d in DINUCS]
        assert table[columns].sum(axis=1).tolist() == pytest.approx([1.0] * 5)


def test_dinucleotide_table_rejects_n():
    with pytest.raises(ValueError):
        dinucleotide_table(["N" + "A" * 600])


def test_profile_table_has_36_columns_and_counts_cpg_inside_a_bin():
    seq = "A" * 10 + "CG" + "A" * 589
    table = profile_table([seq])
    assert table.shape == (1, 36)
    assert table["cpg_bin1"].iloc[0] == 1
    assert table["g_bin1"].iloc[0] == pytest.approx(1 / 50)


def test_smd_uses_the_real_sd_not_a_pooled_one():
    real = np.array([0.0, 1.0, 2.0])
    wide_other = np.array([10.0, 11.0, 30.0])
    expected = (wide_other.mean() - real.mean()) / real.std(ddof=1)
    assert smd_to_real(real, wide_other) == pytest.approx(expected)


def test_smd_with_zero_real_sd():
    assert smd_to_real(np.zeros(4), np.zeros(4)) == 0.0
    assert smd_to_real(np.zeros(4), np.ones(4)) == float("inf")


def test_gc_value_on_an_edge_goes_to_the_upper_quartile():
    edges = np.array([0.4, 0.5, 0.6])
    assert gc_quartile(np.array([0.39, 0.4, 0.55, 0.6, 0.9]), edges).tolist() == [0, 1, 2, 3, 3]


def test_grades():
    assert [grade_at_most(v, (0.05, 0.10)) for v in (0.05, -0.07, 0.11)] == [1, 2, 3]
    assert [grade_at_least(v, (0.9, 0.7)) for v in (0.95, 0.8, 0.5)] == [1, 2, 3]


def test_verdict_ladder():
    clean = [_record("mean_smd", "g", 1), _record("ks", "c", 1)]
    assert verdict(clean) == "Tier 1"
    assert verdict(clean + [_record("strata_smd", "g@Q2", 2)]) == "Tier 2"
    assert verdict(clean + [_record("dinucleotide_smd", "AC_zone1", 3)]) == "Narrowed claim"
    assert verdict(clean + [_record("mean_smd", "cpg_zone2", 3)]) == "Narrowed claim"
    assert verdict(clean + [_record("mean_smd", "g", 3)]) == "Rejected"
    assert verdict(clean + [_record("composition_classifier", "auroc_upper_95", 3)]) == "Rejected"
    assert verdict(clean + [_record("coverage_per_quartile", "Q4", 3)]) == "Rejected"
    narrowable_and_not = [_record("dinucleotide_smd", "AC", 3), _record("mean_smd", "repeat", 3)]
    assert verdict(clean + narrowable_and_not) == "Rejected"


def test_composition_classifier_is_near_chance_for_identical_distributions_and_high_for_separable_ones():
    rng = np.random.default_rng(0)
    n = 400
    split = np.array(["train"] * 240 + ["val"] * 60 + ["test"] * 100)
    same_a = pd.DataFrame(rng.normal(size=(n, 5)))
    same_b = pd.DataFrame(rng.normal(size=(n, 5)))
    shifted = pd.DataFrame(rng.normal(loc=1.5, size=(n, 5)))
    near_chance = composition_classifier(same_a, same_b, split, split, n_boot=200)
    separable = composition_classifier(same_a, shifted, split, split, n_boot=200)
    assert near_chance["auroc"] < 0.6
    assert separable["auroc"] > 0.9
    assert near_chance["n_held_out"] == 320


def test_composition_features_have_96_columns():
    rng = random.Random(4)
    assert composition_features([_random_window(rng) for _ in range(3)]).shape == (3, 96)


def test_evaluate_negative_set_reports_coverage_when_promoters_have_no_partner():
    rng = random.Random(5)
    n = 120
    real = pd.DataFrame({
        "epd_name": [f"P{i}" for i in range(n)],
        "split": ["train"] * 72 + ["val"] * 18 + ["test"] * 30,
        "seq": [_random_window(rng) for _ in range(n)],
    })
    neg = pd.DataFrame({
        "source_promoter": real["epd_name"][:90].tolist(),
        "split": real["split"][:90].tolist(),
        "seq": [_random_window(rng) for _ in range(90)],
    })
    result = evaluate_negative_set(real, neg, LIMITS, n_boot=50)
    assert result["coverage"]["overall"] == pytest.approx(90 / n)
    assert result["n_real_covered"] == 90
    assert result["verdict"] in {"Tier 1", "Tier 2", "Narrowed claim", "Rejected"}
