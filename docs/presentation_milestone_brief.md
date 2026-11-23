# Brief for redesigning an 8-slide progress talk

Self-contained. Paste the whole file into the redesign chat. Audience: about 20 students and one lecturer. Length: about 8 minutes of talking plus
questions. Purpose: show progress only. Where every number comes from: `docs/presentation_milestone_proposal.md` section 3 (claims ledger) and the
run files named there. This brief repeats no file names on purpose.

## Rules for every slide
- Write headlines that state the conclusion.
- Use at most three bullets, one big number or picture, and one plain line to say aloud.
- Use plain words only. If a technical term is unavoidable, explain it on the same slide in a few words.
- Every score must carry the note "0.5 = pure guessing, 1.0 = perfect".
- The word "benchmark" does not appear. Say "a published research dataset".
- Never write Tier 1, Tier 2, AUROC, CNN, GPU, delta, TSS, coverage or lookalike without the plain version beside it.

## Words to use
| Instead of | Say |
|---|---|
| benchmark | published research dataset |
| Tier 1 and Tier 2 | the strictest of our two agreed tests, and the looser one |
| coverage | share of promoters that found a match |
| lookalike | match: a real piece of DNA that resembles the promoter |
| AUROC | score (0.5 = pure guessing, 1.0 = perfect) |
| CNN | AI model that reads DNA letters |
| GPU servers | powerful computers (GPU servers) |
| delta | the margin for "close enough" |
| deviation | a change from our original plan, which we report openly |
| validation set | tuning group |
| lowest-GC 40% | the 40% of promoters with the fewest G and C letters |

## Slide 1. Title
Keep as is, with the subtitle "How the way we build 'not a promoter' examples shapes what AI models learn about promoters". Say (10 s): "This is our progress update: what is built, what Recipe D taught us, and what we need next."

## Slide 2. Where we are against the whole project: 2 done, 4 in progress, 2 not started
Caption: "Promoter: the stretch of DNA where a gene starts being read. Negative example: DNA that is NOT a promoter, which an AI model needs in order to learn what a promoter is. Recipe C: scrambled copies of real promoters. Recipe D: real pieces of DNA from elsewhere in the genome that resemble the promoters."

| Task | Expected result | Status |
|---|---|---|
| Data and fair split | Our promoters match a published research dataset exactly, and no test promoter has a near-copy in the training data | **Done** |
| Recipe C (scrambled copies) | Copies keep the same letters and pass the strictest of our two agreed tests | **Done** |
| Recipe D (natural DNA pieces) | Real DNA pieces that closely resemble the promoters and pass our agreed tests | **In progress**: built and passes the looser matching test for 31% of promoters, but not yet accepted: an AI model must also score 0.80 on it (early test: 0.68) |
| Decision rules and statistics | Rules written before any results, plus a margin for "close enough" chosen by simulation | **In progress**: margin awaiting approval |
| Early checks on the AI model | Scores of 0.80 or more on both recipes, the known TATA signal found, a stopped job restarts | **In progress**: early test: Recipe C 0.93, Recipe D 0.68, TATA signal not found yet, restart practice run passed |
| Full training | 31 trained models (10 per recipe, 10 comparing the two recipes, 1 control) | **Not started**: needs powerful computers |
| Pattern analysis and statistics | Compare the patterns the models learned: different, same or inconclusive | **Not started**: needs the trained models |
| Report and code release | Results, changes from plan, code and settings | **In progress**: some sections drafted |

Say (75 s): "Eight tasks make up the whole project. Two are done, four are in progress, and two have not started because they need powerful computers we do not have yet. The rest of this talk walks through the ones with news."

## Slide 3. The data, the split and Recipe C are built and checked
- DATA, big number **29,598 of 29,598**: "promoters we rebuilt from the human genome are identical, letter for letter, to the ones in a published research dataset. So we start from the same promoters other scientists used. One promoter has an unknown letter, so we use 29,597."
- SPLIT, big number **1,912**: "promoters appear in more than one group in the published split, so training data can leak into the test. Ours keeps similar promoters in the same group: 18,942 for training, 4,736 for tuning, 5,919 for testing."
- RECIPE C, big word **Passed**: "All 29,597 scrambled copies keep the same letters and letter pairs as the real promoter, and pass the strictest of our two agreed tests."

Say (60 s): "Everything we need on the Recipe C side is done and checked. We rebuilt the promoters from the human genome and they match a published research dataset exactly, so we start from the same promoters other scientists used. Our data split keeps similar promoters in the same group, so a test promoter never has a near-copy in the training data. The published split did not do that for 1,912 promoters. Recipe C gives one scrambled copy of every promoter and passes the strictest test we agreed on before seeing results."

## Slide 4. We wrote the rules for the final answer before seeing any results (Jovanney)
"We compare the patterns learned by models trained with scrambled negatives (C) and with natural negatives (D)."
- DIFFERENT: models trained the same way agree with each other clearly more than with models trained the other way.
- SAME: the gap is smaller than a small margin we chose in advance.
- INCONCLUSIVE: neither is true, and we say so.
Amber box STILL PRELIMINARY: "The margin for 'close enough' comes from a computer simulation that is being rerun. The rules freeze once the margin is approved."

Say (45 s): "We wrote these rules before any results exist, so we cannot bend them afterwards. 'Different' means models agree more within a recipe than across recipes, by a clear margin. 'Same' means the gap is smaller than a margin we set in advance. Otherwise the result is inconclusive and we report it that way. The margin is still being finalised."

## Slide 5. Recipe D: the first attempt failed, the second passes the matching test for the 40% of promoters with the fewest G and C letters
Under the headline: "Recipe D: for each real promoter, find a real piece of DNA from elsewhere in the genome that looks like it but is not a promoter. We need this so an AI model cannot cheat by just counting letters. G and C are two of the four DNA letters."

**Left card, ATTEMPT 1: REJECTED.** **43%** of promoters found a match (we needed 70%). **6%** among promoters with the most G and C letters (we needed 50%). "DNA far from any gene start rarely has as many G and C letters as a promoter. Loosening our distance rule from 1,000 to 300 letters helped by under 4 points."

**Right card, ATTEMPT 2: PASSES THE LOOSER TEST.** **9,174** promoters matched (77% of the group we studied). **0.50**: score of a simple letter-counting test trying to tell promoters from their matches (0.5 = pure guessing). Attempt 1: 0.69. "What changed: we studied only the 40% of promoters with the fewest G and C letters, compared 96 letter measurements instead of 12, and corrected a small error that every match shared."

**Bottom strip, HONEST LIMITS:** "We changed our plan after attempt 1 failed and report that openly. It covers only 31% of all promoters. An AI model scores only 0.68 on it, below the 0.80 we need (next slide). A second letter-pattern test we did not tune for still tells them apart slightly (0.59, against 0.88 for scrambled copies)."

Say (150 s): "Recipe D means we find, for each real promoter, a real piece of DNA from elsewhere in the genome that looks like it. We match on G and C letters because otherwise a model can score well just by counting letters and learn nothing about promoters. We only use DNA at least 1,000 letters from any known gene start, so we are unlikely to pick a hidden promoter. Attempt 1 failed: only 43% of promoters found a match, and just 6% of the ones with the most G and C. Loosening the distance rule barely helped. DNA with that many G and C letters far from a gene start is simply rare. Think of looking for a stand-in for a very tall actor in a town where nobody is tall. For attempt 2 we studied only the shorter actors, the 40% of promoters with the fewest G and C letters. We matched on more traits, and corrected a lean every match shared. A letter-counting test, the one we tuned for, now scores 0.50, which is pure guessing. A different test we did not tune for still finds a small gap, 0.59. We changed our plan after the first attempt failed, so we report it openly, and it covers 31% of promoters."

## Slide 6. Recipe C looks learnable. Recipe D is the open risk.
"An AI model must reach a score of 0.80 at telling real promoters from the negatives before we use it. (0.5 = pure guessing, 1.0 = perfect.)"
Chart: two groups (Recipe C, Recipe D), two bars each (small model, full-size model 8 times bigger), a dashed line at 0.80. Recipe C **0.92** and **0.93**. Recipe D **0.63** and **0.68**. Label: "Early test on our own computer, one run each."
Takeaway: "The bigger model helped Recipe D by only 0.05, so model size is not the main problem. The data or the task may be."
Other checks: "The real test needs powerful computers (GPU servers). The tool that finds which DNA patterns the models use ran from start to finish, but did not find the known TATA signal (a short pattern that should appear about 30 letters before a gene starts). A backup method is ready. A practice run showed a stopped training job can restart where it left off."

Say (90 s): "Before we use a model, it has to reach a score of 0.80. We ran an early test on our own computer with two models, a small one and one eight times bigger. Recipe C scores 0.92 and 0.93. Recipe D scores 0.63 and 0.68. An eight-times-bigger model helped Recipe D by only 0.05, so the size of the model is not the main problem. The data or the task may be. This is one run each, so the real test still needs powerful computers. Two other checks: the pattern-finding tool runs but did not find the known TATA signal, and a stopped training job restarts correctly in a practice run."

## Slide 7. Next: powerful computers (GPU) decide whether Recipe D can be trained
- Jovanney: power simulation rerun: output matches, to confirm. Rule wording: to confirm. Margin choice: awaiting approval.
- Nicholas: Recipe D second attempt: built, not accepted until it passes the 0.80 test. Pattern-finding tool: runs, TATA signal not found yet. Real score test (0.80): needs access to the GPU computers.
- Together: approve the decision rules: pending. Review the Recipe D change from our plan: pending. Train 31 models: after GPU access.
Big number **31**: models are waiting for the GPU computers.
Ready now: "Training code, job queue, a service that scores new DNA, and data for 9,174 promoters. 103 automated checks of our code pass."
The 0.80 rule: "In the early test the bigger model scored 0.68 on Recipe D. If the real test also stays under 0.80, we reassess whether the project is feasible, and those models stay out of the pattern analysis."

Say (60 s): "The next step depends on one thing: access to powerful computers. Everything else is ready: the training code, the job queue, the scoring service and the data for 9,174 promoters, and 103 automated checks of our code pass. Thirty-one models are waiting. If the real test also stays under 0.80 for Recipe D, we reassess whether the project is feasible. We need three things: the computers, approval of the decision rules, and a review of the Recipe D change."

## Slide 8. Thank you
"Thank you" and the two names. No other content. Speaker note: "Questions."

## Running order
Slide 1 0:10, Slide 2 1:15, Slide 3 1:00, Slide 4 0:45, Slide 5 2:30, Slide 6 1:30, Slide 7 1:00, Slide 8 0:10. About 8 minutes 20 seconds.

## Do not claim in speech or on slides
- Recipe D is "perfectly matched" or "can be learned". The early scores are 0.63 and 0.68.
- The pattern-finding tool "works". It did not find the TATA signal.
- The results hold for all promoters. They cover 31% of them.
- The margin is approved or the power simulation is final.
- The restart test is a full check. It was a practice run on practice data.
