# Recipe D explained from scratch

A plain-language walk through the whole Recipe D case, in the order the problem unfolded. It uses one running example and
introduces each tool only when the previous step creates a reason for it. Read it top to bottom, or stop at any checkpoint.

Labels: **[Proposal]** is what the proposal states. **[Measured]** is a number from our runs. **[Outside]** is general biology
that is not in the proposal and was not tested here. Numbers in the five-promoter and stand-in examples are invented for
teaching. Every other number is real, and `docs/progress_update.md` lists where each one comes from.

---

## Part 1. What problem does Recipe D solve?

**The question.** [Proposal] Do CNN promoter classifiers learn different motifs depending on how the "not a promoter" examples
are built?

| Recipe | Negative example is | Nature |
|---|---|---|
| C | each real promoter, scrambled | fake, derived from the promoter |
| D | a real stretch of the human genome that is not a promoter | natural |

**The world without matching.** Suppose Recipe D were random genome windows. Real promoters are GC-rich, and most of the genome
is not. A model could then separate the two classes just by counting G and C letters. If C-trained and D-trained models later
learned different things, you could not say whether the cause is "scrambled versus natural" or "GC-rich versus GC-poor".

So D must look like the promoters in composition (G, C, CpG pairs, repeats). Then the only remaining difference is the thing being
studied. That is all "matching" means.

```
research question
      ↓
needs a fair comparison
      ↓
D must resemble promoters in composition   (matching)
      ↓
but D must still be real genome, not a promoter   (the 1,000-letter rule)
```

---

## Part 2. The tiny version: matching five promoters

Let's make this tiny first. Five promoters, six candidate windows, one number each (GC fraction). Candidate windows are only
allowed far from any known start site.

```
promoters: P1 0.40  P2 0.50  P3 0.55  P4 0.65  P5 0.70
windows:   W1 0.38  W2 0.41  W3 0.47  W4 0.52  W5 0.55  W6 0.58
allowed gap (tolerance): 0.05
```

1. For each promoter, list the windows within 0.05.
   - P1 can use W1 and W2. P2 can use W3 and W4. P3 can use W4, W5 and W6.
   - P4 has none (W6 is 0.07 away). P5 has none.
2. Promoters with the fewest options choose first, so nobody is left stranded by someone with plenty of options. Each takes its
   nearest free window, and no window is used twice. P1 takes W2, P2 takes W4, P3 takes W5.
3. Matched promoters average 0.4833 and their windows average 0.4867, which is a good match.
4. The cost: P4 and P5 get no partner. Coverage is 3 of 5, which is 60%.

**Names.** The tolerance is a **caliper**. The "nearest free window" rule is **nearest-neighbour matching**. The share of
promoters that found a partner is **coverage**. The proposal has two tolerance levels: Tier 1 (0.20 SD) and Tier 2 (0.35 SD).

**Scale up.** [Proposal, Measured] Real promoters are 601-letter windows centred on the start site, about 29,600 of them. One
number becomes **12**: G, C, CpG pairs and repeat fraction, each in three zones of the window. All 12 must be inside the caliper,
measured in SD (the typical spread of that value among the real promoters). There are about 4.9 million candidate windows.

**Checkpoint 1.** Matching exists so the comparison is fair. A caliper decides who counts as a twin. A promoter with no twin is
lost, and the share that survives is the coverage.

---

## Part 3. How do we know a match is good enough?

**Question 1: do the averages agree?** [Proposal's example] Promoters average 50% GC with a spread (SD) of 10 points, and D averages
52%. The gap is 2 points, which is 0.2 spreads. That number is the **standardized mean difference (SMD)**: the average of D minus
the average of the promoters, divided by the promoters' SD. The proposal's limits are 0.05 (Tier 1) and 0.10 (Tier 2).

**Question 2: can a simple judge still tell them apart?** Build a judge that sees only composition numbers and guesses
"promoter". Pick one promoter and one negative at random. The judge is right if it scores the promoter higher.

```
promoter scores: 0.7  0.6  0.4        negative scores: 0.5  0.3  0.2
pairs where the promoter scores higher: 0.7 beats 3, 0.6 beats 3, 0.4 beats 2 → 8 of 9
```

8 of 9 is about 0.89. This is **AUROC**: 0.5 means a coin flip and 1.0 means perfect separation. The proposal's judge is a logistic
regression on 96 composition numbers (Part 12), and it must stay at or below 0.53 (Tier 1) or 0.55 (Tier 2), measured by its upper
95% bound.

**The ladder.** [Proposal] A set is graded **Tier 1**, **Tier 2**, **Narrowed claim** or **Rejected**. Rejected means a criterion
fails badly or coverage is too low, and then a difference between C-trained and D-trained models cannot be blamed on the recipe.
Coverage must be at least 70% overall and 50% in every GC quartile at Tier 2.

A pass says the negatives match on the numbers we measured. It does not prove they match on everything.

---

## Part 4. Why Recipe D v1 failed

In the tiny example, the high-GC promoters P4 and P5 had no twins. The real data did the same, at scale. [Measured]

| v1 build | Promoters with a partner | Needed for Tier 2 |
|---|---|---|
| Tier 1 caliper | 16.9% | 90% overall, 70% per quartile |
| Tier 2 caliper | 43.1% (lowest GC quartile 88.6%, then 52.3%, 26.1%, **6.0%**) | 70% overall, 50% per quartile |

The covered promoters also still differed in dinucleotides (CA gap 0.475, limit 0.20), and a composition classifier separated them
at AUROC 0.693 (upper bound 0.703, limit 0.55). The verdict was **Rejected**.

**Why windows far from start sites lack GC-rich twins**
- [Measured] Only 3,345 far-from-start-site tiles fall in the top promoter GC quartile, against 7,322 promoters in it. There are
  not even enough windows to go round. See `figures/gc_promoters_vs_genome.png` and `figures/recipe_d_coverage.png`.
- [Outside, not tested here] A plausible reason is that CpG-rich DNA clusters around start sites, so the 1,000-letter rule removes
  most of the DNA that looks like a promoter.

---

## Part 5. Could we fix it by loosening the 1,000-letter rule?

It is the same dial, so we measured it. [Measured, Tier 2 caliper] See `figures/radius_coverage.png`.

| Minimum distance from a start site | Coverage | Top GC quartile |
|---|---|---|
| 1,000 letters (frozen) | 43.1% | 6.0% |
| 500 | 45.2% | 7.7% |
| 300 (lowest that avoids the promoter's own window) | 46.7% | 9.2% |
| No rule at all | 72.4% | 50.1% |

Moving from 1,000 to 300 letters adds under 4 points. Coverage only reaches the Tier 2 minimum when windows that overlap the
promoters themselves are allowed, and those are not valid negatives. The GC-rich genome windows that exist are the promoters and
their immediate surroundings, so no distance rule fixes this.

**Checkpoint 2.** v1 failed because the genome lacks GC-rich windows away from start sites. The distance rule is not the lever.
Coverage is not the only failure, because composition also failed.

---

## Part 6. Is it only a GC-rich problem? (the gate)

The plan had a hidden assumption: if we study only low-GC promoters, the composition problem goes away. We tested that before
building anything. [Measured] The same classifier on v1's pairs, split by GC quartile:

| Quartile | Classifier AUROC (upper bound) |
|---|---|
| Lowest GC | 0.680 (0.695) |
| 2nd | 0.726 (0.744) |
| 3rd | 0.751 (0.775) |
| Highest GC | 0.744 (0.792) |

The 12 matched values were fine everywhere. The gap sits in values we only audited and did not match (the CA dinucleotide and the
50-letter profiles), and it exists at every GC level. Narrowing the population fixes coverage but not the composition problem, so
the matching had to change too.

---

## Part 7. Recipe D v2: three changes, nothing else

The same story carries all three changes: a film that needs a stand-in for each actor.

| In the story | In the study |
|---|---|
| Actors who each need a stand-in | The real promoters |
| Extras recruited from a town far from the film studio | Genome windows far from any start site (so nobody from the studio is secretly an actor) |
| Height | GC content |
| The casting contract: height, weight, hair length | The 12 matched values: G, C, CpG pairs, repeats |
| Traits the contract never mentions: posture, walk | The audited-only values: dinucleotides such as CA, and the 50-letter profiles |
| A judge shown one actor and one stand-in, who must pick the actor | The composition classifier (50% is a coin flip, AUROC 0.5) |

Unchanged in v2: the tolerance (the contract), the far-town rule and every acceptance limit.

### Change 1: cast stand-ins only for the shorter actors
**The problem.** Ten actors have heights (cm) 160, 163, 166, 169, 172, 175, 178, 182, 188, 195. The far town has nobody taller than
178, and the contract allows ±3 cm. So the actors at 182, 188 and 195 have no possible stand-in, and 178 has exactly one.

**What we do.** Cast only the shortest 6 actors, and say so in the credits. Every one of the six has several extras to choose from,
which leaves room for the later changes.

**Real version.** [Measured] The cutoff is the lowest 40% of promoters by GC (GC at or below 0.594, 11,906 promoters). The rule:
the biggest group where the old matching still keeps at least 70% overall and 50% in each GC quartile, with 5 points to spare. At
the 40th percentile that is 77.1% overall and 55.6% in the worst quartile. At the 45th percentile the margin shrinks to 0.9 points.

**Name.** Restricting the population. **Cost.** Conclusions now cover only the shorter actors, meaning low-GC promoters.

### Change 2: match on every trait you can see, not just the three in the contract
**The problem.** Even with height, weight and hair length matched, the judge picks the real actor 69 times out of 100. Every extra
slouches slightly more than the actors, and the contract never mentioned posture.

**What we do.** Among the extras who already satisfy the contract, pick the one closest to the actor on all the visible traits.
The nearest extra on 96 traits replaces the nearest extra on 3. In the story the judge's hit rate falls to 65%.

**Why not lower?** The slouch is shared by almost the whole crowd. For each actor the closest extra is usually still a slouchier
one, because slouchers are what the crowd mostly has. Picking the nearest per person cannot remove a bias that the whole pool carries.

**Real version.** [Measured] The 96 values are 12 matched, 48 zone dinucleotide frequencies and 36 profile values (Part 12). The
judge's score fell from 0.693 to 0.650, and the worst dinucleotide gap from 0.475 to 0.303. Only 12 of the 96 values were off by
more than 0.10 SD, and they all pointed the same way: slightly less CpG, and slightly more CA, TG and AT. [Outside, plausible but
untested here] A known process turns CpG into TpG over evolutionary time, which would produce exactly this pattern. This build is
called **v2a** in the files.

### Change 3: ask the agency for slightly straighter extras
**The problem.** After change 2 the extras still slouch about 1 point more than the actors on average, in every height group.

**What we do.** Think of an archer with a crosswind. If the arrows land 1 point to the left on average, aim 1 point to the right and
shoot again. Measure the average miss within each height group, ask for extras with that much better posture, re-cast, and repeat
until the average miss is tiny.

**One surprise.** The agency only answers part of each request. Ask for 1 point straighter and the crowd delivers about 0.2, so the
request has to be several times the miss. In the real run the multiplier was 3.

**What it cannot do.** It only chooses among extras the contract already allows. It cannot invent a straighter person and it cannot
loosen the tolerance.

**Real version.** [Measured] The leftover bias fell 0.405, 0.177, 0.122, 0.071, 0.058, 0.050 over five rounds, then stopped at 0.05.
The judge's score fell to 0.495 and the worst dinucleotide gap to 0.033. Coverage stayed at 9,174 promoters, because the tolerance
never moved. The multiplier and the stop rule were chosen after a weaker six-round attempt was graded. They look only at the
leftover bias and never at the grade, but the choice is post hoc and is logged as such.

**Name.** Bias-corrected matching, done within each GC quartile.

### The whole thing in one table
| Step | Judge's score [Measured] | What it fixed |
|---|---|---|
| Old way (v1, all promoters, contract only) | 0.693, with 43.1% of promoters covered | Nothing: too few stand-ins and a visible difference |
| Change 1 | not measured alone | Enough extras for each actor |
| Change 2 (v2a) | 0.650 | The traits the contract skipped, partly |
| Change 3 (v2) | 0.495 | The bias every extra shared |

Result: **Tier 2** on 9,174 promoters. Every matching criterion meets Tier 1, and only coverage holds it at Tier 2.

**Checkpoint 3.** Change 1 is "cast fewer actors". Change 2 is "match on every visible trait", and it cannot cancel a bias the whole
crowd shares. Change 3 is "ask for a bit more than you need", measured and repeated until the leftover miss is tiny. The grades
prove less than they appear to, because we tuned on the graded traits.

---

## Part 8. What this tells us and what it does not

**Tells us.** On the values we measured, D v2 is within the Tier 2 limits for these promoters. The proposal says a difference is
attributed to the recipe only if D passes the ladder, and for this restricted set D now passes.

**Suggests (with weaker evidence).** D is much closer to the promoters than C on three-letter composition. A trinucleotide
regression gives 0.589 for D (0.693 for v1) and 0.877 for C on the same promoters. [Measured] See `figures/matching_progression.png`.

**Does not prove**
- **The grade is partly circular.** We balanced the same 96 values the classifier uses, like studying the exact exam questions. An
  AUROC of 0.495, below chance, is the sign. The trinucleotide score of 0.589 shows a residual difference beyond the 96 values.
- **Natural is not the same as non-regulatory.** [Proposal] Sampling away from start sites does not prove those regions lack
  regulatory activity.
- **The sensitivity test passes narrowly.** A set shifted by 0.20 SD in G and C is flagged (mean SMD 0.105 against 0.10, classifier
  bound 0.567 against 0.55). It was flagged on every criterion in v1 and on two of five here. [Measured]
- **Who is covered.** The 9,174 covered promoters have mean CpG count 12, against 56 for those left out. No CpG-island-rich
  promoter is covered, so conclusions apply to low-GC promoters only, and H2 (GC-rich against GC-poor) loses its Recipe D side for
  GC-rich promoters.
- **Review status.** Nicholas accepted v2 with the caveats understood. The supervisors have since been told. Their comment: why not just use Hadad's A and B negatives and compare with Recipe C (D20).

---

## Part 9. Where this stands for training

- **Data.** The C, D and fingerprint arrays in `data/processed/v2/` each hold the same 9,174 promoters (train 5,899, validation
  1,483, test 1,792). The CNN trains on them. Start the worker with `--arrays-dir data/processed/v2`.
- **The gate.** Feasibility check 2 needs pilot CNNs for real-versus-C and real-versus-D to each reach test AUROC of at least 0.80.
  That needs the final architecture, and the GPU servers have not been requested.
- **CPU preview.** [Measured] A tiny CNN (24k parameters, one seed) reached **0.92** on Recipe C and **0.63** on Recipe D v2. With
  the v2a partners it reached 0.67 and with the v1 partners 0.65, so the better matching did not cause the low D score. The tiny
  CNN overfits and is weak evidence about the final CNN. See `figures/pilot_auroc.png` and `docs/autonomous_decisions.md` A50.
- **Full-size CNN CPU pilot.** [Measured] The full-size CNN (the planned architecture, settings not frozen), about 8 times larger, reached **0.93** on Recipe C and **0.68** on Recipe D
  v2. It helps Recipe D only a little, and its validation score levels off while its training loss keeps falling. So the evidence
  leans toward the data and the task, not model size, though it is not proven (one seed, untuned settings).

---

## Part 10. The formal version (every symbol mapped back)

| Idea from the example | Formula | In words |
|---|---|---|
| Caliper box | \|value of window − value of promoter\| ≤ c × SD, for each of the 12 values | Every one of the 12 numbers must be within c spreads. c is 0.20 (Tier 1) or 0.35 (Tier 2). |
| Match order | sort promoters by number of candidates, fewest first | The scarce promoters choose first. |
| Nearest window | the free window inside the box with the smallest distance on the 96 standardized values | "Nearest" is straight-line distance over 96 numbers. |
| SMD | (mean of D − mean of promoters) / SD of promoters | The gap measured in spreads. |
| AUROC | chance that a random promoter outscores a random negative | The 8-of-9 count from Part 3. |
| Bias | b = mean over matched promoters in a quartile of (chosen window − promoter), per value | The average miss, "the arrows landed 1 short". |
| Correction | shift ← shift − gain × b, then new aim = promoter value + shift | Aim the opposite way, 3 times as hard. |
| Stop | largest \|b\| ≤ 0.05, or 12 rounds | Stop when the aim is good enough. |

---

## Part 11. Limitations and edge cases

- **Post hoc design.** v2 was designed after v1 failed on all splits, so it is a reported deviation and not a clean pre-specified result.
- **Circular grading.** Several grades test the optimizer, and only the trinucleotide check is independent.
- **Narrow population.** Under a third of all promoters (9,174 of 29,597) are covered.
- **Residual difference.** A CNN can still find differences beyond the 96 values.
- **Caliper units.** The G, C and CpG calipers are looser than the low-GC population's own spread, because the candidate pool was
  filtered with the all-promoter spread. Grading uses the population's own spread, so it would still catch a real mismatch.
- **Recipe C also leaves a trace.** Its 0.877 trinucleotide score is a property of shuffling, so the C-versus-D fingerprint test is
  expected to exceed chance whatever the matching quality.

---

## Part 12. What are the 96 values?

Each 601-letter window becomes a row of 96 numbers: 12 + 48 + 36.

**Tiny example.** Take a 12-letter sequence split into three zones of 4 letters: `ACGC | GTTA | CGGA`. Look at zone 1, `ACGC`.
- G fraction: 1 G in 4 letters, so 0.25. C fraction: 2 C in 4, so 0.50.
- CpG count: the pair "C then G" occurs once. Repeat fraction: the share of lowercase (soft-masked) letters, here 0.
- Which pairs occur: zone 1 holds 3 pairs, AC, CG and GC, so each pair's frequency is 1/3 and the other 13 pairs are 0.
- Then repeat the same measurements in thinner slices to see where along the sequence the GC-richness sits.

| Group | How it is counted | Count |
|---|---|---|
| **12 matched values** | 3 zones (letters 0–199, 200–400, 401–600), each with G fraction, C fraction, CpG count and repeat fraction: 4 × 3 | **12** |
| **48 zone dinucleotide frequencies** | 16 possible pairs (AA, AC, AG, AT, CA, CC, CG, CT, GA, GC, GG, GT, TA, TC, TG, TT) in each of 3 zones: 16 × 3 | **48** |
| **36 profile values** | 12 bins of 50 letters (letters 0–599), each with G fraction, C fraction and CpG count: 3 × 12 | **36** |

**Where each group is used.** The 12 define the caliper box. The 48 and 36 were audited but never matched in v1, and they are where
the CA gap (0.475) came from. All 96 are used in three places: the composition classifier is graded on them, v2 picks the nearest
twin on them, and the bias correction balanced them.

**Two caveats.** They are not 96 independent facts: the CpG count in a zone and the CG frequency in the same zone are the same
quantity at a different scale, and the 16 pair frequencies in a zone add up to 1. And they describe composition only. None of the 96
says which motifs appear, which is intentional, because the study wants the CNN to find motifs and the composition numbers are what
we remove as an easy shortcut.

---

**TL;DR.** Recipe D has to look like promoters in composition so the comparison with scrambled negatives is fair. Genome DNA away
from start sites is GC-poor, so v1 covered only 43% of promoters and failed, and loosening the distance rule adds under 4 points.
v2 studies the lowest-GC 40% (9,174 covered), picks twins on 96 values and cancels a shared bias, which reaches Tier 2. Part of that
grade is circular, the study now covers only low-GC promoters, and the 0.80 pilot gate is untested on the GPU.

**In simple words.** Imagine you want to test whether students learn differently from two kinds of practice questions. To make it
fair, the second set must be about as hard and as long as the first. Our real question set is full of very long, very hard
questions, and the textbook only has easy ones far from the hard chapters. So we narrowed the test to the easier half and picked
practice questions as close as possible to each real one. Then we noticed all our picks were slightly too easy in the same way, so we
aimed a bit harder to cancel it. It works well on the measures we tuned for, but because we tuned for them, we also check a measure
we did not tune for, and it still shows a small gap.
