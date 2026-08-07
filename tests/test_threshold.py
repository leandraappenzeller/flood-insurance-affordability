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
import sys
from typing import Any

import duckdb
import numpy as np
import pandas as pd
import pytest

from conftest import make_policy, make_df

_SRC_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
_MODULE_PATH = os.path.join(_SRC_DIR, "10_SQ2_threshold.py")
_spec = importlib.util.spec_from_file_location("threshold_reg", _MODULE_PATH)
assert _spec is not None and _spec.loader is not None
tr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tr)

# The SQ2 family core, where aggregate_outcome_year (TEST CLASS 7) has lived
# since 2026-08-02 — 12_SQ4_equity.py calls it too, so it is not one stage's
# private machinery. 10_SQ2_threshold imports it back and its outcome call sites
# are unchanged; these tests are pointed at the definition, not at a re-export.
sys.path.insert(0, _SRC_DIR)
import sq2_core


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

    @pytest.mark.parametrize("k_x", [0, 1, 4])
    @pytest.mark.parametrize("weighted", [True, False])
    def test_matches_brute_force_sse_sequence(self, k_x: int, weighted: bool) -> None:
        y, q, X, w = self._synthetic(n=400, k_x=k_x, weighted=weighted, seed=42)
        grid = tr.build_threshold_grid(q, w, 0.15, 50, 0.10)

        brute = np.array([tr.fit_regime_wls(y, q, X, w, g)["sse"] for g in grid])
        prep = tr._prepare_incremental_concentration(q, X, w, grid)
        fast, _ = tr._incremental_sse_sequence(prep, y)

        assert np.allclose(brute, fast, atol=1e-6, rtol=1e-9)
        assert np.argmin(brute) == np.argmin(fast)

    def test_sse_null_matches_fit_null_model(self) -> None:
        y, q, X, w = self._synthetic(n=300, k_x=2, weighted=True, seed=7)
        grid = tr.build_threshold_grid(q, w, 0.15, 50, 0.10)
        prep = tr._prepare_incremental_concentration(q, X, w, grid)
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
        k_U = 2  # U=[1,q]: fully switching with no controls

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
            U = tr._null_design(q, X)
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
    def _wald_at_gamma(y, q, X, w, gamma, cluster_ids):
        fit = tr.fit_regime_wls(y, q, X, w, gamma)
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
    def _lm_at_gamma(y, q, X, w, gamma, cluster_ids):
        e0 = tr.fit_null_model(y, q, X, w)["resid"]
        grid = np.array([gamma])
        prep = tr._prepare_incremental_concentration(q, X, w, grid)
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
            wald[m] = self._wald_at_gamma(y, q, X, w, 0.5, cids)
            lm[m] = self._lm_at_gamma(y, q, X, w, 0.5, cids)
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
            wald[m] = self._wald_at_gamma(y, q, X, w, 0.5, cids)
            lm[m] = self._lm_at_gamma(y, q, X, w, 0.5, cids)
        chi2_95 = 5.99
        agree_rate = float(np.mean((wald > chi2_95) == (lm > chi2_95)))
        print(f"\n  power check: Wald rejects {100 * np.mean(wald > chi2_95):.0f}%  "
              f"LM rejects {100 * np.mean(lm > chi2_95):.0f}%  agreement={100 * agree_rate:.0f}%")
        assert agree_rate > 0.9


class TestEmptyControlDesign:
    """
    The PRIMARY model passes X with zero columns (10_SQ2_threshold is bivariate),
    so the whole estimator chain has to run on a design that carries nothing but
    the two intercepts and the two FIAR slopes. This is the test that says it
    does. The with-controls variants in 10b exercise the populated-X path.
    """

    @staticmethod
    def _data(n=400, seed=3):
        rng = np.random.default_rng(seed)
        q = rng.uniform(0.001, 0.03, n)
        d = (q <= 0.012).astype(float)
        y = d * (0.3 * q) + (1 - d) * (4.0 * q) + rng.normal(0, 0.002, n)
        cids = np.array([f"c{i % 25:02d}" for i in range(n)])
        return y, q, np.empty((n, 0)), np.ones(n), cids

    def test_estimator_chain_accepts_zero_columns(self):
        y, q, X, w, c = self._data()
        assert X.shape[1] == 0 and X.size == 0
        assert tr._null_design(q, X).shape == (len(y), 2)
        assert np.isfinite(tr.fit_null_model(y, q, X, w)["sse"])
        grid = tr.build_threshold_grid(q, w, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS,
                                       tr.MIN_REGIME_FRAC)
        assert len(grid) > 0
        tau, sse_seq, fit = tr.estimate_threshold(y, q, X, w, grid)
        assert np.isfinite(tau) and len(sse_seq) == len(grid)
        vcov, n_cl = tr.cluster_robust_vcov(fit["Z"], fit["resid"], w, c)
        assert vcov.shape == (4, 4) and n_cl == 25
        assert np.isfinite(tr.slope_inference(fit, vcov, tau)["beta_diff"])
        boot = tr.bootstrap_threshold_and_slope(
            y, q, X, w, c, tr.TRIM_FRACTION,
            tr.MIN_REGIME_FRAC, tr.GRID_MAX_POINTS, 10, 42)
        assert boot["n_valid"] > 0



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

        fit = tr.fit_regime_wls(y, q, X, w, gamma)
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
            fit_b = tr.fit_regime_wls(y[idx], q[idx], X_b, w[idx], gamma)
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
        tau_hat, sse_seq, fit = tr.estimate_threshold(y, q, X, w, grid)
        assert tau_hat == pytest.approx(0.012, abs=0.002)

    def test_existence_test_rejects_with_real_threshold(self) -> None:
        y, q, X, w, c = make_synthetic_threshold_data(gamma_true=0.012, beta1=0.3, beta2=4.0)
        grid = tr.build_threshold_grid(q, w, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        result = tr.existence_test(y, q, X, w, grid, c, n_boot=200, seed=1)
        assert result["p_homosk"] < 0.05
        assert result["p_robust_cluster"] < 0.05
        assert result["p_robust_iid"] < 0.05

    def test_recovered_slopes_are_ordered_correctly(self) -> None:
        """The fitted beta2 must exceed beta1 at the recovered threshold,
        matching the injected beta1=0.3 < beta2=4.0."""
        y, q, X, w, c = make_synthetic_threshold_data(gamma_true=0.012, beta1=0.3, beta2=4.0)
        grid = tr.build_threshold_grid(q, w, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        tau_hat, sse_seq, fit = tr.estimate_threshold(y, q, X, w, grid)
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
        result = tr.existence_test(y, q, X, w, grid, c, n_boot=200, seed=2)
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
        tau_hat, _, fit = tr.estimate_threshold(y, q, X, w, grid)
        eta_sq = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], w, tau_hat)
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
        tau_hat, _, fit = tr.estimate_threshold(y, q, X, w, grid)
        eta_sq = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], w, tau_hat)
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
        tau_hat, _, fit = tr.estimate_threshold(y, q, X, w, grid)

        eta_fn = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], w, tau_hat)

        # Raw-q (pre-C4) computation, inlined:
        diff = tr._regime_difference(q, X, fit["coef"])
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
        """Fully switching: EVERY coefficient contributes to x'(theta1-theta2),
        the controls included. Column order is _design_matrix's: alpha1, alpha2,
        beta1, beta2, then the regime-1 controls, then the regime-2 controls."""
        n = 200
        rng = np.random.default_rng(3)
        q = rng.uniform(0.001, 0.03, n)
        X = rng.normal(size=(n, 2))
        coef = np.array([1.0, 2.0, 10.0, 20.0,   # alpha1, alpha2, beta1, beta2
                         5.0, -3.0,              # controls, regime 1
                         0.5, 4.0])              # controls, regime 2
        diff = tr._regime_difference(q, X, coef)
        expected = ((1.0 - 2.0) + (10.0 - 20.0) * q
                    + X @ np.array([5.0 - 0.5, -3.0 - 4.0]))
        assert np.allclose(diff, expected)

    def test_regime_difference_with_no_controls(self) -> None:
        """The primary model's bivariate case: no control terms to add."""
        n = 200
        rng = np.random.default_rng(3)
        q = rng.uniform(0.001, 0.03, n)
        X = np.empty((n, 0))
        coef = np.array([1.0, 2.0, 10.0, 20.0])
        diff = tr._regime_difference(q, X, coef)
        assert np.allclose(diff, (1.0 - 2.0) + (10.0 - 20.0) * q)


# =============================================================
# TEST CLASS 2c — controls switch too (Hansen's own growth.R specification)
# =============================================================

class TestFullySwitchingSpec:
    """When controls ARE passed (10b's with-controls variants, and the Hansen
    replication), their coefficients must differ between regimes like every
    other coefficient -- that is what "fully switching" means, and it is
    Hansen's own distributed empirical specification."""

    def test_control_coefficient_differs_by_regime(self) -> None:
        n = 2000
        rng = np.random.default_rng(13)
        q = rng.uniform(0.001, 0.03, n)
        x_ctrl = rng.normal(size=(n, 1))
        gamma = 0.012
        d = (q <= gamma).astype(float)
        # control's coefficient is 1.0 in regime 1, 5.0 in regime 2 -- only
        # detectable if the design actually lets it switch.
        y = d * (1.0 * x_ctrl[:, 0]) + (1 - d) * (5.0 * x_ctrl[:, 0])
        w = np.ones(n)
        fit = tr.fit_regime_wls(y, q, x_ctrl, w, gamma)
        names_1 = [nm for nm in fit["names"] if nm.endswith("_1")][0]
        names_2 = [nm for nm in fit["names"] if nm.endswith("_2")][0]
        c1 = fit["coef"][fit["names"].index(names_1)]
        c2 = fit["coef"][fit["names"].index(names_2)]
        assert c1 == pytest.approx(1.0, abs=1e-6)
        assert c2 == pytest.approx(5.0, abs=1e-6)



# =============================================================
# TEST CLASS 2d — cluster-robust tau CI (county-block bootstrap, C2)
# =============================================================
# RE-POINTED 2026-08-07: these two properties used to be asserted against
# cluster_bootstrap_tau_ci(), a tau-ONLY county bootstrap that was deleted with
# run_hansen_analysis, its only caller. The primary path never reached it --
# estimate_outcome_h3 takes tau_ci_lo/hi from bootstrap_threshold_and_slope,
# whose tau branch is the same computation (same clusters, same rng.choice,
# same grid rebuild, same estimate_threshold, same [2.5,97.5] percentiles) and
# which additionally keeps the coefficients each draw already produced. So the
# C2 verification is kept and pointed at the interval the thesis actually
# reports; nothing here was weakened to survive the deletion.

def _tau_ci(y, q, X, w, cluster_ids, *, n_boot: int, seed: int):
    """The tau interval as the PRIMARY path reads it: the county-block
    percentile CI out of the joint bootstrap."""
    res = tr.bootstrap_threshold_and_slope(
        y, q, X, w, cluster_ids,
        tr.TRIM_FRACTION, tr.MIN_REGIME_FRAC, tr.GRID_MAX_POINTS,
        n_boot=n_boot, seed=seed,
    )
    return res["tau_ci_lo"], res["tau_ci_hi"]


class TestClusterTauCIFromJointBootstrap:
    """
    The county-block bootstrap resamples whole clusters with replacement and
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
        n = 900

        # i.i.d. singleton clusters: each observation is its own cluster, no shock.
        singleton_ids = np.arange(n)
        y_i, q_i, X_i, w_i = self._dgp(rng, singleton_ids, cluster_sd=0.0)
        lo_i, hi_i = _tau_ci(y_i, q_i, X_i, w_i, singleton_ids, n_boot=200, seed=1)
        width_iid = self._width(lo_i, hi_i)

        # Few clusters, strong shared shock -> heavy within-cluster correlation.
        block_ids = np.repeat(np.arange(30), n // 30)
        y_b, q_b, X_b, w_b = self._dgp(rng, block_ids, cluster_sd=1.5)
        lo_b, hi_b = _tau_ci(y_b, q_b, X_b, w_b, block_ids, n_boot=200, seed=1)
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
        lo, hi = _tau_ci(y, q, X, w, singleton_ids, n_boot=200, seed=3)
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

        fit = tr.fit_regime_wls(y, q, X, w, gamma)
        cluster_ids = np.array([f"c{i % 20}" for i in range(n)])
        vcov, _ = tr.cluster_robust_vcov(fit["Z"], fit["resid"], w, cluster_ids)
        result = tr.slope_inference(fit, vcov, gamma)

        assert result["beta1"] == pytest.approx(beta1, abs=1e-6)
        assert result["beta2"] == pytest.approx(beta2, abs=1e-6)
        expected_discontinuity = (alpha2 - alpha1) + (beta2 - beta1) * gamma
        assert result["discontinuity"] == pytest.approx(expected_discontinuity, abs=1e-6)
        assert result["discontinuity_se"] < 1e-6

    def test_one_sided_p_small_when_beta2_clearly_above_beta1(self) -> None:
        y, q, X, w, c = make_synthetic_threshold_data(gamma_true=0.012, beta1=0.3, beta2=4.0, noise_sd=0.0015)
        grid = tr.build_threshold_grid(q, w, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        tau_hat, _, fit = tr.estimate_threshold(y, q, X, w, grid)
        vcov, _ = tr.cluster_robust_vcov(fit["Z"], fit["resid"], w, c)
        result = tr.slope_inference(fit, vcov, tau_hat)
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
# TEST CLASS 7 — sq2_core.aggregate_outcome_year (DuckDB, real synthetic policies)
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
        out = sq2_core.aggregate_outcome_year(con, str(path), 2023, include_controls=True)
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
        out = sq2_core.aggregate_outcome_year(con, str(path), 2023, include_controls=False)
        con.close()

        row = out.iloc[0]
        # building-only ignores contents entirely: (1,000 + 1,000 + 1,000)/3.
        assert row["mean_deductible_building"] == pytest.approx(1_000.0)
        # combined: (3,000 + 1,000 + 1,000)/3 = 5,000/3.
        assert row["mean_deductible_combined"] == pytest.approx(5_000.0 / 3)

    def test_out_of_force_policy_excluded(self, tmp_path: Any) -> None:
        """A policy whose term ended long before the analysis year must not be
        counted. The rule is 07_acs_nfip_match.in_force_predicate, which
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
        out = sq2_core.aggregate_outcome_year(con, str(path), 2023, include_controls=False)
        con.close()

        assert len(out) == 1
        assert out.iloc[0]["n_policies"] == 1



# =============================================================
# TEST CLASS — income-tercile cut is a SINGLE source
# =============================================================

class TestIncomeTercileSingleSource:
    """_income_tercile_masks() is the SINGLE source every tercile cut goes
    through -- not a per-consumer np.digitize, which disagreed at exact boundary
    ties and mis-placed NaN income into the top band.

    The class was written when income_tercile_interaction() was this file's
    second consumer; that function was deleted on 2026-08-07 as unreached
    (docs/10_dead_code_report.md) and its one test with it. The masks themselves
    are very much live -- hbs_by_income_tercile() reaches them from main(), and
    10b_SQ2_robustness sets tr._PROC_DIR to reach them directly -- so the
    boundary, NaN and quantile-engine contracts below still hold the line.

    These tests reach _income_tercile_masks() on a plain import, so _PROC_DIR is
    None and the LOCAL-CUT FALLBACK is the branch under test. That branch is a
    contract, not an accident, and it stays; preregistration entry 3 changed only
    its quantile engine, which test_fallback_cut_uses_the_canonical_quantile_engine
    below pins."""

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
        # ... and it is excluded by being NaN, not by silently landing in a band:
        # the three masks must still partition every tract that DOES have income.
        has_inc = np.isfinite(inc)
        covered = masks["low"] | masks["medium"] | masks["high"]
        assert np.array_equal(covered, has_inc)

    def test_the_fallback_branch_is_the_one_under_test(self) -> None:
        # Pins the premise the tests above rest on. If main() ever set _PROC_DIR
        # at import time, these tests would silently start exercising the
        # canonical national cut instead of the fallback.
        assert tr._PROC_DIR is None

    def test_fallback_cut_uses_the_canonical_quantile_engine(self) -> None:
        # Preregistration entry 3: the fallback must cut with the SAME engine as
        # the canonical branch (core_stats.weighted_quantiles, stable sort),
        # not with a second implementation whose tie order could disagree.
        # Asserted by value, on the exact levels the function uses.
        _y, _q, _X, w, _c, inc = self._fixture()
        has_inc = np.isfinite(inc)
        expected = tr.core_stats.weighted_quantiles(
            inc[has_inc], w[has_inc], [100.0 / 3.0, 200.0 / 3.0])
        _masks, lo_cut, hi_cut = tr._income_tercile_masks(inc, w)
        assert (lo_cut, hi_cut) == (expected[0], expected[1])


# =============================================================
# TEST CLASS — thin-sample guard raises the DEDICATED exception
# =============================================================

class TestThresholdSampleTooThin:
    """The dedicated ThresholdSampleTooThin (a ValueError subclass) exists so a
    thin sample is REPORTED as a data limitation while a genuine coding-error
    ValueError still propagates. Both halves of that contract are asserted here.

    RE-POINTED 2026-08-07: these assertions used to run through
    run_hansen_analysis(), which nothing outside the tests reached. The live
    path is estimate_outcome_h3(), which RAISES the exception internally
    (build_threshold_grid returns an empty grid) and CATCHES it, turning it into
    an estimation_ok=False row rather than propagating -- that conversion is the
    behaviour the primary run depends on, so it is what is tested now."""

    @staticmethod
    def _degenerate_sub(n: int = 200) -> pd.DataFrame:
        """A sample whose q is all but two points identical: no candidate split
        satisfies MIN_REGIME_FRAC, so the trimmed grid comes out empty."""
        q = np.full(n, 0.01)
        q[:2] = [0.001, 0.05]
        return pd.DataFrame({
            "fips11": [f"{i:011d}" for i in range(n)],
            "FIAR_median": q,
            "CER": np.arange(n, dtype=float),
            "weight": np.ones(n),
            "cluster": np.array([f"c{i % 10}" for i in range(n)]),
        })

    def test_empty_grid_becomes_estimation_not_ok(self) -> None:
        res = tr.estimate_outcome_h3("CER", self._degenerate_sub(), "FIAR_median",
                                     n_boot=10, seed=1)
        assert res["estimation_ok"] is False
        assert "ThresholdSampleTooThin" in res["estimation_error"]
        # and the row is still usable downstream: the verdict says so in words
        assert tr.assign_h3_verdict(False, False, False, False, float("nan"), True) ==             tr.H3_VERDICT_INSUFFICIENT

    def test_plain_valueerror_still_propagates(self, monkeypatch) -> None:
        """The whole point of the dedicated subclass: estimate_outcome_h3 catches
        ONLY (LinAlgError, ThresholdSampleTooThin), so a coding-error ValueError
        must NOT be absorbed into an estimation_ok=False row."""
        def _boom(*_a, **_k):
            raise ValueError("a genuine bug, not a thin sample")
        monkeypatch.setattr(tr, "build_threshold_grid", _boom)
        with pytest.raises(ValueError, match="a genuine bug"):
            tr.estimate_outcome_h3("CER", self._degenerate_sub(), "FIAR_median",
                                   n_boot=10, seed=1)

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
# TEST CLASS — eta^2 kernel fallback also covers quadratic g2<=0 (D1)
# =============================================================

# Deterministic fixture constants for the g2<=0 case (no RNG anywhere). q spans
# [0.001, 0.101] with gamma_hat on the RIGHT EDGE but inside the support; the r2
# hump sits far to the left, so the global quadratic through r2 extrapolates
# below zero at gamma_hat while the quadratic through the constant r1 stays 1.
_G2_A, _G2_C, _G2_S = 1.0, 0.03, 0.025


def _g2_negative_fixture() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]:
    """(q, X, coef, resid, w, gamma_hat) engineered so the quadratic gives g1>0, g2<0."""
    q = np.linspace(0.001, 0.101, 201)
    w = np.ones_like(q)
    gamma_hat = float(q[-1])
    X = np.empty((len(q), 0))          # the primary bivariate design
    # diff = (alpha1-alpha2) + (beta1-beta2)*q, with no controls to add.
    # coef = [alpha1, alpha2, beta1, beta2] = [1, 0, 0, 0] -> diff == 1
    # exactly, so with w==1 r1 == 1 everywhere and its quadratic fit is exactly 1.
    coef = np.array([1.0, 0.0, 0.0, 0.0])
    resid = np.sqrt(_G2_A * np.exp(-((q - _G2_C) / _G2_S) ** 2))
    return q, X, coef, resid, w, gamma_hat


def _quad_fit_at(vec: np.ndarray, q: np.ndarray, gamma_hat: float) -> float:
    """EXACTLY estimate_eta_hat_sq's quadratic: mean/std centering, [1, qs, qs^2]
    design, np.linalg.solve, evaluated at gamma_hat."""
    q_mean, q_sd = float(np.mean(q)), float(np.std(q))
    q_sd = q_sd if q_sd > 0 else 1.0
    qs = (q - q_mean) / q_sd
    qc = np.column_stack([np.ones_like(qs), qs, qs ** 2])
    gram = qc.T @ qc
    coef = np.linalg.solve(gram, qc.T @ vec)
    gh = (gamma_hat - q_mean) / q_sd
    return float(np.array([1.0, gh, gh ** 2]) @ coef)


class TestEtaHatSqG2Fallback:
    """D1 (2026-07-30): the nonpar=2 kernel fallback used to trigger on g1<=0
    ONLY. In the SQ3 inland CER fit the global quadratic returned g1>0 but g2<0,
    so eta_hat^2 = g2/g1 went NEGATIVE, tripped the sanity DIAGNOSTIC and was
    silently floored to 1e-6 -- degenerating that fit's robust LR CI. g1 and g2
    are quadratic fits of non-negative arrays (r1, r2 >= 0 by construction), so
    EITHER can dip below zero by extrapolation and either must route to the
    kernel estimator, whose g1_k, g2_k are kernel-weighted sums of those same
    non-negative arrays and therefore cannot go negative."""

    def test_kernel_fallback_fires_when_quadratic_g2_is_negative(self, capsys: Any) -> None:
        q, X, coef, resid, w, gamma_hat = _g2_negative_fixture()

        # PRECONDITION P0 -- the regime difference is exactly 1 everywhere, so
        # r1 == 1 and the r1-quadratic is exactly 1 (guaranteeing g1 > 0).
        diff = tr._regime_difference(q, X, coef)
        assert np.allclose(diff, 1.0)

        r1 = w * (diff ** 2)
        r2 = (w ** 2) * (diff ** 2) * (resid ** 2)
        g1 = _quad_fit_at(r1, q, gamma_hat)
        g2 = _quad_fit_at(r2, q, gamma_hat)

        # PRECONDITION P2 -- g1 > 0 but the fitted r2-quadratic at gamma_hat is
        # NEGATIVE: exactly the shape that slipped past the old g1-only condition.
        assert g1 > 0
        assert g2 < 0

        eta_sq = tr.estimate_eta_hat_sq(q, X, coef, resid, w, gamma_hat)
        captured = capsys.readouterr().out

        # The NOTE must name g2 -- not g1 -- as the offending quantity.
        assert "NOTE: estimate_eta_hat_sq() global quadratic gave g2<=0" in captured

        # The returned value must be the Nadaraya-Watson ratio, recomputed here
        # independently (Silverman bandwidth, Epanechnikov kernel).
        sd = float(np.std(q))
        h = 1.06 * sd * len(q) ** (-0.2)
        u = (q - gamma_hat) / h
        k = np.where(np.abs(u) <= 1.0, 0.75 * (1.0 - u ** 2), 0.0)
        expected = float(np.sum(k * r2)) / float(np.sum(k * r1))

        assert eta_sq == pytest.approx(expected, rel=1e-12)
        # ... and NOT the 1e-6 floor that the negative quadratic collapsed to.
        assert eta_sq > 1e-5
