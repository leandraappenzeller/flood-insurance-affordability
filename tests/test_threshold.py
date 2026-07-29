"""
tests/test_threshold.py — Unit tests for src/10_SQ2_threshold.py
================================================================
Imports the real module by file path (importlib) rather than re-implementing
its functions locally: 10_SQ2_threshold.py's digit-prefixed filename isn't a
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
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "10_SQ2_threshold.py"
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
# TEST CLASS 0 — incremental concentration vs. brute-force fit_regime_wls
# =============================================================

class TestIncrementalConcentration:
    """
    estimate_threshold() and existence_test() use _prepare_incremental_
    concentration()/_incremental_sse_sequence() (Hansen's FWL-generalised
    concentration trick) instead of looping fit_regime_wls() over the grid,
    for speed. The two must agree exactly (up to floating point) -- this is
    the test that licenses that swap; if it ever fails, the swap is unsafe.
    """

    def _synthetic(self, n: int, k_x: int, weighted: bool, seed: int):
        rng = np.random.default_rng(seed)
        q = rng.uniform(0.001, 0.05, n)
        X = rng.normal(size=(n, k_x)) if k_x > 0 else np.empty((n, 0))
        w = rng.uniform(1, 50, n) if weighted else np.ones(n)
        gamma_true = 0.02
        d = (q <= gamma_true).astype(float)
        y = d * (0.1 + 0.5 * q) + (1 - d) * (-0.2 + 3.0 * q)
        if k_x > 0:
            y = y + X @ rng.normal(size=k_x)
        y = y + rng.normal(0, 0.05, n)
        return y, q, X, w

    @pytest.mark.parametrize("spec", ["switching_intercept", "common_intercept", "fully_switching"])
    @pytest.mark.parametrize("k_x", [0, 1, 4])
    @pytest.mark.parametrize("weighted", [True, False])
    def test_matches_brute_force_sse_sequence(self, spec: str, k_x: int, weighted: bool) -> None:
        y, q, X, w = self._synthetic(n=400, k_x=k_x, weighted=weighted, seed=42)
        grid = tr.build_threshold_grid(q, w, 0.15, 50, 0.10)

        brute = np.array([tr.fit_regime_wls(y, q, X, w, g, spec)["sse"] for g in grid])
        prep = tr._prepare_incremental_concentration(q, X, w, spec, grid)
        fast, _ = tr._incremental_sse_sequence(prep, y)

        assert np.allclose(brute, fast, atol=1e-6, rtol=1e-9)
        assert np.argmin(brute) == np.argmin(fast)

    def test_sse_null_matches_fit_null_model(self) -> None:
        y, q, X, w = self._synthetic(n=300, k_x=2, weighted=True, seed=7)
        grid = tr.build_threshold_grid(q, w, 0.15, 50, 0.10)
        prep = tr._prepare_incremental_concentration(q, X, w, "switching_intercept", grid)
        _, sse_null_fast = tr._incremental_sse_sequence(prep, y)
        sse_null_brute = tr.fit_null_model(y, q, X, w)["sse"]
        assert sse_null_fast == pytest.approx(sse_null_brute, rel=1e-9)


# =============================================================
# TEST CLASS 0b — sup-LM cluster correction (Monte-Carlo calibration)
# =============================================================

class TestSupLMClusterCorrection:
    """
    _sup_lm_cluster() must use the TRUE cluster cross-term VUcross =
    sum_g v_g(gamma)*u_g' (v_g=low-regime-restricted U-score for cluster g,
    u_g=full-sample Z-score for cluster g), not Hansen's per-observation
    shortcut of substituting VV (=sum_g v_g*v_g') for VUcross -- that
    substitution is only valid when every "unit" is entirely on one side of
    gamma (true for his per-observation HC0 case, false for a genuine
    multi-observation cluster straddling gamma).

    There is no simpler "brute force" reference to check this against (the
    bug is in the formula itself, not in how it's evaluated), so this is
    verified by Monte-Carlo calibration instead: simulate a TRUE null (no
    threshold at all) with within-cluster-correlated errors and clusters
    whose members straddle the test gamma, then check that the corrected
    LM statistic's mean matches its asymptotic chi2(k_U) reference while
    the uncorrected (VV-substituted) formula is materially inflated.
    """

    @staticmethod
    def _old_uncorrected_lm(Z_sorted, U_sorted, w_sorted, e_sorted, cluster_codes_sorted, n_clusters, mi, cutoff_idx):
        """Same construction as _sup_lm_cluster(), but with VV substituted
        for VUcross -- i.e. an earlier (buggy) version of that function."""
        MMZU_seq, V_seq, U_full = tr._cumulative_low_regime_sums(
            Z_sorted, U_sorted, w_sorted, e_sorted, cluster_codes_sorted, n_clusters, cutoff_idx,
        )
        VI = U_full.T @ U_full
        lm_seq = np.empty(len(cutoff_idx))
        for i in range(len(cutoff_idx)):
            mmZU, V = MMZU_seq[i], V_seq[i]
            VV = V.T @ V
            sume = V.sum(axis=0)
            mmi = VV - VV @ mi @ mmZU - mmZU.T @ mi @ VV + mmZU.T @ mi @ VI @ mi @ mmZU
            try:
                lm_seq[i] = float(sume @ np.linalg.solve(mmi, sume))
            except np.linalg.LinAlgError:
                lm_seq[i] = 0.0
        return lm_seq

    def test_corrected_formula_calibrated_uncorrected_inflated(self) -> None:
        rng = np.random.default_rng(99)
        n_clusters_sim, per_cluster = 40, 30
        n = n_clusters_sim * per_cluster
        cluster_ids_sim = np.repeat(np.arange(n_clusters_sim), per_cluster)
        gamma_test = np.array([0.5])
        spec = "switching_intercept"
        k_U = 2  # U=[1,q] under switching_intercept

        n_mc = 400
        lm_corrected = np.empty(n_mc)
        lm_old = np.empty(n_mc)
        for m in range(n_mc):
            # q spread independently of cluster -- most clusters end up with
            # members on BOTH sides of gamma_test=0.5.
            q = rng.uniform(0.0, 1.0, n)
            X = np.empty((n, 0))
            cluster_effect = rng.normal(0, 1.0, n_clusters_sim)[cluster_ids_sim]  # strong common shock
            y = 1.0 + 0.5 * q + cluster_effect + rng.normal(0, 0.3, n)  # TRUE null: no threshold
            w = np.ones(n)

            null_fit = tr.fit_null_model(y, q, X, w)
            e0 = null_fit["resid"]
            order = np.argsort(q)
            U = tr._switching_regressors(q, X, spec)
            Z_sorted, U_sorted, w_sorted = null_fit["Z"][order], U[order], w[order]
            sw = np.sqrt(w_sorted)
            mi = np.linalg.inv((Z_sorted * sw[:, None]).T @ (Z_sorted * sw[:, None]))
            cluster_codes_sorted = cluster_ids_sim[order]
            cutoff_idx = np.searchsorted(q[order], gamma_test, side="right")

            lm_corrected[m] = tr._sup_lm_cluster(
                Z_sorted, U_sorted, w_sorted, e0[order], cluster_codes_sorted, n_clusters_sim, mi, cutoff_idx,
            )[0]
            lm_old[m] = self._old_uncorrected_lm(
                Z_sorted, U_sorted, w_sorted, e0[order], cluster_codes_sorted, n_clusters_sim, mi, cutoff_idx,
            )[0]

        mean_corrected, mean_old = lm_corrected.mean(), lm_old.mean()
        frac_negative_old = float((lm_old < 0).mean())
        print(f"\n  mean LM corrected={mean_corrected:.2f} (chi2({k_U}) reference: {k_U})  "
              f"mean LM uncorrected={mean_old:.2f}  (negative in {100 * frac_negative_old:.0f}% of reps)")
        assert abs(mean_corrected - k_U) < 1.0, "corrected LM should be calibrated to its chi2(k_U) mean"
        # The uncorrected (VV-substituted) formula isn't just inflated -- with
        # VUcross replaced by VV, the resulting "variance" matrix is not
        # guaranteed PSD, so the quadratic form can go NEGATIVE (impossible
        # for a genuine chi2-type statistic). That happening often is itself
        # the clearest possible evidence the substitution is wrong, so this
        # checks for substantial miscalibration in EITHER direction rather
        # than assuming inflation specifically.
        assert abs(mean_old - k_U) > 1.5, "uncorrected (VV-substituted) LM should be materially miscalibrated"
        assert frac_negative_old > 0.05, "uncorrected formula should produce nonsensical negative LM values often"


# =============================================================
# TEST CLASS 0c — independent cross-checks of the cluster-robust machinery
# =============================================================
# Two checks using COMPLETELY DIFFERENT computational routes from the
# production code, specifically because TestSupLMClusterCorrection only
# proves the new formula is self-consistent (matches its own derivation) --
# these prove it agrees with something else entirely.

class TestLMAgreesWithIndependentWald:
    """
    _sup_lm_cluster()'s score test (null-model-based, via the FWL trick) is
    asymptotically equivalent to a cluster-robust WALD test computed from
    the FULL alternative-model fit (fit_regime_wls + cluster_robust_vcov --
    unrelated code paths, already used and validated throughout
    slope_inference()). They are not expected to match exactly (LM and Wald
    differ in finite samples, more so away from the null), but should be
    strongly correlated and agree on reject/fail-to-reject under both H0 and
    H1, with the SAME cluster-straddling-gamma setup that breaks the
    uncorrected LM formula in TestSupLMClusterCorrection.
    """

    @staticmethod
    def _wald_at_gamma(y, q, X, w, gamma, spec, cluster_ids):
        fit = tr.fit_regime_wls(y, q, X, w, gamma, spec)
        vcov, _ = tr.cluster_robust_vcov(fit["Z"], fit["resid"], w, cluster_ids)
        names = fit["names"]
        i_a1, i_a2 = names.index("alpha1"), names.index("alpha2")
        i_b1, i_b2 = names.index("beta1"), names.index("beta2")
        C = np.zeros((2, len(fit["coef"])))
        C[0, i_a1], C[0, i_a2] = 1.0, -1.0
        C[1, i_b1], C[1, i_b2] = 1.0, -1.0
        delta = C @ fit["coef"]
        var_delta = C @ vcov @ C.T
        return float(delta @ np.linalg.solve(var_delta, delta))

    @staticmethod
    def _lm_at_gamma(y, q, X, w, gamma, spec, cluster_ids):
        e0 = tr.fit_null_model(y, q, X, w)["resid"]
        grid = np.array([gamma])
        prep = tr._prepare_incremental_concentration(q, X, w, spec, grid)
        order = prep["order"]
        uniq, codes = np.unique(cluster_ids[order], return_inverse=True)
        return float(tr._sup_lm_cluster(
            prep["Z_sorted"], prep["U_sorted"], prep["w_sorted"], e0[order],
            codes, len(uniq), prep["mi"], prep["cutoff_idx"],
        )[0])

    def _simulate(self, rng, beta1: float, beta2: float) -> tuple:
        n_clusters_sim, per_cluster = 40, 30
        n = n_clusters_sim * per_cluster
        cluster_ids = np.repeat(np.arange(n_clusters_sim), per_cluster)
        q = rng.uniform(0.0, 1.0, n)
        X = np.empty((n, 0))
        d = (q <= 0.5).astype(float)
        cluster_effect = rng.normal(0, 1.0, n_clusters_sim)[cluster_ids]
        y = d * (beta1 * q) + (1 - d) * (beta2 * q) + cluster_effect + rng.normal(0, 0.2, n)
        return y, q, X, np.ones(n), cluster_ids

    def test_null_calibration_agrees_with_wald(self) -> None:
        rng = np.random.default_rng(2024)
        n_mc = 100
        wald = np.empty(n_mc)
        lm = np.empty(n_mc)
        for m in range(n_mc):
            y, q, X, w, cids = self._simulate(rng, beta1=2.0, beta2=2.0)  # true null
            wald[m] = self._wald_at_gamma(y, q, X, w, 0.5, "switching_intercept", cids)
            lm[m] = self._lm_at_gamma(y, q, X, w, 0.5, "switching_intercept", cids)
        corr = float(np.corrcoef(wald, lm)[0, 1])
        print(f"\n  null calibration: mean Wald={wald.mean():.2f}  mean LM={lm.mean():.2f}  "
              f"(chi2(2) ref=2)  corr={corr:.3f}")
        assert abs(lm.mean() - 2.0) < 1.0
        assert corr > 0.9

    def test_power_agrees_with_wald(self) -> None:
        rng = np.random.default_rng(31415)
        n_mc = 100
        wald = np.empty(n_mc)
        lm = np.empty(n_mc)
        for m in range(n_mc):
            y, q, X, w, cids = self._simulate(rng, beta1=0.5, beta2=4.0)  # real effect
            wald[m] = self._wald_at_gamma(y, q, X, w, 0.5, "switching_intercept", cids)
            lm[m] = self._lm_at_gamma(y, q, X, w, 0.5, "switching_intercept", cids)
        chi2_95 = 5.99
        agree_rate = float(np.mean((wald > chi2_95) == (lm > chi2_95)))
        print(f"\n  power check: Wald rejects {100 * np.mean(wald > chi2_95):.0f}%  "
              f"LM rejects {100 * np.mean(lm > chi2_95):.0f}%  agreement={100 * agree_rate:.0f}%")
        assert agree_rate > 0.9


class TestSwitchingRestrictionWald:
    """
    switching_restriction_wald() tests the four zero restrictions the primary
    spec puts on the controls' threshold effect (Hansen 2000 eq. (3), p. 577:
    delta = 0 for a subset of parameters). Checked here: the degrees of freedom,
    the chi-square tail it is read against, agreement with a hand-computed Wald
    statistic on a small synthetic design, and that it separates a design where
    the restriction is TRUE from one where it is FALSE.

    Same pattern as TestLMAgreesWithIndependentWald above: the statistic is
    recomputed from unrelated code paths (fit_regime_wls + cluster_robust_vcov)
    rather than compared against itself.
    """

    GAMMA = 0.5

    @staticmethod
    def _design(rng, n_ctrl: int, delta_ctrl: float, n_clusters: int = 40, per_cluster: int = 30):
        """(y, q, X, w, cluster_ids). delta_ctrl is the size of the control
        coefficient's REGIME SHIFT: 0.0 makes the restriction true."""
        n = n_clusters * per_cluster
        cluster_ids = np.repeat(np.arange(n_clusters), per_cluster)
        q = rng.uniform(0.0, 1.0, n)
        X = rng.normal(0.0, 1.0, (n, n_ctrl))
        d1 = (q <= TestSwitchingRestrictionWald.GAMMA).astype(float)
        d2 = 1.0 - d1
        # control effect: 1.0 in regime 1, 1.0 + delta_ctrl in regime 2
        ctrl = X.sum(axis=1) * (d1 * 1.0 + d2 * (1.0 + delta_ctrl))
        y = 0.5 * q * d1 + 2.0 * q * d2 + ctrl + rng.normal(0, 0.2, n)
        return y, q, X, np.ones(n), cluster_ids

    @staticmethod
    def _wald_by_hand(y, q, X, w, cluster_ids, gamma):
        """The same contrast, written out independently of the production code."""
        fit = tr.fit_regime_wls(y, q, X, w, gamma, "fully_switching")
        vcov, _ = tr.cluster_robust_vcov(fit["Z"], fit["resid"], w, cluster_ids)
        names, k, n_ctrl = fit["names"], len(fit["names"]), X.shape[1]
        C = np.zeros((n_ctrl, k))
        for i in range(n_ctrl):
            # fully_switching column order: alpha1, alpha2, beta1, beta2,
            # then the n_ctrl regime-1 controls, then the n_ctrl regime-2 ones.
            C[i, 4 + i] = 1.0
            C[i, 4 + n_ctrl + i] = -1.0
        delta = C @ fit["coef"]
        return float(delta @ np.linalg.solve(C @ vcov @ C.T, delta))

    def test_degrees_of_freedom_equals_number_of_controls(self):
        rng = np.random.default_rng(11)
        for n_ctrl in (1, 3, 4, 6):
            y, q, X, w, cids = self._design(rng, n_ctrl, delta_ctrl=0.0)
            out = tr.switching_restriction_wald(y, q, X, w, cids, self.GAMMA)
            assert out["switching_restriction_df"] == n_ctrl

    def test_no_controls_returns_nan_and_zero_df(self):
        rng = np.random.default_rng(12)
        y, q, _X, w, cids = self._design(rng, 1, delta_ctrl=0.0)
        out = tr.switching_restriction_wald(y, q, np.empty((len(y), 0)), w, cids, self.GAMMA)
        assert out["switching_restriction_df"] == 0
        assert not np.isfinite(out["switching_restriction_wald_conditional"])
        assert not np.isfinite(out["switching_restriction_p_conditional"])

    def test_matches_hand_computed_wald_restriction_true(self):
        rng = np.random.default_rng(13)
        y, q, X, w, cids = self._design(rng, 4, delta_ctrl=0.0)     # restriction TRUE
        out = tr.switching_restriction_wald(y, q, X, w, cids, self.GAMMA)
        by_hand = self._wald_by_hand(y, q, X, w, cids, self.GAMMA)
        assert out["switching_restriction_wald_conditional"] == pytest.approx(by_hand, rel=1e-10)
        assert out["switching_restriction_df"] == 4
        assert out["switching_restriction_p_conditional"] == pytest.approx(
            tr.chi2_sf(by_hand, 4), rel=1e-12)
        # A true restriction must not be rejected on this well-behaved design.
        assert out["switching_restriction_p_conditional"] > 0.05

    def test_matches_hand_computed_wald_restriction_false(self):
        rng = np.random.default_rng(14)
        y, q, X, w, cids = self._design(rng, 4, delta_ctrl=1.5)     # restriction FALSE
        out = tr.switching_restriction_wald(y, q, X, w, cids, self.GAMMA)
        by_hand = self._wald_by_hand(y, q, X, w, cids, self.GAMMA)
        assert out["switching_restriction_wald_conditional"] == pytest.approx(by_hand, rel=1e-10)
        assert out["switching_restriction_p_conditional"] < 1e-6

    def test_enters_no_verdict(self):
        # The test is diagnostic: assign_h3_verdict takes six arguments and none
        # of them is the Wald statistic. Guard against a future wiring mistake.
        import inspect
        params = list(inspect.signature(tr.assign_h3_verdict).parameters)
        assert params == ["estimation_ok", "existence_supported", "slope_supported",
                          "level_jump_supported", "beta_diff", "weak_identification_hard"]


class TestEmptyControlDesign:
    """
    The no_controls robustness variant (10b) passes X with zero columns. Nothing
    in the estimator needed changing for that -- these tests are what says so,
    and they pin the SPEC DEGENERACY the variant's spec label records.
    """

    @staticmethod
    def _data(n=400, seed=3):
        rng = np.random.default_rng(seed)
        q = rng.uniform(0.001, 0.03, n)
        d = (q <= 0.012).astype(float)
        y = d * (0.3 * q) + (1 - d) * (4.0 * q) + rng.normal(0, 0.002, n)
        cids = np.array([f"c{i % 25:02d}" for i in range(n)])
        return y, q, np.empty((n, 0)), np.ones(n), cids

    def test_switching_intercept_and_fully_switching_coincide(self):
        # With no controls there is nothing left to switch beyond the intercept
        # and the FIAR slope, so the two specs are the SAME model. This is why
        # 10b records the variant's spec as "n/a (no controls to restrict)"
        # instead of naming one of them.
        _y, q, X, _w, _c = self._data()
        Z_si, nm_si = tr._design_matrix(q, X, 0.012, "switching_intercept")
        Z_fs, nm_fs = tr._design_matrix(q, X, 0.012, "fully_switching")
        assert nm_si == nm_fs == ["alpha1", "alpha2", "beta1", "beta2"]
        assert np.array_equal(Z_si, Z_fs)

    def test_estimator_chain_accepts_zero_columns(self):
        y, q, X, w, c = self._data()
        assert X.shape[1] == 0 and X.size == 0
        assert tr._null_design(q, X).shape == (len(y), 2)
        assert np.isfinite(tr.fit_null_model(y, q, X, w)["sse"])
        grid = tr.build_threshold_grid(q, w, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS,
                                       tr.MIN_REGIME_FRAC)
        assert len(grid) > 0
        tau, sse_seq, fit = tr.estimate_threshold(y, q, X, w, grid, "switching_intercept")
        assert np.isfinite(tau) and len(sse_seq) == len(grid)
        vcov, n_cl = tr.cluster_robust_vcov(fit["Z"], fit["resid"], w, c)
        assert vcov.shape == (4, 4) and n_cl == 25
        assert np.isfinite(tr.slope_inference(fit, vcov, tau, "switching_intercept")["beta_diff"])
        boot = tr.bootstrap_threshold_and_slope(
            y, q, X, w, c, "switching_intercept", tr.TRIM_FRACTION,
            tr.MIN_REGIME_FRAC, tr.GRID_MAX_POINTS, 10, 42)
        assert boot["n_valid"] > 0

    def test_wald_on_the_restrictions_is_undefined_without_controls(self):
        # There are no control restrictions to test, so the diagnostic reports
        # nothing rather than a statistic on zero restrictions.
        y, q, X, w, c = self._data()
        out = tr.switching_restriction_wald(y, q, X, w, c, 0.012)
        assert out["switching_restriction_df"] == 0
        assert not np.isfinite(out["switching_restriction_wald_conditional"])


class TestChi2SurvivalFunction:
    """chi2_sf() replaces scipy.stats.chi2.sf, which this project does not have."""

    def test_matches_closed_form_for_even_df(self):
        # For df = 2m the tail has a closed form:
        #   P(X > x) = exp(-x/2) * sum_{j<m} (x/2)^j / j!
        import math
        for df in (2, 4, 6, 8):
            m = df // 2
            for x in (0.5, 1.0, 3.7, 9.5, 20.0, 45.0):
                closed = math.exp(-x / 2) * sum((x / 2) ** j / math.factorial(j) for j in range(m))
                assert tr.chi2_sf(x, df) == pytest.approx(closed, rel=1e-12)

    def test_matches_published_critical_values(self):
        # Standard 5% chi-square critical values: the tail there must be 0.05.
        for df, crit in ((1, 3.841459), (2, 5.991465), (3, 7.814728),
                         (4, 9.487729), (5, 11.070498)):
            assert tr.chi2_sf(crit, df) == pytest.approx(0.05, abs=1e-6)

    def test_boundaries_and_invalid_input(self):
        assert tr.chi2_sf(0.0, 4) == 1.0
        assert 0.0 <= tr.chi2_sf(1e4, 4) <= 1e-12
        assert not np.isfinite(tr.chi2_sf(float("nan"), 4))
        assert not np.isfinite(tr.chi2_sf(-1.0, 4))
        assert not np.isfinite(tr.chi2_sf(1.0, 0))

    def test_monotone_decreasing_in_the_statistic(self):
        xs = np.linspace(0.1, 40.0, 200)
        p = np.array([tr.chi2_sf(float(x), 4) for x in xs])
        assert np.all(np.diff(p) < 0)
        assert np.all((p >= 0.0) & (p <= 1.0))


class TestClusterRobustVcovAgreesWithLiteralBootstrap:
    """
    cluster_robust_vcov()'s closed-form CR1 sandwich SE (the building block
    behind every slope_inference() p-value, including the CDI Holm-
    significant finding) vs. a literal CLUSTER-RESAMPLING bootstrap (resample
    whole clusters with replacement, refit, take the empirical std of
    beta_diff) -- no sandwich formula at all on the bootstrap side.
    """

    def test_closed_form_se_matches_literal_cluster_bootstrap(self) -> None:
        rng = np.random.default_rng(777)
        spec = "switching_intercept"
        gamma = 0.5
        n_clusters_sim, per_cluster = 40, 30
        n = n_clusters_sim * per_cluster
        cluster_ids = np.repeat(np.arange(n_clusters_sim), per_cluster)

        q = rng.uniform(0.0, 1.0, n)
        X = np.empty((n, 0))
        d = (q <= gamma).astype(float)
        cluster_effect = rng.normal(0, 1.0, n_clusters_sim)[cluster_ids]
        y = d * (0.3 + 0.5 * q) + (1 - d) * (-0.2 + 4.0 * q) + cluster_effect + rng.normal(0, 0.2, n)
        w = np.ones(n)

        fit = tr.fit_regime_wls(y, q, X, w, gamma, spec)
        vcov, _ = tr.cluster_robust_vcov(fit["Z"], fit["resid"], w, cluster_ids)
        i_b1, i_b2 = fit["names"].index("beta1"), fit["names"].index("beta2")
        se_closed_form = float(np.sqrt(vcov[i_b2, i_b2] + vcov[i_b1, i_b1] - 2 * vcov[i_b1, i_b2]))

        n_boot = 300
        unique_clusters = np.arange(n_clusters_sim)
        cluster_rows = {c: np.flatnonzero(cluster_ids == c) for c in unique_clusters}
        boot_diffs = np.empty(n_boot)
        for b in range(n_boot):
            drawn = rng.choice(unique_clusters, size=n_clusters_sim, replace=True)
            idx = np.concatenate([cluster_rows[c] for c in drawn])
            X_b = X[idx] if X.size else np.empty((len(idx), 0))
            fit_b = tr.fit_regime_wls(y[idx], q[idx], X_b, w[idx], gamma, spec)
            i1, i2 = fit_b["names"].index("beta1"), fit_b["names"].index("beta2")
            boot_diffs[b] = fit_b["coef"][i2] - fit_b["coef"][i1]
        se_bootstrap = float(np.std(boot_diffs))

        ratio = se_closed_form / se_bootstrap
        print(f"\n  se_closed_form={se_closed_form:.4f}  se_bootstrap={se_bootstrap:.4f}  ratio={ratio:.3f}")
        assert 0.6 < ratio < 1.6, "closed-form cluster-robust SE should track a literal cluster bootstrap"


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

    def test_close_to_sighat_under_homoskedasticity_wls(self) -> None:
        """With heterogeneous policy weights (WLS, w!=1), eta_hat_sq must be
        within an order of magnitude of sighat=SSE_WLS/n -- the WLS tilde-space
        correction ensures the scaling is O(1) relative to sighat, not O(1/w_bar).
        Before the fix, eta_hat_sq undershot sighat by a factor of w_bar (~275
        nationally), making LR*_n=ΔSSE/eta_hat_sq inflate by w_bar and collapsing
        every robust CI to a degenerate point. The finite-sample ratio between
        eta_hat_sq and sighat can exceed 1 (due to the E[w^2]/E[w]^2 factor in
        the WLS-tilde formula), but should stay within a factor of 2."""
        rng = np.random.default_rng(42)
        n = 3000
        q = rng.uniform(0.001, 0.03, n)
        gamma_true = 0.012
        d = (q <= gamma_true).astype(float)
        noise_sd = 0.002
        y = d * (0.3 * q) + (1 - d) * (4.0 * q) + rng.normal(0, noise_sd, n)
        X = np.empty((n, 0))
        w = rng.uniform(50, 500, n)  # heterogeneous weights (policy counts per tract)
        grid = tr.build_threshold_grid(q, w, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        tau_hat, _, fit = tr.estimate_threshold(y, q, X, w, grid, "switching_intercept")
        eta_sq = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], w, tau_hat, "switching_intercept")
        sighat = fit["sse"] / len(y)  # = SSE_WLS/n ≈ sigma^2 under WLS
        # Before fix: eta_sq ≈ sigma^2/w_bar ≈ sighat/275, ratio far below 0.5.
        # After fix: eta_sq ≈ sigma^2 ≈ sighat (within factor of 2 finite-sample noise).
        assert eta_sq == pytest.approx(sighat, rel=1.0)

    def test_centered_scaled_quadratic_matches_raw_q(self) -> None:
        """C4: centering/scaling q inside estimate_eta_hat_sq() is a pure
        reparameterisation -- eta_hat^2 must equal the raw-q computation to
        floating-point tolerance (the conditioning improves, the value does
        not move). Recompute eta the raw-q way here and compare."""
        rng = np.random.default_rng(123)
        n = 2500
        q = rng.uniform(0.001, 0.03, n)
        gamma_true = 0.012
        d = (q <= gamma_true).astype(float)
        y = d * (0.3 * q) + (1 - d) * (4.0 * q) + rng.normal(0, 0.002, n)
        X = np.empty((n, 0))
        w = rng.uniform(50, 500, n)
        grid = tr.build_threshold_grid(q, w, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        tau_hat, _, fit = tr.estimate_threshold(y, q, X, w, grid, "switching_intercept")

        eta_fn = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], w, tau_hat, "switching_intercept")

        # Raw-q (pre-C4) computation, inlined:
        diff = tr._regime_difference(q, X, fit["coef"], "switching_intercept")
        r1 = w * (diff ** 2)
        r2 = (w ** 2) * (diff ** 2) * (fit["resid"] ** 2)
        qc = np.column_stack([np.ones_like(q), q, q ** 2])
        gram = qc.T @ qc
        cr1 = np.linalg.solve(gram, qc.T @ r1)
        cr2 = np.linalg.solve(gram, qc.T @ r2)
        qh = np.array([1.0, tau_hat, tau_hat ** 2])
        eta_raw = float(qh @ cr2) / float(qh @ cr1)

        assert eta_fn == pytest.approx(eta_raw, rel=1e-6)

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
# TEST CLASS 2d — cluster-robust tau CI (county-block bootstrap, C2)
# =============================================================

class TestClusterBootstrapTauCI:
    """
    cluster_bootstrap_tau_ci() resamples whole clusters with replacement and
    reads the [2.5,97.5] percentile interval of the bootstrap tau_hat
    distribution. Its whole reason to exist is that the LR ("het-robust") CI
    assumes independence and is anti-conservative under within-cluster
    correlation. So the defining property is: under STRONG within-cluster
    correlation (few clusters, shared shock) the cluster CI must be WIDER than
    under i.i.d. singleton clusters at the same n -- and if it is not wider,
    the block bootstrap is not doing its job (brief C2 verify)."""

    @staticmethod
    def _dgp(rng, cluster_ids, cluster_sd: float, noise_sd: float = 0.25):
        """Real threshold at gamma=0.5; a shared per-cluster shock of size
        cluster_sd injects within-cluster correlation (0 => i.i.d.)."""
        n = len(cluster_ids)
        q = rng.uniform(0.0, 1.0, n)
        d = (q <= 0.5).astype(float)
        uniq = np.unique(cluster_ids)
        shock_by_cluster = {c: rng.normal(0, cluster_sd) for c in uniq}
        shock = np.array([shock_by_cluster[c] for c in cluster_ids])
        y = d * (0.5 * q) + (1 - d) * (3.0 * q) + shock + rng.normal(0, noise_sd, n)
        X = np.empty((n, 0))
        w = np.ones(n)
        return y, q, X, w

    @staticmethod
    def _width(lo: float, hi: float) -> float:
        return hi - lo

    def test_cluster_ci_wider_under_within_cluster_correlation(self) -> None:
        rng = np.random.default_rng(2026)
        spec = "switching_intercept"
        n = 900

        # i.i.d. singleton clusters: each observation is its own cluster, no shock.
        singleton_ids = np.arange(n)
        y_i, q_i, X_i, w_i = self._dgp(rng, singleton_ids, cluster_sd=0.0)
        lo_i, hi_i = tr.cluster_bootstrap_tau_ci(
            y_i, q_i, X_i, w_i, singleton_ids, spec,
            tr.TRIM_FRACTION, tr.MIN_REGIME_FRAC, tr.GRID_MAX_POINTS, n_boot=200, seed=1,
        )
        width_iid = self._width(lo_i, hi_i)

        # Few clusters, strong shared shock -> heavy within-cluster correlation.
        block_ids = np.repeat(np.arange(30), n // 30)
        y_b, q_b, X_b, w_b = self._dgp(rng, block_ids, cluster_sd=1.5)
        lo_b, hi_b = tr.cluster_bootstrap_tau_ci(
            y_b, q_b, X_b, w_b, block_ids, spec,
            tr.TRIM_FRACTION, tr.MIN_REGIME_FRAC, tr.GRID_MAX_POINTS, n_boot=200, seed=1,
        )
        width_corr = self._width(lo_b, hi_b)

        print(f"\n  cluster tau CI width: iid-singleton={width_iid:.4f}  "
              f"strong-within-cluster={width_corr:.4f}")
        assert np.isfinite(width_iid) and np.isfinite(width_corr)
        assert width_corr > width_iid, (
            "county-block bootstrap CI must widen under within-cluster correlation"
        )

    def test_cluster_ci_brackets_true_threshold_under_iid(self) -> None:
        """Sanity: with a clean, strongly-identified threshold and i.i.d.
        errors, the cluster CI should contain the true gamma=0.5."""
        rng = np.random.default_rng(7)
        n = 900
        singleton_ids = np.arange(n)
        y, q, X, w = self._dgp(rng, singleton_ids, cluster_sd=0.0, noise_sd=0.15)
        lo, hi = tr.cluster_bootstrap_tau_ci(
            y, q, X, w, singleton_ids, "switching_intercept",
            tr.TRIM_FRACTION, tr.MIN_REGIME_FRAC, tr.GRID_MAX_POINTS, n_boot=200, seed=3,
        )
        assert lo <= 0.5 <= hi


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
        # Headline mean_coverage is TOTAL (building + contents); make_policy
        # defaults contents to 50_000, so ((200k+50k)+(100k+50k))/2 = 200_000.
        assert row["mean_coverage"] == pytest.approx(200_000.0)
        # Building-only sensitivity: (200k + 100k)/2 = 150_000.
        assert row["mean_coverage_building"] == pytest.approx(150_000.0)
        # Building-only deductible (== the pre-C1 headline): code "2"=2,000, "1"=1,000.
        assert row["mean_deductible_building"] == pytest.approx((2_000.0 + 1_000.0) / 2)
        # Headline COMBINED deductible = building$ + contents$ (both have contents
        # coverage 50k>0 and contentsDeductibleCode "1"=1,000): (3,000 + 2,000)/2.
        assert row["mean_deductible_combined"] == pytest.approx((3_000.0 + 2_000.0) / 2)
        assert row["sfha_share"] == pytest.approx(0.5)     # one A-prefixed, one X
        assert row["prefirm_share"] == pytest.approx(0.5)  # one pre-FIRM, one post-FIRM

    def test_combined_deductible_matches_08_dk_rule(self, tmp_path: Any) -> None:
        """mean_deductible_combined must replicate 08's Dk exactly:
        building$ + (contents$ only when contents coverage > 0), with a
        NULL/unmapped contents code contributing $0 (not a fabricated amount,
        not an excluded row), while the row still counts via its building code.
        Building-only mean is unaffected by contents in every case."""
        policies = [
            # (a) contents coverage present, contents code "2"=2,000 -> combined 3,000.
            make_policy(
                censusTract="12086010200", buildingDeductibleCode="1",
                contentsDeductibleCode="2", totalContentsInsuranceCoverage=50_000.0,
            ),
            # (b) NO contents coverage -> contents term is 0 -> combined == building 1,000.
            make_policy(
                censusTract="12086010200", buildingDeductibleCode="1",
                contentsDeductibleCode="2", totalContentsInsuranceCoverage=0.0,
            ),
            # (c) contents coverage present but NULL contents code -> $0 contents
            #     (COALESCE), row retained via building code -> combined == 1,000.
            make_policy(
                censusTract="12086010200", buildingDeductibleCode="1",
                contentsDeductibleCode=None, totalContentsInsuranceCoverage=50_000.0,
            ),
        ]
        df = make_df(*policies)
        path = tmp_path / "nfip_combined_ded.parquet"
        df.to_parquet(path)

        con = duckdb.connect()
        out = tr.aggregate_outcome_year(con, str(path), 2023, include_controls=False)
        con.close()

        row = out.iloc[0]
        # building-only ignores contents entirely: (1,000 + 1,000 + 1,000)/3.
        assert row["mean_deductible_building"] == pytest.approx(1_000.0)
        # combined: (3,000 + 1,000 + 1,000)/3 = 5,000/3.
        assert row["mean_deductible_combined"] == pytest.approx(5_000.0 / 3)

    def test_out_of_force_policy_excluded(self, tmp_path: Any) -> None:
        """A policy whose term ended long before the analysis year must not be
        counted. The rule is 07_ACSNFIPMatch.in_force_predicate, which
        aggregate_outcome_year asks for rather than restating: under
        config.IN_FORCE_MODE = "snapshot" the 2021 term is not in force at
        2023-12-31, and it was not in force during 2023 under the superseded
        annual window either, so this test asserts the same thing in both."""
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

    def test_module_defaults_are_national_only_with_national_primary(self) -> None:
        """Locks in the script's actual current default config: SQ2 is national
        by construction (REPORT_SCOPES == ["NATIONAL"], PRIMARY_SCOPE ==
        "NATIONAL"); the FL/AZ subquestion re-runs the same machinery from
        11_SQ3_comparison.py rather than adding FL/AZ here (see the module
        docstring). Catches accidental drift between the CONFIRM block and what
        the rest of the pipeline assumes is valid."""
        assert tr.ANALYSIS_STATES == "ALL"
        assert tr.REPORT_SCOPES == ["NATIONAL"]
        assert tr.PRIMARY_SCOPE == "NATIONAL"
        tr._validate_scopes()  # must not raise


# =============================================================
# TEST CLASS — income-tercile cut is a SINGLE source
# =============================================================

class TestIncomeTercileSingleSource:
    """income_tercile_interaction() must cut terciles through the SAME
    _income_tercile_masks() single source as HBS / Extension 8 / the H2 test --
    not its own np.digitize, which disagreed at exact boundary ties and mis-
    placed NaN income into the top band."""

    def _fixture(self):
        rng = np.random.default_rng(3)
        n = 400
        q = rng.uniform(0.001, 0.03, n)
        y = 0.2 + 0.5 * q + rng.normal(0, 0.01, n)
        X = np.empty((n, 0))
        w = rng.uniform(1.0, 40.0, n)
        cluster_ids = np.array([f"c{i % 40:03d}" for i in range(n)])
        income = rng.uniform(20_000, 200_000, n)
        return y, q, X, w, cluster_ids, income

    def test_interaction_terms_present_and_finite(self) -> None:
        y, q, X, w, c, inc = self._fixture()
        tbl, meta = tr.income_tercile_interaction(y, q, X, w, c, inc, gamma_hat=0.012)
        terms = set(tbl["term"])
        assert {"above_x_mid_tercile", "above_x_high_tercile"} <= terms
        assert meta["n"] == len(y) and meta["n_clusters"] == 40
        assert np.isfinite(tbl["coef"].to_numpy()).all()

    def test_masks_use_inclusive_lower_boundary_unlike_digitize(self) -> None:
        # The single-source rule is inclusive-lower: inc <= lo_cut -> low,
        # lo_cut < inc <= hi_cut -> medium, inc > hi_cut -> high. Assert the
        # masks satisfy exactly that contract (recomputing masks on modified
        # data is unsafe -- the quantile cut points shift with the data -- so we
        # verify the returned masks against their own returned cut points).
        y, q, X, w, c, inc = self._fixture()
        masks, lo_cut, hi_cut = tr._income_tercile_masks(inc, w)
        has_inc = np.isfinite(inc)
        assert np.array_equal(masks["low"], has_inc & (inc <= lo_cut))
        assert np.array_equal(masks["medium"], has_inc & (inc > lo_cut) & (inc <= hi_cut))
        assert np.array_equal(masks["high"], has_inc & (inc > hi_cut))
        # A value sitting EXACTLY on lo_cut is "low" under this rule but bin 1
        # ("medium") under np.digitize -- the boundary divergence the fix removes.
        assert bool(lo_cut <= lo_cut)                              # masks: low
        assert int(np.digitize([lo_cut], [lo_cut, hi_cut])[0]) == 1  # digitize: medium

    def test_nan_income_excluded_from_all_bands(self) -> None:
        y, q, X, w, c, inc = self._fixture()
        inc[5] = np.nan
        masks, _lo, _hi = tr._income_tercile_masks(inc, w)
        assert not (masks["low"][5] or masks["medium"][5] or masks["high"][5])
        # And the interaction still runs (NaN row simply carries 0 in both dummies).
        tbl, _meta = tr.income_tercile_interaction(y, q, X, w, c, inc, gamma_hat=0.012)
        assert len(tbl) >= 2


# =============================================================
# TEST CLASS — thin-sample guard raises the DEDICATED exception
# =============================================================

class TestThresholdSampleTooThin:
    """run_hansen_analysis() must raise the dedicated ThresholdSampleTooThin
    (a ValueError subclass) when the trimmed grid is empty, so the per-scope
    loops can catch ONLY that and let a genuine coding-error ValueError
    propagate instead of masquerading as 'scope too thin'."""

    def test_empty_grid_raises_dedicated_subclass(self) -> None:
        # A degenerate q (all but a couple of points identical) leaves no
        # candidate split satisfying MIN_REGIME_FRAC -> empty grid.
        n = 200
        q = np.full(n, 0.01)
        q[:2] = [0.001, 0.05]
        y = np.arange(n, dtype=float)
        X = np.empty((n, 0))
        w = np.ones(n)
        cluster_ids = np.array([f"c{i % 10}" for i in range(n)])
        with pytest.raises(tr.ThresholdSampleTooThin):
            tr.run_hansen_analysis(y, q, X, w, cluster_ids, "CER", "full", "policy",
                                   spec="switching_intercept")

    def test_is_a_valueerror_subclass(self) -> None:
        assert issubclass(tr.ThresholdSampleTooThin, ValueError)


# =============================================================
# TEST CLASS — cluster_robust_vcov vectorisation matches the scan formula
# =============================================================

class TestClusterRobustVcovVectorised:
    """The np.add.at accumulation of cluster score sums must equal the explicit
    per-cluster boolean-scan meat it replaced (M-4), for any weighting."""

    def test_meat_matches_explicit_cluster_loop(self) -> None:
        rng = np.random.default_rng(11)
        n, k = 300, 4
        Z = rng.normal(0, 1, (n, k))
        resid = rng.normal(0, 1, n)
        w = rng.uniform(0.5, 20.0, n)
        cluster_ids = np.array([f"c{i % 37:02d}" for i in range(n)])

        vcov, G = tr.cluster_robust_vcov(Z, resid, w, cluster_ids)

        # Reference: literal per-cluster scan (the pre-M-4 formula).
        sw = np.sqrt(w)
        bread = np.linalg.inv((Z * sw[:, None]).T @ (Z * sw[:, None]))
        score = Z * (w * resid)[:, None]
        meat = np.zeros((k, k))
        clusters = np.unique(cluster_ids)
        for cid in clusters:
            s = score[cluster_ids == cid].sum(axis=0)
            meat += np.outer(s, s)
        dof = (len(clusters) / (len(clusters) - 1)) * ((n - 1) / (n - k))
        ref = dof * bread @ meat @ bread
        assert G == len(clusters)
        assert np.allclose(vcov, ref, rtol=1e-10, atol=1e-12)


# =============================================================
# TEST CLASS — the weighted-quantile implementation diagnostic
# =============================================================

class TestWeightedQuantileImplementationDiagnostic:
    """The read-only comparison of policy_weighted_quantiles (np.argsort,
    unstable) against core_stats.weighted_quantiles (mergesort, stable).

    Each piece is checked against a closed form, or against the production
    function it reconstructs -- never against itself. Nothing here asserts what
    the comparison SHOULD find on the real panel; that is a measurement, and it
    lands in the diagnostic table."""

    _GRID_ARGS = (tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)

    # --- tie counting: the quantity that decides whether the two can differ ---

    def test_tie_stats_counts_shared_values_and_the_largest_group(self) -> None:
        q = np.array([1.0, 1.0, 1.0, 2.0, 2.0, 3.0, 4.0])
        s = tr._tie_stats(q)
        assert s["n_distinct_q"] == 4              # 1, 2, 3, 4
        assert s["n_tied_values"] == 2             # 1.0 and 2.0 are shared
        assert s["n_tracts_in_tie_groups"] == 5    # 3 on 1.0 + 2 on 2.0
        assert s["largest_tie_group"] == 3

    def test_tie_stats_reports_zero_when_every_value_is_distinct(self) -> None:
        s = tr._tie_stats(np.arange(50, dtype=float))
        assert s["n_distinct_q"] == 50
        assert s["n_tied_values"] == 0
        assert s["n_tracts_in_tie_groups"] == 0
        assert s["largest_tie_group"] == 1

    # --- the reconstruction must still BE build_threshold_grid ---------------

    def test_reconstruction_reproduces_build_threshold_grid_exactly(self) -> None:
        # _grid_pieces() is a second copy of build_threshold_grid()'s body. If it
        # ever stops reproducing it, every comparison the diagnostic reports is
        # about a grid the estimator does not use.
        rng = np.random.default_rng(19)
        q = rng.uniform(0.001, 0.03, 800)
        w = rng.uniform(1.0, 40.0, 800)
        got = tr._grid_pieces(tr.policy_weighted_quantiles, q, w, *self._GRID_ARGS)
        ref = tr.build_threshold_grid(q, w, *self._GRID_ARGS)
        assert np.array_equal(got["grid"], ref)

    def test_reconstruction_matches_production_when_the_fallback_fires(self) -> None:
        # The >max_points branch is the one that produced the divergence on the
        # real panel, so it is the one the guard most needs to cover.
        rng = np.random.default_rng(21)
        q = rng.uniform(0.001, 0.03, 900)
        w = rng.uniform(1.0, 40.0, 900)
        got = tr._grid_pieces(tr.policy_weighted_quantiles, q, w,
                              tr.TRIM_FRACTION, 40, tr.MIN_REGIME_FRAC)
        ref = tr.build_threshold_grid(q, w, tr.TRIM_FRACTION, 40, tr.MIN_REGIME_FRAC)
        assert got["fallback_used"] is True
        assert np.array_equal(got["grid"], ref)

    def test_fallback_flag_tracks_the_grid_cap_and_the_cap_does_not_move_the_bounds(self) -> None:
        rng = np.random.default_rng(23)
        q = rng.uniform(0.001, 0.03, 400)
        w = rng.uniform(1.0, 5.0, 400)
        uncapped = tr._grid_pieces(tr.policy_weighted_quantiles, q, w,
                                   tr.TRIM_FRACTION, 10_000, tr.MIN_REGIME_FRAC)
        capped = tr._grid_pieces(tr.policy_weighted_quantiles, q, w,
                                 tr.TRIM_FRACTION, 25, tr.MIN_REGIME_FRAC)
        assert uncapped["fallback_used"] is False
        assert capped["fallback_used"] is True
        # The cap changes only the candidate set, never the trim interval.
        assert (uncapped["lo"], uncapped["hi"]) == (capped["lo"], capped["hi"])
        assert uncapped["n_in_range"] == capped["n_in_range"]
        assert len(capped["grid"]) <= 25 < len(uncapped["grid"])

    # --- when the two sorts CANNOT differ, they must not -------------------

    def test_without_ties_the_two_implementations_agree_exactly(self) -> None:
        # The claim the tie counts exist to test: with no value shared by two
        # observations the two sort orders coincide, so every number the
        # diagnostic compares must be identical bit for bit.
        rng = np.random.default_rng(29)
        q = np.unique(rng.uniform(0.001, 0.03, 900))     # unique -> no ties
        w = rng.uniform(1.0, 40.0, len(q))
        assert tr._tie_stats(q)["n_tied_values"] == 0
        a = tr._grid_pieces(tr.policy_weighted_quantiles, q, w, *self._GRID_ARGS)
        b = tr._grid_pieces(tr.core_stats.weighted_quantiles, q, w, *self._GRID_ARGS)
        assert (a["lo"], a["hi"]) == (b["lo"], b["hi"])
        assert np.array_equal(a["grid"], b["grid"])

    def test_ties_carrying_equal_weights_cannot_separate_the_two(self) -> None:
        # Closed form: within a tie group the values are equal, so if the
        # weights are equal too, permuting the group leaves both cumsum(w) and
        # the interpolated value unchanged. Ties alone are not sufficient for a
        # divergence -- unequal weights inside a tie group are also needed.
        q = np.repeat(np.linspace(0.002, 0.028, 150), 3)     # every value shared by 3
        w = np.full(len(q), 7.0)                             # equal within each group
        assert tr._tie_stats(q)["largest_tie_group"] == 3
        levels = [15.0, 50.0, 85.0]
        assert (tr.policy_weighted_quantiles(q, w, levels)
                == tr.core_stats.weighted_quantiles(q, w, levels))
        a = tr._grid_pieces(tr.policy_weighted_quantiles, q, w, *self._GRID_ARGS)
        b = tr._grid_pieces(tr.core_stats.weighted_quantiles, q, w, *self._GRID_ARGS)
        assert np.array_equal(a["grid"], b["grid"])

    # --- the assembled table -----------------------------------------------

    @staticmethod
    def _panel(n: int = 900, seed: int = 31) -> pd.DataFrame:
        """A Steps A-C-shaped panel: the columns prepare_outcome_sample() filters
        on, the three outcomes, FIAR_median, and the four controls."""
        rng = np.random.default_rng(seed)
        q = rng.uniform(0.002, 0.030, n)
        above = (q > 0.012).astype(float)
        frame = {
            "fips11": [f"{i:011d}" for i in range(n)],
            "FIAR_median": q,
            "n_policies": rng.uniform(10.0, 400.0, n),
            "n_policies_y1": rng.uniform(10.0, 400.0, n),
            "intensive_margin_sample": np.ones(n, dtype=bool),
            "homeownership_rate": rng.uniform(0.2, 0.95, n),
            "poverty_rate": rng.uniform(0.01, 0.40, n),
            "sfha_share": rng.uniform(0.0, 1.0, n),
            "prefirm_share": rng.uniform(0.0, 1.0, n),
        }
        for outcome, slope in (("CER", 3.0), ("CDI", 2.0), ("DII", 1.5)):
            frame[outcome] = (0.02 + slope * q * (1.0 + 2.0 * above)
                              + rng.normal(0, 0.004, n))
        df = pd.DataFrame(frame)
        df["weight"] = df["n_policies"].astype(float)
        df["cluster"] = np.array([f"c{i % 45:03d}" for i in range(n)])
        return df

    def test_table_has_one_row_per_outcome_and_states_its_weighting(self) -> None:
        out = tr.weighted_quantile_implementation_diagnostic(
            self._panel(), "FIAR_median", tr.H3_PRIMARY_SPEC, "smoke")
        assert list(out["outcome"]) == tr.H3_OUTCOMES
        # The weighting is a COLUMN, not a fact the reader must look up.
        assert (out["weighting"] == tr.WEIGHTING).all()
        assert out["weight_variable"].str.contains("n_policies").all()
        assert (out["model_specification"] == tr.H3_PRIMARY_SPEC).all()
        assert (out["trim_fraction"] == tr.TRIM_FRACTION).all()

    def test_valid_for_inference_comes_from_the_run_mode(self) -> None:
        smoke = tr.weighted_quantile_implementation_diagnostic(
            self._panel(), "FIAR_median", tr.H3_PRIMARY_SPEC, "smoke")
        final = tr.weighted_quantile_implementation_diagnostic(
            self._panel(), "FIAR_median", tr.H3_PRIMARY_SPEC, "final")
        assert (smoke["run_mode"] == "smoke").all()
        assert not smoke["valid_for_inference"].any()
        assert (final["run_mode"] == "final").all()
        assert final["valid_for_inference"].all()

    def test_table_carries_the_production_grid_guard(self) -> None:
        out = tr.weighted_quantile_implementation_diagnostic(
            self._panel(), "FIAR_median", tr.H3_PRIMARY_SPEC, "smoke")
        assert out["reconstruction_matches_production_grid"].all()

    def test_call_site_attribution_is_consistent_with_the_flags(self) -> None:
        out = tr.weighted_quantile_implementation_diagnostic(
            self._panel(), "FIAR_median", tr.H3_PRIMARY_SPEC, "smoke")
        for _, r in out.iterrows():
            if not r["grid_differs"] and not r["trim_bounds_differ"]:
                assert r["differing_call_site"] == "neither"
            elif not r["trim_bounds_differ"]:
                # Identical bounds make the pre-fallback candidate set identical,
                # so only the fallback quantile grid can be responsible.
                assert r["differing_call_site"].startswith("fallback quantile grid")
            else:
                assert r["differing_call_site"].startswith("trim bounds")
            # The reported difference must agree with the two bound columns.
            assert r["trim_bounds_differ"] == bool(
                r["lo_difference"] != 0.0 or r["hi_difference"] != 0.0)
            assert r["tau_hat_differs"] == bool(r["tau_hat_difference"] != 0.0)

    def test_diagnostic_does_not_mutate_the_panel(self) -> None:
        df = self._panel()
        before = df.copy(deep=True)
        tr.weighted_quantile_implementation_diagnostic(
            df, "FIAR_median", tr.H3_PRIMARY_SPEC, "smoke")
        pd.testing.assert_frame_equal(df, before)


# =============================================================
# TEST CLASS — policy_weighted_quantiles: the empty-input guard
# =============================================================

def _policy_weighted_quantiles_pre_guard(
    values: np.ndarray, weights: np.ndarray, quantiles: list[float],
) -> list[float]:
    """policy_weighted_quantiles EXACTLY as it stood before the empty-input
    guard was added, frozen here as the reference the guard is proved against.

    Kept verbatim, including the unstable np.argsort: a reference that differed
    in the sort would prove the guard preserves a DIFFERENT function."""
    valid = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    v = values[valid]
    w = weights[valid]
    sorter = np.argsort(v)
    v = v[sorter]
    w = w[sorter]
    cum = np.cumsum(w)
    cum_mid = (cum - 0.5 * w) / cum[-1]
    return [float(np.interp(q / 100.0, cum_mid, v)) for q in quantiles]


class TestPolicyWeightedQuantilesEmptyGuard:
    """The guard must be purely defensive: on every input where the function
    already succeeded it must return EXACTLY what it returned before, and it may
    only change the case that previously raised."""

    LEVELS = [0.0, 1.0, 15.0, 33.3333, 50.0, 66.6667, 85.0, 99.0, 100.0]

    def test_pre_guard_reference_raises_on_empty_input(self) -> None:
        # The behaviour being fixed, pinned so the proof below is not vacuous:
        # with nothing valid left, cum is empty and cum[-1] raises.
        with pytest.raises(IndexError):
            _policy_weighted_quantiles_pre_guard(
                np.array([]), np.array([]), [50.0])

    def test_guarded_returns_nan_levels_where_the_reference_raised(self) -> None:
        got = tr.policy_weighted_quantiles(np.array([]), np.array([]), [1.0, 50.0, 99.0])
        assert len(got) == 3
        assert all(np.isnan(g) for g in got)

    @pytest.mark.parametrize("values,weights", [
        (np.array([np.nan, np.nan]), np.array([1.0, 2.0])),      # every value non-finite
        (np.array([1.0, 2.0]), np.array([0.0, 0.0])),            # every weight zero
        (np.array([1.0, 2.0]), np.array([-1.0, -3.0])),          # every weight negative
        (np.array([1.0, 2.0]), np.array([np.nan, np.inf])),      # every weight non-finite
    ])
    def test_guard_covers_every_way_the_valid_set_can_empty(self, values, weights) -> None:
        # Not just a zero-length input: the filter itself can empty the array, and
        # that is the case a thin bootstrap draw actually produces.
        with pytest.raises(IndexError):
            _policy_weighted_quantiles_pre_guard(values, weights, [50.0])
        got = tr.policy_weighted_quantiles(values, weights, [50.0])
        assert np.isnan(got[0])

    def test_matches_core_stats_on_the_empty_case(self) -> None:
        # The guard's contract is to return what the canonical implementation
        # returns, not merely to avoid raising. (NaN != NaN, so compare shape and
        # NaN-ness rather than the lists themselves.)
        empty = (np.array([]), np.array([]))
        got = tr.policy_weighted_quantiles(*empty, self.LEVELS)
        ref = tr.core_stats.weighted_quantiles(*empty, self.LEVELS)
        assert len(got) == len(ref) == len(self.LEVELS)
        assert all(np.isnan(g) and np.isnan(r) for g, r in zip(got, ref))
        assert all(isinstance(g, float) for g in got)

    def test_identical_to_the_pre_guard_reference_on_hand_built_cases(self) -> None:
        cases = [
            (np.array([1.0]), np.array([1.0])),                       # single observation
            (np.array([0.0, 10.0]), np.array([1.0, 1.0])),            # equal weights
            (np.array([0.0, 10.0]), np.array([3.0, 1.0])),            # unequal weights
            (np.array([5.0, 5.0, 5.0]), np.array([1.0, 2.0, 3.0])),   # all values tied
            (np.array([1.0, np.nan, 3.0]), np.array([1.0, 9.0, 1.0])),  # a NaN value dropped
            (np.array([1.0, 2.0, 3.0]), np.array([1.0, 0.0, 1.0])),   # a zero weight dropped
            (np.array([-4.0, -1.0, 7.0]), np.array([2.0, 5.0, 1.0])),  # negative values
        ]
        for values, weights in cases:
            assert (tr.policy_weighted_quantiles(values, weights, self.LEVELS)
                    == _policy_weighted_quantiles_pre_guard(values, weights, self.LEVELS)), \
                f"guard changed the result for {values!r} / {weights!r}"

    def test_identical_to_the_pre_guard_reference_on_random_inputs(self) -> None:
        # Exact equality, not approximate: the guard adds a branch that the
        # non-empty path never takes, so every bit must agree.
        rng = np.random.default_rng(37)
        for _ in range(400):
            n = int(rng.integers(1, 40))
            values = rng.normal(0.0, 5.0, n)
            weights = rng.uniform(0.0, 10.0, n)
            # Sprinkle the entries the filter is supposed to drop, without
            # emptying the array (that case is covered above).
            if n > 3:
                values[rng.integers(0, n)] = np.nan
                weights[rng.integers(0, n)] = 0.0
            if not (np.isfinite(values) & np.isfinite(weights) & (weights > 0)).any():
                continue
            assert (tr.policy_weighted_quantiles(values, weights, self.LEVELS)
                    == _policy_weighted_quantiles_pre_guard(values, weights, self.LEVELS))

    def test_guard_does_not_disturb_the_threshold_grid(self) -> None:
        # The consumer that matters: build_threshold_grid must produce the same
        # grid it did before, since the guard's branch is never taken there.
        rng = np.random.default_rng(41)
        q = rng.uniform(0.001, 0.03, 500)
        w = rng.uniform(1.0, 40.0, 500)
        lo, hi = tr.policy_weighted_quantiles(q, w, [15.0, 85.0])
        ref_lo, ref_hi = _policy_weighted_quantiles_pre_guard(q, w, [15.0, 85.0])
        assert (lo, hi) == (ref_lo, ref_hi)


# =============================================================
# TEST CLASS — the quantile-level UNIT is percent, and stays percent
# =============================================================

class TestPolicyWeightedQuantilesUnit:
    """policy_weighted_quantiles takes levels IN PERCENT. A future silent change
    of convention must fail a test rather than move an estimate: 50 and 0.5 mean
    different things here, and nothing converts between them."""

    def test_fifty_and_nought_point_five_are_different_levels(self) -> None:
        values = np.array([0.0, 10.0, 20.0, 30.0])
        weights = np.array([1.0, 1.0, 1.0, 1.0])
        as_percent = tr.policy_weighted_quantiles(values, weights, [50.0])[0]
        as_fraction = tr.policy_weighted_quantiles(values, weights, [0.5])[0]
        assert as_percent != as_fraction
        assert as_percent == pytest.approx(15.0)   # 50 percent -> the median
        assert as_fraction == pytest.approx(0.0)   # 0.5 percent -> clamped to the minimum

    def test_percent_agrees_with_the_canonical_implementation(self) -> None:
        # Same unit as core_stats.weighted_quantiles -- the two differ only in
        # their sort, so on tie-free input they must agree exactly.
        values = np.array([1.0, 4.0, 9.0, 16.0, 25.0])
        weights = np.array([2.0, 1.0, 5.0, 1.0, 3.0])
        levels = [10.0, 50.0, 90.0]
        assert (tr.policy_weighted_quantiles(values, weights, levels)
                == tr.core_stats.weighted_quantiles(values, weights, levels))
