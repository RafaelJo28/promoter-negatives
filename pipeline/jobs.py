"""What a worker does for each kind of job. Only the training stage is wired so far."""
from pathlib import Path

from models.train import train_one_run

# recipe code -> (arrays file, train on shuffled labels). N is the label-shuffled null model on Recipe C data.
TRAINING_ARRAYS = {
    "C": ("train_arrays_C.npz", False),
    "D": ("train_arrays_D.npz", False),
    "F": ("train_arrays_F.npz", False),
    "N": ("train_arrays_C.npz", True),
}


def training_jobs_from_config(cfg):
    """(recipe, seed, stage) tuples: C and D first, which the queue alternates, then fingerprint and null runs."""
    seeds = cfg["models"]["seeds"]
    main_runs = [("C", s, "train") for s in seeds["recipe_c"]] + [("D", s, "train") for s in seeds["recipe_d"]]
    control_runs = [("F", s, "train") for s in seeds["fingerprint"]] + [("N", s, "train") for s in seeds["label_shuffle"]]
    return main_runs, control_runs


def make_run_job(arrays_dir, device_name="auto"):
    def run_job(job, folder, on_progress):
        if job["stage"] != "train":
            raise NotImplementedError(f"stage {job['stage']!r} is not wired into the worker yet")
        arrays_file, label_shuffle = TRAINING_ARRAYS[job["recipe"]]
        return train_one_run(Path(arrays_dir) / arrays_file, folder, job["recipe"], job["seed"],
                             label_shuffle=label_shuffle, device_name=device_name, on_epoch=on_progress)

    return run_job
