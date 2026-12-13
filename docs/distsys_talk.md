# DistSys talk plan, 2026-12-14 09:30

Draft of 2026-12-13 evening. Numbers marked TO FILL come from the overnight runs (`runs/sweep/summary.md`, `runs/service_rep1..3/metrics.json`, `runs/sweep_summary_final.txt`). The talk length was not known when this was written; the outline assumes about 10 minutes plus questions.

Marking guide (course description): principles, algorithms and mathematics 25; computing and system design 25; efficiency, scalability and fault tolerance 20; teamwork 15; presentation and report 15.

## Slides

1. **The problem.** The study trains 60 small networks (3 negative recipes x 10 seeds, plus 30 label-shuffled controls) and scores every base of many promoters by mutating it (ISM, 1,683 forward passes per sequence and network). On ordinary machines, processes die: laptops sleep, jobs get killed, disks fill. Goal: every job finishes exactly once with the same result as a run that never failed, and the trained networks stay available while parts of the service die.
2. **Architecture (one picture).** Left: a coordinator (`queue-server` over one SQLite file), workers anywhere on the network, one shared results folder for results and checkpoints. Right: clients with failover, two stateless load balancers, two replicas holding both networks.
3. **Algorithm: leases and fencing.** A job is claimed with a lease and kept alive by heartbeats; silence for one lease puts it back in the queue, at most 3 tries. The attempt number is a fencing token: the first attempt to commit wins, a late "zombie" attempt is refused. Execution is at least once; commitment is exactly once, because commit is a single conditional update in the database. Leases are judged on the coordinator's clock only.
4. **Mathematics: when to checkpoint.** Young/Daly: best interval T = sqrt(2 C M). Measured on the Mac: checkpoint cost C = 1.1 ms (230 KB), time between kills of one worker M = 240 s, so T is about 0.7 s, far below one epoch (37.8 s). Consequence: checkpoint every epoch, the finest the code allows. Prediction: work lost per kill grows with the interval, roughly half an interval. Measured: TO FILL (work lost per kill for every 1, 2, 4 epochs and never, mean and spread over kill seeds).
5. **Result: fault tolerance.** 4 workers, a random worker SIGKILLed about every 60 s. Jobs finished, work lost, wall time, bit-identical to the unfailed reference: TO FILL from `runs/sweep/summary.md` (5 kill seeds). Plain process pool under the same kills: TO FILL (Rafael's Windows run: 0 of 24, the pool broke at the first kill).
6. **Result: scaling.** Rafael's Windows machine (16 cores, 24 jobs): speedup 1.58 / 2.35 / 3.41 at 2 / 4 / 8 workers, efficiency 0.43 at 8, fitted Amdahl serial fraction 0.201, mean job time rising from 131 s to 221 s. Mac (8 cores, 12 jobs): TO FILL. Why efficiency drops: TO FILL with the measured job times (memory bandwidth and the Mac's 4 fast + 4 slow cores are candidate causes; say "candidate" unless measured).
7. **Result: coordinator crash.** Coordinator SIGKILLed at 300 s and back 10 s later, while workers are also being killed: TO FILL from the `coord_ck1` runs (jobs finished, identical to reference, extra time).
8. **Result: serving.** One request = score plus ISM on both networks, about 1 to 1.4 s. 1 vs 2 replicas, 1/2/4/8 clients: TO FILL (mean over 3 repeats). Replica killed under traffic: TO FILL errors (2 runs so far: 0 errors). Load balancer killed under traffic: TO FILL errors. A lesson worth telling: the first version with 2 replicas was 2x SLOWER than 1 (two replicas each running several requests side by side, 16 threads on 8 cores); one request at a time per replica fixed it (0.38 to 1.17 requests per second at 4 clients).
9. **Live demo** (see below).
10. **Limits, said plainly.** Tonight's runs are on one machine; the design is multi-machine (workers only need the coordinator's address and the shared folder), but no two-machine run was measured. The coordinator restarts from its file; it is not a hot standby, so the queue pauses while it is down. Results need a shared folder. Experiments use stand-in data (real promoters vs Recipe A negatives, label-shuffled jobs) so job times and failures are realistic but no study result depends on them.
11. **Related work and what is different** (full list: `docs/distsys_related_work.md`, 17 verified papers, 2021 or later). Checkpointing for training: CheckFreq (FAST 2021), GEMINI (SOSP 2023). Failures and preemption: Bamboo (NSDI 2023), Oobleck (SOSP 2023). Exactly-once: ExoFlow (OSDI 2023), the closest match to first-commit-wins. Fast ISM: fastISM and Yuzu (Bioinformatics 2022) cut ISM compute on one machine, while this project spreads it across workers (they can be combined). Young/Daly: Benoit et al. (IC3 2022). Claim: the same mechanisms, applied and measured on a small CPU-only genomics study (work lost against checkpoint interval, crash recovery, bit-identical results). Do NOT claim any single mechanism is new.
12. **Teamwork.** From git history: Rafael wrote the queue, checkpoints, experiments, ISM and service (commits `216ff86`, `e9a1fea`). The December 13 commits (`dccc8d6` onward) fixed 4 bugs, added the gate, the network coordinator, load balancer failover, the service experiment, the checkpoint sweep and the demos. Wording of who did what: Nicholas to decide.

## Live demo

Before the talk: laptop plugged in, other apps closed, terminal font large, run from the repo root.

1. `.venv-explain/bin/python -m distsys.demo service` (about 75 s). Point at: each line names the load balancer and replica; at "KILL replica r1" every following request goes to r2 and none fails; r1 comes back after its restart; at "KILL load balancer lb1" the client moves to lb2.
2. `.venv-explain/bin/python -m distsys.demo queue` (about 60 s). Point at: the job of the killed worker w1 reappears as "try 2" on another worker; the coordinator is killed and the workers keep training; after the restart every job is finished.
3. If anything goes wrong live: show the recorded numbers from slides 5 to 8 and say what failed. If a server prints a traceback but requests keep succeeding (seen once in 3 tries), say so and continue.

Rehearse both once in the morning (about 3 minutes).

## Questions to expect

- "Isn't this just multiprocessing?" The workers share nothing but the coordinator's address and a results folder; `--db http://...` works from any machine. Tonight's measurements are on one machine, and the slides say so.
- "What if the coordinator dies?" It restarts from its file and workers retry for up to 120 s (measured: TO FILL). A hot standby would need replicated state (consensus); not built.
- "Why not Ray, Celery or Slurm?" They do all of this at scale (Ray's recovery: Ownership, NSDI 2021; exactly-once on Ray: ExoFlow, OSDI 2023). This project builds the mechanisms by hand to measure them (lease length, checkpoint interval, failover time) on the study's own jobs.
- "Exactly once?" Execution is at least once; the commit is exactly once (first attempt to commit wins, fenced by attempt number), and results are bit-identical, so a repeated execution cannot change the outcome.
