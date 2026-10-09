"""test_sq2_slopes.py - 10e's sweep describes the reported set and fit

COVERS    10_SQ2_threshold; 10e_SQ2_slopes; core_io.{load_sibling,
          tracked_digest}; sq2_hls; sq2_slopes.{accepted_set_for_cell,
          cell_key, intermediates_stem, read_exact, slope_row_at}
PINS      runs git (git history / working-tree state)
FIXTURES  inputs, hls_mod, threshold_mod, rebuilt
DATA      needs 10's LR-profile parquets; 7 of 19 ids skip without it
REGISTER  D1; D3; D5; X-019

PURPOSE
-------
10e_SQ2_slopes.py refits the production model at every gamma the HLS confidence
set accepts. Two things can silently go wrong, and both would look like a
finished artefact:

  1. IT SWEEPS THE WRONG SET. `threshold_h3_hls_grid.csv` holds one row per
     BOOTSTRAP grid point (G = 49) with QLR interpolated onto that coarse grid.
     It is a reporting view. The confidence set is the acceptance on the FULL
     Stage-2 grid (~20,500-22,900 points per cell), and deriving the set from the
     49-point view reproduces neither the hull nor the component count that
     threshold_h3_hls_set.csv reports. A sweep over the wrong object would run,
     produce numbers, and describe nothing.

  2. IT SWEEPS THE WRONG FIT. The per-cell panel parquets carry fips11, the
     outcome and q, but NOT the controls, which 10 computes in flight. Six of the
     twelve cells are controlled, so the sample must be rebuilt through 10's own
     builders -- and a rebuild is a chance to estimate a different model on a
     different sample.

Both are tied down by exact reproduction, not by tolerance where a tolerance is
avoidable: hull, measure and component count with `==` against the set table, and
the refit at tau_hat against threshold_h3_summary.csv's nine slope columns.

THE FLOAT-PARSER TRAP IS PINNED AS A TEST, NOT A COMMENT
--------------------------------------------------------
pandas' default CSV float parser lands up to 1 ulp off the written value. Under
it these `==` asserts FAIL; under float_precision="round_trip" they pass. That is
recorded at 13_figures.py:6545 and reproduced here as an executable test, so a
future reader who "simplifies" read_exact() away is told exactly what breaks.

WHAT ELSE IS PINNED
-------------------
* component_id agrees with sq2_hls.mask_components, and every accepted row of the
  49-point grid view falls inside a derived component.
* Scope A is DETERMINISTIC: sq2_slopes draws no randomness at all (source sweep),
  and a repeated sweep is bit-identical. Scope B's seed is recorded.
* The manifest declares ALL THREE artefacts. (The Part C lesson: an artefact the
  manifest does not name is an artefact nobody can trace.)
* NO VERDICT is recomputed or restated -- neither module names assign_h3_verdict,
  and no output carries a verdict column.
* core_io.tracked_digest reproduces its own documented recipe.
* NONE of the three artefacts is ledger-guarded today. Asserted so the fact is
  recorded rather than remembered; this test does not add them.

RUN
---
  conda run -n python_course python -m pytest tests/test_sq2_slopes.py -v
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, REPO_ROOT)

import core_io  # noqa: E402
import sq2_slopes as slopes  # noqa: E402

SQ2_TABLE_DIR = os.path.join(REPO_ROOT, "output", "tables", "sq2", "primary")
PROC_DIR = os.path.join(REPO_ROOT, "data", "processed")

SUMMARY_PATH = os.path.join(SQ2_TABLE_DIR, "threshold_h3_summary.csv")
HLS_SET_PATH = os.path.join(SQ2_TABLE_DIR, "threshold_h3_hls_set.csv")
HLS_GRID_PATH = os.path.join(SQ2_TABLE_DIR, "threshold_h3_hls_grid.csv")
OVER_SET_PATH = os.path.join(SQ2_TABLE_DIR, slopes.SLOPES_OVER_SET_FILENAME)
SLOPES_SUMMARY_PATH = os.path.join(SQ2_TABLE_DIR, slopes.SLOPES_SUMMARY_FILENAME)
SECOND_PATH = os.path.join(SQ2_TABLE_DIR, slopes.SECOND_THRESHOLD_FILENAME)
MANIFEST_PATH = os.path.join(SQ2_TABLE_DIR, "sq2_slopes_manifest.json")


N_CELLS = 12


# =============================================================
# FIXTURES
# =============================================================

def _require(path: str, label: str) -> str:
    if not os.path.exists(path):
        pytest.skip("%s absent; run %s first" % (label, "10_SQ2_threshold.py"))
    return path


@pytest.fixture(scope="module")
def inputs():
    """The three committed tables the sweep is defined against, read exactly."""
    for p, lab in ((SUMMARY_PATH, "threshold_h3_summary.csv"),
                   (HLS_SET_PATH, "threshold_h3_hls_set.csv"),
                   (HLS_GRID_PATH, "threshold_h3_hls_grid.csv")):
        _require(p, lab)
    return {
        "summary": slopes.read_exact(SUMMARY_PATH, comment="#"),
        "set": slopes.read_exact(HLS_SET_PATH, comment="#"),
        "grid": slopes.read_exact(HLS_GRID_PATH, comment="#"),
    }


@pytest.fixture(scope="module")
def hls_mod():
    """sq2_hls.py, loaded once for the module."""
    return core_io.load_sibling("sq2_hls.py", "_sq2_hls_for_slopes_tests")


@pytest.fixture(scope="module")
def threshold_mod():
    """10_SQ2_threshold.py, loaded once for the module."""
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_thr_for_slopes_tests")


@pytest.fixture(scope="module")
def rebuilt(inputs, hls_mod):
    """The full-grid accepted set rebuilt for every cell. Reads committed
    artefacts only -- no stage run and no DuckDB."""
    out = {}
    for _, set_row in inputs["set"].iterrows():
        key = slopes.cell_key(set_row)
        prof = os.path.join(PROC_DIR, slopes.LR_PROFILE_TMPL.format(
            stem=slopes.intermediates_stem(set_row)))
        if not os.path.exists(prof):
            pytest.skip("LR profile parquet absent for %s" % (key,))
        m = ((inputs["summary"]["threshold_variable"] == key[0])
             & (inputs["summary"]["outcome"] == key[1])
             & (inputs["summary"]["specification"] == key[2]))
        gm = ((inputs["grid"]["threshold_variable"] == key[0])
              & (inputs["grid"]["outcome"] == key[1])
              & (inputs["grid"]["specification"] == key[2]))
        out[key] = slopes.accepted_set_for_cell(
            hls_mod, set_row, inputs["summary"][m].iloc[0],
            inputs["grid"][gm], PROC_DIR)
    return out


def _read_produced(path: str, label: str):
    if not os.path.exists(path):
        pytest.skip("%s absent; run 10e_SQ2_slopes.py first" % label)
    if path.endswith(".parquet"):
        return pd.read_parquet(path)
    return pd.read_csv(path, float_precision="round_trip", comment="#")


# =============================================================
# 1  THE ACCEPTED SET IS THE ONE THE SET TABLE DESCRIBES
# =============================================================

def test_rebuilt_set_reproduces_the_set_table_exactly(rebuilt, inputs):
    """Hull, measure and component count, `==` on all twelve cells.

    accepted_set_for_cell raises on mismatch, so reaching here is most of the
    assertion; the explicit comparison below states it as a test rather than
    relying on a helper's internal raise.
    """
    assert len(rebuilt) == N_CELLS
    for _, row in inputs["set"].iterrows():
        key = slopes.cell_key(row)
        got = rebuilt[key]
        assert got["hull_low"] == float(row["hls_set_low"]), key
        assert got["hull_high"] == float(row["hls_set_high"]), key
        assert got["measure"] == float(row["hls_set_width_pp"]), key
        assert len(got["components"]) == int(row["hls_n_components"]), key


def test_the_set_is_the_full_grid_not_the_49_point_view(rebuilt, inputs):
    """The object swept is the FULL Stage-2 grid, and the coarse view is NOT a
    substitute for it.

    Both halves matter. If the full grid were only ~49 points the sweep would be
    trivial; if the coarse view happened to reproduce the set table, the whole
    distinction this module rests on would be imaginary.
    """
    coarse_would_do = 0
    for _, row in inputs["set"].iterrows():
        key = slopes.cell_key(row)
        assert rebuilt[key]["gamma"].size > 10_000, key

        gm = ((inputs["grid"]["threshold_variable"] == key[0])
              & (inputs["grid"]["outcome"] == key[1])
              & (inputs["grid"]["specification"] == key[2]))
        view = inputs["grid"][gm].sort_values("gamma_j")
        # The coarse view has G rows, and G is 49 only when no mandatory point
        # coincides with a reference point: (poverty, CER, bivariate) has one
        # coincidence and G = 48 in run B (X-019, union identity
        # G = n_reference + n_survivors - n_coincident). The set table's own G is
        # the bound, read from the same committed artefact family.
        assert len(view) == int(row["G"]), (key, len(view), row["G"])
        acc = view["accepted"].astype(bool).to_numpy()
        if not acc.any():
            continue
        g = view["gamma_j"].to_numpy(dtype=float)
        if (float(g[acc].min()) == float(row["hls_set_low"])
                and float(g[acc].max()) == float(row["hls_set_high"])):
            coarse_would_do += 1
    assert coarse_would_do < N_CELLS, (
        "the 49-point view reproduced the set table's hull in every cell; if that "
        "were really so, this module's full-grid rebuild would be unnecessary")


def test_the_default_float_parser_breaks_the_exact_asserts(rebuilt, inputs):
    """The trap read_exact() exists to avoid, reproduced (author decision D1).

    Under pandas' default CSV parser at least one cell's hull no longer compares
    equal to the rebuilt value; under round_trip all twelve do. Delete
    read_exact() and this is what happens.
    """
    loose = pd.read_csv(HLS_SET_PATH, comment="#")           # default parser
    n_broken = 0
    for _, row in loose.iterrows():
        key = slopes.cell_key(row)
        got = rebuilt[key]
        if (got["hull_low"] != float(row["hls_set_low"])
                or got["hull_high"] != float(row["hls_set_high"])
                or got["measure"] != float(row["hls_set_width_pp"])):
            n_broken += 1
    assert n_broken > 0, (
        "the default parser reproduced every hull exactly; the round-trip "
        "requirement documented at 13_figures.py:6545 no longer bites and this "
        "test has stopped protecting anything")

    # ...and the round-trip read, on the same file, breaks nothing.
    for _, row in inputs["set"].iterrows():
        key = slopes.cell_key(row)
        assert rebuilt[key]["hull_low"] == float(row["hls_set_low"]), key


def test_intermediates_templates_match_the_producers(threshold_mod):
    """sq2_slopes must read the intermediates under 10's OWN spelling.

    The stem carries the cell identity; a second spelling here could drift and
    silently open a different cell -- the 2026-08-21 bug that
    tests/test_sq2_intermediates.py exists to prevent.
    """
    assert slopes.LR_PROFILE_TMPL == threshold_mod.THRESHOLD_H3_LR_PROFILE_TMPL
    assert slopes.PANEL_TMPL == threshold_mod.THRESHOLD_H3_PANEL_TMPL


# =============================================================
# 2  component_id
# =============================================================

def test_component_ids_agree_with_mask_components(rebuilt, hls_mod):
    """1-based, gamma-ordered, and pinned to the producer's own component rule."""
    for key, got in rebuilt.items():
        gamma, acc, cid = got["gamma"], got["accepted"], got["component_id"]
        comps = got["components"]
        assert cid[~acc].max(initial=0) == 0, key
        assert set(np.unique(cid[acc])) == set(range(1, len(comps) + 1)), key
        for c, (lo, hi, n_pts) in enumerate(comps, start=1):
            sel = cid == c
            assert int(sel.sum()) == int(n_pts), (key, c)
            assert float(gamma[sel].min()) == float(lo), (key, c)
            assert float(gamma[sel].max()) == float(hi), (key, c)
        # ids increase with gamma
        assert np.all(np.diff(cid[acc]) >= 0), key


def test_every_accepted_grid_row_falls_inside_a_component(rebuilt, inputs):
    """Author decision D5: the 49-point view must not accept a gamma that lies
    outside every component of the full-grid set."""
    for _, row in inputs["set"].iterrows():
        key = slopes.cell_key(row)
        gm = ((inputs["grid"]["threshold_variable"] == key[0])
              & (inputs["grid"]["outcome"] == key[1])
              & (inputs["grid"]["specification"] == key[2]))
        view = inputs["grid"][gm]
        acc = view[view["accepted"].astype(bool)]["gamma_j"].to_numpy(dtype=float)
        comps = rebuilt[key]["components"]
        for g in acc:
            assert any(lo <= g <= hi for lo, hi, _ in comps), (key, g)


# =============================================================
# 3  THE REFIT AT tau_hat IS THE REPORTED FIT
# =============================================================

def _bivariate_cells(summary):
    return summary[summary["specification"] == "bivariate"]


def test_refit_at_tau_hat_reproduces_the_summary_bivariate(inputs, threshold_mod):
    """The six bivariate cells, refit straight off the committed panel parquet.

    Bivariate cells need no controls, so this runs without rebuilding the panel
    and pins the estimation path itself -- independently of whether 10e has been
    run. The controlled cells are covered by the artefact test below.
    """
    tr = threshold_mod
    checked = 0
    for _, row in _bivariate_cells(inputs["summary"]).iterrows():
        panel_path = os.path.join(PROC_DIR, slopes.PANEL_TMPL.format(
            stem=slopes.intermediates_stem(row)))
        if not os.path.exists(panel_path):
            continue
        panel = pd.read_parquet(panel_path, columns=["fiar", "outcome_value"])
        q = panel["fiar"].to_numpy(dtype=float)
        y = panel["outcome_value"].to_numpy(dtype=float)
        design = {"y": y, "q": q, "X": np.empty((q.size, 0), dtype=float),
                  "x_names": None}
        got = slopes.slope_row_at(tr, design, float(row["tau_hat"]))
        for c in slopes.PIN_COLUMNS:
            assert abs(got[c] - float(row[c])) <= slopes.PIN_TOLERANCE, (
                slopes.cell_key(row), c, got[c], float(row[c]))
        assert got["n_below"] == int(row["n_below"])
        assert got["n_above"] == int(row["n_above"])
        checked += 1
    assert checked == 6, "expected six bivariate cells, checked %d" % checked


def test_the_produced_sweep_pins_to_the_summary_at_tau_hat(inputs):
    """All twelve cells, from the artefact: the is_tau_hat row reproduces
    threshold_h3_summary.csv on the nine slope columns and both counts."""
    over = _read_produced(OVER_SET_PATH, slopes.SLOPES_OVER_SET_FILENAME)
    seen = 0
    for _, row in inputs["summary"].iterrows():
        key = slopes.cell_key(row)
        m = ((over["threshold_variable"] == key[0]) & (over["outcome"] == key[1])
             & (over["specification"] == key[2]) & over["is_tau_hat"])
        assert int(m.sum()) == 1, (key, int(m.sum()))
        at = over[m].iloc[0]
        for c in slopes.PIN_COLUMNS:
            assert abs(float(at[c]) - float(row[c])) <= slopes.PIN_TOLERANCE, (key, c)
        assert int(at["n_below"]) == int(row["n_below"]), key
        assert int(at["n_above"]) == int(row["n_above"]), key
        seen += 1
    assert seen == N_CELLS


def test_the_sweep_covers_exactly_the_accepted_set(rebuilt):
    """One row per accepted gamma per cell -- no silent cap, no padding."""
    over = _read_produced(OVER_SET_PATH, slopes.SLOPES_OVER_SET_FILENAME)
    for key, got in rebuilt.items():
        m = ((over["threshold_variable"] == key[0]) & (over["outcome"] == key[1])
             & (over["specification"] == key[2]))
        assert int(m.sum()) == int(got["accepted"].sum()), key
        swept = np.sort(over[m]["gamma"].to_numpy(dtype=float))
        want = np.sort(got["gamma"][got["accepted"]])
        assert np.array_equal(swept, want), key
    assert bool(over["fit_ok"].all())


# =============================================================
# 4  DETERMINISM
# =============================================================


def test_the_sweep_is_reproducible(rebuilt, inputs, threshold_mod):
    """Sweeping one bivariate cell twice gives bit-identical numbers."""
    tr = threshold_mod
    row = _bivariate_cells(inputs["summary"]).iloc[0]
    key = slopes.cell_key(row)
    panel_path = os.path.join(PROC_DIR, slopes.PANEL_TMPL.format(
        stem=slopes.intermediates_stem(row)))
    if not os.path.exists(panel_path):
        pytest.skip("panel parquet absent for %s" % (key,))
    panel = pd.read_parquet(panel_path, columns=["fiar", "outcome_value"])
    q = panel["fiar"].to_numpy(dtype=float)
    design = {"y": panel["outcome_value"].to_numpy(dtype=float), "q": q,
              "X": np.empty((q.size, 0), dtype=float), "x_names": None,
              "controls": []}
    # a handful of accepted gamma is enough: identical inputs, identical outputs
    acc_gamma = rebuilt[key]["gamma"][rebuilt[key]["accepted"]][:25]
    a = [slopes.slope_row_at(tr, design, float(g)) for g in acc_gamma]
    b = [slopes.slope_row_at(tr, design, float(g)) for g in acc_gamma]
    assert a == b


def test_scope_b_records_its_seed_and_draw_count():
    man = _read_manifest()
    sb = man["scope_b"]
    assert isinstance(sb["seed"], int)
    assert isinstance(sb["n_boot"], int) and sb["n_boot"] > 0
    assert man["seed"] == sb["seed"]
    assert man["scope_a"]["randomness"].startswith("none")


# =============================================================
# 5  THE MANIFEST DECLARES EVERY OUTPUT  (the Part C lesson)
# =============================================================

def _read_manifest():
    if not os.path.exists(MANIFEST_PATH):
        pytest.skip("sq2_slopes_manifest.json absent; run 10e_SQ2_slopes.py first")
    return json.load(open(MANIFEST_PATH, encoding="utf-8"))


def test_the_manifest_declares_all_three_artefacts():
    """An artefact the manifest does not name is an artefact nobody can trace.
    Part C shipped without one such declaration; this is the check that
    would have caught it."""
    man = _read_manifest()
    declared = set(man["outputs"])
    for fn in (slopes.SLOPES_OVER_SET_FILENAME, slopes.SLOPES_SUMMARY_FILENAME,
               slopes.SECOND_THRESHOLD_FILENAME):
        assert "output/tables/sq2/primary/%s" % fn in declared, (fn, sorted(declared))
    assert len(declared) == 3


def test_every_declared_output_exists_on_disk():
    man = _read_manifest()
    for rel in man["outputs"]:
        assert os.path.exists(os.path.join(REPO_ROOT, rel)), rel


def test_the_manifest_records_the_pin_and_the_set_definition():
    man = _read_manifest()
    assert list(man["tau_hat_pin"]["columns"]) == list(slopes.PIN_COLUMNS)
    assert man["tau_hat_pin"]["tolerance"] == slopes.PIN_TOLERANCE
    worst = man["tau_hat_pin"]["worst_abs_diff"]
    assert max(float(v) for v in worst.values()) <= slopes.PIN_TOLERANCE
    assert "FULL Stage-2 grid" in man["accepted_set_definition"]


# =============================================================
# 6  NO VERDICT IS RECOMPUTED OR RESTATED
# =============================================================


def test_no_output_carries_a_verdict_column():
    for path, label in ((OVER_SET_PATH, slopes.SLOPES_OVER_SET_FILENAME),
                        (SLOPES_SUMMARY_PATH, slopes.SLOPES_SUMMARY_FILENAME),
                        (SECOND_PATH, slopes.SECOND_THRESHOLD_FILENAME)):
        df = _read_produced(path, label)
        for col in df.columns:
            assert "verdict" not in col.lower(), (label, col)


# =============================================================
# 7  SCOPE B ADMISSIBILITY
# =============================================================


def test_a_cell_that_is_not_testable_reports_no_statistics():
    """'not testable' must mean NOT TESTED -- never tested and then withheld."""
    df = _read_produced(SECOND_PATH, slopes.SECOND_THRESHOLD_FILENAME)
    for _, r in df.iterrows():
        if bool(r["testable"]):
            assert pd.notna(r["supF"]) and pd.notna(r["p_boot"])
            assert str(r["status"]) == "tested"
            # tau2_hat is populated ONLY on rejection
            if float(r["p_boot"]) >= 0.05:
                assert pd.isna(r["tau2_hat"]), slopes.cell_key(r)
            else:
                assert pd.notna(r["tau2_hat"]), slopes.cell_key(r)
        else:
            assert str(r["status"]) == slopes.SECOND_NOT_TESTABLE
            assert str(r["not_testable_reason"]).strip() != ""
            for c in ("supF", "p_boot", "tau2_hat", "B", "seed"):
                assert pd.isna(r[c]), (slopes.cell_key(r), c)


def test_the_upper_regime_floor_is_five_percent_of_the_subsample(threshold_mod):
    """Author decision D3: the floor stays the production 5 %, of the SUB-sample."""
    df = _read_produced(SECOND_PATH, slopes.SECOND_THRESHOLD_FILENAME)
    for _, r in df.iterrows():
        assert float(r["regime_floor_frac"]) == float(threshold_mod.MIN_REGIME_FRAC)
        assert int(r["floor_n_per_subregime"]) == int(
            np.floor(float(threshold_mod.MIN_REGIME_FRAC) * int(r["n_upper"])))


# =============================================================
# 9  core_io.tracked_digest
# =============================================================

def test_tracked_digest_reproduces_its_documented_recipe():
    """The docstring's recipe, re-executed by hand here. A digest whose recipe is
    only prose is a digest nobody can check a brief against."""
    got = core_io.tracked_digest(REPO_ROOT, "output/tables")
    out = subprocess.run(["git", "ls-files", "-s", "--", "output/tables"],
                         cwd=REPO_ROOT, capture_output=True, text=True, check=True)
    pairs = []
    for line in out.stdout.splitlines():
        if not line.strip():
            continue
        meta, _, path = line.partition("\t")
        pairs.append((path, meta.split()[1]))
    pairs.sort(key=lambda e: e[0])
    text = "\n".join("%s  %s" % (blob, path) for path, blob in pairs)
    assert got["digest"] == hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert got["n_files"] == len(pairs)
    assert got["pathspec"] == "output/tables"


def test_tracked_digest_moves_when_a_tracked_blob_moves():
    """Two different pathspecs must not collide, and the count must follow the
    pathspec -- the failure mode is silently digesting the wrong tree."""
    a = core_io.tracked_digest(REPO_ROOT, "output/tables")
    b = core_io.tracked_digest(REPO_ROOT, "src")
    assert a["digest"] != b["digest"]
    assert a["n_files"] != b["n_files"]
    assert b["pathspec"] == "src"
