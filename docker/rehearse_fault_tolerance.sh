#!/usr/bin/env bash
# Rehearsal of feasibility check 5 (proposal Ch. VII and VIII D) with tiny synthetic data, on any machine with Docker.
#   1. kill a worker container mid-training, requeue the stalled job, start a new worker, confirm it resumes from the
#      checkpoint with the same seed and finishes with a valid marker file
#   2. start the model service, confirm /health and /score, kill it, confirm the restart policy brings it back
# This is not the check itself: the check must be run on the school servers with real runs. Run it there first as a dry run.
# Usage: docker/rehearse_fault_tolerance.sh        (set IMAGE=... to reuse an image, WORK=... to keep the files)
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${WORK:-$(mktemp -d)}"
IMAGE="${IMAGE:-promoter-negatives:rehearsal}"
PORT="${PORT:-18080}"
say() { printf '\n== %s\n' "$*"; }
passed() { printf 'PASS: %s\n' "$*"; }
failed() { printf 'FAIL: %s\n' "$*"; exit 1; }
inside() { docker run --rm -i -v "$WORK/runs:/runs" -v "$WORK/data:/data" --entrypoint python "$IMAGE" "$@"; }
cleanup() { docker rm -f rehearsal-w1 rehearsal-w2 rehearsal-svc >/dev/null 2>&1 || true; }
trap cleanup EXIT

say "build image (files in $WORK)"
docker build -q -f "$REPO/docker/Dockerfile" -t "$IMAGE" "$REPO" >/dev/null
mkdir -p "$WORK/runs" "$WORK/data"

say "synthetic training data and two queued jobs"
inside - <<'PY'
import numpy as np
rng = np.random.default_rng(0)
n = 400
splits = np.array(["train"] * n + ["val"] * n + ["test"] * n)
for recipe in ("C", "D"):
    # positives are GC-richer than negatives, an easy signal so the runs clear the 0.80 gate the service requires
    positives = rng.choice(4, size=(len(splits), 601), p=[0.225, 0.275, 0.275, 0.225]).astype(np.uint8)
    negatives = rng.choice(4, size=(len(splits), 601), p=[0.275, 0.225, 0.225, 0.275]).astype(np.uint8)
    np.savez_compressed(f"/data/train_arrays_{recipe}.npz", positives=positives, positive_split=splits,
                        negatives=negatives, negative_split=splits)
from pipeline.jobqueue import JobQueue
# seeds 101 and 201 are in configs/config.yaml, which the service uses to find runs
JobQueue("/runs/queue.db").enqueue([("C", 101, "train"), ("D", 201, "train")])
PY

say "start worker 1 and wait for the first job to reach epoch 2"
docker run -d --name rehearsal-w1 -v "$WORK/runs:/runs" -v "$WORK/data:/data:ro" "$IMAGE" worker --runs /runs --arrays-dir /data >/dev/null
for _ in $(seq 1 180); do
  epoch="$(python3 -c "
import sqlite3
row = sqlite3.connect('$WORK/runs/queue.db').execute(\"select last_epoch from jobs where state='running'\").fetchone()
print(row[0] if row and row[0] else 0)")"
  [ "$epoch" -ge 2 ] && break
  sleep 2
done
[ "$epoch" -ge 2 ] || failed "worker never reached epoch 2"
docker kill rehearsal-w1 >/dev/null
passed "killed the training container after epoch $epoch"

say "requeue the stalled job and start worker 2"
inside -c "from pipeline.jobqueue import JobQueue; print('requeued', JobQueue('/runs/queue.db').requeue_stalled(stall_seconds=0))"
docker run -d --name rehearsal-w2 -v "$WORK/runs:/runs" -v "$WORK/data:/data:ro" "$IMAGE" worker --runs /runs --arrays-dir /data >/dev/null
docker wait rehearsal-w2 >/dev/null
inside scripts/run_pipeline.py status --runs /runs

say "checks on the resumed job"
inside - <<'PY' || failed "resume checks"
import json
from pipeline.store import job_folder, marker_is_valid
from pipeline.jobqueue import JobQueue
jobs = {j["job_id"]: j for j in JobQueue("/runs/queue.db").all_jobs()}
assert all(j["state"] == "finished" for j in jobs.values()), jobs
resumed = [j for j in jobs.values() if j["attempts"] == 2]
assert len(resumed) == 1, "exactly one job should have needed a second attempt"
job = resumed[0]
folder = job_folder("/runs", job["recipe"], job["seed"], job["stage"])
result = json.load(open(folder / "result.json"))
assert marker_is_valid(folder), "marker missing or checksums differ"
assert result["resumes"] >= 1, "the run did not resume from its checkpoint"
assert result["seed"] == job["seed"], "seed changed"
print("resumed job", job["job_id"], "resumes", result["resumes"], "epochs", result["epochs_run"], "test AUROC", round(result["test_auroc"], 3))
PY
passed "job resumed from its checkpoint with the same seed and has a valid marker"

say "model service: health, one request, kill, restart policy"
docker run -d --init --name rehearsal-svc --restart unless-stopped -p "$PORT:8080" -v "$WORK/runs:/runs:ro" "$IMAGE" serve --runs /runs --port 8080 >/dev/null
for _ in $(seq 1 60); do
  curl -sf "http://localhost:$PORT/health" >/dev/null 2>&1 && break
  sleep 2
done
curl -sf "http://localhost:$PORT/health" || failed "service never became healthy"
echo
SEQUENCE="$(python3 -c "print('ACGT' * 150 + 'A')")"
START="$(python3 -c "import time; print(time.time())")"
BODY="$(curl -sf -X POST "http://localhost:$PORT/score" -H 'Content-Type: application/json' -d "{\"sequence\": \"$SEQUENCE\"}")" || failed "score request"
SECONDS_TAKEN="$(python3 -c "import time; print(round(time.time() - $START, 2))")"
echo "$BODY" | python3 -c "import json, sys; r = json.load(sys.stdin); print('recipes', sorted(k for k in r if k in 'CD'), 'ISM length', len(r['C']['ism_importance']))"
passed "score request answered in $SECONDS_TAKEN s"
BAD="$(curl -s -o /dev/null -w '%{http_code}' -X POST "http://localhost:$PORT/score" -H 'Content-Type: application/json' -d '{"sequence": "ACGT"}')"
[ "$BAD" = "400" ] && passed "bad sequence rejected with 400" || failed "bad sequence returned $BAD"
# A manual stop or kill is NOT restarted by "unless-stopped": Docker treats it as the operator's wish. Only a crash is.
docker kill rehearsal-svc >/dev/null
sleep 10
STATE="$(docker inspect -f '{{.State.Status}}' rehearsal-svc)"
echo "INFO: after docker kill the container is '$STATE' (restart policy does not act on a manual kill)"
docker start rehearsal-svc >/dev/null
for _ in $(seq 1 30); do
  curl -sf "http://localhost:$PORT/health" >/dev/null 2>&1 && break
  sleep 2
done
curl -sf "http://localhost:$PORT/health" >/dev/null && passed "service passes its health check after a manual docker start" || failed "service did not come back after docker start"
docker exec rehearsal-svc python -c "
import os, signal
for pid in os.listdir('/proc'):
    if pid.isdigit() and int(pid) != os.getpid():
        try:
            cmd = open(f'/proc/{pid}/cmdline').read()
        except OSError:
            continue
        if 'run_pipeline' in cmd:
            os.kill(int(pid), signal.SIGKILL)
" || true
for _ in $(seq 1 30); do
  sleep 2
  [ "$(docker inspect -f '{{.RestartCount}}' rehearsal-svc)" -ge 1 ] && curl -sf "http://localhost:$PORT/health" >/dev/null 2>&1 && break
done
curl -sf "http://localhost:$PORT/health" >/dev/null && [ "$(docker inspect -f '{{.RestartCount}}' rehearsal-svc)" -ge 1 ] \
  && passed "after a crash the restart policy brought the service back and it passes its health check (restart count $(docker inspect -f '{{.RestartCount}}' rehearsal-svc))" \
  || failed "service did not restart after a crash"
say "rehearsal finished, files in $WORK"
