"""Tests for the HLS grid bootstrap with and without the kernel scale.

The tests cover the MC-U comparison (docs/decisions_sq1.md) in sq2_hls_mc
and sq2_hls_diagnostics. The kernel path must reproduce the validated
statistic draw for draw; the unscaled arm must be the raw QLR on both
sides; a two-arm run must give each arm what a one-arm run gives; and a
pass that burns grids must consume E7's random stream exactly, so that
coverage_scaled_first200 is a reproduction check.

Notes
-----
Simulated samples only. tests/fixtures/hls_mc_kernel_golden.json holds the
kernel path's output captured before the `scale` option existed. Results
are compared through `same`: structure, integers and flags exactly, floats
to the golden tolerances, because BLAS builds differ in the last digits.
The random stream position after each call is compared exactly. Runner
writes go to tmp_path.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys

import numpy as np
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import sq2_hls_diagnostics as D  # noqa: E402

import sq2_hls as H  # noqa: E402
import sq2_hls_mc as M  # noqa: E402

_GOLDEN_PATH = os.path.join(_ROOT, "tests", "fixtures", "hls_mc_kernel_golden.json")
with open(_GOLDEN_PATH, encoding="utf-8") as _fh:
    GOLDEN = json.load(_fh)
NB = GOLDEN["n_boot"]


def plain(x):
    """Convert numpy values to JSON-native ones, as the fixture was written.

    Parameters
    ----------
    x : object
        A value, possibly nested in dicts, lists or tuples.

    Returns
    -------
    object
        The same structure with numpy arrays and scalars converted.
    """
    if isinstance(x, dict):
        return {str(k): plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    if isinstance(x, np.ndarray):
        return plain(x.tolist())
    if isinstance(x, np.floating):
        return float(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


#: Floats in the golden comparisons agree to these tolerances. The kernel
#: path goes through BLAS, whose last digits depend on the build, so an exact
#: pin would tie the suite to the machine the fixture was captured on. The
#: QLR is n times a difference of two SSEs, so the cancellation leaves an
#: absolute error near 1e-11 on values close to zero; the absolute
#: tolerance covers that, and both stay far below any change a code edit
#: would cause.
GOLDEN_REL_TOL: float = 1e-9
GOLDEN_ABS_TOL: float = 1e-9


def same(got, want) -> bool:
    """Compare a result with its golden value, floats to the golden tolerances.

    Parameters
    ----------
    got : object
        The result, after `plain`.
    want : object
        The golden value from the fixture.

    Returns
    -------
    bool
        True when the structures match, every int, bool, str and None is
        equal, and every float agrees to GOLDEN_REL_TOL or GOLDEN_ABS_TOL
        (NaN matches NaN).
    """
    if isinstance(want, dict):
        return (isinstance(got, dict) and got.keys() == want.keys()
                and all(same(got[k], want[k]) for k in want))
    if isinstance(want, list):
        return (isinstance(got, list) and len(got) == len(want)
                and all(same(g, w) for g, w in zip(got, want, strict=True)))
    if isinstance(want, float) or isinstance(got, float):
        if isinstance(got, bool) or isinstance(want, bool):
            return False
        if not isinstance(got, (int, float)) or not isinstance(want, (int, float)):
            return False
        if math.isnan(got) or math.isnan(want):
            return math.isnan(got) and math.isnan(want)
        return math.isclose(got, want, rel_tol=GOLDEN_REL_TOL, abs_tol=GOLDEN_ABS_TOL)
    return type(got) is type(want) and got == want


def _cell(design, phi, g0, n):
    """Return a Monte Carlo cell specification."""
    return {"design": design, "phi": phi, "gamma0": g0, "n": n}


# =============================================================
# 1. The kernel path equals the fixture captured before `scale` existed
# =============================================================
class TestKernelGolden:
    @pytest.mark.parametrize("i", range(len(GOLDEN["run_cell"])))
    @pytest.mark.parametrize("explicit", [False, True])
    def test_run_cell(self, i, explicit):
        g = GOLDEN["run_cell"][i]
        kw = {"scale": "kernel"} if explicit else {}
        res = M.run_cell(g["cell"], seed=M.cell_seed(g["cell"]), r=g["r"],
                         n_boot=NB, **kw)
        res.pop("seconds")
        assert same(plain(res), g["result"])

    @pytest.mark.parametrize("i", range(len(GOLDEN["run_cell_long"])))
    def test_run_cell_long(self, i):
        # R = 40 gives enough hits that a changed critical value shows; the
        # fixture records the source it was computed from (run_cell_long_source).
        g = GOLDEN["run_cell_long"][i]
        res = M.run_cell(g["cell"], seed=M.cell_seed(g["cell"]), r=g["r"],
                         n_boot=NB)
        res.pop("seconds")
        assert same(plain(res), g["result"])

    @pytest.mark.parametrize("i", range(len(GOLDEN["one_replication"])))
    def test_one_replication(self, i):
        g = GOLDEN["one_replication"][i]
        c = g["cell"]
        rng = np.random.default_rng(M.cell_seed(c))
        res = M.one_replication(c["design"], c["phi"], c["gamma0"], c["n"], rng,
                                n_boot=NB)
        assert same(plain(res), g["result"])
        assert float(rng.random()) == g["rng_after"]

    def test_f_star(self):
        rng = np.random.default_rng(11)
        y, q, W, _ = M.simulate("C", None, "3rd quartile", 150, rng)
        st = D._step1(y, q, W, 1.0)
        grids = D.e7_grids(q, st["grid"], st["sse"], st["gamma_hat"], y)
        for g in GOLDEN["f_star"]:
            r2 = np.random.default_rng(12)
            F, pin = D._f_star(q, W, y, st["resid"], st["grid"], grids[g["grid"]],
                               st["a"], NB, r2, "V1", "normal", st["coef_hat"])
            assert same(plain(F), g["F"]) and same(plain(pin), g["pin"])
            assert float(r2.random()) == g["rng_after"]

    @pytest.mark.parametrize("key", ["run_e7", "run_e7_long"])
    def test_run_e7_long(self, key):
        g = GOLDEN[key]
        rows, _ = D.run_e7(r=g["r"], progress=False, cell=g["cell"], n_boot=NB)
        assert same(plain(rows), g["rows"])

    @pytest.mark.parametrize("key", ["run_e9_cell", "run_e9_cell_long"])
    def test_run_e9_cell(self, key):
        g = GOLDEN[key]
        res = D.run_e9_cell(g["cell"], g["r"], g["variant"], g["law"], n_boot=NB)
        assert same(plain(res), g["result"])

    def test_the_fixture_was_captured_on_the_pre_switch_source(self):
        assert GOLDEN["captured_at"].startswith("8081334")
        assert GOLDEN["src_tree"] == GOLDEN["run_cell_long_tree"] == \
            "ead7b7845d56c396a03dd2f9696e3dcdb68d201c"


# =============================================================
# 2. The unscaled statistic, and the two-arm pairing
# =============================================================
class TestUnscaledStatistic:
    def test_none_gives_the_raw_qlr_at_gamma0(self):
        rng = np.random.default_rng(3)
        res = M.one_replication("C", None, "median", 100, rng, n_boot=NB,
                                scale="none")
        # independently: the same sample, SSE by direct OLS on every grid point
        y, q, W, g0 = M.simulate("C", None, "median", 100, np.random.default_rng(3))
        grid = M.estimation_grid(q)
        sse = [M._fit_full(q, W, y, float(g))[3] for g in grid]
        sse_hat = min(sse)
        raw = 100 * (M._fit_full(q, W, y, g0)[3] - sse_hat) / sse_hat
        assert np.isfinite(res["qlr_g0"])
        assert res["qlr_g0"] == pytest.approx(raw, rel=1e-9)
        assert res["ok"] and np.isnan(res["xi_hat"])
        assert len(res["hits"]) == len(M.ZETAS)

    def test_none_never_computes_the_scale(self, monkeypatch):
        def boom(*a, **k):
            raise AssertionError("xi_hat called")
        monkeypatch.setattr(H, "xi_hat", boom)
        monkeypatch.setattr(M, "_xi_star_by_group", boom)
        res = M.one_replication("B", "1/4", "median", 100,
                                np.random.default_rng(4), n_boot=NB, scale="none")
        assert res["ok"]
        with pytest.raises(AssertionError, match="xi_hat called"):
            M.one_replication("B", "1/4", "median", 100,
                              np.random.default_rng(4), n_boot=NB)

    @pytest.mark.parametrize("seed", [1, 2, 3])
    def test_both_equals_each_single_arm(self, seed):
        out = {}
        for scale in ("kernel", "none", "both"):
            rng = np.random.default_rng(seed)
            out[scale] = (M.one_replication("A", "1/4", "median", 100, rng,
                                            n_boot=NB, scale=scale), rng.random())
        k, n, b = out["kernel"][0], out["none"][0], out["both"][0]
        assert b["hits"] == k["hits"] and b["hits_unscaled"] == n["hits"]
        assert b["qlr_g0"] == n["qlr_g0"]
        assert {key: b[key] for key in k} == k          # kernel dict, plus two keys
        assert out["kernel"][1] == out["none"][1] == out["both"][1]

    def test_run_cell_both_is_the_kernel_run_plus_the_raw_arm(self):
        c = _cell("C", None, "median", 100)
        k = M.run_cell(c, seed=M.cell_seed(c), r=4, n_boot=NB)
        n = M.run_cell(c, seed=M.cell_seed(c), r=4, n_boot=NB, scale="none")
        b = M.run_cell(c, seed=M.cell_seed(c), r=4, n_boot=NB, scale="both")
        assert list(b["coverage"]) == list(k["coverage"])
        assert list(b["coverage_unscaled"]) == list(n["coverage"])
        assert b["n_valid"] == k["n_valid"] and b["n_dropped_xi"] == 0

    def test_f_star_both_equals_each_single_arm(self):
        y, q, W, _ = M.simulate("C", None, "median", 150, np.random.default_rng(8))
        st = D._step1(y, q, W, 1.0)
        bg = M.bootstrap_grid(st["grid"])
        got = {}
        for scale in ("kernel", "none", "both"):
            rng = np.random.default_rng(9)
            got[scale] = D._f_star(q, W, y, st["resid"], st["grid"], bg, st["a"],
                                   NB, rng, "V1", "normal", st["coef_hat"],
                                   scale=scale) + (rng.random(),)
        F, pin, after = got["both"]
        assert np.array_equal(F["kernel"], got["kernel"][0])
        assert np.array_equal(F["none"], got["none"][0])
        assert pin == got["kernel"][1] and after == got["kernel"][2] == got["none"][2]
        assert np.all(np.isfinite(F["none"])) and np.all(F["none"] >= 0)

    def test_an_unknown_scale_is_refused(self):
        with pytest.raises(ValueError):
            M.one_replication("C", None, "median", 100, np.random.default_rng(0),
                              n_boot=NB, scale="half")
        with pytest.raises(ValueError):
            M.run_cell(_cell("C", None, "median", 100), seed=1, r=1, scale="")
        with pytest.raises(ValueError):
            D.run_e7(r=1, progress=False, cell=_cell("C", None, "median", 150),
                     n_boot=NB, scale="both")
        with pytest.raises(ValueError):
            D.run_e9_cell(_cell("C", None, "median", 150), 1, "V1", "normal",
                          n_boot=NB, scale="both")


# =============================================================
# 3. Burned grids: the stream is E7's, replication for replication
# =============================================================
class TestE7Stream:
    CELL = _cell("C", None, "3rd quartile", 150)

    def _recs(self, **kw):
        return list(D._e7_replications(self.CELL, 3, 1.0, NB, **kw))

    @pytest.mark.parametrize("grid,burn", [("G2", ("G0", "G1")),
                                           ("G0", ("G1", "G2"))])
    def test_a_burned_pass_reproduces_the_full_pass(self, grid, burn):
        full = self._recs(scale="kernel")
        part = self._recs(scale="kernel", grids=(grid,), burn=burn)
        assert [r[grid] for r in full] == [r[grid] for r in part]

    def test_without_the_burn_the_stream_moves(self):
        full = self._recs(scale="kernel")
        part = self._recs(scale="kernel", grids=("G2",))
        assert [r["G2"] for r in full] != [r["G2"] for r in part]

    def test_both_carries_the_kernel_records_unchanged(self):
        k = self._recs(scale="kernel", grids=("G2",), burn=("G0", "G1"))
        b = self._recs(scale="both", grids=("G2",), burn=("G0", "G1"))
        for rk, rb in zip(k, b, strict=True):
            assert rb["G2"]["hits"]["kernel"] == rk["G2"]["hits"]["kernel"]
            assert rb["G2"]["width"]["kernel"] == rk["G2"]["width"]["kernel"]

    def test_only_the_hypothesis_g2_pass_is_an_e7_stream(self):
        by = {s["id"]: s for s in D.SC_PLAN}
        assert D._sc_is_e7_stream(by["C23000q-G2"], M.B_BOOTSTRAP, H.ROT_C)
        assert D._sc_is_e7_stream(by["C23000q-G0"], M.B_BOOTSTRAP, H.ROT_C)
        assert not D._sc_is_e7_stream(by["A23000m"], M.B_BOOTSTRAP, H.ROT_C)
        assert not D._sc_is_e7_stream(by["C23000q-G2"], 19, H.ROT_C)
        assert M.cell_seed(by["C23000q-G2"]) == M.cell_seed(D.E7_CELL)


# =============================================================
# 4. The plan and the runner
# =============================================================
class TestPlan:
    def test_the_plan_is_the_ruling(self):
        ids = [s["id"] for s in D.SC_PLAN]
        assert ids == ["A500m", "A500q", "B500m", "B500q", "C500m", "C500q",
                       "C23000q-G2", "C23000q-G0", "A23000m"]
        for s in D.SC_PLAN[:6]:
            assert s["n"] == 500 and s["R"] == 1000 and s["grids"] == ("G0",)
            assert s["phi"] in ("1/4", None) and D._sc_published(s) is not None
        by = {s["id"]: s for s in D.SC_PLAN}
        assert by["C23000q-G2"]["R"] == by["C23000q-G0"]["R"] == 400
        assert by["A23000m"]["R"] == 200 and by["A23000m"]["grids"] == ("G2",)
        assert all("G1" not in s["grids"] for s in D.SC_PLAN)

    def test_the_comparison_is_not_an_e_series_artefact(self):
        assert sorted(D.DIAGS) == ["e7", "e8", "e9"]


TINY = (
    D._sc_cell("Cs", "C", None, "median", 100, 2, ("G0",)),
    D._sc_cell("As", "A", "1/4", "median", 100, 2, ("G0",)),
    D._sc_cell("Cl", "C", None, "3rd quartile", 600, 2, ("G2",), burn=("G0", "G1")),
)


def _read(path):
    """Read a CSV file into a list of row dicts."""
    import csv
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


class TestRunner:
    def _run(self, out, *cells):
        argv = ["--scale-comparison", "--out-dir", str(out)]
        if cells:
            argv += ["--cells", ",".join(cells)]
        D.scale_comparison_main(argv, _ROOT, plan=TINY, n_boot=NB)

    def test_writes_the_ruled_columns_and_merges(self, tmp_path):
        self._run(tmp_path, "Cs")
        self._run(tmp_path, "Cl")
        rows = _read(tmp_path / D.SC_CSV)
        assert tuple(rows[0].keys()) == D.SC_COLUMNS
        assert len(rows) == 6
        assert {r["grid"] for r in rows} == {"G0", "G2"}
        g0 = [r for r in rows if r["grid"] == "G0"]
        g2 = [r for r in rows if r["grid"] == "G2"]
        assert all(r["median_width_scaled"] == "NaN" for r in g0)
        assert all(float(r["median_width_unscaled"]) >= 0 for r in g2)
        assert all(r["hls_published"] == "" for r in g2)          # n = 600
        assert all(r["coverage_scaled_first200"] == "" for r in rows)
        self._run(tmp_path, "Cs")                                 # re-run replaces
        assert len(_read(tmp_path / D.SC_CSV)) == 6

    def test_published_and_differences(self, tmp_path):
        self._run(tmp_path, "As")
        rows = _read(tmp_path / D.SC_CSV)
        pub = [c for c in M.A7_CELLS if c["design"] == "A" and c["phi"] == "1/4"
               and c["gamma0"] == "median" and c["n"] == 100][0]["cov"]
        for r, p in zip(rows, pub, strict=True):
            assert float(r["hls_published"]) == p
            assert float(r["diff_unscaled"]) == pytest.approx(
                float(r["coverage_unscaled"]) - p, abs=1e-4)
            z = float(r["nominal"])
            assert float(r["se_mc"]) == pytest.approx(
                (z * (1 - z) / int(r["R_valid"])) ** 0.5, abs=1e-4)

    def test_manifest_hashes_the_lf_bytes(self, tmp_path):
        self._run(tmp_path, "Cs")
        csv_bytes = (tmp_path / D.SC_CSV).read_bytes()
        assert b"\r\n" not in csv_bytes
        with open(tmp_path / D.SC_MANIFEST, encoding="utf-8") as fh:
            man = json.load(fh)
        assert man["csv_sha256"] == hashlib.sha256(csv_bytes).hexdigest()
        assert man["verdict_sha256"] == hashlib.sha256(
            (tmp_path / D.SC_VERDICT_CSV).read_bytes()).hexdigest()
        assert man["cells"]["Cs"]["R"] == 2 and man["cells"]["Cs"]["B"] == NB

    def test_unknown_cell_is_refused_before_any_write(self, tmp_path):
        out = tmp_path / "never"
        with pytest.raises(SystemExit, match="unknown cell"):
            self._run(out, "Cs", "nope")
        assert not out.exists()

    def test_main_routes_without_validating(self, monkeypatch):
        seen = []
        monkeypatch.setattr(D, "scale_comparison_main",
                            lambda argv, base: seen.append(argv))
        monkeypatch.setattr(D, "validate", lambda base: pytest.fail("validated"))
        D.main(["--scale-comparison", "--cells", "A500m"])
        assert seen == [["--scale-comparison", "--cells", "A500m"]]


# =============================================================
# 5. The decision rule, applied by code
# =============================================================
def _rows(cov_u, cov_s=None, kink=None):
    """Build synthetic coverage rows for the six n = 500 plan cells."""
    rows = []
    for s in D.SC_PLAN[:6]:
        pub = D._sc_published(s)
        for zi, z in enumerate(M.ZETAS):
            rows.append({"design": s["design"], "phi": s["phi"] or "",
                         "gamma0_pos": s["gamma0"], "n": 500, "grid": "G0",
                         "nominal": z, "hls_published": pub[zi],
                         "coverage_unscaled": round(pub[zi] + cov_u, 4),
                         "coverage_scaled": round(pub[zi] + (cov_s or 0.0), 4)})
    if kink is not None:
        for z in M.ZETAS:
            rows.append({"design": "C", "phi": "", "gamma0_pos": "3rd quartile",
                         "n": 23000, "grid": "G2", "nominal": z, "hls_published": "",
                         "coverage_unscaled": round(z + kink, 4),
                         "coverage_scaled": z})
    return rows


class TestVerdict:
    def _by(self, out, limb):
        return [r for r in out if r["limb"] == limb]

    def test_all_within_passes(self):
        out = D.sc_verdict(_rows(0.01, 0.0, kink=-0.02))
        assert all(r["pass"] is True for r in out)
        assert self._by(out, "decision_rule")[0]["pass"] is True

    def test_the_band_edge_passes(self):
        out = D.sc_verdict(_rows(0.03, 0.0, kink=0.03))
        assert all(r["pass"] is True for r in out)

    def test_a_mean_deviation_beyond_3pp_fails(self):
        out = D.sc_verdict(_rows(-0.031, -0.031, kink=0.0))
        assert all(r["pass"] is False for r in self._by(out, "n500_mean_dev_unscaled"))
        assert all(r["pass"] is True for r in self._by(out, "n500_pointwise_excess"))
        assert self._by(out, "decision_rule")[0]["pass"] is False

    def test_a_pointwise_excess_beyond_3pp_fails(self):
        out = D.sc_verdict(_rows(0.029, -0.002, kink=0.0))
        ex = self._by(out, "n500_pointwise_excess")
        assert all(r["value"] == pytest.approx(0.027, abs=1e-9) for r in ex)
        out = D.sc_verdict(_rows(0.029, 0.0, kink=0.0))
        assert all(r["pass"] is True for r in self._by(out, "n500_pointwise_excess"))
        rows = _rows(0.0, 0.0, kink=0.0)
        rows[0]["coverage_unscaled"] = round(rows[0]["hls_published"] + 0.031, 4)
        ex = self._by(D.sc_verdict(rows), "n500_pointwise_excess")
        assert ex[0]["design"] == "A" and ex[0]["pass"] is False

    def test_the_kink_limb_is_against_nominal(self):
        out = D.sc_verdict(_rows(0.0, 0.0, kink=-0.04))
        assert all(r["pass"] is False for r in self._by(out, "n23000_kink_G2"))

    def test_an_incomplete_limb_is_not_evaluated(self):
        out = D.sc_verdict(_rows(0.0)[3:])               # A loses a cell
        a = [r for r in self._by(out, "n500_mean_dev_unscaled") if r["design"] == "A"]
        assert all(r["pass"] == "" and r["value"] == "" for r in a)
        assert all(r["pass"] == "" for r in self._by(out, "n23000_kink_G2"))
        assert self._by(out, "decision_rule")[0]["pass"] == ""
