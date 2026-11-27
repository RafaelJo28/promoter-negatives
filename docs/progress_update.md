# Progress update: Effects of negative-example construction on learned motifs in human promoter classifiers

Snapshot: 2026-11-23. Nicholas's part (Recipe D and everything downstream). Written to be read top to bottom and turned into
slides. Every number comes from a run in this repository, and the file that holds it is named next to it.

Labels: **[Proposal]** is what the proposal states. **[Measured]** is a number from our runs. **[Outside]** is general biology
that is not in the proposal and was not tested here. **[Not done]** is work that has not been run.

---

## 1. Headline (say these five things)

1. **Recipe C (scrambled negatives) is done and reaches Tier 1** on every graded matching criterion.
2. **Recipe D (natural genome negatives) as first specified was Rejected** by the proposal's own acceptance ladder: only 43% of
   promoters found a partner, and composition still separated the sets (classifier AUROC 0.69, limit 0.55).
3. **Recipe D is built but not yet accepted.** A rebuilt version (v2) reaches Tier 2 on the 9,174 promoters with the lowest GC content. Every matching criterion meets
   Tier 1, and only coverage (77%) holds it at Tier 2. The change was made after v1 failed, so it is reported as deviation 10.
4. **The CPU pilots pass for Recipe C (0.92 tiny CNN, 0.93 full-size CNN) and fail for Recipe D (0.63 and 0.68)** against the 0.80 gate.
   The evidence leans toward the data and task, not model size (section 7).
5. **Nothing has run on the GPU servers yet.** Feasibility checks 2, 4 and 5 and all 31 training runs wait for access.

---

## 2. The study in one slide [Proposal]

**Question.** Do CNN promoter classifiers trained with scrambled promoter-derived negatives (Recipe C) learn different motif
families from those trained with natural genomic negatives (Recipe D), beyond ordinary variation between training runs?

| | Recipe C | Recipe D |
|---|---|---|
| Negative example | each real promoter, scrambled in blocks of about 100 letters | a real 601-letter stretch of hg38 at least 1,000 letters from any known start site |
| Matched on | composition kept exactly by the shuffle | G, C, CpG pairs and repeat fraction, in three zones of the window |

**Changed:** how the negatives are made. **Held fixed:** the real promoters (EPDnew, 601 letters, start site in the middle),
the CNN architecture and training settings, the composition matching. **Measured:** how much the motif families found by
different training runs agree (Jaccard on families, and Spearman correlation of the importance maps as a second measure),
within one recipe and across recipes. **Noise handling:** 10 runs per recipe with different seeds, a permutation test and an
equivalence test. **Possible outcomes:** different, equivalent within tolerance, or inconclusive. A difference may be blamed on
the recipe only if Recipe D passes the matching ladder.

---

## 3. What exists in the repository now

| Part | State | Where |
|---|---|---|
| Recipe C (block shuffle) | done, Tier 1 | `recipes/recipe_c*.py`, `data/processed/recipe_c_v1.csv` |
| Matching check from the proposal (12 values, 64 dinucleotides, KS, GC strata, 96-input classifier, coverage, ladder) | done, tested | `scripts/check_matching.py`, `recipes/matching.py` |
| TSS exclusion (EPDnew and GENCODE v50) and candidate pool (4.9 million windows) | done | `scripts/build_tss_exclusions.py`, `scripts/build_candidate_pool.py` |
| Recipe D v1 (frozen protocol) | built at both calipers, Rejected | `scripts/make_recipe_d.py` |
| Recipe D v2 (lower-GC promoters, extended matching) | built, Tier 2 | `scripts/make_recipe_d_v2.py`, `configs/config_v2.yaml` |
| CNN training with checkpoint resume | done, tested on CPU | `models/`, `scripts/train_cnn.py` |
| Job queue, workers, monitoring, model service | done, tested on CPU and in Docker | `pipeline/`, `docker/` |
| Explanation chain on a tiny CNN (ISM, TF-MoDISco, Tomtom with JASPAR 2026) | runs end to end, check 3 not met | `explain/`, `scripts/explain_*.py` |
| Tests | 85 passed and 2 skipped (Phase 1 environment), 103 passed (torch environment) | `tests/` |
| Decision record | every judgment call has an entry | `docs/autonomous_decisions.md` (A1 to A50), `docs/autonomous_decisions_phase2.md` (P1 to P13), `docs/deviations.md` (10), `docs/open_decisions.md` |

Not done: anything on the GPU servers, the per-run JSON for Jovanney's statistics (format not agreed), wiring MoDISco and Tomtom
as a queue stage, the release and the remaining report sections.

---

## 4. Recipe C in two lines [Measured]

- Reaches Tier 1 on every graded criterion (all means, KS, GC strata and dinucleotides at 0.000 because the shuffle keeps zone
  counts exactly). The composition classifier is 0.586, reported and not graded (the proposal grades it for Recipe D only).
- A trinucleotide regression separates real promoters from Recipe C at AUROC 0.866, and the same regression separates genome
  windows from their own shuffle at 0.872 with no promoter involved. So that signal is a trace of shuffling. Fingerprint CNNs
  that try to tell C from D are therefore expected to exceed chance whatever the matching quality (decision rule 4).

---

## 5. Recipe D: the story in five steps

### Step 1. First build (v1) is Rejected [Measured]

Each promoter needs a natural twin. The twin must match on 12 values (G, C, CpG and repeat in three zones) within a tolerance of
0.20 SD (Tier 1) or 0.35 SD (Tier 2), and lie far from any start site so it is not secretly a promoter.

| v1 build | Promoters with a partner | Needed |
|---|---|---|
| Tier 1 tolerance | 16.9% | 90% overall, 70% per GC quartile |
| Tier 2 tolerance | 43.1% (quartiles: 88.6, 52.3, 26.1, **6.0**) | 70% overall, 50% per quartile |

Even for the promoters that found a partner, the audited values differed (worst dinucleotide gap 0.475 against a limit of 0.20)
and a composition classifier separated the sets at AUROC 0.693 (upper bound 0.703, limit 0.55). Verdict: **Rejected**. Figure:
`docs/figures/recipe_d_coverage.png`.

**Why:** promoters are GC-rich, and the genome far from start sites is not. Only 3,345 far-from-start-site tiles fall in the top
promoter GC quartile, against 7,322 promoters in it. [Outside, plausible] CpG-rich DNA clusters around start sites. Figure:
`docs/figures/gc_promoters_vs_genome.png`.

### Step 2. Loosening the 1,000-letter rule does not help [Measured]

| Minimum distance from a start site | Tier 2 coverage | Top GC quartile |
|---|---|---|
| 1,000 letters (frozen) | 43.1% | 6.0% |
| 500 | 45.2% | 7.7% |
| 300 (lowest that keeps a window off the promoter's own region) | 46.7% | 9.2% |
| No rule at all (ceiling, not valid) | 72.4% | 50.1% |

Going from 1,000 to 300 letters adds 3.6 points. Coverage reaches the minimum only when windows that overlap the promoters
themselves are allowed. Figure: `docs/figures/radius_coverage.png` (A40).

### Step 3. Restricting the promoters alone does not fix composition [Measured]

The composition classifier on the v1 pairs, split by GC quartile, stays far above the 0.55 limit at every level (0.68, 0.73, 0.75,
0.74, lowest to highest GC). The mismatch is in values that were audited but not matched (the CA dinucleotide and the 50-letter
profiles). So narrowing the population fixes coverage, and the matching also has to change (A42).

### Step 4. Recipe D v2: three changes, nothing else [Measured]

The limits, both tolerances and the 1,000-letter rule are unchanged.

1. **Study the lowest 40% of promoters by GC** (GC at or below 0.594, 11,906 promoters). The cutoff is the largest on a 5-percentile
   grid that keeps every Tier 2 coverage floor with 5 points to spare (A43).
2. **Choose the twin on all 96 composition values** the classifier uses, among windows inside the same tolerance (A45).
3. **Cancel the bias every pair shares.** Measure the average miss per GC quartile, aim the opposite way, and repeat (5 rounds,
   stopped at largest bias 0.05) (A46).

| Criterion | v1 | v2 | Limit (Tier 1 / Tier 2) |
|---|---|---|---|
| Worst mean SMD | 0.057 | 0.021 | 0.05 / 0.10 |
| Worst KS | 0.028 | 0.030 | 0.04 / 0.08 |
| Worst GC-strata SMD | 0.097 | 0.061 | 0.11 / 0.20 |
| Worst dinucleotide SMD | 0.475 | 0.033 | 0.10 / 0.20 |
| Composition classifier, upper bound | 0.703 | 0.509 | 0.53 / 0.55 |
| Coverage, worst quartile | 43.1%, 6.0% | 77.1%, 55.6% | Tier 2: 70% and 50% |
| Verdict | Rejected | **Tier 2** | |

9,174 promoters are covered, which is 31% of all 29,597. The Tier 1 tolerance build meets Tier 1 on every matching criterion but
covers only 38%, so it is rejected on coverage and the Tier 2 build is the one used (A47).

### Step 5. How far to trust it [Measured]

- **The classifier grade is partly circular.** The bias correction balances the same 96 values the classifier is graded on, and an
  AUROC of 0.495 (below chance) is the sign. Nicholas accepted v2 knowing this (D17).
- **An untuned check still shows a gap.** A trinucleotide regression separates D from the promoters at 0.589 (0.693 for v1) and
  Recipe C at 0.877 on the same promoters. D is far closer than C, but not identical. Figure: `docs/figures/matching_progression.png`.
- **The sensitivity test passes narrowly.** A set with G and C targets shifted by 0.20 SD is flagged beyond Tier 2 (mean SMD 0.105
  against 0.10, classifier bound 0.567 against 0.55). In v1 it was flagged on every criterion (A48).
- **Who is covered.** Mean GC 0.479 and mean CpG count 12, against 0.687 and 56 for the promoters left out. No CpG-island-rich
  promoter is covered, and 1,607 of the 3,065 TATA promoters are (A49). Conclusions apply to this range only, and H2 (GC-rich
  against GC-poor) has no Recipe D side for GC-rich promoters.
- **Natural is not the same as non-regulatory.** [Proposal] Sampling away from start sites does not prove those regions lack
  regulatory activity.

---

## 6. Is the data ready for training?

Technically yes. The C, D and fingerprint arrays in `data/processed/v2/` each hold the same 9,174 promoters (train 5,899,
validation 1,483, test 1,792), and the CNN trains on them. The worker must be started with `--arrays-dir data/processed/v2`, because its default folder still
holds the older v1 arrays.
Scientifically it is gated by feasibility check 2 (real-versus-C and real-versus-D pilot CNNs each reach test AUROC of at least
0.80), which needs the final architecture and the GPU servers.

---

## 7. The pilot, run on the CPU (preview of check 2) [Measured]

**Tiny CNN** (24k parameters, the Phase 2 model, one seed). Figure: `docs/figures/pilot_auroc.png`.

| Negatives | Test AUROC |
|---|---|
| Recipe C | **0.92** |
| Recipe D v2 | **0.63** |
| D with v2a partners (nearest on 96 values, no bias correction) | 0.67 |
| D with v1 partners (same promoters) | 0.65 |

- The D score hardly depends on the matching version, although the composition classifier fell from 0.69 to 0.65 to 0.50. So the
  better matching did not cause the low score.
- The tiny CNN overfits on D (train 0.72 to 0.81, validation 0.63 to 0.69), so it is weak evidence about the final CNN (A50).

**PromoterCNN, full-size** (193k parameters, the planned architecture, about 8 times the tiny CNN, one seed per recipe, CPU, settings not frozen).

| Negatives | Test AUROC |
|---|---|
| Recipe C | **0.93** |
| Recipe D v2 | **0.68** |

- A model 8 times larger lifts Recipe D by only 0.05 (0.63 to 0.68) and stays 0.12 under the gate. Its validation score levels off
  at 0.65 to 0.67 from epoch 3 while its training loss keeps falling, so it overfits.
- A CNN that keeps track of where along the window each pattern occurs reaches about 0.79 on Recipe D (position-blind CNNs: 0.65 to 0.69), 0.012
  under the 0.80 bar (A55, A56).
- A learning curve with the tiny CNN shows Recipe D gaining only about 0.016 per doubling of the training data (0.60 at a quarter of the data,
  0.64 at all of it), so more data alone is unlikely to reach 0.80 (A53).
- So the evidence **leans toward the data and the task, not model size**. It is not proven: one seed, untuned settings, and data
  volume was not varied (A51). The formal check 2 needs the GPU servers.

---

## 8. Explanation chain on a tiny CNN: feasibility check 3 not met [Measured]

- ISM, TF-MoDISco and Tomtom (JASPAR 2026) run end to end on the CPU. ISM was verified against a brute-force loop to 1e-8.
- The tiny CNN reaches test AUROC 0.968 on real-versus-C (all promoters), and a label-shuffled copy reaches 0.478.
- **Not met:** the TATA box was not recovered under thresholds fixed beforehand (best TBP rank 215 of 1,019, q = 1.0), and the
  label-shuffled model produced more patterns than the real one (26 against 11) with equally significant Tomtom hits.
- ISM scale does separate them (mean absolute score 0.121 against 0.035), so the proposal's fallback is open: report the limits
  and rely on the Spearman correlation of importance maps (A38, P13).

---

## 9. Distributed pipeline and fault tolerance [Measured]

- Queue, worker, checkpoints, marker files, monitor and model service are written and tested. A Docker rehearsal on this Mac
  killed a training container after epoch 2, and a second worker resumed it from the checkpoint with the same seed and a valid
  marker file. The service answered a 601-letter request in 0.9 to 1.4 seconds on the CPU and rejected a 4-letter input with HTTP 400.
- Finding for the check's wording: a container stopped by hand is not restarted by `unless-stopped`, only a crash is, so the
  check should simulate a crash (A41).
- This is a dry run on synthetic data, not feasibility check 5, which needs the school servers.

---

## 10. Decisions and deviations to mention

| Item | Where |
|---|---|
| Recipe D v1 Rejected, v2 Tier 2 (deviation 10, accepted by Nicholas, supervisors since told) | `docs/deviations.md`, A42 to A49, D17 |
| Choosing the GC cutoff, caliper units, bias-correction gain and stop rule | A43, A44, A46 |
| The v1 freeze was done knowing coverage would fail | A20 |
| Which limits the pilot raised (two Tier 1 limits) | A16, deviation 8 |
| Composition classifier graded for Recipe D only | A10, deviation 9 |
| TATA check thresholds were mine, set before looking | P10 |

---

## 11. Risks, blockers and next steps

| Item | Needs |
|---|---|
| Check 2 on the final architecture (the gate that matters) | GPU access (plan step 3.2) |
| Stability check, freeze, full runs (20 promoter CNNs, 10 fingerprint CNNs, 1 label-shuffle control) | GPU access and the check 2 result |
| Fault-tolerance check on the real servers | GPU servers (step 5.4) |
| Per-run JSON for the statistics, and the motif-to-family mapping | Jovanney |
| Supervisor answer on deviation 10 (told; they asked why not Hadad's A and B against Recipe C, see D20) | Nicholas |
| D15 and D16 content, still unrecorded | Nicholas |
| Merge with `origin/main` (Git LFS commit may conflict in `data/raw`) | Nicholas and Jovanney |

The full-size CNN scored 0.68 on Recipe D in the CPU preview. If the formal check also stays under 0.80, the proposal's response is to
reassess feasibility, and D runs under 0.80 would not enter the explanation analysis.

---

## 12. Numbers cheat-sheet

| Fact | Value |
|---|---|
| Real promoters (EPDnew) | 29,598 rows, 29,597 after one window with an N is dropped |
| Window | 601 letters, start site in the middle |
| Candidate windows in the pool | 4,866,902 |
| Matched values per window | 12 (G, C, CpG, repeat in 3 zones) |
| Composition values the classifier sees | 96 (12 matched, 48 zone dinucleotide frequencies, 36 profile values) |
| Tolerances | 0.20 SD (Tier 1), 0.35 SD (Tier 2) |
| v1 coverage | 16.9% (Tier 1), 43.1% (Tier 2) |
| v2 population, covered | 11,906 promoters, 9,174 covered (77.1%) |
| v2 composition classifier | AUROC 0.495, upper bound 0.509 |
| CPU pilots, tiny CNN and full-size CNN | C 0.92 and 0.93, D v2 0.63 and 0.68, gate 0.80 |

## 13. Where to read more
- Plain-language walk-through of the whole Recipe D case: `docs/explainer_recipe_d.md`
- Every decision with alternatives and cost to change: `docs/autonomous_decisions.md`
- Deviations from the proposal: `docs/deviations.md`
- Report sections written so far: `docs/report_draft.md`
- Pipeline and how to run it: `docs/pipeline.md`
- Figures: `docs/figures/` (regenerate with `python scripts/make_figures.py`)
