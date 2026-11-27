# Decisions I made alone while running the Hadad arms (2026-11-28)

Nicholas asked for a file listing every decision made without asking, to check the next morning. Each entry says what was decided, why, and what it changes.
If any of them looks wrong, say so and I will redo that part. The plan is A68 in `docs/autonomous_decisions.md`.

## Step 0: reading Hadad's own negatives
1. **Downloaded only the four test files** (about 55 MB of the 377 MB Zenodo record, `data/raw/hadad/`, gitignored). Reason: the shuffle rule can be read from the test files, the training files are not needed.
2. **Paired promoter and negative by the `ID` column** instead of guessing a match by similarity. The first version of the script paired by shared chunks and filtered organisms by the wrong word
   ("sapiens", the files say "human"), so it was replaced. Reason: the files carry the ID, so the pairing is exact.
3. **Rule found in the data** (`data/processed/v2/hadad_shuffle_rule.json`): 75% of Hadad's human negatives follow one rule. 25 chunks of 24 letters, 8 chunks chosen, their letters pooled and shuffled over those 8
   places, 17 chunks unchanged, the 601st letter unchanged (97% of those). The other 25% change 9 to 25 chunks, spread evenly. I do not know why. Not reproduced.
4. **I built HS from the 75% rule (8 of 25, as the paper states)**, not from the mixture. Reason: it is the stated method, and the 25% tail has no explanation. For the paper: "about a quarter of the published
   negatives are shuffled more heavily than the described rule" is a possible sentence, only if you want it.

## Step 1: building HS and HF (`recipes/hadad_negatives.py`, `scripts/make_hadad_negatives.py`)
5. **Same 9,174 promoters as Recipe D**, taken from `recipe_d_v2_tier2.csv`. Checked after the build: promoter names, sequences and splits equal those in `train_arrays_D.npz`, so the folds are identical for all arms.
6. **HS keeps the lowercase repeat mask in place**, as Recipe C does, so the mask is not a shortcut. The CNN reads letters only, so this has no effect on training.
7. **HF strand chosen at random** (50/50). Reason: the paper says "a random TSS" and does not say a strand. Recipe D windows are read on the promoter's strand. Effect: small, strand-free fragments have no promoter orientation.
8. **HF distance rule as in the paper**: centre at least 600 letters from every EPDnew promoter centre (all 29,597, not only the 9,174) and from earlier fragments. No GENCODE exclusion, no N, nothing else. This keeps the original's weakness
   on purpose. Result: 11.7% of fragment centres lie inside the known-start-site exclusion that Recipe D enforces (0% for D), and 23.9% of fragment windows touch an ENCODE cCRE (D: 46.2%, because D is matched to promoter-like composition).
9. **Seed**: the project base seed 42, one random stream per promoter, fragments drawn in split-file order, so reruns give the same files.

## Step 2: describing them
10. **Check 1 run with `--report-classifier-only`** for both arms, as for Recipe C. The tier verdict (Rejected for both) is not meaningful, because the coverage rules are about D's population (the arms cover 31% of all 29,597 promoters
    by construction). The informative numbers: composition classifier AUROC 0.861 (HS) and 0.874 (HF), against about 0.50 for D when matching works.
11. **Overlap script reuses** `analysis_ccre_overlap.py` functions without changing them. It runs under `.venv-explain` because it imports torch-side constants.

## Step 4: cross-validation
12. **Order C, HS, HF, one after another**, the A59 command unchanged (`wide_12`, 5 folds, 3 seeds, no shift averaging), under `caffeinate`. Logs are in the session scratchpad, results in `data/processed/v2/cv_position_cnn_<name>.json`.
13. **No ensemble in the headline**: the mean over seeds is reported as in A59. The ensemble is saved in the JSON.

## Step 5 and results
14. **Signal maps run with the script's defaults** (20-letter stretches, every 10 letters, 1-letter and 3-letter counts), the same as for C and D, so the four maps are comparable.
15. **Summary script `scripts/summarize_signal_maps.py` uses the test AUROC column (`test_k3`)**, the one the existing script prints. The validation column is in the JSON if you prefer it. The "within 50" and "beyond 150" cut-offs are my choice.
16. **Reading rule from A68 kept as written**: gaps over 0.02 only. By it HS against HF (0.018) is not interpreted, although HS is above HF in all five folds. I did not move the rule after seeing the numbers.
17. **Predictions scored as written**: HF missed low, order partly wrong, HS signal map flatter than predicted. The reason offered for the HF miss is marked untested.
18. **Not done**: no shift averaging or other extras on any arm, no explanation analysis, no change to existing scripts. Nothing pushed.
