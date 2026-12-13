# Promoter Negatives Study

Do negative examples change what promoter CNNs learn? Three kinds of negatives are built for the same human promoters, 10 small CNNs are trained against each, and the networks are compared by where they look (importance maps) and which motifs they find.

Everything here runs by hand, in the order below, with no AI assistant.

## Names

The paper calls the recipes A, B and C. The repository keeps its original names, so saved files and results stay valid.

| Paper | Repository | What it is | Seeds |
|---|---|---|---|
| Recipe A | Recipe C | Pair-preserving block shuffle of the promoter | 101-110 |
| Recipe B | Recipe D | Natural genome window matched on 96 composition values | 201-210 |
| Recipe C | Recipe E | Generated window with the promoter's exact G, C, CpG counts per zone | 501-510 |

In file names, `v2` means the final Recipe D (low-GC promoters, 96 values), and `E5` means Recipe E generated with a Markov chain of order 5. Label-shuffled controls are `null_*` (seeds 401-430).

## Layout

- `scripts/`: data building and checks (command line, run in order below)
- `notebooks/`: model training, explanation and comparison (run top to bottom)
- `recipes/`: code that builds and checks the negatives
- `explain/`: networks, importance maps (ISM), TF-MoDISco and Tomtom helpers
- `stats/`: agreement between networks
- `models/`: encoding helper
- `configs/`: `config.yaml` (paths, seeds, limits) and `config_v2.yaml` (Recipe D settings)
- `splits/`: the train, validation and test assignment of each promoter (no sequences)
- `distsys/`: the distributed runner for the Distributed Systems course (section 5)
- `tests/`: unit tests of the code above
- `docs/decisions.md`: the decisions Nicholas made, and why

## 1. Setup

Python 3.11. Two environments:

```
python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt
python3.11 -m venv .venv-explain && .venv-explain/bin/pip install -r requirements-explain.txt
```

`.venv` runs the data scripts. `.venv-explain` (PyTorch, TF-MoDISco, Tomtom) runs the notebooks. Check the code with the tests (85 should pass):

```
.venv-explain/bin/python -m pytest tests -q
```

## 2. Raw data (about 4 GB)

Put the files here. All are public.

| File | Source |
|---|---|
| `data/raw/hg38.fa` | UCSC hg38: https://hgdownload.soe.ucsc.edu/goldenPath/hg38/bigZips/hg38.fa.gz (unzip) |
| `data/raw/epdnew/Hs_EPDnew_006_hg38.bed` | https://epd.expasy.org/ftp/epdnew/H_sapiens/006/Hs_EPDnew_006_hg38.bed |
| `data/raw/gencode/gencode.v50.annotation.gtf.gz` | https://ftp.ebi.ac.uk/pub/databases/gencode/Gencode_human/release_50/gencode.v50.annotation.gtf.gz |
| `data/raw/hadad/` (`positive_data.csv` and the six `train_`, `val_`, `test_` `*_substitution.csv`) | Hadad et al. 2026, Zenodo record https://doi.org/10.5281/zenodo.18188117 |
| `data/raw/jaspar/JASPAR2026_CORE_vertebrates_non-redundant_pfms_meme.txt` | https://jaspar.elixir.no/download/data/2026/CORE/JASPAR2026_CORE_vertebrates_non-redundant_pfms_meme.txt |

The Hadad files give the TATA-class label of each promoter. The hg38 link could not be reached when this README was written, so check it. `data/raw/md5sum.txt` lists the UCSC checksums.

Some of these files are already stored in the repository with Git LFS (see `.gitattributes`). Run `git lfs install` before cloning. GitHub limits one LFS file to 2 GiB, so `data/raw/hg38.fa` is stored as two parts. Rebuild it with `python scripts/assemble_hg38.py`. The script refuses to overwrite an existing `hg38.fa`.

## 3. Build the data (scripts, `.venv`, from this folder)

```
.venv/bin/python scripts/validate_positives_against_hg38.py
.venv/bin/python scripts/build_split.py
.venv/bin/python scripts/build_tss_exclusions.py
.venv/bin/python scripts/build_candidate_pool.py --stride 100 --box-caliper 0.35
.venv/bin/python scripts/build_pool_extended_features.py --pool candidate_pool_stride100_box35
.venv/bin/python scripts/make_recipe_c.py
.venv/bin/python scripts/make_recipe_d.py --tier tier2
.venv/bin/python scripts/dump_training_arrays.py --neg data/processed/recipe_c_v1.csv --only-promoters-of data/processed/recipe_d_v2_tier2.csv --out data/processed/v2/train_arrays_C.npz
.venv/bin/python scripts/dump_training_arrays.py --neg data/processed/recipe_d_v2_tier2.csv --out data/processed/v2/train_arrays_D.npz
```

What each step makes:

| Step | Output (in `data/processed/` unless noted) |
|---|---|
| `validate_positives_against_hg38` | `epd_human_positives.csv`: the 601 bp promoter windows |
| `build_split` | `splits/human_split_v1.csv` (tracked) and `human_positive_split_v1.csv` |
| `build_tss_exclusions` | `tss_exclusions.tsv`: places Recipe D windows must avoid |
| `build_candidate_pool` and `build_pool_extended_features` | `candidate_pool_stride100_box35.npz` and `_ext.npz` |
| `make_recipe_c` | `recipe_c_v1.csv` |
| `make_recipe_d --tier tier2` | `recipe_d_v2_tier2.csv` and `population_v2.csv` (the 9,174 study promoters) |
| `dump_training_arrays` | `v2/train_arrays_C.npz` and `v2/train_arrays_D.npz` |

Optional: how well Recipe D matches the promoters.

```
.venv/bin/python scripts/check_matching.py --neg data/processed/recipe_d_v2_tier2.csv --name D_v2_tier2 --reference data/processed/recipe_c_v1.csv --population data/processed/population_v2.csv
```

`dump_training_arrays` for both recipes was re-run while writing this README and reproduced the saved arrays exactly. The other steps were checked for their inputs and outputs, not re-run.

## 4. Notebooks (`.venv-explain`, from this folder)

Run each notebook top to bottom, in this order. From a terminal:

```
caffeinate -is .venv-explain/bin/jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=-1 notebooks/<name>.ipynb
```

Keep the laptop open and on power. Each notebook saves finished work as it goes, so a stopped run resumes.

| # | Notebook | What it does | Time stated in the notebook |
|---|---|---|---|
| 1 | `make_recipe_e` | Builds Recipe E and its training arrays (`v2/train_arrays_E5.npz`) | not timed |
| 2 | `train_10_runs` | Trains 10 networks each for Recipes C and D | 1.5 to 2 hours |
| 3 | `train_10_runs_recipe_e` | Trains 10 networks for Recipe E | about 1 hour |
| 4 | `explain_importance_maps` | Importance maps (ISM) for the 30 networks, plus one label-shuffled control | about 10 minutes per network |
| 5 | `explain_within_recipe_agreement` | Agreement of maps within a recipe | not timed |
| 6 | `h1_recipe_to_recipe_test` | Agreement between recipes, the gap G, permutation test, bootstrap | not timed |
| 7 | `cross_scoring_on_E_windows` | Each network scored on all three recipes | about 2 minutes |
| 8 | `motif_family_table` | JASPAR matrix to family table | not timed |
| 9 | `motif_second_look_tata_check` | TATA-box check on one Recipe D network and its control | about 20 minutes per network |
| 10 | `motif_second_look_c_and_e` | The same for one Recipe C and one Recipe E network | about 20 minutes per network |
| 11 | `motif_controls_per_recipe` | 30 label-shuffled controls | about 7 hours |
| 12 | `motif_real_networks_step2` | The other 27 real networks | not timed |
| 13 | `motif_compare_30_networks` | Motif-family agreement and gap G | not timed |
| 14 | `position_controls_mask_centre` | Masks the central 100 bp and repeats the comparison | not timed |
| 15 | `paper_tables` | Writes the three LaTeX tables of the paper into `../figures/` | seconds |

Each notebook reads files made by earlier steps and writes its results to `data/processed/v2/`. The order above comes from the files each step reads and writes. It was not re-run end to end, which would take roughly 20 hours by the times above (an estimate).

## 5. Distributed runner (`distsys/`, `.venv-explain`, from this folder)

The study trains many small networks and computes importance maps for them. `distsys/` runs that work on a pool of workers that may crash at any moment, and serves the trained networks behind replicas that may crash too. It runs on Windows, macOS and Linux. The decisions and measurements of December 2026 are in `docs/distsys_work_log.md`.

What it does:

- **Job queue with leases.** A worker claims a job and must send a heartbeat within the lease. A job whose worker went silent goes back to the queue, at most 3 tries. The attempt number is a fencing token: only the first attempt to commit counts, and a late duplicate is discarded.
- **Checkpoints.** A training job saves its full state every epoch. A replacement worker resumes from it and produces bit-identical weights.
- **Learning gate.** A real network with test AUROC below 0.75 is kept as `below_gate` and never rerun. Label-shuffled controls are not gated.
- **Coordinator over the network.** `queue-server` owns the SQLite file, and workers on any machine call it over HTTP. It can be killed and restarted from its file while workers retry. Results and checkpoints either go to one folder every worker can reach, or (`--send-results`) each worker keeps its own folder and sends them to the coordinator, so the machines share nothing but the network.
- **Parallel ISM.** The 561 positions of a sequence are split into chunks, one job each, and merged afterwards. The result equals the single-process ISM in `explain/ism_importance.py`.
- **Model service.** Replicas hold both study networks and answer score plus ISM for a sequence. Stateless load balancers check replica health every 2 s. A client moves to the next load balancer when one stops answering.

Run it:

```
.venv-explain/bin/python -m pytest tests/test_distsys_*.py -q                 # all distsys tests
.venv-explain/bin/python -m distsys.demo service                              # live failover demo, about 75 s
.venv-explain/bin/python -m distsys.demo queue                                # live recovery demo, about 60 s
.venv-explain/bin/python -m distsys.make_standin_arrays --out runs/standin    # stand-in data for the experiments
caffeinate -is .venv-explain/bin/python -m distsys.run_full --plan checkpoint-sweep   # fault experiments, several hours
.venv-explain/bin/python -m distsys.service_experiment --out runs/service --arrays data/processed/v2/train_arrays_C.npz \
    --model-c data/processed/v2/runs/C_seed101.pt --model-d data/processed/v2/runs/D_seed201.pt
```

Workers on several machines: start `python -m distsys.cli queue-server --db runs/queue.db --results runs/results --port 8100 --host 0.0.0.0` on one machine. Then on every machine (each with its own copy of the arrays) run `python -m distsys.cli worker --db http://THAT_MACHINE:8100 --results runs/my_results --arrays runs/standin --send-results`. `caffeinate -is` keeps a Mac awake; leave it out elsewhere.

In containers (Docker): `docker build -t promoter-distsys .`, then follow the commands at the top of `compose.yaml`. That runs one coordinator and three workers, each with its own file system, and Docker restarts any of them that crashes.

## Rules

- New code goes in notebooks that run top to bottom, built with a script. Each notebook states its predictions before it is run.
- Every run records its seed. Software versions are pinned in the `requirements` files.
- Only files in active use are kept. Everything removed is in git history, with the last commit before the clean-up being `ab69751`.
