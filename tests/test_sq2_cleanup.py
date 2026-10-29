"""Tests that SQ2 applies no Holm correction and uses a regime-size floor.

SQ2 decides its support flags on raw p-values and restricts threshold
candidates by a regime-size floor instead of a quantile trim. The tests
check the written CSVs, because a reader cites the artefacts: an unused
or all-NaN Holm column would read as a correction that was applied. They
also check that the two grid rules of 10_SQ2_threshold agree when the
trim is inert and that the floor restricts the real CDI sample.

Notes
-----
Reads the tables under output/tables/sq2 and the frozen CDI panel in
data/processed; each test skips when its file is absent.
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

import core_io  # noqa: E402  (path set above)

SQ2_TABLE_DIR = os.path.join(REPO_ROOT, "output", "tables", "sq2", "primary")
SQ2_ROBUSTNESS_DIR = os.path.join(REPO_ROOT, "output", "tables", "sq2", "robustness")


@pytest.fixture(scope="module")
def tr():
    """Load 10_SQ2_threshold.py once for the module.

    Returns
    -------
    module
        The loaded stage module.
    """
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_cleanup_test")


# =============================================================
# No Holm correction in the artefacts
# =============================================================


def test_summary_records_that_no_correction_is_applied():
    """Check that the summary states its multiplicity handling as none.

    A missing Holm column documents nothing, so the artefact must say it.
    """
    p = os.path.join(SQ2_TABLE_DIR, "threshold_h3_summary.csv")
    if not os.path.exists(p):
        pytest.skip("threshold_h3_summary.csv absent; run 10 first")
    d = pd.read_csv(p)
    assert "multiplicity_correction" in d.columns
    assert d["multiplicity_correction"].notna().all()
    assert d["multiplicity_correction"].str.lower().str.startswith("none").all()


# =============================================================
# The support flags are decided on the raw p
# =============================================================

def test_alpha_comparison_uses_the_raw_p(tr):
    """Check both support flags against the raw p-values and alpha.

    CER's one-sided slope p (0.0185) is below alpha raw and above it under
    Holm, so the frozen numbers distinguish the two rules.
    """
    p = os.path.join(SQ2_TABLE_DIR, "threshold_h3_summary.csv")
    if not os.path.exists(p):
        pytest.skip("threshold_h3_summary.csv absent; run 10 first")
    # The summary carries several cells per outcome, so the rule is checked
    # on the thesis-primary cell, from which the verdict is read.
    d = pd.read_csv(p)
    if "is_thesis_primary_cell" in d.columns:
        d = d[d["is_thesis_primary_cell"].astype(bool)]
    d = d.set_index("outcome")
    assert not d.index.duplicated().any()
    for outcome in d.index:
        raw = float(d.loc[outcome, "existence_p_raw"])
        expected = bool(raw < tr.H3_ALPHA)
        assert bool(d.loc[outcome, "threshold_supported"]) == expected, (
            f"{outcome}: threshold_supported disagrees with existence_p_raw < alpha")
        sraw = float(d.loc[outcome, "slope_p_one_sided"])
        assert bool(d.loc[outcome, "slope_increase_supported"]) == bool(sraw < tr.H3_ALPHA), (
            f"{outcome}: slope_increase_supported disagrees with slope_p < alpha")


# =============================================================
# Admissibility is a regime-size floor, not a trim
# =============================================================


def test_min_regime_frac_is_five_percent(tr):
    assert tr.MIN_REGIME_FRAC == 0.05


def test_the_two_grid_rules_agree_when_the_trim_is_inert(tr):
    """Check that the trim grid with trim 0 equals the floor grid.

    A trim of 0 restricts nothing, so a difference means one function has
    a rule the other lacks.
    """
    rng = np.random.default_rng(11)
    q = rng.gamma(2.0, 0.006, 600)
    a = tr.build_threshold_grid(q, None, tr.MIN_REGIME_FRAC)
    b = tr.build_threshold_grid_hansen_trim(q, 0.0, None, tr.MIN_REGIME_FRAC)
    assert np.array_equal(a, b)


def test_the_floor_binds_on_the_real_samples(tr):
    """Check that the regime-size floor restricts the frozen CDI panel.

    The floor is the only admissibility rule, so it must bind on real data.
    """
    # The FIAR/bivariate CDI cell.
    panel = os.path.join(REPO_ROOT, "data", "processed",
                         "threshold_h3_panel_CDI_FIAR_bivariate.parquet")
    if not os.path.exists(panel):
        pytest.skip("frozen CDI panel absent")
    q = pd.read_parquet(panel)["fiar"].to_numpy(dtype=float)
    floored = tr.build_threshold_grid(q, None, tr.MIN_REGIME_FRAC)
    unfloored = tr.build_threshold_grid(q, None, 0.0)
    assert 0 < len(floored) < len(unfloored)
    n = len(q)
    for g in (floored[0], floored[-1]):
        c = int((q <= g).sum())
        assert tr.MIN_REGIME_FRAC * n <= c <= (1.0 - tr.MIN_REGIME_FRAC) * n


# --- The legacy trim row and its precision ---------------------------------

def test_legacy_variant_row_exists():
    p = os.path.join(SQ2_ROBUSTNESS_DIR, "threshold_h3_robustness.csv")
    if not os.path.exists(p):
        pytest.skip("robustness table absent; run 10b first")
    d = pd.read_csv(p)
    assert "trim_0.15_legacy" in set(d["variant"]), (
        "the legacy row is the 1b regression anchor; without it the regression "
        "has nothing to compare against")
    assert {"trim_0.10", "trim_0.20"}.isdisjoint(set(d["variant"])), (
        "a retired trim variant is still being estimated")


def test_legacy_row_carries_full_precision_eta():
    """Check that the legacy row stores eta_hat_sq at full precision.

    A rounded value would hide a precision loss in 10b. The stored string
    must carry at least 15 significant digits, as Python's shortest
    round-trip repr of a computed float does.
    """
    import csv as _csv
    from decimal import Decimal
    p = os.path.join(SQ2_ROBUSTNESS_DIR, "threshold_h3_robustness.csv")
    if not os.path.exists(p):
        pytest.skip("robustness table absent")
    with open(p, encoding="utf-8") as fh:
        rows = [r for r in _csv.DictReader(fh) if r["variant"] == "trim_0.15_legacy"]
    assert rows
    for r in rows:
        eta = r["eta_hat_sq"]
        if eta and eta.lower() not in ("nan", ""):
            n_digits = len(Decimal(eta).as_tuple().digits)
            assert n_digits >= 15, (
                f"{r['outcome']}: eta_hat_sq {eta!r} has {n_digits} significant digits")
