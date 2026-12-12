"""Build the Recipe D exclusion intervals from EPDnew and GENCODE TSS positions.

Reads:  configs/config.yaml, data/raw/epdnew/Hs_EPDnew_006_hg38.bed (all rows),
        data/raw/gencode/gencode.v50.annotation.gtf.gz (all transcript biotypes),
        data/raw/hg38.fa (chromosome lengths only)
Writes: data/processed/tss_exclusions.tsv  (chrom, start, end; 0-based half-open, window-centre space)
        data/processed/tss_exclusions_report.json
Only the 24 main chromosomes are used.
"""
import csv
import gzip
import json
import sys
from pathlib import Path

import yaml
from pyfaidx import Fasta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from recipes.tss_exclusions import MAIN_CHROMS, epd_tss0, exclusion_intervals, gencode_tss0  # noqa: E402
from recipes.windows import HALF  # noqa: E402

OUT = ROOT / "data" / "processed"


def read_epd_tss(bed_path):
    """Returns ({(chrom, tss0)}, rows_read, rows_on_main_chroms)."""
    positions = set()
    rows_read = 0
    rows_on_main = 0
    with open(bed_path) as bed:
        for line in bed:
            chrom, start, end, _name, _score, strand, *_rest = line.split()
            rows_read += 1
            if chrom not in MAIN_CHROMS:
                continue
            rows_on_main += 1
            positions.add((chrom, epd_tss0(int(start), int(end), strand)))
    return positions, rows_read, rows_on_main


def read_gencode_tss(gtf_path):
    """Returns ({(chrom, tss0)}, transcripts_read, transcripts_on_main_chroms)."""
    positions = set()
    transcripts_read = 0
    transcripts_on_main = 0
    with gzip.open(gtf_path, "rt") as gtf:
        for line in gtf:
            if line.startswith("#"):
                continue
            fields = line.split("\t")
            chrom, feature, start, end, strand = fields[0], fields[2], fields[3], fields[4], fields[6]
            if feature != "transcript":
                continue
            transcripts_read += 1
            if chrom not in MAIN_CHROMS:
                continue
            transcripts_on_main += 1
            positions.add((chrom, gencode_tss0(int(start), int(end), strand)))
    return positions, transcripts_read, transcripts_on_main


def group_by_chrom(positions):
    by_chrom = {chrom: [] for chrom in MAIN_CHROMS}
    for chrom, tss0 in positions:
        by_chrom[chrom].append(tss0)
    return by_chrom


def write_intervals(path, intervals_by_chrom):
    with open(path, "w", newline="") as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(["chrom", "start", "end"])
        for chrom in MAIN_CHROMS:
            for start, end in intervals_by_chrom[chrom]:
                writer.writerow([chrom, start, end])


def blocked_bases_per_chrom(intervals_by_chrom, chrom_lengths):
    stats = {}
    for chrom in MAIN_CHROMS:
        blocked = sum(end - start for start, end in intervals_by_chrom[chrom])
        stats[chrom] = {
            "length": chrom_lengths[chrom],
            "blocked_bases": blocked,
            "blocked_fraction": round(blocked / chrom_lengths[chrom], 4),
        }
    return stats


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cfg = yaml.safe_load(open(ROOT / "configs" / "config.yaml"))
    radius = cfg["recipe_d"]["min_distance_from_tss"] + HALF

    genome = Fasta(str(ROOT / cfg["paths"]["hg38_fasta"]))
    chrom_lengths = {chrom: len(genome[chrom]) for chrom in MAIN_CHROMS}

    epd, epd_rows, epd_rows_main = read_epd_tss(ROOT / cfg["paths"]["epdnew_promoters"])
    gencode, gencode_transcripts, gencode_transcripts_main = read_gencode_tss(ROOT / cfg["paths"]["gencode_gtf"])
    union = epd | gencode

    tss_by_chrom = group_by_chrom(union)
    intervals_by_chrom = {
        chrom: exclusion_intervals(tss_by_chrom[chrom], radius, chrom_lengths[chrom])
        for chrom in MAIN_CHROMS
    }
    write_intervals(OUT / "tss_exclusions.tsv", intervals_by_chrom)

    per_chrom = blocked_bases_per_chrom(intervals_by_chrom, chrom_lengths)
    total_blocked = sum(s["blocked_bases"] for s in per_chrom.values())
    total_length = sum(chrom_lengths.values())
    report = {
        "centre_radius_blocked": radius,
        "epd_rows_read": epd_rows,
        "epd_rows_on_main_chroms": epd_rows_main,
        "epd_unique_tss": len(epd),
        "gencode_transcripts_read": gencode_transcripts,
        "gencode_transcripts_on_main_chroms": gencode_transcripts_main,
        "gencode_unique_tss": len(gencode),
        "tss_in_both_sources": len(epd & gencode),
        "unique_tss_after_merge": len(union),
        "merged_intervals": sum(len(v) for v in intervals_by_chrom.values()),
        "blocked_bases": total_blocked,
        "main_chrom_bases": total_length,
        "blocked_fraction": round(total_blocked / total_length, 4),
        "per_chromosome": per_chrom,
    }
    (OUT / "tss_exclusions_report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps({k: v for k, v in report.items() if k != "per_chromosome"}, indent=2))
    for chrom, s in per_chrom.items():
        print(f"{chrom:>5}  blocked {s['blocked_fraction']:.4f}  ({s['blocked_bases']:,} of {s['length']:,})")


if __name__ == "__main__":
    main()
