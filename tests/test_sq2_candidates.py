"""
TEST_SQ2_CANDIDATES.PY — two threshold variables, twelve cells, one comparison
================================================================================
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

RUN
---
  conda run -n python_course python -m pytest tests/test_sq2_candidates.py -v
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

TABLES = os.path.join(REPO_ROOT, "output", "tables", "sq2", "primary")
SUMMARY = os.path.join(TABLES, "threshold_h3_summary.csv")
CANDIDATES = os.path.join(TABLES, "threshold_h3_candidate_comparison.csv")
POV_MISSING = os.path.join(TABLES, "threshold_h3_poverty_missing_profile.csv")


@pytest.fixture(scope="module")
def tr():
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_cand_test")


def _read(path: str) -> pd.DataFrame:
    if not os.path.exists(path):
        pytest.skip(f"{os.path.basename(path)} absent; run 10 first")
    return pd.read_csv(path)


@pytest.fixture(scope="module")
def summary() -> pd.DataFrame:
    return _read(SUMMARY)


@pytest.fixture(scope="module")
def cand() -> pd.DataFrame:
    return _read(CANDIDATES)


@pytest.fixture(scope="module")
def pov_missing() -> pd.DataFrame:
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


def test_the_poverty_candidate_runs_on_fewer_tracts(summary):
    """The 644 ACS join misses have to show up as a smaller n, or the candidate
    is not being estimated on the tracts it can actually use."""
    f = summary[(summary["threshold_variable"] == "FIAR")
                & (summary["specification"] == "bivariate")].set_index("outcome")
    p = summary[(summary["threshold_variable"] == "poverty")
                & (summary["specification"] == "bivariate")].set_index("outcome")
    for outcome in ("CER", "CDI", "DII"):
        assert p.loc[outcome, "n_tracts"] < f.loc[outcome, "n_tracts"]


# =============================================================
# The candidate comparison
# =============================================================

def test_comparison_has_one_row_per_outcome(cand):
    assert len(cand) == 3
    assert set(cand["outcome"]) == {"CER", "CDI", "DII"}


def test_the_comparison_uses_the_common_sample(cand, summary):
    """Both candidates on one sample -- and that sample is SMALLER than FIAR's
    own, which is the whole reason the table exists."""
    f = summary[(summary["threshold_variable"] == "FIAR")
                & (summary["specification"] == "bivariate")].set_index("outcome")
    for _, r in cand.iterrows():
        assert r["n_common_sample"] == r["n_fiar_full_sample"] - r["n_dropped_for_common"]
        assert r["n_common_sample"] < f.loc[r["outcome"], "n_tracts"]
        assert r["n_fiar_full_sample"] == f.loc[r["outcome"], "n_tracts"]
        assert r["n_dropped_for_common"] > 0


def test_the_primary_rows_are_not_restricted_to_the_common_sample(cand, summary):
    """The two tables answer different questions; neither corrects the other."""
    f = summary[(summary["threshold_variable"] == "FIAR")
                & (summary["specification"] == "bivariate")].set_index("outcome")
    for _, r in cand.iterrows():
        assert f.loc[r["outcome"], "n_tracts"] > r["n_common_sample"]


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


def test_the_rule_is_labelled_descriptive(cand, tr):
    assert (cand["hansen_rule"] == tr.HANSEN_CANDIDATE_RULE).all()
    assert "descriptive" in tr.HANSEN_CANDIDATE_RULE.lower()
    assert "preregistered" in tr.HANSEN_CANDIDATE_RULE.lower()


def test_the_comparison_is_bivariate_on_both_sides(cand, tr):
    assert (cand["specification"] == tr.SPEC_BIVARIATE).all()


# =============================================================
# Who the 644 are
# =============================================================

def test_the_missing_profile_accounts_for_every_dropped_tract(pov_missing):
    assert pov_missing["n_tracts"].sum() == 644, (
        f"profile covers {int(pov_missing['n_tracts'].sum())} tracts, expected 644")
    assert pov_missing["share_of_all_missing"].sum() == pytest.approx(1.0, abs=1e-9)


def test_the_missing_profile_carries_state_and_policy_count(pov_missing):
    for col in ("state", "n_tracts", "policies_total", "policies_median"):
        assert col in pov_missing.columns
    assert (pov_missing["n_tracts"] > 0).all()
    assert (pov_missing["policies_total"] > 0).all()


def test_the_missing_are_join_misses_not_suppressed_values(pov_missing):
    """A suppressed ACS value and an absent tract are different failures and the
    artefact must say which this is."""
    note = str(pov_missing["note"].iloc[0]).lower()
    assert "join miss" in note
    assert "suppressed" in note


def test_the_missing_are_not_concentrated_in_one_state(pov_missing):
    """If they were, the poverty candidate would be estimated on a geographically
    different country and the comparison would be about geography."""
    assert len(pov_missing) > 5
    assert float(pov_missing["share_of_all_missing"].max()) < 0.60
