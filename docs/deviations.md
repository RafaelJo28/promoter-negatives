# Deviations from the proposal

Each entry records a difference between the proposal text and what the code
does, when it was found, and what was decided. Chapter III of the proposal
requires any change after confirmatory results are known to be reported here.
The confirmatory analysis (the test of H1) has not been run. Entries 1 to 10 predate every training result. Entry 11 was chosen after pilot test
numbers had been read (A57). Entry 12 was written after the 5-fold cross-validation result (A59). Entry 13 was written after the Hadad arms were scored (A69).

---

## 1. Own split instead of the published Hadad split

**Proposal:** Ch. V A, check whether the published Hadad train/val/test
partitions cover all 29,598 promoters; if not, build and document a new split.

**What happened:** `scripts/check_split_coverage.py` found the published split
covers 26,533 of 29,598 promoters. 3,065 are missing entirely, and 1,912 appear
in more than one split. Verdict `NOT FULL COVERAGE - build own split`.

**Decision:** built `splits/human_split_v1.csv`, grouped by identical or
overlapping windows, 64/16/20, seed 42. This is the path the proposal
anticipated, not an unplanned departure.

**Date:** 2026-11-12 (Jovanney), re-verified 2026-11-22 (Nicholas): the split
rebuilds byte-identical from the same inputs.

---

## 2. Recipe C block boundaries

**Proposal:** Ch. V B, six blocks covering bases 1-100, 101-200, 201-300,
301-401, 402-501, 502-601, so that "pair counts in a zone can differ from the
source only at the one junction between its two blocks".

**What the code did:** `block_bounds` gave the leftover letter to the last
block, producing 1-100, 101-200, 201-300, 301-400, 401-500, 501-601. Zones are
1-200, 201-401, 402-601, so blocks no longer lined up with zone edges. Zone 2
then contained two block junctions instead of one, which is more freedom than
the proposal states.

**Impact measured before the fix:** none on composition. The Eulerian shuffle
keeps each block's first and last letter and all within-block letter counts, so
every zone GC difference was already 0.0 and Check 1 passed. Only per-zone pair
counts were affected.

**Decision:** fixed the code to match the proposal rather than weaken the
proposal's guarantee. The leftover letters now go to the middle block, so every
zone boundary is also a block boundary. Added
`test_block_bounds_pair_up_into_zones` so the alignment cannot regress.

**Consequence:** `data/processed/recipe_c_v1.csv` and `check1_C.json` were
regenerated. Check 1 still passes, with the worst SMD and KS both improving from
0.0001 to 0.0000. The trinucleotide control AUROC is unchanged at 0.866-0.872,
as expected, since it does not depend on block edges.

**Date:** 2026-11-22 (Nicholas, with Jovanney to be informed).

---

## 3. TSS exclusion extended to GENCODE

**Proposal:** Ch. V B, Recipe D candidate windows lie "at least 1,000 bases from
known TSSs".

**Ambiguity:** the repository holds only the EPDnew 006 BED (29,598 promoters),
which carries roughly one curated promoter per gene and omits alternative
transcription start sites.

**Decision:** exclusion zones are built from EPDnew (all 29,598 rows) **and**
GENCODE v50 transcript start sites, both strands. EPDnew-only exclusion would
leave real but unannotated promoters in the candidate pool, where they would be
sampled as negatives.

**Date:** 2026-11-22 (Nicholas). Decision recorded in `docs/open_decisions.md`
D2, pending Jovanney and supervisor review.

---

## 4. Promoters dropped for containing N

**Proposal:** does not state how windows containing N are handled.

**What the code does:** `build_split.py` drops them. One window out of 29,598
contains N, so the split carries 29,597.

**Decision:** the two counts serve different purposes and are asserted
separately in the Recipe D code. TSS exclusion zones use all 29,598 BED rows,
because a dropped promoter is still a real transcription start site that
negatives must avoid. Pairing and split assignment use the 29,597 rows of
`splits/human_split_v1.csv`.

**Date:** 2026-11-22 (Nicholas).

---

## 5. Draft decision rules narrower than the proposal

**Status:** closed. Done at the freeze (checked 2026-11-28: `decision_rules.md` sections 2 and 3 carry the proposal's tiers and calipers). Tracked in `docs/open_decisions.md` D1 and D5.

`decision_rules.md` v0 and `recipes/metrics.py` implement a simplified matching
check covering Recipe C only: GC combined instead of G and C separately, GC
quintiles instead of quartiles, flat SMD/KS limits of 0.05 instead of the
proposal's two tiers, a composition classifier limit of 0.55 (the proposal's
fallback) instead of 0.52, and no coverage criterion.

This is draft scope rather than a considered departure: the file is headed
"DRAFT v0, not frozen", every matching tolerance in `configs/config.yaml` is
still `null`, and Recipe D did not exist when it was written. The missing
coverage criterion is correct for Recipe C, where coverage is 100% by
construction.

**Decision:** the proposal governs. `decision_rules.md` and
`scripts/check_matching.py` are rewritten to the proposal's protocol before the
`rules-frozen` tag.

---

## 6. Recipe D candidate pool uses overlapping windows

**Proposal:** Ch. V B, candidate windows "do not overlap one another".

**What happened:** a non-overlapping tiling of the 24 main chromosomes left 4,330,455 usable windows. In the pilot
only 10.6% of promoters had any candidate inside the 0.20 SD caliper (0.0% in the top GC quartile) and 33.7% inside
0.35 SD. This is the shortage `docs/open_decisions.md` D4 foresaw.

**Decision:** the escalation D4 allowed. Candidates are windows starting every 100 letters, kept only if some real
promoter is within 0.35 SD on all 12 values on one strand (4,866,902 windows). Chosen windows still never overlap,
which is what Ch. V A requires ("Recipe D windows will not overlap"). Coverage stayed far below the minimum, so
this did not remove the shortage.

**Date:** 2026-11-23, autonomous run (`docs/autonomous_decisions.md` A4).

---

## 7. Standardizing SD, strata SD and the composition classifier

**Proposal:** Ch. V C and Ch. VI D define the SMD with the SD of the real promoters, and the classifier "with 50-base
bins" and an "upper 95% confidence bound".

**What the old code did:** a pooled SD of both sets, GC quintiles, a flat 0.55 limit.

**Decision:** the new check follows the proposal. Choices the proposal leaves open: strata use the real SD inside the
stratum, the classifier uses 12 bins of exactly 50 letters, is scored on validation and test together, and its upper
bound is the 97.5th percentile of 1,000 bootstrap resamples. Details in `docs/autonomous_decisions.md` A6 to A12.

**Date:** 2026-11-23, autonomous run.

---

## 8. Pilot raised two Tier 1 limits

**Proposal:** Ch. V C, a limit smaller than the pilot yardstick is raised to the yardstick, rounded up to 0.01.

**What happened:** the 95th percentile of the worst value between two random halves of the train promoters was 0.105
for GC-strata SMD and 0.523 for the composition classifier bound. Tier 1 strata limit 0.10 became 0.11 and Tier 1
classifier limit 0.52 became 0.53. This is the rule working as written, not a departure, and is listed here so it is
reported. Halves of the train split are smaller than the final comparison, so the yardstick is conservative.

**Date:** 2026-11-23, autonomous run (`docs/autonomous_decisions.md` A16).

---

## 9. Composition classifier is not graded for Recipe C

**Proposal:** Ch. V C lists the classifier as a Recipe D criterion and says the same classifier on Recipe C "is
reported for comparison".

**Result:** real versus Recipe C gives held-out AUROC 0.586 (upper bound 0.594) because shuffling inside 100-letter
blocks changes the 50-letter G, C and CpG profile. Recipe C reaches Tier 1 on every graded criterion. Reported, not graded.

**Date:** 2026-11-23, autonomous run (`docs/autonomous_decisions.md` A10, A14).


---

## 10. Recipe D amendment v2: lower-GC promoters, extended matching, bias-corrected selection

**Proposal:** Ch. V B and C fix Recipe D as one natural window per promoter, matched on the 12 zone values within a 0.20 or
0.35 SD caliper, at least 1,000 letters from a TSS, for all promoters. Coverage below 70% overall or 50% in any GC quartile at
Tier 2 means rejection, and "No changes after the freeze" bars changes to features, limits, calipers and tier order.

**What happened:** Recipe D v1 was Rejected at both calipers (coverage 16.9% and 43.1%, dinucleotide |SMD| up to 0.475,
composition classifier 0.703). Lowering the TSS distance to 500 or 300 letters added under 4 points of coverage
(`docs/autonomous_decisions.md` A40). The composition classifier also failed inside the lowest GC quartile (AUROC 0.68), so
restricting the promoters alone could not fix it (A42).

**Decision (Nicholas, 2026-11-23, supervisors not consulted yet):** keep Recipe D as natural windows more than 1,000 letters from
a TSS and keep every limit and caliper, and change three things:
1. The promoters under study are those with GC at or below the 40th percentile (11,906 of 29,597, GC <= 0.594). Coverage and GC
   quartiles are judged inside this population (A43).
2. Among windows inside the unchanged 12-value caliper box, the partner is chosen on all 96 composition values the classifier
   uses, not on the 12 (A45).
3. The promoters' targets are moved, within each GC quartile, against the bias the previous selection left, until the largest
   mean bias is at most 0.05 (A46).

**Why this is a deviation and not the rules working:** it was designed after Recipe D v1 was graded on all splits, it narrows the
population the conclusions cover, and (3) tunes the selection on the same 96 values the classifier is graded on, so the
classifier grade no longer works as independent evidence for those values. The trinucleotide classifier, reported and not
graded, is the independent check and stays at 0.59.

**Effect on the claims:** conclusions about Recipe D hold for promoters with GC <= 0.594 that have a partner (9,174), within the
Tier 2 limits. They say nothing about CpG-island-rich promoters, and H2 has no Recipe D side for GC-rich promoters.

**Status:** accepted by Nicholas on 2026-11-23 with the circular-grading caveat understood. The supervisors have since been told. Their comment: why not just use Hadad's A and B negatives and compare with Recipe C (D20).

**Date:** 2026-11-23, autonomous run at Nicholas's request (`docs/autonomous_decisions.md` A42 to A50).


---

## 11. Region pooling in the Recipe D pilot CNN

**Proposal:** Ch. V D trains on random 561-letter crops with a shift of up to 20 letters ("The shifts reduce dependence on one fixed motif position, although other
position-related shortcuts may remain") and the pilot CNNs for real-versus-C and real-versus-D must each reach test AUROC 0.80 (feasibility check 2, `decision_rules.md`
section 3). The proposal does not specify how the CNN pools. The pilot CNN in the repo (`TinyPromoterCNN` with `position_bins=1`) pools over the whole window.
If a check fails, the proposal says "the design is revised or the claims the results can support are limited".

**What happened:** the position-blind CNN scored 0.647 to 0.686 on Recipe D. A shallow CNN that pools over several regions of the window instead of the whole window
scores 0.779 to 0.788 on D and 0.950 to 0.961 on C, same grid, no tuning for C (A56, A57). Test AUROC rises with the number of regions (1: 0.697, 5: 0.765, 6: 0.779,
7: 0.773, 12: 0.784, 24: 0.788). The signal map (A57) shows where the extra signal sits: a stretch of tens of letters around the start site.

**Decision (Nicholas, 2026-11-27):** log region pooling as a deviation. The crop shift stays at +/-20 letters. The gate is judged on the region-pooling CNN
as the mean over seeds, with the ensemble of the seeds' predictions reported as a labelled extra (A58). Candidate configurations, the stop rule and the
improvement budget are in A58.

**Why this is a deviation:** the architecture was changed after the position-blind CNN failed the gate, and the idea of position came from a result that
included test numbers (A57, selection risk). Region pooling is standard coarse-position CNN design, not a new method.

**Effect on the claims:** a pass shows that a region-aware CNN separates real promoters from Recipe D, not that a position-blind one does. The final number
comes from one frozen configuration run through 5-fold cross-validation. Possible weakness: the value +/-20 has no recorded rationale, only a stated purpose (A58). The original test pairs sit inside the folds, so that estimate is not fully clean (A58).

**Status:** accepted by Nicholas on 2026-11-27. Supervisor review: not recorded here.

**Date:** 2026-11-27 (`docs/autonomous_decisions.md` A55 to A58, `docs/open_decisions.md` D19).

---

## 12. Feasibility gate for Recipe D lowered from 0.80 to 0.75 AUROC, after the result was known

**Proposal:** Ch. V and `decision_rules.md` section 3: Recipe D must reach test AUROC of at least 0.80 on a CNN, otherwise feasibility is reassessed and D runs below 0.80 do
not enter the explanation analysis.

**What happened:** the frozen configuration (region-pooled shallow CNN, `wide_12`) reached a 5-fold mean over seeds of 0.7927 (A59). Four improvement candidates (A60 to A63)
and two literature searches (A64, A66) did not clear 0.80. The best variant, shift averaging, reached 0.7993 and is not used. A learning curve (A65) shows that more data would
help, but the number of matchable genome windows caps the set within the matching rules.

**Decision (Nicholas, 2026-11-27):** the gate becomes 0.75, and Recipe D is used as in A59: region-pooled `wide_12`, centre-crop scoring, one model per seed. Shift averaging,
weight averaging, extra negatives, the deeper CNN and the ensemble are not part of the final method.

**This is a post-hoc change.** 0.75 was chosen after seeing that D scored 0.79 and could not be pushed to 0.80. Against 0.75 the score of 0.7927 is 0.043 above, with a fold
spread of 0.009. The paper reports the original gate of 0.80, that D missed it by 0.007, and the revised 0.75 labelled as set after the result.

**Effect on the claims:** D is a usable but harder-to-learn negative class, not one that met its original feasibility bar. Models trained on D enter the explanation analysis
under the revised gate. Readers can see both numbers and judge.

**Status:** accepted by Nicholas on 2026-11-27. Supervisor review: not recorded here. On 2026-11-28 Nicholas said the supervisors have not been told yet. On 2026-12-02 he reported that he has since discussed the 0.75 with his lecturer. The lecturer's response is not recorded here.
`decision_rules.md` is frozen and still states 0.80 in section 3 and again in its rule on failed runs (checked 2026-11-28). This entry is the record of the change.

**Date:** 2026-11-27 (`docs/autonomous_decisions.md` A58 to A67).

---

## 13. Hadad's two recipes are rebuilt and trained as comparison arms (HS and HF)

**Proposal:** Hadad et al.'s two recipes are "background for the comparison and are not retrained in this study". The primary comparison is Recipe C against Recipe D (H1).

**What happened:** the supervisors asked why Hadad's negatives were not used (D20). Both were rebuilt on the same 9,174 promoters as Recipe D and trained with the A59 configuration
(A68, A69): HS (8 of 25 chunks of 24 letters shuffled, from the rule found in Hadad's test files) and HF (random genome fragment, at least 600 letters from any EPDnew promoter centre,
nothing else). Results: C 0.960, HS 0.923, HF 0.905, D 0.793.

**Decision (Nicholas, 2026-11-28):** keep all four arms. The weaknesses of Hadad's recipes are kept on purpose, because the aim is to recreate them as published. The paper describes
this in one or two sentences.

**Effect on the claims:** H1 is still tested on C against D. HS and HF are extra arms for context. They were scored after the D gate result and before any confirmatory analysis.

**Status:** accepted by Nicholas on 2026-11-28. Supervisor review of this design: not recorded here.

**Date:** 2026-11-28 (`docs/autonomous_decisions.md` A68, A69).
