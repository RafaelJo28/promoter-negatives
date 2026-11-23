# Brief for the 7-slide progress talk (intro, 5 content slides, Thank you)

Self-contained. Audience: about 20 students and one lecturer. Length: about 8 minutes plus questions. Purpose: show progress only. Sources for every
number: `docs/presentation_milestone_proposal.md` section 4 (claims ledger).

## Rules for every slide
- Headlines state the conclusion. At most three bullets, one big number or picture, one plain line to say aloud.
- Plain words only. Explain any unavoidable technical term on the same slide in a few words.
- Every score carries the note "0.5 = pure guessing, 1.0 = perfect". Never write AUROC, Tier, CNN, GPU, delta, TSS, coverage, lookalike or "Hadad et al." without a plain version.
- Say "a published research dataset", never "benchmark".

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
| deviation | a change from our original plan, which we report openly |
| validation set | tuning group |
| lowest-GC 40% | the 40% of promoters with the fewest G and C letters |

## Slide 1. Title
"Milestone Presentation / PROMOTER NEGATIVES / How the way we build 'not a promoter' examples shapes what AI models learn about promoters / November 2026 / Jovanney Rafael Husni & Nicholas Bryan".
Say (10 s): "This is our progress update: what is built, what Recipe D taught us, and what we need next."

## Slide 2. Where we are against the whole project: 2 done, 4 in progress, 2 not started
Caption: "Promoter: the stretch of DNA where a gene starts being read. Negative example: DNA that is NOT a promoter, which an AI model needs in order to learn what a promoter is. Recipe C: scrambled copies of real promoters. Recipe D: real pieces of DNA from elsewhere in the genome that resemble the promoters. Scores: 0.5 = pure guessing, 1.0 = perfect."

| Task | Expected result | Status |
|---|---|---|
| Data and fair split | Our promoters match a published research dataset exactly, and identical or neighbouring promoters stay in the same group | **Done** |
| Recipe C (scrambled copies) | Copies keep the same letters and pass our agreed tests | **Done** |
| Recipe D (natural DNA pieces) | Real DNA pieces that closely resemble the promoters, and an AI model can learn to tell them from real promoters (score 0.80 or more) | **In progress**: built, passes the looser matching test for 31% of promoters. Not yet accepted: the learning score is 0.68 (needs 0.80) |
| Decision rules and statistics | Rules written before any results, plus a margin chosen by simulation | **In progress**: margin awaiting approval |
| Early checks on the AI model | Scores of 0.80 or more on both recipes, the known TATA signal found, a stopped job restarts | **In progress**: early test Recipe C 0.93, Recipe D 0.68, TATA signal not found yet, restart practice run passed |
| Full training | 31 trained models (10 per recipe, 10 comparing the two recipes, 1 control) | **Not started**: needs powerful computers |
| Pattern analysis and statistics | Compare the patterns the models learned: different, same or inconclusive | **Not started**: needs the trained models |
| Report and code release | Results, changes from plan, code and settings | **In progress**: some sections drafted |

Say (75 s): "Eight tasks make up the whole project. Two are done, four are in progress, and two have not started because they need powerful computers we do not have yet. The rest of this talk walks through the ones with news."

## Slide 3. The data, the split and Recipe C are built and checked
- **DATA.** Big number **29,597**: "promoters used. We rebuilt 29,598 promoters from the human genome, and all of them are identical, letter for letter, to a published research dataset (a study by other scientists, so we start from the same promoters). One has an unknown letter, so we leave it out."
- **SPLIT.** Big number **1,912**: "promoters appear in more than one group in the published split, so training data can leak into the test. Ours keeps identical and neighbouring promoters in the same group: 18,942 for training, 4,736 for tuning, 5,919 for testing."
- **RECIPE C.** Big word **Passed**: "All 29,597 scrambled copies keep the same letters and letter pairs as the real promoter, and pass our agreed tests: one copy for every promoter we use."

Say (60 s): "Everything we need on the Recipe C side is done and checked. We rebuilt 29,598 promoters from the human genome and every one matches a published research dataset exactly. One has an unknown letter, so we use 29,597, and Recipe C makes one scrambled copy of each. Our split keeps identical and neighbouring promoters in the same group so they cannot end up on both sides. The published split did not do that for 1,912 promoters."

## Slide 4. Recipe D: the first attempt failed, the second passes the matching test for the 40% of promoters with the fewest G and C letters
Under the headline: "Recipe D: for each real promoter, find a real piece of DNA from elsewhere in the genome that looks like it but is not a promoter. We need this so an AI model cannot cheat by just counting letters. G and C are two of the four DNA letters."

**Left card, ATTEMPT 1: REJECTED.** **43%** of promoters found a match (we needed 70%). **6%** among promoters with the most G and C letters (we needed 50%). "DNA far from any gene start rarely has as many G and C letters as a promoter. Loosening our distance rule from 1,000 to 300 letters helped by under 4 points."

**Right card, ATTEMPT 2: PASSES THE LOOSER TEST, 31% OF PROMOTERS.** **9,174** promoters matched: 77% of the 11,906 we studied. **0.50**: score of a simple letter-counting test trying to tell promoters from their matches (0.5 = pure guessing). Attempt 1: 0.69. "What changed: we studied only the 40% of promoters with the fewest G and C letters, compared 96 letter measurements instead of 12, and corrected a small error that every match shared. This is a change from our original plan, which we report openly."

**Bottom strip, WHAT WE DO NEXT FOR RECIPE D (the goal: an AI model scoring 0.80 or more on it):**
1. Test whether more training data helps (a quick test on our own computer).
2. Retrain on the powerful (GPU) computers with tuned settings, three runs each.
3. If more data helps, give each promoter more than one matching DNA piece (needs our supervisors' approval).
4. If it still stays below 0.80, we follow our proposal and reassess whether the project is feasible. We will not lower the 0.80 line after seeing the results.
No guarantee: early tests suggest Recipe D may stay below 0.80.

Say (170 s): "Recipe D means we find, for each real promoter, a real piece of DNA from elsewhere in the genome that looks like it. We match on G and C letters because otherwise a model can score well just by counting letters. Attempt 1 failed: only 43% of promoters found a match, and just 6% of the ones with the most G and C. Loosening the distance rule barely helped, because DNA with that many G and C letters far from a gene start is simply rare. Think of looking for a stand-in for a very tall actor in a town where nobody is tall. For attempt 2 we studied only the shorter actors, the 40% of promoters with the fewest G and C letters, matched on more traits, and corrected a lean every match shared. A letter-counting test now scores 0.50, pure guessing. This changes our original plan, so we report it openly, and it covers 31% of promoters. Next we want an AI model to score 0.80 on it. First we test whether more training data helps, then we retrain on the powerful computers with tuned settings. We cannot promise it will work. If it stays below 0.80 we reassess feasibility, and we will not lower the line after seeing the results."

Notes only (not on the slide): a second letter-pattern test we did not tune for still tells Recipe D apart slightly (0.59, against 0.88 for scrambled copies).

## Slide 5. Recipe C looks learnable. Recipe D is still an open risk.
One line: "An AI model must reach a score of 0.80 at telling real promoters from the negatives before we use it. (0.5 = pure guessing, 1.0 = perfect.)"
Chart: two groups (Recipe C, Recipe D), two bars each (small model, full-size model 8 times bigger), a dashed line at 0.80. Recipe C **0.92** and **0.93**. Recipe D **0.63** and **0.68**. Label: "Early test on our own computer, one run each."
Takeaway line (replaces the old model-size sentence): "Why Recipe C scores high: scrambling leaves a trace. A simple letter-pattern test alone separates real promoters from scrambled copies at 0.87."
Other checks: "The real test needs powerful computers (GPU servers). The tool that finds which DNA patterns the models use ran from start to finish, but did not find the known TATA signal (a short pattern that should appear about 30 letters before a gene starts). A backup method is available. A practice run showed a stopped training job can restart where it left off."

Say (90 s): "Before we use a model, it has to reach a score of 0.80. In an early test on our own computer, Recipe C scores 0.92 and 0.93, and Recipe D scores 0.63 and 0.68. Part of why Recipe C scores high is that scrambling leaves a trace: a simple letter-pattern test alone separates real promoters from scrambled copies at 0.87. This is one run each, so the real test still needs powerful computers. Two other checks: the pattern-finding tool runs but did not find the known TATA signal, and a stopped training job restarts correctly in a practice run."

## Slide 6. Next: powerful computers (GPU) decide whether Recipe D can be trained
Keep only four boxes.
- **Jovanney:** power simulation rerun: output matches, to confirm. Decision rules and margin: wording and approval pending.
- **Nicholas:** Recipe D second attempt: built, not accepted until it passes the 0.80 test. Pattern-finding tool: runs, TATA signal not found yet. Real score test (0.80): needs access to the GPU computers.
- **Together:** approve the decision rules and margin: pending. Review the Recipe D change from our plan: pending. Train 31 models: after access to the GPU computers.
- **Ready now:** "Training code, job queue, a service that scores new DNA, and data for 9,174 promoters. 103 automated checks of our code pass."
Remove the big "31" box and the "0.80 rule" box. The 0.80 consequence now lives in step 4 on slide 4.

Say (60 s): "The next step depends on one thing: access to powerful computers. Everything else is ready: the training code, the job queue, the scoring service and the data for 9,174 promoters, and 103 automated checks of our code pass. We need three things: the computers, approval of the decision rules, and a review of the Recipe D change."

## Slide 7. Thank you
"Thank you" and the two names. No other content. Speaker note: "Questions."

## Running order (about 8 minutes)
Slide 1 0:10, Slide 2 1:15, Slide 3 1:00, Slide 4 3:00, Slide 5 1:30, Slide 6 1:00, Slide 7 0:10. Printed page numbers on content slides: 2 to 6.

## Do not claim in speech or on slides
- Recipe D is "perfectly matched", "done" or "can be learned". It is built, not accepted. The early scores are 0.63 and 0.68.
- Any of the next steps will get Recipe D above 0.80. We do not know.
- The pattern-finding tool "works". It did not find the TATA signal.
- The results hold for all promoters. They cover 31% of them.
- The margin is approved or the power simulation is final.
- The restart test is a full check. It was a practice run on practice data.
