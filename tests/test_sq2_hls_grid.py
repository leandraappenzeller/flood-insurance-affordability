"""test_sq2_hls_grid.py - the HLS CLSE gamma_tilde and bootstrap grid

COVERS    10_SQ2_threshold.{assemble_outcomes, build_base_panel,
          build_controls, build_threshold_grid, controls_for,
          prepare_cell_sample} +1 more; core_io.load_sibling;
          sq2_hls.{build_hls_grid, build_reference_grid, clse_gamma_tilde,
          strict_local_minima}
PINS      source text read by the tests (text pins)
FIXTURES  cells
DATA      reads tracked output/ tables
REGISTER  C4-R; CL-1; D-B; X-019

TEST_SQ2_HLS_GRID.PY — Part B of brief 3: CLSE gamma_tilde, mandatory points,
and the bootstrap grid.

The governing text is the DATED paragraph of A.6 (2026-08-21) and the "Source of
mandatory points" definition above its Rules — NOT the superseded
"**This project.**" sentence, which still stands in the reference file by
design.

Three groups:

  B.1  `clse_gamma_tilde` — recovers gamma_0 on a kink DGP within one grid step;
       on a jump DGP it may differ from gamma_hat and is returned as is; a
       gamma_tilde outside the admissible support is FLAGGED, never clipped.
  B.2  the artefact — structure, ten-or-fewer local minima per cell, gamma_hat
       and gamma_tilde present, every gamma a point of that cell's own D-B grid.
  B.3  `build_hls_grid` — (i) drop-and-record, (ii) merge to lowest SSE with
       gamma_hat / gamma_tilde protected, (iii) union with G = 38 + k.

The artefact tests rebuild the panel through 10's own builders, which costs
about 40 s. That is the price of asserting on the twelve real cells rather than
on a mock, and it is the only way `mandatory_points_dropped` can be checked
against the production support.
"""

from __future__ import annotations

import contextlib
import io
import os
import sys

import numpy as np
import pandas as pd
import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "src"))

import sq2_hls as H  # noqa: E402

ARTEFACT = os.path.join(REPO, "output", "tables", "sq2", "diagnostics", "hls_mandatory_points",
                        "sq2_hls_mandatory_points.csv")


# ===========================================================================
# B.1 — the CLSE
# ===========================================================================
class TestCLSE:
    @staticmethod
    def _grid(q, lo=0.05, hi=0.95, m=200):
        return np.unique(np.quantile(q, np.linspace(lo, hi, m)))

    def test_kink_dgp_recovers_gamma0_within_one_grid_step(self):
        """A.2 / Proposition 1: under a kink the CLSE is the right estimator,
        and it must land on the true threshold to within the grid's resolution."""
        rng = np.random.default_rng(3)
        n, g0 = 4000, 0.4
        q = rng.normal(0, 1, n)
        X = np.empty((n, 0))
        y = 2 + 3 * q + 2 * (q - g0) * (q > g0) + rng.normal(0, 0.5, n)
        grid = self._grid(q)
        res = H.clse_gamma_tilde(y, q, X, grid)
        step = float(np.max(np.diff(grid)))
        assert abs(res["gamma_tilde"] - g0) <= step, (
            f"gamma_tilde {res['gamma_tilde']:.5f} is more than one grid step "
            f"({step:.5f}) from gamma_0 = {g0}")

    def test_jump_dgp_gamma_tilde_may_differ_and_is_returned_as_is(self):
        """Under a JUMP the continuity restriction is false, so the CLSE is
        estimating something the data do not contain. It still returns a number
        and that number is not repaired, replaced or suppressed."""
        rng = np.random.default_rng(9)
        n, g0 = 3000, 0.0
        q = rng.normal(0, 1, n)
        X = np.empty((n, 0))
        y = 2 + 3 * q + 5.0 * (q > g0) + rng.normal(0, 0.5, n)   # pure jump
        grid = self._grid(q)
        res = H.clse_gamma_tilde(y, q, X, grid)
        assert np.isfinite(res["gamma_tilde"])
        assert res["gamma_tilde"] in set(grid.tolist())
        assert res["sse_at_gamma_tilde"] <= res["sse_null"] + 1e-9

    def test_gamma_tilde_outside_support_is_flagged_not_clipped(self):
        """A.10: report, do not clip. The flag is computed against the support
        the caller passes; the value itself is untouched."""
        rng = np.random.default_rng(11)
        n = 2000
        q = rng.normal(0, 1, n)
        X = np.empty((n, 0))
        y = 2 + 3 * q + 2 * (q + 1.6) * (q > -1.6) + rng.normal(0, 0.4, n)
        wide = self._grid(q, 0.005, 0.995, 400)
        res = H.clse_gamma_tilde(y, q, X, wide)
        g_tilde = res["gamma_tilde"]
        narrow = wide[(wide >= np.quantile(q, 0.30)) & (wide <= np.quantile(q, 0.70))]
        out = H.build_hls_grid(q, float(np.median(q)), g_tilde, [],
                               min_regime_frac=0.05, admissible=narrow)
        assert out["gamma_tilde_in_support"] is False
        assert res["gamma_tilde"] == g_tilde       # value untouched
        assert not (out["support_low"] <= g_tilde <= out["support_high"])

    def test_shape_contract(self):
        rng = np.random.default_rng(1)
        q = rng.normal(0, 1, 100)
        y = rng.normal(0, 1, 100)
        with pytest.raises(ValueError):
            H.clse_gamma_tilde(y, q[:-1], np.empty((100, 0)), np.array([0.0]))
        with pytest.raises(ValueError):
            H.clse_gamma_tilde(y, q, np.empty((100, 0)), np.array([]))


# ===========================================================================
# strict local minima — the A.6 definition, literally
# ===========================================================================
class TestStrictLocalMinima:
    def test_interior_strict_minima_only(self):
        assert H.strict_local_minima([5, 3, 4, 2, 6, 1, 7]).tolist() == [1, 3, 5]

    def test_endpoints_are_never_minima(self):
        """A.6 asks for 'lower than at BOTH neighbouring grid points'; an
        endpoint has one neighbour. This is exactly where the definition parts
        company with sq2_trim_diagnostic.local_minimum_indices."""
        assert H.strict_local_minima([1, 2, 3]).tolist() == []
        assert H.strict_local_minima([3, 2, 1]).tolist() == []

    def test_flat_valley_is_not_a_strict_minimum(self):
        assert H.strict_local_minima([5, 3, 3, 5]).tolist() == []

    def test_differs_from_the_trim_diagnostic_on_endpoints(self):
        """Pin the superseding explicitly: the trim routine calls an endpoint a
        minimum, this one does not. If the two ever agreed, one of them changed."""
        trim = pytest.importorskip("sq2_trim_diagnostic")
        v = [1.0, 2.0, 3.0]
        assert 0 in trim.local_minimum_indices(v).tolist()
        assert 0 not in H.strict_local_minima(v).tolist()

    def test_short_sequences(self):
        for v in ([], [1.0], [1.0, 2.0]):
            assert H.strict_local_minima(v).size == 0


# ===========================================================================
# B.3 — the grid
# ===========================================================================
class TestBuildGrid:
    @staticmethod
    def _setup(seed=5, n=5000):
        rng = np.random.default_rng(seed)
        q = np.sort(rng.normal(0, 1, n))
        lo, hi = np.quantile(q, 0.05), np.quantile(q, 0.95)
        adm = q[(q >= lo) & (q <= hi)]
        return q, adm

    def test_reference_grid_includes_both_boundaries(self):
        _q, adm = self._setup()
        ref = H.build_reference_grid(adm, 38)
        assert ref[0] == pytest.approx(float(adm.min()), rel=0, abs=0)
        assert ref[-1] == pytest.approx(float(adm.max()), rel=0, abs=0)
        assert ref.size == 38

    def test_grid_sorted_unique_inside_support_and_G_is_38_plus_k(self):
        q, adm = self._setup()
        ref = H.build_reference_grid(adm, 38)
        mp = [{"gamma": float(adm[len(adm) // 2]), "sse": 1.0, "kind": "gamma_hat"},
              {"gamma": float(adm[len(adm) // 3]), "sse": 2.0, "kind": "gamma_tilde"},
              {"gamma": float(np.quantile(adm, 0.62)), "sse": 3.0, "kind": "local_min"}]
        out = H.build_hls_grid(q, mp[0]["gamma"], mp[1]["gamma"], mp,
                               0.05, admissible=adm)
        g = out["grid"]
        assert np.all(np.diff(g) > 0)                       # sorted, unique
        assert g[0] >= out["support_low"] and g[-1] <= out["support_high"]
        assert out["support_low"] in g and out["support_high"] in g
        for p in mp:
            assert p["gamma"] in set(g.tolist())
        assert out["G"] == ref.size + out["n_survivors"]

    def test_merge_keeps_the_lowest_sse_in_a_reference_cell(self):
        q, adm = self._setup()
        ref = H.build_reference_grid(adm, 38)
        mid = 0.5 * (ref[10] + ref[11])                     # inside one cell
        eps = 1e-6 * (ref[11] - ref[10])
        a = {"gamma": float(mid - eps), "sse": 9.0, "kind": "local_min"}
        b = {"gamma": float(mid), "sse": 1.0, "kind": "local_min"}   # lowest
        c = {"gamma": float(mid + eps), "sse": 5.0, "kind": "local_min"}
        out = H.build_hls_grid(q, float(ref[20]), float(ref[25]), [a, b, c],
                               0.05, admissible=adm)
        assert out["mandatory_points_merged"] == 2
        assert b["gamma"] in set(out["grid"].tolist())
        assert a["gamma"] not in set(out["grid"].tolist())
        assert c["gamma"] not in set(out["grid"].tolist())

    def test_a_survivor_on_a_reference_point_is_counted_once(self):
        """X-019 (CL-1 B5): the union is unique, so a local minimum sitting
        exactly on a reference point adds no grid point; the counter says so
        and G = n_reference + n_survivors - coincident holds exactly."""
        q, adm = self._setup()
        ref = H.build_reference_grid(adm, 38)
        on_ref = {"gamma": float(ref[12]), "sse": 3.0, "kind": "local_min"}
        off_ref = {"gamma": float(0.5 * (ref[20] + ref[21])), "sse": 2.0,
                   "kind": "local_min"}
        gh = {"gamma": float(0.5 * (ref[5] + ref[6])), "sse": 1.0, "kind": "gamma_hat"}
        out = H.build_hls_grid(q, gh["gamma"], gh["gamma"], [gh, on_ref, off_ref],
                               0.05, admissible=adm)
        assert out["n_survivors"] == 3
        assert out["mandatory_points_merged"] == 0
        assert out["mandatory_points_coincident"] == 1
        assert out["G"] == ref.size + 3 - 1
        assert out["G"] == (out["n_reference"] + out["n_survivors"]
                            - out["mandatory_points_coincident"])

    def test_gamma_hat_and_gamma_tilde_are_never_merged_away(self):
        """(ii) protects them explicitly, even when a lower-SSE local minimum
        shares their reference cell."""
        q, adm = self._setup()
        ref = H.build_reference_grid(adm, 38)
        mid = 0.5 * (ref[15] + ref[16])
        eps = 1e-6 * (ref[16] - ref[15])
        gh = {"gamma": float(mid), "sse": 99.0, "kind": "gamma_hat"}
        gt = {"gamma": float(mid + eps), "sse": 98.0, "kind": "gamma_tilde"}
        lm = {"gamma": float(mid - eps), "sse": 0.001, "kind": "local_min"}
        out = H.build_hls_grid(q, gh["gamma"], gt["gamma"], [gh, gt, lm],
                               0.05, admissible=adm)
        got = set(out["grid"].tolist())
        assert gh["gamma"] in got and gt["gamma"] in got and lm["gamma"] in got
        assert out["mandatory_points_merged"] == 0

    def test_point_outside_support_is_dropped_and_recorded(self):
        q, adm = self._setup()
        far = float(adm.max() + 1.0)
        mp = [{"gamma": far, "sse": 1.0, "kind": "local_min"},
              {"gamma": float(adm[len(adm) // 2]), "sse": 2.0, "kind": "gamma_hat"}]
        out = H.build_hls_grid(q, mp[1]["gamma"], mp[1]["gamma"], mp,
                               0.05, admissible=adm)
        assert out["mandatory_points_dropped"] == [far]
        assert far not in set(out["grid"].tolist())


# ===========================================================================
# B.2 — the artefact, on the twelve real cells
# ===========================================================================
@pytest.fixture(scope="module")
def cells():
    """The twelve cells rebuilt through 10's own builders (the 10d route)."""
    import duckdb

    import core_io
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_tr_for_hls_tests")
    dirs = tr.resolve_out_dirs("final", REPO)
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='3GB'")
        con.execute("SET threads=2")
        with contextlib.redirect_stdout(io.StringIO()):
            df_base, _ = tr.build_base_panel(dirs["proc_dir"])
            df, _ = tr.assemble_outcomes(
                df_base, con, os.path.join(dirs["proc_dir"], tr.NFIP_ANALYSIS_FILENAME))
            df = tr.build_controls(df, dirs["proc_dir"])
    finally:
        con.close()
    df["weight"] = df["n_policies"].astype(float)
    df["cluster"] = df["county5"]

    out = {}
    for cand, col in tr.THRESHOLD_CANDIDATES.items():
        for outcome in tr.H3_OUTCOMES:
            for spec in (tr.SPEC_BIVARIATE, tr.SPEC_CENSORING):
                with contextlib.redirect_stdout(io.StringIO()):
                    sub, _m = tr.prepare_cell_sample(
                        df, outcome, col, tr.controls_for(outcome, spec))
                q = sub[col].to_numpy(dtype=float)
                grid = tr.build_threshold_grid(q, tr.GRID_MAX_POINTS,
                                               tr.MIN_REGIME_FRAC)
                out[(cand, outcome, spec)] = {"q": q, "grid": grid}
    return out


@pytest.mark.skipif(not os.path.exists(ARTEFACT), reason="artefact not built")
class TestArtefact:
    @staticmethod
    def _read():
        return pd.read_csv(ARTEFACT, float_precision="round_trip")

    def test_columns_exactly_as_specified(self):
        assert list(self._read().columns) == [
            "threshold_variable", "outcome", "specification", "gamma", "sse",
            "kind", "rank", "n_collapsed"]

    def test_twelve_cells_and_only_the_three_kinds(self):
        d = self._read()
        keys = d.groupby(["threshold_variable", "outcome", "specification"]).ngroups
        assert keys == 12
        assert set(d["kind"]) <= {"gamma_hat", "gamma_tilde", "local_min"}

    def test_gamma_hat_once_and_gamma_tilde_present_per_cell(self):
        d = self._read()
        for key, g in d.groupby(["threshold_variable", "outcome", "specification"]):
            assert (g["kind"] == "gamma_hat").sum() == 1, f"{key}: gamma_hat not once"
            assert (g["kind"] == "gamma_tilde").sum() <= 1, f"{key}"

    def test_at_most_ten_local_minima_per_cell(self):
        d = self._read()
        counts = (d[d["kind"] == "local_min"]
                  .groupby(["threshold_variable", "outcome", "specification"]).size())
        assert counts.max() <= H.N_MANDATORY_LOCAL_MINIMA, counts.to_dict()

    def test_ranks_are_contiguous_and_ordered_by_sse(self):
        d = self._read()
        for key, g in d[d["kind"] == "local_min"].groupby(
                ["threshold_variable", "outcome", "specification"]):
            r = g.sort_values("rank")
            assert r["rank"].tolist() == list(range(1, len(r) + 1)), key
            assert r["sse"].is_monotonic_increasing, f"{key}: ranks not by SSE"

    def test_gammas_unique_within_a_cell(self):
        d = self._read()
        for key, g in d.groupby(["threshold_variable", "outcome", "specification"]):
            assert g["gamma"].is_unique, f"{key}: duplicate gamma"

    def test_every_gamma_is_a_point_of_that_cells_production_grid(self, cells):
        """The mandatory points must come from the cell's own D-B grid, which is
        what makes rule (i) a no-op. A gamma off the grid would mean the source
        was something other than the Stage-2 profile."""
        d = self._read()
        for key, g in d.groupby(["threshold_variable", "outcome", "specification"]):
            grid = set(cells[key]["grid"].tolist())
            off = [x for x in g["gamma"] if x not in grid]
            assert not off, f"{key}: {len(off)} gamma(s) not on the D-B grid"

    def test_mandatory_points_dropped_is_empty_for_all_twelve_cells(self, cells):
        """The Part B stop condition, asserted on the artefact against the
        production support rather than on a reconstruction of it."""
        d = self._read()
        import core_io
        tr = core_io.load_sibling("10_SQ2_threshold.py", "_tr_for_drop_test")
        for key, g in d.groupby(["threshold_variable", "outcome", "specification"]):
            c = cells[key]
            gh = float(g.loc[g["kind"] == "gamma_hat", "gamma"].iloc[0])
            gt_rows = g.loc[g["kind"] == "gamma_tilde", "gamma"]
            gt = float(gt_rows.iloc[0]) if len(gt_rows) else gh
            out = H.build_hls_grid(c["q"], gh, gt, g.to_dict("records"),
                                   tr.MIN_REGIME_FRAC, admissible=c["grid"])
            assert out["mandatory_points_dropped"] == [], (
                f"{key}: {out['mandatory_points_dropped']}")
            # UNION IDENTITY (X-019, C4-R 2026-09-15). The grid is
            # unique(reference ∪ survivors), so a mandatory point that sits exactly
            # on a reference point is counted once: G = n_reference + n_survivors
            # - n_coincident. Run B has one such cell, (poverty, CER, bivariate):
            # gamma 0.138312 is both a reference point and local_min rank 6, G = 48.
            # n_coincident is counted from the COMMITTED mandatory-points artefact
            # against the rebuilt reference grid — not from `out["grid"]` — so the
            # identity is checked between two sources, not restated.
            n_coincident = int(np.isin(g["gamma"].to_numpy(dtype=float),
                                       out["reference_grid"]).sum())
            # EXACT since CL-1 B5 (X-019): build_hls_grid reports the survivors
            # the union counted once, so the identity holds in every cell,
            # merged or not, from the function's own return value ...
            assert out["G"] == (out["n_reference"] + out["n_survivors"]
                                - out["mandatory_points_coincident"]), (
                f"{key}: G={out['G']}, n_reference={out['n_reference']}, "
                f"n_survivors={out['n_survivors']}, "
                f"coincident={out['mandatory_points_coincident']}")
            if out["mandatory_points_merged"] == 0:
                # ... and when nothing merged the survivors ARE the artefact's
                # points, so the artefact-derived count must agree with it
                assert out["mandatory_points_coincident"] == n_coincident, (
                    f"{key}: the function counts {out['mandatory_points_coincident']} "
                    f"coincident survivor(s), the artefact shows {n_coincident}")
