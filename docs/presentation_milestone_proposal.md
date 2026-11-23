# Proposal for "Presentation Milestone.pdf": a 10-minute talk for about 20 students and one lecturer

Today's deck has 11 slides, written before Recipe D was built. This plan keeps **8 main slides** (about 75 seconds each, with a
minute of buffer), moves the foundation detail to an appendix, and adds the Recipe D story. Rules for every slide: the headline
states the conclusion, at most three bullets, one picture, **one number to remember**, and a plain-words line to say aloud.
Figures are in `promoter-negatives/docs/figures/`.

## 1. The plan

| Main slide | Time | Headline (the conclusion) | Replaces today's slide |
|---|---|---|---|
| 1 Title | 0:15 | keep | 1 |
| 2 The question | 1:15 | A promoter detector is only as honest as its "not a promoter" examples | 2, 3 |
| 3 Foundations | 1:15 | The data, the split and Recipe C are built and verified | 4, 5, 6, 7, 8 (merged) |
| 4 Decision rules | 0:45 | We wrote the rules for "different", "same" and "inconclusive" before seeing results | 9 |
| 5 Recipe D, attempt 1 | 1:30 | Attempt 1 failed: DNA far from gene starts rarely looks like a GC-rich promoter | new |
| 6 Recipe D, attempt 2 | 1:45 | Attempt 2 works for the lowest-GC 40% of promoters: a judge can no longer tell them apart | new |
| 7 Can a CNN learn it? | 1:15 | Recipe C is learnable. Recipe D is the open risk. | new |
| 8 Next steps | 1:00 | Next: GPU access decides whether Recipe D is trainable | 10 |

**Appendix (not presented, kept for questions):** A1 project status (today's slides 2 and 4), A2 data validation (5), A3 split (6),
A4 Recipe C method (7), A5 Check 1 details (8, numbers fixed), A6 why not loosen the 1,000-letter rule, A7 Recipe D v1 against v2,
A8 the five feasibility checks, A9 evidence and references (11, with new files added).

## 2. Copy for the eight slides

### Slide 2. A promoter detector is only as honest as its "not a promoter" examples
- Nobody has a list of non-promoters, so we have to make them.
- **Recipe C:** scramble each real promoter. **Recipe D:** pick a real stretch of DNA that looks similar but is not a promoter.
- Question: if both are matched on GC, CpG and repeats, do models trained on each learn the same motifs, beyond normal run-to-run variation?
- Visual: two lanes. A promoter strip becomes a scrambled strip (C), and a promoter strip is paired with a lookalike strip taken from elsewhere in the genome (D).
- **Number to remember:** none, this slide sets up the question.
- Say: "If the fake examples differ from real ones in GC alone, the model learns that shortcut and not promoter biology."

### Slide 3. The data, the split and Recipe C are built and verified
Three columns, one conclusion each:
- **Data:** 29,597 promoters rebuilt from the genome. 1,500 of 1,500 sampled match the published benchmark exactly.
- **Split:** 18,942 train, 4,736 validation, 5,919 test, with similar promoters kept on the same side. The published split put 1,912 promoters in more than one set.
- **Recipe C:** 29,597 scrambled negatives with composition kept exactly. It passes the matching check at **Tier 1** (the strictest pre-agreed test).
- **Number to remember:** 29,597.
- Say: "Everything we need on the Recipe C side is done and checked."

### Slide 4. We wrote the rules for "different", "same" and "inconclusive" before seeing results
Keep today's slide 9 in simplified form: three outcomes with one line of rule each, and the label "Preliminary" until Jovanney confirms the rerun. Its numbers match `sim_power.txt` (150 simulated experiments per scenario, within-recipe SD 0.098 to 0.121, δ at half the SD of 0.049 to 0.061).
- **Optional line for students (a simulation, not real data):** with no real recipe effect the rules said "same" in 86 to 89% of simulated experiments and "different" in 0%. With a large effect they said "different" in 47 to 68%. This shows the rules do not raise false alarms and can detect a large effect.
- This is Jovanney's slide, so he confirms the wording.

### Slide 5. Attempt 1 failed: DNA far from gene starts rarely looks like a GC-rich promoter
- Each promoter needs a natural lookalike from DNA at least 1,000 letters from any known gene start, so we do not pick a hidden promoter.
- Only **43%** of promoters found a lookalike (70% needed), and only **6%** of the most GC-rich quarter (50% needed). Verdict: **Rejected**.
- Loosening the distance to 300 letters adds under 4 points, so the rule is not the cause. GC-rich DNA far from gene starts is simply rare.
- Visual: `recipe_d_coverage_tier2.png` (Tier 2 caliper only, with the 70% overall and 50% per-quartile minimums drawn over the bars they apply to). Keep `radius_coverage.png` in the appendix.
- **Number to remember:** 43%.
- Say: "It is like looking for a stand-in for a very tall actor in a town where nobody is tall."
- Word to define on the slide: coverage = the share of promoters that found a lookalike.

### Slide 6. Attempt 2 works for the lowest-GC 40% of promoters: a judge can no longer tell them apart
- Three changes: study the lowest 40% of promoters by GC, choose each lookalike on 96 measurements instead of 12, and cancel the small error every pick shares.
- Result: **9,174** promoters matched (77%). It passes the looser test (**Tier 2**). A judge that sees only composition scores **0.50**, which is a coin flip (it was 0.69).
- Honest limits: we changed the plan after attempt 1 failed, so it is reported as a deviation. It covers low-GC promoters only. An untuned check still shows a small gap (0.59, against 0.88 for Recipe C).
- Visual: a simple two-bar graphic, "judge's score: attempt 1 = 0.69, attempt 2 = 0.50, coin flip = 0.50" (0.693 and 0.495). Keep `matching_progression.png` in the appendix.
- **Number to remember:** 0.50 (a coin flip).
- Say, in the stand-in story: "We cast stand-ins only for the shorter actors, matched them on more traits, and corrected a lean that every stand-in shared."

### Slide 7. Recipe C is learnable. Recipe D is the open risk.
- A model must reach test AUROC 0.80 to be used (0.5 is a coin flip, 1.0 is perfect).
- CPU preview with a small CNN: Recipe C **0.92**, Recipe D **0.63**. The real check on the final CNN needs the GPU servers.
- Other checks: the explanation chain runs end to end but did not recover the TATA box (a fallback is ready). A fault-tolerance dry run passed.
- Visual: `pilot_auroc.png`. **Optional:** if the final-architecture CPU pilot has finished, regenerate the figure with `python scripts/make_figures.py pilot` and add one line, "final CNN on the CPU: Recipe C __, Recipe D __". If not, show what we have.
- **Number to remember:** 0.63 against the 0.80 gate.
- Say: "The scrambled negatives are easy to learn. The natural ones are harder, and we do not yet know whether that is the small model or the data."

### Slide 8. Next: GPU access decides whether Recipe D is trainable
- If Recipe D stays under 0.80 with the final CNN, the proposal says to reassess feasibility, and those runs would not enter the explanation analysis.
- We need: GPU servers, the decision-rule approval, and review of the Recipe D change.
- Ready now: the training code, job queue, model service and training data for 9,174 promoters, with 103 tests passing.
- Keep today's three owner lists (Jovanney, Nicholas, together) as three short columns, with the statuses updated.
- **Number to remember:** 31 training runs are waiting for the GPU.

## 3. Plain-words kit (for the students)

| Term | Say it as |
|---|---|
| Promoter | the stretch of DNA where a gene starts being read |
| GC content | the share of letters that are G or C |
| CpG | the two-letter pair "C then G" |
| Negative example | an example of "not a promoter" the model learns from |
| Coverage | the share of promoters that found a lookalike |
| Tier 1, Tier 2 | the strict and the looser of two pre-agreed tests |
| AUROC | a judge's score: 0.5 is a coin flip, 1.0 is perfect |
| CNN | a model that reads the DNA letters directly |

## 4. Claims ledger (every number on the new slides)

| Claim | Value | Source |
|---|---|---|
| Data and split | 29,598 built, 1,500/1,500 offset-0 matches, 29,597 usable; 18,942 / 4,736 / 5,919; 22,352 groups; 1,912 conflicts | `hg38_validation_report.json`, `split_report.json`, `split_coverage_report.json` |
| Recipe C | 29,597 negatives, 0 identical, pair counts and masks preserved; Tier 1; classifier 0.586; trinucleotide test 0.866 | `recipe_c_report.json`, `check1_C.json` |
| D attempt 1 coverage | 16.9% (strict tolerance), 43.1% (looser), top quartile 6.0% | `recipe_d_tier1_report.json`, `recipe_d_tier2_report.json` |
| D attempt 1 composition | judge 0.693 (upper 0.703), worst dinucleotide gap 0.475 | `check1_D_tier2.json` |
| Distance rule | 45.2% at 500 letters, 46.7% at 300, 72.4% with no rule | A40 |
| D attempt 2 | 11,906 promoters (GC at most 0.594), 9,174 covered (77.1%), worst quartile 55.6%; mean SMD 0.021, KS 0.030, strata 0.061, dinucleotide 0.033, judge 0.495 (upper 0.509) | `recipe_d_v2_tier2_report.json`, `check1_D_v2_tier2.json` |
| Independent check | trinucleotide regression 0.589 for D v2, 0.877 for Recipe C on the same promoters | `check1_D_v2_tier2.json`, `check1_C_v2_covered.json` |
| CPU preview, small CNN | Recipe C 0.92, D v2 0.63 (D with v2a partners 0.67, v1 partners 0.65) | A50 |
| Explanation chain | best TBP rank 215 of 1,019; 26 patterns in the null model against 11; ISM mean absolute score 0.121 against 0.035 | P13 |
| Power simulation | 150 simulated experiments per scenario; within-recipe SD 0.098 to 0.121; δ at half the SD 0.049 to 0.061; no effect: "same" 0.86 to 0.89 and "different" 0.00; large effect: "different" 0.47 to 0.68 | `sim_power.txt` (repository root in Nicholas's copy, `data/processed/sim_power.txt` on `origin/main`) |
| Fault tolerance dry run | killed after epoch 2, resumed with the same seed, valid marker file | A41 |
| Tests and runs | 103 tests passing; 20 + 10 + 1 = 31 training runs planned | `pytest tests`, `configs/config.yaml` |

## 5. Do not claim
- "Recipe D passes Check 1." Say: Tier 2 on a restricted set, through a reported deviation.
- "Recipe D is matched to the promoters." Say: matched on 96 composition values, and an untuned check still shows a gap.
- "Recipe D can be learned." The CPU preview is 0.63 against a 0.80 gate.
- "The explanation pipeline works." Check 3 is not met.
- "Results hold for all promoters." They cover 9,174 low-GC promoters, 31% of the total.
- "δ is approved" or "the power simulation is final." The deck itself says provisional.
- "Fault tolerance is verified." Only a dry run on synthetic data has been done.

## 6. Open items
- `sim_power.txt` was found in the repository root and its numbers match slide 9 of today's deck. It is untracked on branch `recipe-d`, and `origin/main` keeps it at `data/processed/sim_power.txt`, which is the path the evidence slide cites. Jovanney still needs to confirm that this file is the rerun output and that δ is approved, so the slide keeps its "preliminary" label.
- The lecturer is in the room, so the Recipe D change is disclosed on slide 6 and labelled a deviation. That is the proposal's own rule for changes after results.
- The final-architecture CPU pilot is optional for slide 7 and was still running when this was written.

## 7. Review of `Presentation_Milestone_v2.pptx` (8 slides, checked against our files)

Every number on the eight slides matches our runs. These wordings go beyond the evidence and should change.

**Must fix**
1. **Slide 6 headline, speaker line and caption:** "a judge can no longer tell them apart" and "it can no longer tell promoters from lookalikes" overclaim. Only the composition-only judge, which we tuned on, scores a coin flip (0.495). An untuned trinucleotide check scores 0.59 and the small CNN scores 0.63, so both can still tell them apart a little. Use: "a composition-only judge scores a coin flip".
2. **Slide 3 notes:** delete "Today's old slide 8 showed 0.500, which was wrong." That slide showed simpler controls (GC and CpG only, and 16 dinucleotides, both 0.500) that are still true. 0.586 is the proposal's larger 96-input classifier, reported for Recipe C and graded for Recipe D only.
3. **Slide 5 text and speaker line:** "so we never pick a hidden promoter" overclaims. The proposal itself says sampling away from start sites does not prove those regions lack regulatory activity. Use "so we are unlikely to pick a hidden promoter".

**Should fix**
4. Slide 8: "Waiting for servers" implies GPU access was requested. There is no record of a request, so write "Needs GPU access".
5. Slide 7: "A fallback is ready" becomes "A fallback is available (importance-map correlation)". "Recipe C is learnable" becomes "Recipe C looks learnable" (CPU preview).
6. Slide 4 notes are out of date: `sim_power.txt` exists, and its numbers match (within-recipe SD 0.098 to 0.121, δ at half the SD 0.049 to 0.061). Jovanney still confirms that it is the rerun and that δ is approved.
7. Slide 3: "promoters rebuilt from the genome" becomes "usable promoters rebuilt from the genome" (29,598 built, 1 dropped for an N). The note about 1,912 is settled: it counts promoters whose exact sequence appears in more than one of the published split files.
8. Slide 5 figure: use `recipe_d_coverage_tier2.png`. The older chart labels its lines per tier and per quartile, which does not match "70% needed" overall on the slide.
9. Slide 6 prepared answer to "Why is Recipe C Tier 1 and Recipe D only Tier 2?": Recipe C's classifier score is reported and not graded, and all its graded criteria are Tier 1. Recipe D v2 meets Tier 1 on every matching criterion, including the judge (upper bound 0.509 against 0.53), and is Tier 2 overall only because coverage is 77% (Tier 1 needs 90% overall and 70% in every quartile).
