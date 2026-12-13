# DistSys work log (2026-12-13 to 2026-12-14)

Decisions made while preparing the DistSys presentation of 2026-12-14 09:30. Newest last. Each entry: what was decided, what else was possible, why.
Nicholas asked for this file on 2026-12-13 at about 17:10 ("don't ask me for confirmation on the jobs. Just do them and log your decisions").

## 2026-12-13

**17:00 Baseline.** Rafael's 25 distsys tests on the Mac: 23 passed, 2 failed (`test_worker_finishes_every_job_and_survives_a_failing_one`, `test_worker_picks_up_a_job_whose_worker_died`, both `FileNotFoundError: train_arrays_C.npz`).

**17:05 Three bugs found, all fixed (Nicholas chose "fix all 3").** Commit `dccc8d6`.
1. `run_worker` ignored the `runner` argument and always picked the real training runner. Cause of the 2 failures. Fix: use `runner` when given. Rafael's measured numbers are not affected: `experiments.py` starts workers through the CLI, which passes no runner.
2. The load balancer asked replicas for `/health/health` (the URL got `/health` twice), so every live replica was marked down every 2 s. Requests still worked only because the balancer falls back to trying every replica. Fix: one URL.
3. Queued ISM could not run: 57 of 57 chunk jobs failed with `KeyError: 'model_path'` because the queue stored no model or sequence. Fix: a `payload` column (JSON) in the jobs table, added automatically to older queue files. One job per sequence x model x chunk. `--chunks` now means what its help text says (chunks per sequence and model; before it was used as the chunk size). The merge reads the winning attempt of every chunk (before: always attempt 1, with a chunk size that did not match the enqueue).
   Alternative considered: a side file next to the queue with the sequences. Rejected: the payload travels with the job, which is what a multi-machine queue needs later.

**17:05 Learning gate (Nicholas chose "keep result, new state").** A real network (stage `train`) with test AUROC below 0.75 is committed as `below_gate`: its files are kept, it is never rerun, `status` counts it apart. Exactly 0.75 passes. Label-shuffled controls (stage `null`) and ISM chunks are never gated. Source: decision 12 in `docs/decisions.md`, `configs/config.yaml` `auroc_gate`.
   The gate value is a constant in `distsys/worker.py` that points at the config, not read from the config file. Reason: the worker then needs no config path; the cost is the number living in two places.
   Rafael's retry test used a fake test AUROC of 0.70 on a `train` job, which the gate now sets aside. Changed to 0.80; that test is about retries, not the gate.

**17:05 Run script for any computer.** `distsys/run_full.py` runs the same steps as `run_full.ps1` with the Python that starts it. Kept `run_full.ps1` (Rafael's, still valid on Windows).

**17:10 Commit and push** `dccc8d6` to `origin/distsys` (Nicholas approved).

**17:15 Model service experiment (`distsys/service_experiment.py`).** It measures what the live demo shows.
- Workload: one `/score` request = score plus ISM on the real networks `C_seed101.pt` (Recipe C = paper Recipe A) and `D_seed201.pt` (repo D = paper B), for one test-split promoter. About 1.4 s per request with 1 client on the Mac. Chosen because it is what the service is for; a score-only request needs 1 forward pass per network instead of 1,684 (not measured), so it would mostly measure HTTP, not the model.
- Replicas, load balancer and clients are separate processes started through `python -m distsys.cli`, as a deployment would be. Clients are threads in the experiment process.
- Each replica gets 4 torch threads (`--threads 4`), in both the 1-replica and the 2-replica runs, so 2 replicas use the 8 cores and 1 replica uses 4. Alternative: 1 replica with 8 threads. Not chosen as the default, so the comparison is "add a replica", not "add threads". Consequence to say in the talk: on one 8-core machine a second replica adds fault tolerance; any throughput gain comes from using more cores, not from distribution.
- Kill phase: 2 replicas, 4 clients, 90 s, replica r1 killed with SIGKILL at 30 s and restarted at 50 s. Counts errors seen by clients and which replica answered, per 10 s window.
- Each `/score` answer now names the replica that answered (`"replica"` field), so failover is visible in the demo. The failover test was changed to compare scores only.
- Smoke run (5 s phases) gave 0 client errors in the kill phase. A request in flight on the killed replica is retried by the load balancer on the other one, so its latency roughly doubles but it does not fail.

**17:43 Service run 1 (`runs/service/`, not in git): failover works, scaling does not.**
- Kill phase: 43 requests, 0 errors. r1 killed at 30 s, r2 answered everything after that.
- Throughput (requests per second, 60 s phases), 1 replica vs 2 replicas: 1 client 0.75 vs 0.73, 2 clients 0.83 vs 0.67, 4 clients 0.80 vs 0.38, 8 clients 0.67 vs 0.40. Two replicas were up to 2x WORSE.
- r1 restarted at 50 s but answered its first request only at 81 s. An idle replica starts in 6.2 s (measured).
- Diagnosis: thread oversubscription. A replica ran concurrent requests side by side, each with 4 torch threads: 2 replicas x 2 requests x 4 threads = 16 threads on 8 cores (4 fast, 4 efficiency). The restarting replica also had to load torch on a fully loaded machine.
- Fix: each replica answers one request at a time (a lock in `ModelService.score`); waiting requests queue inside the replica. Alternative: 1 torch thread per request and many requests in parallel. Not chosen: a single-threaded ISM request takes longer, which is worse for the demo's one-user latency.
- Rerun with the fix: `runs/service_serial/`.

**17:55 Service run 2 (`runs/service_serial/`), one request at a time per replica.**
- 2 replicas, throughput for 1/2/4/8 clients: 0.95 / 1.17 / 1.17 / 1.33 requests per second (run 1: 0.73 / 0.67 / 0.38 / 0.40). Middle latency with 8 clients 6.6 s (run 1: 27.1 s).
- Kill phase: 78 requests, 0 errors. r1 killed at 30 s, restarted at 50 s, answering again in the 60-70 s window (run 1: 81 s).
- 1 replica, 1 client: middle latency 2.63 s against 1.28 s in run 1. The lock cannot matter with one client, so this is run-to-run noise, probably macOS placing the process on the slow efficiency cores. Decision: one run is not evidence. The service experiment is repeated 3 times after the overnight sweep, on an otherwise idle machine, and the talk uses the mean and spread.

**18:00 Overnight chain started** (detached with `nohup caffeinate -is`, log `runs/overnight_log.txt`, results `runs/sweep/` and `runs/service_rep1..3/`).
- Measured on the Mac first (one stand-in job `C_411_null`, 1 torch thread): 191 s, 5 epochs, 37.8 s per epoch. One checkpoint write: 1.1 ms (230 KB, median of 20).
- Young/Daly: the best checkpoint interval is T = sqrt(2 C M). C = 0.0011 s. M = time between kills of one worker = 60 s x 4 workers = 240 s (one random worker of 4 is killed every 60 s on average). T is about 0.73 s, far below one epoch (37.8 s). Prediction: checkpointing every epoch, the finest the code allows, is best, and the work lost per kill grows with the interval (about half an interval per kill). The sweep tests this.
- Sweep: checkpoint every 1, 2, 4 epochs and never; 4 workers; one kill every 60 s on average; lease 10 s; 12 label-shuffled jobs. Kill seeds 1-3, then scaling 1/2/4/8 workers, then kill seeds 4-5. "Every 8 epochs" was dropped: jobs stop after about 5 epochs, so it would equal "never". 12 jobs instead of Rafael's 24, to fit one night.
- Estimated finish (my estimate from the 191 s job, not measured): reference about 18:40, seeds 1-3 about 22:10, scaling about 23:30, seeds 4-5 about 01:40, service repeats about 02:15.
- While it runs I keep working on code (gap 2, then gap 1) with short test runs. That adds some noise to wall-clock times. It cannot change the results that matter most: jobs finished, work lost per kill, and bit-identical weights.

**18:10 Gap 2, part 1: the load balancer is no longer a single point of failure.**
- Design: 2 load balancers, each in front of every replica. They share no state: each runs its own health checks. The client (`distsys/client.py`, `FailoverClient`) sends to the load balancer that last answered and moves to the next when it cannot connect or the connection breaks. Resending is safe because scoring has no side effects.
- Alternatives not chosen: a floating IP address or DNS failover (the usual production answer). Both need root or network setup and cannot be shown on one laptop. A primary/backup pair with heartbeats would add a leader election to explain. Client-side failover is enough because the load balancers are stateless.
- Bug 4 found by the new test and fixed: when a replica answered 400 (bad sequence), the load balancer treated it as a crash, marked the replica down, tried the next and returned 502 "all replicas unavailable". One malformed request from any user briefly took every replica out of rotation. Now a replica that answers is alive, and its answer is passed on as it is.
- Replica change: a request whose caller has gone (its load balancer was killed) no longer prints a traceback. Only a bad sequence (ValueError) gives 400. Any other error now closes the connection, so the load balancer marks that replica down and tries the other one. Before, every error was reported as 400, a client mistake.
- The service experiment has a new phase, `kill_load_balancer`: 2 replicas, 2 load balancers, 4 clients, load balancer 1 killed at 30 s and restarted at 50 s. Smoke run (24 s): 22 requests, 0 errors. Every client in every phase now goes through `FailoverClient`; with one load balancer it behaves as before.
- The overnight chain runs the service experiment after the sweep, so the 3 repeats will include this phase.

**18:15 Gap 1: workers reach the queue over the network.** (Gap 2's second half, the coordinator, is covered here too.)
- `distsys/queueserver.py` and `python -m distsys.cli queue-server`: one coordinator process owns the SQLite file. Workers call it over HTTP (`worker --db http://HOST:PORT`). Only the 7 methods a worker needs can be called over the network (a test checks that `enqueue` cannot).
- What still has to be shared across machines: the `--results` folder (results and checkpoints), so a replacement worker on another machine can resume a checkpoint. That is a network folder, as on a cluster. The stand-in arrays are copied once to each machine (read-only input). Alternative: upload results and checkpoints to the coordinator over HTTP. Not done tonight: about 2 more hours, and it makes the coordinator a bottleneck for 230 KB checkpoints every epoch.
- Leases are judged by the coordinator's clock only (workers never send a time), so machines with different clocks cannot expire each other's leases.
- Coordinator failure: it keeps no state outside the SQLite file. A restarted coordinator continues from the file, and workers retry their calls for up to 120 s. A resent call that had already been applied is harmless: a duplicate claim costs one lease timeout and is fenced by the attempt number, and a duplicate finish is refused.
  Alternative: a hot standby coordinator with replicated state (for example Raft). Not done: a day or more of work. Restart-from-durable-state is the honest claim: the coordinator can crash without losing or repeating work, but the queue pauses while it is down.
- `experiments.py --via-coordinator [--kill-coordinator-at S --coordinator-down S]`: fault runs through a coordinator process that is SIGKILLed and restarted. Smoke run (synthetic data, 4 jobs, 2 workers, worker kills every 15 s, coordinator killed at 10 s and back at 15 s): 4/4 jobs, 5 worker kills, weights bit-identical to the unfailed reference.
- Tests: `tests/test_distsys_queueserver.py` (worker over HTTP, coordinator crash and return, only worker methods reachable).
- Still one machine tonight unless a second computer appears. The demo can show `--host 0.0.0.0` and a worker started with the coordinator's address.

**18:16 Chain 2 queued** (detached, log `runs/overnight2_log.txt`). It waits for chain 1 to end, then runs 3 coordinator-crash fault runs on the stand-in data into `runs/sweep/` (shared reference): 12 jobs, 4 workers, a worker killed every 60 s on average, checkpoint every epoch, coordinator SIGKILLed at 300 s and back 10 s later, kill seeds 1-3. Then it writes `runs/sweep_summary_final.txt`. Estimated 45 min after chain 1 (my estimate), so about 03:00.

**18:20 Live demo script `distsys/demo.py`.** Both demos run on their own clock, so nothing has to be typed during the talk.
- `python -m distsys.demo service` (about 75 s with the default 15 s steps): 2 replicas, 2 load balancers, requests one after another. It prints which load balancer and replica answered each one. Then r1 is killed, r1 restarted, lb1 killed, lb1 restarted. Tried with 8 s steps: 24 requests, 0 failures. Traffic moved to r2 at once, r1 rejoined about 7 s after its restart, and the client moved to lb2 at once.
- `python -m distsys.demo queue` (about 60 s): a coordinator process, 3 workers and 6 small synthetic training jobs. One line per job shows state, worker and attempt. Worker w1 is killed (its job comes back as "try 2" on another worker), then the coordinator is killed and restarted from the same file. Tried with 4 jobs: all finished.
- One of 3 tries of the service demo printed a few tracebacks from the server processes (not seen again in 2 more tries; cause not found). The demo output itself was unaffected. If it happens live: the requests keep succeeding, so say so and carry on.

**18:25 README section and talk plan.** `README.md` section 5 (what the runner does, how to run it, how to use several machines). `docs/distsys_talk.md`: 12 slides, the demo script with a fallback, and expected questions. Overnight numbers are marked TO FILL. A background search for 2021-or-later related work is running; no paper goes into the talk unless it was seen on a real page.

**18:23 Related work.** 17 papers from 2021 or later, each seen on a real page by a search agent. Two were re-checked by a second fetch (Ownership, AlpaServe: titles and authors match). Correction found: fastISM is in Bioinformatics 2022, not Genome Biology. Gaps: no peer-reviewed 2021-or-later paper applies Young/Daly to deep learning (Benoit et al., IC3 2022 is the HPC overview to cite), and none about leases or fencing tokens. List and claim limits: `docs/distsys_related_work.md`. Slide 11 filled.

**18:53 Paper section drafted** (outside the repo, as the paper is: `/Users/nikau/Developer/big4/distsys_section_draft.tex`). LaTeX in the paper's style, with [TO FILL] for the overnight numbers. Two citations only, the ones the text needs (Benoit et al. 2022 for T = sqrt(2 C M), ExoFlow 2023 for exactly-once). Their full author lists were checked on Crossref and the USENIX pages. Key wording decision: the section says plainly that the study results came from the notebooks, not from the runner, because the 60 study networks were trained before the runner existed ("what actually got used in the end"). It also adds one sentence on the lease-length trade-off (gap 3): a shorter lease gives faster recovery but more mistaken expiries.

**19:45 Gap 1 finished in design: no shared folder needed.**
- With `queue-server --results DIR` and `worker --send-results`, each worker keeps results in its own folder and sends them to the coordinator over HTTP: every checkpoint as it is written, and every finished attempt (marker last) before it commits. Before a job, a worker fetches the coordinator's copy of the job's last checkpoint, so a job started on one machine can resume on another.
- Size check: a checkpoint is 230 KB per epoch (37.8 s), about 6 KB/s per worker, so the coordinator is not a bottleneck at this scale. This corrects the 18:15 entry, which guessed it would be.
- Path safety: the coordinator only reads and writes inside its results folder (a test checks that `../` is refused).
- Known limit, unchanged from the shared-folder version: a "zombie" attempt that has lost its lease could upload an older checkpoint over a newer one. That can only cost progress, not correctness: training is deterministic, so any checkpoint at epoch k is the same, and the commit is fenced.
- Tests: a worker is SIGKILLed after 2 epochs, and a second worker with a different folder resumes from the coordinator's checkpoint. The result is bit-identical to an unfailed run (`tests/test_distsys_queueserver.py`, 6 tests pass).
- Smoke run (`experiments --via-coordinator --send-results`, synthetic data, 2 workers each with its own folder, 5 worker kills, coordinator killed at 10 s and back at 15 s): 4/4 jobs, identical to the reference.
- Chain 3 queued after chain 2 (log `runs/overnight3_log.txt`): the same coordinator-crash runs on the stand-in data but without a shared folder (label `coord_send`), kill seeds 1-3, then the final summary. Estimated end about 03:45 (my estimate).

**19:45 Containers (small gap).** `Dockerfile` and `.dockerignore`: one image for coordinator, workers, replicas and load balancers. It holds only the runner's code, torch 2.11.0 CPU, numpy 2.4.6, scikit-learn 1.9.1 and pandas 3.1.1 (the versions in `requirements-explain.txt`). Built while the sweep ran.

**20:13 Containers run, and the maths write-up.**
- `compose.yaml`: one coordinator and 3 workers, each container with its own file system; results travel through the coordinator (`--send-results`). The arrays are mounted read-only. Test on synthetic data, 6 jobs: worker1 crashed (Python killed inside its container) and the coordinator crashed 5 s later. Docker restarted both within about 8 s (restart policy `on-failure`), and the crashed worker's job finished on its second try.
- Found: `docker kill` counts as a manual stop and is never restarted. Each container now runs a small init process (`init: true`), and a crash is simulated with `docker compose exec worker1 sh -c 'kill -9 -1'`.
- Found: a dead worker's job is returned to the queue only when some worker looks for new work. With every other worker busy training, recovery waits for the first free worker (up to one job length), not only for the lease. This is how the design works, not a bug. Written into the analysis.
- Containers are slower here than plain processes, because they share the CPU with the overnight sweep (synthetic jobs took several minutes each). No container speed numbers are claimed.
- Weights from containers (Linux) are compared with an unfailed reference computed in a container. A reference computed on macOS may differ, because the two platforms use different maths libraries; that comparison is run too, for information only.
- `docs/distsys_analysis.md` (gap 3): exactly-once argument, lease trade-off, predicted work lost per kill (k·E/2: about 19 / 38 / 76 s for k = 1 / 2 / 4), Young/Daly with measured C and M, and the Amdahl reading of Rafael's numbers. The predictions were written before the overnight numbers were read.

**20:25 Memory ran low.** Claude Code stopped my background watchers and the container reference run, because the 8 GB Mac was low on memory: the Docker VM (3.8 GB), the sweep's 4 workers, 3 container workers and the reference run together. The 3 overnight chains were checked and are still running (sweep at the fault runs for kill seed 1). Decision: stop all of my containers to protect the overnight runs. The lombakita containers (postgres, redis, meilisearch), which are not part of this work, were not touched.
- Container run result: 5 of 6 jobs finished before the stop, including the job whose worker crashed (finished on its 2nd try). The weight hashes of the 5 were saved.
- None of the 5 match the reference computed on macOS, including the 4 jobs that never failed. So the difference comes from the platform (Linux in the container vs macOS, different maths libraries), not from the crashes. This confirms why the fair check needs a reference computed inside a container. That run was stopped by the memory shortage and has not been redone. Bit-identical results across a crash in containers are therefore NOT shown yet. The same check outside containers passes (tests and smoke runs).
- To redo when memory allows (after the overnight chains, about 03:45, or in the morning): the container reference for the 6 jobs, and the container run itself.

**21:58 Re-plan of the night: the sweep was about 3x slower than estimated.**
- Measured step times: reference 2,483 s; faults every 1 epoch 1,948 s; every 2: 2,273 s; every 4: 2,949 s (all kill seed 1). The no-checkpoint run of seed 1 was still going after 77 min with 4 of 12 jobs done and some jobs on their 18th try. My estimate was about 15 min per run. Causes I can see: my own work shared the CPU (tests, containers); memory ran low (3.5 GB of swap in use); each replacement worker reloads about 600 MB of arrays; and without checkpoints a job that runs longer than usual is ever more likely to be killed before it ends, a cost that compounds.
- At that pace kill seeds 1-3 alone would have ended about 05:30, and the service repeats and coordinator-crash runs would never have started. Decision: stop the old chains, keep the running no-checkpoint seed-1 experiment (it is the key comparison), and run the rest in priority order (`runs/night2.sh`, log `runs/night2_log.txt`):
  1. pool seed 1, 2. service experiment x3 (with the load-balancer kill), 3. coordinator crash without a shared folder (seed 1), 4. checkpoint every epoch, seeds 2 and 3, 5. scaling 1/2/4/8, 6. no checkpoint and pool, seed 2, 7. no checkpoint, seed 3.
- Dropped: kill seeds 4 and 5; checkpoint every 2 and 4 epochs for seeds 2 and 3 (one seed each remains, enough to compare with the k·E/2 prediction); the coordinator-crash runs with a shared folder (the version without one is the stronger test).
- Estimated (my estimate): steps 1-5 end about 04:00, step 6 about 06:30, step 7 probably not before the talk. Whatever is still running at 07:00 gets stopped, so the demo has the CPU.

**00:56 Night run finished (00:52), checks done.**
- Night results (`runs/sweep/summary.md`, `runs/sweep_summary_final.txt`, `runs/service_rep1..3/`):
  - Checkpoint every epoch, kill seeds 1-3: 12/12 jobs each, all identical to the unfailed reference (28, 5 and 14 kills).
  - No checkpoint, seeds 1-3: 10/12 (2 given up after 20 tries, 87 kills), 12/12 (12 kills), 12/12 (17 kills). Every finished job identical.
  - Plain process pool, seeds 1-2: 0/12 and 3/12; it broke at the first kill both times.
  - Work lost per kill hitting a running job (seed 1): 26.9 / 58.8 / 93.5 s for checkpoints every 1 / 2 / 4 epochs. The prediction k·E/2 written at 20:13 gave 19 / 38 / 76 s with E = 37.8 s, or about 24 / 47 / 94 s with the epoch time seen under load.
  - Coordinator SIGKILLed at 300 s and back after 10 s, no shared folder (seed 1): 12/12, identical, 12 worker kills.
  - Scaling on the Mac (12 jobs): speedup 1.00 / 1.48 / 1.90 / 1.74 at 1 / 2 / 4 / 8 workers; mean job time 94 / 121 / 179 / 392 s. 8 workers are slower than 4, as predicted for 4 fast + 4 efficiency cores.
  - Service, 3 repeats on a quiet machine: 1 replica 1.68-1.88 requests/s; 2 replicas 2.10-2.30 with 2 or more clients. Replica kill and load-balancer kill: 0 errors in all 3 repeats.
- Full test suite: 41 distsys tests pass together, and the 87 other tests of the repository pass.
- Container identity check, redone on a quiet machine: the reference computed inside a container matches all 6 container jobs, including job 412, whose worker crashed and which finished on its 2nd try. So "identical after a crash" now holds inside containers too. The macOS reference differs from all 6 (different maths libraries), as expected. Containers and their volume removed afterwards; the lombakita containers were not touched.

**01:30 Ray baseline and real study arrays (Nicholas: "Can we do the Ray/Celery baseline, and the real study arrays?").**
- Ray, not Celery: Celery needs a message broker (Redis or RabbitMQ). The only Redis on this Mac belongs to the lombakita project and is not used. Ray needs nothing extra.
- Ray 2.61.0 goes in its own environment outside the repo (`/Users/nikau/Developer/big4/.venv-ray`), with the study's pinned torch 2.11.0, numpy 2.4.6, scikit-learn 1.9.1 and pandas 3.1.1. `.venv-explain` is untouched.
- `distsys/ray_baseline.py`: the same 12 stand-in jobs, with the same job code, as Ray tasks (1 CPU each, 4 workers). Same kill schedule: one random worker running a job is SIGKILLed every 60 s on average (seeded), and 20 attempts at most (19 Ray retries). Two variants: `retry` (Ray reruns the job from the start, plain Ray fault tolerance) and `checkpoint` (the task resumes from our checkpoint file in a shared folder). Weights are compared with `runs/sweep/reference`.
- Measuring limit: "task starts" can undercount attempts. A task killed while still importing torch never records its start (smoke run: 10 kills, 7 starts recorded).
- Smoke run (synthetic, 4 jobs, 2 workers, a kill every 10 s): 4/4 finished.
- Real study arrays: first a single check. Real network C seed 101 is trained through the runner's job code on 1 thread and compared with the study's saved `data/processed/v2/runs/C_seed101.pt`. If the weights are identical, a runner run on the real arrays can be checked directly against the study's own networks. Still running at 01:28 (over 20 min for one network on 1 thread, which limits how many real networks fit before 07:00).

**01:46 Real study arrays: the runner reproduces the study's networks bit for bit.**
- Check: real network C seed 101 (paper Recipe A), trained through the runner's job code on 1 torch thread, has weights bit-identical to the study's saved `data/processed/v2/runs/C_seed101.pt`, with the same test AUROC (0.95646) and best epoch (27). It took 1,273 s (21 min) on 1 thread.
- So the study's own saved networks serve as the reference. `distsys/study_reference.py` writes their weight hashes as `runs/real_<recipe>/reference/metrics.json`, and no reference run is needed (that would have taken about 4 hours).
- Size: 30 real networks at about 21-30 min each on 4 workers would take about 3.5 h plus kill overhead, too long before the talk. Decision: 4 networks per recipe (seeds 101-104, 201-204 and 501-504; repo C/D/E = paper A/B/C), 12 in total, one run per recipe.
- Each run uses the full distributed mode: a coordinator process; workers with their own folders (`--send-results`); a random worker SIGKILLed every 60 s on average; the coordinator SIGKILLed at 600 s and back 10 s later; checkpoint every epoch; at most 20 attempts. Every committed network is compared with the study's saved network, and real networks pass through the 0.75 gate.
- Queue (`runs/night3.sh`, log `runs/night3_log.txt`): after Ray seed 1 (checkpoint, then retry), real C, D, E, then Ray seeds 2 and 3. Estimated (my estimate): real runs end about 04:45 and Ray seeds 2-3 about 06:15. Anything still running at 07:00 is stopped.

**04:10 Night 3 finished (03:57): real study arrays and Ray.**
- Real study arrays, full distributed mode (a coordinator, workers with their own folders, a worker SIGKILLed every 60 s on average, the coordinator SIGKILLed at 600 s): Recipe A (repo C) 4/4 jobs in 1,632 s with 23 kills; Recipe B (repo D) 4/4 in 724 s with 12 kills; Recipe C (repo E) 4/4 in 802 s with 12 kills. All 12 networks are bit-identical to the study's saved networks. Test AUROCs equal the paper's (A 0.956-0.959, B 0.787-0.791, C 0.959-0.961), and all pass the 0.75 gate.
- Ray 2.61.0, same 12 stand-in jobs and same kills, 3 kill seeds: retry-only 11/12, 12/12, 12/12 (one job of seed 1 ran out of its 20 attempts; 53 kills in total); with our checkpoints 12/12 each (38 kills). Every finished job is identical to the reference. Reading: Ray retrying from scratch behaves like our runner without checkpoints (34/36); given the same checkpoints it finishes everything, like our runner (36/36). The checkpoints are what matters, not the scheduler.
- Slide brief updated: no PENDING rows left.
- Demos re-run on the current code with the machine idle. The service demo: 129 requests, 0 failures, 0 tracebacks. The queue demo had a flaw: on an idle machine its jobs (150 synthetic pairs) took 4-8 s, so all work was done before the kills. It now uses 800 pairs (new `--pairs`); rerun, the killed worker's job reappears as "try 2" on another worker, the coordinator is killed while 2 jobs train, and all 6 finish at 64 s.
- The machine is free: nothing is running.
