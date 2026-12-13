"""Live demos for the presentation. Each runs on its own clock: no typing needed during the talk.

  python -m distsys.demo service   2 replicas behind 2 load balancers; a replica, then a load balancer, killed and restarted
  python -m distsys.demo queue     a coordinator and 3 workers training on small synthetic data; a worker, then the coordinator, killed

Run from the repo root. `service` needs the study networks (data/processed/v2/runs/C_seed101.pt, D_seed201.pt) and arrays.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from distsys.client import FailoverClient
from distsys.jobqueue import JobQueue
from distsys.service_experiment import Deployment, free_port, test_split_sequences
from distsys.synthetic import make_synthetic_arrays

MODEL_C = Path("data/processed/v2/runs/C_seed101.pt")
MODEL_D = Path("data/processed/v2/runs/D_seed201.pt")
ARRAYS_C = Path("data/processed/v2/train_arrays_C.npz")


def say(started, text):
    print(f"[{time.time() - started:5.1f} s] {text}", flush=True)


def send_requests_until(client, sequences, started, stop_event, lb_names):
    """One request after another, printing who answered, until stop_event is set."""
    count = 0
    while not stop_event.is_set():
        sent = time.time()
        status, answer, lb_url = client.score(sequences[count % len(sequences)])
        count += 1
        if status == 200:
            say(started, f"request {count:3d}: {lb_names[lb_url]} -> {answer['replica']}, "
                         f"score A {answer['recipe_c']['score']:+.2f}  B {answer['recipe_d']['score']:+.2f}, {time.time() - sent:.1f} s")
        else:
            say(started, f"request {count:3d}: FAILED with status {status}")


def demo_service(args):
    sequences = test_split_sequences(ARRAYS_C, 20)
    started = time.time()
    say(started, "starting 2 replicas (each holds both networks) and 2 load balancers ...")
    deployment = Deployment(2, MODEL_C, MODEL_D, threads=4, n_load_balancers=2)
    lb_names = {url: f"lb{i + 1}" for i, url in enumerate(deployment.lb_urls)}
    client = FailoverClient(deployment.lb_urls)
    stop_event = threading.Event()
    sender = threading.Thread(target=send_requests_until, args=(client, sequences, started, stop_event, lb_names))
    sender.start()
    script = [(args.step, "KILL replica r1 (SIGKILL)", lambda: deployment.kill_replica(0)),
              (2 * args.step, "RESTART replica r1", lambda: deployment.restart_replica(0)),
              (3 * args.step, "KILL load balancer lb1 (SIGKILL)", lambda: deployment.kill_load_balancer(0)),
              (4 * args.step, "RESTART load balancer lb1", lambda: deployment.restart_load_balancer(0)),
              (5 * args.step, "done", lambda: None)]
    try:
        for at, text, action in script:
            time.sleep(max(0.0, started + at - time.time()))
            say(started, f"*** {text}")
            action()
    finally:
        stop_event.set()
        sender.join()
        deployment.stop()


def start_process(arguments):
    return subprocess.Popen([sys.executable, "-m", "distsys.cli"] + arguments)


def print_queue_state(started, db):
    """One line per job: state, worker and attempt number, e.g. 'C412 running w2 try 2'. Returns the state counts."""
    queue = JobQueue(db)
    counts, jobs = queue.counts(), queue.all_jobs()
    queue.close()
    cells = [f"{job['recipe']}{job['seed']} {job['state']:8s} {job['worker'] or '-':3s} try {job['attempts']}" for job in jobs]
    say(started, " | ".join(cells))
    return counts


def demo_queue(args):
    folder = Path(tempfile.mkdtemp(prefix="distsys_demo_"))
    db, port = folder / "queue.db", free_port()
    (folder / "arrays").mkdir()
    pairs = args.pairs
    make_synthetic_arrays(folder / "arrays" / "train_arrays_C.npz", (pairs, pairs // 3, pairs // 3))
    JobQueue(db).enqueue([("C", seed, "null") for seed in range(411, 411 + args.jobs)])
    started = time.time()
    say(started, f"coordinator on port {port}, {args.jobs} training jobs, 3 workers")
    coordinator = start_process(["queue-server", "--db", str(db), "--port", str(port)])
    time.sleep(1.5)
    worker_args = ["worker", "--db", f"http://127.0.0.1:{port}", "--results", str(folder / "results"), "--arrays", str(folder / "arrays"),
                   "--lease", "5", "--threads", "1"]
    workers = [start_process(worker_args + ["--name", f"w{i}"]) for i in (1, 2, 3)]
    killed_worker = killed_coordinator = restarted_coordinator = False
    try:
        while True:
            time.sleep(2)
            counts = print_queue_state(started, db)
            elapsed = time.time() - started
            if not killed_worker and elapsed > args.step:
                say(started, "*** KILL worker w1 (SIGKILL): its job goes back to the queue when its lease runs out")
                workers[0].kill()
                killed_worker = True
            elif not killed_coordinator and elapsed > 2 * args.step:
                say(started, "*** KILL the coordinator (SIGKILL): workers keep training and retry their calls")
                coordinator.kill()
                coordinator.wait()
                killed_coordinator = True
            elif killed_coordinator and not restarted_coordinator and elapsed > 2 * args.step + 8:
                say(started, "*** RESTART the coordinator from the same database file")
                coordinator = start_process(["queue-server", "--db", str(db), "--port", str(port)])
                restarted_coordinator = True
            if counts["queued"] == 0 and counts["running"] == 0 and restarted_coordinator:
                break
    finally:
        for process in workers + [coordinator]:
            process.kill()
    say(started, f"all jobs done: {counts}")
    shutil.rmtree(folder, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="distsys.demo")
    parser.add_argument("which", choices=["service", "queue"])
    parser.add_argument("--step", type=float, default=15.0, help="seconds between scripted events")
    parser.add_argument("--jobs", type=int, default=6, help="queue demo: number of training jobs")
    parser.add_argument("--pairs", type=int, default=800,
                        help="queue demo: training pairs per job; 800 makes a job last long enough for the kills to hit it")
    args = parser.parse_args(argv)
    if args.which == "service":
        demo_service(args)
    else:
        demo_queue(args)


if __name__ == "__main__":
    main()
