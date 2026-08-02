"""
10_SQ2_threshold.PY — SQ2 / H3: national FIAR burden-threshold estimation
==========================================================================
NATIONAL scope, CBO FIAR only. For EACH coverage outcome (CER / CDI / DII)
independently, main() estimates whether an empirically identifiable FIAR threshold
exists, where it sits, whether the FIAR->outcome SLOPE changes across it, and
whether the outcome LEVEL jumps at it -- the questions of hypothesis H3. This
docstring describes exactly what main() runs; every robustness re-run and the SQ3
FL/AZ/IL re-run are DEFERRED to the sibling scripts named at the bottom.

INPUT:  data/processed/fiar_tract_B19013_{YEAR}.parquet      (09_SQ1_national.py — FIAR calc)
        data/processed/nfip_sfh_analysis.parquet      (03_nfip_filters_applied.py)
        data/processed/acs_analysis_{BASELINE_YEAR}.parquet (06_acs_filters_applied.py)
OUTPUT: data/processed/threshold_h3_summary.csv       (one thesis-ready row per
            outcome: existence p raw + Holm, tau_hat + 95% county-block CI,
            below/above slopes + two-sided Delta-beta test/CI, level jump +
            two-sided test/CI (Step 4a), shape, H3 verdict, weak-id + bootstrap
            diagnostics; plus human-readable %/pp companion columns)
        data/processed/threshold_h3_panel_{CER,CDI,DII}.parquet  (per-tract FIAR /
            outcome / fitted + regime coefficients -- feeds 13_figures.py)
        data/processed/threshold_h3_bootstrap_{CER,CDI,DII}.parquet  (per-draw
            tau / beta_diff / level_jump distribution -- feeds 13_figures.py)
        data/processed/threshold_h3_lr_profile_{CER,CDI,DII}.parquet  (Hansen's
            concentrated objective over the trimmed grid: SSE(gamma), LR_n and
            the het-robust LR*_n, with tau_hat / the LR and cluster intervals /
            c=7.35 carried alongside -- READOUT ONLY, selects nothing and enters
            no verdict; feeds 13_figures.py's LR-profile figure)
        data/processed/threshold_h3_hbs.csv           (Step E: per-tract
            HBS(tau_hat) at CER's threshold on CER's estimation sample, with the
            income-tercile label -- a translation of the estimate, not an
            estimate; feeds 13_figures.py's burden-share figure)
        data/processed/threshold_h3_manifest.json      (reproducibility manifest)
    Smoke mode (--mode smoke) writes the same names under data/processed/smoke/
    and flags them NOT valid for inference; final mode (--mode final) writes the
    canonical outputs. Run: `python src/10_SQ2_threshold.py --mode final`.

HYPOTHESIS H3 (evaluated, NOT assumed): Above the empirically estimated burden
threshold tau*, the slope of the FIAR -> coverage-outcome relationship shifts
UPWARD -- most clearly in market exit (CER), confirmatorily in coverage reduction
(CDI) and deductible increase (DII) -- consistent with a binding affordability
constraint. The formal analysis does not presume H3; it lets the data support,
contradict, or fail to identify it.

For each outcome, in order (run_h3_analysis -> estimate_outcome_h3):
  Step 1  EXISTENCE  -- does a threshold exist at all? County-cluster bootstrap
          existence test (Davies problem: tau unidentified under H0), plus-one
          p-value, Holm across CER/CDI/DII (Family 1). The existence test is a
          JOINT test of the intercept shift AND the FIAR-slope shift; Steps 4a/4b
          decompose it.
  Step 2  LOCATION   -- tau_hat = argmin SSE(gamma) on a trimmed grid, with a 95%
          COUNTY-BLOCK bootstrap confidence interval.
  Step 4a LEVEL JUMP -- delta = (alpha2-alpha1) + (beta2-beta1)*tau at the
          threshold; TWO-SIDED plus-one test, Holm within its OWN family
          (Family 3). A level shift alone is NOT support for H3.
  Step 4b SLOPE      -- ONE TWO-SIDED test of Delta-beta = beta_above-beta_below
          (H0: 0), so an upward OR downward shift can be supported; Holm within
          its OWN family (Family 2). The county bootstrap RE-SEARCHES tau in every
          draw, so threshold-estimation uncertainty propagates into 4a and 4b (the
          conditional "as-if tau known" cluster-normal test, slope_inference(), is
          kept only as a documented technical value). Families 1/2/3 are SEPARATE
          -- the six tests are never pooled. The sign is read only AFTER the
          two-sided test (classify_slope_shape); the verdict is one of six fixed
          categories (assign_h3_verdict), with weak-identification and
          bootstrap-multimodality diagnostics.

PRE-REGISTRATION NOTE (level-jump test / Step 4a): The level-jump test (Step 4a)
was added on 2026-07-24, after the first final run. It is a decomposition of the
existence test's joint null, which was pre-specified, not a new primary outcome:
it is two-sided, Holm-corrected within its own family, and reported for every
outcome regardless of result. A level shift alone is reported as such and is not
counted as support for H3.

Primary model = PARTIAL-SWITCHING (spec="switching_intercept", H3_PRIMARY_SPEC):
the intercept and the FIAR slope switch at tau while the four controls
(homeownership, poverty, SFHA share, pre-FIRM share) keep ONE common coefficient
across regimes -- so existence and the slope test concern the FIAR slope
specifically, not a control-coefficient jump. Each outcome gets its OWN estimated
threshold (CER's tau is NOT imposed on CDI/DII). Weighting is policy-weighted WLS,
clustering is county5. A documented one-sided conditional p stays in the summary
for the pre-registration trail (the one-sided slope test, the CER-imposed-tau
design and Hansen's fully-switching spec were the pre-registered 2026-07-06
headline, superseded for the primary on 2026-07-24 with Leandra + Bresch).

METHOD (Hansen, B.E. (2000), "Sample Splitting and Threshold Estimation",
Econometrica 68(3), 575-603, and Hansen (1996) for the existence test). Estimation
is by concentration (Section 2): for each candidate gamma on a trimmed grid, fit
the two-regime WLS and record SSE; tau_hat = argmin SSE(gamma). Existence is
Hansen (1996)'s sup-F together with a cluster-robust sup-LM bootstrap. The location
CI (Step 2) and the level/slope tests (Steps 4a/4b) come from a COUNTY-BLOCK
bootstrap; slope_inference()'s as-if-gamma-known cluster-normal test (Lemma A.12)
is retained only as a documented conditional value. (Hansen's own LR-inversion CI
and its eta_hat^2 scaling are NOT on this primary path -- see
docs/10_dead_code_report.md.) Every statistical function carries a PROVENANCE
header giving its exact Hansen source -- as-published / generalised / own addition
-- and any deviation; the R source is in hansen/. The two systematic departures
from his distributed code are policy-weighted WLS (he is unweighted OLS) and
cluster-robust inference for the county-level spatial correlation his cross-country
application does not have.

WHAT main() RUNS, in order:
  A  build_base_panel()   -- fiar_tract_{BASELINE_YEAR} tracts (national); supplies
        the threshold variable q = FIAR_median and the regression weight
        w = n_policies. Attrition logged; the both-years intersection is reported
        as a diagnostic only (not a filter).
  B  assemble_outcomes()  -- CER (extensive margin; a full-exit tract with zero
        later-year policies gets CER=1 and is KEPT), CDI/DII (intensive margin,
        conditional on survival) built straight from nfip_sfh_analysis.parquet on
        07's raw censusTract keys (not 10_SQ2_indicators's area allocation, which would desync the
        outcome denominators from the FIAR weight). flag_regeocoding_risk() marks
        CER swings a county absorbs internally.
  C  build_controls()     -- homeownership + poverty from acs_analysis_{BASELINE_
        YEAR}; SFHA + pre-FIRM shares from Step B's NFIP aggregate.
  D  run_h3_analysis() -> estimate_outcome_h3() per outcome: the four steps above,
        Families 1/2/3 (Holm), shape + verdict, weak-id/bootstrap diagnostics.
        Writes the per-outcome panel and bootstrap parquets.
  E  build_h3_summary() writes threshold_h3_summary.csv; print_h3_summary() prints
        the report; write_run_manifest() writes the manifest.

DEFERRED to sibling scripts (NOT run here):
  10b_SQ2_robustness.py -- every robustness re-run: Choi FIAR, the fully-switching
      and common-intercept specs, CER-imposed-tau, unweighted OLS, pre-FIRM and
      building-only variants, the HBS translation, the income-tercile interaction,
      the external-percentile comparison, and the H2 year-change test.
  11_SQ3_statecomparison.py -- the FL/AZ/IL per-state re-run (SQ3).

Limitation carried over from 07_acs_nfip_match.py: the redacted NFIP data carry no
stable property identifier (mid-year renewals/cancellations create the same
in/out-of-force counting biases described there). CER, CDI, and DII inherit
this limitation since they are built from the same transactional structure.
"""

# =============================================================
# IMPORTS
# =============================================================
import argparse
import sys
import os
import math
import time
from typing import List, Tuple, Optional, Union, Any

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from config import (PROCESSED_DATA_DIR, OUTPUT_FIGURES_DIR, IN_FORCE_MODE,
                    MIN_POLICIES_PER_TRACT)

import numpy as np
import pandas as pd
import duckdb

# The neutral provenance layer. core_io knows about files, hashes, git and the
# console and nothing about SQ1, so importing it does not make SQ2 depend on SQ1.
import core_io
# The neutral numerical layer: the weighted-quantile algorithm, the ACS B19001
# bracket midpoints, and THE canonical national income-tercile cut.
import core_stats
from core_stats import B19001_MIDPOINTS, B19001_COLS

# --- 07_acs_nfip_match, by file path, for ONE DEFINITION HELPER: the in-force
#     predicate. Step B aggregates raw NFIP records itself, and every such query
#     must ask the project's single definition of "in force in year Y" rather
#     than spell the condition out. This file read 07's tract panel — built under
#     the snapshot definition — while filtering its own outcome records under the
#     superseded annual window until 2026-07-28, which is what a second copy of a
#     definition costs. 07 guards its module-level code, so this loads no data,
#     runs no analysis, prints nothing and writes nothing. The loader itself is
#     core_io.load_sibling since 2026-07-29 (it was copied into nine files). ---
_SRC_DIR = os.path.dirname(os.path.abspath(__file__))

_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_acsnfip_match_for_sq2_threshold")


def _in_force_sql(year: int, alias: str = "") -> str:
    """07's in-force predicate for *year*, checked against config before use.

    The condition itself is defined once, in 07_acs_nfip_match.in_force_predicate,
    and is never written out here. This wrapper only ASSERTS that what came back
    is the condition config.IN_FORCE_MODE declares: under "snapshot" it must name
    the resolved snapshot date and must not carry the annual window's year-open
    bound, and under "window" the reverse.

    The check exists because the failure it catches is SILENT. Step B's outcome
    aggregates are joined to 07's fiar_tract panel; a predicate that drifted back
    to the window would count policy TERMS on one side of that join and policies
    in force on the other, and nothing in the numbers would look wrong.
    """
    predicate = _MATCH.in_force_predicate(year, alias=alias)
    window_bound = f">= '{year}-01-01'"
    if IN_FORCE_MODE == "snapshot":
        required, forbidden = f"DATE '{_MATCH.in_force_snapshot_date(year)}'", window_bound
    else:
        required, forbidden = window_bound, "DATE '"
    if required not in predicate or forbidden in predicate:
        raise RuntimeError(
            f"in-force predicate disagrees with config.IN_FORCE_MODE = "
            f"{IN_FORCE_MODE!r}: expected it to contain {required!r} and not "
            f"{forbidden!r}.\n    predicate: {predicate}\n"
            f"  07_acs_nfip_match.in_force_predicate and config have diverged; this "
            f"run would mix two counting units.")
    return predicate

ANALYSIS_NAME: str = ("SQ2 primary H3 — Hansen threshold in the FIAR burden "
                      "distribution, own thresholds for CER / CDI / DII")

# One fixed path per artefact. The log is opened in WRITE mode, so a re-run
# replaces it instead of leaving another file behind.
LOG_PATH: str = os.path.join("output", "logs", "sq2_threshold.log")

# Set from the CLI in __main__; read by main().
ALLOW_DIRTY: bool = False
FORCE_STALE: bool = False

# =============================================================
# CONSTANTS — CONFIRM block (author-flagged decisions; change here, not in logic)
# =============================================================
ANALYSIS_STATES: Union[str, List[str]] = "ALL"   # which states' tracts get loaded into the panel at all
# (Step A). Either a list of 2-letter state abbreviations, or the literal
# string "ALL" -- loads every state's tracts (national coverage), required
# if "NATIONAL" or "EACH_STATE" appears anywhere in REPORT_SCOPES/PRIMARY_SCOPE
# below (e.g. ANALYSIS_STATES="ALL" + REPORT_SCOPES=["EACH_STATE", ["FL","AZ"]]
# screens every state/DC for its own significant threshold in one run).

# One full Hansen run (own tau_hat, CI, existence test, slope inference) is
# produced PER ENTRY here, each a first-class row in threshold_estimates.csv
# -- not a "robustness only" footnote. Each entry is one of:
#   - a single state abbreviation, e.g. "FL"          -> that state alone
#   - a list of state abbreviations, e.g. ["FL","AZ"] -> combined sample
#   - the literal string "NATIONAL"                    -> every state
#     currently loaded (= all of ANALYSIS_STATES combined)
#   - the literal string "EACH_STATE"                  -> expands to one
#     single-state scope PER STATE actually present in the loaded panel
#     (_expand_report_scopes()) -- e.g. to screen all ~50 states/DC for a
#     significant per-state threshold in one run.
# Every state named here must also be covered by ANALYSIS_STATES (checked
# at runtime by _validate_scopes()); "EACH_STATE" is exempted, since its
# membership is only known once the panel is actually loaded.
REPORT_SCOPES: List[Union[str, List[str]]] = ["NATIONAL"]   # SQ2 = national only; FL/AZ/IL -> 11_SQ3_statecomparison.py

# Which REPORT_SCOPES entry drives the rest of the pipeline: its tau_hat is
# imposed on CDI/DII (Section 4.6), and it determines the Holm correction,
# HBS, income-tercile interaction, and external-percentile comparison
# samples. Must equal one of the REPORT_SCOPES entries (by resolved label --
# state order within a list doesn't matter, see _scope_label()).
PRIMARY_SCOPE: Union[str, List[str]] = "NATIONAL"

BASELINE_YEAR: int = 2023                     # CONFIRM: FIAR threshold variable = baseline-year FIAR
OUTCOME_YEARS: Tuple[int, int] = (2023, 2024) # (earlier, later) for the change-based outcomes
TRIM_FRACTION: float = 0.15                   # CONFIRM: trim 15% from each tail (Hansen Assumption 1.8)
MIN_REGIME_FRAC: float = 0.10                 # every candidate split must leave >= this weighted share/regime
GRID_MAX_POINTS: int = 300                    # quantile grid cap if more unique FIAR values than this
WEIGHTING: str = "policy"                     # CONFIRM: "policy" (WLS, w=n_policies_BASELINE_YEAR) primary
N_BOOT_EXISTENCE: int = 1000                  # Hansen (1996) bootstrap replicates
N_BOOT_TAU_CI: int = 1000                     # county-block bootstrap replicates for the cluster-robust tau CI
RANDOM_SEED: int = 42                         # reuse the pipeline-wide seed
# Minimum sample sizes below which a subsample is skipped rather than estimated.
# These are analysis decisions (a threshold/mean is not meaningfully estimable
# on a handful of tracts), surfaced here rather than buried as literals in the
# per-scope / per-group loops.
MIN_SCOPE_TRACTS: int = 50                    # a REPORT_SCOPES entry / CER subgroup below this is skipped
# Income terciles are cut on ONE national distribution, INDEPENDENT of the active
# geographic scope, so "low/medium/high income" denotes the SAME national dollar
# bands in the national run AND in the FL/AZ re-run (11_SQ3_statecomparison.py flips
# ANALYSIS_STATES/REPORT_SCOPES/PRIMARY_SCOPE to FL/AZ; without this its terciles
# would be re-cut on the FL/AZ income distribution -- not comparable to the national
# rows). The cut is policy-weighted national terciles of tract median_hh_income
# (B19013, weight = baseline n_policies) over the FULL baseline fiar_tract panel --
# 10_SQ2_indicators.py's assign_income_groups() definition (~= $75k / $106k).
# Set False to instead cut on the active scope/sample (the pre-2026-07-22 behaviour).
INCOME_TERCILES_NATIONAL: bool = True         # CONFIRM: one scope-free national tercile cut for every consumer
MULTIPLE_TESTING: str = "holm"                # CONFIRM: Holm across the 3 two-sided H3 slope tests
EXTERNAL_PCTLS: List[int] = [75, 90, 95]      # national policy-weighted FIAR percentiles, external comparison only
SPEC_DEFAULT: str = "switching_intercept"     # CONFIRM: "common_intercept" | "switching_intercept" (both exposed)
# H3 primary spec (see H3_PRIMARY_SPEC in the H3 orchestration section) is the
# PARTIAL-switching "switching_intercept" -- SPEC_DEFAULT above. Hansen's OWN
# fully-switching specification (every coefficient switches; growth.R) was the
# pre-registered 2026-07-06 headline and is now a ROBUSTNESS spec run in
# 10b_SQ2_robustness.py (literal "fully_switching"); it is no longer a named
# constant here since nothing in the primary pipeline references it.
LR_CONF_LEVEL: float = 0.95                   # Hansen (2000) confidence level for the LR region
# 95% LR critical value, DERIVED (not a rounded literal) from the confidence
# level exactly as Hansen thr_est.R L211: c1 <- -2*log(1-sqrt(conf1)). At
# conf=0.95 this is 7.3522767, i.e. his Table I value 7.35 (was hard-coded 7.35).
LR_CRITICAL_VALUE: float = -2.0 * math.log(1.0 - math.sqrt(LR_CONF_LEVEL))
REGEOCODE_CER_THRESHOLD: float = 0.80         # |CER| at/above this is "near 1" (S3.5 safeguard)
REGEOCODE_OFFSET_RATIO: float = 0.50          # county net change below this fraction of the tract's own swing -> flagged

# CDI/DII intensive-margin floor: minimum in-force policies a tract must carry
# in BOTH years to enter the CDI/DII estimation sample. Not a new knob -- it is
# config.MIN_POLICIES_PER_TRACT, the same floor 10_SQ2_indicators.py applies to
# its own CDI/DII panel (PANEL_CDIDII = "both"), reached through the config
# constant rather than restated as a literal.
#
# WHY IT EXISTS. CDI and DII are ratios of per-policy MEANS across the two
# years, so a mean measured on two policies is as much a problem in the baseline
# year as in the later one. Until 2026-07-29 the only condition on the later
# year was n_policies_y1 > 0, so a tract could contribute a CDI computed against
# a two-policy mean. Its regression weight is the BASELINE count (see main()'s
# df["weight"]), which carries no information about how precisely EITHER mean was
# measured, so those tracts entered at full weight. The weight definition is
# deliberately NOT changed here: reweighting on n_policies_y1 would be a new
# weighting convention needing its own justification.
#
# WHY BOTH YEARS. The baseline leg was added on 2026-07-29 under preregistration
# entry 2 (docs/preregistration_sq2.md §2), which fixes the CDI/DII sample as
# ">= MIN in both years" BEFORE the run that produces the first citable estimate.
# This is the enforcement of a pre-existing rule at a second site, not a new
# sample choice: 10_SQ2_indicators.py fixed PANEL_CDIDII = "both" before any
# threshold estimation existed, while this script reads its panel from
# fiar_tract, whose Filter C (07_acs_nfip_match.py) admits a tract by a cross-year
# rescue -- it is kept if it clears the floor in ANY analysis year. The two
# scripts therefore estimated CDI and DII on different samples until this leg
# existed. The superseded text that stood here explained why the baseline year
# was NOT floored; that explanation no longer holds and is not preserved.
#
# CER is EXEMPT, and stays on the baseline year. Its extensive margin is exactly
# the tracts that lost policies, including the full exits with
# n_policies_y1 == 0, which either leg of this floor would remove -- the
# Section 9 guardrail.
MIN_POLICIES_BOTH_YEARS: int = MIN_POLICIES_PER_TRACT

# B19001 income-bracket midpoints (USD) and their column order are imported from
# core_stats at the top of this file -- ONE copy for the repo. They used to be
# spelled out here under a comment asserting that "each numbered script in this
# repo is self-contained (no cross-script imports; digit-prefixed filenames are
# not valid Python module names)". The FILENAME constraint is real; the
# conclusion stopped being true when core_io and core_stats were created, and
# this file already imports core_io. A comment that justifies one copy licenses
# the next, so both went (2026-07-29).
HBS_LOW_COLS:  List[str] = [c for c, m in B19001_MIDPOINTS.items() if m < 35_000]
HBS_MID_COLS:  List[str] = [c for c, m in B19001_MIDPOINTS.items() if 35_000 <= m < 100_000]
HBS_HIGH_COLS: List[str] = [c for c, m in B19001_MIDPOINTS.items() if m >= 100_000]

# Deductible-code -> USD schedule. Verbatim from 02_nfip_quality_check.py's
# deductible_map (lines ~376-380); code 'H' (Group Flood only, $200) is
# excluded upstream by 03_nfip_filters_applied.py's Filter 8 and is verified
# absent from nfip_sfh_analysis.parquet (2026-06-22 check: 9 distinct codes
# present, 'H' not among them) -- kept in the dict for documentation parity
# with the source file, never actually matched in this script's queries.
DEDUCTIBLE_USD: dict[str, float] = {
    "0": 500, "1": 1_000, "2": 2_000, "3": 3_000, "4": 4_000,
    "5": 5_000, "9": 750, "A": 10_000, "B": 15_000, "C": 20_000,
    "D": 25_000, "E": 50_000, "F": 1_250, "G": 1_500, "H": 200,
}

# SFHA flood-zone classification: ratedFloodZone starting with 'A' or 'V' is
# High (SFHA); same rule already used in 02_nfip_quality_check.py
# (z.str.startswith(('A','V')), and high_risk_prefixes for the mandatory-
# purchase check) -- not redefined here, reused verbatim as a SQL LIKE pair.

CONTROL_COLS: List[str] = ["homeownership_rate", "poverty_rate", "sfha_share", "prefirm_share"]

# CONFIRM: which FIAR definition(s) to run the WHOLE threshold analysis on,
# as a sensitivity check. One entry = run once; both = run the full Steps
# D-F + H3 summary once per definition, one after another, with every
# output row tagged by a "fiar_definition" column.
#   "CBO"  -> FIAR_median = median_premium / median_hh_income (CBO 2017
#             analog; this project's main indicator, the default below).
#   "Choi" -> FIAR_mean   = mean_premium   / median_hh_income (Choi et al.
#             2024 analog).
# FIAR_DEFINITION_COLS pairs each definition's threshold-variable column
# with its MATCHING premium column -- compute_hbs()'s Y*=premium/tau_hat
# must use the same premium definition tau_hat was estimated on (median vs.
# mean), or HBS would silently mix premium definitions.
FIAR_DEFINITIONS: List[str] = ["CBO"]
FIAR_DEFINITION_COLS: dict[str, Tuple[str, str]] = {
    "CBO":  ("FIAR_median", "median_premium"),
    "Choi": ("FIAR_mean",   "mean_premium"),
}

# Filenames (relative to PROCESSED_DATA_DIR unless noted)
FIAR_TRACT_FILENAME_TMPL = "fiar_tract_B19013_{year}.parquet"
NFIP_ANALYSIS_FILENAME = "nfip_sfh_analysis.parquet"
ACS_ANALYSIS_FILENAME_TMPL = "acs_analysis_{year}.parquet"
# SQ1's national percentile table moved out of data/processed/ in the 2026-07-27
# refactor. The canonical location is the SQ1 PRIMARY table directory (written by
# 09_SQ1_national.py); this path is absolute from the project root, not relative
# to PROCESSED_DATA_DIR like the filenames above.
FIAR_NATIONAL_PCT_FILENAME = "06_fiar_percentiles_by_year.csv"
SQ1_PRIMARY_TABLE_DIR = os.path.join("output", "tables", "sq1", "primary")

THRESHOLD_H2_FILENAME = "threshold_h2_outcome_change.csv"
THRESHOLD_ESTIMATES_FILENAME = "threshold_estimates.csv"
THRESHOLD_HBS_FILENAME = "threshold_hbs.csv"
THRESHOLD_EXTERNAL_COMPARISON_FILENAME = "threshold_external_comparison.csv"
THRESHOLD_INCOME_TERCILE_FILENAME = "threshold_income_tercile_interaction.csv"
THRESHOLD_REGIME_PANEL_FILENAME = "threshold_regime_panel.parquet"
THRESHOLD_REGIME_PANEL_FS_FILENAME = "threshold_regime_panel_fully_switching.parquet"
# Own-threshold regime panels for the intensive-margin outcomes (CDI/DII),
# emitted by the Extension-9 first-class own-threshold analysis -- the direct
# analogues of the two CER panels above, one per outcome (see
# _own_threshold_first_class()). {outcome} is the outcome column name (CDI/DII).
THRESHOLD_REGIME_PANEL_OUTCOME_TMPL = "threshold_regime_panel_{outcome}.parquet"
THRESHOLD_REGIME_PANEL_OUTCOME_FS_TMPL = "threshold_regime_panel_{outcome}_fully_switching.parquet"

AttritionLog = List[Tuple[str, str, int, int]]
Scope = Union[str, List[str]]


# =============================================================
# SCOPE HELPERS (ANALYSIS_STATES / REPORT_SCOPES / PRIMARY_SCOPE)
# =============================================================

def _scope_label(scope: Scope) -> str:
    """
    Human-readable, order-independent label for one REPORT_SCOPES/
    PRIMARY_SCOPE entry -- used as the "scope" column in
    threshold_estimates.csv and as the dict key tying PRIMARY_SCOPE back to
    its row in the REPORT_SCOPES loop.
    """
    if scope == "NATIONAL":
        return "NATIONAL"
    if isinstance(scope, str):
        return scope
    return "+".join(sorted(scope))


def _scope_mask(df: pd.DataFrame, scope: Scope) -> "pd.Series[bool]":
    """Boolean row mask for one REPORT_SCOPES/PRIMARY_SCOPE entry, aligned
    to *df* (which must have a propertyState column)."""
    if scope == "NATIONAL":
        return pd.Series(True, index=df.index)
    states = [scope] if isinstance(scope, str) else list(scope)
    return df["propertyState"].isin(states)


def _expand_report_scopes(df: pd.DataFrame) -> List[Scope]:
    """
    Expand the literal "EACH_STATE" sentinel in REPORT_SCOPES into one
    single-state scope per state actually PRESENT in *df* -- e.g. to run a
    separate existence test/tau_hat for every state in the country, set
    ANALYSIS_STATES="ALL" and put "EACH_STATE" in REPORT_SCOPES, rather than
    hardcoding a 50-state list that could drift from what the data actually
    covers (07_acs_nfip_match.py's ACS join drops CT, see its module docstring).
    Other REPORT_SCOPES entries (single states, combined-state lists,
    "NATIONAL") pass through unchanged.
    """
    expanded: List[Scope] = []
    for scope in REPORT_SCOPES:
        if scope == "EACH_STATE":
            expanded.extend(sorted(df["propertyState"].unique()))
        else:
            expanded.append(scope)
    return expanded


def _validate_scopes() -> None:
    """
    Defensive config check, run once at the start of main(): every state
    named in REPORT_SCOPES/PRIMARY_SCOPE must actually be loaded by Step A
    (ANALYSIS_STATES), and PRIMARY_SCOPE must be one of REPORT_SCOPES --
    otherwise the rest of the pipeline (CDI/DII imposition, Holm correction,
    HBS, ...) has no row to key off of, or a scope silently resolves to an
    empty sample instead of erroring. "EACH_STATE" is exempted from both
    checks: it expands dynamically against whatever ANALYSIS_STATES actually
    loads (_expand_report_scopes(), called later once the panel exists), so
    its membership can't be verified from config alone.
    """
    primary_label = _scope_label(PRIMARY_SCOPE)
    has_each_state = "EACH_STATE" in REPORT_SCOPES
    scope_labels = [_scope_label(s) for s in REPORT_SCOPES if s != "EACH_STATE"]
    primary_is_single_state = isinstance(PRIMARY_SCOPE, str) and PRIMARY_SCOPE not in ("NATIONAL", "EACH_STATE")
    if primary_label not in scope_labels and not (has_each_state and primary_is_single_state):
        raise ValueError(
            f"PRIMARY_SCOPE={PRIMARY_SCOPE!r} (label={primary_label!r}) must be one of "
            f"REPORT_SCOPES={REPORT_SCOPES!r} (labels={scope_labels!r}), or a single state "
            f"covered by an 'EACH_STATE' entry -- add it there."
        )
    if ANALYSIS_STATES == "ALL":
        return
    loaded = set(ANALYSIS_STATES)
    for scope in list(REPORT_SCOPES) + [PRIMARY_SCOPE]:
        if scope == "EACH_STATE":
            continue
        if scope == "NATIONAL":
            raise ValueError(
                "REPORT_SCOPES/PRIMARY_SCOPE includes 'NATIONAL' but ANALYSIS_STATES="
                f"{ANALYSIS_STATES!r} is not 'ALL' -- set ANALYSIS_STATES='ALL' to load "
                "every state's tracts, or remove 'NATIONAL' from the scopes."
            )
        states = [scope] if isinstance(scope, str) else list(scope)
        missing = set(states) - loaded
        if missing:
            raise ValueError(
                f"Scope {scope!r} names state(s) {sorted(missing)} not covered by "
                f"ANALYSIS_STATES={ANALYSIS_STATES!r} -- add them there so their tracts "
                "are actually loaded into the panel."
            )


def _print_scope_table(scope_rows: dict[str, Any], primary_label: str) -> None:
    """
    Aligned, fixed-width table of CER's per-scope Hansen results, sorted by
    p_robust_cluster ascending (most interesting first). REPORT_SCOPES can
    hold anywhere from 3 entries (the default FL/AZ/NATIONAL) to 50+ (the
    "EACH_STATE" sentinel) -- a ragged one-line-per-scope print with
    variable-width numbers is unreadable at that size, so this is the single
    place both the per-scope loop and the H3 summary render that data.
    """
    header = (f"  {'scope':<10} {'n':>8} {'clust':>6} {'tau_hat':>8} "
              f"{'beta_diff':>10} {'p_slope':>8} {'p_cluster':>10}  sig")
    print(header)
    print("  " + "-" * (len(header) - 2))
    ordered = sorted(scope_rows.items(), key=lambda kv: kv[1]["p_robust_cluster"])
    for label, row in ordered:
        sig = "**" if row["p_robust_cluster"] < 0.05 else ("*" if row["p_robust_cluster"] < 0.10 else "")
        marker = " <- PRIMARY_SCOPE" if label == primary_label else ""
        print(f"  {label:<10} {row['n_total']:>8,} {row['n_clusters']:>6} {row['tau_hat']:>8.4f} "
              f"{row['beta_diff']:>+10.3f} {row['p_one_sided']:>8.3f} {row['p_robust_cluster']:>10.3f}  "
              f"{sig:<2}{marker}")
    print(f"  (sig = existence test p_robust_cluster: ** <0.05, * <0.10 -- UNCORRECTED for multiple "
          f"testing across {len(scope_rows)} scopes shown here)")


# =============================================================
# HELPERS (verbatim/near-verbatim from 07_acs_nfip_match.py — see "Deviations" note above)
# =============================================================

def apply_filter(
    df: pd.DataFrame,
    mask: "pd.Series[bool]",
    filter_id: str,
    description: str,
    attrition_log: AttritionLog,
) -> pd.DataFrame:
    """Apply *mask* to *df*, log attrition, and print a summary line. Copy of
    07_acs_nfip_match.py's apply_filter() -- see that file for the parameter docs."""
    n_before = len(df)
    df = df[mask]
    n_removed = n_before - len(df)
    attrition_log.append((filter_id, description, n_removed, len(df)))
    print(f"Filter {filter_id:<3} | {description:<48} "
          f"removed {n_removed:>8,} | remaining {len(df):,}")
    return df


def print_attrition_report(
    attrition_log: AttritionLog,
    n_start: "int | None" = None,
    n_final: "int | None" = None,
    unit: str = "tracts",
) -> None:
    """Print the full attrition report table to stdout. Copy of 07_acs_nfip_match.py's; when
    omitted, n_start/n_final default to the log's own first pre-filter count and last
    remaining count, so the table is internally consistent by construction."""
    if n_start is None:
        n_start = (attrition_log[0][2] + attrition_log[0][3]) if attrition_log else 0
    if n_final is None:
        n_final = attrition_log[-1][3] if attrition_log else n_start
    w = 100
    print(f"\n{'=' * w}")
    print(f"{'ATTRITION REPORT':^{w}}")
    print(f"{'=' * w}")
    print(f"  Starting sample: {n_start:,} {unit}")
    print(f"{'=' * w}")
    print(f"  {'Filter':<8} {'Description':<50} {'Removed':>10} "
          f"{'% of Start':>11} {'Remaining':>12} {'% of Start':>11}")
    print(f"  {'-' * 96}")
    for fid, desc, removed, remaining in attrition_log:
        pct_removed   = 100 * removed   / n_start if n_start else 0.0
        pct_remaining = 100 * remaining / n_start if n_start else 0.0
        print(f"  {fid:<8} {desc:<50} {removed:>10,} "
              f"{pct_removed:>10.4f}% {remaining:>12,} {pct_remaining:>10.2f}%")
    print(f"  {'-' * 96}")
    total_removed = n_start - n_final
    print(f"  {'Total':<8} {'':<50} {total_removed:>10,} "
          f"{100 * total_removed / n_start if n_start else 0:>10.2f}% "
          f"{n_final:>12,} {100 * n_final / n_start if n_start else 0:>10.2f}%")
    print(f"{'=' * w}")


def normal_cdf(z: float) -> float:
    """Standard normal CDF via math.erf (stdlib) -- this project avoids a
    scipy dependency throughout (see 11_SQ3_statecomparison.py's
    test_state_rank_eal_correlation docstring); the one place this script
    needs a parametric reference distribution (the cluster-robust one-sided
    slope test, Hansen's Lemma A.12) uses this instead of scipy.stats.norm."""
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def chi2_sf(stat: float, df: int) -> float:
    """
    Upper tail P(chi2_df > stat), from math.lgamma -- this project carries no
    scipy dependency (see normal_cdf above), and the one multi-degree-of-freedom
    test here (switching_restriction_wald) needs a chi-square reference.

    This is the regularised upper incomplete gamma Q(df/2, stat/2): the series
    for the lower branch when stat/2 < df/2 + 1, and the modified-Lentz
    continued fraction for the upper branch otherwise -- the standard split,
    because each expansion converges only on one side.

    Rationale: no Hansen analogue -- a reference distribution, not an estimator.
    """
    # PROVENANCE: no Hansen analogue — own addition (chi-square tail, stdlib only).
    if not np.isfinite(stat) or stat < 0.0 or df <= 0:
        return float("nan")
    a, x = df / 2.0, stat / 2.0
    if x == 0.0:
        return 1.0
    log_prefactor = -x + a * math.log(x) - math.lgamma(a)
    if x < a + 1.0:                          # series for P(a, x); Q = 1 - P
        term = total = 1.0 / a
        for n in range(1, 10_001):
            term *= x / (a + n)
            total += term
            if abs(term) < abs(total) * 1e-16:
                break
        return float(min(max(1.0 - total * math.exp(log_prefactor), 0.0), 1.0))
    tiny = 1e-300                            # continued fraction for Q(a, x)
    b, c, d = x + 1.0 - a, 1.0 / tiny, 1.0 / (x + 1.0 - a)
    h = d
    for i in range(1, 10_001):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        d = d if abs(d) >= tiny else tiny
        c = b + an / c
        c = c if abs(c) >= tiny else tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-16:
            break
    return float(min(max(h * math.exp(log_prefactor), 0.0), 1.0))


def holm_correction(pvalues: dict[str, float]) -> dict[str, float]:
    """
    Holm step-down correction across a fixed, small set of one-sided p-values.

    Rationale: no Hansen analogue. His single-application code never controls a
    family-wise error rate; this script tests CER/CDI/DII jointly, so existence
    and slope tests are Holm-corrected across the three outcomes.

    Parameters
    ----------
    pvalues : dict[str, float]
        Mapping test name -> raw one-sided p-value.

    Returns
    -------
    dict[str, float]
        Mapping test name -> Holm-adjusted p-value (monotone non-decreasing
        in the sorted order, capped at 1.0).
    """
    # PROVENANCE: no Hansen analogue — own addition; see "Rationale" above.
    items = sorted(pvalues.items(), key=lambda kv: kv[1])
    m = len(items)
    adjusted = {}
    running_max = 0.0
    for i, (name, p) in enumerate(items):
        val = min((m - i) * p, 1.0)
        running_max = max(running_max, val)
        adjusted[name] = running_max
    return adjusted


# =============================================================
# STEP D (core) — Hansen (2000)/(1996) concentration estimator
# =============================================================

class ThresholdSampleTooThin(ValueError):
    """
    Raised when a subsample cannot support the requested spec/grid (e.g. the
    trimmed grid is empty, or a regime WLS is singular for want of degrees of
    freedom). This is a REPORTABLE data limitation, distinct from a genuine
    coding error that also happens to raise ValueError -- the per-scope loops
    catch only this type, so a real bug propagates instead of masquerading as
    "scope too thin for the spec".
    """


def _null_design(q: np.ndarray, X: np.ndarray) -> np.ndarray:
    """The no-threshold design [1, q, X] (or [1, q] when there are no
    controls). Single source for fit_null_model(),
    _prepare_incremental_concentration(), and _switching_regressors()'s
    fully_switching branch, so the null-design column order can never drift
    between them."""
    ones = np.ones_like(q)
    return np.column_stack([ones, q, X]) if X.size else np.column_stack([ones, q])


def _coef_getter(names: List[str], coef: np.ndarray):
    """Return f(name) -> fitted coefficient by name, for a fit_regime_wls()
    (names, coef) pair. Replaces the several hand-rolled `_pc/_fc/_sc`
    closures that indexed `coef[names.index(nm)]` inline."""
    return lambda nm: float(coef[names.index(nm)])


def _design_matrix(q: np.ndarray, X: np.ndarray, gamma: float, spec: str) -> Tuple[np.ndarray, List[str]]:
    """
    Build the regime-switching design matrix at threshold *gamma*.

    spec="switching_intercept" (default): only the intercept and the FIAR
    slope switch; controls X have one common coefficient across regimes
    (partial structural change) -- chosen to economize on degrees of freedom
    (important for the AZ-only robustness sample, n~544) and because the
    substantive H3 question is about the FIAR-outcome slope specifically.

    spec="common_intercept": single shared intercept, only the FIAR slope
    switches; the implied level jump is forced to (beta2-beta1)*gamma.

    spec="fully_switching": Hansen's OWN empirical specification as
    distributed in thr_est.R/growth.R -- ALL coefficients, including every
    control, switch between regimes (two fully independent WLS fits per
    regime). Not the default here (see spec="switching_intercept" above),
    but available for a direct robustness comparison against Hansen's exact
    published model.

    Deviation from Hansen: his distributed code only ever builds the
    fully_switching design (two independent per-regime regressions, growth.R
    L72); the primary "switching_intercept" and the "common_intercept" specs
    add PARTIAL structural change (only the intercept and FIAR slope switch,
    controls share one coefficient), which his code has no analogue for.
    """
    # PROVENANCE: Hansen thr_est.R L146-157, growth.R L72 (fully_switching) — generalised; see "Deviation" above.
    # Two complementary indicators computed directly (not d2=1-d1) -- q is
    # always finite here (validated upstream by drop_incomplete()), so
    # <=/> exactly partition every row; this also sidesteps a numpy-stub
    # typing gap pyright has for "float - ndarray" (vs. the well-typed
    # "ndarray <comparison>", used for both indicators here).
    d1 = (q <= gamma).astype(float)
    d2 = (q > gamma).astype(float)
    x_names = (CONTROL_COLS if X.size and X.shape[1] == len(CONTROL_COLS)
               else [f"x{i}" for i in range(X.shape[1])])
    Zmat: np.ndarray  # 'Zmat' not 'Z': pyright's uppercase-single-letter = constant heuristic flags reassigned 'Z'
    if spec == "switching_intercept":
        Z_switch = np.column_stack([d1, d2, d1 * q, d2 * q])
        names = ["alpha1", "alpha2", "beta1", "beta2"]
        if X.size:
            Zmat = np.column_stack([Z_switch, X])
            names = names + list(x_names)
        else:
            Zmat = Z_switch
    elif spec == "common_intercept":
        Z_switch = np.column_stack([np.ones_like(q), d1 * q, d2 * q])
        names = ["alpha", "beta1", "beta2"]
        if X.size:
            Zmat = np.column_stack([Z_switch, X])
            names = names + list(x_names)
        else:
            Zmat = Z_switch
    elif spec == "fully_switching":
        Z_switch = np.column_stack([d1, d2, d1 * q, d2 * q])
        names = ["alpha1", "alpha2", "beta1", "beta2"]
        if X.size:
            Z_x = np.column_stack([d1[:, None] * X, d2[:, None] * X])
            Zmat = np.column_stack([Z_switch, Z_x])
            names = names + [f"{c}_1" for c in x_names] + [f"{c}_2" for c in x_names]
        else:
            Zmat = Z_switch
    else:
        raise ValueError(f"Unknown spec: {spec}")
    return Zmat, names


def _regime_difference(q: np.ndarray, X: np.ndarray, coef: np.ndarray, spec: str) -> np.ndarray:
    """
    x_i'(theta1 - theta2) for every observation i -- the "regime-difference
    fitted value" Hansen's eta_hat^2 formula needs (thr_est.R, h==1 block:
    r1 <- (x %*% (beta1-beta2))^2). Computed generically for any spec by
    evaluating the SAME fitted *coef* vector twice: once with every
    observation forced into regime 1 (gamma=+inf) and once forced into
    regime 2 (gamma=-inf). Any column shared across regimes (e.g. the
    common controls under spec="switching_intercept") cancels out
    automatically, since it gets the same coefficient either way.

    Deviation from Hansen: he forms x'(beta1-beta2) directly from his two
    per-regime coefficient vectors (thr_est.R L185, r1<-(x%*%(beta1-beta2))^2);
    here the same difference is evaluated generically for ANY spec (including
    the partial-switching specs he has no analogue for) by evaluating one fitted
    coef vector under gamma=+inf and gamma=-inf.
    """
    # PROVENANCE: Hansen thr_est.R L185 — generalised; see "Deviation" above.
    Z1, _ = _design_matrix(q, X, float("inf"), spec)
    Z2, _ = _design_matrix(q, X, float("-inf"), spec)
    return Z1 @ coef - Z2 @ coef


def fit_regime_wls(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray,
    gamma: float, spec: str,
) -> dict[str, Any]:
    """
    Fit the two-regime model at threshold *gamma* by weighted least squares
    (closed-form normal equations -- not lstsq/SVD -- for speed: this is
    called inside the grid search and the existence-test bootstrap, so it
    runs O(grid_size x n_boot) times).

    Regime 1 (q <= gamma): y = alpha1 + beta1*q + X'g + e
    Regime 2 (q >  gamma): y = alpha2 + beta2*q + X'g + e   (spec="switching_intercept")
    or a single alpha shared across regimes (spec="common_intercept").

    Returns
    -------
    dict with keys: coef (np.ndarray), names (list[str]), Z (design matrix),
    fitted, resid, sse (weighted SSE = sum w_i*resid_i^2), d (regime-1 mask).

    Deviation from Hansen: he fits two separate UNWEIGHTED OLS regressions, one
    per regime (thr_est.R L146-176); this fits ONE stacked regime design by
    weighted least squares (policy WLS primary), which also covers the
    partial-switching specs his per-regime code cannot express.
    """
    # PROVENANCE: Hansen thr_est.R L146-176 — generalised; see "Deviation" above.
    Z, names = _design_matrix(q, X, gamma, spec)
    sw = np.sqrt(w)
    Zw = Z * sw[:, None]
    yw = y * sw
    ZtWZ = Zw.T @ Zw
    ZtWy = Zw.T @ yw
    coef = np.linalg.solve(ZtWZ, ZtWy)
    fitted = Z @ coef
    resid = y - fitted
    sse = float(np.sum(w * resid ** 2))
    d = (q <= gamma).astype(float)
    return {"coef": coef, "names": names, "Z": Z, "fitted": fitted,
            "resid": resid, "sse": sse, "d": d}


def fit_null_model(y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray) -> dict[str, Any]:
    """Fit the no-threshold null model y = alpha + beta*q + X'g + e by WLS.

    Deviation from Hansen: his global no-threshold fit (thr_est.R L102-106) is
    unweighted OLS; this is the same fit by policy-weighted WLS."""
    # PROVENANCE: Hansen thr_est.R L102-106 — generalised; see "Deviation" above.
    Z = _null_design(q, X)
    sw = np.sqrt(w)
    Zw = Z * sw[:, None]
    yw = y * sw
    coef = np.linalg.solve(Zw.T @ Zw, Zw.T @ yw)
    fitted = Z @ coef
    resid = y - fitted
    sse = float(np.sum(w * resid ** 2))
    return {"coef": coef, "Z": Z, "fitted": fitted, "resid": resid, "sse": sse}


def build_threshold_grid(
    q: np.ndarray, w: np.ndarray,
    trim_fraction: float, max_points: int, min_regime_frac: float,
) -> np.ndarray:
    """
    Step D grid construction: candidate gamma values are the unique q values
    in the policy-weighted central [trim_fraction, 1-trim_fraction] interval
    (Hansen Assumption 1.8 needs gamma restricted to a proper subset of the
    support); if more than *max_points* unique values fall in that interval,
    fall back to an evenly-spaced policy-weighted quantile grid of that size.
    Candidates violating MIN_REGIME_FRAC in either regime are dropped.

    Deviation from Hansen: three departures from his distributed code, none a
    correction of it.
      (1) His test code (thr_test.R L88, thr_het.R L110) trims on the UNWEIGHTED
          cumulative observation count; here the [trim, 1-trim] cut is taken on
          the POLICY-WEIGHTED q distribution, matching the WLS weighting.
      (2) His ESTIMATION code (thr_est.R L113, L135) does not trim the grid at
          all -- it searches every unique q, guarded only by a degrees-of-freedom
          condition. Here the trimmed grid is used for estimation as well as
          testing. This is CONSISTENT WITH HIS THEORY, not a fix of his code:
          Hansen (2000) Assumption 1.8 requires gamma restricted to a proper
          compact subset of the support for the limit theory to hold, which the
          trimmed grid enforces directly.
      (3) An APPROXIMATION he does not make: when more than *max_points* unique q
          fall in range, the grid is capped at GRID_MAX_POINTS evenly-spaced
          policy-weighted quantiles rather than searching every unique value
          (bites on NATIONAL, n~36,500 with far more than 300 distinct FIAR).

    Returns
    -------
    np.ndarray
        Sorted, unique candidate gamma values.
    """
    # PROVENANCE: Hansen thr_test.R L88, thr_het.R L110 — generalised; see "Deviation" above.
    # QUANTILE ENGINE (changed 2026-07-29, preregistration entry 3): both calls
    # below take their quantiles from core_stats.weighted_quantiles, the project's
    # canonical implementation, which sorts with a stable mergesort. They used to
    # call policy_weighted_quantiles, whose np.argsort defaults to an UNSTABLE
    # sort: among tracts sharing a value of q the tie order was undetermined, and
    # np.cumsum(w) — and therefore the trim bounds and the candidate grid —
    # followed it, making the grid a property of the numpy version rather than of
    # the data. Both take levels IN PERCENT and share one midpoint-interpolation
    # definition, so the substitution changes the tie order and nothing else.
    lo, hi = core_stats.weighted_quantiles(q, w, [100 * trim_fraction, 100 * (1 - trim_fraction)])
    in_range = (q >= lo) & (q <= hi)
    candidates = np.unique(q[in_range])
    if len(candidates) > max_points:
        levels = np.linspace(100 * trim_fraction, 100 * (1 - trim_fraction), max_points)
        candidates = np.unique(np.array(core_stats.weighted_quantiles(q, w, list(levels))))

    total_w = w.sum()
    keep = []
    for g in candidates:
        share_low = w[q <= g].sum() / total_w
        if min_regime_frac <= share_low <= 1.0 - min_regime_frac:
            keep.append(g)
    return np.array(sorted(keep))


def _switching_regressors(q: np.ndarray, X: np.ndarray, spec: str) -> np.ndarray:
    """
    The subset U of the null design [1,q,X] whose coefficients switch
    between regimes -- U=[1,q] for "switching_intercept", U=[q] for
    "common_intercept", U=[1,q,X] (=the full null design) for
    "fully_switching". Used by _prepare_incremental_concentration(); must
    stay consistent with _design_matrix()'s per-spec column choices.

    Rationale: no Hansen analogue. His concentration always switches the full
    design (U=Z implicitly); isolating the switching subset U is what lets the
    FWL-generalised concentration/score below cover the partial-switching specs.
    """
    # PROVENANCE: no Hansen analogue — own addition; see "Rationale" above.
    if spec == "switching_intercept":
        return np.column_stack([np.ones_like(q), q])
    if spec == "common_intercept":
        return q[:, None]
    if spec == "fully_switching":
        return _null_design(q, X)
    raise ValueError(f"Unknown spec: {spec}")


def _prepare_incremental_concentration(
    q: np.ndarray, X: np.ndarray, w: np.ndarray, spec: str, grid: np.ndarray,
) -> dict[str, Any]:
    """
    Precompute everything _incremental_sse_sequence() needs that does NOT
    depend on y -- sort order, the switching regressors U, the (weighted)
    null-design Gram inverse, and grid cutoff indices. None of this changes
    across bootstrap replicates (only y does), so it is computed once and
    reused for every replicate in existence_test(), rather than redone
    O(n_boot) times.

    Deviation from Hansen: he accumulates the concentration sums incrementally
    in a single q-sorted pass (thr_est.R L122-139, thr_test.R L104-118); this
    precomputes the y-INDEPENDENT pieces of that pass (sort order, switching
    subset U, null-design Gram inverse, grid cutoffs) once so every bootstrap
    replicate reuses them -- a caching split his single-run code has no need for.
    """
    # PROVENANCE: Hansen thr_est.R L122-139, thr_test.R L104-118 — generalised; see "Deviation" above.
    Z_common = _null_design(q, X)
    U = _switching_regressors(q, X, spec)
    order = np.argsort(q)
    Z_sorted, U_sorted, w_sorted = Z_common[order], U[order], w[order]
    sw_sorted = np.sqrt(w_sorted)
    Zw_sorted = Z_sorted * sw_sorted[:, None]
    mi = np.linalg.inv(Zw_sorted.T @ Zw_sorted)
    return {
        "Z_sorted": Z_sorted, "U_sorted": U_sorted, "w_sorted": w_sorted,
        "sw_sorted": sw_sorted, "Zw_sorted": Zw_sorted, "mi": mi, "order": order,
        "cutoff_idx": np.searchsorted(q[order], grid, side="right"),
    }


def _incremental_sse_sequence(prep: dict[str, Any], y: np.ndarray) -> Tuple[np.ndarray, float]:
    """
    SSE(gamma) for every gamma in the grid *prep* was built for, via Hansen's
    concentration trick (thr_est.R/thr_test.R), generalised through the
    Frisch-Waugh-Lovell theorem to any spec -- not just his own
    fully_switching case, where U equals the full null design and this
    reduces exactly to his one-term formula.

    Deviation from Hansen: his one-term concentration formula assumes the whole
    design switches; the FWL derivation below (concentrating out the common
    columns first) reproduces his SSE(gamma) exactly when U=Z and extends it to
    the partial-switching specs, under WLS.

    The model y = Z_common'theta + d*U'delta + e (d=1{q<=gamma}, U is the
    switching-coefficient subset of Z_common=[1,q,X] -- see
    _switching_regressors()) has
        SSE(gamma) = SSE_null - sume_U(gamma)' @ mmi(gamma)^-1 @ sume_U(gamma)
        mmi(gamma) = mm_U(gamma) - mm_ZU(gamma)' @ mi @ mm_ZU(gamma)
    where mi = (Z_common'WZ_common)^-1 (global) and, cumulatively over the
    LOW regime (q_i<=gamma):
        sume_U(gamma) = sum w_i*U_i*e_null_i
        mm_U(gamma)   = sum w_i*U_i*U_i'
        mm_ZU(gamma)  = sum w_i*Z_common_i*U_i'
    Swept ONCE through q-sorted data (each row's contribution added exactly
    once, as gamma increases through the grid) -- O(n + grid), not
    O(grid x n) like looping fit_regime_wls() over the grid. Verified to
    match that brute-force loop exactly (see test_threshold.py).

    Parameters
    ----------
    prep : dict
        Output of _prepare_incremental_concentration() for this q, X, w,
        spec, grid (y-independent, reusable across replicates).
    y : np.ndarray
        Outcome vector, in the SAME row order prep was built from (i.e. not
        pre-sorted by the caller -- this function sorts it internally using
        prep["order"]).

    Returns
    -------
    tuple[np.ndarray, float]
        (sse_seq, sse_null) -- sse_seq has one entry per grid point (same
        order as prep["cutoff_idx"]); sse_null is the no-threshold model's
        SSE for this y (needed by existence_test()'s bootstrap loop, which
        would otherwise have to refit the null model separately).
    """
    # PROVENANCE: Hansen thr_est.R L122-139, thr_test.R L104-118 — generalised; see "Deviation" above.
    Z_sorted, U_sorted, w_sorted = prep["Z_sorted"], prep["U_sorted"], prep["w_sorted"]
    sw_sorted, Zw_sorted, mi = prep["sw_sorted"], prep["Zw_sorted"], prep["mi"]
    cutoff_idx, order = prep["cutoff_idx"], prep["order"]

    y_sorted = y[order]
    null_coef = mi @ (Zw_sorted.T @ (y_sorted * sw_sorted))
    e_sorted = y_sorted - Z_sorted @ null_coef
    sse_null = float(np.sum(w_sorted * e_sorted ** 2))

    we = w_sorted * e_sorted
    wU = U_sorted * w_sorted[:, None]
    k_U = U_sorted.shape[1]
    acc_sume = np.zeros(k_U)
    acc_mmU = np.zeros((k_U, k_U))
    acc_mmZU = np.zeros((Z_sorted.shape[1], k_U))
    sse_seq = np.empty(len(cutoff_idx))
    pos = 0
    for i, cutoff in enumerate(cutoff_idx):
        if cutoff > pos:
            chunk = slice(pos, cutoff)
            acc_sume = acc_sume + U_sorted[chunk].T @ we[chunk]
            acc_mmU = acc_mmU + wU[chunk].T @ U_sorted[chunk]
            acc_mmZU = acc_mmZU + Z_sorted[chunk].T @ wU[chunk]
            pos = cutoff
        mmi = acc_mmU - acc_mmZU.T @ mi @ acc_mmZU
        try:
            sse_seq[i] = sse_null - float(acc_sume @ np.linalg.solve(mmi, acc_sume))
        except np.linalg.LinAlgError:
            sse_seq[i] = sse_null  # degenerate split -- no detectable improvement
    return sse_seq, sse_null


def estimate_threshold(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray,
    grid: np.ndarray, spec: str,
) -> Tuple[float, np.ndarray, dict[str, Any]]:
    """
    Step D: tau_hat = argmin SSE(gamma) over *grid* (Hansen 2000, Section 2 --
    concentration), via the fast incremental formula
    (_incremental_sse_sequence()) -- then ONE final fit_regime_wls() call at
    tau_hat for the actual coefficients/residuals (the grid sweep itself
    never needs them). Returns (tau_hat, sse_sequence, fit_at_tau_hat).
    """
    # PROVENANCE: Hansen thr_est.R L141-143 — implemented as published (argmin SSE over the grid).
    prep = _prepare_incremental_concentration(q, X, w, spec, grid)
    sse_seq, _ = _incremental_sse_sequence(prep, y)
    i_star = int(np.argmin(sse_seq))
    tau_hat = float(grid[i_star])
    fit_at_tau = fit_regime_wls(y, q, X, w, tau_hat, spec)
    return tau_hat, sse_seq, fit_at_tau


def cluster_robust_vcov(Z: np.ndarray, resid: np.ndarray, w: np.ndarray, cluster_ids: np.ndarray) -> Tuple[np.ndarray, int]:
    """
    CR1 cluster-robust sandwich covariance for a WLS fit:
        V = c * (Z'WZ)^-1 [sum_g s_g s_g'] (Z'WZ)^-1
    with s_g = sum over obs in cluster g of w_i * Z_i * resid_i, and the
    standard small-sample correction c = (G/(G-1)) * ((n-1)/(n-k)).

    Returns
    -------
    tuple[np.ndarray, int]
        (vcov, n_clusters)

    Rationale: no Hansen analogue. His code has no cluster-robust covariance at
    all (his cross-country application has no within-cluster correlation); this
    CR1 sandwich handles the county-level spatial correlation in this data and
    carries the small-sample factor his HC0 sandwich omits.
    """
    # PROVENANCE: no Hansen analogue — own addition; see "Rationale" above.
    sw = np.sqrt(w)
    Zw = Z * sw[:, None]
    bread = np.linalg.inv(Zw.T @ Zw)
    score = Z * (w * resid)[:, None]
    k = Z.shape[1]
    n = Z.shape[0]
    # Cluster score sums s_g = sum_{i in g} w_i Z_i resid_i, accumulated in ONE
    # pass via integer cluster codes (np.add.at), then meat = sum_g s_g s_g' =
    # S'S. Equivalent to the per-cluster boolean-scan loop but O(n k) not
    # O(G n k) -- matters for NATIONAL (~36.5k tracts x thousands of counties).
    codes = np.unique(cluster_ids, return_inverse=True)[1]
    G = int(codes.max()) + 1
    S = np.zeros((G, k))
    np.add.at(S, codes, score)
    meat = S.T @ S
    dof_corr = (G / (G - 1)) * ((n - 1) / (n - k)) if G > 1 and n > k else 1.0
    vcov = dof_corr * bread @ meat @ bread
    return vcov, G


def slope_inference(fit: dict[str, Any], vcov: np.ndarray, tau_hat: float, spec: str) -> dict[str, Any]:
    """
    Step D, Section 4.5: one-sided test (beta2 > beta1) plus the primary two-sided
    regime-difference test, and the implied level discontinuity at tau_hat
    with its delta-method SE, using cluster-robust covariance. Treating
    tau_hat as known is justified by Hansen's Lemma A.12 (slopes are
    asymptotically normal "as if gamma were known") -- this slightly
    under-represents threshold uncertainty; the LR confidence interval
    (lr_sequence_and_ci) is the honest accounting of where tau* actually sits.

    Rationale: no Hansen analogue. His thr_est.R reports per-regime coefficient
    confidence REGIONS (L223-266), not a slope-DIFFERENCE test or a level-jump
    contrast; both delta-method contrasts here (Delta-beta and the discontinuity
    at tau_hat) are this script's own, on the cluster-robust covariance, with the
    as-if-gamma-known step licensed by his Lemma A.12.
    """
    # PROVENANCE: no Hansen analogue — own addition; see "Rationale" above.
    names = fit["names"]
    coef = fit["coef"]
    i_b1, i_b2 = names.index("beta1"), names.index("beta2")
    beta1, beta2 = float(coef[i_b1]), float(coef[i_b2])
    diff = beta2 - beta1
    var_diff = vcov[i_b2, i_b2] + vcov[i_b1, i_b1] - 2 * vcov[i_b1, i_b2]
    se_diff = float(np.sqrt(max(var_diff, 0.0)))
    z = diff / se_diff if se_diff > 0 else np.nan
    p_one_sided = 1.0 - normal_cdf(z) if np.isfinite(z) else np.nan
    p_two_sided = 2.0 * (1.0 - normal_cdf(abs(z))) if np.isfinite(z) else np.nan

    k = len(coef)
    c = np.zeros(k)
    if spec in ("switching_intercept", "fully_switching"):
        i_a1, i_a2 = names.index("alpha1"), names.index("alpha2")
        alpha1, alpha2 = float(coef[i_a1]), float(coef[i_a2])
        discontinuity = (alpha2 - alpha1) + diff * tau_hat
        c[i_a1], c[i_a2], c[i_b1], c[i_b2] = -1.0, 1.0, -tau_hat, tau_hat
    else:  # common_intercept: jump is forced to (beta2-beta1)*gamma
        discontinuity = diff * tau_hat
        c[i_b1], c[i_b2] = -tau_hat, tau_hat
    se_discontinuity = float(np.sqrt(max(c @ vcov @ c, 0.0)))

    return {
        "alpha1": float(coef[names.index("alpha1")]) if "alpha1" in names else float(coef[names.index("alpha")]),
        "alpha2": float(coef[names.index("alpha2")]) if "alpha2" in names else float(coef[names.index("alpha")]),
        "beta1": beta1, "beta2": beta2, "beta_diff": diff, "beta_diff_se": se_diff,
        "p_one_sided": p_one_sided, "p_two_sided": p_two_sided,
        "discontinuity": discontinuity, "discontinuity_se": se_discontinuity,
    }


def switching_restriction_wald(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray,
    cluster_ids: np.ndarray, tau_hat: float,
) -> dict[str, Any]:
    """
    Cluster-robust Wald test of the restriction the PRIMARY SPEC imposes.

    In Hansen's own notation (2000, eq. (3), p. 577) the model is

        y_i = theta' x_i + delta' x_i(gamma) + e_i

    with delta the threshold effect. H3_PRIMARY_SPEC ("switching_intercept")
    sets delta = 0 for the four controls -- homeownership, poverty, SFHA share,
    pre-FIRM share keep ONE common coefficient across regimes -- and leaves it
    free for the intercept and FIAR. Hansen states on p. 577 that his results
    generalise to exactly this case ("only a subset of parameters switch between
    regimes"), so the choice is licensed by his theory. It is also a TESTABLE
    RESTRICTION, and this reports whether the data contradict it: fit the
    unrestricted fully_switching design at tau_hat and test

        H0: delta_control = 0 for all four controls   (4 restrictions)

    as W = (C b)' (C V C')^-1 (C b) with V the CR1 cluster-robust covariance from
    cluster_robust_vcov() -- the same covariance estimator used everywhere else
    in this file, not a second one -- and W ~ chi2(4) under H0.

    CONDITIONAL ON tau_hat. This is an AS-IF-TAU-KNOWN test, in the same class
    as slope_inference()'s conditional p-value, which the module keeps "as a
    documented technical value": it treats the estimated threshold as if it were
    the true one and so under-represents threshold uncertainty. Read the two the
    same way.

    IT ENTERS NO VERDICT. assign_h3_verdict() does not see it. The test says
    whether the data contradict the restriction, NOT whether H3 holds, and it
    does not select the specification -- the primary spec is fixed.

    Returns NaN statistics when there are no controls to restrict, when the spec
    imposes nothing (fully_switching), or when the restricted covariance is
    singular.

    Rationale: no Hansen analogue. His distributed code only ever fits the
    fully-switching design, so it has no restriction to test; the contrast and
    its cluster-robust covariance are this script's own.
    """
    # PROVENANCE: no Hansen analogue — own addition; see "Rationale" above.
    nan = float("nan")
    blank = {"switching_restriction_wald_conditional": nan,
             "switching_restriction_df": 0,
             "switching_restriction_p_conditional": nan}
    if X.size == 0 or X.shape[1] == 0:
        return blank
    try:
        fit = fit_regime_wls(y, q, X, w, tau_hat, "fully_switching")
        vcov, _ = cluster_robust_vcov(fit["Z"], fit["resid"], w, cluster_ids)
    except np.linalg.LinAlgError:
        return blank
    names = fit["names"]
    # The regime-1 control columns are exactly the names ending in "_1"
    # (_design_matrix's fully_switching branch); "alpha1"/"beta1" end in "1"
    # without the underscore, so they cannot be picked up here by accident.
    ctrl_1 = [nm for nm in names if nm.endswith("_1")]
    if not ctrl_1:
        return blank
    C = np.zeros((len(ctrl_1), len(names)))
    for i, nm in enumerate(ctrl_1):
        C[i, names.index(nm)] = 1.0
        C[i, names.index(f"{nm[:-2]}_2")] = -1.0
    delta = C @ fit["coef"]
    var_delta = C @ vcov @ C.T
    try:
        stat = float(delta @ np.linalg.solve(var_delta, delta))
    except np.linalg.LinAlgError:
        return blank
    df = len(ctrl_1)
    return {"switching_restriction_wald_conditional": stat,
            "switching_restriction_df": df,
            "switching_restriction_p_conditional": chi2_sf(stat, df)}


def _cumulative_low_regime_sums(
    Z_sorted: np.ndarray, U_sorted: np.ndarray, w_sorted: np.ndarray, e_sorted: np.ndarray,
    cluster_codes_sorted: np.ndarray, n_clusters: int, cutoff_idx: np.ndarray,
) -> Tuple[List[np.ndarray], List[np.ndarray], np.ndarray]:
    """
    Single sorted-by-q pass accumulating the running sums _sup_lm_cluster()
    needs at every grid cutoff -- the incremental-update pattern Hansen's
    own code uses for mm()/mmi() (thr_test.R/thr_het.R), generalised here
    to (1) a switching-regressor subset U of the full null design
    Z=[1,q,X] -- not just his own implicit fully_switching case, where
    U=Z -- and (2) genuine multi-observation CLUSTERS (his per-observation
    "unit" is always entirely on one side of gamma; a cluster generally is
    not, see _sup_lm_cluster()'s docstring for why that distinction matters).

    Returns
    -------
    tuple[list[np.ndarray], list[np.ndarray], np.ndarray]
        (MMZU_seq, V_seq, U_full):
          MMZU_seq[i] = sum_{q<=gamma_i} w*Z*U'                              (k_Z,k_U)
          V_seq[i]    = sum_{q<=gamma_i} w*U*e, BY CLUSTER                   (n_clusters,k_U)
          U_full      = sum_{ALL obs} w*Z*e, BY CLUSTER (gamma-independent)  (n_clusters,k_Z)

    Deviation from Hansen: his thr_het.R accumulates mm()/vv() incrementally in
    one q-sorted pass (L128-146 quick=1, L176-191 quick=2) over per-observation
    units; this generalises that pass to (1) a switching subset U of the null
    design and (2) genuine multi-observation clusters, keeping per-cluster score
    sums rather than per-observation ones.
    """
    # PROVENANCE: Hansen thr_het.R L128-146, L176-191 — generalised; see "Deviation" above.
    k_Z, k_U = Z_sorted.shape[1], U_sorted.shape[1]
    we = w_sorted * e_sorted
    wU = U_sorted * w_sorted[:, None]

    acc_cluster_U = np.zeros((n_clusters, k_U))
    acc_mmZU = np.zeros((k_Z, k_U))
    MMZU_seq: List[np.ndarray] = []
    V_seq: List[np.ndarray] = []
    pos = 0
    for cutoff in cutoff_idx:
        if cutoff > pos:
            chunk = slice(pos, cutoff)
            np.add.at(acc_cluster_U, cluster_codes_sorted[chunk], (U_sorted[chunk] * we[chunk, None]))
            acc_mmZU = acc_mmZU + Z_sorted[chunk].T @ wU[chunk]
            pos = cutoff
        MMZU_seq.append(acc_mmZU.copy())
        V_seq.append(acc_cluster_U.copy())

    # Full-sample (gamma-independent) cluster sums of w*Z*e -- computed
    # directly over all rows at once, not incrementally (nothing here
    # depends on gamma, unlike MMZU_seq/V_seq above).
    U_full = np.zeros((n_clusters, k_Z))
    np.add.at(U_full, cluster_codes_sorted, Z_sorted * we[:, None])
    return MMZU_seq, V_seq, U_full


def _sup_lm_cluster(
    Z_sorted: np.ndarray, U_sorted: np.ndarray, w_sorted: np.ndarray, e_sorted: np.ndarray,
    cluster_codes_sorted: np.ndarray, n_clusters: int, mi: np.ndarray, cutoff_idx: np.ndarray,
) -> np.ndarray:
    """
    Cluster-robust generalisation of Hansen (1996)/thr_het.R's
    heteroskedasticity-robust sup-LM (score) statistic, generalised along
    TWO axes his own per-observation code does not need to handle:

    Deviation from Hansen: his thr_het.R sandwich (the VV/MM/VI meat, L138) is
    per-observation and HC0; this generalises it along the two axes detailed
    below -- a switching subset U, and true clusters (which introduces the
    cross term his per-observation formula collapses away).

    (1) Spec: the score uses U (the switching-coefficient subset of the
    null design Z=[1,q,X] -- see _switching_regressors()), not always the
    full Z. An earlier version of this function always used Z, which meant
    "supLM"/"p_robust_cluster" silently tested "does everything switch"
    regardless of what spec said -- caught because it returned IDENTICAL
    values across all three specs (see test_threshold.py), which is not
    possible if the test is actually spec-aware.

    (2) Clusters: for each gamma, score(gamma)=sum_{q_i<=gamma} w_i*U_i*e_i
    (the LOW-regime-restricted score); its variance, allowing the
    estimated e_i to come from theta_hat fitted on the FULL null design Z,
    is (by the same Frisch-Waugh-Lovell argument as
    _incremental_sse_sequence(), now applied to a sandwich VARIANCE instead
    of a point SSE reduction), summing per cluster g (u_g=full-sample
    Z-score, v_g(gamma)=low-regime-restricted U-score):
        Var(score(gamma)) = VV(gamma) - VUcross(gamma)' mi MMZU(gamma)
            - MMZU(gamma)' mi VUcross(gamma) + MMZU(gamma)' mi VI mi MMZU(gamma)
        VV(gamma)      = sum_g v_g(gamma) v_g(gamma)'
        VUcross(gamma) = sum_g v_g(gamma) u_g'             <-- see below
        VI             = sum_g u_g u_g'
    Hansen's own thr_het.R formula uses VV(gamma) in place of VUcross(gamma)
    (i.e. assumes they are equal). That holds for his per-observation units,
    where u_g = v_g(gamma) + v_g_complement(gamma) and exactly one of the two
    terms on the right is zero for any single observation -- so
    v_g(gamma)*u_g' collapses to v_g(gamma)*v_g(gamma)' for him. It does NOT
    hold for a genuine multi-observation cluster (e.g. a county) that has
    SOME tracts on each side of gamma: then v_g(gamma) and
    v_g_complement(gamma) are both generally nonzero for the same cluster,
    and the missing cross term is exactly the within-cluster covariance
    between a county's low-regime and high-regime tracts -- the entire
    reason to cluster in the first place. An earlier version of this
    function used Hansen's VV-only formula uncorrected for clusters; the
    corrected formula here uses the true VUcross(gamma) throughout (see
    test_threshold.py's Monte-Carlo calibration check: the uncorrected
    formula over-rejects under a true null with within-cluster-correlated
    errors and clusters straddling gamma, the corrected one does not).

    LM(gamma) = score(gamma)' Var(score(gamma))^-1 score(gamma).
    """
    # PROVENANCE: Hansen thr_het.R L138 — generalised; see "Deviation" above.
    MMZU_seq, V_seq, U_full = _cumulative_low_regime_sums(
        Z_sorted, U_sorted, w_sorted, e_sorted, cluster_codes_sorted, n_clusters, cutoff_idx,
    )
    VI = U_full.T @ U_full
    lm_seq = np.empty(len(cutoff_idx))
    for i in range(len(cutoff_idx)):
        mmZU, V = MMZU_seq[i], V_seq[i]
        VV = V.T @ V
        VUcross = V.T @ U_full
        sume = V.sum(axis=0)
        mmi = VV - VUcross @ mi @ mmZU - mmZU.T @ mi @ VUcross.T + mmZU.T @ mi @ VI @ mi @ mmZU
        try:
            lm_seq[i] = float(sume @ np.linalg.solve(mmi, sume))
        except np.linalg.LinAlgError:
            lm_seq[i] = 0.0
    return lm_seq


def existence_test(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray,
    grid: np.ndarray, spec: str, cluster_ids: np.ndarray,
    n_boot: int, seed: int,
) -> dict[str, Any]:
    """
    Step D, Section 4.3: threshold-EXISTENCE test (Hansen 1996; USED by, not
    contributed by, Hansen 2000 -- see module docstring). H0: no threshold
    (alpha1=alpha2 and beta1=beta2); H1: threshold model. gamma is
    unidentified under H0 (the Davies problem), so critical values come from
    bootstrap, not a standard chi2/F table.

    Two genuinely different test statistics are computed here, mirroring
    Hansen's own two distributed files exactly -- an earlier version of this
    function used the SAME (homoskedastic) F-formula for both and only
    varied the bootstrap's resampling scheme, which is not what Hansen's
    heteroskedasticity-robust test actually is:

      - supF (his thr_test.R): F(gamma) = (SSE_0-SSE(gamma)) / sigma_hat^2,
        sigma_hat^2 = SSE(tau_hat)/n -- valid only under homoskedasticity.
        Bootstrapped via his own shortcut: since F is scale-invariant under
        H0, simulating y* ~ iid N(0,1) on the SAME regressors is a valid
        draw from the asymptotic null distribution -- no residuals needed.
      - supLM (his thr_het.R): a heteroskedasticity-robust SANDWICH SCORE
        statistic -- a different formula, not the supF formula with a
        different bootstrap. His per-observation (HC0) sandwich meat is
        generalised here to a CLUSTER-robust sandwich (county5, see
        build_base_panel()), since
        this data has county-level spatial correlation his cross-country
        application does not. Bootstrapped two ways:
          - "robust_cluster" (PRIMARY): county-block wild bootstrap
            (Rademacher multiplier per cluster).
          - "robust_iid": his own per-observation Gaussian wild bootstrap
            (thr_het.R's quick=2 default), reported alongside
            "robust_cluster" specifically to show how much the cluster
            correction itself moves the p-value.

    Returns
    -------
    dict with keys: supF, p_homosk, supLM, tau_hat_existence,
    p_robust_cluster, p_robust_iid.

    Deviation from Hansen: the supF statistic and its scale-invariant iid-N(0,1)
    bootstrap are as published (thr_test.R L122-128); the supLM meat is
    generalised to clusters (_sup_lm_cluster()) and its PRIMARY bootstrap swapped
    from his per-observation Gaussian wild draw (thr_het.R L197-201, kept as
    p_robust_iid) to a county-block Rademacher multiplier; all three p-values use
    the plus-one Monte-Carlo estimator, not his mean(boot>=obs) (thr_het.R L227).
    """
    # PROVENANCE: Hansen thr_test.R L122-128 (supF, as published), thr_het.R L138-201 (supLM) — generalised; see "Deviation" above.
    n = len(y)
    e0 = fit_null_model(y, q, X, w)["resid"]

    # supF and its bootstrap both use the fast incremental concentration
    # (_prepare_incremental_concentration()/_incremental_sse_sequence()) --
    # mathematically identical to looping fit_regime_wls() over the grid
    # (verified by test_incremental_matches_brute_force), but O(n + grid)
    # per call instead of O(grid x n), which matters here since this runs
    # once for the observed statistic and once per bootstrap replicate.
    # _sup_lm_cluster() below needs the SAME q-sorted null design [1,q,X]
    # and its global Gram inverse -- prep already has both (Z_sorted, mi),
    # so they are reused rather than re-derived a second time.
    prep = _prepare_incremental_concentration(q, X, w, spec, grid)
    sse_seq, sse0 = _incremental_sse_sequence(prep, y)
    i_star = int(np.argmin(sse_seq))
    sigma2 = sse_seq[i_star] / n
    supF = float((-(sse_seq - sse0) / sigma2).max())  # = (sse0-sse_seq)/sigma2; written ndarray-minus-float for numpy-stub typing
    tau_existence = float(grid[i_star])

    order, Z_sorted, U_sorted, w_sorted, mi, cutoff_idx = (
        prep["order"], prep["Z_sorted"], prep["U_sorted"], prep["w_sorted"], prep["mi"], prep["cutoff_idx"],
    )
    uniq_clusters, cluster_codes_sorted = np.unique(cluster_ids[order], return_inverse=True)
    n_clusters = len(uniq_clusters)

    supLM = float(_sup_lm_cluster(Z_sorted, U_sorted, w_sorted, e0[order], cluster_codes_sorted, n_clusters, mi, cutoff_idx).max())

    rng = np.random.default_rng(seed)

    # p_homosk: Hansen's own shortcut (thr_test.R) -- pure iid N(0,1) "data"
    # on the same regressors, exploiting F's scale invariance under H0.
    count_ge_f = 0
    for _ in range(n_boot):
        y_star = rng.standard_normal(n)
        seq, sse0_b = _incremental_sse_sequence(prep, y_star)
        sig2_b = seq.min() / n
        if float((-(seq - sse0_b) / sig2_b).max()) >= supF:  # = (sse0_b-seq)/sig2_b
            count_ge_f += 1
    # Plus-one Monte-Carlo p-value: (1 + #{stat* >= stat}) / (1 + n_boot). A raw
    # count/n_boot can return exactly 0, which is not a valid probability and
    # overstates significance -- the +1 counts the observed statistic itself as
    # one draw of its own null distribution (Davison & Hinkley 1997, Phipson &
    # Smyth 2010). Applied identically to all three existence p-values below.
    p_homosk = (1 + count_ge_f) / (1 + n_boot)

    # p_robust_cluster (PRIMARY) and p_robust_iid: wild bootstrap of the
    # null-model residuals (thr_het.R: y*=rnorm(n)*e, REFIT on q,X, and use
    # the new residual -- not e0*mult directly; refitting matters because
    # e0*mult is not orthogonal to the regressors for a given draw).
    # Row -> cluster code (sorted-unique order); mult = v[codes] broadcasts one
    # Rademacher draw per cluster to its member rows in a single indexing op --
    # same values as the old per-cluster assignment loop, and the rng.choice
    # draw order is unchanged, so bootstrap p-values are bit-identical.
    codes = np.unique(cluster_ids, return_inverse=True)[1]
    n_clusters_boot = int(codes.max()) + 1
    count_ge_cluster = 0
    count_ge_iid = 0
    for _ in range(n_boot):
        v = rng.choice([-1.0, 1.0], size=n_clusters_boot)
        mult = v[codes]
        e_star = fit_null_model(e0 * mult, q, X, w)["resid"]
        lm_b = _sup_lm_cluster(Z_sorted, U_sorted, w_sorted, e_star[order], cluster_codes_sorted, n_clusters, mi, cutoff_idx)
        if float(lm_b.max()) >= supLM:
            count_ge_cluster += 1

        z = rng.standard_normal(n)
        e_star_iid = fit_null_model(e0 * z, q, X, w)["resid"]
        lm_b_iid = _sup_lm_cluster(Z_sorted, U_sorted, w_sorted, e_star_iid[order], cluster_codes_sorted, n_clusters, mi, cutoff_idx)
        if float(lm_b_iid.max()) >= supLM:
            count_ge_iid += 1
    p_robust_cluster = (1 + count_ge_cluster) / (1 + n_boot)
    p_robust_iid = (1 + count_ge_iid) / (1 + n_boot)

    return {
        "supF": supF, "p_homosk": p_homosk,
        "supLM": supLM, "tau_hat_existence": tau_existence,
        "p_robust_cluster": p_robust_cluster, "p_robust_iid": p_robust_iid,
    }


def estimate_eta_hat_sq(
    q: np.ndarray, X: np.ndarray, coef: np.ndarray, resid: np.ndarray, w: np.ndarray,
    gamma_hat: float, spec: str,
) -> float:
    """
    Hansen (2000) Section 3.4's heteroskedasticity-robust scaling for the LR
    confidence region, implementing his ACTUAL distributed formula
    (thr_est.R, h==1 block -- verified directly against his R source, not
    reconstructed from memory):

        r1_i = (x_i'(theta1-theta2))^2     -- _regime_difference()^2
        r2_i = r1_i * e_i^2
        g1, g2 = each of {r1, r2} regressed on a quadratic in q (globally),
                 evaluated at gamma_hat
        eta_hat^2 = g2 / g1

    eta_hat^2 is a DIRECT, heteroskedasticity-consistent ESTIMATE of the
    error variance AT gamma_hat (a weighted local variance, weighted by how
    much the regime-difference matters at each point) -- it is NOT a ratio
    that equals 1 under homoskedasticity. It replaces sighat=SSE(tau_hat)/n
    OUTRIGHT in the LR formula (see lr_sequence_and_ci: LR*_n(gamma) =
    (SSE(gamma)-SSE(tau_hat))/eta_hat^2, not LR_n(gamma)/eta_hat^2 -- an
    earlier draft of this function got this wrong by treating eta_hat^2 as a
    multiplicative correction on top of sighat rather than a replacement for
    it). Under homoskedasticity, eta_hat^2 should be close to sighat itself
    (both estimate the same constant error variance), not close to 1.

    Deviation from Hansen (the WLS adaptation of his exact unweighted code):
    Hansen's formula uses r1_i=(x_i'delta)^2 and r2_i=r1_i*e_i^2 in an
    UNWEIGHTED OLS quadratic regression. For WLS, the model y=Z'theta+e with
    Var(e_i)=sigma^2/w_i is OLS-equivalent under the sqrt(w)-scaled transform:
    y*=sqrt(w)*y, Z*=sqrt(w)*Z, resid*=sqrt(w)*resid, diff*=sqrt(w)*diff.
    Applying Hansen's formula to the tilde quantities gives:
        r1*_i = (diff*_i)^2 = w_i * diff_i^2
        r2*_i = r1*_i * (resid*_i)^2 = w_i^2 * diff_i^2 * resid_i^2
    with UNWEIGHTED OLS (weights already embedded in r1*, r2*). This ensures
    eta_hat^2 is on the same scale as SSE_WLS/n under homoskedasticity. An
    earlier version used WLS regression of the UNSCALED r1=diff^2, r2=diff^2*
    resid^2, which gave eta_hat^2 smaller than sighat by a factor of w_bar
    (average policies per tract, ~128 nationally), making LR*_n inflate by
    that same factor and collapsing every robust CI to a degenerate point.

    On the choice between Hansen's two nonparametric methods: his "nonpar=1"
    quadratic-regression method is the PRIMARY estimator here. His "nonpar=2"
    automatic-bandwidth Epanechnikov-kernel method is implemented as the
    FALLBACK for the degenerate case where the global quadratic fits g1<=0 or
    g2<=0 at gamma_hat (see below) -- kernel-weighted means of the non-negative
    r1_i, r2_i cannot go negative, so it repairs the degeneracy while remaining a valid,
    consistent estimator of the same g1/g2 quantities. Only when even the local
    kernel window carries no regime-difference signal does the code retreat to
    the homoskedastic sighat.

    Returns
    -------
    float
        eta_hat^2 (>= a small positive floor to avoid division blow-ups).
    """
    # PROVENANCE: Hansen thr_est.R L185-207 (nonpar=1 quadratic primary, nonpar=2 kernel fallback) — generalised; see "Deviation" above.
    diff = _regime_difference(q, X, coef, spec)
    # WLS correction: apply Hansen's thr_het.R h==1 formula in the sqrt(w)-scaled
    # "tilde" space where the WLS model is OLS-equivalent (y* = sqrt(w)*y,
    # Z* = sqrt(w)*Z, resid* = sqrt(w)*resid, diff* = sqrt(w)*diff).
    #   r1*_i = (diff*_i)^2 = w_i * diff_i^2
    #   r2*_i = r1*_i * (resid*_i)^2 = w_i^2 * diff_i^2 * resid_i^2
    # The quadratic regression of these tilde quantities uses UNWEIGHTED OLS
    # (weights are already embedded in r1*, r2*), ensuring eta_hat^2 is on the
    # same scale as sighat = SSE_WLS/n under homoskedasticity.
    # With uniform weights (w=1 everywhere, as in all current tests) this
    # reduces identically to Hansen's original formula.
    r1 = w * (diff ** 2)
    r2 = (w ** 2) * (diff ** 2) * (resid ** 2)

    # Center/scale q before the quadratic. q is a FIAR ratio (~0.01-0.2), so a
    # raw [1, q, q^2] design has q^4 Gram entries ~1e-6 and is badly conditioned.
    # Centering/scaling is a pure reparameterisation: the fitted value at
    # gamma_hat (and hence eta_sq) is unchanged in exact arithmetic; only the
    # conditioning of the two OLS solves improves.
    q_mean, q_sd = float(np.mean(q)), float(np.std(q))
    q_sd = q_sd if q_sd > 0 else 1.0
    qs = (q - q_mean) / q_sd
    qc = np.column_stack([np.ones_like(qs), qs, qs ** 2])
    gram = qc.T @ qc  # OLS: weights already embedded in r1, r2
    coef_r1 = np.linalg.solve(gram, qc.T @ r1)
    coef_r2 = np.linalg.solve(gram, qc.T @ r2)

    gh = (gamma_hat - q_mean) / q_sd
    qh = np.array([1.0, gh, gh ** 2])
    g1 = float(qh @ coef_r1)
    g2 = float(qh @ coef_r2)
    if g1 > 0 and g2 > 0:
        eta_sq = g2 / g1
    else:
        # Degenerate global quadratic (g1<=0 or g2<=0 despite r1, r2>=0
        # everywhere by construction): a parabola through non-negative points
        # can still dip below zero at gamma_hat when gamma_hat sits near the
        # edge of q's
        # support (the quadratic extrapolates) or when far-away large r1 values
        # bow it downward. Rather than collapse to the HOMOSKEDASTIC sighat and
        # silently drop Hansen's correction, fall back to his nonpar=2
        # alternative: a Nadaraya-Watson local-constant estimate of g1, g2 at
        # gamma_hat (Epanechnikov kernel). Because it is a kernel-weighted mean
        # of the non-negative r1_i (resp. r2_i), g1_k and g2_k are guaranteed
        # >= 0 -- the property the global quadratic lacks -- and eta_hat^2
        # stays heteroskedasticity-
        # robust. In the ratio g2/g1 the shared kernel denominator cancels, so
        # the bandwidth's normalisation is irrelevant and the result is on the
        # same tilde-space scale as the quadratic branch (same r1, r2 arrays).
        sd = float(np.std(q))
        h = 1.06 * sd * len(q) ** (-0.2) if sd > 0 else 1.0  # Silverman rule
        u = (q - gamma_hat) / h
        k = np.where(np.abs(u) <= 1.0, 0.75 * (1.0 - u ** 2), 0.0)  # Epanechnikov
        g1_k = float(np.sum(k * r1))
        g2_k = float(np.sum(k * r2))
        if g1_k > 0:
            eta_sq = g2_k / g1_k
            which = "g1<=0" if g1 <= 0 else "g2<=0"
            print(f"  NOTE: estimate_eta_hat_sq() global quadratic gave {which} at "
                  "gamma_hat; used the Nadaraya-Watson kernel estimate (Hansen "
                  "nonpar=2) instead, which stays heteroskedasticity-robust.")
        else:
            # Even the local window is empty of regime-difference signal -- only
            # now retreat to the homoskedastic sighat=SSE_WLS/n (same scale as
            # the corrected formula above; unlike the old fallback
            # sum(w*resid^2)/sum(w), which was missing the w_bar factor).
            print("  WARNING: estimate_eta_hat_sq() degenerate quadratic AND empty "
                  "kernel window (g1<=0 both ways) -- falling back to sighat = SSE_WLS/n.")
            eta_sq = float(np.sum(w * resid ** 2) / len(resid))

    # Sanity ratio: eta_hat^2 should be ~sighat under near-homoskedasticity
    # (both estimate the same error variance). A value <<1 is the fingerprint of
    # the old w_bar scaling bug (eta undershooting sighat by ~E[w]), which
    # inflated LR*_n and collapsed the robust CI -- flag it loudly.
    sighat = float(np.sum(w * resid ** 2) / len(resid))
    ratio = eta_sq / sighat if sighat > 0 else float("nan")
    if np.isfinite(ratio) and (ratio < 0.1 or ratio > 10.0):
        print(f"  DIAGNOSTIC: eta_hat_sq/sighat = {ratio:.3f} (expect ~1 under near-homoskedasticity) "
              f"-- large departures are informative, but a value <<1 can also signal the old w_bar "
              f"scaling bug; verify against test_threshold.py before trusting the robust CI.")
    return max(eta_sq, 1e-6)


def lr_sequence_and_ci(
    sse_seq: np.ndarray, grid: np.ndarray, sse_tau: float, n: int, eta_hat_sq: float,
) -> dict[str, Any]:
    """
    Step D, Section 4.4: homoskedastic LR_n(gamma) and the heteroskedasticity-
    robust LR*_n(gamma), with the 95% CI read off as
    {gamma : LR*_n(gamma) <= LR_CRITICAL_VALUE} (Hansen 2000 Table I, c=7.35).
    Both the homoskedastic and robust CIs are returned (robust is primary).

    Per Hansen's thr_est.R (verified directly against the source):
        LR_n(gamma)  = (SSE(gamma)-SSE(tau_hat)) / sighat,   sighat=SSE(tau_hat)/n
        LR*_n(gamma) = (SSE(gamma)-SSE(tau_hat)) / eta_hat_sq
    eta_hat_sq REPLACES sighat outright -- it is not a multiplicative
    correction applied on top of LR_n(gamma) (that was an error in an
    earlier draft of this function, caught by a test that checked
    eta_hat_sq's value directly rather than just that the code ran).

    Returns
    -------
    dict with keys: lr_homosk (np.ndarray), lr_robust (np.ndarray),
    ci_lo_homosk, ci_hi_homosk, ci_lo_robust, ci_hi_robust.
    """
    # PROVENANCE: Hansen thr_est.R L183, L209, L211-221 — implemented as published (LR_n, LR*_n, c, CI inversion).
    lr_homosk = n * (sse_seq - sse_tau) / sse_tau
    # NOTE: "robust" here = HETEROSKEDASTICITY-robust only (eta_hat_sq scaling).
    # It is NOT cluster-robust. The cluster-valid interval is ci_lo/hi_cluster
    # (cluster_bootstrap_tau_ci); c=7.35 assumes independence.
    lr_robust = (sse_seq - sse_tau) / eta_hat_sq

    def _ci(lr: np.ndarray) -> Tuple[float, float]:
        below = grid[lr <= LR_CRITICAL_VALUE]
        if len(below) == 0:
            return float("nan"), float("nan")
        return float(below.min()), float(below.max())

    ci_lo_h, ci_hi_h = _ci(lr_homosk)
    ci_lo_r, ci_hi_r = _ci(lr_robust)
    return {
        "lr_homosk": lr_homosk, "lr_robust": lr_robust,
        "ci_lo_homosk": ci_lo_h, "ci_hi_homosk": ci_hi_h,
        "ci_lo_robust": ci_lo_r, "ci_hi_robust": ci_hi_r,
    }


def cluster_bootstrap_tau_ci(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray, cluster_ids: np.ndarray,
    spec: str, trim_fraction: float, min_regime_frac: float, grid_max_points: int,
    n_boot: int, seed: int,
) -> Tuple[float, float]:
    """
    Cluster-robust 95% CI for tau_hat by a COUNTY-BLOCK (nonparametric cluster)
    bootstrap: resample whole counties (county5) with replacement, rebuild the
    sample from the resampled blocks, re-estimate tau_hat via the same grid +
    concentration used for the point estimate, and take the [2.5, 97.5]
    percentile interval of the bootstrap tau_hat distribution.

    This is the cluster-valid complement to lr_sequence_and_ci()'s LR interval,
    whose c=7.35 (Hansen 2000 Table I) is derived under independence and is
    anti-conservative under the county-level spatial correlation this data has
    (see module docstring's clustering note). Reported alongside, NOT replacing,
    the LR interval.

    Rationale: no Hansen analogue. His CI comes from LR-statistic inversion under
    independence; a county-block bootstrap CI for tau_hat has no counterpart in
    his code and exists to give a cluster-valid interval where c=7.35 is not.
    """
    # PROVENANCE: no Hansen analogue — own addition; see "Rationale" above.
    rng = np.random.default_rng(seed)
    clusters = np.unique(cluster_ids)
    idx_by_cluster = {c: np.flatnonzero(cluster_ids == c) for c in clusters}
    taus = np.empty(n_boot)
    n_ok = 0
    for _ in range(n_boot):
        drawn = rng.choice(clusters, size=len(clusters), replace=True)
        rows = np.concatenate([idx_by_cluster[c] for c in drawn])
        yb, qb, Xb, wb = y[rows], q[rows], X[rows], w[rows]
        try:
            grid_b = build_threshold_grid(qb, wb, trim_fraction, grid_max_points, min_regime_frac)
            if len(grid_b) == 0:
                continue
            tau_b, _, _ = estimate_threshold(yb, qb, Xb, wb, grid_b, spec)
            taus[n_ok] = tau_b
            n_ok += 1
        except np.linalg.LinAlgError:
            continue
    if n_ok < 0.5 * n_boot:
        print(f"  WARNING: cluster_bootstrap_tau_ci() only completed {n_ok}/{n_boot} "
              f"replicates -- CI may be unreliable.")
    taus = taus[:n_ok]
    if len(taus) == 0:
        return float("nan"), float("nan")
    return float(np.percentile(taus, 2.5)), float(np.percentile(taus, 97.5))


def run_hansen_analysis(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray, cluster_ids: np.ndarray,
    outcome: str, sample: str, weighting: str, spec: str = SPEC_DEFAULT,
    trim_fraction: float = TRIM_FRACTION, min_regime_frac: float = MIN_REGIME_FRAC,
    grid_max_points: int = GRID_MAX_POINTS, n_boot_existence: int = N_BOOT_EXISTENCE,
    seed: int = RANDOM_SEED, fixed_gamma: Optional[float] = None,
    run_existence_test: bool = True,
) -> dict[str, Any]:
    """
    Orchestrator: run the full Hansen (2000)/(1996) pipeline for one
    (outcome, sample) cell of threshold_estimates.csv.

    If *fixed_gamma* is given (the section 4.6 "impose CER's tau_hat on
    CDI/DII" case), the grid search / existence test / LR CI are skipped
    (those statistics describe THIS outcome's own SSE(gamma) profile, which
    is not what an imposed-gamma row is testing) -- only the regime
    regression and slope inference are run, at the fixed point.

    Returns
    -------
    dict
        One row's worth of fields (tau_hat, CIs, existence-test and slope
        statistics).
    """
    n = len(y)
    w_eff = w if weighting == "policy" else np.ones_like(w)
    row: dict[str, Any] = {
        "outcome": outcome, "sample": sample, "weighting": weighting, "spec": spec,
        "tau_source": "CER" if fixed_gamma is not None else "own",
        "n_total": n, "n_clusters": len(np.unique(cluster_ids)),
    }

    if fixed_gamma is not None:
        tau_hat = fixed_gamma
        fit = fit_regime_wls(y, q, X, w_eff, tau_hat, spec)
        for field in ["tau_hat", "ci_lo_robust", "ci_hi_robust", "ci_lo_homosk", "ci_hi_homosk",
                      "ci_lo_cluster", "ci_hi_cluster",
                      "eta_hat_sq", "supF", "p_homosk", "supLM", "p_robust_cluster", "p_robust_iid"]:
            row[field] = float("nan")
        row["tau_hat"] = tau_hat
    else:
        grid = build_threshold_grid(q, w_eff, trim_fraction, grid_max_points, min_regime_frac)
        if len(grid) == 0:
            raise ThresholdSampleTooThin(
                f"Empty threshold grid for outcome={outcome} sample={sample} "
                f"-- MIN_REGIME_FRAC/TRIM_FRACTION too strict for this sample size.")
        tau_hat, sse_seq, fit = estimate_threshold(y, q, X, w_eff, grid, spec)
        eta_sq = estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], w_eff, tau_hat, spec)
        lr_out = lr_sequence_and_ci(sse_seq, grid, fit["sse"], n, eta_sq)
        row["tau_hat"] = tau_hat
        row["eta_hat_sq"] = eta_sq
        row["ci_lo_robust"], row["ci_hi_robust"] = lr_out["ci_lo_robust"], lr_out["ci_hi_robust"]
        row["ci_lo_homosk"], row["ci_hi_homosk"] = lr_out["ci_lo_homosk"], lr_out["ci_hi_homosk"]
        if run_existence_test:
            exist = existence_test(y, q, X, w_eff, grid, spec, cluster_ids, n_boot_existence, seed)
            row["supF"] = exist["supF"]
            row["p_homosk"] = exist["p_homosk"]
            row["supLM"] = exist["supLM"]
            row["p_robust_cluster"] = exist["p_robust_cluster"]
            row["p_robust_iid"] = exist["p_robust_iid"]
            # Cluster-valid tau CI -- only on first-class (existence-tested) rows,
            # never on imposed-tau rows (there is no own tau to bootstrap there).
            row["ci_lo_cluster"], row["ci_hi_cluster"] = cluster_bootstrap_tau_ci(
                y, q, X, w_eff, cluster_ids, spec,
                trim_fraction, min_regime_frac, grid_max_points, N_BOOT_TAU_CI, seed,
            )
        else:
            row["supF"] = row["p_homosk"] = row["supLM"] = row["p_robust_cluster"] = row["p_robust_iid"] = float("nan")
            row["ci_lo_cluster"] = row["ci_hi_cluster"] = float("nan")

    row["n_low"] = int(fit["d"].sum())
    row["n_high"] = n - row["n_low"]
    # w_low_share: policy-WEIGHTED low-regime share -- the mass that trimming and
    # the grid (MIN_REGIME_FRAC) actually operate on. n_low/n_high are UNWEIGHTED
    # tract counts; a reader could otherwise misread n_low as the weighted mass.
    _w_sum = float(w_eff.sum())
    row["w_low_share"] = (float(w_eff[fit["d"].astype(bool)].sum() / _w_sum)
                          if _w_sum > 0 else float("nan"))

    vcov, _ = cluster_robust_vcov(fit["Z"], fit["resid"], w_eff, cluster_ids)
    slopes = slope_inference(fit, vcov, tau_hat, spec)
    row.update(slopes)

    return row


# =============================================================
# STEP A — analysis-universe panel
# =============================================================

def build_base_panel(proc_dir: str) -> Tuple[pd.DataFrame, AttritionLog]:
    """
    Step A: load fiar_tract_{BASELINE_YEAR}.parquet, restrict to
    ANALYSIS_STATES (or keep every state if ANALYSIS_STATES == "ALL" --
    national coverage). This is the threshold-regression analysis universe
    -- it supplies q=FIAR_median, w=n_policies (baseline), and the B19001
    brackets for HBS; REPORT_SCOPES/PRIMARY_SCOPE (resolved by
    _scope_mask()) then carve this universe into the separate per-scope
    samples each gets its own Hansen run on. Also prints (diagnostic only,
    NOT used to build the CER sample -- see assemble_outcomes()) the size
    of the strict both-years-survive intersection with
    fiar_tract_{OUTCOME_YEARS[1]}, for comparison against the brief's
    expected order of magnitude (FL ~= 4,600 tracts, AZ ~= 546).

    Returns
    -------
    tuple[pd.DataFrame, AttritionLog]
    """
    path_baseline = os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=BASELINE_YEAR))
    df = pd.read_parquet(path_baseline)
    attrition_log: AttritionLog = []
    n_start = len(df)
    state_mask = (
        pd.Series(True, index=df.index) if ANALYSIS_STATES == "ALL"
        else df["propertyState"].isin(ANALYSIS_STATES)
    )
    df = apply_filter(
        df, state_mask,
        "A", "national coverage (ALL)" if ANALYSIS_STATES == "ALL" else f"propertyState not in {ANALYSIS_STATES}",
        attrition_log,
    )
    print_attrition_report(attrition_log, n_start, len(df))

    later_year = OUTCOME_YEARS[1]
    if later_year != BASELINE_YEAR:
        path_later = os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=later_year))
        df_later = pd.read_parquet(path_later)
        df_later = df_later[
            pd.Series(True, index=df_later.index) if ANALYSIS_STATES == "ALL"
            else df_later["propertyState"].isin(ANALYSIS_STATES)
        ]
        intersection = set(df["fips11"]) & set(df_later["fips11"])
        print(f"\n  Diagnostic only (NOT the CER sample -- see assemble_outcomes()): "
              f"strict both-years-survive intersection = {len(intersection):,} tracts "
              f"(baseline {BASELINE_YEAR}: {len(df):,}, later {later_year}: {len(df_later):,}).")
        # Per-state breakdown of the diagnostic intersection -- iterates over
        # states actually PRESENT in df (not the literal ANALYSIS_STATES
        # value, which would just be the characters 'A','L','L' if "ALL").
        state_of = df.set_index("fips11")["propertyState"]
        counts = pd.Series([state_of.get(f) for f in intersection]).value_counts().sort_values(ascending=False)
        top = ", ".join(f"{st} {n_st:,}" for st, n_st in counts.head(5).items())
        more = f", ... ({len(counts)} states total)" if len(counts) > 5 else ""
        print(f"    top states: {top}{more}")

    # County (first 5 digits of the 11-digit tract FIPS) is the fixed
    # clustering unit for cluster-robust SE/bootstraps throughout this
    # script (cluster_robust_vcov(), existence_test()'s supLM) -- not a
    # CONFIRM-style config knob, since changing the unit's GRANULARITY
    # would need a different derivation here, not just a different name.
    df["county5"] = df["fips11"].str[:5]
    return df.reset_index(drop=True), attrition_log


# =============================================================
# STEP B — outcomes (CER, CDI, DII) straight from nfip_sfh_analysis.parquet
# =============================================================

def aggregate_outcome_year(
    con: duckdb.DuckDBPyConnection, nfip_path: str, year: int, include_controls: bool,
) -> pd.DataFrame:
    """
    Step B: tract-level coverage/deductible/(SFHA/pre-FIRM) aggregates for
    *year*, using the SAME in-force filter as 07_acs_nfip_match.py's
    aggregate_year(), because it asks the same function for it:
    07_acs_nfip_match.in_force_predicate, the project's single definition of "in
    force in year Y" (a point-in-time snapshot under config.IN_FORCE_MODE =
    "snapshot"), reached through _in_force_sql() so a divergence from config
    raises instead of quietly counting a different unit. The condition is not
    restated here.

    Coverage is measured two ways. The HEADLINE mean_coverage is per-policy
    TOTAL coverage = totalBuildingInsuranceCoverage + contents (NULL contents
    -> 0), matching 10_SQ2_indicators.py's COVERAGE_SCOPE="total"
    headline so CDI is the SAME estimand in both scripts; contents is already
    capped at $100k upstream (03_ Filter 7), so no cap is re-applied here.
    mean_coverage_building (totalBuildingInsuranceCoverage only -- the real
    column name, NOT "buildingCoverage") is carried alongside as the CDI
    building-only sensitivity variant (== 10_SQ2_indicators's COVERAGE_SCOPE="building").
    The coverage/replacement-cost ratio excludes policies with NULL/non-
    positive buildingReplacementCost from that ratio only. Re-measured
    2026-07-29 on nfip_sfh_analysis.parquet, ON THE IN-FORCE POPULATIONS THE
    QUERY ACTUALLY AGGREGATES (the previous note gave 19.5%, which was the NULL
    rate over the WHOLE file -- 19.46% -- and counted only NULLs, not the
    non-positive values the `> 0` test also drops):
        2023  489,867 NULL (19.61%) + 40,079 non-positive (1.60%) = 21.22%
        2024  664,645 NULL (26.98%) + 36,182 non-positive (1.47%) = 28.45%
    This affects the CDI_ratio robustness variant only, never the headline CDI.

    NULL RATE OF THE TWO CONTROLS (measured 2026-07-29). ratedFloodZone and
    postFIRMConstructionIndicator are NEVER NULL -- 0 of 7,696,049 rows in the
    file, and 0 in each in-force year -- so sfha_share's ELSE branch and
    prefirm_share's ELSE branch impute nothing. postFIRMConstructionIndicator
    is a two-valued boolean (3,910,187 False / 3,785,862 True). The HEADLINE deductible is per-policy
    TOTAL (combined) deductible = building$ + (contents$ if contents coverage
    > 0), matching 10_SQ2_indicators's DII_combined/Dk (see the CASE-builder comment below);
    mean_deductible_building (building code only) is carried alongside as the
    building-only sensitivity (== 10_SQ2_indicators's DII_building). Deductible codes map
    through DEDUCTIBLE_USD; a NULL/unmapped BUILDING code drops the policy from
    both deductible means (AVG-ignores-NULL), a NULL/unmapped CONTENTS code
    contributes $0 to the combined deductible -- both matching 10_SQ2_indicators.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
    nfip_path : str
        Absolute path to nfip_sfh_analysis.parquet.
    year : int
    include_controls : bool
        If True, also compute sfha_share and prefirm_share (only needed for
        BASELINE_YEAR -- these are predetermined controls, not outcome-year
        aggregates).

    Returns
    -------
    pd.DataFrame
        One row per tract with fips11, n_policies, mean_coverage (total),
        mean_coverage_building, mean_coverage_ratio, mean_deductible_building
        (building-only), mean_deductible_combined (headline building+contents),
        and (if include_controls) sfha_share, prefirm_share.
    """
    # Deductible-code -> USD CASE expressions, one per code column, built from
    # the SAME DEDUCTIBLE_USD map (10_SQ2_indicators.py "V9: identical
    # code universe"). The COMBINED per-policy deductible
    # replicates 10_SQ2_indicators's Dk exactly (verified against that script and
    # the real nfip_sfh_analysis.parquet schema, 2026-07-06):
    #   Dk_i = building$_i + (contents$_i COALESCE'd to 0, ONLY when
    #          totalContentsInsuranceCoverage > 0)
    # Dk_i is NULL exactly when the BUILDING code is NULL/unmapped, so AVG(Dk)
    # equals 10_SQ2_indicators's ded_k_sum / n_ded_b (mean over policies with a known building
    # code) -- DuckDB's AVG drops the building-NULL rows, matching that script's
    # "denominator-consistent count". A NULL/unmapped CONTENTS code contributes
    # $0 to Dk (COALESCE), never a fabricated dollar amount (283 such rows in
    # the real data). Contents 'H' does not occur; building 'H' removed upstream
    # (03 Filter 8). mean_deductible_building is the building-only sensitivity
    # (== 10_SQ2_indicators's DII_building, and == the pre-C1 headline mean_deductible).
    def _deductible_case(code_col: str) -> str:
        return "CASE " + " ".join(
            f"WHEN {code_col} = '{code}' THEN {amt}" for code, amt in DEDUCTIBLE_USD.items()
        ) + " ELSE NULL END"

    # Escape single quotes in the parquet path before interpolating it into the
    # SQL string literal below. DuckDB's read_parquet() takes the filename as a
    # string literal (not a bind parameter), so a path containing an apostrophe
    # would otherwise terminate the literal early / corrupt the query. `year` is
    # an int config constant and needs no escaping.
    nfip_path_sql = nfip_path.replace("'", "''")

    building_ded_case = _deductible_case("buildingDeductibleCode")
    contents_ded_case = _deductible_case("contentsDeductibleCode")
    combined_ded_case = (
        f"{building_ded_case} + CASE WHEN totalContentsInsuranceCoverage > 0 "
        f"THEN COALESCE({contents_ded_case}, 0) ELSE 0 END"
    )

    where_sql = _in_force_sql(year)

    extra_cols_sql = ""
    if include_controls:
        extra_cols_sql = """,
        AVG(CASE WHEN ratedFloodZone LIKE 'A%' OR ratedFloodZone LIKE 'V%'
                 THEN 1.0 ELSE 0.0 END)                          AS sfha_share,
        AVG(CASE WHEN postFIRMConstructionIndicator THEN 0.0 ELSE 1.0 END) AS prefirm_share"""

    query = f"""
    SELECT
        censusTract AS fips11,
        COUNT(*) AS n_policies,
        AVG(totalBuildingInsuranceCoverage
            + COALESCE(totalContentsInsuranceCoverage, 0)) AS mean_coverage,
        AVG(totalBuildingInsuranceCoverage)               AS mean_coverage_building,
        AVG(CASE WHEN buildingReplacementCost > 0
                 THEN totalBuildingInsuranceCoverage * 1.0 / buildingReplacementCost
                 ELSE NULL END) AS mean_coverage_ratio,
        AVG({building_ded_case}) AS mean_deductible_building,
        AVG({combined_ded_case}) AS mean_deductible_combined,
        -- contents take-up: share of in-force policies that carry contents
        -- coverage, for the CTU margin (CTU = share_contents_y0 - share_contents_y1).
        AVG(CASE WHEN totalContentsInsuranceCoverage > 0 THEN 1.0 ELSE 0.0 END) AS share_contents{extra_cols_sql}
    FROM read_parquet('{nfip_path_sql}')
    WHERE {where_sql}
    GROUP BY censusTract
    """
    df = con.execute(query).df()
    # Carry the predicate this aggregate was actually built under, so a caller
    # that has to name the counting unit in an error message can read it back
    # instead of asking 07 a second time (the second ask is what
    # tests/test_in_force_single_definition.py forbids: a call the config check
    # in the wrapper has not seen).
    df.attrs["in_force_predicate"] = where_sql
    df["fips11"] = df["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    print(f"  Year {year}: {len(df):,} tracts with >=1 in-force policy "
          f"({'controls included' if include_controls else 'coverage/deductible only'})")
    return df


def flag_regeocoding_risk(
    df: pd.DataFrame, cer_threshold: float = REGEOCODE_CER_THRESHOLD,
    offset_ratio: float = REGEOCODE_OFFSET_RATIO,
) -> "pd.Series[bool]":
    """
    Step B, Section 3.5 safeguard: flag tracts whose large CER swing is
    plausibly a 2010-vs-2020 census-tract re-geocoding artifact
    (07_acs_nfip_match.py Step D) rather than a genuine market exit -- i.e. |CER| is near 1 AND the
    county's NET policy-count change (summed across all panel tracts in that
    county) is small relative to THIS tract's own absolute swing, meaning
    the county absorbed the swing internally (policies moved tract-to-tract,
    not in/out of the book of business).

    Parameters
    ----------
    df : pd.DataFrame
        Must contain "CER", "n_policies", "n_policies_y1", "county5".

    Returns
    -------
    pd.Series[bool]
        True where the tract is flagged as a re-geocoding risk.
    """
    # net_change is the SIGNED year-over-year policy-count change (later - base),
    # not an absolute value -- the county-net comparison below relies on the sign
    # cancelling across offsetting tract swings, so the name must not read "abs".
    net_change = df["n_policies_y1"] - df["n_policies"]
    county_net = net_change.groupby(df["county5"]).transform("sum")
    near_one = df["CER"].abs() >= cer_threshold
    offset = (county_net.abs() < offset_ratio * net_change.abs()) & (net_change.abs() > 0)
    return (near_one & offset).fillna(False)


# Tolerance on the CER-denominator cross-check below. ZERO, deliberately, and a
# named constant so that stays a decision rather than a bare `> 0`.
#
# Both sides of the comparison are integer COUNTS of the same rows of the same
# parquet, selected by the same predicate: 07_acs_nfip_match.in_force_predicate
# built the n_policies column on df_base, and aggregate_outcome_year() reaches
# the SAME function through _in_force_sql(). There is no rounding step, no
# weighting and no re-keying between them -- fips11 is normalised identically on
# both sides -- so no legitimate difference of any size exists. Measured on the
# 2023 panel (2026-07-29): 0 of 26,309 tracts differ, and 0 fail to join.
#
# A nonzero value here would mean the two sides are no longer counting the same
# thing, which is exactly the failure this check exists to catch.
CER_DENOMINATOR_TOLERANCE: int = 0


def _assert_cer_denominator_agrees(df: pd.DataFrame, year: int, predicate: str = "") -> None:
    """
    CER's denominator must be the same number whichever side computes it.

    n_policies arrives on the panel from 07's fiar_tract file; n_policies_
    basecheck is a fresh aggregate of the raw NFIP records for the same year.
    They are the same count of the same policies under the same in-force
    definition, so any difference means the two are counting different UNITS --
    which is precisely the defect that put a snapshot denominator and a
    window numerator into CER and made every SQ2 result structurally wrong.

    That defect survived because this check only PRINTED. In a run with
    thousands of lines of console output, a warning that does not stop the
    analysis is not a safeguard: the numbers still get written, still get read,
    and still look fine. It raises now.

    The message carries the count, an example tract with both numbers, and the
    counting unit 07 is currently using, so the cause is visible without a
    second run.
    """
    diff = (df["n_policies"] - df["n_policies_basecheck"]).abs()
    # A tract present in fiar_tract but absent from the fresh aggregate joins to
    # NaN, which no comparison catches; it is a divergence of the worst kind
    # (the denominator is not merely different, it is missing), so it counts.
    mismatch = (diff > CER_DENOMINATOR_TOLERANCE) | df["n_policies_basecheck"].isna()
    if not mismatch.any():
        return
    ex = df.loc[mismatch].iloc[0]
    raise RuntimeError(
        f"CER denominator divergence: {int(mismatch.sum()):,} of {len(df):,} tracts have "
        f"n_policies (from {FIAR_TRACT_FILENAME_TMPL.format(year=BASELINE_YEAR)}, built by "
        f"07_acs_nfip_match.py) != n_policies_basecheck (fresh aggregate of "
        f"{NFIP_ANALYSIS_FILENAME}) for {year}, tolerance {CER_DENOMINATOR_TOLERANCE}.\n"
        f"    example: tract {ex['fips11']}  fiar_tract={ex['n_policies']}  "
        f"fresh aggregate={ex['n_policies_basecheck']}\n"
        # *predicate* is the one the fresh aggregate was built under, carried
        # back on its attrs. It is NOT re-fetched from 07 here: a second ask
        # would be a read the wrapper's config check has not seen, which
        # tests/test_in_force_single_definition.py forbids for exactly that
        # reason.
        f"    07's counting unit for this run: config.IN_FORCE_MODE = {IN_FORCE_MODE!r}, "
        f"predicate = {predicate or 'not recorded'!r}\n"
        f"    The two sides are counting different things, so CER's numerator and its "
        f"denominator no longer describe the same policies. This is the check that would "
        f"have caught the pre-2026-07-28 snapshot/window mix; it raises rather than warns "
        f"because that one only printed. Re-run 07/09 if fiar_tract predates the current "
        f"in-force definition.")


def assemble_outcomes(
    df_base: pd.DataFrame, con: duckdb.DuckDBPyConnection, nfip_path: str,
) -> Tuple[pd.DataFrame, AttritionLog]:
    """
    Step B: build CER (extensive margin, full-exit tracts retained), CDI
    (headline = total building+contents coverage decline, matching 10_SQ2_indicators's
    COVERAGE_SCOPE="total") with its building-only (CDI_building) and
    coverage/replacement-cost-ratio (CDI_ratio) robustness variants, and DII
    (intensive margins, conditional on survival in both years -- selection
    explicitly logged) on top of *df_base*.

    CER's denominator year (OUTCOME_YEARS[0]) is taken to be n_policies
    already on df_base (same definition/source as a fresh aggregate_outcome_year
    call for that year, since BASELINE_YEAR == OUTCOME_YEARS[0]) -- not
    recomputed, but cross-checked. The numerator year (OUTCOME_YEARS[1]) is
    LEFT-JOINED so a tract entirely absent from that year's aggregate (a full
    market exit) gets n_policies_y1=0, CER=1.0 -- not dropped (Section 9
    guardrail).

    Returns
    -------
    tuple[pd.DataFrame, AttritionLog]
        (df, attrition_log) -- df is df_base with outcome columns added, plus
        a boolean "intensive_margin_sample" column (CDI/DII validity) and a
        boolean "regeocode_flag" column (Section 3.5).
    """
    y0, y1 = OUTCOME_YEARS
    if y0 != BASELINE_YEAR:
        raise ValueError("OUTCOME_YEARS[0] must equal BASELINE_YEAR for this script's CER construction")

    # --- Tract vintage / geography anchor (deliberately 07-consistent, NOT
    #     10_SQ2_indicators-consistent) ---
    # 10's analysis universe IS 07_acs_nfip_match.py's fiar_tract panel: tracts keyed by
    # the RAW NFIP censusTract code -- 2020-native codes PLUS the retired-2010
    # codes 07 kept and income-rescued via the 2020<->2010 crosswalk
    # (rescue_vintage_tracts()). The threshold variable q (FIAR_median) and the
    # regression weight w (n_policies) both live on those raw-code keys, so the
    # outcome aggregates below are built on the SAME raw censusTract basis for
    # BOTH years -- a tract's later-year count then lines up with its own
    # baseline count and its FIAR weight.
    #
    # This intentionally does NOT replicate 10_SQ2_indicators.py's
    # 2010->2020 AREALAND area-allocation, which harmonises onto a pure 2020
    # tract universe (retired codes dissolve into fractional successors). That is
    # right for that script's standalone panel but here would DESYNC the CER/CDI/DII
    # denominators from the FIAR weight w (defined on 07's raw-code keys): a
    # tract's outcome denominator and its regression weight would stop being the
    # same number. FEMA's codes are stable across 2023/2024 (07's
    # verify_vintage_orphan_hypothesis() confirms the same retired IDs recur in
    # both years), so a raw-code year-over-year difference is already vintage-
    # consistent; genuine within-county re-geocoding is the residual risk, caught
    # by regeocode_flag below -- this script's targeted substitute for
    # 10_SQ2_indicators's blanket
    # allocation.
    agg_base = aggregate_outcome_year(con, nfip_path, y0, include_controls=True)
    agg_later = aggregate_outcome_year(con, nfip_path, y1, include_controls=False)

    df = df_base.merge(agg_base, on="fips11", how="left", suffixes=("", "_basecheck"))
    _assert_cer_denominator_agrees(df, y0, agg_base.attrs.get("in_force_predicate", ""))
    df = df.drop(columns=["n_policies_basecheck"])

    df = df.merge(
        agg_later.rename(columns={c: f"{c}_y1" for c in agg_later.columns if c != "fips11"}),
        on="fips11", how="left",
    )
    df["n_policies_y1"] = df["n_policies_y1"].fillna(0.0)

    attrition_log: AttritionLog = []
    n_start = len(df)

    df["CER"] = (df["n_policies"] - df["n_policies_y1"]) / df["n_policies"]
    df["regeocode_flag"] = flag_regeocoding_risk(df)

    # CDI headline = TOTAL (building+contents) coverage decline
    # (10_SQ2_indicators-consistent);
    # CDI_building (building-only) and CDI_ratio (coverage/replacement-cost) are
    # sensitivity variants. All three: positive = coverage fell.
    df["CDI"] = (df["mean_coverage"] - df["mean_coverage_y1"]) / df["mean_coverage"]
    df["CDI_building"] = (df["mean_coverage_building"] - df["mean_coverage_building_y1"]) / df["mean_coverage_building"]
    df["CDI_ratio"] = (df["mean_coverage_ratio"] - df["mean_coverage_ratio_y1"]) / df["mean_coverage_ratio"]
    # DII headline = COMBINED (building+contents$) deductible increase, matching
    # 10_SQ2_indicators's
    # DII_combined/Dk and this script's total-coverage CDI. Positive = deductible rose (adverse).
    df["DII"] = (df["mean_deductible_combined_y1"] - df["mean_deductible_combined"]) / df["mean_deductible_combined"]
    # DII_building = building-only sensitivity (== the pre-C1 headline DII;
    # 10_SQ2_indicators's DII_building).
    df["DII_building"] = (df["mean_deductible_building_y1"] - df["mean_deductible_building"]) / df["mean_deductible_building"]
    # CTU (contents take-up decline) = share_contents_y0 - share_contents_y1; positive =
    # contents take-up fell. Intensive-margin only (share_contents_y1 is undefined for
    # full-exit tracts, so CTU is NaN there and excluded from the H2 CTU test).
    df["CTU"] = df["share_contents"] - df["share_contents_y1"]
    df["intensive_margin_sample"] = df["n_policies_y1"] > 0

    # Logging-only call: CER needs the FULL (unfiltered) df returned below --
    # full-exit tracts must stay in the CER sample (Section 9 guardrail).
    # CDI/DII are filtered later by the caller via the "intensive_margin_
    # sample" boolean column instead; this call's only purpose is to put
    # that selection into the audit-trail attrition log, so its filtered
    # return value is intentionally discarded, not assigned back to df.
    apply_filter(
        df, df["intensive_margin_sample"],
        "C", "no in-force policies in the later year (CDI/DII intensive-margin selection)",
        attrition_log,
    )
    print(f"\n  Intensive-margin selection (Section 3.2 honesty note): {int(df['intensive_margin_sample'].sum()):,} "
          f"of {n_start:,} CER-sample tracts have >= 1 in-force policy in {y1}; full-exit tracts "
          f"(n={int((~df['intensive_margin_sample']).sum()):,}) are retained in CER but necessarily "
          f"absent from CDI/DII. CDI/DII additionally require >= {MIN_POLICIES_BOTH_YEARS} "
          f"policies in BOTH {OUTCOME_YEARS[0]} and {y1} (apply_outcome_base_filters, "
          f"logged per outcome as S2/S3).")

    n_flagged = int(df["regeocode_flag"].sum())
    print(f"\n  Re-geocoding safeguard (Section 3.5): {n_flagged:,} of {n_start:,} tracts flagged "
          f"(|CER|>={REGEOCODE_CER_THRESHOLD} with a county-level offsetting swing) -- excluded "
          f"from the CER 'safeguarded' sample, retained in the 'full' sample.")

    df["sfha_share"] = df["sfha_share"].astype(float)
    df["prefirm_share"] = df["prefirm_share"].astype(float)
    return df, attrition_log


# =============================================================
# STEP C — controls (homeownership, poverty; SFHA/pre-FIRM already merged above)
# =============================================================

def build_controls(df: pd.DataFrame, proc_dir: str) -> pd.DataFrame:
    """
    Step C: merge homeownership rate (B25003) and poverty rate (B17001) from
    acs_analysis_{BASELINE_YEAR}.parquet -- these are NOT present in
    fiar_tract_{year}.parquet (verified against the schema: only B19013/
    B19001 columns are carried there), so they are loaded separately here.
    SFHA share and pre-FIRM share were already merged onto *df* in
    assemble_outcomes() (they come from the same NFIP aggregate query).

    Parameters
    ----------
    df : pd.DataFrame
        Output of assemble_outcomes().
    proc_dir : str

    Returns
    -------
    pd.DataFrame
        *df* with homeownership_rate and poverty_rate columns added.
    """
    acs_path = os.path.join(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=BASELINE_YEAR))
    acs = pd.read_parquet(acs_path, columns=["fips11", "tenure_total", "owner_occupied", "poverty_total", "below_poverty"])
    df = df.merge(acs, on="fips11", how="left")
    df["homeownership_rate"] = df["owner_occupied"] / df["tenure_total"]
    df["poverty_rate"] = df["below_poverty"] / df["poverty_total"]

    _report_control_exclusions(df)
    return df


# ACS raw columns that a control filter's exclusions are diagnosed against. A
# left-merged tract that never matched the ACS extract has ALL of these NaN
# (a join miss); a matched-but-suppressed tract has the row but a NaN value.
_ACS_RAW_COLS: List[str] = ["tenure_total", "owner_occupied", "poverty_total", "below_poverty"]


def _report_control_exclusions(df: pd.DataFrame) -> dict[str, Any]:
    """
    Evidence-based decomposition of the tracts a later per-outcome
    drop_incomplete() will exclude for a missing control -- by MISSING VARIABLE
    and by MECHANISM (Item 1). Replaces the previous blanket "ACS suppression"
    note, which the data does not support: in this run all missing controls are
    ACS JOIN MISSES (fips11 absent from the baseline ACS tenure/poverty extract),
    a tract-universe/vintage mismatch, not value suppression. Prints the
    breakdown and returns it (for tests / machine-readable reuse).
    """
    n = len(df)
    finite = np.isfinite(df[CONTROL_COLS].to_numpy(dtype=float))
    missing_any = ~finite.all(axis=1)
    per_var = {c: int((~np.isfinite(df[c].to_numpy(dtype=float))).sum()) for c in CONTROL_COLS}
    # ACS-derived controls (homeownership, poverty) vs NFIP-derived (sfha, prefirm)
    acs_absent = df[_ACS_RAW_COLS].isna().all(axis=1).to_numpy()   # never matched the ACS extract
    acs_ctrl_missing = (~np.isfinite(df["homeownership_rate"].to_numpy(dtype=float))
                        | ~np.isfinite(df["poverty_rate"].to_numpy(dtype=float)))
    join_miss = int((acs_ctrl_missing & acs_absent).sum())
    present_but_missing = int((acs_ctrl_missing & ~acs_absent).sum())
    out = {
        "n_tracts": n, "n_missing_any_control": int(missing_any.sum()),
        "per_variable_missing": per_var,
        "acs_control_missing": int(acs_ctrl_missing.sum()),
        "acs_join_miss": join_miss,
        "acs_present_but_missing": present_but_missing,
    }
    if out["n_missing_any_control"]:
        print(f"  Control completeness: {out['n_missing_any_control']:,} of {n:,} tracts miss >=1 "
              f"control (excluded by the per-outcome drop_incomplete, not here). By variable:")
        for c in CONTROL_COLS:
            src = "ACS B25003/B17001" if c in ("homeownership_rate", "poverty_rate") else "NFIP baseline aggregate"
            print(f"     {c:20s} missing: {per_var[c]:>6,}   ({src})")
        print(f"     ACS-control missing = {out['acs_control_missing']:,} tracts: "
              f"{join_miss:,} are ACS JOIN MISSES (fips11 absent from the {BASELINE_YEAR} ACS "
              f"tenure/poverty extract), {present_but_missing:,} are present-but-suppressed / "
              f"zero-denominator.")
        if join_miss and not present_but_missing:
            print(f"     -> ALL are join misses: tracts in the FIAR panel (income rescued by "
                  f"07_acs_nfip_match's crosswalk) but absent from the ACS tract universe -- a VINTAGE/"
                  f"UNIVERSE mismatch, NOT value suppression. See docs/10_cer_exclusion_audit.md.")
    return out


def drop_incomplete(df: pd.DataFrame, cols: List[str], label: str, attrition_log: AttritionLog) -> pd.DataFrame:
    """Drop rows with any NaN among *cols*, logged under filter id *label*."""
    mask = df[cols].notna().all(axis=1) & np.isfinite(df[cols].to_numpy(dtype=float)).all(axis=1)
    return apply_filter(df, mask, label, f"missing/non-finite value in {cols}", attrition_log)


# =============================================================
# STEP E — HBS(tau*): household-level translation
# =============================================================

# Bracket (lower, upper) USD boundaries, in B19001_MIDPOINTS order -- used
# only by the linear-interpolation sensitivity variant of HBS.
B19001_BOUNDS: dict[str, Tuple[float, float]] = {
    "hh_lt10k": (0, 10_000), "hh_10k_15k": (10_000, 15_000), "hh_15k_20k": (15_000, 20_000),
    "hh_20k_25k": (20_000, 25_000), "hh_25k_30k": (25_000, 30_000), "hh_30k_35k": (30_000, 35_000),
    "hh_35k_40k": (35_000, 40_000), "hh_40k_45k": (40_000, 45_000), "hh_45k_50k": (45_000, 50_000),
    "hh_50k_60k": (50_000, 60_000), "hh_60k_75k": (60_000, 75_000), "hh_75k_100k": (75_000, 100_000),
    "hh_100k_125k": (100_000, 125_000), "hh_125k_150k": (125_000, 150_000),
    "hh_150k_200k": (150_000, 200_000), "hh_200k_plus": (200_000, float("inf")),
}


# Set once by main() so the scope-free tercile helper can locate fiar_tract without
# threading proc_dir through every _income_tercile_masks() caller. None until main()
# runs (the local-cut fallback in _income_tercile_masks() then applies).
_PROC_DIR: Optional[str] = None


def _national_income_tercile_cuts(proc_dir: str) -> Tuple[float, float]:
    """
    THE canonical project-wide income-tercile cut, MOVED to
    core_stats.national_income_tercile_cuts on 2026-07-29 and kept here only as
    the thin path-resolving wrapper its callers already had.

    It lived in this file because SQ2 needed it first, and 10_SQ2_indicators.py
    then had to import a digit-prefixed ANALYSIS stage by file path to reach the
    one definition of "low / medium / high income" the whole thesis rests on.
    The definition now sits in the neutral numerical layer; this function only
    turns *proc_dir* into the baseline fiar_tract path.
    """
    return core_stats.national_income_tercile_cuts(
        os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=BASELINE_YEAR)))


def _income_tercile_masks(
    inc: np.ndarray, w: np.ndarray,
) -> Tuple[dict[str, np.ndarray], float, float]:
    """
    Policy-weighted terciles of tract median household income (B19013), cut EXACTLY as
    10_SQ2_indicators.py's assign_income_groups() does (weight = baseline
    in-force policies). SINGLE source for EVERY tercile cut in this script -- the
    HBS-by-tercile decomposition (Step E), the above-threshold x tercile interaction
    (Extension 4 / Extension 9's own-outcome analogue, via income_tercile_interaction()),
    and the H2 year-change
    test -- so a tract can never land in a different low/medium/high band depending on
    which consumer asked.

    The cut POINTS come from the FULL national baseline panel (_national_income_tercile_
    cuts), NOT from the *inc*/*w* passed in, whenever INCOME_TERCILES_NATIONAL is set and
    main() has recorded proc_dir. That makes the bands scope-free: the FL/AZ re-run
    (11_SQ3_statecomparison.py) reuses the SAME national dollar cuts instead of re-cutting
    on its FL/AZ subsample. With the flag off (or before main() sets _PROC_DIR), the cut
    falls back to the terciles of the *inc*/*w* actually passed (the active scope/sample).
    Either way membership uses inc <= lo_cut (low), lo_cut < inc <= hi_cut (medium), inc >
    hi_cut (high); NaN income falls in NO group.

    BOTH branches now cut with core_stats.weighted_quantiles (changed 2026-07-29,
    preregistration entry 3): the canonical branch reaches it through
    _national_income_tercile_cuts, and the fallback calls it directly. It used to
    call policy_weighted_quantiles, whose unstable sort made the fallback cut
    depend on tie order -- a different sort from the canonical cut it stands in
    for, which is the defect the entry retires. The fallback itself STAYS: it is
    the branch taken on a plain import, before main() records _PROC_DIR, which is
    how tests reach this function.

    Returns ({"low","medium","high"} -> boolean tract mask, lo_cut, hi_cut). Tracts with
    a missing (NaN) income fall in NO group (the caller reports the drop count).
    """
    has_inc = np.isfinite(inc)
    if INCOME_TERCILES_NATIONAL and _PROC_DIR is not None:
        lo_cut, hi_cut = _national_income_tercile_cuts(_PROC_DIR)
    else:
        lo_cut, hi_cut = core_stats.weighted_quantiles(
            inc[has_inc], w[has_inc], [100.0 / 3.0, 200.0 / 3.0])
    masks = {
        "low":    has_inc & (inc <= lo_cut),
        "medium": has_inc & (inc > lo_cut) & (inc <= hi_cut),
        "high":   has_inc & (inc > hi_cut),
    }
    return masks, float(lo_cut), float(hi_cut)


def compute_hbs(df: pd.DataFrame, tau_hat: float, premium_col: str = "median_premium") -> pd.DataFrame:
    """
    Step E: translate tau_hat to the household level (proposal Section 3.3).
    Y* = premium / tau_hat, where *premium_col* MUST match the premium
    definition tau_hat was estimated on -- "median_premium" for the CBO
    definition (FIAR_median = median_premium/income) or "mean_premium" for
    the Choi definition (FIAR_mean = mean_premium/income), per
    FIAR_DEFINITION_COLS. Mixing premium definitions here (e.g. always using
    median_premium regardless of which FIAR_DEFINITIONS entry tau_hat came
    from) would silently bias Y* and therefore HBS.

    HBS(tau*) = share of households in B19001 classes whose midpoint < Y*,
    per tract (default: step function -- whole classes only). A linear-
    interpolation sensitivity variant (HBS_interp) is also reported: within
    the single bracket straddling Y* (by boundary, not midpoint), households
    are assumed uniformly distributed and only the sub-bracket share below Y*
    is counted.

    Returns
    -------
    pd.DataFrame
        One row per tract: fips11, propertyState, Y_star, hh_total, HBS,
        HBS_low/mid/high (cut on B19001 bracket boundaries, so no class is
        split), and HBS_interp (sensitivity variant).
    """
    # PROVENANCE: no Hansen analogue — own addition (household-burden-share translation of tau_hat).
    Y_star = df[premium_col] / tau_hat

    below_step = pd.DataFrame(index=df.index)
    for col, mid in B19001_MIDPOINTS.items():
        below_step[col] = np.where(Y_star > mid, df[col], 0.0)

    below_interp = below_step.copy()
    for col, (lo, hi) in B19001_BOUNDS.items():
        straddles = (Y_star > lo) & (Y_star <= hi) & np.isfinite(hi)
        frac = ((Y_star - lo) / (hi - lo)).clip(0.0, 1.0)
        below_interp[col] = np.where(straddles, df[col] * frac, below_step[col])

    hh_total = df["hh_total"].replace(0, np.nan)
    out = pd.DataFrame({
        "fips11": df["fips11"], "propertyState": df["propertyState"],
        "Y_star": Y_star, "hh_total": df["hh_total"],
        "HBS": below_step[B19001_COLS].sum(axis=1) / hh_total,
        "HBS_low": below_step[HBS_LOW_COLS].sum(axis=1) / hh_total,
        "HBS_mid": below_step[HBS_MID_COLS].sum(axis=1) / hh_total,
        "HBS_high": below_step[HBS_HIGH_COLS].sum(axis=1) / hh_total,
        "HBS_interp": below_interp[B19001_COLS].sum(axis=1) / hh_total,
    })
    return out


def hbs_by_income_tercile(
    hbs: np.ndarray, inc: np.ndarray, w: np.ndarray,
) -> Tuple[pd.DataFrame, np.ndarray, float, float]:
    """
    HBS on the SAME groups as 10_SQ2_indicators.py: policy-weighted national
    terciles of tract median household income. This is a DIFFERENT cut from compute_hbs()'s
    HBS_low/mid/high -- those partition the BURDENED HOUSEHOLDS by their own B19001 income
    band and so SUM to HBS. Here whole TRACTS are grouped by neighbourhood median income
    and the mean HBS WITHIN each tercile is reported: a CONDITIONAL mean, NOT an additive
    decomposition. The three group means do not sum to HBS; their POLICY-WEIGHTED average
    recovers the (policy-weighted) overall HBS. Per group we report n_tracts, the unweighted
    tract-mean HBS (same convention as the printed "Overall"), and the policy-weighted mean
    HBS (the 10_SQ2_indicators-consistent statistic).

    Returns (summary DataFrame low/medium/high; per-tract tercile-label array aligned to the
    inputs, "" for income-unmatched tracts; lo_cut, hi_cut).
    """
    # PROVENANCE: no Hansen analogue — own addition (HBS by income tercile).
    masks, lo_cut, hi_cut = _income_tercile_masks(inc, w)
    bands = {"low": (float("-inf"), lo_cut), "medium": (lo_cut, hi_cut), "high": (hi_cut, float("inf"))}
    labels = np.full(len(hbs), "", dtype=object)
    rows = []
    for g in ("low", "medium", "high"):
        m = masks[g]
        labels[m] = g
        valid = m & np.isfinite(hbs)
        wv = w[valid]
        mean_uw = float(np.mean(hbs[valid])) if valid.any() else float("nan")
        mean_pw = float(np.sum(hbs[valid] * wv) / np.sum(wv)) if wv.sum() > 0 else float("nan")
        rows.append({
            "income_tercile": g, "income_lo": bands[g][0], "income_hi": bands[g][1],
            "n_tracts": int(m.sum()), "hbs_mean": mean_uw, "hbs_mean_pw": mean_pw,
        })
    return pd.DataFrame(rows), labels, lo_cut, hi_cut


def build_hbs_table(
    df: pd.DataFrame, results: dict[str, dict[str, Any]], q_col: str, premium_col: str,
) -> Optional[Tuple[pd.DataFrame, pd.DataFrame]]:
    """
    Step E for the primary run: HBS(tau_hat) per tract, at CER's OWN estimated
    threshold, on CER's OWN estimation sample.

    CER is the threshold this translation is about. It is the extensive margin --
    whether a household keeps a policy at all -- so "how many households face a
    premium at or above tau_hat times their income" is the question its tau
    answers. CDI/DII condition on survival and have their own (different) breaks;
    translating one outcome's tau through another outcome's sample would describe
    neither.

    The sample comes from prepare_outcome_sample(), NOT from a second filter
    written here, so the households counted are exactly the ones the threshold was
    estimated on. *premium_col* is FIAR_DEFINITION_COLS's partner of *q_col* --
    compute_hbs()'s Y* = premium / tau_hat is only meaningful when the premium
    definition matches the FIAR definition tau_hat came from.

    This is a TRANSLATION of an estimate, not an estimate: it re-runs no
    regression, re-searches no threshold, and enters no verdict.

    Returns (per-tract frame, income-tercile summary), or None when CER did not
    estimate.
    """
    cer = results.get("CER")
    if cer is None or not cer.get("estimation_ok"):
        return None
    tau_hat = float(cer["tau_hat"])
    if not np.isfinite(tau_hat) or tau_hat <= 0:
        return None

    sub, _ = prepare_outcome_sample(df, "CER", q_col)
    sub = sub.reset_index(drop=True)
    needed = [premium_col, "hh_total", "median_hh_income", "fips11", "propertyState"] + list(B19001_COLS)
    missing = [col for col in needed if col not in sub.columns]
    if missing:
        raise KeyError(
            f"build_hbs_table(): the Step A-C panel is missing {missing} -- HBS is a "
            f"B19001 household-bracket statistic and cannot be computed without them. "
            f"They come from fiar_tract_{BASELINE_YEAR}; check that Steps B/C did not "
            f"drop them.")

    hbs = compute_hbs(sub, tau_hat, premium_col).reset_index(drop=True)
    inc = sub["median_hh_income"].to_numpy(dtype=float)
    wt = sub["weight"].to_numpy(dtype=float)
    tercile_summary, labels, lo_cut, hi_cut = hbs_by_income_tercile(
        hbs["HBS"].to_numpy(dtype=float), inc, wt)

    hbs = hbs.assign(
        income_tercile=labels,
        median_hh_income=inc,
        weight=wt,
        fiar=sub[q_col].to_numpy(dtype=float),
        outcome="CER",
        tau_hat=tau_hat,
        premium_column=premium_col,
        fiar_definition="CBO",
        income_tercile_lo_cut=lo_cut,
        income_tercile_hi_cut=hi_cut,
    )
    tercile_summary = tercile_summary.assign(outcome="CER", tau_hat=tau_hat,
                                             fiar_definition="CBO")
    return hbs, tercile_summary


def print_hbs_report(hbs: pd.DataFrame, tercile_summary: pd.DataFrame) -> None:
    """Step E console block. Reporting only -- reads what build_hbs_table() computed."""
    tau = float(hbs["tau_hat"].iloc[0])
    overall_uw = float(hbs["HBS"].mean())
    wv = hbs["weight"].to_numpy(dtype=float)
    hv = hbs["HBS"].to_numpy(dtype=float)
    ok = np.isfinite(hv) & np.isfinite(wv)
    overall_pw = float(np.sum(hv[ok] * wv[ok]) / np.sum(wv[ok])) if ok.any() and wv[ok].sum() > 0 else float("nan")
    print(f"\nStep E -- household burden share at CER's threshold "
          f"(tau_hat = {fiar_ratio_to_pct(tau):.2f}% of income)")
    print(f"   Y* = {hbs['premium_column'].iloc[0]} / tau_hat: the income below which a "
          f"household's premium reaches tau_hat.")
    print(f"   HBS over {len(hbs):,} tracts: tract-mean {overall_uw:.3f}, "
          f"policy-weighted {overall_pw:.3f}")
    print(f"   {'tercile':<8} {'n_tracts':>9} {'HBS (tract-mean)':>18} {'HBS (policy-wt)':>17}")
    for _, r in tercile_summary.iterrows():
        print(f"   {r['income_tercile']:<8} {int(r['n_tracts']):>9,} "
              f"{r['hbs_mean']:>18.3f} {r['hbs_mean_pw']:>17.3f}")
    print("   (Conditional means by NEIGHBOURHOOD income tercile -- these do NOT sum to "
          "the overall HBS; the additive split is HBS_low/mid/high, which partitions the "
          "burdened households by their OWN B19001 bracket.)")


# =============================================================
# STEP F — robustness / extensions (Section 6 of the brief)
# =============================================================

def income_tercile_interaction(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray, cluster_ids: np.ndarray,
    income: np.ndarray, gamma_hat: float, spec: str = SPEC_DEFAULT,
) -> Tuple[pd.DataFrame, dict[str, Any]]:
    """
    Section 6, extension 4: at the FIXED gamma_hat (no per-tercile
    re-estimation -- too few tracts per regime within a tercile), augment the
    regime design with above-threshold x income-tercile interaction terms,
    to see whether the slope shift further varies by tract income tercile.
    Income terciles are cut through _income_tercile_masks() -- the SAME single
    source as HBS (Step E) and the H2 test -- so a tract lands in
    the same low/medium/high band everywhere. (An earlier version cut its own
    terciles here via np.digitize, which disagreed with the masks at exact
    boundary ties and mis-placed NaN income into the top band.)

    Returns
    -------
    tuple[pd.DataFrame, dict]
        (coefficient table for the two interaction terms, {"n", "n_clusters"}).
    """
    # PROVENANCE: no Hansen analogue — own addition (above-threshold x income-tercile interaction extension).
    masks, _lo_cut, _hi_cut = _income_tercile_masks(income, w)
    above = (q > gamma_hat).astype(float)
    is_mid = masks["medium"].astype(float)
    is_high = masks["high"].astype(float)

    Z_base, names_base = _design_matrix(q, X, gamma_hat, spec)
    Z = np.column_stack([Z_base, above * is_mid, above * is_high])
    names = names_base + ["above_x_mid_tercile", "above_x_high_tercile"]

    sw = np.sqrt(w)
    Zw, yw = Z * sw[:, None], y * sw
    coef = np.linalg.solve(Zw.T @ Zw, Zw.T @ yw)
    resid = y - Z @ coef
    vcov, G = cluster_robust_vcov(Z, resid, w, cluster_ids)
    se = np.sqrt(np.diag(vcov))

    rows = []
    for nm, c_, s_ in zip(names, coef, se):
        z = c_ / s_ if s_ > 0 else np.nan
        p = 2 * (1 - normal_cdf(abs(z))) if np.isfinite(z) else np.nan
        rows.append({"term": nm, "coef": float(c_), "se": float(s_), "p_two_sided": float(p)})
    return pd.DataFrame(rows), {"n": len(y), "n_clusters": G}


def external_threshold_comparison(tau_hat: float, proc_dir: str, fiar_definition: str) -> Optional[pd.DataFrame]:
    """
    Section 6, extension 2: descriptive-only comparison of tau_hat against
    the national policy-weighted FIAR_median percentiles for BASELINE_YEAR,
    read from the canonical SQ1 PRIMARY table
    (output/tables/sq1/primary/06_fiar_percentiles_by_year.csv, produced by
    09_SQ1_national.py) -- NOT a re-estimation, just validation against where
    tau_hat sits relative to the national P75/P90/P95.

    That table's P-columns are POLICY-WEIGHTED percentiles of the CBO definition
    (FIAR_median) only; for the Choi definition it carries the equally-weighted
    median alone (a single number, not a P75/P90/P95 spread). For
    fiar_definition="Choi" this comparison is therefore skipped (returns None)
    rather than silently comparing against the wrong definition's percentiles.

    NOTE ON PATHS: the SQ1 tables moved out of data/processed/ on 2026-07-27, so
    this reads from the project root rather than from *proc_dir*. Missing input
    fails loudly -- there is deliberately no fallback to the retired location.
    """
    if fiar_definition != "CBO":
        print(f"    Skipped: {FIAR_NATIONAL_PCT_FILENAME} has no policy-weighted percentile "
              f"spread for the '{fiar_definition}' definition (only FIAR_median/CBO).")
        return None
    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _pct_path = os.path.join(_base, SQ1_PRIMARY_TABLE_DIR, FIAR_NATIONAL_PCT_FILENAME)
    if not os.path.exists(_pct_path):
        raise FileNotFoundError(
            f"Missing {SQ1_PRIMARY_TABLE_DIR}/{FIAR_NATIONAL_PCT_FILENAME}. "
            "Run `python src/09_SQ1_national.py` first. (This table moved out of "
            "data/processed/ in the 2026-07-27 SQ1 refactor.)")
    df = pd.read_csv(_pct_path)
    row = df[df["year"] == BASELINE_YEAR].iloc[0]
    # Guard: the primary table's percentile set is driven by sq1_core's
    # DISTRIBUTION_PERCENTILES and is not guaranteed to include every
    # EXTERNAL_PCTLS entry. Compare only the percentiles actually present, and
    # warn about any that are missing, rather than raising a bare KeyError.
    present = [p for p in EXTERNAL_PCTLS if f"P{p}" in df.columns]
    missing = [p for p in EXTERNAL_PCTLS if f"P{p}" not in df.columns]
    if missing:
        print(f"    WARNING: {FIAR_NATIONAL_PCT_FILENAME} has no column(s) "
              f"{[f'P{p}' for p in missing]} -- skipping those percentiles in the "
              f"external comparison (available: {sorted(c for c in df.columns if c.startswith('P'))}).")
    if not present:
        print("    Skipped external comparison entirely: none of "
              f"{[f'P{p}' for p in EXTERNAL_PCTLS]} present in {FIAR_NATIONAL_PCT_FILENAME}.")
        return None
    out = pd.DataFrame({
        "percentile": [f"P{p}" for p in present],
        "national_value": [row[f"P{p}"] for p in present],
        "tau_hat": tau_hat,
        "tau_hat_minus_national": [tau_hat - row[f"P{p}"] for p in present],
    })
    return out



# =============================================================
# MAIN
# =============================================================

# =============================================================
# H3 ANALYTICAL CORE
# -------------------------------------------------------------
# The three questions the primary analysis answers, for each of CER/CDI/DII:
#   (1) does a threshold exist?  -> existence_test() + Holm  (Step 1)
#   (2) where is it?             -> estimate_threshold() + cluster bootstrap CI (Step 2)
#   (3) how does the slope change? -> two-sided Delta-beta test that RE-SEARCHES tau
#       inside every county bootstrap draw (bootstrap_threshold_and_slope, Step 3)
# plus the shape classifier, the weak-identification diagnostics, and the H3
# verdict logic. Every function here is a pure calculation -- it never prints and
# never writes files (reporting/IO live in the orchestration + writer layer).
# =============================================================

H3_ALPHA: float = 0.05                 # significance level for the primary H3 verdict
WEAK_ID_MIN_REGIME_COUNTIES: int = 10  # a regime with fewer distinct counties -> too_few_counties flag
WEAK_ID_MIN_REGIME_TRACTS: int = 30    # a regime with fewer tracts -> insufficient_common_support
WEAK_ID_FLAT_SSE_FRAC: float = 1e-4    # relative SSE drop below this -> objective_profile_flat
WEAK_ID_WIDE_CI_FRAC: float = 0.50     # cluster CI wider than this share of the grid span -> wide
BOOT_MIN_VALID_FRAC: float = 0.90      # < this fraction of bootstrap draws valid -> excessive_bootstrap_failures

# --- readable-unit conversions (full precision kept in the data; these are for
#     display and for the human-readable columns of threshold_h3_summary.csv) ---
# FIAR is a decimal ratio (0.0100 = 1.00% of household income). CER/CDI/DII are
# decimal ratios too (0.01 = 1 percentage point). A slope beta = d(outcome ratio)
# / d(FIAR ratio); a 0.1-percentage-point rise in FIAR is a 0.001 rise in the FIAR
# ratio, so the outcome moves by beta*0.001 in ratio units = beta*0.1 in outcome
# percentage points. Hence slope_per_tenth_pp = 0.1 * beta. All three verified in
# tests/test_threshold_h3.py::TestUnitConversion.
FIAR_RATIO_TO_PCT: float = 100.0       # ratio -> % of income
OUTCOME_RATIO_TO_PP: float = 100.0     # ratio -> percentage points
FIAR_TENTH_PP_IN_RATIO: float = 0.001  # 0.1 percentage point of FIAR, in ratio units


def fiar_ratio_to_pct(x: float) -> float:
    """FIAR decimal ratio -> percent of household income (0.0100 -> 1.00)."""
    return x * FIAR_RATIO_TO_PCT


def outcome_ratio_to_pp(x: float) -> float:
    """Outcome decimal ratio -> percentage points (0.01 -> 1.00)."""
    return x * OUTCOME_RATIO_TO_PP


def slope_per_tenth_pp(beta: float) -> float:
    """Regression slope (d outcome-ratio / d FIAR-ratio) expressed as the outcome
    change in PERCENTAGE POINTS associated with a 0.1-percentage-point rise in
    FIAR. = beta * FIAR_TENTH_PP_IN_RATIO * OUTCOME_RATIO_TO_PP = beta * 0.1."""
    return beta * FIAR_TENTH_PP_IN_RATIO * OUTCOME_RATIO_TO_PP


def _plus_one_two_sided_p(diffs: np.ndarray, null_value: float = 0.0) -> float:
    """Two-sided plus-one bootstrap p-value for H0: parameter = null_value, from a
    bootstrap distribution *diffs* of the parameter. p = 2*min(F_le, F_ge) capped
    at 1, with each tail using the plus-one estimator (1+count)/(1+n). Never
    returns exactly 0 and never exceeds 1 (Davison & Hinkley 1997).

    Deviation from Hansen: his Monte-Carlo p-value is mean(boot>=obs)
    (thr_test.R L196, thr_het.R L227), which can return exactly 0; this uses the
    two-sided plus-one estimator instead so a zero-in-tail draw cannot read as
    p=0."""
    # PROVENANCE: Hansen thr_test.R L196, thr_het.R L227 — generalised; see "Deviation" above.
    d = diffs[np.isfinite(diffs)]
    n = len(d)
    if n == 0:
        return float("nan")
    n_le = int(np.sum(d <= null_value))
    n_ge = int(np.sum(d >= null_value))
    p = 2.0 * min((1 + n_le) / (1 + n), (1 + n_ge) / (1 + n))
    return float(min(p, 1.0))


def _centered_bootstrap_p(boot_draws: np.ndarray, estimate_hat: float) -> float:
    """
    Null-recentred ("basic"-bootstrap) two-sided p (Item 3), reported ALONGSIDE
    the primary plus-one percentile p -- NOT replacing it.

    The ordinary bootstrap distribution of the estimate is centred on the observed
    estimate, not on the null. This recentres it to the null:
        centered = boot_draw - estimate_hat
        p = (1 + #{|centered| >= |estimate_hat|}) / (1 + n_valid)
    i.e. how often resampling noise around the null would produce a departure as
    large as the observed estimate. A calibration study under a no-threshold DGP
    with county-correlated errors (docs/10_bootstrap_p_calibration.md) found BOTH
    this and the plus-one p CONSERVATIVE (neither over-rejects). Per Leandra's
    decision the two are CO-PRIMARY: both are Holm-corrected and reported, and a
    slope/level shift is "supported" only when BOTH reject (a disagreement is
    flagged, never silently resolved).
    """
    # PROVENANCE: no Hansen analogue — own addition; see docstring.
    d = boot_draws[np.isfinite(boot_draws)]
    n = len(d)
    if n == 0 or not np.isfinite(estimate_hat):
        return float("nan")
    centered = d - estimate_hat
    return float((1 + int(np.sum(np.abs(centered) >= abs(estimate_hat)))) / (1 + n))


def bootstrap_threshold_and_slope(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray, cluster_ids: np.ndarray,
    spec: str, trim_fraction: float, min_regime_frac: float, grid_max_points: int,
    n_boot: int, seed: int,
) -> dict[str, Any]:
    """
    Step 2 (location CI) and Step 3 (two-sided slope-change test) in ONE
    county-block bootstrap. Each draw resamples whole counties (county5) with
    replacement, rebuilds the sample, and repeats the COMPLETE threshold search
    (grid + concentration) AND the regime WLS -- so both the tau_hat CI and the
    Delta-beta = beta_above - beta_below inference propagate threshold-estimation
    uncertainty (unlike slope_inference()'s as-if-tau-known cluster-normal test,
    which is retained separately as the "conditional on the estimated threshold"
    technical value).

    The primary slope-change test is the TWO-SIDED plus-one p-value of the
    bootstrap Delta-beta distribution against 0 -- it supports an upward OR a
    downward shift, never only "steepening" (H3 requirement).

    Returns a dict with tau_ci_(lo|hi), beta_diff_(ci_lo|ci_hi), beta_diff_p_two_sided,
    beta_below_boot_mean, beta_above_boot_mean, the level-jump percentile CI /
    plus-one p / boot mean (level_jump_ci_lo/hi, level_jump_p_two_sided,
    level_jump_boot_mean), n_valid, n_requested, and the raw taus/diffs/deltas
    arrays (for diagnostics/figures).

    Rationale: no Hansen analogue. His thr_est.R propagates threshold uncertainty
    into per-regime coefficient REGIONS via a two-step union over the gamma-set
    (L227-266); this instead re-searches tau inside every county-block draw and
    takes the percentile CI / plus-one p of the resulting Delta-beta distribution
    -- a two-sided slope-change test, not a set of per-coefficient regions.
    """
    # PROVENANCE: no Hansen analogue — own addition; see "Rationale" above.
    rng = np.random.default_rng(seed)
    clusters = np.unique(cluster_ids)
    idx_by_cluster = {c: np.flatnonzero(cluster_ids == c) for c in clusters}
    taus = np.empty(n_boot)
    diffs = np.empty(n_boot)
    b1s = np.empty(n_boot)
    b2s = np.empty(n_boot)
    deltas = np.empty(n_boot)   # level jump at each draw's OWN tau_b (Task 1)
    n_ok = 0
    for _ in range(n_boot):
        drawn = rng.choice(clusters, size=len(clusters), replace=True)
        rows = np.concatenate([idx_by_cluster[c] for c in drawn])
        yb, qb, Xb, wb = y[rows], q[rows], X[rows], w[rows]
        try:
            grid_b = build_threshold_grid(qb, wb, trim_fraction, grid_max_points, min_regime_frac)
            if len(grid_b) == 0:
                continue
            tau_b, _, fit_b = estimate_threshold(yb, qb, Xb, wb, grid_b, spec)
        except np.linalg.LinAlgError:
            continue
        nm, cf = fit_b["names"], fit_b["coef"]
        b1 = float(cf[nm.index("beta1")])
        b2 = float(cf[nm.index("beta2")])
        # Level jump at the threshold, from THIS draw's own coefficients and tau_b
        # (not tau_hat): delta = (alpha2-alpha1) + (beta2-beta1)*tau_b. For
        # common_intercept the single shared alpha makes the first bracket vanish,
        # leaving delta = (beta2-beta1)*tau_b. Reads only coefficients the draw has
        # already produced -- adds NO rng call (rule 0.2).
        if "alpha1" in nm:
            a1 = float(cf[nm.index("alpha1")]); a2 = float(cf[nm.index("alpha2")])
        else:
            a1 = a2 = float(cf[nm.index("alpha")])
        delta_b = (a2 - a1) + (b2 - b1) * tau_b
        taus[n_ok], diffs[n_ok], b1s[n_ok], b2s[n_ok] = tau_b, b2 - b1, b1, b2
        deltas[n_ok] = delta_b
        n_ok += 1
    taus, diffs = taus[:n_ok], diffs[:n_ok]
    b1s, b2s, deltas = b1s[:n_ok], b2s[:n_ok], deltas[:n_ok]
    if n_ok == 0:
        nan = float("nan")
        return {"tau_ci_lo": nan, "tau_ci_hi": nan, "beta_diff_ci_lo": nan,
                "beta_diff_ci_hi": nan, "beta_diff_p_two_sided": nan,
                "beta_below_boot_mean": nan, "beta_above_boot_mean": nan,
                "level_jump_ci_lo": nan, "level_jump_ci_hi": nan,
                "level_jump_p_two_sided": nan, "level_jump_boot_mean": nan,
                "n_valid": 0, "n_requested": n_boot,
                "taus": taus, "diffs": diffs, "deltas": deltas}
    return {
        "tau_ci_lo": float(np.percentile(taus, 2.5)),
        "tau_ci_hi": float(np.percentile(taus, 97.5)),
        "beta_diff_ci_lo": float(np.percentile(diffs, 2.5)),
        "beta_diff_ci_hi": float(np.percentile(diffs, 97.5)),
        "beta_diff_p_two_sided": _plus_one_two_sided_p(diffs, 0.0),
        "beta_below_boot_mean": float(np.mean(b1s)),
        "beta_above_boot_mean": float(np.mean(b2s)),
        "level_jump_ci_lo": float(np.percentile(deltas, 2.5)),
        "level_jump_ci_hi": float(np.percentile(deltas, 97.5)),
        "level_jump_p_two_sided": _plus_one_two_sided_p(deltas, 0.0),
        "level_jump_boot_mean": float(np.mean(deltas)),
        "n_valid": n_ok, "n_requested": n_boot,
        "taus": taus, "diffs": diffs, "deltas": deltas,
    }


def classify_slope_shape(beta_below: float, beta_above: float,
                         adjusted_p: float, alpha: float = H3_ALPHA) -> str:
    """
    Programmatic shape label from the two slopes and the ADJUSTED two-sided
    slope-change p-value (Section 3). The curve is never called steeper or
    flatter on the point estimate alone -- if the adjusted two-sided test does
    not reject, the label is "No statistically clear slope change". Otherwise the
    sign of Delta-beta = beta_above - beta_below gives upward vs downward, and the
    signs of the two slopes distinguish steepening / flattening / reversal.

    Rationale: no Hansen analogue -- a descriptive labelling of the H3 slope-shift
    direction, external to his estimator.
    """
    # PROVENANCE: no Hansen analogue — own addition; see "Rationale" above.
    if not (np.isfinite(adjusted_p) and adjusted_p < alpha):
        return "No statistically clear slope change"
    diff = beta_above - beta_below
    if diff > 0:  # upward slope shift
        if beta_below > 0 and beta_above > 0:
            return "Upward slope shift: positive relationship becomes steeper"
        if beta_below < 0 and beta_above < 0:
            return "Upward slope shift: negative relationship flattens upward"
        if beta_below < 0 and beta_above > 0:
            return "Upward slope shift: relationship reverses from negative to positive"
        return "Upward slope shift"
    if diff < 0:  # downward slope shift
        if beta_below > 0 and beta_above > 0:
            return "Downward slope shift: positive relationship becomes flatter"
        if beta_below < 0 and beta_above < 0:
            return "Downward slope shift: negative relationship becomes steeper downward"
        if beta_below > 0 and beta_above < 0:
            return "Downward slope shift: relationship reverses from positive to negative"
        return "Downward slope shift"
    return "No statistically clear slope change"  # diff == 0 exactly


def describe_slope_pattern(beta_below: float, beta_above: float) -> str:
    """
    PURELY DESCRIPTIVE point-estimate pattern (Item 4) -- reports what the two
    fitted slopes LOOK like, with NO significance gate. This is deliberately
    separate from classify_slope_shape(), which requires the adjusted test to
    reject: the console reports the estimated pattern AND the (separate) statistical
    evidence, so a visible below->above shape is never hidden just because the
    difference is not statistically supported.

    Rationale: no Hansen analogue -- a descriptive summary of the point estimates.
    """
    # PROVENANCE: no Hansen analogue — own addition; see "Rationale" above.
    def sign(b: float) -> str:
        return "positive" if b > 0 else ("negative" if b < 0 else "zero")
    if not (np.isfinite(beta_below) and np.isfinite(beta_above)):
        return "n/a"
    # "near-zero" if the above slope is small relative to the below slope (or ~0).
    near_zero = (abs(beta_above) < 0.5 * abs(beta_below)) if beta_below != 0 else (abs(beta_above) < 1e-9)
    above = f"near-zero/slightly {sign(beta_above)}" if near_zero and beta_above != 0 else (
        "near zero" if near_zero else sign(beta_above))
    return f"below-threshold slope {sign(beta_below)} -> above-threshold slope {above}"


# H3 verdict category strings (Section 4) -- the ONLY values outcome_h3_verdict takes.
H3_VERDICT_SUPPORTED = "H3 supported for this outcome"
H3_VERDICT_CONTRADICTED = "Threshold exists, but H3 direction is contradicted"
# Item 5: the joint existence test rejected, but NEITHER component test (level
# jump 4a, slope change 4b) does -- so a structural break is supported while its
# decomposition into a level vs a slope shift is not resolved.
H3_VERDICT_NO_SLOPE_CHANGE = "Joint structural break supported; decomposition inconclusive"
H3_VERDICT_NO_THRESHOLD = "Threshold existence not supported"
H3_VERDICT_WEAK = "Threshold estimate weakly identified"
H3_VERDICT_INSUFFICIENT = "Insufficient data or estimation failed"
# A level shift at the threshold WITHOUT a supported slope change. Descriptive
# only: H3 is a statement about the FIAR->outcome SLOPE, so this is reported as
# what was found and is NEVER counted as support for H3 (see
# _overall_h3_conclusion() and assign_h3_verdict()).
H3_VERDICT_LEVEL_ONLY = "Threshold exists as a level shift; no slope change"


def compute_weak_id_flags(
    tau_hat: float, grid: Optional[np.ndarray], sse_seq: Optional[np.ndarray],
    sse_null: Optional[float], tau_ci_lo: float, tau_ci_hi: float,
    n_low: int, n_high: int, counties_below: int, counties_above: int,
    boot_valid: int, boot_requested: int, tau_boot_modal_share: float = 0.0,
) -> dict[str, Any]:
    """
    Separate, non-vague weak-identification diagnostics (Section 11). Each is an
    independent boolean; the human-readable *reason* is assembled from whichever
    fire. Location precision, slope direction and existence are kept distinct --
    a threshold is NOT flagged weak merely because its slope contradicts H3.

    Flags:
      threshold_at_grid_boundary   -- tau_hat sits at the first/last grid point
      confidence_interval_wide     -- cluster CI spans > WEAK_ID_WIDE_CI_FRAC of the grid
      objective_profile_flat       -- SSE barely improves at tau_hat vs the null
      too_few_counties_below/above -- a regime has < WEAK_ID_MIN_REGIME_COUNTIES counties
      excessive_bootstrap_failures -- < BOOT_MIN_VALID_FRAC of draws completed
      insufficient_common_support  -- a regime has < WEAK_ID_MIN_REGIME_TRACTS tracts
      bootstrap_threshold_multimodal -- tau_boot_modal_share > 0.5 AND the cluster
          CI is already wide: a dominant modal grid point with a wide CI signals a
          bimodal objective and therefore a poorly calibrated percentile interval

    Rationale: no Hansen analogue -- weak-identification diagnostics for the
    threshold, external to his estimator.
    """
    # PROVENANCE: no Hansen analogue — own addition; see "Rationale" above.
    flags: dict[str, Any] = {
        "threshold_at_grid_boundary": False,
        "confidence_interval_wide": False,
        "objective_profile_flat": False,
        "bootstrap_threshold_multimodal": False,   # set below (needs confidence_interval_wide)
        "too_few_counties_below": counties_below < WEAK_ID_MIN_REGIME_COUNTIES,
        "too_few_counties_above": counties_above < WEAK_ID_MIN_REGIME_COUNTIES,
        "excessive_bootstrap_failures": (boot_requested > 0
                                         and boot_valid < BOOT_MIN_VALID_FRAC * boot_requested),
        "insufficient_common_support": min(n_low, n_high) < WEAK_ID_MIN_REGIME_TRACTS,
    }
    if grid is not None and len(grid) > 0:
        flags["threshold_at_grid_boundary"] = bool(tau_hat <= grid[0] or tau_hat >= grid[-1])
        span = float(grid[-1] - grid[0])
        if span > 0 and np.isfinite(tau_ci_lo) and np.isfinite(tau_ci_hi):
            flags["confidence_interval_wide"] = bool((tau_ci_hi - tau_ci_lo) > WEAK_ID_WIDE_CI_FRAC * span)
    if sse_seq is not None and sse_null is not None and sse_null > 0:
        rel_drop = (sse_null - float(np.min(sse_seq))) / sse_null
        flags["objective_profile_flat"] = bool(rel_drop < WEAK_ID_FLAT_SSE_FRAC)
    # SOFT flag: a modal grid point dominating a wide CI is the fingerprint of a
    # bimodal objective -> the percentile CI is poorly calibrated. Gated on the
    # already-set wide-CI flag so it only fires where the CI is genuinely wide.
    flags["bootstrap_threshold_multimodal"] = bool(
        np.isfinite(tau_boot_modal_share) and tau_boot_modal_share > 0.5
        and flags["confidence_interval_wide"])

    reasons = {
        "threshold_at_grid_boundary": "located at the grid boundary",
        "objective_profile_flat": "objective profile is flat (threshold barely improves fit)",
        "confidence_interval_wide": "location is imprecise (wide cluster CI)",
        "bootstrap_threshold_multimodal": "bootstrap tau distribution is multimodal (modal grid point dominates a wide CI)",
        "too_few_counties_below": "few counties below the threshold",
        "too_few_counties_above": "few counties above the threshold",
        "insufficient_common_support": "a regime has few tracts (insufficient common support)",
        "excessive_bootstrap_failures": "many bootstrap draws failed",
    }
    fired = [reasons[k] for k in reasons if flags.get(k)]
    flags["weak_identification_flag"] = bool(fired)
    flags["weak_identification_reason"] = "; ".join(fired) if fired else ""
    # "Hard" location problems that make the regime split itself untrustworthy ->
    # drive the verdict to category 5. Softer flags (wide CI, few counties, boot
    # failures) are recorded but do not override the substantive slope verdict,
    # per Section 11 ("existence, location precision, and slope direction are
    # separate issues").
    flags["weak_identification_hard"] = bool(
        flags["threshold_at_grid_boundary"] or flags["objective_profile_flat"]
        or flags["insufficient_common_support"]
    )
    return flags


def assign_h3_verdict(
    estimation_ok: bool, existence_supported: bool, slope_supported: bool,
    level_jump_supported: bool, beta_diff: float, weak_identification_hard: bool,
) -> str:
    """
    The six mutually exclusive H3 verdict BRANCHES (Section 4), in precedence
    order: estimation failure > existence not supported > weak location > slope
    supported (upward = supported / downward = contradicted) > level jump only >
    neither. Direction alone is never a weak-identification downgrade.

    A supported level jump WITHOUT a supported slope change yields
    H3_VERDICT_LEVEL_ONLY -- descriptive, NOT support for H3 (H3 is a slope
    statement). It has lower precedence than a supported slope change.

    Rationale: no Hansen analogue -- maps the estimator's outputs to the H3
    hypothesis verdict, external to his estimator.
    """
    # PROVENANCE: no Hansen analogue — own addition; see "Rationale" above.
    if not estimation_ok:
        return H3_VERDICT_INSUFFICIENT
    if not existence_supported:
        return H3_VERDICT_NO_THRESHOLD
    if weak_identification_hard:
        return H3_VERDICT_WEAK
    if slope_supported:
        return H3_VERDICT_SUPPORTED if beta_diff > 0 else H3_VERDICT_CONTRADICTED
    if level_jump_supported:
        return H3_VERDICT_LEVEL_ONLY
    return H3_VERDICT_NO_SLOPE_CHANGE


# =============================================================
# PRIMARY H3 ORCHESTRATION
# -------------------------------------------------------------
# CER/CDI/DII are estimated symmetrically -- each gets its OWN threshold (no
# imposed CER tau), the partial-switching primary spec (H3_PRIMARY_SPEC =
# "switching_intercept": separate intercepts + FIAR slopes, common controls),
# and the same three steps. National scope, CBO FIAR only (Choi FIAR, the
# fully-switching spec, imposed-tau, weighting/pre-FIRM/building-only variants,
# HBS, income-tercile interaction, external-percentile and the H2 year-change
# test all live in 10b_SQ2_robustness.py -- see the module docstring).
# =============================================================

H3_PRIMARY_SPEC: str = "switching_intercept"   # partial-switching: intercept+FIAR slope switch, controls common
H3_OUTCOMES: List[str] = ["CER", "CDI", "DII"]
H3_OUTCOME_LABEL: dict[str, str] = {
    "CER": "Coverage Erosion Rate (extensive margin)",
    "CDI": "Coverage Decline Index (intensive margin)",
    "DII": "Deductible Increase Index (intensive margin)",
}
# Count-FREE margin descriptions only (Task 3): the realised sample counts and
# the actual full-exit contribution are appended at runtime by
# _sample_definition_string(), so no CSV string ever asserts a sample property
# (e.g. "full-exit tracts retained") that this run's data does not have.
H3_OUTCOME_SAMPLE: dict[str, str] = {
    "CER": "extensive margin: baseline tracts with >=1 baseline policy",
    "CDI": (f"intensive margin: survivor tracts with >= {MIN_POLICIES_BOTH_YEARS} "
            f"in-force policies in BOTH {OUTCOME_YEARS[0]} and {OUTCOME_YEARS[1]}"),
    "DII": (f"intensive margin: survivor tracts with >= {MIN_POLICIES_BOTH_YEARS} "
            f"in-force policies in BOTH {OUTCOME_YEARS[0]} and {OUTCOME_YEARS[1]}"),
}


def _sample_definition_string(
    outcome: str, n_tracts: int, n_before_control_filter: int, n_full_exit_retained: int,
) -> str:
    """Assemble the sample_definition from the REALISED counts (Task 3.3), so the
    CSV describes the estimation sample as it actually is, not as constructed."""
    base = H3_OUTCOME_SAMPLE[outcome]
    counts = (f"{n_tracts:,} tracts estimated "
              f"(of {n_before_control_filter:,} before the control-variable filter)")
    if outcome == "CER":
        exit_note = (f"{n_full_exit_retained:,} full-market-exit tracts (CER=1) retained"
                     if n_full_exit_retained > 0
                     else "NO full-market-exit tracts survive the control filter in this run "
                          "-- CER identified off partial exit only")
        return f"{base}; {counts}; {exit_note}"
    return f"{base}; {counts}"


def _realised_estimand(outcome: str, n_full_exit_retained: int) -> str:
    """The estimand the CER/CDI/DII regression ACTUALLY identifies in THIS run
    (Item 2). The CER FORMULA (n_0-n_1)/n_0 is unchanged, but when no full-exit
    tract survives the control filter the estimated relationship captures
    PROPORTIONAL policy-count decline only -- no complete tract-level exit is
    represented -- so it is not an extensive-margin (exit) model in this run."""
    if outcome == "CER":
        if n_full_exit_retained > 0:
            return (f"policy-count decline including {n_full_exit_retained:,} complete "
                    f"tract-level exit(s) (CER=1): extensive + intensive margin")
        return ("proportional policy-count decline ONLY; NO complete tract-level exits are "
                "represented (all full-exit tracts removed by the control filter)")
    if outcome == "CDI":
        return "per-policy coverage decline among survivor tracts (intensive margin)"
    return "per-policy deductible increase among survivor tracts (intensive margin)"


def _realised_outcome_label(outcome: str, n_full_exit_retained: int) -> str:
    """Display label that does not assert 'extensive margin' for CER when this
    run contains no complete exits (Item 2)."""
    if outcome == "CER" and n_full_exit_retained == 0:
        return "Coverage Erosion Rate (proportional policy-count decline; no complete exits)"
    return H3_OUTCOME_LABEL[outcome]


H3_OUTCOME_POSITIVE_MEANS: dict[str, str] = {
    "CER": "policy count fell / market exit rose",
    "CDI": "mean per-policy coverage fell",
    "DII": "mean per-policy deductible rose",
}

# =============================================================
# WHERE THIS STAGE WRITES  (D-RULE, 2026-08-02)
# =============================================================
# The boundary rule: canonical RESULT TABLES live under output/tables/, run logs
# under output/logs/, and data/processed/ holds INTERMEDIATE artefacts. This stage
# produces both kinds, so it has two output directories rather than one:
#
#   results_dir  threshold_h3_summary.csv, threshold_h3_hbs.csv and the manifest
#                — the thesis-ready tables and the record that ties them to a
#                commit. Under output/tables/sq2/, and therefore version-tracked.
#   proc_dir     the per-outcome regime panels, bootstrap draws, LR profiles and
#                the W6 residual diagnostics — figure INPUTS, regenerated by any
#                re-run, and large. They stay in data/processed/.
#
# Before 2026-08-02 both went to data/processed/, which is why the citable
# threshold tables were the only SQ2 results not under output/tables/ and were
# invisible to git. Smoke mirrors the whole layout under data/processed/smoke/,
# the same convention 12_SQ4_equity.resolve_run_paths uses, so a smoke run can
# never land on a citable path.
SQ2_RESULTS_SUBDIR: str = os.path.join("output", "tables", "sq2")
SMOKE_SUBDIR: str = os.path.join("data", "processed", "smoke")


def resolve_out_dirs(mode: str, base_dir: str) -> dict[str, str]:
    """The two directories this stage writes, for *mode*.

    final -> output/tables/sq2 (results) and data/processed (intermediates)
    smoke -> both mirrored under data/processed/smoke/, so nothing a smoke run
             writes can collide with a citable artefact.
    """
    if mode not in ("smoke", "final"):
        raise ValueError(f"mode must be 'smoke' or 'final', got {mode!r}")
    final = {"results_dir": os.path.join(base_dir, SQ2_RESULTS_SUBDIR),
             "proc_dir": os.path.join(base_dir, PROCESSED_DATA_DIR)}
    if mode == "final":
        return final
    root = os.path.join(base_dir, SMOKE_SUBDIR)
    return {k: os.path.join(root, os.path.relpath(p, base_dir))
            for k, p in final.items()}


THRESHOLD_H3_SUMMARY_FILENAME = "threshold_h3_summary.csv"
# NOTE (W6, 2026-07-31): this manifest is NOT part of the frozen SQ2 baseline —
# tests/baseline/sq2_current watches sq2_indicators_manifest.json and
# sq2_robustness_manifest.json, not this one. The W6 diagnostic files therefore
# extend its outputs list without needing a ledger licence. 10b_SQ2_robustness,
# whose manifest IS watched, calls neither run_h3_analysis nor
# estimate_outcome_h3 (it mirrors them), so it does not inherit these files and
# its outputs list is unchanged.
THRESHOLD_H3_MANIFEST_FILENAME = "threshold_h3_manifest.json"
THRESHOLD_H3_PANEL_TMPL = "threshold_h3_panel_{outcome}.parquet"
# W6 (2026-07-31): residual diagnostics of the FINAL fitted two-regime model, and
# the per-regime VIF table that extends 10b's watched sq2_collinearity_by_regime.
# NEW files: nothing frozen in the SQ2 baseline is touched, and the later
# 13_figures step reads these for the per-regime QQ / Tukey-Anscombe panels.
THRESHOLD_H3_RESID_DIAG_TMPL = "threshold_h3_residual_diagnostics_{outcome}.parquet"
THRESHOLD_H3_REGIME_VIF_TMPL = "threshold_h3_regime_vif_{outcome}.csv"
# Per-draw bootstrap distribution (Task 2.1) -- one row per valid draw, feeds
# 13_figures.py's bootstrap-distribution panel. Named h3 from the outset (new file).
THRESHOLD_H3_BOOTSTRAP_TMPL = "threshold_h3_bootstrap_{outcome}.parquet"
# Hansen (2000) concentrated objective over the SAME trimmed grid the argmin was
# taken on: SSE(gamma), LR_n(gamma) and the heteroskedasticity-robust LR*_n(gamma).
# READOUT ONLY -- every quantity in it is already computed inside
# estimate_outcome_h3(); nothing here selects tau_hat and nothing here enters a
# verdict. It exists because "how sharply is tau identified?" is a question the
# summary row's single CI cannot answer, and 13_figures.py's LR-profile figure
# had no input. NOTE the interval read off this curve is Hansen's LR inversion,
# which assumes INDEPENDENCE; the project's primary tau interval remains the
# county-block bootstrap (tau_ci_low/high_cluster).
THRESHOLD_H3_LR_PROFILE_TMPL = "threshold_h3_lr_profile_{outcome}.parquet"
# Step E: household-level translation of the CER threshold (per-tract HBS(tau_hat)).
THRESHOLD_H3_HBS_FILENAME = "threshold_h3_hbs.csv"

SMOKE_N_BOOT: int = 100      # smoke mode: enough to wire/validate, NOT valid for inference
FINAL_N_BOOT: int = 2000     # final mode: thesis-grade bootstrap draws


def apply_outcome_base_filters(
    df: pd.DataFrame, outcome: str, attrition_log: AttritionLog,
) -> pd.DataFrame:
    """
    THE outcome-sample rule, applied BEFORE the control-variable filter.

    ONE definition for both consumers: the primary (prepare_outcome_sample) and
    the robustness battery (10b_SQ2_robustness._variant_estimate). The battery
    used to build its own sample with `df[df["intensive_margin_sample"]]`, so a
    change on one side silently stopped the two being comparable -- which is
    what the CDI/DII floor below would otherwise have done.

    CER (extensive margin) keeps EVERY row, including the full-exit tracts with
    n_policies_y1 == 0 that carry CER = 1 (Section 9 guardrail).

    Every other outcome is an intensive-margin ratio of per-policy means and
    takes three conditions: a later-year policy at all (S1), at least
    MIN_POLICIES_BOTH_YEARS of them (S2), and at least that many in the BASELINE
    year too (S3) -- so NEITHER per-policy mean the ratio is built on rests on a
    sample the tract's baseline regression weight is misrepresenting. The branch
    is on the literal outcome name "CER" rather than on a margin flag because the
    battery passes variant columns (CDI_building, DII_building), all of which are
    intensive-margin.

    The baseline leg (S3) is preregistration entry 2
    (docs/preregistration_sq2.md §2), added 2026-07-29. Its predicate is
    n_policies -- the SAME column main() assigns to df["weight"], so the floor and
    the regression weight cannot come to disagree about what the baseline count is.

    Every filter goes through apply_filter(), so each lands in *attrition_log*
    under its own id and the counts are auditable per outcome; the two floor legs
    additionally report the WEIGHT each removes, which the tract counts alone do
    not show (a thin tract and a heavy one cost the same one row).

    This is the ONE place either floor is applied. 10b_SQ2_robustness._variant_sample
    calls this function rather than restating the rule, so the battery and the
    primary cannot describe different samples.
    """
    if outcome == "CER":
        return df
    base = apply_filter(
        df, df["intensive_margin_sample"], f"H3-{outcome}-S1",
        f"no in-force policy in {OUTCOME_YEARS[1]} (intensive-margin selection)",
        attrition_log)
    later = apply_filter(
        base, base["n_policies_y1"] >= MIN_POLICIES_BOTH_YEARS, f"H3-{outcome}-S2",
        f"fewer than {MIN_POLICIES_BOTH_YEARS} in-force policies in {OUTCOME_YEARS[1]}",
        attrition_log)
    both = apply_filter(
        later, later["n_policies"] >= MIN_POLICIES_BOTH_YEARS, f"H3-{outcome}-S3",
        f"fewer than {MIN_POLICIES_BOTH_YEARS} in-force policies in {OUTCOME_YEARS[0]}",
        attrition_log)
    _print_floor_weight(outcome, base, later, both)
    return both


def _print_floor_weight(
    outcome: str, before: pd.DataFrame, after_later: pd.DataFrame, after_both: pd.DataFrame,
) -> None:
    """Weight removed by each leg of the CDI/DII floor, printed beside
    apply_filter()'s tract counts.

    Reporting only -- it filters nothing and returns nothing. The weight is
    n_policies, the baseline count that IS the regression weight, so these lines
    say how much of the estimator's total weight each leg actually removed. Tract
    counts cannot answer that: the tracts a floor removes are by construction the
    thin ones, so a leg that looks large in rows can be small in weight."""
    w_before = float(before["n_policies"].sum())
    w_later = float(after_later["n_policies"].sum())
    w_both = float(after_both["n_policies"].sum())
    if w_before <= 0:
        return
    for leg, year, removed in ((f"H3-{outcome}-S2", OUTCOME_YEARS[1], w_before - w_later),
                               (f"H3-{outcome}-S3", OUTCOME_YEARS[0], w_later - w_both)):
        print(f"  weight {leg:<12} | floor on {year} "
              f"removed {removed:>12,.0f} of {w_before:>12,.0f} ({100 * removed / w_before:.4f}%)")


def prepare_outcome_sample(
    df: pd.DataFrame, outcome: str, q_col: str,
) -> Tuple[pd.DataFrame, dict[str, int]]:
    """Outcome-specific analysis sample (Section 5). CER starts from the extensive
    margin (full-exit tracts included); CDI/DII start from survivors carrying at
    least MIN_POLICIES_BOTH_YEARS policies in BOTH years -- BEFORE dropping rows
    with a missing outcome/FIAR/control. Both rules come from
    apply_outcome_base_filters(), which 10b uses too. The two margins are DIFFERENT
    constructions; whether the full-exit tracts actually survive the
    control-variable filter into the CER estimation sample is a data fact reported
    at runtime, not asserted here (Task 3).

    Returns (sub, meta) where meta carries the realised counts:
      n_before_control_filter -- rows entering drop_incomplete()
      n_full_exit_retained    -- rows with intensive_margin_sample == False that
                                 SURVIVE into the final estimation sample (0 for
                                 CDI/DII by construction; the CER extensive-margin
                                 contribution otherwise)."""
    log: AttritionLog = []
    base = apply_outcome_base_filters(df, outcome, log).copy()
    n_before = len(base)
    sub = drop_incomplete(base, [outcome, q_col] + CONTROL_COLS, f"H3-{outcome}", log)
    n_full_exit_retained = int((~sub["intensive_margin_sample"].to_numpy(dtype=bool)).sum())
    meta = {"n_before_control_filter": int(n_before), "n_full_exit_retained": n_full_exit_retained}
    return sub, meta


# =============================================================
# W6 — RESIDUAL DIAGNOSTICS FOR THE FITTED TWO-REGIME MODEL
# =============================================================
# WHY THERE IS NO RESET HERE, AND WHY THAT IS NOT AN OMISSION.
#
# RESET asks whether a model that asserts LINEARITY has missed a nonlinearity. It
# is the right question for the SQ4 gradients and for 09c's bivariate slopes,
# because those models do assert a straight line. It is the wrong question here:
# the threshold IS the modelled nonlinearity. A pooled-linear RESET run on this
# sample would reject precisely WHERE a threshold exists, so a rejection would be
# evidence FOR the specification and could not distinguish "the break is real"
# from "the break is misplaced". Reporting it would invite exactly that
# misreading.
#
# Specification here is carried by two tests this file already runs, and they are
# the ones the chapter cites for it:
#   * the sup-LM existence test (Hansen's Davies-problem statistic), which asks
#     whether a threshold exists at all against the no-threshold null, and
#   * the Wald test on the partial-switching restrictions
#     (switching_restriction_wald), which asks whether the controls' threshold
#     effects are correctly restricted to zero in the primary spec.
#
# What IS computed below is the part of the canon that transfers unchanged:
# per-observation influence, the regime split, and block Moran's I of the
# residuals — the last being the measured motivation for the county-clustered
# inference used throughout, rather than an assumption asserted about it.
#
# Normality is not tested here either, for the same reason as everywhere else:
# every interval this file reports is a county-block bootstrap, so the residual
# distribution enters no inference. The per-observation export exists so the later
# 13_figures step can draw a PER-REGIME QQ plot as an outlier screen.
#
# Diagnostics are REPORTED. Any reaction is the author's later documented decision.

def weighted_vif(target: np.ndarray, X: np.ndarray, w: np.ndarray) -> float:
    """VIF of *target* in the weighted design [1, X]: 1/(1 - R2_weighted).

    The SAME definition as 10b_SQ2_robustness._weighted_vif, which produces the
    watched sq2_collinearity_by_regime.csv — deliberately so, because the W6
    per-regime table extends that one and the two must be readable side by side.
    It is re-stated here rather than imported because 10b imports THIS module, not
    the other way round, and because touching 10b risks moving a watched artefact
    for no analytical gain.

    Returns 1.0 when there is nothing to be collinear with, inf when the other
    columns explain the target exactly, NaN when the target has no weighted
    variance to explain.
    """
    if X.size == 0 or X.shape[1] == 0:
        return 1.0
    Z = np.column_stack([np.ones_like(target), X])
    sw = np.sqrt(w)
    try:
        coef = np.linalg.solve((Z * sw[:, None]).T @ (Z * sw[:, None]),
                               (Z * sw[:, None]).T @ (target * sw))
    except np.linalg.LinAlgError:
        return float("nan")
    resid = target - Z @ coef
    sse = float(np.sum(w * resid ** 2))
    wbar = float(np.sum(w * target) / np.sum(w))
    sst = float(np.sum(w * (target - wbar) ** 2))
    if not (sst > 0):
        return float("nan")
    r2 = 1.0 - sse / sst
    return float("inf") if r2 >= 1.0 else float(1.0 / (1.0 - r2))


def regime_residual_diagnostics(fit: dict, w: np.ndarray, below: np.ndarray,
                                ) -> dict[str, np.ndarray]:
    """Weighted leverage, studentised residual and Cook's D for the fitted model.

    The two-regime fit is WLS on the stacked design Z, so the hat matrix is
    H = W^(1/2) Z (Z'WZ)^-1 Z' W^(1/2) and its diagonal is

        h_i = w_i * z_i' (Z'WZ)^-1 z_i

    computed by einsum without materialising H (n is ~25,000 per outcome, so the
    n x n matrix is ~5 GB and entirely unnecessary). sum_i h_i = k holds exactly
    and is asserted in the unit tests.

    Studentisation and Cook's D use the SAME definitions as the family-A battery in
    12b and the family-B one in 09c, with the weighted residual in place of the
    unweighted one, so a Cook's D means one thing across all three families:

        sigma^2 = sum_i w_i r_i^2 / (n - k)
        r*_i    = sqrt(w_i) r_i / (sigma sqrt(1 - h_i))
        D_i     = (r*_i^2 / k) * h_i / (1 - h_i)
    """
    Z, resid = fit["Z"], fit["resid"]
    n, k = Z.shape
    ZtWZ = (Z * w[:, None]).T @ Z
    try:
        ZtWZ_inv = np.linalg.inv(ZtWZ)
    except np.linalg.LinAlgError:
        ZtWZ_inv = np.linalg.pinv(ZtWZ)
    h = w * np.einsum("ij,ij->i", Z @ ZtWZ_inv, Z)
    one_minus_h = np.clip(1.0 - h, 1e-12, None)
    sse_w = float(np.sum(w * resid ** 2))
    sigma2 = sse_w / max(n - k, 1)
    std_resid = (np.sqrt(w) * resid / (np.sqrt(sigma2) * np.sqrt(one_minus_h))
                 if sigma2 > 0 else np.zeros_like(resid))
    cooks = (std_resid ** 2 / k) * (h / one_minus_h)
    return {"leverage": h, "std_resid": std_resid, "cooks_d": cooks,
            "regime_below": below.astype(int), "k_params": k, "sigma2": sigma2}


def regime_vif_table(q: np.ndarray, X: np.ndarray, w: np.ndarray,
                     below: np.ndarray, outcome: str, tau_hat: float,
                     ) -> pd.DataFrame:
    """Per-regime VIF for FIAR **and for every control**, one row per predictor.

    WHAT THIS ADDS TO THE WATCHED TABLE, AND WHAT IT DOES NOT DUPLICATE.
    sq2_collinearity_by_regime.csv (written by 10b, and part of the frozen SQ2
    baseline) already reports, per outcome x regime: the weighted correlation of
    FIAR with each control, and FIAR's OWN VIF in the control design. What it does
    not report is the VIF of each CONTROL — i.e. whether the controls are collinear
    with one another within a regime, which is what a reader checking the stability
    of the control block actually needs.

    That gap is what this table fills, in a NEW file. The watched CSV is never
    edited: its numbers stay exactly what the frozen baseline holds, and the
    FIAR rows here are computed with the identical weighted_vif definition, so the
    two can be read against each other.
    """
    rows: list[dict[str, Any]] = []
    for regime, m in (("below", below), ("above", ~below)):
        qq, XX, ww = q[m], X[m], w[m]
        if len(qq) == 0:
            continue
        design = np.column_stack([qq, XX]) if XX.size else qq[:, None]
        names = ["fiar"] + list(CONTROL_COLS)
        for j, name in enumerate(names):
            others = np.delete(design, j, axis=1)
            rows.append({
                "outcome": outcome, "regime": regime, "tau_hat": float(tau_hat),
                "predictor": name,
                "vif_weighted": weighted_vif(design[:, j], others, ww),
                "n_tracts": int(m.sum()),
                "weighting": "policy (w = baseline in-force policies), as the primary",
                "extends": ("sq2_collinearity_by_regime.csv, which carries FIAR's "
                            "VIF only; the control rows are the new part"),
            })
    return pd.DataFrame(rows)


def estimate_outcome_h3(
    outcome: str, sub: pd.DataFrame, q_col: str, spec: str, n_boot: int, seed: int,
    sample_meta: Optional[dict[str, int]] = None,
) -> dict[str, Any]:
    """
    The full three-step H3 pipeline for ONE outcome on ONE sample:
      Step 1  existence  -> existence_test() county-cluster bootstrap p (plus-one)
      Step 2  location   -> estimate_threshold() tau_hat + county-block bootstrap CI
      Step 3  slope      -> two-sided Delta-beta test that re-searches tau per draw
    plus the conditional (as-if-tau-known) slope test as a technical value, the
    weak-identification diagnostics, and everything build_h3_summary() needs.
    Never writes, and prints nothing of its own -- the only line it can emit
    comes from estimate_eta_hat_sq(), which flags a degenerate/implausible
    heteroskedasticity scaling for the LR readout below. On a sample too thin
    for the spec it returns a row with estimation_ok=False (verdict ->
    "Insufficient data or estimation failed") rather than raising.
    """
    y = sub[outcome].to_numpy(dtype=float)
    q = sub[q_col].to_numpy(dtype=float)
    X = sub[CONTROL_COLS].to_numpy(dtype=float)
    w = sub["weight"].to_numpy(dtype=float)          # policy weighting (primary)
    c = sub["cluster"].to_numpy()
    n = len(y)
    meta = sample_meta or {"n_before_control_filter": n, "n_full_exit_retained": 0}
    res: dict[str, Any] = {
        "outcome": outcome,
        "outcome_label": _realised_outcome_label(outcome, meta["n_full_exit_retained"]),
        "sample_definition": _sample_definition_string(
            outcome, n, meta["n_before_control_filter"], meta["n_full_exit_retained"]),
        "realised_estimand": _realised_estimand(outcome, meta["n_full_exit_retained"]),
        "n_before_control_filter": meta["n_before_control_filter"],
        "n_full_exit_retained": meta["n_full_exit_retained"],
        "n_tracts": n, "n_counties": int(len(np.unique(c))),
        "model_specification": spec, "weighting": WEIGHTING, "fiar_definition": "CBO",
        "bootstrap_draws_requested": n_boot, "seed": seed,
    }
    try:
        grid = build_threshold_grid(q, w, TRIM_FRACTION, GRID_MAX_POINTS, MIN_REGIME_FRAC)
        if len(grid) == 0:
            raise ThresholdSampleTooThin(f"empty grid for {outcome} (n={n})")
        tau_hat, sse_seq, fit = estimate_threshold(y, q, X, w, grid, spec)
        sse_null = fit_null_model(y, q, X, w)["sse"]
        # --- Hansen's concentrated LR readout over the SAME grid (no re-fitting,
        #     no re-search): SSE(gamma) is already in hand, so LR_n and LR*_n cost
        #     one eta_hat_sq estimate. Written out for the LR-profile figure; the
        #     interval it implies assumes INDEPENDENCE and is reported ALONGSIDE
        #     (never instead of) the county-block CI that stays primary. ---
        eta_sq = estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], w, tau_hat, spec)
        lr = lr_sequence_and_ci(sse_seq, grid, fit["sse"], n, eta_sq)
        exist = existence_test(y, q, X, w, grid, spec, c, n_boot, seed)
        vcov, _ = cluster_robust_vcov(fit["Z"], fit["resid"], w, c)
        cond = slope_inference(fit, vcov, tau_hat, spec)   # conditional, as-if-tau-known
        boot = bootstrap_threshold_and_slope(
            y, q, X, w, c, spec, TRIM_FRACTION, MIN_REGIME_FRAC, GRID_MAX_POINTS, n_boot, seed)
        below = q <= tau_hat
        # W6: influence/leverage of the FINAL fitted model, computed once here and
        # consumed both by the exported frame and by the summary scalars below.
        _resid_diag = regime_residual_diagnostics(fit, w, below)
        n_low, n_high = int(below.sum()), int((~below).sum())
        counties_below = int(len(np.unique(c[below])))
        counties_above = int(len(np.unique(c[~below])))
        # --- bootstrap tau-distribution diagnostics (Task 2) ---
        taus_b = boot["taus"]
        if len(taus_b) > 0:
            _uniq, _counts = np.unique(taus_b, return_counts=True)
            tau_boot_sd = float(np.std(taus_b))
            tau_boot_iqr = float(np.percentile(taus_b, 75) - np.percentile(taus_b, 25))
            tau_boot_n_distinct = int(len(_uniq))
            tau_boot_modal_share = float(_counts.max() / len(taus_b))
        else:
            tau_boot_sd = tau_boot_iqr = tau_boot_modal_share = float("nan")
            tau_boot_n_distinct = 0
        # Point estimates come from cond (conditional on tau_hat); intervals from
        # the bootstrap. They can disagree -- flag it, never swap one for the other.
        beta_diff_outside = bool(np.isfinite(boot["beta_diff_ci_lo"]) and np.isfinite(boot["beta_diff_ci_hi"])
                                 and (cond["beta_diff"] < boot["beta_diff_ci_lo"]
                                      or cond["beta_diff"] > boot["beta_diff_ci_hi"]))
        level_jump_outside = bool(np.isfinite(boot["level_jump_ci_lo"]) and np.isfinite(boot["level_jump_ci_hi"])
                                  and (cond["discontinuity"] < boot["level_jump_ci_lo"]
                                       or cond["discontinuity"] > boot["level_jump_ci_hi"]))
        weak = compute_weak_id_flags(
            tau_hat, grid, sse_seq, sse_null, boot["tau_ci_lo"], boot["tau_ci_hi"],
            n_low, n_high, counties_below, counties_above, boot["n_valid"], boot["n_requested"],
            tau_boot_modal_share=tau_boot_modal_share)
        res.update({
            "estimation_ok": True,
            "tau_hat": float(tau_hat),
            "tau_ci_low_cluster": boot["tau_ci_lo"], "tau_ci_high_cluster": boot["tau_ci_hi"],
            "existence_p_raw": exist["p_robust_cluster"],   # PRIMARY existence statistic
            "supLM": exist["supLM"], "supF": exist["supF"],
            "p_homosk": exist["p_homosk"], "p_robust_iid": exist["p_robust_iid"],
            "beta_below": cond["beta1"], "beta_above": cond["beta2"],
            "beta_difference": cond["beta_diff"],
            "beta_difference_ci_low": boot["beta_diff_ci_lo"],
            "beta_difference_ci_high": boot["beta_diff_ci_hi"],
            "slope_change_p_raw_two_sided": boot["beta_diff_p_two_sided"],  # PRIMARY slope test
            "slope_change_p_centered_two_sided": _centered_bootstrap_p(boot["diffs"], cond["beta_diff"]),  # Item 3 (secondary)
            "slope_change_p_conditional_two_sided": cond["p_two_sided"],    # technical (tau known)
            "slope_change_p_conditional_one_sided": cond["p_one_sided"],    # documented (pre-reg trail)
            # Specification DIAGNOSTIC, conditional on tau_hat, entering no
            # verdict: does the data contradict the primary spec's four zero
            # restrictions on the controls' threshold effect? (Task 6.)
            **(switching_restriction_wald(y, q, X, w, c, tau_hat)
               if spec != "fully_switching"
               else {"switching_restriction_wald_conditional": float("nan"),
                     "switching_restriction_df": 0,
                     "switching_restriction_p_conditional": float("nan")}),
            "alpha_below": cond["alpha1"], "alpha_above": cond["alpha2"],
            "discontinuity": cond["discontinuity"],
            # --- level jump at the threshold (Test 2a, Task 1) ---
            "level_jump": cond["discontinuity"],                     # point est. (conditional on tau_hat)
            "level_jump_se_conditional": cond["discontinuity_se"],   # delta-method SE (as-if tau known)
            "level_jump_ci_low": boot["level_jump_ci_lo"],           # county-block bootstrap CI
            "level_jump_ci_high": boot["level_jump_ci_hi"],
            "level_jump_p_raw_two_sided": boot["level_jump_p_two_sided"],  # PRIMARY level-jump test
            "level_jump_p_centered_two_sided": _centered_bootstrap_p(boot["deltas"], cond["discontinuity"]),  # Item 3 (secondary)
            # --- retained bootstrap diagnostics (Task 2) ---
            "beta_below_boot_mean": boot["beta_below_boot_mean"],
            "beta_above_boot_mean": boot["beta_above_boot_mean"],
            "level_jump_boot_mean": boot["level_jump_boot_mean"],
            "tau_boot_sd": tau_boot_sd, "tau_boot_iqr": tau_boot_iqr,
            "tau_boot_n_distinct": tau_boot_n_distinct,
            "tau_boot_modal_share": tau_boot_modal_share,
            "beta_difference_outside_bootstrap_ci": beta_diff_outside,
            "level_jump_outside_bootstrap_ci": level_jump_outside,
            "n_below": n_low, "n_above": n_high,
            "counties_below": counties_below, "counties_above": counties_above,
            "bootstrap_draws_valid": boot["n_valid"],
            "grid_min": float(grid[0]), "grid_max": float(grid[-1]),
            "_panel": pd.DataFrame({
                "fips11": sub["fips11"].to_numpy(), "fiar": q, "outcome_value": y,
                "weight": w, "fitted": fit["fitted"], "regime_below": below.astype(int),
            }),
            # --- W6 residual diagnostics. A NEW frame, not a widening of
            #     _panel above: threshold_h3_panel_{outcome}.parquet already has
            #     consumers, and this file's shape is the later 13_figures step's
            #     to depend on. Written by run_h3_analysis(), so every caller of
            #     the shared machinery inherits it without an edit of its own. ---
            "_residual_diagnostics": pd.DataFrame({
                "fips11": sub["fips11"].to_numpy(),
                "county5": c,
                "fiar": q, "outcome_value": y, "weight": w,
                "fitted": fit["fitted"], "resid": fit["resid"],
                **{k_: v_ for k_, v_ in _resid_diag.items()
                   if k_ in ("leverage", "std_resid", "cooks_d", "regime_below")},
            }),
            "_regime_vif": regime_vif_table(q, X, w, below, outcome, tau_hat),
            # Block Moran's I of the residuals: the MEASURED motivation for the
            # county-clustered inference this file uses throughout, reported as a
            # diagnostic rather than assumed. Same statistic as family A and B.
            **dict(zip(("resid_moran_I", "resid_moran_E", "resid_moran_z",
                        "resid_moran_p"),
                       core_stats.morans_i_block_residuals(fit["resid"], c))),
            "resid_sigma2_weighted": _resid_diag["sigma2"],
            "resid_leverage_max": float(_resid_diag["leverage"].max()),
            "resid_cooks_d_max": float(_resid_diag["cooks_d"].max()),
            "reset_note": ("not computed by design: the threshold IS the modelled "
                           "nonlinearity, so a pooled-linear RESET would reject "
                           "where the model is right. Specification is carried by "
                           "the sup-LM existence test and the switching-restriction "
                           "Wald test."),
            # Per-draw bootstrap distribution (Task 2.1): written to
            # threshold_h3_bootstrap_{outcome}.parquet by run_h3_analysis().
            "_bootstrap": pd.DataFrame({
                "draw": np.arange(boot["n_valid"]),
                "tau": boot["taus"], "beta_diff": boot["diffs"], "level_jump": boot["deltas"],
            }),
            # Hansen objective profile (readout only): written to
            # threshold_h3_lr_profile_{outcome}.parquet by run_h3_analysis().
            "_lr_profile": pd.DataFrame({
                "gamma": grid, "sse": sse_seq,
                "lr_homosk": lr["lr_homosk"], "lr_robust": lr["lr_robust"],
            }),
            "eta_hat_sq": eta_sq,
            "tau_ci_low_lr_robust": lr["ci_lo_robust"], "tau_ci_high_lr_robust": lr["ci_hi_robust"],
            "tau_ci_low_lr_homosk": lr["ci_lo_homosk"], "tau_ci_high_lr_homosk": lr["ci_hi_homosk"],
            **{k: weak[k] for k in weak},
        })
    except (np.linalg.LinAlgError, ThresholdSampleTooThin) as exc:
        res.update({
            "estimation_ok": False,
            "estimation_error": f"{type(exc).__name__}: {exc}",
            "bootstrap_draws_valid": 0,
            "weak_identification_flag": True,
            "weak_identification_reason": f"estimation failed ({type(exc).__name__})",
            "weak_identification_hard": True,
        })
        for k in ("tau_hat", "tau_ci_low_cluster", "tau_ci_high_cluster", "existence_p_raw",
                  "beta_below", "beta_above", "beta_difference", "beta_difference_ci_low",
                  "beta_difference_ci_high", "slope_change_p_raw_two_sided",
                  "slope_change_p_centered_two_sided", "level_jump_p_centered_two_sided",
                  "level_jump", "level_jump_se_conditional", "level_jump_ci_low",
                  "level_jump_ci_high", "level_jump_p_raw_two_sided", "level_jump_boot_mean",
                  "beta_below_boot_mean", "beta_above_boot_mean",
                  "tau_boot_sd", "tau_boot_iqr", "tau_boot_modal_share",
                  "switching_restriction_wald_conditional",
                  "switching_restriction_p_conditional"):
            res[k] = float("nan")
        for k in ("n_below", "n_above", "counties_below", "counties_above", "tau_boot_n_distinct",
                  "switching_restriction_df"):
            res[k] = 0
        res["beta_difference_outside_bootstrap_ci"] = False
        res["level_jump_outside_bootstrap_ci"] = False
    return res


def _assign_level_jump_family(results: dict[str, dict[str, Any]]) -> None:
    """
    Family 3 (Task 1): Holm across the level-jump p-values of the outcomes that
    passed Family 1 (threshold_supported), mutating each result in place with
    level_jump_p_holm_two_sided and level_jump_supported.

    This is a SEPARATE family from the slope-change tests (Family 2): the six
    tests are never pooled. The level-jump test decomposes the existence test's
    joint null; it is not a second slope test. Outcomes that failed Family 1
    carry NaN for level_jump_p_holm_two_sided and level_jump_supported=False.

    CO-PRIMARY (Item 3): both the plus-one and the null-recentred (centered) p are
    Holm-corrected over the family; "supported" requires BOTH to reject at
    H3_ALPHA (agreement), and a disagreement is flagged.
    """
    supp = [o for o, r in results.items() if r["threshold_supported"]]
    lj_holm = holm_correction({o: results[o]["level_jump_p_raw_two_sided"] for o in supp}) if supp else {}
    lj_holm_cent = holm_correction({o: results[o]["level_jump_p_centered_two_sided"] for o in supp}) if supp else {}
    for o, r in results.items():
        r["level_jump_p_holm_two_sided"] = lj_holm.get(o, float("nan"))
        r["level_jump_p_centered_holm_two_sided"] = lj_holm_cent.get(o, float("nan"))
        rej_plus = np.isfinite(r["level_jump_p_holm_two_sided"]) and r["level_jump_p_holm_two_sided"] < H3_ALPHA
        rej_cent = np.isfinite(r["level_jump_p_centered_holm_two_sided"]) and r["level_jump_p_centered_holm_two_sided"] < H3_ALPHA
        r["level_jump_methods_agree"] = bool(r["threshold_supported"] and (rej_plus == rej_cent))
        r["level_jump_supported"] = bool(r["threshold_supported"] and rej_plus and rej_cent)


def run_h3_analysis(
    df: pd.DataFrame, q_col: str, spec: str, n_boot: int, seed: int, out_dir: str,
) -> dict[str, dict[str, Any]]:
    """
    Estimate all three outcomes, apply the two Holm families, classify each
    shape, and assign each H3 verdict. Family 1 = the three existence tests;
    Family 2 = the two-sided slope-change tests of the outcomes that pass
    Family 1 (Section 12). Writes one per-outcome regime panel parquet for the
    figure. Returns {outcome: result-dict}.
    """
    results: dict[str, dict[str, Any]] = {}
    for outcome in H3_OUTCOMES:
        print(f"\n  [{outcome}] estimating own threshold (spec={spec}, n_boot={n_boot}) ...")
        sub, sample_meta = prepare_outcome_sample(df, outcome, q_col)
        r = estimate_outcome_h3(outcome, sub, q_col, spec, n_boot, seed, sample_meta)
        results[outcome] = r
        if r["estimation_ok"]:
            print(f"      n={r['n_tracts']:,} counties={r['n_counties']:,} "
                  f"tau={fiar_ratio_to_pct(r['tau_hat']):.2f}%  "
                  f"existence p_raw={r['existence_p_raw']:.4f}  "
                  f"Delta-beta p(2s)={r['slope_change_p_raw_two_sided']:.4f}")
            panel = r.pop("_panel")
            for col in ("tau_hat", "tau_ci_low_cluster", "tau_ci_high_cluster",
                        "alpha_below", "alpha_above", "beta_below", "beta_above"):
                panel[col] = r[col]
            panel["outcome"], panel["spec"] = outcome, spec
            panel.to_parquet(os.path.join(out_dir, THRESHOLD_H3_PANEL_TMPL.format(outcome=outcome)), index=False)
            # Per-draw bootstrap distribution (Task 2.1)
            boot_df = r.pop("_bootstrap")
            boot_df["outcome"], boot_df["spec"] = outcome, spec
            boot_df.to_parquet(os.path.join(out_dir, THRESHOLD_H3_BOOTSTRAP_TMPL.format(outcome=outcome)), index=False)
            # Hansen objective profile over the trimmed grid (readout only). The
            # per-outcome scalars travel WITH the curve so the figure never has to
            # re-join it against the summary to know where tau_hat and the two
            # intervals sit, or which critical value the region was cut at.
            lr_df = r.pop("_lr_profile")
            lr_df["outcome"], lr_df["spec"] = outcome, spec
            for col in ("tau_hat", "eta_hat_sq", "tau_ci_low_cluster", "tau_ci_high_cluster",
                        "tau_ci_low_lr_robust", "tau_ci_high_lr_robust",
                        "tau_ci_low_lr_homosk", "tau_ci_high_lr_homosk"):
                lr_df[col] = r[col]
            lr_df["lr_critical_value"] = LR_CRITICAL_VALUE
            lr_df.to_parquet(os.path.join(out_dir, THRESHOLD_H3_LR_PROFILE_TMPL.format(outcome=outcome)), index=False)
            # --- W6 residual diagnostics + per-regime VIF (NEW files). Written
            #     here, in the shared writer, so 11_SQ3_coastal_inland inherits
            #     them through its own out_dir without an edit of its own. No
            #     figure is drawn in this stage; these are the inputs the later
            #     13_figures step reads for per-regime QQ and TA panels. ---
            rd = r.pop("_residual_diagnostics")
            rd["outcome"], rd["spec"], rd["tau_hat"] = outcome, spec, r["tau_hat"]
            rd.to_parquet(os.path.join(out_dir, THRESHOLD_H3_RESID_DIAG_TMPL.format(outcome=outcome)), index=False)
            rv = r.pop("_regime_vif")
            rv["spec"] = spec
            rv.to_csv(os.path.join(out_dir, THRESHOLD_H3_REGIME_VIF_TMPL.format(outcome=outcome)), index=False)
            print(f"      residual diagnostics: Moran's I(resid) = "
                  f"{r['resid_moran_I']:+.4f} (p={r['resid_moran_p']:.1e}), "
                  f"max leverage {r['resid_leverage_max']:.4f}, "
                  f"max Cook's D {r['resid_cooks_d_max']:.4f}; no RESET by design")
            # Point-vs-bootstrap disagreement (Task 2.3): report, never "fix" by
            # swapping the point estimate for the bootstrap mean.
            if r.get("beta_difference_outside_bootstrap_ci"):
                print(f"      WARNING [{outcome}]: conditional beta_difference "
                      f"({r['beta_difference']:+.4f}) lies OUTSIDE its bootstrap 95% CI "
                      f"[{r['beta_difference_ci_low']:+.4f},{r['beta_difference_ci_high']:+.4f}].")
            if r.get("level_jump_outside_bootstrap_ci"):
                print(f"      WARNING [{outcome}]: conditional level_jump "
                      f"({r['level_jump']:+.4f}) lies OUTSIDE its bootstrap 95% CI "
                      f"[{r['level_jump_ci_low']:+.4f},{r['level_jump_ci_high']:+.4f}].")
            if r.get("bootstrap_threshold_multimodal"):
                print(f"      WARNING [{outcome}]: bootstrap tau distribution multimodal "
                      f"(modal share {r['tau_boot_modal_share']:.2f} at a wide CI) -- "
                      f"percentile interval poorly calibrated.")
        else:
            print(f"      SKIPPED: {r['estimation_error']}")

    # --- Family 1 (existence): Holm-adjusted across all estimation-ok outcomes ---
    exist_p = {o: r["existence_p_raw"] for o, r in results.items() if r["estimation_ok"]}
    exist_holm = holm_correction(exist_p) if exist_p else {}
    for o, r in results.items():
        r["existence_p_holm"] = exist_holm.get(o, float("nan"))
        r["threshold_supported"] = bool(r["estimation_ok"]
                                        and np.isfinite(r["existence_p_holm"])
                                        and r["existence_p_holm"] < H3_ALPHA)

    # --- Family 2 (slope change): CO-PRIMARY -- Holm the plus-one p AND the
    #     null-recentred (centered) p over the same family; "supported" requires
    #     BOTH to reject at H3_ALPHA (agreement), and a disagreement is flagged
    #     (Item 3, per Leandra's "report both, require agreement" decision). ---
    supp = [o for o, r in results.items() if r["threshold_supported"]]
    slope_holm = holm_correction({o: results[o]["slope_change_p_raw_two_sided"] for o in supp}) if supp else {}
    slope_holm_cent = holm_correction({o: results[o]["slope_change_p_centered_two_sided"] for o in supp}) if supp else {}
    for o, r in results.items():
        r["slope_change_p_holm_two_sided"] = slope_holm.get(o, float("nan"))
        r["slope_change_p_centered_holm_two_sided"] = slope_holm_cent.get(o, float("nan"))
        rej_plus = np.isfinite(r["slope_change_p_holm_two_sided"]) and r["slope_change_p_holm_two_sided"] < H3_ALPHA
        rej_cent = np.isfinite(r["slope_change_p_centered_holm_two_sided"]) and r["slope_change_p_centered_holm_two_sided"] < H3_ALPHA
        r["slope_change_methods_agree"] = bool(r["threshold_supported"] and (rej_plus == rej_cent))
        r["slope_change_supported"] = bool(r["threshold_supported"] and rej_plus and rej_cent)

    # --- Family 3 (level jump): Holm across the outcomes with a supported threshold ---
    _assign_level_jump_family(results)

    # Actual family sizes (Item 8): how many tests each Holm correction spanned.
    # Recorded so the CSV reader can reconstruct the adjustment; the existence
    # family spans the estimation-ok outcomes, the slope/level families span the
    # outcomes with a supported threshold.
    existence_family_size = len(exist_p)
    component_family_size = len(supp)   # slope and level families share membership
    for o, r in results.items():
        r["existence_family_size"] = existence_family_size
        r["slope_family_size"] = component_family_size
        r["level_jump_family_size"] = component_family_size

    # --- shape + descriptive pattern + verdict ---
    for o, r in results.items():
        if r["estimation_ok"]:
            # shape_label: gated on significance (the statistical EVIDENCE).
            r["shape_label"] = classify_slope_shape(
                r["beta_below"], r["beta_above"], r["slope_change_p_holm_two_sided"])
            # pattern_label: the point-estimate PATTERN, no significance gate (Item 4).
            r["pattern_label"] = describe_slope_pattern(r["beta_below"], r["beta_above"])
        else:
            r["shape_label"] = "Insufficient data or estimation failed"
            r["pattern_label"] = "n/a"
        r["outcome_h3_verdict"] = assign_h3_verdict(
            r["estimation_ok"], r["threshold_supported"], r["slope_change_supported"],
            r.get("level_jump_supported", False),
            r.get("beta_difference", float("nan")), r.get("weak_identification_hard", False))
    return results


def build_h3_summary(results: dict[str, dict[str, Any]], mode: str, n_boot: int, seed: int) -> pd.DataFrame:
    """One canonical thesis-ready row per outcome (Section 9). Full-precision raw
    values are kept; human-readable companions (percent / percentage-point /
    per-0.1pp-FIAR) are appended so the reader never has to convert units."""
    rows: List[dict[str, Any]] = []
    for outcome in H3_OUTCOMES:
        r = results[outcome]
        row = {
            "outcome": outcome,
            "outcome_label": r["outcome_label"],
            "sample_definition": r["sample_definition"],
            "realised_estimand": r.get("realised_estimand", ""),
            "n_tracts": r["n_tracts"],
            "n_counties": r["n_counties"],
            "n_before_control_filter": r.get("n_before_control_filter", 0),
            "n_full_exit_retained": r.get("n_full_exit_retained", 0),
            "tau_hat": r.get("tau_hat", float("nan")),
            "tau_ci_low_cluster": r.get("tau_ci_low_cluster", float("nan")),
            "tau_ci_high_cluster": r.get("tau_ci_high_cluster", float("nan")),
            "existence_p_raw": r.get("existence_p_raw", float("nan")),
            "existence_p_holm": r.get("existence_p_holm", float("nan")),
            "threshold_supported": r.get("threshold_supported", False),
            "beta_below": r.get("beta_below", float("nan")),
            "beta_above": r.get("beta_above", float("nan")),
            "beta_difference": r.get("beta_difference", float("nan")),
            "beta_difference_ci_low": r.get("beta_difference_ci_low", float("nan")),
            "beta_difference_ci_high": r.get("beta_difference_ci_high", float("nan")),
            "slope_change_p_raw_two_sided": r.get("slope_change_p_raw_two_sided", float("nan")),
            "slope_change_p_holm_two_sided": r.get("slope_change_p_holm_two_sided", float("nan")),
            # Item 3 (co-primary): the plus-one and null-recentred p are reported
            # TOGETHER (raw + Holm); "supported" requires BOTH to reject.
            "slope_change_p_centered_two_sided": r.get("slope_change_p_centered_two_sided", float("nan")),
            "slope_change_p_centered_holm_two_sided": r.get("slope_change_p_centered_holm_two_sided", float("nan")),
            "slope_change_methods_agree": r.get("slope_change_methods_agree", False),
            "slope_change_supported": r.get("slope_change_supported", False),
            # --- level jump at the threshold (Test 2a, Task 1) ---
            "level_jump": r.get("level_jump", float("nan")),
            "level_jump_ci_low": r.get("level_jump_ci_low", float("nan")),
            "level_jump_ci_high": r.get("level_jump_ci_high", float("nan")),
            "level_jump_p_raw_two_sided": r.get("level_jump_p_raw_two_sided", float("nan")),
            "level_jump_p_holm_two_sided": r.get("level_jump_p_holm_two_sided", float("nan")),
            "level_jump_p_centered_two_sided": r.get("level_jump_p_centered_two_sided", float("nan")),  # Item 3 (co-primary)
            "level_jump_p_centered_holm_two_sided": r.get("level_jump_p_centered_holm_two_sided", float("nan")),
            "level_jump_methods_agree": r.get("level_jump_methods_agree", False),
            "level_jump_supported": r.get("level_jump_supported", False),
            "level_jump_se_conditional": r.get("level_jump_se_conditional", float("nan")),
            # --- estimated pattern (point est.) vs statistical evidence (Item 4) ---
            "pattern_label": r.get("pattern_label", "n/a"),          # descriptive, no significance gate
            "shape_label": r["shape_label"],                          # significance-gated
            "slope_evidence": ("statistically supported" if r.get("slope_change_supported")
                               else "not statistically supported"),
            # --- Holm family sizes (Item 8) ---
            "existence_family_size": r.get("existence_family_size", 0),
            "slope_family_size": r.get("slope_family_size", 0),
            "level_jump_family_size": r.get("level_jump_family_size", 0),
            "outcome_h3_verdict": r["outcome_h3_verdict"],
            "n_below": r.get("n_below", 0),
            "n_above": r.get("n_above", 0),
            "counties_below": r.get("counties_below", 0),
            "counties_above": r.get("counties_above", 0),
            "weak_identification_flag": r.get("weak_identification_flag", False),
            "weak_identification_reason": r.get("weak_identification_reason", ""),
            # --- retained bootstrap diagnostics (Task 2) ---
            "beta_below_boot_mean": r.get("beta_below_boot_mean", float("nan")),
            "beta_above_boot_mean": r.get("beta_above_boot_mean", float("nan")),
            "level_jump_boot_mean": r.get("level_jump_boot_mean", float("nan")),
            "tau_boot_sd": r.get("tau_boot_sd", float("nan")),
            "tau_boot_iqr": r.get("tau_boot_iqr", float("nan")),
            "tau_boot_n_distinct": r.get("tau_boot_n_distinct", 0),
            "tau_boot_modal_share": r.get("tau_boot_modal_share", float("nan")),
            "beta_difference_outside_bootstrap_ci": r.get("beta_difference_outside_bootstrap_ci", False),
            "level_jump_outside_bootstrap_ci": r.get("level_jump_outside_bootstrap_ci", False),
            "bootstrap_draws_requested": n_boot,
            "bootstrap_draws_valid": r.get("bootstrap_draws_valid", 0),
            "seed": seed,
            "model_specification": r["model_specification"],
            "weighting": r["weighting"],
            "fiar_definition": r["fiar_definition"],
            # --- human-readable companions (Section 6) ---
            "tau_hat_pct": fiar_ratio_to_pct(r["tau_hat"]) if r.get("estimation_ok") else float("nan"),
            "tau_ci_low_pct": fiar_ratio_to_pct(r.get("tau_ci_low_cluster", float("nan"))),
            "tau_ci_high_pct": fiar_ratio_to_pct(r.get("tau_ci_high_cluster", float("nan"))),
            "beta_below_per_0p1pp_fiar": slope_per_tenth_pp(r.get("beta_below", float("nan"))),
            "beta_above_per_0p1pp_fiar": slope_per_tenth_pp(r.get("beta_above", float("nan"))),
            "beta_difference_per_0p1pp_fiar": slope_per_tenth_pp(r.get("beta_difference", float("nan"))),
            # level jump as an outcome percentage-point discontinuity at tau_hat
            "level_jump_pp": outcome_ratio_to_pp(r.get("level_jump", float("nan"))),
            "level_jump_ci_low_pp": outcome_ratio_to_pp(r.get("level_jump_ci_low", float("nan"))),
            "level_jump_ci_high_pp": outcome_ratio_to_pp(r.get("level_jump_ci_high", float("nan"))),
            # --- provenance / conditional (documented) values ---
            "slope_change_p_conditional_two_sided": r.get("slope_change_p_conditional_two_sided", float("nan")),
            "slope_change_p_conditional_one_sided": r.get("slope_change_p_conditional_one_sided", float("nan")),
            # Wald test of the primary spec's four zero restrictions on the
            # controls' threshold effect (Task 6). CONDITIONAL ON tau_hat --
            # as-if-tau-known, the same class of documented technical value as
            # the two conditional slope p-values above. It enters NO verdict and
            # does not select the specification; it says only whether the data
            # contradict the restriction.
            "switching_restriction_wald_conditional": r.get("switching_restriction_wald_conditional", float("nan")),
            "switching_restriction_df": r.get("switching_restriction_df", 0),
            "switching_restriction_p_conditional": r.get("switching_restriction_p_conditional", float("nan")),
            "run_mode": mode,
            "valid_for_inference": (mode == "final"),
        }
        rows.append(row)
    return pd.DataFrame(rows)


def _overall_h3_conclusion(results: dict[str, dict[str, Any]]) -> str:
    """One-sentence overall verdict, generated from the per-outcome verdicts --
    never the original 'most clearly in CER, confirmatorily in CDI/DII' wording
    unless the estimates actually support it (Section 4)."""
    supported = [o for o in H3_OUTCOMES if results[o]["outcome_h3_verdict"] == H3_VERDICT_SUPPORTED]
    contradicted = [o for o in H3_OUTCOMES if results[o]["outcome_h3_verdict"] == H3_VERDICT_CONTRADICTED]
    # Level-shift-only outcomes: a jump at the threshold WITHOUT a supported slope
    # change. Reported as found; NEVER counted as H3 support (H3 is a slope claim).
    level_only = [o for o in H3_OUTCOMES if results[o]["outcome_h3_verdict"] == H3_VERDICT_LEVEL_ONLY]
    exists = [o for o in H3_OUTCOMES if results[o].get("threshold_supported")]

    # Item 6: count-aware noun/verb -- NEVER "Thresholds exist" when only one
    # outcome passes the existence test.
    def _thr(names: List[str]) -> str:
        noun = "A threshold exists" if len(names) == 1 else "Thresholds exist"
        return f"{noun} ({', '.join(names)})"
    level_note = (f" {', '.join(level_only)} show a level shift at the threshold but no slope change."
                  if level_only else "")
    if len(supported) == 3:
        return "H3 supported across all three outcomes (CER, CDI, DII)."
    if supported:
        extra = (f" One or more relationships flatten/reverse above the threshold "
                 f"({', '.join(contradicted)})." if contradicted else "")
        return f"H3 supported only for {', '.join(supported)}.{extra}{level_note}"
    if contradicted:
        if len(contradicted) == 1:
            tail = "but its slope change contradicts H3 -- the relationship flattens or reverses above the threshold."
        else:
            tail = "but the slope changes contradict H3 -- the relationships flatten or reverse above the threshold."
        return f"{_thr(contradicted)}, {tail}{level_note}"
    if level_only:
        return (f"{_thr(level_only)} and show a level shift at the threshold, but no supported "
                f"slope change; H3 (a slope claim) is not supported.")
    if exists:
        return f"{_thr(exists)}, but the slope change(s) do not support H3."
    return "No reliable thresholds identified; H3 not supported."


def print_h3_summary(results: dict[str, dict[str, Any]], q_col: str, mode: str, n_boot: int) -> None:
    """The primary H3 console report (Section 8), in the exact required order.
    Reporting only -- reads the stored, already-computed statistics; never
    recalculates. FIAR shown as %, slopes as outcome pp per 0.1pp FIAR."""
    def pct(x: float) -> str:
        return f"{fiar_ratio_to_pct(x):.2f}%" if np.isfinite(x) else "  n/a"

    print(f"\n{'=' * 78}\nH3 -- FIAR thresholds and changes in coverage responses"
          f"{'  [SMOKE -- NOT VALID FOR INFERENCE]' if mode == 'smoke' else ''}\n{'=' * 78}")

    print("\n1. Definitions and samples")
    print(f"   Baseline FIAR year : {BASELINE_YEAR}   Outcome period: {OUTCOME_YEARS[0]}->{OUTCOME_YEARS[1]}")
    print(f"   FIAR definition    : CBO ({q_col} = median_premium / median_hh_income), decimal ratio")
    print(f"   Weighting          : {WEIGHTING} (w = baseline in-force policies)")
    print(f"   Controls           : {', '.join(CONTROL_COLS)}")
    print(f"   Clustering         : county5 (county-cluster bootstrap, {n_boot} draws)")
    print(f"   Model              : partial-switching (spec={H3_PRIMARY_SPEC}); intercept + FIAR slope switch, controls common")
    # Realised full-exit contribution (Item 2/Task 3): report the realised estimand,
    # never the constructed "extensive margin" claim. Only CER can carry full exits.
    cer_full_exit = results["CER"].get("n_full_exit_retained", 0) if "CER" in results else 0
    cer_estimand = results["CER"].get("realised_estimand", "") if "CER" in results else ""
    print(f"   CDI/DII sample     : intensive margin (survivor tracts with >= "
          f"{MIN_POLICIES_BOTH_YEARS} in-force policies in BOTH "
          f"{OUTCOME_YEARS[0]} and {OUTCOME_YEARS[1]})")
    print(f"   CER realised       : {cer_estimand}")
    print(f"   CER full-exit      : {cer_full_exit:,} complete tract-level exits (CER=1) survive the control filter")
    if cer_full_exit == 0:
        print("                        NOTE: no complete exit is represented, so CER is NOT an")
        print("                        extensive-margin (exit) model here -- it captures proportional")
        print("                        policy-count decline only (a thesis limitation, not a bug).")
    print("   Note               : the existence test (Test 1) is a JOINT test of the intercept shift AND the")
    print("                        FIAR-slope shift at tau. Steps 4a (level jump) and 4b (slope change) decompose it.")

    exist_fam = next((results[o].get("existence_family_size", 0) for o in H3_OUTCOMES), 0)
    print(f"\n2. Test 1: Does a threshold exist?  (county-bootstrap existence test; p Holm-adjusted "
          f"across the {exist_fam} estimable outcome(s))")
    print(f"   {'Outcome':<8} {'n':>7} {'Counties':>9} {'p raw':>9} {'p Holm':>9}  Conclusion")
    print("   " + "-" * 62)
    for o in H3_OUTCOMES:
        r = results[o]
        concl = ("supported" if r.get("threshold_supported")
                 else ("not supported" if r["estimation_ok"] else "estimation failed"))
        pr = f"{r.get('existence_p_raw', float('nan')):.4f}" if r["estimation_ok"] else "   n/a"
        ph = f"{r.get('existence_p_holm', float('nan')):.4f}" if np.isfinite(r.get("existence_p_holm", float("nan"))) else "   n/a"
        print(f"   {o:<8} {r['n_tracts']:>7,} {r['n_counties']:>9,} {pr:>9} {ph:>9}  {concl}")

    # Item 7: for a supported threshold, show tau_hat and its cluster CI. For an
    # UNsupported outcome, show only "candidate split" -- do NOT foreground the
    # bootstrap CI of a location whose existence the data does not support. (The
    # full CI/tau values are still written to the summary CSV.)
    print("\n3. Threshold location  (supported thresholds only; tau_hat as % of income, 95% county-cluster CI)")
    print(f"   {'Outcome':<8} {'tau_hat':>9} {'95% cluster CI':>20} {'Below n':>9} {'Above n':>9}  Status")
    print("   " + "-" * 70)
    for o in H3_OUTCOMES:
        r = results[o]
        if not r["estimation_ok"]:
            print(f"   {o:<8} {'n/a':>9} {'n/a':>20} {0:>9} {0:>9}  estimation failed")
            continue
        if not r["threshold_supported"]:
            print(f"   {o:<8} {'--':>9} {'--':>20} {'--':>9} {'--':>9}  candidate split (existence not supported)")
            continue
        ci = f"[{pct(r['tau_ci_low_cluster'])}, {pct(r['tau_ci_high_cluster'])}]"
        status = "supported threshold"
        if r.get("weak_identification_flag"):
            status = f"supported, but {r['weak_identification_reason']}"
        print(f"   {o:<8} {pct(r['tau_hat']):>9} {ci:>20} {r['n_below']:>9,} {r['n_above']:>9,}  {status}")

    comp_fam = next((results[o].get("slope_family_size", 0) for o in H3_OUTCOMES), 0)

    def _evidence(r: dict[str, Any], support_key: str, agree_key: str) -> str:
        # CO-PRIMARY (Item 3): report both p-methods' verdict; support requires both.
        if r.get(support_key):
            return "supported (both p-methods reject)"
        if not r.get(agree_key, True):
            return "p-methods DISAGREE -> not supported"
        return "not supported (both p-methods)"

    print(f"\n4a. Test 2a: Is there a level shift at the threshold?  (outcome pp jump at tau; two-sided; "
          f"CO-PRIMARY plus-one & centered p, Holm across the {comp_fam} supported-threshold outcome(s))")
    print(f"   {'Outcome':<8} {'jump pp':>9} {'95% CI (pp)':>22} {'pH +1':>7} {'pH ctr':>7}  Reading")
    print("   " + "-" * 82)
    for o in H3_OUTCOMES:
        r = results[o]
        if not r["threshold_supported"]:
            print(f"   {o:<8} {'--':>9} {'--':>22} {'--':>7} {'--':>7}  (threshold not supported)")
            continue
        jump = outcome_ratio_to_pp(r.get("level_jump", float("nan")))
        ci = (f"[{outcome_ratio_to_pp(r['level_jump_ci_low']):+.3f},"
              f"{outcome_ratio_to_pp(r['level_jump_ci_high']):+.3f}]")
        ph = f"{r.get('level_jump_p_holm_two_sided', float('nan')):.4f}"
        pc = f"{r.get('level_jump_p_centered_holm_two_sided', float('nan')):.4f}"
        reading = _evidence(r, "level_jump_supported", "level_jump_methods_agree")
        if r.get("level_jump_supported"):
            reading = f"level {'rises' if jump > 0 else 'falls'} {abs(jump):.3f}pp at tau ({reading})"
        print(f"   {o:<8} {jump:>+9.3f} {ci:>22} {ph:>7} {pc:>7}  {reading}")

    # Item 4: the ESTIMATED pattern (point estimates, always shown) is reported
    # separately from the statistical EVIDENCE. A visible below->above shape is
    # never hidden just because the adjusted test does not reject.
    print(f"\n4b. Test 2b: How does the slope change?  (outcome pp per +0.1pp FIAR; two-sided Delta-beta; "
          f"CO-PRIMARY plus-one & centered p, Holm across the {comp_fam} supported-threshold outcome(s))")
    print(f"   {'Outcome':<8} {'below':>8} {'above':>8} {'diff':>8} {'95% CI diff':>20} {'pH +1':>7} {'pH ctr':>7}  "
          f"Pattern (point est.)  |  Evidence")
    print("   " + "-" * 104)
    for o in H3_OUTCOMES:
        r = results[o]
        if not r["threshold_supported"]:
            print(f"   {o:<8} {'--':>8} {'--':>8} {'--':>8} {'--':>20} {'--':>7} {'--':>7}  (threshold not supported)")
            continue
        b_lo = slope_per_tenth_pp(r["beta_below"]); b_hi = slope_per_tenth_pp(r["beta_above"])
        d = slope_per_tenth_pp(r["beta_difference"])
        ci = f"[{slope_per_tenth_pp(r['beta_difference_ci_low']):+.3f},{slope_per_tenth_pp(r['beta_difference_ci_high']):+.3f}]"
        ph = f"{r['slope_change_p_holm_two_sided']:.4f}"
        pc = f"{r.get('slope_change_p_centered_holm_two_sided', float('nan')):.4f}"
        evidence = _evidence(r, "slope_change_supported", "slope_change_methods_agree")
        print(f"   {o:<8} {b_lo:>+8.3f} {b_hi:>+8.3f} {d:>+8.3f} {ci:>20} {ph:>7} {pc:>7}  "
              f"{r.get('pattern_label', 'n/a')}  |  {evidence}")

    print("\n5. H3 conclusion")
    for o in H3_OUTCOMES:
        print(f"   {o:<8}: {results[o]['outcome_h3_verdict']}")
    print(f"   OVERALL : {_overall_h3_conclusion(results)}")

    # Specification diagnostic. Deliberately AFTER the conclusion and separately
    # labelled: it enters no verdict, and printing it among the four numbered
    # tests would read as a fifth test of H3.
    print("\n   Diagnostic, enters NO verdict -- cluster-robust Wald test of the primary spec's")
    print("   zero restrictions on the controls' threshold effect (Hansen 2000 eq. 3: delta = 0")
    print("   for the four controls). CONDITIONAL ON tau_hat, i.e. as-if-tau-known, the same")
    print("   class of documented technical value as the conditional slope p-values.")
    print(f"   {'Outcome':<8} {'Wald':>10} {'df':>4} {'p':>9}  Reading")
    print("   " + "-" * 66)
    for o in H3_OUTCOMES:
        r = results[o]
        stat = r.get("switching_restriction_wald_conditional", float("nan"))
        p = r.get("switching_restriction_p_conditional", float("nan"))
        if not np.isfinite(stat):
            print(f"   {o:<8} {'n/a':>10} {'--':>4} {'n/a':>9}  not computed")
            continue
        reading = ("data contradict the restriction at 5%" if np.isfinite(p) and p < H3_ALPHA
                   else "no evidence against the restriction at 5%")
        print(f"   {o:<8} {stat:>10.3f} {r.get('switching_restriction_df', 0):>4} {p:>9.4f}  {reading}")
    if mode == "smoke":
        print("\n   *** SMOKE MODE -- these numbers are for wiring/tests only and are NOT valid for inference. ***")


def write_run_manifest(
    manifest_path: str, base_dir: str, inputs: dict[str, str], config: dict[str, Any],
    outputs: List[str], runtime_s: float, warnings: List[str],
    git: dict[str, Any], stale: List[dict[str, Any]],
    declared: List[dict[str, Any]],
) -> None:
    """Reproducibility manifest (Section 16): environment, git state, input SHA-256
    hashes, configuration, seeds, runtime and outputs -- written as JSON.

    Built by core_io.stage_manifest since 2026-07-28. This file used to carry its
    own _sha256_file and _git_state, which is how the project came to have two
    definitions of "the git state of a run": this one recorded {commit, dirty},
    the SQ1 one {commit, branch, working_tree_dirty}. Two manifests that disagree
    about the shape of their own provenance cannot be compared by a reader or a
    test. The manifest gains `script`, `executed_utc` and a nested `environment`
    block, and its `git` block takes the SQ1 shape.
    """
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="10_SQ2_threshold.py",
        base_dir=base_dir,
        input_paths=[p for p in inputs.values() if os.path.exists(p)],
        outputs=[core_io.project_relative(p, base_dir) for p in outputs],
        runtime_seconds=runtime_s,
        git=git,
        seed=RANDOM_SEED,
        warnings=warnings,
        stale_inputs=stale,
        extra={
            "role": "SQ2 primary H3 threshold analysis",
            "declared_inputs": declared,
            "config": config,
        },
    )
    core_io.write_manifest(manifest_path, manifest, base_dir)


def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """Every file this stage declares it reads, the script that produces it, and
    the files it is derived FROM (which the staleness guard compares against)."""
    proc = os.path.join(base_dir, PROCESSED_DATA_DIR)
    nfip = os.path.join(proc, NFIP_ANALYSIS_FILENAME)
    return [
        core_io.StageInput(path=nfip, produced_by="03_nfip_filters_applied.py"),
        core_io.StageInput(
            path=os.path.join(proc, FIAR_TRACT_FILENAME_TMPL.format(year=BASELINE_YEAR)),
            produced_by="09_SQ1_national.py --income-basis B19013",
            depends_on=(nfip,)),
        core_io.StageInput(
            path=os.path.join(proc, ACS_ANALYSIS_FILENAME_TMPL.format(year=BASELINE_YEAR)),
            produced_by="06_acs_filters_applied.py"),
    ]


def main(mode: str = "final", n_boot: Optional[int] = None,
         allow_dirty: bool = False, force: bool = False) -> None:
    """
    Primary H3 analysis entry point. Loads/builds the panel once (Steps A-C),
    then runs the three-step own-threshold pipeline for CER/CDI/DII (national,
    CBO FIAR), writes threshold_h3_summary.csv + one regime panel, one bootstrap
    distribution and one LR profile per outcome + the Step E household-burden
    translation + a reproducibility manifest, and prints the H3 report.

    mode="final"  -> FINAL_N_BOOT draws, canonical outputs under data/processed.
    mode="smoke"  -> SMOKE_N_BOOT draws, outputs under data/processed/smoke,
                     flagged NOT valid for inference (cannot overwrite canonical).
    """
    global _PROC_DIR
    if mode not in ("smoke", "final"):
        raise ValueError(f"mode must be 'smoke' or 'final', got {mode!r}")
    t0 = time.perf_counter()
    n_boot = n_boot if n_boot is not None else (SMOKE_N_BOOT if mode == "smoke" else FINAL_N_BOOT)

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(base_dir, PROCESSED_DATA_DIR)
    # D-RULE: results and intermediates go to different places (see
    # resolve_out_dirs). out_dir keeps its old name and its old meaning — the
    # directory the per-outcome INTERMEDIATES land in — so run_h3_analysis and
    # every group-run caller are unchanged.
    _dirs = resolve_out_dirs(mode, base_dir)
    out_dir, results_dir = _dirs["proc_dir"], _dirs["results_dir"]
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(results_dir, exist_ok=True)
    nfip_path = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME)
    _PROC_DIR = proc_dir

    # Artefacts that correspond to no commit cannot support a reproducibility
    # claim; an input superseded by something it was derived from produces
    # numbers about a sample that no longer exists. Both checked before any work.
    git = core_io.require_clean_working_tree(base_dir, allow_dirty,
                                             "10_SQ2_threshold.py")
    _stage_inputs = stage_inputs(base_dir)
    declared = core_io.validate_inputs(_stage_inputs, base_dir)
    stale = core_io.assert_inputs_not_stale(_stage_inputs, base_dir, force,
                                            "10_SQ2_threshold.py")

    q_col, premium_col = FIAR_DEFINITION_COLS["CBO"]
    print(f"Script started (mode={mode}, n_boot={n_boot}, spec={H3_PRIMARY_SPEC}, FIAR=CBO/{q_col}).")
    if mode == "smoke":
        print("  *** SMOKE MODE: reduced bootstrap, outputs -> data/processed/smoke, NOT valid for inference. ***")

    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='3GB'")
        con.execute("SET threads=2")
        print(f"\n{'=' * 70}\nStep A -- base panel (national, baseline {BASELINE_YEAR})\n{'=' * 70}")
        df_base, _ = build_base_panel(proc_dir)
        print(f"\n{'=' * 70}\nStep B -- outcomes (CER/CDI/DII)\n{'=' * 70}")
        df, _ = assemble_outcomes(df_base, con, nfip_path)
        print(f"\n{'=' * 70}\nStep C -- controls\n{'=' * 70}")
        df = build_controls(df, proc_dir)
    finally:
        con.close()

    df["weight"] = df["n_policies"].astype(float)
    df["cluster"] = df["county5"]

    print(f"\n{'=' * 70}\nSteps 1-3 -- own-threshold H3 pipeline (CER/CDI/DII)\n{'=' * 70}")
    results = run_h3_analysis(df, q_col, H3_PRIMARY_SPEC, n_boot, RANDOM_SEED, out_dir)

    summary = build_h3_summary(results, mode, n_boot, RANDOM_SEED)
    # D-RULE: the citable tables and the manifest go to results_dir.
    summary_path = os.path.join(results_dir, THRESHOLD_H3_SUMMARY_FILENAME)
    summary.to_csv(summary_path, index=False)
    print(f"\nSaved {THRESHOLD_H3_SUMMARY_FILENAME} ({len(summary)} rows) to "
          f"{os.path.relpath(summary_path, base_dir)}")

    print_h3_summary(results, q_col, mode, n_boot)

    # --- Step E: translate CER's tau_hat to the household level -------------
    # The banner goes BEFORE the call because build_hbs_table() re-derives CER's
    # estimation sample through prepare_outcome_sample(), which logs its filters
    # the same way Steps 1-3 did. Under this header those lines read as what they
    # are -- the same sample being reconstructed -- instead of as fresh attrition.
    print(f"\n{'=' * 70}\nStep E -- household translation of CER's threshold "
          f"(re-deriving CER's estimation sample)\n{'=' * 70}")
    hbs_path: Optional[str] = None
    hbs_built = build_hbs_table(df, results, q_col, premium_col)
    if hbs_built is not None:
        hbs_frame, hbs_terciles = hbs_built
        hbs_path = os.path.join(results_dir, THRESHOLD_H3_HBS_FILENAME)
        hbs_frame.to_csv(hbs_path, index=False)
        print_hbs_report(hbs_frame, hbs_terciles)
        print(f"\nSaved {THRESHOLD_H3_HBS_FILENAME} ({len(hbs_frame):,} tracts) to "
              f"{os.path.relpath(hbs_path, base_dir)}")
    else:
        print("\nStep E skipped: CER did not estimate, so there is no threshold to translate.")

    outputs = ([summary_path]
               + [os.path.join(out_dir, THRESHOLD_H3_PANEL_TMPL.format(outcome=o))
                  for o in H3_OUTCOMES if results[o]["estimation_ok"]]
               + [os.path.join(out_dir, THRESHOLD_H3_BOOTSTRAP_TMPL.format(outcome=o))
                  for o in H3_OUTCOMES if results[o]["estimation_ok"]]
               + [os.path.join(out_dir, THRESHOLD_H3_LR_PROFILE_TMPL.format(outcome=o))
                  for o in H3_OUTCOMES if results[o]["estimation_ok"]]
               # W6 residual diagnostics + per-regime VIF. Declared here for the
               # same reason as every other output: a file the run wrote but the
               # manifest does not name cannot be tied to the commit that made it.
               + [os.path.join(out_dir, THRESHOLD_H3_RESID_DIAG_TMPL.format(outcome=o))
                  for o in H3_OUTCOMES if results[o]["estimation_ok"]]
               + [os.path.join(out_dir, THRESHOLD_H3_REGIME_VIF_TMPL.format(outcome=o))
                  for o in H3_OUTCOMES if results[o]["estimation_ok"]]
               + ([hbs_path] if hbs_path else []))
    config = {
        "mode": mode, "n_boot": n_boot, "seed": RANDOM_SEED, "spec": H3_PRIMARY_SPEC,
        "weighting": WEIGHTING, "fiar_definition": "CBO", "q_col": q_col,
        "baseline_year": BASELINE_YEAR, "outcome_years": list(OUTCOME_YEARS),
        "trim_fraction": TRIM_FRACTION, "min_regime_frac": MIN_REGIME_FRAC,
        "grid_max_points": GRID_MAX_POINTS, "controls": CONTROL_COLS, "alpha": H3_ALPHA,
    }
    inputs = {
        "fiar_tract": os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=BASELINE_YEAR)),
        "nfip": nfip_path,
        "acs": os.path.join(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=BASELINE_YEAR)),
    }
    warnings = [f"{o}: {results[o].get('estimation_error', '')}"
                for o in H3_OUTCOMES if not results[o]["estimation_ok"]]
    manifest_path = os.path.join(results_dir, THRESHOLD_H3_MANIFEST_FILENAME)
    write_run_manifest(manifest_path, base_dir, inputs, config,
                       outputs + [os.path.join(base_dir, LOG_PATH)],
                       time.perf_counter() - t0, warnings, git, stale, declared)
    print(f"Saved {THRESHOLD_H3_MANIFEST_FILENAME} (runtime {time.perf_counter() - t0:.1f}s)")
    print(f"  Log: {LOG_PATH.replace(os.sep, '/')}")
    print("\nScript finished.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SQ2/H3 FIAR threshold analysis (CER/CDI/DII own thresholds).")
    parser.add_argument("--mode", choices=["smoke", "final"], default="final",
                        help="smoke = fast/invalid-for-inference (data/processed/smoke); final = thesis outputs.")
    parser.add_argument("--n-boot", type=int, default=None,
                        help="override bootstrap draws (default: 100 smoke / 2000 final).")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="run even though the git working tree is dirty. Outputs from "
                             "such a run correspond to no commit and must not be cited as "
                             "reproducible from one.")
    parser.add_argument("--force", action="store_true",
                        help="run even though a declared input is older than something it "
                             "was derived from. The manifest records which.")
    args = parser.parse_args()
    ALLOW_DIRTY = args.allow_dirty
    FORCE_STALE = args.force

    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _tee = core_io.Tee(sys.stdout, os.path.join(_base, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(mode=args.mode, n_boot=args.n_boot,
             allow_dirty=args.allow_dirty, force=args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
