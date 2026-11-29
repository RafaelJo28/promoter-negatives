# Note for Jovanney (Nicholas, 2026-11-29): where we are, for the IEEE progress draft

Everything is on branch `recipe-d`. Nothing is merged into `main`. The draft may use outdated numbers, we update them in the final paper.

## Read first
`docs/project_explained.html` (open it in a browser). It explains the whole project from zero in about an hour: the biology, both recipes, why each choice was made, what is done and what is open. Every number below comes from the logs it cites.

## Where things are
- `docs/autonomous_decisions.md`: every decision with its reason. Latest entries are A70 to A78.
- `docs/deviations.md` (13 entries) and `docs/open_decisions.md` (D21 has the newest decisions).
- `notebooks/`: all new code, runnable top to bottom. Each saves finished work, so a rerun skips what is done.
- Trained networks and importance maps are on Nicholas's laptop only (`data/` is git-ignored).

## Numbers you can use (all single-source, may change)
| What | Value |
|---|---|
| Real promoters | 29,597 (EPDnew, 601 letters each) |
| Study set | 9,174 promoters, 31% of all. Train 5,899, validation 1,483, test 1,792 |
| Recipe C | passes the strict matching limits on every graded criterion (the lookalike-spotter is reported, not graded, for C) |
| Recipe D | meets the strict limits on every similarity criterion. Only coverage (31% of all promoters) is at the looser level. D covers the lowest-GC 40% of promoters that found a partner |
| Network | one layer, 12 regions (`wide_12`), 13,569 parameters. 10 networks per recipe, fixed split |
| Test AUROC | C 0.957 (range 0.956 to 0.959). D 0.789 (range 0.783 to 0.791) |
| Three-layer network | D 0.705 (10 runs), so it was not used |
| Importance maps | 1,792 test promoters, 20 networks plus a label-shuffled control |
| Agreement between networks (Spearman of importance maps) | C with C 0.851, D with D 0.604, control with a real network about 0.00 to 0.01 |

## Do not claim yet
- **Any C-versus-D conclusion.** The test of H1 (gap G, permutation, equivalence) has not been run. It waits for the wording of the learning bar.
- **The learning bar.** The proposal said 0.80. D reached 0.789. It was lowered to 0.75 after the result (deviation 12). How the paper words that is undecided. Say it plainly, do not hide the timing.
- **That the shared patterns are motifs.** Agreement shows networks respond to the sequence alike. The motif route (TF-MoDISco, Tomtom) failed its first trial and is being redone.
- **Clean test scores.** The network was chosen on D with test scores in view, on the same test split.
- Old 5-fold numbers (D 0.793 and the Hadad arms C 0.960, HS 0.923, HF 0.905) are history. The design is now one fixed split with 10 runs.

## For your statistics
- `stats/agreement.py` takes a 20 by 20 similarity matrix of the networks (10 C, 10 D). The Spearman matrix is built per promoter, then averaged over promoters (the proposal's definition), by `notebooks/explain_within_recipe_agreement.ipynb`. The C-versus-D block is deliberately not computed yet.
- **Please look at the margin delta before the test.** The proposal's rule (half the SD of the pooled within-recipe values, clipped to 0.03 to 0.10) gives 0.0623 here. The pooled SD is 0.1245, mostly because C pairs sit near 0.85 and D pairs near 0.60, not because of run-to-run noise (0.007 and 0.012 inside each group).

## Repository housekeeping to agree on
- **Tag:** Nicholas has a local, unpushed tag `rules-frozen`. It was not pushed. Your plan to tag `rules-frozen` after delta is approved would clash with it, so Nicholas can rename his.
- **Two older commits** on `recipe-d` (`8905718`, `cbebef3`) carry an AI co-author line. Cleaning them means a force-push of shared history, so it needs your agreement. The commits pushed today have no such line.
- **`main` has the Git LFS commit `4aa6ce3`.** Agree whether the generated CSVs and training arrays go through LFS.
- **Deleted today:** the job-queue `pipeline/` and `docker/`, and about 65 files (scripts, tests, docs, figures) of finished experiments. They are in git history if you need one.

## What we need from you
- The per-run output format for the Tomtom-to-JASPAR family mapping (decision D6) is still not written anywhere. What does your similarity-matrix code expect?
