# Distributed pipeline (proposal Ch. VIII)

What exists: a job queue, a worker, a result store with marker files, monitoring, and a model service. What has not
been run: anything on the school GPU servers (feasibility check 5).

## Parts

| Part | File | Does |
|---|---|---|
| Queue | `pipeline/jobqueue.py` | SQLite file. Recipes alternate, 30 minute stall rule, three attempts, first finisher wins. |
| Store | `pipeline/store.py` | One folder per job: `<runs>/<recipe>/<seed>/<stage>/`. `done.marker` is written last and holds checksums. |
| Worker | `pipeline/worker.py` | Claims a job, runs it, sends a heartbeat after each epoch, survives a failing job. |
| Jobs | `pipeline/jobs.py` | Only the `train` stage is wired. ISM and MoDISco stages raise `NotImplementedError`. |
| Monitor | `pipeline/monitor.py` | Job table as text or web page, GPU and disk samples per server. |
| Service | `pipeline/service.py` | `/score` and `/health`. Serves the median-rule run of each recipe. |
| Training | `models/train.py` | One run, per-epoch checkpoint, resumes from it with the same seed. |

Recipe codes in the queue: `C` and `D` (the 10 + 10 promoter CNNs), `F` (10 C-versus-D fingerprint CNNs), `N` (the
label-shuffled null model). Seeds come from `configs/config.yaml`.

## Run it on one machine

```
.venv/bin/python scripts/dump_training_arrays.py --neg data/processed/recipe_c_v1.csv --out data/processed/train_arrays_C.npz
.venv/bin/python scripts/dump_training_arrays.py --neg data/processed/recipe_d_v1.csv --out data/processed/train_arrays_D.npz
.venv/bin/python scripts/dump_training_arrays.py --neg data/processed/recipe_d_v1.csv --class1-csv data/processed/recipe_c_v1.csv --out data/processed/train_arrays_F.npz
.venv-explain/bin/python scripts/run_pipeline.py enqueue
.venv-explain/bin/python scripts/run_pipeline.py worker --worker-id gpu1
.venv-explain/bin/python scripts/run_pipeline.py status
.venv-explain/bin/python scripts/run_pipeline.py serve --port 8080
```

`train_arrays_F.npz` is the Recipe C negatives (class 1) against the Recipe D negatives (class 0), no promoter involved.
`train_arrays_C.npz` keeps all 29,597 promoters, while `train_arrays_D.npz` and `_F` hold only the 12,754 promoters that
have a Recipe D partner. Recipe C was not cut down to the covered promoters (docs/autonomous_decisions.md A35), so the C
and D runs do not yet use the same promoters.

Recipe D v2 (the 9,174 lower-GC promoters, docs/autonomous_decisions.md A46 to A49) uses its own arrays in `data/processed/v2/`:

```
.venv/bin/python scripts/dump_training_arrays.py --neg data/processed/recipe_c_v1.csv --only-promoters-of data/processed/recipe_d_v2_tier2.csv --out data/processed/v2/train_arrays_C.npz
.venv/bin/python scripts/dump_training_arrays.py --neg data/processed/recipe_d_v2_tier2.csv --out data/processed/v2/train_arrays_D.npz
.venv/bin/python scripts/dump_training_arrays.py --neg data/processed/recipe_d_v2_tier2.csv --class1-csv data/processed/recipe_c_v1.csv --out data/processed/v2/train_arrays_F.npz
.venv-explain/bin/python scripts/run_pipeline.py worker --worker-id gpu1 --arrays-dir data/processed/v2
```

In v2 the C, D and fingerprint arrays all hold the same 9,174 promoters, as the proposal requires.

Containers: `docker compose -f docker/compose.yml up -d worker service status`. Written, not tested on a GPU server.

## Tests

`.venv/bin/python -m pytest tests -q` runs everything that does not need torch. The torch tests (training resume,
ISM against a brute-force loop, service input checks, median rule) run with `.venv-explain/bin/python -m pytest tests -q`.

## Known limits

- SQLite over a network share can lock. All workers must reach the queue file on one host.
- A stalled job on a slow worker may still finish. The first marker written wins and the later attempt is discarded.
- The service holds no queue of its own and does not pause training. On CUDA errors it falls back to the CPU.
