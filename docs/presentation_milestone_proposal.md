# Proposal for "Presentation Milestone.pdf" (11 slides today)

Goal: add the Recipe D result and the feasibility status, keep every claim inside what our runs show, and keep the deck the same
length by merging four existing slides into two. Every slide gets a headline that states its conclusion, at most three bullets,
one visual and one source line. Figures are in `promoter-negatives/docs/figures/`.

## 1. Slide-by-slide plan

| # now | Today's slide | Action | New headline |
|---|---|---|---|
| 1 | Title | Keep | no change |
| 2 | Agenda and objectives | **Cut** (merge into new slide 2) | |
| 4 | Current project state | **Merge** with 2, update numbers | Data, split and Recipe C are ready. Recipe D is rebuilt and waits for the GPU pilot. |
| 3 | Negatives are an assumption | Shorten | keep, drop the shortcut list, update the Recipe D box |
| 5 + 6 | Data validation, leak-aware split | **Merge** into one slide | Positives match the published benchmark, and the split avoids leakage |
| 7 + 8 | Recipe C, Check 1 | **Merge** into one slide, fix numbers | Recipe C passes the full matching check at Tier 1 |
| 9 | Decision rules and power | Keep, shorten, keep "provisional" | no change (Jovanney confirms) |
| new | | **Add** | Recipe D v1 failed its own acceptance test |
| new | | **Add** | Recipe D v2 reaches Tier 2 on the 9,174 lowest-GC promoters |
| new | | **Add** | Where the five feasibility checks stand |
| 10 | Ownership and next steps | Update statuses | Next: GPU access decides whether Recipe D is trainable |
| 11 | Evidence and references | Move to appendix, add new files | no change |

Result: 11 slides (title, 9 content, 1 appendix). **If you need about 8:** move the data/split slide and the decision-rules slide
to the appendix.

## 2. Copy for each changed slide

### Slide 2: Data, split and Recipe C are ready. Recipe D is rebuilt and waits for the GPU pilot.
Three big numbers: **29,597** promoters | Recipe C **Tier 1** | **103** tests passing.

| Done | In progress | Not started |
|---|---|---|
| Data and split | Final-CNN pilot on the CPU | GPU pilot and 31 training runs |
| Recipe C and Check 1 | Decision-rule δ approval, power rerun | Real motif statistics |
| Recipe D v1 (Rejected) and v2 (Tier 2) | Per-run motif JSON format | Final report |
| CNN, queue and service code | | |
| Explanation chain on a tiny CNN | | |

Gating items: GPU access and δ approval.

### Slide 3 (shortened): Negatives are an assumption
Keep the problem sentence and the research question. Delete the "Shortcuts to rule out first" row. Change the Recipe D box to
"Built: v1 rejected, v2 Tier 2 on low-GC promoters".

### Slide 4: Positives match the published benchmark, and the split avoids leakage
- 29,598 windows rebuilt from hg38. 1,500 of 1,500 sampled match Hadad et al. exactly at offset 0. 29,597 are usable (one window with an N removed).
- Own split: 18,942 train, 4,736 validation, 5,919 test, in 22,352 groups. The published split put 1,912 promoters in more than one set.
- Visual: keep the split bar chart. Source: `hg38_validation_report.json`, `split_report.json`, `split_coverage_report.json`.

### Slide 5: Recipe C passes the full matching check at Tier 1
- 29,597 shuffled negatives. 0 identical to their source. Pair counts and repeat masks are preserved in all of them.
- Check 1 with the proposal's full criteria: every matched-value gap 0.000, verdict Tier 1. The composition classifier gives 0.586, reported and not graded (the proposal grades it for Recipe D only).
- Shuffling leaves a trace: a trinucleotide regression separates real promoters from Recipe C at AUROC 0.87 (test 0.866), and separates genome windows from their own shuffle at 0.87 with no promoter involved. So C-versus-D fingerprint CNNs are expected to beat chance whatever the matching quality.
- Replace the old Check 1 table. The trinucleotide row on today's slide 8 (0.872, 0.868, 0.869) is now **0.872 train, 0.871 validation, 0.866 test** after Recipe C was regenerated.
- Source: `recipe_c_report.json`, `check1_C.json`.

### Slide 6 (Decision rules and power): keep
Shorten to the framework only. Keep the "preliminary" label. Note: `data/processed/sim_power.txt`, cited on the evidence slide, is not in Nicholas's copy of the repository, so Jovanney confirms the power numbers.

### Slide 7 (new): Recipe D v1 failed its own acceptance test
- Natural genome windows far from start sites are GC-poor. Only **43%** of promoters found a partner at the Tier 2 tolerance (70% needed), and only **6%** in the highest GC quartile (50% needed).
- Matched promoters were still separable by composition: classifier AUROC 0.69 (limit 0.55). Verdict **Rejected**.
- Relaxing the 1,000 bp rule to 300 bp adds under 4 points (46.7%). Only allowing windows that overlap the promoters themselves reaches 72%.
- Visual: `radius_coverage.png`. Source: `recipe_d_tier2_report.json`, `check1_D_tier2.json`, A34, A40.
- Speaker line: the distance rule is not the lever, the supply of GC-rich DNA is.

### Slide 8 (new): Recipe D v2 reaches Tier 2 on the 9,174 lowest-GC promoters
- Three changes, every limit unchanged: study the lowest 40% of promoters by GC, choose partners on all 96 composition values, and cancel the bias every pair shares.
- Result: 77% covered (worst quartile 56%). Every matching criterion meets Tier 1. Composition classifier AUROC 0.50 (limit 0.55).
- Honest limits: designed after v1 failed, so reported as a deviation. The classifier was tuned on, and an untuned trinucleotide check still shows 0.59 (Recipe C: 0.88). Covers low-GC promoters only (mean CpG count 12), 31% of all promoters.
- Visual: `matching_progression.png`. Source: `check1_D_v2_tier2.json`, `recipe_d_v2_tier2_report.json`, A42 to A49.
- Compact table if there is room:

| | v1 | v2 |
|---|---|---|
| Coverage (worst quartile) | 43% (6%) | 77% (56%) |
| Worst dinucleotide gap (limit 0.20) | 0.475 | 0.033 |
| Classifier upper bound (limit 0.55) | 0.703 | 0.509 |
| Verdict | Rejected | Tier 2 |

### Slide 9 (new): Where the five feasibility checks stand
| Check | Status |
|---|---|
| 1 Matching | Recipe C Tier 1. Recipe D v1 Rejected, v2 Tier 2 |
| 2 Learnable, AUROC at least 0.80 | CPU preview with a tiny CNN: Recipe C **0.92** passes, Recipe D **0.63** does not. Final-CNN CPU pilot: *result to add*. Formal check needs the GPU |
| 3 Explanation chain | Runs end to end. TATA box not recovered, null model not separable by pattern count. ISM scale does separate real from null, so the fallback (ISM-map correlation) is open |
| 4 Stability | Not run (GPU) |
| 5 Fault tolerance | Docker dry run passed: a killed training container resumed from its checkpoint with the same seed. Formal check needs the servers |

Visual: `pilot_auroc.png` (small). Source: A50, P13, A41.

### Slide 10: Next: GPU access decides whether Recipe D is trainable
- Biggest risk: Recipe D stays under 0.80 with the final CNN. The proposal then says reassess feasibility, and D runs under 0.80 would not enter the explanation analysis.
- Needed: GPU servers (check 2, stability, 31 runs), supervisor review of the Recipe D deviation, δ approval, Jovanney's per-run JSON format and motif-family mapping.
- Ready: queue, workers, service, training arrays (9,174 promoters), 103 tests.
- Update Nicholas's list: done (Recipe D built, tiny-CNN end-to-end test), pending (GPU pilot and stability, 20 + 10 + 1 runs, ISM and MoDISco on eligible runs). In "Together", replace "Decide how to widen the calipers" with "Review the Recipe D deviation".

### Slide 11 (appendix): add these files
`check1_D_tier2.json`, `check1_D_v2_tier2.json`, `recipe_d_v2_tier2_report.json`, `docs/autonomous_decisions.md` (A1 to A50), `docs/deviations.md`, `docs/progress_update.md`.

## 3. Claims ledger (every number on the new slides)

| Claim | Value | Source |
|---|---|---|
| Positives and split | 29,598 built, 1,500/1,500 offset-0 matches, 29,597 usable; split 18,942 / 4,736 / 5,919; 22,352 groups; 1,912 conflicts | `hg38_validation_report.json`, `split_report.json`, `split_coverage_report.json` |
| Recipe C | 29,597 negatives, 0 identical, pair counts and masks preserved; Tier 1; classifier 0.586; trinucleotide test 0.866 | `recipe_c_report.json`, `check1_C.json` |
| D v1 coverage | 16.9% (Tier 1 tolerance), 43.1% (Tier 2), top quartile 6.0% | `recipe_d_tier1_report.json`, `recipe_d_tier2_report.json` |
| D v1 composition | classifier 0.693 (upper 0.703), worst dinucleotide gap 0.475 | `check1_D_tier2.json` |
| Distance rule | 45.2% at 500 bp, 46.7% at 300 bp, 72.4% with no rule | A40 |
| D v2 population and coverage | 11,906 promoters (GC at most 0.594), 9,174 covered (77.1%), worst quartile 55.6% | `recipe_d_v2_tier2_report.json` |
| D v2 matching | mean SMD 0.021, KS 0.030, strata 0.061, dinucleotide 0.033, classifier 0.495 (upper 0.509) | `check1_D_v2_tier2.json` |
| Independent check | trinucleotide regression 0.589 for D v2, 0.877 for Recipe C on the same promoters | `check1_D_v2_tier2.json`, `check1_C_v2_covered.json` |
| CPU pilot, tiny CNN | Recipe C 0.92, D v2 0.63 (D with v2a partners 0.67, with v1 partners 0.65) | A50 |
| Check 3 | TBP best rank 215 of 1,019; 26 patterns in the null model against 11 in the real one; ISM mean absolute score 0.121 against 0.035 | P13 |
| Fault tolerance dry run | killed after epoch 2, resumed with the same seed, valid marker file | A41 |
| Tests | 103 passing (torch environment), 85 passing and 2 skipped (base environment) | `pytest tests` |

## 4. Do not claim
- "Recipe D passes Check 1." Say: Tier 2 on a restricted set, through a reported deviation.
- "Recipe D is matched to the promoters." Say: matched on 96 composition values, and an untuned check still shows a gap.
- "Recipe D can be learned." The CPU preview is 0.63 against a 0.80 gate.
- "The explanation pipeline works." Check 3 is not met.
- "Results hold for all promoters." They cover 9,174 low-GC promoters, 31% of the total.
- "δ is approved" or "the power simulation is final." The deck itself says provisional.
- "Fault tolerance is verified." Only a dry run on synthetic data has been done.

## 5. Shortening options already in the plan
Cut the agenda slide. Merge the status slide into one. Merge data validation with the split. Merge Recipe C with Check 1 and replace its table with three bullets. Cut the "shortcuts" row on slide 3.
