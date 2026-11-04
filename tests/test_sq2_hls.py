"""Tests for the HLS kernel and xi_hat in sq2_hls.

The tests assert the kernel moments kappa_2 = 1/5 and kappa_4 = 3/35
numerically, because they make the kernel second-order. The bandwidth
rule `rot_bandwidth` is tested in tests/test_sq2_hls_mc.py.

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


# ===========================================================================
# xi_hat
# ===========================================================================
class TestXiHat:
    @staticmethod
    def _cell(n=2000, seed=7, gamma0=0.0):
        """Build a two-regime design with heteroskedastic errors and fit it.

        The errors are eps_t = |q_t| e_t, so E(eps^2 | q) varies with q and
        xi is not 1 (in the spirit of the algorithm document, A.7).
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
        a = H.rot_bandwidth(q)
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
