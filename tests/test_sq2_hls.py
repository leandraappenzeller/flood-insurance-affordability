"""Tests for the HLS kernel, the CV bandwidth and xi_hat in sq2_hls.

The tests assert the kernel moments kappa_2 = 1/5 and kappa_4 = 3/35
numerically, because they make the kernel second-order. They compare the
fast CV, which replaces the O(n^2) kernel matrix with windowed prefix
sums, with a brute-force double loop to 1e-10 at n = 200; only an
independent implementation can catch a slip there. Mutation tests break
the kernel support and the n^(-1/5) bandwidth scaling and check that the
suite notices.

Notes
-----
Synthetic data only; every draw is seeded. "Algorithm document" means
docs/sq2_hls_grid_bootstrap_algorithm.md.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import sq2_hls as H


# ===========================================================================
# Kernel
# ===========================================================================
class TestKernel:
    def test_support_is_exactly_the_unit_interval(self):
        u = np.array([-1.5, -1.0000001, -1.0, -0.5, 0.0, 0.5, 1.0, 1.0000001, 1.5])
        k = H.epanechnikov(u)
        assert np.all(k[np.abs(u) > 1.0] == 0.0)
        assert np.all(k[np.abs(u) < 1.0] > 0.0)
        # closed support: |u| == 1 is inside and evaluates to 0
        assert k[2] == 0.0 and k[6] == 0.0

    def test_symmetry_and_peak(self):
        u = np.linspace(-1, 1, 401)
        assert np.allclose(H.epanechnikov(u), H.epanechnikov(-u), atol=0, rtol=0)
        assert H.epanechnikov(0.0) == pytest.approx(0.75, abs=1e-15)

    def test_integrates_to_one(self):
        u = np.linspace(-1, 1, 2_000_001)
        assert np.trapezoid(H.epanechnikov(u), u) == pytest.approx(1.0, abs=1e-9)

    def test_kappa_2_is_one_fifth(self):
        u = np.linspace(-1, 1, 2_000_001)
        k2 = np.trapezoid(u ** 2 * H.epanechnikov(u), u)
        assert k2 == pytest.approx(1.0 / 5.0, abs=1e-9)
        # The ban on a fourth-order kernel rests on kappa_2 != 0 (algorithm
        # document, A.3 Remark 2).
        assert k2 != 0.0

    def test_kappa_4_is_three_thirty_fifths(self):
        u = np.linspace(-1, 1, 2_000_001)
        k4 = np.trapezoid(u ** 4 * H.epanechnikov(u), u)
        assert k4 == pytest.approx(3.0 / 35.0, abs=1e-9)

    def test_odd_moments_vanish(self):
        u = np.linspace(-1, 1, 2_000_001)
        for ell in (1, 3):
            assert np.trapezoid(u ** ell * H.epanechnikov(u), u) == pytest.approx(
                0.0, abs=1e-9)

    # ---- MUTATION: support ------------------------------------------------
    def test_mutation_support_leak_would_be_caught(self):
        """Distinguish the kernel from one that leaks past |u| = 1.

        A leak would change every windowed sum.
        """
        def leaky(u):
            u = np.asarray(u, float)
            return np.where(np.abs(u) <= 1.2, 0.75 * (1 - u ** 2), 0.0)
        u = np.array([1.1, -1.1])
        assert np.all(H.epanechnikov(u) == 0.0)
        assert np.any(leaky(u) != 0.0)


# ===========================================================================
# CV bandwidth
# ===========================================================================
def _brute_force_cv(q: np.ndarray, r2: np.ndarray, a: float) -> float:
    """Compute the leave-one-out CV score by its O(n^2) definition.

    The helper shares no code with `cv_bandwidth`, so it checks it
    independently.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    r2 : numpy.ndarray
        CV response, aligned with `q`.
    a : float
        Bandwidth.

    Returns
    -------
    float
        Mean squared leave-one-out error over the observations with a
        positive kernel weight sum; inf if there are none.
    """
    n = q.size
    num_terms, used = 0.0, 0
    for t in range(n):
        w = H.epanechnikov((q - q[t]) / a)
        w[t] = 0.0                                  # leave one out
        den = w.sum()
        if den > 0:
            m = float((w * r2).sum() / den)
            num_terms += (r2[t] - m) ** 2
            used += 1
    return num_terms / used if used else float("inf")


class TestCVBandwidth:
    @staticmethod
    def _data(n=200, seed=11):
        rng = np.random.default_rng(seed)
        q = rng.normal(0.0, 1.0, n)
        r2 = 1.0 + 0.5 * q ** 2 + rng.normal(0.0, 0.2, n)
        return q, r2

    def test_grid_shape_and_range(self):
        q, _ = self._data()
        g = H.cv_grid(q)
        assert g.size == H.CV_N_POINTS == 40
        s_q = float(np.std(q, ddof=1))
        base = H.CV_CONSTANT * s_q * q.size ** (-1 / 5)
        assert g[0] == pytest.approx(H.CV_C_LOW * base, rel=1e-12)
        assert g[-1] == pytest.approx(H.CV_C_HIGH * base, rel=1e-12)
        assert np.all(np.diff(g) > 0)
        ratios = g[1:] / g[:-1]
        assert np.allclose(ratios, ratios[0], rtol=1e-12)   # log-spaced

    def test_matches_brute_force_leave_one_out(self):
        """Match the brute force to 1e-10 at n = 200 on every grid bandwidth."""
        q, r2 = self._data(n=200)
        res = H.cv_bandwidth(q, r2)
        worst = 0.0
        for i, a in enumerate(res["grid"]):
            fast = res["cv_scores"][i]
            slow = _brute_force_cv(q, r2, float(a))
            if np.isfinite(fast) or np.isfinite(slow):
                worst = max(worst, abs(fast - slow))
        assert worst < 1e-10, f"fast CV departs from brute force by {worst:.3e}"

    def test_minimum_is_interior_on_well_posed_data(self):
        q, r2 = self._data(n=400, seed=3)
        res = H.cv_bandwidth(q, r2)
        assert res["ok"]
        assert not res["at_edge"], (
            f"CV minimum at a c-grid edge (c = {res['c']:.4g}); A.3 says warn, "
            f"A.10 says report before production use. warning={res['warning']!r}")
        assert res["warning"] == ""

    def test_edge_minimum_is_reported_not_hidden(self):
        """Flag and report a minimum forced onto the edge of a truncated grid."""
        q, r2 = self._data(n=200)
        full = H.cv_bandwidth(q, r2)
        i = full["i_min"]
        # A grid that starts at the interior optimum puts it on edge 0.
        res = H.cv_bandwidth(q, r2, c_grid=full["grid"][i:])
        assert res["at_edge"] is True
        assert "c-grid edge" in res["warning"]

    def test_chosen_bandwidth_is_in_the_grid_and_positive(self):
        q, r2 = self._data()
        res = H.cv_bandwidth(q, r2)
        assert res["a"] > 0
        assert np.isclose(res["a"], res["grid"][res["i_min"]], rtol=0, atol=0)

    def test_shape_mismatch_raises(self):
        q, r2 = self._data(n=50)
        with pytest.raises(ValueError):
            H.cv_bandwidth(q, r2[:-1])

    def test_zero_dispersion_raises_rather_than_returning_a_bandwidth(self):
        q = np.full(100, 2.0)
        with pytest.raises(ValueError):
            H.cv_grid(q)

    # ---- MUTATION: n^(-1/5) scaling --------------------------------------
    def test_mutation_bandwidth_scales_as_n_to_the_minus_one_fifth(self):
        """Shrink the grid by 32^(1/5) = 2 when n grows 32-fold at fixed s_q.

        Both bandwidth rules scale as n^(-1/5) and so satisfy K4 (algorithm
        document, A.3).
        """
        rng = np.random.default_rng(5)
        small = rng.normal(0, 1, 1000)
        big = np.repeat(small, 32)                  # same dispersion, 32x the n
        s_small = float(np.std(small, ddof=1))
        s_big = float(np.std(big, ddof=1))
        g_small = H.cv_grid(small) / s_small
        g_big = H.cv_grid(big) / s_big
        assert np.allclose(g_small / g_big, 32 ** (1 / 5), rtol=1e-12)
        # A wrong exponent such as n^(-1/4) would give 32^(1/4).
        assert not np.allclose(g_small / g_big, 32 ** (1 / 4), rtol=1e-3)


# ===========================================================================
# xi_hat
# ===========================================================================
class TestXiHat:
    @staticmethod
    def _cell(n=2000, seed=7, gamma0=0.0):
        """Build a two-regime design with heteroskedastic errors and fit it.

        The errors are eps_t = |q_t| e_t, so E(eps^2 | q) varies with q and
        xi is not 1 (in the spirit of the algorithm document, A.7).

        Parameters
        ----------
        n : int, default 2000
            Number of observations.
        seed : int, default 7
            Seed of the random generator.
        gamma0 : float, default 0.0
            True threshold, also used for the fit.

        Returns
        -------
        q : numpy.ndarray
            Threshold variable.
        X : numpy.ndarray
            Regressors (1, x_t2, q_t).
        delta_hat : numpy.ndarray
            Estimated regime change in the coefficients.
        resid : numpy.ndarray
            Residuals of the fit.
        sse : float
            Mean squared residual.
        """
        rng = np.random.default_rng(seed)
        q = rng.normal(0.0, 1.0, n)
        x2 = rng.normal(2.0, 1.0, n)
        X = np.column_stack([np.ones(n), x2, q])        # (1, x_t2', q_t)'
        beta = np.array([2.0, 3.0, 0.5])
        delta = np.array([0.4, -0.3, 0.2])
        eps = np.abs(q) * rng.normal(0.0, 1.0, n)
        y = X @ beta + (X @ delta) * (q > gamma0) + eps
        # LSE at the true gamma; the gamma search is not under test here.
        D = np.column_stack([X, X * (q > gamma0)[:, None]])
        coef, *_ = np.linalg.lstsq(D, y, rcond=None)
        resid = y - D @ coef
        return q, X, coef[X.shape[1]:], resid, float(np.mean(resid ** 2))

    def test_positive_and_finite_on_well_posed_data(self):
        q, X, dh, resid, sse = self._cell()
        a = H.cv_bandwidth(q, H.r2_from_fit(X, dh))["a"]
        res = H.xi_hat(q, X, dh, resid, sse, 0.0, a)
        assert res["ok"], res["failure_reason"]
        assert res["xi_hat"] > 0 and np.isfinite(res["xi_hat"])
        assert res["n_in_bandwidth"] > 0

    def test_equals_an_independent_transcription_of_eq_16(self):
        q, X, dh, resid, sse = self._cell(n=800, seed=21)
        a = 0.4
        g = (X @ dh) ** 2
        w = np.where(np.abs((q - 0.0) / a) <= 1, 0.75 * (1 - ((q - 0.0) / a) ** 2), 0.0)
        expect = (np.mean(g * resid ** 2 * w)) / (sse * np.mean(g * w))
        got = H.xi_hat(q, X, dh, resid, sse, 0.0, a)["xi_hat"]
        assert got == pytest.approx(expect, rel=1e-13)

    def test_sum_instead_of_mean_sse_raises(self):
        """Raise when the residual sum is passed instead of the mean.

        Eq. 6 carries a 1/n. The sum would scale xi_hat by 1/n and change
        nothing else visible.
        """
        q, X, dh, resid, sse = self._cell(n=500)
        with pytest.raises(ValueError, match="MEAN squared residual"):
            H.xi_hat(q, X, dh, resid, sse * q.size, 0.0, 0.5)

    def test_switching_design_passed_as_x_raises(self):
        """Raise when the switching design x_t(gamma) is passed as x_t.

        x_t is the full regressor (algorithm document, A.3). The doubled
        design has twice the columns, which is a cheap way to catch the slip.
        """
        q, X, dh, resid, sse = self._cell(n=400)
        Xdouble = np.column_stack([X, X * (q > 0.0)[:, None]])
        with pytest.raises(ValueError, match="FULL regressor"):
            H.xi_hat(q, Xdouble, dh, resid, sse, 0.0, 0.5)

    def test_empty_bandwidth_reports_rather_than_divides(self):
        q, X, dh, resid, sse = self._cell(n=300)
        far = float(np.max(q) + 10.0)
        res = H.xi_hat(q, X, dh, resid, sse, far, 1e-6)
        assert res["ok"] is False
        assert res["n_in_bandwidth"] == 0
        assert np.isnan(res["xi_hat"])
        assert "inside the bandwidth" in res["failure_reason"]

    def test_degenerate_result_is_not_repaired(self):
        """Report a non-positive xi_hat instead of substituting a floor.

        The algorithm document (A.10) forbids repairing it. With zero
        residuals the numerator vanishes.
        """
        q, X, dh, _resid, _sse = self._cell(n=400)
        zero = np.zeros(q.size)
        res = H.xi_hat(q, X, dh, zero, 0.0, 0.0, 0.5)
        assert res["ok"] is False
        assert not (res["xi_hat"] > 0)
        assert "NOT repaired" in res["failure_reason"]

    def test_bandwidth_must_be_positive(self):
        q, X, dh, resid, sse = self._cell(n=200)
        for bad in (0.0, -1.0, float("nan"), float("inf")):
            with pytest.raises(ValueError):
                H.xi_hat(q, X, dh, resid, sse, 0.0, bad)

    def test_r2_definition_is_shared_with_the_denominator(self):
        """Use the same r2 for the CV response and eq. 16's denominator.

        Otherwise the bandwidth is chosen for a different regression.
        """
        q, X, dh, resid, sse = self._cell(n=300)
        assert np.allclose(H.r2_from_fit(X, dh), (X @ dh) ** 2, rtol=0, atol=0)
