"""
tests/test_sq2_h3_is_tract_level.py — H3 estimates on the TRACT VECTOR, nothing else
====================================================================================
WHAT THIS PROVES. That the H3 threshold regression consumes exactly

    q_i = sub["FIAR_median"][i]        y_i = sub[outcome][i]

with one row per unique `fips11`, and that no NATIONAL pooled quantity — the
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

import inspect
import os
import sys

import numpy as np
import pandas as pd
import pytest

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import core_io  # noqa: E402

tr = core_io.load_sibling("10_SQ2_threshold.py", "_threshold_for_tract_level_test")

# The pooled roll-up vocabulary of 10_SQ2_indicators.py / sq2_core.py. None of it
# may be reachable from the H3 estimator.
_POOLED_HELPERS = ("aggregate_indicators", "ratio_of_sums_indicators", "rollup_geo",
                   "rollup_cache", "national_indicators")


def _frame(n: int = 400, seed: int = 7) -> pd.DataFrame:
    """A synthetic estimation sample: one row per tract, and — deliberately —
    policy counts that vary a lot, so a pooled ratio-of-sums and a mean of tract
    ratios are far apart and a swap of one for the other cannot pass unnoticed."""
    rng = np.random.default_rng(seed)
    fiar = np.linspace(0.002, 0.05, n)
    # a genuine break at 0.02 so the estimator has something to find
    y = np.where(fiar <= 0.02, 0.1 + 0.5 * fiar, -0.2 + 15.0 * fiar) + rng.normal(0, 0.01, n)
    return pd.DataFrame({
        "fips11": [f"{i:011d}" for i in range(n)],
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
        assert panel["fips11"].nunique() == len(panel), "the estimator saw a duplicated tract"

    def test_a_duplicated_tract_would_be_visible(self) -> None:
        # Guards the guard: if fips11 were ever silently duplicated (a bad join),
        # the uniqueness assertion above must be able to fail.
        df = pd.concat([_frame(50), _frame(50)], ignore_index=True)
        assert df["fips11"].nunique() != len(df)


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
        merged = panel.merge(df[["fips11", "FIAR_median", "CER"]], on="fips11",
                             how="left", validate="one_to_one")
        assert np.array_equal(merged["fiar"].to_numpy(), merged["FIAR_median"].to_numpy()), \
            "q is not sub['FIAR_median'] — something re-derived the threshold variable"
        assert np.array_equal(merged["outcome_value"].to_numpy(), merged["CER"].to_numpy()), \
            "y is not sub[outcome] — something re-derived the outcome"

    def test_source_reads_the_named_columns_and_nothing_else(self) -> None:
        # Belt and braces: the functional check above would also pass if the
        # estimator recomputed a value that happened to coincide. The source must
        # simply read the two columns.
        # every part of the decomposed estimator (CL-1 B4), not just its entry
        src = "\n".join(inspect.getsource(f) for f in tr._CELL_ESTIMATOR_PARTS)
        assert "sub[outcome]" in src, "the outcome vector is no longer read as sub[outcome]"
        assert "sub[q_col]" in src, "the threshold vector is no longer read as sub[q_col]"


# =============================================================
# 3. The pooled roll-up is not reachable from the H3 module
# =============================================================
class TestNoPooledAggregateReachesH3:
    @pytest.mark.parametrize("helper", _POOLED_HELPERS)
    def test_helper_absent_from_the_module_namespace(self, helper: str) -> None:
        assert not hasattr(tr, helper), (
            f"10_SQ2_threshold exposes {helper}() — the national ratio-of-sums "
            "roll-up must not be reachable from the tract-level H3 estimator.")

    @pytest.mark.parametrize("helper", _POOLED_HELPERS)
    def test_helper_not_called_anywhere_in_the_estimation_path(self, helper: str) -> None:
        path = os.path.join(_SRC, "10_SQ2_threshold.py")
        with open(path, encoding="utf-8") as fh:
            body = fh.read()
        assert f"{helper}(" not in body, f"{helper}() is called in 10_SQ2_threshold.py"

    def test_only_the_tract_level_aggregator_is_imported_from_sq2_core(self) -> None:
        """`aggregate_outcome_year` builds each TRACT's mean coverage / mean
        deductible from its own policies — the within-tract aggregation that the
        refactor keeps. It is the only thing H3 may take from sq2_core; the
        pooled roll-up lives in the same module and must stay unimported.

        TWO NAMES ARE PERMITTED, and both are the same tract-level aggregation.
        `aggregate_outcome_year_ct_harmonised` (2026-08-10) wraps
        `aggregate_outcome_year` and renames Connecticut's legacy tract GEOIDs to
        the planning-region GEOIDs 07_acs_nfip_match.py puts on the FIAR panel.
        It aggregates nothing extra: it is a value substitution on the key
        column, asserted injective, so the WITHIN-TRACT property this class
        exists to protect is untouched by it.

        The assertion is a SUBSET check against that permitted pair rather than
        an equality against one literal line, so a future legitimate entry point
        does not require editing a string here — but importing anything else,
        and the pooled roll-up above all, still fails."""
        path = os.path.join(_SRC, "10_SQ2_threshold.py")
        with open(path, encoding="utf-8") as fh:
            imports = [ln.strip() for ln in fh if ln.startswith("from sq2_core import")]
        permitted = {"aggregate_outcome_year", "aggregate_outcome_year_ct_harmonised"}
        imported: set[str] = set()
        for line in imports:
            imported |= {n.strip() for n in
                         line.removeprefix("from sq2_core import").split(",")}
        assert imported, "10_SQ2_threshold no longer imports the tract aggregator at all"
        assert imported <= permitted, (
            f"10_SQ2_threshold imports {sorted(imported - permitted)} from sq2_core; "
            f"only the tract-level aggregator may be taken from there.")
        assert not (imported & set(_POOLED_HELPERS)), (
            "a pooled roll-up helper is imported into the tract-level H3 estimator")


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
