"""test_sq2_candidates.py - two threshold variables, one comparison

COVERS    10_SQ2_threshold; core_io.load_sibling
PINS      source text read by the tests (text pins)
FIXTURES  tr, summary, cand, pov_missing
DATA      reads tracked output/ tables
REGISTER  C2; C20; CL-4.7; D-F

PURPOSE
-------
C2.4 (D-F, 2026-08-20) runs the whole pipeline for a SECOND threshold variable,
poverty_rate, beside FIAR. That creates two artefacts and one trap.

The artefacts: threshold_h3_summary.csv gains a threshold_variable column and
grows to 12 rows (2 candidates x 3 outcomes x 2 specifications), and
threshold_h3_candidate_comparison.csv reports the two candidates against each
other per outcome.

The trap: poverty_rate is NaN for 644 panel tracts, so the two candidates do not
describe the same tracts. A comparison run on each candidate's own sample would
confound "which variable splits better" with "which variable had more data". The
comparison table therefore uses the COMMON sample, while the primary rows keep
their own full samples -- and this file pins that the two tables really are
built that way, because the difference is invisible in the numbers themselves.

C20 - WHAT TREATMENT A CHANGED HERE (95b925a; CL-4.7, 2026-09-30)
----------------------------------------------------------------
The trap above was real on tracts and is gone on units. Since C20 the panel is
07b's tract units, and a unit's poverty_rate is recomputed from the SUMMED ACS
counts of its 2020 member tracts, so no unit lacks one: the poverty candidate
runs on the same 21,013 / 19,607 / 19,607 units as FIAR, the common sample IS the
full sample (0 dropped), and threshold_h3_poverty_missing_profile.csv has its
header and no rows. The tests below assert exactly that; the two tables are
still built as described (common sample for the comparison, own sample for the
primary rows), they now coincide. Should a unit ever lack a poverty rate again,
the equality tests fail and the profile is no longer empty, which is the signal
the old tests gave.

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
CANDIDATES = os.path.join(TABLES, "threshold_h3_candidate_comparison.csv")
POV_MISSING = os.path.join(TABLES, "threshold_h3_poverty_missing_profile.csv")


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


@pytest.fixture(scope="module")
def cand() -> pd.DataFrame:
    """The candidate-comparison table."""
    return _read(CANDIDATES)


@pytest.fixture(scope="module")
def pov_missing() -> pd.DataFrame:
    """The profile of the tracts missing poverty_rate."""
    return _read(POV_MISSING)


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


# =============================================================
# The candidate comparison
# =============================================================

def test_comparison_has_one_row_per_outcome(cand):
    assert len(cand) == 3
    assert set(cand["outcome"]) == {"CER", "CDI", "DII"}


def test_the_comparison_uses_the_common_sample(cand, summary):
    """Both candidates on one sample. C20: that sample now equals FIAR's own,
    0 units dropped (before C20 it was smaller, by the 644 join misses)."""
    f = summary[(summary["threshold_variable"] == "FIAR")
                & (summary["specification"] == "bivariate")].set_index("outcome")
    for _, r in cand.iterrows():
        assert r["n_common_sample"] == r["n_fiar_full_sample"] - r["n_dropped_for_common"]
        assert r["n_fiar_full_sample"] == f.loc[r["outcome"], "n_tracts"]
        assert r["n_dropped_for_common"] == 0
        assert r["n_common_sample"] == f.loc[r["outcome"], "n_tracts"]


def test_the_primary_rows_equal_the_common_sample(cand, summary):
    """The two tables still answer different questions and are still built on
    their own samples; C20 makes the samples coincide (was: primary larger)."""
    f = summary[(summary["threshold_variable"] == "FIAR")
                & (summary["specification"] == "bivariate")].set_index("outcome")
    for _, r in cand.iterrows():
        assert f.loc[r["outcome"], "n_tracts"] == r["n_common_sample"]


def test_the_overlap_arithmetic_is_consistent(cand):
    """|A ∪ B| = |A| + |B| - |A ∩ B|, and Jaccard = |A ∩ B| / |A ∪ B|."""
    for _, r in cand.iterrows():
        a, b = int(r["n_above_tau_FIAR"]), int(r["n_above_tau_poverty"])
        both, either = int(r["n_above_both"]), int(r["n_above_either"])
        assert either == a + b - both, (r["outcome"], a, b, both, either)
        assert both <= min(a, b)
        assert either <= int(r["n_common_sample"])
        if either:
            assert r["jaccard_above"] == pytest.approx(both / either, abs=1e-12)
        if a:
            assert r["share_of_FIAR_upper_also_poverty_upper"] == pytest.approx(both / a, abs=1e-12)


def test_hansen_rule_matches_the_p_values_and_names_ties(cand):
    for _, r in cand.iterrows():
        pf, pp_ = float(r["existence_p_FIAR"]), float(r["existence_p_poverty"])
        got = str(r["hansen_smaller_p_candidate"])
        if pf == pp_:
            assert got.startswith("tie"), (
                f"{r['outcome']}: equal p ({pf}) must be reported as a tie, not a winner")
        else:
            assert got == ("FIAR" if pf < pp_ else "poverty")


def test_the_comparison_is_bivariate_on_both_sides(cand, tr):
    assert (cand["specification"] == tr.SPEC_BIVARIATE).all()


# =============================================================
# Who lacks a poverty rate (C20: no unit)
# =============================================================

def test_the_missing_profile_accounts_for_every_dropped_unit(pov_missing, cand):
    """The profile covers exactly the units the comparison dropped. C20: none,
    so the profile is empty (was: the 644 tracts, shares summing to 1)."""
    assert int(cand["n_dropped_for_common"].max()) == 0
    assert len(pov_missing) == 0, (
        f"the poverty-missing profile has {len(pov_missing)} rows; since C20 no "
        "unit lacks a poverty rate, so a row here means one does again")


def test_the_missing_profile_carries_state_and_policy_count(pov_missing):
    for col in ("state", "n_tracts", "policies_total", "policies_median"):
        assert col in pov_missing.columns
    assert (pov_missing["n_tracts"] > 0).all()
    assert (pov_missing["policies_total"] > 0).all()


def test_the_missing_are_not_concentrated_in_one_state(pov_missing):
    """If they were, the poverty candidate would be estimated on a geographically
    different country and the comparison would be about geography. C20: the
    profile is empty, which satisfies this vacuously and is asserted as such
    (was: more than 5 states, none above 60 %)."""
    if len(pov_missing) == 0:
        return
    assert len(pov_missing) > 5
    assert float(pov_missing["share_of_all_missing"].max()) < 0.60
