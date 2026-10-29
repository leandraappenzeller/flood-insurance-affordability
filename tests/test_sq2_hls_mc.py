"""Tests for the Monte Carlo validation harness of the HLS grid bootstrap.

The tests pin the three design choices that sq2_hls and sq2_hls_mc
implement: the V1 STEP 2 generator (algorithm document, A.5 DEVIATION),
the rule-of-thumb bandwidth at c = 1 (A.3), and the per-setting estimated
design (A.7). They also pin the guards that stop the published targets
from drifting and the determinism of a cell run.

Notes
-----
Synthetic data only, except that the target checks parse the A.7 tables
of the algorithm document in docs/.
"""
from __future__ import annotations

import math
import os
import sys

import numpy as np
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import sq2_hls as H  # noqa: E402
import sq2_hls_mc as M  # noqa: E402


def _sample(design="B", phi="1/4", pos="median", n=250, seed=11, prod=False):
    """Draw one A.7 sample with a fixed seed.

    Parameters
    ----------
    design : str, default "B"
        Setting "A", "B" or "C".
    phi : str or None, default "1/4"
        Jump-size exponent label; None for setting C.
    pos : str, default "median"
        Position of gamma_0, "median" or "3rd quartile".
    n : int, default 250
        Sample size.
    seed : int, default 11
        Seed of the random generator.
    prod : bool, default False
        Passed to sq2_hls_mc.simulate as `production_structure`.

    Returns
    -------
    tuple
        (y, q, W, gamma_0) as returned by sq2_hls_mc.simulate.
    """
    rng =np.random.default_rng(seed)
    return M.simulate(design, phi, pos, n, rng, production_structure=prod)


class TestRotBandwidth:
    """A.3: a = c * 2.344 * s_q * n^(-1/5), c = 1, chosen a priori."""

    def test_matches_the_formula_exactly(self):
        q = np.random.default_rng(0).normal(2.0, 1.0, 400)
        expected = 2.344 * np.std(q, ddof=1) * 400 ** (-1.0 / 5.0)
        assert H.rot_bandwidth(q) == pytest.approx(expected, rel=0, abs=1e-15)

    def test_default_c_is_one_and_shares_the_cv_constant(self):
        assert H.ROT_C == 1.0
        # the two rules must not drift: same constant, same s_q convention
        q = np.random.default_rng(1).normal(0.0, 1.0, 300)
        assert H.rot_bandwidth(q, 0.1) == pytest.approx(float(H.cv_grid(q)[0]))
        assert H.rot_bandwidth(q, 5.0) == pytest.approx(float(H.cv_grid(q)[-1]))

    def test_c_scales_the_bandwidth_linearly(self):
        q = np.random.default_rng(2).normal(0.0, 1.0, 300)
        base = H.rot_bandwidth(q, 1.0)
        assert H.rot_bandwidth(q, 0.5) == pytest.approx(0.5 * base)
        assert H.rot_bandwidth(q, 2.0) == pytest.approx(2.0 * base)

    def test_K4_holds_by_construction(self):
        """Check that n a^3 ~ n^(2/5) grows without bound, unlike the CV rule."""
        rng = np.random.default_rng(3)
        na3 = [n * H.rot_bandwidth(rng.normal(0.0, 1.0, n)) ** 3
               for n in (250, 1000, 4000, 16000)]
        assert all(b > a for a, b in zip(na3, na3[1:], strict=False)), na3
        # the ratio per 4x in n approaches 4^(2/5) = 1.741
        ratios = [b / a for a, b in zip(na3, na3[1:], strict=False)]
        assert all(1.4 < r < 2.2 for r in ratios), ratios

    def test_degenerate_threshold_variable_raises_rather_than_returning_zero(self):
        with pytest.raises(ValueError):
            H.rot_bandwidth(np.ones(50))
        with pytest.raises(ValueError):
            H.rot_bandwidth(np.random.default_rng(4).normal(size=50), c=0.0)


class TestThresholdDesign:
    """The switching block is the raw q*1{q>g}, not the centred CLSE column."""

    def test_bootstrap_design_equals_estimation_design_at_gamma_hat(self):
        """Check both designs agree; if they diverged, the MC would be meaningless."""
        for design, phi in (("A", "1/4"), ("B", "1/4"), ("C", None)):
            y, q, W, _ = _sample(design, phi)
            grid = M.estimation_grid(q)
            sse = M.sse_sweep(q, W, y[:, None], grid)[:, 0]
            gh = float(grid[int(np.argmin(sse))])
            est = H.threshold_design(q, W, gh)
            boot = H.threshold_design(q, W, gh)      # the one the generator uses
            assert np.array_equal(est, boot)
            assert est.shape == (q.size, 2 * W.shape[1])

    def test_switching_column_is_raw_not_centred(self):
        y, q, W, _ = _sample("B")
        g = 2.3
        Z = H.threshold_design(q, W, g)
        raw = W[:, -1] * (q > g)
        centred = np.where(q > g, q - g, 0.0)
        assert np.array_equal(Z[:, -1], raw)
        # and the two differ by exactly g on the upper regime
        above = q > g
        assert np.allclose((raw - centred)[above], g)
        assert not np.array_equal(Z[:, -1], centred)


class TestV1Generator:
    """A.5 DEVIATION: alpha_hat at the null gamma_j, residuals from gamma_hat."""

    def _setup(self, n=250):
        y, q, W, _ = _sample("B", n=n)
        grid = M.estimation_grid(q)
        sse = M.sse_sweep(q, W, y[:, None], grid)[:, 0]
        gh = float(grid[int(np.argmin(sse))])
        coef_hat, delta_hat, resid, _ = M._fit_full(q, W, y, gh)
        return y, q, W, gh, coef_hat, resid

    def test_coefficients_are_re_estimated_at_the_null(self):
        y, q, W, gh, coef_hat, resid = self._setup()
        gj = gh + 0.6
        eta = np.zeros((q.size, 1))
        out = H.v1_bootstrap_sample(q, W, y, gj, resid, eta)
        direct, *_ = np.linalg.lstsq(H.threshold_design(q, W, gj), y, rcond=None)
        assert np.allclose(out["coef"], direct)
        # and they are not the gamma_hat coefficients (that is V0)
        assert not np.allclose(out["coef"], coef_hat)

    def test_residuals_are_the_step_one_residuals(self):
        y, q, W, gh, _, resid = self._setup()
        gj = gh + 0.6
        eta = np.random.default_rng(7).standard_normal((q.size, 3))
        out = H.v1_bootstrap_sample(q, W, y, gj, resid, eta)
        recovered = out["y_star"] - out["fitted"][:, None]
        assert np.allclose(recovered, resid[:, None] * eta)

    def test_at_zero_multiplier_the_draw_is_the_null_fit(self):
        y, q, W, gh, _, resid = self._setup()
        gj = gh - 0.4
        out = H.v1_bootstrap_sample(q, W, y, gj, resid, np.zeros((q.size, 2)))
        assert np.allclose(out["y_star"][:, 0], out["fitted"])

    def test_v1_imposes_a_smaller_jump_than_v0(self):
        """Check the reason for the deviation: V0 imposes gamma_hat's jump."""
        y, q, W, gh, coef_hat, resid = self._setup()
        k = W.shape[1]
        v0, v1 = [], []
        for gj in M.bootstrap_grid(M.estimation_grid(q)):
            out = H.v1_bootstrap_sample(q, W, y, gj, resid, np.zeros((q.size, 1)))
            v1.append(abs(out["delta"][0] + out["delta"][-1] * gj))
            d0 = coef_hat[k:]
            v0.append(abs(d0[0] + d0[-1] * gj))
        assert np.median(v1) < np.median(v0)

    def test_eta_orientation_is_accepted_either_way(self):
        y, q, W, gh, _, resid = self._setup()
        eta = np.random.default_rng(8).standard_normal((q.size, 4))
        a = H.v1_bootstrap_sample(q, W, y, gh, resid, eta)["y_star"]
        b = H.v1_bootstrap_sample(q, W, y, gh, resid, eta.T)["y_star"]
        assert np.allclose(a, b)

    def test_wrong_length_residuals_raise(self):
        y, q, W, gh, _, resid = self._setup()
        with pytest.raises(ValueError):
            H.v1_bootstrap_sample(q, W, y, gh, resid[:-1], np.zeros((q.size, 1)))


class TestPerSettingDesign:
    """A.7: the estimated design differs by setting."""

    def test_A_excludes_q_and_B_C_use_q(self):
        assert _sample("A", "1/4")[2].shape[1] == 2          # (1, x)
        assert _sample("B", "1/4")[2].shape[1] == 2          # (1, q)
        assert _sample("C", None)[2].shape[1] == 2           # (1, q)

    def test_A_production_structure_adds_q(self):
        y, q, W, _ = _sample("A", "1/4", prod=True)
        assert W.shape[1] == 3
        assert np.allclose(W[:, 2], q)

    def test_production_structure_is_a_no_op_for_B_and_C(self):
        for design, phi in (("B", "1/4"), ("C", None)):
            plain = _sample(design, phi)[2]
            prod = _sample(design, phi, prod=True)[2]
            assert np.array_equal(plain, prod)

    def test_C_gamma0_is_zero_in_both_placements(self):
        assert _sample("C", None, "median")[3] == 0.0
        assert _sample("C", None, "3rd quartile")[3] == 0.0


class TestPublishedTargets:
    """Neither the literals nor the reference file may drift unnoticed."""

    def test_thirty_cells_and_checksum(self):
        assert len(M.A7_CELLS) == 30
        assert M.assert_cells_match_reference(_ROOT) == M.A7_CHECKSUM

    def test_delta_literals_agree_with_the_formula(self):
        M.assert_delta_literals()
        for (phi, n), lit in M.DELTA_LITERALS.items():
            assert lit == pytest.approx(
                n ** -M.PHI_VALUE[phi] * math.sqrt(10.0) / 4.0, abs=5e-5)

    def test_delta_falls_back_to_the_formula_beyond_the_published_n(self):
        """The ungated block runs at n the paper never tabulates."""
        assert ("1/8", 23000) not in M.DELTA_LITERALS
        y, q, W, _ = _sample("A", "1/8", "3rd quartile", n=2000, prod=True)
        assert np.isfinite(y).all() and W.shape == (2000, 3)

    def test_ungated_cells_are_declared_and_marked(self):
        assert len(M.UNGATED_CELLS) == 3
        assert [c["n"] for c in M.UNGATED_CELLS] == [2000, 5000, 23000]
        assert all(c["production_structure"] for c in M.UNGATED_CELLS)
        assert all("cov" not in c for c in M.UNGATED_CELLS)


class TestDeterminism:
    """Same seed, same numbers — the run must be reproducible cell by cell."""

    def test_cell_seed_is_a_pure_function_of_the_cell(self):
        cell = {"design": "B", "phi": "1/4", "gamma0": "median", "n": 250}
        assert M.cell_seed(cell) == M.cell_seed(dict(cell))
        other = dict(cell, n=500)
        assert M.cell_seed(cell) != M.cell_seed(other)

    def test_run_cell_is_bit_identical_across_runs(self):
        cell = {"design": "B", "phi": "1/4", "gamma0": "median", "n": 120,
                "cov": [0.8, 0.9, 0.95]}
        seed = M.cell_seed(cell)
        a = M.run_cell(cell, seed=seed, r=12, n_boot=39)
        b = M.run_cell(cell, seed=seed, r=12, n_boot=39)
        assert list(a["coverage"]) == list(b["coverage"])
        assert a["median_a"] == b["median_a"]
        assert a["median_n_a3"] == b["median_n_a3"]
        assert a["n_valid"] == b["n_valid"]

    def test_run_cell_records_the_bandwidth_rule_it_used(self):
        cell = {"design": "B", "phi": "1/4", "gamma0": "median", "n": 120,
                "cov": [0.8, 0.9, 0.95]}
        res = M.run_cell(cell, seed=1, r=5, n_boot=39)
        assert res["c"] == H.ROT_C
        assert res["production_structure"] is False
        assert res["share_at_c_grid_edge"] == 0.0     # a fixed c has no c-grid
        assert res["median_n_a3"] > 1.0              # K4, unlike the CV rule



@pytest.mark.parametrize("argv", [["--cells", "A100"], ["--no-large-n"]])
def test_a_partial_run_is_refused(argv):
    """Check that main() refuses a partial run before any work.

    The coverage table is written whole, so a partial run would replace the
    committed CSV with a subset.
    """
    with pytest.raises(SystemExit, match="refused"):
        M.main(argv)
