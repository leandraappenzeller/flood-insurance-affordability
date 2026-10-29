"""Tests for the tract FIAR calculation and the policy-weighted quantile.

FIAR (Flood Insurance Affordability Ratio) is a tract's mean SFH premium
(policyCost) divided by its median household income. The tests run a
local helper that mirrors 07_acs_nfip_match.py and takes the ratio from
sq1_core.compute_fiar_ratios, and they check
core_stats.weighted_quantiles. Every expected value is computed by hand
from the test inputs and documented inline, so it does not depend on the
code under test.

Notes
-----
Synthetic data, built with make_policy from conftest, except
TestFiarOnSample, which uses the nfip_sample and acs_sample fixtures and
is skipped when their files are absent.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import pytest
from conftest import make_policy

# Import the shipped FIAR and weighted-quantile code, not a local copy.
# Importing sq1_core runs nothing and writes nothing.
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import core_stats
import sq1_core as _core

# =============================================================
# HELPER: minimal FIAR computation
# =============================================================

def compute_fiar(df_nfip: pd.DataFrame, df_acs: pd.DataFrame,
                 year: int) -> pd.DataFrame:
    """Compute tract FIAR for one year with a minimal pipeline.

    The helper mirrors 07_acs_nfip_match.py: it keeps the policies in force
    during `year` under the standard FEMA in-force condition, aggregates
    them to tracts and joins ACS B19013 median household income.

    Parameters
    ----------
    df_nfip : pandas.DataFrame
        NFIP policies with the columns censusTract, policyCost,
        policyEffectiveDate and policyTerminationDate.
    df_acs : pandas.DataFrame
        ACS B19013 estimates with the columns fips11 and median_hh_income,
        already restricted to the year; the helper applies no year filter.
    year : int
        Analysis year (2023 or 2024).

    Returns
    -------
    pandas.DataFrame
        One row per tract with fips11, mean_premium, median_hh_income,
        fiar and n_policies.
    """
    yr_start = pd.Timestamp(f"{year}-01-01")
    yr_end   = pd.Timestamp(f"{year}-12-31")
    nfip_yr = df_nfip[
        (pd.to_datetime(df_nfip["policyEffectiveDate"])   <= yr_end) &
        (pd.to_datetime(df_nfip["policyTerminationDate"]) >= yr_start)
    ].copy()

    acs_yr = df_acs[["fips11", "median_hh_income"]].copy()

    tract_agg = (
        nfip_yr
        .groupby("censusTract")
        .agg(
            mean_premium=("policyCost", "mean"),
            n_policies=("policyCost", "count"),
        )
        .reset_index()
        .rename(columns={"censusTract": "fips11"})
    )

    merged = tract_agg.merge(acs_yr, on="fips11", how="left")
    # The ratio comes from sq1_core rather than a local division, so these
    # tests fail if the shipped FIAR formula changes. compute_fiar_ratios
    # needs a median_premium column; the helper builds only mean_premium, so
    # the tract mean stands in for both and only the mean-premium ratio
    # (FIAR_mean, the Choi definition) is read back.
    merged["median_premium"] = merged["mean_premium"]
    merged = _core.compute_fiar_ratios(merged)
    merged["fiar"] = merged[_core.FIAR_DEF_CHOI]
    merged["analysis_year"] = year
    return merged


def _nfip(*rows: dict[str, object]) -> pd.DataFrame:
    """Build a minimal NFIP DataFrame from policy dicts.

    Parameters
    ----------
    *rows : dict
        One policy per dict, e.g. from make_policy.

    Returns
    -------
    pandas.DataFrame
        One row per policy.
    """
    return pd.DataFrame(list(rows))


def _acs(fips: str, income: float, year: int = 2023) -> pd.DataFrame:
    """Build a one-row ACS B19013 DataFrame.

    Parameters
    ----------
    fips : str
        Tract FIPS code, stored as fips11.
    income : float
        Median household income.
    year : int, default 2023
        Analysis year.

    Returns
    -------
    pandas.DataFrame
        One row with fips11, median_hh_income and analysis_year.
    """
    return pd.DataFrame([{"fips11": fips, "median_hh_income": income, "analysis_year": year}])


# =============================================================
# TEST CLASS 1 — core formula correctness
# =============================================================

class TestFiarFormula:
    """Check the FIAR formula against hand-computed values.

    Tract 12086010200: policyCost [1200, 1800, 1500], mean 1500.0,
    median_hh_income 50,000, FIAR = 1500 / 50000 = 0.030. Tract
    12086020100: policyCost [2400], mean 2400.0, median_hh_income 80,000,
    FIAR = 2400 / 80000 = 0.030.
    """

    def test_fiar_value_tract_1(self) -> None:
        nfip = _nfip(
            make_policy(id="p1", censusTract="12086010200", policyCost=1_200.0),
            make_policy(id="p2", censusTract="12086010200", policyCost=1_800.0),
            make_policy(id="p3", censusTract="12086010200", policyCost=1_500.0),
        )
        acs = _acs("12086010200", 50_000.0)
        result = compute_fiar(nfip, acs, 2023)
        row = result[result["fips11"] == "12086010200"].iloc[0]
        assert row["mean_premium"] == pytest.approx(1_500.0)  # type: ignore[arg-type]
        assert row["fiar"] == pytest.approx(0.030, rel=1e-6)  # type: ignore[arg-type]

    def test_fiar_value_tract_2(self) -> None:
        nfip = _nfip(make_policy(id="p4", censusTract="12086020100", policyCost=2_400.0))
        acs  = _acs("12086020100", 80_000.0)
        result = compute_fiar(nfip, acs, 2023)
        row = result[result["fips11"] == "12086020100"].iloc[0]
        assert row["mean_premium"] == pytest.approx(2_400.0)  # type: ignore[arg-type]
        assert row["fiar"] == pytest.approx(0.030, rel=1e-6)  # type: ignore[arg-type]

    def test_fiar_positive_for_valid_inputs(self) -> None:
        nfip = _nfip(make_policy(censusTract="12086010200", policyCost=1_500.0))
        acs  = _acs("12086010200", 50_000.0)
        result = compute_fiar(nfip, acs, 2023)
        assert (result["fiar"].dropna() > 0).all()

    def test_n_policies_correct(self) -> None:
        nfip = _nfip(
            make_policy(id="p1", censusTract="12086010200", policyCost=1_200.0),
            make_policy(id="p2", censusTract="12086010200", policyCost=1_800.0),
            make_policy(id="p3", censusTract="12086010200", policyCost=1_500.0),
        )
        acs    = _acs("12086010200", 50_000.0)
        result = compute_fiar(nfip, acs, 2023)
        assert result.iloc[0]["n_policies"] == 3

    def test_output_columns_present(self) -> None:
        nfip = _nfip(make_policy(censusTract="12086010200", policyCost=1_500.0))
        acs  = _acs("12086010200", 50_000.0)
        result = compute_fiar(nfip, acs, 2023)
        for col in ["fips11", "mean_premium", "median_hh_income", "fiar", "n_policies"]:
            assert col in result.columns


# =============================================================
# TEST CLASS 2 — edge cases
# =============================================================

class TestFiarEdgeCases:
    """Check edge cases that could cause silent errors downstream.

    A wrong FIAR in these cases would pass unnoticed into the threshold
    regression.
    """

    def test_null_income_produces_null_fiar(self) -> None:
        """A suppressed ACS income (NaN) gives a NaN FIAR, not zero or inf.

        Such tracts are excluded from the Hansen regression but kept in the
        attrition report.
        """
        nfip = _nfip(make_policy(censusTract="99001010100", policyCost=1_000.0))
        acs  = pd.DataFrame([{
            "fips11": "99001010100", "median_hh_income": float("nan"), "analysis_year": 2023
        }])
        result = compute_fiar(nfip, acs, 2023)
        assert pd.isna(result.loc[0, "fiar"]), \
            "Null income must produce NaN FIAR, not zero or inf"

    def test_zero_income_produces_inf_or_nan(self) -> None:
        """Zero income must not silently produce a finite positive FIAR."""
        nfip = _nfip(make_policy(censusTract="99001010200", policyCost=1_000.0))
        acs  = pd.DataFrame([{
            "fips11": "99001010200", "median_hh_income": 0.0, "analysis_year": 2023
        }])
        result = compute_fiar(nfip, acs, 2023)
        val = result.loc[0, "fiar"]
        assert not (np.isfinite(float(val)) and float(val) > 0), \
            "Zero income must not produce a finite positive FIAR"  # type: ignore[arg-type]

    def test_single_policy_tract(self) -> None:
        """A single-policy tract's mean_premium equals its policyCost."""
        policy_cost = 900.0
        income      = 45_000.0
        nfip   = _nfip(make_policy(censusTract="99001010300", policyCost=policy_cost))
        acs    = _acs("99001010300", income)
        result = compute_fiar(nfip, acs, 2023)
        assert result.loc[0, "mean_premium"] == pytest.approx(policy_cost)  # type: ignore[arg-type]
        assert result.loc[0, "fiar"] == pytest.approx(policy_cost / income, rel=1e-6)  # type: ignore[arg-type]

    def test_tract_missing_from_acs_produces_null_fiar(self) -> None:
        """A tract without an ACS match, e.g. a territory, gets a NaN FIAR."""
        nfip = _nfip(make_policy(censusTract="72001000100", policyCost=800.0))
        acs  = _acs("12086010200", 50_000.0)
        result = compute_fiar(nfip, acs, 2023)
        assert pd.isna(result.loc[0, "median_hh_income"])
        assert pd.isna(result.loc[0, "fiar"])


# =============================================================
# TEST CLASS 3 — tract-level aggregation
# =============================================================

class TestFiarAggregation:
    """Verify groupby behaviour and year filtering."""

    def test_year_filter_isolates_correct_year(self) -> None:
        """2024-only policy must not enter the 2023 mean."""
        nfip = _nfip(
            make_policy(id="a", censusTract="12086010200", policyCost=1_000.0),
            make_policy(id="b", censusTract="12086010200", policyCost=9_000.0,
                        policyEffectiveDate=pd.Timestamp("2024-01-01"),
                        policyTerminationDate=pd.Timestamp("2024-12-31")),
        )
        acs    = _acs("12086010200", 50_000.0)
        result = compute_fiar(nfip, acs, 2023)
        assert result.loc[0, "mean_premium"] == pytest.approx(1_000.0)  # type: ignore[arg-type]

    def test_mean_premium_arithmetic(self) -> None:
        """The mean of [600, 900, 1500] is 1000.0."""
        nfip = _nfip(
            make_policy(id="x", censusTract="99001999900", policyCost=600.0),
            make_policy(id="y", censusTract="99001999900", policyCost=900.0),
            make_policy(id="z", censusTract="99001999900", policyCost=1_500.0),
        )
        acs    = _acs("99001999900", 40_000.0)
        result = compute_fiar(nfip, acs, 2023)
        assert result.loc[0, "mean_premium"] == pytest.approx(1_000.0)  # type: ignore[arg-type]
        assert result.loc[0, "fiar"] == pytest.approx(1_000.0 / 40_000.0, rel=1e-6)  # type: ignore[arg-type]

    def test_three_tracts_independent(self) -> None:
        """Three tracts must produce three independent FIAR values."""
        nfip = _nfip(
            make_policy(id="t1", censusTract="11001000100", policyCost=1_000.0),
            make_policy(id="t2", censusTract="11001000200", policyCost=2_000.0),
            make_policy(id="t3", censusTract="11001000300", policyCost=3_000.0),
        )
        acs = pd.concat([
            _acs("11001000100", 50_000.0),
            _acs("11001000200", 50_000.0),
            _acs("11001000300", 50_000.0),
        ], ignore_index=True)
        result = compute_fiar(nfip, acs, 2023)
        fiars = result.set_index("fips11")["fiar"]
        assert len(result) == 3
        assert fiars["11001000100"] == pytest.approx(1_000 / 50_000, rel=1e-6)  # type: ignore[arg-type]
        assert fiars["11001000200"] == pytest.approx(2_000 / 50_000, rel=1e-6)  # type: ignore[arg-type]
        assert fiars["11001000300"] == pytest.approx(3_000 / 50_000, rel=1e-6)  # type: ignore[arg-type]


# =============================================================
# TEST CLASS 4 — property-based tests on real test sample
# =============================================================

class TestFiarOnSample:
    """Check FIAR properties on the real test sample.

    The tests are skipped when the fixture files are absent.
    """

    def test_fiar_non_negative(self, nfip_sample: pd.DataFrame,  # type: ignore[misc]
                               acs_sample: dict[str, dict[int, pd.DataFrame]]) -> None:
        result = compute_fiar(nfip_sample, acs_sample["B19013"][2023], 2023)
        assert (result["fiar"].dropna() >= 0).all()

    def test_fiar_range_plausible(self, nfip_sample: pd.DataFrame,  # type: ignore[misc]
                                  acs_sample: dict[str, dict[int, pd.DataFrame]]) -> None:
        result = compute_fiar(nfip_sample, acs_sample["B19013"][2023], 2023)
        assert (result["fiar"].dropna() < 1.0).all()

    def test_fl_tracts_present(self, nfip_sample: pd.DataFrame,  # type: ignore[misc]
                               acs_sample: dict[str, dict[int, pd.DataFrame]]) -> None:
        result      = compute_fiar(nfip_sample, acs_sample["B19013"][2023], 2023)
        fl_tracts   = set(nfip_sample[nfip_sample["propertyState"] == "FL"]["censusTract"].dropna())
        result_tracts = set(result["fips11"])
        assert len(fl_tracts & result_tracts) > 0

    def test_n_policies_sums_to_sample_size(self, nfip_sample: pd.DataFrame,  # type: ignore[misc]
                                            acs_sample: dict[str, dict[int, pd.DataFrame]]) -> None:
        result = compute_fiar(nfip_sample, acs_sample["B19013"][2023], 2023)
        n_2023 = len(nfip_sample[
            (pd.to_datetime(nfip_sample["policyEffectiveDate"])   <= pd.Timestamp("2023-12-31")) &
            (pd.to_datetime(nfip_sample["policyTerminationDate"]) >= pd.Timestamp("2023-01-01"))
        ])
        assert result["n_policies"].sum() == n_2023


# =============================================================
# TEST CLASS 5 — policy-weighted percentile (vs. unweighted)
# =============================================================

def _policy_weighted_quantiles(
    fiar: np.ndarray[np.float64, np.dtype[np.float64]],
    weights: np.ndarray[np.float64, np.dtype[np.float64]],
    quantiles: list[float],
) -> list[float]:
    """Return weighted quantiles from the shipped implementation.

    The helper delegates to core_stats.weighted_quantiles instead of
    re-implementing it, so a change to the shipped algorithm fails these
    tests.

    Parameters
    ----------
    fiar : numpy.ndarray
        FIAR values, one per tract.
    weights : numpy.ndarray
        Weights aligned with `fiar`, e.g. policy counts.
    quantiles : list of float
        Quantile levels in percent.

    Returns
    -------
    list of float
        Quantile values in the requested order.
    """
    return core_stats.weighted_quantiles(fiar, weights, quantiles)


class TestWeightedPercentile:
    """Check that the P50 is policy-weighted.

    Tract A has FIAR 0.01 and 1 policy, tract B FIAR 0.05 and 99 policies.
    The unweighted median of [0.01, 0.05] is 0.03; the policy-weighted
    median puts 99% of the weight on 0.05, so P50 must lie at or very near
    0.05, not 0.03.
    """

    def test_weighted_p50_near_heavy_tract(self) -> None:
        fiar    = np.array([0.01, 0.05])
        weights = np.array([1.0, 99.0])
        p50 = _policy_weighted_quantiles(fiar, weights, [50])[0]
        # policy-weighted P50 must be much closer to 0.05 than to 0.03
        assert p50 > 0.04, f"Expected weighted P50 > 0.04, got {p50}"

    def test_equal_weights_equals_unweighted(self) -> None:
        """With equal weights, P50 should equal the simple median."""
        fiar    = np.array([0.01, 0.02, 0.03, 0.04, 0.05])
        weights = np.ones(5)
        p50  = _policy_weighted_quantiles(fiar, weights, [50])[0]
        assert p50 == pytest.approx(0.03, abs=0.005)  # type: ignore[arg-type]

    def test_higher_quantiles_ordered(self) -> None:
        """P50 <= P75 <= P90 <= P95 for any valid input."""
        rng     = np.random.default_rng(42)
        fiar    = rng.uniform(0.005, 0.10, 100)
        weights = rng.integers(1, 50, 100).astype(float)
        pcts = _policy_weighted_quantiles(fiar, weights, [50, 75, 90, 95])
        assert all(pcts[i] <= pcts[i + 1] for i in range(len(pcts) - 1))

    def test_nan_fiar_excluded_from_percentile(self) -> None:
        """Tracts with NaN FIAR must not influence the percentile."""
        fiar    = np.array([0.01, float("nan"), 0.05])
        weights = np.array([1.0,  1000.0,       1.0])
        # The NaN entry carries a large weight; once it is excluded, P50
        # lies between 0.01 and 0.05.
        p50 = _policy_weighted_quantiles(fiar, weights, [50])[0]
        assert np.isfinite(p50)
        assert 0.005 <= p50 <= 0.06
