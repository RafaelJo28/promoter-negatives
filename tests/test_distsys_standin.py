import numpy as np
import pandas as pd

from distsys.make_standin_arrays import build


def test_standin_arrays_pair_every_promoter_with_one_negative_and_keep_its_split(tmp_path):
    rng = np.random.default_rng(0)
    names = [f"P{i}" for i in range(60)]
    splits = ["train"] * 36 + ["val"] * 12 + ["test"] * 12
    seq = lambda: "".join(rng.choice(list("ACGT"), 601))  # noqa: E731
    pd.DataFrame({"epd_name": names, "split": splits}).to_csv(tmp_path / "split.csv", index=False)
    pd.DataFrame({"epd_name": names, "chrom": "chr1", "strand": "+", "tss0": 1, "repeat_frac": 0.1, "seq": [seq() for _ in names]}).to_csv(tmp_path / "pos.csv", index=False)
    pd.DataFrame({"neg_id": [f"N{n}" for n in names], "source_promoter": names, "split": splits, "seq": [seq().lower() for _ in names]}).to_csv(tmp_path / "neg.csv", index=False)
    counts = build(tmp_path / "pos.csv", tmp_path / "neg.csv", tmp_path / "split.csv", tmp_path / "a.npz", pairs=30, seed=1)
    arrays = np.load(tmp_path / "a.npz", allow_pickle=True)
    assert arrays["positives"].shape == (30, 601) and arrays["negatives"].shape == (30, 601)
    assert sum(counts.values()) == 30
    assert (arrays["positive_split"] == arrays["negative_split"]).all()
    assert arrays["positives"].max() <= 3
