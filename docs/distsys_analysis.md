# DistSys analysis: why the runner is correct, and what its numbers should be

Written 2026-12-13 for gap 3 (thin mathematics). Predictions are written before the overnight numbers are read. Measured values marked TO FILL come from `runs/sweep/summary.md` and `runs/sweep_summary_final.txt`.

## 1. Exactly-once commit

Claim: every job is committed at most once, and a committed result equals the result of a run that never failed.

1. **At most one commit.** Committing is one SQL statement, `UPDATE jobs SET state = finished ... WHERE job_id = ? AND state NOT IN (finished, below_gate)`. SQLite runs it as one atomic transaction, so of two attempts that try to commit, exactly one changes the row and the other sees zero rows changed and is discarded. Example: worker A is paused (not dead) past its lease, worker B takes the job as attempt 2 and commits; when A wakes and tries to commit attempt 1, its update changes nothing.
2. **Each attempt writes only its own folder** (`attempt_<n>`), so a late attempt cannot overwrite the winner's files. The winner is recorded as `winning_attempt`, so readers open the right folder. The attempt number works as a fencing token.
3. **Same result as an unfailed run.** Training is a deterministic function of the seed and the data on one platform, and a checkpoint stores the full state, including the optimizer and both random-number generators. A resumed run therefore continues exactly where the dead one stopped. This is checked, not assumed: every experiment compares weight hashes with an unfailed reference.
4. **Every job eventually ends**, if workers keep being available: a job whose worker dies returns to the queue when its lease runs out, and after `max_attempts` tries it is marked failed instead of retried forever.

So execution is "at least once" (a job may run more than once) and the commit is "exactly once". Together with 3, a repeated execution cannot change the outcome.

## 2. Lease length

A worker renews its lease every `l/3` seconds, so a job is taken back after about `l` seconds of silence: two renewals in a row can be lost without a false alarm.

- **Recovery time** after a worker dies is at most `l` plus the time until some worker looks for work. Only workers looking for work return expired jobs to the queue, so if all others are busy training, the job waits for the first one to finish. Prediction for `l = 10` s with 4 workers on jobs of about 190 s: recovery is usually dominated by waiting for a free worker (up to one job length), not by `l`. Measured mean recovery: TO FILL.
- **False expiry** happens when a live worker cannot renew for `l` seconds (an overloaded machine, a paused laptop). The cost is one wasted duplicate run, never a wrong result (section 1). So `l` trades recovery speed against wasted work, never against correctness.

## 3. Work lost per kill and the checkpoint interval

Let one epoch take `E` seconds and a checkpoint be written every `k` epochs. A kill hits a uniformly random moment of a job, so on average it loses half an interval of work, plus the part of the epoch in progress:

  expected work lost per kill ≈ k·E / 2 (with a checkpoint), and about half the job's elapsed time (without one).

Measured on the Mac: `E` = 37.8 s, so the prediction is about 19 s per kill for `k = 1`, 38 s for `k = 2` and 76 s for `k = 4`. Jobs stop after about 5 epochs, so `k = 4` saves at most one checkpoint, and "never" should lose about half of a 190 s job, about 95 s for a kill late in a job (less on average, since kills also hit young jobs). Measured work lost per kill: TO FILL (k = 1, 2, 4, never; mean and spread over kill seeds).

## 4. Young/Daly

The first-order optimal interval is `T = sqrt(2 C M)` (overview: Benoit et al., IC3 2022). `C` is the time to write one checkpoint and `M` the mean time between failures of one worker.

- `C` = 1.1 ms (230 KB, median of 20 writes on the Mac).
- `M` = 240 s: one random worker of 4 is killed every 60 s on average, so each worker is killed every 4 x 60 s on average.
- `T = sqrt(2 x 0.0011 x 240)` ≈ 0.73 s.

`T` is about 50 times shorter than one epoch, so the best interval the code can offer is 1 epoch. The checkpoint overhead at `k = 1` is `C / E` = 0.0011 / 37.8 ≈ 0.003 %, which is negligible. The formula's assumptions (failures independent and memoryless, `C` much shorter than `M`) hold here by construction: kills are drawn from an exponential distribution.

## 5. Scaling

Amdahl's law: speedup `S(n) = 1 / (s + (1 - s)/n)` with serial fraction `s`. Rafael's Windows run (16 cores, 24 jobs) fits `s` = 0.201: 3.41x at 8 workers. The fitted `s` mixes true serial work with slowdown per job: mean job time rose from 131 s (1 worker) to 221 s (8 workers), which already explains 221 / 131 ≈ 1.7x of the lost speedup. Mac (8 cores, 4 of them efficiency cores, 12 jobs): TO FILL. Prediction: lower efficiency at 8 workers than on Windows, because 4 of the 8 cores are slower.
