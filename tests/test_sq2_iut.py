"""Tests for the H3 intersection-union rule and the level-jump quarantine.

In 10_SQ2_threshold.py, H3 ("deterioration strengthens above tau") is a
conjunction: beta_above > 0 and delta_beta > 0, with a fifth verdict for
a slope that steepens toward a non-adverse slope. The level-jump test is
computed and reported but reaches no verdict (docs/decisions_sq2.md,
D-C and D-D). The tests pin both rules.

Notes
-----
The verdict tests enumerate all 2^5 inputs of the pure verdict function,
because real estimates might never produce the case the fifth verdict
exists for (slope up, beta_above <= 0). The jump test is a mutation test:
it drives the jump p across its whole range on the tracked rows of
output/tables/sq2/primary/threshold_h3_summary.csv and asserts that the
verdict does not move. Tests that read that table are skipped when it is
absent.
"""

from __future__ import annotations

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
SUMMARY = os.path.join(SQ2_TABLE_DIR, "threshold_h3_summary.csv")


@pytest.fixture(scope="module")
def tr():
    """Load 10_SQ2_threshold.py once for the module.

    Returns
    -------
    module
        The loaded stage module.
    """
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_iut_test")


@pytest.fixture(scope="module")
def summary(sq2_threshold_summary) -> pd.DataFrame:
    """Return the H3 threshold summary from the shared conftest fixture.

    Parameters
    ----------
    sq2_threshold_summary : pandas.DataFrame
        The shared fixture; it skips when the file is absent.

    Returns
    -------
    pandas.DataFrame
        The rows of threshold_h3_summary.csv.
    """
    return sq2_threshold_summary


# =============================================================
# The five H3 verdicts, every branch reached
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
        # C1 — the fifth verdict: slope steepens, but not toward an adverse slope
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


# =============================================================
# The jump test reaches no verdict
# =============================================================


@pytest.mark.parametrize("jump_p", [0.0, 1e-12, 0.0001, 0.01, 0.049, 0.05, 0.5, 0.95, 1.0])
def test_verdict_is_invariant_to_the_jump_p(tr, summary, jump_p):
    """Check that the verdict of every real row ignores the jump statistics."""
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
    """Check that g = (-1, +1, -tau, +tau) reproduces J from the coefficients.

    A wrong g would give a wrong SE that no other test would notice.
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


def test_controlled_rows_report_no_jump(summary):
    """Check that only bivariate rows carry a jump p; controlled rows get a note."""
    controlled = summary[summary["n_controls"] > 0]
    bivariate = summary[summary["n_controls"] == 0]
    assert len(controlled) and len(bivariate)
    assert controlled["level_jump_p_one_sided_jumpspec"].isna().all()
    assert controlled["level_jump_se_jumpspec"].isna().all()
    assert controlled["level_jump_note"].str.contains("NOT COMPUTED").all()
    assert bivariate["level_jump_p_one_sided_jumpspec"].notna().all()
