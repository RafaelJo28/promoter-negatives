# Decisions made during the uninterrupted run

Started 2026-11-23 on Nicholas's instruction: work through the plan without
stopping, log every judgment call, review and change them afterwards.

Rules for this file: one entry per decision, written when it is made. Each entry
says what was decided, what else was possible, why, and what changing it costs.
"Cost to change" is rerun time unless stated otherwise.

## Standing limits of this run

| # | Limit | Why |
|---|---|---|
| L1 | Nothing is pushed to `origin`, and the `rules-frozen` tag stays local | Pushing publishes to Jovanney's repo. Local commits and a local tag can be undone with `git reset` and `git tag -d`. |
| L2 | GPU steps are not attempted (2.3, 3.2, 3.3, 3.5, 4.1, 5.4) | They need the lecturer's servers, and Nicholas set the scope boundary at "before GPU access". |

## Progress

| Step | State |
|---|---|
| 1.1 TSS exclusions | done |
| 1.2 Candidate pool | done (two pools, see A4) |
| 1.3 Extended check, Recipe C re-checked | done, Recipe C = Tier 1 |
| 1.4 Pilot | done: coverage too low, see A20 |
| 1.5 Freeze | done locally (commit and tag `rules-frozen`, not pushed) |
| 1.6 Recipe D selection | done: Tier 1 build 5,015 promoters, Tier 2 rebuild 12,754 |
| 1.7 Check 1 on Recipe D | done: both builds Rejected (A34) |
| 1.8 Coverage fallout | described, nothing regenerated (A35) |
| 1.9 Recipe D amendment v2 (Nicholas's "plan 1") | done: **Tier 2** on 9,174 promoters with GC <= 0.594, matching criteria Tier 1, coverage Tier 2 (A42 to A49, deviation 10). v1 stays Rejected |
| 2.1, 2.2 explanation pipeline, CPU | ran end to end, **feasibility check 3 NOT met** (A38) |
| 3.1 CNN and training script | done, tested |
| 5.1 to 5.3 queue, monitoring, service | done, tested on CPU, not on GPU servers |
| 3.2 Pilot, CPU previews | tiny CNN: C 0.921, D v2 0.631 (A50). full-size CNN: C 0.933, D v2 0.683, against the 0.80 gate (A51). Not the formal check |
| 3.2 (real CNN), 3.3, 3.5, 4.1, 5.4 | not attempted (GPU, L2). 3.4 cannot happen before 3.2 and 3.3 |
| 4.2 MoDISco and Tomtom per run | code exists from Phase 2 (`explain/motif_discovery.py`), not wired as a queue stage |
| 4.3 JSON per run for Jovanney | not done: the agreed format is not in the repo and the family mapping is Jovanney's (D6) |
| 6 Write-up | first draft of the Recipe D, controls, ethics and limits sections, two figures. Release and later sections wait for results |
| Container rehearsal (dry run of check 5, CPU, synthetic data) | see A41 |

## Decisions

### A1. Interval logic lives in `recipes/`, with a test file (step 1.1)
Plan listed one script. Added `recipes/tss_exclusions.py` and
`tests/test_tss_exclusions.py` so the merge logic is unit tested. Cost to change: delete two files.

### A2. Pool tiling details (step 1.2)
Tiles start at index 0 of each of the 24 main chromosomes and the leftover tail is dropped.
A window with any non-ACGT letter is dropped, not only N (hg38 has no other letters, so same result).
Alternative: random offset per chromosome. Rejected: not reproducible by inspection, no benefit.

### A3. The pool stores 12 counts per window, never sequences (step 1.2)
Reverse strand is derived: G and C swap, zones 1 and 3 swap, CpG and repeat counts mirror. Proven by a unit
test against the real reverse complement. Saves about 15 GB of disk. Cost to change: none needed.

### A4. The first pool was too small, so a dense pool was added (step 1.2, pilot finding)
Non-overlapping tiling (4,330,455 windows) gives almost no partners: at the 0.20 SD caliper only 10.6% of
promoters have even one candidate, 0.0% in the top GC quartile. At 0.35 SD it is 33.7% and 2.5%. Cause: the
genome has few windows as GC- and CpG-rich as promoters and more than 1,000 letters from any TSS.
Decision (the escalation D4 already allowed): overlapping windows every 100 letters, kept only if some real
promoter is within 0.35 SD on all 12 values on at least one strand. Result 4,866,902 windows.
Why 100: finer strides give nearly identical windows inside one GC-rich region, and selection forbids
overlaps, so I expected the gain to be small (an expectation, not measured). Why the filter: an unfiltered stride-100 pool is 31 M windows and its
KD-trees would not fit in 8 GB.
Alternative not taken: stride 20 (about 5 times the windows, memory too high without a smarter index).
Cost to change: 4 minutes to rebuild at another stride.

### A5. Standardizing SD comes from all 29,597 real promoters (steps 1.2, 1.4, 1.6)
Used for the pool filter, the pilot (train only) and the final build, so all three agree. It uses no labels
and no negatives. Alternative: train-only SD in the pilot. Rejected: pilot and final would differ slightly.

### A6. Differences are standardized by the real-promoter SD (step 1.3)
This is what proposal Ch. VI D defines. The old code used a pooled SD of both sets. Numbers change slightly.
Inside a GC quartile the SD is the real promoters' SD within that quartile.

### A7. GC strata (step 1.3)
Quartile edges come from all 29,597 real promoters. Negatives are placed in a quartile by their own GC, not by
their partner's. Top decile is reported separately and not graded.

### A8. Dinucleotides (step 1.3)
Frequency = count divided by the pairs in that region. Zone values count only pairs inside the zone. The full
window uses all 600 pairs.

### A9. Composition classifier (step 1.3)
96 inputs: 12 zone values, 48 zone dinucleotide frequencies, 36 profile values (G, C, CpG in 12 bins of exactly
50 letters, letter index 600 unused, CpG pairs counted inside a bin only). Logistic regression, fitted on the
train split, scored on val and test together. The upper bound is the 97.5th percentile of 1,000 bootstrap
resamples. Alternatives: test only (smaller sample, wider interval), DeLong interval.

### A10. The composition classifier is graded for Recipe D only (step 1.3)
The proposal says the same classifier on Recipe C "is reported for comparison". Graded on C it would
reject C (AUROC 0.586, upper bound 0.594, because 100-letter block shuffling destroys 50-letter structure).
Result for C is reported, not graded.

### A11. How "Narrowed claim" is decided (step 1.3)
A miss beyond Tier 2 may narrow the claim only if it is a dinucleotide value, a CpG value or a zone-level
value. A miss on full-window G, C or repeat (mean, KS or strata), on the classifier, or on coverage is a
rejection. The proposal text is ambiguous about strata and C-versus-D values, so I applied the same rule.

### A12. C versus D criterion (step 1.3)
|mean(D) minus mean(C)| divided by the real-promoter SD, for G, C and CpG over the full window and zones.
C is restricted to the promoters that have a Recipe D partner.

### A13. Limits are in `configs/config.yaml` (step 1.3)
Proposal values, under `matching.limits` and `matching.caliper_sd`. The pilot may raise some at the freeze.
The four old `tolerance_*` nulls were left in place until the freeze step.

### A14. Recipe C re-check (step 1.3)
Verdict Tier 1: worst SMD 0.0000, worst KS 0.0000, coverage 100%. Trinucleotide regression 0.8659, the
handoff recorded 0.869. Same function and same data, so the cause of the 0.003 gap is not known. Not material.

### A15. Selection rules (step 1.4 code)
Nearest = smallest Euclidean distance among windows inside the caliper box on all 12 values. Promoters are
ordered by candidate count before any window is taken, ties by file order. Both strands count. A taken window
blocks every window that overlaps it on that chromosome. Cost to change: edit one function.

### A16. Yardstick method (step 1.4)
200 random halvings of the train promoters (whole GC-similar groups stay together), 20 of them for the
classifier. Per criterion: the worst value in each halving, then its 95th percentile. A limit below that is
raised to it, rounded up to 0.01, in both tiers. The C-versus-D limit uses the mean-difference yardstick.
Alternative: the median, which is less conservative.

### A17. Pilot classifier needs held-out data inside train (step 1.4)
Train promoters are relabelled 70/15/15 into pseudo train/val/test by group.

### A18. Sensitivity set (step 1.4)
G and C targets shifted by minus 0.20 SD on all six zone G and C values, selected at the Tier 1 caliper.
Minus, because the pool is GC-poor and a plus shift would barely find any windows.

### A19. `recipes/metrics.py` left as is
`compare_features`, `feature_table` and the draft thresholds are now unused by the check script. Not removed,
to keep the blast radius small. Cost to change: delete about 60 lines and fix `tests/test_metrics.py`.

### A20. The pilot shows Recipe D cannot reach the coverage minimum, and I froze anyway (steps 1.4, 1.5)
Trial selection on train promoters: Tier 1 caliper 17.1% overall (Q4 0.1%), Tier 2 caliper 44.3% overall (Q3 28.5%,
Q4 6.8%). Needed: 70% overall and 50% per quartile at Tier 2. The full build has more promoters competing for the same
windows, so it cannot do better. Under the proposal ladder this ends as "Rejected".
Why I froze instead of stopping: the instruction was to keep going, the tag is local and can be deleted with
`git tag -d rules-frozen`, and any way out is a scientific choice that belongs to Nicholas (list in the final summary).
Alternatives I did not take: relax the 1,000-letter TSS distance, use EPDnew-only exclusion (the D2 fallback), reuse
windows, match fewer values, or drop the GC-rich promoters from the study. Each changes the research question.

### A21. Config at the freeze
Removed the four `tolerance_*` nulls (replaced by `caliper_sd`). Filled `stats.fingerprint_auroc_threshold` with 0.55
and replaced the `delta_equivalence_margin` null by the procedure (`delta_factor` 0.5, `delta_min` 0.03, `delta_max`
0.10), because the margin itself is computed from run results. `paths.hadad_split` stays null on purpose. Added
`gencode_gtf`, `candidate_stride`, `candidate_box_caliper_sd`, and the scripts now read them.

### A22. Two Tier 1 limits raised by the yardstick (step 1.5)
Strata 0.10 to 0.11 and classifier 0.52 to 0.53, by the proposal's own rule (95th percentile of the worst value between
random halves, rounded up to 0.01). Alternative: median instead of the 95th percentile, which would raise nothing.

### A23. Wording of the fingerprint rule (step 1.5, decision D8)
My wording is in `decision_rules.md` section 4: threshold stays 0.55, and a result above it is reported next to the
trinucleotide regression for C vs D, real vs D, and the shuffle-artifact control, as a limitation on reading the
contrast and not as a composition mismatch. Alternatives: keep the draft wording "leftover mismatch", or set a higher
threshold. Cost to change: edit one section, only before the tag is pushed or any fingerprint run exists.

### A24. D10 to D14 written into `docs/open_decisions.md`
Copied from the handoff. D15 and D16 are missing from the handoff and are not recorded.

### A25. README ownership lines filled in from D6
Recipe C and stats: Jovanney. Recipe D, models, explain runs: Nicholas. Tomtom-to-family mapping: Jovanney. D6 is marked
revisitable, so this is a one-line edit if the split changes.

### A26. Full-run CNN architecture (step 3.1)
Three convolution blocks (64, 128, 128 channels, kernels 15, 9, 7) with batch norm and ReLU, max pooling of 4 after
the first two, then global max and mean over positions, dropout 0.3 and one logit. About 150k parameters. The proposal
fixes no architecture, only the crops (561 letters, random shifts up to 20, fixed centre crop at evaluation).
Alternatives: a DeepSTARR-style or a dilated network, more depth. Cost to change: edit `models/cnn.py`, before the
Phase 3 pilot only, because the architecture freezes at step 3.4.

### A27. Training protocol (step 3.1)
Adam, learning rate 1e-3, weight decay 1e-4, batch 256, at most 30 epochs, stop after 5 epochs without a better
validation AUROC, keep the best epoch, score the test split once at the end. No reverse-complement augmentation, so
strand-specific signals such as the TATA box position stay learnable (same reasoning as Phase 2). The label-shuffled null
model shuffles training labels only and follows the identical protocol.

### A28. Checkpoints, marker file and resume (steps 3.1, 5.1)
A checkpoint after every epoch holds weights, optimizer, best weights, progress and the numpy and torch random-number
states. The marker file lists SHA-256 checksums of `model.pt` and `result.json` and is written last, atomically. A test
shows that an interrupted CPU run, resumed from its checkpoint, reproduces the loss and validation AUROC of an
uninterrupted run exactly. GPU runs can differ slightly, as the proposal already says.

### A29. Job queue is one SQLite file (step 5.1)
No Redis or Celery: nothing to install on the school servers and the queue survives a restart. Rules from the
proposal: Recipe C and D jobs alternate in the queue (fingerprint and null jobs follow), 30 minutes without a heartbeat
returns a job to the queue, three attempts at most, only the first attempt to finish counts. Limit: SQLite on a
network share can lock badly, so every worker must reach the file through the same host. If the three servers share
no storage, the queue file must live on one server and workers on the others cannot reach it. Cost to change: swap
`pipeline/jobqueue.py` for an HTTP queue.

### A30. Monitoring is text plus a small web page (step 5.2)
Job rows already carry every field the proposal lists. GPU use and memory come from `nvidia-smi` when present, free disk
from the operating system, sampled by `run_pipeline.py sample` (to be run from a timer). The status page is the standard
library HTTP server, not a framework.

### A31. Model service (step 5.3)
Standard library HTTP server, no web framework. `/score` takes 601 letters of A, C, G, T (lowercase accepted, anything else
is a 400) and returns, for the Recipe C and D served runs, the promoter probability, the logit and 561 ISM values.
ISM is the signed mean decrease of the logit, the same definition as the Phase 2 batch code. If the preferred device
fails with a runtime error, the same computation runs on the CPU. Served runs follow the median rule. Tested: the ISM matches
a one-position-at-a-time loop, bad input is rejected, ties go to the lower seed.

### A32. Containers are written but not run on a GPU server (steps 5.1, 5.2)
`docker/Dockerfile`, `docker/requirements-container.txt` and `docker/compose.yml`: one image for worker, status page and
service, restart policy `unless-stopped`, a health check on the service. The GPU block is commented out and the image
pins the CPU torch wheel. Nothing here was tested on the school servers.

### A33. `pytest` installed into `.venv-explain` (for the torch tests)
Version 9.2.0, the same as Phase 1. The torch tests (`tests/test_cnn_training.py`, `tests/test_service.py`) skip
themselves in `.venv` and run with `.venv-explain/bin/python -m pytest`.

### A34. Recipe D result: both builds are Rejected by the proposal ladder (step 1.7)
Tier 1 build, 5,015 of 29,597 promoters covered (16.9%). Tier 2 rebuild, 12,754 covered (43.1%: Q1 88.6%, Q2 52.3%, Q3 26.1%,
Q4 6.0%). In the Tier 2 build the matched values are fine (worst mean SMD 0.057, worst KS 0.028, strata at Tier 1), but
dinucleotide SMD reaches 0.475 (limit 0.20), the composition classifier upper bound is 0.703 (limit 0.55) and coverage
misses Tier 2. No third build, as the rule says. `recipe_d_v1.csv` and `check1_D.json` are copies of the Tier 2 files.
Why no decision from me: the ladder gives the verdict, and every remedy changes the research question (see A20).

### A35. Coverage fallout: describe, do not regenerate (step 1.8)
`scripts/coverage_fallout.py` reports who is covered. Recipe C and `splits/human_split_v1.csv` were not touched, because the
rule "an uncovered promoter leaves positives, C and D alike" would cut the study to the 12,754 low-GC promoters of a
build that was rejected anyway. `docs/note_for_jovanney.md` is drafted and not sent. Cost to change: regenerate C and the
split on the covered set, about 10 minutes, after Nicholas decides.

### A36. Tiny strata give meaningless values
At Tier 1, GC quartile 4 holds 7 covered promoters, so its repeat SMD is infinite (zero SD). I added no minimum-size
rule, because coverage already rejects those builds. Worth adding if a build ever reaches that point.

### A37. Side controls use Recipe D windows (step "two cheap controls")
The shuffle-artifact control shuffles the Tier 2 Recipe D windows, not random genome windows. They are the genome windows
closest to promoter composition, so the control answers the question that matters for the C-versus-D fingerprint.
Motif survival is the share of windows with an exact consensus word (TATAAA, GGGCGG, CCAAT, CACGTG, TGACGTCA, CCGGAA,
GCGCATGCGC, AAGATGGCG) on either strand. That list is my choice, not JASPAR-derived.

### A38. Phase 2 outcome: the explanation pipeline runs, but check 3 is not met (steps 2.1, 2.2)
Run by a forked session, details in `docs/autonomous_decisions_phase2.md` (P1 to P13). A tiny CNN separates real promoters
from Recipe C at test AUROC 0.968, and the label-shuffled null model sits at 0.478. ISM, MoDISco and Tomtom run end to end.
Under the TBP criterion fixed before looking (top 3 hit, q at most 0.1, median position -40 to -20, at least half the
seqlets from TATA promoters), TBP was not recovered: best rank 215 of 1,019 at q 1.0. The null model gave more patterns
than the real one (26 against 11) and its Tomtom hits were just as significant, so pattern count and q-value do not
separate real from null. ISM scale does (mean |score| 0.121 against 0.035).
Five post-hoc variants were run and are labelled exploratory. The closest, TATA promoters only with a shorter seqlet
window and looser FDR, put TBP at rank 13, q 0.218, median position -20.0. It does not count as a pass.
Probable causes: a weak TATA response in a tiny CNN (TATAAA written at -30 moves the logit by only +0.17), a TATA label
that is not a clean motif label (116 of 604 TATA promoters hold a strict TATAWAW at -50 to -15), and half the ISM set.
Proposal response to a failed check 3 (Ch. VII): report the explanation limits and, if justified, rely on the secondary
map-correlation analysis. I did not tune further, because every extra variant after a fail weakens the check.
Not tried: a larger or longer-trained network, the full 2,000 promoters, ISM on promoters with a strict TATA match.

### A39. Phase 2 files committed with the rest
The fork's code, log and `requirements-explain.txt` are committed as they stand. `requirements-explain.txt` does not list
`pytest` 9.2.0, which I added to `.venv-explain` afterwards (A33).

### A40. What would rescue Recipe D? A read-only check, nothing changed (decision support for Nicholas)
`scripts/analysis_exclusion_counterfactual.py` rebuilds the pool under a weaker TSS rule and runs the same greedy selection on
all 29,597 promoters. Coverage by GC quartile (Q1 / Q2 / Q3 / Q4):

| TSS rule | Tier 1 caliper, overall | Tier 2 caliper, overall |
|---|---|---|
| Current: EPDnew + GENCODE, 1,000 letters | 16.9% (52.6 / 12.2 / 3.2 / 0.1) | 43.1% (88.6 / 52.3 / 26.1 / 6.0) |
| EPDnew only (the D2 fallback) | 18.4% (54.5 / 14.5 / 4.6 / 0.4) | 51.4% (90.1 / 61.4 / 40.0 / 14.7) |
| EPDnew + GENCODE, 500 letters (added 2026-11-23 at Nicholas's request) | 17.4% (53.2 / 12.9 / 3.6 / 0.1) | 45.2% (89.1 / 55.0 / 29.7 / 7.7) |
| EPDnew + GENCODE, 300 letters (the smallest value that keeps a window off the promoter's own TSS +/- 300) | 17.5% (53.4 / 13.2 / 3.7 / 0.2) | 46.7% (89.4 / 56.5 / 32.2 / 9.2) |
| No exclusion at all (a ceiling, not a valid rule) | 32.5% (63.6 / 29.7 / 20.8 / 16.1) | 72.4% (94.0 / 78.5 / 67.5 / 50.1) |

Lowering the distance from 1,000 to 300 letters adds 3.6 points of Tier 2 coverage and 3.2 points in the top quartile. The
jump to 72.4% appears only when windows that overlap the promoters themselves are allowed. Run with
`analysis_exclusion_counterfactual.py radius:<letters>` (about 3.5 minutes per value). Coverage only, no dinucleotide or
classifier check was run on these builds.

Reading: the TSS rule is not the main cause. Dropping GENCODE helps a little. Only removing the exclusion entirely, which lets
real promoters in as "negatives", reaches the Tier 2 coverage minimum (72.4% overall, Q4 50.1%), and Tier 1 stays out of reach
(32.5%). Coverage is also not the only failure: in the covered set the dinucleotide and composition-classifier criteria fail
too (A34), and those would not improve by covering more promoters.

### A41. Container rehearsal on this Mac (dry run of feasibility check 5, CPU, synthetic data)
`docker/rehearse_fault_tolerance.sh` passed end to end. It is a rehearsal, not the check: the check needs the school servers
and real runs.
- A worker container was killed after epoch 2 of a run. After the stalled job was requeued, a second worker resumed it from its
  checkpoint with the same seed (1 resume, valid marker file, 2 attempts recorded).
- The service container loaded both served runs (median rule), answered a 601-letter request with both ISM maps in 0.9 to 1.4 s on
  the CPU, and rejected a 4-letter sequence with HTTP 400.
- Finding for the check's wording: with `restart: unless-stopped`, a container stopped by hand (`docker stop`, `docker kill`) is
  NOT restarted, only a crash is. Killing the service process inside the container (restart count 1, healthy again within 5 s)
  confirmed the policy works. The proposal says "stop the service container and confirm that it restarts", which a plain stop
  would fail, so the check should simulate a crash or restart the server.
- Setup trouble, no effect on the result: the first three image builds failed on slow package downloads (`pip` read timeouts
  over about 24 minutes), so the Dockerfile now sets `--default-timeout=120 --retries 10`. The Docker VM has 4 GB of memory.
- Added `init: true` to the compose services. The worker container was killed with `docker kill`, so the 30-minute stall rule
  was bypassed by calling the requeue directly.

## Recipe D amendment v2 (Nicholas approved "plan 1" on 2026-11-23: keep D natural, restrict the promoters, extend the matching)
Everything below is a departure from the frozen protocol made after Recipe D v1 was graded, so it is a deviation
(`docs/deviations.md` entry 10). The acceptance limits, both calipers and the 1,000-letter TSS rule are unchanged. v1 files
(`recipe_d_v1.csv`, `check1_D*.json`) are untouched. Nicholas said not to involve the supervisors for now, so none of this has
had supervisor review.

### A42. Gate: restricting to low-GC promoters alone does not fix the composition classifier (`scripts/analysis_gate_by_gc.py`)
The proposal's composition classifier on the v1 Tier 2 pairs, fitted inside each GC quartile of the covered promoters:

| Subset | Pairs | AUROC (upper 95%) | Worst dinucleotide \|SMD\| | Worst matched value \|SMD\| |
|---|---|---|---|---|
| Q1 (lowest GC) | 6,514 | 0.680 (0.695) | 0.370 CA | 0.092 |
| Q2 | 3,865 | 0.726 (0.744) | 0.545 CA | 0.086 |
| Q3 | 1,930 | 0.751 (0.775) | 0.701 CA | 0.089 |
| Q4 | 445 | 0.744 (0.792) | 0.942 CA | 0.071 |
| Q1 + Q2 | 10,379 | 0.687 (0.698) | 0.441 CA | 0.073 |
| All covered | 12,754 | 0.693 (0.703) | 0.475 CA | 0.056 |

The 12 matched values are fine at every level. The mismatch is in the audited values (CA, and the 50-letter profiles) and it
exists at every GC level, so restricting the population is necessary for coverage but not enough for the classifier. That is
why the matching was extended (A45, A46).

### A43. Population: promoters with GC at or below the 40th percentile (GC <= 0.594, 11,906 of 29,597)
Rule, fixed from coverage only and before any v2 classifier result: take the largest 5-percentile cutoff at which the frozen
12-value rule at the Tier 2 caliper, run on that population alone, clears every Tier 2 coverage floor (70% overall, 50% in each
of the population's own four GC quartiles) with at least 5 points of margin, because extended matching changes the greedy order.

| Cutoff | Promoters | Tier 2 coverage overall | By own quartile |
|---|---|---|---|
| p40 (0.594) | 11,906 | 77.1% | 97.8 / 87.8 / 67.4 / 55.6 |
| p45 (0.609) | 13,370 | 73.7% | 97.6 / 84.2 / 63.1 / 50.9 (margin 0.9, fails the margin rule) |
| p50 (0.624) | 14,883 | 70.5% | 97.2 / 80.1 / 59.4 / 46.2 (fails the floor) |
| p60 (0.652) | 17,915 | 64.4% | 96.2 / 72.3 / 52.1 / 37.8 |
| p70 (0.681) | 20,807 | 58.8% | 94.4 / 66.6 / 46.2 / 29.1 |

Alternatives: p45 with no margin, or p30 to p35 for safer coverage and a narrower claim. The "5 points" and the 5-percentile grid
are mine. Cost to change: edit `population.gc_percentile_max` in `configs/config_v2.yaml`, rebuild (about 20 minutes).
What it costs the study: claims apply to the lower-GC 40% of EPDnew promoters, and H2 (GC-rich against GC-poor) has no
Recipe D side for GC-rich promoters. The quartiles Q1 to Q4 in every v2 report are quartiles inside this population.

### A44. Calipers stay in all-promoter SD units
The pool was filtered with the SD among all 29,597 promoters. In the low-GC population the SD of repeat fraction is 1.26 to
1.31 times larger, so a caliper in the population's own SD would reach windows the pool had dropped. `make_recipe_d_v2.py`
therefore uses the pool's scale, as v1 did. For G, C and CpG the population SD is smaller (0.50 to 0.83 times), so those
calipers are looser in population units (Tier 2 CpG zone 1: 0.35 x 9.09 / 4.57 = 0.70 population SD). Grading uses the real
SD of the population with unchanged limits, so this cannot hide a mismatch. Alternative: population SD plus a pool rebuild
(tighter calipers, lower coverage). Cost to change: about 10 minutes plus the lower coverage.

### A45. Selection step 1: nearest window on all 96 composition values (build "v2a")
Within the unchanged 12-value caliper box, the partner is the window nearest on 96 values (12 matched, 48 zone dinucleotide
frequencies, 36 profile values), each standardized (12 by the all-promoter SD, 84 by their SD in the population). Coverage did
not move (Tier 2 77.06%, worst quartile 55.6%). Result: **Rejected**. Classifier 0.650 (upper 0.663, was 0.693), worst
dinucleotide CA 0.303 (was 0.475), worst mean SMD 0.145 (cpg_zone2, fails Tier 2), strata 0.32 (cpg@Q1), KS 0.083.
Diagnosis (`feature_gaps`, scratch): only 12 of the 96 values differ by more than 0.10 SD and one by more than 0.20 (CA zone 3,
0.276). All point the same way, with a CpG deficit and a CA, TG and AT excess in the genome windows at the same G and C. Nearest
neighbour cannot cancel a bias that every pair shares, because the genome has fewer CpG-rich windows than promoters do.
v2a files are kept as `recipe_d_v2a_*` and `check1_D_v2a_*`.
Regression: the shared selection code (`recipes/recipe_d.py`) gained an optional `extra_squared` argument. Rerunning the frozen v1
Tier 2 selection on all 29,597 promoters with the edited code reproduces all 12,754 partners exactly (same chromosome, start and
strand), so v1 results are unaffected.

### A46. Selection step 2: bias-corrected matching (builds "v2b6" and the final "v2")
After each selection, the mean of (chosen window minus promoter) on the 96 values is measured inside each GC quartile of the
population. Every promoter's target is moved by minus that bias times a gain, and the selection is repeated. The caliper box
on the 12 matched values never moves, and no limit changed. Code: `recipes/balanced_selection.py`, tests in
`tests/test_balanced_selection.py`.
- **v2b6** (6 rounds, gain 0.8, my first guess): the largest bias fell 0.405 to 0.163 and was still falling. Grade: classifier
  0.548 (upper 0.562, over the Tier 2 limit 0.55), everything else Tier 1 or Tier 2. Kept as `check1_D_v2b6_tier2.json`.
- **v2 final** (gain 3.0, at most 12 rounds, stop at largest bias <= 0.05, return the round with the smallest bias). The first
  run showed the selection follows only about a fifth of a target shift, hence the larger gain, and 0.05 is the Tier 1
  mean-SMD limit. Chosen after seeing the v2b6 grade, so it is a post-hoc choice, but both rules look at the bias statistic
  and never at the grade. It stopped after 5 rounds (0.405, 0.177, 0.122, 0.071, 0.058, 0.050).

Result for v2 final, Tier 2 caliper, 9,174 of 11,906 promoters (**verdict Tier 2**, held back only by coverage):

| Criterion | v1 (all promoters, Tier 2 build) | v2a nearest on 96 | v2 final | Limit Tier 1 / Tier 2 |
|---|---|---|---|---|
| Worst mean \|SMD\| (16 values) | 0.057 | 0.145 | 0.021 (cpg zone 2) | 0.05 / 0.10 |
| Worst KS | 0.028 | 0.083 | 0.030 (cpg zone 1) | 0.04 / 0.08 |
| Worst GC-strata \|SMD\| | 0.097 | 0.320 | 0.061 (c in Q4) | 0.11 / 0.20 |
| Worst dinucleotide \|SMD\| (64 values) | 0.475 | 0.303 | 0.033 (TG) | 0.10 / 0.20 |
| Classifier AUROC (upper 95%) | 0.693 (0.703) | 0.650 (0.663) | 0.495 (0.509) | 0.53 / 0.55 on the bound |
| Recipe C versus D, worst \|SMD\| | n/a | 0.145 | 0.021 | 0.05 / 0.10 |
| Coverage overall, worst quartile | 43.1%, 6.0% | 77.1%, 55.6% | 77.1%, 55.6% | 90 and 70 / 70 and 50 |

**Weaker evidence than the table suggests.** The bias correction balances the same 96 values that the classifier, the
dinucleotide audit and most SMDs are computed on, so those grades partly test the optimizer. The AUROC of 0.495 (below chance)
is the sign. Two checks that were not optimized, both reported and not graded: the trinucleotide logistic regression gives
0.589 for D (v2a 0.653, v2b6 0.599), against 0.877 for Recipe C on the same 9,174 promoters (the shuffle trace, see the earlier
finding), and the same 96-input classifier gives 0.576 (upper 0.589) for Recipe C against 0.495 for D. So D is far closer to
the promoters than C on trinucleotides, but a residual of 0.589 remains beyond the 96 values.
Alternatives: propensity-score matching, an optimal assignment, or stopping at v2a (Rejected). Cost to change: gain and
tolerance are in `configs/config_v2.yaml`, a rerun takes about 10 minutes.
**Accepted by Nicholas on 2026-11-23**, with the circular-grading caveat above understood.

### A47. Ladder outcome for v2: Tier 1 build Rejected on coverage, Tier 2 rebuild graded Tier 2
Coverage depends on the caliper box and the greedy order, not on the selection metric. As the ladder prescribes, v2 was built
at the Tier 1 caliper first, with the same bias correction:
- **Tier 1 build:** 4,529 of 11,906 promoters covered (38.0%: Q1 73.8, Q2 44.5, Q3 20.8, Q4 13.5), far under the Tier 2 minimum
  of 70% and 50%. Every matching criterion is Tier 1 (worst mean SMD 0.033, KS 0.038, strata 0.051, dinucleotide 0.033,
  classifier AUROC 0.486 with upper bound 0.505). Verdict **Rejected**, by coverage alone. The bias stopped improving at 0.096
  after 12 rounds, so the best round was kept.
- **Tier 2 rebuild:** 9,174 of 11,906 covered (77.05%: Q1 97.8, Q2 87.8, Q3 67.4, Q4 55.6), which clears the Tier 2 minimum
  (70% and 50%). Verdict **Tier 2**: conclusions hold within the Tier 2 limits, the criterion that missed Tier 1 (coverage) is
  named, and the composition-only AUROC is reported for both builds (0.486 with bound 0.505 at Tier 1, 0.495 with bound 0.509
  at Tier 2). Against all 29,597 promoters the covered set is 31.0%.
Earlier unbalanced builds (v2a) are kept as `recipe_d_v2a_*` with their own check files.

### A48. Sensitivity check on the v2 procedure (`make_recipe_d_v2.py --shift-gc-sd -0.20`)
The proposal asks that checks flag a set whose G and C targets are shifted by 0.20 SD. The same v2 procedure (Tier 2 caliper,
bias correction with the shifted targets) gives a set that is **flagged beyond Tier 2** (mean SMD of full-window G -0.105
against 0.10, classifier upper bound 0.567 against 0.55) and fails coverage (65.2%, Q4 40.2%). KS, GC-strata and dinucleotide
stayed inside Tier 2. In v1 the shifted set was flagged on every criterion. Cause: the bias correction also pulls a shifted set
back toward the promoters on the 84 values that were not shifted, and the selection never converged on its own targets (largest
bias stalled near 0.17). The requirement is met, with thin margins on the two criteria that flag it. The proposal's remedy for
a failed sensitivity test ("made stricter") does not apply because the set was flagged. Run on all splits of the population,
not on the training split as the pilot did.

### A49. Recipe C, the positives and the arrays are cut to the 9,174 covered promoters
For v2 the proposal's rule is applied: a promoter without a partner leaves the positives, Recipe C and Recipe D alike (A35
had deferred this for v1). `splits/human_split_v1.csv` and `recipe_c_v1.csv` are unchanged. The cut lives in
`data/processed/covered_v2.csv` and in new arrays `data/processed/v2/train_arrays_{C,D,F}.npz` (9,174 positives and 9,174
negatives each; train 5,899, validation 1,483, test 1,792). Recipe C on the covered promoters is Tier 1 on every graded
criterion. Use `--arrays-dir data/processed/v2` with the worker. The v1 arrays are kept.

| Group | Promoters | Mean GC | Mean CpG count | Mean repeat | TATA |
|---|---|---|---|---|---|
| Covered (study set) | 9,174 | 0.479 | 11.9 | 0.154 | 1,607 |
| Inside the population, no partner | 2,732 | 0.548 | 30.6 | 0.155 | 245 |
| Outside the population (GC above 0.594) | 17,691 | 0.687 | 55.9 | 0.088 | 1,213 |

1,607 of the 3,065 TATA promoters are covered. The study set holds no CpG-island-rich promoters: mean CpG count is 12 against 56
for the promoters left out. Cost to change: rerun the three `dump_training_arrays` commands, about 2 minutes.

### A50. CPU pilot with the tiny CNN, a preview of feasibility check 2: real-versus-C passes, real-versus-D v2 does not
Set-up: the Phase 2 `TinyPromoterCNN` (about 24k parameters) with the P6 recipe (seed 7, AdamW learning rate 2e-3, weight decay
1e-2, batch 128, random 561-letter crops, fixed centre crop to evaluate, best validation epoch kept, patience 3, at most 20
epochs), trained on the v2 arrays (9,174 pairs: 11,798 training, 2,966 validation, 3,584 test sequences), one seed each, on the
Mac's CPU (about 5 seconds per epoch). `scripts/explain_train_mini.py` gained `--arrays` and `--out-dir` (defaults unchanged).
**This is not check 2.** That check uses the final architecture on the servers, and the gate is test AUROC of at least 0.80 for
both recipes.

| Negatives | Promoters | Test AUROC | Validation | Train | Kept epoch |
|---|---|---|---|---|---|
| Recipe C | 9,174 | **0.921** | 0.917 | 0.957 | 19 |
| Recipe D v2 | 9,174 | **0.631** | 0.627 | 0.722 | 8 |
| Recipe D v2a (nearest on 96 values, no bias correction) | 9,174 | 0.669 | 0.688 | 0.808 | 15 |
| Recipe D v1 partners | 9,130 (covered by both v1 and v2) | 0.653 | 0.657 | 0.763 | 11 |

Reading:
- The D score hardly depends on the matching version (0.653, 0.669, 0.631) although the composition classifier fell from 0.69
  to 0.65 to 0.495. So v2's matching did not remove a signal the model was using. The difficulty belongs to separating real
  promoters from natural genome windows with this small model and this much data.
- The tiny CNN overfits on D (train 0.72 to 0.81 against validation 0.63 to 0.69) and on v1 it does not beat the
  composition-only logistic regression (0.653, against 0.693 for that classifier on the larger, GC-richer set of 12,754
  promoters, so the two numbers are not on identical promoters). It is under-powered here, so missing 0.80 is weak evidence
  about the final CNN.
- One seed each, and seed-to-seed spread was not measured.
- It does not show whether the final CNN passes check 2. The check stays untested.
- Untested lever: the v2 population has 5,899 training pairs, about a third of the 18,942 available for all promoters, and less
  data may limit how well D can be learned.
- If the final CNN also stays under 0.80 on D, the proposal's response is to reassess feasibility, and D runs below 0.80 would
  not enter the explanation analysis (Ch. V D).

Files: `data/processed/v2/pilot_tiny_{C,D}/` and `data/processed/v2/ablation/`.

### A51. Full-size CNN CPU pilot (PromoterCNN, 193k parameters, the planned architecture): Recipe C passes, Recipe D v2 does not
Set-up: `scripts/train_cnn.py` with its default settings, which are not frozen (at most 30 epochs, patience 5, batch 256, learning
rate 1e-3, weight decay 1e-4, 561-letter crops), seeds 101 and 201 from `configs/config.yaml`, the v2 arrays, on the Mac's CPU
(about 3.6 minutes per epoch for C and 4 for D), one seed each. The architecture is the proposal's, but the settings are
unfrozen, the seed is single and the run is on a CPU, so this is not the formal check 2.

| Negatives | Test AUROC | Validation | Epochs run (best) | Tiny CNN, test (A50) |
|---|---|---|---|---|
| Recipe C | **0.933** | 0.937 | 13 (8) | 0.921 |
| Recipe D v2 | **0.683** | 0.668 | 14 (9) | 0.631 |

Reading:
- The full-size CNN has 193,473 parameters, about 8 times the tiny CNN's 23,809. That lifts Recipe D by 0.05 (0.631 to 0.683) and
  Recipe C by 0.01, and Recipe D stays 0.12 under the 0.80 gate.
- Recipe D's validation AUROC levels off between 0.64 and 0.67 from epoch 3 while its training loss keeps falling (0.54 at epoch 11,
  0.47 at epoch 14), so the model overfits. A capacity limit would not look like this.
- So the evidence leans toward the data and the task (composition-matched natural windows, 5,899 training pairs) and not toward
  model size. It is not proven: one seed, untuned settings, the 30-epoch cap was not reached, and data volume was not varied.
- The formal check 2 on the servers still stands. If it also fails, the proposal's response is to reassess the dataset or
  feasibility, and Recipe D runs under 0.80 would not enter the explanation analysis (Ch. V D).
- Untested and cheap (about 5 minutes): train the tiny CNN on 25%, 50% and 100% of the Recipe D training pairs and read the slope.
  A steep slope means more data would help, and a flat one means it would not.

Files: `data/processed/v2/pilot_promotercnn/{C_seed101,D_seed201}/result.json`.

### A52. Recipe D status: built, not accepted (wording correction after the deck review, 2026-11-23)
The Milestone deck marked Recipe D "Done". That mixed two different tests. The **matching test** (does Recipe D resemble the promoters?) is
passed at the looser level for 31% of promoters. The **learning test** (can a model reach AUROC 0.80 on it?) is not passed in the CPU previews
(0.63 and 0.68) and is untested on the servers. Recipe D is therefore "built, not accepted", and the deck's status count becomes 2 done,
4 in progress, 2 not started. What to do about the learning gate is open decision D19.

### A53. Learning curve with the tiny CNN: more training data raises Recipe D slowly (D19 option 1, done)
Set-up: `scripts/analysis_learning_curve.py`, the Phase 2 tiny CNN, random shares of 25, 50, 75 and 100% of the training promoters (each with its own
negative, so the classes stay balanced), full validation and test sets, early stopping on validation AUROC (patience 4, at most 40 epochs), 3
random subsets per size for Recipe D and 2 for Recipe C. Results are in `data/processed/v2/learning_curve_{D,C}.json`.

| Share of training pairs | Pairs | Recipe D test AUROC | Recipe C test AUROC |
|---|---|---|---|
| 25% | 1,475 | 0.603 +/- 0.008 | 0.863 +/- 0.015 |
| 50% | 2,950 | 0.620 +/- 0.006 | 0.900 +/- 0.009 |
| 75% | 4,424 | 0.623 +/- 0.006 | 0.917 +/- 0.002 |
| 100% | 5,899 | 0.637 +/- 0.019 | 0.923 +/- 0.002 |

Reading:
- Recipe D gains about 0.016 AUROC per doubling of the training data. On a straight line against log2(pairs), reaching 0.80 would need about
  10 more doublings, roughly 1,000 times the data. Real curves usually flatten, so this is optimistic. More training data alone is
  therefore unlikely to bring Recipe D to 0.80 with this model.
- Recipe C rises faster and levels off near 0.92 (0.923 at 100%), as expected for a task that is already close to its ceiling.
- Caveats: it is the tiny CNN, and the full-size model's curve might be steeper (not measured, about 2 hours on this CPU). The Recipe D runs
  at 100% vary by about 0.02 (0.626, 0.660, 0.626). For Recipe C, the best epoch was the 40-epoch cap at 25% and 50%, so those two points are
  underestimates and Recipe C's real curve is flatter than shown. Recipe D never reached the cap (5 to 23 epochs).
- The first Recipe C run took 4,620 s only because the laptop slept during it.

### A54. More negatives per promoter (D19 option 3, tested) and a simple letter-pattern baseline: Recipe D plateaus near 0.68 to 0.70
Set-up: `scripts/make_recipe_d_v2_extra.py` gave every covered training promoter up to 4 more natural matches, chosen with the same procedure
(Tier 2 box, nearest on 96 values, bias correction per GC quartile), never reusing or overlapping an earlier partner. Later passes found
fewer matches (91%, 86%, 83% and 81% of the 5,899 training promoters; 60% in the most GC-rich quarter in pass 4) and their balance is looser
(largest leftover bias 0.2 to 0.3 against 0.05 in the main build). `scripts/analysis_extra_negatives.py` trained the tiny CNN with 1, 2, 3 and 5
negatives per training promoter (positives weighted to keep the classes balanced), 2 seeds each, scored on the original one-to-one validation and
test sets.

| Negatives per training promoter | Validation AUROC | Test AUROC |
|---|---|---|
| 1.00 (baseline) | 0.652 | 0.665 +/- 0.036 (0.640 and 0.691) |
| 1.91 | 0.633 | 0.634 +/- 0.004 |
| 2.77 | 0.649 | 0.650 +/- 0.023 |
| 4.41 | 0.672 | 0.684 +/- 0.003 |

Baseline with no neural network: a logistic regression on 4-mer and 5-mer frequencies gives test AUROC 0.665 and 0.697 on Recipe D v2, and 0.919
and 0.936 on Recipe C (same promoters, same splits).

Reading:
- The best setting (4.4 negatives per promoter) is 0.02 above the baseline mean, which is inside the baseline's own seed-to-seed spread. It is not a
  clear lift. Its two runs agree closely, so it may be a little more stable.
- The tiny CNN with 4.4 negatives (0.684), the full-size CNN with one (0.683) and a 5-mer logistic regression (0.697) all land at 0.68 to 0.70. On
  Recipe C the CNNs and the 5-mer regression also agree (0.92 to 0.94). So neural networks add little beyond letter-pattern counts here.
- The signal that separates real low-GC promoters from composition-matched natural DNA is therefore weak at this sample size for these model
  types, or the "negatives" hide regulatory DNA (plausible, because GC- and CpG-rich DNA far from annotated starts is rare and often unannotated
  regulatory DNA; this is outside knowledge and untested here). Further CNN tuning is unlikely to reach 0.80.
- The trigger proposed on 2026-11-23 (full-size validation AUROC under 0.75 means switch the method) is effectively met: the full-size run's best
  validation AUROC was 0.668. A full-size run with 4.4 negatives was not made (about 5 hours on this CPU).
- Seed-to-seed spread of the tiny CNN on Recipe D is about 0.03, so earlier single-run numbers (0.63, 0.65, 0.67) are within noise of each other.

### A55. Hard negatives are not near start sites, but knowing where a pattern sits lifts a simple model to 0.77 to 0.79 (D19, 2026-11-23)
**Hard-negatives check** (`scripts/analysis_hard_negatives_scores.py` and `scripts/analysis_hard_negatives_distance.py`): the 3,275 held-out Recipe D
negatives were scored by the full-size Recipe D model and compared with the distance from each window centre to the nearest known start site
(EPDnew or GENCODE v50). The 10% scored most promoter-like have a median distance of 7.6 km against 8.2 km for the bottom half, and 22.6% against
20.3% lie within 3 km. Spearman correlation of score with log distance is +0.007 (p 0.7), and the top group is not significantly closer
(Mann-Whitney p 0.24). Score against GC fraction is -0.124. So hidden promoters near annotated start sites are not what limits the score. Other
hidden regulatory DNA, such as enhancers, was not tested.

**Position-aware logistic regression** (no neural network): counting short patterns separately in regions of the window.

| Recipe D v2, simple model | Validation AUROC | Test AUROC |
|---|---|---|
| 5-mers over the whole window (A54) | n/a | 0.697 |
| 3-mers in 12 bins of 50 letters (704 features) | 0.781 | 0.767 |
| 4-mers in 6 bins of 100 letters (1,280 features) | 0.802 | 0.788 |

On Recipe C the same models give 0.884 and 0.899 (against 0.936 position-blind). Both CNNs used so far pool over the whole window, so they discard
this positional information.

**Position-aware tiny CNN** (`position_bins` in `explain/tiny_cnn.py`, default 1 = the old global pooling; the same option now exists in
`models/cnn.py`; allowed because the architecture is not frozen until step 3.4). Recipe D, 3 seeds each, `scripts/analysis_position_cnn.py`:

| Position bins | Validation AUROC | Test AUROC |
|---|---|---|
| 1 (old pooling) | 0.651 | 0.647 +/- 0.023 |
| 6 | 0.679 | 0.686 +/- 0.030 |
| 12 | 0.648 | 0.646 +/- 0.103 (runs: 0.527, 0.694, 0.716) |

Reading: position helps the tiny CNN a little (best runs 0.71 to 0.72), but it stays well under the 0.77 to 0.79 of the linear positional model. One
12-bin run stopped at epoch 5 on an unlucky start, which is why its spread is large. The next test is a shallow model built like the linear one (one
layer of pattern detectors pooled by region), `ShallowPositionalCNN`.

### A56. Shallow position-aware CNN and a pre-declared tuning grid: Recipe D plateaus at about 0.79, just under the 0.80 bar (D19, 2026-11-23)
`ShallowPositionalCNN` (`explain/tiny_cnn.py`): one layer of pattern detectors, each pooled (maximum and mean) inside each of N equal regions of the
561-letter window, then a linear layer. About 5,000 settings in the base version. Recipe D v2 arrays, 3 seeds per variant, same training recipe as the
earlier tiny-CNN runs (AdamW, random 561-letter crops, early stopping on validation AUROC). Variants were fixed before running and are all reported.

| Variant | What it is | Validation AUROC | Test AUROC |
|---|---|---|---|
| base_6 | 128 detectors of width 7, 6 regions | 0.785 | 0.779 +/- 0.005 |
| base_12 | the same, 12 regions | 0.780 | 0.784 +/- 0.002 |
| wide_12 | 256 detectors | **0.786** | 0.787 +/- 0.003 |
| multiscale_12 | widths 5, 9 and 15 side by side | 0.777 | 0.788 +/- 0.005 |
| fine_24 | 24 regions | 0.784 | 0.788 +/- 0.001 |
| hidden_12 | a hidden layer before the answer | 0.554 | 0.557 +/- 0.057 |

Reading:
- By the rule set beforehand (pick by validation), wide_12 wins with validation 0.786. **No variant reaches 0.80 on validation or test.** The position finding
  stands (0.65 to 0.69 for position-blind CNNs, about 0.79 here), but Recipe D is still about 0.012 short of the bar.
- Five variants agree within 0.01 and match the plain logistic regression that counts 4-letter patterns by region (test 0.788). That points to a ceiling
  for pattern-by-region information on this data, and not to a tuning problem.
- hidden_12 is a training failure (the runs stopped at epoch 1 or 2), not evidence about the idea. It is reported and not retried.
- The evaluation sets are small: the standard error of an AUROC near 0.79 on 1,792 test pairs is about 0.01, so 0.788 against 0.80 is about one standard error.
  That does not make it a pass, and the bar is not changed.
- Seeds cannot be compared on timing: one multiscale run shows 2,651 s only because the laptop slept.

### A57. Where the signal sits: a sharp stretch around the start site, not "position" in general (D19, 2026-11-23)
Why this was run: the grid in A56 reached 0.79, and the question was whether that gain is real promoter structure, an unmatched composition leak, or a result of
tuning to the test set. Scripts: `scripts/analysis_signal_map.py`, `scripts/analysis_position_signal_ladder.py`, `docs/figures/signal_map.png`. Recipe D v2 arrays.

**Correction to A55.** Re-running the logistic regression showed the 0.767 and 0.788 depend on where the region edges fall. A55 used the full 601-letter window and
the default penalty. Its labels "12 bins of 50" and "6 bins of 100" were really 11 and 5 full regions (704 = 11 x 64 and 1,280 = 5 x 256 features), and the 4-letter
regions covered letters 0 to 502 only. The start site is letter 300, which is an edge of both layouts.

| 4-letter patterns in 5 regions of 100 letters, regions start at letter | Validation AUROC | Test AUROC |
|---|---|---|
| 0 | 0.803 | 0.788 |
| 100 | 0.805 | 0.794 |
| 5, 10, 15, 20 or 40 (edges move off the start site) | 0.69 to 0.73 | 0.69 to 0.70 |

Moving the edges by 5 letters costs about 0.09. The 20 letters right after the start site alone (letters 300 to 320) give test AUROC 0.69 from 2-letter patterns and 0.70
from 3-letter patterns. Letters 0 to 40 and 561 to 601 alone give 0.48 to 0.52, so this is not a window-edge artefact.

**Signal map** (each point: a 20-letter stretch, every 10 letters, 3-letter pattern counts, penalty fixed at C = 1, no tuning):
- Recipe D: about 0.50 to 0.52 beyond 100 letters from the start site, 0.54 to 0.57 between 90 and 40 letters upstream, and a sharp rise from 30 letters upstream to 30 letters downstream
  (0.61 at 30 upstream, 0.67 at 10 upstream, 0.70 at 10 downstream, which is letters 300 to 320, then 0.58 to 0.59 by 30 downstream).
- Recipe C: a floor of 0.55 to 0.59 everywhere (the texture left by the shuffle) plus a peak of about 0.67 just upstream of the start site, so both recipes show a similar promoter signal at the start site.
  C reaches 0.93 because the weak shuffle texture adds up across the whole window, and D has no such floor.
- Counting single letters (what the matching controls) gives 0.48 to 0.56 everywhere, so the signal is in letter patterns and not in composition.

**What it means.** The gain from position-aware models is a sharp, start-site-aligned core-promoter signal, which is consistent with known biology (an initiator element at the start site and a TATA box
about 30 letters upstream). Models that pool over the whole window average it away. It is not an unmatched composition leak at the 20-letter scale.
Not shown: that the stretch is the initiator element itself (no motif matching was done here).

**Controls.** A fit on shuffled training labels gives test AUROC 0.500 (Recipe D) and 0.522 (Recipe C, one fit, about 2 standard errors, not repeated). Test standard errors from 500 paired
bootstrap resamples are 0.008 to 0.010 for 1,280 features. The ladder script (`position_signal_ladder_D.json`) uses the centre 561 letters with edges off the start site, so its
position-aware rows (about 0.70) are not comparable with the table above and must not be read as "position does not help".

**Predictions written before the CNN controls ran** (`base_1`, `base_5`, `base_7` in `analysis_position_cnn.py`): if the start-site-aligned edge is what lets the shallow CNN work,
`base_1` (one region) scores 0.65 to 0.72, and `base_5` and `base_7` (no edge on the start site) score at least 0.03 below `base_6` (0.779). If `base_5` and `base_7` match `base_6`
within 0.02, the edge story is incomplete for the CNN and this entry will say so.

**Selection risk, stated plainly.** About 25 model fits had their test AUROC read in the last two days (A55 and A56). Variants were picked on validation, but the idea of position
came from a result that included test numbers. The five working variants agree within 0.01, so the 0.79 plateau is not a lucky pick, but the final number must come from one frozen
configuration evaluated once more (see D19).

**Addendum (same day): two letters, and Recipe C.** `scripts/analysis_start_site_dinucleotide.py`, `scripts/analysis_signal_map.py --width 2 --stride 1 --ks 1 2`.
- Test AUROC from the letter pair at positions 299 and 300 alone (16 numbers, C = 1): **0.800** on Recipe D. The neighbouring pairs give 0.70 (298 to 299) and 0.75
  (300 to 301), and pairs two or more letters away give 0.51 to 0.62. Single letters give 0.61 to 0.66 at the same spots.
- CA is 38.6% of real test promoters at that spot and 6.4% of Recipe D negatives (ratio 6.1); TA 10.3% against 3.8%, CG 3.6% against 2.1%, TG 11.8% against 8.0%.
- Recipe C negatives keep the same pair as their promoter (every pair's share is identical, score 0.500 at 299 and 300), but the pairs beside it give 0.60 to 0.61.
  So a start-site pair cue exists in D and not in C. Outside knowledge, not tested here: this fits an initiator element at the start site.
- Shallow CNN grid on Recipe C, same five variants, no tuning, 3 seeds (`position_cnn_shallow_C.json`): validation 0.955 to 0.965, test 0.950 (base_6), 0.953 (base_12),
  0.957 (wide_12), 0.961 (multiscale_12), 0.950 (fine_24). Recipe D with the same grid: 0.779 to 0.788. The gap between recipes is about 0.17.
- Not tested: whether the CNN's 0.79 uses this pair (the training crops are shifted by up to 20 letters, which blurs it). The controls base_1, base_5 and base_7 are running.
- A 0.800 from two letters is on the bar and within one standard error (about 0.008) of it. It is not treated as clearing the learning gate: see D19.

**CNN controls, result (`position_cnn_shallow_D_controls.json`, Recipe D, 3 seeds each, same recipe as the grid).** The predictions above were written before these ran.

| Variant | Regions | Edge on the start site? | Validation AUROC | Test AUROC | Prediction | Outcome |
|---|---|---|---|---|---|---|
| base_1 | 1 | no (whole window) | 0.706 | 0.697 +/- 0.015 | 0.65 to 0.72 | held |
| base_5 | 5 | no | 0.764 | 0.765 +/- 0.001 | at least 0.03 under base_6 (0.779), so 0.749 or less | **failed** (0.014 under) |
| base_7 | 7 | no | 0.781 | 0.773 +/- 0.002 | at least 0.03 under base_6, so 0.749 or less | **failed** (0.006 under) |

Reading: the edge-on-the-start-site story is **incomplete for the CNN**. Test AUROC rises with the number of regions (1: 0.697, 5: 0.765, 6: 0.779, 7: 0.773,
12: 0.784, 24: 0.788) and an edge on the start site adds at most about 0.01. So the CNN's gain over the whole-window model is mostly from separating the window into
regions at all, which fits the signal map (the difference is in a stretch of tens of letters around the start site), and not from reading the exact start-site
pair. That is expected, because the CNN trains on crops shifted by up to 20 letters (proposal Ch. V D), which blurs the exact pair. The earlier statement that
the CNN's 0.79 is mostly the two-letter cue is withdrawn. The plateau from 12 to 24 regions (0.784 to 0.788) is within noise, and no finer variant was added, to avoid
searching for 0.80.

### A58. Plan to rescue Recipe D under the 0.80 gate: stop rule, budget, seed rule, compute, priority (D19, 2026-11-27)
All items below were decided by Nicholas in conversation on 2026-11-27 and are recorded here. Region pooling is deviation 11.

- **Priority:** Recipe D passing the gate comes first. Hadad baseline arms, signal maps for all four negative types, cross-recipe scoring, the signal-map novelty search
  and Phases 3.2 to 5 wait until D passes. The D and C signal maps already exist.
- **Gate:** stays at test AUROC >= 0.80, not lowered, "inconclusive" is not the plan. Frozen text: `decision_rules.md` section 3, "A run is explained only if test AUROC >= 0.80".
  That text says "a run" and does not say how seeds combine in the pilot. **Interpretation chosen (Option A):** the pilot gate is judged on the mean over seeds, and the ensemble
  (average of the seeds' predictions) is reported as a labelled extra. The main-stage rule stays per run, as written. Supervisors should see this as an interpretation.
  Seed spread in the A57 controls is 0.001 to 0.015. (Corrected by A59: this did not mean averaging is useless. The ensemble of 3 seeds scored about 0.012 above the seed mean.)
- **Shift:** the gate is judged on the shifted-crop region-pooling CNN (proposal Ch. V D, +/-20 letters). A no-shift CNN is not run, because it could clear 0.80 by the same
  start-site shortcut as the 16-number model (not tested). **Possible weakness:** the value 20 has no rationale. The proposal (Ch. V D) states the purpose of the shift ("The shifts reduce dependence
  on one fixed motif position, although other position-related shortcuts may remain") but not why 20, and Nicholas confirmed there was no reason for the value. Published models from 2021 onward use shifts from about 3 to 1,024 letters with no common rule, so shift size is
  treated as a tunable hyperparameter, kept at +/-20 and not tested. These recent sources were read only as search summaries and need checking before they are cited:
  EvoAug (Genome Biology, 2023) and the 2022 epigenomic-profile model comparison (PMC10270674). A reader can fairly ask why 20 and not another value.
  A sensitivity test (shifts 0, 5, 10, 20 and 40 on validation, all reported, none used to pick) was offered and not chosen.
- **Stop rule:** freeze one configuration (wide_12 was best on validation), run 5-fold cross-validation over all 9,174 pairs, report whatever it says. The original test pairs sit
  inside the folds, so the estimate is not fully clean. The report says so. The spread among the five working variants (0.009) bounds the effect. The folds should reuse the
  `group_id` of `scripts/build_split.py` so related promoters stay together. Not yet checked that the 9,174 v2 pairs map to it.
- **Improvement budget:** at most 4 more candidates. Each is written down with a prediction before it runs, chosen on validation only. The final configuration gets one frozen
  cross-validation. When the budget is spent, hold a decision meeting. "Then we stop" means assess and decide next steps, not end the project.
  1. Deeper position-aware CNN with 2 conv layers.
  2. Several negatives per training promoter (train split only, inside the frozen match tolerance, validation and test untouched, changes the build pipeline).
  3. Averaging predictions over shifted crops at test time.
  4. Reserve slot, declared after seeing 1 to 3.

  No source is cited for these candidates yet. Any reference must be published 2021 or later, so older genomic-CNN papers are not used.
- **Side check, not a budget slot:** frozen Nucleotide Transformer embeddings plus a linear model, CPU only, estimated 1 to 2 hours (unverified, 8 GB fit unknown). It tells whether 0.79
  is a data ceiling or a model limit. It cannot pass the gate because it is not a CNN.
- **Compute:** the servers are no longer available for training. All training runs on Nicholas's Mac (Apple M2, 8 GB per the earlier session), on CPU. Plans that assumed the 3 RTX 5080
  servers (the 31-run plan, 10 seeds per recipe, ISM, TF-MoDISco, optional Nucleotide Transformer) need re-scoping for one laptop. Time one run before fixing seed counts.
  A56 has CPU timings, but they are inflated where the laptop slept.
- **Not decided:** if the gate still fails after the budget, one pivot was discussed: keep the 0.80 bar, make the 2x2 (Hadad original vs enhanced, shuffled vs natural) plus
  signal maps the main result, and run the explanation stage on the models that pass. Nicholas must decide whether that counts, because "inconclusive as the plan" is ruled out.

### A59. Baseline 5-fold cross-validation of the frozen configuration: design and prediction, written before it runs (D19, 2026-11-27)
Script `scripts/cv_position_cnn.py`, tests `tests/test_cv_position_cnn.py`. Result file `data/processed/v2/cv_position_cnn_D.json` (git-ignored).
- **Frozen configuration:** `wide_12` of `scripts/analysis_position_cnn.py` (256 channels, kernel 7, 12 regions), training crops shifted by up to 20 letters, AdamW (learning rate 2e-3,
  weight decay 1e-2), early stopping on validation AUROC (patience 4, at most 40 epochs). Chosen because it had the best validation AUROC in A56. Nothing is changed before this run.
- **Folds:** 5 folds over all 9,174 Recipe D pairs. Whole `group_id` groups from `splits/human_split_v1.csv` stay in one fold, TATA groups are dealt separately so each fold has both.
  Dry check on the real pairs: 1,834 to 1,836 pairs per fold, 315 to 330 TATA promoters per fold, no group in two folds. All 9,174 pairs map to a `group_id`.
- **Validation and test:** inside each fold, 10% of the training groups (whole groups) are the validation set for early stopping. The held-out fold is the test. Fold 0 has 6,603 training,
  735 validation and 1,836 test pairs.
- **Seeds:** 3 per fold (0, 1, 2). Seed spread in A56 was about 0.003 against a gap of about 0.013, so 3 is enough.
- **Reported:** the per-fold seed mean, the mean over folds with its spread across folds (this is the gate number, Option A in A58), the ensemble (average of the seeds' predicted
  probabilities) as a labelled extra, and every run. Whatever it says is reported.
- **Prediction, written before running:** mean test AUROC over folds between 0.78 and 0.79, below 0.80. Time: about 5 minutes per run, about 75 minutes in total (estimate from A56 logs).
- **Caveat to state with the result:** the original test pairs sit inside the folds, so the estimate is not fully clean. Region pooling was chosen after reading test numbers (A57, selection
  risk), so this cross-validation reduces that risk and does not remove it.

**Result (run 2026-11-27, 15 runs, about 80 minutes, `data/processed/v2/cv_position_cnn_D.json`):**

| Fold | Test pairs | Seed mean test AUROC | Ensemble of 3 seeds |
|---|---|---|---|
| 0 | 1,836 | 0.8025 | 0.8153 |
| 1 | 1,835 | 0.8003 | 0.8128 |
| 2 | 1,835 | 0.7825 | 0.7942 |
| 3 | 1,834 | 0.7922 | 0.8041 |
| 4 | 1,834 | 0.7859 | 0.7973 |
| **Mean over folds** | | **0.7927 +/- 0.0087 (SD across folds)** | **0.8047** |

- **Gate under A58 Option A (mean over seeds): not met.** 0.7927 against 0.80. Two of five folds are at or above 0.80, three are below. Of 15 single runs, 3 reach 0.80 (best 0.8095,
  lowest 0.7812, and one run at 0.7999).
- **Prediction (0.78 to 0.79): missed by 0.003 on the high side.** The seed spread assumed in the design (about 0.003) was too small: runs within one fold differ by up to 0.015.
- **Ensemble (labelled extra, not the gate): 0.8047.** Averaging 3 seeds adds about 0.012. Three of five folds are at or above 0.80. The frozen text (`decision_rules.md` section 3) says
  "A run", so the ensemble is not a run, and the main stage explains single runs.
- Caveat stands: the original test pairs sit inside the folds, and region pooling was chosen after reading test numbers (A57).
- **Decision (Nicholas, 2026-11-27): Option A.** The gate stays the mean over seeds, so it is not met. The ensemble is reported as an extra only. The supervisors are not asked whether
  the ensemble may count. The improvement budget of A58 starts.

### A60. Budget candidate 3: average predictions over shifted crops at test time, design and prediction written before it runs (D19, 2026-11-27)
Chosen first by Nicholas because it is the cheapest (candidate 1, the deeper CNN, is next if this fails). Budget used after this: 1 of 4.
Code: `predict_probabilities_shift_averaged` in `explain/tiny_cnn.py`, `scripts/analysis_shift_averaging.py`, `tests/test_shift_averaging.py`.
- **Idea:** training crops are shifted by -20 to +20 letters and evaluation scores only the centred crop. Instead, score all 41 shifts of the 601-letter window and average the predicted
  probabilities. All 41 shifts are used, so there is no shift set to tune. The averaging applies to one trained model, so it gives a per-run score, which fits the frozen wording "A run".
- **Step a, selection on validation only:** retrain `wide_12` on the original split (5,899 train, 1,483 validation), seeds 0, 1 and 2 (the earlier models were not saved). Score validation
  centred and averaged with the same models. The test split is not scored in step a.
- **Adopt if** the averaged validation AUROC beats the centred one for all 3 seeds and the mean gain is at least 0.005. The 0.005 is my choice (a paired comparison is less noisy than comparing
  two models, so the 0.01 rule used for model variants is not applied). It is not from a source.
- **Step b, only if adopted:** rerun the frozen 5-fold cross-validation of A59 with averaging on. That number is the gate number. A switch for it is added to `scripts/cv_position_cnn.py` only then.
- **Prediction, written before running:** validation gain of +0.002 to +0.008 (so adoption is roughly a coin flip). If step b runs, seed-mean test AUROC of 0.795 to 0.800.
- **Unverified background:** Enformer and DeepSEA average over shifted or reversed inputs. I have not read either paper.

**Step a result (`data/processed/v2/shift_averaging_selection_D.json`, validation only, test not scored):**

| Seed | Validation AUROC, centred | Validation AUROC, average over 41 shifts | Gain |
|---|---|---|---|
| 0 | 0.7853 | 0.7904 | +0.0051 |
| 1 | 0.7906 | 0.7989 | +0.0083 |
| 2 | 0.7813 | 0.7902 | +0.0089 |
| **Mean** | 0.7857 | 0.7932 | **+0.0075** |

- **Adoption rule met:** every seed gains and the mean gain (+0.0075) is above 0.005. Adopted.
- **Prediction (+0.002 to +0.008): held**, at the top of the range.
- The centred scores match the A56 `wide_12` validation scores for the same seeds (0.785, 0.791, 0.781), so the retraining reproduces the earlier runs.
- Next: step b, the frozen 5-fold cross-validation with averaging on (the gate number). The switch in `scripts/cv_position_cnn.py` is added for it.

**Step b result (`data/processed/v2/cv_position_cnn_D_shift_averaged.json`, frozen `wide_12`, 5 folds x 3 seeds, test averaged over 41 shifts):**

| Fold | Test pairs | Seed mean, A59 centred | Seed mean, A60 averaged | Ensemble of 3 seeds, averaged |
|---|---|---|---|---|
| 0 | 1,836 | 0.8025 | 0.8100 | 0.820 |
| 1 | 1,835 | 0.8003 | 0.8080 | 0.819 |
| 2 | 1,835 | 0.7825 | 0.7900 | 0.800 |
| 3 | 1,834 | 0.7922 | 0.7970 | 0.807 |
| 4 | 1,834 | 0.7859 | 0.7920 | 0.802 |
| **Mean over folds** | | **0.7927** | **0.7993 +/- 0.0090 (SD across folds)** | **0.8097** |

- **Gate under A58 Option A (mean over seeds): not met.** 0.7993 against 0.80, short by 0.0007. Two of five folds are at or above 0.80. Of 15 single runs, 7 reach 0.80 (3 in A59).
- **Prediction (0.795 to 0.800): held.** The result sits at the top of the range.
- **Gain over A59:** every one of the 15 runs improves (mean +0.0067, smallest +0.0027), so the gain is consistent and is not noise.
- **Ensemble (labelled extra, not the gate):** 0.8097, up from 0.8047. All five folds are at or above 0.80.
- The gate is not rounded up. 0.7993 is below 0.80 and is reported as below.
- Caveats stand: the original test pairs sit inside the folds, and region pooling was chosen after reading test numbers (A57).
- **Budget used: 1 of 4.** Candidate 3 adopted and failed the gate by 0.0007. Next by Nicholas's direction: candidate 1 (deeper 2-conv position-aware CNN). Its design, validation rule and prediction are written
  before any code, and one run is timed before seed counts are fixed.

### A61. Budget candidate 1: a deeper two-convolution position-aware CNN, design and prediction written before any code (D19, 2026-11-27) [approved by Nicholas, 2026-11-27]
Chosen second by Nicholas. Budget used after this: 2 of 4.
- **What the earlier evidence says (read before this design):**
  - The existing 2-convolution position-aware CNN (`TinyPromoterCNN`, A55) reached 0.686 (6 regions) and 0.646 (12 regions), far below the 1-convolution `ShallowPositionalCNN` (0.779 to 0.788).
  - A hidden layer on the shallow model collapsed in training (`hidden_12`, A56, runs stopped at epoch 1 or 2).
  - Wider, multi-width and finer-region variants gained at most 0.004 (A56).
  - The linear model on counted 4-letter patterns reaches 0.788. So depth has not helped so far, and the extra layers have so far hurt.
- **Design (one model, no grid):** `DeepPositionalCNN` in `explain/tiny_cnn.py`. Convolution 1 (4 to 64 channels, width 7), ReLU, convolution 2 (64 to 96 channels, width 5), ReLU, then the same region pooling as `wide_12`
  (maximum and mean inside each of 12 regions), dropout 0.3, linear layer. No pooling between the convolutions, so every position keeps its place and the detectors of layer 2 see a 11-letter span.
  Training recipe, crops, early stopping and shift averaging at test time are unchanged (A60 adopted the averaging).
- **Why this shape:** it keeps what worked (region pooling directly on detectors, linear head, no hidden layer) and adds only a second detector layer below it. It avoids the two shapes that failed (early pooling by 4, and a hidden layer after pooling).
- **Step a, selection on validation only:** original split, seeds 0, 1 and 2, validation AUROC averaged over 41 shifts, compared with `wide_12` under the same scoring (0.7932, A60). The test split is not scored in step a.
- **Adopt if** the mean validation AUROC is at least 0.8032 (the baseline plus 0.01, the margin used for model variants in A56). A seed that collapses (stops at epoch 3 or earlier) is reported as it is and not rerun.
- **Step b, only if adopted:** the frozen 5-fold cross-validation, 3 seeds per fold, shift-averaged. That number is the gate number. One run is timed first. If it takes more than 15 minutes, seeds per fold are cut to 2 and that is logged before running.
- **Prediction, written before running:** mean validation AUROC of 0.775 to 0.795, so no adoption. Chance of reaching 0.8032: about 15%. If adopted and step b runs: seed-mean test AUROC of 0.800 to 0.810.
- **If this fails:** budget used 2 of 4. Candidates 3 and 4 are not yet written and need new designs with evidence behind them.

**Step a result (`data/processed/v2/deep_cnn_selection_D.json`, validation only, shift-averaged, test not scored):**

| Seed | Best epoch | Validation AUROC, centred | Validation AUROC, averaged |
|---|---|---|---|
| 0 | 13 | 0.7733 | 0.7809 |
| 1 | 16 | 0.7650 | 0.7718 |
| 2 | 14 | 0.7555 | 0.7630 |
| **Mean** | | 0.7646 | **0.7719** |

- **Not adopted.** 0.7719 is below the 0.8032 needed, and below the `wide_12` baseline of 0.7932 by 0.021. Step b does not run, and the test split was never scored.
- **Prediction (0.775 to 0.795): missed by 0.003 on the low side.** The direction (no adoption) was right, and the model was slightly worse than I expected. No seed collapsed. Each run took 3.5 to 4 minutes.
- Reading: a second detector layer with no pooling between layers did not help and cost about 0.02. This matches the earlier tiny-CNN result (depth has not helped on Recipe D).
- **Budget used: 2 of 4.** Two candidates remain. They are not yet written and each needs a design with evidence behind it.

### A62. Budget candidate 4 (reserve slot): average the model's weights over the last epochs, design and prediction written before any code (D19, 2026-11-27) [approved by Nicholas, 2026-11-27]
Chosen by Nicholas from two options (the other was several negatives per training promoter, kept as the last slot). Budget used after this: 3 of 4. Slot 4 was declared after seeing candidates 1 to 3, as A58 allows.
- **Why this lever (evidence in the repo):** averaging 3 seeds' predictions gained about 0.010 to 0.012 over the seed mean (A59, A60), and runs inside one fold differ by up to 0.015. A large part of the remaining gap is run-to-run variance.
  Averaging weights gives one model, so it keeps the per-run score that the frozen wording "A run" needs. It adds no new information to the model.
- **Design:** after every epoch, the model that is scored is the mean of the weights saved at the ends of the last 3 epochs (fewer in the first two epochs). Training itself is unchanged. Early stopping, patience 4, at most 40 epochs and the best-epoch rule use the
  validation AUROC of the averaged weights on the centred crop. The final model is scored with shift averaging, as adopted in A60. `wide_12`, the optimiser and the crops are unchanged. The model has no normalisation layers, only convolutions, dropout and a linear layer,
  so averaging weights needs no extra statistics. The window of 3 epochs is my choice, fixed here, with no grid and no source.
- **Step a, selection on validation only:** original split, seeds 0, 1 and 2, validation AUROC averaged over 41 shifts. The baseline is the A60 step a result for the same seeds: 0.7904, 0.7989, 0.7902 (mean 0.7932). The test split is not scored.
- **Adopt if** every seed beats its baseline and the mean gain is at least 0.005 (the rule used in A60).
- **Step b, only if adopted:** the frozen 5-fold cross-validation of A59 and A60 with weight averaging and shift averaging on, 3 seeds per fold. The seed mean is the gate number (Option A), against 0.7993 for A60 and 0.80 for the gate. The ensemble is a labelled extra.
- **Prediction, written before running:** validation gain of +0.002 to +0.006, about a third of the ensemble's gain, so adoption is roughly a 40% chance. If step b runs, seed-mean test AUROC of 0.801 to 0.806.
- Code: `train_with_early_stopping(..., average_last_epochs)` in `scripts/cv_position_cnn.py` (window 1 gives exactly the earlier results, checked against the previous function), `scripts/analysis_weight_averaging.py`, `tests/test_weight_averaging.py`.
- **Unverified background:** I have not read a source for weight averaging. Any citation must be published 2021 or later.
- **If this fails:** budget used 3 of 4, and the last slot is several negatives per training promoter (the declared candidate 2). Its code exists for the tiny CNN only (`scripts/analysis_extra_negatives.py`), and the extra-pass files are on disk.

**Step a result (`data/processed/v2/weight_averaging_selection_D.json`, validation only, shift-averaged, test not scored):**

| Seed | Best epoch | Validation AUROC, A60 baseline | Validation AUROC, weights averaged over 3 epochs | Gain |
|---|---|---|---|---|
| 0 | 18 | 0.7904 | 0.7913 | +0.0009 |
| 1 | 26 | 0.7989 | 0.7996 | +0.0007 |
| 2 | 23 | 0.7902 | 0.7929 | +0.0027 |
| **Mean** | | 0.7932 | 0.7946 | **+0.0014** |

- **Not adopted.** Every seed gained, but the mean gain of +0.0014 is below the 0.005 needed. Step b does not run, and the test split was never scored.
- **Prediction (+0.002 to +0.006): missed by 0.0006 on the low side.** The direction was right and the size was smaller than expected.
- Reading: weight averaging recovers about a tenth of the ensemble's gain, not a third. The ensemble gain comes from different seeds disagreeing, and one run's last epochs are too alike for averaging to reproduce it.
- **Budget used: 3 of 4.** One slot is left: several negatives per training promoter.

### A63. Budget candidate 2 (the last slot): several natural negatives per training promoter, design and prediction written before any code (D19, 2026-11-27) [approved by Nicholas, 2026-11-27]
Chosen as the last of the 4 budget slots. Budget used after this: 4 of 4. A decision meeting follows if it fails (A58).
- **What already exists:** `scripts/make_recipe_d_v2_extra.py` built up to 4 extra natural windows per original training promoter (files `data/processed/recipe_d_v2_extra_pass1.csv` to `pass4.csv`, 5,353, 5,087, 4,911 and 4,757 windows). Same caliper box, nearest match on 96 values, no reuse or overlap
  with any earlier partner (A54). Validation and test promoters have none, so the original split stays clean and nothing needs rebuilding.
- **Evidence so far (weak):** A54 tried it on the position-blind tiny CNN only, with 2 seeds: test AUROC 0.665 at 1 negative per promoter, 0.634 at 2, 0.650 at 3 and 0.684 at 4.4 (spread up to 0.036). It has never been tried on `wide_12`.
- **Known weaknesses of the extra windows (A54):** their balance is looser (largest leftover bias 0.2 to 0.3 against 0.05 in the main build), and later passes miss GC-rich promoters (60% coverage in the top GC quarter in pass 4). Promoters with fewer negatives are weighted the same,
  so a GC pattern could be learnt from the training set that the one-to-one test set does not share.
- **Design (one configuration, no grid):** `wide_12`, the A60 training recipe and shift-averaged scoring, trained on every original training pair plus every extra window of passes 1 to 4 (about 4.4 negatives per promoter, "k=5" in A54). Positives are weighted by the
  negative-to-positive ratio so the classes stay balanced (`pos_weight` already exists in `train_epoch`). Validation and test are the original one-to-one sets. I choose k=5 because it is the only setting that moved in A54. That is my choice with no source.
- **Step 0, data checks before training, reported either way:** (a) no extra window overlaps a validation or test pair's window (by chromosome and start), (b) negatives per promoter by GC quarter, so the skew above is measured and not assumed.
- **Step a, selection on validation only:** original split, seeds 0, 1 and 2, validation AUROC averaged over 41 shifts, compared seed by seed with the A60 baseline (0.7904, 0.7989, 0.7902). Test not scored.
- **Adopt if** every seed beats its baseline and the mean gain is at least 0.005 (the rule of A60 and A62).
- **Step b, only if adopted:** the frozen 5-fold cross-validation with extras added only to training folds (validation and test inside each fold stay one-to-one). The 3,275 pairs of the original validation and test splits have no extras, so some promoters keep one negative. The seed mean
  is the gate (Option A). One run is timed first. If a run takes more than 30 minutes, seeds per fold are cut to 2 and that is logged before running.
- **Prediction, written before running:** validation gain of -0.005 to +0.008 over the baseline, so adoption is about a 20% chance. If step b runs, seed-mean test AUROC of 0.800 to 0.808.
- **Cost, unmeasured:** about 4 times the data per epoch, so roughly 15 to 25 minutes per run. Step a about 1 hour. Step b, if it runs, about 5 to 6 hours.
- **Consequence to decide before adopting, not before step a:** a Recipe D model trained on 4.4 negatives per promoter is no longer the one-to-one Recipe D of the proposal, and the other recipes (C and the rest) are one-to-one. Cross-recipe comparisons would then differ in training-set ratio. Adopting
  it means either giving every recipe the same ratio (Recipe C can generate any number, the others cannot) or logging a deviation. Step a alone does not commit to either.

Code: `scripts/analysis_extra_negatives_selection.py`, `positive_weight` in `train_with_early_stopping` (`scripts/cv_position_cnn.py`), `tests/test_extra_negatives_selection.py`.

**Step 0 result (run before any training):**
- (a) **0 of 20,106 extra windows overlap a validation or test window** (negatives by chromosome and start, positives by TSS minus 300, any overlap of the 601 letters). The original split stays clean.
- (b) **Negatives per promoter by GC quarter, lowest to highest: 4.93, 4.70, 4.23, 3.78.** The GC-richest promoters have about 23% fewer negatives than the GC-poorest, so the skew named in the design is real but moderate. Step a proceeds as declared, and the skew is a caveat for the reading of the result.

**Step a result (`data/processed/v2/extra_negatives_selection_D.json`, validation only, shift-averaged, test not scored; 26,005 negatives for 5,899 promoters, 4.41 each):**

| Seed | Best epoch | Validation AUROC, A60 baseline | Validation AUROC, 4.4 negatives per promoter | Gain | Run time |
|---|---|---|---|---|---|
| 0 | 23 | 0.7904 | 0.7953 | +0.0049 | 809 s |
| 1 | 20 | 0.7989 | 0.8009 | +0.0020 | 732 s |
| 2 | 17 | 0.7902 | 0.7982 | +0.0080 | 533 s |
| **Mean** | | 0.7932 | 0.7981 | **+0.0049** | |

- **Not adopted, by the rule as declared.** Every seed gained, but the mean gain of +0.0049 is 0.0001 below the 0.005 needed. The rule is not rounded. Step b does not run, and the test split was never scored.
- **Prediction (-0.005 to +0.008): held.** The gain is inside the range, in its upper half. The adoption chance of about 20% was a fair estimate of a close call.
- The 0.005 threshold was my choice (A60) with no source, so a 0.0001 miss is not a finding that extra negatives do not work. It is also not a pass. Only Nicholas can decide whether to run step b as an exception, and it would be logged as one.
- Runs took 9 to 13 minutes each, faster than the 15 to 25 minutes guessed. A step b of 15 runs would take about 2.5 to 3.5 hours.
- **Budget used: 4 of 4. The decision meeting of A58 is now due.**

### Evidence for the decision meeting (all Recipe D, frozen `wide_12`, one machine)
| Step | Result | Gate (0.80, seed mean) |
|---|---|---|
| A59 baseline, 5-fold CV | 0.7927 | not met |
| A60 shift averaging, 5-fold CV | 0.7993 (ensemble 0.8097) | not met, short by 0.0007 |
| A61 deeper CNN, validation | 0.7719 against 0.7932 | not adopted |
| A62 weight averaging, validation | +0.0014 | not adopted |
| A63 extra negatives, validation | +0.0049 (every seed gains) | not adopted, short by 0.0001 |

### A64. Literature search for a replacement Recipe D, and two diagnostics before building anything (D19, 2026-11-27)
Trigger: after the budget of A58 was spent with Recipe D at 0.7993 (A60), Nicholas asked for a literally different construction of the negatives that keeps the composition values of the promoters, with a source (2021 or later) and a result at least 1 point above 0.80, not near the threshold.
- **Literature search:** three agents read 14 papers; the notes are in `docs/negative_methods_literature.md`. Tourne et al. (2026) and Hadad et al. (2026) were checked by me against the raw full text. Finding: no 2021 or later paper builds human promoter negatives that are
  composition-matched, free of regulatory evidence and reported with an AUROC. Easy negatives (shuffled, GC-matched synthetic) score 0.94 to 0.99 but fall to about 63% (shuffled) on an honest test (Tourne). Natural negatives matched on length, GC and repeats were the best of five types (Tourne,
  about 86% on the honest test). Honest tasks in the literature sit around 0.77 to 0.86 for CNNs, none of them promoter tasks.
- **Consequence for Recipe C:** its 0.95 to 0.96 is the easy end. A 3-letter-pattern logistic regression already reaches 0.869 on real-versus-C (earlier finding), and the literature above says high scores on shuffled negatives are the least trustworthy kind.
- **Diagnostic 1 (`scripts/analysis_ccre_overlap.py`, validation only, test not scored; ENCODE cCRE registry V3, 1,063,878 elements, `data/raw/ccre/GRCh38-cCREs.bed`, not committed):**

| 601-letter windows | touching any cCRE | promoter-like (PLS) | enhancer-like (pELS + dELS) |
|---|---|---|---|
| real promoters (9,174 covered) | 0.764 | 0.503 | 0.393 + 0.146 |
| Recipe D negatives | **0.462** | 0.000 | 0.034 + 0.408 |
| random genome windows (20,000) | 0.220 | 0.009 | 0.032 + 0.171 |

  Recipe D negatives touch regulatory elements twice as often as random windows, mostly distal enhancer-like ones, because matching composition to promoters picks GC-rich windows. But the model does **not** score those negatives higher (2 seeds, 672 touching and 811 clean validation negatives):
  mean score 0.404 against 0.407 (seed 0, Mann-Whitney p 0.58) and 0.440 against 0.447 (seed 1, p 0.77). AUROC against clean negatives only: 0.7875 and 0.7961, against 0.7904 and 0.7989 for all negatives. The all-negatives values reproduce the A60 baselines exactly.
  **Reading: removing cCRE-touching negatives would not raise this model's AUROC, so a cleaner pool by this filter is not supported.** Limits: cCREs are an aggregate over cell types, and a model retrained on a filtered set could still behave differently (not tested).
- **Diagnostic 2 (`scripts/make_recipe_flank.py`, `recipe_flank_v1.csv`):** one window per covered promoter, 601 to 1,200 letters up or downstream on its strand with no known TSS inside (9,035 of 9,174 built). Check 1 verdict **Rejected**: the composition-only classifier separates real from flank at AUROC 0.805
  (upper 0.816, against 0.495 for Recipe D v2), with repeat content, TA dinucleotides and G in zone 2 worst. A model could pass on composition alone. Not trained, because any score would be driven by composition.
- **Outcome:** neither route yields a replacement. Open question for the decision meeting: whether more promoters (the covered set is 31% of the 29,597) would lift Recipe D, which needs a learning curve for `wide_12` first. Not run.
- **Citation gap:** the ENCODE cCRE registry paper of 2020 (Moore et al.) is older than 2021. A 2021 or later citation for the registry is needed before it is cited, and the data URL alone is listed here.

### A65. Learning curve for `wide_12`: would a bigger Recipe D give margin over 0.80? Design, decision rule and prediction written before running (D19, 2026-11-27)
Chosen by Nicholas (`curve`). Decision support, not a budget candidate (like A53), and nothing is tuned from it. Validation only, the test split is never scored.
- **Question:** the study set is 9,174 of 29,597 promoters (A47). Roughly 3.2 times more pairs would be possible only by relaxing the matching, which is unproven and a design revision. Before reading up on how to build it, measure how steeply `wide_12` improves with data.
- **Design:** `wide_12`, the A60 recipe, shift-averaged validation scoring. Training pairs (promoter with its negative) are taken as the first 25%, 50% and 75% of a random order of the 5,899 training pairs, nested, one order per seed (seed 1000 + the training seed). Seeds 0, 1 and 2. The 100% point is the A60 step a result for
  the same seeds (0.7904, 0.7989, 0.7902), which used the full set with an identical recipe, so it is not rerun. Early stopping lets small sets train until they stop improving (patience 4, at most 40 epochs).
- **Reading rule, declared now (my choice, no source):** fit a straight line of mean validation AUROC against log2(number of pairs) through the four points. Slope of at least 0.015 per doubling is **steep**. At most 0.008 is **flat**. In between is **unclear**.
  Steep would suggest about +0.025 for 1.7 doublings (3.2 times more pairs), which is an optimistic straight-line extrapolation because real curves flatten.
- **Prediction, written before running:** slope of 0.010 to 0.020 per doubling, anchored on A53 (0.016 per doubling for the tiny CNN, a different model). Points (mean validation AUROC): 25% 0.74 to 0.77, 50% 0.76 to 0.785, 75% 0.78 to 0.79. Chance of "steep": about 40%.
- **What the result would and would not show:** it shows the data-size sensitivity of this model on this matching. It does not show that a bigger set built with a looser caliper keeps the same quality (that needs Check 1 and a new build), and it does not choose among the options at the decision meeting.
- Code: `scripts/analysis_learning_curve_wide.py`, `tests/test_learning_curve_wide.py`.

**Result (`data/processed/v2/learning_curve_wide_D.json`, validation only, shift-averaged, test not scored; 100% point from A60 step a):**

| Training pairs | Share | Mean validation AUROC | Runs (min to max) | Best epochs |
|---|---|---|---|---|
| 1,475 | 25% | 0.7137 | 0.701 to 0.727 | 36, 40, 39 |
| 2,950 | 50% | 0.7616 | 0.761 to 0.763 | 38, 27, 21 |
| 4,424 | 75% | 0.7808 | 0.779 to 0.783 | 20, 28, 32 |
| 5,899 | 100% | 0.7932 | 0.790 to 0.799 | (A60) |

- **Reading under the declared rule: steep.** The straight-line fit gives +0.040 per doubling (steep is 0.015 or more). **Prediction (0.010 to 0.020 per doubling) missed**: `wide_12` is far more data-hungry than the tiny CNN of A53 (0.016).
- **Caveat that inflates the slope:** the 25% runs stopped at 36, 40 and 39 epochs against a cap of 40, and one 50% run at 38, so the small-data points are probably under-trained. Using only the last steps, the gain per doubling falls: 50% to 100% is +0.0316 for one doubling, and the
  steps in doubling units are 0.048, 0.033 and 0.030 (25 to 50, 50 to 75, 75 to 100). It is steep by the rule on any of these, and slowing down.
- **Positives, not negatives, carry the gain:** A63 gave 4.4 times more negatives with the same positives and gained only +0.005, while adding pairs (both classes) gains about 0.03 per doubling.
- **My earlier estimate of "a set about 3 times bigger" was wrong in practice.** A43 limited the population to the lowest 40% of GC (11,906 promoters) because windows rich in GC and CpG are scarce in the genome. Relaxing the cut gives, from A43's own table and without changing the
  matching rules: p45 about 9,850 pairs (+7%), p50 about 10,490 (+14%, coverage 70.5%, at the floor), p60 about 11,540 (+26%, coverage 64.4%, below the Tier 2 floor of 70%), p70 about 12,240 (+33%, coverage 58.8%, below the floor). At 0.03 per doubling, +14% is about +0.006
  and +33% about +0.012, and the added promoters are GC-richer, so the claim would change too. Pairs-with-replacement matching (one genome window serving several promoters) would raise coverage, but it is a new method with no source read, and it is not proposed here.
- **What it shows:** data size is the one lever with real size, and it is capped by the scarcity of matchable genome windows. It does not show that any way of getting more pairs exists within the matching rules.

### A66. Second search for a different Recipe D method (two more routes read, nothing recommended)
Asked by Nicholas: is there any other way to build the negative class, including non-genomic ones? Every way found falls into five families, none with a source that supports a gate-clearing, composition-matched replacement.
- **Shuffle of the promoter** (Recipe C): easy, 0.95 to 0.96, and Tourne 2026 puts shuffled negatives at about 63% on an honest test. Partial shuffle (Hadad 2026, 8 of 25 chunks) keeps 68% of the promoter in the negative. No AUROC for a CNN is reported there, so it stays an arm of the 2x2, not a replacement.
- **Natural genome window** (Recipe D, Tourne genomic and neighbor, Hadad random fragments, DeepTSS): D is already the composition-matched member. Tourne's genomic type scores about 86% but is described as having "some limited bias".
- **Mined hard negatives** (ReFeaFi 2021, PromID 2018): move the task the wrong way, harder not easier.
- **Synthetic from a letter model** (González 2025, GC-matched): 0.9885, the easy end again, and the authors warn of overfitting to synthetic data.
- **Other-class sequences** (cell-line positives, coding sequence): different question, and they give up the composition match.

Two non-negative levers also read:
- **Mouse promoters as extra training data.** The only joint human and mouse gain I found is Kelley (bioRxiv 2019, Genome Research 2020), which is older than 2021 and about CAGE tracks. Enformer (Avsec 2021, Nat Methods 18, checked in the Europe PMC full text) trains on both species but reports no single-species comparison. Cochran 2022 (Genome Research 32:512) finds cross-species TF-binding performance worse than within-species, partly from species-specific repeats. No source tests a human promoter classifier. It would also need a mouse genome, a mouse Recipe D build and an ortholog leak check.
- **Positive-unlabeled learning.** The sources found are 2008 to 2012 (none 2021 or later). SeqEnhDL 2021 uses random non-coding negatives instead.
- **Pretrained DNA language models** (DNABERT-2, Nucleotide Transformer): the 2025 benchmarks found report MCC, or AUROC on frozen embeddings, not fine-tuned AUROC on matched promoter negatives. Not a negative-construction change, and the gate is stated for a CNN.

**Result:** no replacement or extra lever is recommended. Decision still open: `pivot` or `exception`.

### A67. Decision meeting: pivot to Recipe D as in A59, gate revised to 0.75 (Nicholas, 2026-11-27)
- **Chosen:** neither `exception` (more improvement runs, judged not worth about 3 hours after four candidates) nor dropping D. Recipe D stays, with the A59 configuration only:
  region-pooled `wide_12`, centre-crop scoring, mean over seeds. Shift averaging, weight averaging, extra negatives, the deeper CNN and the ensemble are not in the final method.
- **Gate revised from 0.80 to 0.75**, because every accessible route to 0.80 has been tried (A60 to A66). A59 gives 0.7927 +/- 0.0087 across folds, 0.043 above 0.75.
- **Disclosure:** this is a post-hoc change, recorded in `docs/deviations.md` entry 12. The paper states the original gate, the miss and the revised gate (see the entry).
- **Still open weaknesses to state:** region pooling was chosen after test numbers were read (A57), the original test pairs sit inside the CV folds, and the shift value +/-20 has no rationale.
- **Next:** Hadad arms, four-negative signal maps and cross-recipe scoring on the A59 configuration, with the explanation analysis on models passing 0.75.

### A68. Plan for the Hadad arms (the "original" row of the 2x2), written before anything runs (D20, 2026-11-28)
**Purpose:** the study compares enhanced negatives (Recipe C shuffled, Recipe D natural matched) with the published ones (Hadad 2026). Only the enhanced side exists. The arms train the
same CNN on Hadad-style negatives for the same promoters, so the two rows can be compared under one training method.

| | Shuffled | Natural genome window |
|---|---|---|
| Original (Hadad 2026) | **HS**: 8 of 25 chunks of 24 letters shuffled, about 68% kept | **HF**: random fragment, same chromosome, at least 600 letters from any positive or earlier negative |
| Enhanced (this study) | **C**: block shuffle keeping letter-pair counts | **D**: matched on 96 composition values (done, A59: 0.7927) |

**Fixed for every arm:** the same 9,174 promoters (the pairs in `train_arrays_D.npz`), the same group-aware folds (fold seed 0), the A59 configuration unchanged (`wide_12`, centre crop,
3 seeds, no shift averaging, no extra negatives, no ensemble in the headline). Nothing is tuned. The architecture was chosen on Recipe D (A57), so D may carry a small selection
advantage and C, HS and HF carry none. One sentence in the paper.

**Steps (each needs its result before the next):**
0. **Read Hadad's own negatives to learn the exact rule.** Download the four test files (Zenodo 10.5281/zenodo.18188117, CC-BY-4.0, 377 MB record) into `data/raw/hadad/`. Pair each
   shuffled negative with its promoter and report: chunk size and count, whether letters are shuffled inside a chunk or chunks are swapped, what happens to the 601st letter, and the shared share
   of letters. The rule is then written to match what their data shows, not my reading of the paper. New file `scripts/analysis_hadad_shuffle_rule.py`.
1. **Build HS and HF.** New `recipes/hadad_negatives.py` (partial shuffle, fragment choice) and `scripts/make_hadad_negatives.py`, with tests. Output `data/processed/recipe_hadad_shuffle_v1.csv`
   and `recipe_hadad_fragment_v1.csv` (columns neg_id, source_promoter, split, seq), each negative inheriting its promoter's split. HF excludes all 29,597 EPDnew TSS as Hadad did and nothing
   else (not GENCODE), so it keeps the original's weakness. Checks: letter counts equal to the source for HS, about 68% unchanged positions, no N, distance rule held for every fragment.
2. **Describe them.** `scripts/check_matching.py` on HS and HF (expected to be graded Rejected for HF), reporting GC-only AUROC and the CpG gap, plus the share of HF fragments within
   1,300 letters of a known TSS and overlapping ENCODE cCREs (existing functions in `scripts/analysis_ccre_overlap.py`).
3. **Arrays.** `scripts/dump_training_arrays.py` for HS and HF (existing script), `positive_name` checked equal to `train_arrays_D.npz`, so the folds are identical.
4. **Cross-validation.** `scripts/cv_position_cnn.py --arrays ... --name C | HS | HF`, the A59 command. C uses the existing `data/processed/v2/train_arrays_C.npz`. Each arm is about 15 runs
   and up to about 80 minutes if it trains as long as D (easier tasks may stop sooner), so up to about 4 hours for three arms, one at a time, under `caffeinate`.
5. **Signal maps.** `scripts/analysis_signal_map.py` for HS and HF (C and D already exist).
6. Log the result as A69, whatever it says.

**Predictions, written before running (mean over seeds, 5-fold):**
- **HF 0.94 to 0.99.** Their own test files give GC alone 0.79 to 0.88, and CpG pairs differ by 36 against 6 per window.
- **C 0.94 to 0.97** (the full-size CNN gave 0.95 to 0.96 in A51).
- **HS 0.80 to 0.93, low confidence.** Only about a third of each window is disturbed, so it should be harder than C, but the CpG surplus in their shuffles (39.9 against 34.5) is a shortcut.
- **Order: HF and C above HS, HS above D (0.7927).** The weakest part is HS against D. If HS lands below D, partial shuffling is a harder task than matched natural windows, and that is a finding.
- **Signal maps:** HF is broad along the window and not concentrated at the start site, D is concentrated near it (A57). HS and C sit in between. Low confidence.

**Reading rule:** two arms count as different only when their means differ by more than 0.02 (about two fold SDs, A59). Smaller gaps are not interpreted.

**Not in this step:** any change to the CNN, ISM, MoDISco, Tomtom, or the explanation analysis. Arms below 0.75 would not enter it (deviation 12). Shuffled against natural and
original against enhanced are confounded with matching in each row, which is the design of the 2x2 and is stated as such.

**Assumptions to confirm in step 0:** the 601st letter (25 x 24 = 600), whether chunks are shuffled internally or swapped, the strand of HF fragments, and which chunks are chosen.

### A69. Result of the Hadad arms (A68), 5-fold cross-validation with the A59 configuration, run 2026-11-28
Same 9,174 promoters, same folds, `wide_12`, 3 seeds per fold, centre crop, mean over seeds. Files: `data/processed/v2/cv_position_cnn_{C,HS,HF}.json` (D from A59), `signal_map_{D,C,HS,HF}.json`, `signal_map_summary.json`.

| | Shuffled | Natural window |
|---|---|---|
| **Original (Hadad)** | **HS 0.923** +/- 0.003 (ensemble 0.926) | **HF 0.905** +/- 0.002 (ensemble 0.909) |
| **Enhanced (this study)** | **C 0.960** +/- 0.001 (ensemble 0.963) | **D 0.793** +/- 0.009 (ensemble 0.805) |

(+/- is the SD across the five folds.) Every arm is above the revised 0.75 gate (deviation 12), so all four are eligible for the explanation analysis.

**Against the predictions written in A68:**
- C 0.94 to 0.97: hit (0.960).
- HS 0.80 to 0.93: hit, near the top (0.923).
- HF 0.94 to 0.99: **missed low** (0.905, 0.035 under the bottom of the range). Untested explanation, offered after the fact: in this low-GC population the fragments are not as GC-poor as in Hadad's own whole-genome files
  (GC 0.412 against 0.479 for the promoters here, 0.415 against about 0.60 there), so GC separates them less.
- Order "HF and C above HS": **wrong for HF**. HS is above HF by 0.018 and in all five folds. Under the A68 reading rule (more than 0.02) this gap is not interpreted. HS above D: right, by 0.130.
- Signal maps: D concentrated at the start site, as predicted. HF is broad as predicted, and also has the highest peak at the start site. HS is **flatter than predicted**, not in between.

| Signal map, test AUROC of 3-letter patterns per 20-letter stretch | Highest (at) | Within 50 of start | Beyond 150 | All |
|---|---|---|---|---|
| D | 0.696 (+10) | 0.601 | 0.507 | 0.531 |
| C | 0.671 (-20) | 0.630 | 0.577 | 0.588 |
| HS | 0.632 (-10) | 0.611 | 0.605 | 0.606 |
| HF | 0.780 (+10) | 0.718 | 0.617 | 0.648 |

**Reading (by the A68 rule, gaps over 0.02):** C is above HS (0.037), HS and HF are above D (0.130 and 0.112), C is above D (0.167). HS against HF is not interpreted.
- D is the only arm where letter patterns away from the start site carry no information (0.507, chance). The other three show signal across the whole window (0.577 to 0.617), the pattern of a shuffle or composition artifact.
  This is consistent with the claim that matching removes shortcuts. It does not show it, since the maps use local 3-letter counts only.
- The easy arms have far smaller fold spread (0.001 to 0.003) than D (0.009), so D is also the least stable arm, which fits its lower learning ceiling (A65).

**Limits:** one architecture chosen on D (A57), 3 seeds, 5 folds, the original test pairs sit inside the folds. The HS shuffle follows the stated 8-of-25 rule, which 75% of Hadad's published negatives follow (A68 step 0).
HF excludes only EPDnew start sites as in the original, so 11.7% of its centres are within the known-start-site exclusion that Recipe D enforces.
Decisions taken without asking are in `docs/overnight_decisions_2026-11-28.md`.

### A70. The 10 CNNs per recipe: plan, choices I made alone, predictions (2026-11-28, before any run)

**Plan (Nicholas):** train the 10 CNNs per recipe first. It unlocks the explanation stage, which is the biggest risk. The notebook is `notebooks/train_10_runs.ipynb`. It is run from a terminal with `jupyter nbconvert --execute --inplace`
so the outputs are stored in it, and it can also be run by hand top to bottom. Every finished run is saved at once, so a stopped run resumes where it stopped.

**Choices I made alone (ME):**
1. **Recipes C and D only.** They are the proposal's recipes. HS and HF are not included. Adding them is one line in the notebook (`SEEDS`), about 40 more minutes per recipe.
2. **The one fixed split**, not the 5-fold design (5,899 train, 1,483 validation and 1,792 test promoters, each with its negative). The proposal's design is 10 independent seeds on its split, and D18 says the explanation set is this test split.
3. **The A59 configuration, unchanged:** `wide_12`, the training loop of `scripts/cv_position_cnn.py`, AdamW at 2e-3 with weight decay 1e-2, patience 4, at most 40 epochs, random shifts of up to 20 letters, centre-crop scoring. No shift averaging, no ensemble.
4. **Seeds 101 to 110 (C) and 201 to 210 (D)**, as in `configs/config.yaml`.
5. **C and D take turns**, so a stopped session still has the same number of runs for both.
6. **Weights saved per run** (`data/processed/v2/runs/<recipe>_seed<seed>.pt`) for the explanation stage.
7. **Notebook tooling installed** in `.venv-explain`: nbconvert and ipykernel with 43 pinned packages (appended to `requirements-explain.txt`). The existing pins did not change (checked).

**Predictions (also written in the notebook):** C 0.94 to 0.97 per run. D 0.77 to 0.81 per run with mean about 0.79. D seed spread (SD) 0.003 to 0.012. Fewer than 5 of the 10 D runs reach 0.80, and all 10 reach 0.75.

**Weakness:** the test split is the one whose test numbers were read during A56 and A57 (A67), so these scores are not a clean estimate.

**Change the same day, before any result was read (Nicholas):** he wants the full-size CNN with region pooling instead of `wide_12` (option E). The `wide_12` notebook was stopped after one finished run (C seed 101: validation 0.9605, test 0.9565, 524 seconds). That run is kept and the notebook resumes from it if it is ever run again.

**Choices I made alone for the full-size runs (`notebooks/train_10_runs_fullsize.ipynb`):**
1. **The network:** `PromoterCNN` of the original plan (three blocks of 64, 128 and 128 detectors, widths 15, 9 and 7, batch norm, max pooling by 4 after the first two) with `position_bins=12`, so the last layer pools inside 12 regions. 196,289 parameters. `models/cnn.py` was restored from git (`ee34663`).
2. **Settings:** those declared for this network in A27 (Adam 1e-3, weight decay 1e-4, batch 256, at most 30 epochs, patience 5, random shifts of up to 20 letters), not the A59 settings of `wide_12`. They were fixed before any result for this network existed, and they are not tuned.
3. **Speed:** each convolution is computed as unfold plus matmul (the method of P5), because torch's CPU convolution needed 3.6 to 4 minutes per epoch in A51. The notebook checks that both versions give the same output (difference below 1e-4, eval and train mode) before any training. The weight names and shapes are unchanged, so the saved weights load into `PromoterCNN` from `models/cnn.py`.
4. **Predictions (also in the notebook):** C 0.93 to 0.97 per run. D mean 0.72 to 0.78 and no run at 0.80. D seed spread (SD) 0.005 to 0.015. Under 10 minutes per run.
5. Same seeds, same fixed split, same interleaved order and same resume rule as the `wide_12` notebook. Results in `data/processed/v2/runs_fullsize/`.

Result: A71, below.

### A71. Result: 10 full-size CNNs with 12-region pooling per recipe (2026-11-28)

The notebook `notebooks/train_10_runs_fullsize.ipynb` ran all 20 runs in 49 minutes (94 to 294 seconds per run). The check that both convolution versions agree passed (largest output difference 5.4e-08 in eval mode, 2.2e-06 in train mode).

| Recipe | Runs | Test AUROC mean | SD between runs | Lowest to highest | Validation mean | Runs at 0.80 or above | Runs at 0.75 or above |
|---|---|---|---|---|---|---|---|
| C | 10 | 0.9373 | 0.0037 | 0.9316 to 0.9435 | 0.9391 | 10 | 10 |
| D | 10 | 0.7052 | 0.0051 | 0.6992 to 0.7152 | 0.6982 | **0** | **0** |

**Against the predictions written before the run:**
- C 0.93 to 0.97 per run: hit (all 10).
- D mean 0.72 to 0.78: **missed low** (0.705, 0.015 under the bottom of the range).
- No D run reaches 0.80: hit. (No D run reaches 0.75 either.)
- D seed spread 0.005 to 0.015: hit, at the low edge (0.0051).
- Under 10 minutes per run: hit.

**Reading.**
- Region pooling lifted the shallow network from about 0.68 to 0.79 on D but did not do the same for the full-size one (0.683 in the A51 pilot without regions, 0.705 now). Together with A61 (two layers worse than one) this says that more layers hurt D here.
- D's validation AUROC (0.698) matches its test AUROC (0.705), so this is not a quirk of the test split. D's best epoch comes early (5 to 9 of 10 to 14) and then validation stays flat, the same pattern as in A51.
- C is lower than with `wide_12` (0.937 against 0.956 for the one finished `wide_12` run, seed 101).
- The settings differ between the two networks (A27 here, A59 for `wide_12`), so the comparison is network and settings together. It does not separate the two.
- **For the gate:** no D run reaches 0.75, so lowering the gate does not rescue this network. Under the proposal's rule (runs below the gate are not explained) no D model of this network would enter the explanation stage unless a deviation says all runs are analysed.

**Open:** which network the explanation stage and the statistics use. The shallow `wide_12` reaches 0.79 on D (A59, 5-fold). Its 10 runs per recipe are not done (one finished run, C seed 101). Resuming that notebook takes roughly 2 to 3 hours.

### A72. Diagnosis: why the full-size CNN scores 0.705 on D, plan and predictions (2026-11-28, before any run)

Asked by Nicholas ("diagnose first", D only). Exploratory, not part of the headline. The notebook is `notebooks/diagnose_fullsize_vs_wide12_on_D.ipynb`.

**Design (my choice):** a 2 by 2 cross of network (full-size with 12 regions, `wide_12`) and training settings (A27 and A59), all on the fixed D split with seeds 201 to 203. The cell full-size network with A27 settings is read from the existing results. Three new cells, nine new runs. Reading rule: a factor counts if it moves the D mean by more than 0.02 (A68).

**Predictions:** the network matters more than the settings. `wide_12` with its own settings 0.77 to 0.80. Full-size with `wide_12` settings 0.70 to 0.74. `wide_12` with full-size settings 0.75 to 0.79. Reasons from the architecture: two max pools of 4 shrink the window 16 times before the regions, each last-layer feature sees about 160 letters (a region is about 47), and the network has about 196,000 parameters against about 13,600 for 5,899 training pairs. If the settings turn out to matter most, the full-size network would rise above 0.76 with `wide_12` settings and `wide_12` would fall below 0.73 with the full-size settings.

Result: A73, below.

### A73. Result of the diagnosis: the network, not the settings (2026-11-28)

Nine new runs, D only, seeds 201 to 203, in 47 minutes. The equivalence check of the convolutions passed again (7.5e-08 and 2.2e-06).

| Mean D test AUROC (3 seeds) | full-size settings | `wide_12` settings |
|---|---|---|
| **full-size network** (196,289 parameters) | 0.7091 (SD 0.0064) | 0.7215 (SD 0.0162) |
| **`wide_12`** (13,569 parameters) | 0.7689 (SD 0.0019) | 0.7904 (SD 0.0007) |

- **Network effect** (`wide_12` minus full-size): +0.060 with the full-size settings and +0.069 with the `wide_12` settings. Both count under the 0.02 rule.
- **Settings effect** (`wide_12` settings minus full-size settings): +0.012 for the full-size network (inside the rule) and +0.0215 for `wide_12` (just over).

**Against the predictions written before the run:** all hit. The network matters more than the settings. `wide_12` with its own settings 0.7904 (predicted 0.77 to 0.80). Full-size with `wide_12` settings 0.7215 (0.70 to 0.74). `wide_12` with full-size settings 0.7689 (0.75 to 0.79). The refuting outcome (full-size above 0.76, `wide_12` below 0.73) did not occur.

**Reading.**
- The full-size network peaks early (best epoch 5 to 9) and then overfits, with either set of settings. The best it reached on D in any run was 0.7401. It does not reach 0.75, so the gate question cannot be rescued by its training settings.
- `wide_12` with the full-size settings reached the 30-epoch cap in all three runs (best epoch 30 of 30), so it was still improving. Part of its +0.0215 settings effect is therefore only the shorter training, not the optimiser.
- **Not separated:** why the full-size network is worse. Blurring by the two max pools (a window shrunk 16 times, features that see about 160 letters against regions of about 47) and too much capacity for 5,899 pairs both fit the result. A test would be the full-size network without the max pooling (a smaller network of the same depth is the other candidate). Neither was run.
- Three seeds per cell, and `wide_12` is the only network of the two tuned on D (A67).

**Decision (Nicholas, 2026-11-28):** use `wide_12` only for the statistics and the explanation stage. The full-size result gets one sentence in the paper under deviation 11. The 19 missing `wide_12` runs were started at 18:09 (`notebooks/train_10_runs.ipynb` resumes from its one finished run), result in A74. Open: ask the lecturer whether the course rewards model depth. If it does, the two-layer `deep_12` (about 35,000 parameters) is the middle option.

### A75. One run of `deep_12` on D (2026-11-28, asked by Nicholas)

`notebooks/try_deep_12_on_D.ipynb`: the two-layer position-aware CNN (34,977 parameters, 12 regions, no pooling between its layers), D seed 201, the fixed split, the A61 settings (AdamW 2e-3, weight decay 1e-2, patience 4). Exploratory, one run.

**Result:** test 0.7948, validation 0.7879, best epoch 28, 464 seconds. For the same split and seed, `wide_12` gave 0.7909 and the full-size CNN 0.7152.

**Against the prediction (0.75 to 0.79):** missed slightly high. The difference from `wide_12` (0.004) is inside the 0.02 rule.

**Reading.** In A61 `deep_12` was 0.02 lower than `wide_12` on validation. This run does not show that. One seed cannot settle it. It is also a hint about the full-size network: `deep_12` has two layers and 2.6 times the parameters of `wide_12`, yet it learns D. The full-size network has three layers and a 16-times shrinking by max pooling before its regions. So the shrinking (blurred regions) fits the failure better than depth or size alone. Still untested. If `deep_12` were used for the final runs, the reason must be its depth, not this one score, because choosing between two networks after seeing test scores is another post-hoc choice.

**Seeds 202 and 203 (same notebook, now `notebooks/try_deep_12_on_D.ipynb`), prediction written before: each seed within 0.02 of `wide_12`, three-seed mean 0.77 to 0.80. Hit.**

| Seed | `deep_12` test | `wide_12` test | Difference |
|---|---|---|---|
| 201 | 0.7948 | 0.7909 | +0.0038 |
| 202 | 0.7916 | 0.7907 | +0.0008 |
| 203 | 0.7855 | 0.7896 | -0.0040 |
| mean | 0.7906 | 0.7904 | +0.0002 |

Validation means 0.7810 for `deep_12` and 0.7873 for `wide_12`. Best epochs 13 to 28 for `deep_12`, 17 to 31 for `wide_12`. Runs took 218 to 464 seconds with 3 threads next to the `wide_12` job.

**Reading:** on D, the two-layer network scores the same as `wide_12` (differences of 0.004 or less, inside the 0.02 rule). Depth costs nothing on D when the layers are not separated by max pooling. Not tested: `deep_12` on C, and 10 runs per recipe. If the lecturer says model depth is graded, `deep_12` can replace `wide_12` for about 2 hours of training. Until then `wide_12` stays, because its history (A56 to A67) is already documented and 5 of its 20 runs are done.

### A74. Result: 10 `wide_12` CNNs per recipe (2026-11-28)

The notebook `notebooks/train_10_runs.ipynb` finished all 20 runs. The first run (C seed 101) came from the earlier interrupted session (524 seconds), the other 19 were trained from 18:09 to 19:28. The 20 weight files are in `data/processed/v2/runs/` for the explanation stage.

| Recipe | Runs | Test AUROC mean | SD between runs | Lowest to highest | Validation mean | Runs at 0.80 or above | Runs at 0.75 or above |
|---|---|---|---|---|---|---|---|
| C | 10 | 0.9574 | 0.0012 | 0.9557 to 0.9592 | 0.9613 | 10 | 10 |
| D | 10 | 0.7886 | 0.0025 | 0.7828 to 0.7914 | 0.7864 | **0** | **10** |

**Against the predictions written before the runs:**
- C 0.94 to 0.97 per run: hit.
- D 0.77 to 0.81 per run, mean about 0.79: hit (0.7886).
- D seed spread (SD) 0.003 to 0.012: **missed low** (0.0025, just under the bottom).
- Fewer than 5 of 10 D runs reach 0.80: hit (none do).
- All 10 D runs reach 0.75: hit.

**Reading.**
- D misses the original gate of 0.80 in every run, by 0.011 on average, and clears the revised 0.75 in every run.
- **What this does to the proposal's rules:** at 0.80 no D run would be explained and D would have none of the 8 eligible runs per recipe that the statistics need, so H1 could not be tested as written. At 0.75 all 10 D runs are eligible. The gate decision (0.80 or 0.75, or a stated deviation that all runs are analysed) is therefore no longer optional for the explanation stage. It is still open.
- The seed spread is small (0.0025 for D, 0.0012 for C). The runs differ little from each other, which is good for the agreement statistics, since it separates a recipe effect from seed noise.
- **Weakness carried over (A67):** the network was found on D with test numbers in view, and the test split is the same split.

The full-size CNN result (A71) stays as one sentence under deviation 11, and `deep_12` (A75) stays available if depth is graded.

### A76. The explanation stage on the 20 `wide_12` models: plan, choices I made alone, predictions (2026-11-28, before any map)

**Plan (Nicholas: "explain"):** run the proposal's fallback first, the rank correlation of ISM importance maps between runs, because the motif-grouping route (TF-MoDISco and Tomtom) failed its first trial and the control model looked as good (P13). MoDISco and Tomtom are not dropped. They come after.

**Notebooks:** `notebooks/explain_importance_maps.ipynb` (the maps, running) and, after it, `notebooks/explain_within_recipe_agreement.ipynb`.

**Choices I made alone (ME):**
1. **Maps for all 1,792 test promoters** with every model (D18, decided by Nicholas), importance as in the proposal (mean signed score drop over the three other letters), computed with the existing `explain/ism_importance.py`. A timing test before the notebook showed the fast path equals a one-letter-at-a-time check to 1.7e-06. About 10 minutes per model.
2. **Spearman as the proposal defines it:** computed for each test promoter between two runs' 561-position maps, then averaged over promoters (not one rank over all values pooled, which `spearman_matrix` in `stats/agreement.py` would do).
3. **One label-shuffled control,** trained on D (seed 401 from `configs/config.yaml`), with real validation and test labels, run through the same maps.
4. **The C-versus-D comparison is withheld.** The first analysis notebook computes only within-recipe agreement, the control's agreement and the margin delta, which the proposal says is computed from within-recipe pairs only. The gap G and its tests (the H1 test) wait for a separate notebook, after the gate decision (0.80 or 0.75, or a deviation) is recorded. Reason: at 0.80 no D run is eligible, so running the test first and recording the rule afterwards would be a post-hoc choice.
5. **Chunks:** the maps are computed in 8 chunks of promoters, chunk 0 for every model first, so a first look at feasibility is possible after about 30 minutes.

**Predictions (also in the notebook):** within-recipe agreement C 0.40 to 0.80 and D 0.20 to 0.60. The control agrees with real runs at 0.00 to 0.25, test AUROC 0.45 to 0.55. Within-recipe agreement beats the control's by at least 0.10 in both recipes, otherwise the measure alone cannot tell learned structure from chance. About 10 minutes per model.

Result: A77, below.

### A77. First look: within-recipe agreement of the importance maps (PROVISIONAL, chunk 0 only, 224 of 1,792 promoters, 2026-11-28 20:05)

Chunk 0 of the maps was finished for all 21 models after 27 minutes. The label-shuffled control scored test 0.5135 (validation 0.5202), inside the predicted 0.45 to 0.55. `notebooks/explain_within_recipe_agreement.ipynb` was run on those 224 promoters. The maps notebook keeps computing the other 7 chunks (about 3.5 hours). The numbers below are provisional and will be replaced by the complete ones. No C-versus-D value was computed.

| Pair group | Pairs | Mean Spearman agreement | SD | Lowest to highest |
|---|---|---|---|---|
| C with C | 45 | 0.8525 | 0.0070 | 0.838 to 0.870 |
| D with D | 45 | 0.6045 | 0.0117 | 0.578 to 0.626 |
| control with C | 10 | 0.0005 | 0.0025 | -0.003 to 0.005 |
| control with D | 10 | 0.0153 | 0.0030 | 0.011 to 0.020 |

**Against the predictions written before any map:**
- Within-recipe agreement C 0.40 to 0.80: **missed high** (0.85).
- Within-recipe agreement D 0.20 to 0.60: **missed, just above the top** (0.6045).
- Control agreement 0.00 to 0.25: hit (0.0005 and 0.0153).
- Control test AUROC 0.45 to 0.55: hit (0.5135).
- Within-recipe agreement beats the control's by at least 0.10: hit, by 0.85 for C and 0.59 for D.

**Reading.**
- The rank correlation of importance maps works as a measure. Runs trained on real labels agree far above a model with no signal, so the measure sees learned structure. This is the fallback the proposal names, and on this first look it is usable, which lowers the main risk of the explanation stage (F7).
- C runs agree with each other much more (0.85) than D runs do (0.60). Both are tight across pairs (SD 0.007 and 0.012), so run-to-run noise is small next to that difference between recipes.
- **A note on the margin delta:** the proposal sets delta at half the SD of the pooled within-recipe pairs, clipped to 0.03 to 0.10. Here that SD is 0.125, which gives delta 0.0625. That SD comes mostly from the gap between the C level and the D level (0.85 against 0.60), not from run-to-run noise (0.007 and 0.012 inside each group). So delta is set by how different the two within-recipe levels are. This is how the rule is written and I have not changed it. It matters for the equivalence test, so it should be looked at before the H1 test is run.
- **Caveat:** high agreement shows that two models respond to the sequence in the same way. It does not show that the shared pattern is a promoter motif. That is what TF-MoDISco, Tomtom and the position controls are for.

**Open:** the complete numbers, the gate decision, then the H1 test notebook (gap G and its tests), then MoDISco and Tomtom.

### A78. Complete maps and within-recipe agreement on all 1,792 promoters (2026-11-29, replaces the provisional A77 numbers)

The maps notebook (`notebooks/explain_importance_maps.ipynb`) finished all 8 chunks for all 21 models (20 networks plus the control). The fast ISM path equalled the one-letter-at-a-time check to 1.1e-06 to 1.8e-06 on three promoters. It took about 5 hours in all, slower than the 3.5 hours estimated, because the Mac was shared with other work at times. `notebooks/explain_within_recipe_agreement.ipynb` was rerun on the complete maps. No C-versus-D value was computed.

| Pair group | Pairs | Mean agreement | SD | Lowest to highest |
|---|---|---|---|---|
| C with C | 45 | 0.8508 | 0.0070 | 0.8366 to 0.8671 |
| D with D | 45 | 0.6039 | 0.0118 | 0.5756 to 0.6262 |
| control with C | 10 | -0.0033 | 0.0018 | -0.0061 to -0.0004 |
| control with D | 10 | 0.0138 | 0.0033 | 0.0077 to 0.0181 |

- The complete numbers match the provisional ones from 224 promoters (C 0.8525, D 0.6045). The first look was stable.
- **Against the predictions:** C within-recipe 0.40 to 0.80: missed high (0.85). D within-recipe 0.20 to 0.60: missed just above the top (0.6039). Control agreement 0.00 to 0.25: hit. Within-recipe beats the control by at least 0.10: hit (by 0.854 for C and 0.590 for D). Time about 10 minutes per model: the compute alone matched, the wall time did not.
- **Margin delta** by the proposal's rule (half the SD of the 90 pooled within-recipe values, clipped to 0.03 to 0.10): SD 0.1245, delta 0.0623. As noted in A77, the SD comes mostly from the gap between the C level and the D level, not from run-to-run noise (0.0070 and 0.0118 inside each group). The rule is unchanged.
- Every C run agrees with its peers at 0.842 to 0.857 and every D run at 0.592 to 0.612, so no single run is an outlier.
- **Still open:** the gate wording (no decision recorded), then the H1 test notebook (gap G, permutation test, equivalence test, and the position controls), then the TF-MoDISco and Tomtom route as a second look.

### A79. Strict-subset sensitivity runs and the generator probe: plan (2026-11-29, before any run)

**Asked by Nicholas** after the push to the repository. Two checks, in this order.

**1. Strict subset (`notebooks/train_10_runs_strict_subset.ipynb`).** The saved check of the strict D build (`recipe_d_v2_tier1.csv`, 4,529 promoters) shows it met every similarity limit at the strict level and was rejected on coverage alone. The saved check of the 9,174 build (the main one) also met every similarity limit at the strict level, so only its coverage (31% of all promoters) is at the looser level. The strict subset is therefore not better matched (worst standardised difference 0.033 against 0.021, lookalike-spotter 0.505 against 0.509). Nicholas's idea was to use only the best-matched pairs. This run tests what that costs and buys: 10 `wide_12` networks per recipe, same settings and seeds, on the 4,529 promoters (train 2,923, validation 749, test 857, C cut to the same promoters, 4,528 of them also in the main set). Arrays built with `scripts/dump_training_arrays.py` into `data/processed/v2/strict/`. **Predictions (also in the notebook):** D mean 0.72 to 0.77 (about 0.75, from the learning curve for half the data), C 0.94 to 0.96, no D run at 0.80, D spread 0.004 to 0.015, under 5 minutes per run.

**2. Generator probe (not started).** Nicholas's idea: instead of searching the genome for partners, generate a sequence whose statistics match the promoter's, with no coverage limit. If it beats D on independent checks it could replace D. My notes before building anything:
- A sequence that matches the promoter's pair statistics exactly is what Recipe C already is (a shuffle inside blocks). A generator is therefore a different sampling of the same constraint set, and it can carry the same artifacts (a plain program separates a genome window from its own shuffle at AUROC 0.87).
- The decisive, cheap test is the fingerprint test of the proposal: train a network to tell the synthetic fake from natural genome windows of matched composition (D). About 0.5 means the synthetic fake is as natural as D. High means it carries artifacts. The same test on C against D gives the baseline. The arrays for C against D v2 are built (`data/processed/v2/train_arrays_F2.npz`, C as class 1, D v2 as class 0).
- "Beats D" must be judged by that fingerprint and by independent similarity checks, not by a higher AUROC against real promoters, because a higher AUROC means easier fakes.
- Design choices still open: the generator (a Markov chain sampled many times and filtered through the existing 12-value tolerance and nearest-on-96 selection, or annealing), and the order of the chain.

Result of the strict subset: A80 below. Generator probe: A81, after its runs.

### A80. Result: 10 + 10 `wide_12` networks on the strictly matched subset (2026-11-29)

`notebooks/train_10_runs_strict_subset.ipynb`, 4,529 promoters (train 2,923, validation 749, test 857). The runs were interrupted twice by the laptop sleeping and resumed from the saved runs, so the notebook output shows "already done" for the first runs and their numbers are in the saved files and the tables.

| Recipe | Runs | Mean test AUROC | SD | Range | Runs ≥ 0.80 | Runs ≥ 0.75 | Main experiment mean |
|---|---|---|---|---|---|---|---|
| C | 10 | 0.9458 | 0.0017 | 0.9438 to 0.9483 | 10 | 10 | 0.9574 |
| D | 10 | 0.7590 | 0.0053 | 0.7493 to 0.7711 | 0 | 9 | 0.7886 |

**Against the predictions written before the runs:**
- D mean 0.72 to 0.77, about 0.75: hit (0.759). The drop from the main experiment is 0.030, close to the 0.04 the learning curve gives for half the data.
- C mean 0.94 to 0.96: hit (0.9458). No D run at 0.80: hit.
- D spread 0.004 to 0.015: hit (0.0053).
- Fewer than half of the D runs reach 0.75: **missed**. Nine of ten do.
- Under 5 minutes per run: mostly hit. A few runs took 5 to 7 minutes while the Mac was shared with other work.

**Reading.** Using only the strictly matched pairs does not raise the score. It lowers D by 0.03 and C by 0.01, as expected for half the data, and the strict build was not better matched on any similarity criterion (A79). So the strict subset buys nothing measurable in quality and costs half the data. The learnability of C and D is therefore stable across the two builds. Whether the agreement between networks also is stable needs the importance maps of these 20 networks, which are not computed. The test sets differ (857 and 1,792 promoters), so the comparison is indicative.

### A81. Result of the generator probe: synthetic fakes carry artifacts (2026-11-29)

**What was built** (`notebooks/generator_probe_build.ipynb`, with `recipe_E_k2.csv` and `recipe_E_k5.csv` in `data/processed/`). For each of the 9,174 study promoters, a synthetic 601-letter window with the promoter's G, C and CpG counts in each of the three zones matched **exactly**, and the repeat mask copied (so all 12 matched counts are exact). The other letters come from a Markov chain (order 2 or order 5) fitted on natural D windows of the train split only, sampled at temperature 1 under the exact-count constraint, so the fake is as natural as an order-k chain can make it. The working definition of a shortcut was Nicholas's: only the four make-up measures are matched, everything else is left free. All 9,174 fakes hit every count exactly for both orders (prediction hit), in 84 and 125 seconds. Their mean log-likelihood per letter under the chain is within 0.008 of natural D windows (prediction hit).

**What was tested** (`notebooks/generator_probe_networks.ipynb`, 3 seeds each, `wide_12`, the fixed split):

| Task | Mean test AUROC | Range | Predicted |
|---|---|---|---|
| Fake order 2 against natural D (fingerprint) | 0.9413 | 0.9393 to 0.9427 | 0.65 to 0.90, **missed high** |
| Fake order 5 against natural D (fingerprint) | 0.9190 | 0.9172 to 0.9206 | 0.55 to 0.80, **missed high** |
| Scrambled C against natural D (reference) | 0.9403 | 0.9395 to 0.9407 | 0.85 to 0.97, hit |
| Real promoter against fake order 2 | 0.9639 | 0.9628 to 0.9648 | 0.75 to 0.92, **missed high** |
| Real promoter against fake order 5 | 0.9615 | 0.9606 to 0.9622 | 0.75 to 0.92, **missed high** |

For comparison, the main experiment gave real against D 0.7886 and real against C 0.9574. Seed spread was 0.002 or less (prediction hit).

**Verdict by the rule fixed before the runs:** both orders **carry artifacts** (fingerprint above 0.75, and real against fake far above D's 0.7886 plus 0.05).

**Reading.**
- A network tells the synthetic fakes from natural D windows about as easily as it tells the scrambled C from them (0.92 to 0.94 against 0.94). Raising the chain order from 2 to 5 lowers the fingerprint by only 0.022. The synthetic fakes are as easy a negative as C (0.96).
- What is missing is structure beyond what an order-5 Markov chain holds (longer-range and repeat-like structure of natural DNA). A network finds it with ease.
- **This supports a point for the paper:** both synthetic kinds of fake (scrambled and generated) are easy, and only natural windows give a harder task. The generator as built is therefore not a replacement for D.
- **Not tested:** a richer generator (a trained deep generative model, or a natural window with a few letters edited to hit the counts). The first needs much more work. The second cannot reach GC-rich promoters, which was the reason to look for a generator.
- All 15 runs were run after the laptop's sleep froze the first attempt, and resumed from the saved runs. Nothing from this check is pushed.
- **Correction after Nicholas's challenge (2026-11-30):** the verdict above applied a reading rule that I wrote myself (a good negative must be as natural and as hard as D). The project's own criteria are matching, coverage and the learning gate, and the generator passes all three (exact match, 100% coverage, 0.96 against the 0.80 gate). "Easy" is not a valid reason to reject a recipe. What the fingerprint shows is that the network can separate the fakes from natural DNA, which matters for what an E-trained network learns, not for whether E may be used. The right test is transfer to natural negatives (A82). The generator route is reopened until that test is done.

### A82. Cross-recipe scoring of the 20 main networks (2026-11-30)

`notebooks/cross_recipe_scoring.ipynb`: each of the 20 `wide_12` networks (10 trained against C, 10 against D) scored on the test set of both recipes (the same 1,792 real test promoters, only the fakes differ). No training.

| Trained against | Scored against C windows | Scored against D windows |
|---|---|---|
| C (10 networks) | 0.9574 (SD 0.0012) | **0.6214** (SD 0.0043) |
| D (10 networks) | **0.7762** (SD 0.0051) | 0.7886 (SD 0.0025) |

**Against the predictions written before the run:** the diagonal equals the main experiment (hit). C networks on D windows 0.55 to 0.75 (hit, 0.621). D networks on C windows 0.80 to 0.95 (**missed low**, 0.776, slightly below their score on D). Spread under 0.02 everywhere (hit).

**Reading.**
- Transfer is asymmetric. A network trained against C falls from 0.957 to 0.621 on natural D windows (-0.336), so most of its score is a cue that natural windows do not carry, and only a small part transfers (0.62 is above chance). A network trained against D loses almost nothing on C windows (-0.013), so what it learned works against both kinds of fake.
- A high score on a network's own recipe therefore does not show that it learned promoter features that hold up against other negatives. Transfer to natural negatives does.
- **Open:** how an E-trained network transfers (answered in A83, below). The transfer test is descriptive. It does not decide whether E is used.

### A83. Result: 10 `wide_12` networks trained against the generated fakes (Recipe E, order 5) (2026-12-02)

`notebooks/train_10_runs_generator.ipynb`: seeds 501 to 510 (chosen here, since the config has none for E), same network, loop and settings as C and D, the fixed split, 46 minutes for all 10. Weights are saved in `data/processed/v2/runs_E5/`. The first run in the earlier probe saved no weights, so these are new runs. Each network was also scored on the C and D test sets (descriptive transfer, not a gate).

| Trained against | Scored on C windows | Scored on D windows | Scored on E windows |
|---|---|---|---|
| C (10 networks) | 0.9574 | 0.6214 | not computed |
| D (10 networks) | 0.7762 | 0.7886 | not computed |
| **E (10 networks)** | **0.6750** (SD 0.0083) | **0.6797** (SD 0.0047) | **0.9602** (SD 0.0011, range 0.9586 to 0.9620) |

**Against the predictions written before the runs:** own score 0.95 to 0.97 (hit). Transfer to D windows 0.55 to 0.80 (hit, 0.680, between the C networks' 0.621 and the D networks' 0.789). Transfer to C windows 0.80 to 0.97 (**missed low**, 0.675). Spread under 0.02 (hit). About 5 minutes per run (hit).

**Reading (descriptive).**
- The E networks score 0.96 on their own fakes and transfer modestly: 0.680 on natural D windows, a little better than the C networks' 0.621 and well below the D networks' 0.789.
- They do not carry over to C windows either (0.675, against 0.776 for the D networks). I expected them to, since C windows are also synthetic. So what they use is specific to the generated fakes, and the C networks' cue and the E networks' cue are not the same one.
- The 0.68 on natural windows is above chance, so part of what they learned is real promoter signal.
- The E networks were not scored on the other recipes' fakes in the other direction (C and D networks on E windows). That 3 by 3 table is not complete.

**Next:** importance maps for these 10 networks (about 10 minutes each), then agreement within E, then the analysis plan for all three recipes before any between-recipe number.


### A84. Result: the recipe-to-recipe test, three comparisons (2026-12-02)

`notebooks/h1_recipe_to_recipe_test.ipynb`, run exactly as fixed in `docs/h1_analysis_plan.md` (committed before any between-recipe value existed). Nothing in the plan was changed after the result. Saved: `data/processed/v2/h1_recipe_to_recipe_result.json`. All 30 importance maps (C 101 to 110, D 201 to 210, E5 501 to 510) were used, 1,792 test promoters each. First, within E (`explain_within_recipe_agreement.ipynb`): E with E 0.8432 (SD 0.0038), control with E 0.0145.

Mean agreement (diagonal: within a recipe, other cells: between two recipes):

| | C | D | E |
|---|---|---|---|
| C | 0.8508 | 0.2101 | 0.0707 |
| D | 0.2101 | 0.6039 | 0.2450 |
| E | 0.0707 | 0.2450 | 0.8432 |

| Comparison | Status | Gap G | 95% interval | p (exact permutation) | delta (rule) | Outcome at rule / 0.03 / 0.10 |
|---|---|---|---|---|---|---|
| C with D | main test of H1 | +0.5173 | +0.5100 to +0.5253 | 1.08e-05 | 0.0623 | different / different / different |
| C with E | exploratory | +0.7763 | +0.7693 to +0.7835 | 1.08e-05 | 0.0300 | different / different / different |
| D with E | exploratory | +0.4785 | +0.4700 to +0.4874 | 1.08e-05 | 0.0603 | different / different / different |

1.08e-05 is the smallest p-value this test can give (the observed split is the most extreme of all 184,756 relabellings). Raw p-values. Under the stricter 0.0167 threshold for three comparisons read as one family, all three still hold.

**Against the predictions written before the run:**
- Hit: E with E inside 0.55 to 0.90. All three comparisons `different` with p under 0.001, G positive in all three. Delta C with D 0.0623. Delta for the E comparisons between 0.03 and 0.10 (C with E is exactly at the lower clip limit). No `different_within_margin`.
- **Missed low:** between-recipe agreement. C with D 0.210 (predicted 0.35 to 0.65), C with E 0.071 (predicted 0.30 to 0.70), D with E 0.245 (predicted 0.30 to 0.70).
- **Missed high:** the gap G for C with D, +0.517 (predicted 0.05 to 0.35).

**Reading.**
- Networks trained against one recipe agree on which letters matter far more than they agree with networks trained against another recipe. This holds for every pair, and at both ends of the margin range.
- C and E networks each agree with their own recipe at about 0.85, and with each other at 0.07, close to the label-shuffled control's level (about 0.01). Whatever they use is specific to the recipe, and the two recipes' cues are not shared.
- D agrees with the others the most (0.21 and 0.245), which fits the cross-scoring result (A82, A83): D networks transfer best.
- The size of G for C with D is partly the level difference between C (0.85) and D (0.60) within-recipe agreement, because G is the within mean minus the between value. The comparison is "different" for either reading, but the size of G alone is not a measure of how much promoter signal is shared.
- What this does not show: that any recipe's networks found promoter motifs. High agreement could be a shared use of recipe-specific cues. The motif second look and the position controls are separate and not run.

**Not done, and not part of this test:** motif route, masking controls, strict-subset maps, Hadad arms.


### A85. Result: the motif route, first look at one D, one C and one E network (2026-12-03)

`notebooks/motif_second_look_tata_check.ipynb` and `notebooks/motif_second_look_c_and_e.ipynb`. The pass rule was fixed before the run: the TBP or TATA among the top 3 matches at q at most 0.1, median position between -40 and -20, at least half of the examples from TATA promoters. The earlier small trial (Phase 2) had failed this kind of check (26 of 26 patterns against 10 of 11 for a control). With the rule fixed first, one D network passed and the saved D-trained control did not. A second pass found it in one C network (seed 101) and not in one E network (seed 501). One seed each, so it says nothing about the other seeds, and the C and E checks reused the D control because it existed (A86 replaces that).

### A86. Result: motif route on all 30 networks, controls per recipe, and the family comparison (2026-12-04 to 2026-12-05)

Order set by Nicholas. Each step has its own notebook, with the plan and predictions written before any run.
- **Step 1, `notebooks/motif_controls_per_recipe.ipynb`:** 30 shuffled-label controls (10 per recipe). 0 of 30 recover the TBP (upper limit 26% per recipe, 9.5% pooled). Test AUROC 0.478 to 0.541, largest mean score 0.0200.
- **Step 2, `notebooks/motif_real_networks_step2.ipynb`:** TBP recovered in C 8 of 10, D 7 of 10, E 0 of 10. Median position -27.5 in every network that passed. E equals its controls on this count, which does not show that E ignores the TATA box.
- **Step 3, `notebooks/motif_family_table.ipynb` and `notebooks/motif_compare_30_networks.ipynb`:** family sets from JASPAR's own labels (Nicholas chose this, Jovanney's mapping would replace it). As planned, C with D is Different (G +0.258, p 4e-05). With Check A (drop families that 3 or more controls produce) it is Inconclusive (G +0.095). D with E is Different under both. Sets are tiny (1 to 4 families) and 36 of 60 are empty after Check A. Nothing was changed after the result.
- **The step 3 main outcome is not robust to the noise filter.** The clearer motif result is the step 2 count. The wording in the paper must say so.
- **Wrong predictions, kept as written:** family table time (1,070 s against about 6 minutes), set size, G, shared families.
- **Plan error corrected before the family table was built:** the local JASPAR file has no family column, so the table was fetched from the JASPAR API (`data/raw/jaspar/jaspar2026_core_vertebrates_families.csv`, git-ignored, the notebook rebuilds it in about 18 minutes).

### A87. Result: position controls, masking the central 100 letters (2026-12-09)

`notebooks/position_controls_mask_centre.ipynb`, plan and predictions written first. Masked letters are code 4 (all zeros). The unchanged `tiny_cnn.one_hot` only accepts 0 to 3, so the notebook replaces it for the session and asserts it is identical for 0 to 3. No existing file was edited.
- **A, test-time masking:** C 0.957 to 0.931, D 0.789 to 0.737, E 0.960 to 0.936. Only the centre kept: 0.798, 0.686, 0.796.
- **B, agreement outside the centre (461 positions):** all three comparisons Different, C with D G +0.534. The all-position values were reproduced to 4 decimals first.
- **C, 30 networks trained with the centre masked (same seeds):** C 0.933, D 0.739 (0 of 10 at 0.75), E 0.939, within 0.003 of part A.
- **Misses:** D masked 0.737 (predicted 0.55 to 0.72), E part C 0.939 (0.70 to 0.92), D random-letter gap 0.032 (within 0.03), E agreement not lower outside the centre. Time: about 4 hours for part C against 40 to 50 minutes planned (corrected before the run).
- **Reading:** the recipe difference is not tied to the gene-start region. It does not show that the agreement reflects promoter structure.

### A88. Result: importance maps for the strict-subset networks (2026-12-09)

`notebooks/h1_strict_subset_sensitivity.ipynb`. 20 strict C and D networks explained on the 857 strict test promoters (a subset of the 1,792, identical windows). Holds means the same outcome category as the main result: Different. Strict: within C 0.862, within D 0.601, between 0.240, G +0.492, p 1.08e-05, Different at 0.03, the rule (0.0658) and 0.10. Main networks on the same 857: G +0.516. Misses: within C above my range and not lower than main, within D 0.0008 over my ceiling, run time about 2.2 hours (predicted 2.5 to 3.5).
