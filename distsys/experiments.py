"""Experiments of the distributed runner: reference run, baselines, scaling, fault injection.

  python -m distsys.experiments reference --out DIR (--arrays DIR | --synthetic PAIRS) --jobs 12
  python -m distsys.experiments scaling   --out DIR ... --workers 1 2 4 8
  python -m distsys.experiments faults    --out DIR ... --workers 4 --kill-every 40 [--no-checkpoint] [--seed 1]
  python -m distsys.experiments pool      --out DIR ... --workers 4 [--kill-every 40]
  python -m distsys.experiments summarize --out DIR

Every run writes <out>/<label>/metrics.json. `reference` (one process, no queue, no failures) stores the weights hash and test
AUROC of every job; later runs are checked against it, so "failures never change a result" is measured, not assumed.
All workers use one torch thread, so N workers use about N cores. Reference and workers must run on the same machine.
The jobs are the first --jobs label-shuffled controls (stage 'null', recipe C, about 80 s each on the study's laptop) unless --which says otherwise.
"""
import argparse
import json
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import torch  # noqa: E402

from distsys.jobqueue import JobQueue, job_id_for  # noqa: E402
from distsys.jobs import extend_jobs, study_jobs  # noqa: E402
from distsys.store import job_folder  # noqa: E402
from distsys.synthetic import make_synthetic_arrays  # noqa: E402
from distsys.worker import CHECKPOINT_NAME, committed_result  # noqa: E402


def resolve_jobs(args):
    return extend_jobs(study_jobs(args.which, tuple(args.recipes)), args.jobs)


def resolve_arrays(args, out):
    if args.synthetic:
        folder = Path(out) / "synthetic_arrays"
        folder.mkdir(parents=True, exist_ok=True)
        for recipe, name in (("C", "train_arrays_C.npz"), ("D", "train_arrays_D.npz"), ("E", "train_arrays_E5.npz")):
            if not (folder / name).exists():
                make_synthetic_arrays(folder / name, (args.synthetic, args.synthetic // 3, args.synthetic // 3))
        return folder
    return Path(args.arrays)


def write_metrics(folder, metrics):
    Path(folder).mkdir(parents=True, exist_ok=True)
    (Path(folder) / "metrics.json").write_text(json.dumps(metrics, indent=2))
    return metrics


def load_reference(out):
    path = Path(out) / "reference" / "metrics.json"
    return json.loads(path.read_text())["jobs"] if path.exists() else None


def compare_with_reference(rows, reference):
    """rows: {job_id: {'weights_sha256', 'test_auroc'}}. Returns (all jobs present and bit-identical, {missing, different})."""
    if reference is None:
        return None, None
    missing = [job_id for job_id in reference if job_id not in rows]
    different = [job_id for job_id, ref in reference.items() if job_id in rows and rows[job_id]["weights_sha256"] != ref["weights_sha256"]]
    return len(missing) + len(different) == 0, {"missing": len(missing), "different": len(different)}


# ---------------------------------------------------------------- reference and sequential baseline
def run_reference(args):
    from distsys.train_job import run_training_job
    out = Path(args.out)
    arrays = resolve_arrays(args, out)
    torch.set_num_threads(1)
    folder = out / "reference"
    shutil.rmtree(folder, ignore_errors=True)
    rows, started = {}, time.time()
    for recipe, seed, stage in resolve_jobs(args):
        job = {"recipe": recipe, "seed": seed, "stage": stage, "attempts": 1}
        job_id = job_id_for(recipe, seed, stage)
        result = run_training_job(job, folder / job_id, folder / job_id / CHECKPOINT_NAME, arrays, checkpoint_every=0)
        rows[job_id] = {"weights_sha256": result["weights_sha256"], "test_auroc": result["test_auroc"], "seconds": result["seconds"]}
        print(f"reference {job_id}: test {result['test_auroc']:.4f} ({result['seconds']}s)", flush=True)
    return write_metrics(folder, {"kind": "reference", "jobs_count": len(rows), "wall_seconds": time.time() - started, "jobs": rows,
                                  "torch": torch.__version__, "threads": 1})


# ---------------------------------------------------------------- queue runs, with optional fault injection
def spawn_worker(db, results, arrays, name, lease, checkpoint_every, max_attempts, extra_args=()):
    return subprocess.Popen([sys.executable, "-m", "distsys.cli", "worker", "--db", str(db), "--results", str(results), "--arrays", str(arrays),
                             "--lease", str(lease), "--threads", "1", "--checkpoint-every", str(checkpoint_every), "--max-attempts", str(max_attempts),
                             "--name", name, *extra_args], cwd=ROOT)


def kill_one(queue, results, workers, rng, now):
    """SIGKILL (or TerminateProcess) one random live worker. Returns a record with the work that was lost, or None."""
    alive = [(name, proc) for name, proc in workers.items() if proc.poll() is None]
    if not alive:
        return None
    name, proc = rng.choice(alive)
    row = queue.connection.execute("SELECT * FROM jobs WHERE state = 'running' AND worker = ?", (name,)).fetchone()
    wasted, job_id = None, None
    if row is not None:
        job_id = row["job_id"]
        checkpoint = job_folder(results, row["recipe"], row["seed"], row["stage"]) / CHECKPOINT_NAME
        last_progress = row["started_at"]
        if checkpoint.exists():
            last_progress = max(last_progress, checkpoint.stat().st_mtime)
        wasted = now - last_progress
    proc.kill()
    proc.wait()
    queue.log_event(job_id or "-", row["attempts"] if row is not None else None, name, "killed", None if wasted is None else f"{wasted:.2f}", now=now)
    return {"at": now, "worker": name, "job_id": job_id, "wasted_seconds": wasted}


def start_coordinator(db, port, max_attempts, results_root=None):
    """The queue-server process. results_root: the folder for results that workers send (None: workers share a folder)."""
    extra = ["--results", str(results_root)] if results_root is not None else []
    return subprocess.Popen([sys.executable, "-m", "distsys.cli", "queue-server", "--db", str(db), "--port", str(port),
                             "--max-attempts", str(max_attempts), *extra], cwd=ROOT)


def free_port():
    import socket
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class CoordinatorCrashes:
    """With --via-coordinator: the queue-server process, SIGKILLed at --kill-coordinator-at seconds (if given) and started
    again --coordinator-down seconds later. Without it: nothing, and workers open the SQLite file directly."""

    def __init__(self, args, db, results_root=None):
        self.args, self.db, self.results_root = args, db, results_root
        self.port = free_port() if args.via_coordinator else None
        self.process = start_coordinator(db, self.port, args.max_attempts, results_root) if args.via_coordinator else None
        self.killed_at, self.restarted_at = None, None

    def worker_location(self):
        return f"http://127.0.0.1:{self.port}" if self.process else self.db

    def step(self, started, now):
        """Kills or restarts the coordinator when its time has come."""
        if self.process is None or self.args.kill_coordinator_at is None:
            return
        if self.killed_at is None and now - started >= self.args.kill_coordinator_at:
            self.process.kill()
            self.process.wait()
            self.killed_at = now - started
        elif self.killed_at is not None and self.restarted_at is None and now - started >= self.killed_at + self.args.coordinator_down:
            self.process = start_coordinator(self.db, self.port, self.args.max_attempts, self.results_root)
            self.restarted_at = now - started

    def stop(self):
        if self.process is not None:
            self.process.kill()
            self.process.wait()


def run_queue(args, label, workers, kill_every=None, checkpoint_every=1):
    out = Path(args.out)
    arrays = resolve_arrays(args, out)
    folder = out / label
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    db, results = folder / "queue.db", folder / "results"
    queue = JobQueue(db, args.max_attempts)
    jobs = resolve_jobs(args)
    queue.enqueue(jobs)
    rng = random.Random(args.seed)
    if args.send_results and not args.via_coordinator:
        raise SystemExit("--send-results needs --via-coordinator")
    coordinator = CoordinatorCrashes(args, db, results if args.send_results else None)
    live, kills, started = {}, [], time.time()
    next_kill = started + rng.expovariate(1 / kill_every) if kill_every else None
    spawned = 0

    def spawn():
        nonlocal spawned
        spawned += 1
        name = f"w{spawned}"
        if args.send_results:  # each worker gets its own folder, as if on its own machine; results reach `results` via the coordinator
            live[name] = spawn_worker(coordinator.worker_location(), folder / "worker_disks" / name, arrays, name, args.lease,
                                      checkpoint_every, args.max_attempts, ["--send-results"])
        else:
            live[name] = spawn_worker(coordinator.worker_location(), results, arrays, name, args.lease, checkpoint_every, args.max_attempts)

    for _ in range(workers):
        spawn()
    deadline = started + args.timeout
    while True:
        counts = queue.counts()
        if counts["queued"] == 0 and counts["running"] == 0:
            break
        if time.time() > deadline:
            print("timeout, stopping this run")
            break
        now = time.time()
        coordinator.step(started, now)
        if next_kill and now >= next_kill:
            record = kill_one(queue, results, live, rng, now)
            if record:
                kills.append(record)
            next_kill = now + rng.expovariate(1 / kill_every)
        for name, proc in list(live.items()):  # self-healing: a dead worker is replaced, so N workers keep running
            if proc.poll() is not None:
                del live[name]
                if proc.returncode != 0 and queue.counts()["queued"] + queue.counts()["running"] > 0:
                    time.sleep(args.respawn_delay)
                    spawn()
        time.sleep(0.2)
    wall = time.time() - started
    for proc in live.values():
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
    coordinator.stop()
    metrics = queue_metrics(queue, results, args, label, workers, kill_every, checkpoint_every, wall, kills)
    metrics.update({"via_coordinator": bool(args.via_coordinator), "send_results": bool(args.send_results), "coordinator_killed_at": coordinator.killed_at,
                    "coordinator_restarted_at": coordinator.restarted_at})
    return write_metrics(folder, metrics)


def queue_metrics(queue, results, args, label, workers, kill_every, checkpoint_every, wall, kills):
    rows, attempts = {}, 0
    for job in queue.all_jobs():
        attempts += job["attempts"]
        result = committed_result(queue, results, job)
        if result:
            rows[job["job_id"]] = {"weights_sha256": result["weights_sha256"], "test_auroc": result["test_auroc"],
                                   "attempt": job["winning_attempt"], "resumed_from_epoch": result["resumed_from_epoch"]}
    events = queue.all_events()
    recoveries = []
    for kill in kills:
        if kill["job_id"] and kill["job_id"] != "-":
            later = [e["at"] for e in events if e["job_id"] == kill["job_id"] and e["event"] == "claimed" and e["at"] > kill["at"]]
            if later:
                recoveries.append(min(later) - kill["at"])
    same, wrong = compare_with_reference(rows, load_reference(args.out))
    counts = queue.counts()
    claims = {(e["job_id"], e["attempt"]): e["at"] for e in events if e["event"] == "claimed"}
    commits = {(e["job_id"], e["attempt"]): e["at"] for e in events if e["event"] == "committed"}
    durations = [commits[k] - claims[k] for k in commits if k in claims]
    busy = sum(durations)
    return {"kind": "queue", "kill_seed": args.seed, "job_seconds": durations, "mean_job_seconds": busy / len(durations) if durations else None,
            "busy_fraction": busy / (workers * wall) if wall else None, "label": label, "workers": workers, "jobs": rows, "jobs_total": len(resolve_jobs(args)),
            "jobs_finished": counts["finished"], "jobs_failed": counts["failed"], "wall_seconds": wall, "kill_every": kill_every,
            "checkpoint_every": checkpoint_every, "lease_seconds": args.lease, "max_attempts": args.max_attempts, "attempts": attempts, "kills": len(kills),
            "kills_with_a_running_job": sum(1 for k in kills if k["job_id"] not in (None, "-")),
            "wasted_seconds_total": sum(k["wasted_seconds"] or 0 for k in kills), "recovery_seconds": recoveries,
            "identical_to_reference": same, "mismatches": wrong, "torch": torch.__version__}


def run_scaling(args):
    return [run_queue(args, f"scale_n{n}", n, None, args.checkpoint_every) for n in args.workers]


def run_faults(args):
    label = args.label or ("faults_nockpt" if args.no_checkpoint else "faults")
    return run_queue(args, f"{label}_n{args.workers[0]}_s{args.seed}", args.workers[0], args.kill_every, 0 if args.no_checkpoint else args.checkpoint_every)


# ---------------------------------------------------------------- baseline: plain process pool, no checkpoints, no retry
def _pool_task(job, folder, arrays):
    from distsys.train_job import run_training_job
    torch.set_num_threads(1)
    job_id = job_id_for(job["recipe"], job["seed"], job["stage"])
    result = run_training_job(job, Path(folder) / job_id, Path(folder) / job_id / CHECKPOINT_NAME, arrays, checkpoint_every=0)
    return job_id, {"weights_sha256": result["weights_sha256"], "test_auroc": result["test_auroc"]}


def run_pool(args):
    out = Path(args.out)
    arrays = resolve_arrays(args, out)
    workers = args.workers[0]
    label = f"pool_n{workers}" + (f"_faults_s{args.seed}" if args.kill_every else "")
    folder = out / label
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    rng = random.Random(args.seed)
    jobs = [{"recipe": r, "seed": s, "stage": st, "attempts": 1} for r, s, st in resolve_jobs(args)]
    rows, kills, broke, started = {}, [], False, time.time()
    stop = threading.Event()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        def chaos():
            while not stop.wait(rng.expovariate(1 / args.kill_every)):
                procs = [p for p in getattr(pool, "_processes", {}).values() if p.is_alive()]
                if procs:
                    rng.choice(procs).kill()
                    kills.append(time.time())
        if args.kill_every:
            threading.Thread(target=chaos, daemon=True).start()
        futures = [pool.submit(_pool_task, job, str(folder / "results"), str(arrays)) for job in jobs]
        for future in futures:
            try:
                job_id, row = future.result()
                rows[job_id] = row
            except BrokenProcessPool:
                broke = True
        stop.set()
    same, wrong = compare_with_reference(rows, load_reference(out))
    return write_metrics(folder, {"kind": "pool", "label": label, "workers": workers, "jobs": rows, "jobs_total": len(jobs),
                                  "jobs_finished": len(rows), "pool_broke": broke, "kill_seed": args.seed, "kills": len(kills), "kill_every": args.kill_every,
                                  "wall_seconds": time.time() - started, "identical_to_reference": same, "mismatches": wrong})


# ---------------------------------------------------------------- summary
def amdahl_serial_fraction(speedups):
    """Least-squares serial fraction f in S(n) = 1 / (f + (1 - f) / n), found on a grid."""
    best = min((sum((1 / (f + (1 - f) / n) - s) ** 2 for n, s in speedups.items()), f) for f in [i / 1000 for i in range(1001)])
    return best[1]


def fmt(value, digits=1):
    return "n/a" if value is None else f"{value:.{digits}f}"


def mean_sd(values):
    values = [v for v in values if v is not None]
    if not values:
        return "n/a"
    mean = sum(values) / len(values)
    sd = (sum((v - mean) ** 2 for v in values) / (len(values) - 1)) ** 0.5 if len(values) > 1 else 0.0
    return f"{mean:.1f} ± {sd:.1f}" if len(values) > 1 else f"{mean:.1f}"


def aggregate_lines(metrics):
    """One row per variant (label without the kill seed), over all kill seeds that were run."""
    groups = {}
    for key, m in metrics.items():
        if m.get("kind") in ("queue", "pool") and "kill_seed" in m and m.get("kill_every"):
            groups.setdefault(key.rsplit("_s", 1)[0], []).append(m)
    if not groups:
        return []
    lines = ["## Repeated fault runs (mean ± SD over kill seeds)", "",
             "| variant | kill seeds | kills | jobs finished (mean) | runs with all jobs finished | wall s | work lost s | recovery s (mean of runs) | pool broke | finished jobs identical to reference |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for name, runs in sorted(groups.items()):
        recoveries = [sum(r["recovery_seconds"]) / len(r["recovery_seconds"]) for r in runs if r.get("recovery_seconds")]
        identical = [(r.get("mismatches") or {}).get("different", 0) == 0 for r in runs]  # unfinished jobs are counted in their own column
        lines.append(f"| {name} | {len(runs)} | {mean_sd([r['kills'] for r in runs])} | {mean_sd([r['jobs_finished'] for r in runs])} of {runs[0]['jobs_total']} | "
                     f"{sum(1 for r in runs if r['jobs_finished'] == r['jobs_total'])}/{len(runs)} | {mean_sd([r['wall_seconds'] for r in runs])} | "
                     f"{mean_sd([r.get('wasted_seconds_total') for r in runs])} | {mean_sd(recoveries)} | {sum(1 for r in runs if r.get('pool_broke'))}/{len(runs)} | "
                     f"{'all' if all(identical) else 'NO: some differ'} |")
    lines += ["", "A run where a job failed for good counts those jobs as unfinished. Pool runs have no recovery by design.", ""]
    return lines


def summarize(args):
    out = Path(args.out)
    metrics = {p.parent.name: json.loads(p.read_text()) for p in sorted(out.glob("*/metrics.json"))}
    lines = ["# Experiment summary", ""]
    scale = {m["workers"]: m for k, m in metrics.items() if k.startswith("scale_n")}
    if scale:
        base = scale[min(scale)]["wall_seconds"] * min(scale)
        lines += ["## Scaling (queue, no failures)", "", "| workers | wall s | speedup | efficiency | mean job s | busy % | jobs | identical to reference |", "|---|---|---|---|---|---|---|---|"]
        speedups = {}
        for n in sorted(scale):
            m = scale[n]
            speedups[n] = base / m["wall_seconds"]
            lines.append(f"| {n} | {m['wall_seconds']:.1f} | {speedups[n]:.2f} | {speedups[n] / n:.2f} | {fmt(m.get('mean_job_seconds'))} | {fmt(None if m.get('busy_fraction') is None else 100 * m['busy_fraction'])} | {m['jobs_finished']}/{m['jobs_total']} | {m['identical_to_reference']} |")
        lines += ["", f"Amdahl serial fraction fitted to these speedups: {amdahl_serial_fraction(speedups):.3f}", ""]
    for key, m in metrics.items():
        if m["kind"] == "queue" and key.startswith("faults"):
            rec = m["recovery_seconds"]
            lines += [f"## {key}", "", f"- workers {m['workers']}, a random worker killed every ~{m['kill_every']} s, checkpoint every {m['checkpoint_every']} epoch(s), lease {m['lease_seconds']} s",
                      f"- kills {m['kills']} ({m['kills_with_a_running_job']} hit a running job), attempts {m['attempts']} for {m['jobs_total']} jobs",
                      f"- jobs finished {m['jobs_finished']}/{m['jobs_total']}, failed {m['jobs_failed']}, wall {m['wall_seconds']:.1f} s",
                      f"- work lost to kills (since last checkpoint): {m['wasted_seconds_total']:.1f} s",
                      f"- recovery (kill to the job being claimed again): " + (f"mean {sum(rec) / len(rec):.1f} s, max {max(rec):.1f} s" if rec else "n/a"),
                      f"- all finished jobs bit-identical to the unfailed reference: {m['identical_to_reference']} (unfinished jobs and wrong results: {m['mismatches']}; a job that failed for good counts as unfinished)", ""]
        if m["kind"] == "pool":
            lines += [f"## {key} (plain process pool, no checkpoint, no retry)", "",
                      f"- jobs finished {m['jobs_finished']}/{m['jobs_total']}, pool broke: {m['pool_broke']}, kills {m['kills']}, wall {m['wall_seconds']:.1f} s",
                      f"- identical to reference: {m['identical_to_reference']}", ""]
    lines += aggregate_lines(metrics)
    (out / "summary.md").write_text("\n".join(lines))
    print("\n".join(lines))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="distsys.experiments")
    parser.add_argument("command", choices=["reference", "scaling", "faults", "pool", "summarize"])
    parser.add_argument("--out", required=True)
    parser.add_argument("--arrays")
    parser.add_argument("--synthetic", type=int, help="use synthetic arrays with this many training pairs (dry run)")
    parser.add_argument("--which", default="null", choices=["real", "null", "all"])
    parser.add_argument("--recipes", nargs="+", default=["C"])
    parser.add_argument("--jobs", type=int, default=12)
    parser.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4, 8])
    parser.add_argument("--lease", type=float, default=10.0)
    parser.add_argument("--checkpoint-every", type=int, default=1)
    parser.add_argument("--no-checkpoint", action="store_true")
    parser.add_argument("--kill-every", type=float, default=None, help="mean seconds between kills (exponential)")
    parser.add_argument("--max-attempts", type=int, default=3, help="3 is the rule; fault runs with many kills may need more (report it)")
    parser.add_argument("--respawn-delay", type=float, default=1.0)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--label", default=None)
    parser.add_argument("--via-coordinator", action="store_true", help="workers reach the queue over HTTP through a queue-server process")
    parser.add_argument("--kill-coordinator-at", type=float, default=None, help="seconds into the run to SIGKILL the queue-server")
    parser.add_argument("--coordinator-down", type=float, default=10.0, help="seconds before the killed queue-server is started again")
    parser.add_argument("--send-results", action="store_true", help="with --via-coordinator: no shared results folder; workers send results")
    parser.add_argument("--timeout", type=float, default=6 * 3600)
    args = parser.parse_args(argv)
    if args.command != "summarize" and not (args.arrays or args.synthetic):
        parser.error("give --arrays DIR or --synthetic PAIRS")
    {"reference": run_reference, "scaling": run_scaling, "faults": run_faults, "pool": run_pool, "summarize": summarize}[args.command](args)


if __name__ == "__main__":
    main()
