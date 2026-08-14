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
import inspect
import math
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
# since 2026-08-02 — 11_SQ3_equity.py calls it too, so it is not one stage's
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
# TEST CLASS 0 — incremental concentration vs. brute-force fit_regime_ols
# =============================================================

class TestIncrementalConcentration:
    """
    estimate_threshold() and existence_test() use _prepare_incremental_
    concentration()/_incremental_sse_sequence() (Hansen's FWL-generalised
    concentration trick) instead of looping fit_regime_ols() over the grid,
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
        grid = tr.build_threshold_grid(q, 0.15, 50, 0.10)

        brute = np.array([tr.fit_regime_ols(y, q, X, g)["sse"] for g in grid])
        prep = tr._prepare_incremental_concentration(q, X, grid)
        fast, _ = tr._incremental_sse_sequence(prep, y)

        assert np.allclose(brute, fast, atol=1e-6, rtol=1e-9)
        assert np.argmin(brute) == np.argmin(fast)

    def test_sse_null_matches_fit_null_model(self) -> None:
        y, q, X, w = self._synthetic(n=300, k_x=2, weighted=True, seed=7)
        grid = tr.build_threshold_grid(q, 0.15, 50, 0.10)
        prep = tr._prepare_incremental_concentration(q, X, grid)
        _, sse_null_fast = tr._incremental_sse_sequence(prep, y)
        sse_null_brute = tr.fit_null_model(y, q, X)["sse"]
        assert sse_null_fast == pytest.approx(sse_null_brute, rel=1e-9)


# =============================================================
# TEST CLASS 0b — independent cross-check of the sup-LM statistic
# =============================================================
# A check that uses a COMPLETELY DIFFERENT computational route from the
# production code. Self-consistency (a formula matching its own derivation) is
# not evidence; agreement with an unrelated route is.
#
# The Monte-Carlo cluster-correction calibration that used to sit here went with
# the cluster-corrected sup-LM: since D4 Stage 1 is Hansen's per-observation
# heteroskedastic sup-LM with a per-observation wild bootstrap.

class TestLMAgreesWithIndependentWald:
    """
    _sup_lm_het()'s score test (null-model-based, via the FWL trick) is
    asymptotically equivalent to an HC0 WALD test computed from the FULL
    alternative-model fit (fit_regime_ols + hc0_vcov) -- unrelated code paths
    reaching the same covariance. They are not expected to match exactly (LM and
    Wald differ in finite samples, more so away from the null), but should be
    strongly correlated and agree on reject/fail-to-reject under both H0 and H1.
    """

    @staticmethod
    def _wald_at_gamma(y, q, X, w, gamma, cluster_ids):
        # w / cluster_ids are accepted and IGNORED: since D4 both the sup-LM and
        # this independent Wald use equal-tract OLS with HC0, which is the point
        # of the comparison -- two routes to the same covariance.
        fit = tr.fit_regime_ols(y, q, X, gamma)
        vcov = tr.hc0_vcov(fit["Z"], fit["resid"])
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
        # Since D4 this is Hansen's per-observation heteroskedastic sup-LM
        # (_sup_lm_het) evaluated at a single candidate. w / cluster_ids are
        # accepted and ignored, exactly as in _wald_at_gamma: the whole point of
        # this class is that the score statistic and an independently written
        # Wald agree, and both are now HC0 at the tract level.
        prep = tr._existence_prepare(q, X, np.array([gamma]))
        Zs, mi, order = prep["Zs"], prep["mi"], prep["order"]
        ys = y[order]
        e0 = ys - Zs @ (mi @ (Zs.T @ ys))
        return float(tr._sup_lm_het(prep, e0)[0])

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
        assert np.isfinite(tr.fit_null_model(y, q, X)["sse"])
        grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS,
                                       tr.MIN_REGIME_FRAC)
        assert len(grid) > 0
        tau, sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
        assert np.isfinite(tau) and len(sse_seq) == len(grid)
        vcov = tr.hc0_vcov(fit["Z"], fit["resid"])
        assert vcov.shape == (4, 4)
        rel = tr.regime_relationship(fit, vcov, tau)
        assert np.isfinite(rel["delta_beta"])
        assert np.isfinite(rel["slope_p_one_sided"])
        assert np.isfinite(rel["estimated_level_discontinuity"])
        assert np.isfinite(tr.existence_test(y, q, X, grid, 10, 42)["existence_p"])



# =============================================================
# TEST CLASS 1 — known-threshold recovery (Section 8, required test 1)
# =============================================================

class TestStage2bHansenLrConfidenceSet:
    """STAGE 2b: the Hansen heteroskedastic LR confidence set, quadratic
    nuisance scale (nonpar=1). Requirements A-K of the Stage-2b brief."""

    @staticmethod
    def _fit(seed: int = 4, n: int = 2000, hetero: bool = False):
        rng = np.random.default_rng(seed)
        q = rng.uniform(0.001, 0.03, n)
        d = (q <= 0.012).astype(float)
        scale = 0.002 * (1 + 8 * q) if hetero else 0.002
        y = d * (0.3 * q) + (1 - d) * (4.0 * q) + rng.normal(0, scale, n)
        X = np.empty((n, 0))
        grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS,
                                       tr.MIN_REGIME_FRAC)
        tau, sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
        return q, X, y, grid, tau, sse_seq, fit

    # --- A: literal [1,q,q^2] vs the centred/scaled implementation ----------
    def test_A_literal_quadratic_matches_centred_scaled(self) -> None:
        q, X, y, grid, tau, sse_seq, fit = self._fit()
        got = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                     nonpar=tr.ETA_NONPAR_QUADRATIC)
        assert got["ok"], got["failure_reason"]
        # literal Hansen form, thr_est.R L186-191
        diff = tr._regime_difference(q, X, fit["coef"])
        r1 = diff ** 2
        r2 = r1 * fit["resid"] ** 2
        qx = np.column_stack([np.ones_like(q), q, q ** 2])
        qh = np.array([1.0, tau, tau ** 2])
        m1, *_ = np.linalg.lstsq(qx, r1, rcond=None)
        m2, *_ = np.linalg.lstsq(qx, r2, rcond=None)
        assert got["g1"] == pytest.approx(float(qh @ m1), rel=1e-6)
        assert got["g2"] == pytest.approx(float(qh @ m2), rel=1e-6)

    # --- B: eta == g2/g1 ----------------------------------------------------
    def test_B_eta_is_exactly_g2_over_g1(self) -> None:
        q, X, y, grid, tau, sse_seq, fit = self._fit(hetero=True)
        got = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                     nonpar=tr.ETA_NONPAR_QUADRATIC)
        assert got["ok"]
        assert got["eta_hat_sq"] == pytest.approx(got["g2"] / got["g1"], rel=0, abs=1e-15)

    # --- C: the LR algebra --------------------------------------------------
    def test_C_lr_robust_is_sse_gap_over_eta(self) -> None:
        q, X, y, grid, tau, sse_seq, fit = self._fit()
        eta = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                     nonpar=tr.ETA_NONPAR_QUADRATIC)["eta_hat_sq"]
        out = tr.lr_sequence_and_ci(sse_seq, grid, fit["sse"], len(q), eta)
        assert np.allclose(out["lr_robust"], (sse_seq - fit["sse"]) / eta, rtol=0, atol=1e-12)

    # --- D: the critical value ---------------------------------------------
    def test_D_critical_value(self) -> None:
        assert tr.LR_CRITICAL_VALUE == pytest.approx(
            -2.0 * math.log(1.0 - math.sqrt(0.95)), rel=0, abs=1e-12)
        assert tr.TAU_CI_CONFIDENCE_LEVEL == 0.95

    # --- E: tau_hat is always accepted (LR* at tau_hat is 0) ---------------
    def test_E_tau_hat_is_in_its_own_accepted_set(self) -> None:
        q, X, y, grid, tau, sse_seq, fit = self._fit()
        eta = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                     nonpar=tr.ETA_NONPAR_QUADRATIC)["eta_hat_sq"]
        out = tr.lr_sequence_and_ci(sse_seq, grid, fit["sse"], len(q), eta)
        i_tau = int(np.argmin(np.abs(grid - tau)))
        # LR*(tau_hat) is (SSE(tau_hat) - SSE(tau_hat))/eta = 0 in exact
        # arithmetic. The two SSEs come from different routes -- the incremental
        # concentration sweep and the final refit -- so they differ in the last
        # bits; the tolerance is scaled to eta because the gap is divided by it.
        assert out["lr_robust"][i_tau] == pytest.approx(0.0, abs=1e-6)
        assert bool(out["accepted_robust"][i_tau]),             "tau_hat must lie in its own confidence set"
        assert out["lr_robust"][i_tau] <= tr.LR_CRITICAL_VALUE

    # --- F: Hansen-style bounds are min/max of the accepted candidates -----
    def test_F_bounds_are_min_and_max_accepted(self) -> None:
        q, X, y, grid, tau, sse_seq, fit = self._fit()
        eta = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                     nonpar=tr.ETA_NONPAR_QUADRATIC)["eta_hat_sq"]
        out = tr.lr_sequence_and_ci(sse_seq, grid, fit["sse"], len(q), eta)
        acc = grid[out["accepted_robust"]]
        assert out["tau_ci_low"] == pytest.approx(float(acc.min()))
        assert out["tau_ci_high"] == pytest.approx(float(acc.max()))

    # --- G: a disconnected set keeps its components ------------------------
    def test_G_disconnected_set_is_flagged_and_preserved(self) -> None:
        grid = np.arange(60, dtype=float)
        sse = np.full(60, 10.0)
        sse[25:35] = 10.0 + 50.0             # rejected middle band
        out = tr.lr_sequence_and_ci(sse, grid, 10.0, 1000, 1.0)
        assert out["n_components_robust"] == 2
        assert out["disconnected_robust"] is True
        assert out["n_accepted_robust"] == 50          # NOT 60, which the hull implies
        assert out["tau_ci_low"] == 0.0 and out["tau_ci_high"] == 59.0

    # --- H: full support is flagged, never called precise ------------------
    def test_H_full_support_flag(self) -> None:
        grid = np.linspace(0.005, 0.02, 40)
        out = tr.lr_sequence_and_ci(np.full(40, 10.0), grid, 10.0, 1000, 1.0)
        assert out["covers_full_support_robust"] is True
        assert out["disconnected_robust"] is False
        assert out["n_accepted_robust"] == 40

    # --- I: an invalid quadratic scale disables Stage 2b ONLY --------------
    def test_I_invalid_scale_fails_only_stage_2b(self) -> None:
        """A degenerate nuisance-scale fit must not take the analysis with it."""
        q, X, y, grid, tau, sse_seq, fit = self._fit()
        # coef equal across regimes -> theta1 - theta2 = 0 -> r1 == 0 -> g1 == 0
        flat = fit["coef"].copy()
        names = fit["names"]
        flat[names.index("alpha2")] = flat[names.index("alpha1")]
        flat[names.index("beta2")] = flat[names.index("beta1")]
        bad = tr.estimate_eta_hat_sq(q, X, flat, fit["resid"], tau,
                                     nonpar=tr.ETA_NONPAR_QUADRATIC)
        assert bad["ok"] is False
        assert "quadratic nuisance-scale estimate invalid" in bad["failure_reason"]
        assert not np.isfinite(bad["eta_hat_sq"])
        # tau_hat, the regime fit and the slope test are all still computable
        vcov = tr.hc0_vcov(fit["Z"], fit["resid"])
        rel = tr.regime_relationship(fit, vcov, tau)
        assert np.isfinite(tau)
        assert np.isfinite(rel["delta_beta"]) and np.isfinite(rel["slope_p_one_sided"])
        assert tr.assign_h3_verdict(True, True, True, True) == tr.H3_VERDICT_SUPPORTED

    # --- J: no kernel bandwidth anywhere in the Stage-2 scale --------------
    def test_J_no_silverman_or_kernel_fallback(self) -> None:
        """No kernel bandwidth may be COMPUTED. The docstring is allowed to say
        that the old fallback was removed -- that is the record of the decision --
        so the check strips the docstring and inspects executable lines only."""
        src = inspect.getsource(tr.estimate_eta_hat_sq)
        body = src.replace(tr.estimate_eta_hat_sq.__doc__ or "", "")
        code = " ".join(ln for ln in body.splitlines()
                        if not ln.strip().startswith("#"))
        for banned in ("1.06", "-0.2", "0.75 * (1.0 -", "hband", "np.abs(u)"):
            assert banned not in code, f"a kernel/bandwidth artefact survives: {banned}"
        # and the retired Silverman expression is nowhere in the module at all
        whole = open(os.path.join(_SRC_DIR, "10_SQ2_threshold.py"), encoding="utf-8").read()
        for banned in ("1.06 * sd", "1.06 * np.std", "Silverman rule"):
            assert banned not in whole, f"{banned} survives in the module"

    # --- K: Stage 2b reaches no H3 decision --------------------------------
    def test_K_stage2b_fields_do_not_touch_the_verdict(self) -> None:
        for fname in ("assign_h3_verdict", "regime_relationship", "existence_test",
                      "holm_correction", "compute_weak_id_flags"):
            src = inspect.getsource(getattr(tr, fname))
            for banned in ("tau_ci_", "eta_hat_sq", "lr_robust", "accepted_robust"):
                assert banned not in src, f"{fname}() reads Stage-2b field {banned}"


class TestHC0MatchesHansensWhiteSandwich:
    """STAGE 3. The regime covariance is Hansen's own, not a lookalike.

    thr_est.R computes, in its heteroskedastic branch (h == 1, L107-110):

        mi <- solve(t(x)%*%x)
        xe <- x*(e%*%matrix(c(1),1,k))
        se <- sqrt(diag(mi%*%t(xe)%*%xe%*%mi))

    `t(xe)%*%xe` is Z' diag(e^2) Z, so his `se` is the HC0 sandwich with no
    small-sample correction. The oracle below is that line transcribed directly;
    testing hc0_vcov against a second copy of its own formula would prove
    nothing about fidelity to the published code.
    """

    @staticmethod
    def _hansen_white(Z, e):
        """thr_est.R L107-110, transcribed."""
        mi = np.linalg.inv(Z.T @ Z)
        xe = Z * e[:, None]
        return mi @ (xe.T @ xe) @ mi

    @pytest.mark.parametrize("seed", [0, 1, 2])
    @pytest.mark.parametrize("k", [2, 4, 6])
    def test_matches_the_r_formula_under_heteroskedasticity(self, seed: int, k: int) -> None:
        rng = np.random.default_rng(seed)
        n = 500
        Z = np.column_stack([np.ones(n), rng.normal(size=(n, k - 1))])
        # deliberately heteroskedastic: a homoskedastic draw would not
        # distinguish HC0 from the classical covariance
        e = rng.normal(0, 1.0 + 2.0 * np.abs(Z[:, 1]), n)
        got = tr.hc0_vcov(Z, e)
        want = self._hansen_white(Z, e)
        assert np.allclose(got, want, rtol=0, atol=1e-13),             f"max |diff| = {np.abs(got - want).max():.3e}"
        assert np.allclose(np.sqrt(np.diag(got)), np.sqrt(np.diag(want)))

    def test_no_small_sample_correction_is_applied(self):
        """Hansen applies none, so neither may this. A G/(G-1) or (n-1)/(n-k)
        factor would inflate every standard error by a constant."""
        rng = np.random.default_rng(9)
        n, k = 80, 4
        Z = np.column_stack([np.ones(n), rng.normal(size=(n, k - 1))])
        e = rng.normal(0, 1.0 + np.abs(Z[:, 2]), n)
        ratio = tr.hc0_vcov(Z, e) / self._hansen_white(Z, e)
        assert np.allclose(ratio, 1.0, rtol=0, atol=1e-12)

    def test_result_is_symmetric(self):
        rng = np.random.default_rng(3)
        n = 300
        Z = np.column_stack([np.ones(n), rng.normal(size=(n, 3))])
        V = tr.hc0_vcov(Z, rng.normal(0, 1 + np.abs(Z[:, 1]), n))
        assert np.array_equal(V, V.T), "V[i,j] and V[j,i] differ; a reader could see two numbers"

    def test_differs_from_the_classical_covariance_under_heteroskedasticity(self):
        """Guard the guard: if HC0 and sigma^2 (Z'Z)^-1 coincided on this fixture,
        the tests above could not tell the two apart."""
        rng = np.random.default_rng(4)
        n = 400
        Z = np.column_stack([np.ones(n), rng.normal(size=n)])
        e = rng.normal(0, 1.0 + 3.0 * np.abs(Z[:, 1]), n)
        classical = float(e @ e) / (n - Z.shape[1]) * np.linalg.inv(Z.T @ Z)
        assert not np.allclose(tr.hc0_vcov(Z, e), classical, rtol=0.05)

    def test_regime_slope_se_comes_from_this_covariance(self):
        """STAGE 4A reads Var(delta_beta) off exactly this matrix."""
        y, q, X, w, c = make_synthetic_threshold_data(gamma_true=0.012, beta1=0.3, beta2=4.0)
        grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        tau, _, fit = tr.estimate_threshold(y, q, X, grid)
        V = tr.hc0_vcov(fit["Z"], fit["resid"])
        rel = tr.regime_relationship(fit, V, tau)
        names = fit["names"]
        i1, i2 = names.index("beta1"), names.index("beta2")
        expected = float(np.sqrt(V[i2, i2] + V[i1, i1] - 2 * V[i1, i2]))
        assert rel["delta_beta_se"] == pytest.approx(expected, rel=0, abs=1e-15)


class TestKnownThresholdRecovery:
    """tau_hat must recover a known, synthetically-injected threshold within
    tolerance, and the existence test must reject H0 (no threshold) at 5%."""

    def test_tau_hat_recovers_known_gamma(self) -> None:
        y, q, X, w, c = make_synthetic_threshold_data(gamma_true=0.012, beta1=0.3, beta2=4.0)
        grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        tau_hat, sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
        assert tau_hat == pytest.approx(0.012, abs=0.002)

    def test_existence_test_rejects_with_real_threshold(self) -> None:
        y, q, X, w, c = make_synthetic_threshold_data(gamma_true=0.012, beta1=0.3, beta2=4.0)
        grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        result = tr.existence_test(y, q, X, grid, n_boot=200, seed=1)
        assert result["existence_p"] < 0.05
        assert result["existence_p"] < 0.05
        assert result["existence_p"] < 0.05

    def test_recovered_slopes_are_ordered_correctly(self) -> None:
        """The fitted beta2 must exceed beta1 at the recovered threshold,
        matching the injected beta1=0.3 < beta2=4.0."""
        y, q, X, w, c = make_synthetic_threshold_data(gamma_true=0.012, beta1=0.3, beta2=4.0)
        grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        tau_hat, sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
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
        grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        result = tr.existence_test(y, q, X, grid, n_boot=200, seed=2)
        assert result["existence_p"] > 0.05
        assert result["existence_p"] > 0.05
        assert result["existence_p"] > 0.05


# =============================================================
# TEST CLASS 2b — eta_hat^2 (Hansen 2000 S3.4, verified against thr_est.R)
# =============================================================

class TestEtaHatSq:
    """EVERY CALL IN THIS CLASS PINS nonpar=1 EXPLICITLY. Since 2026-08-10 the
    function DEFAULTS to nonpar=2 (Hansen's kernel, the new primary), and this
    class is about the QUADRATIC option, so the argument is passed rather than
    assumed.

    estimate_eta_hat_sq() must reproduce Hansen's thr_est.R h==1 formula:
    r1=(x'(theta1-theta2))^2, r2=r1*e^2, both regressed on a quadratic in q
    and evaluated at gamma_hat; eta_hat^2=g2/g1. eta_hat^2 is a DIRECT
    estimate of the error variance at gamma_hat (replacing sighat outright
    in the LR formula, NOT a ratio that is 1 under homoskedasticity) -- under
    homoskedasticity it should be close to sighat=SSE(tau_hat)/n itself."""

    def test_close_to_sighat_under_homoskedasticity(self) -> None:
        y, q, X, w, c = make_synthetic_threshold_data(gamma_true=0.012, beta1=0.3, beta2=4.0, noise_sd=0.002)
        grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        tau_hat, _, fit = tr.estimate_threshold(y, q, X, grid)
        eta = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau_hat,
                                     nonpar=tr.ETA_NONPAR_QUADRATIC)
        assert eta["ok"], eta["failure_reason"]
        sighat = fit["sse"] / len(y)
        assert eta["eta_hat_sq"] == pytest.approx(sighat, rel=0.5)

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
        grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        tau_hat, _, fit = tr.estimate_threshold(y, q, X, grid)

        eta_fn = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau_hat,
                                     nonpar=tr.ETA_NONPAR_QUADRATIC)["eta_hat_sq"]

        # Raw-q computation, inlined. Hansen's UNWEIGHTED r1/r2 since D4 -- this
        # reference was previously the retired WLS tilde-space pair, so it is the
        # REFERENCE that moved here, not the assertion: the claim under test is
        # still that centring/scaling q is a pure reparameterisation, checked at
        # the same rel=1e-6.
        diff = tr._regime_difference(q, X, fit["coef"])
        r1 = diff ** 2
        r2 = r1 * (fit["resid"] ** 2)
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
        fit = tr.fit_regime_ols(y, q, x_ctrl, gamma)
        names_1 = [nm for nm in fit["names"] if nm.endswith("_1")][0]
        names_2 = [nm for nm in fit["names"] if nm.endswith("_2")][0]
        c1 = fit["coef"][fit["names"].index(names_1)]
        c2 = fit["coef"][fit["names"].index(names_2)]
        assert c1 == pytest.approx(1.0, abs=1e-6)
        assert c2 == pytest.approx(5.0, abs=1e-6)



# TEST CLASS 2d — REMOVED. It verified the county-block percentile tau CI, and
# its helper called tr.bootstrap_threshold_and_slope(), which no longer exists:
# since D4 the threshold's location uncertainty is Hansen's heteroskedastic LR
# confidence set, covered by TestStage2bHansenLrConfidenceSet below.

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

        fit = tr.fit_regime_ols(y, q, X, gamma)
        cluster_ids = np.array([f"c{i % 20}" for i in range(n)])
        vcov = tr.hc0_vcov(fit["Z"], fit["resid"])
        result = tr.regime_relationship(fit, vcov, gamma)

        assert result["beta_below"] == pytest.approx(beta1, abs=1e-6)
        assert result["beta_above"] == pytest.approx(beta2, abs=1e-6)
        # J(tau) is the FITTED-VALUE difference at tau, not the intercept gap.
        expected_discontinuity = (alpha2 - alpha1) + (beta2 - beta1) * gamma
        assert result["estimated_level_discontinuity"] == pytest.approx(
            expected_discontinuity, abs=1e-6)
        assert (result["fitted_above_at_tau"] - result["fitted_below_at_tau"]
                == pytest.approx(expected_discontinuity, abs=1e-6))
        # No SE is reported for the discontinuity, by decision (D4 Stage 4B).
        assert "discontinuity_se" not in result

    def test_one_sided_p_small_when_beta2_clearly_above_beta1(self) -> None:
        y, q, X, w, c = make_synthetic_threshold_data(gamma_true=0.012, beta1=0.3, beta2=4.0, noise_sd=0.0015)
        grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
        tau_hat, _, fit = tr.estimate_threshold(y, q, X, grid)
        vcov = tr.hc0_vcov(fit["Z"], fit["resid"])
        result = tr.regime_relationship(fit, vcov, tau_hat)
        assert result["slope_p_one_sided"] < 0.05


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
        assert tr.assign_h3_verdict(False, False, False, False) ==             tr.H3_VERDICT_INSUFFICIENT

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
