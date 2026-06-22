"""
tests/test_threshold.py — Unit tests for src/12_threshold_reg.py
==================================================================
Imports the real module by file path (importlib) rather than re-implementing
its functions locally: 12_threshold_reg.py's digit-prefixed filename isn't a
valid Python module name, and the codebase's usual convention for that
constraint (see test_fiar.py's _policy_weighted_quantiles, _inner_join_with_log)
is to keep a local copy of the function under test. The Hansen (2000)/(1996)
estimator core is complex enough that a copy-paste duplicate would risk
testing a re-implementation rather than the actual production code, so this
file imports it directly instead.
"""

from __future__ import annotations

import importlib.util
import os
from typing import Any

import duckdb
import numpy as np
import pandas as pd
import pytest

from conftest import make_policy, make_df

_MODULE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "12_threshold_reg.py"
)
_spec = importlib.util.spec_from_file_location("threshold_reg", _MODULE_PATH)
assert _spec is not None and _spec.loader is not None
tr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tr)


# =============================================================
# SYNTHETIC DATA FACTORY (Section 8 of the brief)
# =============================================================

def make_synthetic_threshold_data(
    n: int = 3000, gamma_true: float = 0.012, beta1: float = 0.3, beta2: float = 4.0,
    alpha1: float = 0.0, alpha2: float = 0.0, noise_sd: float = 0.0015,
    n_clusters: int = 50, seed: int = 7,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Synthetic (y, q, X, w, cluster_ids) with a KNOWN threshold gamma_true
    and known beta1 < beta2 -- Section 8's "known tau" fixture."""
    rng = np.random.default_rng(seed)
    q = rng.uniform(0.001, 0.03, n)
    d = (q <= gamma_true).astype(float)
    y = d * (alpha1 + beta1 * q) + (1 - d) * (alpha2 + beta2 * q) + rng.normal(0, noise_sd, n)
    X = np.empty((n, 0))
    w = np.ones(n)
    cluster_ids = np.array([f"c{i % n_clusters:03d}" for i in range(n)])
    return y, q, X, w, cluster_ids


def make_no_threshold_data(
    n: int = 2000, intercept: float = 1.0, slope: float = 50.0, noise_sd: float = 0.05,
    n_clusters: int = 50, seed: int = 5,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Synthetic (y, q, X, w, cluster_ids) with NO threshold effect at all
    (single linear relationship) -- Section 8's "no-threshold" fixture."""
    rng = np.random.default_rng(seed)
    q = rng.uniform(0.001, 0.03, n)
    y = intercept + slope * q + rng.normal(0, noise_sd, n)
    X = np.empty((n, 0))
    w = np.ones(n)
    cluster_ids = np.array([f"c{i % n_clusters:03d}" for i in range(n)])
    return y, q, X, w, cluster_ids


# =============================================================
# TEST CLASS 1 — known-threshold recovery (Section 8, required test 1)
# =============================================================

class TestKnownThresholdRecovery:
    """tau_hat must recover a known, synthetically-injected threshold within
    tolerance, and the existence test must reject H0 (no threshold) at 5%."""

    def test_tau_hat_recovers_known_gamma(self) -> None:
        y, q, X, w, c = make_synthetic_threshold_data(gamma_true=0.012, beta1=0.3, beta2=4.0)
        grid = tr.build_threshold_grid(q, w, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        tau_hat, sse_seq, fit = tr.estimate_threshold(y, q, X, w, grid, "switching_intercept")
        assert tau_hat == pytest.approx(0.012, abs=0.002)

    def test_existence_test_rejects_with_real_threshold(self) -> None:
        y, q, X, w, c = make_synthetic_threshold_data(gamma_true=0.012, beta1=0.3, beta2=4.0)
        grid = tr.build_threshold_grid(q, w, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        result = tr.existence_test(y, q, X, w, grid, "switching_intercept", c, n_boot=200, seed=1)
        assert result["p_homosk"] < 0.05
        assert result["p_robust_cluster"] < 0.05
        assert result["p_robust_iid"] < 0.05

    def test_recovered_slopes_are_ordered_correctly(self) -> None:
        """The fitted beta2 must exceed beta1 at the recovered threshold,
        matching the injected beta1=0.3 < beta2=4.0."""
        y, q, X, w, c = make_synthetic_threshold_data(gamma_true=0.012, beta1=0.3, beta2=4.0)
        grid = tr.build_threshold_grid(q, w, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        tau_hat, sse_seq, fit = tr.estimate_threshold(y, q, X, w, grid, "switching_intercept")
        i_b1, i_b2 = fit["names"].index("beta1"), fit["names"].index("beta2")
        assert fit["coef"][i_b2] > fit["coef"][i_b1]


# =============================================================
# TEST CLASS 2 — no-threshold null (Section 8, required test 2)
# =============================================================

class TestNoThresholdNull:
    """With genuinely no threshold effect, the existence test must NOT
    reject H0 at 5%."""

    def test_existence_test_does_not_reject_without_threshold(self) -> None:
        y, q, X, w, c = make_no_threshold_data()
        grid = tr.build_threshold_grid(q, w, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        result = tr.existence_test(y, q, X, w, grid, "switching_intercept", c, n_boot=200, seed=2)
        assert result["p_homosk"] > 0.05
        assert result["p_robust_cluster"] > 0.05
        assert result["p_robust_iid"] > 0.05


# =============================================================
# TEST CLASS 2b — eta_hat^2 (Hansen 2000 S3.4, verified against thr_est.R)
# =============================================================

class TestEtaHatSq:
    """estimate_eta_hat_sq() must reproduce Hansen's thr_est.R h==1 formula:
    r1=(x'(theta1-theta2))^2, r2=r1*e^2, both regressed on a quadratic in q
    and evaluated at gamma_hat; eta_hat^2=g2/g1. eta_hat^2 is a DIRECT
    estimate of the error variance at gamma_hat (replacing sighat outright
    in the LR formula, NOT a ratio that is 1 under homoskedasticity) -- under
    homoskedasticity it should be close to sighat=SSE(tau_hat)/n itself."""

    def test_close_to_sighat_under_homoskedasticity(self) -> None:
        y, q, X, w, c = make_synthetic_threshold_data(gamma_true=0.012, beta1=0.3, beta2=4.0, noise_sd=0.002)
        grid = tr.build_threshold_grid(q, w, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        tau_hat, _, fit = tr.estimate_threshold(y, q, X, w, grid, "switching_intercept")
        eta_sq = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], w, tau_hat, "switching_intercept")
        sighat = fit["sse"] / len(y)
        assert eta_sq == pytest.approx(sighat, rel=0.5)

    def test_lr_robust_equals_homoskedastic_when_eta_equals_sighat(self) -> None:
        """When eta_hat_sq == sighat exactly, LR*_n must equal LR_n exactly --
        confirms eta_hat_sq replaces sighat outright (not a multiplicative
        correction on top of it, which was an earlier bug in this script)."""
        grid = np.array([0.01, 0.012, 0.015])
        sse_seq = np.array([120.0, 100.0, 130.0])
        sse_tau = 100.0
        n = 500
        sighat = sse_tau / n
        out = tr.lr_sequence_and_ci(sse_seq, grid, sse_tau, n, eta_hat_sq=sighat)
        assert np.allclose(out["lr_robust"], out["lr_homosk"])

    def test_regime_difference_matches_hand_computation(self) -> None:
        """_regime_difference must equal (alpha1-alpha2)+(beta1-beta2)*q for
        switching_intercept, with the common-control part cancelling out."""
        n = 200
        rng = np.random.default_rng(3)
        q = rng.uniform(0.001, 0.03, n)
        X = rng.normal(size=(n, 2))
        coef = np.array([1.0, 2.0, 10.0, 20.0, 5.0, -3.0])  # alpha1,alpha2,beta1,beta2,g0,g1
        diff = tr._regime_difference(q, X, coef, "switching_intercept")
        expected = (1.0 - 2.0) + (10.0 - 20.0) * q
        assert np.allclose(diff, expected)


# =============================================================
# TEST CLASS 2c — fully_switching spec (Hansen's own growth.R specification)
# =============================================================

class TestFullySwitchingSpec:
    """spec="fully_switching" must let control coefficients differ between
    regimes (unlike the switching_intercept default), matching Hansen's own
    distributed empirical specification."""

    def test_control_coefficient_differs_by_regime(self) -> None:
        n = 2000
        rng = np.random.default_rng(13)
        q = rng.uniform(0.001, 0.03, n)
        x_ctrl = rng.normal(size=(n, 1))
        gamma = 0.012
        d = (q <= gamma).astype(float)
        # control's coefficient is 1.0 in regime 1, 5.0 in regime 2 -- only
        # detectable if the spec actually lets it switch.
        y = d * (1.0 * x_ctrl[:, 0]) + (1 - d) * (5.0 * x_ctrl[:, 0])
        w = np.ones(n)
        fit = tr.fit_regime_wls(y, q, x_ctrl, w, gamma, "fully_switching")
        names_1 = [nm for nm in fit["names"] if nm.endswith("_1")][0]
        names_2 = [nm for nm in fit["names"] if nm.endswith("_2")][0]
        c1 = fit["coef"][fit["names"].index(names_1)]
        c2 = fit["coef"][fit["names"].index(names_2)]
        assert c1 == pytest.approx(1.0, abs=1e-6)
        assert c2 == pytest.approx(5.0, abs=1e-6)

    def test_switching_intercept_forces_common_control_coefficient(self) -> None:
        """The default spec must NOT let the control coefficient differ --
        confirms the documented difference from fully_switching."""
        n = 2000
        rng = np.random.default_rng(13)
        q = rng.uniform(0.001, 0.03, n)
        x_ctrl = rng.normal(size=(n, 1))
        gamma = 0.012
        d = (q <= gamma).astype(float)
        y = d * (1.0 * x_ctrl[:, 0]) + (1 - d) * (5.0 * x_ctrl[:, 0])
        w = np.ones(n)
        fit = tr.fit_regime_wls(y, q, x_ctrl, w, gamma, "switching_intercept")
        # Exactly one (shared) control coefficient exists under this spec --
        # no "x0_1"/"x0_2" regime-specific pair as under fully_switching.
        assert fit["names"].count("x0") == 1


# =============================================================
# TEST CLASS 3 — slope inference / discontinuity arithmetic
# =============================================================

class TestSlopeInference:
    """With zero noise, the fitted slopes and the implied level
    discontinuity must match the injected parameters exactly, and the
    cluster-robust SE must collapse to ~0."""

    def test_discontinuity_arithmetic_no_noise(self) -> None:
        n = 500
        rng = np.random.default_rng(11)
        q = rng.uniform(0.001, 0.03, n)
        X = np.empty((n, 0))
        w = np.ones(n)
        gamma = 0.01
        d = (q <= gamma).astype(float)
        alpha1, alpha2, beta1, beta2 = 0.0, 1.0, 2.0, 5.0
        y = d * (alpha1 + beta1 * q) + (1 - d) * (alpha2 + beta2 * q)  # exact, no noise

        fit = tr.fit_regime_wls(y, q, X, w, gamma, "switching_intercept")
        cluster_ids = np.array([f"c{i % 20}" for i in range(n)])
        vcov, _ = tr.cluster_robust_vcov(fit["Z"], fit["resid"], w, cluster_ids)
        result = tr.slope_inference(fit, vcov, gamma, "switching_intercept")

        assert result["beta1"] == pytest.approx(beta1, abs=1e-6)
        assert result["beta2"] == pytest.approx(beta2, abs=1e-6)
        expected_discontinuity = (alpha2 - alpha1) + (beta2 - beta1) * gamma
        assert result["discontinuity"] == pytest.approx(expected_discontinuity, abs=1e-6)
        assert result["discontinuity_se"] < 1e-6

    def test_one_sided_p_small_when_beta2_clearly_above_beta1(self) -> None:
        y, q, X, w, c = make_synthetic_threshold_data(gamma_true=0.012, beta1=0.3, beta2=4.0, noise_sd=0.0015)
        grid = tr.build_threshold_grid(q, w, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        tau_hat, _, fit = tr.estimate_threshold(y, q, X, w, grid, "switching_intercept")
        vcov, _ = tr.cluster_robust_vcov(fit["Z"], fit["resid"], w, c)
        result = tr.slope_inference(fit, vcov, tau_hat, "switching_intercept")
        assert result["p_one_sided"] < 0.05


# =============================================================
# TEST CLASS 4 — Holm correction
# =============================================================

class TestHolmCorrection:

    def test_basic_holm_step_down(self) -> None:
        pvals = {"a": 0.01, "b": 0.02, "c": 0.20}
        adj = tr.holm_correction(pvals)
        assert adj["a"] == pytest.approx(0.03)
        assert adj["b"] == pytest.approx(0.04)
        assert adj["c"] == pytest.approx(0.20)

    def test_holm_enforces_monotonicity(self) -> None:
        """A later (larger raw p) test's adjusted p must never be smaller
        than an earlier one's, even if the raw step-down product would
        otherwise decrease."""
        pvals = {"a": 0.05, "b": 0.06}
        adj = tr.holm_correction(pvals)
        assert adj["a"] == pytest.approx(0.10)
        assert adj["b"] == pytest.approx(0.10)

    def test_holm_caps_at_one(self) -> None:
        pvals = {"a": 0.6, "b": 0.7}
        adj = tr.holm_correction(pvals)
        assert adj["a"] <= 1.0
        assert adj["b"] <= 1.0


# =============================================================
# TEST CLASS 5 — re-geocoding safeguard flag (Section 3.5)
# =============================================================

class TestRegeocodingFlag:

    def test_flags_offsetting_county_swing(self) -> None:
        """Tract A loses 95 policies, tract B (same county) gains 95 -- the
        county's net change is ~0, consistent with policies having shuffled
        tract-to-tract (a re-geocoding artifact), not a real market exit."""
        df = pd.DataFrame({
            "n_policies":    [100.0, 100.0],
            "n_policies_y1": [5.0,   195.0],
            "CER":           [0.95, -0.95],
            "county5":       ["12086", "12086"],
        })
        flagged = tr.flag_regeocoding_risk(df)
        assert flagged.tolist() == [True, True]

    def test_does_not_flag_genuine_county_wide_decline(self) -> None:
        """Both tracts in the county shrink together -- no offsetting swing,
        so this looks like a genuine decline, not a re-geocoding artifact."""
        df = pd.DataFrame({
            "n_policies":    [100.0, 100.0],
            "n_policies_y1": [5.0,   6.0],
            "CER":           [0.95, 0.94],
            "county5":       ["12086", "12086"],
        })
        flagged = tr.flag_regeocoding_risk(df)
        assert flagged.tolist() == [False, False]

    def test_does_not_flag_small_changes(self) -> None:
        """|CER| below the threshold is never flagged, regardless of the
        county-level pattern."""
        df = pd.DataFrame({
            "n_policies":    [100.0, 100.0],
            "n_policies_y1": [90.0,  95.0],
            "CER":           [0.10,  0.05],
            "county5":       ["12086", "12086"],
        })
        flagged = tr.flag_regeocoding_risk(df)
        assert flagged.tolist() == [False, False]


# =============================================================
# TEST CLASS 6 — HBS(tau*) household translation
# =============================================================

class TestComputeHBS:
    """
    Setup: one tract, median_premium=1000, tau_hat chosen so Y* = 13,000
    (inside the hh_10k_15k bracket, which spans 10,000-15,000 with midpoint
    12,500). hh_lt10k=20, hh_10k_15k=30, hh_15k_20k=50, hh_total=100, all
    other B19001 columns 0.
    """

    def _df(self) -> pd.DataFrame:
        row = {col: 0.0 for col in tr.B19001_COLS}
        row.update({"hh_lt10k": 20.0, "hh_10k_15k": 30.0, "hh_15k_20k": 50.0})
        row.update({
            "fips11": "12086010200", "propertyState": "FL",
            "median_premium": 1000.0, "hh_total": 100.0,
        })
        return pd.DataFrame([row])

    def test_step_function_counts_whole_classes_by_midpoint(self) -> None:
        tau_hat = 1000.0 / 13_000.0  # Y* = 13,000
        out = tr.compute_hbs(self._df(), tau_hat)
        # midpoints 5,000 and 12,500 are < 13,000 -> included; 17,500 is not.
        assert out.loc[0, "HBS"] == pytest.approx(0.5)

    def test_interpolation_splits_the_straddling_bracket(self) -> None:
        tau_hat = 1000.0 / 13_000.0  # Y* = 13,000, inside [10k,15k)
        out = tr.compute_hbs(self._df(), tau_hat)
        # hh_lt10k fully in (20) + 60% of hh_10k_15k (0.6*30=18) = 38/100
        assert out.loc[0, "HBS_interp"] == pytest.approx(0.38)

    def test_low_mid_high_sum_to_overall(self) -> None:
        tau_hat = 1000.0 / 13_000.0
        out = tr.compute_hbs(self._df(), tau_hat)
        total = out.loc[0, "HBS_low"] + out.loc[0, "HBS_mid"] + out.loc[0, "HBS_high"]
        assert total == pytest.approx(out.loc[0, "HBS"])


# =============================================================
# TEST CLASS 7 — aggregate_outcome_year (DuckDB, real synthetic policies)
# =============================================================

class TestAggregateOutcomeYear:
    """Uses conftest.py's make_policy()/make_df() factory -- written to a
    temporary parquet file, since aggregate_outcome_year() reads via
    duckdb.read_parquet(path), not a registered in-memory view."""

    def test_basic_aggregation(self, tmp_path: Any) -> None:
        policies = [
            make_policy(
                censusTract="12086010200", buildingDeductibleCode="2",
                totalBuildingInsuranceCoverage=200_000.0, buildingReplacementCost=250_000.0,
                ratedFloodZone="AE", postFIRMConstructionIndicator=False,
            ),
            make_policy(
                censusTract="12086010200", buildingDeductibleCode="1",
                totalBuildingInsuranceCoverage=100_000.0, buildingReplacementCost=150_000.0,
                ratedFloodZone="X", postFIRMConstructionIndicator=True,
            ),
        ]
        df = make_df(*policies)
        path = tmp_path / "nfip_test.parquet"
        df.to_parquet(path)

        con = duckdb.connect()
        out = tr.aggregate_outcome_year(con, str(path), 2023, include_controls=True)
        con.close()

        assert len(out) == 1
        row = out.iloc[0]
        assert row["n_policies"] == 2
        assert row["mean_coverage"] == pytest.approx(150_000.0)
        assert row["mean_deductible"] == pytest.approx((2_000.0 + 1_000.0) / 2)
        assert row["sfha_share"] == pytest.approx(0.5)     # one A-prefixed, one X
        assert row["prefirm_share"] == pytest.approx(0.5)  # one pre-FIRM, one post-FIRM

    def test_out_of_force_policy_excluded(self, tmp_path: Any) -> None:
        """A policy that terminated before the analysis year's window starts
        must not be counted (same in-force rule as 07_fiar.py)."""
        policies = [
            make_policy(censusTract="12086010200"),
            make_policy(
                censusTract="12086010200",
                policyEffectiveDate=pd.Timestamp("2021-01-01"),
                policyTerminationDate=pd.Timestamp("2021-12-31"),
            ),
        ]
        df = make_df(*policies)
        path = tmp_path / "nfip_test2.parquet"
        df.to_parquet(path)

        con = duckdb.connect()
        out = tr.aggregate_outcome_year(con, str(path), 2023, include_controls=False)
        con.close()

        assert len(out) == 1
        assert out.iloc[0]["n_policies"] == 1


# =============================================================
# TEST CLASS 8 — scope helpers (ANALYSIS_STATES / REPORT_SCOPES / PRIMARY_SCOPE)
# =============================================================

class TestScopeHelpers:
    """_scope_label()/_scope_mask() resolve a REPORT_SCOPES/PRIMARY_SCOPE
    entry (single state, list of states, or "NATIONAL") into a label and a
    row mask; _validate_scopes() catches config mistakes early."""

    def _df(self) -> pd.DataFrame:
        return pd.DataFrame({"propertyState": ["FL", "AZ", "TX", "FL"]})

    def test_single_state_label_and_mask(self) -> None:
        assert tr._scope_label("FL") == "FL"
        mask = tr._scope_mask(self._df(), "FL")
        assert mask.tolist() == [True, False, False, True]

    def test_combined_states_label_is_order_independent(self) -> None:
        assert tr._scope_label(["FL", "AZ"]) == "AZ+FL"
        assert tr._scope_label(["AZ", "FL"]) == "AZ+FL"
        mask = tr._scope_mask(self._df(), ["FL", "AZ"])
        assert mask.tolist() == [True, True, False, True]

    def test_national_label_and_mask_is_everything(self) -> None:
        assert tr._scope_label("NATIONAL") == "NATIONAL"
        mask = tr._scope_mask(self._df(), "NATIONAL")
        assert mask.tolist() == [True, True, True, True]

    def test_validate_scopes_rejects_primary_not_in_report_scopes(self, monkeypatch: Any) -> None:
        monkeypatch.setattr(tr, "REPORT_SCOPES", ["FL", "AZ"])
        monkeypatch.setattr(tr, "PRIMARY_SCOPE", ["FL", "AZ"])  # label "AZ+FL", not in REPORT_SCOPES labels
        with pytest.raises(ValueError, match="PRIMARY_SCOPE"):
            tr._validate_scopes()

    def test_validate_scopes_rejects_state_not_loaded(self, monkeypatch: Any) -> None:
        monkeypatch.setattr(tr, "ANALYSIS_STATES", ["FL", "AZ"])
        monkeypatch.setattr(tr, "REPORT_SCOPES", ["FL", "AZ", "TX"])
        monkeypatch.setattr(tr, "PRIMARY_SCOPE", "TX")
        with pytest.raises(ValueError, match="TX"):
            tr._validate_scopes()

    def test_validate_scopes_rejects_national_without_all_states(self, monkeypatch: Any) -> None:
        monkeypatch.setattr(tr, "ANALYSIS_STATES", ["FL", "AZ"])
        monkeypatch.setattr(tr, "REPORT_SCOPES", ["FL", "AZ", "NATIONAL"])
        monkeypatch.setattr(tr, "PRIMARY_SCOPE", "NATIONAL")
        with pytest.raises(ValueError, match="NATIONAL"):
            tr._validate_scopes()

    def test_validate_scopes_passes_for_default_config(self, monkeypatch: Any) -> None:
        monkeypatch.setattr(tr, "ANALYSIS_STATES", ["FL", "AZ"])
        monkeypatch.setattr(tr, "REPORT_SCOPES", ["FL", "AZ", ["FL", "AZ"]])
        monkeypatch.setattr(tr, "PRIMARY_SCOPE", ["FL", "AZ"])
        tr._validate_scopes()  # must not raise

    def test_validate_scopes_passes_for_national_with_all_states(self, monkeypatch: Any) -> None:
        monkeypatch.setattr(tr, "ANALYSIS_STATES", "ALL")
        monkeypatch.setattr(tr, "REPORT_SCOPES", ["FL", "AZ", "NATIONAL"])
        monkeypatch.setattr(tr, "PRIMARY_SCOPE", "NATIONAL")
        tr._validate_scopes()  # must not raise

    def test_expand_report_scopes_passes_through_without_each_state(self, monkeypatch: Any) -> None:
        monkeypatch.setattr(tr, "REPORT_SCOPES", ["FL", "AZ", "TX"])
        assert tr._expand_report_scopes(self._df()) == ["FL", "AZ", "TX"]

    def test_expand_each_state_returns_one_scope_per_present_state(self, monkeypatch: Any) -> None:
        monkeypatch.setattr(tr, "REPORT_SCOPES", ["EACH_STATE", ["FL", "AZ"]])
        expanded = tr._expand_report_scopes(self._df())
        assert expanded == ["AZ", "FL", "TX", ["FL", "AZ"]]

    def test_validate_scopes_allows_each_state_without_analysis_states_all(self, monkeypatch: Any) -> None:
        """EACH_STATE itself needs ANALYSIS_STATES='ALL' to mean anything
        useful, but _validate_scopes() does not hard-require that (its
        membership is only knowable once the panel is loaded) -- it must not
        raise just because EACH_STATE is present."""
        monkeypatch.setattr(tr, "ANALYSIS_STATES", ["FL", "AZ"])
        monkeypatch.setattr(tr, "REPORT_SCOPES", ["EACH_STATE", ["FL", "AZ"]])
        monkeypatch.setattr(tr, "PRIMARY_SCOPE", ["FL", "AZ"])
        tr._validate_scopes()  # must not raise

    def test_validate_scopes_allows_single_state_primary_under_each_state(self, monkeypatch: Any) -> None:
        monkeypatch.setattr(tr, "ANALYSIS_STATES", "ALL")
        monkeypatch.setattr(tr, "REPORT_SCOPES", ["EACH_STATE"])
        monkeypatch.setattr(tr, "PRIMARY_SCOPE", "FL")
        tr._validate_scopes()  # must not raise -- FL is covered by EACH_STATE's expansion
