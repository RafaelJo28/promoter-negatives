# Decisions made during the uninterrupted run

Started 2026-11-23 on Nicholas's instruction: work through the plan without
stopping, log every judgment call, review and change them afterwards.

Rules for this file: one entry per decision, written when it is made. Each entry
says what was decided, what else was possible, why, and what changing it costs.
"Cost to change" is rerun time unless stated otherwise.

## Standing limits of this run

| # | Limit | Why |
|---|---|---|
| L1 | Nothing is pushed to `origin`, and the `rules-frozen` tag stays local | Pushing publishes to Jovanney's repo. Local commits and a local tag can be undone with `git reset` and `git tag -d`. |
| L2 | GPU steps are not attempted (2.3, 3.2, 3.3, 3.5, 4.1, 5.4) | They need the lecturer's servers, and Nicholas set the scope boundary at "before GPU access". |

## Progress

| Step | State |
|---|---|
| 1.1 TSS exclusions | done |
| 1.2 Candidate pool | done (two pools, see A4) |
| 1.3 Extended check, Recipe C re-checked | done, Recipe C = Tier 1 |
| 1.4 Pilot | done: coverage too low, see A20 |
| 1.5 Freeze | done locally (commit and tag `rules-frozen`, not pushed) |
| 1.6 to 1.8 Recipe D build, check, fallout | next |

## Decisions

### A1. Interval logic lives in `recipes/`, with a test file (step 1.1)
Plan listed one script. Added `recipes/tss_exclusions.py` and
`tests/test_tss_exclusions.py` so the merge logic is unit tested. Cost to change: delete two files.

### A2. Pool tiling details (step 1.2)
Tiles start at index 0 of each of the 24 main chromosomes and the leftover tail is dropped.
A window with any non-ACGT letter is dropped, not only N (hg38 has no other letters, so same result).
Alternative: random offset per chromosome. Rejected: not reproducible by inspection, no benefit.

### A3. The pool stores 12 counts per window, never sequences (step 1.2)
Reverse strand is derived: G and C swap, zones 1 and 3 swap, CpG and repeat counts mirror. Proven by a unit
test against the real reverse complement. Saves about 15 GB of disk. Cost to change: none needed.

### A4. The first pool was too small, so a dense pool was added (step 1.2, pilot finding)
Non-overlapping tiling (4,330,455 windows) gives almost no partners: at the 0.20 SD caliper only 10.6% of
promoters have even one candidate, 0.0% in the top GC quartile. At 0.35 SD it is 33.7% and 2.5%. Cause: the
genome has few windows as GC- and CpG-rich as promoters and more than 1,000 letters from any TSS.
Decision (the escalation D4 already allowed): overlapping windows every 100 letters, kept only if some real
promoter is within 0.35 SD on all 12 values on at least one strand. Result 4,866,902 windows.
Why 100: finer strides give nearly identical windows inside one GC-rich region, and selection forbids
overlaps, so the gain is small. Why the filter: an unfiltered stride-100 pool is 31 M windows and its
KD-trees would not fit in 8 GB.
Alternative not taken: stride 20 (about 5 times the windows, memory too high without a smarter index).
Cost to change: 4 minutes to rebuild at another stride.

### A5. Standardizing SD comes from all 29,597 real promoters (steps 1.2, 1.4, 1.6)
Used for the pool filter, the pilot (train only) and the final build, so all three agree. It uses no labels
and no negatives. Alternative: train-only SD in the pilot. Rejected: pilot and final would differ slightly.

### A6. Differences are standardized by the real-promoter SD (step 1.3)
This is what proposal Ch. VI D defines. The old code used a pooled SD of both sets. Numbers change slightly.
Inside a GC quartile the SD is the real promoters' SD within that quartile.

### A7. GC strata (step 1.3)
Quartile edges come from all 29,597 real promoters. Negatives are placed in a quartile by their own GC, not by
their partner's. Top decile is reported separately and not graded.

### A8. Dinucleotides (step 1.3)
Frequency = count divided by the pairs in that region. Zone values count only pairs inside the zone. The full
window uses all 600 pairs.

### A9. Composition classifier (step 1.3)
96 inputs: 12 zone values, 48 zone dinucleotide frequencies, 36 profile values (G, C, CpG in 12 bins of exactly
50 letters, letter index 600 unused, CpG pairs counted inside a bin only). Logistic regression, fitted on the
train split, scored on val and test together. The upper bound is the 97.5th percentile of 1,000 bootstrap
resamples. Alternatives: test only (smaller sample, wider interval), DeLong interval.

### A10. The composition classifier is graded for Recipe D only (step 1.3)
The proposal says the same classifier on Recipe C "is reported for comparison". Graded on C it would
reject C (AUROC 0.586, upper bound 0.594, because 100-letter block shuffling destroys 50-letter structure).
Result for C is reported, not graded.

### A11. How "Narrowed claim" is decided (step 1.3)
A miss beyond Tier 2 may narrow the claim only if it is a dinucleotide value, a CpG value or a zone-level
value. A miss on full-window G, C or repeat (mean, KS or strata), on the classifier, or on coverage is a
rejection. The proposal text is ambiguous about strata and C-versus-D values, so I applied the same rule.

### A12. C versus D criterion (step 1.3)
|mean(D) minus mean(C)| divided by the real-promoter SD, for G, C and CpG over the full window and zones.
C is restricted to the promoters that have a Recipe D partner.

### A13. Limits are in `configs/config.yaml` (step 1.3)
Proposal values, under `matching.limits` and `matching.caliper_sd`. The pilot may raise some at the freeze.
The four old `tolerance_*` nulls were left in place until the freeze step.

### A14. Recipe C re-check (step 1.3)
Verdict Tier 1: worst SMD 0.0000, worst KS 0.0000, coverage 100%. Trinucleotide regression 0.8659, the
handoff recorded 0.869. Same function and same data, so the cause of the 0.003 gap is not known. Not material.

### A15. Selection rules (step 1.4 code)
Nearest = smallest Euclidean distance among windows inside the caliper box on all 12 values. Promoters are
ordered by candidate count before any window is taken, ties by file order. Both strands count. A taken window
blocks every window that overlaps it on that chromosome. Cost to change: edit one function.

### A16. Yardstick method (step 1.4)
200 random halvings of the train promoters (whole GC-similar groups stay together), 20 of them for the
classifier. Per criterion: the worst value in each halving, then its 95th percentile. A limit below that is
raised to it, rounded up to 0.01, in both tiers. The C-versus-D limit uses the mean-difference yardstick.
Alternative: the median, which is less conservative.

### A17. Pilot classifier needs held-out data inside train (step 1.4)
Train promoters are relabelled 70/15/15 into pseudo train/val/test by group.

### A18. Sensitivity set (step 1.4)
G and C targets shifted by minus 0.20 SD on all six zone G and C values, selected at the Tier 1 caliper.
Minus, because the pool is GC-poor and a plus shift would barely find any windows.

### A19. `recipes/metrics.py` left as is
`compare_features`, `feature_table` and the draft thresholds are now unused by the check script. Not removed,
to keep the blast radius small. Cost to change: delete about 60 lines and fix `tests/test_metrics.py`.

### A20. The pilot shows Recipe D cannot reach the coverage minimum, and I froze anyway (steps 1.4, 1.5)
Trial selection on train promoters: Tier 1 caliper 17.1% overall (Q4 0.1%), Tier 2 caliper 44.3% overall (Q3 28.5%,
Q4 6.8%). Needed: 70% overall and 50% per quartile at Tier 2. The full build has more promoters competing for the same
windows, so it cannot do better. Under the proposal ladder this ends as "Rejected".
Why I froze instead of stopping: the instruction was to keep going, the tag is local and can be deleted with
`git tag -d rules-frozen`, and any way out is a scientific choice that belongs to Nicholas (list in the final summary).
Alternatives I did not take: relax the 1,000-letter TSS distance, use EPDnew-only exclusion (the D2 fallback), reuse
windows, match fewer values, or drop the GC-rich promoters from the study. Each changes the research question.

### A21. Config at the freeze
Removed the four `tolerance_*` nulls (replaced by `caliper_sd`). Filled `stats.fingerprint_auroc_threshold` with 0.55
and replaced the `delta_equivalence_margin` null by the procedure (`delta_factor` 0.5, `delta_min` 0.03, `delta_max`
0.10), because the margin itself is computed from run results. `paths.hadad_split` stays null on purpose. Added
`gencode_gtf`, `candidate_stride`, `candidate_box_caliper_sd`, and the scripts now read them.

### A22. Two Tier 1 limits raised by the yardstick (step 1.5)
Strata 0.10 to 0.11 and classifier 0.52 to 0.53, by the proposal's own rule (95th percentile of the worst value between
random halves, rounded up to 0.01). Alternative: median instead of the 95th percentile, which would raise nothing.

### A23. Wording of the fingerprint rule (step 1.5, decision D8)
My wording is in `decision_rules.md` section 4: threshold stays 0.55, and a result above it is reported next to the
trinucleotide regression for C vs D, real vs D, and the shuffle-artifact control, as a limitation on reading the
contrast and not as a composition mismatch. Alternatives: keep the draft wording "leftover mismatch", or set a higher
threshold. Cost to change: edit one section, only before the tag is pushed or any fingerprint run exists.

### A24. D10 to D14 written into `docs/open_decisions.md`
Copied from the handoff. D15 and D16 are missing from the handoff and are not recorded.

### A25. README ownership lines filled in from D6
Recipe C and stats: Jovanney. Recipe D, models, explain runs: Nicholas. Tomtom-to-family mapping: Jovanney. D6 is marked
revisitable, so this is a one-line edit if the split changes.
