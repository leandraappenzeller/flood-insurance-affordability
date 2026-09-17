"""
tests/test_fiar_response.py — Unit tests for 09_SQ1_national.py
==============================================================
The FIAR x coverage-response (SQ1) dose-response link, all margins. Covers:
  - the outcome FORMULAS (CER/CDI/DII/CTU) built end-to-end through
    build_link_panel() on tiny hand-authored NFIP + fiar_tract parquets, so the
    DuckDB aggregation, the deductible-code mapping, the raw-tract CER (with
    full-exit retention) and the intensive-margin (survivor) CDI/DII/CTU are all
    exercised against independently hand-computed expectations;
  - the deterministic statistical primitives (weighted_mean, weighted_ols_slope,
    spearman_rho, policy_weighted_quantiles);
  - the gradient / association wiring (compute_gradient, compute_association);
  - the re-geocoding safeguard (flag_regeocoding_risk); and
  - the CER-vs-intensive association-sample gating (_samples_for_outcome).

All expected values are hand-computed from the inputs and documented inline — the
scientific testing standard (expected result derivable independently of the code
under test). Mirrors the structure of tests/test_dynamic_indicators.py.

The module under test has a numeric filename ("09_...py"), which is not a legal
Python module name, so it is loaded by path via importlib.
"""

from __future__ import annotations

import importlib.util
import os

import numpy as np
import pandas as pd
import pytest


# =============================================================
# LOAD THE MODULE UNDER TEST (numeric filename -> importlib by path)
# =============================================================

# The dose-response link moved out of 09_SQ1_national.py into its own file on
# 2026-07-27 (09c_FIAR_response_link.py). The estimator and every output schema
# are unchanged, so these tests apply verbatim -- only the module path moved.
_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "src", "09c_FIAR_response_link.py")
_spec = importlib.util.spec_from_file_location("fiar_response", _SRC)
assert _spec is not None and _spec.loader is not None
fr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fr)


# =============================================================
# NFIP / FIAR_TRACT PARQUET BUILDERS (for the end-to-end formula tests)
# =============================================================

_Y0, _Y1 = fr.OUTCOME_YEARS  # (2023, 2024) by config

# In-force terms. The filter aggregate_year_outcomes uses is
# 07_acs_nfip_match.in_force_predicate — under config.IN_FORCE_MODE = "snapshot", a
# policy is in force in year Y iff it is in force on Y-12-31: eff <= Y-12-31,
# term > Y-12-31, and not already cancelled on that date. Each term below is one
# annual term ending on 1 January of the following year, so it spans its own
# year's snapshot and no other, and the fixture still puts a policy in exactly
# one of the two analysis years.
_Y0_ONLY = dict(policyEffectiveDate=pd.Timestamp(f"{_Y0}-01-01"),
                policyTerminationDate=pd.Timestamp(f"{_Y0 + 1}-01-01"))
_Y1_ONLY = dict(policyEffectiveDate=pd.Timestamp(f"{_Y1}-01-01"),
                policyTerminationDate=pd.Timestamp(f"{_Y1 + 1}-01-01"))


def _policy(tract: str, window: dict, building: float, contents: float, ded_code: str) -> dict:
    """One synthetic NFIP row carrying only the columns aggregate_year_outcomes reads."""
    return {
        "censusTract": tract,
        "totalBuildingInsuranceCoverage": building,
        "totalContentsInsuranceCoverage": contents,
        "buildingDeductibleCode": ded_code,
        # The snapshot predicate reads the cancellation date, so the column has
        # to exist: a frame without it is one DuckDB cannot bind, and one the
        # real pipeline can no longer produce. NaT = never cancelled.
        "cancellationDateOfFloodPolicy": pd.NaT,
        **window,
    }


@pytest.fixture  # type: ignore[misc]
def proc_dir(tmp_path) -> str:
    """
    Write a tiny nfip_sfh_analysis.parquet + fiar_tract_{Y0}.parquet into a temp
    processed-data dir, laid out so every outcome is cleanly hand-computable:

    Tract A "12086010200" (survivor, 2 -> 1 policies):
        Y0: P1 bldg 200k / cont 50k / ded "1"($1,000);  P2 bldg 100k / cont 0 / ded "3"($3,000)
        Y1: P3 bldg 150k / cont 0 / ded "5"($5,000)
        mean_coverage_y0 = (250,000 + 100,000)/2 = 175,000 ; mean_coverage_y1 = 150,000
        mean_deductible_y0 = (1,000 + 3,000)/2 = 2,000     ; mean_deductible_y1 = 5,000
        share_contents_y0 = 1/2 = 0.5                       ; share_contents_y1 = 0/1 = 0.0
        => CER = (2-1)/2 = 0.5
           CDI = (175,000-150,000)/175,000 = 1/7 ~= 0.142857
           DII = (5,000-2,000)/2,000 = 1.5
           CTU = 0.5 - 0.0 = 0.5

    Tract B "12086010300" (full exit, 3 -> 0 policies):
        Y0: three policies bldg 100k / cont 0 / ded "0"($500); Y1: none
        => CER = (3-0)/3 = 1.0 ; CDI/DII/CTU undefined (NaN); survivor = False
    """
    nfip = pd.DataFrame([
        _policy("12086010200", _Y0_ONLY, 200_000, 50_000, "1"),
        _policy("12086010200", _Y0_ONLY, 100_000, 0, "3"),
        _policy("12086010200", _Y1_ONLY, 150_000, 0, "5"),
        _policy("12086010300", _Y0_ONLY, 100_000, 0, "0"),
        _policy("12086010300", _Y0_ONLY, 100_000, 0, "0"),
        _policy("12086010300", _Y0_ONLY, 100_000, 0, "0"),
    ])
    # income_basis is part of the shared fiar_tract schema and 09c asserts on it
    # before reading anything else, so the fixture has to carry it — a fixture
    # without it would be a frame the real pipeline can no longer produce.
    _basis = f"{fr.ANALYSIS_INCOME_BASIS} (B19013_001E)"
    fiar_tract = pd.DataFrame([
        {"fips11": "12086010200", "propertyState": "FL",
         "FIAR_median": 0.02, "FIAR_mean": 0.025, "n_policies": 2,
         "income_basis": _basis},
        {"fips11": "12086010300", "propertyState": "FL",
         "FIAR_median": 0.05, "FIAR_mean": 0.060, "n_policies": 3,
         "income_basis": _basis},
    ])
    nfip.to_parquet(os.path.join(tmp_path, fr.NFIP_ANALYSIS_FILENAME), index=False)
    fiar_tract.to_parquet(
        os.path.join(tmp_path, fr.FIAR_TRACT_FILENAME_TMPL.format(year=fr.BASELINE_YEAR)),
        index=False,
    )
    return str(tmp_path)


def _row(panel: pd.DataFrame, fips: str) -> pd.Series:
    return panel[panel["fips11"] == fips].iloc[0]


# =============================================================
# TEST 1 — outcome formulas end-to-end (build_link_panel)
# =============================================================

class TestOutcomeFormulas:
    """Each outcome computed by build_link_panel against a hand-computed value."""

    def test_survivor_tract_all_margins(self, proc_dir: str) -> None:
        panel, _ = fr.build_link_panel(proc_dir)
        a = _row(panel, "12086010200")
        assert a["n_policies"] == 2
        assert a["n_policies_y1"] == 1
        assert bool(a["survivor"]) is True
        assert a["CER"] == pytest.approx(0.5)              # (2-1)/2
        assert a["CDI"] == pytest.approx(25_000 / 175_000)  # (175k-150k)/175k = 1/7
        assert a["DII"] == pytest.approx(1.5)              # (5000-2000)/2000
        assert a["CTU"] == pytest.approx(0.5)              # 0.5 - 0.0

    def test_full_exit_tract_cer_one_intensive_nan(self, proc_dir: str) -> None:
        panel, _ = fr.build_link_panel(proc_dir)
        b = _row(panel, "12086010300")
        assert b["n_policies"] == 3
        assert b["n_policies_y1"] == 0
        assert bool(b["survivor"]) is False
        assert b["CER"] == pytest.approx(1.0)              # (3-0)/3, exit retained
        # Intensive/contents margins are undefined without a later-year survivor.
        assert pd.isna(b["CDI"])
        assert pd.isna(b["DII"])
        assert pd.isna(b["CTU"])

    def test_deductible_code_mapping_drives_dii(self, proc_dir: str) -> None:
        """DII = 1.5 is only correct if codes 1/3/5 mapped to 1000/3000/5000 (DEDUCTIBLE_USD)."""
        assert fr.DEDUCTIBLE_USD["1"] == 1_000.0
        assert fr.DEDUCTIBLE_USD["3"] == 3_000.0
        assert fr.DEDUCTIBLE_USD["5"] == 5_000.0
        panel, _ = fr.build_link_panel(proc_dir)
        assert _row(panel, "12086010200")["DII"] == pytest.approx((5_000 - 2_000) / 2_000)


# =============================================================
# TEST 2 — deterministic statistical primitives
# =============================================================

class TestPrimitives:

    def test_weighted_mean(self) -> None:
        # values 1,2,3 with weights 1,2,3 -> (1*1+2*2+3*3)/(1+2+3) = 14/6
        v = np.array([1.0, 2.0, 3.0])
        w = np.array([1.0, 2.0, 3.0])
        assert fr.weighted_mean(v, w) == pytest.approx(14 / 6)

    def test_weighted_mean_ignores_nonfinite_and_zero_weight(self) -> None:
        v = np.array([1.0, np.nan, 5.0])
        w = np.array([1.0, 10.0, 0.0])  # nan value and zero-weight point both dropped
        assert fr.weighted_mean(v, w) == pytest.approx(1.0)

    def test_weighted_ols_slope_exact(self) -> None:
        # y = 2x exactly -> slope 2 regardless of (equal) weights
        x = np.array([1.0, 2.0, 3.0, 4.0])
        y = 2.0 * x
        w = np.ones(4)
        assert fr.weighted_ols_slope(x, y, w) == pytest.approx(2.0)

    def test_weighted_ols_slope_no_x_variance_is_nan(self) -> None:
        x = np.array([3.0, 3.0, 3.0])
        y = np.array([1.0, 2.0, 3.0])
        assert np.isnan(fr.weighted_ols_slope(x, y, np.ones(3)))

    def test_spearman_rho_monotone(self) -> None:
        x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        assert fr.spearman_rho(x, x ** 2) == pytest.approx(1.0)      # strictly increasing
        assert fr.spearman_rho(x, -x ** 3) == pytest.approx(-1.0)    # strictly decreasing

    def test_spearman_rho_constant_is_nan(self) -> None:
        x = np.array([1.0, 2.0, 3.0])
        assert np.isnan(fr.spearman_rho(x, np.array([7.0, 7.0, 7.0])))

    def test_policy_weighted_quantiles_median(self) -> None:
        # equal weights -> midpoint-cumulative interpolation gives 2.5 at the median
        v = np.array([1.0, 2.0, 3.0, 4.0])
        w = np.ones(4)
        assert fr.policy_weighted_quantiles(v, w, [50])[0] == pytest.approx(2.5)


# =============================================================
# TEST 3 — gradient / association wiring (deterministic point estimates)
# =============================================================

def _linear_panel() -> pd.DataFrame:
    """
    Five tracts, ONE county, response exactly y = 2 * FIAR, equal policy weights.
    Single county => the county-cluster bootstrap resamples an identical set every
    replicate, so every CI collapses onto the point estimate (deterministic).
    Hand values: Spearman rho = 1.0 (strictly increasing); slope on (FIAR*100):
    y = 2*FIAR = 0.02*(100*FIAR), so dy/d(pp) = 0.02.
    """
    fiar = np.array([0.01, 0.02, 0.03, 0.04, 0.05])
    return pd.DataFrame({
        "fips11": [f"99999{i:06d}" for i in range(5)],
        "county5": ["99999"] * 5,
        "propertyState": ["FL"] * 5,
        "FIAR_median": fiar,
        "resp": 2.0 * fiar,
        "n_policies": np.ones(5),
    })


class TestGradientAssociation:

    def test_compute_gradient_tags_outcome_and_matches_weighted_mean(self, monkeypatch) -> None:
        monkeypatch.setattr(fr, "N_BINS", 2)   # clean low/high split of 5 tracts
        df = _linear_panel()
        grad = fr.compute_gradient(df, "FIAR_median", "resp", "NATIONAL", "CBO")
        assert (grad["outcome"] == "resp").all()
        # Bins are monotone in the response, and each bin's pw mean equals the plain
        # weighted mean of its members (equal weights => simple mean).
        assert grad["y_pw_mean"].is_monotonic_increasing
        for _, r in grad.iterrows():
            lo, hi = r["fiar_lo"], r["fiar_hi"]
            members = df[(df["FIAR_median"] >= lo) & (df["FIAR_median"] <= hi)]
            assert r["y_pw_mean"] == pytest.approx(members["resp"].mean())

    def test_compute_association_point_estimates(self) -> None:
        df = _linear_panel()
        a = fr.compute_association(df, "FIAR_median", "resp", "NATIONAL", "CBO", "survivors")
        assert a["outcome"] == "resp"
        assert a["sample"] == "survivors"
        assert a["spearman_rho"] == pytest.approx(1.0)
        assert a["slope_per_pp_fiar"] == pytest.approx(0.02)
        assert a["semi_elasticity_per_doubling"] > 0        # response rises with ln(FIAR)
        # Single county -> bootstrap CI collapses onto the point estimate.
        assert a["rho_ci_lo"] == pytest.approx(1.0)
        assert a["rho_ci_hi"] == pytest.approx(1.0)


# =============================================================
# TEST 4 — re-geocoding safeguard
# =============================================================

class TestRegeocodeFlag:
    """
    County 10001 (swing absorbed internally -> the near-1 exit is an artifact):
        T1 n 10 -> 0  (CER=1.0, abs_change=-10)
        T2 n 100 -> 110 (CER=-0.1, abs_change=+10)   county net = 0
        T1: |CER|>=0.8 AND |net|=0 < 0.5*10 -> FLAGGED ; T2: |CER|<0.8 -> not flagged
    County 20002 (genuine exit, county did NOT absorb it):
        T3 n 10 -> 0  (CER=1.0, abs_change=-10)
        T4 n 50 -> 50 (CER=0.0, abs_change=0)        county net = -10
        T3: |net|=10 is NOT < 0.5*10=5 -> not flagged ; T4: |CER|<0.8 -> not flagged
    """

    def test_flag_absorbed_swing_only(self) -> None:
        df = pd.DataFrame({
            "county5": ["10001", "10001", "20002", "20002"],
            "n_policies": [10.0, 100.0, 10.0, 50.0],
            "n_policies_y1": [0.0, 110.0, 0.0, 50.0],
        })
        df["CER"] = (df["n_policies"] - df["n_policies_y1"]) / df["n_policies"]
        flag = fr.flag_regeocoding_risk(df).tolist()
        assert flag == [True, False, False, False]


# =============================================================
# TEST 5 — association-sample gating + config self-consistency
# =============================================================

class TestSampleGatingAndConfig:

    def test_cer_gets_full_and_safeguarded_samples(self) -> None:
        df = pd.DataFrame({"regeocode_flag": [False, True, False]})
        samples = fr._samples_for_outcome(df, fr.CER_OUTCOME)
        names = [name for name, _ in samples]
        assert names == ["full", "regeocode_safeguarded"]
        # The safeguarded sample drops exactly the flagged row.
        _, safeguarded = samples[1]
        assert len(safeguarded) == 2

    def test_intensive_outcome_gets_single_survivor_sample(self) -> None:
        df = pd.DataFrame({"regeocode_flag": [False, True, False]})
        samples = fr._samples_for_outcome(df, "CDI")
        assert [name for name, _ in samples] == ["survivors"]
        assert len(samples[0][1]) == 3   # no rows dropped for intensive margins

    def test_default_outcomes_mirror_threshold_test(self) -> None:
        # Default headline set is exactly 10_SQ2_threshold.py's threshold outcomes;
        # CTU is available in the registry but off by default.
        assert fr.OUTCOMES == ["CER", "CDI", "DII"]
        assert "CTU" in fr.OUTCOME_META
        assert set(fr.OUTCOMES).issubset(fr.OUTCOME_META)
        assert fr.CER_OUTCOME == "CER"
