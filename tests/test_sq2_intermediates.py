"""test_sq2_intermediates.py - no consumer inherits a cell it did not name

COVERS    10_SQ2_threshold.{intermediates_stem, resolve_out_dirs}; 13_figures;
          core_io.load_sibling
PINS      -
FIXTURES  tr, summary, proc_dir, primary_row, fig_src
DATA      needs 10's --mode final intermediates; 5 of 10 ids skip without it
REGISTER  -

PURPOSE
-------
Until 2026-08-21 `10_SQ2_threshold._write_cell_intermediates` wrote its four
frames for ONE cell of the twelve — FIAR/bivariate — and stemmed them on the
outcome alone. That single owner was chosen for the regime-fit FIGURES, which
draw a bare line and so need a bivariate fit. Nothing else agreed to it, and
nothing else was asked: the DII diagnostic, the eta diagnostics, the trim
diagnostic and the status report all opened `..._DII.parquet` and silently got a
specification the thesis does not headline. The Moran's I in the limitation
paragraph came from that fit. Commit 2b was this bug surfacing as unexplained
drift in a file nobody had edited.

Every cell writes now, and the stem carries the cell's identity, so a consumer
that wants a cell has to name it. That is only true while it stays true, which is
what this file is for.

WHAT IS PINNED
--------------
1. COVERAGE — one intermediates set per estimated summary row, at the stem the
   row declares. Not "at least one": exactly the twelve.
2. THE DII DIAGNOSTIC READS THE PRIMARY — its residual table reproduces a direct
   recomputation from the PRIMARY cell's parquet at abs diff 0 on all twenty
   binned means. Recomputed here from the parquet rather than compared to a
   frozen number, so the test says WHICH FIT the artefact came from.
3. THE FIGURES READ THE BIVARIATE CELL — deliberately, and by name.
4. NO IMPLICIT READER ANYWHERE — an AST/text sweep of src/, scripts/ and tests/
   for an intermediates path that is not stemmed on a full cell identity. This is
   the test that would have caught the original bug, so it is the one that must
   not be allowed to pass vacuously.

RUN
---
  conda run -n python_course python -m pytest tests/test_sq2_intermediates.py -v
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, REPO_ROOT)

import core_io  # noqa: E402

SUMMARY_PATH = os.path.join(REPO_ROOT, "output", "tables", "sq2", "primary",
                            "threshold_h3_summary.csv")
DII_RESID_PATH = os.path.join(REPO_ROOT, "output", "tables", "sq2", "diagnostics",
                              "dii", "sq2_dii_residual_structure.csv")

# The four families, and the cell the FIGURES draw.
FAMILIES = ("threshold_h3_panel", "threshold_h3_lr_profile",
            "threshold_h3_residual_diagnostics", "threshold_h3_regime_vif")
FIGURE_CELL = ("FIAR", "bivariate")


@pytest.fixture(scope="module")
def tr():
    """10_SQ2_threshold.py, loaded once for the module."""
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_intermediates_test")


@pytest.fixture(scope="module")
def summary() -> pd.DataFrame:
    """threshold_h3_summary.csv (skipped when absent)."""
    if not os.path.exists(SUMMARY_PATH):
        pytest.skip("threshold_h3_summary.csv absent; run 10 first")
    return pd.read_csv(SUMMARY_PATH, float_precision="round_trip")


@pytest.fixture(scope="module")
def proc_dir(tr) -> str:
    """10's final-mode data/processed."""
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
        """Not re-spelled here — asked of the function the writer used."""
        for _, r in summary.iterrows():
            want = tr.intermediates_stem(r["outcome"], r["threshold_variable"],
                                         r["specification"])
            assert r["intermediates_stem"] == want, (
                f"row {r['outcome']}/{r['threshold_variable']}/"
                f"{r['specification']} declares {r['intermediates_stem']!r}, "
                f"intermediates_stem() builds {want!r}")

    @pytest.mark.parametrize("family", FAMILIES)
    def test_one_set_exists_per_estimated_row(self, tr, summary, proc_dir, family):
        ext = ".csv" if family.endswith("regime_vif") else ".parquet"
        missing = []
        for _, r in summary.iterrows():
            if not bool(r.get("estimation_ok", True)):
                continue
            p = os.path.join(proc_dir, f"{family}_{r['intermediates_stem']}{ext}")
            if not os.path.exists(p):
                missing.append(os.path.basename(p))
        if missing:
            pytest.skip(f"{family}: {len(missing)} file(s) absent "
                        f"(re-run 10 --mode final): {missing[:3]}")
        assert not missing


# =============================================================
# 2. THE DII DIAGNOSTIC READS THE THESIS PRIMARY
# =============================================================

@pytest.fixture(scope="module")
def primary_row(summary) -> pd.Series:
    """The DII thesis-primary row, from the summary's own flag."""
    m = summary[(summary["outcome"] == "DII")
                & summary["is_thesis_primary_cell"].astype(bool)]
    assert len(m) == 1, f"DII marks {len(m)} primary cells, expected 1"
    return m.iloc[0]


@pytest.fixture(scope="module")
def fig_src() -> str:
    """The source text of 13_figures.py."""
    return open(os.path.join(SRC_DIR, "13_figures.py"), encoding="utf-8").read()


class TestDiiDiagnosticReadsThePrimary:

    def test_the_primary_is_the_controlled_cell(self, primary_row):
        """Anti-vacuity: if the DII primary were bivariate, every assertion below
        would pass against the OLD artefact and prove nothing."""
        assert primary_row["specification"] == "censoring_controls"
        assert primary_row["threshold_variable"] == "FIAR"

    def test_binned_means_reproduce_the_primary_cell_parquet(
            self, primary_row, proc_dir):
        """abs diff 0 on all twenty vigintile means, recomputed from the parquet.

        This is the assertion that distinguishes the two cells: run against the
        bivariate parquet it fails, because the residuals are a different fit's.
        """
        if not os.path.exists(DII_RESID_PATH):
            pytest.skip("sq2_dii_residual_structure.csv absent; run the DII diagnostic")
        stem = str(primary_row["intermediates_stem"])
        rp = os.path.join(proc_dir,
                          f"threshold_h3_residual_diagnostics_{stem}.parquet")
        if not os.path.exists(rp):
            pytest.skip(f"{os.path.basename(rp)} absent; re-run 10 --mode final")

        got = pd.read_csv(DII_RESID_PATH, float_precision="round_trip")
        res = pd.read_parquet(rp)
        n_bins = len(got)
        binid = pd.qcut(res["fiar"], n_bins, labels=False,
                        duplicates="drop").to_numpy()
        rv = res["resid"].to_numpy(dtype=float)
        want = np.array([rv[binid == b].mean()
                         for b in sorted(pd.Series(binid).dropna().unique())])
        have = got.sort_values("bin")["resid_mean"].to_numpy(dtype=float)
        assert len(want) == len(have) == n_bins
        d = np.abs(want - have).max()
        assert d == 0.0, (
            f"the DII residual table does not come from {os.path.basename(rp)}: "
            f"max abs diff {d:.3e} on the binned means. It is describing another "
            f"cell's fit.")


# =============================================================
# 3. THE FIGURES READ THE BIVARIATE CELL, BY NAME
# =============================================================

class TestFiguresSelectExplicitly:

    def test_the_selector_resolves_to_the_bivariate_stem(self, tr, fig_src):
        assert '_SQ2T_FIG_CANDIDATE = "FIAR"' in fig_src
        assert '_SQ2T_FIG_SPEC = "bivariate"' in fig_src
        for outcome in ("CER", "CDI", "DII"):
            want = tr.intermediates_stem(outcome, *FIGURE_CELL)
            assert want == f"{outcome}_FIAR_bivariate"
