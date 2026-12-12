# Decisions

Decisions made by Nicholas, newest section last. One entry each: what was decided, when, and why or what it changed. Decisions made by the AI assistant alone are not listed. Earlier, fuller logs of those, and every result log, are in git history (last commit with the old files: `ab69751`, `git show ab69751:docs/autonomous_decisions.md`).

Naming: the repository uses Recipe C (block shuffle), Recipe D (matched natural window) and Recipe E (generated window). The paper calls them A, B and C. See the last section.

## Design, 2026-11-22 to 2026-11-23

| # | Decision | Reason or effect |
|---|---|---|
| 1 | The matching protocol of the proposal governs: 12 standardised zone values (G, C, CpG, repeat in 3 zones), nearest neighbour inside a caliper of 0.35 SD, promoters with the fewest candidates matched first, no window used twice. | Proposal Chapter V C is the written plan. |
| 2 | Recipe D candidates must lie more than 1,000 bp from any start site in EPDnew or GENCODE (v50, every transcript biotype). | EPDnew lists only one validated start per gene, so EPDnew alone would leave unannotated real promoters in the pool. |
| 3 | Each Recipe D window takes the split of the promoter it is matched to. | Keeps the 64/16/20 proportions and the pairs together. |
| 4 | Candidates come from the 24 main chromosomes (1-22, X, Y), on both strands, and windows containing N are dropped. The pool is later cut every 100 bp. | The 24 chromosomes hold 96.23% of the bases, and the alternative contigs have no GENCODE annotation to exclude from. The 100 bp stride was accepted on 2026-11-28 (a source for the method is still to be found). |
| 5 | The one EPDnew promoter with an N is dropped from pairing and splits (29,597 left) but still counts as a start site to stay away from (29,598 rows). | A dropped promoter is still a real start. |
| 6 | Recipe C stays a two-letter (dinucleotide) shuffle in blocks of about 100 bp. | A three-letter variant was made only as a side measurement. |
| 7 | Python 3.11.14 with pinned package versions in `requirements.txt`. | Reproducibility. |
| 8 | Ownership: Jovanney has Recipe C, statistics, and the Tomtom-to-JASPAR family mapping. Nicholas has Recipe D, the CNN and the controls. | Can be readjusted. |
| 9 | Recipe D v2 ("plan 1", accepted 2026-11-23): study only promoters with GC at or below the 40th percentile (11,906 of 29,597), match on 96 composition values, then correct the bias per GC quartile. | The first build did not reach the coverage limit. Accepted after reading the caveat that the composition classifier tests the optimiser (AUROC 0.495) and only the trinucleotide check (0.589) is independent. |

## Learning gate and network, 2026-11-23 to 2026-12-02

| # | Decision | Reason or effect |
|---|---|---|
| 10 | Do not lower the 0.80 gate after seeing results, no GPU for now (2026-11-23). | Superseded by decision 12. |
| 11 | The network is the shallow position-aware CNN with pooling inside 12 regions, trained on crops shifted by up to 20 bp and tested on the fixed centre crop. A network without the shift is not run (2026-11-27). | The proposal asks for the shift. Region pooling was chosen after test scores had been read, a weakness. |
| 12 | The gate is revised from 0.80 to 0.75 (2026-11-27). | Every accessible route to 0.80 had been tried, and Recipe D reached 0.789. This is a change after seeing results, and 0.75 has no external source. The supervisors had not been told. |
| 13 | Compute is Nicholas's Mac, CPU only. Recipe D goes first. | No GPU servers. |
| 14 | The explanation set is all 1,792 test promoters (2026-11-28). | One common set for every run. |
| 15 | The main design is the one fixed split with 10 independent runs per recipe (seeds 101-110, 201-210, 501-510). The earlier 5-fold numbers are not used for results (2026-11-29). | One method everywhere, as the proposal describes. |
| 16 | The proposal is a plan, not a contract. Changes are fine if the paper says plainly what changed, when and why. Fix the choices of an analysis before its result is computed. | Principle (2026-11-29). |
| 17 | Recipe E, the generated window, is kept as a third arm (2026-11-30, 2026-12-02). "Easy" is not a reason to drop a recipe, and its score does not decide it. | Its place is decided by the comparison of importance maps and agreement. |
| 18 | The network stays the shallow one. A two-layer version is not needed (2026-12-02). | Three test seeds gave the same scores on Recipe D. |
| 19 | Hadad et al. is cited as a reference only. Their negatives are not retrained in the paper (2026-12-12). | One recipe family is enough, and the paper reports only what was used. |

## Statistics and explanation, 2026-11-28 to 2026-12-09

| # | Decision | Reason or effect |
|---|---|---|
| 20 | Statistics follow the proposal: 10 networks per recipe, the same settings, a gap between within-recipe and between-recipe agreement, a margin delta as the proposal wrote it (2026-12-02). | The 5-fold runs were for the learning gate only. |
| 21 | All three pairs of recipes are compared (C with D, C with E, D with E). Each comparison takes its delta from the within-recipe pairs of the two recipes. Outcomes are also checked at delta 0.03 and 0.10. | The plan of 2026-12-02. |
| 22 | The explanation stage is importance maps (in-silico mutagenesis) plus the motif route, with plans written before results. The order is controls per recipe, then the real networks, then the family comparison (2026-12-04 to 2026-12-09). | The map agreement is the proposal's own fallback. |
| 23 | Motif families use JASPAR's own family labels. Jovanney's mapping replaces them if he sends one. | |
| 24 | Position controls (masking the central 100 bp) were approved with "make your own choices". | |
| 25 | The pipeline folder, containers and queue were deleted (2026-11-28). Feasibility check 5, fault tolerance, was not run, and the paper must say so if distributed systems is discussed. | Not used by the final method. |
| 26 | New code is written as notebooks that run top to bottom. The repository holds only files in active use. | Working rules of 2026-11-28. |

## Paper, 2026-12-12 to 2026-12-13

| # | Decision | Reason or effect |
|---|---|---|
| 27 | The paper covers AI, computational biology and research methodology only. Distributed Systems (Rafael) is added later. The paper reports only what was used in the end, with no page target. | |
| 28 | E is treated like C and D: three pairwise comparisons, no "main" or "exploratory" label, threshold 0.05/3 = 0.0167. | The 2026-12-02 plan labelled C with D as main. This relabelling came after the results (on Nicholas's instruction). |
| 29 | H1 is tested on motif families, with importance-map agreement as support. "The second run of the motif families succeeded" means the TATA-box check passed (C 8 of 10, D 7 of 10, E 0 of 10, controls 0 of 30). | |
| 30 | The control-filtered family analysis ("Check A") is left out of the paper. Under it, C with D is inconclusive (G +0.095), so the headline C with D family result depends on this choice. Nicholas was told. | |
| 31 | H2 is dropped. The strict subset, the architecture comparison table, the regulatory-element overlap, the positive control, the fingerprint probe and the second chain order are not in the paper. | |
| 32 | The paper states the learning bar as 0.75 with no timing. In fact it was set on 2026-11-27 after the result (decision 12). | Nicholas's instruction. The timing is kept in this file. |
| 33 | The paper says nothing about test-score visibility. In fact the test AUROC was read for about 25 trial fits while the design was formed. The paper therefore does not call the test AUROCs held-out, untouched or clean. | Nicholas's choice. The fact is recorded here. |
| 34 | The paper stays outside the repository. Authors: Jovanney Rafael Husni, Nicholas Bryan, Nunung Nurul Qomariyah, Feri Setiawan. | |
| 35 | Citations are 2021 or later, all of them papers, at least 20 (22 used). | |
| 36 | The recipes are named A, B and C in the paper (repository C, D, E). The repository keeps C, D and E, and `notebooks/paper_tables.ipynb` prints the paper names. | C, D and E in the abstract would make a reader ask where A and B went. |
| 37 | The paper drops the matching audit, the tier system and the coverage percentage. Related work is a table. Fig 1, Fig 3 to Fig 5 and the pipeline and architecture drawings are cut for length, and Section V is prose. | Fewer questions about limits whose origin is unclear. Length. |
| 38 | Repository clean-up (2026-12-13): 21 scripts, 4 library files, 7 notebooks, 8 tests and all other docs deleted. `make_recipe_d_v2.py` became `make_recipe_d.py`, `generator_probe_build` became `make_recipe_e`, and `train_10_runs_generator` became `train_10_runs_recipe_e`. Files named "v2" in `data/` keep their names. | Only what the paper's pipeline uses. Everything is in git history. |
| 39 | Push `recipe-d` to `origin` once, after the paper is read and the README is final. | |
