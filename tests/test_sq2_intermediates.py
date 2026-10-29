"""Tests that every SQ2 threshold cell writes its own intermediates.

10_SQ2_threshold writes four intermediate frames per summary cell, stemmed
on the cell's full identity (outcome, threshold variable, specification),
so a consumer that wants a cell has to name it. The tests pin that the
summary declares one unique stem per row, built by `intermediates_stem`;
that each estimated row has its files; that the DII thesis-primary cell is
FIAR with the censoring controls; and that 13_figures' two stem selectors,
for the bivariate FIAR cell and for each outcome's thesis-primary cell,
build the stems that `intermediates_stem` builds.

Notes
-----
Reads output/tables/sq2/primary/threshold_h3_summary.csv and 10's
final-mode data/processed; tests skip when the summary is absent or that
directory is absent or empty.
"""

from __future__ import annotations

import os
import sys

import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, REPO_ROOT)

import core_io  # noqa: E402

SUMMARY_PATH = os.path.join(REPO_ROOT, "output", "tables", "sq2", "primary",
                            "threshold_h3_summary.csv")

# The four intermediate families, and the cell the figures draw.
FAMILIES = ("threshold_h3_panel", "threshold_h3_lr_profile",
            "threshold_h3_residual_diagnostics", "threshold_h3_regime_vif")
FIGURE_CELL = ("FIAR", "bivariate")


@pytest.fixture(scope="module")
def tr():
    """Load 10_SQ2_threshold.py once for the module.

    Returns
    -------
    module
        The loaded stage module.
    """
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_intermediates_test")


@pytest.fixture(scope="module")
def summary() -> pd.DataFrame:
    """Read threshold_h3_summary.csv, or skip when it is absent.

    Returns
    -------
    pandas.DataFrame
        The SQ2 threshold summary, one row per cell.
    """
    if not os.path.exists(SUMMARY_PATH):
        pytest.skip("threshold_h3_summary.csv absent; run 10 first")
    return pd.read_csv(SUMMARY_PATH, float_precision="round_trip")


@pytest.fixture(scope="module")
def proc_dir(tr) -> str:
    """Return 10's final-mode data/processed directory.

    Parameters
    ----------
    tr : module
        The loaded 10_SQ2_threshold stage.

    Returns
    -------
    str
        The directory path.
    """
    return tr.resolve_out_dirs("final", REPO_ROOT)["proc_dir"]


# =============================================================
# 1. COVERAGE
# =============================================================

class TestEveryCellWrites:

    def test_the_summary_declares_a_stem_per_row(self, summary):
        assert "intermediates_stem" in summary.columns, (
            "threshold_h3_summary.csv has no intermediates_stem column; a "
            "consumer has nothing to select a cell by")
        assert "wrote_intermediates" not in summary.columns, (
            "wrote_intermediates is back. It named a single owner cell, which is "
            "the arrangement this file exists to prevent")
        assert summary["intermediates_stem"].notna().all()
        assert (summary["intermediates_stem"].astype(str).str.len() > 0).all()

    def test_stems_are_unique(self, summary):
        st = summary["intermediates_stem"]
        assert st.is_unique, (
            f"{len(st) - st.nunique()} stem(s) are shared by two rows; a stem "
            f"must identify exactly one cell or one file overwrites another")

    def test_the_stem_is_what_the_producer_builds(self, tr, summary):
        """Check each declared stem against the writer's own function."""
        for _, r in summary.iterrows():
            want = tr.intermediates_stem(r["outcome"], r["threshold_variable"],
                                         r["specification"])
            assert r["intermediates_stem"] == want, (
                f"row {r['outcome']}/{r['threshold_variable']}/"
                f"{r['specification']} declares {r['intermediates_stem']!r}, "
                f"intermediates_stem() builds {want!r}")

    @pytest.mark.parametrize("family", FAMILIES)
    def test_one_set_exists_per_estimated_row(self, tr, summary, proc_dir, family):
        if not os.path.isdir(proc_dir) or not os.listdir(proc_dir):
            pytest.skip(f"{proc_dir} absent or empty; run the pipeline first")
        ext = ".csv" if family.endswith("regime_vif") else ".parquet"
        missing = []
        for _, r in summary.iterrows():
            if not bool(r.get("estimation_ok", True)):
                continue
            p = os.path.join(proc_dir, f"{family}_{r['intermediates_stem']}{ext}")
            if not os.path.exists(p):
                missing.append(os.path.basename(p))
        assert not missing, (f"{family}: {len(missing)} file(s) absent "
                             f"(re-run 10 --mode final): {missing[:3]}")


# =============================================================
# 2. THE DII THESIS PRIMARY IS THE CONTROLLED CELL
# =============================================================

@pytest.fixture(scope="module")
def primary_row(summary) -> pd.Series:
    """Return the DII thesis-primary row, selected by the summary's flag.

    Parameters
    ----------
    summary : pandas.DataFrame
        The `summary` fixture.

    Returns
    -------
    pandas.Series
        The single row flagged is_thesis_primary_cell for DII.
    """
    m = summary[(summary["outcome"] == "DII")
                & summary["is_thesis_primary_cell"].astype(bool)]
    assert len(m) == 1, f"DII marks {len(m)} primary cells, expected 1"
    return m.iloc[0]


@pytest.fixture(scope="module")
def fig():
    """Load 13_figures.py once for the module.

    Returns
    -------
    module
        The loaded figures module.
    """
    return core_io.load_sibling("13_figures.py", "_figures_for_intermediates_test")


class TestDiiPrimaryCell:

    def test_the_primary_is_the_controlled_cell(self, primary_row):
        """Check that the DII primary is FIAR with the censoring controls."""
        assert primary_row["specification"] == "censoring_controls"
        assert primary_row["threshold_variable"] == "FIAR"


# =============================================================
# 3. THE FIGURES SELECT THEIR CELLS BY THE PRODUCER'S STEMS
# =============================================================

class TestFiguresSelectExplicitly:

    def test_the_selector_resolves_to_the_bivariate_stem(self, tr, fig):
        assert (fig._SQ2T_FIG_CANDIDATE, fig._SQ2T_FIG_SPEC) == FIGURE_CELL
        for outcome in ("CER", "CDI", "DII"):
            want = tr.intermediates_stem(outcome, *FIGURE_CELL)
            assert fig._sq2t_stem(outcome) == want

    def test_the_primary_selector_builds_the_producers_stem(self, tr, fig):
        for outcome, spec in fig.SQ2T_PRIMARY_SPEC.items():
            want = tr.intermediates_stem(outcome, fig._SQ2T_FIG_CANDIDATE, spec)
            assert fig._sq2t_primary_stem(outcome) == want, outcome
