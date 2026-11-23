"""How do Hadad et al.'s human negatives differ from Recipe C and Recipe D? (decision support, docs/open_decisions.md D20)

Usage (Phase 1 venv): python scripts/analysis_hadad_negatives.py --dir <folder holding the four test files>
Files (CC-BY-4.0, https://zenodo.org/records/18188117): test_tata_genome.csv, test_tata_substitution.csv, test_non_tata_genome.csv,
test_non_tata_substitution.csv. Columns organism, seq, True_label. Label 1 is a promoter. In the `substitution` files label 0 is a shuffled promoter
and in the `genome` files label 0 is a random non-promoter genome fragment (Zenodo description). Only human rows are used.
Prints, per file: GC fraction and CpG pairs of promoters and negatives, the AUROC of GC alone, how evenly GC is spread along the window, and for the
shuffled negatives whether the letter counts and the 16 letter-pair counts equal those of a promoter.
"""
import argparse
import itertools
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

DINUCS = ["".join(p) for p in itertools.product("ACGT", repeat=2)]


def window_stats(seqs):
    gc = np.array([(s.count("G") + s.count("C")) / len(s) for s in seqs])
    cpg = np.array([s.count("CG") for s in seqs])
    bins = np.array([[(s[i:i + 50].count("G") + s[i:i + 50].count("C")) / 50 for i in range(0, 600, 50)] for s in seqs])
    return gc, cpg, bins


def shuffle_checks(promoters, negatives):
    letter_counts = lambda s: tuple(s.count(b) for b in "ACGT")
    by_counts = {}
    for s in promoters:
        by_counts.setdefault(letter_counts(s), []).append(s)
    same_letters = [s for s in negatives if letter_counts(s) in by_counts]
    unique = [(s, by_counts[letter_counts(s)][0]) for s in same_letters if len(by_counts[letter_counts(s)]) == 1]
    same_pairs = sum(all(a.count(d) == b.count(d) for d in DINUCS) for a, b in unique)
    return len(same_letters), len(unique), sum(a == b for a, b in unique), same_pairs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    args = ap.parse_args()
    folder = Path(args.dir)
    for group in ("tata", "non_tata"):
        for method, meaning in (("substitution", "shuffled promoters"), ("genome", "random genome fragments")):
            df = pd.read_csv(folder / f"test_{group}_{method}.csv")
            df = df[df["organism"] == "human"]
            promoters = df[df["True_label"] == 1]["seq"].str.upper().tolist()
            negatives = df[df["True_label"] == 0]["seq"].str.upper().tolist()
            gc_p, cpg_p, bins_p = window_stats(promoters)
            gc_n, cpg_n, bins_n = window_stats(negatives)
            auc = roc_auc_score(np.r_[np.ones(len(gc_p)), np.zeros(len(gc_n))], np.r_[gc_p, gc_n])
            print(f"\n== {group} / {meaning}: human promoters {len(promoters)}, negatives {len(negatives)}")
            print(f"   GC: promoters {gc_p.mean():.3f}, negatives {gc_n.mean():.3f}; CpG pairs: promoters {cpg_p.mean():.1f}, negatives {cpg_n.mean():.1f}; "
                  f"GC alone AUROC {auc:.3f}")
            print(f"   GC spread along the window (mean SD over 12 bins): promoters {bins_p.std(axis=1).mean():.3f}, negatives {bins_n.std(axis=1).mean():.3f}")
            if method == "substitution":
                same_letters, unique, identical, same_pairs = shuffle_checks(promoters, negatives)
                print(f"   negatives with the letter counts of a promoter: {same_letters} of {len(negatives)}; of {unique} with a unique match, "
                      f"identical {identical}, same counts of all 16 letter pairs {same_pairs}")


if __name__ == "__main__":
    main()
