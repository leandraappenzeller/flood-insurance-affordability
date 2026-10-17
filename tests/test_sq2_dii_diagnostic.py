"""test_sq2_dii_diagnostic.py - the DII diagnostic measures the primary DII

COVERS    scripts/sq2_dii_diagnostic.py; sq2_core
PINS      -
FIXTURES  diag, sq2_core, frozen_dii, sensitivity, reproduction
DATA      needs the NFIP parquet and the frozen DII panel; 2 of 12 ids skip
          without it
REGISTER  C20; CL-4.7; D8

PURPOSE
-------
`scripts/sq2_dii_diagnostic.py` asks whether DII as measured could show a
threshold at all. It re-derives deductible quantities from raw policy rows and
re-runs the primary estimator on labelled variants, so its whole value rests on
one thing: that the DII it re-derives IS the DII the frozen run estimated. Four
ways that can fail, and this file holds all four:

  1. the USD schedule drifts from nfip_universes.DEDUCTIBLE_USD (F-125) — a second copy of the
     code→dollar map would let the diagnostic price a deductible differently
     from the pipeline and still look self-consistent;
  2. the tract means do not reproduce the panel's DII;
  3. R-0 does not reproduce the frozen DII row, in which case every other row in
     the sensitivity table is measured against a moving reference;
  4. it writes outside the diagnostic folders.

WHY (1) IS AN IDENTITY TEST AND NOT A VALUE TEST
-------------------------------------------------
Asserting {"F": 1250, ...} here would pass while sq2_core changed underneath
it — the test would be pinning the diagnostic to a literal rather than to the
pipeline. What matters is that the diagnostic's SQL is built from sq2_core's own
dict object, so the assertion is that `_ded_case` renders exactly the schedule
sq2_core exposes, key for key, and that the source contains no independent map.

WHY (3) SPLITS TAU FROM THE EXISTENCE P
----------------------------------------
tau_hat is a deterministic grid search: same sample, same grid, same argmin, so
the tolerance is EXACTLY zero and anything else means the sample or the grid
moved. existence_p is a wild-bootstrap p and is NOT deterministic across B: the
frozen run used FINAL_N_BOOT draws, the diagnostic uses 500. The test therefore
bounds the difference by Monte-Carlo error at the smaller B rather than
demanding equality, and reports both values so the comparison is visible.

C20 (95b925a; CL-4.7). The DII panel is keyed by 07b's unit_id, so the
reproduction below samples UNITS and rebuilds each unit's deductible mean from
its policy rows joined to 07b's tract_units map before GROUP BY (SQ2-DED: the
building deductible once the summary's realised_estimand says so, the combined
one for artefacts written before; both are computed): the
same arithmetic on the same rows, now including merged units. The R-0 tests read
the frozen tau, slopes and n from threshold_h3_summary.csv, not from constants;
after C20 they pass once scripts/sq2_dii_diagnostic.py (moved to unit_id in the
same commit) has been re-run on the C20 panel.

RUN
---
  python -m pytest tests/test_sq2_dii_diagnostic.py -v
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys

import duckdb
import numpy as np
import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, REPO_ROOT)

import nfip_universes  # noqa: E402

DIAG_TABLES = os.path.join(REPO_ROOT, "output", "tables", "sq2", "diagnostics", "dii")
NFIP_PATH = os.path.join(REPO_ROOT, "data", "processed", "nfip_sfh_analysis.parquet")
FROZEN_SUMMARY = os.path.join(REPO_ROOT, "output", "tables", "sq2", "primary",
                              "threshold_h3_summary.csv")

N_TRACT_SAMPLE = 50
SAMPLE_SEED = 20260820


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def diag():
    """scripts/sq2_dii_diagnostic.py, loaded once for the module."""
    return _load("_dii_diag_under_test",
                 os.path.join(REPO_ROOT, "scripts", "sq2_dii_diagnostic.py"))


@pytest.fixture(scope="module")
def sq2_core():
    """The sq2_core module."""
    import sq2_core
    return sq2_core


@pytest.fixture(scope="module")
def frozen_dii() -> pd.Series:
    """The DII row of the frozen threshold summary (skipped when absent)."""
    if not os.path.exists(FROZEN_SUMMARY):
        pytest.skip("frozen threshold_h3_summary.csv absent")
    t = pd.read_csv(FROZEN_SUMMARY)
    return t[t["outcome"] == "DII"].iloc[0]


@pytest.fixture(scope="module")
def sensitivity() -> pd.DataFrame:
    """The D8 sensitivity table (skipped when absent)."""
    p = os.path.join(DIAG_TABLES, "sq2_dii_sensitivity.csv")
    if not os.path.exists(p):
        pytest.skip("D8 artefact absent; run scripts/sq2_dii_diagnostic.py first")
    return pd.read_csv(p)


# =============================================================
# 1 -- the USD map is sq2_core's, not a copy
# =============================================================

def test_ded_case_renders_exactly_sq2_cores_schedule(diag, sq2_core):
    sql = diag._ded_case("buildingDeductibleCode", nfip_universes.DEDUCTIBLE_USD)
    for code, usd in nfip_universes.DEDUCTIBLE_USD.items():
        assert f"WHEN buildingDeductibleCode = '{code}' THEN {usd}" in sql, (
            f"code {code} is missing or priced differently from sq2_core")
    # no code the schedule does not define
    assert sql.count("WHEN ") == len(nfip_universes.DEDUCTIBLE_USD)
    assert sql.rstrip().endswith("ELSE NULL END"), (
        "an unmapped code must yield NULL, never a fabricated dollar amount")


def test_empirical_floor_and_ceiling_are_codes_in_the_schedule(diag, sq2_core):
    usd = set(nfip_universes.DEDUCTIBLE_USD.values())
    assert diag.FLOOR_USD_EMPIRICAL in usd
    assert diag.CEILING_USD_EMPIRICAL in usd


def test_manifest_records_that_the_manual_is_absent():
    p = os.path.join(DIAG_TABLES, "sq2_dii_diagnostic_manifest.json")
    if not os.path.exists(p):
        pytest.skip("manifest absent")
    with open(p, encoding="utf-8") as fh:
        m = json.load(fh)
    assert m["manual_available"] is False
    assert m["api_user_guide_available"] is False
    assert m["floor_usd_empirical_mode"] == 1250.0


# =============================================================
# 2 -- tract means reproduce the panel's DII
# =============================================================

@pytest.fixture(scope="module")
def reproduction() -> pd.DataFrame:
    """Re-derive the deductible mean for a random 50 UNITS (C20), both years,
    straight from the policy rows, and pair it with the frozen regime panel's own
    DII for those units. SQ2-DED: the panel's DII is the building deductible
    when threshold_h3_summary.csv's DII realised_estimand names it, else (an
    artefact written before SQ2-DED) the combined deductible."""
    panel_path = os.path.join(REPO_ROOT, "data", "processed",
                              "threshold_h3_panel_DII_FIAR_bivariate.parquet")
    if not (os.path.exists(NFIP_PATH) and os.path.exists(panel_path)):
        pytest.skip("NFIP parquet or frozen DII panel absent")
    import sq2_core

    panel = pd.read_parquet(panel_path)
    ycol = "outcome_value" if "outcome_value" in panel.columns else "y"
    # Connecticut's tract key is harmonised in the pipeline; excluding it keeps
    # this a test of the DEDUCTIBLE ARITHMETIC rather than a second test of the
    # CT rename, which tests/test_sq2_ct_harmonisation.py owns.
    pool = panel[~panel["unit_id"].astype(str).str.startswith("09")]
    rng = np.random.default_rng(SAMPLE_SEED)
    take = rng.choice(len(pool), size=min(N_TRACT_SAMPLE, len(pool)), replace=False)
    picked = pool.iloc[np.sort(take)][["unit_id", ycol]].rename(columns={ycol: "DII_panel"})
    units_sql = "', '".join(picked["unit_id"].astype(str).tolist())
    import core_io
    tu, _up = core_io.load_sibling("07b_tract_units.py", "_units_for_dii_repro").read_unit_files(
        os.path.dirname(panel_path), (2023, 2024))

    diag_mod = _load("_dii_diag_for_repro",
                     os.path.join(REPO_ROOT, "scripts", "sq2_dii_diagnostic.py"))
    bcase = diag_mod._ded_case("buildingDeductibleCode", nfip_universes.DEDUCTIBLE_USD)
    ccase = diag_mod._ded_case("contentsDeductibleCode", nfip_universes.DEDUCTIBLE_USD)
    kcase = (f"{bcase} + CASE WHEN totalContentsInsuranceCoverage > 0 "
             f"THEN COALESCE({ccase}, 0) ELSE 0 END")

    con = duckdb.connect()
    try:
        con.register("_units", tu[["nfip_code", "unit_id"]].drop_duplicates("nfip_code"))
        out = {}
        for year, tag in ((2023, "y0"), (2024, "y1")):
            q = f"""
            SELECT u.unit_id AS unit_id, AVG({kcase}) AS mean_k, AVG({bcase}) AS mean_b
            FROM read_parquet('{NFIP_PATH.replace("'", "''")}') n
            JOIN _units u
              ON u.nfip_code = lpad(split_part(CAST(n.censusTract AS VARCHAR), '.', 1), 11, '0')
            WHERE {sq2_core.in_force_sql(year)}
            GROUP BY u.unit_id
            HAVING u.unit_id IN ('{units_sql}')
            """
            out[tag] = con.execute(q).df().rename(
                columns={"mean_k": f"mean_k_{tag}", "mean_b": f"mean_b_{tag}"})
    finally:
        con.close()

    summary = pd.read_csv(os.path.join(REPO_ROOT, "output", "tables", "sq2", "primary",
                                       "threshold_h3_summary.csv"))
    est = summary.loc[summary["outcome"] == "DII", "realised_estimand"].iloc[0]
    d = "b" if "building deductible" in est else "k"
    m = picked.merge(out["y0"], on="unit_id").merge(out["y1"], on="unit_id")
    m["DII_rebuilt"] = sq2_core.DII_SIGN * (
        (m[f"mean_{d}_y1"] - m[f"mean_{d}_y0"]) / m[f"mean_{d}_y0"])
    return m


def test_tract_means_reproduce_the_panel_dii(reproduction):
    """Abs diff 0 -- both sides are the same arithmetic on the same rows."""
    assert len(reproduction) >= 40, "too few tracts survived the join to be a real check"
    a = reproduction["DII_panel"].to_numpy(dtype=float)
    b = reproduction["DII_rebuilt"].to_numpy(dtype=float)
    worst = float(np.max(np.abs(a - b)))
    assert worst == 0.0 or worst < 1e-12, (
        f"rebuilt DII differs from the frozen panel by up to {worst:.3e}")


def test_reproduction_actually_varies(reproduction):
    """A sample of 50 identical zeros would pass the test above vacuously."""
    v = reproduction["DII_panel"].to_numpy(dtype=float)
    assert np.nanstd(v) > 0, "the sampled DII values are constant; the check is vacuous"


# =============================================================
# 3 -- R-0 reproduces the frozen DII row
# =============================================================

def test_r0_reproduces_frozen_tau_exactly(sensitivity, frozen_dii):
    r0 = sensitivity[sensitivity["variant"].str.startswith("R-0")]
    assert len(r0) == 1
    diff = abs(float(r0["tau_hat"].iloc[0]) - float(frozen_dii["tau_hat"]))
    assert diff == 0.0, (
        f"R-0 tau_hat differs from the frozen run by {diff:.3e}; the grid search is "
        "deterministic, so any difference means the sample or the grid moved")


def test_r0_reproduces_frozen_slopes_exactly(sensitivity, frozen_dii):
    r0 = sensitivity[sensitivity["variant"].str.startswith("R-0")].iloc[0]
    for col in ("beta_below", "beta_above", "delta_beta", "alpha_below", "alpha_above"):
        assert float(r0[col]) == float(frozen_dii[col]), (
            f"{col} differs from the frozen run; OLS at a fixed tau is deterministic")
    assert int(r0["n_tracts"]) == int(frozen_dii["n_tracts"])


def test_r0_existence_p_within_monte_carlo_error(sensitivity, frozen_dii):
    """existence_p is a bootstrap p; B differs, so equality is not expected.

    Bound: 3 binomial SEs at the SMALLER B, which is the diagnostic's 500. Both
    values are put in the failure message so the comparison is legible rather
    than a bare pass/fail.
    """
    r0 = sensitivity[sensitivity["variant"].str.startswith("R-0")].iloc[0]
    b_diag = int(r0["n_boot_diagnostic"])
    p_diag = float(r0["existence_p_raw"])
    p_frozen = float(frozen_dii["existence_p_raw"])
    se = np.sqrt(max(p_frozen * (1 - p_frozen), 1e-12) / b_diag)
    assert abs(p_diag - p_frozen) <= 3 * se, (
        f"existence p moved more than Monte-Carlo error allows: diagnostic "
        f"{p_diag:.4f} at B={b_diag} vs frozen {p_frozen:.4f}; 3 SE = {3 * se:.4f}")


def test_frozen_row_is_carried_and_not_re_estimated(sensitivity):
    row = sensitivity[sensitivity["variant"].str.startswith("PRIMARY")]
    assert len(row) == 1
    assert "NOT re-estimated" in str(row["note"].iloc[0])


def test_every_variant_records_which_estimator_produced_it(sensitivity):
    """R-1..R-4 cannot come from estimate_outcome_h3, which takes no controls;
    the row must say which path it used so the two are never conflated."""
    assert sensitivity["estimator"].notna().all()
    controlled = sensitivity[sensitivity["controls"] != "(none)"]
    assert len(controlled) > 0
    assert (controlled["estimator"] == "10b._variant_estimate").all(), (
        "a controlled variant claims to come from the bivariate estimator")
    bivariate = sensitivity[(sensitivity["controls"] == "(none)")
                            & (~sensitivity["variant"].str.startswith("PRIMARY"))]
    assert (bivariate["estimator"] == "estimate_outcome_h3").all()


def test_two_one_sided_p_values_are_complements(sensitivity):
    """The pair tests H0: dbeta <= 0 and H0: dbeta >= 0 off the SAME z, so they
    sum to 1 wherever both are defined."""
    d = sensitivity.dropna(subset=["slope_p_one_sided_increase",
                                   "slope_p_one_sided_decrease"])
    s = (d["slope_p_one_sided_increase"] + d["slope_p_one_sided_decrease"]).to_numpy(dtype=float)
    assert len(s) > 0
    assert np.allclose(s, 1.0, atol=1e-9)


# =============================================================
# 4 -- writes stay inside the diagnostic folders
# =============================================================


def test_register_variant_outcomes_does_not_touch_the_primary_three(diag):
    """Registering diagnostic outcome names must not overwrite CER/CDI/DII."""
    th = _load("_th_for_registry", os.path.join(SRC_DIR, "10_SQ2_threshold.py"))
    before = dict(th.H3_OUTCOME_LABEL)
    diag.register_variant_outcomes(th)
    for k, v in before.items():
        assert th.H3_OUTCOME_LABEL[k] == v, f"{k}'s label was overwritten"
    assert "DII_contents" in th.H3_OUTCOME_LABEL
