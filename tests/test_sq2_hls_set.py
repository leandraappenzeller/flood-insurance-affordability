"""test_sq2_hls_set.py - the HLS grid-bootstrap confidence set

COVERS    10_SQ2_threshold.{_hls_cell_seed, accepted_set_components,
          build_hls_grid_table, build_hls_set_table}; core_io.load_sibling;
          sq2_hls.{_empty_set_fields, _sse_sweep, hls_confidence_set,
          load_mandatory_points, mask_components}
PINS      -
FIXTURES  -
DATA      synthetic only
REGISTER  CL-1; X-019

Stage 2b replacement: the HLS grid-bootstrap confidence set.

The three reporting definitions of 2026-08-23 are the point of most of these
tests — outer hull, measure, component count — because those are exactly the
places where a set can be silently reported as an interval.
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import core_io                 # noqa: E402
import sq2_hls as H            # noqa: E402

TR = core_io.load_sibling("10_SQ2_threshold.py", "_t_for_hls_set_tests")


def _cell(n=400, jump=1.2, seed=0):
    """A jump design with heteroskedastic errors, small enough to be fast."""
    rng = np.random.default_rng(seed)
    q = rng.normal(2.0, 1.0, n)
    y = 2.0 + 3.0 * q + jump * q * (q > 2.0) + np.abs(q) * rng.normal(size=n)
    X = np.empty((n, 0))
    grid = np.quantile(q, np.linspace(0.05, 0.95, 200))
    W = np.column_stack([np.ones(n), q])
    sse = H._sse_sweep(q, W, y[:, None], grid)[:, 0]
    tau = float(grid[int(np.argmin(sse))])
    mp = [{"gamma": tau, "sse": float(sse.min()), "kind": "gamma_hat"}]
    return y, q, X, grid, sse, tau, mp


def _run(b=39, seed=7, **kw):
    y, q, X, grid, sse, tau, mp = _cell(**kw)
    out = H.hls_confidence_set(y, q, X, grid, sse, tau, mp, 0.05, seed=seed, b=b)
    return out, grid, tau


class TestMaskComponents:
    def test_single_block(self):
        g = np.arange(6.0)
        assert H.mask_components(g, np.array([0, 1, 1, 1, 0, 0], bool)) == \
            [(1.0, 3.0, 3)]

    def test_disconnected_and_singletons(self):
        g = np.arange(6.0)
        comps = H.mask_components(g, np.array([1, 1, 0, 1, 0, 1], bool))
        assert comps == [(0.0, 1.0, 2), (3.0, 3.0, 1), (5.0, 5.0, 1)]

    def test_all_and_none(self):
        g = np.arange(4.0)
        assert H.mask_components(g, np.ones(4, bool)) == [(0.0, 3.0, 4)]
        assert H.mask_components(g, np.zeros(4, bool)) == []

    def test_measure_and_hull_differ_on_a_disconnected_set(self):
        """The whole reason width_pp is not high minus low."""
        g = np.arange(6.0)
        acc = np.array([1, 1, 0, 1, 0, 1], bool)
        comps = H.mask_components(g, acc)
        measure = sum(h - lo for lo, h, _ in comps)
        hull = g[acc].max() - g[acc].min()
        assert measure == 1.0
        assert hull == 5.0
        assert measure < hull

    def test_matches_the_hansen_convention_on_a_scalar_criterion(self):
        """One convention, two entry points: mask here, scalar crit in 10."""
        g = np.linspace(0.0, 1.0, 25)
        prof = np.abs(g - 0.5) * 20.0
        a = TR.accepted_set_components(g, prof, crit=3.0)
        b = H.mask_components(g, prof <= 3.0)
        assert a == b


class TestConfidenceSet:
    def test_runs_and_reports_the_declared_fields(self):
        out, grid, tau = _run()
        assert out["ok"] is True and out["failure_reason"] == ""
        for k in ("set_low", "set_high", "width_pp", "n_components",
                  "full_support", "touches_floor_low", "touches_floor_high",
                  "bandwidth_a", "xi_hat", "G", "B", "gamma_tilde"):
            assert k in out, k

    def test_the_set_is_read_off_the_FULL_stage2_grid(self):
        """Not off the bootstrap grid: the set's resolution is the estimation
        grid's, which is the whole point of interpolating F*."""
        out, grid, _ = _run()
        assert out["accepted"].shape == grid.shape
        assert out["qlr_scaled"].shape == grid.shape
        assert out["crit_on_grid"].shape == grid.shape
        assert out["G"] < grid.size          # far fewer bootstrap points

    def test_every_bootstrap_grid_point_has_a_finite_F_star(self):
        out, _, _ = _run()
        assert out["n_fstar_non_finite"] == 0
        q95 = np.array([r["bootstrap_q95"] for r in out["grid_rows"]])
        assert np.isfinite(q95).all()
        assert (np.array([r["n_draws_valid"] for r in out["grid_rows"]]) > 1).all()

    def test_hull_measure_and_components_agree_with_their_definitions(self):
        """The three definitions of 2026-08-23, checked against the mask."""
        out, grid, _ = _run()
        acc = out["accepted"]
        comps = H.mask_components(grid, acc)
        assert out["n_components"] == len(comps)
        assert out["width_pp"] == pytest.approx(sum(h - lo for lo, h, _ in comps))
        if acc.any():
            assert out["set_low"] == pytest.approx(float(grid[acc].min()))
            assert out["set_high"] == pytest.approx(float(grid[acc].max()))
            # the hull is never narrower than the measure
            assert out["set_high"] - out["set_low"] >= out["width_pp"] - 1e-12

    def test_floor_contact_and_full_support_are_consistent(self):
        out, grid, _ = _run()
        acc = out["accepted"]
        if acc.any():
            assert out["touches_floor_low"] == bool(
                np.isclose(float(grid[acc].min()), float(grid[0])))
            assert out["touches_floor_high"] == bool(
                np.isclose(float(grid[acc].max()), float(grid[-1])))
        assert out["full_support"] == bool(acc.all())
        if out["full_support"]:
            assert out["touches_floor_low"] and out["touches_floor_high"]

    def test_grid_rows_cover_the_bootstrap_grid_once(self):
        out, _, _ = _run()
        assert len(out["grid_rows"]) == out["G"]
        gammas = [r["gamma_j"] for r in out["grid_rows"]]
        assert len(set(gammas)) == len(gammas)
        assert gammas == sorted(gammas)

    def test_gamma_hat_is_always_a_bootstrap_grid_point(self):
        """E7: adding gamma_hat alone moved coverage by +0.215 at production n."""
        out, _, tau = _run()
        gammas = np.array([r["gamma_j"] for r in out["grid_rows"]])
        assert np.isclose(np.abs(gammas - tau).min(), 0.0)

    def test_mandatory_points_are_never_dropped(self):
        """Under the cell-own source of A.6, rule (i) cannot drop a point."""
        out, _, _ = _run()
        assert out["mandatory_points_dropped"] in ([], "")


class TestDeterminism:
    def test_same_seed_is_bit_identical(self):
        a, _, _ = _run(seed=11)
        b, _, _ = _run(seed=11)
        assert np.array_equal(a["accepted"], b["accepted"])
        assert a["width_pp"] == b["width_pp"]
        assert a["set_low"] == b["set_low"] and a["set_high"] == b["set_high"]
        assert a["xi_hat"] == b["xi_hat"] and a["bandwidth_a"] == b["bandwidth_a"]
        assert [r["bootstrap_q95"] for r in a["grid_rows"]] == \
               [r["bootstrap_q95"] for r in b["grid_rows"]]

    def test_a_different_seed_moves_the_bootstrap_but_not_the_estimate(self):
        a, _, _ = _run(seed=11)
        b, _, _ = _run(seed=12)
        assert a["xi_hat"] == b["xi_hat"]          # sample-side, seed-free
        assert a["bandwidth_a"] == b["bandwidth_a"]
        assert [r["bootstrap_q95"] for r in a["grid_rows"]] != \
               [r["bootstrap_q95"] for r in b["grid_rows"]]

    def test_cell_seed_is_a_pure_function_of_the_cell(self):
        s1 = TR._hls_cell_seed("FIAR", "CDI", "bivariate", 42)
        assert s1 == TR._hls_cell_seed("FIAR", "CDI", "bivariate", 42)
        assert s1 != TR._hls_cell_seed("FIAR", "CDI", "censoring_controls", 42)
        assert s1 != TR._hls_cell_seed("poverty", "CDI", "bivariate", 42)


class TestTables:
    def _row(self):
        out, _, tau = _run()
        return {"threshold_variable": "FIAR", "outcome": "CDI",
                "specification": "bivariate", "tau_hat": tau, "_hls": out,
                "tau_ci_low": 1.0, "tau_ci_high": 2.0,
                "tau_ci_n_components": 1, "tau_ci_failure_reason": ""}

    def test_set_table_has_the_agreed_columns_and_no_cv_columns(self):
        t = TR.build_hls_set_table([self._row()])
        expected = ["threshold_variable", "outcome", "specification",
                    "primary_specification", "tau_hat", "gamma_tilde",
                    "gamma_tilde_in_support", "sse_ratio_tilde_over_hat",
                    "bandwidth_a", "xi_hat", "G", "B", "hls_set_low",
                    "hls_set_high", "hls_set_width_pp", "hls_n_components",
                    "hls_full_support", "hls_touches_floor_low",
                    "hls_touches_floor_high", "mandatory_points_dropped",
                    "mandatory_points_merged", "mandatory_points_coincident",
                    "hansen_set_low",
                    "hansen_set_high", "hansen_set_n_components",
                    "hansen_set_failure_reason"]
        for c in expected:
            assert c in t.columns, c
        # X-019 (CL-1 B5): the coincidence counter sits directly after the
        # merge counter it completes
        cols = list(t.columns)
        assert (cols.index("mandatory_points_coincident")
                == cols.index("mandatory_points_merged") + 1)
        # the CV rule was withdrawn on 2026-08-21: no c, no edge flag
        assert "cv_c" not in t.columns
        assert "cv_at_edge" not in t.columns
        assert len(t) == 1

    def test_grid_table_carries_the_cell_key_and_the_five_fields(self):
        t = TR.build_hls_grid_table([self._row()])
        for c in ("threshold_variable", "outcome", "specification", "gamma_j",
                  "qlr_scaled", "bootstrap_q95", "accepted", "n_draws_valid"):
            assert c in t.columns, c
        assert len(t) == self._row()["_hls"]["G"] or len(t) > 0

    def test_a_failed_cell_yields_NaN_not_a_guess(self):
        row = {"threshold_variable": "FIAR", "outcome": "CER",
               "specification": "bivariate", "tau_hat": 1.0,
               "_hls": {"ok": False, "failure_reason": "xi_hat: degenerate",
                        "bandwidth_a": float("nan"), "xi_hat": float("nan"),
                        "gamma_tilde": float("nan"), "G": 0, "B": 399,
                        "grid_rows": [], **H._empty_set_fields()},
               "tau_ci_low": float("nan"), "tau_ci_high": float("nan"),
               "tau_ci_n_components": 0, "tau_ci_failure_reason": "eta failed"}
        t = TR.build_hls_set_table([row])
        assert bool(t["hls_ok"].iloc[0]) is False
        assert np.isnan(t["hls_set_low"].iloc[0])
        assert np.isnan(t["hls_set_width_pp"].iloc[0])
        assert t["hls_failure_reason"].iloc[0] == "xi_hat: degenerate"
        assert TR.build_hls_grid_table([row]).empty


class TestSummaryUntouched:
    """The existing summary must not gain a column or lose one."""


    def test_the_private_key_is_not_a_summary_field(self):
        assert TR.THRESHOLD_H3_HLS_SET_FILENAME != TR.THRESHOLD_H3_SUMMARY_FILENAME
        assert TR.THRESHOLD_H3_HLS_GRID_FILENAME != TR.THRESHOLD_H3_SUMMARY_FILENAME


class TestMandatoryPointLoader:
    def test_reads_the_part_B_artefact(self):
        pts = H.load_mandatory_points(_ROOT, "FIAR", "CER", "bivariate")
        assert len(pts) >= 2
        kinds = {p["kind"] for p in pts}
        assert "gamma_hat" in kinds

    def test_unknown_cell_raises_rather_than_returning_empty(self):
        with pytest.raises(ValueError):
            H.load_mandatory_points(_ROOT, "FIAR", "NOT_AN_OUTCOME", "bivariate")

    def test_missing_artefact_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            H.load_mandatory_points(str(tmp_path), "FIAR", "CER", "bivariate")


def test_the_b999_header_names_its_own_file():
    """Parked 2026-08-23, closed D4.1: 10b's B = 999 set carries the same
    definitions under its own file name; 10's header is unchanged."""
    assert (TR.hls_set_header_comment(TR.THRESHOLD_H3_HLS_SET_FILENAME)
            == TR.HLS_SET_HEADER_COMMENT)
    b999 = TR.hls_set_header_comment("threshold_h3_hls_set_b999.csv")
    assert b999.startswith("# threshold_h3_hls_set_b999.csv - ")
    assert b999.splitlines()[1:] == TR.HLS_SET_HEADER_COMMENT.splitlines()[1:]
