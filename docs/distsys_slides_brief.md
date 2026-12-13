# DistSys slides: content brief (2026-12-14, updated 04:05: all numbers final)

For the session building the PPT: add a Distributed Systems part to the existing deck, in the deck's own style. Every number below is measured and final; nothing is pending. Recipe names follow the paper: A, B, C (the code calls them C, D, E). About 9 slides plus a live demo. Speaker notes are under each slide.

Course marking guide, for emphasis: principles, algorithms and maths 25; system design 25; efficiency, scalability and fault tolerance 20; teamwork 15; presentation 15.

---

## Slide 1. The problem
- The study trains 30 networks plus 30 label-shuffled controls, and explains every network with ISM (1,683 re-scorings per sequence).
- Ordinary machines lose processes: laptops sleep, jobs get killed, disks fill.
- Goal: every job finishes **exactly once**, with **the same result as a run that never failed**, and the trained networks stay available while parts of the service die.

Notes: One sentence of motivation is enough. The point is correctness under failure, not speed.

## Slide 2. Architecture
Draw two halves.
- Left, **training**: a coordinator (a small HTTP server that owns the job queue, one SQLite file), workers on any machine, each with its own disk. Checkpoints and results travel through the coordinator.
- Right, **serving**: clients, then 2 stateless load balancers, then 2 replicas holding the Recipe A and Recipe B networks. Health checks every 2 s. The client switches load balancer when one stops answering.
- Also runs as Docker containers (one coordinator, 3 workers, each with its own file system; Docker restarts a crashed one).

Notes: The workers share nothing but the network. That is what makes it distributed and not just multiprocessing.

## Slide 3. Algorithm: leases and fencing (exactly-once)
- A worker **leases** a job and renews the lease every l/3 seconds (l = 10 s). Silence for one lease puts the job back in the queue. At most 3 attempts by default (20 in the experiments).
- Every claim gets an **attempt number**, which acts as a fencing token. Only the first attempt to commit wins (one atomic SQL update); a late "zombie" attempt is refused.
- Execution is **at least once**; the commit is **exactly once**.
- Leases are judged on the coordinator's clock only, so machine clocks don't matter.

Notes: Example: a worker freezes past its lease, another worker takes over and commits; when the frozen one wakes up, its commit changes nothing. Shorter leases recover faster but expire more jobs by mistake under load. A mistake costs a duplicate run, never a wrong result.

## Slide 4. Maths: how often to checkpoint (Young/Daly)
- Best interval T = sqrt(2·C·M) (Benoit et al., IC3 2022).
- Measured on the Mac: checkpoint cost C = 1.1 ms (230 KB); time between kills of one worker M = 240 s. So T ≈ 0.7 s, far below one epoch (37.8 s), and **every epoch is the best the code can do**. Overhead C/E ≈ 0.003 %.
- Prediction written before the experiment: a kill loses about half an interval, k·E/2.

| Checkpoint every | Predicted loss per kill | Measured |
|---|---|---|
| 1 epoch | 19 s | **19.2 s** (46 kills, 3 kill seeds) |
| 2 epochs | 38 s (47 s with epochs slowed by load) | 58.8 s (30 kills, 1 seed) |
| 4 epochs | 76 s (94 s with epochs slowed by load) | 93.5 s (40 kills, 1 seed) |
| never | about half a job | 173 s (112 kills, 3 seeds) |

Notes: The 1-epoch row matches the prediction almost exactly. The 2- and 4-epoch rows ran while the machine was busy, which made epochs slower (about 47 s); with that epoch time they match too. Chart idea: a bar per interval, with the prediction as a line.

## Slide 5. Result: fault tolerance
Setup: 12 training jobs on stand-in data (real promoters against Recipe A negatives, shuffled labels), 4 workers, one random worker SIGKILLed every 60 s on average.

| Method | Jobs finished | Same weights as a run with no failures |
|---|---|---|
| Plain process pool (Python) | 0/12 and 3/12: broke at the first kill | no result for the rest |
| Our runner, no checkpoints | 34/36 (2 jobs gave up after 20 tries) | all finished jobs: yes |
| **Our runner, checkpoint every epoch** | **36/36** (3 kill seeds) | **yes, bit for bit** |
| Our runner, coordinator also killed, no shared folder | 12/12 | yes |
| Ray 2.61, retry only (standard Ray) | 35/36 (1 job ran out of tries; 53 kills, 3 kill seeds) | all finished jobs: yes |
| Ray 2.61 + our checkpoints | 36/36 (38 kills, 3 kill seeds) | yes |

Notes: Bit-identical means the same SHA-256 hash of every weight. Ray is the standard tool for this. We match it when given the same checkpoints; the comparison shows the mechanism, not a race.

## Slide 6. Result: scaling
| Workers | Wall time | Speedup | Mean job time |
|---|---|---|---|
| 1 | 1,124 s | 1.00 | 94 s |
| 2 | 762 s | 1.48 | 121 s |
| 4 | 592 s | 1.90 | 179 s |
| 8 | 645 s | 1.74 | 392 s |

- Rafael's 16-core Windows PC (24 jobs): 1.58 / 2.35 / **3.41** at 2 / 4 / 8 workers.
- Why the Mac stops at 4: each job gets slower as workers are added (mean job time 94 s with 1 worker, 392 s with 8). The Mac has 4 fast and 4 slow cores, so the 5th to 8th workers run on slow cores; we predicted the drop before the run. Shared memory bandwidth is a second candidate cause, not measured.
- All runs: 12/12 jobs, identical results.

Notes: Speedup is limited by the machine, not by the coordinator. The coordinator does almost nothing per job.

## Slide 7. Result: serving under failure
One request = a score plus ISM on both networks (3,368 forward passes), about 0.57 s with 1 client.

| Setup (3 repeats) | Requests per second |
|---|---|
| 1 replica, 4 clients | 1.68 to 1.82 |
| 2 replicas, 4 clients | 2.17 to 2.23 |
| 2 replicas, 8 clients | 2.30 |

- Kill a replica under traffic: **0 errors** of 564 requests (3 repeats). It rejoins after its restart.
- Kill a load balancer under traffic: **0 errors** of 584 requests (3 repeats).
- Lesson: the first version with 2 replicas was **2x slower** than 1 (too many threads on 8 cores). One request at a time per replica fixed it.

Notes: On one 8-core machine, a second replica mainly buys availability; the about 25 % speed gain comes from using more cores.

## Slide 8. Real study data
- The runner retrains the study's real networks **bit-identically** to the networks in the paper (checked: Recipe A seed 101, same weights, same test AUROC 0.9565, same best epoch 27).
- Under failures, 4 real networks per recipe (A, B, C), full distributed mode (workers with their own disks, a worker killed every 60 s, the coordinator killed once per run): **12/12 networks finished, all bit-identical to the networks in the paper**, through 47 worker kills and 3 coordinator kills.
- Test AUROC as in the paper: A 0.956 to 0.959, B 0.787 to 0.791, C 0.959 to 0.961; all pass the 0.75 learning bar.

Notes: This links the DistSys part to the study: the system can produce the paper's networks even while machines fail.

## Slide 9. Related work, limits and team
Related work (all 2021 or later): CheckFreq (FAST 2021) and GEMINI (SOSP 2023) for checkpointing; Bamboo (NSDI 2023) and Oobleck (SOSP 2023) for training under failures; ExoFlow (OSDI 2023) for exactly-once; fastISM (Bioinformatics 2022) for fast ISM. We claim no new mechanism: we apply known ones to a small CPU-only genomics study and measure them.

Limits, said plainly:
- No run on two physical computers (one person, one laptop). Containers with separate disks stand in.
- The coordinator restarts after a crash (no work lost), but it is not a hot standby: the queue pauses for those seconds.
- The repeated fault experiments use stand-in data (shuffled-label jobs, which are faster). The real-data run covers 12 of the 30 networks, one kill seed.

Team: Rafael built the queue, checkpoints, experiments, ISM jobs and the service (commits 216ff86, e9a1fea). Nicholas: bug fixes, network coordinator, load-balancer failover, containers, experiments and demos (commits from dccc8d6). Final wording: Nicholas.

## Live demo (between slides 7 and 8, about 2.5 minutes)
From `promoter-negatives`, laptop plugged in:
1. `.venv-explain/bin/python -m distsys.demo service` (75 s). Every request prints which load balancer and replica answered. Watch traffic move when r1 is killed and when lb1 is killed; no request fails.
2. `.venv-explain/bin/python -m distsys.demo queue` (60 s). The killed worker's job comes back as "try 2" on another worker; the coordinator is killed and restarted; all jobs finish.
If anything fails live: show slides 5 and 7 and say what failed.

## Questions to expect
- "Isn't this just multiprocessing?" Workers share only the coordinator's address; each has its own disk. Containers demonstrate that. No two-computer run was possible.
- "What if the coordinator dies?" Shown on slide 5: it restarts from its file, no work lost, Docker restarts it automatically. Not a hot standby.
- "Why not Ray?" Shown on slide 5: with the same checkpoints Ray does the same; we built the mechanisms to measure them.
