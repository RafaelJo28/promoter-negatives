# Phase 2 decisions (steps 2.1 and 2.2, CPU only)

Same rules as `docs/autonomous_decisions.md`: one entry per decision, written when
it is made. "Cost to change" is rerun time unless stated otherwise.

## Decisions

### P1. Separate environment `.venv-explain`
Phase 2 libraries live in their own venv, so torch and tangermeme cannot move the
numpy/scipy pins that Phase 1 depends on. Versions are frozen in
`requirements-explain.txt` (torch 2.11.0, tangermeme 1.6.0, modisco-lite 3.0.0,
memelite 0.5.0, numpy 2.4.6, pandas 3.1.1, scikit-learn 1.9.1, scipy 1.17.1, same as Phase 1).
Alternative: install into `.venv`. Rejected because a resolver move of numpy would
silently change Phase 1 numbers. Side effect: `pyfaidx` is 0.9.2.3 here and 0.9.2.2
in `.venv`; Phase 2 code does not use pyfaidx.
Cost to change: rebuild the venv, about 5 minutes.
`.venv-explain/` does not show up in `git status`: uv writes a `.gitignore` containing `*`
inside every venv it creates, so no line in the repo's `.gitignore` is needed.

### P2. Torch is the CPU build
`torch.backends.mps.is_available()` is `False` on this machine, so all Phase 2 compute
runs on CPU with torch limited to 5 threads.

### P3. JASPAR release is 2026, CORE vertebrates non-redundant
`https://jaspar.elixir.no/download/data/2026/CORE/JASPAR2026_CORE_vertebrates_non-redundant_pfms_meme.txt`
was published (HTTP 200, 552,150 bytes, 1,019 motifs), so the newest release is the
2026 one the plan asks for. Saved to `data/raw/jaspar/`, md5
`2726bad33bd829f0a45815e1c2344ad3`. Certificate verification stayed on. The TBP entry
in this set is `MA0108.3` (the plan names `MA0108`; the version suffix is the 2026 one).
Cost to change: none.

### P4. TATA promoters are identified by `is_tata` in `splits/human_split_v1.csv`
That column comes from `build_split.py`: `is_tata = in_tata_files`, true when the
promoter's 601-letter sequence appears in the Hadad `*_tata_*` substitution files.
So "TATA" here means "Hadad's TATA class", not a fresh motif scan.

### P5. Convolutions are computed as unfold plus matmul
`torch.nn.Conv1d` ran at about 0.7 GFLOP/s on this machine (Apple M2, torch 2.11 arm64
build, `mkldnn` unavailable): one 128-sequence training step took 0.85 s, so a 6,000
sequence epoch had not finished after 4 minutes. A matmul runs at about 160 GFLOP/s here.
`explain/tiny_cnn.py` therefore uses `MatmulConv1d` (same-padded, stride 1, identical
maths, 0.066 s per step, 13 times faster). Alternative: `Conv1d`, rejected as too slow
for ISM (1.7 M mutated sequences per model). Cost to change: swap the class back, about
10 times slower runs.

### P6. Tiny CNN, data and training recipe
Two conv layers (48 channels, kernels 15 and 9, matmul form, one max-pool of 4 between
them), global max and mean pooling, one linear output, about 24k parameters. Trained on
the whole train split (18,942 real promoters vs 18,942 Recipe C negatives, label 1 for
real), AdamW lr 2e-3, weight decay 1e-2, batch 128, random 561-letter crops with shifts
of 0 to 40 letters from the 601-letter window start (the proposal's "shifts of up to 20
from the centre"), fixed centre crop for evaluation, seed 7, at most 20 epochs, keep the
epoch with the best validation AUROC (patience 3). No reverse-complement augmentation:
the TATA box has a strand-specific position. Alternative: subsample the train split.
Not needed once the matmul convolution made an epoch take 15 to 50 s on the shared machine.
Result: it kept epoch 20 (still improving at the cap), train AUROC 0.9814, val 0.9719,
test 0.9681. Cost to change: about 12 minutes of training.

### P7. ISM score is the model logit; hypothetical contributions are mean-centred
Importance per position is the proposal's signed mean decrease of the logit over the
three substitutions. TF-MoDISco needs scores for all four bases, so the input is the
mean-centred ISM score from tangermeme (`hypothetical=True`): at every position, the
mutant logit minus the mean over the four bases, with the reference base counting as the
unmutated logit. At the reference base this equals 0.75 of the proposal's importance
(the code stores the exact 4/3 conversion and checks it). Verified against a brute-force
loop on 2 sequences: maximum absolute difference 1e-8. Alternative: probability scale.
Rejected because saturated probabilities flatten the ISM signal. Cost to change: rerun
ISM and MoDISco, about 10 minutes.

### P8. Which promoters are explained
Test split only: all 604 TATA promoters plus 400 non-TATA test promoters sampled with
seed 11 (1,004 promoters, 1,683 mutants each, about 1.69 M model evaluations per model).
The proposal uses 2,000 held-out promoters per run; this mini run uses about half so the
TATA promoters (the point of the check) make up 60% of the explained set. The null model
explains the identical promoters. Cost to change: change `N_NON_TATA`.

### P9. TF-MoDISco settings
Defaults of modisco-lite 3.0.0 (21-letter sliding window, flank 10, 50 Leiden runs, at most
20,000 seqlets per metacluster) with `target_seqlet_fdr=0.05`, the value modisco-lite's own
command line uses (the library default is 0.2). Cost to change: rerun MoDISco, minutes.

### P10. Tomtom matching and what counts as "TBP recovered"
`memelite.tomtom` against all 1,019 JASPAR 2026 vertebrate matrices, each pattern trimmed
to the positions holding at least 30% of its peak contribution, p-values converted to
Benjamini-Hochberg q-values per pattern over all targets (memelite returns p-values only).
"TBP recovered" needs all of: a TBP or TATA-named JASPAR entry in the top 3 matches with
q <= 0.1, the median core position of its seqlets within -40 to -20 relative to the TSS
("about 30 letters upstream", plus or minus 10), and at least half of its seqlets from
TATA promoters. These thresholds were set before looking at any MoDISco output.
Cost to change: edit `tbp_found`, no rerun needed.

### P11. First attempt did not recover TBP, so two follow-up variants were run (post hoc)
Result of the pre-set analysis (P8 to P10, whole 561-letter crop, 1,004 promoters): ISM
took 353 s, MoDISco found 8 positive and 3 negative patterns (261 s), and no pattern met
the TBP criterion. Every pattern's best TBP rank was between 215 and 1,009 of 1,019
(q = 1), and the top matches were GC-rich factors (PATZ1, PRDM9, SP2, CTCF, VEZF1, ZIC5).
`scripts/explain_tata_diagnostic.py` then asked whether the model uses the TATA box at all:
in the 116 TATA promoters with a TATAWAW match at -50..-15, ISM importance on the
matched letters is 0.204 against 0.035 for the rest of that region (about 6 times higher),
and writing TATAAA at -30 into 1,000 non-TATA promoters moves the logit by +0.166 against
-0.099 for random hexamers (z = 1.9 over 50 random hexamers). So the model has a weak
TATA response and ISM sees it, but MoDISco did not turn it into a pattern.
Follow-up variants, both post hoc and labelled that way in the report:
(a) MoDISco on the 604 TATA promoters only, whole crop;
(b) the same restricted to -70..0 relative to the TSS, so GC-rich boxes elsewhere cannot
dominate seqlet calling. A pass in (a) or (b) is weaker evidence than a pass of the
pre-set analysis, because the promoter set and the window were chosen after seeing a fail.
Cost to change: each variant is 1 to 5 minutes.

### P12. Only the original analysis can pass feasibility check 3; later variants are exploratory
Decided on the coordinator's instruction. The pre-set analysis (P8 to P10: whole 561-letter
crop, 1,004 promoters, MoDISco defaults with FDR 0.05) is the only one that counts toward
feasibility check 3. A TBP match that appears only in a variant run after that analysis
failed (TATA promoters only, a restricted window, a shorter seqlet window, a looser FDR)
is reported as exploratory and must not be reported as the check passing, because the
promoter set, window and settings would have been chosen after seeing the result.
No MoDISco variants beyond the set already declared (a, b, c1, c2, c3) were run. c1 and c2
failed to launch the first time (a shell word-splitting slip, no analysis ran) and were
relaunched with their original settings. The label-shuffled null model is a control run
with the original settings, not a tuning variant.
Cost to change: none, this is a reporting rule.

## Outcome of feasibility check 3 (mini run)

### P13. Verdict: check 3 is NOT met. The pipeline runs end to end, but TATA recovery and real-versus-null separation were not shown
Pre-set analysis (P8 to P10, whole crop, 1,004 promoters, MoDISco 21/10/FDR 0.05):
8 positive and 3 negative patterns, no TBP/TATA match in the top 3 for any pattern, best TBP
rank 215 of 1,019 at q = 1.0. Verdict under the P10 thresholds: **TBP not recovered.**

Null control (same settings, labels shuffled, test AUROC 0.478): 12 positive and 14
negative patterns, 862 seqlets, and **all 26 patterns have a top Tomtom hit at q <= 0.05**
(CTCF, ZNF354A, PRDM9 only). The real model gave 11 patterns and 10 of 11 with a top hit
at q <= 0.05 (PATZ1, PRDM9, SP2, CTCF, VEZF1, ZIC5, ZNF93). So neither the pattern count
nor the Tomtom q-value separates the genuine model from the null one here; what does differ
is the ISM scale (mean absolute score 0.121 real vs 0.035 null, maximum 4.15 vs 0.67).

Exploratory variants (all on the real model, TATA promoters only unless stated, none counts
toward the check): (a) whole crop, default settings: 10+3 patterns, best TBP rank 36 at
q 0.54; (b) -70..0, default settings: 0 patterns; c1 -70..0, window 21, flank 10, FDR 0.2:
0 patterns; c2 -100..+20, window 11, flank 5, FDR 0.2: 1 pattern (KLF8), best TBP rank
1,017; c3 whole crop, window 11, flank 5, FDR 0.2: 13+2 patterns, best TBP rank 13 at
q 0.218 and median position -20.0 (pattern_5, 52 seqlets, top Tomtom hit ZNF354A), which
fails the top-3 and q <= 0.1 requirements. Nothing was reported as a pass.

Likely reasons, in order of how well the evidence supports them:
1. Weak TATA response in a tiny CNN. Real-versus-Recipe-C is solved mostly with GC-rich
   features (maximum ISM score 4.15). TATAAA written at -30 moves the logit by only +0.17
   (z = 1.9 against random hexamers), so TATA seqlets rank far below the GC-box ones.
2. The TATA label is not a clean motif label: only 116 of the 604 TATA-class test promoters
   contain a strict TATAWAW at -50..-15, so at most 116 of the 1,004 explained promoters
   carry a TATA box that ISM can see (ISM importance on those letters is about 6 times the
   rest of that region).
3. Small ISM set (1,004, half the proposal's 2,000), so few TATA seqlets and a cluster
   minimum of 20.
4. Seqlet window: the default 21-letter window and 10-letter flank find nothing in a
   70-letter region, so the restricted-window idea is unusable with defaults.
Not tested: a larger or longer-trained CNN, more ISM promoters, ISM restricted to TATA
promoters that contain a strict TATA match.
