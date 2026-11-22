"""Model service (proposal Ch. VIII C): one DNA sequence in, a Recipe C and a Recipe D score and ISM map out.

POST /score  {"sequence": "<601 letters of A, C, G, T>"}  returns, per served recipe, the promoter score and the
561 ISM importance values of the centre crop. GET /health reports whether both models are loaded.
Requests with other characters or another length are rejected with a 400 and a message. A request never pauses a
training job: if the GPU is busy or out of memory, the same computation runs on the CPU.
"""
import http.server
import json
import statistics

import numpy as np
import torch

from models.cnn import PromoterCNN, one_hot
from models.data import CROP, WINDOW, centre_crop, encode_windows
from pipeline.store import job_folder, read_result

SERVED_RECIPES = ("C", "D")
GATE = 0.80


def choose_served_run(results_root, recipe, seeds, gate=GATE):
    """Seed of the run whose test AUROC is closest to the median of the runs that pass the gate (ties: lower seed).

    The best run is deliberately not chosen: its map could suggest a larger difference than the full set supports.
    """
    eligible = {}
    for seed in seeds:
        result = read_result(job_folder(results_root, recipe, seed, "train"))
        if result is not None and result["test_auroc"] >= gate:
            eligible[seed] = result["test_auroc"]
    if not eligible:
        return None
    median = statistics.median(eligible.values())
    return min(eligible, key=lambda seed: (abs(eligible[seed] - median), seed))


def load_model(model_path, device):
    model = PromoterCNN()
    model.load_state_dict(torch.load(model_path, map_location="cpu"))
    return model.to(device).eval()


def ism_importance(model, bases, device):
    """Score and signed mean decrease of the logit for the 561-letter centre crop of one 601-letter sequence.

    Importance at position i is the mean over the three other bases b of f(x) - f(x with b at i).
    """
    reference = centre_crop(bases[None, :])[0]
    mutated = np.repeat(reference[None, :], 3 * CROP, axis=0)
    alternatives = np.empty(3 * CROP, dtype=np.uint8)
    for position in range(CROP):
        others = [b for b in range(4) if b != reference[position]]
        for k, base in enumerate(others):
            mutated[3 * position + k, position] = base
            alternatives[3 * position + k] = base
    with torch.no_grad():
        logits = model(one_hot(np.vstack([reference[None, :], mutated])).to(device)).cpu().numpy()
    decreases = logits[0] - logits[1:]
    return float(logits[0]), decreases.reshape(CROP, 3).mean(axis=1)


def score_on_best_device(model, bases, preferred_device):
    """Preferred device first, CPU if it runs out of memory or is unavailable."""
    try:
        return ism_importance(model, bases, preferred_device)
    except RuntimeError:
        return ism_importance(model.to("cpu"), bases, torch.device("cpu"))


def validate_sequence(sequence):
    if not isinstance(sequence, str) or len(sequence) != WINDOW:
        raise ValueError(f"sequence must be a string of exactly {WINDOW} letters")
    if set(sequence.upper()) - set("ACGT"):
        raise ValueError("sequence may contain only A, C, G and T")
    return encode_windows([sequence])[0]


def score_request(models, sequence, device):
    bases = validate_sequence(sequence)
    response = {}
    for recipe, model in models.items():
        score, importance = score_on_best_device(model, bases, device)
        response[recipe] = {"promoter_probability": float(1 / (1 + np.exp(-score))), "logit": score,
                            "ism_importance": importance.tolist()}
    return response


def make_handler(models, device, served_runs):
    class Handler(http.server.BaseHTTPRequestHandler):
        def _send(self, status, payload):
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path != "/health":
                return self._send(404, {"error": "unknown address"})
            loaded = sorted(models)
            ready = loaded == sorted(SERVED_RECIPES)
            self._send(200 if ready else 503, {"status": "ok" if ready else "models missing", "models_loaded": loaded,
                                               "served_runs": served_runs})

        def do_POST(self):
            if self.path != "/score":
                return self._send(404, {"error": "unknown address"})
            try:
                length = int(self.headers.get("Content-Length", 0))
                sequence = json.loads(self.rfile.read(length))["sequence"]
                response = score_request(models, sequence, device)
            except (ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
                return self._send(400, {"error": str(error)})
            response["note"] = "Each map comes from one run. The study's conclusions come from the full set of runs."
            self._send(200, response)

        def log_message(self, *args):
            pass

    return Handler


def serve(results_root, seeds_by_recipe, port=8080, device_name="cpu"):
    device = torch.device(device_name)
    models, served_runs = {}, {}
    for recipe in SERVED_RECIPES:
        seed = choose_served_run(results_root, recipe, seeds_by_recipe[recipe])
        if seed is None:
            continue
        models[recipe] = load_model(job_folder(results_root, recipe, seed, "train") / "model.pt", device)
        served_runs[recipe] = seed
    http.server.ThreadingHTTPServer(("0.0.0.0", port), make_handler(models, device, served_runs)).serve_forever()
