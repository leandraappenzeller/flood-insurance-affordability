"""Tests that each stage declares and records what it reads and writes.

A declaration or manifest can miss what the code does: a read the
staleness and producer guards cannot see, an output no manifest lists, a
glob that claims another stage's files, a manifest that hashes only part
of the declaration, or a pass that declares the primary tree's copy of the
file it reads. Each test pins one such case for stages 03, 04, 07, 10,
10d, 10e and sq2_hls; scripts/io_index.py and tests/test_header_io.py keep
the headers and the data-flow diagram equal to the declarations.

Notes
-----
Synthetic data only: empty files under tmp_path.
"""
from __future__ import annotations

import os

import pandas as pd
import pytest

import helpers

REPO = helpers.REPO_ROOT
SUMMARY = os.path.join(REPO, "output", "tables", "sq2", "primary", "threshold_h3_summary.csv")


@pytest.fixture(autouse=True)
def _primary_run(monkeypatch):
    """Unset FIA_PAIR, so every test sees the primary run.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        The pytest fixture.
    """
    monkeypatch.delenv("FIA_PAIR", raising=False)


@pytest.fixture(scope="module")
def tr():
    """Load 10_SQ2_threshold.py once for the module.

    Returns
    -------
    module
        The loaded stage.
    """
    return helpers.load_stage("10_SQ2_threshold.py", "_tr_for_d48")


def _paths(inputs) -> list[str]:
    """Return the normalised paths of stage inputs.

    Parameters
    ----------
    inputs : list of core_io.StageInput
        Declared inputs.

    Returns
    -------
    list of str
        One normalised path per input.
    """
    return [os.path.normpath(i.path) for i in inputs]


def _touch(*paths: str) -> None:
    """Create empty files, with their directories.

    Parameters
    ----------
    *paths : str
        Files to create.
    """
    for p in paths:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").close()


def test_03_declares_the_run_trees_prefilter_file(tmp_path):
    """In a pass, 03 declares the pass tree's prefilter file, which it reads.

    Its manifest therefore hashes that nfip_sfh_primary.parquet, not the
    primary tree's.
    """
    m = helpers.load_stage("03_nfip_filters_applied.py", "_s03_for_d48")
    run_root = str(tmp_path / "pairs" / "2024_2025")
    (declared,) = m.stage_inputs(str(tmp_path), run_root)
    assert os.path.normpath(declared.path) == os.path.normpath(os.path.join(
        run_root, "data", "processed", "nfip_sfh_primary.parquet"))
    (primary,) = m.stage_inputs(str(tmp_path))
    assert os.path.normpath(primary.path).startswith(os.path.normpath(
        os.path.join(str(tmp_path), "data", "processed")))


def test_04_lists_its_own_tables_only(tmp_path):
    """04's outputs are its TABLE_DEFINITIONS files, not 04b's raw pulls.

    04b writes its two tables to the same directory.
    """
    m04 = helpers.load_stage("04_acs_data_load.py", "_s04_for_d48")
    m04b = helpers.load_stage("04b_acs_race_load.py", "_s04b_for_d48")
    own = [os.path.join(str(tmp_path), f"acs_{t}_{y}.parquet")
           for t in m04.TABLE_DEFINITIONS for y in m04.YEARS]
    race = [m04b.raw_path(str(tmp_path), t, y)
            for t in ("B03002", "B01001") for y in m04.YEARS]
    _touch(*own, *race)
    assert m04.own_outputs(str(tmp_path)) == sorted(own)
    assert not {"B03002", "B01001"} & set(m04.TABLE_DEFINITIONS)


def test_07_lists_both_tables_beside_the_tract_files(tmp_path):
    """07 lists, per basis, its tract files and its two tables, nothing else.

    The two tables are the unmatched-tract table and the sample counts.
    """
    m = helpers.load_stage("07_acs_nfip_match.py", "_s07_for_d48")
    proc = str(tmp_path)
    expected = [os.path.join(proc, m.MATCHED_TRACT_FILENAME_TMPL.format(basis=b, year=y))
                for b in m.INCOME_DEFINITIONS for y in m.YEARS]
    expected += [os.path.join(proc, t.format(basis=b)) for b in m.INCOME_DEFINITIONS
                 for t in (m.FIAR_UNMATCHED_FILENAME_TMPL, m.FIAR_SAMPLE_COUNTS_FILENAME_TMPL)]
    _touch(*expected, os.path.join(proc, "matched_tract_OTHER_1999.parquet"))
    assert m.manifest_outputs(proc) == sorted(expected)


def test_10_declares_the_unit_files_and_the_mandatory_points(tr, tmp_path):
    """10 declares 07b's unit files and the HLS points from the run's tree.

    build_base_panel reads the unit files; Stage 2b reads the points.
    """
    run_root = str(tmp_path / "run")
    inputs = tr.stage_inputs(str(tmp_path), run_root)
    paths = _paths(inputs)
    for p in tr.unit_file_paths(run_root):
        assert os.path.normpath(p) in paths
    points = os.path.normpath(os.path.join(run_root, tr.sq2_hls.MANDATORY_POINTS_RELPATH))
    (hls,) = [i for i in inputs if os.path.normpath(i.path) == points]
    assert hls.optional


def test_10_manifest_hashes_every_declared_input(tr, tmp_path):
    """The manifest's input list is the declaration, not a subset."""
    inputs = tr.stage_inputs(str(tmp_path))
    recorded = tr.manifest_inputs(inputs, str(tmp_path))
    assert list(recorded.values()) == [i.path for i in inputs]


class _FakeThreshold:
    """Stand-in for 10 whose unit_file_paths point under a tmp directory.

    Parameters
    ----------
    root : str
        Directory the two unit files are placed in.
    """

    def __init__(self, root: str):
        self.root = root

    def unit_file_paths(self, run_root: str) -> tuple[str, str]:
        return (os.path.join(self.root, "tract_units_x.parquet"),
                os.path.join(self.root, "unit_panel_x.parquet"))


def test_10d_records_the_unit_files(tmp_path):
    """10d records the unit files, as it rebuilds the panel through them."""
    m = helpers.load_stage("10d_SQ2_regime_coefficients.py", "_s10d_for_d48")
    fake = _FakeThreshold(str(tmp_path))
    summary, nfip = str(tmp_path / "summary.csv"), str(tmp_path / "nfip.parquet")
    _touch(summary, nfip, *fake.unit_file_paths(""))
    assert m.manifest_read_paths(fake, summary, nfip) == [
        summary, nfip, *fake.unit_file_paths("")]


def test_10e_records_the_unit_files(tmp_path):
    """10e's frame comes from build_analysis_frame -> build_base_panel."""
    m = helpers.load_stage("10e_SQ2_slopes.py", "_s10e_for_d48")
    fake = _FakeThreshold(str(tmp_path))
    inputs = {"summary_path": "s", "set_path": "h", "grid_path": "g",
              "hls_set": pd.DataFrame(columns=["outcome", "threshold_variable",
                                               "specification"])}
    paths = m.manifest_input_paths(fake, inputs, "nfip", str(tmp_path))
    assert paths == ["s", "h", "g", "nfip", *fake.unit_file_paths("")]


def test_sq2_hls_records_the_unit_files(tr, tmp_path):
    """Part B of sq2_hls builds its frame through build_base_panel."""
    paths = tr.sq2_hls.panel_input_paths(tr, str(tmp_path), "nfip", str(tmp_path))
    assert list(tr.unit_file_paths(str(tmp_path))) == paths[-2:]


