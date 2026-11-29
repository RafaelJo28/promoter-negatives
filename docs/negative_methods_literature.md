# Literature on building the negative class (2021 or later), read 2026-11-27

Purpose: find a documented way to build a Recipe D replacement that keeps composition matched to the promoters and gives a more reliable task (docs/autonomous_decisions.md A58 to A63, the 0.80 gate, Recipe D at 0.7993).
How checked: three research agents read the papers, and the claims marked VERIFIED were checked by me against the raw Europe PMC full-text XML. The other claims are the agents' reports (some read through a page summariser) and must be checked before they are cited.

## Verified in raw full text
**Tourne, De Waele, Vermeirssen, Waegeman (2026), Bioinformatics 42(2), btag048, https://doi.org/10.1093/bioinformatics/btag048 (human transcription factor binding, ENCODE ChIP-seq, 101 letters, not promoters)**
- Negative types: shuffled, dinucleotide-shuffled, genomic sampling ("similar length, GC-content, and repeat fraction"), neighbor sampling (a 101-letter window with its centre 101 to 200 letters from the positive's centre), and positives of other factors in the same cell line.
- Test on a high-quality set where true negatives are open chromatin that the factor does not bind. Mean AUROC on that test: genomic about 86%, neighbor about 82%, cell line about 78%, dinucleotide about 76%, shuffled about 63%.
- Quote: "Under the naive approach, standard AUROC scores often exceeded 90%, yet performance on high-quality datasets is barely above random. This confirms that these models are not learning the true binding patterns of TFs, but rather learning to differentiate between real and shuffled genomic sequences."
- Quote: "Neighbor and cell line based sampling methods show almost no bias." Genomic sampling "does show some limited bias ... a trade-off between higher performance and accurate performance estimation."
- Genomic sampling was the best of the five in 593 of 690 combinations, neighbor sampling in 85.

**Hadad et al. (2026), NAR Genomics and Bioinformatics 8(1), lqag025, https://doi.org/10.1093/nargab/lqag025 (human EPDnew, 601 letters, BERT models, AUC only)**
- Two negative types only. "positive-promoter-shuffled": each positive is cut into 25 pieces of 24 letters, 8 pieces are shuffled and 17 kept ("approximately 68% of each sequence remains unchanged"). "random-non-promoter-fragments": a random TSS on the same chromosome at least 600 letters from any positive or earlier negative TSS. Only chromosome and length are matched.
- Quote: "experimentally verified non-promoter sequences are generally unavailable".
- Random-fragment model: top tokens "show a prominent frequency of C and G nucleotides (e.g. 'GGCGGC', 'GCCGCC')", so it relies on "localized CpG-rich signatures or short-range GC-enrichment".
- Shuffled model: "forces the model to rely on more mixed, motif-like features".

## Reported by the agents, not re-checked by me
- **DeepTSS, Grigoriadis et al., BMC Bioinformatics 2022;23 Suppl 2:395, https://doi.org/10.1186/s12859-022-04945-y.** Negatives: "Intergenic CAGE peaks that did not overlap with either H3K4me3 or Polymerase II bound regions", with a 9 kb buffer around promoters. Nothing is composition-matched. Evidence is from one cell type.
- **EnhancerDetector, Solis et al., BMC Genomics 2026;27:979, https://doi.org/10.1186/s12864-026-13262-0.** Controls from the genome with promoters, exons and insulators removed, matched on length and GC (tolerance 0.03), repeats allowed or excluded. Human accuracy: shuffled 88.1%, length only 80.6%, length plus GC 79.3% (78.7% with repeats excluded). Matching made the task harder. Read partially.
- **ReFeaFi, Umarov et al., PLoS Comput Biol 2021;17(9):e1009376, https://doi.org/10.1371/journal.pcbi.1009376.** Negatives mined from the model's own false positives. "without using these difficult negatives, the model mostly uses the GC content to make a prediction". Authors say high-scoring unannotated regions may be real regulatory elements, and that negatives at a fixed distance from a TSS introduce bias (this conflicts with Tourne's neighbor result).
- **González et al., Bioinformatics 2025;41(4):btaf135, https://doi.org/10.1093/bioinformatics/btaf135 (bacterial).** GC-matched synthetic negatives give AUROC 0.9885 against 0.8894 for coding-sequence negatives (DNABERT, Table 1). The authors warn of overfitting to synthetic data, and the synthetic-trained model looked "inverted" near promoters in a real-genome scan.
- **DART-Eval, Patel et al., NeurIPS 2024 Datasets and Benchmarks, arXiv:2412.05430.** Dinucleotide-shuffled negatives of 2.3 million ENCODE elements are called "relatively easy" by the authors. A from-scratch CNN scores 0.846 accuracy.
- **Prakash, Shrikumar, Kundaje, PMLR 165 (MLCB) 2022, bioRxiv 10.1101/2021.12.26.474224.** Simulated data where each negative is a dinucleotide-shuffled promoter-class background with real motif matches implanted in both classes. Fine-tuned Beluga AUROC 0.795 to 0.845 (accessibility, not promoters).
- **Raditsa et al., NAR Genomics and Bioinformatics 2024;6(3):lqae090, https://doi.org/10.1093/nargab/lqae090.** Genomic background beats shuffled background for motif discovery (a motif-discovery study, not classification).
- **Genomic Benchmarks, Grešová et al., BMC Genomic Data 2023, https://doi.org/10.1186/s12863-023-01123-8.** Human non-TATA promoter negatives are random gene fragments after first exons, matched only on length. The authors call the method "not an established one".

## Not usable
Surana 2026 (TSProm) gives no AUROC or shortcut test. Hasan 2026 is prokaryotic and does not describe its negatives. Krützfeldt 2020, Ghandi 2016, PromID 2018 and DeePromoter 2019 are older than 2021. The year of BiasAway (Bioinformatics 2021;37(11):1607) is ambiguous (online November 2020).

## What the sources say together
- The easy negatives (shuffled, plain GC-matched synthetic) give 0.94 to 0.99 on their own tests and fall sharply on honest tests (Tourne 63% for shuffled).
- The trustworthy natural negatives give about 0.77 to 0.86 for CNNs on the tasks tested (Tourne, Prakash), none of them promoter tasks.
- No 2021 or later paper builds human promoter negatives that are composition-matched and free of regulatory evidence and reports the AUROC. This is a gap in the literature, not a finding.

# Three more searches, 2026-11-28 (D21)
Each was run by a search agent that states it read the full text of every source marked VERIFIED. I did not re-read them. Before a source goes into the paper, open it and check the quoted sentence. A missing hit does not prove an idea is new.

## 1. Is the sliding-window candidate pool a known method? (deviation 6)
**Verdict: partly.** An overlapping stride is the default in one widely used software pipeline. No paper states it as a method, and none also keeps the final negatives non-overlapping.
- **ChromBPNet `prep nonpeaks`** (Kundaje lab software and wiki, not a paper, https://github.com/kundajelab/chrombpnet/wiki/Preprocessing). Wiki: window "Default set to 2114", stride "Default set to 1000", so the windows overlap. Matches on GC only. By the agent's reading of the code it does not stop two chosen windows from overlapping each other. If a GC value has no unused candidate it moves to a neighbouring GC value, so no positive is left without a match. The ChromBPNet preprint (Pampari et al., bioRxiv 2024) could not be read (403).
- **Tangermeme** (Schreiber 2026, Nature Methods, https://pmc.ncbi.nlm.nih.gov/articles/PMC13736675). The paper only says "GC-matched negatives computed from those peaks files". In its code (`match.py`) GC is computed in non-overlapping blocks, with no reason given.
- **Cakmakci and Li 2026, Bioinformatics, https://pmc.ncbi.nlm.nih.gov/articles/PMC13340215.** "we sampled non-overlapping nonpeak GC-matched loci to peaks". Non-overlapping version.
- **Zheng et al. 2023, Bioinformatics Advances, https://pmc.ncbi.nlm.nih.gov/articles/PMC9887460.** "matched repeat and GC content ... genNullSeqs function of gkmSVM". Says nothing about windows, stride or overlap.
- **Solis et al. 2026, EnhancerDetector, https://pmc.ncbi.nlm.nih.gov/articles/PMC13794496.** Matches length and GC, "no overlap with the enhancer datasets". No stride, no count of unmatched positives.
- **BiasAway** (Khan et al., Bioinformatics 2021;37(11), https://pmc.ncbi.nlm.nih.gov/articles/PMC8275979, year ambiguous): "precomputed genomic partitions of 100, 250, 500, 750 and 1000 bp bins". Non-overlapping.
- **Hadad et al. 2026** (already above): the only source that keeps negatives from overlapping each other (at least 600 letters apart). It matches only chromosome and length.
- **Not found:** a paper that combines an overlapping stride, matching on GC, CpG and repeats, and non-overlapping final picks. No paper gives a reason for overlap or no overlap. No paper reports how many positives found no matched window.
- **Wording that stays accurate:** "GC-matched negatives from genome-wide windows scanned at a stride shorter than the window is the default in ChromBPNet." Do not write that this is an established published method.

## 2. Is the signal-map finding new?
**Verdict: related work only.**
- **Hadad et al. 2026** (https://pmc.ncbi.nlm.nih.gov/articles/PMC12980338): a position-wise SHAP profile along the 601-letter window, once per negative type, to detect "artifacts in the negative data". "a distinct peak in SHAP importance appears around token location 390 (corresponding to +90 nucleotides downstream of the TSS)... This positional trend is absent when using the random-non-promoter-fragments negative data". It does not show AUROC per stretch, k-mer models, or signal far from the TSS, and has no composition-matched natural negatives. Its authors read the +90 peak as biology.
- **Tourne et al. 2026** (https://pmc.ncbi.nlm.nih.gov/articles/PMC12910371): five negative types, whole-window AUROC only, no position-resolved analysis.
- **Gonzalez et al. 2025** (https://pmc.ncbi.nlm.nih.gov/articles/PMC11993300): bacterial promoters, GC content and AUROC by negative type, no position-resolved analysis.
- **Not found:** per-stretch AUROC along the window across negative types, or a report that negative sets carry class signal far from the TSS. Our result (matched negatives carry none beyond 150 letters, the other types carry some everywhere) has no precedent in this search. Not searched: Google Scholar, and the papers Tourne cites (Zhang 2022a, Zhuang 2024, Ghosh 2024).
- **Possible next read:** Hadad's Supplementary Figure S4.

## 3. Is "train on one negative type, test on another" new? (a possible pivot)
**Verdict: partly done.** The full matrix (every training negative against every test negative) was not found for promoters or other regulatory DNA.
- **Tourne et al. 2026:** "Each model was then evaluated on the test split of both the training dataset and the HQ dataset." Five negative types, each tested on its own negatives and on one common honest set. TF binding (ChIP-seq, 101 letters), not promoters. Not a matrix.
- **Maruyama and Koga 2025, BMC Bioinformatics, https://pmc.ncbi.nlm.nih.gov/articles/PMC12131720:** "The trained models were tested using a common negative test set." Four negative training sets, enhancer-promoter pairs, not sequence classifiers.
- **Solis et al. 2026, EnhancerDetector:** one model scored by test negative type (shuffled 88.1%, length and GC 79.3%). It does not train separate models per negative type.
- **Hadad 2026, TSProm (Surana 2026) and Gonzalez 2025:** each model is tested only on negatives built like its own training negatives.
- **Too old:** Krutzfeldt 2020 (PLOS ONE), the closest design match, predates 2021.
- **Not searched:** arXiv and bioRxiv directly.
