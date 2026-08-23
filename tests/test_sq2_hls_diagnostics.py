"""The E-series diagnostics module: artefact validation plus an end-to-end
smoke run of each path.

NO ASSERTION ON COVERAGE VALUES. At the R these tests use, coverage is noise;
the point is that each path executes, produces the schema the artefact declares,
and agrees with the configuration recorded in its manifest. The committed
numbers are validated by hash, and re-derived only by `--run`.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import sq2_hls as H                # noqa: E402
import sq2_hls_mc as M             # noqa: E402
import sq2_hls_diagnostics as D    # noqa: E402


def _artefact(name):
    csv = os.path.join(_ROOT, D.OUT_DIR, D.DIAGS[name][0])
    return csv, csv.replace(".csv", "_manifest.json")


class TestCommittedArtefacts:
    """Default invocation validates; it must not compute."""

    def test_validate_passes_on_the_committed_artefacts(self, capsys):
        assert D.validate(_ROOT) == 0
        out = capsys.readouterr().out
        assert out.count("OK") == 3

    @pytest.mark.parametrize("name", sorted(D.DIAGS))
    def test_manifest_records_the_hash_of_its_own_csv(self, name):
        csv, man = _artefact(name)
        with open(man, encoding="utf-8") as fh:
            m = json.load(fh)
        assert m["csv_sha256"] == D.sha256_of(csv)
        assert m["diagnostic"] == name.upper()
        # provenance a re-materialisation needs
        assert m["B_bootstrap"] == M.B_BOOTSTRAP
        assert m["a7_cell_checksum"] == M.A7_CHECKSUM
        assert m["re_materialise"].endswith("--run " + name)
        assert "environment" in m and "git" in m

    def test_a_tampered_csv_is_caught(self, tmp_path, monkeypatch):
        """The whole point of validating by hash rather than by existence."""
        import shutil
        fake = tmp_path / "repo"
        (fake / D.OUT_DIR).mkdir(parents=True)
        for name in D.DIAGS:
            csv, man = _artefact(name)
            shutil.copy(csv, fake / D.OUT_DIR / os.path.basename(csv))
            shutil.copy(man, fake / D.OUT_DIR / os.path.basename(man))
        assert D.validate(str(fake)) == 0
        target = fake / D.OUT_DIR / D.DIAGS["e8"][0]
        target.write_text(target.read_text(encoding="utf-8") + "\n#tampered\n",
                          encoding="utf-8")
        assert D.validate(str(fake)) == 1

    def test_missing_artefact_is_reported_not_ignored(self, tmp_path):
        assert D.validate(str(tmp_path)) == len(D.DIAGS)


class TestSmokeE7:
    def test_three_grids_run_end_to_end(self):
        small = {"design": "C", "phi": None, "gamma0": "3rd quartile", "n": 150}
        rows, extra = D.run_e7(r=2, progress=False, cell=small, n_boot=19)
        assert len(rows) == 9                       # 3 grids x 3 zetas
        assert {r["grid"] for r in rows} == {"G0", "G1", "G2"}
        by = {r["grid"]: r["G"] for r in rows}
        assert by["G0"] == 10 and by["G1"] == 11 and by["G2"] > 38
        for r in rows:
            assert 0.0 <= r["coverage"] <= 1.0
            assert r["median_width"] >= 0.0
            assert r["median_grid_spacing"] > 0.0
        assert extra["cell"] is small and extra["g_ref"] == D.E7_G_REF

    def test_the_production_grid_carries_gamma_hat(self):
        rng = np.random.default_rng(5)
        y, q, W, _ = M.simulate("C", None, "3rd quartile", 300, rng)
        grid = M.estimation_grid(q)
        sse = M.sse_sweep(q, W, y[:, None], grid)[:, 0]
        gh = float(grid[int(np.argmin(sse))])
        g = D.e7_grids(q, grid, sse, gh, y, W)
        assert np.isclose(np.abs(g["G1"] - gh).min(), 0.0)
        assert np.isclose(np.abs(g["G2"] - gh).min(), 0.0)
        assert np.abs(g["G0"] - gh).min() > 0.0     # the HLS grid need not
        assert g["G0"].size == 10 and g["G1"].size == 11


class TestSmokeE8:
    def test_one_cell_at_two_constants(self):
        cell = [c for c in M.A7_CELLS if c["design"] == "B"
                and c["phi"] == "1/4" and c["gamma0"] == "median"
                and c["n"] == 250][0]
        rows, extra = D.run_e8(r=2, progress=False, cells=[cell], n_boot=19,
                               c_values=(1.5, 2.0))
        assert len(rows) == 3                        # B is the c=2 control only
        assert {r["c"] for r in rows} == {2.0}
        for r in rows:
            assert r["median_n_a3"] > 1.0            # K4
            assert r["published"] in cell["cov"]
        assert extra["R"] == 2

    def test_a_and_c_run_at_both_constants(self):
        cell = [c for c in M.A7_CELLS if c["design"] == "C"
                and c["gamma0"] == "median" and c["n"] == 250][0]
        rows, _ = D.run_e8(r=2, progress=False, cells=[cell], n_boot=19)
        assert {r["c"] for r in rows} == {1.5, 2.0}
        assert len(rows) == 6


class TestSmokeE9:
    def test_all_four_arms_run(self):
        cell = [c for c in M.A7_CELLS if c["design"] == "A"
                and c["phi"] == "1/4" and c["gamma0"] == "median"
                and c["n"] == 250][0]
        plan = [("A", cell, v, law) for v in D.E9_VARIANTS for law in D.E9_LAWS]
        rows, extra = D.run_e9(r=2, progress=False, plan=plan, n_boot=19)
        assert len(rows) == 12
        assert {(r["step2_variant"], r["multiplier"]) for r in rows} == {
            ("V0", "normal"), ("V0", "rademacher"),
            ("V1", "normal"), ("V1", "rademacher")}
        for r in rows:
            assert 0.0 <= r["pin_share"] <= 1.0
            assert r["seed_eta"] != r["seed_data"]

    def test_the_two_generators_are_distinct(self):
        cell = {"design": "B", "phi": "1/4", "gamma0": "median", "n": 250}
        assert (M.cell_seed(cell) ^ 0x5EED) != M.cell_seed(cell)

    def test_rademacher_has_the_moments_A5_requires(self):
        e = D.draw_eta(np.random.default_rng(0), 60000, 1, "rademacher")
        assert set(np.unique(e)) == {-1.0, 1.0}
        assert abs(float(e.mean())) < 0.02
        assert float(e.var()) == pytest.approx(1.0, abs=1e-6)
        assert float((e ** 4).mean()) == pytest.approx(1.0, abs=1e-6)

    def test_unknown_multiplier_law_raises(self):
        with pytest.raises(ValueError):
            D.draw_eta(np.random.default_rng(0), 10, 2, "gaussian-ish")


class TestModuleShape:
    """It is a diagnostic, not a stage, and it must stay one."""

    def test_no_stage_number_and_no_pipeline_importer(self):
        assert os.path.basename(D.__file__) == "sq2_hls_diagnostics.py"
        import glob
        import re
        for path in glob.glob(os.path.join(_SRC, "*.py")):
            if os.path.basename(path) == "sq2_hls_diagnostics.py":
                continue
            with open(path, encoding="utf-8") as fh:
                assert not re.search(r"import\s+sq2_hls_diagnostics",
                                     fh.read()), path

    def test_header_declares_it_is_not_a_pipeline_stage(self):
        doc = D.__doc__ or ""
        assert "NOT A PIPELINE STAGE" in doc
        assert "--run" in doc

    def test_default_main_does_not_compute(self, monkeypatch):
        called = []
        for name in D.DIAGS:
            monkeypatch.setitem(
                D.DIAGS, name,
                (D.DIAGS[name][0],
                 lambda *a, **k: called.append(name) or ([], {}),
                 D.DIAGS[name][2]))
        with pytest.raises(SystemExit) as exc:
            D.main([])
        assert exc.value.code == 0
        assert called == []
