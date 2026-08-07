"""
10_SQ2_threshold.PY — SQ2 / H3: national FIAR burden-threshold estimation
==========================================================================
Scope: NATIONAL. For EACH coverage outcome (CER / CDI / DII)
independently, main() estimates whether an empirically identifiable FIAR threshold
exists, where it sits, whether the FIAR->outcome SLOPE changes across it, and
whether the outcome LEVEL jumps at it -- the questions of hypothesis H3. This
docstring describes exactly what main() runs; every robustness re-run and the SQ3
FL/AZ/IL re-run are DEFERRED to the sibling scripts named at the bottom.

INPUT:  data/processed/fiar_tract_B19013_{YEAR}.parquet      (09_SQ1_national.py — FIAR calc)
        data/processed/nfip_sfh_analysis.parquet      (03_nfip_filters_applied.py)
        data/processed/acs_analysis_{BASELINE_YEAR}.parquet (06_acs_filters_applied.py)
OUTPUT: output/tables/sq2/threshold_h3_summary.csv    (one thesis-ready row per
            outcome: existence p raw + Holm, tau_hat + 95% county-block CI,
            below/above slopes + ONE-SIDED Delta-beta test/CI (plus its
            exploratory downward mirror), level jump + two-sided test/CI, shape,
            H3 verdict, weak-id + bootstrap diagnostics; plus human-readable
            %/pp companion columns)
        data/processed/threshold_h3_panel_{CER,CDI,DII}.parquet  (per-tract FIAR /
            outcome / fitted + regime coefficients -- feeds 13_figures.py)
        data/processed/threshold_h3_bootstrap_{CER,CDI,DII}.parquet  (per-draw
            tau / beta_diff / level_jump distribution -- feeds 13_figures.py)
        data/processed/threshold_h3_lr_profile_{CER,CDI,DII}.parquet  (Hansen's
            concentrated objective over the trimmed grid: SSE(gamma), LR_n and
            the het-robust LR*_n, with tau_hat / the LR and cluster intervals /
            c=7.35 carried alongside -- READOUT ONLY, selects nothing and enters
            no verdict; feeds 13_figures.py's LR-profile figure)
        output/tables/sq2/threshold_h3_hbs.csv        (per-tract
            HBS(tau_hat) at CER's threshold on CER's estimation sample, with the
            income-tercile label -- a translation of the estimate, not an
            estimate; feeds 13_figures.py's burden-share figure)
        output/tables/sq2/threshold_h3_manifest.json   (reproducibility manifest)
    Smoke mode (--mode smoke) writes the same names under data/processed/smoke/
    and flags them NOT valid for inference; final mode (--mode final) writes the
    canonical outputs. Run: `python src/10_SQ2_threshold.py --mode final`.

HYPOTHESIS H3 (evaluated, NOT assumed): Above the empirically estimated burden
threshold tau*, the slope of the FIAR -> coverage-outcome relationship shifts
UPWARD -- most clearly in market exit (CER), confirmatorily in coverage reduction
(CDI) and deductible increase (DII) -- consistent with a binding affordability
constraint. 

THEORY -- the two-regime model. Everything in this file is one equation.
Tracts below the threshold tau follow one line, tracts above it follow another:

    y_i = alpha1 + beta1*q_i + e_i     for q_i <= tau   (low regime)
    y_i = alpha2 + beta2*q_i + e_i     for q_i >  tau   (high regime)

q = FIAR is both the burden measure and the variable the split is searched
over; y is the coverage outcome. H3 is a claim about the two differences this
creates -- the SLOPE change Delta-beta = beta2 - beta1, and the LEVEL JUMP
delta = (alpha2 - alpha1) + Delta-beta*tau at the threshold. tau is ESTIMATED,
not assumed, and each outcome gets its own.

BIVARIATE, AND FULLY SWITCHING. The primary model carries NO control
variables: outcome on FIAR alone. That makes the specification question moot --
with nothing but the intercept and the FIAR slope in the design, "which
coefficients switch" has only one answer, and it is Hansen's own (thr_est.R /
growth.R): all of them. This file therefore implements exactly ONE
specification, MODEL_SPECIFICATION = "fully_switching", and carries no spec
parameter to choose between.

Weighting is policy-weighted WLS, clustering is county.

For each outcome, in order (run_h3_analysis -> estimate_outcome_h3). These four
are named, not numbered: the LETTERS A-E below label main()'s pipeline stages.
  EXISTENCE  -- does a threshold exist at all? Three steps:
          1. Hansen (1996) existence test, heteroskedasticity- AND cluster-robust
             (the sup-LM score statistic of his thr_het.R), maximised over 
             a trimmed grid ({0.15,0.85} and 300 candidate values).
          2. Its p-value from a county-block wild bootstrap. There is no table to
             read it from: tau does not appear in the model under H0, so the
             statistic has no standard null distribution and the bootstrap has to
             supply one. Plus-one convention, (1 + #{draw >= observed}) / (1 + B).
          3. Holm across CER/CDI/DII (Family 1) -- over ALL outcomes that
             estimated, and significance is read AFTER the correction, never
             before it.
          H0 is no threshold, i.e. alpha1=alpha2 AND beta1=beta2, so this is ONE
          JOINT test of the intercept shift and the FIAR-slope shift, not two.

          THREE existence p-values are computed and only the first decides
          anything. The other two are held alongside it as reference points, and
          the columns are named so that they cannot be mistaken for the verdict:
            p_robust_cluster  sup-LM, cluster-robust | Rademacher PER COUNTY
                              -> PRIMARY, the only one that reaches a verdict
            p_robust_iid      sup-LM, cluster-robust | Gaussian PER TRACT
                              -> the SAME statistic, resampled as if tracts were
                                 independent. The statistic is held fixed on
                                 purpose, so the gap to the primary measures one
                                 thing: what ignoring county dependence in the
                                 RESAMPLING costs.
            p_homosk          sup-F, homoskedastic   | iid N(0,1) pseudo-data
                              -> Hansen's published thr_test.R version, which
                                 assumes away both heteroskedasticity and
                                 clustering. Reference only.
  LOCATION   -- tau_hat = argmin SSE(gamma) on the policy-weighted trimmed grid,
          with a 95% PERCENTILE interval from the county-block bootstrap that
          re-searches tau in every draw -- the SAME draws LEVEL JUMP and SLOPE
          are read off. An interval rather than a test, so no Holm family.
  LEVEL JUMP -- delta = (alpha2-alpha1) + (beta2-beta1)*tau at the threshold.
          The POINT estimate is taken at tau_hat; the interval and the two-sided
          test come from the county bootstrap, each draw evaluating delta at its
          OWN tau_b. Holm within its OWN family (Family 3), spanning the
          outcomes that passed Family 1. This test stays TWO-SIDED: H3 makes no
          directional claim about the level, only about the slope.
  SLOPE      -- ONE-SIDED, DIRECTIONAL test of Delta-beta = beta_above-beta_below
          on those same county-bootstrap draws:
              H0: Delta-beta <= 0   vs   H1: Delta-beta > 0
          (SLOPE_HYPOTHESIS). This is H3's own claim -- that the FIAR->outcome
          response STEEPENS above the burden threshold -- so the null is an
          INEQUALITY and only a steepening can reject it. A downward shift
          therefore cannot be "supported" here, it can only fail to reject.
          Holm within its OWN family (Family 2), spanning the outcomes that
          passed Family 1.
          Family 2E, the EXPLORATORY mirror (H0: Delta-beta >= 0), runs the same
          machinery on the same draws over the same membership and is corrected
          in a SEPARATE Holm family. Its only job is to let a clearly downward
          shift be REPORTED as contradicting H3 instead of disappearing into
          "not supported"; it never contributes support, and every place that
          prints it says so. Pooling it with Family 2 would double-count the same
          Delta-beta and quietly rebuild the two-sided test this design replaced.
          Nothing is lost by storing the two one-sided p-values: the two-sided p
          is exactly min(1, 2*min(p_increase, p_decrease)).
  The county bootstrap RE-SEARCHES tau in every draw, so threshold-estimation
  uncertainty propagates into LEVEL JUMP and SLOPE (slope_inference()'s
  conditional "as-if tau known" cluster-normal test and its delta-method level-
  jump SE are kept only as documented technical values). LEVEL JUMP and SLOPE
  decompose EXISTENCE's joint null -- neither is a second slope test -- and are
  each CO-PRIMARY PAIRS: the plus-one percentile p AND the null-recentred p are
  both Holm-corrected over the family,
  and "supported" requires BOTH to reject at H3_ALPHA, with disagreement flagged
  (docs/10_bootstrap_p_calibration.md). Families 1/2/2E/3 are SEPARATE and never
  pooled. Each slope DIRECTION is licensed by its own test rather than by reading
  the sign of a two-sided rejection (classify_slope_shape); the verdict is one of
  SEVEN fixed categories (assign_h3_verdict), with weak-identification and
  bootstrap-multimodality diagnostics.


METHOD (Hansen, B.E. (2000), "Sample Splitting and Threshold Estimation",
Econometrica 68(3), 575-603, and Hansen (1996) for the existence test). Estimation
is by concentration (Section 2): for each candidate gamma on a trimmed grid, fit
the two-regime WLS and record SSE; tau_hat = argmin SSE(gamma). EXISTENCE is
decided by a CLUSTER-ROBUST SUP-LM statistic with a county-block wild bootstrap
(existence_test()'s p_robust_cluster -- the only existence p that reaches a
verdict); his homoskedastic sup-F and his own per-observation wild bootstrap are
computed alongside as p_homosk / p_robust_iid and decide nothing. The LOCATION CI
and the level/slope tests come from a COUNTY-BLOCK bootstrap; slope_inference()'s
as-if-gamma-known cluster-normal test (Lemma A.12) is retained only as a
documented conditional value. Hansen's own LR-inversion CI and its eta_hat^2
scaling ARE computed once per outcome and written to
threshold_h3_lr_profile_*.parquet, but they select nothing and enter no verdict:
his c=7.35 is derived under independence, which this data violates.

DEVIATIONS FROM HANSEN'S DISTRIBUTED CODE (the R source is in hansen/). Two
systematic departures run through everything: POLICY-WEIGHTED WLS (he is using
unweighted OLS) and CLUSTER-ROBUST inference for the county-level spatial
correlation his cross-country application does not have. Function by function:

  _design_matrix          thr_est.R L146-157, growth.R L72 -- his fully-switching
                          design, the only one implemented here. Written as ONE
                          stacked design rather than his two row-subsets, and it
                          accepts an X of zero width (the primary bivariate model).
  _regime_difference      thr_est.R L185 -- the same x'(beta1-beta2), obtained by
                          evaluating the stacked coefficient vector at gamma=+-inf
                          rather than by subtracting his two per-regime vectors.
  fit_regime_wls          thr_est.R L146-176 -- ONE stacked regime design by WLS,
                          not two separate unweighted per-regime OLS fits.
  fit_null_model          thr_est.R L102-106 -- his global no-threshold fit, WLS.
  build_threshold_grid    thr_test.R L88, thr_het.R L110 -- three departures:
                          (1) trim on the POLICY-WEIGHTED q distribution, not his
                          unweighted observation count; (2) the trimmed grid is
                          used for ESTIMATION too (his thr_est.R does not trim,
                          but his Assumption 1.8 wants the restriction); (3) the
                          grid is capped at GRID_MAX_POINTS weighted quantiles --
                          an approximation he never makes, since he searches every
                          unique q.
  _prepare_incremental_concentration, _incremental_sse_sequence
                          thr_est.R L122-139, thr_test.R L104-118 -- his single
                          q-sorted pass, split so the y-independent pieces are
                          computed once and reused by every bootstrap replicate.
                          Written through FWL in terms of a switching subset U,
                          which here is the whole null design -- so it is his
                          one-term formula, spelled out.
  _cumulative_low_regime_sums
                          thr_het.R L176-191 (quick=2) -- his accumulation pass,
                          generalised to a switching subset U and to genuine
                          multi-observation clusters.
  _sup_lm_cluster         thr_het.R L138 -- his per-observation HC0 sandwich meat
                          generalised to CLUSTERS. The true cross term
                          sum_g v_g(gamma)*u_g' replaces his VV(gamma), which is
                          exact only when each unit lies entirely on one side of
                          gamma (true per observation, false for a county that
                          straddles it).
  existence_test          thr_test.R L122-128 (supF, as published), thr_het.R
                          L138-201 -- the supLM PRIMARY bootstrap is swapped from
                          his per-observation Gaussian wild draw (kept as
                          p_robust_iid) to a per-county Rademacher multiplier.
                          Both are his quick=2 fixed-regressor scheme.
  estimate_eta_hat_sq     thr_est.R L185-207 -- his nonpar=1 quadratic (nonpar=2
                          kernel as fallback), applied in sqrt(w)-scaled space so
                          it lands on the WLS SSE scale.
  _plus_one_bootstrap_p   thr_test.R L196, thr_het.R L227 -- (1+count)/(1+n)
                          instead of his mean(boot>=obs), which can return 0,
                          and generalised with a `side` argument so the same
                          estimator serves the two-sided LEVEL JUMP test and the
                          one-sided SLOPE test.

IMPLEMENTED AS PUBLISHED, no deviation: estimate_threshold (thr_est.R L141-143),
lr_sequence_and_ci (thr_est.R L183, L209, L211-221).

NO HANSEN ANALOGUE -- own additions: holm_correction,
SLOPE_HYPOTHESIS / SLOPE_HYPOTHESIS_MIRROR (the directional Family 2 / 2E nulls),
cluster_robust_vcov, slope_inference, compute_hbs, hbs_by_income_tercile,
_centered_bootstrap_p,
bootstrap_threshold_and_slope, classify_slope_shape, describe_slope_pattern,
compute_weak_id_flags, assign_h3_verdict.

Every statistical function carries a one-line "# PROVENANCE:" comment naming its
Hansen source and pointing back to this table.

WHAT main() RUNS, in order:
  build_base_panel()   -- fiar_tract_{BASELINE_YEAR} tracts (national); supplies
        the threshold variable q = FIAR_median and the regression weight
        w = n_policies. Attrition logged; the both-years intersection is reported
        as a diagnostic only (not a filter).
  assemble_outcomes()  -- CER (extensive margin; a full-exit tract with zero
        later-year policies gets CER=1 and is KEPT), CDI/DII (intensive margin,
        conditional on survival) built straight from nfip_sfh_analysis.parquet on
        07's raw censusTract keys (not 10_SQ2_indicators's area allocation, which would desync the
        outcome denominators from the FIAR weight). flag_regeocoding_risk() marks
        CER swings a county absorbs internally.
  build_controls()     -- homeownership + poverty from acs_analysis_{BASELINE_
        YEAR}; SFHA + pre-FIRM shares from assemble_outcomes()'s NFIP aggregate.
        The PRIMARY model uses none of them: they are attached to the panel for
        the diagnostics and for 10b's with-controls variants, and they filter
        nothing here.
  run_h3_analysis() -> estimate_outcome_h3() per outcome: the four named tests
        above, Families 1/2/3 (Holm), shape + verdict, weak-id/bootstrap
        diagnostics. Writes the per-outcome panel and bootstrap parquets.
  build_h3_summary() writes threshold_h3_summary.csv; print_h3_summary() prints
        the report; write_run_manifest() writes the manifest.

WHERE THE BRIEF'S STEPS LANDED. The brief letters its own sections, and those
letters are used NOWHERE ELSE in this file -- the code is organised by the four
test names above and by what each section does. This table is the whole bridge
between the two, so a "Step D" in the written work can still be found here:
  brief Step D (Sections 4.4-4.5)  -> HANSEN CORE      (the estimator)
  brief Step E (Section 3.3)       -> HBS(tau*)        (household translation)
  brief Step F (Section 6)         -> nothing here -- every extension it lists
                                      is deferred to 10b_SQ2_robustness.py
Steps A-C of the brief coincide with the first three functions above and need no
row. NOTE 07_acs_nfip_match.py letters ITS pipeline too, and references to that
scheme always name the file (e.g. "07_acs_nfip_match.py Step D").

DEFERRED to sibling scripts (NOT run here):
  10b_SQ2_robustness.py -- every robustness re-run: Choi FIAR, the WITH-CONTROLS
      variants (the conditioning question this file does not answer),
      CER-imposed-tau, unweighted OLS, pre-FIRM and building-only variants, the
      HBS translation, the income-tercile interaction, the external-percentile
      comparison, and the H2 year-change test. The unreached copies of the last
      three that this file still carried were DELETED on 2026-08-07 -- 10b is
      the only implementation (docs/10_dead_code_report.md).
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
from config import (PROCESSED_DATA_DIR, IN_FORCE_MODE,
                    MIN_POLICIES_PER_TRACT)

import numpy as np
import pandas as pd
import duckdb
from scipy import stats
import core_io
import core_stats
from core_stats import B19001_MIDPOINTS, B19001_COLS
from sq2_core import aggregate_outcome_year

ANALYSIS_NAME: str = ("SQ2 primary H3 — Hansen threshold in the FIAR burden "
                      "distribution, own thresholds for CER / CDI / DII")

LOG_PATH: str = os.path.join("output", "logs", "sq2_threshold.log")

# Set from the CLI in __main__; read by main().
ALLOW_DIRTY: bool = False
FORCE_STALE: bool = False

# =============================================================
# CONSTANTS
# =============================================================
ANALYSIS_STATES: Union[str, List[str]] = "ALL"   # "ALL", or a list of 2-letter state codes
BASELINE_YEAR: int = 2023
OUTCOME_YEARS: Tuple[int, int] = (2023, 2024) # (earlier, later) for the change-based outcomes
TRIM_FRACTION: float = 0.15                   # trim 15% from each tail (Hansen Assumption 1.8)
MIN_REGIME_FRAC: float = 0.10                 # every candidate split must leave >= this weighted share/regime
GRID_MAX_POINTS: int = 300                    # quantile grid cap if more unique FIAR values than this
WEIGHTING: str = "policy"                     # "policy" = primary
RANDOM_SEED: int = 42                         # reuse the pipeline-wide seed
INCOME_TERCILES_NATIONAL: bool = True         # take the national income terciles used by the other files
MODEL_SPECIFICATION: str = "fully_switching"  # Hansen's own spec, the only one implemented; recorded in every output
LR_CONF_LEVEL: float = 0.95                   # Hansen (2000) confidence level for the LR region
LR_CRITICAL_VALUE: float = -2.0 * math.log(1.0 - math.sqrt(LR_CONF_LEVEL)) #At conf=0.95 this is 7.3522767, i.e. his Table I value 7.35.
REGEOCODE_CER_THRESHOLD: float = 0.80         # |CER| at/above this is "near 1" (S3.5 safeguard)
REGEOCODE_OFFSET_RATIO: float = 0.50          # county net change below this fraction of the tract's own swing -> flagged

# CDI/DII intensive-margin floor: minimum in-force policies a tract must carry
# in BOTH years to enter the CDI/DII estimation sample. Not a new knob -- it is
# config.MIN_POLICIES_PER_TRACT, the same floor 10_SQ2_indicators.py applies to
# its own CDI/DII panel (PANEL_CDIDII = "both"). CER is EXEMPT and stays on the
# baseline year. Preregistration entry 2 (docs/preregistration_sq2.md §2);
# applied in apply_outcome_base_filters(), which carries the reasoning.
MIN_POLICIES_BOTH_YEARS: int = MIN_POLICIES_PER_TRACT


# B19001 income-bracket midpoints (USD) and their column order are imported from
# core_stats at the top of this file -- ONE copy for the repo. 
HBS_LOW_COLS:  List[str] = [c for c, m in B19001_MIDPOINTS.items() if m < 35_000]
HBS_MID_COLS:  List[str] = [c for c, m in B19001_MIDPOINTS.items() if 35_000 <= m < 100_000]
HBS_HIGH_COLS: List[str] = [c for c, m in B19001_MIDPOINTS.items() if m >= 100_000]
CONTROL_COLS: List[str] = ["homeownership_rate", "poverty_rate", "sfha_share", "prefirm_share"]

#   "CBO"  -> FIAR_median = median_premium / median_hh_income (CBO 2017
#             analog; this project's main indicator, the default below).
#   "Choi" -> FIAR_mean   = mean_premium   / median_hh_income (Choi et al.
#             2024 analog).
FIAR_DEFINITION_COLS: dict[str, Tuple[str, str]] = {
    "CBO":  ("FIAR_median", "median_premium"),
    "Choi": ("FIAR_mean",   "mean_premium"),
}

# Filenames (relative to PROCESSED_DATA_DIR unless noted)
FIAR_TRACT_FILENAME_TMPL = "fiar_tract_B19013_{year}.parquet"
NFIP_ANALYSIS_FILENAME = "nfip_sfh_analysis.parquet"
ACS_ANALYSIS_FILENAME_TMPL = "acs_analysis_{year}.parquet"

AttritionLog = List[Tuple[str, str, int, int]]


# =============================================================
# HELPERS 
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
    # PROVENANCE: no Hansen analogue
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
# HANSEN CORE — the (2000)/(1996) concentration estimator
# -------------------------------------------------------------
# The brief's "Step D" (its Sections 4.4-4.5); see the crosswalk in the module
# docstring. Deliberately not lettered here: the letter once collided with
# main()'s own stage D, which is run_h3_analysis().
#
# Three of the FOUR NAMED TESTS are implemented here (the fourth, LEVEL JUMP,
# and the primary SLOPE test share one bootstrap and live under H3 ANALYTICAL
# CORE below, beside the verdict logic they feed):
#   LOCATION   estimate_threshold             (an interval, so no Holm family;
#              the 95% interval itself comes from bootstrap_threshold_and_slope
#              below, NOT from here). estimate_eta_hat_sq + lr_sequence_and_ci
#              also live here, but are READOUT ONLY -- see the header.
#   SLOPE      slope_inference               (Family 2 -- CONDITIONAL variant
#              only, kept as a documented technical value; the primary
#              ONE-SIDED test is bootstrap_threshold_and_slope below)
#   EXISTENCE  _cumulative_low_regime_sums, _sup_lm_cluster, existence_test
#                                            (Family 1)
#
# Sub-banners below mark which functions serve which test.
# =============================================================

class ThresholdSampleTooThin(ValueError):
    """
    Raised when a subsample cannot support the model on the requested grid
    (in practice: the trimmed grid comes out empty). This is a REPORTABLE data
    limitation, distinct from a genuine coding error that also happens to raise
    ValueError -- the per-scope loops catch only this type, so a real bug
    propagates instead of masquerading as "scope too thin".
    A singular regime WLS surfaces as np.linalg.LinAlgError and is caught
    alongside it at those same call sites.
    """


def _null_design(q: np.ndarray, X: np.ndarray) -> np.ndarray:
    """
    Design matrix of the NO-THRESHOLD model y = alpha + beta*q + X'g + e:
    the columns [1, q, X], or [1, q] when no controls are passed. The
    threshold variable q is itself a regressor here -- Hansen's convention,
    and this project's throughout (see the header's deviation table).
    """
    ones = np.ones_like(q)
    return np.column_stack([ones, q, X]) if X.size else np.column_stack([ones, q])


def _design_matrix(q: np.ndarray, X: np.ndarray, gamma: float) -> Tuple[np.ndarray, List[str]]:
    """
    Build the regime-switching design matrix at threshold *gamma*, plus the
    matching coefficient names.

    FULLY SWITCHING -- Hansen's own specification, and the only one this
    project implements: EVERY coefficient differs across the regimes. The
    columns are [d1, d2, d1*q, d2*q] followed by [d1*X, d2*X], which is
    algebraically his two independent per-regime fits written as one stacked
    design (see the header's THEORY section).

    X may have zero columns, and in the primary analysis it does: the thesis
    model is bivariate (outcome on FIAR alone), so the design reduces to the
    four switching columns. Controls enter only in the robustness variants of
    10b_SQ2_robustness.py and in the Hansen replication, which passes his
    three growth regressors through this same function.
    """
    # PROVENANCE: Hansen thr_est.R L146-157, growth.R L72 — generalised to WLS; see the header's deviation table.
    # Two complementary indicators computed directly (not d2=1-d1) -- q is
    # always finite here (validated upstream by drop_incomplete()), so
    # <=/> exactly partition every row; this also sidesteps a numpy-stub
    # typing gap pyright has for "float - ndarray" (vs. the well-typed
    # "ndarray <comparison>", used for both indicators here).
    d1 = (q <= gamma).astype(float)
    d2 = (q > gamma).astype(float)
    x_names = (CONTROL_COLS if X.size and X.shape[1] == len(CONTROL_COLS)
               else [f"x{i}" for i in range(X.shape[1])])
    Zmat = np.column_stack([d1, d2, d1 * q, d2 * q])
    names = ["alpha1", "alpha2", "beta1", "beta2"]
    if X.size:
        Zmat = np.column_stack([Zmat, d1[:, None] * X, d2[:, None] * X])
        names = names + [f"{c}_1" for c in x_names] + [f"{c}_2" for c in x_names]
    return Zmat, names


def _regime_difference(q: np.ndarray, X: np.ndarray, coef: np.ndarray) -> np.ndarray:
    """
    How far apart the two regime lines sit AT each observation i: the fitted
    value i would receive in the low regime minus the one it would receive in
    the high regime, x_i'(theta1 - theta2). This is Hansen's
    x %*% (beta1-beta2) (thr_est.R L185).

    WHY IT IS NEEDED. estimate_eta_hat_sq() is the only caller. Hansen's
    heteroskedasticity-robust scale for the LR confidence region is a ratio of
    two quadratic forms in the coefficient-change vector (theta1 - theta2),
    which is why the formula needs x'(theta1-theta2) per observation rather
    than the coefficients themselves. It weighs noise against how hard the
    regime switch actually bites: where the two lines are far apart, tau is
    sharply identified and the LR interval comes out narrow. The sign does not
    matter downstream -- r1 squares this.

    HOW IT IS COMPUTED. He subtracts the coefficient vectors of his two
    per-regime fits directly. This file fits ONE stacked design instead, so
    the same *coef* is evaluated on _design_matrix twice:
        gamma=+inf  ->  d1=1 throughout: every observation in the low regime
        gamma=-inf  ->  d2=1 throughout: every observation in the high regime
    and the two fitted-value vectors are differenced. The model is linear in
    its parameters, so Z1 @ coef - Z2 @ coef IS (Z1 - Z2) @ coef, i.e.
    x'(theta1-theta2) exactly -- an identity, not an approximation, and
    numerically the same quantity his line computes.

    Routing through _design_matrix instead of indexing into *coef* by hand
    keeps the column order in ONE place, and keeps this correct whether X has
    zero columns (the primary bivariate model) or several (the robustness
    variants and the Hansen replication). A hand-built contrast would have to
    know that order a second time, and getting it wrong raises nothing: it
    would quietly rescale eta_hat^2, and with it the width of the LR interval.
    """
    # PROVENANCE: Hansen thr_est.R L185 — generalised; see the header's deviation table.
    Z1, _ = _design_matrix(q, X, float("inf"))
    Z2, _ = _design_matrix(q, X, float("-inf"))
    return Z1 @ coef - Z2 @ coef


def fit_regime_wls(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray,
    gamma: float,
) -> dict[str, Any]:
    """
    Fit the two-regime model at threshold *gamma* by weighted least squares
    (closed-form normal equations -- not lstsq/SVD -- for speed: this is
    called inside the grid search and the existence-test bootstrap, so it
    runs O(grid_size x n_boot) times).

    Regime 1 (q <= gamma): y = alpha1 + beta1*q + X'g1 + e
    Regime 2 (q >  gamma): y = alpha2 + beta2*q + X'g2 + e
    Fully switching throughout, so the two regimes share no coefficient; with
    the primary model's empty X the g terms are simply absent.

    Returns
    -------
    dict with keys: coef (np.ndarray), names (list[str]), Z (design matrix),
    fitted, resid, sse (weighted SSE = sum w_i*resid_i^2), d (regime-1 mask).

    """
    # PROVENANCE: Hansen thr_est.R L146-176 — generalised; see the header's deviation table.
    Z, names = _design_matrix(q, X, gamma)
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

    """
    # PROVENANCE: Hansen thr_est.R L102-106 — generalised; see the header's deviation table.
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
    Grid construction: candidate gamma values are the unique q values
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
    # PROVENANCE: Hansen thr_test.R L88, thr_het.R L110 — generalised; see the header's deviation table.
    # QUANTILE ENGINE (changed 2026-07-29, preregistration entry 3): both calls
    # below take their quantiles from core_stats.weighted_quantiles, the project's
    # canonical implementation, which sorts with a stable mergesort. Stability
    # matters here: under an unstable sort the tie order among tracts sharing a
    # value of q is undetermined, and np.cumsum(w) -- hence the trim bounds and
    # the candidate grid -- follows it, making the grid a property of the numpy
    # version rather than of the data. Levels are IN PERCENT, midpoint interp.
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


def _prepare_incremental_concentration(
    q: np.ndarray, X: np.ndarray, w: np.ndarray, grid: np.ndarray,
) -> dict[str, Any]:
    """
    Precompute everything _incremental_sse_sequence() needs that does NOT
    depend on y -- sort order, the switching regressors U, the (weighted)
    null-design Gram inverse, and grid cutoff indices. None of this changes
    across bootstrap replicates (only y does), so it is computed once and
    reused for every replicate in existence_test(), rather than redone
    O(n_boot) times.

    Under fully switching EVERY coefficient switches, so the switching subset
    U is the whole null design [1, q, X]. It is kept as a separate key because
    _incremental_sse_sequence()'s formula is written in terms of U and Z
    separately -- which is Hansen's own case, where his one-term concentration
    formula applies exactly.
    """
    # PROVENANCE: Hansen thr_est.R L122-139, thr_test.R L104-118 — generalised; see the header's deviation table.
    Z_common = _null_design(q, X)
    U = Z_common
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
    concentration trick (thr_est.R/thr_test.R). Written through the
    Frisch-Waugh-Lovell theorem in terms of a switching subset U, which under
    fully switching is the full null design -- so this IS his one-term formula,
    just spelled out.

    The model y = Z_common'theta + d*U'delta + e (d=1{q<=gamma}, U the
    switching-coefficient subset of Z_common=[1,q,X], here all of it) has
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
        grid (y-independent, reusable across replicates).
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
    # PROVENANCE: Hansen thr_est.R L122-139, thr_test.R L104-118 — generalised; see the header's deviation table.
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


# --- LOCATION (point estimate) -------------------------------
def estimate_threshold(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray,
    grid: np.ndarray,
) -> Tuple[float, np.ndarray, dict[str, Any]]:
    """
    tau_hat = argmin SSE(gamma) over *grid* (Hansen 2000, Section 2 --
    concentration), via the fast incremental formula
    (_incremental_sse_sequence()) -- then ONE final fit_regime_wls() call at
    tau_hat for the actual coefficients/residuals (the grid sweep itself
    never needs them). Returns (tau_hat, sse_sequence, fit_at_tau_hat).
    """
    # PROVENANCE: Hansen thr_est.R L141-143 — implemented as published (argmin SSE over the grid).
    prep = _prepare_incremental_concentration(q, X, w, grid)
    sse_seq, _ = _incremental_sse_sequence(prep, y)
    i_star = int(np.argmin(sse_seq))
    tau_hat = float(grid[i_star])
    fit_at_tau = fit_regime_wls(y, q, X, w, tau_hat)
    return tau_hat, sse_seq, fit_at_tau


# --- shared inference machinery (serves SLOPE and the Wald diagnostic) ---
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
    # PROVENANCE: no Hansen analogue — own addition (see the header).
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


# --- SLOPE, Family 2 (CONDITIONAL variant only) --------------
# As-if-tau-known. The PRIMARY one-sided slope test re-searches tau in every
# bootstrap draw and is bootstrap_threshold_and_slope, under H3 ANALYTICAL CORE.
def slope_inference(fit: dict[str, Any], vcov: np.ndarray, tau_hat: float) -> dict[str, Any]:
    """
    Section 4.5 of the brief: the one-sided regime-difference test (H0: beta2 <=
    beta1, i.e. the SAME null as the primary Family-2 test but as-if-tau-known),
    a two-sided companion kept as a documented reference, and the implied level
    discontinuity at tau_hat with its delta-method SE, using cluster-robust
    covariance. Treating tau_hat as known is justified by Hansen's Lemma A.12
    (slopes are asymptotically normal "as if gamma were known") -- this slightly
    under-represents threshold uncertainty; the LR confidence interval
    (lr_sequence_and_ci) is the honest accounting of where tau* actually sits.
    Neither p here reaches a verdict: the bootstrap that re-searches tau does.

    """
    # PROVENANCE: no Hansen analogue — own addition (see the header).
    names = fit["names"]
    coef = fit["coef"]
    i_b1, i_b2 = names.index("beta1"), names.index("beta2")
    beta1, beta2 = float(coef[i_b1]), float(coef[i_b2])
    diff = beta2 - beta1
    var_diff = vcov[i_b2, i_b2] + vcov[i_b1, i_b1] - 2 * vcov[i_b1, i_b2]
    se_diff = float(np.sqrt(max(var_diff, 0.0)))
    z = diff / se_diff if se_diff > 0 else np.nan
    p_one_sided = float(stats.norm.sf(z)) if np.isfinite(z) else np.nan
    p_two_sided = 2.0 * float(stats.norm.sf(abs(z))) if np.isfinite(z) else np.nan

    # Both intercepts are always free (fully switching), so the level jump is
    # (alpha2-alpha1) + Delta-beta*tau and its SE comes from the contrast c.
    k = len(coef)
    c = np.zeros(k)
    i_a1, i_a2 = names.index("alpha1"), names.index("alpha2")
    alpha1, alpha2 = float(coef[i_a1]), float(coef[i_a2])
    discontinuity = (alpha2 - alpha1) + diff * tau_hat
    c[i_a1], c[i_a2], c[i_b1], c[i_b2] = -1.0, 1.0, -tau_hat, tau_hat
    se_discontinuity = float(np.sqrt(max(c @ vcov @ c, 0.0)))

    return {
        "alpha1": alpha1, "alpha2": alpha2,
        "beta1": beta1, "beta2": beta2, "beta_diff": diff, "beta_diff_se": se_diff,
        "p_one_sided": p_one_sided, "p_two_sided": p_two_sided,
        "discontinuity": discontinuity, "discontinuity_se": se_discontinuity,
    }


# --- EXISTENCE, Family 1 -------------------------------------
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
    # PROVENANCE: Hansen thr_het.R L176-191 (quick=2) — generalised; see the header's deviation table.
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
    Cluster-robust generalisation of thr_het.R's heteroskedasticity-robust
    sup-LM (score) statistic, along two axes his per-observation code does not
    need to handle.

    (1) Design: the score uses U, the switching-coefficient block. Under fully
    switching that is the whole null design Z=[1,q,X], so the statistic asks
    "does anything switch at gamma" over every coefficient in the model --
    which is the joint null the existence test is meant to have.

    (2) Clusters: score(gamma) = sum_{q_i<=gamma} w_i*U_i*e_i, the low-regime
    score. Its variance, allowing e_i to come from theta_hat fitted on the FULL
    null design Z, follows by the same Frisch-Waugh-Lovell argument as
    _incremental_sse_sequence() applied to a sandwich variance. Per cluster g,
    with u_g the full-sample Z-score and v_g(gamma) the low-regime U-score:
        Var(score(gamma)) = VV(gamma) - VUcross(gamma)' mi MMZU(gamma)
            - MMZU(gamma)' mi VUcross(gamma) + MMZU(gamma)' mi VI mi MMZU(gamma)
        VV(gamma)      = sum_g v_g(gamma) v_g(gamma)'
        VUcross(gamma) = sum_g v_g(gamma) u_g'
        VI             = sum_g u_g u_g'
    Hansen substitutes VV(gamma) for VUcross(gamma). That is EXACT for his
    per-observation units: u_g = v_g(gamma) + v_g_complement(gamma) with
    exactly one term zero, so v_g*u_g' collapses to v_g*v_g'. It fails for a
    genuine multi-observation cluster straddling gamma, where both terms are
    nonzero and the dropped cross term is precisely the within-county
    covariance between low- and high-regime tracts -- the entire reason to
    cluster. The true VUcross(gamma) is used throughout; see
    test_threshold.py::TestSupLMClusterCorrection for the Monte-Carlo
    calibration that pins the difference.

    LM(gamma) = score(gamma)' Var(score(gamma))^-1 score(gamma).
    """
    # PROVENANCE: Hansen thr_het.R L138 — generalised; see the header's deviation table.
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
    grid: np.ndarray, cluster_ids: np.ndarray,
    n_boot: int, seed: int,
) -> dict[str, Any]:
    """
    Threshold-EXISTENCE test (Hansen 1996). H0: no threshold (alpha1=alpha2 and
    beta1=beta2). Under H0 gamma has dropped out of the model, so it is not
    identified and the statistic has no standard null distribution -- the
    critical values come from a bootstrap, not a chi2/F table.

    Two genuinely different statistics, one per Hansen file:
      - supF (thr_test.R): F(gamma) = (SSE_0-SSE(gamma))/sigma_hat^2,
        sigma_hat^2 = SSE(tau_hat)/n. Valid only under homoskedasticity. F is
        scale-invariant under H0, so y* ~ iid N(0,1) on the same regressors is
        a valid null draw and no residuals are needed. REPORTED, NEVER
        DECISIVE -- p_homosk reaches no verdict.
      - supLM (thr_het.R): a heteroskedasticity-robust sandwich SCORE
        statistic (a different formula, not supF with another bootstrap),
        here cluster-robust -- see _sup_lm_cluster(). Bootstrapped two ways:
        "robust_cluster" (PRIMARY, per-county Rademacher) and "robust_iid"
        (his per-observation Gaussian draw). Both use the SAME cluster-robust
        statistic, so the pair isolates the RESAMPLING SCHEME only; what the
        cluster sandwich itself is worth is measured by
        test_threshold.py::TestSupLMClusterCorrection.

    QUICK=2 END TO END. thr_het.R's two bootstrap methods are not
    interchangeable: its meat depends on the residuals, so quick=1 freezes the
    observed-data meat and replays it, while quick=2 rebuilds it from each
    replicate's residuals. Both supLM p-values here are quick=2 -- nothing
    residual-dependent is cached across replicates, only fixed-regressor
    material (Z/U/w/cutoff_idx, mi=(Z'WZ)^-1), exactly as Hansen reuses his own
    mi in both branches. thr_test.R's quick switch is unrelated: its meat
    (mm - mm*mi*mm) depends on the regressors alone, so caching it is pure
    memoisation and cannot change supF.

    Returns
    -------
    dict with keys: supF, p_homosk, supLM, tau_hat_existence,
    p_robust_cluster, p_robust_iid.
    """
    # PROVENANCE: Hansen thr_test.R L122-128 (supF, as published), thr_het.R L138-201 (supLM) — generalised; see the header's deviation table.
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
    prep = _prepare_incremental_concentration(q, X, w, grid)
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

    # p_homosk: thr_test.R's draw -- pure iid N(0,1) "data" on the same
    # regressors, exploiting F's scale invariance under H0. sigma^2 is
    # recomputed from each replicate (sig2_b below), so only regressor-derived
    # prep crosses replicates; see the docstring on why thr_test.R's quick
    # switch has no bearing on this number.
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
    # Rademacher draw per cluster to its member rows in a single indexing op.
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


# --- LOCATION (intervals): Hansen's LR region, then the primary
#     county-block bootstrap CI ------------------------------------
def estimate_eta_hat_sq(
    q: np.ndarray, X: np.ndarray, coef: np.ndarray, resid: np.ndarray, w: np.ndarray,
    gamma_hat: float,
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

    eta_hat^2 is a DIRECT, heteroskedasticity-consistent estimate of the error
    variance AT gamma_hat -- not a ratio that equals 1 under homoskedasticity.
    It REPLACES sighat=SSE(tau_hat)/n outright in the LR formula
    (lr_sequence_and_ci: LR*_n = (SSE(gamma)-SSE(tau_hat))/eta_hat^2, NOT
    LR_n/eta_hat^2). Under homoskedasticity it should land near sighat, not
    near 1.

    WLS adaptation of his unweighted formula: with Var(e_i)=sigma^2/w_i the
    model is OLS-equivalent under the sqrt(w) transform, so his r1, r2 are
    formed in that tilde space -- r1*_i = w_i*diff_i^2 and
    r2*_i = w_i^2*diff_i^2*resid_i^2 -- and regressed by UNWEIGHTED OLS
    (the weights are already inside r1*, r2*). This puts eta_hat^2 on the same
    scale as SSE_WLS/n.

    His nonpar=1 quadratic is PRIMARY here; his nonpar=2 Epanechnikov-kernel
    method is the FALLBACK when the global quadratic gives g1<=0 or g2<=0 at
    gamma_hat. Kernel-weighted means of the non-negative r1_i, r2_i cannot go
    negative, so it repairs that degeneracy and stays consistent for the same
    g1/g2. Only if the local window carries no regime-difference signal either
    does the code retreat to the homoskedastic sighat.

    Returns
    -------
    float
        eta_hat^2 (>= a small positive floor to avoid division blow-ups).
    """
    # PROVENANCE: Hansen thr_est.R L185-207 (nonpar=1 quadratic primary, nonpar=2 kernel fallback) — generalised; see the header's deviation table.
    diff = _regime_difference(q, X, coef)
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
            # now retreat to the homoskedastic sighat=SSE_WLS/n, which is on
            # the same scale as the corrected formula above.
            print("  WARNING: estimate_eta_hat_sq() degenerate quadratic AND empty "
                  "kernel window (g1<=0 both ways) -- falling back to sighat = SSE_WLS/n.")
            eta_sq = float(np.sum(w * resid ** 2) / len(resid))

    # Sanity ratio: eta_hat^2 should be ~sighat under near-homoskedasticity
    # (both estimate the same error variance). A value <<1 means eta undershoots
    # sighat by roughly E[w], which inflates LR*_n and collapses the robust CI --
    # flag it loudly.
    sighat = float(np.sum(w * resid ** 2) / len(resid))
    ratio = eta_sq / sighat if sighat > 0 else float("nan")
    if np.isfinite(ratio) and (ratio < 0.1 or ratio > 10.0):
        print(f"  DIAGNOSTIC: eta_hat_sq/sighat = {ratio:.3f} (expect ~1 under near-homoskedasticity) "
              f"-- large departures are informative, but a value <<1 signals a scaling "
              f"error; verify against test_threshold.py before trusting the robust CI.")
    return max(eta_sq, 1e-6)


def lr_sequence_and_ci(
    sse_seq: np.ndarray, grid: np.ndarray, sse_tau: float, n: int, eta_hat_sq: float,
) -> dict[str, Any]:
    """
    Section 4.4 of the brief: homoskedastic LR_n(gamma) and the heteroskedasticity-
    robust LR*_n(gamma), with the 95% CI read off as
    {gamma : LR*_n(gamma) <= LR_CRITICAL_VALUE} (Hansen 2000 Table I, c=7.35).
    Both the homoskedastic and robust CIs are returned (robust is primary).

    Per Hansen's thr_est.R (verified directly against the source):
        LR_n(gamma)  = (SSE(gamma)-SSE(tau_hat)) / sighat,   sighat=SSE(tau_hat)/n
        LR*_n(gamma) = (SSE(gamma)-SSE(tau_hat)) / eta_hat_sq
    eta_hat_sq REPLACES sighat outright -- it is NOT a multiplicative
    correction applied on top of LR_n(gamma).

    Returns
    -------
    dict with keys: lr_homosk (np.ndarray), lr_robust (np.ndarray),
    ci_lo_homosk, ci_hi_homosk, ci_lo_robust, ci_hi_robust.
    """
    # PROVENANCE: Hansen thr_est.R L183, L209, L211-221 — implemented as published (LR_n, LR*_n, c, CI inversion).
    lr_homosk = n * (sse_seq - sse_tau) / sse_tau
    # NOTE: "robust" here = HETEROSKEDASTICITY-robust only (eta_hat_sq scaling).
    # It is NOT cluster-robust. The cluster-valid interval is the county-block
    # one from bootstrap_threshold_and_slope; c=7.35 assumes independence.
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


# =============================================================
# ANALYSIS-UNIVERSE PANEL
# =============================================================

def build_base_panel(proc_dir: str) -> Tuple[pd.DataFrame, AttritionLog]:
    """
    Load fiar_tract_{BASELINE_YEAR}.parquet, restrict to
    ANALYSIS_STATES (or keep every state if ANALYSIS_STATES == "ALL" --
    national coverage). This is the threshold-regression analysis universe
    -- it supplies q=FIAR_median, w=n_policies (baseline), and the B19001
    brackets for HBS, and every outcome's Hansen run is estimated on it.
    Also prints (diagnostic only,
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
# OUTCOMES (CER, CDI, DII) straight from nfip_sfh_analysis.parquet
# =============================================================

# aggregate_outcome_year moved to sq2_core on 2026-08-02. 12_SQ4_equity.py
# already imported it from here (H6's two risk controls carry the project's
# single SFHA definition), which made an SQ4 stage depend on an SQ2 stage; both
# now call it at its shared address. It is imported back above, so this section's
# call sites in this file are unchanged.


def flag_regeocoding_risk(
    df: pd.DataFrame, cer_threshold: float = REGEOCODE_CER_THRESHOLD,
    offset_ratio: float = REGEOCODE_OFFSET_RATIO,
) -> "pd.Series[bool]":
    """
    Section 3.5 safeguard: flag tracts whose large CER swing is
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
# the SAME function through sq2_core.in_force_sql(). There is no rounding step, no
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
    Build CER (extensive margin, full-exit tracts retained), CDI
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
# CONTROLS (homeownership, poverty; SFHA/pre-FIRM already merged above)
# =============================================================

def build_controls(df: pd.DataFrame, proc_dir: str) -> pd.DataFrame:
    """
    Merge homeownership rate (B25003) and poverty rate (B17001) from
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
    and by MECHANISM (Item 1). In this run all missing controls are ACS JOIN
    MISSES (fips11 absent from the baseline ACS tenure/poverty extract), a
    tract-universe/vintage mismatch, NOT value suppression. Prints the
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
# HBS(tau*) — household-level translation
# -------------------------------------------------------------
# The brief's "Step E" (its Section 3.3); see the crosswalk in the module
# docstring. Deliberately not lettered here: that letter once collided with
# main()'s own stage E, which writes threshold_h3_summary.csv.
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
    in-force policies). SINGLE source for EVERY tercile cut in this script -- which
    since 2026-08-07 means the HBS-by-tercile decomposition alone, the other
    consumers having moved to 10b_SQ2_robustness.py. It stays a shared helper
    because 10b reaches it directly (setting tr._PROC_DIR first), so a tract
    cannot land in a different low/medium/high band depending on which file asked.

    The cut POINTS come from the FULL national baseline panel (_national_income_tercile_
    cuts), NOT from the *inc*/*w* passed in, whenever INCOME_TERCILES_NATIONAL is set and
    main() has recorded proc_dir. That makes the bands scope-free: the FL/AZ/IL re-run
    (11_SQ3_statecomparison.py) reuses the SAME national dollar cuts instead of re-cutting
    on its FL/AZ/IL subsample. With the flag off (or before main() sets _PROC_DIR), the cut
    falls back to the terciles of the *inc*/*w* actually passed (the active scope/sample).
    Either way membership uses inc <= lo_cut (low), lo_cut < inc <= hi_cut (medium), inc >
    hi_cut (high); NaN income falls in NO group.

    BOTH branches now cut with core_stats.weighted_quantiles (changed 2026-07-29,
    preregistration entry 3): the canonical branch reaches it through
    _national_income_tercile_cuts, and the fallback calls it directly, so both
    cuts share one tie order. The fallback STAYS: it is the branch taken on a
    plain import, before main() records _PROC_DIR, which is how tests reach this
    function.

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
    Translate tau_hat to the household level (proposal Section 3.3).
    Y* = premium / tau_hat, where *premium_col* MUST match the premium
    definition tau_hat was estimated on -- "median_premium" for the CBO
    definition (FIAR_median = median_premium/income) or "mean_premium" for
    the Choi definition (FIAR_mean = mean_premium/income), per
    FIAR_DEFINITION_COLS. Mixing premium definitions here (e.g. always using
    median_premium regardless of which FIAR_DEFINITION_COLS entry tau_hat came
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
    For the primary run: HBS(tau_hat) per tract, at CER's OWN estimated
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
            f"build_hbs_table(): the assembled panel is missing {missing} -- HBS is a "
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
    """HBS console block. Reporting only -- reads what build_hbs_table() computed."""
    tau = float(hbs["tau_hat"].iloc[0])
    overall_uw = float(hbs["HBS"].mean())
    wv = hbs["weight"].to_numpy(dtype=float)
    hv = hbs["HBS"].to_numpy(dtype=float)
    ok = np.isfinite(hv) & np.isfinite(wv)
    overall_pw = float(np.sum(hv[ok] * wv[ok]) / np.sum(wv[ok])) if ok.any() and wv[ok].sum() > 0 else float("nan")
    print(f"\nHousehold burden share at CER's threshold "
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
# H3 ANALYTICAL CORE
# -------------------------------------------------------------
# The FOUR NAMED TESTS the primary analysis answers, for each of CER/CDI/DII,
# with the Holm family each is corrected within (Families 1/2/3 are SEPARATE
# and never pooled; LOCATION has none, because it reports an interval rather
# than a test). EXISTENCE, LOCATION and the CONDITIONAL slope variant are
# implemented in HANSEN CORE above; what lives HERE is marked (here):
#   EXISTENCE  -> existence_test() + Holm                          (Family 1)
#   LOCATION   -> estimate_threshold() + county-block bootstrap CI (no family)
#   LEVEL JUMP -> delta at the threshold, from that same county bootstrap
#                 (here: bootstrap_threshold_and_slope)            (Family 3)
#   SLOPE      -> ONE-SIDED Delta-beta test (H0: Delta-beta <= 0) that
#                 RE-SEARCHES tau inside every county bootstrap draw, plus its
#                 exploratory downward mirror
#                 (here: bootstrap_threshold_and_slope)       (Families 2 / 2E)
# plus the shape classifier, the weak-identification diagnostics, and the H3
# verdict logic. Every function here is a pure calculation -- it never prints and
# never writes files (reporting/IO live in the orchestration + writer layer).
# =============================================================

H3_ALPHA: float = 0.05                 # significance level for the primary H3 verdict

# The CONFIRMATORY slope null, written out once and carried into every artefact
# (threshold_h3_summary.csv's slope_hypothesis column, the console report, and
# 10b's robustness rows) so that no reader has to infer the side from a column
# name. It is an INEQUALITY null: rejecting it licenses the H3 direction and
# nothing else. Its exploratory mirror is SLOPE_HYPOTHESIS_MIRROR, which can only
# ever produce H3_VERDICT_CONTRADICTED.
SLOPE_HYPOTHESIS: str = "H0: delta_beta <= 0  vs  H1: delta_beta > 0 (one-sided, upper tail)"
SLOPE_HYPOTHESIS_MIRROR: str = "H0: delta_beta >= 0  vs  H1: delta_beta < 0 (one-sided, exploratory)"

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


PLUS_ONE_SIDES: Tuple[str, str, str] = ("two_sided", "greater", "less")


def _plus_one_bootstrap_p(diffs: np.ndarray, null_value: float = 0.0,
                          side: str = "two_sided") -> float:
    """Plus-one bootstrap p-value against *null_value*, from a bootstrap
    distribution *diffs* of the parameter. Every tail uses the plus-one estimator
    (1+count)/(1+n), so the p is never exactly 0 and never exceeds 1 (Davison &
    Hinkley 1997).

    side
      "two_sided"  H0: parameter = null_value. p = 2*min(F_le, F_ge), capped at 1.
                   Used by LEVEL JUMP (Family 3) and by the H2 year-change test.
      "greater"    H0: parameter <= null_value  vs  H1: parameter > null_value.
                   p = (1 + #{draw <= null_value}) / (1 + n) -- the mass the
                   resampling distribution leaves on the null side of the
                   boundary. This is the CONFIRMATORY SLOPE test (Family 2).
      "less"       H0: parameter >= null_value  vs  H1: parameter < null_value.
                   p = (1 + #{draw >= null_value}) / (1 + n) -- the mirror, used
                   ONLY by the EXPLORATORY downward slope reading (Family 2E).

    The two-sided p is exactly min(1, 2*min(p_greater, p_less)), so storing the
    two one-sided values loses nothing: the two-sided value stays recoverable
    from the CSV without being reported as if it decided anything.

    """
    # PROVENANCE: Hansen thr_test.R L196, thr_het.R L227 — generalised; see the header's deviation table.
    if side not in PLUS_ONE_SIDES:
        raise ValueError(f"side must be one of {PLUS_ONE_SIDES}, got {side!r}")
    d = diffs[np.isfinite(diffs)]
    n = len(d)
    if n == 0:
        return float("nan")
    p_greater = (1 + int(np.sum(d <= null_value))) / (1 + n)   # H1: parameter > null
    p_less = (1 + int(np.sum(d >= null_value))) / (1 + n)      # H1: parameter < null
    if side == "greater":
        return float(p_greater)
    if side == "less":
        return float(p_less)
    return float(min(2.0 * min(p_greater, p_less), 1.0))


def _centered_bootstrap_p(boot_draws: np.ndarray, estimate_hat: float,
                          side: str = "two_sided") -> float:
    """
    Null-recentred ("basic"-bootstrap) p (Item 3), reported ALONGSIDE the primary
    plus-one percentile p -- NOT replacing it. *side* takes the same three values
    as _plus_one_bootstrap_p and MUST be set to the same side as its partner.

    The ordinary bootstrap distribution of the estimate is centred on the observed
    estimate, not on the null. This recentres it to the null:
        centered = boot_draw - estimate_hat
        two_sided  p = (1 + #{|centered| >= |estimate_hat|}) / (1 + n_valid)
        greater    p = (1 + #{ centered  >=  estimate_hat }) / (1 + n_valid)
        less       p = (1 + #{ centered  <=  estimate_hat }) / (1 + n_valid)
    i.e. how often resampling noise around the null would produce a departure as
    large as the observed estimate -- in either direction, or in the ONE direction
    the alternative names. The one-sided forms are self-correcting about sign: an
    estimate on the wrong side of the null returns p >= 0.5 by construction, so a
    DOWNWARD Delta-beta can never reject "the slope steepens".

    A calibration study under a no-threshold DGP with county-correlated errors
    (docs/10_bootstrap_p_calibration.md) found BOTH this and the plus-one p
    CONSERVATIVE in their TWO-SIDED form; the one-sided rejection rate has not
    been re-measured, and that document says so. Per Leandra's decision the two
    methods are CO-PRIMARY: both are Holm-corrected and reported, and a
    slope/level shift is "supported" only when BOTH reject (a disagreement is
    flagged, never silently resolved).
    """
    # PROVENANCE: no Hansen analogue — own addition (see the header).
    if side not in PLUS_ONE_SIDES:
        raise ValueError(f"side must be one of {PLUS_ONE_SIDES}, got {side!r}")
    d = boot_draws[np.isfinite(boot_draws)]
    n = len(d)
    if n == 0 or not np.isfinite(estimate_hat):
        return float("nan")
    centered = d - estimate_hat
    if side == "greater":
        hits = int(np.sum(centered >= estimate_hat))
    elif side == "less":
        hits = int(np.sum(centered <= estimate_hat))
    else:
        hits = int(np.sum(np.abs(centered) >= abs(estimate_hat)))
    return float((1 + hits) / (1 + n))


def bootstrap_threshold_and_slope(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, w: np.ndarray, cluster_ids: np.ndarray,
    trim_fraction: float, min_regime_frac: float, grid_max_points: int,
    n_boot: int, seed: int,
) -> dict[str, Any]:
    """
    LOCATION (tau CI) and SLOPE (ONE-SIDED Delta-beta test) in ONE county-block
    bootstrap. Each draw resamples whole counties (county5) with replacement,
    rebuilds the sample, and repeats the COMPLETE threshold search (grid +
    concentration) AND the regime WLS -- so both the tau_hat CI and the
    Delta-beta = beta_above - beta_below inference propagate threshold-estimation
    uncertainty (unlike slope_inference()'s as-if-tau-known cluster-normal test,
    which is retained separately as the "conditional on the estimated threshold"
    technical value).

    The CONFIRMATORY slope test is DIRECTIONAL and its null is an INEQUALITY:
        H0: Delta-beta <= 0   vs   H1: Delta-beta > 0
    i.e. H3's own claim, that the FIAR->outcome response STEEPENS above the
    threshold. Its plus-one p is beta_diff_p_increase (side="greater"). The
    mirror beta_diff_p_decrease (side="less") tests H0: Delta-beta >= 0 and is
    EXPLORATORY ONLY -- it exists so that a clearly downward shift can still be
    reported as contradicting H3, and it never contributes support. Neither is a
    two-sided test; the two-sided p, if wanted, is min(1, 2*min(increase, decrease)).

    Returns a dict with tau_ci_(lo|hi), beta_diff_(ci_lo|ci_hi),
    beta_diff_p_increase, beta_diff_p_decrease, beta_below_boot_mean,
    beta_above_boot_mean, the level-jump percentile CI / plus-one p / boot mean
    (level_jump_ci_lo/hi, level_jump_p_two_sided, level_jump_boot_mean -- the
    level jump stays TWO-SIDED, see the header), n_valid, n_requested, and the
    raw taus/diffs/deltas arrays (for diagnostics/figures).

    """
    # PROVENANCE: no Hansen analogue — own addition (see the header).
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
            tau_b, _, fit_b = estimate_threshold(yb, qb, Xb, wb, grid_b)
        except np.linalg.LinAlgError:
            continue
        nm, cf = fit_b["names"], fit_b["coef"]
        b1 = float(cf[nm.index("beta1")])
        b2 = float(cf[nm.index("beta2")])
        # Level jump at the threshold, from THIS draw's own coefficients and tau_b
        # (not tau_hat): delta = (alpha2-alpha1) + (beta2-beta1)*tau_b. Reads only
        # coefficients the draw has already produced -- adds NO rng call (rule 0.2).
        a1 = float(cf[nm.index("alpha1")]); a2 = float(cf[nm.index("alpha2")])
        delta_b = (a2 - a1) + (b2 - b1) * tau_b
        taus[n_ok], diffs[n_ok], b1s[n_ok], b2s[n_ok] = tau_b, b2 - b1, b1, b2
        deltas[n_ok] = delta_b
        n_ok += 1
    taus, diffs = taus[:n_ok], diffs[:n_ok]
    b1s, b2s, deltas = b1s[:n_ok], b2s[:n_ok], deltas[:n_ok]
    if n_ok == 0:
        nan = float("nan")
        return {"tau_ci_lo": nan, "tau_ci_hi": nan, "beta_diff_ci_lo": nan,
                "beta_diff_ci_hi": nan, "beta_diff_p_increase": nan,
                "beta_diff_p_decrease": nan,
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
        # CONFIRMATORY (H0: Delta-beta <= 0) and its EXPLORATORY mirror.
        "beta_diff_p_increase": _plus_one_bootstrap_p(diffs, 0.0, side="greater"),
        "beta_diff_p_decrease": _plus_one_bootstrap_p(diffs, 0.0, side="less"),
        "beta_below_boot_mean": float(np.mean(b1s)),
        "beta_above_boot_mean": float(np.mean(b2s)),
        "level_jump_ci_lo": float(np.percentile(deltas, 2.5)),
        "level_jump_ci_hi": float(np.percentile(deltas, 97.5)),
        "level_jump_p_two_sided": _plus_one_bootstrap_p(deltas, 0.0),   # LEVEL JUMP stays two-sided
        "level_jump_boot_mean": float(np.mean(deltas)),
        "n_valid": n_ok, "n_requested": n_boot,
        "taus": taus, "diffs": diffs, "deltas": deltas,
    }


def classify_slope_shape(beta_below: float, beta_above: float,
                         adjusted_p_increase: float,
                         adjusted_p_decrease: float = float("nan"),
                         alpha: float = H3_ALPHA) -> str:
    """
    Programmatic shape label from the two slopes and the ADJUSTED ONE-SIDED
    slope-change p-values (Section 3). The curve is never called steeper or
    flatter on the point estimate alone.

    Each direction has its OWN test and its own gate, because the confirmatory
    hypothesis is directional (H0: Delta-beta <= 0 vs H1: Delta-beta > 0):
      adjusted_p_increase  CONFIRMATORY (Family 2). Rejecting it licenses an
                           "Upward slope shift ..." label.
      adjusted_p_decrease  EXPLORATORY mirror (Family 2E). Rejecting it licenses
                           a "Downward slope shift ..." label, which is a
                           CONTRADICTION of H3, never support for it.
    If neither rejects, the label is "No statistically clear slope change". Both
    cannot reject at alpha < 0.5 (their plus-one p-values sum to > 1), so the
    branches are mutually exclusive in practice; the increase branch is checked
    first regardless. Within a licensed direction the signs of the two slopes
    distinguish steepening / flattening / reversal.

    """
    # PROVENANCE: no Hansen analogue — own addition (see the header).
    rej_up = bool(np.isfinite(adjusted_p_increase) and adjusted_p_increase < alpha)
    rej_down = bool(np.isfinite(adjusted_p_decrease) and adjusted_p_decrease < alpha)
    if not (rej_up or rej_down):
        return "No statistically clear slope change"
    diff = beta_above - beta_below
    if rej_up and diff > 0:  # upward slope shift -- the CONFIRMATORY direction
        if beta_below > 0 and beta_above > 0:
            return "Upward slope shift: positive relationship becomes steeper"
        if beta_below < 0 and beta_above < 0:
            return "Upward slope shift: negative relationship flattens upward"
        if beta_below < 0 and beta_above > 0:
            return "Upward slope shift: relationship reverses from negative to positive"
        return "Upward slope shift"
    if rej_down and diff < 0:  # downward slope shift -- EXPLORATORY, contradicts H3
        if beta_below > 0 and beta_above > 0:
            return "Downward slope shift: positive relationship becomes flatter"
        if beta_below < 0 and beta_above < 0:
            return "Downward slope shift: negative relationship becomes steeper downward"
        if beta_below > 0 and beta_above < 0:
            return "Downward slope shift: relationship reverses from positive to negative"
        return "Downward slope shift"
    # diff == 0 exactly, or a rejection whose sign disagrees with its own test
    # (only reachable if a caller passes mismatched p-values).
    return "No statistically clear slope change"


def describe_slope_pattern(beta_below: float, beta_above: float) -> str:
    """
    PURELY DESCRIPTIVE point-estimate pattern (Item 4) -- reports what the two
    fitted slopes LOOK like, with NO significance gate. This is deliberately
    separate from classify_slope_shape(), which requires the adjusted test to
    reject: the console reports the estimated pattern AND the (separate) statistical
    evidence, so a visible below->above shape is never hidden just because the
    difference is not statistically supported.

    """
    # PROVENANCE: no Hansen analogue — own addition (see the header).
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
# Reached from the EXPLORATORY downward family (2E), never from the confirmatory
# one. The confirmatory test is directional (H0: Delta-beta <= 0), so it can only
# ever say "supported" or "not supported" -- it cannot license a claim about the
# opposite direction. Recording a clearly downward shift is still worth doing, so
# it is recorded here, and every place that prints it says which family it came
# from and that it is not a confirmatory result.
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

    """
    # PROVENANCE: no Hansen analogue — own addition (see the header).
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
    level_jump_supported: bool, slope_contradicted: bool, weak_identification_hard: bool,
) -> str:
    """
    The six mutually exclusive H3 verdict BRANCHES (Section 4), in precedence
    order: estimation failure > existence not supported > weak location > slope
    increase supported (CONFIRMATORY) > slope decrease supported (EXPLORATORY,
    = contradicted) > level jump only > neither. Direction alone is never a
    weak-identification downgrade.

    slope_supported     the CONFIRMATORY Family-2 result: H0: Delta-beta <= 0 was
                        rejected in favour of H1: Delta-beta > 0. Because the test
                        is directional, this ALREADY implies the H3 direction --
                        the verdict no longer re-reads the sign of Delta-beta to
                        decide between "supported" and "contradicted", and a
                        negative point estimate can never reach this branch.
    slope_contradicted  the EXPLORATORY Family-2E result (H0: Delta-beta >= 0
                        rejected). It can only ever produce H3_VERDICT_CONTRADICTED
                        and is never counted as support for H3.

    A supported level jump WITHOUT either slope result yields
    H3_VERDICT_LEVEL_ONLY -- descriptive, NOT support for H3 (H3 is a slope
    statement). It has lower precedence than either slope result.

    """
    # PROVENANCE: no Hansen analogue — own addition (see the header).
    if not estimation_ok:
        return H3_VERDICT_INSUFFICIENT
    if not existence_supported:
        return H3_VERDICT_NO_THRESHOLD
    if weak_identification_hard:
        return H3_VERDICT_WEAK
    if slope_supported:
        return H3_VERDICT_SUPPORTED
    if slope_contradicted:
        return H3_VERDICT_CONTRADICTED
    if level_jump_supported:
        return H3_VERDICT_LEVEL_ONLY
    return H3_VERDICT_NO_SLOPE_CHANGE


# =============================================================
# PRIMARY H3 ORCHESTRATION
# -------------------------------------------------------------
# CER/CDI/DII are estimated symmetrically -- each gets its OWN threshold, the
# same bivariate fully-switching model (MODEL_SPECIFICATION), and the same
# three steps. National scope, CBO FIAR only (Choi FIAR, the with-controls
# variants, imposed-tau, weighting/pre-FIRM/building-only variants, HBS,
# income-tercile interaction, external-percentile and the H2 year-change test
# all live in 10b_SQ2_robustness.py -- see the module docstring).
# =============================================================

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
    outcome: str, n_tracts: int, n_before_completeness_filter: int, n_full_exit_retained: int,
) -> str:
    """Assemble the sample_definition from the REALISED counts (Task 3.3), so the
    CSV describes the estimation sample as it actually is, not as constructed."""
    base = H3_OUTCOME_SAMPLE[outcome]
    counts = (f"{n_tracts:,} tracts estimated "
              f"(of {n_before_completeness_filter:,} before dropping rows with a "
              f"missing outcome or FIAR)")
    if outcome == "CER":
        exit_note = (f"{n_full_exit_retained:,} full-market-exit tracts (CER=1) retained"
                     if n_full_exit_retained > 0
                     else "NO full-market-exit tracts survive into the estimation sample in "
                          "this run -- CER identified off partial exit only")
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
                "represented (no full-exit tract survives the completeness filter)")
    if outcome == "CDI":
        return "per-policy coverage decline among survivor tracts (intensive margin)"
    return "per-policy deductible increase among survivor tracts (intensive margin)"


def _realised_outcome_label(outcome: str, n_full_exit_retained: int) -> str:
    """Display label that does not assert 'extensive margin' for CER when this
    run contains no complete exits (Item 2)."""
    if outcome == "CER" and n_full_exit_retained == 0:
        return "Coverage Erosion Rate (proportional policy-count decline; no complete exits)"
    return H3_OUTCOME_LABEL[outcome]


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
# Household-level translation of the CER threshold (per-tract HBS(tau_hat)).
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
    with a missing outcome or FIAR. Both rules come from
    apply_outcome_base_filters(), which 10b uses too. The two margins are DIFFERENT
    constructions; whether the full-exit tracts actually survive into the CER
    estimation sample is a data fact reported at runtime, not asserted here.

    THE FILTER NAMES ONLY WHAT THE MODEL USES. The primary model is bivariate,
    so a tract is dropped for a missing outcome or a missing FIAR and for nothing
    else -- in particular NOT for a missing control, which no longer enters the
    regression. Each with-controls variant in 10b_SQ2_robustness.py applies its
    own completeness filter over the controls it actually uses, so every
    specification is estimated on exactly the tracts it can use.

    Returns (sub, meta) where meta carries the realised counts:
      n_before_completeness_filter -- rows entering drop_incomplete()
      n_full_exit_retained    -- rows with intensive_margin_sample == False that
                                 SURVIVE into the final estimation sample (0 for
                                 CDI/DII by construction; the CER extensive-margin
                                 contribution otherwise)."""
    log: AttritionLog = []
    base = apply_outcome_base_filters(df, outcome, log).copy()
    n_before = len(base)
    sub = drop_incomplete(base, [outcome, q_col], f"H3-{outcome}", log)
    n_full_exit_retained = int((~sub["intensive_margin_sample"].to_numpy(dtype=bool)).sum())
    meta = {"n_before_completeness_filter": int(n_before), "n_full_exit_retained": n_full_exit_retained}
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
# Specification here is carried by the sup-LM existence test, which asks whether
# a threshold exists at all against the no-threshold null. There is no second restriction to test: the
# model is bivariate and fully switching, so it imposes none.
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
# Diagnostics are REPORTED. 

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
        names = ["fiar"] + (list(CONTROL_COLS) if XX.size else [])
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
    outcome: str, sub: pd.DataFrame, q_col: str, n_boot: int, seed: int,
    sample_meta: Optional[dict[str, int]] = None,
) -> dict[str, Any]:
    """
    The full H3 pipeline for ONE outcome on ONE sample:
      EXISTENCE  -> existence_test() county-cluster bootstrap p (plus-one)
      LOCATION   -> estimate_threshold() tau_hat + county-block bootstrap CI
      LEVEL JUMP -> delta at tau, from the same bootstrap
      SLOPE      -> ONE-SIDED Delta-beta test (H0: Delta-beta <= 0) that
                    re-searches tau per draw, plus its exploratory downward mirror
    plus the conditional (as-if-tau-known) slope test as a technical value, the
    weak-identification diagnostics, and everything build_h3_summary() needs.
    Never writes, and prints nothing of its own -- the only line it can emit
    comes from estimate_eta_hat_sq(), which flags a degenerate/implausible
    heteroskedasticity scaling for the LR readout below. On a sample too thin
    for the model it returns a row with estimation_ok=False (verdict ->
    "Insufficient data or estimation failed") rather than raising.
    """
    y = sub[outcome].to_numpy(dtype=float)
    q = sub[q_col].to_numpy(dtype=float)
    # BIVARIATE primary model: outcome on FIAR alone. X is kept as a real (n, 0)
    # array rather than dropped from the calls, because every estimator function
    # still takes one -- 10b's with-controls variants and the Hansen replication
    # pass a populated X through the same code path.
    X = np.empty((len(sub), 0), dtype=float)
    w = sub["weight"].to_numpy(dtype=float)          # policy weighting (primary)
    c = sub["cluster"].to_numpy()
    n = len(y)
    meta = sample_meta or {"n_before_completeness_filter": n, "n_full_exit_retained": 0}
    res: dict[str, Any] = {
        "outcome": outcome,
        "outcome_label": _realised_outcome_label(outcome, meta["n_full_exit_retained"]),
        "sample_definition": _sample_definition_string(
            outcome, n, meta["n_before_completeness_filter"], meta["n_full_exit_retained"]),
        "realised_estimand": _realised_estimand(outcome, meta["n_full_exit_retained"]),
        "n_before_completeness_filter": meta["n_before_completeness_filter"],
        "n_full_exit_retained": meta["n_full_exit_retained"],
        "n_tracts": n, "n_counties": int(len(np.unique(c))),
        "model_specification": MODEL_SPECIFICATION, "weighting": WEIGHTING, "fiar_definition": "CBO",
        "bootstrap_draws_requested": n_boot, "seed": seed,
    }
    try:
        grid = build_threshold_grid(q, w, TRIM_FRACTION, GRID_MAX_POINTS, MIN_REGIME_FRAC)
        if len(grid) == 0:
            raise ThresholdSampleTooThin(f"empty grid for {outcome} (n={n})")
        tau_hat, sse_seq, fit = estimate_threshold(y, q, X, w, grid)
        sse_null = fit_null_model(y, q, X, w)["sse"]
        # --- Hansen's concentrated LR readout over the SAME grid (no re-fitting,
        #     no re-search): SSE(gamma) is already in hand, so LR_n and LR*_n cost
        #     one eta_hat_sq estimate. Written out for the LR-profile figure; the
        #     interval it implies assumes INDEPENDENCE and is reported ALONGSIDE
        #     (never instead of) the county-block CI that stays primary. ---
        eta_sq = estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], w, tau_hat)
        lr = lr_sequence_and_ci(sse_seq, grid, fit["sse"], n, eta_sq)
        exist = existence_test(y, q, X, w, grid, c, n_boot, seed)
        vcov, _ = cluster_robust_vcov(fit["Z"], fit["resid"], w, c)
        cond = slope_inference(fit, vcov, tau_hat)   # conditional, as-if-tau-known
        boot = bootstrap_threshold_and_slope(
            y, q, X, w, c, TRIM_FRACTION, MIN_REGIME_FRAC, GRID_MAX_POINTS, n_boot, seed)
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
            # --- SLOPE, Family 2: CONFIRMATORY, H0: Delta-beta <= 0 vs H1: > 0 ---
            "slope_hypothesis": SLOPE_HYPOTHESIS,
            "slope_change_p_raw_one_sided": boot["beta_diff_p_increase"],   # PRIMARY slope test
            "slope_change_p_centered_one_sided": _centered_bootstrap_p(
                boot["diffs"], cond["beta_diff"], side="greater"),          # Item 3 (co-primary)
            # --- SLOPE, Family 2E: EXPLORATORY mirror, H0: Delta-beta >= 0 ------
            #     Decides ONLY the "contradicted" reading; never support for H3.
            "slope_decrease_p_raw_one_sided": boot["beta_diff_p_decrease"],
            "slope_decrease_p_centered_one_sided": _centered_bootstrap_p(
                boot["diffs"], cond["beta_diff"], side="less"),
            "slope_change_p_conditional_one_sided": cond["p_one_sided"],    # technical (tau known), SAME null as Family 2
            "slope_change_p_conditional_two_sided": cond["p_two_sided"],    # documented reference only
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
            "slope_hypothesis": SLOPE_HYPOTHESIS,
            "bootstrap_draws_valid": 0,
            "weak_identification_flag": True,
            "weak_identification_reason": f"estimation failed ({type(exc).__name__})",
            "weak_identification_hard": True,
        })
        for k in ("tau_hat", "tau_ci_low_cluster", "tau_ci_high_cluster", "existence_p_raw",
                  "beta_below", "beta_above", "beta_difference", "beta_difference_ci_low",
                  "beta_difference_ci_high", "slope_change_p_raw_one_sided",
                  "slope_change_p_centered_one_sided", "slope_decrease_p_raw_one_sided",
                  "slope_decrease_p_centered_one_sided", "level_jump_p_centered_two_sided",
                  "level_jump", "level_jump_se_conditional", "level_jump_ci_low",
                  "level_jump_ci_high", "level_jump_p_raw_two_sided", "level_jump_boot_mean",
                  "beta_below_boot_mean", "beta_above_boot_mean",
                  "tau_boot_sd", "tau_boot_iqr", "tau_boot_modal_share"):
            res[k] = float("nan")
        for k in ("n_below", "n_above", "counties_below", "counties_above", "tau_boot_n_distinct"):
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
    df: pd.DataFrame, q_col: str, n_boot: int, seed: int, out_dir: str,
) -> dict[str, dict[str, Any]]:
    """
    Estimate all three outcomes, apply the Holm families, classify each shape,
    and assign each H3 verdict. Family 1 = the three existence tests; Family 2 =
    the CONFIRMATORY one-sided slope-change tests (H0: Delta-beta <= 0) of the
    outcomes that pass Family 1; Family 2E = their EXPLORATORY downward mirror,
    corrected separately and never counted as support; Family 3 = the two-sided
    level-jump tests (Section 12). Writes one per-outcome regime panel parquet
    for the figure. Returns {outcome: result-dict}.
    """
    results: dict[str, dict[str, Any]] = {}
    for outcome in H3_OUTCOMES:
        print(f"\n  [{outcome}] estimating own threshold (n_boot={n_boot}) ...")
        sub, sample_meta = prepare_outcome_sample(df, outcome, q_col)
        r = estimate_outcome_h3(outcome, sub, q_col, n_boot, seed, sample_meta)
        results[outcome] = r
        if r["estimation_ok"]:
            print(f"      n={r['n_tracts']:,} counties={r['n_counties']:,} "
                  f"tau={fiar_ratio_to_pct(r['tau_hat']):.2f}%  "
                  f"existence p_raw={r['existence_p_raw']:.4f}  "
                  f"Delta-beta p(1s, up)={r['slope_change_p_raw_one_sided']:.4f}")
            panel = r.pop("_panel")
            for col in ("tau_hat", "tau_ci_low_cluster", "tau_ci_high_cluster",
                        "alpha_below", "alpha_above", "beta_below", "beta_above"):
                panel[col] = r[col]
            panel["outcome"], panel["spec"] = outcome, MODEL_SPECIFICATION
            panel.to_parquet(os.path.join(out_dir, THRESHOLD_H3_PANEL_TMPL.format(outcome=outcome)), index=False)
            # Per-draw bootstrap distribution (Task 2.1)
            boot_df = r.pop("_bootstrap")
            boot_df["outcome"], boot_df["spec"] = outcome, MODEL_SPECIFICATION
            boot_df.to_parquet(os.path.join(out_dir, THRESHOLD_H3_BOOTSTRAP_TMPL.format(outcome=outcome)), index=False)
            # Hansen objective profile over the trimmed grid (readout only). The
            # per-outcome scalars travel WITH the curve so the figure never has to
            # re-join it against the summary to know where tau_hat and the two
            # intervals sit, or which critical value the region was cut at.
            lr_df = r.pop("_lr_profile")
            lr_df["outcome"], lr_df["spec"] = outcome, MODEL_SPECIFICATION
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
            rd["outcome"], rd["spec"], rd["tau_hat"] = outcome, MODEL_SPECIFICATION, r["tau_hat"]
            rd.to_parquet(os.path.join(out_dir, THRESHOLD_H3_RESID_DIAG_TMPL.format(outcome=outcome)), index=False)
            rv = r.pop("_regime_vif")
            rv["spec"] = MODEL_SPECIFICATION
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

    # --- Family 2 (slope change, CONFIRMATORY): the null is the INEQUALITY
    #     H0: Delta-beta <= 0, so only a STEEPENING can reject it. CO-PRIMARY --
    #     Holm the plus-one p AND the null-recentred (centered) p over the same
    #     family; "supported" requires BOTH to reject at H3_ALPHA (agreement),
    #     and a disagreement is flagged (Item 3, per Leandra's "report both,
    #     require agreement" decision).
    #
    #     Family 2E (EXPLORATORY) is the same machinery on the mirror null
    #     H0: Delta-beta >= 0. It runs over the SAME membership and is Holm-
    #     corrected SEPARATELY -- pooling the two would double-count the same
    #     Delta-beta and quietly rebuild a two-sided test. It decides ONLY the
    #     "contradicted" reading and can never make H3 supported. ---
    supp = [o for o, r in results.items() if r["threshold_supported"]]

    def _holm_pair(raw_key: str, cent_key: str) -> Tuple[dict[str, float], dict[str, float]]:
        if not supp:
            return {}, {}
        return (holm_correction({o: results[o][raw_key] for o in supp}),
                holm_correction({o: results[o][cent_key] for o in supp}))

    slope_holm, slope_holm_cent = _holm_pair(
        "slope_change_p_raw_one_sided", "slope_change_p_centered_one_sided")
    down_holm, down_holm_cent = _holm_pair(
        "slope_decrease_p_raw_one_sided", "slope_decrease_p_centered_one_sided")
    for o, r in results.items():
        r["slope_hypothesis"] = SLOPE_HYPOTHESIS
        r["slope_change_p_holm_one_sided"] = slope_holm.get(o, float("nan"))
        r["slope_change_p_centered_holm_one_sided"] = slope_holm_cent.get(o, float("nan"))
        rej_plus = np.isfinite(r["slope_change_p_holm_one_sided"]) and r["slope_change_p_holm_one_sided"] < H3_ALPHA
        rej_cent = np.isfinite(r["slope_change_p_centered_holm_one_sided"]) and r["slope_change_p_centered_holm_one_sided"] < H3_ALPHA
        r["slope_change_methods_agree"] = bool(r["threshold_supported"] and (rej_plus == rej_cent))
        r["slope_change_supported"] = bool(r["threshold_supported"] and rej_plus and rej_cent)
        # Family 2E -- exploratory, same agreement rule, never support for H3.
        r["slope_decrease_p_holm_one_sided"] = down_holm.get(o, float("nan"))
        r["slope_decrease_p_centered_holm_one_sided"] = down_holm_cent.get(o, float("nan"))
        dn_plus = np.isfinite(r["slope_decrease_p_holm_one_sided"]) and r["slope_decrease_p_holm_one_sided"] < H3_ALPHA
        dn_cent = np.isfinite(r["slope_decrease_p_centered_holm_one_sided"]) and r["slope_decrease_p_centered_holm_one_sided"] < H3_ALPHA
        r["slope_decrease_methods_agree"] = bool(r["threshold_supported"] and (dn_plus == dn_cent))
        r["slope_change_contradicted"] = bool(r["threshold_supported"] and dn_plus and dn_cent
                                              and not r["slope_change_supported"])

    # --- Family 3 (level jump): Holm across the outcomes with a supported threshold ---
    _assign_level_jump_family(results)

    # Actual family sizes (Item 8): how many tests each Holm correction spanned.
    # Recorded so the CSV reader can reconstruct the adjustment; the existence
    # family spans the estimation-ok outcomes, the slope/level families span the
    # outcomes with a supported threshold.
    existence_family_size = len(exist_p)
    component_family_size = len(supp)   # families 2, 2E and 3 share membership
    for o, r in results.items():
        r["existence_family_size"] = existence_family_size
        r["slope_family_size"] = component_family_size   # also the size of Family 2E
        r["level_jump_family_size"] = component_family_size

    # --- shape + descriptive pattern + verdict ---
    for o, r in results.items():
        if r["estimation_ok"]:
            # shape_label: gated on significance (the statistical EVIDENCE).
            # Each direction is gated on its OWN adjusted p -- the upward label on
            # the confirmatory family, the downward label on the exploratory one.
            r["shape_label"] = classify_slope_shape(
                r["beta_below"], r["beta_above"],
                r["slope_change_p_holm_one_sided"], r["slope_decrease_p_holm_one_sided"])
            # pattern_label: the point-estimate PATTERN, no significance gate (Item 4).
            r["pattern_label"] = describe_slope_pattern(r["beta_below"], r["beta_above"])
        else:
            r["shape_label"] = "Insufficient data or estimation failed"
            r["pattern_label"] = "n/a"
        r["outcome_h3_verdict"] = assign_h3_verdict(
            r["estimation_ok"], r["threshold_supported"], r["slope_change_supported"],
            r.get("level_jump_supported", False),
            r.get("slope_change_contradicted", False), r.get("weak_identification_hard", False))
    return results


def build_h3_summary(results: dict[str, dict[str, Any]], mode: str, n_boot: int, seed: int) -> pd.DataFrame:
    """One canonical thesis-ready row per outcome (Section 9). Full-precision raw
    values are kept; human-readable companions (percent / percentage-point /
    per-0.1pp-FIAR) are appended so the reader never has to convert units.

    Slope columns are named for the SIDE of their test: the confirmatory family is
    one-sided (slope_change_p_*_one_sided, H0 in slope_hypothesis), its exploratory
    downward mirror is slope_decrease_p_*_one_sided, and only LEVEL JUMP keeps
    *_two_sided. A two-sided Delta-beta p, if ever wanted, is recoverable as
    min(1, 2*min(slope_change_p_raw_one_sided, slope_decrease_p_raw_one_sided))."""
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
            "n_before_completeness_filter": r.get("n_before_completeness_filter", 0),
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
            # --- SLOPE, Family 2 (CONFIRMATORY, one-sided): the null the column
            #     names refer to is spelled out in slope_hypothesis, so no reader
            #     has to infer the side.
            "slope_hypothesis": r.get("slope_hypothesis", SLOPE_HYPOTHESIS),
            "slope_change_p_raw_one_sided": r.get("slope_change_p_raw_one_sided", float("nan")),
            "slope_change_p_holm_one_sided": r.get("slope_change_p_holm_one_sided", float("nan")),
            # Item 3 (co-primary): the plus-one and null-recentred p are reported
            # TOGETHER (raw + Holm); "supported" requires BOTH to reject.
            "slope_change_p_centered_one_sided": r.get("slope_change_p_centered_one_sided", float("nan")),
            "slope_change_p_centered_holm_one_sided": r.get("slope_change_p_centered_holm_one_sided", float("nan")),
            "slope_change_methods_agree": r.get("slope_change_methods_agree", False),
            "slope_change_supported": r.get("slope_change_supported", False),
            # --- SLOPE, Family 2E (EXPLORATORY mirror, H0: delta_beta >= 0) ------
            #     Reported so that a clearly DOWNWARD shift can be stated as
            #     contradicting H3. Never support for H3, and corrected in its own
            #     Holm family (same membership, hence the same slope_family_size).
            "slope_hypothesis_mirror": SLOPE_HYPOTHESIS_MIRROR,
            "slope_decrease_p_raw_one_sided": r.get("slope_decrease_p_raw_one_sided", float("nan")),
            "slope_decrease_p_holm_one_sided": r.get("slope_decrease_p_holm_one_sided", float("nan")),
            "slope_decrease_p_centered_one_sided": r.get("slope_decrease_p_centered_one_sided", float("nan")),
            "slope_decrease_p_centered_holm_one_sided": r.get("slope_decrease_p_centered_holm_one_sided", float("nan")),
            "slope_decrease_methods_agree": r.get("slope_decrease_methods_agree", False),
            "slope_change_contradicted": r.get("slope_change_contradicted", False),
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
                               else ("contradicted (exploratory downward test)"
                                     if r.get("slope_change_contradicted")
                                     else "not statistically supported")),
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
            # The one-sided conditional p tests the SAME null as Family 2, as-if
            # tau were known; the two-sided one is kept as a reference only.
            "slope_change_p_conditional_one_sided": r.get("slope_change_p_conditional_one_sided", float("nan")),
            "slope_change_p_conditional_two_sided": r.get("slope_change_p_conditional_two_sided", float("nan")),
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
                 f"({', '.join(contradicted)}, exploratory downward test)." if contradicted else "")
        return f"H3 supported only for {', '.join(supported)}.{extra}{level_note}"
    if contradicted:
        # The confirmatory test is one-sided, so it can never produce this reading:
        # it comes from the EXPLORATORY mirror and the sentence has to say so.
        if len(contradicted) == 1:
            tail = ("but its slope change contradicts H3 -- the relationship flattens or reverses "
                    "above the threshold (exploratory downward test; the confirmatory one-sided "
                    "test can only fail to support H3, never contradict it).")
        else:
            tail = ("but the slope changes contradict H3 -- the relationships flatten or reverse "
                    "above the threshold (exploratory downward test; the confirmatory one-sided "
                    "test can only fail to support H3, never contradict it).")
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
    print( "   Controls           : none -- the primary model is bivariate "
           "(outcome on FIAR); conditioning is answered in 10b_SQ2_robustness.py)")
    print(f"   Clustering         : county5 (county-cluster bootstrap, {n_boot} draws)")
    print(f"   Model              : fully switching (spec={MODEL_SPECIFICATION}); every coefficient differs across regimes")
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
    print(f"   Slope hypothesis   : {SLOPE_HYPOTHESIS}")
    print( "                        DIRECTIONAL and CONFIRMATORY -- only a steepening can reject it. The opposite")
    print(f"                        direction is read from the EXPLORATORY mirror ({SLOPE_HYPOTHESIS_MIRROR}),")
    print( "                        which is Holm-corrected separately and never counts as support for H3.")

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
    print(f"\n4b. Test 2b: Does the slope STEEPEN above the threshold?  (outcome pp per +0.1pp FIAR; "
          f"CONFIRMATORY one-sided Delta-beta,")
    print(f"    {SLOPE_HYPOTHESIS}; CO-PRIMARY plus-one & centered p, "
          f"Holm across the {comp_fam} supported-threshold outcome(s))")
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
        ph = f"{r['slope_change_p_holm_one_sided']:.4f}"
        pc = f"{r.get('slope_change_p_centered_holm_one_sided', float('nan')):.4f}"
        evidence = _evidence(r, "slope_change_supported", "slope_change_methods_agree")
        print(f"   {o:<8} {b_lo:>+8.3f} {b_hi:>+8.3f} {d:>+8.3f} {ci:>20} {ph:>7} {pc:>7}  "
              f"{r.get('pattern_label', 'n/a')}  |  {evidence}")

    # 4c: the EXPLORATORY mirror. Printed separately, under its own heading, so it
    # can never be read as a second confirmatory result -- it exists only so that a
    # clearly downward shift is stated rather than silently filed under "not
    # supported", and it can never make H3 supported.
    print(f"\n4c. EXPLORATORY (not confirmatory): does the slope FLATTEN or reverse?  "
          f"({SLOPE_HYPOTHESIS_MIRROR};")
    print(f"    same CO-PRIMARY rule, Holm across the same {comp_fam} outcome(s) but a SEPARATE family)")
    print(f"   {'Outcome':<8} {'diff':>8} {'pH +1':>7} {'pH ctr':>7}  Reading")
    print("   " + "-" * 62)
    for o in H3_OUTCOMES:
        r = results[o]
        if not r["threshold_supported"]:
            print(f"   {o:<8} {'--':>8} {'--':>7} {'--':>7}  (threshold not supported)")
            continue
        d = slope_per_tenth_pp(r["beta_difference"])
        ph = f"{r.get('slope_decrease_p_holm_one_sided', float('nan')):.4f}"
        pc = f"{r.get('slope_decrease_p_centered_holm_one_sided', float('nan')):.4f}"
        if r.get("slope_change_contradicted"):
            reading = "downward shift supported -> H3 CONTRADICTED (exploratory)"
        elif not r.get("slope_decrease_methods_agree", True):
            reading = "p-methods DISAGREE -> not read"
        else:
            reading = "no clear downward shift"
        print(f"   {o:<8} {d:>+8.3f} {ph:>7} {pc:>7}  {reading}")

    print("\n5. H3 conclusion")
    for o in H3_OUTCOMES:
        print(f"   {o:<8}: {results[o]['outcome_h3_verdict']}")
    print(f"   OVERALL : {_overall_h3_conclusion(results)}")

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

    Built by core_io.stage_manifest, so every stage's manifest has ONE shape:
    `script`, `executed_utc`, a nested `environment` block, and a `git` block of
    {commit, branch, working_tree_dirty}. Manifests that disagree about the shape
    of their own provenance cannot be compared by a reader or a test.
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
    distribution and one LR profile per outcome + the household-burden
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
    # resolve_out_dirs). out_dir is the directory the per-outcome INTERMEDIATES
    # land in.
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
    print(f"Script started (mode={mode}, n_boot={n_boot}, spec={MODEL_SPECIFICATION}, FIAR=CBO/{q_col}).")
    if mode == "smoke":
        print("  *** SMOKE MODE: reduced bootstrap, outputs -> data/processed/smoke, NOT valid for inference. ***")

    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='3GB'")
        con.execute("SET threads=2")
        print(f"\n{'=' * 70}\nBase panel (national, baseline {BASELINE_YEAR})\n{'=' * 70}")
        df_base, _ = build_base_panel(proc_dir)
        print(f"\n{'=' * 70}\nOutcomes (CER/CDI/DII)\n{'=' * 70}")
        df, _ = assemble_outcomes(df_base, con, nfip_path)
        print(f"\n{'=' * 70}\nControls\n{'=' * 70}")
        df = build_controls(df, proc_dir)
    finally:
        con.close()

    df["weight"] = df["n_policies"].astype(float)
    df["cluster"] = df["county5"]

    print(f"\n{'=' * 70}\nSteps 1-3 -- own-threshold H3 pipeline (CER/CDI/DII)\n{'=' * 70}")
    results = run_h3_analysis(df, q_col, n_boot, RANDOM_SEED, out_dir)

    summary = build_h3_summary(results, mode, n_boot, RANDOM_SEED)
    # D-RULE: the citable tables and the manifest go to results_dir.
    summary_path = os.path.join(results_dir, THRESHOLD_H3_SUMMARY_FILENAME)
    summary.to_csv(summary_path, index=False)
    print(f"\nSaved {THRESHOLD_H3_SUMMARY_FILENAME} ({len(summary)} rows) to "
          f"{os.path.relpath(summary_path, base_dir)}")

    print_h3_summary(results, q_col, mode, n_boot)

    # --- Household translation: CER's tau_hat to the household level --------
    # The banner goes BEFORE the call because build_hbs_table() re-derives CER's
    # estimation sample through prepare_outcome_sample(), which logs its filters
    # the same way Steps 1-3 did. Under this header those lines read as what they
    # are -- the same sample being reconstructed -- instead of as fresh attrition.
    print(f"\n{'=' * 70}\nHousehold translation of CER's threshold "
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
        print("\nHousehold translation skipped: CER did not estimate, so there is no threshold to translate.")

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
        "mode": mode, "n_boot": n_boot, "seed": RANDOM_SEED, "spec": MODEL_SPECIFICATION,
        "weighting": WEIGHTING, "fiar_definition": "CBO", "q_col": q_col,
        "baseline_year": BASELINE_YEAR, "outcome_years": list(OUTCOME_YEARS),
        "trim_fraction": TRIM_FRACTION, "min_regime_frac": MIN_REGIME_FRAC,
        "grid_max_points": GRID_MAX_POINTS, "controls": [], "alpha": H3_ALPHA,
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
