# Proposal for the Milestone presentation: 10 minutes, about 20 students and one lecturer

Rules from Nicholas: **6 content slides plus an intro and a Thank-you slide (8 in total)**, and the deck shows progress only. It does
not restate what the project is, because the audience knows it. Each content slide has a conclusion headline, at most three bullets,
one picture, one number to remember and a plain-words line to say aloud. Figures are in `promoter-negatives/docs/figures/`.
The slide copy itself now lives in `Presentation_Milestone_v2.pptx` (speaker notes), so this file lists only what to change.

## 1. The plan (8 slides, about 9 minutes with a minute of buffer)

| # | Time | Headline | What to do with `Presentation_Milestone_v2.pptx` (read 09:06) |
|---|---|---|---|
| 1 Intro | 0:10 | Milestone Presentation | keep, replace the speaker line (see 2b) |
| 2 Foundations | 1:15 | The data, the split and Recipe C are built and verified | today's slide 3, keep |
| 3 Decision rules | 0:45 | We wrote the rules for "different", "same" and "inconclusive" before seeing results | today's slide 4, keep (Jovanney) |
| 4 Recipe D, attempt 1 | 1:45 | DNA far from gene starts rarely looks like a GC-rich promoter | today's slide 5, absorbs two lines from slide 2 |
| 5 Recipe D, attempt 2 | 2:15 | Attempt 2 works for the lowest-GC 40% of promoters: a composition-only judge scores a coin flip | today's slide 6 |
| 6 Can a CNN learn it? | 1:30 | Recipe C looks learnable. Recipe D is the open risk. | today's slide 7 |
| 7 Next steps | 1:15 | GPU access decides whether Recipe D is trainable | today's slide 8 |
| 8 Thank you | 0:10 | Thank you | **new**, outro with no content |

**Cut:** today's slide 2 ("Negatives Are an Assumption"), because it restates the project. Today's file has 7 content slides, so
this brings it to the cap of 6.

## 2. Edits

**a. Delete today's slide 2.**

**b. Give its useful lines a new home (one line each):**
- Intro speaker line: replace "Our project asks one thing..." with "This is our progress update: what is built, what Recipe D taught us, and what we need next."
- Slide 4 subtitle, under the headline: "Recipe D: for each promoter, a real stretch of DNA from elsewhere in the genome that looks like it."
- Slide 4 caption beside the big numbers: "GC = the share of letters that are G or C".
- Slide 4 first speaker line: "We match the fake examples to real promoters on GC, because otherwise a model can score well just by counting G and C and learn no promoter biology."
- Slide 2, Recipe C column: after "29,597 scrambled negatives", add "(each real promoter with its letters shuffled)".

**c. Add the Thank-you slide.** One line, "Thank you", and the two names. No bullets, no figure, no notes except "Questions". It adds no content.

**d. Renumber.** The page number printed on today's slides 3 to 8 becomes 2 to 7. Update the "Slide N:" header and the time in each speaker note to the table above.

**e. Speaker-note fixes after the cut.** Slide 2 "If asked, where are the details?" should point to the earlier deck (`Presentation Milestone.pdf`, slides 5 to 8) because this file has no appendix. "The old slide 8 controls" becomes "the Check 1 slide in the earlier deck".

**f. Figure placeholders.** Slide 4: `recipe_d_coverage_tier2.png`. Slide 6: `pilot_auroc.png` (now shows both models). Slide 5 keeps its drawn two-bar graphic.

**g. Slide 6 (Can a CNN learn it?): the final-CNN pilot has finished.** Add the line "Full-size CNN on the CPU: Recipe C 0.93, Recipe D 0.68".
Replace the speaker sentence "we do not yet know whether that is the small model or the data" with "A model 8 times larger scores only 0.68
on Recipe D, so model size is not the main limit. The data or the task may be." The formal check on the final settings still needs the GPU servers.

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
| CPU previews | small CNN: Recipe C 0.92, D v2 0.63 (D with v2a partners 0.67, v1 partners 0.65). full-size CNN (193k parameters, 8 times larger): C 0.93, D v2 0.68 | A50, A51 |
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
- The full-size CNN CPU pilot has finished (Recipe C 0.93, Recipe D 0.68, one seed, settings not frozen), so the optional slide line can be added.

## 7. Review of `Presentation_Milestone_v2.pptx` (8 slides, checked against our files; slide numbers are the file's, before the cut in section 2)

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

## 8. Review of the newest `Presentation_Milestone_v2.pptx` (saved 09:10) and the edits to add the full-size CNN run

**Structure:** correct. 8 slides: intro, 6 content slides, a Thank-you slide with no content. The project is not restated. The
definitions, renumbering, figure name for slide 4 and the note fixes from section 2 are all in. Every number still matches our files.

**One thing is out of date.** The full-size CNN pilot finished (Recipe C 0.93, Recipe D 0.68), but slide 6 shows only the small CNN
and still says "we do not yet know whether that is the small model or the data". Call it the **full-size CNN**, not the "final" one,
because the architecture and settings are not frozen until after the GPU pilot.

**Slide 6, "Can a CNN Learn It?" (add the run):**
- Big numbers: Recipe C **0.92** (small CNN) and **0.93** (full-size CNN). Recipe D **0.63** (small CNN) and **0.68** (full-size CNN, 8 times larger). Label both "CPU preview".
- Figure: `docs/figures/pilot_auroc_slide.png` (two groups, two models, the 0.80 gate).
- Number to remember: **0.68 against the 0.80 gate**.
- Replace the third speaker paragraph with: "We ran two quick previews on the CPU: a small CNN and a full-size CNN, eight times larger. Recipe C scores 0.92 and 0.93. Recipe D scores 0.63 and 0.68. A model eight times larger gains only 0.05 on Recipe D, so model size is not the main limit. The data or the task may be. It is a CPU preview with one seed, so the real check still needs the GPU servers."
- Keep in mind: add "Full-size CNN: 193,473 parameters (small CNN 23,809). Its validation score levels off at 0.65 to 0.67 while its training loss keeps falling, so it overfits." Delete the "Optional" bullet.
- If asked, "Is it the model or the data?": the evidence leans toward the data or the task. A model 8 times larger helped Recipe D by only 0.05. It is not proven: one seed, untuned settings, and we have not varied the amount of training data.
- Time: 1:45 (was 1:15). The talk then adds up to about 8:30 plus the Thank-you slide.

**Slide 5 ("Recipe D, Attempt 2"), speaker line:** replace "Other checks can still tell them apart a little: the untuned check scores 0.59 and the small CNN scores 0.63." with "Other checks can still tell them apart somewhat: the untuned check scores 0.59 and the full-size CNN scores 0.68."

**Slide 7 ("Next Steps"), box "The 0.80 rule":** "In the CPU preview the full-size CNN scored 0.68 on Recipe D. If the formal check on the servers also stays under 0.80, we reassess feasibility. Those runs stay out of the explanation analysis." Add the same first sentence to the speaker notes.

## 9. Review of `Compbio Presentation Milestone_EDIT.pdf` (8 pages, saved 09:26): merge the two Recipe D slides and add a status table

All numbers on the eight slides match our files, and the structure (intro, 6 content slides, Thank-you) is correct. Changes requested by Nicholas:

**a. Plain meaning of "1,500 of 1,500 sampled match the published benchmark exactly".** We rebuilt each promoter ourselves: take its start-site
coordinate from EPDnew and cut 300 letters before and 300 after from the human genome (601 letters). Hadad et al. published their own list of
promoter sequences. We asked whether each of our sequences is identical, letter for letter, to one in their list. We first tested 1,500 randomly
chosen promoters at cut points shifted by -2 to +2 letters. Only the unshifted cut matched (1,500 of 1,500, against 0 or 1 at the shifted
ones). Then we tested all of them: **all 29,598 matched** (`hg38_validation_report.json`, `epd_windows_in_positive_data`), and every published
positive matched one of ours. So the slide undersells the result. Replace it with: "All 29,598 rebuilt promoters match the published
benchmark letter for letter." The check ignores the lower-case marking of repeats.

**b. Merge the two Recipe D slides into one (content slides stay at 6).**
- Headline: "Recipe D: attempt 1 failed, attempt 2 works for the lowest-GC 40% of promoters"
- Subtitle: "Recipe D: for each promoter, a real stretch of DNA from elsewhere in the genome that looks like it. GC = the share of letters that are G or C."
- Left card, **Attempt 1: Rejected**: **43%** of promoters found a lookalike (70% needed). **6%** in the most GC-rich quarter (50% needed). One line: "GC-rich DNA far from gene starts is rare. Loosening the 1,000-letter rule to 300 adds under 4 points."
- Right card, **Attempt 2: Tier 2**: **9,174** promoters matched (77% of the low-GC set). A composition-only judge scores **0.50**, a coin flip (attempt 1: 0.69). One line: "Study the lowest-GC 40%, match on 96 measurements instead of 12, cancel a small error every pick shared."
- Bottom strip, **Honest limits**: "We changed the plan after attempt 1 failed, so it is reported as a deviation. It covers low-GC promoters only, 31% of all. An untuned check still shows a small gap: 0.59, against 0.88 for Recipe C."
- Drop: the coverage chart, the "96 measurements" tile and the "Why it failed" box. The two cards carry the story. Time: 2:30.
- Speaker notes: join the two slides' paragraphs in this order: definition and why we match on GC, attempt 1 numbers, the stand-in story, attempt 2 changes, the 0.50 coin flip with the 0.59 and 0.68 caveat, the three honest limits. Keep the three "If asked" answers (distance rule, Tier 1 against Tier 2, all promoters).

**c. New slide 2: a status table against the whole project.** Headline: "Where we are against the whole project: 3 done, 3 in progress, 2 not started". Columns: Task, Expected result, Status.

| Task | Expected result | Status |
|---|---|---|
| Data and leak-aware split | Positives match the published benchmark. No promoter sits in two sets. | **Done** |
| Recipe C: scrambled negatives | Composition kept, passes the strictest test (Tier 1) | **Done** |
| Recipe D: natural negatives | Passes the agreed matching limits | **Done**: attempt 2, Tier 2, low-GC promoters |
| Decision rules and statistics code | Rules fixed before results, margin δ set by a power simulation | **In progress**: δ pending approval |
| Pipeline and small-model checks | Both recipes reach AUROC 0.80, the TATA box is found, a killed job resumes | **In progress**: CPU previews C 0.93, D 0.68. TATA not found. Resume dry run passed. |
| Full training | 31 CNN runs (10 per recipe, 10 fingerprint, 1 label-shuffle), promoter CNNs reach AUROC 0.80 | **Not started**: needs GPU |
| Motif analysis and statistics on trained runs | Motif families compared within and across recipes: different, same or inconclusive | **Not started**: needs the GPU runs |
| Report and release | Results, deviations, code and seeds | **In progress**: draft sections written |

Speaker line: "Eight tasks make up the whole project. Three are done, three are in progress, and two have not started because they need GPU access."
Colour the status cells (green, amber, grey) and add the counts as a strip. Time: 1:15.

**d. New order and times (about 8:20).** 1 Intro 0:10 | 2 Status table 1:15 | 3 Foundations 1:00 | 4 Decision rules 0:45 | 5 Recipe D 2:30 | 6 Can a CNN learn it? 1:30 | 7 Next steps 1:00 | 8 Thank you 0:10.
