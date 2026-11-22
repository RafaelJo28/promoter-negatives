# Decision rules (v1, frozen by the git tag `rules-frozen`)

Everything below is fixed BEFORE any model results exist and before Recipe D is built for the validation
and test splits. The source is the proposal (Ch. V C, VII, VIII). Where this file and the proposal differ,
the difference is listed in docs/deviations.md. Changes after confirmatory results are known are logged there too.
Numeric limits are stored in configs/config.yaml and are copied into section 2 at the freeze.

## 1. Data and split
- Positives: 29,597 EPDnew 006 / hg38 windows (601 letters, TSS at index 300). The BED has 29,598 rows. One
  window contains N and is dropped. The 29,598 rows are used for TSS exclusion and the 29,597 for pairing.
- Split: splits/human_split_v1.csv (grouped by identical or overlapping windows, 64/16/20, seed 42). Used
  because the published Hadad split does not cover all promoters (docs/deviations.md).
- The test set is used only for the AUROC gate and for explanations. It is never used for tuning.
- Recipe C negative: one per promoter, same split as its source. Two-letter shuffle inside blocks (docs/deviations.md).
- Recipe D window: one per matched promoter, same split as its partner.

## 2. Matching (Recipes C and D versus real promoters)
Values. G, C and repeat as fractions, CpG as a count. Each is measured over the full window and over three
zones (letters 0-199, 200-400, 401-600). Those are 16 values. The 12 zone values are matched. The full-window
values are audited.

Recipe D candidates.
- hg38 main chromosomes only (chr1-22, X, Y). Windows start every 100 letters, both strands, soft-mask kept.
- A window is dropped if it contains any letter other than A, C, G, T or if its centre lies within 1,300 letters
  of any TSS. The TSS list is all 29,598 EPDnew rows plus every GENCODE v50 transcript start (all biotypes).
  That keeps every letter of the window more than 1,000 letters from a TSS.
- Candidates must lie within the Tier 2 caliper (0.35 SD) of at least one promoter on all 12 values on at least
  one strand. This only shrinks the pool to what selection can use.

Pairing.
- Nearest neighbour by Euclidean distance on the 12 values divided by the SD of that value among all real promoters.
- Caliper: every one of the 12 values within 0.20 SD (Tier 1) or 0.35 SD (Tier 2) of the promoter's value.
- Promoters with the fewest candidate windows choose first. No window is used twice. Chosen windows never overlap.
- Build order: Tier 1 first. If the result does not reach Tier 1, rebuild once at Tier 2. No third build.
- A promoter with no partner is removed from the positives, Recipe C and Recipe D alike. The composition of the
  covered and the removed promoters is reported, and conclusions apply to the covered range only.

Acceptance (|SMD| is the difference of means divided by the SD of the real promoters, within the stratum for strata).
Two Tier 1 limits were raised by the pilot yardstick (proposal rule): strata 0.10 to 0.11 and classifier 0.52 to 0.53.

| Criterion | Tier 1 | Tier 2 |
|---|---|---|
| Real vs D, \|SMD\|, G, C, CpG, repeat, full window and 3 zones (16 values) | <= 0.05 | <= 0.10 |
| C vs D, \|SMD\|, G, C, CpG, full window and 3 zones (12 values) | <= 0.05 | <= 0.10 |
| Real vs D, KS distance, same 16 values | <= 0.04 | <= 0.08 |
| Same 16 values inside each quartile of promoter GC (64 values) | <= 0.11 | <= 0.20 |
| Dinucleotide frequencies, 16 dinucleotides x full window and 3 zones (64 values) | <= 0.10 | <= 0.20 |
| Composition classifier, upper 95% bound of held-out AUROC | <= 0.53 | <= 0.55 |
| Promoter coverage | >= 90% overall and >= 70% in every GC quartile | >= 70% overall and >= 50% in every GC quartile |

Composition classifier. Logistic regression on 96 inputs (12 zone values, 48 zone dinucleotide frequencies, G,
C and CpG in twelve 50-letter bins). Fitted on the train split, scored on validation and test together. The upper
bound is the 97.5th percentile of 1,000 bootstrap resamples. It is graded for Recipe D and only reported for
Recipe C. Top-decile GC values are reported, not graded.

Ladder. Tier 1: every criterion meets Tier 1. Tier 2: every criterion meets Tier 2 and at least one misses Tier 1.
Narrowed claim: some values exceed Tier 2, but only dinucleotide values, CpG values or zone-level values, while
full-window G, C and repeat values, the classifier and coverage meet Tier 2. Rejected: anything else. After a
rejection, differences between C-trained and D-trained models are descriptive only.

Pilot (train split only, done before the freeze).
- Yardstick: the worst value of each statistic between two random halves of the train promoters, taken as the
  95th percentile over 200 halvings (20 for the classifier). A limit below it is raised to it, rounded up to 0.01.
- Candidate counts and a trial selection per GC quartile.
- Sensitivity: the first six criteria applied to a set whose G and C targets are shifted by 0.20 SD. The checks
  must flag it beyond Tier 2, otherwise they are made stricter before the freeze.
- The pilot never uses Recipe D results to set a limit.

No changes after the freeze: features, limits, calipers and the order of the tiers.

Pilot outcome (train split only, 18,942 promoters, recorded at the freeze).
- Yardstick, 95th percentile of the worst value between two random halves: mean SMD 0.045, KS 0.026, strata SMD 0.105,
  dinucleotide SMD 0.049, classifier upper bound 0.523. Only the strata and classifier Tier 1 limits sat below it.
- Trial selection, coverage of train promoters. Tier 1 caliper: overall 17.1%, Q1 52.7%, Q2 12.5%, Q3 3.2%, Q4 0.1%.
  Tier 2 caliper: overall 44.3%, Q1 88.6%, Q2 53.2%, Q3 28.5%, Q4 6.8%. The full build competes for the same windows
  with 50% more promoters, so its coverage cannot be higher.
- Sensitivity: the set shifted by 0.20 SD in G and C was flagged beyond Tier 2 on every criterion, so the checks were
  not made stricter.
- Consequence recorded before any Recipe D result exists: the pool reaches neither the Tier 1 nor the Tier 2 coverage
  minimum. The ladder in this file is applied as written.

## 3. Model gate
- A run is explained only if test AUROC >= 0.80.
- At least 8 eligible runs per recipe are required. If fewer, stop and consult supervisors. No hyperparameter
  changes after seeing test results.
- Architecture and training settings are frozen after the pilot (Check 2) and before the 20 main runs.
- Three-run stability pilot (Check 4) on one recipe: explanation agreement among the three runs must exceed
  their agreement with the label-shuffled null model.

## 4. Fingerprint test (C vs D, 10 runs, not explained)
- Prespecified criterion: mean test AUROC > 0.55 counts as "above chance". At or below 0.55: no reliable signal.
- Above chance means the two negative sets differ in sequence structure. It does not by itself mean a composition
  mismatch, because shuffling leaves a trace of its own: a trinucleotide logistic regression separates real
  promoters from Recipe C at AUROC 0.866 (Check 1 report).
- Whenever the criterion is met, the report states, side by side: the fingerprint AUROC, the trinucleotide
  logistic-regression AUROC for C vs D, the same regression for real promoters vs D, and the shuffle-artifact
  control (genome windows versus the same windows put through Recipe C, no promoters involved). Rare 8-letter
  word frequencies are then inspected, as the proposal states.
- The result is reported as a limitation on reading the C-versus-D contrast as the effect of negative-set
  selection alone. It does not change the primary decision rule.

## 5. Primary decision
- Metric: Jaccard of motif-family sets.
  G = mean within-recipe agreement - mean between-recipe agreement.
- Different: one-sided exact permutation p < 0.05 (all 92,378 splits) AND the 95% bootstrap CI (over runs) of G
  has lower end > 0. Attributed to the recipe only if Recipe D is not Rejected in section 2.
- Same: 90% bootstrap CI of G lies inside +/- delta.
- Both Different and Same hold: report "different but within the margin". Neither holds: inconclusive.
- delta = 0.5 x SD of within-recipe pairwise Jaccard (the 90 C-C and D-D pairs), limited to [0.03, 0.10].
  delta is computed and committed BEFORE any between-recipe agreement is computed.
- Secondary (Spearman of ISM maps): same construction, supporting evidence only.

## 6. Exploratory
- H2 (GC-stratified effect) and H3 (Transformer) are exploratory. No multiplicity correction is applied.

## 7. Infrastructure rules (proposal Ch. VII and VIII E)
- A job stopped by the infrastructure is run again with the same seed and settings, never a new seed, at most
  three attempts.
- A run that finishes training below the 0.80 gate is reported as failed and never run again.
- The two served runs are chosen by the median rule: among runs of a recipe that pass the gate, the run whose
  test AUROC is closest to the median of those runs, ties broken by the lower seed.
- All reported ISM and motif results come from the batch pipeline on the same 2,000 held-out promoters.
  Service requests are exploratory and are never stored as results.
- Attempts, resumes and failures of every run are reported with the results.
