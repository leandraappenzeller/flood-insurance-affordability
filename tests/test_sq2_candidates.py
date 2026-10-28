"""test_sq2_candidates.py - two threshold variables in the summary

COVERS    10_SQ2_threshold; core_io.load_sibling
PINS      source text read by the tests (text pins)
FIXTURES  tr, summary
DATA      reads tracked output/ tables
REGISTER  C2; C20; CL-4.7; D-F

PURPOSE
-------
C2.4 (D-F, 2026-08-20) runs the whole pipeline for a SECOND threshold variable,
poverty_rate, beside FIAR (Appendix G.1): threshold_h3_summary.csv carries a
threshold_variable column and 12 rows (2 candidates x 3 outcomes x 2
specifications).

Since C20 (95b925a; CL-4.7) the panel is 07b's tract units, and a unit's
poverty_rate is recomputed from the SUMMED ACS counts of its 2020 member tracts,
so no unit lacks one: the poverty candidate runs on the same units as FIAR. The
last test pins that; should a unit ever lack a poverty rate again, it fails.
(The common-sample candidate comparison and the poverty-missing profile were
removed in CL-5.11: the thesis reports neither.)

RUN
---
  conda run -n python_course python -m pytest tests/test_sq2_candidates.py -v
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

TABLES = os.path.join(REPO_ROOT, "output", "tables", "sq2", "primary")
SUMMARY = os.path.join(TABLES, "threshold_h3_summary.csv")


@pytest.fixture(scope="module")
def tr():
    """10_SQ2_threshold.py, loaded once for the module."""
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_cand_test")


def _read(path: str) -> pd.DataFrame:
    if not os.path.exists(path):
        pytest.skip(f"{os.path.basename(path)} absent; run 10 first")
    return pd.read_csv(path)


@pytest.fixture(scope="module")
def summary() -> pd.DataFrame:
    """threshold_h3_summary.csv."""
    return _read(SUMMARY)


# =============================================================
# The 12-row summary
# =============================================================

def test_the_summary_has_twelve_rows(summary):
    assert len(summary) == 12, (
        f"expected 2 candidates x 3 outcomes x 2 specifications = 12, got {len(summary)}")


def test_threshold_variable_takes_exactly_the_two_candidates(summary, tr):
    assert set(summary["threshold_variable"]) == {"FIAR", "poverty"}
    assert set(summary["threshold_variable"]) == set(tr.THRESHOLD_CANDIDATES)


def test_the_grid_is_complete_and_has_no_duplicates(summary):
    """Every (candidate, outcome, specification) exactly once."""
    key = ["threshold_variable", "outcome", "specification"]
    assert not summary.duplicated(subset=key).any()
    expected = {(c, o, s)
                for c in ("FIAR", "poverty")
                for o in ("CER", "CDI", "DII")
                for s in ("bivariate", "censoring_controls")}
    assert set(map(tuple, summary[key].values)) == expected


def test_exactly_three_cells_are_the_thesis_primary(summary):
    prim = summary[summary["is_thesis_primary_cell"]]
    assert len(prim) == 3
    assert set(prim["outcome"]) == {"CER", "CDI", "DII"}
    assert (prim["threshold_variable"] == "FIAR").all(), (
        "the thesis primary must be the preregistered threshold variable")


def test_each_candidate_column_matches_its_declared_source(summary, tr):
    for cand_name, col in tr.THRESHOLD_CANDIDATES.items():
        rows = summary[summary["threshold_variable"] == cand_name]
        assert (rows["threshold_variable_column"] == col).all()


def test_the_poverty_candidate_runs_on_the_same_units(summary):
    """C20: every unit has a poverty rate (summed counts), so the poverty
    candidate is estimated on exactly FIAR's units. Before C20 this asserted the
    644 ACS join misses as a smaller n."""
    f = summary[(summary["threshold_variable"] == "FIAR")
                & (summary["specification"] == "bivariate")].set_index("outcome")
    p = summary[(summary["threshold_variable"] == "poverty")
                & (summary["specification"] == "bivariate")].set_index("outcome")
    for outcome in ("CER", "CDI", "DII"):
        assert p.loc[outcome, "n_tracts"] == f.loc[outcome, "n_tracts"]
