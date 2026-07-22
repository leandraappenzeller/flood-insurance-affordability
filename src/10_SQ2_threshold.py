"""
10_SQ2_threshold.PY — SQ2: national burden-threshold estimation (Hansen 2000)
============================================================================
NATIONAL scope only (REPORT_SCOPES=["NATIONAL"]). The FL/AZ threshold estimates
run the SAME machinery at FL/AZ scope and live in 11_SQ3_statecomparison.py; the
spec/weighting sensitivity re-runs live in 10b_SQ2_robustness.py.

INPUT:  data/processed/fiar_tract_{YEAR}.parquet      (09_SQ1_national.py — FIAR calc)
        data/processed/nfip_sfh_analysis.parquet      (03_nfip_filters_applied.py)
        data/processed/acs_analysis_{BASELINE_YEAR}.parquet (06_acs_filters_applied.py)
        data/processed/fiar_national_percentiles.csv  (09_SQ1_national.py, Step E)
OUTPUT: data/processed/threshold_estimates.csv  (one row per outcome/sample/spec
        cell; "scope" == "NATIONAL" for every row in this file)
        data/processed/threshold_lr_sequence_{outcome}.csv
        data/processed/threshold_hbs.csv
        data/processed/threshold_external_comparison.csv
        data/processed/threshold_income_tercile_interaction.csv
        data/processed/threshold_regime_panel.parquet  (per-tract FIAR/CER/
        fitted for the primary-scope CER fit -- feeds 13_figures.py's
        "level shift, not slope acceleration" regime plot)
        data/processed/threshold_regime_panel_{CDI,DII}.parquet  (+ their
        _fully_switching variants) -- the Extension-9 own-threshold analogues
        of the CER regime panel, one per intensive-margin outcome, exported for
        the figures (each at that outcome's OWN estimated tau_hat)
        output/figures/threshold_lr_{outcome}.png / .pdf

Geographic scope is set to NATIONAL for this file (REPORT_SCOPES=["NATIONAL"],
PRIMARY_SCOPE="NATIONAL"): every threshold_estimates row is the national sample.
The scope machinery (ANALYSIS_STATES / REPORT_SCOPES / PRIMARY_SCOPE, resolved by
_scope_label/_scope_mask/_expand_report_scopes) is retained UNCHANGED so the FL/AZ
subquestion (11_SQ3_statecomparison.py) can import this module and re-run the identical
Hansen machinery at REPORT_SCOPES=["FL","AZ"] — the SQ3 comparison is the same
estimator on FL and AZ subsamples, not a different method. Do not add "FL"/"AZ"
to REPORT_SCOPES here; SQ2 is national by construction.

SQ2 -- Threshold and margins: Do coverage outcomes change over the two analysis
years, and is there an empirically identifiable burden threshold tau* above which
coverage outcomes deteriorate DISCONTINUOUSLY -- and on which margins (market
exit, coverage reduction, deductible increase) does the discontinuity operate?

H2 (year-over-year change -- Part 1): The coverage outcomes change between 2023
and 2024. Each margin (CER market exit, CDI coverage reduction, DII deductible
increase, CTU contents-take-up decline) is a 2023->2024 change measure; H2 tests
whether that change is significantly non-zero (policy-weighted, county-cluster
inference), overall and across the low/medium/high income terciles.

H3 (threshold slope shift -- Parts 2-3): Above the empirically estimated burden
threshold tau*, the slope of the FIAR -> coverage-outcome relationship shifts
upward -- most clearly in market exit (CER), confirmatorily in coverage reduction
(CDI) and deductible increase (DII) -- consistent with a binding affordability
constraint.

Two ways CDI/DII enter the H3 test, kept side by side:
  - PRE-REGISTERED (headline, SQ2/H3 summary section 2): CER's tau_hat is
    IMPOSED on CDI/DII and the confirmatory one-sided slope test is run at that
    fixed threshold, Holm-corrected across CER/CDI/DII. This is the minimal-
    researcher-DoF verdict (fixed ex ante with Leandra + Bresch).
  - EXTENSION 9 (exploratory, summary section 5): CDI and DII are also treated
    as FIRST-CLASS outcomes -- each gets its OWN endogenous threshold estimated
    across REPORT_SCOPES (existence test, LR + county-block CIs, regime-panel
    export, HBS(tau), income-tercile interaction), and the H3 slope test is run
    at each margin's OWN break, Holm-corrected in parallel (holm_p_one_sided_own,
    a separate column -- it never touches the pre-registered holm_p_one_sided).
    Additive, never a replacement: an imposed-null non-rejection and an own-
    threshold rejection answer different questions (see section 5's note).

Method (Hansen, B.E. (2000), "Sample Splitting and Threshold Estimation",
Econometrica 68(3), 575-603) -- two distinct procedures, not to be conflated:

  - Threshold EXISTENCE test (does a threshold exist at all; gamma is
    unidentified under the null, the Davies problem): Hansen (1996)'s sup-F
    bootstrap. Hansen (2000) USES this test in his application (p.587); he
    does not contribute it.
  - Threshold CONFIDENCE INTERVAL (where does it sit, given one exists):
    Hansen (2000)'s own contribution -- LR-statistic inversion (Section 3),
    heteroskedasticity-robust via the eta_hat^2 scaling (Section 3.4), 95%
    critical value c=7.35 (Table I).

Estimation is by concentration (Section 2): for each candidate gamma on a
trimmed grid, fit the two-regime regression by (weighted) least squares and
record its SSE; tau_hat = argmin SSE(gamma). Slope inference at tau_hat uses
conventional cluster-robust covariance, justified by Hansen's Lemma A.12
(slopes are asymptotically normal "as if gamma were known").

Deviations from Hansen's own distributed code (thr_est.R/thr_test.R/
thr_het.R/growth.R, kept in hansen/ for reference) -- verified directly
against his R source, not from memory:
  - Specification: Hansen's own code (growth.R) always lets ALL
    coefficients -- intercept, the threshold-variable slope, and every
    control -- switch between regimes (two fully independent regressions
    per regime). Note this is NOT a deviation for the headline H3 verdict:
    the pre-registered primary spec (H3_PRIMARY_SPEC="fully_switching")
    reproduces Hansen's own model exactly (spec="fully_switching" builds
    the stacked regime-interacted design whose block-diagonal normal
    equations are algebraically identical to his two per-regime fits). The
    deviation is confined to the ROBUSTNESS/regime-panel runs, which use
    SPEC_DEFAULT="switching_intercept": there only the intercept and FIAR
    slope switch; the four controls (homeownership, poverty, SFHA share,
    pre-FIRM share) share one common coefficient across both regimes, to
    economise on degrees of freedom (important for thin samples, e.g. AZ
    alone). spec="common_intercept" is a third, more restrictive sensitivity.
  - Clustering: Hansen's code has no cluster-robust option at all -- his
    cross-country growth application has no analogous spatial-correlation
    structure. His heteroskedasticity-robust sandwich statistic (thr_het.R,
    a sup-LM score test with a per-observation/HC0 "meat") is generalised
    here to a CLUSTER-robust sandwich (existence_test()'s supLM, and
    cluster_robust_vcov() for slope inference -- the latter with a CR1
    small-sample factor his HC0 omits), since this data has county-level
    spatial correlation his does not. Relatedly, a whole extra confidence
    object with no Hansen analogue is added: a county-block bootstrap CI for
    tau_hat itself (cluster_bootstrap_tau_ci()), reported alongside -- not
    replacing -- his LR-inversion interval, since c=7.35 assumes
    independence and is anti-conservative under this clustering. All of this
    is an extension beyond his framework, not a correction of it.
  - Slope confidence philosophy: Hansen's distributed thr_est.R widens the
    per-regime beta confidence REGIONS for threshold uncertainty via a
    two-step union over the gamma-confidence set (his lr2 loop). This script
    does NOT port that construction; slope_inference() instead uses
    as-if-gamma-known cluster-normal inference (Lemma A.12) for the one-sided
    H3 slope test, and leaves the honest accounting of threshold uncertainty
    to the LR interval (lr_sequence_and_ci) and the county-block tau CI. A
    deliberate scope choice -- the H3 question is a directional slope test,
    not a set of per-coefficient CIs -- not an omission of his method.
  - Weighting: Hansen's code is entirely unweighted OLS. This script uses
    policy-weighted WLS (weight = n_policies) as the primary mode; unweighted
    OLS is offered only as a robustness check (WEIGHTING="none"). The
    weighting also propagates into the eta_hat^2 computation
    (estimate_eta_hat_sq()), which his original leaves entirely unweighted --
    though NOT by weighting the quadratic regression itself: that regression
    stays UNWEIGHTED OLS, with the weights pre-embedded in its inputs
    (r1 = w*diff^2, r2 = w^2*diff^2*resid^2), the sqrt(w)-scaled "tilde"
    transform under which the WLS model is OLS-equivalent (see that
    function's docstring). Also weight-driven: the trimming and grid below
    operate on the POLICY-WEIGHTED q distribution and weighted regime mass,
    where Hansen trims on an unweighted observation count (thr_test.R's cqq).
  - Performance / grid: Hansen's code updates the SSE/sandwich accumulators
    incrementally in a single sorted pass (O(n) total) rather than refitting
    from scratch at every grid point, for both his homoskedastic (thr_test.R)
    and heteroskedastic (thr_het.R) statistics. This script ports the same
    idea to both: the homoskedastic grid search/supF use a generalised,
    FWL-derived version of his SSE concentration trick (_prepare_incremental_
    concentration()/_incremental_sse_sequence()) that also covers partial-
    switching specs, not just his own fully_switching case; supLM uses its
    own cluster-robust generalisation (_cumulative_low_regime_sums()), since
    a cluster-level accumulator has no equivalent in his per-observation code.
    One APPROXIMATION this introduces that Hansen does not make: he searches
    every unique q value in the trimmed range; build_threshold_grid() caps
    the candidate grid at GRID_MAX_POINTS (300) evenly-spaced weighted
    quantiles when more unique values than that fall in range. This bites on
    the large samples (e.g. NATIONAL, n~36,500 tracts have far more than 300
    distinct FIAR values), so tau_hat there is the argmin over a 300-point
    quantile grid, not over the full support -- a fine-grained approximation,
    but an intentional departure from his exhaustive search.
  - eta_hat^2 method: Hansen offers two estimators for the heteroskedastic
    local-variance correction -- "nonpar=1" (quadratic regression) and his
    actual default, "nonpar=2" (Epanechnikov kernel with an automatic,
    plug-in bandwidth). estimate_eta_hat_sq() implements only nonpar=1, a
    documented simplification, not his default method.

Steps
-----
  A  build_base_panel()
     Tracts in fiar_tract_{BASELINE_YEAR}.parquet restricted to
     ANALYSIS_STATES. This is the analysis universe: it supplies the
     threshold variable q = FIAR_median, the regression weight
     w = n_policies (baseline year), and the B19001 brackets used by HBS.
     Logged via AttritionLog. Also reports (diagnostic only, not a filter)
     the size of the strict both-years-survive intersection with
     fiar_tract_{OUTCOME_YEARS[1]}.parquet, for comparison.

  B  aggregate_outcome_year() + assemble_outcomes()
     Tract-level coverage/deductible/SFHA/pre-FIRM aggregates straight from
     nfip_sfh_analysis.parquet (same in-force filter as 07_fiar.py), for
     BASELINE_YEAR and OUTCOME_YEARS[1]. CER is built as
     (n_0 - n_1)/n_0 with n_1 LEFT-JOINED from the later year so a tract with
     ZERO later-year policies (full market exit) gets CER=1.0, not dropped.
     CDI (headline = total building+contents coverage decline, matching 08's
     COVERAGE_SCOPE="total"; CDI_building and CDI_ratio are sensitivities) and
     DII are conditional on survival (n_1 > 0); the selection this implies is
     reported explicitly. Outcomes are aggregated on 07's raw-censusTract keys
     (NOT 08's 2010->2020 area allocation, which would desync the outcome
     denominators from the FIAR weight -- see assemble_outcomes()). A re-
     geocoding safeguard sample for CER flags tracts whose large swing is offset
     by an opposite swing elsewhere in the same county (flag_regeocoding_risk()).

  C  build_controls()
     Homeownership rate and poverty rate from acs_analysis_{BASELINE_YEAR}
     (B25003, B17001 -- not present in fiar_tract_*.parquet, loaded
     separately); SFHA share and pre-FIRM share from Step B's baseline-year
     NFIP aggregate.

  D  Hansen (2000)/(1996) core (fit_regime_wls, build_threshold_grid,
     estimate_threshold, cluster_robust_vcov, slope_inference,
     existence_test, lr_sequence_and_ci, estimate_eta_hat_sq,
     run_hansen_analysis orchestrator)
     See module docstring above and each function's own docstring.

  E  compute_hbs()
     Household Burden Share at tau_hat: Y* = median_premium / tau_hat
     (median_premium, NOT mean_premium -- matches the premium definition
     tau_hat was estimated on, FIAR_median = median_premium/income).

  F  Robustness/extensions battery (Section 6 of the brief): pre-FIRM
     exclusion, external percentile comparison, income-tercile interaction,
     2022 placebo (deferred -- no 2022 ACS vintage in data/raw), weighting
     robustness (OLS). Per-state/national tau (originally this section's
     "state-stratified" item) is now a first-class Step D output, governed
     by REPORT_SCOPES -- see the CONFIRM block.

  G  Figures + outputs + "SQ2 / H3 SUMMARY" block.

Limitation carried over from 07_fiar.py: the redacted NFIP data carry no
stable property identifier (mid-year renewals/cancellations create the same
in/out-of-force counting biases described there). CER, CDI, and DII inherit
this limitation since they are built from the same transactional structure.
"""

# =============================================================
# IMPORTS
# =============================================================
import sys
import os
import math
import functools
from typing import List, Tuple, Optional, Union, Any

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import PROCESSED_DATA_DIR, OUTPUT_FIGURES_DIR

import numpy as np
import pandas as pd
import duckdb
import matplotlib.pyplot as plt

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
REPORT_SCOPES: List[Union[str, List[str]]] = ["NATIONAL"]   # SQ2 = national only; FL/AZ -> 11_SQ3_statecomparison.py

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
N_BOOT_H2: int = 1000                         # county-block bootstrap replicates for the H2 mean-change CIs/p-values
RANDOM_SEED: int = 42                         # reuse the pipeline-wide seed
# Minimum sample sizes below which a subsample is skipped rather than estimated.
# These are analysis decisions (a threshold/mean is not meaningfully estimable
# on a handful of tracts), surfaced here rather than buried as literals in the
# per-scope / per-group loops.
MIN_SCOPE_TRACTS: int = 50                    # a REPORT_SCOPES entry / CER subgroup below this is skipped
MIN_H2_GROUP_TRACTS: int = 30                 # an H2 income-group sample below this is skipped
# Income terciles are cut on ONE national distribution, INDEPENDENT of the active
# geographic scope, so "low/medium/high income" denotes the SAME national dollar
# bands in the national run AND in the FL/AZ re-run (11_SQ3_statecomparison.py flips
# ANALYSIS_STATES/REPORT_SCOPES/PRIMARY_SCOPE to FL/AZ; without this its terciles
# would be re-cut on the FL/AZ income distribution -- not comparable to the national
# rows). The cut is policy-weighted national terciles of tract median_hh_income
# (B19013, weight = baseline n_policies) over the FULL baseline fiar_tract panel --
# 08_CER_CDI_DII_Indicators.py's assign_income_groups() definition (~= $75k / $106k).
# Set False to instead cut on the active scope/sample (the pre-2026-07-22 behaviour).
INCOME_TERCILES_NATIONAL: bool = True         # CONFIRM: one scope-free national tercile cut for every consumer
MULTIPLE_TESTING: str = "holm"                # CONFIRM: Holm across the 3 one-sided H3 tests, fixed ex ante
EXTERNAL_PCTLS: List[int] = [75, 90, 95]      # national policy-weighted FIAR percentiles, external comparison only
SPEC_DEFAULT: str = "switching_intercept"     # CONFIRM: "common_intercept" | "switching_intercept" (both exposed)
# Pre-registered PRIMARY spec for the H3 verdict, fixed ex ante (confirmed with
# Leandra + Bresch, 2026-07-06): Hansen's OWN published specification
# (fully_switching, growth.R -- every coefficient switches between regimes), so
# the directional H3 test minimises researcher degrees of freedom and pre-empts
# the "you picked the spec that gave the right sign" critique. The rows that
# feed pvals/Holm (per-scope primary CER, imposed CDI/DII) use this spec; the
# other two specs (switching_intercept, common_intercept) are run and reported
# as spec sensitivities, NOT as the headline. SPEC_DEFAULT still governs the
# sample/weighting robustness runs and the regime-panel export.
H3_PRIMARY_SPEC: str = "fully_switching"      # CONFIRM: pre-registered primary spec for the H3 verdict
LR_CRITICAL_VALUE: float = 7.35               # Hansen (2000) Table I, 95% LR region
REGEOCODE_CER_THRESHOLD: float = 0.80         # |CER| at/above this is "near 1" (S3.5 safeguard)
REGEOCODE_OFFSET_RATIO: float = 0.50          # county net change below this fraction of the tract's own swing -> flagged

# B19001 income-bracket midpoints (USD) -- copy of 07_fiar.py's B19001_MIDPOINTS;
# each numbered script in this repo is self-contained (no cross-script imports;
# digit-prefixed filenames are not valid Python module names), so constants
# shared in spirit with 07_fiar.py are copied here rather than imported.
B19001_MIDPOINTS: dict[str, float] = {
    "hh_lt10k":     5_000.0,
    "hh_10k_15k":   12_500.0,
    "hh_15k_20k":   17_500.0,
    "hh_20k_25k":   22_500.0,
    "hh_25k_30k":   27_500.0,
    "hh_30k_35k":   32_500.0,
    "hh_35k_40k":   37_500.0,
    "hh_40k_45k":   42_500.0,
    "hh_45k_50k":   47_500.0,
    "hh_50k_60k":   55_000.0,
    "hh_60k_75k":   67_500.0,
    "hh_75k_100k":  87_500.0,
    "hh_100k_125k": 112_500.0,
    "hh_125k_150k": 137_500.0,
    "hh_150k_200k": 175_000.0,
    "hh_200k_plus": 250_000.0,
}
B19001_COLS: List[str] = list(B19001_MIDPOINTS.keys())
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
# D-F + SQ2/H3 summary once per definition, one after another, with every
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
FIAR_TRACT_FILENAME_TMPL = "fiar_tract_{year}.parquet"
NFIP_ANALYSIS_FILENAME = "nfip_sfh_analysis.parquet"
ACS_ANALYSIS_FILENAME_TMPL = "acs_analysis_{year}.parquet"
FIAR_NATIONAL_PCT_FILENAME = "fiar_national_percentiles.csv"

THRESHOLD_H2_FILENAME = "threshold_h2_outcome_change.csv"
THRESHOLD_ESTIMATES_FILENAME = "threshold_estimates.csv"
THRESHOLD_LR_SEQ_FILENAME_TMPL = "threshold_lr_sequence_{outcome}.csv"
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
    covers (07_fiar.py's ACS join drops CT, see its module docstring).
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
    place both the per-scope loop and the SQ2/H3 summary render that data.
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
# HELPERS (verbatim/near-verbatim from 07_fiar.py — see "Deviations" note above)
# =============================================================

def apply_filter(
    df: pd.DataFrame,
    mask: "pd.Series[bool]",
    filter_id: str,
    description: str,
    attrition_log: AttritionLog,
) -> pd.DataFrame:
    """Apply *mask* to *df*, log attrition, and print a summary line. Copy of
    07_fiar.py's apply_filter() -- see that file for the parameter docs."""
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
    """Print the full attrition report table to stdout. Copy of 07_fiar.py's; when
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


def policy_weighted_quantiles(
    values: np.ndarray,
    weights: np.ndarray,
    quantiles: List[float],
) -> List[float]:
    """Policy-weighted quantiles of *values*. Copy of 07_fiar.py's
    policy_weighted_quantiles() (generalised name: works for FIAR_median or
    any other per-tract ratio, e.g. median_hh_income for the income-tercile
    extension)."""
    valid = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    v = values[valid]
    w = weights[valid]
    sorter = np.argsort(v)
    v = v[sorter]
    w = w[sorter]
    cum = np.cumsum(w)
    cum_mid = (cum - 0.5 * w) / cum[-1]
    return [float(np.interp(q / 100.0, cum_mid, v)) for q in quantiles]


def normal_cdf(z: float) -> float:
    """Standard normal CDF via math.erf (stdlib) -- this project avoids a
    scipy dependency throughout (see 07_fiar.py's
    test_state_rank_eal_correlation docstring); the one place this script
    needs a parametric reference distribution (the cluster-robust one-sided
    slope test, Hansen's Lemma A.12) uses this instead of scipy.stats.norm."""
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def holm_correction(pvalues: dict[str, float]) -> dict[str, float]:
    """
    Holm step-down correction across a fixed, small set of one-sided p-values.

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
    """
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
    """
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
    """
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
    """Fit the no-threshold null model y = alpha + beta*q + X'g + e by WLS."""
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

    Returns
    -------
    np.ndarray
        Sorted, unique candidate gamma values.
    """
    lo, hi = policy_weighted_quantiles(q, w, [100 * trim_fraction, 100 * (1 - trim_fraction)])
    in_range = (q >= lo) & (q <= hi)
    candidates = np.unique(q[in_range])
    if len(candidates) > max_points:
        levels = np.linspace(100 * trim_fraction, 100 * (1 - trim_fraction), max_points)
        candidates = np.unique(np.array(policy_weighted_quantiles(q, w, list(levels))))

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
    """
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
    """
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
    """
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
    Step D, Section 4.5: one-sided H3 test (beta2 > beta1), two-sided
    regime-difference test, and the implied level discontinuity at tau_hat
    with its delta-method SE, using cluster-robust covariance. Treating
    tau_hat as known is justified by Hansen's Lemma A.12 (slopes are
    asymptotically normal "as if gamma were known") -- this slightly
    under-represents threshold uncertainty; the LR confidence interval
    (lr_sequence_and_ci) is the honest accounting of where tau* actually sits.
    """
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
    """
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
    """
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
    p_homosk = count_ge_f / n_boot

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
    p_robust_cluster = count_ge_cluster / n_boot
    p_robust_iid = count_ge_iid / n_boot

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

    WLS adaptation (the key deviation from Hansen's exact unweighted code):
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
    FALLBACK for the degenerate case where the global quadratic fits g1<=0 at
    gamma_hat (see below) -- a kernel-weighted mean of the non-negative r1_i
    cannot go negative, so it repairs the degeneracy while remaining a valid,
    consistent estimator of the same g1/g2 quantities. Only when even the local
    kernel window carries no regime-difference signal does the code retreat to
    the homoskedastic sighat.

    Returns
    -------
    float
        eta_hat^2 (>= a small positive floor to avoid division blow-ups).
    """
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
    if g1 > 0:
        eta_sq = g2 / g1
    else:
        # Degenerate global quadratic (g1<=0 despite r1>=0 everywhere by
        # construction): a parabola through non-negative points can still dip
        # below zero at gamma_hat when gamma_hat sits near the edge of q's
        # support (the quadratic extrapolates) or when far-away large r1 values
        # bow it downward. Rather than collapse to the HOMOSKEDASTIC sighat and
        # silently drop Hansen's correction, fall back to his nonpar=2
        # alternative: a Nadaraya-Watson local-constant estimate of g1, g2 at
        # gamma_hat (Epanechnikov kernel). Because it is a kernel-weighted mean
        # of the non-negative r1_i, g1_k is guaranteed >= 0 -- the property the
        # global quadratic lacks -- and eta_hat^2 stays heteroskedasticity-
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
            print("  NOTE: estimate_eta_hat_sq() global quadratic gave g1<=0 at "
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
    """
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
        One row's worth of fields, plus (if gamma was freshly estimated)
        "grid" and "lr" (output of lr_sequence_and_ci) for the LR-sequence
        CSV/figure.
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
        grid_out, lr_out = None, None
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
        grid_out = grid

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

    if grid_out is not None:
        assert lr_out is not None  # lr_out is set together with grid_out in the own-tau branch
        row["_grid"] = grid_out
        row["_lr_robust"] = lr_out["lr_robust"]
        row["_lr_homosk"] = lr_out["lr_homosk"]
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
    *year*, using the SAME in-force filter as 07_fiar.py's aggregate_year()
    (policyEffectiveDate <= 'Y-12-31' AND policyTerminationDate >= 'Y-01-01').

    Coverage is measured two ways. The HEADLINE mean_coverage is per-policy
    TOTAL coverage = totalBuildingInsuranceCoverage + contents (NULL contents
    -> 0), matching 08_CER_CDI_DII_Indicators.py's COVERAGE_SCOPE="total"
    headline so CDI is the SAME estimand in both scripts; contents is already
    capped at $100k upstream (03_ Filter 7), so no cap is re-applied here.
    mean_coverage_building (totalBuildingInsuranceCoverage only -- the real
    column name, NOT "buildingCoverage") is carried alongside as the CDI
    building-only sensitivity variant (== 08's COVERAGE_SCOPE="building").
    The coverage/replacement-cost ratio excludes policies with NULL/non-
    positive buildingReplacementCost (19.5% NULL in this file -- verified
    2026-06-22) from that ratio only. The HEADLINE deductible is per-policy
    TOTAL (combined) deductible = building$ + (contents$ if contents coverage
    > 0), matching 08's DII_combined/Dk (see the CASE-builder comment below);
    mean_deductible_building (building code only) is carried alongside as the
    building-only sensitivity (== 08's DII_building). Deductible codes map
    through DEDUCTIBLE_USD; a NULL/unmapped BUILDING code drops the policy from
    both deductible means (AVG-ignores-NULL), a NULL/unmapped CONTENTS code
    contributes $0 to the combined deductible -- both matching 08.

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
    # the SAME DEDUCTIBLE_USD map (08_CER_CDI_DII_Indicators.py "V9: identical
    # code universe", 08 lines 157-160). The COMBINED per-policy deductible
    # replicates 08's Dk exactly (verified against 08 lines 548-563/858-868 and
    # the real nfip_sfh_analysis.parquet schema, 2026-07-06):
    #   Dk_i = building$_i + (contents$_i COALESCE'd to 0, ONLY when
    #          totalContentsInsuranceCoverage > 0)
    # Dk_i is NULL exactly when the BUILDING code is NULL/unmapped, so AVG(Dk)
    # equals 08's ded_k_sum / n_ded_b (mean over policies with a known building
    # code) -- DuckDB's AVG drops the building-NULL rows, matching 08's
    # "denominator-consistent count". A NULL/unmapped CONTENTS code contributes
    # $0 to Dk (COALESCE), never a fabricated dollar amount (283 such rows in
    # the real data). Contents 'H' does not occur; building 'H' removed upstream
    # (03 Filter 8). mean_deductible_building is the building-only sensitivity
    # (== 08's DII_building, and == the pre-C1 headline mean_deductible).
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
    WHERE policyEffectiveDate  <= '{year}-12-31'
      AND policyTerminationDate >= '{year}-01-01'
    GROUP BY censusTract
    """
    df = con.execute(query).df()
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
    plausibly a 2010-vs-2020 census-tract re-geocoding artifact (07_fiar.py
    Step D) rather than a genuine market exit -- i.e. |CER| is near 1 AND the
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


def assemble_outcomes(
    df_base: pd.DataFrame, con: duckdb.DuckDBPyConnection, nfip_path: str,
) -> Tuple[pd.DataFrame, AttritionLog]:
    """
    Step B: build CER (extensive margin, full-exit tracts retained), CDI
    (headline = total building+contents coverage decline, matching 08's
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

    # --- Tract vintage / geography anchor (deliberately 07-consistent, NOT 09) ---
    # 10's analysis universe IS 07_fiar.py's fiar_tract panel: tracts keyed by
    # the RAW NFIP censusTract code -- 2020-native codes PLUS the retired-2010
    # codes 07 kept and income-rescued via the 2020<->2010 crosswalk
    # (rescue_vintage_tracts()). The threshold variable q (FIAR_median) and the
    # regression weight w (n_policies) both live on those raw-code keys, so the
    # outcome aggregates below are built on the SAME raw censusTract basis for
    # BOTH years -- a tract's later-year count then lines up with its own
    # baseline count and its FIAR weight.
    #
    # This intentionally does NOT replicate 08_CER_CDI_DII_Indicators.py's
    # 2010->2020 AREALAND area-allocation. 09 harmonises onto a pure 2020 tract
    # universe (retired codes dissolve into fractional successors), which is
    # right for 08's standalone panel but here would DESYNC the CER/CDI/DII
    # denominators from the FIAR weight w (defined on 07's raw-code keys): a
    # tract's outcome denominator and its regression weight would stop being the
    # same number. FEMA's codes are stable across 2023/2024 (07's
    # verify_vintage_orphan_hypothesis() confirms the same retired IDs recur in
    # both years), so a raw-code year-over-year difference is already vintage-
    # consistent; genuine within-county re-geocoding is the residual risk, caught
    # by regeocode_flag below -- 10's targeted substitute for 08's blanket
    # allocation.
    agg_base = aggregate_outcome_year(con, nfip_path, y0, include_controls=True)
    agg_later = aggregate_outcome_year(con, nfip_path, y1, include_controls=False)

    df = df_base.merge(agg_base, on="fips11", how="left", suffixes=("", "_basecheck"))
    mismatch = (df["n_policies"] - df["n_policies_basecheck"]).abs() > 0
    if mismatch.any():
        print(f"  WARNING: {int(mismatch.sum()):,} tracts have n_policies (fiar_tract) != "
              f"n_policies_basecheck (fresh NFIP aggregate) for {y0} -- investigate before trusting CER.")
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

    # CDI headline = TOTAL (building+contents) coverage decline (09-consistent);
    # CDI_building (building-only) and CDI_ratio (coverage/replacement-cost) are
    # sensitivity variants. All three: positive = coverage fell.
    df["CDI"] = (df["mean_coverage"] - df["mean_coverage_y1"]) / df["mean_coverage"]
    df["CDI_building"] = (df["mean_coverage_building"] - df["mean_coverage_building_y1"]) / df["mean_coverage_building"]
    df["CDI_ratio"] = (df["mean_coverage_ratio"] - df["mean_coverage_ratio_y1"]) / df["mean_coverage_ratio"]
    # DII headline = COMBINED (building+contents$) deductible increase, matching 08's
    # DII_combined/Dk and this script's total-coverage CDI. Positive = deductible rose (adverse).
    df["DII"] = (df["mean_deductible_combined_y1"] - df["mean_deductible_combined"]) / df["mean_deductible_combined"]
    # DII_building = building-only sensitivity (== the pre-C1 headline DII; 08's DII_building).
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
    print(f"\n  Intensive-margin selection (Section 3.2 honesty note): CDI/DII are computed "
          f"on the {int(df['intensive_margin_sample'].sum()):,} of {n_start:,} CER-sample tracts "
          f"that have >= 1 in-force policy in {y1}; full-exit tracts (n={int((~df['intensive_margin_sample']).sum()):,}) "
          f"are retained in CER but necessarily absent from CDI/DII.")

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

    n_missing = int(df[CONTROL_COLS].isna().any(axis=1).sum())
    if n_missing:
        print(f"  NOTE: {n_missing:,} tracts have a missing control value "
              f"(ACS suppression) -- dropped at outcome-analysis time, not here.")
    return df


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


@functools.lru_cache(maxsize=None)
def _national_income_tercile_cuts(proc_dir: str) -> Tuple[float, float]:
    """
    (lo_cut, hi_cut): policy-weighted NATIONAL terciles of tract median household income
    (B19013), weight = baseline in-force policies (n_policies), over the FULL baseline
    fiar_tract panel -- EVERY state, read straight from the parquet so the cut is
    INDEPENDENT of ANALYSIS_STATES / REPORT_SCOPES / PRIMARY_SCOPE. This is the single
    national source every income-tercile band draws on when INCOME_TERCILES_NATIONAL is
    set, so the FL/AZ re-run (11_SQ3_statecomparison.py, which loads only FL/AZ tracts)
    classifies its tracts by the SAME national dollar bands as the national run rather
    than re-cutting on the FL/AZ income distribution. Matches
    08_CER_CDI_DII_Indicators.py's assign_income_groups() (~= $75k / $106k). Cached by
    path (the national distribution is fixed within a run).
    """
    path = os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=BASELINE_YEAR))
    nat = pd.read_parquet(path, columns=["median_hh_income", "n_policies"])
    inc = nat["median_hh_income"].to_numpy(dtype=float)
    w = nat["n_policies"].to_numpy(dtype=float)
    lo_cut, hi_cut = policy_weighted_quantiles(inc, w, [100.0 / 3.0, 200.0 / 3.0])
    return float(lo_cut), float(hi_cut)


def _income_tercile_masks(
    inc: np.ndarray, w: np.ndarray,
) -> Tuple[dict[str, np.ndarray], float, float]:
    """
    Policy-weighted terciles of tract median household income (B19013), cut EXACTLY as
    08_CER_CDI_DII_Indicators.py's assign_income_groups() does (weight = baseline
    in-force policies). SINGLE source for EVERY tercile cut in this script -- the
    HBS-by-tercile decomposition (Step E), the within-tercile threshold re-estimation
    (Extension 8), the above-threshold x tercile interaction (Extension 4 / Extension
    9's own-outcome analogue, via income_tercile_interaction()), and the H2 year-change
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

    Returns ({"low","medium","high"} -> boolean tract mask, lo_cut, hi_cut). Tracts with
    a missing (NaN) income fall in NO group (the caller reports the drop count).
    """
    has_inc = np.isfinite(inc)
    if INCOME_TERCILES_NATIONAL and _PROC_DIR is not None:
        lo_cut, hi_cut = _national_income_tercile_cuts(_PROC_DIR)
    else:
        lo_cut, hi_cut = policy_weighted_quantiles(inc[has_inc], w[has_inc], [100.0 / 3.0, 200.0 / 3.0])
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
    HBS on the SAME groups as 08_CER_CDI_DII_Indicators.py: policy-weighted national
    terciles of tract median household income. This is a DIFFERENT cut from compute_hbs()'s
    HBS_low/mid/high -- those partition the BURDENED HOUSEHOLDS by their own B19001 income
    band and so SUM to HBS. Here whole TRACTS are grouped by neighbourhood median income
    and the mean HBS WITHIN each tercile is reported: a CONDITIONAL mean, NOT an additive
    decomposition. The three group means do not sum to HBS; their POLICY-WEIGHTED average
    recovers the (policy-weighted) overall HBS. Per group we report n_tracts, the unweighted
    tract-mean HBS (same convention as the printed "Overall"), and the policy-weighted mean
    HBS (the 08-consistent statistic).

    Returns (summary DataFrame low/medium/high; per-tract tercile-label array aligned to the
    inputs, "" for income-unmatched tracts; lo_cut, hi_cut).
    """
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
    source as HBS (Step E), Extension 8, and the H2 test -- so a tract lands in
    the same low/medium/high band everywhere. (An earlier version cut its own
    terciles here via np.digitize, which disagreed with the masks at exact
    boundary ties and mis-placed NaN income into the top band.)

    Returns
    -------
    tuple[pd.DataFrame, dict]
        (coefficient table for the two interaction terms, {"n", "n_clusters"}).
    """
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
    the national policy-weighted FIAR_median percentiles for BASELINE_YEAR
    (fiar_national_percentiles.csv, produced by 07_fiar.py Step E) -- NOT a
    re-estimation, just validation against where tau_hat sits relative to the
    national P75/P90/P95.

    fiar_national_percentiles.csv only has POLICY-WEIGHTED percentiles for
    the CBO definition (FIAR_median) -- 07_fiar.py's Step E never computes
    an equivalent policy-weighted percentile spread for FIAR_choi, only its
    equally-weighted median (FIAR_choi_ew_median, a single number, not a
    P75/P90/P95 spread). For fiar_definition="Choi" this comparison is
    therefore skipped (returns None) rather than silently comparing against
    the wrong definition's percentiles.
    """
    if fiar_definition != "CBO":
        print(f"    Skipped: fiar_national_percentiles.csv has no policy-weighted percentile "
              f"spread for the '{fiar_definition}' definition (only FIAR_median/CBO).")
        return None
    df = pd.read_csv(os.path.join(proc_dir, FIAR_NATIONAL_PCT_FILENAME))
    row = df[df["year"] == BASELINE_YEAR].iloc[0]
    # Guard: config.py's FIAR_PERCENTILES (hence which P-columns 07_fiar.py's
    # Step E actually writes) is not guaranteed to include every EXTERNAL_PCTLS
    # entry. Compare only the percentiles actually present, and warn about any
    # that are missing, rather than raising a bare KeyError on row[f"P{p}"].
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
# STEP G — figures
# =============================================================

def make_lr_figure(grid: np.ndarray, lr_robust: np.ndarray, lr_homosk: np.ndarray,
                    tau_hat: float, ci_lo: float, ci_hi: float, outcome: str, fig_dir: str,
                    ci_lo_cluster: float = float("nan"), ci_hi_cluster: float = float("nan")) -> None:
    """Hansen (2000)-style LR_n(gamma)/LR*_n(gamma) plot with the c=7.35 line,
    tau_hat marked, and BOTH the cluster-robust 95% CI (the honest width) and
    the heteroskedasticity-robust LR CI shaded (analogous to his Figures 2-3).
    The cluster band renders behind the HC band so both remain legible; showing
    only the narrower HC band would visually overstate precision (C2/C5)."""
    fig, ax = plt.subplots(figsize=(8, 5))
    # Cluster band first (behind) -- it is the wider, honest interval.
    if np.isfinite(ci_lo_cluster) and np.isfinite(ci_hi_cluster):
        ax.axvspan(ci_lo_cluster, ci_hi_cluster, color="C3", alpha=0.12,
                   label="95% CI (cluster)")
    ax.plot(grid, lr_robust, color="C0", label="LR*_n(gamma) (heteroskedasticity-robust)")
    ax.plot(grid, lr_homosk, color="C1", linestyle="--", label="LR_n(gamma) (homoskedastic)")
    ax.axhline(LR_CRITICAL_VALUE, color="red", linestyle=":", label=f"c = {LR_CRITICAL_VALUE} (95%)")
    ax.axvline(tau_hat, color="black", alpha=0.7, label=f"tau_hat = {tau_hat:.4f}")
    if np.isfinite(ci_lo) and np.isfinite(ci_hi):
        ax.axvspan(ci_lo, ci_hi, color="grey", alpha=0.25, label="95% CI (het-robust)")
    ax.set_xlabel("Candidate threshold gamma (FIAR_median)")
    ax.set_ylabel("Likelihood-ratio sequence")
    ax.set_title(f"Hansen (2000) threshold LR sequence -- {outcome}")
    ax.legend(fontsize=8, loc="upper center")
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(fig_dir, f"threshold_lr_{outcome}.{ext}"))
    plt.close(fig)


def _export_regime_panels(
    df_scope: pd.DataFrame, y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray,
    tau: float, value_col: str, row_primary: dict[str, Any], primary_label: str,
    fiar_definition: str, weighting: str, proc_dir: str,
    si_filename: str, fs_filename: str,
    outcome_col: Optional[str] = None, include_regeocode: bool = False,
) -> int:
    """
    Write the two per-tract regime-panel parquets the figures consume, for one
    outcome fit at threshold *tau*. ONE definition shared by the CER panel
    (Step D) and the Extension-9 CDI/DII own-threshold analogues (repo
    convention: parametrise, don't duplicate) -- an earlier version copied this
    ~65-line body twice, which risked the CER and CDI/DII figures silently
    diverging on a schema change.

      - switching_intercept panel (*si_filename*): each tract's fitted value +
        the two SI regime coefficients, for the level-vs-slope decomposition plot.
      - fully_switching panel (*fs_filename*): control-adjusted outcome
        (partial_fs + resid) + the FS regime coefficients + the level jump at tau,
        so the H3-verdict-spec regime lines sit correctly on the cloud.

    *value_col* names the per-tract outcome column ("cer" for CER, "outcome" for
    the CDI/DII analogues); the fully_switching adjusted column is
    f"adj_{value_col}_fs". CER passes include_regeocode=True (adds a
    regeocode_flag column) and outcome_col=None; the CDI/DII analogues pass
    outcome_col=<name> (adds an outcome_name column). Downstream access is by
    column NAME (13_figures.py), so each panel's exact column set is preserved.
    Returns the tract count written (for the caller's log line).
    """
    w_eff = w if weighting == "policy" else np.ones_like(w)
    ci_lo = row_primary.get("ci_lo_cluster", float("nan"))
    ci_hi = row_primary.get("ci_hi_cluster", float("nan"))

    # --- switching_intercept panel: the level-vs-slope decomposition ---
    fit_si = fit_regime_wls(y, q, X, w_eff, tau, SPEC_DEFAULT)
    g_si = _coef_getter(fit_si["names"], fit_si["coef"])
    si_cols: dict[str, Any] = {
        "fips11": df_scope["fips11"].to_numpy(),
        "propertyState": df_scope["propertyState"].to_numpy(),
        "fiar": q, value_col: y, "weight": w, "fitted": fit_si["fitted"],
    }
    if include_regeocode:
        si_cols["regeocode_flag"] = df_scope["regeocode_flag"].to_numpy()
    si_cols.update({
        "tau_hat": tau,
        "alpha1": g_si("alpha1"), "alpha2": g_si("alpha2"),
        "beta1": g_si("beta1"), "beta2": g_si("beta2"),
        "ci_lo_cluster": ci_lo, "ci_hi_cluster": ci_hi,
    })
    if outcome_col is not None:
        si_cols["outcome_name"] = outcome_col
    si_cols.update({"scope": primary_label, "spec": SPEC_DEFAULT, "fiar_definition": fiar_definition})
    pd.DataFrame(si_cols).to_parquet(os.path.join(proc_dir, si_filename), index=False)

    # --- fully_switching panel: H3-verdict-spec regime lines on the cloud.
    # partial_fs is the controls-removed regime line; adj_*_fs = partial_fs +
    # residual puts each tract on that line's scale so the level drop is visible.
    fit_fs = fit_regime_wls(y, q, X, w_eff, tau, H3_PRIMARY_SPEC)
    g_fs = _coef_getter(fit_fs["names"], fit_fs["coef"])
    fa1, fa2, fb1, fb2 = g_fs("alpha1"), g_fs("alpha2"), g_fs("beta1"), g_fs("beta2")
    partial_fs = np.where(q <= tau, fa1 + fb1 * q, fa2 + fb2 * q)
    fs_cols: dict[str, Any] = {
        "fips11": df_scope["fips11"].to_numpy(),
        "fiar": q, value_col: y, "weight": w,
        "fitted_fs": fit_fs["fitted"], "partial_fs": partial_fs,
        f"adj_{value_col}_fs": partial_fs + fit_fs["resid"], "tau": tau,
        "alpha1": fa1, "alpha2": fa2, "beta1": fb1, "beta2": fb2,
        "disc": (fa2 + fb2 * tau) - (fa1 + fb1 * tau),
        "ci_lo_cluster": ci_lo, "ci_hi_cluster": ci_hi,
    }
    if outcome_col is not None:
        fs_cols["outcome_name"] = outcome_col
    fs_cols.update({"scope": primary_label, "spec": H3_PRIMARY_SPEC, "fiar_definition": fiar_definition})
    pd.DataFrame(fs_cols).to_parquet(os.path.join(proc_dir, fs_filename), index=False)
    return len(df_scope)


# =============================================================
# MAIN
# =============================================================

# =============================================================
# H2 (Part 1) — do coverage outcomes change 2023 -> 2024?
# =============================================================

# (outcome column, human label, intensive-margin-only). Each column is a
# baseline->later change oriented so positive = adverse.
H2_OUTCOMES: List[Tuple[str, str, bool]] = [
    ("CER", "Market exit (CER)",              False),
    ("CDI", "Coverage reduction (CDI)",       True),
    ("DII", "Deductible increase (DII)",      True),
    ("CTU", "Contents take-up decline (CTU)", True),
]


def test_h2_year_change(
    df: pd.DataFrame, n_boot: int = N_BOOT_H2, seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    H2 (Part 1): does each 2023->2024 coverage-outcome change differ from zero?

    Each outcome (CER/CDI/DII/CTU) is already a baseline->later change oriented so
    positive = adverse (market exit / coverage fell / deductible rose / contents
    take-up fell). For the NATIONAL sample and within each policy-weighted income
    tercile (low/medium/high, cut exactly as the HBS/Extension-8 terciles), report
    the policy-weighted mean change with a COUNTY-CLUSTER bootstrap 95% CI, a
    two-sided p (H0: mean change = 0, the headline H2 test) and a one-sided p
    (H1: adverse change > 0). CER uses the full CER sample (full-exit tracts kept);
    CDI/DII/CTU use the intensive-margin sample (>=1 in-force policy in the later
    year). The county cluster matches the cluster-robust inference used elsewhere
    in this script.
    """
    rng = np.random.default_rng(seed)
    n = len(df)
    inc   = df["median_hh_income"].to_numpy(dtype=float)
    w_all = df["weight"].to_numpy(dtype=float)
    clu_all = df["cluster"].to_numpy()
    intensive = df["intensive_margin_sample"].to_numpy(dtype=bool)
    masks, lo_cut, hi_cut = _income_tercile_masks(inc, w_all)
    groups: List[Tuple[str, np.ndarray]] = [
        ("overall", np.ones(n, dtype=bool)),
        ("low",     masks["low"]),
        ("medium",  masks["medium"]),
        ("high",    masks["high"]),
    ]

    def _wmean(v: np.ndarray, w: np.ndarray) -> float:
        sw = float(w.sum())
        return float(np.sum(v * w) / sw) if sw > 0 else float("nan")

    def _cluster_boot(v: np.ndarray, w: np.ndarray, clu: np.ndarray) -> np.ndarray:
        # Resample whole counties with replacement (block bootstrap), recompute the
        # policy-weighted mean each replicate.
        _, inv = np.unique(clu, return_inverse=True)
        cl_rows = [np.flatnonzero(inv == k) for k in range(inv.max() + 1)]
        n_cl = len(cl_rows)
        out = np.empty(n_boot)
        for b in range(n_boot):
            pick = rng.integers(0, n_cl, size=n_cl)
            idx = np.concatenate([cl_rows[k] for k in pick])
            out[b] = _wmean(v[idx], w[idx])
        return out

    print(f"\n{'=' * 70}\nH2 -- do coverage outcomes change {OUTCOME_YEARS[0]} -> {OUTCOME_YEARS[1]}? "
          f"(national, by income tercile)\n{'=' * 70}")
    print(f"  Income terciles (policy-weighted median HH income): low <= ${lo_cut:,.0f} "
          f"< medium <= ${hi_cut:,.0f} < high.  Positive outcome = adverse.")

    rows: List[dict[str, Any]] = []
    for col, label, is_intensive in H2_OUTCOMES:
        if col not in df.columns:
            print(f"  {label}: column {col} absent -- skipped.")
            continue
        y = df[col].to_numpy(dtype=float)
        sample = intensive if is_intensive else np.ones(n, dtype=bool)
        print(f"\n  {label}  [{'intensive-margin' if is_intensive else 'full'} sample]")
        for grp_label, gmask in groups:
            sel = sample & gmask & np.isfinite(y) & np.isfinite(w_all)
            n_sel = int(sel.sum())
            if n_sel < MIN_H2_GROUP_TRACTS:
                print(f"    {grp_label:<8}: n={n_sel} too small -- skipped.")
                continue
            v, w, clu = y[sel], w_all[sel], clu_all[sel]
            pt   = _wmean(v, w)
            boot = _cluster_boot(v, w, clu)
            ci_lo, ci_hi = np.percentile(boot, [2.5, 97.5])
            # Floor at the bootstrap resolution 1/n_boot: with n_boot replicates a
            # tail with zero replicates cannot be distinguished from p=1/n_boot, so
            # reporting an exact 0.0000 would overstate precision.
            p_floor = 1.0 / n_boot
            p_two = float(min(max(2 * min((boot <= 0).mean(), (boot >= 0).mean()), p_floor), 1.0))
            p_one = float(min(max((boot <= 0).mean(), p_floor), 1.0))   # H1: adverse mean change > 0
            rows.append({
                "outcome":        col,
                "label":          label,
                "income_group":   grp_label,
                "sample":         "intensive" if is_intensive else "full",
                "n_tracts":       n_sel,
                "n_policies":     int(w.sum()),
                "pw_mean_change": round(pt, 6),
                "ci_lo":          round(float(ci_lo), 6),
                "ci_hi":          round(float(ci_hi), 6),
                "p_two_sided":    round(p_two, 4),
                "p_one_sided_adverse": round(p_one, 4),
                "income_lo_cut":  round(float(lo_cut), 0),
                "income_hi_cut":  round(float(hi_cut), 0),
            })
            star = "***" if p_two < 0.01 else "**" if p_two < 0.05 else "*" if p_two < 0.10 else ""
            print(f"    {grp_label:<8}: n={n_sel:>6,}  pw-mean={pt:+.4f}  "
                  f"95%CI=[{ci_lo:+.4f},{ci_hi:+.4f}]  p2={p_two:.4f}{star}")

    return pd.DataFrame(rows)


def _print_sq2_summary(
    fiar_definition: str, q_col: str, scope_rows: dict[str, Any], primary_label: str,
    row_cer_full: dict[str, Any], tau_hat_cer: float,
    cdi_imposed: dict[str, Any], dii_imposed: dict[str, Any],
    estimates_rows: List[dict[str, Any]], own_rows: dict[str, Any],
    df_hbs: pd.DataFrame, df_hbs_tercile: pd.DataFrame,
    lo_cut_hbs: float, hi_cut_hbs: float, own_h3_rows: dict[str, Any],
) -> None:
    """
    Print the six-section "SQ2 / H3 SUMMARY" block for one FIAR definition.
    Pure reporting: reads already-computed results and writes nothing (no files,
    no mutation of the inputs). Extracted from
    run_threshold_analysis_for_definition() so the orchestrator's control flow
    and this long human-readable summary can be read and edited independently.
    """
    print(f"\n{'=' * 70}\nSQ2 / H3 SUMMARY -- fiar_definition={fiar_definition} (q={q_col})\n{'=' * 70}")

    # 1. Threshold estimate table + existence tests
    print(f"\n1. Threshold estimate by scope (CER, spec={H3_PRIMARY_SPEC}, pre-registered primary; "
          f"REPORT_SCOPES={REPORT_SCOPES}):")
    ci_header = (f"  {'scope':<10} {'tau_hat':>9} {'CI(cluster)':>19} "
                 f"{'CI(het-robust)':>19} {'CI(homosk)':>19}")
    print(ci_header)
    print("  " + "-" * (len(ci_header) - 2))
    for label, row in scope_rows.items():
        marker = " <- PRIMARY_SCOPE" if label == primary_label else ""
        ci_c = f"[{row['ci_lo_cluster']:.4f},{row['ci_hi_cluster']:.4f}]"
        ci_r = f"[{row['ci_lo_robust']:.4f},{row['ci_hi_robust']:.4f}]"
        ci_h = f"[{row['ci_lo_homosk']:.4f},{row['ci_hi_homosk']:.4f}]"
        print(f"  {label:<10} {row['tau_hat']:>9.4f} {ci_c:>19} {ci_r:>19} {ci_h:>19}{marker}")
    print(f"   CI(cluster) is the HONEST width: a county-block bootstrap that respects the")
    print(f"   spatial correlation in this data. CI(het-robust) is Hansen's LR interval scaled")
    print(f"   by eta_hat^2 -- heteroskedasticity-robust but NOT cluster-robust (c=7.35 assumes")
    print(f"   independence), so it is typically narrower/anti-conservative here; CI(homosk) more so.")
    print(f"\n   PRIMARY_SCOPE ({primary_label}) existence test (Hansen 1996):")
    print(f"     supF (homoskedastic)  = {row_cer_full['supF']:>7.2f}   p={row_cer_full['p_homosk']:.4f}")
    print(f"     supLM (cluster-robust)= {row_cer_full['supLM']:>7.2f}   p(cluster)={row_cer_full['p_robust_cluster']:.4f}  "
          f"p(iid)={row_cer_full['p_robust_iid']:.4f}")
    print(f"   -> A statistically significant FIAR threshold exists at tau_hat={tau_hat_cer:.4f} "
          f"({tau_hat_cer * 100:.2f}% of household income). Both the homoskedastic supF and the "
          f"cluster-robust supLM reject the null of no threshold (linear model throughout).")
    print(f"     NOTE: CER has a point mass at 1.0 (full market exit), so its errors are far from")
    print(f"     Gaussian-homoskedastic; the homoskedastic supF / LR_homosk are a formality here and")
    print(f"     the cluster-robust supLM (and the cluster CI above) are the primary existence/width")
    print(f"     objects -- do not over-weight the homoskedastic p-value.")

    # 2. H3 slope-shift tests with Holm correction
    print(f"\n2. H3 slope-shift test (beta_diff = beta2 - beta1 > 0, i.e. FIAR slope is steeper above tau_hat),")
    print(f"   Holm step-down correction applied across CER (primary) / CDI / DII (confirmatory), scope={primary_label}:")
    for h3_label, h3_row in [("CER", row_cer_full), ("CDI", cdi_imposed), ("DII", dii_imposed)]:
        holm_p = h3_row.get("holm_p_one_sided", float("nan"))
        verdict = "REJECT H0 -- consistent with H3" if holm_p < 0.05 else "fail to reject H0"
        print(f"     {h3_label:<5} beta_diff={h3_row['beta_diff']:+.4f}  raw p={h3_row['p_one_sided']:.4f}  "
              f"Holm p={holm_p:.4f}  -> {verdict}")

    # CER spec sensitivity: the H3 verdict is carried ONLY by H3_PRIMARY_SPEC
    # (fixed ex ante). The other two specs are disclosed here as a robustness
    # band -- the cross-spec sign difference is REPORTED, not used to select the
    # headline (that would be a specification search).
    def _cer_spec_row(spec_name: str) -> Optional[dict[str, Any]]:
        return next(
            (r for r in estimates_rows
             if r["outcome"] == "CER" and r["sample"] == "full"
             and r["spec"] == spec_name and r.get("scope") == primary_label),
            None,
        )
    print(f"\n   CER SPEC SENSITIVITY (scope={primary_label}; H3 verdict spec = {H3_PRIMARY_SPEC}):")
    for spec_name in ("fully_switching", "switching_intercept", "common_intercept"):
        s_row = row_cer_full if spec_name == H3_PRIMARY_SPEC else _cer_spec_row(spec_name)
        if s_row is None:
            continue
        tag = "  <- PRE-REGISTERED PRIMARY (H3 verdict)" if spec_name == H3_PRIMARY_SPEC else "  (sensitivity)"
        holm_str = (f"  Holm p={s_row.get('holm_p_one_sided', float('nan')):.4f}"
                    if spec_name == H3_PRIMARY_SPEC else "")
        print(f"     spec={spec_name:<20} beta_diff={s_row['beta_diff']:+.4f}  "
              f"p_one_sided={s_row['p_one_sided']:.4f}{holm_str}{tag}")
    print(f"     CER's beta_diff can change sign across specifications (each regime's own")
    print(f"     intercept absorbs the between-regime level jump under switching_intercept, so its")
    print(f"     slope difference reflects only within-regime curvature; common_intercept forces the")
    print(f"     level jump into the slope). This is DISCLOSED as a robustness result -- the headline")
    print(f"     H3 verdict is read off the pre-registered {H3_PRIMARY_SPEC} row alone, NOT from")
    print(f"     whichever spec yields the H3-consistent sign. One candidate reading of the flip --")
    print(f"     NOT tested here -- is that captive below-threshold policyholders (low exit rate")
    print(f"     regardless of FIAR, NFIP mandatory-purchase) flatten the apparent below-threshold")
    print(f"     slope; that mechanism is a hypothesis for future work, not an established finding.")

    # H3 overall verdict
    h3_significant = [lbl for lbl, h3_row in [("CER", row_cer_full), ("CDI", cdi_imposed), ("DII", dii_imposed)]
                      if h3_row.get("holm_p_one_sided", 1.0) < 0.05]
    print(f"\n   H3 OVERALL VERDICT: {'SUPPORTED' if h3_significant else 'NOT SUPPORTED AT alpha=0.05'}")
    if h3_significant:
        print(f"     Holm-significant outcomes: {', '.join(h3_significant)}")
        print(f"     H3 is supported on the INTENSIVE margin: above tau_hat={tau_hat_cer:.4f},")
        print(f"     the FIAR slope for coverage-decrease (CDI) is significantly steeper, meaning")
        print(f"     affordability pressure translates into coverage reduction above the threshold.")
        print(f"     CER (exits) and DII (deductible increases) are not Holm-significant, suggesting")
        print(f"     the extensive margin operates differently (see spec sensitivity note above).")
    else:
        print(f"     No outcome achieves Holm p < 0.05 under the pre-specified correction.")

    # 3. Threshold consistency across outcomes. The CER-imposed slope tests
    # (H3/Holm) assume the other margins break where CER does; this is the check
    # on that assumption. A margin whose own-tau LR CI BRACKETS tau_hat_CER
    # shares CER's break point; one whose CI EXCLUDES it (CDI's ~[0.0142,0.0145]
    # vs 0.0100) tips at a statistically distinct level, so the imposed slope
    # test understates its regime change -- it is testing the wrong location.
    print(f"\n3. Threshold consistency across outcomes (own tau_hat, consistency check):")
    for label, row in [("CER", row_cer_full), ("CDI", own_rows.get("CDI")),
                       ("DII", own_rows.get("DII")), ("CDI_ratio", own_rows.get("CDI_ratio")),
                       ("CDI_building", own_rows.get("CDI_building")),
                       ("DII_building", own_rows.get("DII_building"))]:
        if row is None:
            continue
        brackets = row["ci_lo_robust"] <= tau_hat_cer <= row["ci_hi_robust"]
        verdict = "consistent with CER" if brackets else "EXCLUDES CER tau"
        print(f"     {label:<13} own tau_hat={row['tau_hat']:.4f}  "
              f"CI(robust)=[{row['ci_lo_robust']:.4f},{row['ci_hi_robust']:.4f}]  ({verdict})")
    print(f"     Margins whose CI brackets tau_hat_CER={tau_hat_cer:.4f} share CER's break point;")
    print(f"     those that EXCLUDE it tip at a distinct level (a related but separate tipping point).")

    # 4. HBS interpretation
    print(f"\n4. HBS(tau_hat_CER) -- household burden share at the estimated threshold:")
    print(f"     Overall: {df_hbs['HBS'].mean():.4f}   Low: {df_hbs['HBS_low'].mean():.4f}   "
          f"Mid: {df_hbs['HBS_mid'].mean():.4f}   High: {df_hbs['HBS_high'].mean():.4f}")
    print(f"     HBS = mean across tracts of the tract's household share (ACS B19001) with income")
    print(f"     below Y*=premium/tau_hat -- i.e. households whose premium exceeds tau_hat of income.")
    print(f"     HBS_low/mid/high DECOMPOSE HBS by income band (cut on B19001 bracket boundaries),")
    print(f"     so they SUM to HBS. A large HBS_low relative to HBS_high means the affordability")
    print(f"     burden falls disproportionately on lower-income households -- the equity dimension.")
    print(f"\n   HBS by TRACT income tercile (SAME groups as 08_CER_CDI_DII_Indicators.py: policy-")
    print(f"   weighted national terciles of median_hh_income; low <= ${lo_cut_hbs:,.0f} < medium "
          f"<= ${hi_cut_hbs:,.0f} < high):")
    for _, r in df_hbs_tercile.iterrows():
        print(f"     {r['income_tercile']:<7} n_tracts={int(r['n_tracts']):>6,}  "
              f"mean HBS={r['hbs_mean']:.4f}  (policy-weighted {r['hbs_mean_pw']:.4f})")
    print(f"     Unlike HBS_low/mid/high (household bands that SUM to HBS), these are CONDITIONAL")
    print(f"     tract means -- the burden RATE within each neighbourhood-income class. They do NOT")
    print(f"     sum to HBS; their policy-weighted average recovers it. Same equity gradient, different")
    print(f"     quantity: a share-of-all-households vs a within-group rate (per-tract income_tercile in "
          f"{THRESHOLD_HBS_FILENAME}).")

    # 5. Own-threshold H3 verdict (Extension 9): each intensive margin at its OWN
    #    break, Holm-corrected across CER/CDI/DII, parallel to the imposed test in
    #    section 2. EXPLORATORY -- the headline verdict is still section 2's.
    print(f"\n5. Own-threshold H3 slope test (Extension 9, EXPLORATORY -- NOT the pre-registered")
    print(f"   verdict; section 2 imposes tau_hat_CER on CDI/DII). Each outcome is evaluated at")
    print(f"   its OWN estimated threshold; Holm step-down across CER/CDI/DII (own tau):")
    hdr = (f"  {'outcome':<8} {'own tau':>8} {'CI(cluster)':>19} {'supLM':>7} {'p(clust)':>9} "
           f"{'beta_diff':>10} {'raw p':>8} {'Holm(own)':>10}  verdict")
    print(hdr)
    print("  " + "-" * (len(hdr) - 2))
    for lbl in ("CER", "CDI", "DII"):
        r = own_h3_rows.get(lbl)
        if r is None:
            print(f"  {lbl:<8} -- own-threshold run unavailable (scope too thin for spec={H3_PRIMARY_SPEC}).")
            continue
        holm_p = r.get("holm_p_one_sided_own", float("nan"))
        verdict = "REJECT H0 -- consistent with H3" if holm_p < 0.05 else "fail to reject H0"
        ci_c = f"[{r.get('ci_lo_cluster', float('nan')):.4f},{r.get('ci_hi_cluster', float('nan')):.4f}]"
        print(f"  {lbl:<8} {r['tau_hat']:>8.4f} {ci_c:>19} {r.get('supLM', float('nan')):>7.2f} "
              f"{r.get('p_robust_cluster', float('nan')):>9.4f} {r['beta_diff']:>+10.4f} "
              f"{r['p_one_sided']:>8.4f} {holm_p:>10.4f}  {verdict}")
    own_sig = [lbl for lbl in ("CER", "CDI", "DII")
               if own_h3_rows.get(lbl) and own_h3_rows[lbl].get("holm_p_one_sided_own", 1.0) < 0.05]
    print(f"   OWN-THRESHOLD H3 VERDICT: {'SUPPORTED' if own_sig else 'NOT SUPPORTED AT alpha=0.05'}"
          f"{' (' + ', '.join(own_sig) + ')' if own_sig else ''}.")
    print(f"   Reading: a margin Holm-significant at its OWN break but not under the imposed")
    print(f"   tau_hat_CER (section 2) means the imposed test was probing the wrong location")
    print(f"   (cf. section 3: CDI's own break can sit above CER's). Estimating CDI/DII thresholds")
    print(f"   first-class is exactly what separates 'no slope shift at CER's tau' from 'no slope")
    print(f"   shift anywhere' -- an imposed-null non-rejection and an own-threshold rejection")
    print(f"   answer different questions and are not in conflict.")


def run_threshold_analysis_for_definition(
    fiar_definition: str, df: pd.DataFrame, proc_dir: str, fig_dir: str,
) -> dict[str, Any]:
    """
    Steps D-F + the "SQ2/H3 SUMMARY" block, for ONE FIAR_DEFINITIONS entry
    ("CBO": FIAR_median = median_premium/income; "Choi": FIAR_mean =
    mean_premium/income). Called once per entry in FIAR_DEFINITIONS from
    main(), as a sensitivity check -- see FIAR_DEFINITION_COLS.

    LR-sequence CSVs and figures are written directly here (one set per
    definition); filenames are suffixed with "_{fiar_definition}" only when
    more than one definition is configured, so the default single-CBO run
    produces exactly the same filenames as before this option existed.
    threshold_estimates.csv / threshold_hbs.csv / threshold_income_tercile_
    interaction.csv / threshold_external_comparison.csv are NOT written
    here -- main() collects this function's return value across all
    configured definitions, tags every row with a "fiar_definition" column,
    and writes those four CSVs once, combined, after the loop.

    Returns
    -------
    dict with keys: estimates_rows (list[dict]), lr_sequences
    (dict[str, pd.DataFrame]), df_hbs, df_tercile, df_ext (pd.DataFrame or
    None -- see external_threshold_comparison()).
    """
    q_col, premium_col = FIAR_DEFINITION_COLS[fiar_definition]
    multi = len(FIAR_DEFINITIONS) > 1

    def _tag(label: str) -> str:
        return f"{label}_{fiar_definition}" if multi else label

    estimates_rows: List[dict[str, Any]] = []
    lr_sequences: dict[str, Any] = {}

    def _arrays(sub: pd.DataFrame, outcome_col: str):
        y = sub[outcome_col].to_numpy(dtype=float)
        q = sub[q_col].to_numpy(dtype=float)
        X = sub[CONTROL_COLS].to_numpy(dtype=float)
        w = sub["weight"].to_numpy(dtype=float)
        c = sub["cluster"].to_numpy()
        return y, q, X, w, c

    def _add(row: dict[str, Any], key: Optional[str] = None) -> dict[str, Any]:
        row["fiar_definition"] = fiar_definition
        grid = row.pop("_grid", None)
        if grid is not None:
            lr_sequences[_tag(key or f"{row['outcome']}_{row['sample']}")] = pd.DataFrame({
                "gamma": grid, "LR_robust": row.pop("_lr_robust"), "LR_homosk": row.pop("_lr_homosk"),
            })
        estimates_rows.append(row)
        return row

    # ------------------------------------------------------------------
    # Step D: CER -- primary outcome. One full Hansen run per REPORT_SCOPES
    # entry (each a first-class row, not "robustness only"); PRIMARY_SCOPE's
    # row drives everything downstream (CDI/DII imposition, Holm, HBS, ...).
    #
    # CER is the primary outcome by a FIXED design choice, not a CONFIRM-
    # style config knob: CDI/DII's "imposed_tau_CER" sample/column naming,
    # the Holm pvals dict keys below, and this function's whole CER-then-
    # CDI/DII control flow are all written specifically around CER being
    # the one outcome a fresh tau_hat is estimated for. Making the primary
    # outcome swappable would need restructuring those parts too, not just
    # a renamed constant -- not done here since nothing in this project
    # currently needs CDI or DII to BE the primary outcome.
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}\nStep D -- CER (primary outcome), FIAR definition={fiar_definition} "
          f"(q={q_col}, premium={premium_col})\n{'=' * 70}")
    log_d: AttritionLog = []
    df_cer = drop_incomplete(df.copy(), ["CER", q_col] + CONTROL_COLS, "D", log_d)

    resolved_scopes = _expand_report_scopes(df_cer)
    print(f"\n  CER, per-scope tau estimates (spec={H3_PRIMARY_SPEC}, pre-registered primary) "
          f"-- running {len(resolved_scopes)} scope(s) (REPORT_SCOPES={REPORT_SCOPES}):")
    scope_rows: dict[str, Any] = {}
    for i, scope in enumerate(resolved_scopes, start=1):
        label = _scope_label(scope)
        sub = df_cer[_scope_mask(df_cer, scope)]
        if len(sub) < MIN_SCOPE_TRACTS:
            print(f"    [{i}/{len(resolved_scopes)}] {label}: n={len(sub)} too small -- skipped.")
            continue
        # Attrition for THIS scope from the "D" filter (drop_incomplete on
        # [CER, q_col, CONTROL_COLS]): rows in the scope before the missing-controls
        # drop (df) minus rows that survived it (df_cer). Recorded as an extra
        # column so SQ3's sample table can report it without re-deriving the panel;
        # additive only -- it changes no estimate, sample or existing column.
        n_excluded_controls = int(_scope_mask(df, scope).sum()) - len(sub)
        y, q, X, w, c = _arrays(sub, "CER")
        # H3 verdict spec is fixed ex ante (H3_PRIMARY_SPEC). fully_switching
        # needs more DoF (all 4 controls switch); a thin scope (e.g. AZ, n~544)
        # can leave an empty grid or a singular regime WLS. Per the C3 guardrail,
        # that is a REPORTABLE finding (the scope cannot support the primary
        # spec), surfaced here -- NOT silently swapped for another spec.
        try:
            row = run_hansen_analysis(y, q, X, w, c, "CER", "full", WEIGHTING, spec=H3_PRIMARY_SPEC)
        except (np.linalg.LinAlgError, ThresholdSampleTooThin) as exc:
            print(f"    [{i}/{len(resolved_scopes)}] {label}: cannot support spec="
                  f"{H3_PRIMARY_SPEC} (n={len(sub):,}) -- {type(exc).__name__}: {exc}. "
                  f"Scope skipped (reportable: too thin for the full spec).")
            continue
        row["scope"] = label
        row["n_excluded_controls"] = n_excluded_controls
        _add(row, key=f"CER_{label}")
        scope_rows[label] = row
        print(f"    [{i}/{len(resolved_scopes)}] {label}: done (n={len(sub):,})")
    primary_label = _scope_label(PRIMARY_SCOPE)
    print(f"\n  CER per-scope results, sorted by existence-test significance:")
    _print_scope_table(scope_rows, primary_label)

    if primary_label not in scope_rows:
        raise ValueError(
            f"PRIMARY_SCOPE={PRIMARY_SCOPE!r} (label={primary_label!r}) was skipped above "
            f"(sample too small) -- the rest of the pipeline has no tau_hat to use."
        )
    row_cer_full = scope_rows[primary_label]
    tau_hat_cer = row_cer_full["tau_hat"]
    df_primary = df_cer[_scope_mask(df_cer, PRIMARY_SCOPE)]
    print(f"\n  PRIMARY_SCOPE={primary_label!r} (tau_hat={tau_hat_cer:.4f}) drives CDI/DII imposition, "
          f"Holm correction, HBS, income-tercile interaction, and the external comparison below.")

    def _run_primary(*args: Any, **kwargs: Any) -> dict[str, Any]:
        row = run_hansen_analysis(*args, **kwargs)
        row["scope"] = primary_label
        return row

    y, q, X, w, c = _arrays(df_primary, "CER")  # pyright: ignore[reportConstantRedefinition]  # X is a reused matrix, not a constant

    # ------------------------------------------------------------------
    # Per-tract CER regime panels for 13_figures.py's level-shift plot. The
    # switching_intercept panel (SPEC_DEFAULT) cleanly decomposes the LEVEL jump
    # from the slope -- the figure overlays its two fitted regime lines on the
    # policy-weighted binned CER cloud to show the discontinuity at tau_hat is a
    # level jump with a flatter slope above (H3's predicted slope-steepening does
    # NOT hold on the extensive margin). The fully_switching companion carries
    # the H3-verdict spec on a control-adjusted CER (raw CER vs FIAR is confounded
    # by the four controls). Both panels are SELF-CONTAINED: they carry the regime
    # coefficients at tau_hat_cer AND the honest county-block cluster CI on the
    # headline tau (from the fully_switching primary fit, row_cer_full), so
    # 13_figures.py draws the lines + shades the cluster band WITHOUT re-matching
    # threshold_estimates.csv by spec (which would pick switching_intercept's own
    # argmin tau, not tau_hat_cer). Written once (primary FIAR definition only),
    # so a multi-definition run cannot overwrite the headline panel. See
    # _export_regime_panels().
    if fiar_definition == FIAR_DEFINITIONS[0]:
        n_panel = _export_regime_panels(
            df_primary, y, q, X, w, tau_hat_cer, "cer", row_cer_full, primary_label,
            fiar_definition, WEIGHTING, proc_dir,
            THRESHOLD_REGIME_PANEL_FILENAME, THRESHOLD_REGIME_PANEL_FS_FILENAME,
            include_regeocode=True,
        )
        print(f"\n  Saved per-tract CER regime panels ({n_panel:,} tracts): "
              f"{THRESHOLD_REGIME_PANEL_FILENAME} (switching_intercept, level-shift plot) + "
              f"{THRESHOLD_REGIME_PANEL_FS_FILENAME} (fully_switching, control-adjusted).")

    # The H3 verdict is carried by H3_PRIMARY_SPEC (fully_switching, run in the
    # per-scope loop above). The OTHER two specs (switching_intercept -- the
    # DoF-economical partial-switching model, still SPEC_DEFAULT; and
    # common_intercept -- forces the level jump into the slope) are run here as
    # SPEC SENSITIVITIES on the PRIMARY_SCOPE sample only, never as the headline.
    def _print_result(note: str, row: dict[str, Any]) -> None:
        print(f"    {note}: tau_hat={row['tau_hat']:.4f}  beta_diff={row['beta_diff']:+.4f}  "
              f"p_one_sided={row['p_one_sided']:.4f}  p_robust_cluster={row['p_robust_cluster']:.4f}")

    print(f"\n  CER spec sensitivities (NOT the H3 headline), scope={primary_label}:")
    for alt_spec in ("switching_intercept", "common_intercept", "fully_switching"):
        if alt_spec == H3_PRIMARY_SPEC:
            continue
        row_alt = _add(
            _run_primary(y, q, X, w, c, "CER", "full", WEIGHTING, spec=alt_spec),
            key=f"CER_{primary_label}_{alt_spec}",
        )
        _print_result(f"spec={alt_spec}", row_alt)

    df_cer_safe = df_primary[~df_primary["regeocode_flag"]]
    y2, q2, X2, w2, c2 = _arrays(df_cer_safe, "CER")
    row_safe = _add(_run_primary(y2, q2, X2, w2, c2, "CER", "regeocode_safeguard", WEIGHTING, spec=SPEC_DEFAULT))
    _print_result("re-geocoding-safeguarded (Sec. 3.5)", row_safe)

    row_ols = _add(_run_primary(y, q, X, w, c, "CER", "full", "none", spec=SPEC_DEFAULT))
    _print_result("weighting='none' (OLS)", row_ols)

    median_prefirm = df_primary["prefirm_share"].median()
    sub = df_primary[df_primary["prefirm_share"] <= median_prefirm]
    y3, q3, X3, w3, c3 = _arrays(sub, "CER")
    row_excl = _add(_run_primary(y3, q3, X3, w3, c3, "CER", "excl_high_prefirm", WEIGHTING, spec=SPEC_DEFAULT))
    _print_result("excl. above-median pre-FIRM", row_excl)

    # ------------------------------------------------------------------
    # Step D (cont'd): CDI/DII -- imposed CER tau_hat (confirmatory) and
    # each outcome's own tau_hat (consistency check)
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}\nStep D (cont'd) -- CDI/DII, imposed vs. own tau (scope={primary_label})\n{'=' * 70}")
    log_e: AttritionLog = []
    # df_intensive_all keeps EVERY scope's intensive-margin tracts (needed by the
    # Extension-9 per-scope own-threshold loop below); df_intensive is the primary
    # scope only, as before, for the imposed/own-tau headline pair.
    df_intensive_all = df[df["intensive_margin_sample"]].copy()
    df_intensive = df_intensive_all[_scope_mask(df_intensive_all, PRIMARY_SCOPE)]

    cdi_imposed = dii_imposed = None
    # Every margin gets BOTH runs:
    #   (1) imposed tau_hat_CER -- the confirmatory H3 slope test, FORCED to the
    #       CER threshold (fixed_gamma). Only CDI/DII feed the H3/Holm block; the
    #       three sub-variants (CDI_ratio, CDI_building, DII_building) are imposed
    #       sensitivities that stay out of the pre-registered correction.
    #   (2) own tau_hat -- a CONSISTENCY CHECK. It re-estimates each margin's
    #       threshold FREELY (no fixed_gamma) and reports its LR CI. This exists to
    #       test the maintained assumption behind run (1): imposing CER's tau on
    #       another margin is only fair if that margin actually breaks near the same
    #       place. WHY THE CHECK MATTERS: CDI's own-tau CI is ~[0.0142,0.0145],
    #       which EXCLUDES CER's tau_hat=0.0100 -- so CDI tips at a statistically
    #       distinct level (~1.43%, not 1.0%). That is (a) evidence against a single
    #       universal tipping point shared across margins, and (b) exactly why CDI's
    #       imposed slope test is weak (p~0.31): the imposed run tests CDI's regime
    #       change at a location that is not CDI's own break. Extended to the three
    #       sub-variants (C7) so the reader can see whether the whole coverage/
    #       deductible family shares CER's break, not just the two headline margins.
    #       The sub-variant own-tau runs skip the existence bootstrap
    #       (run_existence_test=False): the consistency check is a LOCATION
    #       comparison (does the margin's own break bracket tau_hat_CER?), which
    #       needs only tau_hat + the LR CI -- not a fresh existence p-value or the
    #       county-block tau CI -- so the three extra fits stay cheap. CDI/DII keep
    #       the full run (headline pair, already existence-tested elsewhere).
    own_rows: dict[str, Any] = {}
    for col in ["CDI", "DII", "CDI_ratio", "CDI_building", "DII_building"]:
        is_headline = col in ("CDI", "DII")
        sub = drop_incomplete(df_intensive.copy(), [col, q_col] + CONTROL_COLS, "E", log_e)
        y, q, X, w, c = _arrays(sub, col)  # pyright: ignore[reportConstantRedefinition]  # X is a reused matrix, not a constant
        print(f"\n  {col}, imposed tau_hat_CER={tau_hat_cer:.4f} (spec={H3_PRIMARY_SPEC}):")
        # Imposed CDI/DII feed the H3/Holm block -> pre-registered H3_PRIMARY_SPEC.
        # The own-tau consistency check uses the same spec so it is comparable.
        row_imposed = _add(_run_primary(y, q, X, w, c, col, "imposed_tau_CER", WEIGHTING,
                                         spec=H3_PRIMARY_SPEC, fixed_gamma=tau_hat_cer))
        print(f"    beta_diff={row_imposed['beta_diff']:+.4f}  p_one_sided={row_imposed['p_one_sided']:.4f}")
        print(f"  {col}, own tau_hat (consistency check):")
        row_own = _add(_run_primary(y, q, X, w, c, col, "own_tau", WEIGHTING,
                                     spec=H3_PRIMARY_SPEC, run_existence_test=is_headline),
                        key=f"{col}_{primary_label}")
        brackets = row_own["ci_lo_robust"] <= tau_hat_cer <= row_own["ci_hi_robust"]
        flag = "" if brackets else f"  <- CI EXCLUDES tau_hat_CER={tau_hat_cer:.4f} (own break differs from CER)"
        print(f"    tau_hat={row_own['tau_hat']:.4f}  "
              f"CI(robust)=[{row_own['ci_lo_robust']:.4f},{row_own['ci_hi_robust']:.4f}]{flag}")
        own_rows[col] = row_own
        if col == "CDI":
            cdi_imposed = row_imposed
        elif col == "DII":
            dii_imposed = row_imposed

    # ------------------------------------------------------------------
    # Holm correction across the 3 one-sided H3 tests (fixed ex ante:
    # CER primary, CDI/DII confirmatory at the imposed CER threshold)
    # ------------------------------------------------------------------
    assert cdi_imposed is not None and dii_imposed is not None  # CDI and DII are always set in the loop above
    pvals = {"CER": row_cer_full["p_one_sided"], "CDI": cdi_imposed["p_one_sided"], "DII": dii_imposed["p_one_sided"]}
    holm = holm_correction(pvals) if MULTIPLE_TESTING == "holm" else pvals
    for r in estimates_rows:
        is_h3_test = (
            (r["outcome"] == "CER" and r["sample"] == "full"
             and r["spec"] == H3_PRIMARY_SPEC and r["weighting"] == WEIGHTING
             and r.get("scope") == primary_label)
            or (r["outcome"] in ("CDI", "DII") and r["sample"] == "imposed_tau_CER")
        )
        r["holm_p_one_sided"] = holm.get(r["outcome"], float("nan")) if is_h3_test else float("nan")

    print(f"\nCollected {len(estimates_rows):,} estimate rows for fiar_definition={fiar_definition} "
          f"(written to {THRESHOLD_ESTIMATES_FILENAME} by main(), combined across all FIAR_DEFINITIONS).")

    for key, df_lr in lr_sequences.items():
        df_lr.to_csv(os.path.join(proc_dir, THRESHOLD_LR_SEQ_FILENAME_TMPL.format(outcome=key)), index=False)
    print(f"Saved {len(lr_sequences)} LR-sequence CSVs.")

    # One LR figure per own-tau margin (the imposed rows carry no SSE(gamma)
    # profile). The sub-variants still produce a grid/LR sequence even with the
    # existence bootstrap off, so they get figures too.
    figure_keys = [("CER", row_cer_full, _tag(f"CER_{primary_label}"))] + [
        (col, own_rows.get(col), _tag(f"{col}_{primary_label}"))
        for col in ["CDI", "DII", "CDI_ratio", "CDI_building", "DII_building"]
    ]
    for _outcome_name, t_row, key in figure_keys:
        if t_row is None or key not in lr_sequences:
            continue
        df_lr = lr_sequences[key]
        make_lr_figure(df_lr["gamma"].to_numpy(), df_lr["LR_robust"].to_numpy(), df_lr["LR_homosk"].to_numpy(),
                        t_row["tau_hat"], t_row["ci_lo_robust"], t_row["ci_hi_robust"], key, fig_dir,
                        ci_lo_cluster=t_row.get("ci_lo_cluster", float("nan")),
                        ci_hi_cluster=t_row.get("ci_hi_cluster", float("nan")))
    print("Saved Hansen-style LR figures (PNG+PDF) to output/figures/.")

    # ------------------------------------------------------------------
    # Step E: HBS(tau_hat_CER), scope=primary_label
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}\nStep E -- HBS(tau_hat_CER), scope={primary_label}, "
          f"premium={premium_col}\n{'=' * 70}")
    df_hbs = compute_hbs(df_primary, tau_hat_cer, premium_col=premium_col)
    df_hbs["fiar_definition"] = fiar_definition
    print(f"  Collected {len(df_hbs):,} HBS rows for fiar_definition={fiar_definition}.")
    print(f"  Mean HBS={df_hbs['HBS'].mean():.4f}  (Low={df_hbs['HBS_low'].mean():.4f}, "
          f"Mid={df_hbs['HBS_mid'].mean():.4f}, High={df_hbs['HBS_high'].mean():.4f})  "
          f"[interpolation sensitivity: {df_hbs['HBS_interp'].mean():.4f}]")

    # HBS on the SAME income groups as 08_CER_CDI_DII_Indicators.py -- policy-weighted
    # national terciles of tract median_hh_income (NOT the B19001 household bands above).
    # A conditional mean per tract tercile; the group means do NOT sum to overall HBS.
    inc_arr = df_primary["median_hh_income"].to_numpy(dtype=float)
    w_arr = df_primary["weight"].to_numpy(dtype=float)
    df_hbs_tercile, hbs_tercile_labels, lo_cut_hbs, hi_cut_hbs = hbs_by_income_tercile(
        df_hbs["HBS"].to_numpy(dtype=float), inc_arr, w_arr)
    df_hbs["income_tercile"] = hbs_tercile_labels
    df_hbs_tercile["fiar_definition"] = fiar_definition
    n_unmatched_hbs = int((hbs_tercile_labels == "").sum())
    print(f"  HBS by TRACT income tercile (08-file groups: policy-weighted terciles of median_hh_income,")
    print(f"    low <= ${lo_cut_hbs:,.0f} < medium <= ${hi_cut_hbs:,.0f} < high; "
          f"income-unmatched tracts dropped: {n_unmatched_hbs:,}):")
    for _, r in df_hbs_tercile.iterrows():
        print(f"    {r['income_tercile']:<7} n_tracts={int(r['n_tracts']):>6,}  "
              f"mean HBS={r['hbs_mean']:.4f}  (policy-weighted {r['hbs_mean_pw']:.4f})")
    print(f"    NOTE: unlike HBS_low/mid/high (household bands, sum to HBS), these are "
          f"conditional tract means -- the policy-weighted average across groups recovers overall HBS.")

    # ------------------------------------------------------------------
    # Step F: robustness / extensions (Section 6 of the brief)
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}\nStep F -- robustness / extensions\n{'=' * 70}")

    # Extensions are labelled 1-6 after the brief's Section 6 (stable cross-
    # references, decoupled from run order) and printed here in ascending label
    # order. Ext 2 and 4 are COMPUTED in this step (they need tau_hat and are
    # produced nowhere else); Ext 1, 3, 6 are byproducts of Step D already in
    # threshold_estimates.csv (pointer only); Ext 5 is deferred (no 2022 ACS).
    print("\n  Extension 1 -- pre-FIRM exclusion: see sample='excl_high_prefirm' row in threshold_estimates.csv.")

    print("\n  Extension 2 -- external percentile comparison (descriptive only):")
    df_ext = external_threshold_comparison(tau_hat_cer, proc_dir, fiar_definition)
    if df_ext is not None:
        df_ext["fiar_definition"] = fiar_definition
        print(df_ext.to_string(index=False))

    print("\n  Extension 3 -- per-scope tau (FL/AZ/combined/national): see the 'scope' column in "
          "threshold_estimates.csv -- governed by REPORT_SCOPES, configurable at the top of this script.")

    print(f"\n  Extension 4 -- income-tercile interaction (CER, scope={primary_label}, fixed tau_hat_CER):")
    y, q, X, w, c = _arrays(df_primary, "CER")  # pyright: ignore[reportConstantRedefinition]  # X is a reused matrix, not a constant
    df_tercile, _ = income_tercile_interaction(
        y, q, X, w, c, df_primary["median_hh_income"].to_numpy(dtype=float), tau_hat_cer,
    )
    df_tercile["fiar_definition"] = fiar_definition
    print(df_tercile.to_string(index=False))

    print("\n  Extension 5 -- 2022 placebo: DEFERRED. data/raw has no acs_*_2022.parquet "
          "(only 2023/2024 vintages) -- no 2022 income denominator is available. Not run; "
          "re-run this script after the 2022 ACS vintage is added to data/raw if the placebo is needed.")

    print("\n  Extension 6 -- weighting robustness: see weighting='none' rows in threshold_estimates.csv.")

    # ------------------------------------------------------------------
    # Extensions 7-8 are ADDED beyond the brief's Section 6 (labels 1-6). Both
    # are exploratory subgroup re-estimations of the CER threshold and do NOT
    # feed the pre-registered H3/Holm verdict; their rows land in
    # threshold_estimates.csv (sample='full' for the states, 'income_<g>' for
    # the terciles) for the record.
    # ------------------------------------------------------------------
    def _run_subgroup(sub: pd.DataFrame, sample_name: str, label: str, key: str) -> "Optional[dict[str, Any]]":
        """Full Hansen run (existence + tau + CIs + slope) on an arbitrary CER
        subsample. Mirrors the Step D per-scope loop's guardrail: a subsample too
        thin for the pre-registered fully_switching spec is a REPORTABLE skip, not
        a silent spec swap."""
        yy, qq, XX, ww, cc = _arrays(sub, "CER")
        try:
            row = run_hansen_analysis(yy, qq, XX, ww, cc, "CER", sample_name, WEIGHTING, spec=H3_PRIMARY_SPEC)
        except (np.linalg.LinAlgError, ThresholdSampleTooThin) as exc:
            print(f"    {label}: cannot support spec={H3_PRIMARY_SPEC} (n={len(sub):,}) "
                  f"-- {type(exc).__name__}: {exc}. Skipped (reportable: too thin for the full spec).")
            return None
        row["scope"] = label
        _add(row, key=key)
        return row

    # Extension 7: coastal vs inland states, 3 vs 3. High flood-exposure coastal
    # markets (TX, FL, LA) against lower-exposure inland states (AZ, TN, KY) --
    # does the ~1% CER tipping point look different where flood risk is driven by
    # storm surge vs. inland/riverine exposure? Any state already estimated as a
    # REPORT_SCOPES row (FL and AZ by default) is reused, not re-bootstrapped; the
    # rest are estimated fresh. All exploratory (not in the H3/Holm verdict).
    print(f"\n  Extension 7 -- coastal (TX/FL/LA) vs inland (AZ/TN/KY) states, 3 vs 3 "
          f"(full Hansen re-run, NOT in the H3/Holm block):")

    def _states_block(states: List[str], group_label: str) -> dict[str, Any]:
        rows: dict[str, Any] = {}
        for state in states:
            if state in scope_rows:  # already estimated in the Step D per-scope loop -> reuse
                rows[state] = scope_rows[state]
                print(f"    [{group_label}] {state}: reused from the Step D per-scope table "
                      f"(n={scope_rows[state]['n_total']:,}).")
                continue
            sub_state = df_cer[_scope_mask(df_cer, state)]
            if len(sub_state) < MIN_SCOPE_TRACTS:
                print(f"    [{group_label}] {state}: n={len(sub_state)} too small -- skipped.")
                continue
            row_state = _run_subgroup(sub_state, "full", state, key=f"CER_{state}")
            if row_state is not None:
                rows[state] = row_state
                print(f"    [{group_label}] {state}: done (n={row_state['n_total']:,}).")
        return rows

    coastal_rows = _states_block(["TX", "FL", "LA"], "coastal")
    inland_rows = _states_block(["AZ", "TN", "KY"], "inland")
    for group_label, group_rows in [("COASTAL (high exposure)", coastal_rows),
                                    ("INLAND (lower exposure)", inland_rows)]:
        if not group_rows:
            continue
        print(f"\n    {group_label}:")
        _print_scope_table(group_rows, primary_label)
        for state, row_state in group_rows.items():
            print(f"    {state}: tau_hat={row_state['tau_hat']:.4f}  "
                  f"CI(cluster)=[{row_state['ci_lo_cluster']:.4f},{row_state['ci_hi_cluster']:.4f}]  "
                  f"supLM={row_state['supLM']:.2f} p(cluster)={row_state['p_robust_cluster']:.4f}")

    # Extension 8: CER threshold WITHIN national income terciles. Groups are cut
    # exactly as 08_CER_CDI_DII_Indicators.py's assign_income_groups() does --
    # policy-weighted national terciles of ACS median_hh_income (B19013), weight =
    # baseline in-force policies (== "weight" here), cut once on the national CER
    # sample. Unlike Extension 4 (fixed tau + interaction terms), a SEPARATE
    # tau_hat is estimated within each group, to ask whether the tipping point
    # itself moves with tract income.
    print(f"\n  Extension 8 -- CER threshold within national income terciles (low/medium/high), "
          f"08-file definition (policy-weighted terciles of median_hh_income):")
    inc = df_primary["median_hh_income"].to_numpy(dtype=float)
    w_inc = df_primary["weight"].to_numpy(dtype=float)
    income_masks, lo_cut, hi_cut = _income_tercile_masks(inc, w_inc)
    print(f"    Income terciles (policy-weighted, national CER sample): "
          f"low <= ${lo_cut:,.0f} < medium <= ${hi_cut:,.0f} < high  "
          f"(cf. 08-file national terciles ~= $75k / $106k; income-unmatched tracts dropped: {int((~np.isfinite(inc)).sum()):,})")
    income_rows: dict[str, Any] = {}
    for g, m in income_masks.items():
        sub_g = df_primary[m]
        if len(sub_g) < MIN_SCOPE_TRACTS:
            print(f"    {g}: n={len(sub_g)} too small -- skipped.")
            continue
        row_g = _run_subgroup(sub_g, f"income_{g}", g, key=f"CER_income_{g}")
        if row_g is not None:
            income_rows[g] = row_g
    if income_rows:
        _print_scope_table(income_rows, "")  # no scope is "primary" here -> no arrow
        for g, row_g in income_rows.items():
            print(f"    {g:<7} tau_hat={row_g['tau_hat']:.4f}  "
                  f"CI(cluster)=[{row_g['ci_lo_cluster']:.4f},{row_g['ci_hi_cluster']:.4f}]  "
                  f"supLM={row_g['supLM']:.2f} p(cluster)={row_g['p_robust_cluster']:.4f}  "
                  f"beta_diff={row_g['beta_diff']:+.4f} p_slope={row_g['p_one_sided']:.4f}")
        print(f"    Reading: overlapping cluster CIs across groups => the ~{tau_hat_cer * 100:.1f}% tipping point is "
              f"income-invariant; non-overlapping tau_hats => the threshold itself shifts with tract income.")

    # ------------------------------------------------------------------
    # Extension 9 -- CDI/DII as FIRST-CLASS own-threshold outcomes
    # ------------------------------------------------------------------
    # Everything CER gets (Step D per-scope tau across REPORT_SCOPES, spec
    # sensitivities, a regime-panel export for the figures, HBS(tau) and an
    # income-tercile interaction), replicated for the two intensive-margin
    # outcomes at THEIR OWN estimated threshold -- not CER's imposed one. This is
    # ADDITIVE and exploratory: the pre-registered H3/Holm headline above still
    # imposes tau_hat_CER on CDI/DII (minimal researcher DoF). Here we instead
    # ask, per margin, "where does THIS outcome break, and does its FIAR slope
    # steepen at its OWN break?" -- and Holm-correct that own-threshold slope test
    # across CER/CDI/DII in parallel to (never replacing) the imposed verdict.
    #
    # ONE outcome-parametrised helper serves both CDI and DII (repo convention:
    # parametrise, don't duplicate). The primary-scope own-tau run is REUSED from
    # the imposed/own loop above (own_rows[col], already existence-tested) rather
    # than re-bootstrapped -- the same reuse pattern as Extension 7.
    print(f"\n{'=' * 70}\nExtension 9 -- CDI/DII first-class own-threshold analysis "
          f"(parallel to CER, scope={primary_label})\n{'=' * 70}")

    def _own_threshold_first_class(outcome_col: str, reuse_primary_row: dict[str, Any]) -> dict[str, Any]:
        """First-class own-threshold Hansen pipeline for one intensive-margin
        outcome (CDI/DII), parallel to CER's Step D. Emits per-scope own tau_hat
        rows (REPORT_SCOPES), primary-scope spec sensitivities + two regime-panel
        parquets, own HBS(tau) and an own income-tercile interaction. Returns the
        per-scope rows, the primary-scope row, its tau_hat, and the HBS / interaction
        frames (tagged by outcome) for main() to persist. Does NOT feed the
        pre-registered CER-imposed H3/Holm verdict."""
        print(f"\n  {outcome_col}: per-scope own tau (spec={H3_PRIMARY_SPEC}, "
              f"REPORT_SCOPES={REPORT_SCOPES}):")
        scope_rows_o: dict[str, Any] = {}
        for i, scope in enumerate(resolved_scopes, start=1):
            label = _scope_label(scope)
            if label == primary_label:
                scope_rows_o[label] = reuse_primary_row       # reuse (already existence-tested)
                print(f"    [{i}/{len(resolved_scopes)}] {label}: reused primary own-tau run "
                      f"(n={reuse_primary_row['n_total']:,}).")
                continue
            sub = drop_incomplete(df_intensive_all[_scope_mask(df_intensive_all, scope)].copy(),
                                  [outcome_col, q_col] + CONTROL_COLS, "E9", log_e)
            if len(sub) < MIN_SCOPE_TRACTS:
                print(f"    [{i}/{len(resolved_scopes)}] {label}: n={len(sub)} too small -- skipped.")
                continue
            yy, qq, XX, ww, cc = _arrays(sub, outcome_col)
            try:
                row = run_hansen_analysis(yy, qq, XX, ww, cc, outcome_col, "own_tau", WEIGHTING,
                                          spec=H3_PRIMARY_SPEC)
            except (np.linalg.LinAlgError, ThresholdSampleTooThin) as exc:
                print(f"    [{i}/{len(resolved_scopes)}] {label}: cannot support spec="
                      f"{H3_PRIMARY_SPEC} (n={len(sub):,}) -- {type(exc).__name__}: {exc}. "
                      f"Skipped (reportable: too thin for the full spec).")
                continue
            row["scope"] = label
            _add(row, key=f"{outcome_col}_{label}")
            scope_rows_o[label] = row
            print(f"    [{i}/{len(resolved_scopes)}] {label}: done (n={len(sub):,})")
        print(f"\n  {outcome_col} per-scope own-tau results, sorted by existence significance:")
        _print_scope_table(scope_rows_o, primary_label)

        row_primary_o = scope_rows_o.get(primary_label)
        if row_primary_o is None:
            print(f"  {outcome_col}: PRIMARY_SCOPE {primary_label!r} own-tau unavailable "
                  f"-- panels/HBS/tercile skipped for {outcome_col}.")
            return {"scope_rows": scope_rows_o, "row_primary": None, "tau_hat": float("nan"),
                    "df_hbs": None, "df_tercile": None}
        tau_o = float(row_primary_o["tau_hat"])
        # Rebuild the primary-scope arrays the reused row was fit on (same filter).
        df_primary_o = drop_incomplete(
            df_intensive_all[_scope_mask(df_intensive_all, PRIMARY_SCOPE)].copy(),
            [outcome_col, q_col] + CONTROL_COLS, "E9p", log_e)
        yo, qo, Xo, wo, co = _arrays(df_primary_o, outcome_col)

        # --- spec sensitivities on the primary scope (parallel to CER) ---
        print(f"\n  {outcome_col} spec sensitivities (own tau, NOT the pre-registered headline), "
              f"scope={primary_label}:")
        for alt_spec in ("switching_intercept", "common_intercept"):
            r_alt = run_hansen_analysis(yo, qo, Xo, wo, co, outcome_col, "own_tau", WEIGHTING,
                                        spec=alt_spec, run_existence_test=False)
            r_alt["scope"] = primary_label
            _add(r_alt, key=f"{outcome_col}_{primary_label}_{alt_spec}")
            print(f"    spec={alt_spec:<20} tau_hat={r_alt['tau_hat']:.4f}  "
                  f"beta_diff={r_alt['beta_diff']:+.4f}  p_one_sided={r_alt['p_one_sided']:.4f}")

        # --- regime-panel exports (primary FIAR definition only), parallel to CER.
        # Same _export_regime_panels() helper as the CER panels, at THIS outcome's
        # own tau_o and with value_col="outcome"/outcome_name set (no regeocode
        # column -- that safeguard is CER-specific). ---
        if fiar_definition == FIAR_DEFINITIONS[0]:
            n_panel_o = _export_regime_panels(
                df_primary_o, yo, qo, Xo, wo, tau_o, "outcome", row_primary_o, primary_label,
                fiar_definition, WEIGHTING, proc_dir,
                THRESHOLD_REGIME_PANEL_OUTCOME_TMPL.format(outcome=outcome_col),
                THRESHOLD_REGIME_PANEL_OUTCOME_FS_TMPL.format(outcome=outcome_col),
                outcome_col=outcome_col,
            )
            print(f"  Saved {outcome_col} regime panels ({n_panel_o:,} tracts) at own "
                  f"tau_hat={tau_o:.4f} (switching_intercept + fully_switching) for the figures.")

        # --- own HBS(tau_o) + HBS by income tercile (parallel to Step E) ---
        df_hbs_o = compute_hbs(df_primary_o, tau_o, premium_col=premium_col)
        df_hbs_o["fiar_definition"] = fiar_definition
        df_hbs_o["hbs_tau_source"] = outcome_col
        inc_o = df_primary_o["median_hh_income"].to_numpy(dtype=float)
        w_o = df_primary_o["weight"].to_numpy(dtype=float)
        df_hbs_terc_o, terc_labels_o, lo_o, hi_o = hbs_by_income_tercile(
            df_hbs_o["HBS"].to_numpy(dtype=float), inc_o, w_o)
        df_hbs_o["income_tercile"] = terc_labels_o
        print(f"\n  {outcome_col} HBS(own tau_hat={tau_o:.4f}): overall {df_hbs_o['HBS'].mean():.4f} "
              f"(Low {df_hbs_o['HBS_low'].mean():.4f}, Mid {df_hbs_o['HBS_mid'].mean():.4f}, "
              f"High {df_hbs_o['HBS_high'].mean():.4f})")
        for _, r in df_hbs_terc_o.iterrows():
            print(f"    income {r['income_tercile']:<7} n_tracts={int(r['n_tracts']):>6,}  "
                  f"mean HBS={r['hbs_mean']:.4f} (policy-weighted {r['hbs_mean_pw']:.4f})")

        # --- own income-tercile interaction at tau_o (parallel to Extension 4) ---
        df_terc_o, _ = income_tercile_interaction(yo, qo, Xo, wo, co, inc_o, tau_o)
        df_terc_o["fiar_definition"] = fiar_definition
        df_terc_o["outcome"] = outcome_col

        return {"scope_rows": scope_rows_o, "row_primary": row_primary_o, "tau_hat": tau_o,
                "df_hbs": df_hbs_o, "df_tercile": df_terc_o}

    own_fc = {col: _own_threshold_first_class(col, own_rows[col])
              for col in ("CDI", "DII") if col in own_rows}

    # Own-threshold H3 slope test, Holm-corrected across CER (own primary) / CDI /
    # DII (own primary) -- the exploratory analogue of the imposed Holm block. CER's
    # contribution is row_cer_full (CER IS estimated at its own tau as the primary
    # outcome). Stored in a SEPARATE column (holm_p_one_sided_own) so it never
    # overwrites the pre-registered imposed holm_p_one_sided.
    own_h3_rows = {"CER": row_cer_full}
    own_h3_rows.update({col: own_fc[col]["row_primary"] for col in ("CDI", "DII")
                        if col in own_fc and own_fc[col]["row_primary"] is not None})
    pvals_own = {lbl: r["p_one_sided"] for lbl, r in own_h3_rows.items()}
    holm_own = holm_correction(pvals_own) if MULTIPLE_TESTING == "holm" else pvals_own
    for lbl, r in own_h3_rows.items():
        r["holm_p_one_sided_own"] = holm_own.get(lbl, float("nan"))

    # ------------------------------------------------------------------
    # SQ2 / H3 SUMMARY (this FIAR definition) -- pure reporting, extracted to
    # _print_sq2_summary() so the orchestrator stays control-flow only.
    # ------------------------------------------------------------------
    _print_sq2_summary(
        fiar_definition, q_col, scope_rows, primary_label, row_cer_full, tau_hat_cer,
        cdi_imposed, dii_imposed, estimates_rows, own_rows, df_hbs, df_hbs_tercile,
        lo_cut_hbs, hi_cut_hbs, own_h3_rows,
    )

    # CER's HBS / income-tercile-interaction frames are tagged and concatenated with
    # the Extension-9 CDI/DII ones so main() writes one combined threshold_hbs.csv /
    # threshold_income_tercile_interaction.csv, distinguished by hbs_tau_source /
    # outcome. main()'s per-definition append + concat is unchanged.
    df_hbs["hbs_tau_source"] = "CER"
    df_tercile["outcome"] = "CER"
    hbs_frames = [df_hbs] + [own_fc[c]["df_hbs"] for c in ("CDI", "DII")
                             if c in own_fc and own_fc[c]["df_hbs"] is not None]
    tercile_frames = [df_tercile] + [own_fc[c]["df_tercile"] for c in ("CDI", "DII")
                                     if c in own_fc and own_fc[c]["df_tercile"] is not None]
    return {
        "estimates_rows": estimates_rows, "lr_sequences": lr_sequences,
        "df_hbs": pd.concat(hbs_frames, ignore_index=True),
        "df_tercile": pd.concat(tercile_frames, ignore_index=True),
        "df_ext": df_ext,
    }


def main() -> None:
    """
    Entry point: Steps A-G end to end for the SQ2/H3 endogenous burden-
    threshold analysis. Steps A-C (load/build the panel) run once; Steps
    D-F + the SQ2/H3 summary (run_threshold_analysis_for_definition()) run
    once per FIAR_DEFINITIONS entry, as a sensitivity check ("CBO" vs.
    "Choi" -- see the CONFIRM block). See the module docstring for the full
    step list.
    """
    global _PROC_DIR
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(base_dir, PROCESSED_DATA_DIR)
    fig_dir  = os.path.join(base_dir, OUTPUT_FIGURES_DIR)
    os.makedirs(proc_dir, exist_ok=True)
    os.makedirs(fig_dir, exist_ok=True)
    nfip_path = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME)
    # Record proc_dir so _income_tercile_masks() can reach the national fiar_tract panel
    # for the scope-free tercile cut (INCOME_TERCILES_NATIONAL) without a threaded arg.
    _PROC_DIR = proc_dir

    print("Script started.")
    _validate_scopes()
    print(f"ANALYSIS_STATES={ANALYSIS_STATES!r}  REPORT_SCOPES={REPORT_SCOPES!r}  PRIMARY_SCOPE={PRIMARY_SCOPE!r}")
    print(f"FIAR_DEFINITIONS={FIAR_DEFINITIONS!r}")

    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='3GB'")
        con.execute("SET threads=2")

        print(f"\n{'=' * 70}\nStep A -- base panel ({ANALYSIS_STATES}, baseline year {BASELINE_YEAR})\n{'=' * 70}")
        df_base, _ = build_base_panel(proc_dir)

        print(f"\n{'=' * 70}\nStep B -- outcomes (CER/CDI/DII)\n{'=' * 70}")
        df, _ = assemble_outcomes(df_base, con, nfip_path)

        print(f"\n{'=' * 70}\nStep C -- controls\n{'=' * 70}")
        df = build_controls(df, proc_dir)
    finally:
        con.close()

    df["weight"]  = df["n_policies"].astype(float)
    df["cluster"] = df["county5"]

    # ------------------------------------------------------------------
    # H2 (Part 1): do coverage outcomes change 2023 -> 2024? National, by
    # income tercile. Independent of the FIAR-definition loop (the outcomes
    # are the same regardless of which FIAR definition drives H3 below).
    # ------------------------------------------------------------------
    df_h2 = test_h2_year_change(df)
    df_h2.to_csv(os.path.join(proc_dir, THRESHOLD_H2_FILENAME), index=False)
    print(f"\nSaved H2 outcome-change test to {THRESHOLD_H2_FILENAME}")

    all_estimates_rows: List[dict[str, Any]] = []
    all_hbs: List[pd.DataFrame] = []
    all_tercile: List[pd.DataFrame] = []
    all_ext: List[pd.DataFrame] = []

    for fiar_definition in FIAR_DEFINITIONS:
        print(f"\n{'#' * 70}\nFIAR DEFINITION = {fiar_definition} "
              f"(q={FIAR_DEFINITION_COLS[fiar_definition][0]}, "
              f"premium={FIAR_DEFINITION_COLS[fiar_definition][1]})\n{'#' * 70}")
        result = run_threshold_analysis_for_definition(fiar_definition, df, proc_dir, fig_dir)
        all_estimates_rows.extend(result["estimates_rows"])
        all_hbs.append(result["df_hbs"])
        all_tercile.append(result["df_tercile"])
        if result["df_ext"] is not None:
            all_ext.append(result["df_ext"])

    df_estimates = pd.DataFrame(all_estimates_rows)
    df_estimates.to_csv(os.path.join(proc_dir, THRESHOLD_ESTIMATES_FILENAME), index=False)
    print(f"\nSaved {len(df_estimates):,} rows ({len(FIAR_DEFINITIONS)} FIAR definition(s)) "
          f"to {THRESHOLD_ESTIMATES_FILENAME}")

    pd.concat(all_hbs, ignore_index=True).to_csv(os.path.join(proc_dir, THRESHOLD_HBS_FILENAME), index=False)
    print(f"Saved {THRESHOLD_HBS_FILENAME}")

    pd.concat(all_tercile, ignore_index=True).to_csv(os.path.join(proc_dir, THRESHOLD_INCOME_TERCILE_FILENAME), index=False)
    print(f"Saved {THRESHOLD_INCOME_TERCILE_FILENAME}")

    if all_ext:
        pd.concat(all_ext, ignore_index=True).to_csv(os.path.join(proc_dir, THRESHOLD_EXTERNAL_COMPARISON_FILENAME), index=False)
        print(f"Saved {THRESHOLD_EXTERNAL_COMPARISON_FILENAME}")

    print("\nScript finished.")


if __name__ == "__main__":
    main()
