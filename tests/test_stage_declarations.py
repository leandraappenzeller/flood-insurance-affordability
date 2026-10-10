"""test_stage_declarations.py - every stage declares and records what it reads and writes

COVERS    03.stage_inputs; 03b.stage_inputs; 04.own_outputs; 04b.raw_path;
          07.manifest_outputs; 10_SQ2_threshold.{stage_inputs, unit_file_paths,
          manifest_inputs}; 10d.manifest_read_paths; 10e.manifest_input_paths;
          sq2_hls.panel_input_paths; 14.stage_inputs; 15.stage_inputs;
          scripts/sq2_dii_diagnostic.stage_inputs, sq2_cap_diagnostic.stage_inputs
PINS      -
FIXTURES  tmp_path, monkeypatch
DATA      synthetic only (empty files under tmp_path); the tracked feasibility
          table of stage 15; the tracked threshold_h3_summary.csv (D4.7b)
REGISTER  D4.8; D4.7b

D4.6 found five places where a declaration or a manifest missed what the code
does (D4.6-1..5): reads the staleness and producer guards could not see, two
outputs no manifest listed, a glob that claimed another stage's files, a
manifest that hashed three of the files its stage declares, and a pass that
declared the primary tree's copy of the file it read. Each test below pins one
fix; scripts/io_index.py and tests/test_header_io.py keep the headers and the
data-flow diagram equal to the result.
"""
from __future__ import annotations

import os

import pandas as pd
import pytest

import helpers

REPO = helpers.REPO_ROOT
SCRIPTS = os.path.join(REPO, "scripts")
SUMMARY = os.path.join(REPO, "output", "tables", "sq2", "primary", "threshold_h3_summary.csv")


@pytest.fixture(autouse=True)
def _primary_run(monkeypatch):
    monkeypatch.delenv("FIA_PAIR", raising=False)


@pytest.fixture(scope="module")
def tr():
    """10_SQ2_threshold.py, loaded once for the module."""
    return helpers.load_stage("10_SQ2_threshold.py", "_tr_for_d48")


def _paths(inputs) -> list[str]:
    return [os.path.normpath(i.path) for i in inputs]


def _touch(*paths: str) -> None:
    for p in paths:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").close()


def test_03_declares_the_run_trees_prefilter_file(tmp_path):
    """D4.6-5: in a pass 03 reads the pass tree's nfip_sfh_primary.parquet, so
    it declares (and its manifest hashes) that file, not the primary tree's."""
    m = helpers.load_stage("03_nfip_filters_applied.py", "_s03_for_d48")
    run_root = str(tmp_path / "pairs" / "2024_2025")
    (declared,) = m.stage_inputs(str(tmp_path), run_root)
    assert os.path.normpath(declared.path) == os.path.normpath(os.path.join(
        run_root, "data", "processed", "nfip_sfh_primary.parquet"))
    (primary,) = m.stage_inputs(str(tmp_path))
    assert os.path.normpath(primary.path).startswith(os.path.normpath(
        os.path.join(str(tmp_path), "data", "processed")))


def test_03b_declares_the_prefilter_file_and_the_cpi_reference(tmp_path):
    """D4.6-2: Part E reads nfip_sfh_primary.parquet and cpi_u_reference.csv."""
    m = helpers.load_stage("03b_counting_unit_diagnostic.py", "_s03b_for_d48")
    paths = _paths(m.stage_inputs(str(tmp_path)))
    assert os.path.normpath(os.path.join(
        str(tmp_path), "data", "processed", "nfip_sfh_primary.parquet")) in paths
    assert os.path.normpath(os.path.join(
        str(tmp_path), "data", "reference", "cpi_u_reference.csv")) in paths


def test_04_lists_its_own_tables_only(tmp_path):
    """D4.6-3: 04's outputs are its TABLE_DEFINITIONS files; 04b's two raw
    pulls in the same directory are 04b's."""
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
    """D4.6-1: per basis the matched tract files, the unmatched-tract table and
    the sample counts; nothing else in the directory."""
    m = helpers.load_stage("07_acs_nfip_match.py", "_s07_for_d48")
    proc = str(tmp_path)
    expected = [os.path.join(proc, m.MATCHED_TRACT_FILENAME_TMPL.format(basis=b, year=y))
                for b in m.INCOME_DEFINITIONS for y in m.YEARS]
    expected += [os.path.join(proc, t.format(basis=b)) for b in m.INCOME_DEFINITIONS
                 for t in (m.FIAR_UNMATCHED_FILENAME_TMPL, m.FIAR_SAMPLE_COUNTS_FILENAME_TMPL)]
    _touch(*expected, os.path.join(proc, "matched_tract_OTHER_1999.parquet"))
    assert m.manifest_outputs(proc) == sorted(expected)


def test_10_declares_the_unit_files_and_the_mandatory_points(tr, tmp_path):
    """D4.6-2: build_base_panel reads 07b's unit files, Stage 2b the HLS points;
    both from the run's own tree."""
    run_root = str(tmp_path / "run")
    inputs = tr.stage_inputs(str(tmp_path), run_root)
    paths = _paths(inputs)
    for p in tr.unit_file_paths(run_root):
        assert os.path.normpath(p) in paths
    points = os.path.normpath(os.path.join(run_root, tr.sq2_hls.MANDATORY_POINTS_RELPATH))
    (hls,) = [i for i in inputs if os.path.normpath(i.path) == points]
    assert hls.optional


def test_10_manifest_hashes_every_declared_input(tr, tmp_path):
    """D4.6-4: the manifest's input list is the declaration, not a subset."""
    inputs = tr.stage_inputs(str(tmp_path))
    recorded = tr.manifest_inputs(inputs, str(tmp_path))
    assert list(recorded.values()) == [i.path for i in inputs]


class _FakeThreshold:
    """unit_file_paths only, pointing at files under a tmp directory."""

    def __init__(self, root: str):
        self.root = root

    def unit_file_paths(self, run_root: str) -> tuple[str, str]:
        return (os.path.join(self.root, "tract_units_x.parquet"),
                os.path.join(self.root, "unit_panel_x.parquet"))


def test_10d_records_the_unit_files(tmp_path):
    """D4.6-2: 10d rebuilds the panel through build_base_panel."""
    m = helpers.load_stage("10d_SQ2_regime_coefficients.py", "_s10d_for_d48")
    fake = _FakeThreshold(str(tmp_path))
    summary, nfip = str(tmp_path / "summary.csv"), str(tmp_path / "nfip.parquet")
    _touch(summary, nfip, *fake.unit_file_paths(""))
    assert m.manifest_read_paths(fake, summary, nfip) == [
        summary, nfip, *fake.unit_file_paths("")]


def test_10e_records_the_unit_files(tmp_path):
    """D4.6-2: 10e's frame comes from build_analysis_frame -> build_base_panel."""
    m = helpers.load_stage("10e_SQ2_slopes.py", "_s10e_for_d48")
    fake = _FakeThreshold(str(tmp_path))
    inputs = {"summary_path": "s", "set_path": "h", "grid_path": "g",
              "hls_set": pd.DataFrame(columns=["outcome", "threshold_variable",
                                               "specification"])}
    paths = m.manifest_input_paths(fake, inputs, "nfip", str(tmp_path))
    assert paths == ["s", "h", "g", "nfip", *fake.unit_file_paths("")]


def test_sq2_hls_records_the_unit_files(tr, tmp_path):
    """D4.6-2: Part B builds its frame through build_base_panel."""
    paths = tr.sq2_hls.panel_input_paths(tr, str(tmp_path), "nfip", str(tmp_path))
    assert list(tr.unit_file_paths(str(tmp_path))) == paths[-2:]


def test_14_declares_09cs_inputs(tmp_path):
    """D4.6-2: section 3.3 re-runs 09c's run_dose_response; 14 declares every
    input 09c declares, once."""
    m = helpers.load_stage("14_casestudies.py", "_s14_for_d48")
    ours = _paths(m.stage_inputs(str(tmp_path)))
    theirs = _paths(m._SQ1.stage_inputs(str(tmp_path)))
    assert set(theirs) <= set(ours)
    assert len(ours) == len(set(ours))


def test_15_declares_the_feasibility_table():
    """D4.6-2: section [6] reproduces the tracked feasibility diagnostic."""
    m = helpers.load_stage("15_nfip_long_run_policy_count.py", "_s15_for_d48")
    path = os.path.normpath(os.path.join(REPO, m.FEASIBILITY_RELPATH))
    assert path in _paths(m.stage_inputs(REPO))
    assert os.path.exists(path)


def test_dii_diagnostic_declares_its_reads(tr):
    """D4.7b-1: sq2_dii_diagnostic declares 10's inputs, the raw extract, 10's
    summary and the residual diagnostics of the DII thesis-primary cell - the
    cell the committed summary flags, so the declaration and D9 read one file."""
    m = helpers.load_stage("sq2_dii_diagnostic.py", "_dii_for_d47b", SCRIPTS)
    ours = _paths(m.stage_inputs(REPO))
    assert set(_paths(tr.stage_inputs(REPO))) <= set(ours)
    summary = pd.read_csv(SUMMARY)
    (stem,) = summary.loc[summary["is_thesis_primary_cell"] & (summary["outcome"] == "DII"),
                          "intermediates_stem"]
    for rel in ("data/raw/FimaNfipPoliciesV2.parquet", SUMMARY,
                f"data/processed/threshold_h3_residual_diagnostics_{stem}.parquet"):
        assert os.path.normpath(os.path.join(REPO, rel)) in ours
    assert len(ours) == len(set(ours))


def test_cap_diagnostic_declares_its_reads(tr):
    """D4.7b: sq2_cap_diagnostic declares exactly 10's inputs and 10's summary."""
    m = helpers.load_stage("sq2_cap_diagnostic.py", "_cap_for_d47b", SCRIPTS)
    ours = _paths(m.stage_inputs(REPO))
    assert ours == _paths(tr.stage_inputs(REPO)) + [os.path.normpath(SUMMARY)]
