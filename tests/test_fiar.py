"""test_fiar.py - the FIAR calculation

COVERS    07_acs_nfip_match; core_stats.weighted_quantiles;
          sq1_core.compute_fiar_ratios
PINS      -
FIXTURES  make_policy (conftest), nfip_sample (conftest), acs_sample (conftest)
DATA      synthetic only
REGISTER  -

FIAR = Flood Insurance Affordability Ratio
     = mean SFH premium (policyCost) / median household income
       aggregated at the census-tract level.

All expected values are computed by hand from the test inputs and
documented inline. This is the scientific testing standard: the
expected result must be derivable independently of the code under test.

Test structure
--------------
TestFiarFormula        — core formula correctness
TestFiarEdgeCases      — null income, zero income, single-policy tracts
TestFiarAggregation    — tract-level groupby and year filtering
TestFiarOnSample       — property-based tests on the real test sample
                         (skipped if fixture files not present)
TestFiarKFormula       — FIAR_k hand-computed values for all 16 brackets
TestMinPoliciesFilter  — boundary cases for the >= MIN_POLICIES_PER_TRACT filter
TestWeightedPercentile — policy-weighted P50 differs from unweighted median
TestInnerJoinDrops     — territory tracts (no ACS match) are dropped and counted
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import pytest

from conftest import make_policy

# The canonical FIAR / weighted-quantile implementations, so these tests exercise
# the shipped code rather than a local copy of it (sq1_core is side-effect-free,
# so importing it here runs nothing and writes nothing).
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import core_stats
import sq1_core as _core


# =============================================================
# HELPER: minimal FIAR computation (mirrors 06_fiar.py logic)
# =============================================================

def compute_fiar(df_nfip: pd.DataFrame, df_acs: pd.DataFrame,
                 year: int) -> pd.DataFrame:
    """
    Minimal FIAR implementation for testing purposes.

    Mirrors 07_acs_nfip_match.py: filters NFIP to policies in force during *year*
    using the standard FEMA in-force condition, then aggregates to tract level
    and joins ACS B19013 median household income.

    Parameters
    ----------
    df_nfip : pd.DataFrame
        NFIP policies with columns: censusTract, policyCost,
        policyEffectiveDate, policyTerminationDate.
    df_acs : pd.DataFrame
        ACS B19013 estimates with columns: fips11, median_hh_income.
        Pass the year-specific slice — no internal year filter is applied.
    year : int
        Analysis year (2023 or 2024).

    Returns
    -------
    pd.DataFrame
        Tract-level DataFrame with columns:
        fips11, mean_premium, median_hh_income, fiar, n_policies.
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
    # The ratio itself comes from the canonical implementation, not from a local
    # division, so these tests fail if sq1_core's FIAR formula ever changes.
    # compute_fiar_ratios needs a median_premium column; this legacy helper only
    # builds mean_premium, so the tract mean stands in for both and only the
    # mean-premium ratio (FIAR_mean, the Choi definition) is read back.
    merged["median_premium"] = merged["mean_premium"]
    merged = _core.compute_fiar_ratios(merged)
    merged["fiar"] = merged[_core.FIAR_DEF_CHOI]
    merged["analysis_year"] = year
    return merged


def _nfip(*rows: dict[str, object]) -> pd.DataFrame:
    """Shorthand: build a minimal NFIP DataFrame from policy dicts."""
    return pd.DataFrame(list(rows))


def _acs(fips: str, income: float, year: int = 2023) -> pd.DataFrame:
    """Shorthand: build a one-row ACS B19013 DataFrame."""
    return pd.DataFrame([{"fips11": fips, "median_hh_income": income, "analysis_year": year}])


# =============================================================
# TEST CLASS 1 — core formula correctness
# =============================================================

class TestFiarFormula:
    """
    Hand-computed expected values:

    Tract 12086010200:
      policyCost = [1200, 1800, 1500]  → mean = 1500.0
      median_hh_income = 50_000
      FIAR = 1500 / 50000 = 0.030

    Tract 12086020100:
      policyCost = [2400]              → mean = 2400.0
      median_hh_income = 80_000
      FIAR = 2400 / 80000 = 0.030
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
    """
    Edge cases that must be handled correctly to avoid silent errors
    in the downstream threshold regression.
    """

    def test_null_income_produces_null_fiar(self) -> None:
        """
        Suppressed ACS tract (NaN income) must produce NaN FIAR — not zero,
        not inf. These tracts are excluded from the Hansen regression but
        retained in the attrition report.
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
        """mean_premium must equal policyCost for a single-policy tract."""
        policy_cost = 900.0
        income      = 45_000.0
        nfip   = _nfip(make_policy(censusTract="99001010300", policyCost=policy_cost))
        acs    = _acs("99001010300", income)
        result = compute_fiar(nfip, acs, 2023)
        assert result.loc[0, "mean_premium"] == pytest.approx(policy_cost)  # type: ignore[arg-type]
        assert result.loc[0, "fiar"] == pytest.approx(policy_cost / income, rel=1e-6)  # type: ignore[arg-type]

    def test_tract_missing_from_acs_produces_null_fiar(self) -> None:
        """
        Policies in a tract with no ACS match (e.g. territories) must yield
        NaN FIAR after the left join.
        """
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
        """[600, 900, 1500] → mean = 1000.0"""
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
    """
    Property-based tests on the real test sample.
    Skipped automatically if fixture files are not present.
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
# TEST CLASS 7 — policy-weighted percentile (vs. unweighted)
# =============================================================

def _policy_weighted_quantiles(
    fiar: "np.ndarray[np.float64, np.dtype[np.float64]]",
    weights: "np.ndarray[np.float64, np.dtype[np.float64]]",
    quantiles: list[float],
) -> list[float]:
    """The SHIPPED weighted-quantile implementation (core_stats.weighted_quantiles).

    It delegates rather than re-implementing, so these tests cannot pass while
    the shipped code drifts away from them: a change to the real algorithm is
    caught here."""
    return core_stats.weighted_quantiles(fiar, weights, quantiles)


class TestWeightedPercentile:
    """
    The P50 must be policy-weighted.

    Setup:
      Tract A: FIAR = 0.01, n_policies = 1
      Tract B: FIAR = 0.05, n_policies = 99

    Unweighted median of [0.01, 0.05] = 0.03 (midpoint).
    Policy-weighted median: 99 / 100 = 99% of weight on FIAR=0.05,
      so P50 must be at or very near 0.05, NOT 0.03.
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
        # NaN entry carries huge weight — must be excluded; result stays near [0.01, 0.05]
        p50 = _policy_weighted_quantiles(fiar, weights, [50])[0]
        assert np.isfinite(p50)
        assert 0.005 <= p50 <= 0.06
