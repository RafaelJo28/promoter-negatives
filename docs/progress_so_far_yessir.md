# Progress Report — DistSys runner

**Repo:** `promoter-negatives` (branch `distsys`)
**Source spec:** `docs/distsys_idea.md`
**Status:** Items 1–5 already existed and were tested; items 6–7 have just been implemented. Some optional/measurement pieces remain (see "Not yet done").

## What was already in place (items 1–5)

These were implemented in `distsys/` before this work, with tests under `tests/test_distsys_*.py` (all passing):

| Doc item | Implemented in | What it does |
|---|---|---|
| 1. Coordinator and queue | `distsys/jobqueue.py` | SQLite-backed queue (WAL mode) shared by coordinator and workers. Jobs are `(recipe, seed, stage)` tuples. Workers claim the next queued job inside `BEGIN IMMEDIATE` so two workers never get the same job. |
| 2. Workers | `distsys/worker.py` | One worker = one process, one torch thread by default (so N workers ≈ N cores, fair scaling numbers). Claim → heartbeat thread → run → commit → stop heartbeat. |
| 3. Failure detection | `distsys/jobqueue.py` | Lease + heartbeat. A worker must heartbeat before `lease_seconds` expires; expired leases go back to the queue (`requeue_expired`). Max `MAX_ATTEMPTS = 3` tries, then the job is marked `failed` for good. |
| 4. Checkpoint and resume | `distsys/train_job.py` | `train_checkpointed` saves weights, optimizer state, numpy + torch RNG states, best epoch/score after every epoch (configurable `checkpoint_every`). A resumed job draws the same random numbers and ends with bit-identical weights (proven by `tests/test_distsys_training.py`). |
| 5. Exactly-once results | `distsys/store.py` | Each attempt writes only inside its own `attempt_<n>` folder. A `done.marker` file (written last, atomically) lists SHA-256 checksums for every output file. The queue decides which attempt counts — first to commit wins; late duplicates are discarded. `marker_is_valid` / `read_result` refuse to read unfinished or corrupted attempts. |

Supporting pieces already present:
- `distsys/jobs.py` — the 60 study jobs (30 real networks + 30 label-shuffled controls, recipes C/D/E).
- `distsys/cli.py` — `enqueue`, `worker`, `status` commands.
- `distsys/experiments.py` — reference run, scaling (1/2/4/8 workers), fault injection (SIGKILL workers), plain-process-pool baseline, and `summarize` with Amdahl fit.
- `distsys/synthetic.py`, `distsys/make_standin_arrays.py` — dry-run data generators so experiments don't need the real study arrays.
- `distsys/run_full.ps1` — unattended experiment script (~3 hours on stand-in data).
- `configs/config.yaml` — study config (`auroc_gate: 0.80`, seeds per recipe, etc.).

All distsys tests pass (`test_distsys_queue.py`, `test_distsys_training.py`, `test_distsys_worker.py`, `test_distsys_experiments.py`, `test_distsys_standin.py`).

## What was just built (items 6–7)

### Item 6 — Parallel ISM (in-silico mutagenesis)

**New file: `distsys/ism.py`**

Splits the ISM computation for one 601-base sequence across workers:
- 561 crop positions × 3 alternative bases = 1,683 forward passes per model.
- Positions are divided into chunks (`POSITIONS_PER_CHUNK = 56` → ~10 chunks per sequence); each chunk is one queue job (`recipe = "ism"`, stage `pos_START-END`).
- `build_ism_model()` loads a trained `ShallowPositionalCNN` (wide_12: channels=256, position_bins=12) from `model.pt`.
- `compute_ism_chunk()` computes `f(x) − f(xᵢ→b)` averaged over the three alternative bases `b ≠ reference` for every position in the chunk — identical definition to `explain/ism_importance.py`, just sharded.
- `run_ism_job()` writes `ism.npy`, `positions.npy`, `result.json` to the attempt folder, with `done.marker` written last (same exactly-once protocol as training).
- `merge_ism_chunks()` reassembles all chunks into one full 561-position importance profile; returns `None` if any chunk is missing/invalid.

**Integrated into:**
- `distsys/worker.py` — `choose_runner()` dispatches `recipe == "ism"` jobs to `run_ism_job` instead of `run_training_job`.
- `distsys/cli.py` — new `enqueue-ism` command: reads a JSON list of `{"index": N, "sequence": "ACGT..."}`, crops to 561 bases, enqueues one chunk job per position range.

**Verified:** end-to-end smoke test built a tiny model, ran all chunks, merged them, and confirmed 561 positions with sensible importance values.

### Item 7 — Model service without a single point of failure

**New files: `distsys/modelservice.py`, `distsys/loadbalancer.py`**

**Replica (`distsys/modelservice.py`):**
- One HTTP process per replica (stdlib `http.server`, no new dependencies).
- Endpoints:
  - `GET /health` → `{"ok": true, "replica": name, "requests": n}`
  - `POST /score` body `{"sequence": "ACGT..."}` (601 bases) → `{"recipe_c": {"score": .., "ism": [...]}, "recipe_d": {"score": .., "ism": [...]}}`
- Loads both trained models (Recipe C + Recipe D `model.pt`) into memory and keeps them there.
- ISM on request: 1,683 forward passes per model, fast enough to serve live.
- `distsys/cli.py serve` subcommand starts one replica.

**Load balancer (`distsys/loadbalancer.py`):**
- Two replicas behind one endpoint (`distsys/cli.py lb`).
- Health checks every 2 s; a failed replica is taken out of rotation for a 10 s cooldown, then retried.
- Round-robin among healthy replicas; if all are down, every replica is tried once before returning 502.
- `GET /health` on the LB reports per-replica status; `POST /score` forwards to any healthy replica.
- Failover verified: kill one replica, requests keep being served by the other.

## What is NOT yet done

| Item from doc | Status | Why it matters |
|---|---|---|
| Workers in **containers** | Not done | Doc says "workers in containers"; current workers are processes. Only needed if Rafael has Docker-capable machines. |
| **AUROC gate rule** | Not enforced | Doc: "a run that finishes but falls below the AUROC gate is reported as failed and never rerun." `config.yaml` has `auroc_gate: 0.80` but the worker doesn't check it. |
| Service latency experiment (1 vs 2 replicas, kill mid-traffic) | Not done | One of the five experiments in the doc. |
| Checkpoint-interval experiment vs Young/Daly formula | Not done | One of the five experiments. `--checkpoint-every` exists but isn't compared against the formula. |
| Baseline reporting in `summarize` | Partial | `run_pool` exists but the summary markdown doesn't put baseline results side-by-side with queue results. |
| Redis / RabbitMQ queue | Not done | Doc leaves this as Rafael's choice. SQLite already works fine; only switch if requested. |

## How to run what exists

```powershell
# 1. Enqueue training jobs
python -m distsys.cli enqueue --db runs/queue.db --which all --recipes C D E

# 2. Start N workers (in separate terminals)
python -m distsys.cli worker --db runs/queue.db --results runs/results --arrays data/processed/v2 --lease 60 --threads 1

# 3. Check status
python -m distsys.cli status --db runs/queue.db

# 4. ISM: enqueue sequences (requires trained model.pt files first)
python -m distsys.cli enqueue-ism --db runs/queue.db --sequences seqs.json --model-c C/model.pt --model-d D/model.pt

# 5. Model service (two replicas)
python -m distsys.cli serve --name r1 --port 8001 --model-c C/model.pt --model-d D/model.pt
python -m distsys.cli serve --name r2 --port 8002 --model-c C/model.pt --model-d D/model.pt

# 6. Load balancer in front
python -m distsys.cli lb --port 8000 --replica http://127.0.0.1:8001 --replica http://127.0.0.1:8002

# 7. Experiments (stand-in data, ~3 h unattended)
.\distsys\run_full.ps1
```

## Bottom line

Items 1–5 (the fault-tolerant, reproducible training runner with checkpoint/resume and exactly-once results) were already complete and tested. Items 6 and 7 (parallel ISM and the replicated model service behind a load balancer) are now implemented and smoke-tested. Remaining work is optional measurement/enhancement: containerized workers, AUROC-gate enforcement, the service and checkpoint-interval experiments, and baseline side-by-side reporting.