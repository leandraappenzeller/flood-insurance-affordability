"""Tests that the H3 threshold regression runs on the tract vector.

10_SQ2_threshold.estimate_outcome_h3 must consume q_i =
sub["FIAR_median"][i] and y_i = sub[outcome][i], one row per unit_id (an
unmerged tract or a merged unit), and no national ratio-of-sums of the
kind 10_SQ2_indicators.py computes. Dropping the n_policies regression
weight (docs/decisions_sq2.md) leaves each tract's own indicators intact,
and a pooled indicator is a different estimand that would still look
plausible downstream. The tests check one row per tract, that q and y
echo the input columns row for row, and that y is not a pooled value.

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
    """Build a synthetic estimation sample with one row per tract.

    Policy counts vary widely, so a pooled ratio-of-sums and a mean of
    tract values lie far apart and a swap of one for the other shows.

    Parameters
    ----------
    n : int, default 400
        Number of tracts.
    seed : int, default 7
        Seed of the random generator.

    Returns
    -------
    pandas.DataFrame
        Columns unit_id, FIAR_median, CER, n_policies, weight and cluster.
    """
    rng = np.random.default_rng(seed)
    fiar = np.linspace(0.002, 0.05, n)
    # A break at 0.02 gives the estimator something to find.
    y = np.where(fiar <= 0.02, 0.1 + 0.5 * fiar, -0.2 + 15.0 * fiar) + rng.normal(0, 0.01, n)
    return pd.DataFrame({
        "unit_id": [f"{i:011d}" for i in range(n)],
        "FIAR_median": fiar,
        "CER": y,
        # Present so that the frame is accepted; the estimator does not
        # depend on `weight`.
        "n_policies": rng.integers(10, 5000, n).astype(float),
        "weight": rng.integers(10, 5000, n).astype(float),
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


# =============================================================
# 2. The estimator consumes the tract vector verbatim
# =============================================================
class TestRegressionVectorsAreTheTractColumns:
    def test_q_and_y_echo_the_input_columns_row_for_row(self) -> None:
        df = _frame()
        res = tr.estimate_outcome_h3("CER", df, "FIAR_median", n_boot=20, seed=1)
        panel = res["_panel"]
        # _panel records what the estimator was handed: fiar and
        # outcome_value beside their tract key.
        merged = panel.merge(df[["unit_id", "FIAR_median", "CER"]], on="unit_id",
                             how="left", validate="one_to_one")
        assert np.array_equal(merged["fiar"].to_numpy(), merged["FIAR_median"].to_numpy()), \
            "q is not sub['FIAR_median'] — something re-derived the threshold variable"
        assert np.array_equal(merged["outcome_value"].to_numpy(), merged["CER"].to_numpy()), \
            "y is not sub[outcome] — something re-derived the outcome"


# =============================================================
# 3. Tract vector, not ratio-of-sums
# =============================================================
class TestTractVectorIsNotAPooledRatio:
    def test_estimator_y_differs_from_the_policy_pooled_ratio(self) -> None:
        """Check that y is the tract vector, not a pooled value.

        On this frame the two differ; a substituted pooled ratio would
        collapse y toward one number.
        """
        df = _frame()
        pooled = float(np.average(df["CER"], weights=df["n_policies"]))
        res = tr.estimate_outcome_h3("CER", df, "FIAR_median", n_boot=20, seed=1)
        y = res["_panel"]["outcome_value"].to_numpy()
        assert y.std() > 0, "the outcome vector is constant — a pooled value was substituted"
        # _frame builds these far apart.
        assert abs(float(y.mean()) - pooled) > 1e-6
        assert np.array_equal(np.sort(y), np.sort(df["CER"].to_numpy()))

    def test_checksum_moments_are_not_regression_inputs(self) -> None:
        """Check that the recorded n is the row count, not a sum-derived value.

        test_sq2_tract_inputs_frozen.py freezes sum(FIAR) and sum(outcome)
        as integrity checksums; the estimator must not read such an
        aggregate.
        """
        df = _frame()
        res = tr.estimate_outcome_h3("CER", df, "FIAR_median", n_boot=20, seed=1)
        assert res["n_tracts"] == len(df)
        assert res["n_below"] + res["n_above"] == len(df), (
            "the regime split does not partition the TRACTS — the estimator is "
            "counting something other than one observation per tract")
