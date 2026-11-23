# Nicholas's work plan

Written 2026-11-22. Ordered by dependency: each phase needs the one above it.
Times are working time, not wall-clock, and assume no failures.

Legend: **[S]** can finish in the current working session. **[N]** needs a new
session. **[G]** needs the GPU servers.

---

## Phase 1 — Recipe D construction

The core of Nicholas's part. Everything else waits on it.

| # | Step | Est. | Where |
|---|---|---|---|
| 1.1 | GENCODE v50 TSS extraction, merged with EPDnew into exclusion intervals | 30 min | **[S]** |
| 1.2 | Candidate pool: tile hg38 into non-overlapping 601-letter windows, drop N and TSS-adjacent, compute 12 zone features, write feature table | 2 h code + ~45 min run | **[S]** |
| 1.3 | Extended `check_matching.py`: G and C separate, quartiles, 64 dinucleotides, KS 0.04/0.08, composition classifier with 50-letter bins, coverage, Tier 1/Tier 2 verdicts | 4 h | **[S]** if time |
| 1.4 | Pilot on the train split only: chance-gap yardstick from two random halves of the real promoters, candidate counts per GC quartile, sensitivity check against a set shifted 0.20 SD | 3 h | **[N]** |
| 1.5 | Freeze: rewrite `decision_rules.md` to the proposal protocol, fill the `null` values in `configs/config.yaml`, commit, tag `rules-frozen` | 1 h | **[N]** |
| 1.6 | Recipe D selection: nearest neighbour on 12 standardized values, hardest promoters first, no candidate reused, Tier 1 caliper | 3 h code + 1 h run | **[N]** |
| 1.7 | Check 1 on Recipe D. If Tier 1 fails, rebuild once at Tier 2 | 1 h per build | **[N]** |
| 1.8 | Coverage fallout: tell Jovanney the unmatched count, regenerate Recipe C and the split if promoters are dropped | 1 h | **[N]** |

Phase 1 output: `data/processed/recipe_d_v1.csv`, `check1_D.json`, a frozen
`decision_rules.md`, and the `rules-frozen` tag.

---

## Phase 2 — Prove the explanation pipeline works

| # | Step | Est. | Where |
|---|---|---|---|
| 2.1 | Install tangermeme, tfmodisco-lite, tomtom-lite, fetch JASPAR 2026 | 2 h | **[N]** |
| 2.2 | End-to-end mini run on a tiny CNN: ISM, MoDISco, Tomtom, recover the TATA box about 30 letters upstream | 1 day | **[N]** |
| 2.3 | GPU servers: containers start, PyTorch sees the RTX 5080s, shared storage question answered | 1 day | **[N][G]** |

This is proposal feasibility check 3. Doing it on a tiny model before the real
runs is what stops a pipeline fault from being discovered after 20 trainings.

---

## Phase 3 — Models

| # | Step | Est. | Where |
|---|---|---|---|
| 3.1 | CNN architecture and training script, 561-letter random crops, fixed centre crop for evaluation | 1 day | **[N]** |
| 3.2 | Pilot: real-vs-C and real-vs-D each reach test AUROC >= 0.80 (feasibility check 2) | 1 day | **[N][G]** |
| 3.3 | Three-run stability check on one recipe (feasibility check 4) | 4 h | **[N][G]** |
| 3.4 | Freeze architecture and training settings. Nothing changes after this | 1 h | **[N]** |
| 3.5 | Full runs: 20 promoter CNNs (10 per recipe), 10 fingerprint CNNs, at least 1 label-shuffle control | 2-3 days wall | **[N][G]** |

---

## Phase 4 — Explanations

| # | Step | Est. | Where |
|---|---|---|---|
| 4.1 | ISM on the same 2,000 held-out promoters per eligible run, about 3.37M scored sequences per model | 1-2 days wall | **[N][G]** |
| 4.2 | MoDISco and Tomtom per run, map hits to JASPAR families | 1 day | **[N]** |
| 4.3 | Hand Jovanney one JSON per run listing family names, in the agreed format | 1 h | **[N]** |

Phase 4.3 is the handoff. Everything after it is Jovanney's statistics.

---

## Phase 5 — Distributed pipeline (proposal Ch. VIII)

| # | Step | Est. | Where |
|---|---|---|---|
| 5.1 | Job queue, worker containers, checkpoint and result store, marker files | 2 days | **[N]** |
| 5.2 | Monitoring: job states, attempts, GPU and disk sampling, status page | 1 day | **[N]** |
| 5.3 | Model service: two served runs chosen by the median-AUROC rule, score plus 561 ISM values, health endpoint | 2 days | **[N]** |
| 5.4 | Feasibility check 5: kill a training container, confirm resume from checkpoint with the same seed; restart the service; measure response time under load | 4 h | **[N][G]** |

Phase 5 must be running before Phase 3.5, because the 31+ runs depend on it.
It is listed last only because it can be built in parallel with Phases 1 and 2.

---

## Phase 6 — Write-up

Figures, Nicholas's report sections, code and data release. Ongoing, heaviest
after Phase 4.

---

## Two controls that are cheap and belong early

- **Three-letter shuffle side measurement** (decided, no CNN training): generate
  a three-letter-preserving variant of Recipe C once, measure its four-letter
  AUROC against real promoters and how many known motifs survive, compared with
  the current Recipe C. 1 h, fits after 1.2.
- **Artifact split for the 0.869 trinucleotide result**: run the trinucleotide
  classifier on non-promoter genome windows versus the same windows put through
  Recipe C. No promoters involved, so the result is pure shuffle artifact.
  30 min, needs only the candidate pool from 1.2.
