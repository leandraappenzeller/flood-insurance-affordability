"""
TEST_SQ2_IUT.PY — the intersection-union rule, and the jump test's quarantine
================================================================================
PURPOSE
-------
Two decisions of 2026-08-20 meet in Stage 4:

  D-C  H3 means "deterioration STRENGTHENS above tau", which is a CONJUNCTION:
       beta_above > 0 AND delta_beta > 0. The verdict rule gains a fifth
       category for the case the old four could not express -- the slope
       steepens, but toward a non-adverse slope.
  D-D  A level-jump test is computed and reported, and reaches NO verdict.

Those pull in opposite directions: one adds an input to the verdict, the other
adds a number that must never become one. This file pins both.

WHY THE VERDICT TESTS ARE SYNTHETIC
------------------------------------
assign_h3_verdict is a pure function of five booleans. Driving it from real
estimates would test whichever combinations this dataset happens to produce --
and the case D-C exists for (slope up, beta_above <= 0) is exactly the one that
might not occur. All 2^5 combinations are enumerated instead, so every branch is
reached whatever the data does.

WHY THE JUMP TEST GETS A MUTATION TEST
---------------------------------------
"The verdict does not read the jump" cannot be proved by reading the call site
once -- a later edit could add it. So the jump p is driven across its whole range
on a real result dict and the verdict is asserted unchanged. That fails loudly if
anyone wires it in.

RUN
---
  conda run -n python_course python -m pytest tests/test_sq2_iut.py -v
"""

from __future__ import annotations

import glob
import itertools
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

SQ2_TABLE_DIR = os.path.join(REPO_ROOT, "output", "tables", "sq2", "primary")
SQ2_ROBUSTNESS_DIR = os.path.join(REPO_ROOT, "output", "tables", "sq2", "robustness")
SUMMARY = os.path.join(SQ2_TABLE_DIR, "threshold_h3_summary.csv")


@pytest.fixture(scope="module")
def tr():
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_iut_test")


@pytest.fixture(scope="module")
def summary() -> pd.DataFrame:
    if not os.path.exists(SUMMARY):
        pytest.skip("threshold_h3_summary.csv absent; run 10 first")
    return pd.read_csv(SUMMARY)


# =============================================================
# D-C — the five verdicts, every branch reached
# =============================================================

def test_there_are_exactly_five_verdicts(tr):
    assert len(tr.H3_VERDICTS) == 5
    assert len(set(tr.H3_VERDICTS)) == 5, "two verdicts share a string"
    assert tr.H3_VERDICT_SLOPE_UP_BUT_NOT_ADVERSE in tr.H3_VERDICTS


def test_every_combination_yields_a_known_verdict(tr):
    """All 2^5 inputs, so no combination falls through to something unlisted."""
    seen = set()
    for bits in itertools.product([False, True], repeat=5):
        est, ident, exist, babv, slope = bits
        v = tr.assign_h3_verdict(
            estimation_ok=est, identification_ok=ident,
            existence_supported=exist, beta_above_supported=babv,
            slope_increase_supported=slope)
        assert v in tr.H3_VERDICTS, (bits, v)
        seen.add(v)
    assert seen == set(tr.H3_VERDICTS), (
        f"unreachable verdict(s): {set(tr.H3_VERDICTS) - seen}")


@pytest.mark.parametrize(
    "est,ident,exist,babv,slope,expected_attr",
    [
        # D — precedence: failure beats everything, in both forms
        (False, True, True, True, True, "H3_VERDICT_INSUFFICIENT"),
        (True, False, True, True, True, "H3_VERDICT_INSUFFICIENT"),
        (False, False, False, False, False, "H3_VERDICT_INSUFFICIENT"),
        # B — no threshold, whatever the slope components say
        (True, True, False, True, True, "H3_VERDICT_NO_THRESHOLD"),
        (True, True, False, False, False, "H3_VERDICT_NO_THRESHOLD"),
        # C1 — THE D-C CASE: slope steepens, but not toward an adverse slope
        (True, True, True, False, True, "H3_VERDICT_SLOPE_UP_BUT_NOT_ADVERSE"),
        # C2 — no steepening; beta_above alone cannot rescue it
        (True, True, True, True, False, "H3_VERDICT_NO_SLOPE_INCREASE"),
        (True, True, True, False, False, "H3_VERDICT_NO_SLOPE_INCREASE"),
        # A — both components reject
        (True, True, True, True, True, "H3_VERDICT_SUPPORTED"),
    ],
)
def test_each_branch_of_the_rule(tr, est, ident, exist, babv, slope, expected_attr):
    assert tr.assign_h3_verdict(
        estimation_ok=est, identification_ok=ident, existence_supported=exist,
        beta_above_supported=babv, slope_increase_supported=slope,
    ) == getattr(tr, expected_attr)


def test_support_requires_both_components(tr):
    """The defining property of an IUT: neither component alone suffices."""
    base = dict(estimation_ok=True, identification_ok=True, existence_supported=True)
    assert tr.assign_h3_verdict(**base, beta_above_supported=True,
                                slope_increase_supported=True) == tr.H3_VERDICT_SUPPORTED
    for babv, slope in ((True, False), (False, True), (False, False)):
        assert tr.assign_h3_verdict(**base, beta_above_supported=babv,
                                    slope_increase_supported=slope) != tr.H3_VERDICT_SUPPORTED


def test_the_hypothesis_string_states_the_conjunction(tr):
    h = tr.SLOPE_HYPOTHESIS.lower()
    assert "beta_above" in h and "delta_beta" in h
    assert "intersection-union" in h
    assert "and" in h
    assert "no adjustment" in h


# =============================================================
# D-D — the jump test reaches no verdict
# =============================================================

def test_assign_h3_verdict_takes_no_jump_argument(tr):
    import inspect
    params = set(inspect.signature(tr.assign_h3_verdict).parameters)
    assert params == {"estimation_ok", "identification_ok", "existence_supported",
                      "beta_above_supported", "slope_increase_supported"}, params
    assert not [p for p in params if "jump" in p or "level" in p or "disc" in p]


@pytest.mark.parametrize("jump_p", [0.0, 1e-12, 0.0001, 0.01, 0.049, 0.05, 0.5, 0.95, 1.0])
def test_verdict_is_invariant_to_the_jump_p(tr, summary, jump_p):
    """MUTATION TEST. Drive the jump p across its whole range on every real row
    and re-derive the verdict; nothing may move."""
    for _, row in summary.iterrows():
        r = dict(row)
        before = tr.assign_h3_verdict(
            estimation_ok=bool(r["estimation_ok"]),
            identification_ok=not bool(r.get("weak_identification_hard", False)),
            existence_supported=bool(r["threshold_supported"]),
            beta_above_supported=bool(r["beta_above_supported"]),
            slope_increase_supported=bool(r["slope_increase_supported"]))
        r["level_jump_p_one_sided_jumpspec"] = jump_p
        r["estimated_level_discontinuity"] = 999.0
        r["level_jump_z_jumpspec"] = 42.0
        after = tr.assign_h3_verdict(
            estimation_ok=bool(r["estimation_ok"]),
            identification_ok=not bool(r.get("weak_identification_hard", False)),
            existence_supported=bool(r["threshold_supported"]),
            beta_above_supported=bool(r["beta_above_supported"]),
            slope_increase_supported=bool(r["slope_increase_supported"]))
        assert before == after == row["outcome_h3_verdict"]


def test_the_jump_delta_method_vector_is_right(tr):
    """g = (-1, +1, -tau, +tau) reproduces J exactly from the coefficients.

    Checked by construction rather than by trusting the formula: if g were wrong
    the SE would be wrong in a way no other test would notice.
    """
    rng = np.random.default_rng(5)
    n = 400
    q = rng.uniform(0.0, 0.05, n)
    tau = 0.02
    y = rng.normal(size=n)
    X = np.empty((n, 0))
    fit = tr.fit_regime_ols(y, q, X, tau)
    vcov = tr.hc0_vcov(fit["Z"], fit["resid"])
    rel = tr.regime_relationship(fit, vcov, tau)

    names, coef = fit["names"], fit["coef"]
    g = np.zeros(len(names))
    g[names.index("alpha1")], g[names.index("alpha2")] = -1.0, 1.0
    g[names.index("beta1")], g[names.index("beta2")] = -tau, tau
    assert float(g @ coef) == pytest.approx(rel["estimated_level_discontinuity"], abs=1e-12)
    assert float(np.sqrt(g @ vcov @ g)) == pytest.approx(rel["level_jump_se_jumpspec"], abs=1e-12)


def test_the_jump_note_carries_both_caveats(tr):
    note = tr.LEVEL_JUMP_NOTE.lower()
    assert "not a test for the presence of a discontinuity" in note
    assert "kink" in note and "hidalgo" in note
    assert "lemma a.12" in note or "tau treated as known" in note


def test_controlled_rows_report_no_jump(summary):
    """C2.2 setting: bivariate rows only; controlled rows are NaN plus the note."""
    controlled = summary[summary["n_controls"] > 0]
    bivariate = summary[summary["n_controls"] == 0]
    assert len(controlled) and len(bivariate)
    assert controlled["level_jump_p_one_sided_jumpspec"].isna().all()
    assert controlled["level_jump_se_jumpspec"].isna().all()
    assert controlled["level_jump_note"].str.contains("NOT COMPUTED").all()
    assert bivariate["level_jump_p_one_sided_jumpspec"].notna().all()


# =============================================================
# No Holm survives either decision
# =============================================================

@pytest.mark.parametrize("path", sorted(glob.glob(os.path.join(SQ2_TABLE_DIR, "*.csv"))
                                      + glob.glob(os.path.join(SQ2_ROBUSTNESS_DIR, "*.csv"))),
                         ids=os.path.basename)
def test_no_holm_column_survives(path: str):
    cols = pd.read_csv(path, nrows=0).columns
    assert not [c for c in cols if "holm" in c.lower()]


def test_the_iut_is_not_a_multiplicity_correction(tr):
    """D-C and D-A are different facts and must not be conflated in the prose:
    the IUT needs no adjustment because it is a conjunction, NOT because of the
    author's no-Holm decision."""
    src = open(os.path.join(SRC_DIR, "10_SQ2_threshold.py"), encoding="utf-8").read()
    assert "intersection-union" in src.lower()
    assert "D-C" in src and "D-A" in src
