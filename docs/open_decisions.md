# Decisions before Recipe D is built

Decided 2026-11-22 by Nicholas. Not yet reviewed by Jovanney or the supervisors.
Chapter VII of the proposal requires a written plan fixing these items before any
Recipe D results exist. This is that plan.

Fold the agreed values into `decision_rules.md` and tag `rules-frozen`.

---

## D1. Which matching protocol governs — AGREED: the proposal

`decision_rules.md` is rewritten to match proposal Chapter V C:

| | Value to implement |
|---|---|
| Features matched | G, C, CpG, repeat separately, full window + 3 zones (16 values) |
| Pairing | nearest neighbour on 12 standardized zone values |
| Caliper | 0.20 SD (Tier 1), 0.35 SD (Tier 2) |
| Acceptance | two-tier table: Tier 1 / Tier 2 / narrowed claim / rejected |
| SMD limit | <= 0.05 target, <= 0.10 fallback |
| KS limit | <= 0.04 target, <= 0.08 fallback |
| GC strata | quartiles, <= 0.10 target, <= 0.20 fallback, top decile reported separately |
| Dinucleotides | 64 values, <= 0.10 target, <= 0.20 fallback (audited, not matched) |
| Composition classifier | <= 0.52 target, <= 0.55 fallback |
| Coverage | >= 90% overall and >= 70% per GC quartile (Tier 1); >= 70% / >= 50% (Tier 2) |
| On failure | rebuild once at Tier 2, then narrow the claim or reject |

Matching order: promoters with the fewest candidates are matched first. No
candidate window is used twice.

---

## D2. TSS exclusion source — AGREED: EPDnew + GENCODE

Recipe D candidates must be at least 1,000 letters from any known TSS.

- EPDnew part uses the full 29,598-row BED, not the 29,597-row split file.
- GENCODE part uses transcript start sites from the current GENCODE human
  annotation, both strands.

Rationale: EPDnew carries roughly one curated promoter per gene and omits
alternative start sites. EPDnew-only exclusion leaves real but unannotated
promoters in the candidate pool, which would be sampled as negatives.

Fallback if the supervisors object to the extra data source: EPDnew only, with
the gap named as a limitation.

---

## D3. Split assignment — AGREED: inherit

Each Recipe D window takes the split of the promoter it was matched to. The
one-to-one pairing yields the 64/16/20 proportions automatically and keeps the
paired-drop rule coherent.

---

## D4. Candidate pool — AGREED: fixed non-overlapping tiling

hg38 cut into fixed, non-overlapping 601-letter pieces. About 4.6M candidates
before filtering. Deterministic, and the proposal's non-overlap requirement holds
by construction.

Drop candidates that contain N. Keep the soft-mask (lowercase) case.

Store only the 12 feature values per candidate, never the sequences (~220 MB).
Disk is at 99%, so this matters.

Escalation if a GC quartile is short of candidates: overlapping tiling at a
smaller stride with non-overlap enforced at selection time. Decided during the
pilot, not after seeing match quality.

---

## D5. Extended `check_matching.py` — AGREED: Nicholas writes it

Current code implements the draft rules. It needs: G and C separately, quartiles
instead of quintiles, 64 dinucleotide SMDs, KS 0.04/0.08, composition classifier
with 50-letter profile bins at 0.52/0.55, coverage criterion, and Tier 1 / Tier 2
verdicts.

Recipe C must be re-checked under the new limits once this lands.

---

## D6. Scope of the three unassigned items — AGREED, revisitable

- Jovanney: Tomtom-to-JASPAR-family mapping (it feeds his similarity matrix).
- Nicholas: CNN model and training script, fingerprint and label-shuffle controls.

Nicholas noted this can be readjusted later.

---

## D7. Pin `requirements.txt` — AGREED

Verified working on Python 3.11.14:

```
numpy==2.4.6
scipy==1.17.1
pandas==3.1.1
scikit-learn==1.9.1
pyfaidx==0.9.2.2
matplotlib==3.11.2
pytest==9.2.0
PyYAML==6.0.3
```

---

## D8. Fingerprint threshold wording — AGREED: write it before the freeze

`decision_rules.md` section 4 says a C-vs-D AUROC above 0.55 means "leftover
mismatch". A trinucleotide logistic regression already separates real promoters
from Recipe C at test AUROC 0.869, so the fingerprint CNNs are very likely to
exceed 0.55 on the shuffled-versus-natural difference alone.

What the report says when that happens is decided before the freeze, not after.

Two measurements separate shuffle artifact from real promoter signal:
1. Trinucleotide AUROC for real vs D (no shuffle involved, so the remainder is
   promoter signal).
2. Trinucleotide AUROC for non-promoter genome windows vs the same windows put
   through Recipe C (no promoters involved, so the result is pure artifact).

---

## D9. The one N window — AGREED

The BED has 29,598 rows; one window contains N and is dropped, leaving 29,597.
The two files serve different purposes and must not be swapped:

- **TSS exclusion zones:** all 29,598 BED rows. A dropped promoter is still a
  real TSS that negatives must stay away from.
- **Pairing and splits:** the 29,597 rows of `splits/human_split_v1.csv`.

The Recipe D code asserts both counts so they cannot be confused silently.

---

## D10 to D14. Agreed in conversation on 2026-11-22, written down here on 2026-11-23

Source: the session handoff. D15 and D16 were also agreed that day, but their content is not in the handoff
and is not recorded anywhere. Update 2026-11-28: Nicholas does not remember them, so they stay unrecorded.

- **D10.** Recipe C stays a two-letter shuffle. A three-letter variant is generated once as a side
  measurement (four-letter AUROC, surviving motifs), with no CNN training.
- **D11.** GENCODE v50 part of the exclusion uses every transcript biotype.
- **D12.** Only the 24 main chromosomes (chr1-22, X, Y) are tiled. They hold 96.23% of the bases, and the alt
  contigs have zero GENCODE annotation, so real promoters there could not be excluded.
- **D13.** Both strands contribute candidates. A window and its reverse complement are different candidates.
- **D14.** No part of a candidate window may lie within 1,000 letters of any TSS, which blocks window
  centres within 1,300 letters of a TSS.

---

## D17. Recipe D v2 amendment ("plan 1") — ACCEPTED by Nicholas on 2026-11-23

Agreed in conversation on 2026-11-23: keep Recipe D as natural windows more than 1,000 letters from a TSS, study only the
promoters with GC at or below the 40th percentile, and extend the matching (all 96 composition values, then a per-GC-quartile
bias correction). Nicholas said not to involve the supervisors for now.

Accepted by Nicholas on 2026-11-23 after reading the A46 caveat (the classifier grade tests the optimizer, AUROC 0.495, and only
the trinucleotide check, 0.589, is independent). He chose to accept v2 with that caveat understood.

Still open:
- **Supervisor review.** The change was designed after Recipe D v1 was graded, so it is deviation 10 in `docs/deviations.md`.
  The supervisors have since been told. Their comment: why not just use Hadad's A and B negatives and compare with Recipe C (D20).
- **Pilot gate.** CPU previews of feasibility check 2 are in A50 and A51. The real check still needs the GPU servers.

---

## D18. The held-out ISM set under Recipe D v2 — DECIDED 2026-11-28: all 1,792 test promoters

**Decision (Nicholas, 2026-11-28):** option 1, all 1,792 test promoters. `configs/config.yaml` still says 2000. It changes when code work resumes.
With 10 independent runs per recipe on the one fixed split (D21), the 1,792 test promoters are one common set for every run.

The proposal and `configs/config.yaml` (`explain.ism_num_test_promoters: 2000`) ask for ISM on the same 2,000 held-out promoters
in every run. Under Recipe D v2 the test split holds 1,792 promoters (320 of them TATA), and validation holds 1,483.

Options:
- **All 1,792 test promoters** (recommended). Still held out, about 3.0 million mutated sequences per model instead of 3.37
  million, and the config value changes from 2000 to 1792. Costs: 320 TATA promoters instead of 604 for the TATA check.
- **2,000 drawn from validation and test together** (3,275 available). Matches the 2,000 in the proposal, but validation
  promoters chose each run's best epoch, so they are not fully held out.
- **Keep 2,000 and say the test set is short.** Not possible without reusing promoters.

Needs Nicholas and Jovanney, because the importance-map correlation (Jovanney's statistics) compares runs on this set.

---

## D19. Recipe D under the 0.80 learning gate — SUPERSEDED by A67 and deviation 12 (2026-11-27)

**Outcome:** option 5 below happened: the gate was lowered to 0.75 after the result was known. The record is deviation 12. The text below is the history.

Recipe D v2 is built and passes the looser matching test (Tier 2) for 31% of promoters. It is **not accepted** for the study yet,
because feasibility check 2 requires models to reach test AUROC 0.80 on their own recipe, and the CPU previews gave 0.63 (small CNN) and
0.68 (full-size CNN) (A50, A51). Recipe C gave 0.92 and 0.93. The proposal's response to a failed check 2 is to reassess the dataset or
feasibility, and runs under 0.80 do not enter the explanation analysis.

Context from our measurements: Recipe C's score is partly a trace of scrambling (a trinucleotide regression separates real promoters from
Recipe C at 0.87, and separates genome windows from their own shuffle at 0.87 with no promoter involved), so the gap between 0.93 and 0.68
is not purely "learning promoters". This is an interpretation, not a proven result.

Options, in the order to try them:
1. **Learning curve on the CPU: done (A53).** Recipe D gains about 0.016 AUROC per doubling of the training data with the tiny CNN, so roughly 10
   more doublings would be needed to reach 0.80.
2. **The formal check 2 on the GPU servers** with tuned settings (learning rate, regularisation, epochs) and 3 seeds. This is the pre-agreed
   test. The CPU evidence (validation score levels off while training loss falls) suggests it may stay under 0.80.
3. **More training data for Recipe D** looks unlikely to be enough on its own (A53). It also changes the design (for example more than one
   match per promoter), so it needs the supervisors.
3b. **Other levers, all needing the supervisors:** a pretrained genomic model, which the proposal lists as an optional extension and which
   usually needs less data (not tested here); or a lower bar for Recipe D recorded as a deviation (see 5).
4. **If it stays under 0.80:** follow the proposal. Reassess feasibility, keep Recipe D models out of the explanation analysis, report the
   comparison as inconclusive or descriptive, and report the score gap itself as a finding.
5. **Do not lower the 0.80 gate after seeing the results.** A lower bar would be a post-hoc change and would need supervisor approval as a
   deviation.

Needs Nicholas, then the supervisors if option 3 or 4 is reached.

**Update after A55 and A56 (2026-11-23):** a position-aware CNN reaches about 0.79 on Recipe D (position-blind CNNs: 0.65 to 0.69), 0.012 under the bar.
Next, in order: (a) train the same position-aware model on Recipe C, which is needed for a fair comparison anyway; (b) check that the position signal is
not an unmatched composition leak (for example by running the composition classifier with position-aware features); (c) a deeper position-aware model
(about an hour per run on this CPU) to see whether extra depth captures longer-range structure; (d) only then the options that need the supervisors.

**Update after A54 (2026-11-23, Nicholas: do not lower 0.80, do not prefer "inconclusive", no GPU for now):** more negatives per promoter did not
rescue Recipe D (test AUROC 0.665 to 0.684), and a simple 5-mer logistic regression reaches 0.697, so every model type plateaus near 0.70. Next
candidates, in order:
- **A. Hard-negatives check (about 20 minutes, read-only).** Take the full-size Recipe D model, score the validation and test negatives, and see
  whether the negatives it scores as most promoter-like sit nearer to annotated start sites, or share other traits, than the rest. If so, the
  ceiling is partly hidden regulatory DNA among the negatives.
- **B. Cleaner natural negatives (a new method for D).** Also exclude candidate windows that overlap annotated regulatory elements, rematch, and
  check coverage and the learning score. Needs a public annotation download and is a change from the plan.
- **C. A pretrained genomic model for both recipes.** Recipe C is retrained too. It may break the 0.70 ceiling because it brings outside knowledge,
  but the pattern-finding stage would likely need the GPU computers.

**Update after A57 (2026-11-23, late): a decision for Nicholas, not yet taken.** The shallow position-aware CNN reaches 0.79 on Recipe D (0.95 to 0.96 on
Recipe C, same grid, no tuning). The signal sits at the start site: the two letters at positions 299 and 300 alone give test AUROC 0.800 from 16 numbers
(a logistic regression), and the pair CA is 38.6% of real promoters against 6.4% of negatives. Recipe C leaves that pair identical in promoter and negative
(score 0.500 there), so the two recipes differ in whether the start-site pair is a cue. The CNN trains on crops shifted by up to 20 letters (proposal
Ch. V D), which blurs exactly this cue, and is tested on the unshifted centre.
- This is consistent with known biology (outside knowledge: promoters often have a pyrimidine then A at the start site), so it is not read as a leak.
- It also means a "pass" at 0.80 could be reached by reading two letters. That would clear the number and miss what the gate is for, so it is not used.
- Open question for Nicholas, and probably the supervisors: judge the gate on the jittered CNN (0.79, as in the proposal), or also report a CNN trained
  without the shift as a disclosed deviation. Both numbers would be reported either way. The shallow-CNN controls finished (A57): one region 0.697, five regions 0.765,
seven regions 0.773. The CNN's gain comes from regions in general and not from the exact start-site pair, so the CNN (0.79) does not use the two-letter cue much.

**Update after A58 (2026-11-27, Nicholas): the shift question is decided, the gate is still not met.**
- The gate is judged on the shifted-crop region-pooling CNN (the proposal's +/-20 letter shift). A no-shift CNN is not run. Region pooling is deviation 11.
- The pilot gate counts the mean over seeds, with the ensemble reported as a labelled extra. `decision_rules.md` says "a run" and is silent on seeds in the pilot, so this is an
  interpretation to show the supervisors.
- Plan: freeze one configuration, 5-fold cross-validation, at most 4 more candidates chosen on validation, decision meeting when the budget is spent. Details in A58.
- Compute: Nicholas's Mac, CPU only. Priority: D first. Status stays OPEN: D is about 0.012 to 0.013 under 0.80.

---

## D20. Hadad's negatives as a baseline (suggested by the lecturer) — DECIDED 2026-11-28: all four arms kept

**Decision (Nicholas, 2026-11-28):** keep all four arms (C, D, HS, HF), as built in A68 and scored in A69. This is the largest of the four interpretations below. It is recorded as deviation 13,
because the proposal says Hadad's recipes are not retrained. The text below is the history.

**Facts checked on 2026-11-23.** The Hadad et al. Zenodo record (DOI 10.5281/zenodo.18188117, CC-BY-4.0, 377 MB) names two negative constructions:
"positive-promoter-shuffled" (shuffling the positive promoters while preserving nucleotide composition; file suffix `substitution`) and
"random-non-promoter-fragments" (randomly sampled non-promoter genome fragments; file suffix `genome`). The record mentions no matching of the
negatives to the positives. Which of the two is "Recipe A" and which "Recipe B" in our proposal is not stated there. The paper's own page could not
be read (HTTP 404), so its conclusions are known only from a search summary. The Hadad CSVs are not in this working copy.

**What Hadad's human negatives are, measured on their test files (`scripts/analysis_hadad_negatives.py`, 2026-11-23).**

| | Shuffled promoters (`substitution` files) | Random genome fragments (`genome` files) |
|---|---|---|
| GC, promoters against negatives (non-TATA) | 0.588 against 0.588 | 0.597 against 0.415 |
| GC, promoters against negatives (TATA) | 0.535 against 0.535 | 0.535 against 0.414 |
| CpG pairs per window, promoters against negatives (non-TATA) | 34.5 against 39.9 | 36.4 against 6.2 |
| GC alone, AUROC (non-TATA, TATA) | 0.500, 0.500 | 0.878, 0.792 |
| Letter counts equal to a promoter's | all (5,307 of 5,307) | not applicable |
| All 16 letter-pair counts equal to that promoter's | none (0 of 5,279 with a unique match) | not applicable |
| GC spread along the window (SD over 12 bins), promoters against negatives | 0.090 against 0.083 | 0.090 against 0.085 |

Reading:
- **Hadad's shuffle is the same family as Recipe C but less constrained.** It keeps the four letter counts of each promoter (so GC is identical)
  and nothing else we checked: letter-pair counts are not kept, CpG pairs come out about 5 to 6 higher than in the real promoters, and the GC
  profile along the window is slightly flatter. Recipe C keeps all 16 letter-pair counts, CpG included, inside each 100-letter block.
- **Hadad's genome fragments are the same family as Recipe D but not matched.** They average 41% GC and 6 CpG pairs against 53 to 60% GC and 23 to 36
  CpG pairs for the promoters, and GC alone separates them at 0.79 to 0.88. Recipe D is built so that GC alone gives 0.50.
- So a model trained against Hadad's fragments can score high by counting G and C, and one trained against Hadad's shuffle can use the CpG surplus.
  A difference between models trained on the two could come from those shortcuts and not from shuffled against natural.

**Prior work read in full on 2026-11-23 (corrects the table above where it says Hadad's shuffle is "less constrained" Recipe C).**
- **Hadad et al. 2026** (NAR Genomics and Bioinformatics 8(1), lqag025). *Positive-promoter-shuffled*: 8 of 25 subsequences of 24 letters of each promoter
  are shuffled, so about 68% of the sequence stays unchanged. This is a partial local shuffle, not a whole-promoter scramble like Recipe C.
  *Random-non-promoter-fragments*: a random position on the same chromosome treated as a start site, at least 600 letters from any positive or other
  negative (Recipe D uses 1,000). Neither set is matched on GC, CpG or repeats. Measured: AUC for four tokenizers over eight organisms, a DeLong test,
  position-wise SHAP on the top 100 positive test sequences, five training and validation splits (no random seeds). Finding: shuffled negatives give a
  SHAP peak about 90 letters downstream of the start that random fragments do not, and random fragments make the model lean on C and G tokens. They
  conclude the negative generation method "determines which features the model learns to rely on". Per-set AUC values are in figures not read.
- **Tourne et al. 2026** (Bioinformatics, btag048). Transcription-factor binding sites, not promoters. Five negative types: genomic sampling with gkmSVM
  ("similar length, GC-content, and repeat fraction"; a match for more than 78% of positives), shuffled, dinucleotide-shuffled, neighbour (101 to 200 letters
  away) and cell-line. Measured: AUROC only, over six chromosome splits. No motif or explanation analysis, no random seeds. Genomic matched negatives did best
  on a high-quality test; shuffled negatives scored above 94% on the standard test but about 63% on the high-quality one ("real against shuffled");
  dinucleotide-shuffled performed poorly.
- **TSProm (Surana et al.)**. Model A negatives: random genomic locations outside promoters. Model B: non-tissue-specific sites with "same GC content and
  repeats patterns", with no procedure or matching statistics given. Measured: F1, MCC and similar, attention-based motifs and SHAP. No seeds. F1 was higher
  for A (0.85 to 0.95) than for B (about 0.8).

**Novelty, stated honestly.** Both recipes are refinements of published ideas: dinucleotide shuffles and GC- and repeat-matched genomic negatives
(Tourne), partial shuffles and unmatched fragments (Hadad), GC- and repeat-matched negatives (TSProm). What none of the three does is hold both arms to
the same verified composition limits (96 values, pass or fail) and compare learned patterns across repeated runs against a run-to-run baseline. None
reports repeated seeds. Matching is not new, depth and verification are. A position-aware pooling finding is not claimed as new (position dependence is
already in Hadad's SHAP analysis); it is reported as a result.

**Interpretations of "baseline" to choose between before anything is trained** (Nicholas, 2026-11-23: it is about the score and performance, so interpretation 1):
1. **Difficulty baseline:** train our CNN on promoters against Hadad's random fragments and report the score next to Recipe C and D.
2. **Pipeline sensitivity check (positive control):** train on Hadad's two negative sets, which Hadad reports to differ, and require our pre-set
   "different" rule to fire. This fixes the limitation stated in the proposal.
3. **Replication baseline:** reproduce Hadad's reported performance with our CNN on the same promoters to show the setups are comparable.
4. **Extra arms in the main comparison:** run Hadad's shuffle against Recipe C and Hadad's random fragments against Recipe D, which separates the
   composition effect from the construction effect. The most work, and a bigger change from the plan.

**Recommendation:** 1 and 2 as small pre-specified add-ons (about 3 runs per negative set), not 3 or 4. Decide beforehand: which Hadad negative each
interpretation uses, our leak-aware split (Hadad's published split puts 1,912 promoters in more than one set), the number of runs, the success
criterion, and what we report if it fails. Adding them is a change from the plan (the proposal says A and B are not retrained), made at the lecturer's suggestion.

**Fallback if Recipe D stays under 0.80:** compare Recipe C with Hadad's random fragments and state plainly that the comparison is not composition
matched. It changes the research question and needs the lecturer's agreement.

---

## D21. Decisions from Nicholas's review of 2026-11-28

Source: his comments on `docs/project_review_2026-11-28_short.md` and his instructions that day.

- **Pilots that predict a failure (A20):** run them anyway when he is not there to supervise.
- **Paper style:** keep method details short, no over-explaining. This covers how misses on matching tests are described. The Hadad arms get one or two sentences ("we replicated Hadad's constructions").
- **Sliding-window candidate pool (deviation 6):** accepted. Open: whether it is a known method in past papers. No source for it is in the files. It needs a 2021-or-later source before the paper says so.
- **What improved D (A60, A63):** the only change counted for D is region pooling (deviation 11).
- **Reading rule of 0.02 between arms (A68):** Nicholas accepts it only if it comes from the proposal. It does not (checked 2026-11-28: the only 0.02 values in the proposal belong to the matching and equivalence-margin text, not to comparing arms). It is our own rule from A68. **Open:** keep it as a labelled own rule, or drop it.
- **Hadad arms:** no fixes. The goal is to recreate them as published (deviation 13).
- **Statistics:** follow the proposal, which says 10 CNNs per recipe with independent random seeds and the same training settings. Five folds times three seeds is not the statistical design.
  It was used for the learning gate only. Consequence: new training runs will be needed later, for every arm that enters the statistics. None are run now.
- **D18:** all 1,792 test promoters.
- **Supervisors and the 0.75 gate:** not told yet (deviation 12).
- **D15 and D16:** forgotten, stay unrecorded.
- **Crop shift of 20 letters:** keep. The proposal itself says random shifts of up to 20 bases from the centre, so this follows the proposal. It is already logged as a weakness.
- **Per-run results file for Jovanney (old step 4.3):** dropped for now.
- **Working rules:** new code is written as `.ipynb` notebooks that a human can run top to bottom. The repository stays lean: only files in active use (clean-up done 2026-11-28, deleted files are in git history, last commit `ee34663`).

### Second round, after the timeline (2026-11-28)
- **Dropping D:** not now. Only if the project is forced to.
- **Explanation stage:** still done, but leaning on the proposal's fallback (rank correlation of importance maps between runs), because motif matching did not work in the first trial.
- **Next step chosen:** train the 10 CNNs per recipe first (A70). It unlocks the explanation stage, which is the biggest risk, so it should be tested as early as possible.
- **Which network (later the same day):** the full-size CNN with 12-region pooling (option E), not the shallow `wide_12`. A shallow `wide_12` run was stopped after one finished run. Nicholas understands that region pooling is a method that can sit on different networks, and that full-size with region pooling was never trained before (the A51 pilot pooled over the whole window and gave D 0.683).
- **Research added to the list of possible work:** (1) a source for the sliding-window candidate pool, (2) whether the signal-map finding is new, (3) whether "train on one fake type, score on another" is new, and could be a pivot topic if it is. Searches started 2026-11-28, results in `docs/negative_methods_literature.md`.
- **0.02 reading rule:** kept for now.
- **Side check with a ready-made DNA model:** dropped.
- **Pipeline folder:** deleted (not used by the final method, not read by anyone, not needed to run the work by hand). Removed: `pipeline/`, `docker/`, `models/cnn.py`, `models/train.py`, `scripts/run_pipeline.py`, `scripts/train_cnn.py`, `docs/pipeline.md` and three test files. `models/data.py` stays because `scripts/dump_training_arrays.py` uses it. Feasibility check 5 (fault tolerance) is therefore not run, and the paper must say so.
- **The gate, 0.80 or 0.75 (still undecided):** it does not change the training, since every run is reported and none is filtered. It must be decided before the paper is written. Two facts matter for it. The proposal's rule that a run below the gate is not explained and its "at least 8 eligible runs per recipe" rule mean that, at 0.80, too few D runs may be eligible. And 0.75 has no source.

### Third round (2026-11-29)
- **One methodology everywhere (Nicholas overrides the 5-fold learning check):** the headline design is the fixed split with 10 independent `wide_12` runs per recipe. The learning check is those same 10 runs (D 0.7886, C 0.9574). The earlier 5-fold numbers (D 0.7927, and the Hadad arms C 0.960, HS 0.923, HF 0.905, D 0.793) stay in the logs as history and are not used in the paper's results. If the Hadad arms stay in the paper, they must be rerun in the same design (10 runs, fixed split).
- **Principle:** the proposal is a plan, not a contract. Pivots are fine, as long as the paper states plainly what was changed, when and why. The one thing still worth protecting is that the choices of the C-versus-D (H1) analysis are fixed before its result is computed.
- **The generator (Recipe E) is not dropped (2026-11-30, Nicholas):** "easy" is not a reason to reject a recipe, and a test of whether E behaves like C is descriptive, not a gate. Whether E stays is decided by the actual comparison with the other recipes (importance maps and agreement between networks), not by its score or by its transfer. 10 networks against E (order 5) are being trained for that (`notebooks/train_10_runs_generator.ipynb`, seeds 501 to 510). Still to fix before any comparison is computed: what would count for or against keeping E (my suggestion: judge E only on stability and interpretability, not on the direction of its differences, and label it an exploratory third arm if it is kept).
- **Fourth round (2026-12-02, Nicholas):**
  - **The gate:** state the 0.75 plainly in the paper, with the timing (the proposal said 0.80, D reached 0.789, 0.75 was set after seeing it). He says he has already discussed it with his lecturer. The lecturer's response is not recorded here.
  - **Model depth:** fine as it is. `wide_12` stays, and `deep_12` is not needed.
  - **The generator (Recipe E) is kept** as an idea and as a candidate third arm. No E network has been trained with saved weights yet (the 10-network notebook was stopped before any run finished).
  - **Commit allowed, push not:** the new notebooks and logs are committed locally. Nothing is pushed.
  - **Next:** the recipe-to-recipe run (the H1 test), after its analysis plan is fixed and the margin delta is looked at (see the handoff of 2026-12-02).
- **Fifth round (2026-12-02, Nicholas):** the margin delta is kept as the proposal wrote it. All three recipe pairs are compared, three comparisons in total (C with D, C with E, D with E). The written plan is `docs/h1_analysis_plan.md`, fixed before any between-recipe value is computed. Three points are my reading of his words and can be corrected: each comparison's delta comes from the within-recipe pairs of the two recipes it involves, the delta outcomes are also reported at 0.03 and 0.10, and C with D is the main test while the two comparisons with E are labelled exploratory.
- **Sixth round (2026-12-02): the recipe-to-recipe test is run (A84).** All three comparisons are `different` (C with D the main test, G +0.517, p 1.08e-05; C with E and D with E exploratory), at the rule's delta and at 0.03 and 0.10. Between-recipe agreement was lower than predicted (0.07 to 0.25). The result shows recipe-specific agreement, not that any recipe found promoter motifs. Open: the motif second look, the position controls, and whether the paper reports E as a third arm.
- **Seventh round (2026-12-04 to 2026-12-09, Nicholas):**
  - **Order of motif work:** controls for each recipe, then the other 27 real networks, then the 30-network family comparison, plan before result (A85, A86).
  - **Family table:** JASPAR's own family labels. Jovanney's mapping replaces it if he sends one.
  - **Position controls and strict-subset importance maps:** approved, "act like I am not here, make your own choices". Choices made by the AI: 857 promoters for the strict maps, a runtime swap of the letter encoder for N (A87, A88).
  - **The paper is not built yet.** He wants to give his overall read first.
  - **Still open:** whether Jovanney's family mapping replaces the JASPAR table. Whether Nicholas chose chain order 5 for E (the handoff says unknown, the artifact says he did). Whether the family CSV should be tracked in git (currently ignored). Whether to reword the cross-scoring text in U3. Whether the other two position-dependent analyses of the proposal are done (believed yes, not re-checked against the logs).
- **Asked, not yet decided:** whether the paper needs the Hadad recreation (only a citation may be enough if the study is C versus D), whether to run the strict D build (4,529 pairs) as a sensitivity check, whether to try a sequence generator as a third recipe, whether to retry the motif route with settings frozen before any C-versus-D look, and the gate wording.

---

## Settled earlier

- **Data:** hg38 (md5 `1c9dcadd…`), EPDnew BED, 7 Hadad CSVs downloaded and verified.
- **Python:** 3.11.14 with the versions above. `pytest tests -q` gives 29 passed.
- **Recipe C stays a two-letter shuffle.** A three-letter variant is generated
  once as a side measurement (four-letter AUROC, surviving motif counts), with no
  CNN training.
- **Pilot and freeze (proposal Ch. V C) is Nicholas's.** Yardstick from two random
  halves of the real promoters, candidate counts per GC quartile, and the
  sensitivity check against a set deliberately shifted by 0.20 SD.

---

# Audit: where the code departs from the proposal

Checked 2026-11-22 against the proposal text. No `docs/deviations.md` exists,
although `decision_rules.md` refers to it twice, so none of these were logged.

## Scope, not disagreement

`decision_rules.md` is headed "DRAFT v0, not frozen", all four matching
tolerances in `configs/config.yaml` are still `null`, and Recipe D was never
assigned to Jovanney. The simplifications below are a first draft covering the
part that existed (Recipe C), not a considered departure.

| Departure | Proposal | Code / draft rules | Verdict |
|---|---|---|---|
| G and C combined into one GC value | G and C matched separately (16 values) | `features.py` computes `gc` only | Draft scope. Must be fixed for D1: a G/C skew is invisible to a combined value. |
| GC strata | quartiles, top decile separate | `metrics.py` `N_BINS = 5` (quintiles) | Draft scope. Fix with D5. |
| Stratum limit | <= 0.10, doubled because strata are noisier | `check_matching.py` applies the overall 0.05 to stratum values too | Draft scope, and **stricter than the proposal**. Recipe C passed anyway (worst 0.0001); Recipe D would likely fail a limit the proposal never set. |
| KS limit | 0.04 target / 0.08 fallback | flat 0.05 | Draft scope. |
| Composition classifier | 0.52 target / 0.55 fallback | flat 0.55 | Draft encodes the fallback tier only. |
| Coverage criterion | >= 90% / >= 70% | absent | Correct omission: coverage is 100% by construction for Recipe C, and only meaningful for D. |
| Failure response | rebuild once at Tier 2, then narrow or reject | widen calipers 1.5x, at most twice | Draft scope. Replaced by D1. |

## Probable implementation slip

**Recipe C block boundaries.** This one is not scope, and it corrects what was
said earlier in the session.

- Proposal: blocks 1-100, 101-200, 201-300, **301-401, 402-501**, 502-601.
- Code `block_bounds(601, 100)`: `(0,100) (100,200) (200,300) (300,400)
  (400,500) (500,601)`, that is 1-100 … 301-400, 401-500, **501-601**.

The proposal's boundaries are not arbitrary. Zones are 1-200, 201-401, 402-601,
so the proposal's six blocks pair up into exactly three zones, which is what
makes its claim true that "pair counts in a zone can differ from the source only
at the one junction between its two blocks".

The code puts the leftover letter in the last block instead (a generic
"remainder goes last" rule), so the blocks no longer line up with the zones.
Zone 2 then spans two whole blocks plus one letter of a third, giving it two
internal junctions rather than one.

**Consequence is small.** The Eulerian shuffle preserves each block's first and
last letter and all letter counts within a block, so zone letter composition is
still exact. `recipe_c_report.json` confirms this: every zone GC difference is
0.0. Only the per-zone pair counts are slightly freer than the proposal states.

**Recommendation:** change `block_bounds` to match the proposal, regenerate
Recipe C, re-run Check 1. The shuffle is seeded per promoter, so regeneration is
deterministic and takes about two minutes. Alternatively correct the proposal
text, which is cheaper but weakens its stated guarantee. Either way, log it in
`docs/deviations.md`.

## Not deviations

Checked and consistent with the proposal: the Eulerian shuffle algorithm,
the 64/16/20 split with grouping of identical and overlapping windows, the
permutation count of 92,378 for 10 runs per recipe, the delta formula
(0.5 x within-recipe SD, clipped to [0.03, 0.10]), and the AUROC gate of 0.80
with at least 8 eligible runs per recipe.
