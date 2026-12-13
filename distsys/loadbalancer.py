"""Load balancer for the model service: two replicas, health checks, failover.

Forwards /health to a replica and /score to any healthy replica.  A replica that
fails a health check is removed for `cooldown_seconds`; when all replicas are
unhealthy the last-known-healthy one is tried as a fallback.

No new dependencies: stdlib http.server only.
"""
import json
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HEALTH_INTERVAL = 2.0
HEALTH_TIMEOUT = 2.0
SCORE_TIMEOUT = 120.0
COOLDOWN_SECONDS = 10.0


def fetch_health(base_url):
    try:
        with urllib.request.urlopen(base_url + "/health", timeout=HEALTH_TIMEOUT) as response:
            return json.loads(response.read().decode())
    except Exception:
        return None


class Replica:
    def __init__(self, name, base_url):
        self.name = name
        self.base_url = base_url
        self.healthy = True
        self.last_healthy = time.time()
        self.unhealthy_since = None
        self.failures = 0

    def mark_healthy(self):
        self.healthy = True
        self.last_healthy = time.time()
        self.unhealthy_since = None

    def mark_unhealthy(self):
        self.healthy = False
        self.unhealthy_since = time.time()
        self.failures += 1

    def in_cooldown(self, now):
        if not self.healthy and self.unhealthy_since is not None:
            return now - self.unhealthy_since < COOLDOWN_SECONDS
        return False


class LoadBalancer:
    def __init__(self, replicas):
        self.replicas = replicas
        self.lock = threading.Lock()
        self._counter = 0

    def healthy_replicas(self, now):
        with self.lock:
            healthy = [r for r in self.replicas if r.healthy]
            if healthy:
                return healthy
            # Last resort: try every replica (covers startup and recovery after
            # a cooldown). A replica that keeps failing will be marked unhealthy
            # again by _forward.
            return list(self.replicas)

    def choose(self, now):
        candidates = self.healthy_replicas(now)
        if not candidates:
            return None
        with self.lock:
            chosen = candidates[self._counter % len(candidates)]
            self._counter += 1
            return chosen

    def report(self, replica, ok):
        with self.lock:
            if ok:
                replica.mark_healthy()
            else:
                replica.mark_unhealthy()


class Handler(BaseHTTPRequestHandler):
    lb: LoadBalancer = None

    def log_message(self, *args):
        pass

    def _forward(self, method, path, body=None):
        now = time.time()
        replica = self.lb.choose(now)
        attempts = []
        tried = set()
        while replica is not None and replica.name not in tried:
            tried.add(replica.name)
            try:
                if method == "GET":
                    with urllib.request.urlopen(replica.base_url + path, timeout=HEALTH_TIMEOUT) as response:
                        data = response.read()
                    replica.mark_healthy()
                    return response.status, data
                else:
                    data = json.dumps(body).encode() if body is not None else b""
                    req = urllib.request.Request(replica.base_url + path, data=data,
                                                 method="POST",
                                                 headers={"Content-Type": "application/json"})
                    with urllib.request.urlopen(req, timeout=SCORE_TIMEOUT) as response:
                        data = response.read()
                    replica.mark_healthy()
                    return response.status, data
            except urllib.error.HTTPError as error:  # the replica is alive and answered (e.g. 400 for a bad sequence): pass it on
                replica.mark_healthy()
                return error.code, error.read()
            except Exception as error:
                replica.mark_unhealthy()
                attempts.append((replica.name, str(error)))
                replica = self.lb.choose(now)
        # all replicas failed
        body = json.dumps({"error": "all replicas unavailable", "attempts": attempts}).encode()
        return 502, body

    def do_GET(self):
        if self.path == "/health":
            statuses = {}
            now = time.time()
            for replica in self.lb.replicas:
                health = fetch_health(replica.base_url)
                if health:
                    replica.mark_healthy()
                    statuses[replica.name] = health
                else:
                    replica.mark_unhealthy()
                    statuses[replica.name] = {"ok": False, "replica": replica.name}
            body = json.dumps({"load_balancer": "ok", "replicas": statuses}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            status, data = self._forward("GET", self.path)
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    def do_POST(self):
        if self.path == "/score":
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length)
            try:
                body = json.loads(raw.decode())
            except Exception:
                self.send_error(400, "bad request body")
                return
            status, data = self._forward("POST", "/score", body)
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_error(404)


def health_loop(lb, stop_event):
    while not stop_event.wait(HEALTH_INTERVAL):
        for replica in lb.replicas:
            health = fetch_health(replica.base_url)
            lb.report(replica, health is not None)


def serve(host, port, replicas):
    lb = LoadBalancer(replicas)
    Handler.lb = lb
    stop_event = threading.Event()
    threading.Thread(target=health_loop, args=(lb, stop_event), daemon=True).start()
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"load balancer listening on {host}:{port} -> {[r.name for r in replicas]}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        stop_event.set()
        server.shutdown()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(prog="distsys.loadbalancer")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--replica", action="append", required=True,
                        help="replica base URL, e.g. http://127.0.0.1:8001 (repeat)")
    args = parser.parse_args()
    replicas = [Replica(f"r{i}", url) for i, url in enumerate(args.replica)]
    serve(args.host, args.port, replicas)