"""The job queue over the network: a coordinator process owns the SQLite file, workers on any machine call it over HTTP.

  python -m distsys.cli queue-server --db runs/queue.db --port 8100 [--host 0.0.0.0 to accept other machines]
  python -m distsys.cli worker --db http://COORDINATOR:8100 --results SHARED/results --arrays runs/standin

Only the coordinator touches the database, so the queue no longer needs a file system shared by every worker. Results and
checkpoints still go to `--results`, which must be one folder every worker can reach (a network share across machines, as on
a cluster) so that a replacement worker can resume from the dead worker's checkpoint.

Leases are judged by the coordinator's clock only: workers never send a time, so machines whose clocks differ cannot expire
each other's leases by mistake.

The coordinator keeps no state outside the SQLite file. If it crashes, a restarted coordinator continues from the file;
workers retry their calls until it is back (up to RemoteJobQueue.retry_seconds). A call that was applied but whose answer was
lost is safe to resend: a second claim only costs one lease timeout, and a second finish of the same attempt is refused.
"""
import json
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from distsys.jobqueue import MAX_ATTEMPTS, JobQueue

# The JobQueue methods a worker calls. Nothing else is reachable over the network.
WORKER_METHODS = ("claim_next", "heartbeat", "finish", "fail_attempt", "log_event", "requeue_expired", "counts")


def open_queue(location, max_attempts=MAX_ATTEMPTS):
    """A RemoteJobQueue for an http:// address, else a JobQueue on the SQLite file at that path."""
    if str(location).startswith(("http://", "https://")):
        return RemoteJobQueue(str(location))
    return JobQueue(location, max_attempts)


class RemoteJobQueue:
    """The worker-facing methods of JobQueue, each one an HTTP call to the coordinator. Retries while the coordinator is down."""

    def __init__(self, url, retry_seconds=120.0, timeout=30.0):
        self.url = url.rstrip("/")
        self.retry_seconds = retry_seconds
        self.timeout = timeout

    def call(self, method, **arguments):
        """Calls `method` on the coordinator. Raises ConnectionError if it cannot be reached for retry_seconds."""
        body = json.dumps(arguments).encode()
        deadline = time.time() + self.retry_seconds
        while True:
            request = urllib.request.Request(f"{self.url}/call/{method}", data=body, method="POST",
                                             headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    return json.loads(response.read())["value"]
            except urllib.error.HTTPError:
                raise
            except (urllib.error.URLError, ConnectionError, OSError) as error:
                if time.time() > deadline:
                    raise ConnectionError(f"coordinator {self.url} unreachable for {self.retry_seconds:.0f} s: {error}") from error
                time.sleep(0.5)

    def claim_next(self, worker):
        return self.call("claim_next", worker=worker)

    def heartbeat(self, job_id, attempt, last_epoch=None, val_auroc=None):
        return self.call("heartbeat", job_id=job_id, attempt=attempt, last_epoch=last_epoch, val_auroc=val_auroc)

    def finish(self, job_id, attempt, val_auroc=None, test_auroc=None, passed_gate=True):
        return self.call("finish", job_id=job_id, attempt=attempt, val_auroc=val_auroc, test_auroc=test_auroc, passed_gate=passed_gate)

    def fail_attempt(self, job_id, attempt, error):
        return self.call("fail_attempt", job_id=job_id, attempt=attempt, error=error)

    def log_event(self, job_id, attempt, worker, event, detail=None):
        return self.call("log_event", job_id=job_id, attempt=attempt, worker=worker, event=event, detail=detail)

    def requeue_expired(self, lease_seconds):
        return self.call("requeue_expired", lease_seconds=lease_seconds)

    def counts(self):
        return self.call("counts")

    def close(self):
        pass


def make_handler(db_path, max_attempts):
    """A request handler class that runs each call on its own connection to the SQLite file (connections are per thread)."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            method = self.path.removeprefix("/call/")
            if method not in WORKER_METHODS:
                self.send_error(404)
                return
            length = int(self.headers.get("Content-Length", 0))
            arguments = json.loads(self.rfile.read(length) or b"{}")
            queue = JobQueue(db_path, max_attempts)
            try:
                value = getattr(queue, method)(**arguments)
            except Exception as error:
                self.send_error(500, f"{type(error).__name__}: {error}")
                return
            finally:
                queue.close()
            body = json.dumps({"value": value}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path != "/health":
                self.send_error(404)
                return
            body = b'{"ok": true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return Handler


def make_server(db_path, host, port, max_attempts=MAX_ATTEMPTS):
    JobQueue(db_path, max_attempts).close()  # creates the file and its tables before the first call
    return ThreadingHTTPServer((host, port), make_handler(db_path, max_attempts))


def serve(db_path, host, port, max_attempts=MAX_ATTEMPTS):
    server = make_server(db_path, host, port, max_attempts)
    print(f"queue coordinator for {db_path} listening on {host}:{port}", flush=True)
    server.serve_forever()
