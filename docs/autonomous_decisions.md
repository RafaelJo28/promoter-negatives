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
| 2.1, 2.2 explanation pipeline, CPU | ran end to end, **feasibility check 3 NOT met** (A38) |
| 3.1 CNN and training script | done, tested |
| 5.1 to 5.3 queue, monitoring, service | done, tested on CPU, not on GPU servers |
| 3.2, 3.3, 3.5, 4.1, 5.4 | not attempted (GPU, L2). 3.4 cannot happen before 3.2 and 3.3 |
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
| No exclusion at all (a ceiling, not a valid rule) | 32.5% (63.6 / 29.7 / 20.8 / 16.1) | 72.4% (94.0 / 78.5 / 67.5 / 50.1) |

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
