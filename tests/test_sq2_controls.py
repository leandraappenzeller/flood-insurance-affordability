"""
TEST_SQ2_CONTROLS.PY — the censoring controls are what they claim to be
================================================================================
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
(no longer called by 10) keeps its own sort/uniqueness test.

RUN
---
  conda run -n python_course python -m pytest tests/test_sq2_controls.py -v
"""

from __future__ import annotations

import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, REPO_ROOT)

import core_io  # noqa: E402

# Run B's final artefacts (stages 00-17, --mode final, anchor 1657ca7). Was
# "b52e8de" (the 1b-artefacts commit) until the re-freeze; see the module docstring.
FREEZE = "05ce105"
SUMMARY_REL = "output/tables/sq2/primary/threshold_h3_summary.csv"
SUMMARY = os.path.join(REPO_ROOT, SUMMARY_REL)
DII_TRACT = os.path.join(REPO_ROOT, "output", "tables", "sq2", "diagnostics", "dii",
                         "sq2_dii_floor_ceiling_tract_2023.parquet")
CAP_TRACT = os.path.join(REPO_ROOT, "output", "tables", "sq2", "diagnostics", "cap",
                         "sq2_cap_shares_tract_2023.parquet")
N_SAMPLE = 200
SAMPLE_SEED = 20260820


@pytest.fixture(scope="module")
def tr():
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_controls_test")


@pytest.fixture(scope="module")
def summary() -> pd.DataFrame:
    if not os.path.exists(SUMMARY):
        pytest.skip("threshold_h3_summary.csv absent; run 10 first")
    return pd.read_csv(SUMMARY)


@pytest.fixture(scope="module")
def frozen_summary() -> pd.DataFrame:
    """The FREEZE summary's FIAR bivariate rows, read out of git rather than off
    disk. b52e8de held one row per outcome; since C2 the summary holds twelve
    cells, so the frozen side is narrowed to the same cells as the current side
    before indexing by outcome."""
    r = subprocess.run(["git", "show", f"{FREEZE}:{SUMMARY_REL}"],
                       cwd=REPO_ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        pytest.skip(f"cannot read {SUMMARY_REL} at {FREEZE}")
    from io import StringIO
    frozen = pd.read_csv(StringIO(r.stdout))
    frozen = frozen[(frozen["threshold_variable"] == "FIAR")
                    & (frozen["specification"] == "bivariate")]
    assert frozen["outcome"].is_unique and len(frozen) == 3
    return frozen.set_index("outcome")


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

def _panel_shares(tr) -> pd.DataFrame:
    """Rebuild the panel far enough to carry the three share columns."""
    import duckdb
    proc_dir = os.path.join(REPO_ROOT, tr.PROCESSED_DATA_DIR)
    nfip = os.path.join(proc_dir, tr.NFIP_ANALYSIS_FILENAME)
    if not os.path.exists(nfip):
        pytest.skip("nfip_sfh_analysis.parquet absent")
    xw, ctrel = tr._geo_paths(None, None)
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='3GB'")
        con.execute("SET threads=2")
        return tr.censoring_shares_year(con, nfip, tr.OUTCOME_YEARS[0], xw, ctrel)
    finally:
        con.close()


@pytest.fixture(scope="module")
def shares(tr) -> pd.DataFrame:
    return _panel_shares(tr)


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
        pytest.skip("DII per-tract export absent; run scripts/sq2_dii_diagnostic.py")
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


def test_the_shares_are_sorted_and_unique(shares):
    assert shares["fips11"].is_monotonic_increasing
    assert not shares["fips11"].duplicated().any()


def test_the_floor_is_documented_as_a_mode_not_a_bound(tr):
    """The $1,250 floor is the empirical mode; the manual is not in the project.
    A control described as a statutory minimum would be a false claim."""
    src = open(os.path.join(SRC_DIR, "10_SQ2_threshold.py"), encoding="utf-8").read()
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


# =============================================================
# 4 -- the bivariate rows reproduce the frozen run-B numbers
# =============================================================

def test_bivariate_rows_reproduce_the_freeze(summary, frozen_summary):
    """THE REGRESSION THE TWO-SPECIFICATION DESIGN RESTS ON.

    The FIAR bivariate cells must equal the FREEZE rows exactly. Against b52e8de
    this proved that control_cols=[] reproduces the pre-controls estimates; that
    was shown on the pre-re-pull extract and stays true of it. Against 05ce105 it
    guards run B's bivariate numbers: any later movement is drift.
    """
    biv = summary[(summary["threshold_variable"] == "FIAR")
                  & (summary["specification"] == "bivariate")].set_index("outcome")
    assert set(biv.index) == {"CER", "CDI", "DII"}
    keys = ["tau_hat", "alpha_below", "beta_below", "alpha_above", "beta_above",
            "delta_beta", "delta_beta_se", "slope_p_one_sided", "existence_p_raw",
            "n_tracts", "n_counties", "estimated_level_discontinuity",
            "fitted_below_at_tau", "fitted_above_at_tau"]
    bad = []
    for outcome in ("CER", "CDI", "DII"):
        for k in keys:
            if k not in frozen_summary.columns:
                continue
            a, b = float(biv.loc[outcome, k]), float(frozen_summary.loc[outcome, k])
            same = (a == b) or (pd.isna(a) and pd.isna(b))
            if not same:
                bad.append((outcome, k, b, a))
    assert not bad, f"bivariate cells moved vs {FREEZE}: {bad}"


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
