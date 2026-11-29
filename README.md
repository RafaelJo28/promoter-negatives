# Promoter Negatives Study

How negative-example construction (Recipe C: pair-preserving block shuffle vs Recipe D: matched natural genome) shapes what promoter CNN classifiers learn.

## Layout
- data/raw: downloaded source data (not tracked by git)
- data/processed: generated datasets (not tracked by git)
- recipes: Recipe C and Recipe D generators and matching metrics
- models: data encoding helper (the CNNs are in explain/tiny_cnn.py)
- notebooks: training and analysis notebooks, runnable top to bottom
- explain: ISM, TF-MoDISco, Tomtom pipeline
- stats: noise floor, gap G, permutation test, TOST, bootstrap
- configs: config.yaml (paths, seeds, thresholds)
- docs: decision rules and notes
- tests: unit tests
- scripts: data checks and split building
- splits: tracked split assignment (no sequences)

## Where to read first
- docs/project_review_2026-11-28_short.md: plain-words review of what was decided alone, what was measured, what is open
- docs/autonomous_decisions.md, docs/autonomous_decisions_phase2.md and docs/overnight_decisions_2026-11-28.md: every judgment call, with alternatives and cost to change
- docs/deviations.md and docs/open_decisions.md: departures from the proposal and what is still undecided
## Clean-up of 2026-11-28
Scripts, tests and docs for finished exploration and for the milestone talk were deleted. They are in git history. To get one back: `git checkout ee34663 -- <path>`.

## Folder ownership
- recipes/ (Recipe C): Jovanney
- recipes/ (Recipe D, candidate pool, matching check): Nicholas
- models/ (CNN, fingerprint and label-shuffle controls): Nicholas
- explain/ (ISM, TF-MoDISco, Tomtom runs): Nicholas. The Tomtom-to-JASPAR-family mapping: Jovanney
- stats/: Jovanney

## Rules
- Matching limits, the AUROC gate, the fingerprint threshold and the equivalence margin are frozen in docs/decision_rules.md BEFORE any results are generated.
- Every run records its seed and software versions.