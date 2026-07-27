"""
tests/test_fiar.py — Unit tests for the FIAR calculation (07_fiar.py)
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
# --- "09_SQ1_core" is not a valid import identifier, so the shipped module is
#     loaded by file path. It is side-effect-free, so this runs nothing. ---
import importlib.util as _importlib_util

_SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")


def _load_sibling(filename: str, alias: str):
    """Import a numbered sibling module by file path."""
    spec = _importlib_util.spec_from_file_location(
        alias, os.path.join(_SRC_DIR, filename))
    mod = _importlib_util.module_from_spec(spec)
    spec.loader.exec_module(mod)                                # type: ignore[union-attr]
    return mod


_core = _load_sibling("09_SQ1_core.py", "sq1_core")


# =============================================================
# HELPER: minimal FIAR computation (mirrors 06_fiar.py logic)
# =============================================================

def compute_fiar(df_nfip: pd.DataFrame, df_acs: pd.DataFrame,
                 year: int) -> pd.DataFrame:
    """
    Minimal FIAR implementation for testing purposes.

    Mirrors 07_fiar.py: filters NFIP to policies in force during *year*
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
# TEST CLASS 5 — FIAR_k formula (hand-computed)
# =============================================================

# B19001 midpoints mirrored from 07_fiar.py — update here if they change there.
_MIDPOINTS: dict[str, float] = {
    "hh_lt10k":     5_000.0,
    "hh_10k_15k":   12_500.0,
    "hh_15k_20k":   17_500.0,
    "hh_20k_25k":   22_500.0,
    "hh_25k_30k":   27_500.0,
    "hh_30k_35k":   32_500.0,
    "hh_35k_40k":   37_500.0,
    "hh_40k_45k":   42_500.0,
    "hh_45k_50k":   47_500.0,
    "hh_50k_60k":   55_000.0,
    "hh_60k_75k":   67_500.0,
    "hh_75k_100k":  87_500.0,
    "hh_100k_125k": 112_500.0,
    "hh_125k_150k": 137_500.0,
    "hh_150k_200k": 175_000.0,
    "hh_200k_plus": 250_000.0,
}
MIN_POLICIES_PER_TRACT: int = 10   # mirrors config.MIN_POLICIES_PER_TRACT


def _compute_fiar_k(mean_premium: float) -> dict[str, float]:
    """Replicate the FIAR_k computation from 07_fiar.py for testing."""
    return {f"FIAR_{col}": mean_premium / midpoint
            for col, midpoint in _MIDPOINTS.items()}


class TestFiarKFormula:
    """
    Hand-computed FIAR_k values for a single tract.

    Tract with mean_premium = 1_200.0:
      FIAR_hh_lt10k     = 1200 / 5000     = 0.24
      FIAR_hh_50k_60k   = 1200 / 55000    ≈ 0.021818...
      FIAR_hh_200k_plus = 1200 / 250000   = 0.0048
    """

    def test_lowest_bracket_fiar_k(self) -> None:
        """< $10k bracket: FIAR = 1200 / 5000 = 0.24 exactly."""
        result = _compute_fiar_k(1_200.0)
        assert result["FIAR_hh_lt10k"] == pytest.approx(0.24, rel=1e-9)  # type: ignore[arg-type]

    def test_middle_bracket_fiar_k(self) -> None:
        """$50k–$60k bracket: FIAR = 1200 / 55000 ≈ 0.021818..."""
        expected = 1_200.0 / 55_000.0
        result   = _compute_fiar_k(1_200.0)
        assert result["FIAR_hh_50k_60k"] == pytest.approx(expected, rel=1e-9)  # type: ignore[arg-type]

    def test_highest_bracket_fiar_k(self) -> None:
        """$200k+ bracket: FIAR = 1200 / 250000 = 0.0048 exactly."""
        result = _compute_fiar_k(1_200.0)
        assert result["FIAR_hh_200k_plus"] == pytest.approx(0.0048, rel=1e-9)  # type: ignore[arg-type]

    def test_all_16_brackets_present(self) -> None:
        result = _compute_fiar_k(1_000.0)
        assert len(result) == 16

    def test_fiar_k_decreasing_with_income(self) -> None:
        """FIAR_k must decrease monotonically as the bracket midpoint rises."""
        result = _compute_fiar_k(1_500.0)
        values = [result[f"FIAR_{col}"] for col in _MIDPOINTS]
        assert all(values[i] > values[i + 1] for i in range(len(values) - 1))

    def test_fiar_median_consistent_with_fiar_k(self) -> None:
        """
        When mean_premium equals a bracket midpoint, FIAR_k for that bracket
        equals 1.0 and FIAR_median for the same income equals 1.0.
        """
        midpoint = 55_000.0  # hh_50k_60k midpoint
        result   = _compute_fiar_k(midpoint)
        assert result["FIAR_hh_50k_60k"] == pytest.approx(1.0, rel=1e-9)  # type: ignore[arg-type]


# =============================================================
# TEST CLASS 6 — minimum-policies filter (boundary cases)
# =============================================================

def _apply_min_policies(df: pd.DataFrame, threshold: int) -> pd.DataFrame:
    """Replicate the Step C filter from 07_fiar.py."""
    return df[df["n_policies"] >= threshold].reset_index(drop=True)


class TestMinPoliciesFilter:
    """
    The >= MIN_POLICIES_PER_TRACT filter removes exactly the tracts below
    the threshold. Boundary case: exactly MIN_POLICIES_PER_TRACT is kept.
    """

    def test_exactly_threshold_retained(self) -> None:
        """A tract with exactly MIN_POLICIES_PER_TRACT policies must be retained."""
        df = pd.DataFrame([
            {"fips11": "12086010200", "n_policies": MIN_POLICIES_PER_TRACT},
        ])
        assert len(_apply_min_policies(df, MIN_POLICIES_PER_TRACT)) == 1

    def test_one_below_threshold_removed(self) -> None:
        """A tract with MIN_POLICIES_PER_TRACT - 1 policies must be removed."""
        df = pd.DataFrame([
            {"fips11": "12086010200", "n_policies": MIN_POLICIES_PER_TRACT - 1},
        ])
        assert len(_apply_min_policies(df, MIN_POLICIES_PER_TRACT)) == 0

    def test_above_threshold_retained(self) -> None:
        """A tract with MIN_POLICIES_PER_TRACT + 1 policies must be retained."""
        df = pd.DataFrame([
            {"fips11": "12086010200", "n_policies": MIN_POLICIES_PER_TRACT + 1},
        ])
        assert len(_apply_min_policies(df, MIN_POLICIES_PER_TRACT)) == 1

    def test_mixed_tracts_correct_split(self) -> None:
        """
        Two tracts: one at threshold (retained), one below (removed).
        Result must contain exactly the above-threshold tract.
        """
        df = pd.DataFrame([
            {"fips11": "11001000100", "n_policies": MIN_POLICIES_PER_TRACT},
            {"fips11": "11001000200", "n_policies": MIN_POLICIES_PER_TRACT - 1},
        ])
        result = _apply_min_policies(df, MIN_POLICIES_PER_TRACT)
        assert len(result) == 1
        assert result.iloc[0]["fips11"] == "11001000100"

    def test_threshold_sensitivity_zero(self) -> None:
        """With threshold = 0, even a one-policy tract is retained."""
        df = pd.DataFrame([{"fips11": "99001000100", "n_policies": 1}])
        assert len(_apply_min_policies(df, 0)) == 1


# =============================================================
# TEST CLASS 7 — policy-weighted percentile (vs. unweighted)
# =============================================================

def _policy_weighted_quantiles(
    fiar: "np.ndarray[np.float64, np.dtype[np.float64]]",
    weights: "np.ndarray[np.float64, np.dtype[np.float64]]",
    quantiles: list[float],
) -> list[float]:
    """The SHIPPED weighted-quantile implementation (sq1_core.weighted_quantiles).

    This used to be a local re-implementation, which meant these tests could
    pass while the shipped code drifted away from them. It now delegates, so a
    change to the real algorithm is caught here."""
    return _core.weighted_quantiles(fiar, weights, quantiles)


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


# =============================================================
# TEST CLASS 8 — inner-join drop (territory tracts)
# =============================================================

def _inner_join_with_log(
    df_tract: pd.DataFrame,
    df_acs: pd.DataFrame,
) -> tuple[pd.DataFrame, int]:
    """
    Replicate the Step D join logic from 07_fiar.py.
    Returns (merged DataFrame, n_dropped).
    """
    acs_fips = set(df_acs["fips11"].astype(str))
    mask     = df_tract["fips11"].astype(str).isin(acs_fips)
    n_dropped = int((~mask).sum())
    df_kept   = df_tract[mask]
    df_merged = df_kept.merge(df_acs, on="fips11", how="inner")
    return df_merged, n_dropped


class TestInnerJoinDrops:
    """
    Tracts with no ACS match (territories) are dropped by the inner join
    and the dropped count is logged.
    """

    def _tract_df(self, fips_list: list[str]) -> pd.DataFrame:
        return pd.DataFrame({
            "fips11":       fips_list,
            "n_policies":   [10] * len(fips_list),
            "mean_premium": [1_500.0] * len(fips_list),
        })

    def _acs_df(self, fips_list: list[str]) -> pd.DataFrame:
        return pd.DataFrame({
            "fips11":          fips_list,
            "median_hh_income": [60_000.0] * len(fips_list),
        })

    def test_territory_tract_dropped(self) -> None:
        """
        NFIP has a Puerto Rico tract (72001000100) with no ACS match.
        That tract must be dropped; the continental tract must be retained.
        """
        df_tract = self._tract_df(["12086010200", "72001000100"])
        df_acs   = self._acs_df(["12086010200"])
        merged, n_dropped = _inner_join_with_log(df_tract, df_acs)
        assert n_dropped == 1
        assert len(merged) == 1
        assert merged.iloc[0]["fips11"] == "12086010200"

    def test_no_drops_when_all_match(self) -> None:
        """All tracts have ACS matches — n_dropped must be 0."""
        df_tract = self._tract_df(["12086010200", "11001000100"])
        df_acs   = self._acs_df(["12086010200", "11001000100"])
        _, n_dropped = _inner_join_with_log(df_tract, df_acs)
        assert n_dropped == 0

    def test_all_dropped_when_no_match(self) -> None:
        """No tracts have ACS matches — result must be empty."""
        df_tract = self._tract_df(["72001000100", "72001000200"])
        df_acs   = self._acs_df(["12086010200"])
        merged, n_dropped = _inner_join_with_log(df_tract, df_acs)
        assert n_dropped == 2
        assert len(merged) == 0

    def test_dropped_count_equals_tract_count_minus_retained(self) -> None:
        """n_dropped + len(merged) == len(original df_tract) always."""
        df_tract = self._tract_df(["12086010200", "72001000100", "11001000100"])
        df_acs   = self._acs_df(["12086010200", "11001000100"])
        merged, n_dropped = _inner_join_with_log(df_tract, df_acs)
        assert n_dropped + len(merged) == len(df_tract)