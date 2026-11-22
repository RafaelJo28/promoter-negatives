"""Did the mini model learn anything at the TATA position? Direct checks that skip MoDISco.

Usage (Phase 2 venv): python scripts/explain_tata_diagnostic.py --mode real
Reads:  data/processed/explain_mini/sequences.npz, model_<mode>.pt, ism_<mode>.npz
Writes: data/processed/explain_mini/tata_diagnostic_<mode>.json
Check 1: mean ISM importance by position, TATA promoters vs non-TATA promoters.
Check 2: ISM importance on the letters of a TATAWAW match at -50..-15, vs the rest of that region.
Check 3: insertion test. Write TATAAA at -30 (crop index 250..255) into held-out non-TATA
         promoters and measure the logit change, against the same for random hexamers.
"""
import argparse
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "3")

import numpy as np  # noqa: E402
import torch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from explain import ism_importance  # noqa: E402
from explain.tiny_cnn import TSS_INDEX_IN_CROP, TinyPromoterCNN, centre_crop, predict_logits  # noqa: E402

OUT = ROOT / "data" / "processed" / "explain_mini"
INSERT_START = TSS_INDEX_IN_CROP - 30
REGION = (TSS_INDEX_IN_CROP - 50, TSS_INDEX_IN_CROP - 15)
N_RANDOM_HEXAMERS = 50
A, C, G, T = 0, 1, 2, 3


def mean_profile(importance, bin_width=10, lo=-100, hi=30):
    edges = np.arange(lo, hi + 1, bin_width)
    rel = np.arange(importance.shape[1]) - TSS_INDEX_IN_CROP
    return {f"{a}..{b}": round(float(importance[:, (rel >= a) & (rel < b)].mean()), 5)
            for a, b in zip(edges[:-1], edges[1:])}


def tataWAW_start(crop_row):
    """First start in REGION where the crop reads TATA[AT]A[AT]; None if absent."""
    for start in range(REGION[0], REGION[1] - 6):
        s = crop_row[start:start + 7]
        if s[0] == T and s[1] == A and s[2] == T and s[3] == A and s[4] in (A, T) and s[5] == A and s[6] in (A, T):
            return start
    return None


def tata_match_importance(importance, crops):
    on_match, off_match, matched = [], [], 0
    for row, crop in zip(importance, crops):
        start = tataWAW_start(crop)
        if start is None:
            continue
        matched += 1
        on_match.append(row[start:start + 7].mean())
        region = np.r_[row[REGION[0]:start], row[start + 7:REGION[1]]]
        off_match.append(region.mean())
    return {"promoters_with_match": matched, "mean_importance_on_match": round(float(np.mean(on_match)), 5),
            "mean_importance_rest_of_region": round(float(np.mean(off_match)), 5)}


def insertion_effect(model, base_indices, hexamer):
    window_start = 20 + INSERT_START
    edited = base_indices.copy()
    edited[:, window_start:window_start + 6] = np.array(hexamer, dtype=np.uint8)
    return predict_logits(model, edited) - predict_logits(model, base_indices)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["real", "null"], required=True)
    args = parser.parse_args()
    torch.set_num_threads(3)

    data = np.load(OUT / "sequences.npz", allow_pickle=True)
    ism = np.load(OUT / f"ism_{args.mode}.npz")
    picked = ism["positive_index"]
    sequences = data["positives"][picked]
    is_tata = data["positive_is_tata"][picked]
    importance = ism_importance.signed_mean_decrease(ism["hyp"], sequences)
    crops = centre_crop(sequences)

    model = TinyPromoterCNN()
    model.load_state_dict(torch.load(OUT / f"model_{args.mode}.pt"))
    model.eval()

    rng = np.random.default_rng(5)
    non_tata_test = np.where((data["positive_split"] == "test") & ~data["positive_is_tata"])[0][:1000]
    base = data["positives"][non_tata_test]
    tata_effect = insertion_effect(model, base, [T, A, T, A, A, A])
    random_effects = [insertion_effect(model, base, rng.integers(0, 4, size=6)).mean() for _ in range(N_RANDOM_HEXAMERS)]

    result = {
        "mode": args.mode,
        "profile_tata_promoters": mean_profile(importance[is_tata]),
        "profile_non_tata_promoters": mean_profile(importance[~is_tata]),
        "tata_match_importance_tata_promoters": tata_match_importance(importance[is_tata], crops[is_tata]),
        "insertion_test": {
            "n_promoters": int(len(base)),
            "mean_logit_change_TATAAA_at_minus30": round(float(tata_effect.mean()), 4),
            "random_hexamer_mean_logit_change": round(float(np.mean(random_effects)), 4),
            "random_hexamer_sd_across_hexamers": round(float(np.std(random_effects)), 4),
            "tata_z_vs_random_hexamers": round(float((tata_effect.mean() - np.mean(random_effects)) / np.std(random_effects)), 2),
        },
    }
    (OUT / f"tata_diagnostic_{args.mode}.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
