"""
TEST_SQ2_DII_DIAGNOSTIC.PY — the DII diagnostic measures the primary DII
================================================================================
PURPOSE
-------
`scripts/sq2_dii_diagnostic.py` asks whether DII as measured could show a
threshold at all. It re-derives deductible quantities from raw policy rows and
re-runs the primary estimator on labelled variants, so its whole value rests on
one thing: that the DII it re-derives IS the DII the frozen run estimated. Four
ways that can fail, and this file holds all four:

  1. the USD schedule drifts from sq2_core.DEDUCTIBLE_USD — a second copy of the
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

RUN
---
  python -m pytest tests/test_sq2_dii_diagnostic.py -v
"""

from __future__ import annotations

import ast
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

DIAG_TABLES_REL = "output/tables/diagnostics/sq2_dii"
DIAG_FIGS_REL = "output/figures/diagnostics"
DIAG_TABLES = os.path.join(REPO_ROOT, "output", "tables", "diagnostics", "sq2_dii")
NFIP_PATH = os.path.join(REPO_ROOT, "data", "processed", "nfip_sfh_analysis.parquet")
FROZEN_SUMMARY = os.path.join(REPO_ROOT, "output", "tables", "sq2", "threshold_h3_summary.csv")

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
    return _load("_dii_diag_under_test",
                 os.path.join(REPO_ROOT, "scripts", "sq2_dii_diagnostic.py"))


@pytest.fixture(scope="module")
def sq2_core():
    import sq2_core
    return sq2_core


@pytest.fixture(scope="module")
def frozen_dii() -> pd.Series:
    if not os.path.exists(FROZEN_SUMMARY):
        pytest.skip("frozen threshold_h3_summary.csv absent")
    t = pd.read_csv(FROZEN_SUMMARY)
    return t[t["outcome"] == "DII"].iloc[0]


@pytest.fixture(scope="module")
def sensitivity() -> pd.DataFrame:
    p = os.path.join(DIAG_TABLES, "sq2_dii_sensitivity.csv")
    if not os.path.exists(p):
        pytest.skip("D8 artefact absent; run scripts/sq2_dii_diagnostic.py first")
    return pd.read_csv(p)


# =============================================================
# 1 -- the USD map is sq2_core's, not a copy
# =============================================================

def test_ded_case_renders_exactly_sq2_cores_schedule(diag, sq2_core):
    sql = diag._ded_case("buildingDeductibleCode", sq2_core.DEDUCTIBLE_USD)
    for code, usd in sq2_core.DEDUCTIBLE_USD.items():
        assert f"WHEN buildingDeductibleCode = '{code}' THEN {usd}" in sql, (
            f"code {code} is missing or priced differently from sq2_core")
    # no code the schedule does not define
    assert sql.count("WHEN ") == len(sq2_core.DEDUCTIBLE_USD)
    assert sql.rstrip().endswith("ELSE NULL END"), (
        "an unmapped code must yield NULL, never a fabricated dollar amount")


def test_diagnostic_defines_no_independent_usd_map(diag, sq2_core):
    """The source must not carry its own code->dollar dict."""
    src = open(os.path.join(REPO_ROOT, "scripts", "sq2_dii_diagnostic.py"),
               encoding="utf-8").read()
    # the two literal dollar constants it IS allowed to name are the empirical
    # floor and ceiling, which are sample facts and are asserted below
    for code in ("'0':", '"0":', "'A':", '"A":', "'F':", '"F":'):
        assert code not in src, (
            f"the diagnostic appears to define its own deductible map ({code}); "
            "it must take sq2_core.DEDUCTIBLE_USD")
    assert "sq2_core.DEDUCTIBLE_USD" in src


def test_empirical_floor_and_ceiling_are_codes_in_the_schedule(diag, sq2_core):
    usd = set(sq2_core.DEDUCTIBLE_USD.values())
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
    """Re-derive the combined deductible mean for a random 50 tracts, both years,
    straight from the policy rows, and pair it with the frozen regime panel's
    own DII for those tracts."""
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
    pool = panel[~panel["fips11"].astype(str).str.startswith("09")]
    rng = np.random.default_rng(SAMPLE_SEED)
    take = rng.choice(len(pool), size=min(N_TRACT_SAMPLE, len(pool)), replace=False)
    picked = pool.iloc[np.sort(take)][["fips11", ycol]].rename(columns={ycol: "DII_panel"})
    tracts = "', '".join(picked["fips11"].astype(str).tolist())

    diag_mod = _load("_dii_diag_for_repro",
                     os.path.join(REPO_ROOT, "scripts", "sq2_dii_diagnostic.py"))
    bcase = diag_mod._ded_case("buildingDeductibleCode", sq2_core.DEDUCTIBLE_USD)
    ccase = diag_mod._ded_case("contentsDeductibleCode", sq2_core.DEDUCTIBLE_USD)
    kcase = (f"{bcase} + CASE WHEN totalContentsInsuranceCoverage > 0 "
             f"THEN COALESCE({ccase}, 0) ELSE 0 END")

    con = duckdb.connect()
    try:
        out = {}
        for year, tag in ((2023, "y0"), (2024, "y1")):
            q = f"""
            SELECT lpad(split_part(CAST(censusTract AS VARCHAR), '.', 1), 11, '0') AS fips11,
                   AVG({kcase}) AS mean_k
            FROM read_parquet('{NFIP_PATH.replace("'", "''")}')
            WHERE {sq2_core.in_force_sql(year)}
            GROUP BY 1
            HAVING fips11 IN ('{tracts}')
            """
            out[tag] = con.execute(q).df().rename(columns={"mean_k": f"mean_k_{tag}"})
    finally:
        con.close()

    m = picked.merge(out["y0"], on="fips11").merge(out["y1"], on="fips11")
    m["DII_rebuilt"] = sq2_core.DII_SIGN * (
        (m["mean_k_y1"] - m["mean_k_y0"]) / m["mean_k_y0"])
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

def test_output_roots_are_the_diagnostic_folders():
    src = open(os.path.join(REPO_ROOT, "scripts", "sq2_dii_diagnostic.py"),
               encoding="utf-8").read()
    assert ('OUT_TABLES = os.path.join(BASE_DIR, "output", "tables", "diagnostics", "sq2_dii")'
            in src)
    assert 'OUT_FIGS = os.path.join(BASE_DIR, "output", "figures", "diagnostics")' in src


def test_every_artefact_written_is_under_the_diagnostic_folders():
    if not os.path.isdir(DIAG_TABLES):
        pytest.skip("diagnostic folder absent; run the script first")
    produced = sorted(os.listdir(DIAG_TABLES))
    assert produced, "the diagnostic folder is empty"
    for name in produced:
        assert name.endswith((".csv", ".parquet", ".json")), (
            f"unexpected artefact type in the diagnostic folder: {name}")
    fig = os.path.join(REPO_ROOT, "output", "figures", "diagnostics",
                       "sq2_dii_diagnostic.png")
    assert os.path.exists(fig), "the figure is not where the brief puts it"


def test_primary_sq2_stages_are_unmodified():
    """The diagnostic imports 10/10b and must not have edited them.

    ASSERTED ON THE DIAGNOSTIC, NOT ON GIT. The previous version ran
    `git status` over the stage files and required a clean result, which made
    this test fail the moment any OTHER commit legitimately touched them
    (1a, the Holm removal, did) — a false positive that says nothing about
    whether this script writes to src/ or to output/tables/sq2/.

    The permanent claim is that this script's write targets are its own
    diagnostic folders, which is what is checked here and above.
    """
    path = os.path.join(REPO_ROOT, "scripts", "sq2_dii_diagnostic.py")
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src)

    def _rooted_in_diag_dirs(node: ast.AST) -> bool:
        """True if *node* is os.path.join(OUT_TABLES|OUT_FIGS, ...)."""
        return (isinstance(node, ast.Call)
                and getattr(node.func, "attr", None) == "join"
                and bool(node.args)
                and isinstance(node.args[0], ast.Name)
                and node.args[0].id in ("OUT_TABLES", "OUT_FIGS"))

    # names bound to a path under the diagnostic folders
    safe: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and _rooted_in_diag_dirs(node.value):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    safe.add(t.id)
        # `return path` from make_figure: the function returns its own OUT_FIGS join
        if isinstance(node, ast.AnnAssign) and node.value is not None \
                and _rooted_in_diag_dirs(node.value) and isinstance(node.target, ast.Name):
            safe.add(node.target.id)

    offenders: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if getattr(node.func, "attr", None) not in ("to_csv", "to_parquet", "savefig"):
            continue
        if not node.args:
            offenders.append(f"line {node.lineno}: write with no path argument")
            continue
        target = node.args[0]
        ok = (_rooted_in_diag_dirs(target)
              or (isinstance(target, ast.Name) and target.id in safe))
        if not ok:
            offenders.append(f"line {node.lineno}: {ast.dump(target)[:60]}")
    assert not offenders, (
        "every write target must be built from OUT_TABLES or OUT_FIGS; "
        f"these are not: {offenders}")

    # and the only path this script builds under output/tables/sq2 is the READ
    # of the frozen summary it compares against
    assert "threshold_h3_summary.csv" in src, (
        "the diagnostic no longer reads the frozen summary it compares against")
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and getattr(node.func, "attr", None) == "join"
                and any(isinstance(a, ast.Constant) and a.value == "sq2" for a in node.args)):
            seg = [a.value for a in node.args if isinstance(a, ast.Constant)]
            assert "threshold_h3_summary.csv" in seg, (
                f"line {node.lineno}: builds a path under output/tables/sq2 that is "
                f"not the frozen-summary read: {seg}")


def test_register_variant_outcomes_does_not_touch_the_primary_three(diag):
    """Registering diagnostic outcome names must not overwrite CER/CDI/DII."""
    th = _load("_th_for_registry", os.path.join(SRC_DIR, "10_SQ2_threshold.py"))
    before = dict(th.H3_OUTCOME_LABEL)
    diag.register_variant_outcomes(th)
    for k, v in before.items():
        assert th.H3_OUTCOME_LABEL[k] == v, f"{k}'s label was overwritten"
    assert "DII_contents" in th.H3_OUTCOME_LABEL
