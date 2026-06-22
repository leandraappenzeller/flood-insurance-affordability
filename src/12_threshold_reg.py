"""
12_THRESHOLD_REG.PY — Endogenous burden-threshold estimation (Hansen 2000)
==========================================================================
INPUT:  data/processed/fiar_tract_{YEAR}.parquet      (07_fiar.py, Step D)
        data/processed/nfip_sfh_analysis.parquet      (03_nfip_filters_applied.py)
        data/processed/acs_analysis_{BASELINE_YEAR}.parquet (06_acs_filters_applied.py)
        data/processed/fiar_national_percentiles.csv  (07_fiar.py, Step E)
OUTPUT: data/processed/threshold_estimates.csv  (one row per outcome/scope/
        sample/spec cell; "scope" identifies which REPORT_SCOPES entry --
        e.g. "FL", "AZ", "FL+AZ", "NATIONAL" -- a given row belongs to)
        data/processed/threshold_lr_sequence_{outcome}.csv
        data/processed/threshold_hbs.csv
        data/processed/threshold_external_comparison.csv
        data/processed/threshold_income_tercile_interaction.csv
        output/figures/threshold_lr_{outcome}.png / .pdf

Geographic scope is configurable at the top of the script (see the CONFIRM
block): ANALYSIS_STATES controls which states' tracts are loaded at all
("ALL" = national coverage); REPORT_SCOPES lists every separate sample to
estimate its OWN tau_hat for (single states, a combined-states sample, or
the literal "NATIONAL"); PRIMARY_SCOPE picks which of those drives the rest
of the pipeline (CDI/DII imposition, Holm correction, HBS, ...). The
default reproduces the original FL+AZ design: REPORT_SCOPES=["FL","AZ",
["FL","AZ"]], PRIMARY_SCOPE=["FL","AZ"] -- so FL, AZ, and the combined
FL+AZ sample each get a first-class tau_hat, with the combined sample
driving everything else, same as before this option was added.

SQ2: Is there an empirically identifiable burden threshold tau* above which
coverage outcomes deteriorate discontinuously, and on which margins does
this discontinuity operate?

H3: Above tau*, the slope of the FIAR -> outcome relationship shifts upward
(beta2 > beta1), most clearly in market exit (CER), confirmatory in coverage
reduction (CDI) and deductible increase (DII).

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
     CDI/DII are conditional on survival (n_1 > 0); the selection this
     implies is reported explicitly. A re-geocoding safeguard sample for CER
     flags tracts whose large swing is offset by an opposite swing elsewhere
     in the same county (see flag_regeocoding_risk()).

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
from typing import List, Tuple, Optional, Union

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import RAW_DATA_DIR, PROCESSED_DATA_DIR, OUTPUT_FIGURES_DIR

import numpy as np
import pandas as pd
import duckdb
import matplotlib.pyplot as plt

# =============================================================
# CONSTANTS — CONFIRM block (author-flagged decisions; change here, not in logic)
# =============================================================
ANALYSIS_STATES: Union[str, List[str]] = ["FL", "AZ"]   # which states' tracts get loaded into the panel at all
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
REPORT_SCOPES: List[Union[str, List[str]]] = ["FL", "AZ", ["FL", "AZ"]]

# Which REPORT_SCOPES entry drives the rest of the pipeline: its tau_hat is
# imposed on CDI/DII (Section 4.6), and it determines the Holm correction,
# HBS, income-tercile interaction, and external-percentile comparison
# samples. Must equal one of the REPORT_SCOPES entries (by resolved label --
# state order within a list doesn't matter, see _scope_label()).
PRIMARY_SCOPE: Union[str, List[str]] = ["FL", "AZ"]

BASELINE_YEAR: int = 2023                     # CONFIRM: FIAR threshold variable = baseline-year FIAR
OUTCOME_YEARS: Tuple[int, int] = (2023, 2024) # (earlier, later) for the change-based outcomes
TRIM_FRACTION: float = 0.15                   # CONFIRM: trim 15% from each tail (Hansen Assumption 1.8)
MIN_REGIME_FRAC: float = 0.10                 # every candidate split must leave >= this weighted share/regime
GRID_MAX_POINTS: int = 300                    # quantile grid cap if more unique FIAR values than this
WEIGHTING: str = "policy"                     # CONFIRM: "policy" (WLS, w=n_policies_BASELINE_YEAR) primary
CLUSTER_VAR: str = "county5"                  # fips11[:5]; county-clustered SE and county-block bootstrap
N_BOOT_EXISTENCE: int = 1000                  # Hansen (1996) bootstrap replicates
RANDOM_SEED: int = 42                         # reuse the pipeline-wide seed
PRIMARY_OUTCOME: str = "CER"                  # CONFIRM: estimate tau* on CER; impose on CDI/DII + own-tau check
MULTIPLE_TESTING: str = "holm"                # CONFIRM: Holm across the 3 one-sided H3 tests, fixed ex ante
EXTERNAL_PCTLS: List[int] = [75, 90, 95]      # national policy-weighted FIAR percentiles, external comparison only
SPEC_DEFAULT: str = "switching_intercept"     # CONFIRM: "common_intercept" | "switching_intercept" (both exposed)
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
#   "Choi" -> FIAR_Choi   = mean_premium   / median_hh_income (Choi et al.
#             2024 analog).
# FIAR_DEFINITION_COLS pairs each definition's threshold-variable column
# with its MATCHING premium column -- compute_hbs()'s Y*=premium/tau_hat
# must use the same premium definition tau_hat was estimated on (median vs.
# mean), or HBS would silently mix premium definitions.
FIAR_DEFINITIONS: List[str] = ["CBO"]
FIAR_DEFINITION_COLS: dict[str, Tuple[str, str]] = {
    "CBO":  ("FIAR_median", "median_premium"),
    "Choi": ("FIAR_Choi",   "mean_premium"),
}

# Filenames (relative to PROCESSED_DATA_DIR unless noted)
FIAR_TRACT_FILENAME_TMPL = "fiar_tract_{year}.parquet"
NFIP_ANALYSIS_FILENAME = "nfip_sfh_analysis.parquet"
ACS_ANALYSIS_FILENAME_TMPL = "acs_analysis_{year}.parquet"
FIAR_NATIONAL_PCT_FILENAME = "fiar_national_percentiles.csv"

THRESHOLD_ESTIMATES_FILENAME = "threshold_estimates.csv"
THRESHOLD_LR_SEQ_FILENAME_TMPL = "threshold_lr_sequence_{outcome}.csv"
THRESHOLD_HBS_FILENAME = "threshold_hbs.csv"
THRESHOLD_EXTERNAL_COMPARISON_FILENAME = "threshold_external_comparison.csv"
THRESHOLD_INCOME_TERCILE_FILENAME = "threshold_income_tercile_interaction.csv"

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
    n_start: int,
    n_final: int,
    unit: str = "tracts",
) -> None:
    """Print the full attrition report table to stdout. Copy of 07_fiar.py's
    print_attrition_report()."""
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


def holm_correction(pvalues: dict) -> dict:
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
    d = (q <= gamma).astype(float)
    x_names = (CONTROL_COLS if X.size and X.shape[1] == len(CONTROL_COLS)
               else [f"x{i}" for i in range(X.shape[1])])
    if spec == "switching_intercept":
        Z_switch = np.column_stack([d, 1.0 - d, d * q, (1.0 - d) * q])
        names = ["alpha1", "alpha2", "beta1", "beta2"]
        if X.size:
            Z = np.column_stack([Z_switch, X])
            names = names + list(x_names)
        else:
            Z = Z_switch
    elif spec == "common_intercept":
        Z_switch = np.column_stack([np.ones_like(q), d * q, (1.0 - d) * q])
        names = ["alpha", "beta1", "beta2"]
        if X.size:
            Z = np.column_stack([Z_switch, X])
            names = names + list(x_names)
        else:
            Z = Z_switch
    elif spec == "fully_switching":
        Z_switch = np.column_stack([d, 1.0 - d, d * q, (1.0 - d) * q])
        names = ["alpha1", "alpha2", "beta1", "beta2"]
        if X.size:
            Z_x = np.column_stack([d[:, None] * X, (1.0 - d)[:, None] * X])
            Z = np.column_stack([Z_switch, Z_x])
            names = names + [f"{c}_1" for c in x_names] + [f"{c}_2" for c in x_names]
        else:
            Z = Z_switch
    else:
        raise ValueError(f"Unknown spec: {spec}")
    return Z, names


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
) -> dict:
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


def fit_null_model(y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray) -> dict:
    """Fit the no-threshold null model y = alpha + beta*q + X'g + e by WLS."""
    if X.size:
        Z = np.column_stack([np.ones_like(q), q, X])
    else:
        Z = np.column_stack([np.ones_like(q), q])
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


def estimate_threshold(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray,
    grid: np.ndarray, spec: str,
) -> Tuple[float, np.ndarray, dict]:
    """
    Step D: tau_hat = argmin SSE(gamma) over *grid* (Hansen 2000, Section 2 --
    concentration). Returns (tau_hat, sse_sequence, fit_at_tau_hat).
    """
    sse_seq = np.empty(len(grid))
    for i, g in enumerate(grid):
        sse_seq[i] = fit_regime_wls(y, q, X, w, g, spec)["sse"]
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
    meat = np.zeros((k, k))
    clusters = np.unique(cluster_ids)
    for cid in clusters:
        s = score[cluster_ids == cid].sum(axis=0)
        meat += np.outer(s, s)
    G = len(clusters)
    dof_corr = (G / (G - 1)) * ((n - 1) / (n - k)) if G > 1 and n > k else 1.0
    vcov = dof_corr * bread @ meat @ bread
    return vcov, G


def slope_inference(fit: dict, vcov: np.ndarray, tau_hat: float, spec: str) -> dict:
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
    Z_sorted: np.ndarray, w_sorted: np.ndarray, e_sorted: np.ndarray,
    cluster_codes_sorted: np.ndarray, n_clusters: int, cutoff_idx: np.ndarray,
) -> Tuple[List[np.ndarray], List[np.ndarray], np.ndarray]:
    """
    Single sorted-by-q pass accumulating the running sums the cluster-robust
    sup-LM statistic needs at every grid cutoff -- the incremental-update
    pattern Hansen's own code uses for mm()/mmi() (thr_test.R/thr_het.R),
    generalised here to also accumulate WITHIN-CLUSTER score sums (his code
    has no clustering at all, since his cross-country application has no
    analogous correlation structure).

    Returns
    -------
    tuple[list[np.ndarray], list[np.ndarray], np.ndarray]
        (MM_seq, U_seq, U_full):
          MM_seq[i] = sum_{q<=gamma_i} w*Z Z'                          (k,k)
          U_seq[i]  = sum_{q<=gamma_i} w*Z*e, BY CLUSTER                (n_clusters,k)
          U_full    = the same cluster sum over ALL n observations      (n_clusters,k)
    """
    n, k = Z_sorted.shape
    xe = Z_sorted * (w_sorted * e_sorted)[:, None]
    acc_cluster = np.zeros((n_clusters, k))
    acc_mm = np.zeros((k, k))
    MM_seq: List[np.ndarray] = []
    U_seq: List[np.ndarray] = []
    pos = 0
    for cutoff in cutoff_idx:
        if cutoff > pos:
            chunk = slice(pos, cutoff)
            np.add.at(acc_cluster, cluster_codes_sorted[chunk], xe[chunk])
            wz = Z_sorted[chunk] * w_sorted[chunk, None]
            acc_mm = acc_mm + wz.T @ Z_sorted[chunk]
            pos = cutoff
        MM_seq.append(acc_mm.copy())
        U_seq.append(acc_cluster.copy())
    if pos < n:
        np.add.at(acc_cluster, cluster_codes_sorted[pos:], xe[pos:])
    return MM_seq, U_seq, acc_cluster.copy()


def _sup_lm_cluster(
    Z_sorted: np.ndarray, w_sorted: np.ndarray, e_sorted: np.ndarray,
    cluster_codes_sorted: np.ndarray, n_clusters: int, mi: np.ndarray, cutoff_idx: np.ndarray,
) -> np.ndarray:
    """
    Cluster-robust generalisation of Hansen (1996)/thr_het.R's
    heteroskedasticity-robust sup-LM (score) statistic. For each candidate
    gamma: score(gamma) = sum_{q_i<=gamma} w_i*Z_i*e_i; its CLUSTER-robust
    sandwich variance is (thr_het.R's exact mmi formula, with the HC0
    per-observation meat replaced by cluster sums):
        V(gamma) = VV(gamma) - MM(gamma) mi VV(gamma) - VV(gamma) mi MM(gamma)
                   + MM(gamma) mi VI mi MM(gamma)
    LM(gamma) = score(gamma)' V(gamma)^-1 score(gamma).
    """
    MM_seq, U_seq, U_full = _cumulative_low_regime_sums(
        Z_sorted, w_sorted, e_sorted, cluster_codes_sorted, n_clusters, cutoff_idx,
    )
    vi = U_full.T @ U_full
    lm_seq = np.empty(len(cutoff_idx))
    for i in range(len(cutoff_idx)):
        mm, U = MM_seq[i], U_seq[i]
        vv = U.T @ U
        sume = U.sum(axis=0)
        mmi = vv - mm @ mi @ vv - vv @ mi @ mm + mm @ mi @ vi @ mi @ mm
        try:
            lm_seq[i] = float(sume @ np.linalg.solve(mmi, sume))
        except np.linalg.LinAlgError:
            lm_seq[i] = 0.0
    return lm_seq


def existence_test(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray,
    grid: np.ndarray, spec: str, cluster_ids: np.ndarray,
    n_boot: int, seed: int,
) -> dict:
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
        generalised here to a CLUSTER-robust sandwich (CLUSTER_VAR), since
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
    null_fit = fit_null_model(y, q, X, w)
    sse0 = null_fit["sse"]
    e0 = null_fit["resid"]
    Z_null = null_fit["Z"]

    sse_seq = np.array([fit_regime_wls(y, q, X, w, g, spec)["sse"] for g in grid])
    i_star = int(np.argmin(sse_seq))
    sigma2 = sse_seq[i_star] / n
    supF = float(((sse0 - sse_seq) / sigma2).max())
    tau_existence = float(grid[i_star])

    order = np.argsort(q)
    Z_sorted = Z_null[order]
    w_sorted = w[order]
    uniq_clusters, cluster_codes_sorted = np.unique(cluster_ids[order], return_inverse=True)
    n_clusters = len(uniq_clusters)
    cutoff_idx = np.searchsorted(q[order], grid, side="right")
    sw = np.sqrt(w)
    mi = np.linalg.inv((Z_null * sw[:, None]).T @ (Z_null * sw[:, None]))

    supLM = float(_sup_lm_cluster(Z_sorted, w_sorted, e0[order], cluster_codes_sorted, n_clusters, mi, cutoff_idx).max())

    rng = np.random.default_rng(seed)

    # p_homosk: Hansen's own shortcut (thr_test.R) -- pure iid N(0,1) "data"
    # on the same regressors, exploiting F's scale invariance under H0.
    count_ge_f = 0
    for _ in range(n_boot):
        y_star = rng.standard_normal(n)
        nb = fit_null_model(y_star, q, X, w)
        seq = np.array([fit_regime_wls(y_star, q, X, w, g, spec)["sse"] for g in grid])
        sig2_b = seq.min() / n
        if float(((nb["sse"] - seq) / sig2_b).max()) >= supF:
            count_ge_f += 1
    p_homosk = count_ge_f / n_boot

    # p_robust_cluster (PRIMARY) and p_robust_iid: wild bootstrap of the
    # null-model residuals (thr_het.R: y*=rnorm(n)*e, REFIT on q,X, and use
    # the new residual -- not e0*mult directly; refitting matters because
    # e0*mult is not orthogonal to the regressors for a given draw).
    clusters = np.unique(cluster_ids)
    cluster_idx = {c: np.flatnonzero(cluster_ids == c) for c in clusters}
    count_ge_cluster = 0
    count_ge_iid = 0
    for _ in range(n_boot):
        v = rng.choice([-1.0, 1.0], size=len(clusters))
        mult = np.empty(n)
        for c, vc in zip(clusters, v):
            mult[cluster_idx[c]] = vc
        e_star = fit_null_model(e0 * mult, q, X, w)["resid"]
        lm_b = _sup_lm_cluster(Z_sorted, w_sorted, e_star[order], cluster_codes_sorted, n_clusters, mi, cutoff_idx)
        if float(lm_b.max()) >= supLM:
            count_ge_cluster += 1

        z = rng.standard_normal(n)
        e_star_iid = fit_null_model(e0 * z, q, X, w)["resid"]
        lm_b_iid = _sup_lm_cluster(Z_sorted, w_sorted, e_star_iid[order], cluster_codes_sorted, n_clusters, mi, cutoff_idx)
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

    Two deliberate departures from Hansen's exact code: (1) the quadratic
    regressions of r1/r2 on (1,q,q^2) are weighted by *w*, for consistency
    with this script's WLS framework throughout (his original is unweighted
    OLS, since his application has no analogue to policy-weighting); (2)
    only his "nonpar=1" quadratic-regression method is implemented, not his
    default "nonpar=2" automatic-bandwidth Epanechnikov-kernel alternative
    (a documented simplification, not a correctness issue -- both are valid,
    consistent estimators of the same g1/g2 quantities).

    Returns
    -------
    float
        eta_hat^2 (>= a small positive floor to avoid division blow-ups).
    """
    diff = _regime_difference(q, X, coef, spec)
    r1 = diff ** 2
    r2 = r1 * (resid ** 2)

    qc = np.column_stack([np.ones_like(q), q, q ** 2])
    sw = np.sqrt(w)
    qcw = qc * sw[:, None]
    gram = qcw.T @ qcw
    coef_r1 = np.linalg.solve(gram, qcw.T @ (r1 * sw))
    coef_r2 = np.linalg.solve(gram, qcw.T @ (r2 * sw))

    qh = np.array([1.0, gamma_hat, gamma_hat ** 2])
    g1 = float(qh @ coef_r1)
    g2 = float(qh @ coef_r2)
    eta_sq = g2 / g1 if g1 > 0 else 1.0
    return max(eta_sq, 1e-6)


def lr_sequence_and_ci(
    sse_seq: np.ndarray, grid: np.ndarray, sse_tau: float, n: int, eta_hat_sq: float,
) -> dict:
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


def run_hansen_analysis(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray, cluster_ids: np.ndarray,
    outcome: str, sample: str, weighting: str, spec: str = SPEC_DEFAULT,
    trim_fraction: float = TRIM_FRACTION, min_regime_frac: float = MIN_REGIME_FRAC,
    grid_max_points: int = GRID_MAX_POINTS, n_boot_existence: int = N_BOOT_EXISTENCE,
    seed: int = RANDOM_SEED, fixed_gamma: Optional[float] = None,
    run_existence_test: bool = True,
) -> dict:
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
    row: dict = {
        "outcome": outcome, "sample": sample, "weighting": weighting, "spec": spec,
        "tau_source": "CER" if fixed_gamma is not None else "own",
        "n_total": n, "n_clusters": len(np.unique(cluster_ids)),
    }

    if fixed_gamma is not None:
        tau_hat = fixed_gamma
        fit = fit_regime_wls(y, q, X, w_eff, tau_hat, spec)
        for k in ["tau_hat", "ci_lo_robust", "ci_hi_robust", "ci_lo_homosk", "ci_hi_homosk",
                  "eta_hat_sq", "supF", "p_homosk", "supLM", "p_robust_cluster", "p_robust_iid"]:
            row[k] = float("nan")
        row["tau_hat"] = tau_hat
        grid_out, lr_out = None, None
    else:
        grid = build_threshold_grid(q, w_eff, trim_fraction, grid_max_points, min_regime_frac)
        if len(grid) == 0:
            raise ValueError(f"Empty threshold grid for outcome={outcome} sample={sample} "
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
        else:
            row["supF"] = row["p_homosk"] = row["supLM"] = row["p_robust_cluster"] = row["p_robust_iid"] = float("nan")
        grid_out = grid

    row["n_low"] = int(fit["d"].sum())
    row["n_high"] = n - row["n_low"]

    vcov, _ = cluster_robust_vcov(fit["Z"], fit["resid"], w_eff, cluster_ids)
    slopes = slope_inference(fit, vcov, tau_hat, spec)
    row.update(slopes)

    if grid_out is not None:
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
        for st, n_st in counts.head(15).items():
            print(f"    {st}: {n_st:,}")
        if len(counts) > 15:
            print(f"    ... and {len(counts) - 15} more states")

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

    Building coverage uses totalBuildingInsuranceCoverage (the real column
    name -- NOT "buildingCoverage"). The coverage/replacement-cost ratio
    excludes policies with NULL/non-positive buildingReplacementCost
    (19.5% NULL in this file -- verified 2026-06-22) from that ratio only;
    it does not affect the primary CDI built on raw coverage. Deductible
    codes map through DEDUCTIBLE_USD; NULL codes (0.14% -- verified
    2026-06-22) are excluded from the deductible average only.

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
        One row per tract with fips11, n_policies, mean_coverage,
        mean_coverage_ratio, mean_deductible, and (if include_controls)
        sfha_share, prefirm_share.
    """
    deductible_case_sql = "CASE " + " ".join(
        f"WHEN buildingDeductibleCode = '{code}' THEN {amt}" for code, amt in DEDUCTIBLE_USD.items()
    ) + " ELSE NULL END"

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
        AVG(totalBuildingInsuranceCoverage) AS mean_coverage,
        AVG(CASE WHEN buildingReplacementCost > 0
                 THEN totalBuildingInsuranceCoverage * 1.0 / buildingReplacementCost
                 ELSE NULL END) AS mean_coverage_ratio,
        AVG({deductible_case_sql}) AS mean_deductible{extra_cols_sql}
    FROM read_parquet('{nfip_path}')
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
    abs_change = df["n_policies_y1"] - df["n_policies"]
    county_net = abs_change.groupby(df["county5"]).transform("sum")
    near_one = df["CER"].abs() >= cer_threshold
    offset = (county_net.abs() < offset_ratio * abs_change.abs()) & (abs_change.abs() > 0)
    return (near_one & offset).fillna(False)


def assemble_outcomes(
    df_base: pd.DataFrame, con: duckdb.DuckDBPyConnection, nfip_path: str,
) -> Tuple[pd.DataFrame, AttritionLog]:
    """
    Step B: build CER (extensive margin, full-exit tracts retained), CDI and
    its coverage/replacement-cost-ratio robustness variant, and DII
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
    assert y0 == BASELINE_YEAR, "OUTCOME_YEARS[0] must equal BASELINE_YEAR for this script's CER construction"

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

    df["CDI"] = (df["mean_coverage"] - df["mean_coverage_y1"]) / df["mean_coverage"]
    df["CDI_ratio"] = (df["mean_coverage_ratio"] - df["mean_coverage_ratio_y1"]) / df["mean_coverage_ratio"]
    df["DII"] = (df["mean_deductible_y1"] - df["mean_deductible"]) / df["mean_deductible"]
    df["intensive_margin_sample"] = df["n_policies_y1"] > 0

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


def compute_hbs(df: pd.DataFrame, tau_hat: float, premium_col: str = "median_premium") -> pd.DataFrame:
    """
    Step E: translate tau_hat to the household level (proposal Section 3.3).
    Y* = premium / tau_hat, where *premium_col* MUST match the premium
    definition tau_hat was estimated on -- "median_premium" for the CBO
    definition (FIAR_median = median_premium/income) or "mean_premium" for
    the Choi definition (FIAR_Choi = mean_premium/income), per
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


# =============================================================
# STEP F — robustness / extensions (Section 6 of the brief)
# =============================================================

def income_tercile_interaction(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray, cluster_ids: np.ndarray,
    income: np.ndarray, gamma_hat: float, spec: str = SPEC_DEFAULT,
) -> Tuple[pd.DataFrame, dict]:
    """
    Section 6, extension 4: at the FIXED gamma_hat (no per-tercile
    re-estimation -- too few tracts per regime within a tercile), augment the
    regime design with above-threshold x income-tercile interaction terms,
    to see whether the slope shift further varies by tract income tercile.
    Income terciles are cut on the policy-weighted distribution of
    median_hh_income (B19013).

    Returns
    -------
    tuple[pd.DataFrame, dict]
        (coefficient table for the two interaction terms, {"n", "n_clusters"}).
    """
    terciles = policy_weighted_quantiles(income, w, [100.0 / 3, 200.0 / 3])
    tercile_bin = np.digitize(income, terciles)  # 0=Low, 1=Mid, 2=High
    above = (q > gamma_hat).astype(float)
    is_mid = (tercile_bin == 1).astype(float)
    is_high = (tercile_bin == 2).astype(float)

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
    out = pd.DataFrame({
        "percentile": [f"P{p}" for p in EXTERNAL_PCTLS],
        "national_value": [row[f"P{p}"] for p in EXTERNAL_PCTLS],
        "tau_hat": tau_hat,
        "tau_hat_minus_national": [tau_hat - row[f"P{p}"] for p in EXTERNAL_PCTLS],
    })
    return out


# =============================================================
# STEP G — figures
# =============================================================

def make_lr_figure(grid: np.ndarray, lr_robust: np.ndarray, lr_homosk: np.ndarray,
                    tau_hat: float, ci_lo: float, ci_hi: float, outcome: str, fig_dir: str) -> None:
    """Hansen (2000)-style LR_n(gamma)/LR*_n(gamma) plot with the c=7.35 line,
    tau_hat marked, and the robust 95% CI shaded (analogous to his Figures 2-3)."""
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(grid, lr_robust, color="C0", label="LR*_n(gamma) (heteroskedasticity-robust)")
    ax.plot(grid, lr_homosk, color="C1", linestyle="--", label="LR_n(gamma) (homoskedastic)")
    ax.axhline(LR_CRITICAL_VALUE, color="red", linestyle=":", label=f"c = {LR_CRITICAL_VALUE} (95%)")
    ax.axvline(tau_hat, color="black", alpha=0.7, label=f"tau_hat = {tau_hat:.4f}")
    if np.isfinite(ci_lo) and np.isfinite(ci_hi):
        ax.axvspan(ci_lo, ci_hi, color="grey", alpha=0.15, label="95% CI (robust)")
    ax.set_xlabel("Candidate threshold gamma (FIAR_median)")
    ax.set_ylabel("Likelihood-ratio sequence")
    ax.set_title(f"Hansen (2000) threshold LR sequence -- {outcome}")
    ax.legend(fontsize=8, loc="upper center")
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(fig_dir, f"threshold_lr_{outcome}.{ext}"))
    plt.close(fig)


# =============================================================
# MAIN
# =============================================================

def run_threshold_analysis_for_definition(
    fiar_definition: str, df: pd.DataFrame, proc_dir: str, fig_dir: str,
) -> dict:
    """
    Steps D-F + the "SQ2/H3 SUMMARY" block, for ONE FIAR_DEFINITIONS entry
    ("CBO": FIAR_median = median_premium/income; "Choi": FIAR_Choi =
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

    estimates_rows: List[dict] = []
    lr_sequences: dict = {}

    def _arrays(sub: pd.DataFrame, outcome_col: str):
        y = sub[outcome_col].to_numpy(dtype=float)
        q = sub[q_col].to_numpy(dtype=float)
        X = sub[CONTROL_COLS].to_numpy(dtype=float)
        w = sub["weight"].to_numpy(dtype=float)
        c = sub["cluster"].to_numpy()
        return y, q, X, w, c

    def _add(row: dict, key: Optional[str] = None) -> dict:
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
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}\nStep D -- CER (primary outcome), FIAR definition={fiar_definition} "
          f"(q={q_col}, premium={premium_col})\n{'=' * 70}")
    log_d: AttritionLog = []
    df_cer = drop_incomplete(df.copy(), ["CER", q_col] + CONTROL_COLS, "D", log_d)

    resolved_scopes = _expand_report_scopes(df_cer)
    print(f"\n  CER, per-scope tau estimates (REPORT_SCOPES={REPORT_SCOPES}, "
          f"resolved to {len(resolved_scopes)} scopes):")
    scope_rows: dict = {}
    for scope in resolved_scopes:
        label = _scope_label(scope)
        sub = df_cer[_scope_mask(df_cer, scope)]
        if len(sub) < 50:
            print(f"    scope={label}: n={len(sub)} too small -- skipped.")
            continue
        y, q, X, w, c = _arrays(sub, "CER")
        row = run_hansen_analysis(y, q, X, w, c, "CER", "full", WEIGHTING, spec=SPEC_DEFAULT)
        row["scope"] = label
        _add(row, key=f"CER_{label}")
        scope_rows[label] = row
        print(f"    scope={label:<10} n={len(sub):>6,}  tau_hat={row['tau_hat']:.4f}  "
              f"CI(robust)=[{row['ci_lo_robust']:.4f},{row['ci_hi_robust']:.4f}]  "
              f"beta_diff={row['beta_diff']:+.4f} p_one_sided={row['p_one_sided']:.4f}  "
              f"supF={row['supF']:.2f} p_homosk={row['p_homosk']:.4f}  "
              f"supLM={row['supLM']:.2f} p_robust_cluster={row['p_robust_cluster']:.4f}")

    primary_label = _scope_label(PRIMARY_SCOPE)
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

    def _run_primary(*args, **kwargs) -> dict:
        row = run_hansen_analysis(*args, **kwargs)
        row["scope"] = primary_label
        return row

    y, q, X, w, c = _arrays(df_primary, "CER")

    # "common_intercept" is the brief's named alternative; "fully_switching"
    # is Hansen's OWN published specification (growth.R: every coefficient,
    # including all controls, switches between regimes) -- both reported
    # for comparison against the switching_intercept default, on the
    # PRIMARY_SCOPE sample only.
    for alt_spec in ("common_intercept", "fully_switching"):
        if alt_spec == SPEC_DEFAULT:
            continue
        print(f"\n  CER, scope={primary_label}, spec={alt_spec} (report-both):")
        _add(_run_primary(y, q, X, w, c, "CER", "full", WEIGHTING, spec=alt_spec), key=f"CER_{primary_label}_{alt_spec}")

    print(f"\n  CER, scope={primary_label}, re-geocoding-safeguarded sample (Section 3.5):")
    df_cer_safe = df_primary[~df_primary["regeocode_flag"]]
    y2, q2, X2, w2, c2 = _arrays(df_cer_safe, "CER")
    _add(_run_primary(y2, q2, X2, w2, c2, "CER", "regeocode_safeguard", WEIGHTING, spec=SPEC_DEFAULT))

    print(f"\n  CER, scope={primary_label}, weighting='none' (OLS robustness):")
    _add(_run_primary(y, q, X, w, c, "CER", "full", "none", spec=SPEC_DEFAULT))

    print(f"\n  CER, scope={primary_label}, excluding above-median pre-FIRM tracts (robustness):")
    median_prefirm = df_primary["prefirm_share"].median()
    sub = df_primary[df_primary["prefirm_share"] <= median_prefirm]
    y3, q3, X3, w3, c3 = _arrays(sub, "CER")
    _add(_run_primary(y3, q3, X3, w3, c3, "CER", "excl_high_prefirm", WEIGHTING, spec=SPEC_DEFAULT))

    # ------------------------------------------------------------------
    # Step D (cont'd): CDI/DII -- imposed CER tau_hat (confirmatory) and
    # each outcome's own tau_hat (consistency check)
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}\nStep D (cont'd) -- CDI/DII, imposed vs. own tau (scope={primary_label})\n{'=' * 70}")
    log_e: AttritionLog = []
    df_intensive = df[df["intensive_margin_sample"]].copy()
    df_intensive = df_intensive[_scope_mask(df_intensive, PRIMARY_SCOPE)]

    cdi_imposed = cdi_own = dii_imposed = dii_own = None
    for outcome_col, label in [("CDI", "CDI"), ("DII", "DII"), ("CDI_ratio", "CDI_ratio")]:
        sub = drop_incomplete(df_intensive.copy(), [outcome_col, q_col] + CONTROL_COLS, "E", log_e)
        y, q, X, w, c = _arrays(sub, outcome_col)
        print(f"\n  {label}, imposed tau_hat_CER={tau_hat_cer:.4f}:")
        row_imposed = _add(_run_primary(y, q, X, w, c, label, "imposed_tau_CER", WEIGHTING,
                                         spec=SPEC_DEFAULT, fixed_gamma=tau_hat_cer))
        print(f"    beta_diff={row_imposed['beta_diff']:+.4f}  p_one_sided={row_imposed['p_one_sided']:.4f}")
        row_own = None
        if label != "CDI_ratio":
            print(f"  {label}, own tau_hat (consistency check):")
            row_own = _add(_run_primary(y, q, X, w, c, label, "own_tau", WEIGHTING, spec=SPEC_DEFAULT),
                            key=f"{label}_{primary_label}")
            print(f"    tau_hat={row_own['tau_hat']:.4f}  CI(robust)=[{row_own['ci_lo_robust']:.4f},{row_own['ci_hi_robust']:.4f}]")
        if label == "CDI":
            cdi_imposed, cdi_own = row_imposed, row_own
        elif label == "DII":
            dii_imposed, dii_own = row_imposed, row_own

    # ------------------------------------------------------------------
    # Holm correction across the 3 one-sided H3 tests (fixed ex ante:
    # CER primary, CDI/DII confirmatory at the imposed CER threshold)
    # ------------------------------------------------------------------
    pvals = {"CER": row_cer_full["p_one_sided"], "CDI": cdi_imposed["p_one_sided"], "DII": dii_imposed["p_one_sided"]}
    holm = holm_correction(pvals) if MULTIPLE_TESTING == "holm" else pvals
    for r in estimates_rows:
        is_h3_test = (r["outcome"] == "CER" and r["sample"] == "full" and r["spec"] == SPEC_DEFAULT
                      and r.get("scope") == primary_label) or \
                     (r["outcome"] in ("CDI", "DII") and r["sample"] == "imposed_tau_CER")
        r["holm_p_one_sided"] = holm.get(r["outcome"], float("nan")) if is_h3_test else float("nan")

    print(f"\nCollected {len(estimates_rows):,} estimate rows for fiar_definition={fiar_definition} "
          f"(written to {THRESHOLD_ESTIMATES_FILENAME} by main(), combined across all FIAR_DEFINITIONS).")

    for key, df_lr in lr_sequences.items():
        df_lr.to_csv(os.path.join(proc_dir, THRESHOLD_LR_SEQ_FILENAME_TMPL.format(outcome=key)), index=False)
    print(f"Saved {len(lr_sequences)} LR-sequence CSVs.")

    figure_keys = [
        ("CER", row_cer_full, _tag(f"CER_{primary_label}")),
        ("CDI", cdi_own, _tag(f"CDI_{primary_label}")),
        ("DII", dii_own, _tag(f"DII_{primary_label}")),
    ]
    for outcome_name, t_row, key in figure_keys:
        if t_row is None or key not in lr_sequences:
            continue
        df_lr = lr_sequences[key]
        make_lr_figure(df_lr["gamma"].to_numpy(), df_lr["LR_robust"].to_numpy(), df_lr["LR_homosk"].to_numpy(),
                        t_row["tau_hat"], t_row["ci_lo_robust"], t_row["ci_hi_robust"], key, fig_dir)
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

    # ------------------------------------------------------------------
    # Step F: robustness / extensions (Section 6 of the brief)
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}\nStep F -- robustness / extensions\n{'=' * 70}")

    print("\n  Extension 2 -- external percentile comparison (descriptive only):")
    df_ext = external_threshold_comparison(tau_hat_cer, proc_dir, fiar_definition)
    if df_ext is not None:
        df_ext["fiar_definition"] = fiar_definition
        print(df_ext.to_string(index=False))

    print(f"\n  Extension 4 -- income-tercile interaction (CER, scope={primary_label}, fixed tau_hat_CER):")
    y, q, X, w, c = _arrays(df_primary, "CER")
    df_tercile, _ = income_tercile_interaction(
        y, q, X, w, c, df_primary["median_hh_income"].to_numpy(dtype=float), tau_hat_cer,
    )
    df_tercile["fiar_definition"] = fiar_definition
    print(df_tercile.to_string(index=False))

    print("\n  Extension 5 -- 2022 placebo: DEFERRED. data/raw has no acs_*_2022.parquet "
          "(only 2023/2024 vintages) -- no 2022 income denominator is available. Not run; "
          "re-run this script after the 2022 ACS vintage is added to data/raw if the placebo is needed.")
    print("  Extension 6 -- weighting robustness: see weighting='none' rows in threshold_estimates.csv.")
    print("  Extension 1 -- pre-FIRM exclusion: see sample='excl_high_prefirm' row in threshold_estimates.csv.")
    print("  Extension 3 -- per-scope tau (FL/AZ/combined/national): see the 'scope' column in "
          "threshold_estimates.csv -- governed by REPORT_SCOPES, configurable at the top of this script.")

    # ------------------------------------------------------------------
    # SQ2 / H3 SUMMARY (this FIAR definition)
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}\nSQ2 / H3 SUMMARY -- fiar_definition={fiar_definition} (q={q_col})\n{'=' * 70}")
    print(f"\n1. Threshold estimate by scope (CER, spec={SPEC_DEFAULT}; REPORT_SCOPES={REPORT_SCOPES}):")
    for label, row in scope_rows.items():
        marker = " <- PRIMARY_SCOPE" if label == primary_label else ""
        print(f"     scope={label:<10} tau_hat={row['tau_hat']:.4f} ({100 * row['tau_hat']:.2f}%)  "
              f"CI(robust)=[{row['ci_lo_robust']:.4f},{row['ci_hi_robust']:.4f}]  "
              f"CI(homosk)=[{row['ci_lo_homosk']:.4f},{row['ci_hi_homosk']:.4f}]{marker}")
    print(f"\n   PRIMARY_SCOPE ({primary_label}) existence test (Hansen 1996): "
          f"supF (homoskedastic) = {row_cer_full['supF']:.2f}, p={row_cer_full['p_homosk']:.4f}")
    print(f"                                              supLM (cluster-robust) = {row_cer_full['supLM']:.2f}, "
          f"p(cluster)={row_cer_full['p_robust_cluster']:.4f}  p(iid)={row_cer_full['p_robust_iid']:.4f}")

    print(f"\n2. H3 slope-shift test (beta2 > beta1), Holm-adjusted across CER/CDI/DII (fixed ex ante, scope={primary_label}):")
    for label, row in [("CER", row_cer_full), ("CDI", cdi_imposed), ("DII", dii_imposed)]:
        verdict = "REJECT H0 (consistent with H3)" if row["holm_p_one_sided"] < 0.05 else "fail to reject"
        print(f"     {label:<5} beta_diff={row['beta_diff']:+.4f}  raw p={row['p_one_sided']:.4f}  "
              f"Holm p={row['holm_p_one_sided']:.4f}  -> {verdict}")

    print(f"\n3. Threshold consistency across outcomes (own tau_hat, consistency check):")
    for label, row in [("CER", row_cer_full), ("CDI", cdi_own), ("DII", dii_own)]:
        if row is None:
            continue
        print(f"     {label:<5} own tau_hat={row['tau_hat']:.4f}  "
              f"CI(robust)=[{row['ci_lo_robust']:.4f},{row['ci_hi_robust']:.4f}]")

    print(f"\n4. HBS(tau_hat_CER) -- household burden share at the estimated threshold:")
    print(f"     Overall: {df_hbs['HBS'].mean():.4f}   Low: {df_hbs['HBS_low'].mean():.4f}   "
          f"Mid: {df_hbs['HBS_mid'].mean():.4f}   High: {df_hbs['HBS_high'].mean():.4f}")

    return {
        "estimates_rows": estimates_rows, "lr_sequences": lr_sequences,
        "df_hbs": df_hbs, "df_tercile": df_tercile, "df_ext": df_ext,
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
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(base_dir, PROCESSED_DATA_DIR)
    fig_dir  = os.path.join(base_dir, OUTPUT_FIGURES_DIR)
    os.makedirs(proc_dir, exist_ok=True)
    os.makedirs(fig_dir, exist_ok=True)
    nfip_path = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME)

    print("Script started.")
    _validate_scopes()
    print(f"ANALYSIS_STATES={ANALYSIS_STATES!r}  REPORT_SCOPES={REPORT_SCOPES!r}  PRIMARY_SCOPE={PRIMARY_SCOPE!r}")
    print(f"FIAR_DEFINITIONS={FIAR_DEFINITIONS!r}")

    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")

    print(f"\n{'=' * 70}\nStep A -- base panel ({ANALYSIS_STATES}, baseline year {BASELINE_YEAR})\n{'=' * 70}")
    df_base, _ = build_base_panel(proc_dir)

    print(f"\n{'=' * 70}\nStep B -- outcomes (CER/CDI/DII)\n{'=' * 70}")
    df, _ = assemble_outcomes(df_base, con, nfip_path)

    print(f"\n{'=' * 70}\nStep C -- controls\n{'=' * 70}")
    df = build_controls(df, proc_dir)
    con.close()

    df["weight"]  = df["n_policies"].astype(float)
    df["cluster"] = df["county5"]

    all_estimates_rows: List[dict] = []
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
