"""ISM -> TF-MoDISco -> Tomtom -> TATA position check for one trained mini model.

Usage (Phase 2 venv): python scripts/explain_run_pipeline.py --mode real
                      python scripts/explain_run_pipeline.py --mode null
Optional: --tata-only keeps only TATA promoters, --region LO HI restricts MoDISco to
positions LO..HI relative to the TSS, --tag adds a suffix to the output file names,
--window, --flank and --fdr change the MoDISco seqlet settings.
Saved ISM scores are reused when ism_<mode>.npz already exists.
Reads:  data/processed/explain_mini/sequences.npz, model_<mode>.pt,
        data/raw/jaspar/JASPAR2026_CORE_vertebrates_non-redundant_pfms_meme.txt
Writes: data/processed/explain_mini/ism_<mode>.npz, modisco_<mode>.h5, pipeline_<mode>.json
Explained promoters are held-out (test split): every TATA promoter plus a seeded random
sample of non-TATA promoters. The same promoters are used for the real and the null model.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "5")
os.environ.setdefault("NUMBA_NUM_THREADS", "5")

import numpy as np  # noqa: E402
import torch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from explain import ism_importance  # noqa: E402
from explain import motif_discovery as motifs  # noqa: E402
from explain.tiny_cnn import CROP, TSS_INDEX_IN_CROP, TinyPromoterCNN, centre_crop, one_hot  # noqa: E402

OUT = ROOT / "data" / "processed" / "explain_mini"
JASPAR = ROOT / "data" / "raw" / "jaspar" / "JASPAR2026_CORE_vertebrates_non-redundant_pfms_meme.txt"
SAMPLE_SEED = 11
N_NON_TATA = 400
BRUTE_FORCE_CHECKS = 2
TBP_Q_LIMIT = 0.1


def choose_promoters(data):
    in_test = data["positive_split"] == "test"
    tata = np.where(in_test & data["positive_is_tata"])[0]
    non_tata_pool = np.where(in_test & ~data["positive_is_tata"])[0]
    rng = np.random.default_rng(SAMPLE_SEED)
    non_tata = np.sort(rng.choice(non_tata_pool, size=N_NON_TATA, replace=False))
    return np.r_[tata, non_tata], len(tata)


def check_fast_ism_against_brute_force(model, sequences, hyp):
    importance = ism_importance.signed_mean_decrease(hyp, sequences)
    for row in range(BRUTE_FORCE_CHECKS):
        expected = ism_importance.brute_force_importance(model, sequences[row])
        worst = float(np.abs(importance[row] - expected).max())
        assert worst < 1e-3, f"fast ISM differs from brute force by {worst}"
    return float(np.abs(importance[:BRUTE_FORCE_CHECKS]).max())


def tbp_found(pattern_rows, tata_promoters_share_min=0.5):
    for row in pattern_rows:
        tbp = row["jaspar"]["best_tbp"]
        position = row["position"]
        low, high = motifs.TATA_RELATIVE_RANGE
        if (tbp and tbp["rank"] <= motifs.TOP_MATCHES and tbp["q"] <= TBP_Q_LIMIT
                and low <= position["median_relative_position"] <= high
                and position["fraction_from_tata_promoters"] >= tata_promoters_share_min):
            return row["pattern"]
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["real", "null"], required=True)
    parser.add_argument("--max-seqlets", type=int, default=20000)
    parser.add_argument("--tata-only", action="store_true")
    parser.add_argument("--region", type=int, nargs=2, metavar=("LO", "HI"), default=None)
    parser.add_argument("--tag", default="")
    parser.add_argument("--window", type=int, default=motifs.SLIDING_WINDOW)
    parser.add_argument("--flank", type=int, default=motifs.SEQLET_FLANK)
    parser.add_argument("--fdr", type=float, default=motifs.TARGET_SEQLET_FDR)
    args = parser.parse_args()
    torch.set_num_threads(5)

    data = np.load(OUT / "sequences.npz", allow_pickle=True)
    picked, n_tata = choose_promoters(data)
    sequences = data["positives"][picked]
    example_is_tata = np.arange(len(picked)) < n_tata

    model = TinyPromoterCNN()
    model.load_state_dict(torch.load(OUT / f"model_{args.mode}.pt"))
    model.eval()

    ism_path = OUT / f"ism_{args.mode}.npz"
    ism_seconds = 0.0
    if ism_path.exists():
        saved = np.load(ism_path)
        assert (saved["positive_index"] == picked).all(), "saved ISM was made for different promoters"
        hyp = saved["hyp"]
    else:
        started = time.time()
        hyp = ism_importance.hypothetical_contributions(model, sequences)
        ism_seconds = time.time() - started
        check_fast_ism_against_brute_force(model, sequences, hyp)
        np.savez_compressed(ism_path, hyp=hyp, positive_index=picked)
        print(f"ISM done: {len(picked)} promoters, {ism_seconds:.0f} s, fast path matches brute force", flush=True)

    keep = example_is_tata if args.tata_only else np.ones(len(picked), dtype=bool)
    region_lo, region_hi = (0, CROP)
    if args.region:
        region_lo, region_hi = TSS_INDEX_IN_CROP + args.region[0], TSS_INDEX_IN_CROP + args.region[1]
    sequences, hyp, example_is_tata = sequences[keep], hyp[keep], example_is_tata[keep]
    one_hot_nlc = one_hot(centre_crop(sequences)).permute(0, 2, 1).numpy()[:, region_lo:region_hi, :]
    hyp_nlc = np.ascontiguousarray(hyp.transpose(0, 2, 1)[:, region_lo:region_hi, :])
    one_hot_nlc = np.ascontiguousarray(one_hot_nlc)
    h5_path = OUT / f"modisco_{args.mode}{args.tag}.h5"
    started = time.time()
    n_pos, n_neg = motifs.run_modisco(one_hot_nlc, hyp_nlc, str(h5_path), max_seqlets=args.max_seqlets,
                                       sliding_window=args.window, flank=args.flank, fdr=args.fdr)
    print(f"MoDISco done: {n_pos} positive, {n_neg} negative patterns, {time.time() - started:.0f} s", flush=True)

    patterns = motifs.load_patterns(h5_path)
    rows = []
    if patterns:
        matches = motifs.match_patterns_to_jaspar(patterns, JASPAR)
        for pattern, match in zip(patterns, matches):
            rows.append({
                "pattern": pattern["name"],
                "n_seqlets": pattern["n_seqlets"],
                "jaspar": match,
                "position": motifs.position_summary(pattern, example_is_tata, region_lo),
            })
    summary = {
        "mode": args.mode,
        "n_promoters_explained": int(len(sequences)),
        "n_tata_promoters": int(example_is_tata.sum()),
        "region_relative_to_tss": args.region or [-TSS_INDEX_IN_CROP, CROP - TSS_INDEX_IN_CROP],
        "modisco_settings": {"sliding_window": args.window, "flank": args.flank, "target_seqlet_fdr": args.fdr},
        "crop_length": CROP,
        "ism_seconds": round(ism_seconds, 1),
        "positive_patterns": n_pos,
        "negative_patterns": n_neg,
        "tbp_pattern_found": tbp_found(rows),
        "patterns": rows,
    }
    (OUT / f"pipeline_{args.mode}{args.tag}.json").write_text(json.dumps(summary, indent=2))
    for row in rows:
        top = row["jaspar"]["top"][0]
        tbp = row["jaspar"]["best_tbp"]
        print(f"{row['pattern']:22s} n={row['n_seqlets']:5d} top={top['match']} q={top['q']:.3g} "
              f"TBP={tbp['match'] + ' rank ' + str(tbp['rank']) + ' q=' + format(tbp['q'], '.3g') if tbp else None} "
              f"median_pos={row['position']['median_relative_position']:.1f} "
              f"tata_share={row['position']['fraction_from_tata_promoters']:.2f}")
    print("TBP pattern found:", summary["tbp_pattern_found"])


if __name__ == "__main__":
    main()
