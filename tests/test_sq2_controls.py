"""test_sq2_controls.py - the censoring controls

COVERS    07b_tract_units; 10_SQ2_threshold.{_design_matrix, controls_for};
          core_io.load_sibling
PINS      -
FIXTURES  tr, summary, unit_shares
DATA      needs 07b's unit panel; 2 of 15 ids skip without it
REGISTER  C2; C20; C4-R; CL-4.7; D-E; D1; D3.5 (A-3)

D3.5 (2026-10-05, A-3): check (3) against the FREEZE commit (05ce105) was
deleted with its git-history reader; the SQ2 regression baseline holds the
frozen summary. The text below is kept as written.

PURPOSE
-------
C2.3 (D-E, 2026-08-20) puts censoring shares into the H3 design: CDI is
controlled for the share of policies at the $250,000 building cap, DII for the
shares at the deductible floor and ceiling. Three things can go wrong, and each
would be invisible in the output:

  1. the share columns are not the quantities the censoring diagnostics measured
     -- a different in-force population, a different tract vintage, a rounded
     comparison -- so the control conditions on the wrong number;
  2. the controls do not enter FULLY SWITCHING, so a regime shares a control
     slope with the other and the model is not the one documented;
  3. control_cols=[] stops reproducing the bivariate result, in which case the
     "comparison specification" is not a comparison of anything.

(3) is the one that matters most, because the whole two-specification design
rests on the bivariate rows being the SAME numbers as before the controls
existed. That equivalence was PROVEN against the b52e8de freeze -- the 1b-artefacts
commit, estimated before controls existed, on the pre-re-pull extract -- and held
exactly until the 2026-08-25 OpenFEMA re-pull moved every number. Since the one
re-freeze (C4-R, 2026-09-15) the pin is 05ce105, run B's final artefacts: it no
longer re-proves the pre-controls equivalence (that is history), it guards the
run-B bivariate rows against drift. Still read out of git rather than off disk,
so a later edit cannot move both together.

C20 (95b925a; CL-4.7). Section 2 compares 10's censoring shares, which since C20
come from 07b's unit panel, with the two diagnostics' exports, which group by the
same units since CL-4.7; the key is unit_id. The per-tract censoring_shares_year
(no longer called by 10) and its sort/uniqueness test were deleted in D1.
CL-5.3 (2026-10-28): the two diagnostic scripts are deleted; their 2023 per-unit
exports are frozen in tests/baseline/censoring_controls/.

RUN
---
  conda run -n python_course python -m pytest tests/test_sq2_controls.py -v
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, REPO_ROOT)

import core_io  # noqa: E402

SUMMARY_REL = "output/tables/sq2/primary/threshold_h3_summary.csv"
SUMMARY = os.path.join(REPO_ROOT, SUMMARY_REL)
# The two diagnostics' per-unit exports, frozen here when their scripts were
# deleted (CL-5.3, 2026-10-28): the independent measurement the controls of 10
# must reproduce.
FROZEN_DIR = os.path.join(REPO_ROOT, "tests", "baseline", "censoring_controls")
DII_TRACT = os.path.join(FROZEN_DIR, "sq2_dii_floor_ceiling_tract_2023.parquet")
CAP_TRACT = os.path.join(FROZEN_DIR, "sq2_cap_shares_tract_2023.parquet")
N_SAMPLE = 200
SAMPLE_SEED = 20260820


@pytest.fixture(scope="module")
def tr():
    """10_SQ2_threshold.py, loaded once for the module."""
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_controls_test")


@pytest.fixture(scope="module")
def summary(sq2_threshold_summary) -> pd.DataFrame:
    """threshold_h3_summary.csv (the shared fixture)."""
    return sq2_threshold_summary


# =============================================================
# 1 -- the maps say what D-E decided
# =============================================================

def test_censoring_control_map(tr):
    assert tr.CENSORING_CONTROLS["CER"] == []
    assert tr.CENSORING_CONTROLS["CDI"] == ["share_at_building_cap_2023"]
    assert tr.CENSORING_CONTROLS["DII"] == ["share_at_min_deductible_2023",
                                            "share_at_max_deductible_2023"]


def test_control_cols_stays_out_of_the_estimation(tr):
    """CONTROL_COLS (homeownership, poverty, SFHA, pre-FIRM) is NOT a censoring
    control and must not have leaked into either map."""
    for outcome, cols in {**tr.CENSORING_CONTROLS, **tr.COMPARISON_CONTROLS}.items():
        assert not (set(cols) & set(tr.CONTROL_COLS)), (outcome, cols)


def test_cer_primary_is_bivariate_and_the_others_are_controlled(tr):
    assert tr.PRIMARY_SPECIFICATION["CER"] == tr.SPEC_BIVARIATE
    assert tr.PRIMARY_SPECIFICATION["CDI"] == tr.SPEC_CENSORING
    assert tr.PRIMARY_SPECIFICATION["DII"] == tr.SPEC_CENSORING


def test_cer_still_gets_a_real_comparison_cell(tr):
    """CER has no censoring control of its own, so its censoring cell falls back
    to the COMPARISON control. Without that it would be the bivariate estimation
    reported twice, which reads as a robustness check and is not one."""
    assert tr.controls_for("CER", tr.SPEC_BIVARIATE) == []
    assert tr.controls_for("CER", tr.SPEC_CENSORING) == ["share_at_building_cap_2023"]
    assert tr.controls_for("CDI", tr.SPEC_CENSORING) == ["share_at_building_cap_2023"]
    assert len(tr.controls_for("DII", tr.SPEC_CENSORING)) == 2


# =============================================================
# 2 -- the share columns reproduce the diagnostics, abs diff 0
# =============================================================

@pytest.fixture(scope="module")
def unit_shares(tr) -> pd.DataFrame:
    """C20 (95b925a; CL-4.7): the censoring shares 10 ACTUALLY estimates with,
    i.e. 07b's unit panel (pooled over each unit's baseline policies, renamed to
    the _{baseline} names by 10's build_base_panel), keyed unit_id. The two
    diagnostics group by the same units since CL-4.7, so abs diff 0 still holds."""
    proc_dir = os.path.join(REPO_ROOT, tr.PROCESSED_DATA_DIR)
    y0 = tr.OUTCOME_YEARS[0]
    try:
        _tu, up = tr._UNITS.read_unit_files(proc_dir, tr.OUTCOME_YEARS)
    except FileNotFoundError:
        pytest.skip("07b unit panel absent; run src/07b_tract_units.py")
    cols = ("share_at_building_cap", "share_at_min_deductible", "share_at_max_deductible")
    out = up[["unit_id", *(f"{c}_y0" for c in cols)]].rename(
        columns={f"{c}_y0": f"{c}_{y0}" for c in cols})
    out["unit_id"] = out["unit_id"].astype(str)
    return out


def test_cap_share_reproduces_the_cap_diagnostic(unit_shares):
    """abs diff 0 on 200 sampled units (C20), against the committed cap artefact."""
    if not os.path.exists(CAP_TRACT):
        pytest.skip("cap diagnostic artefact absent")
    diag = pd.read_parquet(CAP_TRACT)[["unit_id", "share_at_building_cap"]]
    diag["unit_id"] = diag["unit_id"].astype(str)
    m = unit_shares.merge(diag, on="unit_id", how="inner")
    assert len(m) > 1000
    rng = np.random.default_rng(SAMPLE_SEED)
    take = rng.choice(len(m), size=min(N_SAMPLE, len(m)), replace=False)
    s = m.iloc[np.sort(take)]
    a = s["share_at_building_cap_2023"].to_numpy(dtype=float)
    b = s["share_at_building_cap"].to_numpy(dtype=float)
    worst = float(np.max(np.abs(a - b)))
    assert worst == 0.0, f"cap share differs from the diagnostic by up to {worst:.3e}"


def test_deductible_shares_reproduce_the_dii_diagnostic(unit_shares):
    """abs diff 0 on 200 sampled units (C20), against the committed DII per-unit
    export -- the artefact added for exactly this comparison."""
    if not os.path.exists(DII_TRACT):
        pytest.skip("frozen DII per-unit export absent")
    diag = pd.read_parquet(DII_TRACT)[
        ["unit_id", "share_at_min_deductible", "share_at_max_deductible"]]
    diag["unit_id"] = diag["unit_id"].astype(str)
    m = unit_shares.merge(diag, on="unit_id", how="inner")
    assert len(m) > 1000
    rng = np.random.default_rng(SAMPLE_SEED)
    take = rng.choice(len(m), size=min(N_SAMPLE, len(m)), replace=False)
    s = m.iloc[np.sort(take)]
    for panel_col, diag_col in (("share_at_min_deductible_2023", "share_at_min_deductible"),
                                ("share_at_max_deductible_2023", "share_at_max_deductible")):
        a = s[panel_col].to_numpy(dtype=float)
        b = s[diag_col].to_numpy(dtype=float)
        ok = np.isfinite(a) & np.isfinite(b)
        worst = float(np.max(np.abs(a[ok] - b[ok]))) if ok.any() else 0.0
        assert worst == 0.0, f"{panel_col} differs by up to {worst:.3e}"


def test_the_floor_is_documented_as_a_mode_not_a_bound(tr):
    """The $1,250 floor is the empirical mode; the manual is not in the project.
    A control described as a statutory minimum would be a false claim."""
    src = Path(os.path.join(SRC_DIR, "10_SQ2_threshold.py")).read_text(encoding="utf-8")
    assert "EMPIRICAL MODE" in src
    assert "NOT a statutory minimum" in src
    assert tr.CENSORING_DED_FLOOR_USD == 1250.0
    assert tr.CENSORING_DED_CEILING_USD == 10000.0
    assert tr.CENSORING_BUILDING_CAP_USD == 250_000


# =============================================================
# 3 -- the design is fully switching, and sized right
# =============================================================

@pytest.mark.parametrize("k", [0, 1, 2, 3])
def test_design_matrix_has_two_plus_two_k_columns(tr, k: int):
    """[d1, d2, d1*q, d2*q] then d1*X and d2*X: 4 + 2k columns, i.e. 2 + 2*(k+1)
    -- every coefficient, FIAR included, switches."""
    rng = np.random.default_rng(3)
    n = 100
    q = rng.uniform(0, 1, n)
    X = rng.normal(size=(n, k)) if k else np.empty((n, 0))
    names_in = [f"c{i}" for i in range(k)] or None
    Z, names = tr._design_matrix(q, X, 0.5, names_in)
    assert Z.shape == (n, 4 + 2 * k)
    assert len(names) == 4 + 2 * k
    assert names[:4] == ["alpha1", "alpha2", "beta1", "beta2"]
    for i in range(k):
        assert f"c{i}_1" in names and f"c{i}_2" in names


def test_design_matrix_rejects_a_wrong_length_name_list(tr):
    rng = np.random.default_rng(4)
    q = rng.uniform(0, 1, 50)
    X = rng.normal(size=(50, 2))
    with pytest.raises(ValueError, match="x_names"):
        tr._design_matrix(q, X, 0.5, ["only_one"])


def test_names_are_not_guessed_from_the_column_count(tr):
    """The retired heuristic labelled ANY four-column block with CONTROL_COLS."""
    rng = np.random.default_rng(7)
    q = rng.uniform(0, 1, 60)
    X = rng.normal(size=(60, len(tr.CONTROL_COLS)))
    _, names = tr._design_matrix(q, X, 0.5)          # no names passed
    assert not any(c in n for c in tr.CONTROL_COLS for n in names), (
        "a four-column design was silently labelled with CONTROL_COLS' names")
    assert "x0_1" in names


def test_the_controlled_cells_are_actually_different(summary):
    """If the controls changed nothing the two specifications would be one, and
    the comparison would be vacuous."""
    fiar = summary[summary["threshold_variable"] == "FIAR"]
    for outcome in ("CDI", "DII"):
        rows = fiar[fiar["outcome"] == outcome].set_index("specification")
        assert {"bivariate", "censoring_controls"} <= set(rows.index)
        assert rows.loc["censoring_controls", "n_controls"] > 0
        assert (rows.loc["censoring_controls", "beta_above"]
                != rows.loc["bivariate", "beta_above"])


def test_every_row_records_its_own_design(summary):
    assert summary["specification"].isin(["bivariate", "censoring_controls"]).all()
    biv = summary[summary["specification"] == "bivariate"]
    assert (biv["n_controls"] == 0).all()
    assert (biv["control_cols"] == "(none)").all()
    ctl = summary[summary["specification"] == "censoring_controls"]
    assert (ctl["n_controls"] > 0).all()
