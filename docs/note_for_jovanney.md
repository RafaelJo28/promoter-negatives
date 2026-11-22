# Note for Jovanney (written by Nicholas's Claude session, 2026-11-23, not yet sent)

Branch `recipe-d`. Nothing here is pushed yet. Nicholas decides what to send and when.

## 1. Recipe C changes you should know about
- `block_bounds` put the leftover letter in the last block, so blocks did not line up with the three zones. It now
  goes to the middle block (0-100, 100-200, 200-300, 300-401, 401-501, 501-601). Composition was never affected.
  Recipe C and its Check 1 were regenerated. `tests/test_recipe_c.py` has a new test for the alignment.
- A trinucleotide logistic regression separates real promoters from Recipe C at test AUROC 0.866. A composition-only
  classifier (zone values, zone dinucleotides, 50-letter G, C and CpG profiles) separates them at 0.586. Both are
  shuffle traces and neither fails a Check 1 criterion (the proposal grades that classifier for Recipe D only).

## 2. The matching check now follows the proposal
`scripts/check_matching.py` was rewritten: G and C separate, real-promoter SD, quartiles, 64 dinucleotides, KS 0.04/0.08,
the 96-input classifier, coverage, and the Tier 1 / Tier 2 / narrowed / rejected ladder. Recipe C reaches Tier 1.
The old pooled-SD version is gone from the script. `recipes/metrics.py` is untouched.

## 3. Recipe D result (matters for your statistics)
- Candidates are windows every 100 letters, more than 1,000 letters from any EPDnew or GENCODE v50 TSS, matched on
  12 zone values, both strands.
- Tier 1 caliper (0.20 SD): 5,015 of 29,597 promoters get a partner (16.9%, top GC quartile 0.1%).
- Tier 2 caliper (0.35 SD): 12,754 get a partner (43.1%: Q1 88.6%, Q2 52.3%, Q3 26.1%, Q4 6.0%).
- The proposal needs 70% overall and 50% in every quartile at Tier 2, so coverage fails. The covered promoters also
  differ from the genome windows in dinucleotides (worst |SMD| 0.48, limit 0.20) and a composition classifier reaches
  AUROC 0.69 (limit 0.55). Verdict by the ladder: Rejected.
- Covered promoters are the low-GC, low-CpG ones: mean GC 0.526 vs 0.673 for the removed, mean CpG count 19 vs 56.
  1,961 of the 3,065 TATA promoters are covered.
- Recipe C and `splits/human_split_v1.csv` were NOT changed. The proposal says an uncovered promoter leaves the
  positives, Recipe C and Recipe D alike. Applying that now would cut the study to 12,754 promoters of the low-GC
  range, so it waits for Nicholas's decision.

## 4. Config changes
- `matching.limits` and `matching.caliper_sd` hold the proposal's limits. Two Tier 1 limits were raised by the pilot
  yardstick (strata 0.11, classifier 0.53).
- `stats.delta_factor` 0.5, `delta_min` 0.03, `delta_max` 0.10 replace the null margin. `stats.fingerprint_auroc_threshold` is 0.55.
- Your stats code does not read any of these keys.

## 5. Things we need from you
- Tomtom-to-JASPAR-family mapping (decision D6). The explanation code can hand you per-run Tomtom hits with the JASPAR
  matrix ID and name. The "agreed format" for the per-run JSON is not written anywhere in the repo, so none was assumed.
  What does your similarity-matrix code expect?
