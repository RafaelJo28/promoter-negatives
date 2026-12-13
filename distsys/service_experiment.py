"""Model service experiment: latency and throughput with 1 vs 2 replicas, then one replica killed and restarted under traffic.

Every replica and the load balancer run as separate processes started through `python -m distsys.cli`, as in a deployment.
Clients are threads in this process that send /score requests to the load balancer back to back for a fixed time.
Writes <out>/metrics.json (one entry per phase) and <out>/requests.csv (one row per request).

  python -m distsys.service_experiment --out runs/service --arrays data/processed/v2/train_arrays_C.npz \
      --model-c data/processed/v2/runs/C_seed101.pt --model-d data/processed/v2/runs/D_seed201.pt
"""
import argparse
import csv
import json
import os
import socket
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

REQUEST_TIMEOUT = 120.0


def test_split_sequences(arrays_path, count):
    """The first `count` test-split promoters of a study arrays file, as 601-letter strings."""
    archive = np.load(arrays_path, allow_pickle=True)
    test_rows = archive["positives"][archive["positive_split"] == "test"][:count]
    return ["".join("ACGT"[base] for base in row) for row in test_rows]


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def start_replica(name, port, model_c, model_d, threads):
    """Starts one replica process with `threads` torch threads."""
    environment = dict(os.environ, OMP_NUM_THREADS=str(threads), MKL_NUM_THREADS=str(threads))
    command = [sys.executable, "-m", "distsys.cli", "serve", "--name", name, "--port", str(port),
               "--model-c", str(model_c), "--model-d", str(model_d)]
    return subprocess.Popen(command, env=environment, stdout=subprocess.DEVNULL)


def start_load_balancer(port, replica_urls):
    command = [sys.executable, "-m", "distsys.cli", "lb", "--port", str(port)]
    for url in replica_urls:
        command += ["--replica", url]
    return subprocess.Popen(command, stdout=subprocess.DEVNULL)


def wait_until_answering(url, timeout=60.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url + "/health", timeout=2):
                return
        except (urllib.error.URLError, ConnectionError, OSError):
            time.sleep(0.2)
    raise RuntimeError(f"{url} did not answer within {timeout} s")


def send_score_request(lb_url, sequence):
    """One /score request. Returns (status code, answering replica or None). Never raises."""
    request = urllib.request.Request(lb_url + "/score", data=json.dumps({"sequence": sequence}).encode(),
                                     method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            return response.status, json.loads(response.read()).get("replica")
    except urllib.error.HTTPError as error:
        return error.code, None
    except Exception:
        return 0, None


def run_client(lb_url, sequences, client_id, phase_start, stop_at, records):
    """Sends requests back to back until stop_at and appends one record per request to `records`."""
    index = client_id
    while time.time() < stop_at:
        started = time.time()
        status, replica = send_score_request(lb_url, sequences[index % len(sequences)])
        records.append({"client": client_id, "start": started - phase_start, "latency": time.time() - started,
                        "status": status, "replica": replica})
        index += 1


def run_traffic(lb_url, sequences, clients, seconds, phase_start, events=()):
    """Runs `clients` client threads for `seconds`. events: (seconds after start, function) called on the way."""
    records = []
    stop_at = phase_start + seconds
    threads = [threading.Thread(target=run_client, args=(lb_url, sequences, c, phase_start, stop_at, records)) for c in range(clients)]
    for thread in threads:
        thread.start()
    for at, action in events:
        time.sleep(max(0.0, phase_start + at - time.time()))
        action()
    for thread in threads:
        thread.join()
    return records


def summarize_requests(records, seconds):
    ok = [r for r in records if r["status"] == 200]
    latencies = sorted(r["latency"] for r in ok)
    by_replica = {}
    for r in ok:
        by_replica[r["replica"]] = by_replica.get(r["replica"], 0) + 1
    return {
        "requests": len(records), "ok": len(ok), "errors": len(records) - len(ok),
        "throughput_per_second": len(ok) / seconds,
        "latency_p50": statistics.median(latencies) if latencies else None,
        "latency_p95": latencies[int(0.95 * (len(latencies) - 1))] if latencies else None,
        "latency_max": latencies[-1] if latencies else None,
        "served_by_replica": by_replica,
    }


class Deployment:
    """Replica processes and a load balancer in front of them, all on free local ports."""

    def __init__(self, n_replicas, model_c, model_d, threads):
        self.model_c, self.model_d, self.threads = model_c, model_d, threads
        self.ports = [free_port() for _ in range(n_replicas)]
        self.replicas = [start_replica(f"r{i + 1}", port, model_c, model_d, threads) for i, port in enumerate(self.ports)]
        for port in self.ports:
            wait_until_answering(f"http://127.0.0.1:{port}")
        lb_port = free_port()
        self.lb_url = f"http://127.0.0.1:{lb_port}"
        self.load_balancer = start_load_balancer(lb_port, [f"http://127.0.0.1:{port}" for port in self.ports])
        wait_until_answering(self.lb_url)

    def kill_replica(self, index):
        """SIGKILL: no clean shutdown, as in a crash."""
        self.replicas[index].kill()
        self.replicas[index].wait()

    def restart_replica(self, index):
        self.replicas[index] = start_replica(f"r{index + 1}", self.ports[index], self.model_c, self.model_d, self.threads)

    def stop(self):
        for process in self.replicas + [self.load_balancer]:
            process.kill()
            process.wait()


def run_scaling_phase(args, sequences, n_replicas, clients):
    deployment = Deployment(n_replicas, args.model_c, args.model_d, args.threads)
    try:
        send_score_request(deployment.lb_url, sequences[0])  # warm-up, not measured
        records = run_traffic(deployment.lb_url, sequences, clients, args.seconds, time.time())
    finally:
        deployment.stop()
    return f"replicas{n_replicas}_clients{clients}", records, summarize_requests(records, args.seconds)


def run_kill_phase(args, sequences):
    """2 replicas, r1 killed at kill_at and started again at restart_at."""
    deployment = Deployment(2, args.model_c, args.model_d, args.threads)
    events = [(args.kill_at, lambda: deployment.kill_replica(0)), (args.restart_at, lambda: deployment.restart_replica(0))]
    try:
        send_score_request(deployment.lb_url, sequences[0])
        records = run_traffic(deployment.lb_url, sequences, args.kill_clients, args.kill_seconds, time.time(), events)
    finally:
        deployment.stop()
    summary = summarize_requests(records, args.kill_seconds)
    summary["kill_at"], summary["restart_at"] = args.kill_at, args.restart_at
    summary["served_by_replica_per_10s"] = served_per_window(records, 10.0)
    return "kill_and_restart", records, summary


def served_per_window(records, window):
    """{window start: {replica: ok requests started in that window}}, to show the switch-over and the rejoin."""
    table = {}
    for r in records:
        key = str(int(r["start"] // window * window))
        name = r["replica"] if r["status"] == 200 else "error"
        table.setdefault(key, {}).setdefault(name, 0)
        table[key][name] += 1
    return dict(sorted(table.items(), key=lambda item: float(item[0])))


def write_outputs(out, phases):
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps({label: summary for label, _, summary in phases}, indent=2))
    with (out / "requests.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["phase", "client", "start", "latency", "status", "replica"])
        writer.writeheader()
        for label, records, _ in phases:
            for record in records:
                writer.writerow({"phase": label, **record})


def main(argv=None):
    parser = argparse.ArgumentParser(prog="distsys.service_experiment")
    parser.add_argument("--out", required=True)
    parser.add_argument("--arrays", required=True, help="a study arrays .npz; its test-split promoters are the request sequences")
    parser.add_argument("--model-c", required=True)
    parser.add_argument("--model-d", required=True)
    parser.add_argument("--sequences", type=int, default=50)
    parser.add_argument("--threads", type=int, default=4, help="torch threads per replica")
    parser.add_argument("--clients", type=int, nargs="+", default=[1, 2, 4, 8])
    parser.add_argument("--seconds", type=float, default=30.0, help="length of each scaling phase")
    parser.add_argument("--kill-clients", type=int, default=4)
    parser.add_argument("--kill-seconds", type=float, default=60.0)
    parser.add_argument("--kill-at", type=float, default=20.0)
    parser.add_argument("--restart-at", type=float, default=35.0)
    args = parser.parse_args(argv)

    sequences = test_split_sequences(args.arrays, args.sequences)
    phases = []
    for n_replicas in (1, 2):
        for clients in args.clients:
            phases.append(run_scaling_phase(args, sequences, n_replicas, clients))
            print(phases[-1][0], json.dumps(phases[-1][2]), flush=True)
    phases.append(run_kill_phase(args, sequences))
    print(phases[-1][0], json.dumps(phases[-1][2]), flush=True)
    write_outputs(Path(args.out), phases)


if __name__ == "__main__":
    main()
