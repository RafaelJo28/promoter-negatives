# Report sections, first draft (Nicholas's part so far)

Draft written 2026-11-23 from results in `data/processed/`. Numbers come from `tss_exclusions_report.json`,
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
- Two citations that appear in the presentation and not in the proposal reference list: Geirhos et al. (2020), Maurano et al. (2012).

Figures: `docs/figures/recipe_d_coverage.png` (Figure 1), `docs/figures/gc_promoters_vs_genome.png` (Figure 2),
made by `scripts/make_figures.py`.
