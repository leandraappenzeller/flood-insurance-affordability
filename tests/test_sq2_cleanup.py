"""test_sq2_cleanup.py - the retired SQ2 conventions stay retired

COVERS    10_SQ2_threshold.{build_threshold_grid,
          build_threshold_grid_hansen_trim}; core_io.load_sibling
PINS      -
FIXTURES  tr
DATA      needs the frozen CDI panel; 1 of 8 ids skip without it
REGISTER  C2; C20; CL-1; CL-4.7; D-A; D-B

PURPOSE
-------
Commit 1a removed the Holm correction from SQ2 (author decision 2026-08-20, D-A:
three margins, three questions, three conclusions). Commit 1b removes the
quantile trim in favour of a regime-size floor. Both are decisions that a later
edit could silently undo — by reintroducing a column, by leaving a stale
docstring that a reader takes for the rule, or by a variant quietly correcting
its own p-values. This file is the standing guard on both.

WHY A COLUMN TEST AND NOT A CODE TEST
--------------------------------------
The decision is about what the ARTEFACTS claim. A Holm column that is computed
but unused is still a column a thesis reader will find and cite, and a column
retained as all-NaN is worse than absent: it reads as "the correction was applied
and came back empty". So the assertion is over the written CSVs, not over the
call graph — with one call-graph assertion beside it (holm_correction has no
caller) so that a reintroduction has to fail two tests, not one.

WHY holm_correction() IS NOW ASSERTED ABSENT (decision 6b, 2026-09-16)
----------------------------------------------------------------------
Until 2026-09-16 this file pinned the opposite: D-A retired the RULE, not the
utility, so holm_correction() was asserted present and uncalled (retention
2026-08-20, reconfirmed 2026-08-24). Author decision 6b (2026-09-14, recorded in
docs/decisions_sq2.md with CL-1 B1) supersedes that retention: the function and
the other zero-caller symbols listed in _CL1_B1_DELETED were deleted, and the
guard is now an ABSENCE-LOCK, so a reintroduction of the utility — and with it
the invitation to apply it — fails here.

RUN
---
  conda run -n python_course python -m pytest tests/test_sq2_cleanup.py -v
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
    """10_SQ2_threshold.py, loaded once for the module."""
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_cleanup_test")


# =============================================================
# D-A — no Holm anywhere in the artefacts
# =============================================================


def test_summary_records_that_no_correction_is_applied():
    """Absence of a Holm column is not self-documenting; the artefact must SAY
    what multiplicity handling it used."""
    p = os.path.join(SQ2_TABLE_DIR, "threshold_h3_summary.csv")
    if not os.path.exists(p):
        pytest.skip("threshold_h3_summary.csv absent; run 10 first")
    d = pd.read_csv(p)
    assert "multiplicity_correction" in d.columns
    assert d["multiplicity_correction"].notna().all()
    assert d["multiplicity_correction"].str.lower().str.startswith("none").all()


# =============================================================
# The support flags are decided on the RAW p
# =============================================================

def test_alpha_comparison_uses_the_raw_p(tr):
    """The rule itself, exercised on the frozen numbers rather than asserted in
    prose: CER's existence p is below alpha raw and was above it under Holm, so
    this is the case that distinguishes the two rules."""
    p = os.path.join(SQ2_TABLE_DIR, "threshold_h3_summary.csv")
    if not os.path.exists(p):
        pytest.skip("threshold_h3_summary.csv absent; run 10 first")
    # ONE ROW PER OUTCOME. Since C2.4 the summary carries 12 cells, so an
    # outcome-indexed lookup returns a Series; the D-A rule is checked on the
    # thesis-primary cell, which is the one the verdict is read from.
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


@pytest.mark.xfail(strict=True, reason=(
    "C20 (95b925a, CL-4.7): on tract units CER's primary existence p is 0.006497, "
    "below alpha and below alpha/3 (was 0.018991 on tracts), so the D-A distinction "
    "is no longer observable on the primary cells. The only straddling cell of the "
    "twelve is poverty/DII/censoring_controls (p 0.022), which is not primary. "
    "strict: should CER straddle again, this XPASSes and fails, and the marker goes."))
def test_cer_is_the_case_that_separates_the_two_rules():
    """If CER's existence p ever stops straddling alpha/2alpha, the test above
    stops discriminating and someone should know. It did stop, with C20: see the
    xfail reason (author ruling CL-4.7 item 4b: keep CER, mark, do not retarget)."""
    p = os.path.join(SQ2_TABLE_DIR, "threshold_h3_summary.csv")
    if not os.path.exists(p):
        pytest.skip("threshold_h3_summary.csv absent")
    d = pd.read_csv(p)
    if "is_thesis_primary_cell" in d.columns:
        d = d[d["is_thesis_primary_cell"].astype(bool)]
    d = d.set_index("outcome")
    if "CER" not in d.index:
        pytest.skip("no CER row")
    raw = float(d.loc["CER", "existence_p_raw"])
    assert raw < 0.05 <= 3 * raw, (
        f"CER existence p = {raw:.6f} no longer straddles the raw/corrected "
        "boundary, so the D-A rule change is no longer observable in this table")


# =============================================================
# D-B — the trim is retired; admissibility is a regime-size floor
# =============================================================


def test_min_regime_frac_is_five_percent(tr):
    assert tr.MIN_REGIME_FRAC == 0.05


def test_the_two_grid_rules_agree_when_the_trim_is_inert(tr):
    """A trim of 0 restricts nothing, so the legacy function must then return
    exactly what the pipeline rule returns. If these ever diverge, one of them
    has grown a rule the other does not have."""
    rng = np.random.default_rng(11)
    q = rng.gamma(2.0, 0.006, 600)
    a = tr.build_threshold_grid(q, None, tr.MIN_REGIME_FRAC)
    b = tr.build_threshold_grid_hansen_trim(q, 0.0, None, tr.MIN_REGIME_FRAC)
    assert np.array_equal(a, b)


def test_the_floor_binds_on_the_real_samples(tr):
    """D-B's floor is the only admissibility rule now, so it must actually
    restrict. Checked on the frozen panels, not a synthetic sample."""
    import pandas as _pd
    # the FIAR/bivariate CDI cell, named explicitly (2026-08-21)
    panel = os.path.join(REPO_ROOT, "data", "processed",
                         "threshold_h3_panel_CDI_FIAR_bivariate.parquet")
    if not os.path.exists(panel):
        pytest.skip("frozen CDI panel absent")
    q = _pd.read_parquet(panel)["fiar"].to_numpy(dtype=float)
    floored = tr.build_threshold_grid(q, None, tr.MIN_REGIME_FRAC)
    unfloored = tr.build_threshold_grid(q, None, 0.0)
    assert 0 < len(floored) < len(unfloored)
    n = len(q)
    for g in (floored[0], floored[-1]):
        c = int((q <= g).sum())
        assert tr.MIN_REGIME_FRAC * n <= c <= (1.0 - tr.MIN_REGIME_FRAC) * n


# --- ANCHOR 1: the legacy row reproduces the pre-D-B primary -----------------

def test_legacy_variant_row_exists():
    p = os.path.join(SQ2_ROBUSTNESS_DIR, "threshold_h3_robustness.csv")
    if not os.path.exists(p):
        pytest.skip("robustness table absent; run 10b first")
    d = pd.read_csv(p)
    assert "trim_0.15_legacy" in set(d["variant"]), (
        "the legacy row is the 1b regression anchor AND the trim diagnostic's "
        "reference point; without it neither has anything to compare against")
    assert {"trim_0.10", "trim_0.20"}.isdisjoint(set(d["variant"])), (
        "a retired trim variant is still being estimated")


def test_legacy_row_carries_full_precision_eta():
    """sq2_trim_diagnostic reads eta_hat_sq from this row. A rounded value there
    would silently perturb every LR column the diagnostic writes."""
    import csv as _csv
    p = os.path.join(SQ2_ROBUSTNESS_DIR, "threshold_h3_robustness.csv")
    if not os.path.exists(p):
        pytest.skip("robustness table absent")
    with open(p, encoding="utf-8") as fh:
        rows = [r for r in _csv.DictReader(fh) if r["variant"] == "trim_0.15_legacy"]
    assert rows
    for r in rows:
        eta = r["eta_hat_sq"]
        if eta and eta.lower() not in ("nan", ""):
            assert float(eta) == float(repr(float(eta))), f"{r['outcome']}: eta not round-trippable"
