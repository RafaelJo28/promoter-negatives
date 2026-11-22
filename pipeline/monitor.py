"""Monitoring (proposal Ch. VIII D): job states, resource samples, and a status page.

Every job row already stores recipe, seed, stage, state, attempts, start and end time, last epoch, validation AUROC
and test AUROC. This module adds GPU and disk samples per server and renders everything as text or a web page.
"""
import html
import http.server
import shutil
import socket
import subprocess
import time

from pipeline.jobqueue import JobQueue

STATES = ("queued", "running", "finished", "failed")
GPU_QUERY = ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"]


def read_gpu(run=subprocess.run):
    """(utilization percent, memory MB) of the first GPU, or (None, None) when there is no NVIDIA GPU."""
    try:
        completed = run(GPU_QUERY, capture_output=True, text=True, timeout=10, check=True)
        utilization, memory = completed.stdout.splitlines()[0].split(",")
        return float(utilization), float(memory)
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None, None


def sample_resources(queue: JobQueue, path=".", host=None, now=None):
    gpu_util, gpu_memory = read_gpu()
    free_gb = shutil.disk_usage(path).free / 1e9
    queue.record_sample(host or socket.gethostname(), gpu_util, gpu_memory, free_gb, now=now)


def state_counts(jobs):
    counts = {state: 0 for state in STATES}
    for job in jobs:
        counts[job["state"]] += 1
    return counts


def _format_time(seconds):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(seconds)) if seconds else ""


def status_text(queue: JobQueue):
    jobs = queue.all_jobs()
    lines = ["states: " + ", ".join(f"{state} {n}" for state, n in state_counts(jobs).items()), ""]
    lines.append(f"{'job':26s} {'state':9s} {'tries':>5s} {'epoch':>5s} {'val':>7s} {'test':>7s} worker")
    for job in jobs:
        val = f"{job['val_auroc']:.4f}" if job["val_auroc"] is not None else ""
        test = f"{job['test_auroc']:.4f}" if job["test_auroc"] is not None else ""
        epoch = "" if job["last_epoch"] is None else str(job["last_epoch"])
        lines.append(f"{job['job_id']:26s} {job['state']:9s} {job['attempts']:>5d} {epoch:>5s} {val:>7s} {test:>7s} {job['worker'] or ''}")
    samples = queue.all_samples()
    if samples:
        last = samples[-1]
        lines += ["", f"latest sample {_format_time(last['taken_at'])} on {last['host']}: "
                      f"GPU {last['gpu_util']}% {last['gpu_memory_mb']} MB, disk free {last['disk_free_gb']:.1f} GB"]
    return "\n".join(lines)


def status_html(queue: JobQueue):
    return ("<!doctype html><meta charset='utf-8'><title>Pipeline status</title>"
            f"<pre>{html.escape(status_text(queue))}</pre>")


def serve_status_page(db_path, port=8081):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = status_html(JobQueue(db_path)).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    http.server.ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
