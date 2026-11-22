"""Check 1 as the proposal defines it (Ch. V C): how well does a negative set match the real promoters?

All differences are standardized by the SD of the real promoters, never by a pooled SD.
Each value is graded against a (tier1, tier2) limit pair: 1 = within Tier 1, 2 = within Tier 2, 3 = beyond.
"""
import itertools

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from recipes.candidate_pool import counts_to_zone_values, sequences_to_rows, window_zone_counts
from recipes.features import WINDOW_LENGTH, ZONES

FEATURES = ("g", "c", "cpg", "repeat")
REGIONS = ("full", "zone1", "zone2", "zone3")
DINUCS = ["".join(pair) for pair in itertools.product("ACGT", repeat=2)]
PROFILE_BIN = 50
N_PROFILE_BINS = 12
CD_FEATURES = ("g", "c", "cpg")
_BASE_CODE = np.full(256, 255, dtype=np.int16)
for _code, _letter in enumerate("ACGT"):
    _BASE_CODE[ord(_letter)] = _code
    _BASE_CODE[ord(_letter.lower())] = _code


def value_name(feature, region):
    return feature if region == "full" else f"{feature}_{region}"


MATCHED_VALUES = [value_name(f, r) for f in FEATURES for r in REGIONS]
ZONE_VALUES = [value_name(f, r) for f in FEATURES for r in REGIONS[1:]]


def matching_table(seqs):
    """The 16 matched values per window: G, C, repeat as fractions and CpG as a count, full window and 3 zones."""
    rows = sequences_to_rows(list(seqs))
    counts, _ = window_zone_counts(rows)
    zone_values = counts_to_zone_values(counts)
    upper = rows & 0xDF
    junction_cpg = sum(
        ((upper[:, end - 1] == ord("C")) & (upper[:, end] == ord("G"))).astype(float)
        for _, end in ZONES[:-1]
    )
    table = {}
    for i, feature in enumerate(FEATURES):
        for k in range(3):
            table[value_name(feature, f"zone{k + 1}")] = zone_values[:, 3 * i + k]
        zone_counts = counts[:, 3 * i:3 * i + 3].astype(float)
        total = zone_counts.sum(axis=1)
        if feature == "cpg":
            table[feature] = total + junction_cpg
        else:
            table[feature] = total / WINDOW_LENGTH
    return pd.DataFrame(table)[MATCHED_VALUES]


def dinucleotide_table(seqs):
    """Frequency of each of the 16 dinucleotides over the full window and inside each zone (64 values)."""
    rows = sequences_to_rows(list(seqs))
    codes = _BASE_CODE[rows]
    if (codes == 255).any():
        raise ValueError("dinucleotide_table needs windows made only of A, C, G, T")
    pair_codes = codes[:, :-1] * 4 + codes[:, 1:]
    regions = {"full": (0, WINDOW_LENGTH - 1)}
    regions.update({f"zone{k + 1}": (a, b - 1) for k, (a, b) in enumerate(ZONES)})
    table = {}
    for region, (start, end) in regions.items():
        for code, dinuc in enumerate(DINUCS):
            hits = np.count_nonzero(pair_codes[:, start:end] == code, axis=1)
            table[value_name(dinuc, region)] = hits / (end - start)
    return pd.DataFrame(table)


def profile_table(seqs):
    """G fraction, C fraction and CpG count in 12 bins of 50 letters (letter index 600 is not used)."""
    rows = sequences_to_rows(list(seqs))
    upper = rows[:, :N_PROFILE_BINS * PROFILE_BIN] & 0xDF
    n = len(rows)
    is_c = (upper == ord("C"))
    is_g = (upper == ord("G"))
    is_cpg = is_c[:, :-1] & is_g[:, 1:]
    is_cpg = np.hstack([is_cpg, np.zeros((n, 1), dtype=bool)])
    shape = (n, N_PROFILE_BINS, PROFILE_BIN)
    g_fraction = is_g.reshape(shape).mean(axis=2)
    c_fraction = is_c.reshape(shape).mean(axis=2)
    cpg_count = is_cpg.reshape(shape)[:, :, :-1].sum(axis=2)
    columns = {}
    for b in range(N_PROFILE_BINS):
        columns[f"g_bin{b + 1}"] = g_fraction[:, b]
        columns[f"c_bin{b + 1}"] = c_fraction[:, b]
        columns[f"cpg_bin{b + 1}"] = cpg_count[:, b]
    return pd.DataFrame(columns)


def smd_to_real(real_values, other_values):
    """(mean(other) - mean(real)) / SD(real). Zero SD gives 0 for equal means and inf otherwise."""
    difference = float(np.mean(other_values) - np.mean(real_values))
    real_sd = float(np.std(real_values, ddof=1))
    if real_sd == 0:
        return 0.0 if difference == 0 else float("inf")
    return difference / real_sd


def compare_columns(real, other, columns):
    """SMD (against the real SD) and KS distance for each column."""
    result = {}
    for column in columns:
        a = real[column].to_numpy()
        b = other[column].to_numpy()
        result[column] = {"smd": smd_to_real(a, b), "ks": float(ks_2samp(a, b).statistic)}
    return result


def gc_quartile_edges(real_gc):
    return np.quantile(real_gc, [0.25, 0.5, 0.75])


def gc_quartile(gc, edges):
    """0 to 3, lowest GC first. A value equal to an edge falls in the upper quartile."""
    return np.digitize(gc, edges)


def strata_smd(real, other, edges, columns=MATCHED_VALUES):
    """SMD of each column inside each promoter-GC quartile, against the real SD within that quartile."""
    real_quartile = gc_quartile(real["g"] + real["c"], edges)
    other_quartile = gc_quartile(other["g"] + other["c"], edges)
    result = {}
    for q in range(4):
        real_q = real[real_quartile == q]
        other_q = other[other_quartile == q]
        for column in columns:
            result[f"{column}@Q{q + 1}"] = smd_to_real(real_q[column].to_numpy(), other_q[column].to_numpy())
    return result


def top_decile_smd(real, other, columns=MATCHED_VALUES):
    """Reported only: SMD of each column among windows in the top 10% of promoter GC."""
    real_gc = real["g"] + real["c"]
    cut = np.quantile(real_gc, 0.9)
    real_top = real[real_gc >= cut]
    other_top = other[(other["g"] + other["c"]) >= cut]
    return {c: smd_to_real(real_top[c].to_numpy(), other_top[c].to_numpy()) for c in columns}


def composition_features(seqs):
    """Zone G, C, CpG and repeat (12), zone dinucleotide frequencies (48), 50-letter G, C and CpG profiles (36)."""
    matched = matching_table(seqs)[ZONE_VALUES]
    dinucs = dinucleotide_table(seqs)
    zone_dinuc_columns = [c for c in dinucs.columns if "_zone" in c]
    return pd.concat([matched, dinucs[zone_dinuc_columns], profile_table(seqs)], axis=1)


def bootstrap_auroc_upper_bound(y_true, score, n_boot=1000, seed=0):
    """Upper end of the two-sided 95% bootstrap interval of the AUROC."""
    rng = np.random.default_rng(seed)
    n = len(y_true)
    aurocs = []
    while len(aurocs) < n_boot:
        pick = rng.integers(0, n, size=n)
        if len(np.unique(y_true[pick])) < 2:
            continue
        aurocs.append(roc_auc_score(y_true[pick], score[pick]))
    return float(np.percentile(aurocs, 97.5))


def composition_classifier(real_features, neg_features, real_split, neg_split, n_boot=1000):
    """Logistic regression fitted on the train split, scored on the validation and test splits together."""
    X = np.vstack([real_features.to_numpy(), neg_features.to_numpy()])
    y = np.r_[np.ones(len(real_features)), np.zeros(len(neg_features))]
    split = np.r_[np.asarray(real_split), np.asarray(neg_split)]
    train = split == "train"
    held_out = split != "train"
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000))
    model.fit(X[train], y[train])
    score = model.predict_proba(X[held_out])[:, 1]
    auroc = float(roc_auc_score(y[held_out], score))
    upper = bootstrap_auroc_upper_bound(y[held_out], score, n_boot=n_boot)
    return {"auroc": auroc, "auroc_upper_95": upper, "n_train": int(train.sum()), "n_held_out": int(held_out.sum())}


def grade_at_most(value, limits):
    """1 if |value| <= tier1, 2 if <= tier2, else 3."""
    tier1, tier2 = limits
    magnitude = abs(value)
    if magnitude <= tier1:
        return 1
    return 2 if magnitude <= tier2 else 3


def grade_at_least(value, limits):
    """Same as grade_at_most for a quantity that must be large, such as coverage."""
    tier1, tier2 = limits
    if value >= tier1:
        return 1
    return 2 if value >= tier2 else 3


def is_narrowable(criterion, name):
    """A miss may narrow the claim only when it is a dinucleotide, a CpG value or a zone-level value."""
    if criterion == "composition_classifier" or criterion.startswith("coverage"):
        return False
    if criterion == "dinucleotide_smd":
        return True
    value = name.split("@")[0]
    return value.startswith("cpg") or "zone" in value


def coverage_by_quartile(real_all_gc, covered_mask, edges):
    quartile = gc_quartile(real_all_gc, edges)
    per_quartile = {f"Q{q + 1}": float(covered_mask[quartile == q].mean()) for q in range(4)}
    return {"overall": float(covered_mask.mean()), **per_quartile}


def grade_everything(limits, mean_cmp, ks_cmp, strata, dinuc_cmp, classifier, coverage, cd_cmp=None, grade_classifier=True):
    """One record per graded value: criterion, name, value, tier (1, 2 or 3), narrowable.

    The composition classifier is only graded for Recipe D. For Recipe C the proposal reports it for comparison.
    """
    records = []

    def add(criterion, name, value, tier):
        records.append({"criterion": criterion, "name": name, "value": value, "tier": tier,
                        "narrowable": is_narrowable(criterion, name)})

    for name, stats in mean_cmp.items():
        add("mean_smd", name, stats["smd"], grade_at_most(stats["smd"], limits["smd_mean"]))
    for name, stats in ks_cmp.items():
        add("ks", name, stats["ks"], grade_at_most(stats["ks"], limits["ks"]))
    for name, value in strata.items():
        add("strata_smd", name, value, grade_at_most(value, limits["smd_strata"]))
    for name, stats in dinuc_cmp.items():
        add("dinucleotide_smd", name, stats["smd"], grade_at_most(stats["smd"], limits["smd_dinuc"]))
    if grade_classifier:
        add("composition_classifier", "auroc_upper_95", classifier["auroc_upper_95"],
            grade_at_most(classifier["auroc_upper_95"], limits["composition_auroc_upper"]))
    add("coverage_overall", "overall", coverage["overall"],
        grade_at_least(coverage["overall"], limits["coverage_overall"]))
    for q in ("Q1", "Q2", "Q3", "Q4"):
        add("coverage_per_quartile", q, coverage[q], grade_at_least(coverage[q], limits["coverage_per_quartile"]))
    if cd_cmp is not None:
        for name, stats in cd_cmp.items():
            add("cd_smd", name, stats["smd"], grade_at_most(stats["smd"], limits["smd_cd"]))
    return records


def verdict(records):
    """Tier 1, Tier 2, narrowed claim or rejected, by the ladder in Ch. V C."""
    worst = max(r["tier"] for r in records)
    if worst == 1:
        return "Tier 1"
    if worst == 2:
        return "Tier 2"
    misses = [r for r in records if r["tier"] == 3]
    return "Narrowed claim" if all(r["narrowable"] for r in misses) else "Rejected"


FIRST_SIX = ("mean_smd", "cd_smd", "ks", "strata_smd", "dinucleotide_smd", "composition_classifier")


def flagged_beyond_tier2(records):
    """True when any of the first six criteria exceeds its Tier 2 limit. Used by the sensitivity check."""
    return any(r["tier"] == 3 for r in records if r["criterion"] in FIRST_SIX)


def compare_to_reference_negatives(real, neg, reference, columns=None):
    """|SMD| between two negative sets for G, C and CpG, standardized by the real-promoter SD."""
    columns = columns or [value_name(f, r) for f in CD_FEATURES for r in REGIONS]
    result = {}
    for column in columns:
        real_sd = float(np.std(real[column].to_numpy(), ddof=1))
        difference = float(np.mean(neg[column].to_numpy()) - np.mean(reference[column].to_numpy()))
        result[column] = {"smd": difference / real_sd if real_sd else float("inf")}
    return result


def worst_per_criterion(records):
    """For each criterion, the record furthest past its limit: highest tier, then largest |value| (lowest for coverage)."""
    worst = {}
    for r in records:
        key = r["criterion"]
        distance = -r["value"] if key.startswith("coverage") else abs(r["value"])
        severity = (r["tier"], distance)
        if key not in worst or severity > worst[key][0]:
            worst[key] = (severity, r)
    return {
        key: {"worst_tier": r["tier"], "worst_name": r["name"], "worst_value": r["value"]}
        for key, (_, r) in worst.items()
    }


def evaluate_negative_set(real_all, neg, limits, reference_neg=None, n_boot=1000, grade_classifier=True):
    """Grade a negative set against the real promoters.

    real_all: every real promoter (columns epd_name, split, seq).
    neg: the negative set (columns source_promoter, split, seq). A promoter with no negative is uncovered
    and is dropped from the comparison, as the proposal prescribes.
    reference_neg: optional second negative set (Recipe C when grading Recipe D).
    """
    covered = real_all["epd_name"].isin(neg["source_promoter"]).to_numpy()
    real = real_all[covered]
    real_table = matching_table(real["seq"])
    neg_table = matching_table(neg["seq"])
    all_table = matching_table(real_all["seq"])
    edges = gc_quartile_edges((all_table["g"] + all_table["c"]).to_numpy())
    coverage = coverage_by_quartile((all_table["g"] + all_table["c"]).to_numpy(), covered, edges)

    comparison = compare_columns(real_table, neg_table, MATCHED_VALUES)
    real_dinucs = dinucleotide_table(real["seq"])
    neg_dinucs = dinucleotide_table(neg["seq"])
    classifier = composition_classifier(
        composition_features(real["seq"]), composition_features(neg["seq"]),
        real["split"], neg["split"], n_boot=n_boot)

    reference_comparison = None
    reference_classifier = None
    if reference_neg is not None:
        reference = reference_neg[reference_neg["source_promoter"].isin(real["epd_name"])]
        reference_table = matching_table(reference["seq"])
        reference_comparison = compare_to_reference_negatives(real_table, neg_table, reference_table)
        reference_classifier = composition_classifier(
            composition_features(real["seq"]), composition_features(reference["seq"]),
            real["split"], reference["split"], n_boot=n_boot)

    records = grade_everything(
        limits,
        mean_cmp=comparison,
        ks_cmp=comparison,
        strata=strata_smd(real_table, neg_table, edges),
        dinuc_cmp=compare_columns(real_dinucs, neg_dinucs, list(real_dinucs.columns)),
        classifier=classifier,
        coverage=coverage,
        cd_cmp=reference_comparison,
        grade_classifier=grade_classifier,
    )
    return {
        "n_real_covered": int(covered.sum()),
        "n_real_all": int(len(real_all)),
        "n_neg": int(len(neg)),
        "coverage": coverage,
        "verdict": verdict(records),
        "flagged_beyond_tier2": flagged_beyond_tier2(records),
        "criteria": worst_per_criterion(records),
        "classifier": classifier,
        "classifier_vs_reference": reference_classifier,
        "top_decile_smd": top_decile_smd(real_table, neg_table),
        "records": records,
    }
