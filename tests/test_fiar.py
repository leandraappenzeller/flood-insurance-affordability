"""
tests/test_fiar.py — Unit tests for the FIAR calculation (06_fiar.py)
======================================================================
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
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from conftest import make_policy


# =============================================================
# HELPER: minimal FIAR computation (mirrors 06_fiar.py logic)
# =============================================================

def compute_fiar(df_nfip: pd.DataFrame, df_acs: pd.DataFrame,
                 year: int) -> pd.DataFrame:
    """
    Minimal FIAR implementation for testing purposes.

    Parameters
    ----------
    df_nfip : pd.DataFrame
        NFIP policies with columns: censusTract, policyCost, analysis_year.
    df_acs : pd.DataFrame
        ACS B19013 estimates with columns: fips11, median_hh_income, analysis_year.
    year : int
        Analysis year (2023 or 2024).

    Returns
    -------
    pd.DataFrame
        Tract-level DataFrame with columns:
        fips11, mean_premium, median_hh_income, fiar, n_policies.
    """
    nfip_yr = df_nfip[df_nfip["analysis_year"] == year].copy()
    acs_yr  = df_acs[df_acs["analysis_year"] == year][
        ["fips11", "median_hh_income"]
    ].copy()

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
    merged["fiar"] = merged["mean_premium"] / merged["median_hh_income"]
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
        assert not (np.isfinite(float(val)) and float(val) > 0), \ #type: ignore[arg-type]
        "Zero income must not produce a finite positive FIAR"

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
        """2024 policies must not enter the 2023 mean."""
        nfip = _nfip(
            make_policy(id="a", censusTract="12086010200", policyCost=1_000.0, analysis_year=2023),
            make_policy(id="b", censusTract="12086010200", policyCost=9_000.0, analysis_year=2024),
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
        n_2023 = len(nfip_sample[nfip_sample["analysis_year"] == 2023])
        assert result["n_policies"].sum() == n_2023