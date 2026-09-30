"""
11_SQ3_EQUITY.PY - SQ3: the distribution of observed NFIP protection
============================================================================
How is observed NFIP protection distributed and changing across socioeconomic
and racial-ethnic lines, and to what extent do tract-level affordability
measures obscure within-tract burden?

Rebuilt 2026-09-28 from the standard-model specification the author fixed on
2026-09-27: one statsmodels call per outcome type, cluster-robust on county,
the same six diagnostics for every model, and no estimator of this project's
own. The previous SQ3 tree (11, 11b-11e, 13b and seven sq3_* cores, ~10,400
lines) was removed in the commit before this one.

HYPOTHESES AND MODELS
---------------------
    H4  2024 levels against the poverty rate
        H4a  any observed policy            GLM Binomial (logit)     owner units
        H4b  mean coverage per policy       GLM Gamma (log link)     observed
        H4c  contents coverage share        GLM Binomial on a share  observed
                                            = fractional logit
                                            (Papke & Wooldridge 1996)
        H4d  mean building deductible       GLM Gamma (log link)     observed
        H4e  community premium relief       NOT ESTIMATED HERE (see below)
    H5  2023->2024 changes against the poverty rate, positive = adverse
        H5a  CER   share of the 2023 base lost               OLS
        H5b  CDI   decline in mean coverage per policy       OLS
        H5c  CTU   decline in the contents coverage share    OLS
        H5d  DII   change in the mean building deductible    OLS
    H6  2024 levels against racial and ethnic composition: the same four
        outcomes as H4a-d on four shares (Black NH, Hispanic, Asian NH,
        other; White NH omitted), each a JOINT Wald test of the four.
    H7  the tract-median affordability rule against the household brackets:
        households are counted as burdened by the FIAR of their own income
        bracket and compared, household by household, with the tract rule.

Every regression uses cov_type="cluster" on the five-digit county FIPS.
H4b-d and H6b-d are conditional on policies being observed; H4a says poverty
predicts that selection, so the estimand is conditional by construction and
the chapter must say so.

SAMPLES (CL-4.5, 2026-09-30). SAMPLE_NAME holds the wording every reader uses.
  owner_units  H4a, H6a: every tract of acs_analysis_2024 with owner-occupied
               housing units (owner_occupied = B25003_002E > 0). The outcome
               has_policy is 1 when at least one in-force policy carries the
               tract's code at the 31 December 2024 snapshot, counted by
               sq2_core.aggregate_outcome_year_ct_harmonised (n_policies =
               COUNT(*), through 07_acs_nfip_match.in_force_predicate), the count
               11b_SQ3_coverage_gaps uses. The FIAR set plays no part in it.
               Until CL-4.5 has_policy also required FIAR-2024 membership, so
               tracts with 1-9 policies were coded as holding none.
  observed     H4b-d, H6b-d: at least 10 in-force policies in 2023 or 2024 (the
               FIAR-2024 set: 07's minimum-policies threshold with cross-year
               retention), with a row in acs_analysis_2024 and at least one
               2024 policy in dyn_panel_tract (in_fiar_sample, 24,850 tracts).
               The 633 other FIAR-2024 tracts are in neither ACS 2024 file
               (analysis or race); 239 are in Texas and 201 in Florida, and their
               FIAR_median distribution matches the rest (median 0.0106 vs
               0.0102; measured 2026-09-28 with C:/cl1_runs/check_633.py,
               read-only). They are dropped for missing covariates, not for the
               outcome.
  cer, cdidii  H5a, H5b-d: the in_cer_sample / in_cdidii_sample flags of
               dyn_panel_unit (C20, below): one row per tract UNIT.

C20 - TREATMENT A (merged tract units, 2026-09-30). The four CHANGE models
H5a-d are fitted on 07b_tract_units.py's UNITS, not on tracts: a retired 2010
tract code carrying policies is merged with its 2020 successors, because FEMA's
re-geocoding between the snapshots otherwise reads as exit at the old code and
gain at the new ones. build_unit_table reads the unit sums and sample flags of
data/processed/dyn_panel_unit.parquet (10_SQ2_indicators) and the unit
covariates of data/processed/unit_panel_2023_2024.parquet (07b): poverty from the
summed ACS 2024 counts (below_poverty / poverty_total), log_owner_occ from the
summed owner-occupied units, flood_eal from the summed FLOOD_EALT, State and
county of the unit's largest 2020 member. The LEVEL models H4 and H6 are
untouched and stay on the tract table.
A tract whose policies still carry a retired 2010 code reads as holding none
under has_policy; those rescue successors (11b.rescue_successors) stay in H4a
and H6a, and their number is recorded in the manifest.

H4e is not estimated in this stage. The CRS class is a policy-level field of
nfip_sfh_analysis.parquet, and aggregating it to tracts needs the in-force
predicate of 07_acs_nfip_match.py. A second implementation of that predicate
here would be a second definition of the counting unit, which D-CU
(docs/decisions_sq1.md) forbids. It belongs in 07 or in a stage that loads 07.

CONTROL SET (CL-3.13, 2026-09-29)
---------------------------------
Every model conditions on D1's B1 set: log_owner_occ = log1p(owner_occupied,
B25003_002E) and flood_eal = log1p(FLOOD_EALT), FLOOD_EALT = CFLD_EALT +
IFLD_EALT from 08's data/processed/nri_flood_index_tract.parquet (Connecticut
tract codes renamed through core_geo before the join), plus State fixed effects
(one dummy per State, the first dropped); standard errors stay cluster-robust on
county. For H4a-d this restores the recorded specification (D1 B1;
preregistration_sq4.md A5, A8-A10; decisions_sq4.md:825-826, 1135, 1338). For
H5a-d and H6a-d the controls are new in CL-3.13, an author decision of
2026-09-29, not preregistered. R1 (decisions_sq4.md:209-211) concerns the old
H6 premium mechanism block and applies to no current model. The 2026-09-28
rebuild ran without controls; the register entry records its bivariate numbers
as superseded. Analysis tracts without an NRI row drop from every fit; their
number is printed and recorded in the manifest as n_no_nri_eal. The coefficient
table reports const, the focal regressors and the two controls; the State
dummies appear as one STATE_FE row, the joint Wald test of all of them. The H4
and H5 model curves are the average prediction over each model's fitted
sample, with poverty set to each value and every tract keeping its own
controls and State.

POVERTY FORM, H4 (CL-3.14)
--------------------------
H4a-d are fitted in three poverty forms with the same controls, family and
sample: linear (poverty; the preregistered form, preregistration_sq4.md A5,
A8-A10, and the primary), log (log(poverty_pct + 1), poverty in percent) and
quadratic (poverty + poverty^2). All three are in sq3_coefficients.csv under
the column spec (H5-H7 rows carry linear); each H4 row of sq3_diagnostics.csv
carries aic_ and deviance_ of the three and best_spec_by_aic. The six
diagnostics are those of the linear primary. The H4 figure shows the log form
only (author decision 2026-09-29).

DIAGNOSTICS, the same six per model
-----------------------------------
    fit             R2 (OLS) or deviance and Pearson dispersion (GLM)
    concentration   share of the squared residuals in the largest 1/10/100
    influence       Cook's D, maximum and count above 4/n, from a plain refit
                    (influence is a property of the design, not of the
                    standard errors)
    link / form     Pregibon link test (GLM) or RESET on fitted^2, fitted^3
    collinearity    VIF, where there is more than one regressor
    calibration     observed against predicted by decile of the fitted value
plus a four-panel figure per model.

LAYERING
--------
Imports core_io and core_geo (the Connecticut tract rename for the flood-risk
join). No sq1_core. Inside main() only (policy_counts_2024 and the rescue
successor count): sq2_core, for the one 2024 policy count 11b also uses, and
11b_SQ3_coverage_gaps through core_io.load_sibling, for rescue_successors.

IMPORT CONTRACT
---------------
Importing this module reads no file, prints nothing and writes nothing. The
pipeline runs from main(), behind the __main__ guard; sq2_core (which loads 07
when imported) and 11b are imported inside functions called from main().
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from collections.abc import Sequence

import numpy as np
import pandas as pd

import core_geo
import core_io
import labels as GL

SCRIPT = "11_SQ3_equity.py"
ANALYSIS_NAME = "SQ3 equity: H4-H7 with standard models"
BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The repo root on sys.path, as every other stage has it: run_years() reads
# config lazily, and `python src	_SQ3_equity.py` puts only src/ on the path.
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)
# F-23 (PASS-1): the data/output root. Identical to BASE_DIR on the primary pass;
# pairs/<pair> under a pass, where this stage's tables, figures, log and the
# change-model inputs live. The level inputs are the primary tree's (BASE_DIR).
RUN_ROOT: str = core_io.run_root()

# --- inputs -----------------------------------------------------------------
IN_ACS = os.path.join("data", "processed", "acs_analysis_2024.parquet")
IN_RACE = os.path.join("data", "processed", "acs_race_2024.parquet")
IN_DYN = os.path.join("data", "processed", "dyn_panel_tract.parquet")
# C20: the change side. dyn_panel_unit is 10_SQ2_indicators' unit panel; the unit
# covariates come from 07b's unit panel of the run's pair (unit_panel_relpath).
IN_DYN_UNIT = os.path.join("data", "processed", "dyn_panel_unit.parquet")


def run_years() -> tuple[int, ...]:
    """PASS-1: the run's pair - (2023, 2024) on the primary pass, (2024, 2025)
    in the pass. A function, not a constant: resolving the years reads config,
    which a clean-interpreter import of this module must not need."""
    return tuple(sorted(core_io.run_context().years))


def unit_panel_relpath() -> str:
    """07b's unit panel of the run's pair (07b UNIT_PANEL_TMPL)."""
    y = run_years()
    return os.path.join("data", "processed", f"unit_panel_{y[0]}_{y[-1]}.parquet")


#: ACS 2024 in every run (R4): y1 of the primary pair, y0 of the 2024->2025 pass.
UNIT_ACS_YEAR: int = 2024
#: The samples fitted on the unit table (the change models H5a-d).
UNIT_SAMPLES: tuple[str, ...] = ("cer", "cdidii")
IN_FIAR24 = os.path.join("data", "processed", "fiar_tract_B19013_2024.parquet")
IN_NRI = os.path.join("data", "processed", "nri_flood_index_tract.parquet")
# The policy table 03 writes, for the 2024 presence count (policy_counts_2024).
IN_NFIP = os.path.join("data", "processed", "nfip_sfh_analysis.parquet")
POLICY_YEAR: int = 2024
# The two Census files 07 reads, for the Connecticut rename of the NRI codes.
IN_CROSSWALK = os.path.join("data", "raw", "tab20_tract20_tract10_natl.txt")
IN_CT_REL = os.path.join("data", "raw", core_geo.CT_RELATIONSHIP_FILENAME)

# --- outputs ----------------------------------------------------------------
OUT_TABLES = os.path.join("output", "tables", "sq3", "primary")
OUT_FIGURES = os.path.join("output", "figures", "sq3")
OUT_LOG = os.path.join("output", "logs", "11_SQ3_equity.log")
OUT_COEF = "sq3_coefficients.csv"
OUT_DIAG = "sq3_diagnostics.csv"
OUT_H7 = "sq3_h7_misclassification.csv"
OUT_SAMPLE = "sq3_sample.csv"
OUT_MANIFEST = "sq3_manifest.json"

RACE_SHARES: tuple[str, ...] = ("black_nh_share", "hispanic_share",
                                "asian_nh_share", "other_share")
#: Shown wherever shares are shown, never modelled (the H6 reference group).
DISPLAY_ONLY_SHARES: tuple[str, ...] = ("white_nh_share",)
BURDEN_GRID: tuple[float, ...] = (0.01, 0.02, 0.03, 0.05, 0.10)
BRACKETS: tuple[str, ...] = (
    "lt10k", "10k_15k", "15k_20k", "20k_25k", "25k_30k", "30k_35k",
    "35k_40k", "40k_45k", "45k_50k", "50k_60k", "60k_75k", "75k_100k",
    "100k_125k", "125k_150k", "150k_200k", "200k_plus")

# (hypothesis, label, outcome column, regressors, family, sample)
# D1's B1 control set (docs/decisions_sq4.md:825-826): the two controls and
# State fixed effects on FE_COL. See CONTROL SET in the docstring.
CONTROLS: tuple[str, ...] = ("log_owner_occ", "flood_eal")
FE_COL: str = "state_fips"

# H4's poverty forms: spec -> (design columns, their values at poverty rate p).
# linear is the preregistered primary; the order is the drawing order.
POVERTY_SPECS: dict[str, tuple[tuple[str, ...], object]] = {
    "linear": (("poverty",), lambda p: [p]),
    "log": (("log_poverty_pct1",), lambda p: [np.log(100.0 * p + 1.0)]),
    "quadratic": (("poverty", "poverty_sq"), lambda p: [p, p ** 2]),
}

# sample -> the words for it, for every table, footnote and console line (11c
# reads this too). See SAMPLES in the docstring.
SAMPLE_NAME: dict[str, str] = {
    "owner_units": "ACS tracts with owner-occupied units",
    "observed": ("tracts with at least 10 in-force policies in 2023 or 2024 "
                 "(the FIAR-2024 set)"),
    "cer": f"{GL.abbr('CER')} sample of {GL.label('tract_unit_plural', False)}",
    "cdidii": (f"{GL.abbr('CDI')}/{GL.abbr('DII')} sample of "
               f"{GL.label('tract_unit_plural', False)}"),
}

# family: 'binomial' | 'gamma' | 'fractional' | 'ols'
# sample: 'owner_units' | 'observed' | 'cer' | 'cdidii'
# controls: True = CONTROLS plus State fixed effects
MODELS: tuple[tuple[str, str, str, tuple[str, ...], str, str, bool], ...] = (
    ("H4a", GL.label("presence", False),            "has_policy",        ("poverty",), "binomial",   "owner_units", True),
    ("H4b", GL.label("coverage", False),            "mean_cov_y1",       ("poverty",), "gamma",      "observed", True),
    ("H4c", GL.label("contents", False),            "share_contents_y1", ("poverty",), "fractional", "observed", True),
    ("H4d", GL.label("deductible_building", False), "mean_dedb_y1",      ("poverty",), "gamma",      "observed", True),
    ("H5a", GL.label("CER", False),                 "CER",               ("poverty",), "ols",        "cer",      True),
    ("H5b", GL.label("CDI", False),                 "CDI",               ("poverty",), "ols",        "cdidii",   True),
    ("H5c", GL.label("CTU", False),                 "CTU",               ("poverty",), "ols",        "cdidii",   True),
    ("H5d", GL.label("DII_building", False),        "DII_building",      ("poverty",), "ols",        "cdidii",   True),
    ("H6a", GL.label("presence", False),            "has_policy",        RACE_SHARES,  "binomial",   "owner_units", True),
    ("H6b", GL.label("coverage", False),            "mean_cov_y1",       RACE_SHARES,  "gamma",      "observed", True),
    ("H6c", GL.label("contents", False),            "share_contents_y1", RACE_SHARES,  "fractional", "observed", True),
    ("H6d", GL.label("deductible_building", False), "mean_dedb_y1",      RACE_SHARES,  "gamma",      "observed", True),
)

#: PASS-1 (R4): a pass fits the change models only. The SQ3 levels (H4, H6)
#: and H7 stay the primary run's 2024; the pass's manifest says so.
PASS_MODELS = tuple(m for m in MODELS if m[5] in UNIT_SAMPLES)
PASS_SKIPPED_NOTE = ("H4, H6 and H7 skipped (PASS-1 R4): the SQ3 levels stay the "
                     "primary run's 2024; a pass fits the change models H5a-d only")

ALLOW_DIRTY: bool = False
FORCE_STALE: bool = False
DYN_PRODUCER = "10_SQ2_indicators.py"


# =============================================================
# PURE FUNCTIONS - no file I/O, testable on small frames
# =============================================================

def safe_div(a, b) -> np.ndarray:
    """Elementwise a/b with NaN where b is not a positive finite number."""
    a = pd.to_numeric(pd.Series(a), errors="coerce").to_numpy(dtype=float)
    b = pd.to_numeric(pd.Series(b), errors="coerce").to_numpy(dtype=float)
    ok = np.isfinite(b) & (b > 0)
    out = np.full(len(a), np.nan)
    out[ok] = a[ok] / b[ok]
    return out


def county_key(state_fips, county_fips) -> pd.Series:
    """Five-digit county FIPS. acs_analysis carries the 3-digit code within
    the state, so county 001 in Florida and county 001 in Texas would
    otherwise be one cluster."""
    return (pd.Series(state_fips).astype(str).str.zfill(2)
            + pd.Series(county_fips).astype(str).str.zfill(3))


def build_tract_table(acs: pd.DataFrame, race: pd.DataFrame,
                      dyn: pd.DataFrame, analysis_fips: Sequence[str],
                      policy_counts: pd.DataFrame) -> pd.DataFrame:
    """One row per ACS tract with poverty, composition, the 2023/2024 panel
    sums and the sample flags.

    *policy_counts* (fips11, n_policies; policy_counts_2024) decides
    has_policy: at least one in-force 2024 policy, whatever the FIAR set.
    *analysis_fips*, the 2024 FIAR tract set, decides in_fiar_sample, the
    H4b-d / H6b-d sample. dyn_panel_tract is wider than that and only supplies
    columns, never the sample.
    """
    a = acs[["fips11", "state_fips", "county_fips", "poverty_total",
             "below_poverty"]].copy()
    a["fips11"] = a["fips11"].astype(str)
    a["poverty"] = safe_div(a["below_poverty"], a["poverty_total"])
    a["county"] = county_key(a["state_fips"], a["county_fips"])

    # white_nh_share is drawn in the share panels (the reference group of the H6
    # models, never a regressor); it is carried only when the race file has it.
    r = race[["fips11", *RACE_SHARES,
              *[c for c in DISPLAY_ONLY_SHARES if c in race.columns]]].copy()
    r["fips11"] = r["fips11"].astype(str)

    d = dyn.copy()
    d["fips11"] = d["fips11_2020"].astype(str)
    keep = ["fips11", "n_policies_y0", "n_policies_y1", "cov_sum_y0",
            "cov_sum_y1", "ded_b_sum_y0", "ded_b_sum_y1", "n_ded_b_y0",
            "n_ded_b_y1", "share_contents_y0", "share_contents_y1",
            "in_cer_sample", "in_cdidii_sample"]
    d = d[[c for c in keep if c in d.columns]].drop_duplicates("fips11")

    t = a.merge(r, on="fips11", how="left").merge(d, on="fips11", how="left")
    universe = set(str(f) for f in analysis_fips)
    t["in_analysis"] = t["fips11"].isin(universe).astype(int)
    t["in_fiar_sample"] = ((t["in_analysis"] == 1)
                           & (t["n_policies_y1"].fillna(0) > 0))
    n24 = (policy_counts.assign(fips11=policy_counts["fips11"].astype(str))
           .set_index("fips11")["n_policies"])
    t["has_policy"] = (t["fips11"].map(n24).fillna(0) >= 1).astype(int)
    for flag in ("in_cer_sample", "in_cdidii_sample"):
        t[flag] = t[flag].fillna(False).astype(bool) if flag in t else False
    return t


def add_outcomes(t: pd.DataFrame) -> pd.DataFrame:
    """Level outcomes for 2024 and the four change margins, each oriented so
    that positive = adverse. Transparent recomputations from the panel sums."""
    t = t.copy()
    t["mean_cov_y1"] = safe_div(t["cov_sum_y1"], t["n_policies_y1"])
    t["mean_cov_y0"] = safe_div(t["cov_sum_y0"], t["n_policies_y0"])
    t["mean_dedb_y1"] = safe_div(t["ded_b_sum_y1"], t["n_ded_b_y1"])
    t["mean_dedb_y0"] = safe_div(t["ded_b_sum_y0"], t["n_ded_b_y0"])
    t["CER"] = safe_div(t["n_policies_y0"] - t["n_policies_y1"],
                        t["n_policies_y0"])
    t["CDI"] = safe_div(t["mean_cov_y0"] - t["mean_cov_y1"], t["mean_cov_y0"])
    t["CTU"] = (pd.to_numeric(t["share_contents_y0"], errors="coerce")
                - pd.to_numeric(t["share_contents_y1"], errors="coerce"))
    t["DII_building"] = safe_div(t["mean_dedb_y1"] - t["mean_dedb_y0"],
                                 t["mean_dedb_y0"])
    return t


def add_controls(t: pd.DataFrame, acs: pd.DataFrame, nri: pd.DataFrame,
                 crosswalk: str, ct_relationship: str) -> tuple[pd.DataFrame, dict]:
    """D1's B1 controls onto the tract table: log_owner_occ from ACS
    B25003_002E and flood_eal from 08's tract flood index, whose Connecticut
    codes are renamed first (the join 11b_SQ3_coverage_gaps.py makes)."""
    o = acs[["fips11", "owner_occupied"]].copy()
    o["fips11"] = o["fips11"].astype(str)
    e = nri[["fips11", "FLOOD_EALT"]].copy()
    e["fips11"], report = core_geo.harmonize_ct_tracts(
        e["fips11"].astype(str), crosswalk, ct_relationship)
    t = t.merge(o, on="fips11", how="left").merge(e, on="fips11", how="left")
    t["log_owner_occ"] = np.log1p(t["owner_occupied"])
    t["flood_eal"] = np.log1p(t["FLOOD_EALT"])
    return t, report


def add_poverty_forms(t: pd.DataFrame) -> pd.DataFrame:
    """The two extra poverty columns H4 is also fitted on."""
    t = t.copy()
    t["log_poverty_pct1"] = np.log(100.0 * t["poverty"] + 1.0)
    t["poverty_sq"] = t["poverty"] ** 2
    return t


def build_unit_table(dyn_unit: pd.DataFrame, unit_panel: pd.DataFrame) -> pd.DataFrame:
    """C20: one row per tract unit for the change models H5a-d.

    *dyn_unit* (dyn_panel_unit) supplies the pooled sums of both snapshots and the
    in_cer_sample / in_cdidii_sample flags; *unit_panel* (07b) supplies the
    covariates as sums of counts over the unit's 2020 member tracts (ACS
    UNIT_ACS_YEAR) and the unit's State and county. Rates are recomputed from the
    sums. The outcome formulas and control transforms are this file's own
    (add_outcomes, the log1p of add_controls, add_poverty_forms)."""
    keep = ["unit_id", "n_policies_y0", "n_policies_y1", "cov_sum_y0", "cov_sum_y1",
            "ded_b_sum_y0", "ded_b_sum_y1", "n_ded_b_y0", "n_ded_b_y1",
            "share_contents_y0", "share_contents_y1", "in_cer_sample", "in_cdidii_sample"]
    d = dyn_unit[keep].copy()
    d["unit_id"] = d["unit_id"].astype(str)
    y = UNIT_ACS_YEAR
    u = unit_panel[["unit_id", "is_merged", "n_tracts_2020", "state_fips", "county",
                    f"below_poverty_acs{y}", f"poverty_total_acs{y}",
                    f"owner_occupied_acs{y}", "FLOOD_EALT"]].copy()
    u["unit_id"] = u["unit_id"].astype(str)
    t = d.merge(u, on="unit_id", how="left", validate="one_to_one")
    t["poverty"] = safe_div(t[f"below_poverty_acs{y}"], t[f"poverty_total_acs{y}"])
    t["owner_occupied"] = t[f"owner_occupied_acs{y}"]
    t["county"] = t["county"].astype(str)
    t["state_fips"] = t["state_fips"].astype(str)
    t["is_merged"] = t["is_merged"].fillna(False).astype(bool)
    for flag in ("in_cer_sample", "in_cdidii_sample"):
        t[flag] = t[flag].fillna(False).astype(bool)
    t = add_outcomes(t)
    t["log_owner_occ"] = np.log1p(t["owner_occupied"])
    t["flood_eal"] = np.log1p(t["FLOOD_EALT"])
    return add_poverty_forms(t)


def load_unit_table(base_dir: str) -> pd.DataFrame:
    """build_unit_table on IN_DYN_UNIT and the run's unit panel."""
    return build_unit_table(pd.read_parquet(os.path.join(base_dir, IN_DYN_UNIT)),
                            pd.read_parquet(os.path.join(base_dir, unit_panel_relpath())))


def units_note(frame: pd.DataFrame) -> str:
    """'n units (of which k merged)' for a change-model sample."""
    return (f"n = {len(frame):,} {GL.label('tract_unit_plural', False)} (of which "
            f"{int(frame['is_merged'].sum()):,} merged)")


def select_sample(t: pd.DataFrame, sample: str) -> pd.DataFrame:
    if sample == "owner_units":
        return t[t["owner_occupied"] > 0]
    if sample == "observed":
        return t[t["in_fiar_sample"]]
    if sample == "cer":
        return t[t["in_cer_sample"]]
    if sample == "cdidii":
        return t[t["in_cdidii_sample"]]
    raise ValueError(sample)


def h7_misclassification(fiar24: pd.DataFrame,
                         grid: Sequence[float] = BURDEN_GRID) -> pd.DataFrame:
    """The tract-median rule against the household brackets, one row per
    burden threshold.

    A tract is burdened when FIAR_median exceeds the threshold; a household
    when the FIAR of its own income bracket does. Weights are the sixteen
    bracket counts. 'missed' is H7a (burdened households in tracts the rule
    does not flag), 'wrongly_flagged' is H7b.
    """
    hh = fiar24[[f"hh_{b}" for b in BRACKETS]].to_numpy(dtype=float)
    fh = fiar24[[f"FIAR_hh_{b}" for b in BRACKETS]].to_numpy(dtype=float)
    fm = pd.to_numeric(fiar24["FIAR_median"], errors="coerce").to_numpy(dtype=float)
    ok = np.isfinite(fm) & np.isfinite(hh).all(axis=1)
    hh, fh, fm = hh[ok], fh[ok], fm[ok]
    total = float(np.nansum(hh))
    rows = []
    for thr in grid:
        tract_b = fm > thr
        hh_b = np.where(np.isfinite(fh), fh > thr, False)
        w_tract = float(np.nansum(hh[tract_b]))
        w_hh = float(np.nansum(np.where(hh_b, hh, 0.0)))
        fn = float(np.nansum(np.where(hh_b & ~tract_b[:, None], hh, 0.0)))
        fp = float(np.nansum(np.where(~hh_b & tract_b[:, None], hh, 0.0)))
        rows.append({
            "threshold": thr,
            "n_tracts": int(ok.sum()),
            "households_total": total,
            "hh_burdened_tract_rule": w_tract,
            "hh_burdened_household_rule": w_hh,
            "hh_missed_H7a": fn,
            "hh_wrongly_flagged_H7b": fp,
            "hh_net_difference": w_tract - w_hh,
            "share_tract_rule": w_tract / total if total else np.nan,
            "share_household_rule": w_hh / total if total else np.nan,
            "share_missed_H7a": fn / total if total else np.nan,
            "share_wrongly_flagged_H7b": fp / total if total else np.nan,
            "share_net_difference": (w_tract - w_hh) / total if total else np.nan,
        })
    return pd.DataFrame(rows)


# =============================================================
# ESTIMATION AND DIAGNOSTICS
# =============================================================

def _family(name: str):
    import statsmodels.api as sm
    if name == "gamma":
        return sm.families.Gamma(sm.families.links.Log())
    return sm.families.Binomial()


def design(d: pd.DataFrame, xcols: Sequence[str], controls: Sequence[str] = (),
           fe_col: str | None = None) -> tuple[np.ndarray, list[str]]:
    """The design matrix and its column names: const, the focal regressors,
    the controls, then one dummy per value of *fe_col* with the first dropped."""
    import statsmodels.api as sm
    Xdf = d[[*xcols, *controls]].astype(float)
    if fe_col is not None:
        fe = pd.get_dummies(d[fe_col].astype(str), prefix="fe", drop_first=True,
                            dtype=float)
        Xdf = pd.concat([Xdf, fe], axis=1)
    X = sm.add_constant(Xdf.to_numpy(dtype=float), has_constant="add")
    return X, ["const", *Xdf.columns]


def fit_model(frame: pd.DataFrame, ycol: str, xcols: Sequence[str],
              family: str, controls: Sequence[str] = (),
              fe_col: str | None = None):
    """One statsmodels fit, cluster-robust on county, on the focal regressors,
    the *controls* and fixed effects on *fe_col*. Returns (results, design
    frame, groups) or None with a reason string."""
    import statsmodels.api as sm
    cols = ["county", ycol, *xcols, *controls, *([fe_col] if fe_col else [])]
    d = frame[cols].replace([np.inf, -np.inf], np.nan).dropna()
    if len(d) < 100:
        return None, f"only {len(d)} usable rows"
    y = d[ycol].to_numpy(dtype=float)
    X, _ = design(d, xcols, controls, fe_col)
    g = pd.factorize(d["county"])[0]
    if family == "fractional" and (y.min() < 0 or y.max() > 1):
        return None, "outcome outside [0, 1]"
    if family == "gamma" and y.min() <= 0:
        return None, f"{int((y <= 0).sum())} non-positive outcome value(s)"
    kw = {"cov_type": "cluster", "cov_kwds": {"groups": g}}
    if family == "ols":
        res = sm.OLS(y, X).fit(**kw)
    else:
        res = sm.GLM(y, X, family=_family(family)).fit(**kw)
    return (res, d, g), None


FAMILY_LABEL = {
    "ols": "OLS",
    "binomial": "GLM Binomial (logit)",
    "fractional": "fractional logit (Papke-Wooldridge)",
    "gamma": "GLM Gamma (log link)",
}


def coefficient_rows(hyp: str, label: str, ycol: str, xcols: Sequence[str],
                     family: str, res, n: int, n_counties: int,
                     controls: Sequence[str] = (),
                     spec: str = "linear") -> list[dict]:
    """One row per regressor (const, focal, controls), a JOINT Wald row over
    the focal regressors when there is more than one, and a STATE_FE row, the
    joint Wald test of every fixed-effect dummy, when the fit has any."""
    names = ["const", *xcols, *controls]
    rows = []
    for j, nm in enumerate(names):
        rows.append({
            "hypothesis": hyp, "spec": spec, "outcome": ycol, "outcome_label": label,
            "model": FAMILY_LABEL[family], "term": nm,
            "coef": float(res.params[j]), "se": float(res.bse[j]),
            "z": float(res.params[j] / res.bse[j]) if res.bse[j] else np.nan,
            "p_two_sided": float(res.pvalues[j]),
            "n": n, "n_counties": n_counties,
        })
    if len(xcols) > 1:
        k = len(res.params)
        R = np.zeros((len(xcols), k))
        for i in range(len(xcols)):
            R[i, i + 1] = 1.0
        w = res.wald_test(R, scalar=True)
        rows.append({
            "hypothesis": hyp, "spec": spec, "outcome": ycol, "outcome_label": label,
            "model": FAMILY_LABEL[family], "term": "JOINT",
            "coef": np.nan, "se": np.nan, "z": float(w.statistic),
            "p_two_sided": float(w.pvalue), "n": n, "n_counties": n_counties,
        })
    k = len(res.params)
    first_fe = 1 + len(xcols) + len(controls)
    if k > first_fe:
        R = np.zeros((k - first_fe, k))
        for i in range(k - first_fe):
            R[i, first_fe + i] = 1.0
        w = res.wald_test(R, scalar=True)
        rows.append({
            "hypothesis": hyp, "spec": spec, "outcome": ycol, "outcome_label": label,
            "model": FAMILY_LABEL[family], "term": "STATE_FE",
            "coef": np.nan, "se": np.nan, "z": float(w.statistic),
            "p_two_sided": float(w.pvalue), "n": n, "n_counties": n_counties,
        })
    return rows


def diagnostics(res, d: pd.DataFrame, ycol: str, xcols: Sequence[str],
                family: str, g: np.ndarray, controls: Sequence[str] = (),
                fe_col: str | None = None) -> tuple[dict, dict]:
    """The six checks, on the full design the model was fitted on. VIF covers
    the focal regressors and the controls, not the fixed-effect dummies.
    Returns (numbers, arrays-for-the-figure)."""
    import statsmodels.api as sm
    y = d[ycol].to_numpy(dtype=float)
    X, _ = design(d, xcols, controls, fe_col)
    n = len(y)
    out: dict[str, object] = {}
    fitted = np.asarray(res.fittedvalues, dtype=float)

    if family == "ols":
        resid = np.asarray(res.resid, dtype=float)
        out["r2"] = float(res.rsquared)
        out["dispersion"] = np.nan
        out["deviance"] = np.nan
    else:
        resid = np.asarray(res.resid_deviance, dtype=float)
        out["r2"] = np.nan
        out["deviance"] = float(res.deviance)
        out["dispersion"] = float(res.pearson_chi2) / float(res.df_resid)

    sq = resid ** 2
    tot = float(np.nansum(sq))
    o = np.argsort(-sq)
    for k in (1, 10, 100):
        out[f"resid_share_top{k}"] = (float(np.nansum(sq[o[:k]])) / tot
                                      if tot > 0 else np.nan)

    cook = None
    try:
        plain = (sm.OLS(y, X).fit() if family == "ols"
                 else sm.GLM(y, X, family=_family(family)).fit())
        cook = np.asarray(plain.get_influence().cooks_distance[0], dtype=float)
        out["cooks_max"] = float(np.nanmax(cook))
        out["cooks_n_above_4n"] = int(np.nansum(cook > 4.0 / n))
    except Exception:  # noqa: BLE001
        out["cooks_max"] = np.nan
        out["cooks_n_above_4n"] = np.nan

    try:
        if family == "ols":
            Z = np.column_stack([X, fitted ** 2, fitted ** 3])
            aux = sm.OLS(y, Z).fit(cov_type="cluster", cov_kwds={"groups": g})
            k = X.shape[1]
            R = np.zeros((2, Z.shape[1]))
            R[0, k] = 1.0
            R[1, k + 1] = 1.0
            w = aux.wald_test(R, scalar=True)
            out["form_test"] = "RESET"
            out["form_stat"] = float(w.statistic)
            out["form_p"] = float(w.pvalue)
        else:
            eta = np.asarray(res.predict(which="linear"), dtype=float)
            Z = sm.add_constant(np.column_stack([eta, eta ** 2]))
            aux = sm.GLM(y, Z, family=_family(family)).fit()
            out["form_test"] = "Pregibon link"
            out["form_stat"] = float(aux.params[2])
            out["form_p"] = float(aux.pvalues[2])
    except Exception:  # noqa: BLE001
        out["form_test"], out["form_stat"], out["form_p"] = "n/a", np.nan, np.nan

    out["vif_max"] = np.nan
    n_reg = len(xcols) + len(controls)
    if n_reg > 1:
        try:
            from statsmodels.stats.outliers_influence import (
                variance_inflation_factor as vif)
            out["vif_max"] = float(max(vif(X, j + 1)
                                       for j in range(n_reg)))
        except Exception:  # noqa: BLE001
            pass

    cal = None
    try:
        q = pd.qcut(pd.Series(fitted), 10, duplicates="drop", labels=False)
        c = pd.DataFrame({"q": q, "obs": y, "pred": fitted})
        cal = c.groupby("q", observed=True).agg(obs=("obs", "mean"),
                                                pred=("pred", "mean"))
        gap = (np.abs(cal["obs"] - cal["pred"])
               / np.where(np.abs(cal["pred"]) > 0, np.abs(cal["pred"]), np.nan))
        out["calibration_max_rel_gap"] = float(np.nanmax(gap))
    except Exception:  # noqa: BLE001
        out["calibration_max_rel_gap"] = np.nan

    return out, {"fitted": fitted, "resid": resid, "cook": cook, "cal": cal,
                 "n": n}


def draw_diagnostics(hyp: str, label: str, arrays: dict, path: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import statsmodels.api as sm
    fig, ax = plt.subplots(2, 2, figsize=(9.2, 6.6))
    fv, rs = arrays["fitted"], arrays["resid"]
    ax[0, 0].scatter(fv, rs, s=3, alpha=0.25, edgecolors="none")
    ax[0, 0].axhline(0, color="0.5", lw=0.8)
    ax[0, 0].set_xlabel("fitted")
    ax[0, 0].set_ylabel("residual")
    ax[0, 0].set_title("residuals vs fitted", fontsize=9)
    sm.qqplot(rs, line="s", ax=ax[0, 1], markersize=2, alpha=0.3)
    ax[0, 1].set_title("normal Q-Q of residuals", fontsize=9)
    cal = arrays["cal"]
    if cal is not None:
        ax[1, 0].plot(cal["pred"], cal["obs"], "o-", ms=4)
        lo = float(min(cal["pred"].min(), cal["obs"].min()))
        hi = float(max(cal["pred"].max(), cal["obs"].max()))
        ax[1, 0].plot([lo, hi], [lo, hi], "--", color="0.5", lw=0.9)
        ax[1, 0].set_xlabel("mean predicted")
        ax[1, 0].set_ylabel("mean observed")
    ax[1, 0].set_title("calibration by decile", fontsize=9)
    cook = arrays["cook"]
    if cook is not None:
        ax[1, 1].plot(np.arange(len(cook)), cook, lw=0.4)
        ax[1, 1].axhline(4.0 / arrays["n"], color="0.5", ls="--", lw=0.9)
        ax[1, 1].set_xlabel("observation")
        ax[1, 1].set_ylabel("Cook's D")
    ax[1, 1].set_title("influence (dashed = 4/n)", fontsize=9)
    fig.suptitle(f"{GL.cap(label)}  (n={arrays['n']})", fontsize=11)
    foot = GL.wrap(f"Model {hyp}.", fig.get_figwidth(), 8)
    fig.text(0.5, 0.005, foot, ha="center", va="bottom", fontsize=8)
    fig.tight_layout(rect=(0, 0.01 + GL.text_height(foot, fig.get_figheight(), 8), 1, 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def draw_h7(h7: pd.DataFrame, path: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    x = h7["threshold"]
    ax.plot(x, 100 * h7["share_missed_H7a"], "o-",
            label="missed by the tract rule")
    ax.plot(x, 100 * h7["share_wrongly_flagged_H7b"], "s-",
            label="wrongly flagged")
    ax.plot(x, 100 * h7["share_net_difference"].abs(), "^--",
            label="net difference")
    ax.set_xlabel(f"burden threshold, {GL.abbr('FIAR')} (premium / income)")
    ax.set_ylabel(f"share of households ({GL.PCT})")
    ax.set_title("Households the tract-median rule misclassifies, "
                 "by burden threshold")
    ax.legend(frameon=False, fontsize=8)
    foot = GL.wrap("Missed by the tract rule: H7a; wrongly flagged: H7b.",
                   fig.get_figwidth(), 8)
    fig.text(0.5, 0.005, foot, ha="center", va="bottom", fontsize=8)
    fig.tight_layout(rect=(0, 0.01 + GL.text_height(foot, fig.get_figheight(), 8), 1, 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


# (column) -> (panel title, multiplier, unit) for the result figures
PANEL_UNITS: dict[str, tuple[str, float, str]] = {
    "has_policy":        (GL.label("presence", False), 100.0, GL.UNIT["presence"]),
    "mean_cov_y1":       (GL.label("coverage", False), 1e-3, GL.USD_THOUSAND),
    "share_contents_y1": (GL.label("contents", False), 100.0, GL.UNIT["contents"]),
    "mean_dedb_y1":      (GL.label("deductible_building", False), 1.0,
                          GL.UNIT["deductible_building"]),
    "CER":               (GL.label("CER", False), 100.0, GL.UNIT["CER"]),
    "CDI":               (GL.label("CDI", False), 100.0, GL.UNIT["CDI"]),
    "CTU":               (GL.label("CTU", False), 100.0, GL.UNIT["CTU"]),
    "DII_building":      (GL.label("DII_building", False), 100.0,
                          GL.UNIT["DII_building"]),
}
#: share column -> legend label, in display order (White first; never modelled).
GROUP_LABEL: dict[str, str] = {GL.RACE_COLUMN[k]: GL.abbr(k) for k in GL.RACE_KEYS}
SHARE_BINS: tuple[float, ...] = (0.0, 0.10, 0.25, 0.50, 1.0001)
SHARE_LABELS: tuple[str, ...] = ("<10", "10-25", "25-50", ">50")
MIN_BIN_N: int = 30   # a share class with fewer tracts is not drawn
Z95: float = 1.96     # every whisker is a 95 % confidence interval


def _bin_means(d: pd.DataFrame, xcol: str, ycol: str, bins) -> pd.DataFrame:
    """Mean and standard error of *ycol* within bins of *xcol*."""
    gg = d.groupby(bins, observed=True).agg(
        x=(xcol, "mean"), y=(ycol, "mean"), n=(ycol, "size"), s=(ycol, "std"))
    gg["se"] = gg["s"] / np.sqrt(gg["n"])
    return gg


CURVE_NOTE: str = (f"Model curve: average prediction over the fitted sample with "
                   f"the {GL.label('poverty', False)} set to each value; each tract "
                   f"keeps its own controls and State. Whiskers: {GL.ci('bin_mean')}.")
H4_CURVE_NOTE: str = (f"Model curve: log form, average prediction over the fitted "
                      f"sample with the {GL.label('poverty', False)} set to each value; "
                      f"each tract keeps its own controls and State. The preregistered "
                      f"linear form and the quadratic form are in sq3_coefficients.csv "
                      f"and sq3_diagnostics.csv (AIC per form). Whiskers: "
                      f"{GL.ci('bin_mean')}.")


def draw_poverty_panels(t: pd.DataFrame, fits: dict, hyps: Sequence[str],
                        title: str, path: str, zero_line: bool,
                        specs: Sequence[str] = ("linear",),
                        note: str = CURVE_NOTE) -> None:
    """One panel per hypothesis: 20 poverty-quantile bin means with their 95 %
    confidence intervals (points) and the fitted model's curve (line): at each poverty value,
    poverty is set to that value for every tract in the fitted sample, each
    tract keeps its own controls and State, the model predicts on the response
    scale and the predictions are averaged (the construction of an average
    partial effect; for OLS it equals the prediction at the means)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = [m for m in MODELS if m[0] in hyps]
    fig, axes = plt.subplots(1, len(rows), figsize=(3.9 * len(rows), 3.8))
    axes = np.atleast_1d(axes)
    for ax, (hyp, _lab, ycol, _x, _fam, samp, _ctl) in zip(axes, rows):
        name, k, unit = PANEL_UNITS[ycol]
        d = select_sample(t, samp)[["poverty", ycol]].replace(
            [np.inf, -np.inf], np.nan).dropna()
        if len(d) >= 100:
            gg = _bin_means(d, "poverty", ycol,
                            pd.qcut(d["poverty"], 20, duplicates="drop"))
            ax.errorbar(100 * gg["x"], k * gg["y"], yerr=k * Z95 * gg["se"],
                        fmt="o", ms=3.5, lw=0.9, capsize=2, color="C0",
                        label=f"bin mean, 20 {GL.label('poverty', False)} bins "
                              f"(95 % CI)")
            if hyp in fits:
                p = np.linspace(d["poverty"].quantile(0.01),
                                d["poverty"].quantile(0.99), 100)
                for spec, fit in fits[hyp].items():
                    if spec not in specs:
                        continue
                    cols, values = POVERTY_SPECS[spec]
                    colour, style, name_ = CURVE_STYLE[spec]
                    curve = []
                    for pv in p:
                        Xp = fit["X"].copy()
                        # the poverty columns follow const (design order)
                        Xp[:, 1:1 + len(cols)] = values(pv)
                        curve.append(float(np.mean(fit["res"].predict(Xp))))
                    ax.plot(100 * p, k * np.asarray(curve), color=colour,
                            linestyle=style, lw=1.6, label=name_)
        if zero_line:
            ax.axhline(0.0, color="0.6", lw=0.8)
        ax.set_xlabel(GL.label("poverty"))
        # a change panel (H5) names its quantity on the axis: one quantity, one unit
        ax.set_ylabel(f"change {GL.period(*run_years())} ({unit})" if zero_line else unit)
        ax.set_title(GL.cap(name), fontsize=10)
    axes[0].legend(frameon=False, fontsize=8, loc="best")
    fig.suptitle(title, fontsize=11)
    sign = GL.sign_note([m[2] for m in rows]) if zero_line else ""
    foot = GL.wrap(f"{note} {sign} Panels, left to right: models "
                   f"{', '.join(m[0] for m in rows)}.".replace("  ", " "),
                   fig.get_figwidth(), 8)
    fig.text(0.5, 0.01, foot, ha="center", va="bottom", fontsize=8)
    fig.tight_layout(rect=(0, 0.02 + GL.text_height(foot, fig.get_figheight(), 8), 1, 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


# spec -> (colour, line style, legend label)
CURVE_STYLE: dict[str, tuple[str, str, str]] = {
    "linear": ("C3", "-", "model curve, linear (preregistered)"),
    "log": ("C3", "-", f"model curve, log({GL.label('poverty', False)} + 1)"),
    "quadratic": ("C1", ":", "model curve, quadratic"),
}


def draw_share_panels(t: pd.DataFrame, hyps: Sequence[str], title: str,
                      path: str) -> None:
    """One panel per outcome; within it, the outcome mean (with its 95 %
    confidence interval) by the share of each group in the tract, in four classes.
    White, non-Hispanic is drawn although it is the models' reference group and
    never a regressor. This is descriptive: the joint Wald tests are in the
    coefficient table."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = [m for m in MODELS if m[0] in hyps]
    fig, axes = plt.subplots(1, len(rows), figsize=(3.9 * len(rows), 3.8))
    axes = np.atleast_1d(axes)
    pos = np.arange(len(SHARE_LABELS))
    for ax, (hyp, _lab, ycol, _x, _fam, samp, _ctl) in zip(axes, rows):
        name, k, unit = PANEL_UNITS[ycol]
        base = select_sample(t, samp)
        shown = [s for s in GROUP_LABEL if s in base.columns]
        for j, share in enumerate(shown):
            d = base[[share, ycol]].replace([np.inf, -np.inf], np.nan).dropna()
            if len(d) < 100:
                continue
            b = pd.cut(d[share], SHARE_BINS, right=False, labels=SHARE_LABELS)
            gg = _bin_means(d, share, ycol, b).reindex(SHARE_LABELS)
            gg.loc[gg["n"].fillna(0) < MIN_BIN_N, ["y", "se"]] = np.nan
            off = (j - (len(shown) - 1) / 2) * 0.12
            ax.errorbar(pos + off, k * gg["y"], yerr=k * Z95 * gg["se"], fmt="o-",
                        ms=3.5, lw=1.0, capsize=2, label=GROUP_LABEL[share])
        ax.set_xticks(pos, SHARE_LABELS)
        ax.set_xlabel(f"share of population ({GL.PCT}), class")
        ax.set_ylabel(f"{GL.cap(name)} ({unit})")      # quantity + unit (CL-4.6)
        ax.set_title(GL.cap(name), fontsize=10)
    axes[0].legend(frameon=False, fontsize=8, loc="best")
    fig.suptitle(title, fontsize=11)
    foot = GL.wrap(f"Whiskers: {GL.ci('bin_mean')}. Panels, left to right: "
                   f"models {', '.join(m[0] for m in rows)}.", fig.get_figwidth(), 8)
    fig.text(0.5, 0.01, foot, ha="center", va="bottom", fontsize=8)
    fig.tight_layout(rect=(0, 0.02 + GL.text_height(foot, fig.get_figheight(), 8), 1, 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


# =============================================================
# THE STAGE
# =============================================================

def policy_counts_2024(base_dir: str, context: str = SCRIPT
                       ) -> tuple[pd.DataFrame, dict]:
    """In-force policies per tract code at the POLICY_YEAR snapshot, Connecticut
    codes renamed: sq2_core.aggregate_outcome_year_ct_harmonised, the call
    11b_SQ3_coverage_gaps makes. Returns (fips11 + n_policies, the CT report)."""
    import duckdb
    import sq2_core
    con = duckdb.connect()
    try:
        counts, report = sq2_core.aggregate_outcome_year_ct_harmonised(
            con, os.path.join(base_dir, IN_NFIP), POLICY_YEAR, False,
            os.path.join(base_dir, IN_CROSSWALK), os.path.join(base_dir, IN_CT_REL),
            context=context)
    finally:
        con.close()
    counts = counts[["fips11", "n_policies"]].copy()
    counts["fips11"] = counts["fips11"].astype(str)
    return counts, report


def n_rescue_successors_without_policy(t: pd.DataFrame, counts: pd.DataFrame,
                                       base_dir: str) -> int:
    """H4a tracts coded has_policy = 0 that succeed a retired 2010 code carrying
    policies, by 11b_SQ3_coverage_gaps's own rescue_successors and relationship
    reader. Recorded, not excluded (CL-4.5 ruling 3)."""
    m11b = core_io.load_sibling("11b_SQ3_coverage_gaps.py", "_coverage_gaps_for_sq3")
    rel = m11b._read_relationship(os.path.join(base_dir, IN_CROSSWALK),
                                  os.path.join(base_dir, IN_CT_REL))
    succ = m11b.rescue_successors(rel, set(counts.loc[counts["n_policies"] > 0, "fips11"]))
    h4a = select_sample(t, "owner_units")
    return int(((h4a["has_policy"] == 0) & h4a["fips11"].isin(succ)).sum())


def stage_inputs(base_dir: str, run_root: "str | None" = None
                 ) -> list[core_io.StageInput]:
    """PASS-1: in a pass only the two change-model files, under *run_root*
    (R4: the level inputs belong to the primary run's H4/H6/H7)."""
    if not core_io.run_context().is_primary:
        r = lambda p: os.path.join(run_root or base_dir, p)  # noqa: E731
        return [core_io.StageInput(r(IN_DYN_UNIT), DYN_PRODUCER),
                core_io.StageInput(r(unit_panel_relpath()), "07b_tract_units.py")]
    j = lambda p: os.path.join(base_dir, p)  # noqa: E731
    return [
        core_io.StageInput(j(IN_NFIP), "03_nfip_filters_applied.py"),
        core_io.StageInput(j(IN_ACS), "06_acs_filters_applied.py"),
        core_io.StageInput(j(IN_RACE), "04b_acs_race_load.py"),
        core_io.StageInput(j(IN_DYN), DYN_PRODUCER),
        core_io.StageInput(j(IN_DYN_UNIT), DYN_PRODUCER),
        core_io.StageInput(j(unit_panel_relpath()), "07b_tract_units.py"),
        core_io.StageInput(j(IN_FIAR24), "07_acs_nfip_match.py"),
        core_io.StageInput(j(IN_NRI), "08_NRI.py"),
        core_io.StageInput(j(IN_CROSSWALK),
                           "(downloaded from the Census tract relationship files)"),
        core_io.StageInput(j(IN_CT_REL),
                           "(downloaded from the Census 2022 Connecticut relationship files)"),
    ]


def main(allow_dirty: bool = False, force: bool = False,
         base_dir: str = BASE_DIR, run_root: str = RUN_ROOT) -> None:
    started = time.time()
    label = SCRIPT
    # F-23: outputs under run_root (== base_dir on the primary pass).
    tables_dir = os.path.join(run_root, OUT_TABLES)
    figures_dir = os.path.join(run_root, OUT_FIGURES)

    git = core_io.require_clean_working_tree(base_dir, allow_dirty, label)
    inputs = stage_inputs(base_dir, run_root)
    declared = core_io.validate_inputs(inputs, base_dir)
    stale = core_io.assert_inputs_not_stale(inputs, base_dir, force, label)
    # PASS-1 (R4): levels on the primary run only; a pass runs the same loop
    # over PASS_MODELS.
    level = core_io.run_context().is_primary
    models = MODELS if level else PASS_MODELS

    print(f"[{label}] {ANALYSIS_NAME}")
    print(f"  commit {git.get('commit')}  {git.get('reproducibility_status')}")

    tu_t = load_unit_table(run_root)          # C20: the change models' frame
    t = None
    level_rows: list[dict] = []
    if level:
        acs = pd.read_parquet(os.path.join(base_dir, IN_ACS))
        race = pd.read_parquet(os.path.join(base_dir, IN_RACE))
        dyn = pd.read_parquet(os.path.join(base_dir, IN_DYN))
        fiar24 = pd.read_parquet(os.path.join(base_dir, IN_FIAR24))
        fiar24["fips11"] = fiar24["fips11"].astype(str)

        counts24, ct_report_counts = policy_counts_2024(base_dir)
        t = add_outcomes(build_tract_table(acs, race, dyn, fiar24["fips11"], counts24))
        nri = pd.read_parquet(os.path.join(base_dir, IN_NRI), columns=["fips11", "FLOOD_EALT"])
        t, ct_report = add_controls(t, acs, nri, os.path.join(base_dir, IN_CROSSWALK),
                                    os.path.join(base_dir, IN_CT_REL))
        t = add_poverty_forms(t)
        n_no_nri_eal = int(((t["in_analysis"] == 1) & t["FLOOD_EALT"].isna()).sum())
        h4a_universe = select_sample(t, "owner_units")
        n_owner_dropped = int(len(t) - len(h4a_universe))
        n_rescue_zero = n_rescue_successors_without_policy(t, counts24, base_dir)
        level_rows = [
            {"set": "acs_analysis_2024 tracts", "n": len(t)},
            {"set": f"with a {GL.label('poverty', False)}",
             "n": int(t["poverty"].notna().sum())},
            {"set": f"{SAMPLE_NAME['owner_units']} (H4a, H6a)", "n": len(h4a_universe)},
            {"set": f"of those, with {GL.label('presence_any')} in {POLICY_YEAR}",
             "n": int(h4a_universe["has_policy"].sum())},
            {"set": "fiar_tract_2024 tracts", "n": int(fiar24["fips11"].nunique())},
            {"set": "in the 2024 analysis set", "n": int(t["in_analysis"].sum())},
            {"set": f"{SAMPLE_NAME['observed']} (H4b-d, H6b-d)",
             "n": int(t["in_fiar_sample"].sum())},
        ]

    sample = pd.DataFrame(level_rows + [
        {"set": f"{SAMPLE_NAME['cer']} (H5a; "
                f"{int(tu_t.loc[tu_t['in_cer_sample'], 'is_merged'].sum()):,} merged)",
         "n": int(tu_t["in_cer_sample"].sum())},
        {"set": f"{SAMPLE_NAME['cdidii']} (H5b-d; "
                f"{int(tu_t.loc[tu_t['in_cdidii_sample'], 'is_merged'].sum()):,} merged)",
         "n": int(tu_t["in_cdidii_sample"].sum())},
    ])
    if level:
        print(f"  tracts without owner-occupied units (outside H4a/H6a): {n_owner_dropped}")
        print(f"  H4a tracts with no policy that succeed a retired 2010 code "
              f"carrying policies (kept): {n_rescue_zero}")
    else:
        print(f"  {PASS_SKIPPED_NOTE}")
    for _, r in sample.iterrows():
        print(f"  {r['set']:<28} {r['n']:>7}")
    if level:
        print(f"  analysis tracts without an NRI row (drop from every fit): "
              f"{n_no_nri_eal}")

    written: list[str] = []
    coef_rows: list[dict] = []
    diag_rows: list[dict] = []
    warnings: list[str] = []
    fits: dict = {}
    best_by_aic: dict = {}

    for hyp, lab, ycol, xcols, family, samp, ctl in models:
        controls = CONTROLS if ctl else ()
        fe_col = FE_COL if ctl else None
        frame = select_sample(tu_t if samp in UNIT_SAMPLES else t, samp)
        fitted, why = fit_model(frame, ycol, xcols, family, controls, fe_col)
        if fitted is None:
            warnings.append(f"{hyp} {ycol}: not estimated ({why})")
            print(f"  {hyp}  {lab:<36} SKIPPED: {why}")
            continue
        res, d, g = fitted
        fits[hyp] = {"linear": {"res": res,
                                "X": design(d, xcols, controls, fe_col)[0]}}
        n, nc = len(d), int(pd.Series(g).nunique())
        rows = coefficient_rows(hyp, lab, ycol, xcols, family, res, n, nc,
                                controls)
        coef_rows.extend(rows)
        dg, arrays = diagnostics(res, d, ycol, xcols, family, g, controls, fe_col)
        dg = {"hypothesis": hyp, "outcome": ycol, "model": FAMILY_LABEL[family],
              "n": n, "n_counties": nc, **dg}
        if hyp.startswith("H4"):
            aic = {"linear": float(res.aic)}
            dev = {"linear": float(res.deviance)}
            for spec in ("log", "quadratic"):
                xs = POVERTY_SPECS[spec][0]
                alt, why_alt = fit_model(frame, ycol, xs, family, controls, fe_col)
                if alt is None:
                    warnings.append(f"{hyp} {spec}: not estimated ({why_alt})")
                    continue
                r_alt, d_alt, g_alt = alt
                fits[hyp][spec] = {"res": r_alt,
                                   "X": design(d_alt, xs, controls, fe_col)[0]}
                coef_rows.extend(coefficient_rows(
                    hyp, lab, ycol, xs, family, r_alt, len(d_alt),
                    int(pd.Series(g_alt).nunique()), controls, spec))
                aic[spec] = float(r_alt.aic)
                dev[spec] = float(r_alt.deviance)
            for spec in ("linear", "log", "quadratic"):
                dg[f"aic_{spec}"] = aic.get(spec, np.nan)
                dg[f"deviance_{spec}"] = dev.get(spec, np.nan)
            dg["best_spec_by_aic"] = best_by_aic[hyp] = min(aic, key=aic.get)
        diag_rows.append(dg)
        draw_diagnostics(hyp, lab, arrays,
                         os.path.join(figures_dir, "diagnostics", f"{hyp}_{ycol}.png"))
        focal = next(r for r in rows
                     if r["term"] == ("JOINT" if len(xcols) > 1 else xcols[0]))
        print(f"  {hyp}  {lab:<36} n={n:>6}  "
              f"{'JOINT p' if len(xcols) > 1 else 'p'}={focal['p_two_sided']:.3g}")

    coef = pd.DataFrame(coef_rows)
    diag = pd.DataFrame(diag_rows)
    core_io.write_table(coef, tables_dir, OUT_COEF, written, base_dir)
    core_io.write_table(diag, tables_dir, OUT_DIAG, written, base_dir)
    if level:
        h7 = h7_misclassification(fiar24)
        core_io.write_table(h7, tables_dir, OUT_H7, written, base_dir)
    core_io.write_table(sample, tables_dir, OUT_SAMPLE, written, base_dir)

    if level:
        draw_h7(h7, os.path.join(figures_dir, "sq3_H7_misclassification.png"))
        draw_poverty_panels(t, fits, ("H4a", "H4b", "H4c", "H4d"),
                            f"Observed NFIP protection in 2024 by "
                            f"{GL.label('poverty', False)}",
                            os.path.join(figures_dir, "sq3_H4_poverty.png"), False,
                            specs=("log",), note=H4_CURVE_NOTE)
    draw_poverty_panels(tu_t, fits, ("H5a", "H5b", "H5c", "H5d"),
                        f"Change {GL.period(*run_years())} by "
                        f"{GL.label('poverty', False)}",
                        os.path.join(figures_dir, "sq3_H5_poverty.png"), True,
                        note=(f"{CURVE_NOTE} Observations: "
                              f"{GL.label('tract_unit_plural', False)} (C20); "
                              f"{GL.abbr('CER')} {units_note(select_sample(tu_t, 'cer'))}; "
                              f"{GL.abbr('CDI')}/{GL.abbr('DII')} "
                              f"{units_note(select_sample(tu_t, 'cdidii'))}."))
    if level:
        draw_share_panels(t, ("H6a", "H6b", "H6c", "H6d"),
                          "Observed NFIP protection in 2024 by the racial and ethnic "
                          "composition of the tract",
                          os.path.join(figures_dir, "sq3_H6_shares.png"))
        print(f"  H7   tract-median rule vs household brackets  "
              f"{len(h7)} thresholds")

    level_extra = {} if not level else {
        "n_no_nri_eal": n_no_nri_eal,
        "presence_count": {
            "function": "sq2_core.aggregate_outcome_year_ct_harmonised "
                        "(n_policies = COUNT(*), 07 in_force_predicate)",
            "year": POLICY_YEAR,
            "rule": "has_policy = n_policies >= 1, independent of the FIAR set",
            "n_owner_units": int(len(h4a_universe)),
            "n_dropped_no_owner_units": n_owner_dropped,
            "n_has_policy_in_owner_units": int(h4a_universe["has_policy"].sum()),
            "n_in_fiar_sample": int(t["in_fiar_sample"].sum()),
            "n_rescue_successors_without_policy_kept": n_rescue_zero,
            "ct_harmonisation": {k: v for k, v in ct_report_counts.items()
                                 if k != "unmapped_geoids"}},
        "ct_harmonisation_nri": {k: v for k, v in ct_report.items()
                                 if k != "unmapped_geoids"},
    }
    pass_extra = {} if level else {
        "pass_scope": PASS_SKIPPED_NOTE,
        "unit_acs_year": UNIT_ACS_YEAR,
        **core_io.primary_reads_extra([i.path for i in inputs]),
    }
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME, script=SCRIPT, base_dir=base_dir,
        input_paths=[i.path for i in inputs],
        outputs=written, runtime_seconds=time.time() - started,
        git=git, seed=None, warnings=warnings, stale_inputs=stale,
        extra={
            "declared_inputs": declared,
            "models": [{"hypothesis": h, "outcome": y, "regressors": list(x),
                        "controls": list(CONTROLS) if c else [],
                        "state_fixed_effects": bool(c),
                        "family": FAMILY_LABEL[f], "sample": s}
                       for h, _, y, x, f, s, c in models],
            "control_set": {
                "controls": list(CONTROLS), "fixed_effects": FE_COL,
                "h4a_d": "restores D1 B1 (preregistration_sq4.md A5, A8-A10; "
                         "decisions_sq4.md:825-826, 1135, 1338)",
                "h5a_d_h6a_d": "new in CL-3.13, author decision 2026-09-29, "
                               "not preregistered",
                "r1": "decisions_sq4.md:209-211 applies to no current model"},
            **({"n_no_nri_eal": level_extra.pop("n_no_nri_eal")} if level else {}),
            "samples": {k: {"name": v, "hypotheses": [m[0] for m in models if m[5] == k]}
                        for k, v in SAMPLE_NAME.items()},
            **level_extra,
            **pass_extra,
            "not_estimated": ["H4e: community premium relief - needs the "
                              "in-force predicate of 07; see the docstring"],
            "vcov": "cluster-robust on five-digit county FIPS",
            "burden_grid": list(BURDEN_GRID),
        })
    rel = core_io.write_manifest(os.path.join(tables_dir, OUT_MANIFEST),
                                 manifest, base_dir)
    print(f"  {'provenance manifest':<40} {rel}")
    print(f"[{label}] done in {time.time() - started:.1f} s")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(description=ANALYSIS_NAME)
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. "
                              "Outputs from such a run correspond to no commit "
                              "and must not be cited as reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than "
                              "something it was derived from. The manifest "
                              "records which.")
    _args = _parser.parse_args()
    ALLOW_DIRTY = _args.allow_dirty
    FORCE_STALE = _args.force
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, OUT_LOG))   # F-23
    sys.stdout = _tee
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _tee._stream
        _tee.close()
