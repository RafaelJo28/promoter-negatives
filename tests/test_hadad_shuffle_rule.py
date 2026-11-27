import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import analysis_hadad_shuffle_rule as rule  # noqa: E402


def random_window(rng, length=601):
    return "".join(rng.choice("ACGT") for _ in range(length))


def shuffle_inside_chunks(window, chunk_numbers, rng):
    chunks = rule.aligned_chunks(window)
    for number in chunk_numbers:
        letters = list(chunks[number])
        rng.shuffle(letters)
        chunks[number] = "".join(letters)
    return "".join(chunks) + window[len(chunks) * rule.CHUNK_SIZE:]


def test_chunks_cover_the_window_from_the_start_and_leave_the_remainder_out():
    chunks = rule.aligned_chunks("A" * 601)
    assert len(chunks) == 25
    assert all(len(chunk) == 24 for chunk in chunks)


def test_chunks_shuffled_inside_are_classified_and_the_leftover_letter_is_kept():
    rng = random.Random(0)
    promoter = random_window(rng)
    negative = shuffle_inside_chunks(promoter, [2, 5, 9, 11, 14, 15, 20, 24], rng)
    description = rule.describe_pair(promoter, negative)
    assert description["kind"] == "letters_shuffled_inside_chunk"
    assert description["same_letter_counts"]
    assert description["leftover_letters"] == 1
    assert description["leftover_letters_equal"]


def test_letters_pooled_over_the_changed_chunks_are_classified_as_pooled():
    rng = random.Random(3)
    promoter = random_window(rng)
    chunks = rule.aligned_chunks(promoter)
    chosen = [1, 4, 8]
    pooled = list("".join(chunks[i] for i in chosen))
    rng.shuffle(pooled)
    for slot, number in enumerate(chosen):
        chunks[number] = "".join(pooled[slot * 24:(slot + 1) * 24])
    negative = "".join(chunks) + promoter[600:]
    assert rule.describe_pair(promoter, negative)["kind"] == "pooled_letters_only"


def test_swapping_two_chunks_is_classified_as_a_swap():
    rng = random.Random(1)
    promoter = random_window(rng)
    chunks = rule.aligned_chunks(promoter)
    chunks[3], chunks[10] = chunks[10], chunks[3]
    negative = "".join(chunks) + promoter[600:]
    assert rule.describe_pair(promoter, negative)["kind"] == "chunks_swapped"


def test_promoters_and_negatives_are_paired_on_id_whatever_the_row_order():
    import pandas as pd
    table = pd.DataFrame({"ID": ["a", "b", "b", "a"], "seq": ["aaa", "ccc", "cgc", "agg"], "True_label": [1, 1, 0, 0]})
    promoters, negatives = rule.pair_promoters_with_negatives_by_id(table)
    assert promoters == ["AAA", "CCC"]
    assert negatives == ["AGG", "CGC"]


def test_only_human_rows_are_kept(tmp_path):
    path = tmp_path / "file.csv"
    path.write_text("organism,seq,True_label\nhuman,ACGT,1\nmusculus,ACGT,1\nhuman,TTTT,0\n")
    assert rule.human_rows(path)["seq"].tolist() == ["ACGT", "TTTT"]
