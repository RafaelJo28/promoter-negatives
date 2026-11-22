# Promoter Negatives Study

How negative-example construction (Recipe C: pair-preserving block shuffle vs Recipe D: matched natural genome) shapes what promoter CNN classifiers learn.

## Layout
- data/raw: downloaded source data (tracked with Git LFS)
- data/processed: generated datasets (tracked with Git LFS)
- recipes: Recipe C and Recipe D generators and matching metrics
- models: CNN training code
- explain: ISM, TF-MoDISco, Tomtom pipeline
- stats: noise floor, gap G, permutation test, TOST, bootstrap
- configs: config.yaml (paths, seeds, thresholds)
- docs: decision rules and notes
- tests: unit tests
- scripts: data checks and split building
- splits: tracked split assignment (no sequences)

## Genome reference
GitHub limits individual Git LFS files to 2 GiB, so `data/raw/hg38.fa` is stored as two parts.
After cloning, reconstruct it before running scripts that use the genome:

```bash
python scripts/assemble_hg38.py
```

The command refuses to overwrite an existing `hg38.fa`.

## Folder ownership
- recipes/ (Recipe C): TBD
- recipes/ (Recipe D): TBD
- models/, explain/, stats/: TBD

## Rules
- Matching limits, the AUROC gate, the fingerprint threshold and the equivalence margin are frozen in docs/decision_rules.md BEFORE any results are generated.
- Every run records its seed and software versions.