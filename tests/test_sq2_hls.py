"""
TEST_SQ2_HLS.PY — Part A of brief 3: the kernel, the CV bandwidth, xi_hat.

The tests the brief names, and why each is the one that could fail:

  * kernel moments kappa_2 = 1/5, kappa_4 = 3/35, ASSERTED NUMERICALLY. These
    are what make the kernel second-order; A.3 Remark 2 turns the whole
    no-higher-order-kernel rule on kappa_2 != 0.
  * the fast CV against a brute-force double loop at n = 200, abs diff < 1e-10.
    `cv_bandwidth` replaces an O(n^2) kernel matrix with windowed prefix sums;
    that rewrite is the only place an arithmetic slip could hide, and only an
    independent implementation can catch it.
  * CV minimum interior, warn at edge.
  * xi_hat > 0 on well-posed synthetic data.

  MUTATION TESTS (the brief's word): each deliberately breaks one property and
  asserts the suite would notice — kernel support beyond |u| = 1, and the
  n^(-1/5) scaling of the bandwidth grid.

RNG: every draw is seeded. A test that fails one run in twenty is not a test.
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
        assert H.KAPPA_2 == 1.0 / 5.0

    def test_kappa_4_is_three_thirty_fifths(self):
        u = np.linspace(-1, 1, 2_000_001)
        k4 = np.trapezoid(u ** 4 * H.epanechnikov(u), u)
        assert k4 == pytest.approx(3.0 / 35.0, abs=1e-9)
        assert H.KAPPA_4 == 3.0 / 35.0

    def test_odd_moments_vanish(self):
        u = np.linspace(-1, 1, 2_000_001)
        for ell in (1, 3):
            assert np.trapezoid(u ** ell * H.epanechnikov(u), u) == pytest.approx(
                0.0, abs=1e-9)

    def test_kappa_2_nonzero_is_what_forbids_a_fourth_order_kernel(self):
        """A.3 Remark 2: with kappa_2 = 0 the estimator converges to something
        that is not zeta. This asserts the property the ban rests on."""
        assert H.KAPPA_2 != 0.0

    # ---- MUTATION: support ------------------------------------------------
    def test_mutation_support_leak_would_be_caught(self):
        """A kernel that leaked past |u| = 1 changes every windowed sum. If the
        support test above were removed, this is what would go unnoticed."""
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
    """Explicit leave-one-out CV: the O(n^2) definition, written out.

    Deliberately NOT sharing a line of code with `cv_bandwidth`.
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
        """The brief's 1e-10 gate at n = 200, on EVERY bandwidth in the grid."""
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
        """Force the minimum onto an edge with a truncated grid and check the
        flag and the message both fire."""
        q, r2 = self._data(n=200)
        full = H.cv_bandwidth(q, r2)
        i = full["i_min"]
        # a grid that starts AT the interior optimum: the optimum is now edge 0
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
        """A.3: both bandwidth rules scale as n^(-1/5) and so satisfy K4. Hold
        s_q fixed and multiply n by 32; the grid must fall by 32^(1/5) = 2."""
        rng = np.random.default_rng(5)
        small = rng.normal(0, 1, 1000)
        big = np.repeat(small, 32)                  # same dispersion, 32x the n
        s_small = float(np.std(small, ddof=1))
        s_big = float(np.std(big, ddof=1))
        g_small = H.cv_grid(small) / s_small
        g_big = H.cv_grid(big) / s_big
        assert np.allclose(g_small / g_big, 32 ** (1 / 5), rtol=1e-12)
        # and a wrong exponent would be caught: n^(-1/4) would give 32^(1/4)
        assert not np.allclose(g_small / g_big, 32 ** (1 / 4), rtol=1e-3)


# ===========================================================================
# xi_hat
# ===========================================================================
class TestXiHat:
    @staticmethod
    def _cell(n=2000, seed=7, gamma0=0.0):
        """A two-regime design with heteroskedastic errors, as in A.7's spirit:
        eps_t = |q_t| e_t, so E(eps^2 | q) varies with q and xi is not 1."""
        rng = np.random.default_rng(seed)
        q = rng.normal(0.0, 1.0, n)
        x2 = rng.normal(2.0, 1.0, n)
        X = np.column_stack([np.ones(n), x2, q])        # (1, x_t2', q_t)'
        beta = np.array([2.0, 3.0, 0.5])
        delta = np.array([0.4, -0.3, 0.2])
        eps = np.abs(q) * rng.normal(0.0, 1.0, n)
        y = X @ beta + (X @ delta) * (q > gamma0) + eps
        # LSE at the true gamma (Part A does not own the gamma search)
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
        """Eq. 6 carries a 1/n. Passing the residual SUM would scale xi_hat by
        1/n and change nothing else visible, so it must raise."""
        q, X, dh, resid, sse = self._cell(n=500)
        with pytest.raises(ValueError, match="MEAN squared residual"):
            H.xi_hat(q, X, dh, resid, sse * q.size, 0.0, 0.5)

    def test_switching_design_passed_as_x_raises(self):
        """A.3: x_t is the FULL regressor, not x_t(gamma). The doubled design
        has twice the columns, which is the one cheap way to catch the slip."""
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
        """A.10 forbids fixing a non-positive xi_hat. With zero residuals the
        numerator vanishes; the function must say so, not substitute a floor."""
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
        """The CV response and eq. 16's denominator weight must be the same
        object, or the bandwidth is chosen for a different regression."""
        q, X, dh, resid, sse = self._cell(n=300)
        assert np.allclose(H.r2_from_fit(X, dh), (X @ dh) ** 2, rtol=0, atol=0)
