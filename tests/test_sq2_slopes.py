"""Tests that 10e's slope sweep describes the reported HLS set and fit.

10e_SQ2_slopes.py refits the production model at every gamma the HLS
confidence set accepts. The tests pin that it sweeps the right set and
the right fit, both by exact reproduction where possible: hull, measure
and component count with `==` against threshold_h3_hls_set.csv, and the
refit at tau_hat against the nine slope columns of
threshold_h3_summary.csv. They also pin component_id, determinism, the
manifest, the absence of verdict columns and core_io.tracked_digest.

Notes
-----
threshold_h3_hls_grid.csv has one row per bootstrap grid point (G = 49)
with QLR interpolated onto that coarse grid; it is a reporting view. The
confidence set is the acceptance on the full Stage-2 grid (about
20,500-22,900 points per cell), and the 49-point view reproduces neither
its hull nor its component count.

The panel parquets carry fips11, the outcome and q but not the controls,
which 10 computes in flight. Six of the twelve cells are controlled, so
their sample must be rebuilt through 10's own builders, and the tests
check that the rebuild estimates the reported model.

pandas' default CSV float parser can land 1 ulp off the written value, so
the `==` asserts fail under it and pass under float_precision="round_trip"
(as in 13_figures.py). A test reproduces this, so that removing
read_exact() shows what breaks.

Reads the committed tables under output/tables/sq2/primary and 10's
LR-profile and panel parquets in data/processed; tests skip when these
are absent. The tracked_digest tests run git.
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
MANIFEST_PATH = os.path.join(SQ2_TABLE_DIR, "sq2_slopes_manifest.json")


N_CELLS = 12


# =============================================================
# FIXTURES
# =============================================================

def _require(path: str, label: str) -> str:
    """Return a path, or skip the test when the file does not exist.

    Parameters
    ----------
    path : str
        File that the test needs.
    label : str
        Name of the file in the skip message.

    Returns
    -------
    str
        `path`, unchanged.
    """
    if not os.path.exists(path):
        pytest.skip("%s absent; run %s first" % (label, "10_SQ2_threshold.py"))
    return path


@pytest.fixture(scope="module")
def inputs():
    """Read the three committed tables the sweep is defined against.

    Returns
    -------
    dict
        The summary, set and grid tables under the keys "summary", "set"
        and "grid", each read with sq2_slopes.read_exact.
    """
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
    """Load sq2_hls.py once for the module.

    Returns
    -------
    module
        The loaded sq2_hls module.
    """
    return core_io.load_sibling("sq2_hls.py", "_sq2_hls_for_slopes_tests")


@pytest.fixture(scope="module")
def threshold_mod():
    """Load 10_SQ2_threshold.py once for the module.

    Returns
    -------
    module
        The loaded 10_SQ2_threshold module.
    """
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_thr_for_slopes_tests")


@pytest.fixture(scope="module")
def rebuilt(inputs, hls_mod):
    """Rebuild the full-grid accepted set for every cell.

    The fixture reads committed artefacts only; it runs no stage and no
    DuckDB query.

    Parameters
    ----------
    inputs : dict
        The `inputs` fixture.
    hls_mod : module
        The `hls_mod` fixture.

    Returns
    -------
    dict
        The result of sq2_slopes.accepted_set_for_cell, keyed by cell key.
    """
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
    """Read an artefact of 10e, or skip the test when it is absent.

    Parameters
    ----------
    path : str
        Parquet or CSV file written by 10e_SQ2_slopes.py.
    label : str
        Name of the file in the skip message.

    Returns
    -------
    pandas.DataFrame
        The artefact; a CSV is read with round-trip floats.
    """
    if not os.path.exists(path):
        pytest.skip("%s absent; run 10e_SQ2_slopes.py first" % label)
    if path.endswith(".parquet"):
        return pd.read_parquet(path)
    return pd.read_csv(path, float_precision="round_trip", comment="#")


# =============================================================
# 1  THE ACCEPTED SET IS THE ONE THE SET TABLE DESCRIBES
# =============================================================

def test_rebuilt_set_reproduces_the_set_table_exactly(rebuilt, inputs):
    """Check hull, measure and component count with `==` on all twelve cells.

    accepted_set_for_cell already raises on a mismatch; the explicit
    comparison states the check as a test.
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
    """Check that the swept set is the full grid and the coarse view differs.

    If the full grid had only about 49 points, the sweep would be trivial;
    if the coarse view reproduced the set table, the full-grid rebuild
    would be unnecessary.
    """
    coarse_would_do = 0
    for _, row in inputs["set"].iterrows():
        key = slopes.cell_key(row)
        assert rebuilt[key]["gamma"].size > 10_000, key

        gm = ((inputs["grid"]["threshold_variable"] == key[0])
              & (inputs["grid"]["outcome"] == key[1])
              & (inputs["grid"]["specification"] == key[2]))
        view = inputs["grid"][gm].sort_values("gamma_j")
        # The coarse view has G rows, with G = n_reference + n_survivors -
        # n_coincident; G is 49 only when no mandatory point coincides with
        # a reference point, so the bound is the set table's own G.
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
    """Reproduce the float-parser trap that read_exact() avoids.

    Under pandas' default CSV parser at least one cell's hull no longer
    equals the rebuilt value; under round_trip all twelve do.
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

    # The round-trip read of the same file breaks nothing.
    for _, row in inputs["set"].iterrows():
        key = slopes.cell_key(row)
        assert rebuilt[key]["hull_low"] == float(row["hls_set_low"]), key


def test_intermediates_templates_match_the_producers(threshold_mod):
    """Check that sq2_slopes reads the intermediates under 10's own names.

    The stem carries the cell identity; a second spelling could drift and
    open a different cell without notice (see also
    tests/test_sq2_intermediates.py).
    """
    assert slopes.LR_PROFILE_TMPL == threshold_mod.THRESHOLD_H3_LR_PROFILE_TMPL
    assert slopes.PANEL_TMPL == threshold_mod.THRESHOLD_H3_PANEL_TMPL


# =============================================================
# 2  component_id
# =============================================================

def test_component_ids_agree_with_mask_components(rebuilt, hls_mod):
    """Check that ids are 1-based, gamma-ordered and match mask_components."""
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
        assert np.all(np.diff(cid[acc]) >= 0), key


def test_every_accepted_grid_row_falls_inside_a_component(rebuilt, inputs):
    """Check that no gamma accepted in the 49-point view lies outside the set."""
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
    """Return the bivariate rows of the summary table.

    Parameters
    ----------
    summary : pandas.DataFrame
        The table threshold_h3_summary.csv.

    Returns
    -------
    pandas.DataFrame
        The rows whose specification is "bivariate".
    """
    return summary[summary["specification"] == "bivariate"]


def test_refit_at_tau_hat_reproduces_the_summary_bivariate(inputs, threshold_mod):
    """Refit the six bivariate cells from the committed panel parquets.

    Bivariate cells need no controls, so the test pins the estimation path
    without rebuilding the panel and without a run of 10e. The artefact
    test below covers the controlled cells.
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
    """Check the is_tau_hat row of all twelve cells against the summary.

    The row must reproduce the nine slope columns and both counts of
    threshold_h3_summary.csv.
    """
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
    """Check one row per accepted gamma per cell, with no cap or padding."""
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
    # A handful of accepted gamma values is enough.
    acc_gamma = rebuilt[key]["gamma"][rebuilt[key]["accepted"]][:25]
    a = [slopes.slope_row_at(tr, design, float(g)) for g in acc_gamma]
    b = [slopes.slope_row_at(tr, design, float(g)) for g in acc_gamma]
    assert a == b


def test_the_manifest_records_a_deterministic_sweep():
    man = _read_manifest()
    assert man["seed"] is None
    assert "scope_b" not in man
    assert man["scope_a"]["randomness"].startswith("none")


# =============================================================
# 5  THE MANIFEST DECLARES EVERY OUTPUT
# =============================================================

def _read_manifest():
    """Read the 10e manifest, or skip the test when it is absent.

    Returns
    -------
    dict
        The parsed sq2_slopes_manifest.json.
    """
    if not os.path.exists(MANIFEST_PATH):
        pytest.skip("sq2_slopes_manifest.json absent; run 10e_SQ2_slopes.py first")
    return json.load(open(MANIFEST_PATH, encoding="utf-8"))


def test_the_manifest_declares_both_artefacts():
    """Check that the manifest names both artefacts and nothing else.

    An artefact the manifest does not name cannot be traced.
    """
    man = _read_manifest()
    declared = set(man["outputs"])
    for fn in (slopes.SLOPES_OVER_SET_FILENAME, slopes.SLOPES_SUMMARY_FILENAME):
        assert "output/tables/sq2/primary/%s" % fn in declared, (fn, sorted(declared))
    assert len(declared) == 2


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
                        (SLOPES_SUMMARY_PATH, slopes.SLOPES_SUMMARY_FILENAME)):
        df = _read_produced(path, label)
        for col in df.columns:
            assert "verdict" not in col.lower(), (label, col)


# =============================================================
# 9  core_io.tracked_digest
# =============================================================

def test_tracked_digest_reproduces_its_documented_recipe():
    """Re-execute the digest recipe from tracked_digest's docstring by hand."""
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
    """Check that two pathspecs give different digests and file counts.

    This catches a digest of the wrong tree.
    """
    a = core_io.tracked_digest(REPO_ROOT, "output/tables")
    b = core_io.tracked_digest(REPO_ROOT, "src")
    assert a["digest"] != b["digest"]
    assert a["n_files"] != b["n_files"]
    assert b["pathspec"] == "src"
