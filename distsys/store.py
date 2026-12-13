"""Result store layout: one folder per job (recipe, seed, stage), one sub-folder per attempt, a marker file written last.

Each attempt writes only inside its own `attempt_<n>` folder, so two attempts of one job (a presumed-dead worker that was
only slow, and its replacement) never write to the same file. The queue decides which attempt counts: the first to commit.
A folder without a valid marker is never read as finished. The marker lists a SHA-256 checksum for each output file,
so a half-written or corrupted result is detected and its job is simply run again.
Restored from git history (commit 0600311^, pipeline/store.py) and extended with per-attempt folders.
"""
import hashlib
import json
import os
from pathlib import Path

MARKER_NAME = "done.marker"


def job_folder(results_root, recipe, seed, stage):
    return Path(results_root) / recipe / str(seed) / stage


def attempt_folder(results_root, recipe, seed, stage, attempt):
    return job_folder(results_root, recipe, seed, stage) / f"attempt_{attempt}"


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def marker_is_valid(folder):
    """True only if the marker exists and every file it lists is present with the recorded checksum."""
    marker_path = Path(folder) / MARKER_NAME
    if not marker_path.exists():
        return False
    try:
        recorded = json.loads(marker_path.read_text())
    except json.JSONDecodeError:
        return False
    if not recorded:
        return False
    return all((Path(folder) / name).exists() and sha256_of(Path(folder) / name) == checksum
               for name, checksum in recorded.items())


def read_result(folder):
    """The result.json of a finished job, or None if the job has no valid marker."""
    if not marker_is_valid(folder):
        return None
    return json.loads((Path(folder) / "result.json").read_text())


def write_marker(folder, file_names):
    """Written last, atomically. Records a checksum for each output file."""
    folder = Path(folder)
    marker = {name: sha256_of(folder / name) for name in file_names}
    temporary = folder / (MARKER_NAME + ".tmp")
    temporary.write_text(json.dumps(marker, indent=2))
    os.replace(temporary, folder / MARKER_NAME)
