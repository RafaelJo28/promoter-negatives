"""Two cheap side measurements for the shuffle artifact (docs/nicholas_plan.md, "Two controls that are cheap").

Usage: python scripts/side_controls.py --d-csv data/processed/recipe_d_tier2.csv
Reads:  splits/human_split_v1.csv, hg38, data/processed/recipe_c_v1.csv, the Recipe D CSV
Writes: data/processed/side_controls.json
1. Artifact split: genome windows (Recipe D partners, no promoter involved) versus the same windows put through
   the Recipe C shuffle. A trinucleotide logistic regression that separates them detects shuffle texture alone.
2. Three-letter shuffle: real promoters versus Recipe C and versus a variant that keeps three-letter counts per
   block. Reports a four-letter logistic regression AUROC and how often known promoter motifs survive.
No CNN is trained. Motif survival counts windows containing an exact consensus word, on either strand.
"""
import argparse
import itertools
import json
import random
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from recipes import metrics as M  # noqa: E402
from recipes.recipe_c import make_negative  # noqa: E402
from recipes.recipe_c3 import make_negative_c3  # noqa: E402
from recipes.windows import COMP, load_real_windows  # noqa: E402

OUT = ROOT / "data" / "processed"
FOUR_MERS = ["".join(p) for p in itertools.product("ACGT", repeat=4)]
CONSENSUS_WORDS = {
    "TATA box (TBP)": "TATAAA",
    "GC box (SP1)": "GGGCGG",
    "CCAAT box (NFY)": "CCAAT",
    "E-box (MYC, USF)": "CACGTG",
    "CRE (ATF, CREB)": "TGACGTCA",
    "ETS core": "CCGGAA",
    "NRF1": "GCGCATGCGC",
    "YY1": "AAGATGGCG",
}


def lr_test_auroc(pos_seqs, neg_seqs, pos_split, neg_split, kmers):
    seqs = list(pos_seqs) + list(neg_seqs)
    y = np.r_[np.ones(len(pos_seqs)), np.zeros(len(neg_seqs))]
    split = list(pos_split) + list(neg_split)
    return M.lr_auroc(M.kmer_table(seqs, kmers), y, split)


def share_with_word(seqs, word):
    reverse = word.translate(COMP)[::-1]
    upper = [s.upper() for s in seqs]
    return float(np.mean([(word in s) or (reverse in s) for s in upper]))


def motif_survival(real, c_set, c3_set):
    table = {}
    for name, word in CONSENSUS_WORDS.items():
        table[name] = {"consensus": word, "real": share_with_word(real, word),
                       "recipe_c": share_with_word(c_set, word), "recipe_c3": share_with_word(c3_set, word)}
    return table


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--d-csv", required=True)
    args = ap.parse_args()
    seed = yaml.safe_load(open(ROOT / "configs" / "config.yaml"))["project"]["base_seed"]

    d = pd.read_csv(ROOT / args.d_csv, usecols=["neg_id", "split", "seq"])
    shuffled_d = [make_negative(w, random.Random(f"{seed}|artifact|{n}")) for w, n in zip(d["seq"], d["neg_id"])]
    artifact = {
        "n_windows": int(len(d)),
        "trinucleotide_auroc_genome_vs_its_own_shuffle": lr_test_auroc(d["seq"], shuffled_d, d["split"], d["split"], M.TRINUCS),
    }
    print("artifact split:", artifact, flush=True)

    real = load_real_windows(ROOT)
    c = pd.read_csv(OUT / "recipe_c_v1.csv", usecols=["source_promoter", "split", "seq"])
    c3_seqs = [make_negative_c3(w, random.Random(f"{seed}|C3|{n}|{t}"))
               for w, n, t in zip(real["seq"], real["epd_name"], real["tss0"])]
    three = {
        "four_letter_auroc_real_vs_c": lr_test_auroc(real["seq"], c["seq"], real["split"], c["split"], FOUR_MERS),
        "four_letter_auroc_real_vs_c3": lr_test_auroc(real["seq"], c3_seqs, real["split"], real["split"], FOUR_MERS),
        "motif_survival": motif_survival(list(real["seq"]), list(c["seq"]), c3_seqs),
    }
    print(json.dumps(three, indent=2), flush=True)
    (OUT / "side_controls.json").write_text(json.dumps({"artifact_split": artifact, "three_letter_shuffle": three}, indent=2))


if __name__ == "__main__":
    main()
