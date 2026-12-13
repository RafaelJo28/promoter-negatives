"""The 60 jobs of the study: 30 real networks and 30 label-shuffled controls, with the seeds of the notebooks.

Repository recipe names: C (paper Recipe A), D (paper B), E (paper C). Stage 'train' is a real network, 'null' a control.
Seeds: real C 101-110, D 201-210, E 501-510 (notebooks/train_10_runs*.ipynb). Controls D 401-410, C 411-420, E 421-430
(notebooks/motif_controls_per_recipe.ipynb).
"""
REAL_SEEDS = {"C": range(101, 111), "D": range(201, 211), "E": range(501, 511)}
NULL_SEEDS = {"D": range(401, 411), "C": range(411, 421), "E": range(421, 431)}


def study_jobs(which="all", recipes=("C", "D", "E")):
    """(recipe, seed, stage) tuples. which: 'real', 'null' or 'all'."""
    jobs = []
    if which in ("real", "all"):
        jobs += [(recipe, seed, "train") for recipe in recipes for seed in REAL_SEEDS[recipe]]
    if which in ("null", "all"):
        jobs += [(recipe, seed, "null") for recipe in recipes for seed in NULL_SEEDS[recipe]]
    return jobs


EXTRA_SEED_START = 1001  # seeds beyond the study's own; used only to get more jobs for the runner experiments


def extend_jobs(jobs, count):
    """Return exactly `count` jobs: the given ones, then extra consecutive seeds (1001, 1002, ...) of the first job's recipe and stage.
    Extra seeds are NOT study seeds. They only give the scaling and fault experiments enough jobs; the report must say so."""
    jobs = list(jobs)[:count]
    if len(jobs) < count and jobs:
        recipe, _, stage = jobs[0]
        jobs += [(recipe, EXTRA_SEED_START + i, stage) for i in range(count - len(jobs))]
    return jobs
