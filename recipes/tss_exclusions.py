"""Turn TSS positions into the window-centre intervals Recipe D must avoid.

All coordinates are 0-based. Intervals are half-open and live in window-centre space:
a 601-letter window whose centre falls inside an interval has a letter within the
clearance distance of a TSS.
"""

MAIN_CHROMS = [f"chr{n}" for n in range(1, 23)] + ["chrX", "chrY"]


def epd_tss0(start, end, strand):
    """0-based TSS of a 60-letter EPDnew BED row (offset validated against Hadad positives)."""
    return start + 49 if strand == "+" else end - 50


def gencode_tss0(start, end, strand):
    """0-based TSS of a GENCODE transcript row. GTF coordinates are 1-based and inclusive."""
    return start - 1 if strand == "+" else end - 1


def exclusion_intervals(tss_positions, radius, chrom_length):
    """Merged, sorted [start, end) intervals covering every centre within `radius` of a TSS."""
    merged = []
    for tss0 in sorted(tss_positions):
        start = max(0, tss0 - radius)
        end = min(chrom_length, tss0 + radius + 1)
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged
