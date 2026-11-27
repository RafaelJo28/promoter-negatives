"""Do Hadad-style random fragments sit near known start sites or on known regulatory elements? (docs/autonomous_decisions.md A68, step 2)

Usage (Phase 2 venv): python scripts/analysis_hadad_fragment_overlap.py
Reads:  data/processed/recipe_hadad_fragment_v1.csv (chrom, centre), data/processed/recipe_d_v2_tier2.csv (chrom, start) for comparison,
        data/processed/tss_exclusions.tsv (EPDnew plus GENCODE, in window-centre space), data/raw/ccre/GRCh38-cCREs.bed
Writes: data/processed/v2/hadad_fragment_overlap.json and prints it.
Reported per negative set: the share of window centres inside the exclusion intervals (the Recipe D rule: centres at least 1,300 letters from any known start site),
and the share of 601-letter windows touching an ENCODE cCRE, in total and by class.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from analysis_ccre_overlap import load_ccres, overlap_shares, windows_touching_intervals  # noqa: E402
from explain.tiny_cnn import WINDOW  # noqa: E402


def share_of_centres_inside_exclusions(chroms, centres, exclusions):
    inside = np.zeros(len(centres), dtype=bool)
    chroms = np.asarray(chroms)
    centres = np.asarray(centres)
    for chrom, group in exclusions.groupby("chrom"):
        in_chrom = chroms == chrom
        if in_chrom.any():
            inside[in_chrom] = windows_touching_intervals(centres[in_chrom], group["start"].to_numpy(), group["end"].to_numpy(), window_length=1)
    return float(inside.mean())


def describe_negative_set(chroms, window_starts, exclusions, ccres):
    centres = np.asarray(window_starts) + WINDOW // 2
    return {"centre_inside_known_start_site_exclusion": share_of_centres_inside_exclusions(chroms, centres, exclusions),
            "windows_touching_ccre": overlap_shares(chroms, window_starts, ccres)}


def main():
    processed = ROOT / "data" / "processed"
    exclusions = pd.read_csv(processed / "tss_exclusions.tsv", sep="\t")
    ccres = load_ccres(ROOT / "data" / "raw" / "ccre" / "GRCh38-cCREs.bed")
    fragments = pd.read_csv(processed / "recipe_hadad_fragment_v1.csv", usecols=["chrom", "centre"])
    recipe_d = pd.read_csv(processed / "recipe_d_v2_tier2.csv", usecols=["chrom", "start"])
    result = {"Hadad-style fragments (HF)": describe_negative_set(fragments["chrom"], fragments["centre"] - WINDOW // 2, exclusions, ccres),
              "Recipe D negatives": describe_negative_set(recipe_d["chrom"], recipe_d["start"], exclusions, ccres)}
    (ROOT / "data" / "processed" / "v2" / "hadad_fragment_overlap.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
