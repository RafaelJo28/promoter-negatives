# Report sections, first draft (Nicholas's part so far)

Draft written 2026-11-23 from results in `data/processed/`. Numbers come from `tss_exclusions_report.json`, `check1_D_v2_*.json`,
`candidate_pool_*_report.json`, `pilot_report.json`, `check1_*.json`, `coverage_fallout_*.json` and `side_controls.json`.
Nothing here has been checked by Jovanney or the supervisors. Phase 3 to 5 results do not exist yet.

---

## Recipe D construction

### Candidate windows
Recipe D partners are natural hg38 windows of 601 letters, soft-masked repeats kept, taken from the 24 main chromosomes.
A window may not hold any letter other than A, C, G, T, and no letter of it may lie within 1,000 letters of a known
transcription start site. Known start sites are the 29,598 EPDnew promoters plus every GENCODE v50 transcript of every
biotype (644,292 transcripts at 388,437 distinct positions, 405,588 distinct positions after merging with EPDnew). The
exclusion zones block 10.8% of the bases of the main chromosomes.

A non-overlapping tiling gave 5,138,540 windows, of which 4,330,455 were usable. Because it left almost no partners
for GC-rich promoters, the final pool uses windows that start every 100 letters, kept when some promoter lies within
0.35 SD of them on all 12 matched values on at least one strand (4,866,902 windows). Chosen partners never overlap.

### Matching
Each promoter is matched on G content, C content, CpG count and repeat fraction in three zones (12 values, letters
0-199, 200-400, 401-600), standardized by the SD among the real promoters. A partner must lie within 0.20 SD (Tier 1) or
0.35 SD (Tier 2) on every value. Promoters with the fewest candidates choose first, and no window is used twice. Recipe D
was built at Tier 1 and rebuilt once at Tier 2, as the pre-specified plan requires. Limits were frozen before any
Recipe D build (tag `rules-frozen`). The pilot, run on the training split only, raised two Tier 1 limits to its
chance-gap yardstick (GC-strata SMD 0.10 to 0.11, composition classifier 0.52 to 0.53) and showed that a set shifted by
0.20 SD in G and C is flagged on every criterion.

### Result: Recipe D is rejected by the pre-specified ladder
| | Recipe C | Recipe D, Tier 1 build | Recipe D, Tier 2 build |
|---|---|---|---|
| Promoters covered | 29,597 of 29,597 | 5,015 (16.9%) | 12,754 (43.1%) |
| Coverage Q1 / Q2 / Q3 / Q4 | 100% each | 52.6 / 12.2 / 3.2 / 0.1% | 88.6 / 52.3 / 26.1 / 6.0% |
| Worst mean \|SMD\| (limit 0.05 / 0.10) | 0.000 | 0.053 | 0.057 |
| Worst KS (limit 0.04 / 0.08) | 0.000 | 0.036 | 0.028 |
| Worst GC-strata \|SMD\| (limit 0.11 / 0.20) | 0.000 | not meaningful (7 promoters in Q4) | 0.097 |
| Worst dinucleotide \|SMD\| (limit 0.10 / 0.20) | 0.000 | 0.327 | 0.475 (CA) |
| Composition classifier, held-out AUROC (upper 95% bound) | 0.586 (0.594), reported only | 0.658 (0.675) | 0.693 (0.703) |
| Verdict | Tier 1 | Rejected | Rejected |

The matched values themselves meet Tier 1 or Tier 2. Three things fail: coverage (Tier 2 needs 70% overall and 50% in every
quartile), dinucleotide frequencies, and the composition classifier. Under the proposal, a difference between C-trained
and D-trained models then cannot be attributed to the recipe and is reported as descriptive only.

Why coverage fails. Promoters are GC-rich (median GC 0.62) and CpG-rich, and the genome away from start sites is not
(Figure 2): only 3,345 of the 4.3 million non-overlapping tiles fall in the top promoter GC quartile, against 7,322
promoters in it. Coverage therefore falls from 89% in the lowest GC quartile to 6% in the highest (Figure 1).

Who is covered. The 12,754 covered promoters have mean GC 0.526 and mean CpG count 19, against 0.673 and 56 for the 16,843
removed ones. 1,961 of the 3,065 TATA promoters are covered. Conclusions that use Recipe D apply to this low-GC range only.

### Recipe D v2: lower-GC promoters, extended matching (deviation 10)
Recipe D v1 was rejected, and no TSS distance down to 300 letters changes that (Tier 2 coverage 43.1% at 1,000 letters, 45.2% at 500,
46.7% at 300). The composition classifier also fails inside the lowest GC quartile (AUROC 0.68), so the amendment does three things
and nothing else: the promoters under study are those with GC at or below the 40th percentile (11,906 of 29,597, GC <= 0.594, the
largest 5-percentile cutoff that keeps the Tier 2 coverage floors with 5 points of margin); the partner is the window nearest on all 96
composition values the classifier uses, among windows inside the unchanged 12-value caliper; and promoters' targets are moved,
inside each GC quartile, against the bias of the previous round until the largest mean bias is at most 0.05. All limits and both
calipers are unchanged. The change was designed after v1 was graded and is reported as deviation 10.

| | Recipe C (same 9,174 promoters) | Recipe D v2, Tier 2 caliper |
|---|---|---|
| Promoters covered | 9,174 of 9,174 | 9,174 of 11,906 (77.1%; Q1 97.8, Q2 87.8, Q3 67.4, Q4 55.6) |
| Worst mean \|SMD\| (limit 0.05 / 0.10) | 0.000 | 0.021 |
| Worst KS (0.04 / 0.08) | 0.000 | 0.030 |
| Worst GC-strata \|SMD\| (0.11 / 0.20) | 0.000 | 0.061 |
| Worst dinucleotide \|SMD\| (0.10 / 0.20) | 0.000 | 0.033 (TG) |
| Composition classifier, upper 95% bound (0.53 / 0.55) | 0.589, reported only | 0.509 (AUROC 0.495) |
| Trinucleotide regression AUROC, reported only | 0.877 | 0.589 |
| Verdict | Tier 1 | Tier 2 (every matching criterion Tier 1, coverage Tier 2) |

The Tier 1 caliper build with the same procedure covers 4,529 promoters (38.0%, top quartile 13.5%) and meets Tier 1 on every matching
criterion (classifier bound 0.505), so it is rejected on coverage alone and the Tier 2 caliper build above is the one used.

Reading limits. The correction balances the same values the classifier and the dinucleotide audit use, so those grades partly test
the optimizer, and an AUROC below 0.5 is its sign. The trinucleotide regression was not optimized and still separates D from the
promoters at 0.589. The sensitivity test (G and C targets shifted by 0.20 SD) flags the shifted set, narrowly (mean SMD 0.105 against
0.10, classifier bound 0.567 against 0.55). The 9,174 covered promoters have mean GC 0.479 and mean CpG count 12, against 0.687 and 56
for the promoters outside the population, so no CpG-island-rich promoter is covered. 1,607 of the 3,065 TATA promoters are covered.
Conclusions about Recipe D apply to this range only, and H2 has no Recipe D side for GC-rich promoters.

### Shuffle artifact in the trinucleotide control
A trinucleotide logistic regression separates real promoters from Recipe C at test AUROC 0.866. The same regression
separates genome windows from their own Recipe C shuffle at 0.872, with no promoter involved, so that signal is a
property of shuffling. A four-letter regression gives 0.925 against Recipe C and 0.789 against a variant that keeps
three-letter counts inside each block. Consensus words of eight letters or more (CRE, NRF1, YY1) are nearly absent from both
shuffles, while short ones (TATAAA, CCAAT, GGGCGG, CCGGAA) partly survive by chance. The C-versus-D fingerprint CNNs are
therefore expected to exceed 0.55 whatever the matching quality, and the report states it as a limitation (decision rule 4).

---

## Ethical Considerations (from the proposal presentation, slide 7)
- Consent. The study uses no participants, surveys or interviews, so none is needed.
- Data permissions. Only public resources are used (EPDnew, hg38, the Hadad et al. Zenodo set, JASPAR, GENCODE).
  Licences were checked. No individual genomes or patient data are involved.
- Responsible use. This is a research tool, not a diagnostic. A recovered motif does not prove function.
- Honest reporting. The plan is pre-specified. H2 and H3 are exploratory. Failed runs and deviations are reported.
- Reproducibility. Prior work is credited. Code, seeds and software versions are released. AI writing tools follow course policy.

Source note: this is the only text for the ethics section, and it names the Hadad Zenodo set and JASPAR but not GENCODE.
GENCODE v50 was added by decision D2 and its licence was not checked in this session.

## Limits to state in the discussion
- ISM plus database matching shows what a model uses, not transcription factor binding.
- Results apply only to promoters that have a Recipe D partner.
- The novelty claim in the proposal presentation is marked "Provisional: based on web searches".
- Two citations that appear in the presentation and not in the proposal reference list: Geirhos et al. (2020), Maurano et al. (2012). Both are older than 2021, so they
  cannot be cited (references must be 2021 or later). Replacements agreed by Nicholas on 2026-11-27, to be applied in the slides and the report:
  - Maurano (2012, "93% noncoding"): replace with Alsheikh et al. (2022), BMC Medical Genomics, systematic review, https://doi.org/10.1186/s12920-022-01216-w. It gives about 90%,
    so the wording becomes "about 90%". Only a search summary was seen. Read the abstract before citing.
  - Geirhos (2020, shortcut learning): replace with Hadad et al. (2026), already in the reference list (D20: random-fragment negatives made the model lean on C and G
    tokens). No 2021-or-later paper on shortcut learning in DNA classifiers was found. Alternative: Gonzalez et al. (2025).
  - The presentation files in `~/Developer/big4` were not edited.

Figures: `docs/figures/recipe_d_coverage.png` (Figure 1), `docs/figures/gc_promoters_vs_genome.png` (Figure 2),
made by `scripts/make_figures.py`.

---

## Framing and novelty (agreed 2026-11-23, for the final report)
**Framing.** The study tests a published finding. Hadad et al. (2026) report that how negatives are generated determines which features a promoter model
learns. Their two negative sets differ by shortcuts we measured on their data: random genome fragments differ from promoters in GC (41% against 53 to 60%)
and CpG, and GC alone separates them at AUROC 0.79 to 0.88; their shuffle leaves about 68% of each promoter unchanged and does not keep letter-pair counts.
We ask whether the effect survives when both arms are held to the same measured composition limits, and how large it is compared with run-to-run variation.
Either answer is informative.

**Novelty claim, kept modest.** The techniques have precedent: dinucleotide shuffles and GC- and repeat-matched genomic negatives (Tourne et al. 2026,
TSProm), partial shuffles and random fragments (Hadad et al. 2026). The contribution is stricter, verified controls (an explicit matching ladder with
effect-size limits and a composition-only classifier check), applied to both recipes on the same promoters, plus a quantitative comparison of learned
patterns with a noise baseline from repeated runs and an equivalence test. None of the three papers reports repeated random seeds or compares learned
motifs across runs. We do not claim a new technique. Details: `docs/open_decisions.md` D20.
