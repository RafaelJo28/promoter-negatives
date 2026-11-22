"""TF-MoDISco, Tomtom and position analysis for the Phase 2 mini run (proposal Ch. V E, G).

Seqlet coordinates are positions in the 561-letter crop. The TSS sits at crop index 280,
so a TATA box about 30 letters upstream has a relative position near -30.
"""
import h5py
import modiscolite
import numpy as np
from memelite import tomtom
from memelite.io import read_meme

from explain.tiny_cnn import TSS_INDEX_IN_CROP

SLIDING_WINDOW = 21
SEQLET_FLANK = 10
TARGET_SEQLET_FDR = 0.05
TRIM_THRESHOLD = 0.3
TOP_MATCHES = 3
TATA_RELATIVE_RANGE = (-40.0, -20.0)


def run_modisco(one_hot_nlc, hyp_nlc, out_h5, max_seqlets=20000, n_leiden=50,
                sliding_window=SLIDING_WINDOW, flank=SEQLET_FLANK, fdr=TARGET_SEQLET_FDR):
    pos_patterns, neg_patterns = modiscolite.tfmodisco.TFMoDISco(
        one_hot=one_hot_nlc,
        hypothetical_contribs=hyp_nlc,
        max_seqlets_per_metacluster=max_seqlets,
        sliding_window_size=sliding_window,
        flank_size=flank,
        target_seqlet_fdr=fdr,
        n_leiden_runs=n_leiden,
        verbose=False,
    )
    modiscolite.io.save_hdf5(out_h5, pos_patterns, neg_patterns, one_hot_nlc.shape[1])
    return len(pos_patterns or []), len(neg_patterns or [])


def _pattern_order(name):
    return int(name.split("_")[-1])


def load_patterns(h5_path):
    patterns = []
    with h5py.File(h5_path, "r") as results:
        for group in ("pos_patterns", "neg_patterns"):
            if group not in results:
                continue
            for name in sorted(results[group].keys(), key=_pattern_order):
                node = results[group][name]
                ppm = node["sequence"][:]
                cwm = node["contrib_scores"][:]
                score = np.abs(cwm).sum(axis=1)
                kept = np.where(score >= score.max() * TRIM_THRESHOLD)[0]
                seqlets = node["seqlets"]
                patterns.append({
                    "name": f"{group}.{name}",
                    "ppm": ppm,
                    "core_lo": int(kept.min()),
                    "core_hi": int(kept.max()) + 1,
                    "n_seqlets": int(seqlets["n_seqlets"][0]),
                    "start": seqlets["start"][:],
                    "end": seqlets["end"][:],
                    "example_idx": seqlets["example_idx"][:],
                    "is_revcomp": seqlets["is_revcomp"][:].astype(bool),
                })
    return patterns


def benjamini_hochberg(sorted_p_values):
    n = len(sorted_p_values)
    q = sorted_p_values * n / np.arange(1, n + 1)
    return np.minimum.accumulate(q[::-1])[::-1].clip(max=1.0)


def match_patterns_to_jaspar(patterns, meme_path):
    """Per pattern: the top matches and the best-ranked TBP entry, with p and BH q-values."""
    database = read_meme(meme_path)
    names = [n.strip() for n in database.keys()]
    targets = list(database.values())
    queries = [p["ppm"][p["core_lo"]:p["core_hi"]].T for p in patterns]
    p_values, _, _, _, _, order = tomtom(queries, targets, n_nearest=len(targets))
    tbp_columns = [i for i, n in enumerate(names) if n.split()[-1].upper().startswith(("TBP", "TATA"))]
    matches = []
    for row in range(len(patterns)):
        ranked = order[row].astype(int)
        p_sorted = np.asarray(p_values[row], dtype=np.float64)
        q_sorted = benjamini_hochberg(p_sorted)
        top = [{"match": names[ranked[k]], "p": float(p_sorted[k]), "q": float(q_sorted[k])}
               for k in range(TOP_MATCHES)]
        tbp = None
        for k, column in enumerate(ranked):
            if column in tbp_columns:
                tbp = {"match": names[column], "rank": k + 1, "p": float(p_sorted[k]), "q": float(q_sorted[k])}
                break
        matches.append({"top": top, "best_tbp": tbp})
    return matches


def core_centres_relative_to_tss(pattern, region_start=0):
    """Crop-index centre of the trimmed motif core in every seqlet, minus the TSS index.

    region_start is the crop index where the analysed region begins (0 for the whole crop).
    """
    width = int(pattern["ppm"].shape[0])
    offset = (pattern["core_lo"] + pattern["core_hi"] - 1) / 2.0
    offsets = np.where(pattern["is_revcomp"], (width - 1) - offset, offset)
    return pattern["start"] + offsets + region_start - TSS_INDEX_IN_CROP


def position_summary(pattern, example_is_tata, region_start=0):
    relative = core_centres_relative_to_tss(pattern, region_start)
    in_tata_promoter = example_is_tata[pattern["example_idx"]]
    low, high = TATA_RELATIVE_RANGE
    in_range = (relative >= low) & (relative <= high)
    return {
        "n_seqlets": int(len(relative)),
        "fraction_from_tata_promoters": float(in_tata_promoter.mean()),
        "median_relative_position": float(np.median(relative)),
        "q25_q75_relative_position": [float(np.quantile(relative, 0.25)), float(np.quantile(relative, 0.75))],
        "fraction_within_tata_range": float(in_range.mean()),
        "histogram_10bp_bins_from_minus_300": np.histogram(relative, bins=np.arange(-300, 281, 10))[0].tolist(),
    }
