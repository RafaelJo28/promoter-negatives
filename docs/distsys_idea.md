# Distributed Systems part: idea for Rafael

Status: idea only. Nothing in this file has been built or measured. The paper may only report what is built and measured.

## One-sentence idea
A fault-tolerant, reproducible job scheduler that runs this study's own experiments (the training runs and the ISM explanations) across several workers, survives worker failures without changing the research results, and serves two trained models behind a load balancer.

## Why this problem
The study needs 60 independent training runs (3 recipes x 10 seeds = 30, plus 30 label-shuffled controls) and then ISM on every network. These jobs are independent, small (the CNN has 13,569 parameters) and must be reproducible: a failure must never change a result. That makes them a real distributed-systems workload, and a failure test takes minutes, not days.

Example: start all runs, kill one worker halfway through. The system notices, gives that run to another worker, resumes from the last saved epoch with the same seed, and the final AUROC matches an unfailed run.

## Where this comes from
`Effects of Negative-Example Construction ... Proposal.docx`, Chapter VIII ("Distributed pipeline and model service"). The proposal assumed three school servers with GPUs. The study actually ran on one Mac on CPU, so the design is shrunk: "servers" are worker processes or containers on one or more machines. The paper must say that the school-server design was replaced.

## What to build
1. **Coordinator and queue.** Holds jobs (recipe, seed, stage). Workers pull jobs, which balances load.
2. **Workers in containers.** Each runs the existing training code (`scripts/cv_position_cnn.py`, the training notebooks) for one job.
3. **Failure detection.** Lease plus heartbeat. A job whose worker is silent for a set time goes back to the queue. Maximum 3 attempts, then it is marked failed.
4. **Checkpoint and resume.** Save weights, optimizer state and random state after every epoch. A resumed job continues with the same seed.
5. **Exactly-once results.** Each job writes to its own folder and writes a marker file last. The first attempt to write the marker wins, later duplicates are discarded. Each file has a checksum.
6. **Parallel explanation.** The ISM for one sequence (561 positions x 3 substitutions = 1,683 mutants) is split across workers.
7. **Model service without a single point of failure.** Two replicas of the service behind a load balancer with health checks. A request is one 601-base sequence, the answer is the score and the ISM values of the Recipe A model and the Recipe B model (repo names C and D).

## Rules that protect the research (from Chapter VIII, Section E)
- A job stopped by the infrastructure is rerun with the same seed and settings, never a new seed.
- A run that finishes but falls below the AUROC gate is reported as failed and never rerun. The study's gate is a test AUROC of at least 0.75 per real network (`configs/config.yaml`, decision 12 in `docs/decisions.md`). The proposal's 0.80 was replaced, and every Recipe B network (own AUROC about 0.789) would fail at 0.80. Label-shuffled controls are not gated.
- Reported ISM and motif results come from the batch pipeline, not from service requests.
- Attempts, resumes and failures per run are reported with the results.

## Experiments (what to measure)
1. **Scaling:** total time with 1, 2, 4 and 8 workers. Report speedup and efficiency, and compare with Amdahl's law.
2. **Fault injection:** kill workers at random times. Report wasted work and recovery time, and check that the final AUROCs match an unfailed run (identical, or within a stated tolerance if some operation is not exactly repeatable).
3. **Checkpoint interval:** vary how often checkpoints are saved. Compare the best interval with the Young/Daly formula.
4. **Service:** latency with 1 versus 2 replicas, and the effect of killing one replica while requests keep arriving.
5. **Baselines (the "advantage over existing approaches" requirement):** a plain sequential run, and a plain process pool with no checkpoints and no retry.

## Mapping to the course marking guide (`Project Description DistSys.pdf`)
| Marking row | Marks | Covered by |
|---|---|---|
| Distributed systems principles, algorithms, mathematics | 25 | Leases and heartbeats, idempotent commit, Young/Daly checkpoint interval, Amdahl speedup |
| Computing and system design techniques | 25 | Queue, containers, sharding, replication, health checks |
| Efficiency, scalability, fault tolerance | 20 | Experiments 1 to 4 |
| Teamwork and collaboration | 15 | Git history, split of work |
| Presentation and reporting | 15 | Live demo (kill a worker), report, manuscript |

Course technique families used: fault tolerance and reliability (checkpointing, replication, self-healing), scalability and performance (load balancing, sharding), cloud and edge (containers), distributed coordination (leases, failure detection), networking (message queue, RPC).

Course deliverables: project report (LaTeX, no page limit), Git repository link, presentation, conference manuscript (6 to 7 pages, IEEE two-column, LaTeX).

## What goes into the single report for now
About half a page: one architecture sentence, then two or three measured numbers (speedup, recovery after a kill, identical AUROCs after failures), and a sentence that the proposal's school-server and GPU design was replaced. The four courses will be split into separate reports later.

## Open points for Rafael
- Which machines and how many workers are available (one Mac with containers, or more machines).
- Which queue to use (a simple one such as Redis, or RabbitMQ). The choice is Rafael's.
- If time is short, build items 1 to 5 and experiments 1 and 2 first. Items 6 and 7 and experiments 3 and 4 come after.
