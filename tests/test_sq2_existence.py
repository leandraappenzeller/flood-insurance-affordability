"""
tests/test_sq2_existence.py — Stage 1 reproduces thr_het.R (quick=2)
=====================================================================
WHAT THIS PROVES. That the vectorised sup-LM sweep in `10_SQ2_threshold.py`
computes the same numbers as Hansen's published loop, and that the bootstrap
around it is his.

THE ORACLE. `_hansen_quick2_sn()` below is a LITERAL transcription of
thr_het.R L176-190 — the loop, the accumulation, the rank test, in his order,
without vectorisation. The production code computes the same quantities as
cumulative sums indexed at his cqq cutoffs and batches the k-by-k algebra. That
reordering is the only difference, and this file exists to prove it is only a
reordering. Testing a vectorised implementation against a vectorised oracle would
prove nothing about the reordering, which is exactly where such a rewrite breaks.

HIS FORMULA, for reference while reading the transcription:
    mm(g)   = sum_{q<=g} x_i x_i'        vv(g)  = sum_{q<=g} xe_i xe_i'
    sume(g) = sum_{q<=g} x_i e_i         vi     = sum_ALL xe_i xe_i'
    mmi(g)  = vv - mm mi vv - vv mi mm + mm mi vi mi mm
    sn(g)   = sume' mmi^-1 sume, or 0 when mmi is rank-deficient

WHAT IS NOT HANSEN, and is tested AS a deviation: the plus-one Monte-Carlo
p-value, which replaces his `mean(fboot >= ftest)`.

This test WRITES NOTHING.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pytest

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import core_io  # noqa: E402

tr = core_io.load_sibling("10_SQ2_threshold.py", "_threshold_for_existence_test")

_HANSEN_DAT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "hansen", "dur_john.dat")


# --------------------------------------------------------------------------
# thr_het.R L176-190, transcribed line by line
# --------------------------------------------------------------------------
def _hansen_quick2_sn(Zs: np.ndarray, e: np.ndarray, cqq: np.ndarray) -> np.ndarray:
    """His inner loop, unvectorised. Zs is the q-SORTED design, e the sorted
    null residuals, cqq his cumulative low-regime counts."""
    n, k = Zs.shape
    mi = np.linalg.inv(Zs.T @ Zs)
    xe = Zs * e[:, None]
    vi = xe.T @ xe
    cxe = np.cumsum(xe, axis=0)
    sn = np.zeros(len(cqq))
    cqqb = 1                                   # R is 1-based
    mm = np.zeros((k, k))
    vv = np.zeros((k, k))
    for r, cqqr in enumerate(cqq):
        block = slice(cqqb - 1, cqqr)          # x[(cqqb:cqqr), ] in 0-based
        xb = Zs[block]
        xeb = xe[block]
        mm = mm + xb.T @ xb
        vv = vv + xeb.T @ xeb
        sume = cxe[cqqr - 1]
        mmi = vv - mm @ mi @ vv - vv @ mi @ mm + mm @ mi @ vi @ mi @ mm
        if np.linalg.matrix_rank(mmi) == mmi.shape[1]:
            sn[r] = float(sume @ np.linalg.solve(mmi, sume))
        cqqb = cqqr + 1
    return sn


def _setup(q: np.ndarray, y: np.ndarray, X: np.ndarray, trim: float = 0.15):
    grid = tr.build_threshold_grid_hansen_trim(q, trim, None, 0.0)
    prep = tr._existence_prepare(q, X, grid)
    Zs, mi, order = prep["Zs"], prep["mi"], prep["order"]
    ys = y[order]
    e = ys - Zs @ (mi @ (Zs.T @ ys))
    return grid, prep, Zs, e


def _synth(n=300, seed=0, k_extra=0, break_at=None):
    rng = np.random.default_rng(seed)
    q = rng.gamma(2.0, 0.006, n)
    X = rng.normal(size=(n, k_extra)) if k_extra else np.empty((n, 0))
    y = 0.3 + 2.0 * q + rng.normal(0, 0.05 * (1 + 5 * q), n)   # heteroskedastic
    if break_at is not None:
        y = y + (q > break_at) * (8.0 * (q - break_at))
    return q, y, X


# =============================================================
# 1. The sweep equals Hansen's loop
# =============================================================
class TestSweepMatchesHansensLoop:
    @pytest.mark.parametrize("k_extra", [0, 3])
    @pytest.mark.parametrize("seed", [0, 1, 2])
    def test_sn_sequence_identical(self, k_extra: int, seed: int) -> None:
        q, y, X = _synth(seed=seed, k_extra=k_extra)
        grid, prep, Zs, e = _setup(q, y, X)
        ours = tr._sup_lm_het(prep, e)
        his = _hansen_quick2_sn(Zs, e, prep["cqq"])
        assert ours.shape == his.shape
        assert np.allclose(ours, his, rtol=1e-9, atol=1e-9), (
            f"max |diff| = {np.abs(ours - his).max():.3e}")

    def test_sn_identical_with_ties(self) -> None:
        q, y, X = _synth(n=400, seed=5)
        q = np.round(q, 3)                       # heavy ties
        grid, prep, Zs, e = _setup(q, y, X)
        assert len(np.unique(q)) < len(q)
        assert np.allclose(tr._sup_lm_het(prep, e),
                           _hansen_quick2_sn(Zs, e, prep["cqq"]), rtol=1e-9, atol=1e-9)

    def test_sn_identical_on_hansens_own_data(self) -> None:
        if not os.path.exists(_HANSEN_DAT):
            pytest.skip("hansen/dur_john.dat not present")
        raw = np.loadtxt(_HANSEN_DAT)
        keep = (raw[:, 4] != -999) & (raw[:, 5] != -999)
        d = raw[keep]
        # growth.R: y = growth, q = GDP60, x = [gdp60, iony, pgro, sch]
        y, q, X = d[:, 8], d[:, 0], d[:, [5, 6, 7]]
        grid, prep, Zs, e = _setup(q, y, X)
        assert len(grid) > 20
        assert np.allclose(tr._sup_lm_het(prep, e),
                           _hansen_quick2_sn(Zs, e, prep["cqq"]), rtol=1e-9, atol=1e-9)

    def test_statistic_is_the_maximum_and_sits_on_a_candidate(self) -> None:
        q, y, X = _synth(seed=3, break_at=0.012)
        grid, prep, Zs, e = _setup(q, y, X)
        res = tr.existence_test(y, q, X, grid, n_boot=5, seed=1)
        sn = tr._sup_lm_het(prep, e)
        assert res["supLM"] == pytest.approx(float(sn.max()))
        assert res["tau_at_sup"] in set(q.tolist())


# =============================================================
# 2. The bootstrap is his
# =============================================================
class TestBootstrapConstruction:
    def test_replicate_refits_and_recomputes(self) -> None:
        """quick=2 recomputes vi and vv from the REFITTED bootstrap residual.
        Reproduce one replicate by hand and check it lands on the same sn."""
        q, y, X = _synth(seed=7)
        grid, prep, Zs, e = _setup(q, y, X)
        mi, n = prep["mi"], prep["n"]
        rng = np.random.default_rng(99)
        y_star = rng.standard_normal(n) * e                    # his rnorm(n)*e
        e_star = y_star - Zs @ (mi @ (Zs.T @ y_star))          # his refit
        assert np.allclose(tr._sup_lm_het(prep, e_star),
                           _hansen_quick2_sn(Zs, e_star, prep["cqq"]),
                           rtol=1e-9, atol=1e-9)

    def test_multiplier_is_per_observation_not_per_group(self) -> None:
        """The bootstrap unit is the tract. Drawing n independent multipliers is
        what makes Hansen's cross-term substitution exact, so the draw count must
        equal the sample size."""
        import inspect
        src = inspect.getsource(tr.existence_test)
        assert "rng.standard_normal(n)" in src, "the wild multiplier is no longer per-observation"
        assert "cluster" not in src.lower(), "a cluster concept re-entered the existence test"

    def test_reproducible_and_p_in_unit_interval(self) -> None:
        q, y, X = _synth(seed=11)
        grid = tr.build_threshold_grid_hansen_trim(q, 0.15, None, 0.0)
        a = tr.existence_test(y, q, X, grid, n_boot=25, seed=4)
        b = tr.existence_test(y, q, X, grid, n_boot=25, seed=4)
        assert a["existence_p"] == b["existence_p"]
        assert a["supLM"] == b["supLM"]
        assert 0.0 < a["existence_p"] <= 1.0

    def test_plus_one_convention_and_its_floor(self) -> None:
        """The declared deviation from his mean(fboot >= ftest): the p can never
        be 0, and its smallest attainable value is 1/(1+B)."""
        q, y, X = _synth(seed=13, break_at=0.010)   # strong break -> no draw beats it
        grid = tr.build_threshold_grid_hansen_trim(q, 0.15, None, 0.0)
        for B in (10, 50):
            p = tr.existence_test(y, q, X, grid, n_boot=B, seed=2)["existence_p"]
            assert p >= 1.0 / (1 + B) - 1e-15
            assert p > 0.0

    def test_power_a_real_break_beats_a_flat_null(self) -> None:
        """Sanity, not calibration: a large planted break must give a smaller p
        than data with no break at all, at the same draw count and seed."""
        grid_kw = dict(n_boot=40, seed=8)
        q1, y1, X1 = _synth(n=400, seed=21, break_at=0.011)
        g1 = tr.build_threshold_grid_hansen_trim(q1, 0.15, None, 0.0)
        q0, y0, X0 = _synth(n=400, seed=21)
        g0 = tr.build_threshold_grid_hansen_trim(q0, 0.15, None, 0.0)
        p_break = tr.existence_test(y1, q1, X1, g1, **grid_kw)["existence_p"]
        p_flat = tr.existence_test(y0, q0, X0, g0, **grid_kw)["existence_p"]
        assert p_break < p_flat


# =============================================================
# 3. The retired branches are gone
# =============================================================
class TestSingleProcedure:
    @pytest.mark.parametrize("gone", ["_sup_lm_cluster", "_cumulative_low_regime_sums"])
    def test_cluster_machinery_removed(self, gone: str) -> None:
        assert not hasattr(tr, gone)

    def test_existence_test_returns_one_p_value(self) -> None:
        q, y, X = _synth(seed=17)
        grid = tr.build_threshold_grid_hansen_trim(q, 0.15, None, 0.0)
        res = tr.existence_test(y, q, X, grid, n_boot=5, seed=1)
        p_keys = [k for k in res if k.startswith("p") or k.endswith("_p")]
        assert p_keys == ["existence_p"], f"more than one existence p-value: {p_keys}"
        for retired in ("supF", "p_homosk", "p_robust_iid", "p_robust_cluster"):
            assert retired not in res
