"""Figures for the Recipe D construction section of the report (light surface, PNG).

Usage: python scripts/make_figures.py [coverage coverage2 gc radius matching pilot pilot2 pilot3 signalmap]   (default: all nine)
Reads:  data/processed/recipe_d_tier1_report.json, recipe_d_tier2_report.json, candidate_pool_stride601_all.npz,
        splits/human_split_v1.csv, hg38, docs/figures/data/radius_sweep.json, data/processed/check1_*.json,
        data/processed/v2/pilot_* (tiny CNN and PromoterCNN pilot results), data/processed/v2/signal_map_{C,D}.json (a missing result is left out)
Writes: docs/figures/recipe_d_coverage.png, recipe_d_coverage_tier2.png, gc_promoters_vs_genome.png, radius_coverage.png,
        matching_progression.png, pilot_auroc.png, pilot_auroc_slide.png, pilot_auroc_slide_plain.png, signal_map.png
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


def coverage_tier2_figure():
    """Tier 2 caliper only, with each minimum drawn over the bars it applies to (for the presentation)."""
    coverage = json.load(open(PROCESSED / "recipe_d_tier2_report.json"))["coverage"]
    groups = ["Q1\nlowest GC", "Q2", "Q3", "Q4\nhighest GC", "All promoters"]
    values = [100 * coverage[key] for key in ["Q1", "Q2", "Q3", "Q4", "overall"]]
    fig, ax = plt.subplots(figsize=(8, 4.6), facecolor=SURFACE)
    style_axes(ax)
    ax.set_ylim(0, 100)
    bars = ax.bar(range(5), values, 0.6, color=BLUE)
    label_bars(ax, bars, values, "{:.0f}%")
    ax.hlines(50, -0.4, 3.4, color=INK_SECONDARY, linestyle=":", linewidth=1.4)
    ax.text(2.5, 52, "50% needed in each quartile", ha="center", va="bottom", fontsize=9, color=INK_SECONDARY)
    ax.hlines(70, 3.6, 4.4, color=INK_SECONDARY, linestyle="--", linewidth=1.4)
    ax.text(4.0, 72, "70% needed overall", ha="center", va="bottom", fontsize=9, color=INK_SECONDARY)
    ax.set_xticks(range(5), groups)
    ax.set_ylabel("Promoters that found a lookalike (%)", color=INK_SECONDARY)
    ax.set_title("Attempt 1: 43% of promoters found a lookalike, 6% of the most GC-rich", loc="left", color=INK,
                 fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGURES / "recipe_d_coverage_tier2.png", dpi=200, facecolor=SURFACE, bbox_inches="tight")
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


def bar_positions(n_groups, n_series, width=0.38):
    x = np.arange(n_groups)
    offsets = (np.arange(n_series) - (n_series - 1) / 2) * (width + 0.02)
    return x, offsets, width


def label_bars(ax, bars, values, fmt):
    for bar, value in zip(bars, values):
        if value is None or np.isnan(value):
            continue
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.012 * ax.get_ylim()[1], fmt.format(value),
                ha="center", va="bottom", fontsize=8.5, color=INK, zorder=5,
                bbox={"facecolor": SURFACE, "edgecolor": "none", "pad": 1.0})


def grouped_bars(ax, categories, series, fmt):
    """series: list of (label, values, colour). A value of None or NaN leaves that bar out."""
    x, offsets, width = bar_positions(len(categories), len(series))
    for (label, values, colour), offset in zip(series, offsets):
        heights = [0 if v is None or np.isnan(v) else v for v in values]
        bars = ax.bar(x + offset, heights, width, color=colour, label=label)
        for bar, v in zip(bars, values):
            if v is None or np.isnan(v):
                bar.set_visible(False)
        label_bars(ax, bars, values, fmt)
    ax.set_xticks(x, categories)


def legend_below(ax):
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, labelcolor=INK_SECONDARY)


RIGHT_MARGIN = 1.3


def widen_right_for_labels(ax, n_groups):
    ax.set_xlim(-0.6, n_groups - 0.4 + RIGHT_MARGIN)


def reference_line(ax, y, text, style, n_groups):
    """A dashed or dotted line across the plot with its label in the blank margin to the right of the last bars."""
    ax.axhline(y, color=INK_SECONDARY, linestyle=style, linewidth=1)
    ax.text(n_groups - 0.42, y, text, ha="left", va="center", fontsize=8.5, color=INK_SECONDARY,
            bbox={"facecolor": SURFACE, "edgecolor": "none", "pad": 1.5})


def radius_figure():
    data = json.load(open(FIGURES / "data" / "radius_sweep.json"))
    rows = data["rows"]
    fig, ax = plt.subplots(figsize=(8, 4.6), facecolor=SURFACE)
    style_axes(ax)
    ax.set_ylim(0, 100)
    grouped_bars(ax, [r["label"] for r in rows],
                 [("All promoters", [r["overall"] for r in rows], BLUE),
                  ("Highest GC quartile", [r["top_gc_quartile"] for r in rows], ORANGE)], "{:.1f}%")
    widen_right_for_labels(ax, len(rows))
    reference_line(ax, data["floors"]["overall"], "Tier 2 minimum,\nall promoters 70%", "--", len(rows))
    reference_line(ax, data["floors"]["per_quartile"], "Tier 2 minimum,\neach quartile 50%", ":", len(rows))
    ax.set_ylabel("Promoters with a Recipe D partner (%)", color=INK_SECONDARY)
    ax.set_title("Lowering the TSS distance barely raises coverage", loc="left", color=INK, fontsize=12, fontweight="bold")
    legend_below(ax)
    fig.tight_layout()
    fig.savefig(FIGURES / "radius_coverage.png", dpi=200, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)


def check_value(name, key):
    check = json.load(open(PROCESSED / f"check1_{name}.json"))
    if key == "classifier":
        return check["classifier"]["auroc"]
    return check["trinucleotide_logistic_auroc"]["test"]


def matching_figure():
    versions = [("v1\nall promoters", "D_tier2"), ("v2a\nnearest on 96", "D_v2a_tier2"),
                ("v2\nbias-corrected", "D_v2_tier2"), ("Recipe C\n(same promoters)", "C_v2_covered")]
    fig, ax = plt.subplots(figsize=(8, 4.6), facecolor=SURFACE)
    style_axes(ax)
    ax.set_ylim(0, 1.0)
    grouped_bars(ax, [label for label, _ in versions],
                 [("Composition classifier (graded, tuned on)", [check_value(n, "classifier") for _, n in versions], BLUE),
                  ("Trinucleotide regression (not tuned)", [check_value(n, "trinucleotide") for _, n in versions], ORANGE)],
                 "{:.3f}")
    widen_right_for_labels(ax, len(versions))
    reference_line(ax, 0.5, "chance 0.50", ":", len(versions))
    reference_line(ax, 0.55, "Tier 2 limit 0.55", "--", len(versions))
    ax.set_ylabel("AUROC, real promoters against the negatives", color=INK_SECONDARY)
    ax.set_title("Matching removed the tuned signal, not the untuned one", loc="left", color=INK, fontsize=12, fontweight="bold")
    legend_below(ax)
    fig.tight_layout()
    fig.savefig(FIGURES / "matching_progression.png", dpi=200, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)


def pilot_value(relative_path):
    path = PROCESSED / "v2" / relative_path
    return json.load(open(path))["test_auroc"] if path.exists() else float("nan")


def pilot_figure(only_first=None, filename="pilot_auroc.png"):
    sets = [("Recipe C", "pilot_tiny_C/train_real.json", "pilot_promotercnn/C_seed101/result.json"),
            ("Recipe D v2", "pilot_tiny_D/train_real.json", "pilot_promotercnn/D_seed201/result.json"),
            ("D with v2a\npartners", "ablation/pilot_tiny_D_v2a/train_real.json", None),
            ("D with v1\npartners", "ablation/pilot_tiny_D_v1/train_real.json", None)]
    sets = sets[:only_first]
    tiny = [pilot_value(t) for _, t, _ in sets]
    full = [pilot_value(f) if f else float("nan") for _, _, f in sets]
    series = [("Tiny CNN, 24k parameters", tiny, BLUE)]
    if not all(np.isnan(full)):
        series.append(("Full-size CNN, 193k parameters", full, ORANGE))
    fig, ax = plt.subplots(figsize=(8, 4.6), facecolor=SURFACE)
    style_axes(ax)
    ax.set_ylim(0, 1.0)
    grouped_bars(ax, [label for label, _, _ in sets], series, "{:.2f}")
    widen_right_for_labels(ax, len(sets))
    reference_line(ax, 0.80, "AUROC gate 0.80", "--", len(sets))
    ax.set_ylabel("Test AUROC, real promoters against the negatives", color=INK_SECONDARY)
    ax.set_title("CPU pilot: Recipe D is far harder to learn than Recipe C", loc="left", color=INK, fontsize=12, fontweight="bold")
    legend_below(ax)
    fig.tight_layout()
    fig.savefig(FIGURES / filename, dpi=200, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)


def pilot_plain_figure():
    """The slide version of the pilot figure with no jargon, for readers who do not know the project."""
    sets = [("Recipe C\n(scrambled copies)", "pilot_tiny_C/train_real.json", "pilot_promotercnn/C_seed101/result.json"),
            ("Recipe D\n(natural DNA pieces)", "pilot_tiny_D/train_real.json", "pilot_promotercnn/D_seed201/result.json")]
    series = [("Small AI model", [pilot_value(t) for _, t, _ in sets], BLUE),
              ("Full-size AI model (8 times bigger)", [pilot_value(f) for _, _, f in sets], ORANGE)]
    fig, ax = plt.subplots(figsize=(8, 4.6), facecolor=SURFACE)
    style_axes(ax)
    ax.set_ylim(0, 1.0)
    grouped_bars(ax, [label for label, _, _ in sets], series, "{:.2f}")
    widen_right_for_labels(ax, len(sets))
    reference_line(ax, 0.80, "Score needed:\n0.80", "--", len(sets))
    ax.set_ylabel("Score at telling real promoters\nfrom the negatives (0.5 = guessing)", color=INK_SECONDARY)
    ax.set_title("Early test on our own computer: Recipe D is much harder to learn", loc="left", color=INK, fontsize=12,
                 fontweight="bold")
    legend_below(ax)
    fig.tight_layout()
    fig.savefig(FIGURES / "pilot_auroc_slide_plain.png", dpi=200, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)


def signal_map_figure():
    """Where along the window a promoter can be told from its negative, using only a 20-letter stretch (scripts/analysis_signal_map.py)."""
    maps = {name: PROCESSED / "v2" / f"signal_map_{name}.json" for name in ("D", "C")}
    if not all(path.exists() for path in maps.values()):
        return
    rows = {name: json.load(open(path))["rows"] for name, path in maps.items()}
    fig, ax = plt.subplots(figsize=(8.6, 4.6), facecolor=SURFACE)
    style_axes(ax)
    for name, colour, label in (("C", ORANGE, "Recipe C (scrambled copies)"), ("D", BLUE, "Recipe D (natural DNA pieces)")):
        x = [row["centre_relative_to_start_site"] for row in rows[name]]
        ax.plot(x, [row["test_k3"] for row in rows[name]], color=colour, linewidth=2, label=label)
    ax.plot([row["centre_relative_to_start_site"] for row in rows["D"]], [row["test_k1"] for row in rows["D"]], color=BLUE, linewidth=1.2,
            linestyle=":", label="Recipe D, letter counts only (what we matched)")
    ax.axhline(0.5, color=INK_SECONDARY, linewidth=0.8, linestyle="--")
    ax.axvline(0, color=INK_SECONDARY, linewidth=0.8)
    ax.text(4, 0.985, "start site", color=INK_SECONDARY, fontsize=9, va="top")
    ax.set_ylim(0.45, 1.0)
    ax.set_xlabel("Where the 20-letter stretch sits (letters from the start site)", color=INK_SECONDARY)
    ax.set_ylabel("Score at telling real from negative\n(0.5 = guessing)", color=INK_SECONDARY)
    ax.set_title("Real promoters stand out from Recipe D mainly near the start site", loc="left", color=INK, fontsize=12, fontweight="bold")
    legend_below(ax)
    fig.tight_layout()
    fig.savefig(FIGURES / "signal_map.png", dpi=200, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)


def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    figures = {"coverage": coverage_figure, "coverage2": coverage_tier2_figure, "gc": gc_figure, "radius": radius_figure, "matching": matching_figure,
               "pilot": pilot_figure, "pilot2": lambda: pilot_figure(2, "pilot_auroc_slide.png"), "pilot3": pilot_plain_figure, "signalmap": signal_map_figure}
    chosen = sys.argv[1:] or list(figures)
    for name in chosen:
        figures[name]()
    print("wrote", sorted(p.name for p in FIGURES.glob("*.png")))


if __name__ == "__main__":
    main()
