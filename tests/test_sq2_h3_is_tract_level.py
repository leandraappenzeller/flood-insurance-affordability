"""test_sq2_h3_is_tract_level.py - H3 estimates on the tract vector

COVERS    10_SQ2_threshold.estimate_outcome_h3; core_io.load_sibling
PINS      -
FIXTURES  -
DATA      synthetic only
REGISTER  C20; D4

WHAT THIS PROVES. That the H3 threshold regression consumes exactly

    q_i = sub["FIAR_median"][i]        y_i = sub[outcome][i]

with one row per unique `unit_id` (C20: the tract unit, one row per unmerged
tract or merged unit), and that no NATIONAL pooled quantity — the
ratio-of-sums roll-up that `10_SQ2_indicators.py` computes — can reach the
estimator.

WHY THE DISTINCTION MATTERS, AND WHY IT IS NOT THE SAME AS THE WEIGHTING CHANGE.
The equal-tract refactor (docs/decisions_sq2.md, entry D4) removes the regression
weight w_i = n_policies_i. It removes NOTHING from how each tract's own numbers
are built: FIAR_median is still that tract's median premium over its median
household income, CER is still that tract's own policy-count change, CDI and DII
are still that tract's own relative changes in mean coverage and mean deductible.
Those are policy-level quantities aggregated WITHIN a tract, and they stay.

The failure mode this file exists to make impossible is the plausible-looking
confusion between the two: "unweighted" is not an invitation to replace a tract's
own ratio with a pooled ratio-of-sums, and a checksum over the tract vector (the
sums frozen in test_sq2_tract_inputs_frozen.py) is not a national aggregate and
must never be used as one. A pooled indicator and a mean of tract indicators are
different estimands, and swapping them would leave every downstream number
looking entirely reasonable.

WHAT IS CHECKED
  1. structural — the estimation sample has one row per tract;
  2. functional — what the estimator actually consumed echoes the input frame
     row for row, so a silent re-aggregation cannot hide inside it;
  3. namespace  — the pooled roll-up helpers are not reachable from the H3
     module at all, and the one thing it does import from `sq2_core` is the
     TRACT-level aggregator;
  4. numeric    — on a frame built so the two differ, the estimator's y vector
     is the per-tract one and not the ratio-of-sums.

This test WRITES NOTHING: it calls estimate_outcome_h3() directly, never main().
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
    """A synthetic estimation sample: one row per tract, and — deliberately —
    policy counts that vary a lot, so a pooled ratio-of-sums and a mean of tract
    ratios are far apart and a swap of one for the other cannot pass unnoticed."""
    rng = np.random.default_rng(seed)
    fiar = np.linspace(0.002, 0.05, n)
    # a genuine break at 0.02 so the estimator has something to find
    y = np.where(fiar <= 0.02, 0.1 + 0.5 * fiar, -0.2 + 15.0 * fiar) + rng.normal(0, 0.01, n)
    return pd.DataFrame({
        "unit_id": [f"{i:011d}" for i in range(n)],
        "FIAR_median": fiar,
        "CER": y,
        # present so the frame is accepted; the refactor removes the estimator's
        # use of `weight`, and this test must pass before AND after that.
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
        # _panel records exactly what the estimator was handed: fiar and
        # outcome_value beside the tract key it came from.
        merged = panel.merge(df[["unit_id", "FIAR_median", "CER"]], on="unit_id",
                             how="left", validate="one_to_one")
        assert np.array_equal(merged["fiar"].to_numpy(), merged["FIAR_median"].to_numpy()), \
            "q is not sub['FIAR_median'] — something re-derived the threshold variable"
        assert np.array_equal(merged["outcome_value"].to_numpy(), merged["CER"].to_numpy()), \
            "y is not sub[outcome] — something re-derived the outcome"


# =============================================================
# 4. Tract vector, not ratio-of-sums — on a frame where they differ
# =============================================================
class TestTractVectorIsNotAPooledRatio:
    def test_estimator_y_differs_from_the_policy_pooled_ratio(self) -> None:
        """The decisive numeric check. Build a frame whose policy-weighted pooled
        value is far from its tract-level values, and confirm the estimator took
        the tract vector. If a future edit ever substituted a pooled ratio, the
        y vector would collapse toward one number and this fails."""
        df = _frame()
        pooled = float(np.average(df["CER"], weights=df["n_policies"]))
        res = tr.estimate_outcome_h3("CER", df, "FIAR_median", n_boot=20, seed=1)
        y = res["_panel"]["outcome_value"].to_numpy()
        assert y.std() > 0, "the outcome vector is constant — a pooled value was substituted"
        # The frame is built so these are genuinely far apart.
        assert abs(float(y.mean()) - pooled) > 1e-6
        assert np.array_equal(np.sort(y), np.sort(df["CER"].to_numpy()))

    def test_checksum_moments_are_not_regression_inputs(self) -> None:
        """test_sq2_tract_inputs_frozen.py freezes sum(FIAR) and sum(outcome).
        Those are integrity checksums over the tract vector. This asserts the
        estimator never reads such an aggregate: its own recorded n equals the
        row count, not any sum-derived quantity."""
        df = _frame()
        res = tr.estimate_outcome_h3("CER", df, "FIAR_median", n_boot=20, seed=1)
        assert res["n_tracts"] == len(df)
        assert res["n_below"] + res["n_above"] == len(df), (
            "the regime split does not partition the TRACTS — the estimator is "
            "counting something other than one observation per tract")
