"""Model service: serves Recipe C and Recipe D model scores + ISM for one sequence.

One replica is one HTTP process (stdlib http.server, no new dependencies).
Endpoints:
  GET  /health   -> {"ok": true, "replica": name}
  POST /score    -> {"recipe_c": {"score":.., "ism": [...]}, "recipe_d": {...}}
                  body: {"sequence": "ACGT..."}  (601 bases)

The service loads the two trained models (model.pt files produced by the
training runner) and keeps them in memory.  ISM for one sequence is 561
positions x 3 substitutions = 1,683 forward passes per model -- fast enough to
serve on request.

Two replicas behind a load balancer (see loadbalancer.py) remove the single
point of failure: kill one replica, requests keep being served by the other.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import torch

from explain.tiny_cnn import CROP, ShallowPositionalCNN, centre_crop, one_hot
from distsys.ism import compute_ism_chunk

VARIANT = "wide_12"
ARCHITECTURE = "shallow"
CHANNELS = 256
POSITION_BINS = 12
KERNEL_SIZE = 7


def build_trained_model(model_path):
    model = ShallowPositionalCNN(channels=CHANNELS, kernel_size=KERNEL_SIZE,
                                 position_bins=POSITION_BINS)
    state = torch.load(model_path, weights_only=False)
    if isinstance(state, dict) and "model" in state:
        state = state["model"]
    model.load_state_dict(state)
    model.eval()
    return model


def sequence_to_indices(sequence):
    alphabet = {"A": 0, "C": 1, "G": 2, "T": 3}
    if len(sequence) != 601:
        raise ValueError(f"sequence must be 601 bases, got {len(sequence)}")
    bad = [b for b in sequence.upper() if b not in alphabet]
    if bad:
        raise ValueError(f"sequence contains invalid bases: {sorted(set(bad))}")
    return np.array([alphabet[b] for b in sequence.upper()], dtype=np.int64)


def score_and_ism(model, base_indices):
    reference = centre_crop(base_indices[None, :]).astype(np.int64)[0]
    with torch.no_grad():
        logit = float(model(one_hot(reference[None, :])).squeeze())
    importance = compute_ism_chunk(model, base_indices, 0, CROP)
    values = np.zeros(CROP, dtype=np.float32)
    for pos, imp in importance.items():
        values[pos] = imp
    return logit, values


class ModelService:
    """In-memory models + scoring logic, shared by the HTTP handler."""

    def __init__(self, replica_name, model_c_path, model_d_path):
        self.replica_name = replica_name
        self.model_c = build_trained_model(model_c_path)
        self.model_d = build_trained_model(model_d_path)
        self.lock = threading.Lock()
        self.requests = 0

    def score(self, sequence):
        base_indices = sequence_to_indices(sequence)
        with self.lock:
            self.requests += 1
        score_c, ism_c = score_and_ism(self.model_c, base_indices)
        score_d, ism_d = score_and_ism(self.model_d, base_indices)
        return {
            "recipe_c": {"score": score_c, "ism": ism_c.tolist()},
            "recipe_d": {"score": score_d, "ism": ism_d.tolist()},
        }

    def health(self):
        return {"ok": True, "replica": self.replica_name, "requests": self.requests}


class Handler(BaseHTTPRequestHandler):
    service: ModelService = None  # set by serve()

    def log_message(self, *args):
        pass  # keep stderr quiet

    def do_GET(self):
        if self.path == "/health":
            body = json.dumps(self.service.health()).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/score":
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw.decode())
                sequence = payload["sequence"]
            except Exception as error:
                self._json_error(400, f"bad request body: {error}")
                return
            try:
                result = self.service.score(sequence)
                body = json.dumps(result).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as error:
                self._json_error(400, str(error))
        else:
            self.send_error(404)

    def _json_error(self, code, message):
        body = json.dumps({"error": message}).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def serve(replica_name, host, port, model_c_path, model_d_path):
    """Run one replica forever."""
    service = ModelService(replica_name, model_c_path, model_d_path)
    Handler.service = service
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"replica {replica_name} listening on {host}:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(prog="distsys.modelservice")
    parser.add_argument("--name", required=True, help="replica name")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--model-c", required=True, help="Recipe C model.pt")
    parser.add_argument("--model-d", required=True, help="Recipe D model.pt")
    args = parser.parse_args()
    serve(args.name, args.host, args.port, args.model_c, args.model_d)