"""What exactly is Hadad et al.'s partial shuffle? Read it from their published negatives (docs/autonomous_decisions.md A68, step 0).

Usage (Phase 1 venv): python scripts/analysis_hadad_shuffle_rule.py --dir data/raw/hadad
Files (CC-BY-4.0, https://zenodo.org/records/18188117): test_tata_substitution.csv, test_non_tata_substitution.csv, and for the fragment files
test_tata_genome.csv, test_non_tata_genome.csv. Columns organism, seq, True_label (1 promoter, 0 negative). Only human rows are used.
Writes: data/processed/v2/hadad_shuffle_rule.json and prints it.

Each shuffled negative is paired with its promoter by the ID column (the two rows share an ID). The 601 letters are cut into 25 chunks of 24 letters
with one letter left over. For every pair the script reports which chunks differ, and how the differing chunks were changed:
  letters_shuffled_inside_chunk   each differing chunk has the same letter counts as the promoter's chunk at that position
  chunks_swapped                  the differing chunks are the promoter's differing chunks in another order
  pooled_letters_only             only the pooled letter counts of the differing chunks agree
  other                           none of the above
The fragment files are described by length, letters present and GC.
"""
import argparse
import json
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CHUNK_SIZE = 24
REGULAR_MAX_CHANGED_CHUNKS = 8


def aligned_chunks(sequence, chunk_size=CHUNK_SIZE):
    """Consecutive non-overlapping chunks from the start. Letters left over at the end are not part of any chunk."""
    n_chunks = len(sequence) // chunk_size
    return [sequence[i * chunk_size:(i + 1) * chunk_size] for i in range(n_chunks)]


def classify_changed_chunks(promoter_chunks, negative_chunks):
    """How the chunks that differ between a promoter and its negative were changed."""
    changed = [i for i, (p, n) in enumerate(zip(promoter_chunks, negative_chunks)) if p != n]
    if not changed:
        return "no_change", changed
    if all(Counter(promoter_chunks[i]) == Counter(negative_chunks[i]) for i in changed):
        return "letters_shuffled_inside_chunk", changed
    if sorted(promoter_chunks[i] for i in changed) == sorted(negative_chunks[i] for i in changed):
        return "chunks_swapped", changed
    pooled_promoter = Counter("".join(promoter_chunks[i] for i in changed))
    pooled_negative = Counter("".join(negative_chunks[i] for i in changed))
    if pooled_promoter == pooled_negative:
        return "pooled_letters_only", changed
    return "other", changed


def describe_pair(promoter, negative, chunk_size=CHUNK_SIZE):
    promoter_chunks = aligned_chunks(promoter, chunk_size)
    negative_chunks = aligned_chunks(negative, chunk_size)
    kind, changed = classify_changed_chunks(promoter_chunks, negative_chunks)
    n_chunks = len(promoter_chunks)
    leftover = len(promoter) - n_chunks * chunk_size
    identical_positions = sum(a == b for a, b in zip(promoter, negative))
    return {"kind": kind, "n_chunks": n_chunks, "n_changed_chunks": len(changed), "changed_chunk_numbers": changed,
            "leftover_letters": leftover, "leftover_letters_equal": promoter[n_chunks * chunk_size:] == negative[n_chunks * chunk_size:],
            "identical_position_share": identical_positions / len(promoter), "same_letter_counts": Counter(promoter) == Counter(negative)}


def human_rows(path):
    table = pd.read_csv(path)
    return table[table["organism"] == "human"]


def pair_promoters_with_negatives_by_id(table):
    """Promoter and negative sequences in the same order, matched on the ID column."""
    promoters = table[table["True_label"] == 1].set_index("ID")["seq"].str.upper()
    negatives = table[table["True_label"] == 0].set_index("ID")["seq"].str.upper()
    shared_ids = promoters.index.intersection(negatives.index)
    return promoters.loc[shared_ids].tolist(), negatives.loc[shared_ids].tolist()


def describe_shuffle_file(path):
    table = human_rows(path)
    promoters, negatives = pair_promoters_with_negatives_by_id(table)
    descriptions = [describe_pair(promoter, negative) for promoter, negative in zip(promoters, negatives) if len(promoter) == len(negative)]
    return summarize_descriptions(descriptions, len(promoters), len(negatives), Counter(len(p) for p in promoters))


def summarize_descriptions(descriptions, n_promoters, n_negatives, length_counts):
    frame = pd.DataFrame(descriptions)
    summary = {"n_promoters": n_promoters, "n_negatives": n_negatives,
               "promoter_lengths": {str(k): v for k, v in length_counts.most_common(5)}}
    if frame.empty:
        return summary
    summary["kind_counts"] = {k: int(v) for k, v in frame["kind"].value_counts().items()}
    regular = frame[frame["n_changed_chunks"] <= REGULAR_MAX_CHANGED_CHUNKS]
    summary["share_with_at_most_8_changed_chunks"] = len(regular) / len(frame)
    summary["kind_counts_among_those"] = {k: int(v) for k, v in regular["kind"].value_counts().items()}
    summary["leftover_letter_equal_share_among_those"] = float(regular["leftover_letters_equal"].mean())
    summary["mean_identical_position_share_among_those"] = float(regular["identical_position_share"].mean())
    summary["changed_chunks_per_negative"] = {str(k): int(v) for k, v in frame["n_changed_chunks"].value_counts().sort_index().items()}
    summary["chunks_per_window"] = {str(k): int(v) for k, v in frame["n_chunks"].value_counts().items()}
    summary["leftover_letters"] = {str(k): int(v) for k, v in frame["leftover_letters"].value_counts().items()}
    summary["leftover_letters_equal_share"] = float(frame["leftover_letters_equal"].mean())
    summary["mean_identical_position_share"] = float(frame["identical_position_share"].mean())
    summary["same_letter_counts_share"] = float(frame["same_letter_counts"].mean())
    chunk_hits = Counter(chunk for numbers in frame["changed_chunk_numbers"] for chunk in numbers)
    summary["times_each_chunk_changed"] = {str(k): chunk_hits[k] for k in sorted(chunk_hits)}
    return summary


def describe_fragment_file(path):
    table = human_rows(path)
    negatives = table.loc[table["True_label"] == 0, "seq"].tolist()
    letters = Counter("".join(negatives))
    total = sum(letters.values())
    gc = (letters["G"] + letters["C"] + letters["g"] + letters["c"]) / total
    return {"n_negatives": len(negatives), "lengths": {str(k): v for k, v in Counter(len(s) for s in negatives).most_common(5)},
            "letters_present": {k: v for k, v in sorted(letters.items())}, "gc": gc, "lowercase_share": sum(c.islower() for s in negatives for c in s) / total}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", required=True)
    args = parser.parse_args()
    folder = ROOT / args.dir
    result = {}
    for name in ("test_tata_substitution", "test_non_tata_substitution"):
        result[name] = describe_shuffle_file(folder / f"{name}.csv")
    for name in ("test_tata_genome", "test_non_tata_genome"):
        result[name] = describe_fragment_file(folder / f"{name}.csv")
    output_path = ROOT / "data" / "processed" / "v2" / "hadad_shuffle_rule.json"
    output_path.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
