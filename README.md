# Promoter Negatives Study

How negative-example construction (Recipe C: pair-preserving block shuffle vs Recipe D: matched natural genome) shapes what promoter CNN classifiers learn.

## Layout
- data/raw: downloaded source data (not tracked by git)
- data/processed: generated datasets (not tracked by git)
- recipes: Recipe C and Recipe D generators and matching metrics
- models: CNN training code
- explain: ISM, TF-MoDISco, Tomtom pipeline
- stats: noise floor, gap G, permutation test, TOST, bootstrap
- configs: config.yaml (paths, seeds, thresholds)
- docs: decision rules and notes
- tests: unit tests
- scripts: data checks and split building
- splits: tracked split assignment (no sequences)

## Where to read first
- docs/progress_update.md: slide-ready status of Recipe D and everything downstream (numbers, figures, what is next)
- docs/explainer_recipe_d.md: plain-language walk through the whole Recipe D case
- docs/autonomous_decisions.md and docs/autonomous_decisions_phase2.md: every judgment call, with alternatives and cost to change
- docs/deviations.md and docs/open_decisions.md: departures from the proposal and what is still undecided
- docs/figures/: figures used in the report and the update (regenerate with python scripts/make_figures.py)

## Folder ownership
- recipes/ (Recipe C): Jovanney
- recipes/ (Recipe D, candidate pool, matching check): Nicholas
- models/ (CNN, fingerprint and label-shuffle controls): Nicholas
- explain/ (ISM, TF-MoDISco, Tomtom runs): Nicholas. The Tomtom-to-JASPAR-family mapping: Jovanney
- stats/: Jovanney

## Rules
- Matching limits, the AUROC gate, the fingerprint threshold and the equivalence margin are frozen in docs/decision_rules.md BEFORE any results are generated.
- Every run records its seed and software versions.