"""Who is covered by Recipe D v2? Composition of the covered, uncovered-inside-population and outside-population promoters.

Usage: python scripts/analysis_v2_covered_composition.py
Reads:  splits/human_split_v1.csv, hg38, data/processed/population_v2.csv, data/processed/covered_v2.csv
Prints a table (proposal Ch. V C: "the composition of the covered and the removed promoters is reported").
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from recipes import matching as MT  # noqa: E402
from recipes.windows import load_real_windows  # noqa: E402

real = load_real_windows(ROOT)
table = MT.matching_table(real["seq"])
real = real.assign(gc=(table["g"] + table["c"]).to_numpy(), cpg=table["cpg"].to_numpy(), repeat=table["repeat"].to_numpy())
population = set(pd.read_csv(ROOT / "data/processed/population_v2.csv")["epd_name"])
covered = set(pd.read_csv(ROOT / "data/processed/covered_v2.csv")["epd_name"])
real["group"] = ["covered" if n in covered else "inside population, no partner" if n in population else "outside population (GC above cutoff)"
                 for n in real["epd_name"]]
summary = real.groupby("group").agg(promoters=("epd_name", "size"), mean_gc=("gc", "mean"), mean_cpg=("cpg", "mean"),
                                    mean_repeat=("repeat", "mean"), tata=("is_tata", "sum"))
print(summary.round(3).to_string())
print("TATA promoters in the covered set:", int(real[real["group"] == "covered"]["is_tata"].sum()), "of", int(real["is_tata"].sum()))
