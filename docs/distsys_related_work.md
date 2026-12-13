# DistSys related work (verified 2026-12-13)

All papers are peer-reviewed and from 2021 or later. Each was seen on a publisher, USENIX, ACM or Crossref page during the search of 2026-12-13. Two of them were checked a second time (Ownership and AlpaServe pages: title and authors match). Boki's one-line summary comes from its title and from how Halfmoon describes it; its abstract was not read.

## How each one differs from this project

| Topic | Paper | Venue | DOI or page | What it does, and the difference |
|---|---|---|---|---|
| Checkpointing | Mohan et al., CheckFreq: Frequent, Fine-Grained DNN Checkpointing | USENIX FAST 2021 | usenix.org/conference/fast21/presentation/mohan | Checkpoints as often as every iteration and tunes the frequency to limit GPU slowdown. Here: once per epoch on CPU, and the resumed job must give bit-identical weights. |
| Checkpointing | Eisenman et al., Check-N-Run | USENIX NSDI 2022 | usenix.org/conference/nsdi22/presentation/eisenman | Shrinks huge recommendation-model checkpoints (saves only what changed, compressed). Here the checkpoint is 230 KB, so size is not the problem. |
| Checkpointing | Wang et al., GEMINI: Fast Failure Recovery in Distributed Training with In-Memory Checkpoints | SOSP 2023 | 10.1145/3600006.3613145 | Keeps checkpoints in local and remote CPU memory for fast recovery of large GPU jobs. Here: durable storage, and the job resumes on another worker. |
| Checkpoint interval | Benoit et al., Checkpointing à la Young/Daly: An Overview | IC3 2022 (ACM) | 10.1145/3549206.3549328 | Surveys when T = sqrt(2 C M) is valid (it was made for tightly coupled HPC jobs). Cite it where the formula is used. |
| Checkpoint interval | Bautista-Gomez et al., A survey on checkpointing strategies: Should we always checkpoint à la Young/Daly? | Future Generation Computer Systems 2024 | 10.1016/j.future.2024.07.022 | When Young/Daly holds and when other strategies are better. HPC, not deep learning. |
| Failures and preemption | Thorpe et al., Bamboo | USENIX NSDI 2023 | usenix.org/conference/nsdi23/presentation/thorpe | Redundant computation so preempted spot GPUs do not stop pipeline training. Here: restart the whole small job from its checkpoint. |
| Failures and preemption | Jang et al., Oobleck | SOSP 2023 | 10.1145/3600006.3613152 | Reshapes pipeline-parallel training onto the GPUs that remain. Here: single-process jobs, no model parallelism. |
| Failures and preemption | Athlur et al., Varuna | EuroSys 2022 | 10.1145/3492321.3519584 | 200-billion-parameter models on preemptible VMs, reconfigured when VMs are reclaimed. Here: many small seed jobs. |
| Fast ISM | Nair et al., fastISM | Bioinformatics 38(9) 2022 | 10.1093/bioinformatics/btac135 | More than 10x faster ISM by recomputing only the region a mutation affects, on one machine. Here: the plain ISM, split across workers. The two can be combined. |
| Fast ISM | Schreiber et al., Yuzu (compressed sensing for ISM) | Bioinformatics 38(14) 2022 | 10.1093/bioinformatics/btac385 | Cuts ISM to a near-constant number of forward passes. Also reduces compute rather than distributing it. |
| Serving | Romero et al., INFaaS | USENIX ATC 2021 | usenix.org/conference/atc21/presentation/romero | Chooses model variant and hardware per query, autoscales. No client failover between load balancers. |
| Serving | Li et al., AlpaServe | USENIX OSDI 2023 | usenix.org/conference/osdi23/presentation/li-zhouhan | Model parallelism across GPUs to cut latency under bursts. Optimizes latency, not availability. |
| Serving | Zhang et al., SHEPHERD | USENIX NSDI 2023 | usenix.org/conference/nsdi23/presentation/zhang-hong | Scheduling with batching and preemption for goodput under spikes. No replica failover. |
| Exactly-once workflows | Zhuang et al., ExoFlow: A Universal Workflow System for Exactly-Once DAGs | USENIX OSDI 2023 | usenix.org/conference/osdi23/presentation/zhuang | Exactly-once recovery as a layer separate from execution, on Ray. The closest match to this project's queue with first-commit-wins. |
| Task fault tolerance | Wang et al., Ownership: A Distributed Futures System for Fine-Grained Tasks | USENIX NSDI 2021 | usenix.org/conference/nsdi21/presentation/cheng | Each object's owner manages its recovery (Ray). Decentralized, where this project has one central coordinator. |
| Exactly-once | Jia and Witchel, Boki: Stateful Serverless Computing with Shared Logs | SOSP 2021 | 10.1145/3477132.3483541 | Shared logs for consistency and exactly-once in serverless functions. Contrast: attempt-number fencing here. (Abstract not read.) |
| Exactly-once | Qi et al., Halfmoon: Log-Optimal Fault-Tolerant Stateful Serverless Computing | SOSP 2023 | 10.1145/3600006.3613154 | Notes that plain retries can apply duplicate updates, the problem fencing solves here; exactly-once with minimal logging. |

## What can and cannot be claimed

- Can: these systems target GPU clusters, very large models or serverless platforms. This project applies the same mechanisms (leases with fencing, checkpoint and restart, replicas with failover) to a small CPU-only genomics study and measures them on its own jobs: work lost per kill against checkpoint interval, recovery after coordinator and replica crashes, and bit-identical results.
- Cannot: that any single mechanism is new. Each one exists in the papers above.
- Not found: a peer-reviewed 2021-or-later paper that applies T = sqrt(2 C M) to deep-learning training. One arXiv preprint does ("Revisiting Reliability in Large-Scale ML Research Clusters", arXiv 2410.21680), and it can only be cited as a preprint. No 2021-or-later paper specifically about leases or fencing tokens was verified.
- Rejected: funcX (HPDC 2020, too old).
