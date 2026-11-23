# Note for Jovanney (written by Nicholas, 2026-11-23, not yet sent)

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

## 3b. Recipe D v2 (added after Nicholas chose to keep Recipe D natural and narrow the promoters; not reviewed by supervisors)
- Promoters under study: GC <= 0.594 (the lowest 40%, 11,906). 9,174 of them get a partner at the Tier 2 caliper (77.1%, worst
  GC quartile 55.6%). Every limit and both calipers are unchanged. Verdict by the ladder: Tier 2, every matching criterion
  Tier 1 and only coverage at Tier 2.
- The partner is chosen on all 96 composition values (not the 12) with a bias correction per GC quartile. That balances the
  values the classifier and dinucleotide audit are computed on, so those grades are weaker evidence. Trinucleotide
  regression (not optimized) still gives 0.589 for D and 0.877 for Recipe C on the same promoters.
- For your statistics: the C and D arrays in `data/processed/v2/` hold the same 9,174 promoters (train 5,899, val 1,483,
  test 1,792). The study set has no CpG-island-rich promoters (mean CpG count 12), so H2 has no D side for GC-rich ones.
- CPU preview of the AUROC gate (tiny CNN from Phase 2, one seed, not the real check): real versus Recipe C 0.921, real versus
  Recipe D v2 0.631 against the 0.80 gate. The D score is about the same with the old v1 partners (0.653), so it is not caused
  by the new matching. With the full-size CNN (planned architecture, settings not frozen) on the CPU: Recipe C 0.93, Recipe D v2 0.68, so model size is not the main limit.
  The formal check needs the servers.
- Details: `docs/deviations.md` entry 10 and `docs/autonomous_decisions.md` A42 to A50.

## 4. Config changes
- `matching.limits` and `matching.caliper_sd` hold the proposal's limits. Two Tier 1 limits were raised by the pilot
  yardstick (strata 0.11, classifier 0.53).
- `stats.delta_factor` 0.5, `delta_min` 0.03, `delta_max` 0.10 replace the null margin. `stats.fingerprint_auroc_threshold` is 0.55.
- Your stats code does not read any of these keys.

## 4b. Consequences of Recipe D v2 for your side
- **Study set.** 9,174 promoters: train 5,899, validation 1,483, test 1,792 (TATA 1,043, 244 and 320). The test split is now
  smaller than the 2,000 promoters the proposal and `explain.ism_num_test_promoters` use for ISM. See `docs/open_decisions.md` D18.
  Recommended: use all 1,792 test promoters.
- **H2** (GC-rich against GC-poor) has no Recipe D side for GC-rich promoters, because the study set is the lowest-GC 40%.
- **Feasibility check 3 was not met** (TATA not recovered, the label-shuffled model was not separable by pattern count). ISM scale
  does separate real from null, so the proposal's fallback is the Spearman correlation of importance maps. Can your statistics
  code take two runs' importance maps on the same promoters, and in what format?

## 4c. Repository housekeeping to agree on
- **Tag name.** Nicholas has a local, unpushed tag `rules-frozen` on the Recipe D matching-protocol freeze commit. Your plan is to
  tag `rules-frozen` after δ is approved. To avoid two meanings, Nicholas can rename his tag (for example `recipe-d-protocol-frozen`)
  before anything is pushed.
- **Two older commits** on `recipe-d` (`8905718`, `cbebef3`) carry an AI co-author trailer and a session link. To keep the
  contributor list to the two of you, either squash-merge with an edited message, or rewrite those two commits and force-push
  `recipe-d`. A force-push rewrites shared history, so it needs your agreement.
- **Merging with `main`.** `main` has the Git LFS commit `4aa6ce3`, which tracks `data/processed`, while `recipe-d` git-ignores
  generated data. Agree whether the Recipe D v1 and v2 CSVs and the training arrays (a few MB each) go through LFS.

## 5. Things we need from you
- Tomtom-to-JASPAR-family mapping (decision D6). The explanation code can hand you per-run Tomtom hits with the JASPAR
  matrix ID and name. The "agreed format" for the per-run JSON is not written anywhere in the repo, so none was assumed.
  What does your similarity-matrix code expect?
