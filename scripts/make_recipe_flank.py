"""Diagnostic 2 (docs/autonomous_decisions.md A64): negatives taken from each promoter's own surroundings, one window per covered promoter.

Usage (Phase 1 or 2 venv): python scripts/make_recipe_flank.py [--seed 0] [--min-offset 601] [--max-offset 1200]
Reads:  configs/config.yaml, splits/human_split_v1.csv, data/processed/covered_v2.csv (the 9,174 promoters of Recipe D v2),
        data/raw/epdnew/Hs_EPDnew_006_hg38.bed, the GENCODE annotation, hg38
Writes: data/processed/recipe_flank_v1.csv (neg_id, source_promoter, split, seq, chrom, start, strand) and recipe_flank_v1_report.json
Each negative is a 601-letter window whose centre lies min-offset to max-offset letters upstream or downstream of the promoter's TSS, on the promoter's
strand. The offset range keeps the window from overlapping the promoter's own window. A window is refused when it holds any known TSS (EPDnew or
GENCODE) or leaves the chromosome. This is the "neighbor sampling" idea of Tourne et al. (2026, Bioinformatics 42(2), btag048), scaled from 101 to 601 letters.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from pyfaidx import Fasta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from build_tss_exclusions import group_by_chrom, read_epd_tss, read_gencode_tss  # noqa: E402
from recipes.windows import HALF, get_window  # noqa: E402

DRAWS_PER_PROMOTER = 10


def window_is_clear(centre, known_tss_sorted, chrom_length, half=HALF):
    """True when the window lies on the chromosome and holds no known TSS."""
    if centre - half < 0 or centre + half + 1 > chrom_length:
        return False
    first_inside = np.searchsorted(known_tss_sorted, centre - half, side="left")
    return first_inside >= len(known_tss_sorted) or known_tss_sorted[first_inside] > centre + half


def pick_flank_centre(tss0, known_tss_sorted, chrom_length, rng, min_offset, max_offset):
    """A clear window centre min_offset to max_offset letters from tss0, on a random side, or None after DRAWS_PER_PROMOTER tries."""
    for _ in range(DRAWS_PER_PROMOTER):
        offset = int(rng.integers(min_offset, max_offset + 1))
        side = 1 if rng.random() < 0.5 else -1
        centre = tss0 + side * offset
        if window_is_clear(centre, known_tss_sorted, chrom_length):
            return centre
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--min-offset", type=int, default=601)
    parser.add_argument("--max-offset", type=int, default=1200)
    args = parser.parse_args()

    cfg = yaml.safe_load(open(ROOT / "configs" / "config.yaml"))
    genome = Fasta(str(ROOT / cfg["paths"]["hg38_fasta"]))
    epd, _, _ = read_epd_tss(ROOT / cfg["paths"]["epdnew_promoters"])
    gencode, _, _ = read_gencode_tss(ROOT / cfg["paths"]["gencode_gtf"])
    known_tss = {chrom: np.sort(np.array(positions)) for chrom, positions in group_by_chrom(epd | gencode).items()}
    covered = pd.read_csv(ROOT / "data" / "processed" / "covered_v2.csv")["epd_name"]
    promoters = pd.read_csv(ROOT / "splits" / "human_split_v1.csv").set_index("epd_name").loc[covered].reset_index()

    rng = np.random.default_rng(args.seed)
    rows = []
    for index, promoter in enumerate(promoters.itertuples(index=False)):
        centre = pick_flank_centre(int(promoter.tss0), known_tss[promoter.chrom], len(genome[promoter.chrom]), rng, args.min_offset, args.max_offset)
        if centre is None:
            continue
        rows.append({"neg_id": f"FL{index:05d}", "source_promoter": promoter.epd_name, "split": promoter.split,
                     "seq": get_window(genome, promoter.chrom, centre, promoter.strand), "chrom": promoter.chrom, "start": centre - HALF, "strand": promoter.strand})
    table = pd.DataFrame(rows)
    table.to_csv(ROOT / "data" / "processed" / "recipe_flank_v1.csv", index=False)
    report = {"seed": args.seed, "min_offset": args.min_offset, "max_offset": args.max_offset, "promoters": len(promoters), "matched": len(table),
              "split_counts": table["split"].value_counts().to_dict()}
    (ROOT / "data" / "processed" / "recipe_flank_v1_report.json").write_text(json.dumps(report, indent=2))
    print(report)


if __name__ == "__main__":
    main()
