# Deviations from the proposal

Each entry records a difference between the proposal text and what the code
does, when it was found, and what was decided. Chapter III of the proposal
requires any change after confirmatory results are known to be reported here.
No confirmatory results exist yet, so everything below predates them.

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

**Status:** open, tracked in `docs/open_decisions.md` D1 and D5.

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
