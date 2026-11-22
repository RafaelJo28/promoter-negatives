"""Decision support: how much would a weaker TSS exclusion raise Recipe D coverage? Read-only exploration.

Usage: python scripts/analysis_exclusion_counterfactual.py epd_only | none | radius:<letters>
radius:<letters> keeps EPDnew + GENCODE but lowers the minimum distance from a TSS (the frozen value is 1000).
Builds a dense stride-100 pool under the alternative exclusion, then runs the same greedy selection on all 29,597
promoters at both calipers. Writes nothing: it prints coverage per GC quartile.
epd_only is the D2 fallback (no GENCODE). none removes the TSS exclusion altogether and is only a ceiling, because
windows near a TSS can be real promoters.
"""
import json
import sys
from pathlib import Path

import numpy as np
import yaml
from pyfaidx import Fasta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_candidate_pool as P  # noqa: E402
import build_tss_exclusions as B  # noqa: E402
from recipes import matching as MT  # noqa: E402
from recipes.candidate_pool import counts_to_zone_values, sequences_to_rows, window_zone_counts, zone_value_scale  # noqa: E402
from recipes.recipe_d import NO_PARTNER, PoolIndex, select_partners  # noqa: E402
from recipes.tss_exclusions import MAIN_CHROMS, exclusion_intervals  # noqa: E402
from recipes.windows import HALF, load_real_windows  # noqa: E402

variant = sys.argv[1]
cfg = yaml.safe_load(open(ROOT / "configs" / "config.yaml"))
radius = cfg["recipe_d"]["min_distance_from_tss"] + HALF
genome = Fasta(str(ROOT / cfg["paths"]["hg38_fasta"]))
chrom_lengths = {c: len(genome[c]) for c in MAIN_CHROMS}

if variant == "epd_only":
    epd, _, _ = B.read_epd_tss(ROOT / cfg["paths"]["epdnew_promoters"])
    by_chrom = B.group_by_chrom(epd)
    intervals = {c: exclusion_intervals(by_chrom[c], radius, chrom_lengths[c]) for c in MAIN_CHROMS}
    intervals = {c: (np.array([s for s, _ in v]), np.array([e for _, e in v])) for c, v in intervals.items()}
elif variant.startswith("radius:"):
    letters = int(variant.split(":")[1])
    epd, _, _ = B.read_epd_tss(ROOT / cfg["paths"]["epdnew_promoters"])
    gencode, _, _ = B.read_gencode_tss(ROOT / cfg["paths"]["gencode_gtf"])
    by_chrom = B.group_by_chrom(epd | gencode)
    intervals = {c: exclusion_intervals(by_chrom[c], letters + HALF, chrom_lengths[c]) for c in MAIN_CHROMS}
    intervals = {c: (np.array([s for s, _ in v]), np.array([e for _, e in v])) for c, v in intervals.items()}
elif variant == "none":
    intervals = {c: (np.array([], dtype=np.int64), np.array([], dtype=np.int64)) for c in MAIN_CHROMS}
else:
    raise SystemExit("variant must be epd_only, none or radius:<letters>")

box_filter, scale = P.build_promoter_box_filter(0.35)
all_chrom, all_start, all_counts = [], [], []
for ci, chrom in enumerate(MAIN_CHROMS):
    seq = np.frombuffer(genome[chrom][:].seq.encode("ascii"), dtype=np.uint8)
    if variant == "none":
        starts_iv = np.array([-10], dtype=np.int64)
        ends_iv = np.array([-9], dtype=np.int64)
        iv = (starts_iv, ends_iv)
    else:
        iv = intervals[chrom]
        if len(iv[0]) == 0:
            iv = (np.array([-10]), np.array([-9]))
    starts, counts, stats = P.windows_of_one_chromosome(seq, 100, iv[0], iv[1], box_filter)
    all_chrom.append(np.full(len(starts), ci, dtype=np.uint8))
    all_start.append(starts)
    all_counts.append(counts)
    print(chrom, stats["kept"], flush=True)
chrom_index, start, counts = np.concatenate(all_chrom), np.concatenate(all_start), np.vstack(all_counts)
print("pool windows:", len(start), flush=True)

real = load_real_windows(ROOT)
rc, _ = window_zone_counts(sequences_to_rows(list(real["seq"])))
assert np.allclose(zone_value_scale(rc), scale)
gc = rc[:, 0:6].sum(axis=1) / 601
quartile = MT.gc_quartile(gc, MT.gc_quartile_edges(gc))
index = PoolIndex(chrom_index, start, counts, scale, 100)
targets = counts_to_zone_values(rc) / scale
out = {"variant": variant, "pool_windows": int(len(start))}
for tier, caliper in (("tier1", 0.20), ("tier2", 0.35)):
    row, _, _, _ = select_partners(index, targets, caliper)
    matched = row != NO_PARTNER
    out[tier] = {"overall": float(matched.mean()), **{f"Q{q + 1}": float(matched[quartile == q].mean()) for q in range(4)}}
    print(tier, out[tier], flush=True)
print(json.dumps(out))
