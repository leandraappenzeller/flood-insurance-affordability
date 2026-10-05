"""test_sq3_group_means.py - 11c on synthetic inputs

COVERS    11c_SQ3_group_means.{assign_tercile, bin_counts, majority_group,
          mean_row, merge_bins, tercile_cuts}; core_io.load_sibling
PINS      -
FIXTURES  -
DATA      synthetic only
REGISTER  -

tests/test_sq3_group_means.py - behaviour of src/11c_SQ3_group_means.py on
synthetic inputs: the tercile cut and the county-clustered group mean, the
majority group with its "none" class, and the merging of thin poverty bins.
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
sys.path.insert(0, SRC)
import core_io  # noqa: E402

G = core_io.load_sibling("11c_SQ3_group_means.py", "_group_means_under_test")


def test_tercile_cut_and_cluster_mean(tmp_path) -> None:
    rng = np.random.default_rng(3)
    n = 600
    d = pd.DataFrame({"poverty": rng.uniform(0, 0.5, n),
                      "county": rng.integers(0, 40, n).astype(str),
                      "y": rng.normal(10, 3, n)})
    d.to_csv(tmp_path / "synthetic.csv", index=False)
    d = pd.read_csv(tmp_path / "synthetic.csv", dtype={"county": str})

    lo, hi = G.tercile_cuts(d["poverty"])
    terc = G.assign_tercile(d["poverty"], lo, hi)
    assert (terc[d["poverty"] <= lo] == "low").all()
    assert (terc[(d["poverty"] > lo) & (d["poverty"] <= hi)] == "middle").all()
    assert (terc[d["poverty"] > hi] == "high").all()
    assert abs(int((terc == "low").sum()) - n / 3) <= 1

    sub = d[terc.to_numpy() == "middle"]
    row = G.mean_row(sub, "y")
    # cluster-robust SE of a mean, by hand: G/(G-1) * sum_g (sum_i e_gi)^2 / N^2
    e = sub["y"] - sub["y"].mean()
    s = e.groupby(sub["county"]).sum()
    se = np.sqrt(len(s) / (len(s) - 1) * float((s ** 2).sum())) / len(sub)
    assert row["n"] == len(sub)
    assert np.isclose(row["mean"], sub["y"].mean())
    assert np.isclose(row["se"], se)
    assert np.isclose(row["ci_lo"], row["mean"] - 1.96 * se)
    assert np.isclose(row["ci_hi"], row["mean"] + 1.96 * se)


def test_majority_group_including_none() -> None:
    shares = pd.DataFrame({
        "white_nh_share": [0.60, 0.10, 0.10, 0.05, 0.00, 0.40, 0.50, np.nan],
        "black_nh_share": [0.20, 0.55, 0.10, 0.05, 0.00, 0.30, 0.20, np.nan],
        "hispanic_share": [0.10, 0.20, 0.70, 0.05, 0.05, 0.20, 0.20, np.nan],
        "asian_nh_share": [0.05, 0.10, 0.05, 0.80, 0.05, 0.05, 0.05, np.nan],
        "other_share":    [0.05, 0.05, 0.05, 0.05, 0.90, 0.05, 0.05, np.nan],
    })
    got = list(G.majority_group(shares))
    # other-majority, no majority, exactly one half and no population: none
    assert got == ["white_nh", "black_nh", "hispanic", "asian_nh",
                   "none", "none", "none", "none"]


def test_bins_below_min_n_merge_left_first_bin_right() -> None:
    parts = [np.full(50, 0.01),        # [0, 2): 50 -> into its right neighbour
             np.full(150, 0.03),       # [2, 4)
             np.full(150, 0.05),       # [4, 6)
             np.full(30, 0.07)]        # [6, 8): 30 -> into its left neighbour
    parts += [np.full(120, 0.02 * i + 0.01) for i in range(4, 20)]   # [8, 40)
    parts.append(np.full(10, 0.55))    # [40, inf): 10 -> into its left neighbour
    x = np.concatenate(parts)
    edges, merged = G.merge_bins(x)
    expect = [0.0, 0.04, 0.08] + [round(0.02 * i, 10) for i in range(5, 20)]
    assert np.allclose(edges[:-1], expect) and np.isinf(edges[-1])
    counts = G.bin_counts(x, edges)
    assert counts.min() >= 100 and counts.sum() == len(x)
    assert [(round(a, 4), round(b, 4)) for a, b in merged] == [
        (0.0, 0.04), (0.04, 0.08), (0.38, np.inf)]
