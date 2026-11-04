"""Tests that the H3 threshold regression runs on the tract vector.

10_SQ2_threshold.estimate_outcome_h3 must consume q_i =
sub["FIAR_median"][i] and y_i = sub[outcome][i], one row per unit_id (an
unmerged tract or a merged unit), and no national ratio-of-sums of the
kind 10_SQ2_indicators.py computes. The regression is unweighted
(docs/decisions_sq2.md, D4), so each tract's own indicators enter as they
are, and a pooled indicator is a different estimand that would still look
plausible downstream. The tests check one row per tract, that the regime
split partitions those rows, and that q and y echo the input columns row
for row, which rules out a pooled value.

Notes
-----
Synthetic data only. The tests call estimate_outcome_h3 directly, never
main(), and write nothing.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import core_io  # noqa: E402

tr = core_io.load_sibling("10_SQ2_threshold.py", "_threshold_for_tract_level_test")


def _frame(n: int = 400, seed: int = 7) -> pd.DataFrame:
    """Build a synthetic estimation sample with one row per tract."""
    rng = np.random.default_rng(seed)
    fiar = np.linspace(0.002, 0.05, n)
    # A break at 0.02 gives the estimator something to find.
    y = np.where(fiar <= 0.02, 0.1 + 0.5 * fiar, -0.2 + 15.0 * fiar) + rng.normal(0, 0.01, n)
    return pd.DataFrame({
        "unit_id": [f"{i:011d}" for i in range(n)],
        "FIAR_median": fiar,
        "CER": y,
        "cluster": [f"c{i % 40:03d}" for i in range(n)],
    })


# =============================================================
# 1. One row per tract
# =============================================================
class TestOneRowPerTract:
    def test_synthetic_sample_is_one_row_per_tract(self) -> None:
        df = _frame()
        res = tr.estimate_outcome_h3("CER", df, "FIAR_median", n_boot=20, seed=1)
        assert res["estimation_ok"], res.get("estimation_error")
        panel = res["_panel"]
        assert len(panel) == len(df)
        assert panel["unit_id"].nunique() == len(panel), "the estimator saw a duplicated unit"

    def test_the_regime_split_partitions_the_rows(self) -> None:
        """Check that the recorded n and the two regimes count the rows."""
        df = _frame()
        res = tr.estimate_outcome_h3("CER", df, "FIAR_median", n_boot=20, seed=1)
        assert res["n_tracts"] == len(df)
        assert res["n_below"] + res["n_above"] == len(df), (
            "the regime split does not partition the tracts; the estimator is "
            "counting something other than one observation per tract")


# =============================================================
# 2. The estimator consumes the tract vector verbatim
# =============================================================
class TestRegressionVectorsAreTheTractColumns:
    def test_q_and_y_echo_the_input_columns_row_for_row(self) -> None:
        df = _frame()
        res = tr.estimate_outcome_h3("CER", df, "FIAR_median", n_boot=20, seed=1)
        panel = res["_panel"]
        # _panel records what the estimator was handed: q (here FIAR) and
        # outcome_value beside their tract key.
        merged = panel.merge(df[["unit_id", "FIAR_median", "CER"]], on="unit_id",
                             how="left", validate="one_to_one")
        assert np.array_equal(merged["q"].to_numpy(), merged["FIAR_median"].to_numpy()), \
            "q is not sub['FIAR_median'] — something re-derived the threshold variable"
        assert np.array_equal(merged["outcome_value"].to_numpy(), merged["CER"].to_numpy()), \
            "y is not sub[outcome] — something re-derived the outcome"
