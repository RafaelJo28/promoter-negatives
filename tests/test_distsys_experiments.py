from distsys.experiments import aggregate_lines, mean_sd
from distsys.jobs import extend_jobs, study_jobs


def test_extend_jobs_keeps_study_seeds_first_and_adds_clearly_separate_extra_seeds():
    jobs = extend_jobs(study_jobs("null", ("C",)), 24)
    assert len(jobs) == 24
    assert jobs[:10] == study_jobs("null", ("C",))
    assert [seed for _, seed, _ in jobs[10:]] == list(range(1001, 1015))
    assert extend_jobs(study_jobs("null", ("C",)), 4) == study_jobs("null", ("C",))[:4]


def test_mean_sd_formats_one_run_and_many_runs():
    assert mean_sd([2.0]) == "2.0"
    assert mean_sd([1.0, 3.0]) == "2.0 ± 1.4"
    assert mean_sd([None]) == "n/a"


def test_aggregate_groups_kill_seeds_of_one_variant_and_ignores_scaling_runs():
    run = lambda seed, kills: {"kind": "queue", "kill_seed": seed, "kill_every": 60, "kills": kills, "jobs_finished": 24, "jobs_total": 24,  # noqa: E731
                               "wall_seconds": 700.0, "wasted_seconds_total": 30.0, "recovery_seconds": [5.0, 7.0], "mismatches": {"missing": 0, "different": 0}}
    metrics = {"faults_n4_s1": run(1, 8), "faults_n4_s2": run(2, 10), "scale_n4": {"kind": "queue", "workers": 4, "kill_every": None}}
    text = "\n".join(aggregate_lines(metrics))
    assert "| faults_n4 | 2 | 9.0 ± 1.4 |" in text and "scale" not in text and "| all |" in text
