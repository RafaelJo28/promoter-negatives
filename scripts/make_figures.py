"""Figures for the Recipe D construction section of the report (light surface, PNG).

Usage: python scripts/make_figures.py
Reads:  data/processed/recipe_d_tier1_report.json, recipe_d_tier2_report.json, candidate_pool_stride601_all.npz,
        splits/human_split_v1.csv, hg38
Writes: docs/figures/recipe_d_coverage.png, docs/figures/gc_promoters_vs_genome.png
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from recipes.candidate_pool import sequences_to_rows, window_zone_counts  # noqa: E402
from recipes.windows import load_real_windows  # noqa: E402

PROCESSED = ROOT / "data" / "processed"
FIGURES = ROOT / "docs" / "figures"
SURFACE, INK, INK_SECONDARY, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
BLUE, ORANGE = "#2a78d6", "#eb6834"


def style_axes(ax):
    ax.set_facecolor(SURFACE)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(INK_SECONDARY)
    ax.tick_params(colors=INK_SECONDARY)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def coverage_figure():
    tier1 = json.load(open(PROCESSED / "recipe_d_tier1_report.json"))["coverage"]
    tier2 = json.load(open(PROCESSED / "recipe_d_tier2_report.json"))["coverage"]
    groups = ["Q1\nlowest GC", "Q2", "Q3", "Q4\nhighest GC", "All promoters"]
    keys = ["Q1", "Q2", "Q3", "Q4", "overall"]
    x = np.arange(len(groups))
    width = 0.38
    fig, ax = plt.subplots(figsize=(8, 4.6), facecolor=SURFACE)
    style_axes(ax)
    bars1 = ax.bar(x - width / 2 - 0.01, [100 * tier1[k] for k in keys], width, color=BLUE, label="Tier 1 caliper (0.20 SD)")
    bars2 = ax.bar(x + width / 2 + 0.01, [100 * tier2[k] for k in keys], width, color=ORANGE, label="Tier 2 caliper (0.35 SD)")
    ax.axhline(70, color=INK_SECONDARY, linestyle="--", linewidth=1)
    ax.axhline(50, color=INK_SECONDARY, linestyle=":", linewidth=1.2)
    ax.text(4.62, 71, "Tier 1 minimum per quartile, 70%", ha="right", va="bottom", fontsize=8.5, color=INK_SECONDARY)
    ax.text(4.62, 51, "Tier 2 minimum per quartile, 50%", ha="right", va="bottom", fontsize=8.5, color=INK_SECONDARY)
    for bars in (bars1, bars2):
        for bar in (bars[3], bars[4]):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.2, f"{bar.get_height():.1f}%",
                    ha="center", va="bottom", fontsize=8.5, color=INK)
    ax.set_xticks(x, groups)
    ax.set_ylim(0, 100)
    ax.set_ylabel("Promoters with a Recipe D partner (%)", color=INK_SECONDARY)
    ax.set_title("Recipe D coverage falls with promoter GC content", loc="left", color=INK, fontsize=12, fontweight="bold")
    ax.legend(frameon=False, loc="upper right", bbox_to_anchor=(1.0, 0.93), labelcolor=INK_SECONDARY)
    fig.tight_layout()
    fig.savefig(FIGURES / "recipe_d_coverage.png", dpi=200, facecolor=SURFACE)
    plt.close(fig)


def gc_figure():
    real = load_real_windows(ROOT)
    real_counts, _ = window_zone_counts(sequences_to_rows(list(real["seq"])))
    real_gc = real_counts[:, 0:6].sum(axis=1) / 601
    pool_counts = np.load(PROCESSED / "candidate_pool_stride601_all.npz")["counts"]
    genome_gc = pool_counts[:, 0:6].sum(axis=1) / 601
    edges = np.linspace(0.2, 0.9, 71)
    centres = (edges[:-1] + edges[1:]) / 2
    real_density, _ = np.histogram(real_gc, bins=edges, density=True)
    genome_density, _ = np.histogram(genome_gc, bins=edges, density=True)
    quartile_edges = np.quantile(real_gc, [0.25, 0.5, 0.75])

    fig, ax = plt.subplots(figsize=(8, 4.6), facecolor=SURFACE)
    style_axes(ax)
    ax.plot(centres, genome_density, color=ORANGE, linewidth=2, label="Genome windows, more than 1,000 letters from any TSS")
    ax.plot(centres, real_density, color=BLUE, linewidth=2, label="Real promoters")
    for edge in quartile_edges:
        ax.axvline(edge, color=INK_SECONDARY, linestyle=":", linewidth=1)
    for left, right, name in zip([0.2, *quartile_edges], [*quartile_edges, 0.9], ["Q1", "Q2", "Q3", "Q4"]):
        ax.text((left + right) / 2, ax.get_ylim()[1] * 0.97, name, ha="center", va="top", fontsize=9, color=INK_SECONDARY)
    ax.set_xlabel("GC fraction of the 601-letter window", color=INK_SECONDARY)
    ax.set_ylabel("Density", color=INK_SECONDARY)
    ax.set_title("Genome windows are far less GC-rich than promoters", loc="left", color=INK, fontsize=12, fontweight="bold")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2, labelcolor=INK_SECONDARY)
    fig.tight_layout()
    fig.savefig(FIGURES / "gc_promoters_vs_genome.png", dpi=200, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)


def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    coverage_figure()
    gc_figure()
    print("wrote", sorted(p.name for p in FIGURES.glob("*.png")))


if __name__ == "__main__":
    main()
