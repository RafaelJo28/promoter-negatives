# Analysis plan for the recipe-to-recipe test (fixed 2026-12-02, before any between-recipe value is computed)

Written before any agreement value between networks of different recipes exists. At this point only the within-recipe agreement of C and D (and the control) has been seen, and the importance maps of the generator networks (Recipe E) are still being computed. If anything below changes after a between-recipe number has been seen, it is recorded as a change made after the result, with the reason.

Decisions that came from Nicholas on 2026-12-02: keep the proposal's rule for the margin delta, and compare all three recipes pairwise (three comparisons). Points that were my reading of his words are marked **(my reading)**. Nicholas confirmed all three of them on 2026-12-02 ("ok"): the margin delta per comparison from the two recipes involved, the sensitivity at 0.03 and 0.10, and C with D as the main test with the two E comparisons exploratory.

## What is compared
- Networks: C (10, seeds 101 to 110), D (10, seeds 201 to 210) and E (the generated fakes, order 5, 10, seeds 501 to 510). All `wide_12`, the one fixed split, the same training loop and settings. All runs are analysed. The learning bar is stated as 0.75 with its timing (the proposal said 0.80, D reached 0.789, 0.75 was set after seeing it). All 10 D runs reach 0.75.
- Promoters: the 1,792 held-out test promoters (decision D18), the same for every network.
- The label-shuffled control network is a reference only. It is not part of any test.
- Three comparisons: **C with D, C with E, D with E.**

## How agreement between two networks is measured
- Importance of each of the 561 positions of a promoter: the mean drop in the network's promoter score when the letter is swapped for each of the other three letters (ISM, `explain/ism_importance.py`).
- Agreement between two networks: for each test promoter, the Spearman correlation between the two networks' 561 importance values, then the mean over the 1,792 promoters. This is the proposal's second agreement measure. It is the primary one here because the motif route (TF-MoDISco and Tomtom) failed its first trial and has not been rerun. The motif route will be a second look, after its settings are fixed on the TATA check and the control network only.
- Already computed: agreement within each recipe (the noise floor) and the control's agreement. C with C 0.8508, D with D 0.6039, control about 0.00 to 0.01. E with E is computed when the E maps finish.

## The statistics, for each of the three comparisons
Let X and Y be the two recipes of a comparison. The 20 networks of X and Y give a 20 by 20 matrix of agreement values. With `stats/agreement.py`, function `analyze(S, 10, 10)`:
- **Gap G** = (mean agreement within X + mean agreement within Y) / 2 minus the mean agreement between a network of X and a network of Y (100 cross pairs).
- **Permutation test:** the recipe labels of the 20 whole networks are reassigned in every possible way (184,756 ways, exact). The p-value is the share of ways whose gap is at least as large as the observed one.
- **Bootstrap:** 10,000 resamples of whole networks, seed 42. A 95% interval for G (difference) and a 90% interval (equivalence).
- **Margin delta** (proposal's rule, kept as written): half the standard deviation of the pooled within-recipe agreement values, clipped to between 0.03 and 0.10. **(my reading)** For each comparison, the pooled within-recipe values are the 45 pairs of X and the 45 pairs of Y, the two recipes that comparison involves. For C with D this reproduces the value already seen, 0.0623.
- **Sensitivity (also kept):** each equivalence outcome is also reported at delta 0.03 and at delta 0.10, the two clip limits.
- **Outcome:** *Different* if the permutation p-value is below 0.05 and the lower end of the 95% interval for G is above 0. *Same* if the whole 90% interval for G lies inside minus delta to plus delta. *Inconclusive* otherwise.

## Which comparison is which
- **C with D is the main test of H1**, as in the proposal, at the 0.05 level.
- **C with E and D with E are exploratory,** because E is a third arm added after the proposal (a deviation to be logged). They use the identical procedure and are labelled exploratory wherever they appear. **(my reading)** Raw p-values are reported. If the paper treats all three as one family, the threshold would be 0.05 divided by 3, 0.0167, and the p-values allow both readings.

## What is reported whatever the result
The within-recipe agreement of C, D and E and the control's. For each comparison: the gap G with both intervals, the p-value, delta and the outcome at the three deltas, and the mean between-recipe agreement. Descriptive position summaries of the importance maps (mean absolute importance per 50-letter bin, by recipe). Nothing is dropped because of its direction.

## What the outcomes do and do not mean
- *Different* or *Same* here means the networks of the two recipes respond to the sequence in a more or less similar way, measured by position rankings of importance. It does not show that the shared pattern is a promoter motif, and ISM describes the model, not the cell.
- High agreement could come from shared use of letter composition. The motif second look and the position controls address that.
- An E comparison says how a network trained against a generated fake relates to the others. It does not say that E is a better or worse negative. The transfer scores (A82, A83) are descriptive.

## Not part of this first test
The proposal's position controls that need new computation (masking the central 100 letters), the motif route, the strict-subset networks, and any comparison with the Hadad fakes. Each is planned separately, labelled, and written down before it is run.

## Fixed technical details
Notebook to be written after this plan: `notebooks/h1_recipe_to_recipe_test.ipynb`. It reads the maps in `data/processed/v2/ism_maps/`, builds the matrices, writes its predictions at the top before computing, and saves its result. Settings from `configs/config.yaml`: alpha 0.05, equivalence interval 90%, difference interval 95%, delta factor 0.5, delta range 0.03 to 0.10.
