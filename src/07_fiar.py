"""
07_FIAR.PY — Flood Insurance Affordability Ratio: tract-level computation
==========================================================================

INPUT
-----
  data/processed/nfip_sfh_analysis.parquet     produced by 03_nfip_filters_applied.py
  data/processed/acs_analysis_{YEAR}.parquet   produced by 06_acs_filters_applied.py
  Hardcoded B19013 median-income constants      ACS 1-yr and 5-yr, national/state
                                                level (1-year ACS robustness only)

OUTPUT
------
  data/processed/fiar_tract_{YEAR}.parquet
      Tract-level FIAR — one file per analysis year. Core output; all
      downstream scripts read from this.

  data/processed/fiar_national_percentiles.csv
      Policy-weighted national FIAR_median distribution (Step E) plus
      CBO- and Choi-analog equally-weighted medians for literature comparison.

  data/processed/fiar_robustness_oneyear.csv
      ACS 5-year vs. 1-year income robustness at national/state level (Robustness 1).

  data/processed/fiar_unmatched_tracts.csv
      Every tract dropped at Step D, labelled by cause (territory, CT reorg,
      suppressed income, tract-vintage mismatch). Used by 10_figures.py for
      the by-state mismatch figures.

  data/processed/fiar_panel_dispersion.csv
      Balanced-panel P90/P50 and P95/P50 of FIAR_median by RR2.0 stratum
      and year (Step G).

  data/processed/fiar_panel_dispersion_bootstrap.csv
      Cluster-bootstrap 95% CI and p-value for the year-over-year dispersion
      deltas, by stratum (Step G).

  data/processed/fiar_h2_state_rank_summary.csv
      Per-state, per-year: median national FIAR_median rank and FEMA NRI
      flood EAL (Step H).

  data/processed/fiar_h2_fl_az_rank_test.csv
      FL vs. AZ median-rank gap — bootstrap SE, 95% CI, p-value, by year
      (Step H, part 1).

  data/processed/fiar_h2_state_rank_eal_corr.csv
      51-state median rank vs. FEMA NRI flood EAL — Spearman rho and
      permutation p-value, by year (Step H, part 2).

  data/processed/fiar_h1_benchmark_test.csv
      Fully-implemented-year distribution vs. CBO/Choi benchmarks —
      point estimate, 95% CI, and one-sided p-value (Step I).

  data/processed/fiar_robustness_building_only.csv
      Building-only subsample (totalContentsInsuranceCoverage == 0):
      FIAR_median and FIAR_mean vs. full-sample equivalents — CBO/Choi-analog
      medians and policy-weighted P50/P90/P95, descriptive only (Robustness 2).

INDICATORS
----------
  FIAR_median  (D1)  = median_premium / median_hh_income  (B19013)
                       CBO (2017) analog — the main indicator this analysis
                       focuses on.
  FIAR_mean    (D1b) = mean_premium   / median_hh_income  (B19013)
                       Choi et al. (2024) analog.
  FIAR_k       (D2)  = mean_premium   / midpoint_k        (B19001, 16 brackets)

policyCost is the total out-of-pocket cost (calculated premium + reserve fund
assessment + federal policy fee + HFIAA surcharge), including any contents premium
where contents coverage was purchased. A building/contents premium split is not
available in the redacted data; share_with_contents documents the contents-coverage
rate per tract, and Robustness 2 (building-only subsample) is the robustness check.

STEPS
-----
  A+B  aggregate_year()
       Filter to policies in force during the analysis year
       (policyEffectiveDate <= 'Y-12-31' AND policyTerminationDate >= 'Y-01-01')
       and aggregate to tract level: n_policies, mean_premium, median_premium,
       share_with_contents, share_RR2, state identifiers.

  C    compute_per_year_passing_tracts() + main() (rescue applied inline)
       Minimum-policies filter (MIN_POLICIES_PER_TRACT from config; default 10).
       A tract is kept if it clears the threshold THIS year, OR if it clears it
       in ANY OTHER analysis year ("cross-year rescue" — a tract's inclusion in
       year Y can therefore depend on year Y+1's count). main() prints the rescue
       as its own explicitly-labelled line, separate from Filter C's removed/
       remaining count, so it never hides inside a single number.

  D    compute_fiar()
       Inner-join with ACS on fips11; compute FIAR_median, FIAR_mean, and the
       16 FIAR_k values. Tracts with no ACS match are dropped; diagnose_unmatched_-
       tracts() classifies the cause live on every run (territory, Connecticut's
       2022 county-equivalent reorg, suppressed/missing ACS income, or a genuine
       2010-vs-2020 tract-vintage mismatch).

  E    compute_national_percentiles()
       Policy-weighted national FIAR_median distribution and candidate percentile
       thresholds (FIAR_PERCENTILES from config). All states; no FL/AZ subsetting.

  ROB1 run_robustness_oneyear()
       ACS 1-year vs. 5-year income robustness at national and state level
       (ROBUSTNESS_STATES; default FL and AZ). ACS 1-year has no tract-level data,
       so this step operates on aggregate premium statistics only. Uses hardcoded
       B19013 constants for both vintages; produces a CBO/Choi benchmark comparison
       table.

  G    compute_panel_dispersion() + bootstrap_dispersion_test()
       H1 secondary check: restricts to the BALANCED PANEL (tracts present in BOTH
       years — stricter than Step C's cross-year rescue) and stratifies by tercile
       of share_RR2 binned on the EARLIER year. The earlier year is used because
       RR2.0 adoption is near-universal by the later year (little cross-tract
       variation left to stratify on), whereas the earlier year's share_RR2 still
       varies and proxies each tract's remaining exposure to further mechanical
       re-rating. Reports policy-weighted P90/P50 and P95/P50 by year and stratum;
       bootstrap_dispersion_test() supplies 95% CIs and p-values for the deltas.

  H    load_fema_nri_state_eal() + compute_state_rank_summary() +
       test_fl_az_rank_gap() + test_state_rank_eal_correlation()
       H2, tested independently per year (never pooled): ranks every tract within
       the national policy-weighted FIAR_median distribution (policy_weighted_-
       rank()) and takes each state's equal-tract-weighted median rank. Tests
       (1) whether FL's median rank exceeds AZ's (two-sample bootstrap on tract
       ranks) and (2) whether state median rank correlates positively with FEMA
       NRI flood EAL (CFLD+IFLD+TSUN, read directly from the raw NRI Census Tract
       CSV — same definition as 13_fema_nri_flood_risk.py, no run-order dependency)
       across 50 states + DC, via Spearman's rho with a permutation p-value. The
       LATER year is the headline; the EARLIER year is computed for completeness.

  I    test_benchmark_comparison()
       H1 primary test — the research question's headline answer: does the LATER
       year's (fully implemented) distribution sit above pre-reform benchmarks
       (CBO 2017 at 0.8%, Choi et al. 2024 at 1.0%)? Tests each benchmark's own
       equally-weighted-tract-median construction via a one-sample, one-sided
       bootstrap (one-sample because the benchmarks are fixed published scalars with
       no reported uncertainty). The 95% CI lower bound vs. the benchmark is the
       primary inferential quantity. Also reports policy-weighted P90/P50 and P95/P50
       with their own CIs, descriptively, to document upper-tail concentration.

  ROB2 compute_building_only_robustness()
       Re-runs Steps A–D on the building-only subsample
       (totalContentsInsuranceCoverage == 0), then compares FIAR_median and
       FIAR_mean metrics — CBO/Choi-analog equally-weighted medians and
       policy-weighted P50/P90/P95 — to the full-sample equivalents from Step I.
       Purely descriptive: the building-only subsample is non-representative by
       construction (households without contents coverage differ systematically in
       risk and income), so departures reflect both the contents-premium effect
       and selection.

HYPOTHESES
----------
  H1. Fully implemented risk-based pricing is associated with a policy-weighted
      FIAR_median distribution that departs systematically from pre-reform literature
      benchmarks (CBO 2017, Choi et al. 2024), especially through distributional
      dispersion and upper-tail burden concentrations that remain obscured in
      aggregate benchmark measures.
      → Primary test: Step I (one-sided bootstrap of equally-weighted tract median
        vs. each benchmark, 95% CI comparison).
      → Secondary check: Step G (P90/P50 and P95/P50 on the balanced panel, with
        cluster-bootstrap CI/p-value by RR2.0 stratum).

  H2. Arizona and Florida differ systematically in their policy-weighted
      FIAR_median distributions, reflecting how distinct flood-risk profiles
      translate into different affordability-burden patterns across NFIP-insured
      tracts.
      → Step H part 1: FL vs. AZ median-rank gap (two-sample bootstrap, per year).
      → Step H part 2: 51-state median rank vs. FEMA NRI flood EAL (Spearman rho,
        permutation test, per year). The LATER year is the headline.

RESEARCH QUESTION  (Steps E / I / H — LATER analysis year)
-----------------------------------------------------------
  "What is the post-RR2.0 distribution of household flood-insurance burden across
  U.S. census tracts under fully implemented risk-based pricing, how does it compare
  to pre-reform benchmarks, and where do Florida and Arizona locate within this
  distribution?"

  Answered by Step E (distribution), Step I (H1 benchmark comparison), and Step H
  (H2 FL/AZ location). Results are consolidated in the "RESEARCH QUESTION SUMMARY"
  block at the end of main(). Step G's 2023-vs-2024 dispersion check is a secondary
  H1 component (upper-tail concentration during the RR2.0 rollout).

AUDIT TRAIL
-----------
  All steps use apply_filter() + attrition_log + print_attrition_report() for a
  consistent, auditable record of what each filter removed and why.

  The "why" for unmatched tracts (Step D) and the sign of any year-over-year change
  in the analysis sample are computed fresh on every run — not hardcoded — because a
  hardcoded narrative went stale once already when the upstream NFIP/ACS extracts
  were regenerated and the unmatched-tract counts shifted.

LIMITATION
----------
  The redacted NFIP data carry no stable property identifier. A policy that renews
  mid-year is counted twice; one cancelled mid-year is still counted as in force for
  the period covered. These biases act in opposite directions and are inherent to the
  transactional data structure. The analysis is framed as policies-in-force at tract
  level, consistent with the proposal.
"""

# =============================================================
# IMPORTS
# =============================================================
import math
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import (
    YEARS,
    RAW_DATA_DIR,
    PROCESSED_DATA_DIR,
    MIN_POLICIES_PER_TRACT,
    FIAR_PERCENTILES,
)

import numpy as np
import pandas as pd
import duckdb

# =============================================================
# CONSTANTS
# =============================================================
# Literature benchmarks for comparison only — not inputs to the computation.
#
# CBO (2017): "The National Flood Insurance Program: Financial Soundness and
#   Affordability", p. 21.  Construction: tract median premium of primary SFH
#   policies divided by tract median income; tracts equally weighted (no
#   policy-weighting mentioned).  Analog column: FIAR_median = median_premium /
#   median_hh_income; comparable aggregate = equally-weighted tract median.
#   FIAR_median is the main indicator this analysis focuses on.
#
# Choi et al. (2024): Choi, J., Diffenbaugh, N. S., & Burke, M., "The effect of
#   flood exposure on insurance adoption among US households."  Construction: mean
#   premium / household median income (their terminology is imprecise;
#   tract mean premium over tract median income) is assumed.  They report a "calculated
#   national median cost burden of 1%" and use 1 % as a binary high/low cutoff.
#   Exact aggregation method (equal-weighted vs. policy-weighted) is not
#   documented in the paper and also not in Zenodo.  Analog column: FIAR_mean = mean_premium /
#   median_hh_income; comparable aggregate = equally-weighted tract median.
CBO_BENCHMARK:  float = 0.008   # [*] only change with a new source -- CBO (2017), p. 21
CHOI_BENCHMARK: float = 0.010   # [*] only change with a new source -- Choi et al. (2024); aggregation unclear
RANDOM_SEED:    int   = 42      # [~] freely adjustable -- affects bootstrap draws, not point estimates

# B19001 income-bracket column names (from 04_acs_data_load.py labels)
# mapped to their documented midpoints (USD).
# Open-ended brackets: < $10,000 → 5,000; $200,000+ → 250,000.
B19001_MIDPOINTS: dict[str, float] = {
    "hh_lt10k":     5_000.0,    # [*] open bracket -- midpoint assumption, common alt: 7_500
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
    "hh_200k_plus": 250_000.0,  # [*] open bracket -- midpoint assumption
}

B19001_COLS: list[str] = list(B19001_MIDPOINTS.keys())   # [-] derived -- do not edit

# Column names for the 16 FIAR_k output columns
FIAR_K_COLS: list[str] = [f"FIAR_{col}" for col in B19001_COLS]   # [-] derived -- do not edit

# Parquet filenames (relative to PROCESSED_DATA_DIR)
NFIP_ANALYSIS_FILENAME = "nfip_sfh_analysis.parquet"
ACS_ANALYSIS_FILENAME_TMPL = "acs_analysis_{year}.parquet"
FIAR_TRACT_FILENAME_TMPL = "fiar_tract_{year}.parquet"
FIAR_PERCENTILES_FILENAME = "fiar_national_percentiles.csv"
FIAR_ROBUSTNESS_FILENAME = "fiar_robustness_oneyear.csv"
FIAR_PANEL_DISPERSION_FILENAME = "fiar_panel_dispersion.csv"
FIAR_PANEL_DISPERSION_BOOTSTRAP_FILENAME = "fiar_panel_dispersion_bootstrap.csv"
FIAR_H2_STATE_RANK_FILENAME = "fiar_h2_state_rank_summary.csv"
FIAR_H2_FLAZ_TEST_FILENAME = "fiar_h2_fl_az_rank_test.csv"
FIAR_H2_CORR_FILENAME = "fiar_h2_state_rank_eal_corr.csv"
FIAR_H1_BENCHMARK_FILENAME = "fiar_h1_benchmark_test.csv"
FIAR_BUILDING_ONLY_FILENAME = "fiar_robustness_building_only.csv"
FIAR_COASTAL_INLAND_FILENAME = "fiar_coastal_inland_comparison.csv"

# Raw (pre-06-filter) ACS B19013 filename (relative to RAW_DATA_DIR). Used
# only by diagnose_unmatched_tracts() to tell apart "tract genuinely doesn't
# exist in this ACS vintage" (true 2010-vs-2020 boundary mismatch) from
# "tract exists in raw ACS but 06_acs_filters_applied.py dropped it for
# suppressed/missing median_hh_income" — two different causes that both look
# the same from inside acs_analysis_{year}.parquet alone.
ACS_RAW_INCOME_FILENAME_TMPL = "acs_B19013_{year}.parquet"
FIAR_UNMATCHED_FILENAME = "fiar_unmatched_tracts.csv"

# [~] ADJUSTABLE: to add a state to the Robustness 1 comparison, add an entry here
# first, then add the abbreviation to ROBUSTNESS_STATES below.
# B19013_001E median household income (USD) — Census Bureau published values.
# Source: Census Data API (api.census.gov/data/{year}/acs/{dataset}), queried 2026-06-16.
# 5-year vintages: 2023 = ACS 2019–2023; 2024 = ACS 2020–2024.
# 1-year vintages: single-year estimates (≥ 65,000 population geographies only).
# Keys: "National", then 2-letter state abbreviations for all 50 states + DC
_ACS_MEDIAN_INCOME: dict[str, dict[int, dict[str, float]]] = {
    #              ─── 2023 ──────────────────────────  ─── 2024 ──────────────────────────
    #              acs5           acs1                  acs5           acs1
    "National": {2023: {"acs5":  78_538, "acs1":  77_719}, 2024: {"acs5":  80_734, "acs1":  81_604}},
    # ── 50 states + DC — sorted A→Z by 2-letter abbreviation ────────────────────────────────
    "AK": {2023: {"acs5":  89_336, "acs1":  86_631}, 2024: {"acs5":  92_788, "acs1":  95_665}},
    "AL": {2023: {"acs5":  62_027, "acs1":  62_212}, 2024: {"acs5":  63_999, "acs1":  66_659}},
    "AR": {2023: {"acs5":  58_773, "acs1":  58_700}, 2024: {"acs5":  60_773, "acs1":  62_106}},
    "AZ": {2023: {"acs5":  76_872, "acs1":  77_315}, 2024: {"acs5":  79_964, "acs1":  81_486}},
    "CA": {2023: {"acs5":  96_334, "acs1":  95_521}, 2024: {"acs5":  99_122, "acs1": 100_149}},
    "CO": {2023: {"acs5":  92_470, "acs1":  92_911}, 2024: {"acs5":  95_470, "acs1":  97_113}},
    "CT": {2023: {"acs5":  93_760, "acs1":  91_665}, 2024: {"acs5":  95_781, "acs1":  96_049}},
    "DC": {2023: {"acs5": 106_287, "acs1": 108_210}, 2024: {"acs5": 109_870, "acs1": 109_707}},
    "DE": {2023: {"acs5":  82_855, "acs1":  81_361}, 2024: {"acs5":  84_954, "acs1":  87_534}},
    "FL": {2023: {"acs5":  71_711, "acs1":  73_311}, 2024: {"acs5":  74_568, "acs1":  77_735}},
    "GA": {2023: {"acs5":  74_664, "acs1":  74_632}, 2024: {"acs5":  77_353, "acs1":  79_991}},
    "HI": {2023: {"acs5":  98_317, "acs1":  95_322}, 2024: {"acs5": 100_389, "acs1": 100_745}},
    "IA": {2023: {"acs5":  73_147, "acs1":  71_433}, 2024: {"acs5":  75_059, "acs1":  75_501}},
    "ID": {2023: {"acs5":  74_636, "acs1":  74_942}, 2024: {"acs5":  77_800, "acs1":  81_166}},
    "IL": {2023: {"acs5":  81_702, "acs1":  80_306}, 2024: {"acs5":  83_390, "acs1":  83_211}},
    "IN": {2023: {"acs5":  70_051, "acs1":  69_477}, 2024: {"acs5":  71_957, "acs1":  71_959}},
    "KS": {2023: {"acs5":  72_639, "acs1":  70_333}, 2024: {"acs5":  74_275, "acs1":  75_514}},
    "KY": {2023: {"acs5":  62_417, "acs1":  61_118}, 2024: {"acs5":  63_726, "acs1":  64_526}},
    "LA": {2023: {"acs5":  60_023, "acs1":  58_229}, 2024: {"acs5":  60_756, "acs1":  60_986}},
    "MA": {2023: {"acs5": 101_341, "acs1":  99_858}, 2024: {"acs5": 103_960, "acs1": 104_828}},
    "MD": {2023: {"acs5": 101_652, "acs1":  98_678}, 2024: {"acs5": 103_678, "acs1": 102_905}},
    "ME": {2023: {"acs5":  71_773, "acs1":  73_733}, 2024: {"acs5":  74_733, "acs1":  76_442}},
    "MI": {2023: {"acs5":  71_149, "acs1":  69_183}, 2024: {"acs5":  72_875, "acs1":  72_389}},
    "MN": {2023: {"acs5":  87_556, "acs1":  85_086}, 2024: {"acs5":  89_062, "acs1":  87_117}},
    "MO": {2023: {"acs5":  68_920, "acs1":  68_545}, 2024: {"acs5":  70_702, "acs1":  71_589}},
    "MS": {2023: {"acs5":  54_915, "acs1":  54_203}, 2024: {"acs5":  56_447, "acs1":  59_127}},
    "MT": {2023: {"acs5":  69_922, "acs1":  70_804}, 2024: {"acs5":  72_509, "acs1":  75_340}},
    "NC": {2023: {"acs5":  69_904, "acs1":  70_804}, 2024: {"acs5":  72_388, "acs1":  73_958}},
    "ND": {2023: {"acs5":  75_949, "acs1":  76_525}, 2024: {"acs5":  76_657, "acs1":  77_871}},
    "NE": {2023: {"acs5":  74_985, "acs1":  74_590}, 2024: {"acs5":  76_475, "acs1":  76_376}},
    "NH": {2023: {"acs5":  95_628, "acs1":  96_838}, 2024: {"acs5":  99_031, "acs1":  99_782}},
    "NJ": {2023: {"acs5": 101_050, "acs1":  99_781}, 2024: {"acs5": 103_556, "acs1": 104_294}},
    "NM": {2023: {"acs5":  62_125, "acs1":  62_268}, 2024: {"acs5":  64_059, "acs1":  67_816}},
    "NV": {2023: {"acs5":  75_561, "acs1":  76_364}, 2024: {"acs5":  78_260, "acs1":  81_134}},
    "NY": {2023: {"acs5":  84_578, "acs1":  82_095}, 2024: {"acs5":  85_974, "acs1":  85_820}},
    "OH": {2023: {"acs5":  69_680, "acs1":  67_769}, 2024: {"acs5":  71_389, "acs1":  72_212}},
    "OK": {2023: {"acs5":  63_603, "acs1":  62_138}, 2024: {"acs5":  65_039, "acs1":  66_148}},
    "OR": {2023: {"acs5":  80_426, "acs1":  80_160}, 2024: {"acs5":  83_011, "acs1":  85_220}},
    "PA": {2023: {"acs5":  76_081, "acs1":  73_824}, 2024: {"acs5":  77_971, "acs1":  77_545}},
    "RI": {2023: {"acs5":  86_372, "acs1":  84_972}, 2024: {"acs5":  87_796, "acs1":  83_504}},
    "SC": {2023: {"acs5":  66_818, "acs1":  67_804}, 2024: {"acs5":  69_324, "acs1":  72_350}},
    "SD": {2023: {"acs5":  72_421, "acs1":  71_810}, 2024: {"acs5":  75_081, "acs1":  76_881}},
    "TN": {2023: {"acs5":  67_097, "acs1":  67_631}, 2024: {"acs5":  69_595, "acs1":  71_997}},
    "TX": {2023: {"acs5":  76_292, "acs1":  75_780}, 2024: {"acs5":  78_476, "acs1":  79_721}},
    "UT": {2023: {"acs5":  91_750, "acs1":  93_421}, 2024: {"acs5":  95_166, "acs1":  96_658}},
    "VA": {2023: {"acs5":  90_974, "acs1":  89_931}, 2024: {"acs5":  93_170, "acs1":  92_090}},
    "VT": {2023: {"acs5":  78_024, "acs1":  81_211}, 2024: {"acs5":  81_203, "acs1":  82_730}},
    "WA": {2023: {"acs5":  94_952, "acs1":  94_605}, 2024: {"acs5":  98_141, "acs1":  99_389}},
    "WI": {2023: {"acs5":  75_670, "acs1":  74_631}, 2024: {"acs5":  77_485, "acs1":  77_488}},
    "WV": {2023: {"acs5":  57_917, "acs1":  55_948}, 2024: {"acs5":  59_608, "acs1":  60_798}},
    "WY": {2023: {"acs5":  74_815, "acs1":  72_415}, 2024: {"acs5":  76_176, "acs1":  75_532}},
}

# States included in the Robustness 1 comparison.
# Default: FL (highest NFIP exposure, representing coastal states) and 
# AZ (representing inland states).
# To compare additional states, add their 2-letter abbreviation — any key in
# _ACS_MEDIAN_INCOME is valid (50 states + DC).
#
# NOTE: do not add "CT" here. Connecticut's 2022 county-equivalent reorg (8
# legacy counties -> 9 planning regions; see CT_LEGACY_COUNTY_FIPS below)
# means most of CT's NFIP tracts fail Step D's ACS match and are dropped
# before Robustness 1 ever sees them — the NFIP and ACS geographic codes for CT
# simply don't line up. Any "CT" result here would come from a small,
# geographically biased remainder of CT's true policy book, not a reliable
# state-level FIAR estimate.
# [~] PRIMARY ADJUSTMENT POINT: add any state abbreviation from _ACS_MEDIAN_INCOME here.
# Do NOT add "CT" -- see note above.
ROBUSTNESS_STATES: list[str] = ["FL", "AZ"]

# The 51 standard analysis states (50 states + DC) used by Step H's H2 test —
# derived from _ACS_MEDIAN_INCOME's own key set (minus "National") rather than
# a second hardcoded list, so the two can never drift apart. Same state
# universe as 14_nfip_flood_risk_distribution.py::US_STATES_AND_DC.
US_STATES_AND_DC: list[str] = sorted(k for k in _ACS_MEDIAN_INCOME if k != "National")  # [-] derived -- do not edit

# --- Step D unmatched-tract classification (see diagnose_unmatched_tracts) ---
# Territory state FIPS codes: ACS 5-year publishes no tract-level income
# estimates for these. American Samoa (60), Guam (66), N. Mariana Is. (69),
# Puerto Rico (72), U.S. Virgin Islands (78).
TERRITORY_STATE_FIPS: set[str] = {"60", "66", "69", "72", "78"}   # [-] Census definitions -- do not edit

# Connecticut's 8 legacy counties (FIPS 09001-09015: Fairfield, Hartford,
# Litchfield, Middlesex, New Haven, New London, Tolland, Windham). The Census
# Bureau replaced these with 9 "Connecticut Planning Regions" (09110-09190)
# as the official county-equivalent geography for 2020-Census-boundary
# products (effective vintage 2022+); NFIP rows still geocoded to a legacy
# county FIPS cannot match the ACS tract universe used here — a county-level
# vintage break, distinct from the tract-level 2010-vs-2020 mismatch.
# Verified 2026-06-19: every non-territory unmatched tract with an otherwise
# unrecognised county prefix decomposes into exactly these 8 codes.
CT_LEGACY_COUNTY_FIPS: set[str] = {   # [-] CT-specific geography fix -- do not edit
    "09001", "09003", "09005", "09007", "09009", "09011", "09013", "09015",
}

# Type alias for the attrition log: (filter_id, description, n_removed, n_remaining)
AttritionLog = list[tuple[str, str, int, int]]


# =============================================================
# HELPERS  (pattern mirrors 03_nfip_filters_applied.py / 06_acs_filters_applied.py)
# =============================================================

def apply_filter(
    df: pd.DataFrame,
    mask: "pd.Series[bool]",
    filter_id: str,
    description: str,
    attrition_log: AttritionLog,
) -> pd.DataFrame:
    """
    Apply *mask* to *df*, log attrition, and print a summary line.

    Parameters
    ----------
    df : pd.DataFrame
        Current working dataset.
    mask : pd.Series
        Boolean mask — True = row is retained.
    filter_id : str
        Unique filter identifier (e.g. "C", "D").
    description : str
        Short human-readable description of the filter criterion.
    attrition_log : AttritionLog
        Mutable list; each call appends a (filter_id, description,
        n_removed, n_remaining) tuple.

    Returns
    -------
    pd.DataFrame
        Filtered dataset.
    """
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
    """Print the full attrition report table to stdout."""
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
              f"{pct_removed:>10.2f}% {remaining:>12,} {pct_remaining:>10.2f}%")
    print(f"  {'-' * 96}")
    total_removed = n_start - n_final
    print(f"  {'Total':<8} {'':<50} {total_removed:>10,} "
          f"{100 * total_removed / n_start if n_start else 0:>10.2f}% "
          f"{n_final:>12,} {100 * n_final / n_start if n_start else 0:>10.2f}%")
    print(f"{'=' * w}")


# =============================================================
# STEPS A + B — in-force filter and tract-level aggregation
# =============================================================

def aggregate_year(
    con: duckdb.DuckDBPyConnection,
    nfip_path: str,
    year: int,
    building_only: bool = False,
) -> pd.DataFrame:
    """
    Steps A and B: filter to policies in force during *year* and aggregate
    to census-tract level.

    A policy is in force in year Y iff:
        policyEffectiveDate <= 'Y-12-31' AND policyTerminationDate >= 'Y-01-01'
    (same logic as the pre-filter in 00_nfip_data_load.py).

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Active DuckDB connection.
    nfip_path : str
        Absolute path to nfip_sfh_analysis.parquet.
    year : int
        Analysis year.
    building_only : bool
        If True, restrict to policies where totalContentsInsuranceCoverage == 0
        (building-only policies; contents coverage not purchased). Used by
        Robustness 2 — see compute_building_only_robustness().

    Returns
    -------
    pd.DataFrame
        One row per census tract with columns: fips11, propertyState,
        state_fips, n_policies, mean_premium, median_premium,
        share_with_contents, share_RR2, analysis_year.
    """
    contents_filter = "AND totalContentsInsuranceCoverage = 0" if building_only else ""
    query = f"""
    SELECT
        censusTract                                          AS fips11,
        -- MODE, not ARBITRARY: 71 tracts nationally carry more than one
        -- distinct propertyState value across their policy rows (source-data
        -- entry errors — verified 2026-06-24). In 69/71 tracts MODE correctly
        -- picks the FIPS-confirmed majority state. The 2 remaining tracts
        -- (20015020101, 17031828506) have no clear majority but are harmless:
        -- state_fips is re-derived from the fips11 FIPS prefix in compute_fiar()
        -- (Step D), so downstream analysis never relies on this MODE value.
        -- ARBITRARY is non-deterministic and was observed to flip between runs.
        MODE(propertyState)                                  AS propertyState,
        LEFT(censusTract, 2)                                 AS state_fips,
        -- NOTE: if censusTract is stored as a numeric type (int64/float64) in
        -- the NFIP parquet file, LEFT() casts to VARCHAR without zero-padding,
        -- so LEFT(6037204500, 2) = '60' instead of the correct '06' for CA.
        -- state_fips is therefore re-derived from the normalised fips11 column
        -- in compute_fiar() (Step D) after zero-padding is applied.
        COUNT(*)                                             AS n_policies,
        AVG(policyCost)                                      AS mean_premium,
        MEDIAN(policyCost)                                   AS median_premium,
        SUM(CASE WHEN totalContentsInsuranceCoverage > 0
                 THEN 1.0 ELSE 0.0 END) / COUNT(*)          AS share_with_contents,
        -- Share of in-force policies rated under NFIP Risk Rating 2.0
        -- (rateMethod = 'RatingEngine'; see 02_nfip_quality_check.py). Used by
        -- Step G to stratify the H1 dispersion check and rule out RR2.0's
        -- known mechanical re-rating of upper-tail premiums as the sole driver.
        SUM(CASE WHEN rateMethod = 'RatingEngine'
                 THEN 1.0 ELSE 0.0 END) / COUNT(*)          AS share_RR2,
        {year}                                               AS analysis_year
    FROM read_parquet('{nfip_path}')
    WHERE policyEffectiveDate  <= '{year}-12-31'
      AND policyTerminationDate >= '{year}-01-01'
      {contents_filter}
    GROUP BY censusTract
    ORDER BY censusTract
    """
    df = con.execute(query).df()
    label = " (building-only)" if building_only else ""
    print(f"  Year {year}{label}: {len(df):,} tracts, "
          f"{int(df['n_policies'].sum()):,} in-force policies")
    return df


# =============================================================
# STEP C — minimum-policies filter, with an explicit cross-year rescue
# =============================================================

def compute_per_year_passing_tracts(
    df_tracts_by_year: dict[int, pd.DataFrame],
    min_policies: int,
) -> dict[int, set[str]]:
    """
    Step C support: for each year, which tracts clear the minimum-policies
    threshold ON THEIR OWN (no cross-year information involved yet).

    This is deliberately split from the "cross-year rescue" applied in
    main(): a tract that fails its OWN year's threshold is still retained
    if it clears the threshold in a DIFFERENT analysis year — i.e. a
    tract's presence in year Y's analysis sample can depend on year Y+1's
    data. That is easy to miss if it is folded silently into one filter, so
    main() applies it as a clearly separate, explicitly-labelled step
    ("Cross-year rescue") printed right after Filter C, never merged into
    Filter C's own removed/remaining count.

    Parameters
    ----------
    df_tracts_by_year : dict[int, pd.DataFrame]
        Mapping year -> raw tract aggregate from Steps A+B (aggregate_year()),
        each with fips11 and n_policies columns.
    min_policies : int
        Minimum in-force policies per tract per year (MIN_POLICIES_PER_TRACT).

    Returns
    -------
    dict[int, set[str]]
        Mapping year -> fips11 codes with n_policies >= min_policies in
        THAT year alone.
    """
    passing_by_year: dict[int, set[str]] = {}
    for year, df in df_tracts_by_year.items():
        passing = set(df.loc[df["n_policies"] >= min_policies, "fips11"])
        print(f"  Year {year}: {len(passing):,} tracts pass >= {min_policies} policies on their own")
        passing_by_year[year] = passing
    return passing_by_year


# =============================================================
# STEP D — ACS join and FIAR computation
# =============================================================

def diagnose_unmatched_tracts(
    df_unmatched: pd.DataFrame,
    raw_acs_fips: set[str],
    year: int,
) -> pd.DataFrame:
    """
    Step D support: classify *why* each tract in df_unmatched has no ACS
    match, checked directly against the data on every run.

    Four confirmed causes (see TERRITORY_STATE_FIPS / CT_LEGACY_COUNTY_FIPS
    for details), tested in this order so each tract is counted once:
      1. territory   — state FIPS is a US territory (no ACS tract income data).
      2. ct_reorg    — county FIPS is one of CT's 8 legacy counties, replaced
                        in the ACS tract universe by 9 planning regions.
      3. suppressed  — the 11-digit tract DOES exist in the RAW (pre-06-filter)
                        ACS extract (raw_acs_fips), but 06_acs_filters_applied.py
                        dropped it because median_hh_income was suppressed/NaN.
                        Not a geography mismatch at all — checked explicitly so
                        it is never folded into "vintage" by mistake.
      4. vintage     — the tract is absent even from raw_acs_fips, but its
                        5-digit county prefix IS present there: a genuine
                        2010-vs-2020 Census tract boundary mismatch (the tract
                        ID itself was never published under this ACS vintage).
    Any remainder ("other") is a tract whose non-match is not explained by
    the above; printed as a warning rather than silently absorbed — the
    2026-06-19 production run found zero of these.

    Parameters
    ----------
    df_unmatched : pd.DataFrame
        Rows of the tract aggregate that failed the ACS fips11 match
        (fips11, n_policies columns required).
    raw_acs_fips : set[str]
        The set of ACS fips11 codes in the RAW acs_B19013_{year}.parquet —
        i.e. BEFORE 06_acs_filters_applied.py's median_hh_income filter.
        Distinguishes "tract never existed in this ACS vintage" (vintage)
        from "tract existed but was filtered out downstream" (suppressed) —
        a plain ACS-analysis fips11 set alone cannot tell these apart, since
        both look identical (just absent) from inside acs_analysis_{year}.parquet.
    year : int
        Analysis year (for the printed label, and an added "year" column).

    Returns
    -------
    pd.DataFrame
        A copy of df_unmatched with two columns added: "category" (one of
        "territory", "ct_reorg", "suppressed", "vintage", "other") and
        "year". Persisted by main() to fiar_unmatched_tracts.csv — e.g. for
        the by-state mismatch figures in 10_figures.py — so this
        classification doesn't live only in console output.
    """
    if df_unmatched.empty:
        df_empty = df_unmatched.copy()
        df_empty["category"] = pd.Series(dtype="object")
        df_empty["year"]     = pd.Series(dtype="int64")
        return df_empty

    state_fips       = df_unmatched["fips11"].str[:2]
    county5          = df_unmatched["fips11"].str[:5]
    raw_acs_counties = {f[:5] for f in raw_acs_fips}

    is_territory  = state_fips.isin(TERRITORY_STATE_FIPS)
    is_ct_reorg   = (~is_territory) & county5.isin(CT_LEGACY_COUNTY_FIPS)
    is_suppressed = (~is_territory) & (~is_ct_reorg) & df_unmatched["fips11"].isin(raw_acs_fips)
    is_vintage     = (~is_territory) & (~is_ct_reorg) & (~is_suppressed) & county5.isin(raw_acs_counties)
    is_other      = ~(is_territory | is_ct_reorg | is_suppressed | is_vintage)

    categories = [
        ("territory",  "Territory (AS/GU/MP/PR/VI)",                       is_territory),
        ("ct_reorg",   "CT county reorg (8 counties -> 9 regions)",         is_ct_reorg),
        ("suppressed", "ACS income suppressed (exists in raw ACS)",         is_suppressed),
        ("vintage",    "Tract-vintage mismatch (2010 vs 2020 boundaries)",  is_vintage),
        ("other",      "Other/unexplained",                                 is_other),
    ]
    df_classified = df_unmatched.copy()
    df_classified["category"] = np.select(
        [is_territory, is_ct_reorg, is_suppressed, is_vintage, is_other],
        ["territory", "ct_reorg", "suppressed", "vintage", "other"],
        default="other",
    )
    df_classified["year"] = year

    print(f"    Why these {len(df_unmatched):,} tracts have no ACS match ({year}):")
    n_other = 0
    for key, label, mask in categories:
        n   = int(mask.sum())
        pol = int(df_unmatched.loc[mask, "n_policies"].sum())
        if key == "other":
            n_other = n
        if n or key != "other":
            print(f"      {label:<50} {n:>6,} tracts  {pol:>9,} policies")
    if n_other:
        print(f"      WARNING: {n_other:,} unmatched tracts have no confirmed "
              f"cause — investigate before trusting Step D's drop as fully explained.")
    return df_classified


def verify_vintage_orphan_hypothesis(df_unmatched_all: pd.DataFrame) -> None:
    """
    Diagnostic: verify the re-geocoding (vintage-mismatch) hypothesis by pivoting
    the combined unmatched-tract table across both analysis years.

    Two conditions together confirm that "vintage" orphans arise from FEMA
    re-geocoding policies from 2010 to 2020 Census tract boundaries (rather
    than random churn):
      1. The same tract-IDs appear as vintage-category orphans in BOTH years
         (>= 99% overlap expected if the cause is a fixed boundary mismatch).
      2. Per-tract policy counts in the stable overlap collapse from the earlier
         to the later year — consistent with policies migrating to new 2020-
         boundary GEOIDs as FEMA re-geocodes them on renewal/re-write.

    Prints a structured diagnostic to stdout; no return value (the underlying
    df_unmatched_all CSV is already saved by main() for follow-up analysis).
    """
    print("\n--- VINTAGE-ORPHAN TRACT HYPOTHESIS VERIFICATION ---")
    vintage = df_unmatched_all[df_unmatched_all["category"] == "vintage"].copy()

    years_present = sorted(vintage["year"].unique())
    if len(years_present) < 2:
        print(f"  Only {len(years_present)} year(s) of vintage orphans — cannot pivot.")
        return

    y0, y1 = years_present[0], years_present[-1]
    tracts_y0 = set(vintage.loc[vintage["year"] == y0, "fips11"])
    tracts_y1 = set(vintage.loc[vintage["year"] == y1, "fips11"])

    overlap  = tracts_y0 & tracts_y1
    only_y0  = tracts_y0 - tracts_y1
    only_y1  = tracts_y1 - tracts_y0
    pct_overlap = 100 * len(overlap) / max(len(tracts_y0), 1)

    print(f"  Vintage-orphan tracts {y0}:          {len(tracts_y0):>6,}")
    print(f"  Vintage-orphan tracts {y1}:          {len(tracts_y1):>6,}")
    print(f"  In BOTH years (stable overlap):       {len(overlap):>6,}  ({pct_overlap:.1f}% of {y0})")
    print(f"  Only in {y0}:                        {len(only_y0):>6,}")
    print(f"  Only in {y1}:                        {len(only_y1):>6,}")

    # Policy collapse in the stable overlap set
    v0 = vintage[(vintage["year"] == y0) & vintage["fips11"].isin(overlap)]
    v1 = vintage[(vintage["year"] == y1) & vintage["fips11"].isin(overlap)]
    pol0, pol1 = int(v0["n_policies"].sum()), int(v1["n_policies"].sum())
    med0, med1 = float(v0["n_policies"].median()), float(v1["n_policies"].median())
    pct_change = 100 * (pol1 - pol0) / pol0 if pol0 else float("nan")

    print(f"\n  Per-tract policy counts — stable overlap ({len(overlap):,} tracts):")
    print(f"    {y0}: total = {pol0:>9,}  median per-tract = {med0:.0f}")
    print(f"    {y1}: total = {pol1:>9,}  median per-tract = {med1:.0f}")
    print(f"    Change: {pol1 - pol0:>+9,}  ({pct_change:+.1f}%)")

    cond1 = len(overlap) > len(only_y0)   # majority of y0 orphans are stable
    cond2 = pol1 < pol0                   # any policy-count decline
    cond3 = len(only_y1) == 0            # no new orphans appeared in y1
    if cond1 and cond2:
        stability = "CONFIRMED" if cond3 else "PARTIALLY CONFIRMED"
        print(f"\n  CONCLUSION: Re-geocoding hypothesis {stability}.")
        print(f"    {len(overlap):,} of {len(tracts_y0):,} y0 orphans ({pct_overlap:.1f}%) are stable "
              f"across both years (condition 1 ✓).")
        print(f"    Policy counts declined by {abs(pct_change):.1f}% in the stable set (condition 2 ✓).")
        if not cond3:
            print(f"    WARNING: {len(only_y1):,} new orphan tracts appeared in {y1} (condition 3 ✗).")
            print(f"    New orphans are unexpected under pure re-geocoding — investigate only_y1.")
        print(f"    Consistent with FEMA re-geocoding 2010-GEOID policies to 2020 boundaries.")
        print(f"    Remedy: crosswalk via the 2020<->2010 Census Tract Relationship File before drop.")
    else:
        print(f"\n  CONCLUSION: Pattern does not clearly confirm re-geocoding hypothesis.")
        print(f"    Stable overlap: {len(overlap):,}/{len(tracts_y0):,} (cond1={'✓' if cond1 else '✗'}),  "
              f"policy change={pct_change:+.1f}% (cond2={'✓' if cond2 else '✗'}),  "
              f"new orphans in {y1}={len(only_y1):,} (cond3={'✓' if cond3 else '✗'})")


def compute_fiar(
    df_tract: pd.DataFrame,
    acs_path: str,
    raw_acs_income_path: str,
    year: int,
    attrition_log: AttritionLog,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Step D: inner-join the tract aggregate with the ACS analysis file, then
    compute FIAR_median (D1), FIAR_mean (D1b), and the 16 FIAR_k values (D2).

    Currency/vintage matching is correct by construction:
      year 2023 → acs_analysis_2023 (ACS 2019–2023, 2023 USD)
      year 2024 → acs_analysis_2024 (ACS 2020–2024, 2024 USD)

    Inner join: tracts with no ACS match are dropped. WHY a given tract is
    unmatched is classified live by diagnose_unmatched_tracts() below — see
    its docstring for the four confirmed causes — rather than asserted here,
    since a hardcoded count went stale once already when the upstream
    NFIP/ACS extracts were regenerated.

    Parameters
    ----------
    df_tract : pd.DataFrame
        Tract-level aggregate (from Step C).
    acs_path : str
        Absolute path to acs_analysis_{year}.parquet.
    raw_acs_income_path : str
        Absolute path to the RAW acs_B19013_{year}.parquet (before
        06_acs_filters_applied.py's median_hh_income filter) — passed
        through to diagnose_unmatched_tracts() to tell a genuine
        2010-vs-2020 tract-vintage mismatch apart from a tract that exists
        in this ACS vintage but was dropped for suppressed income.
    year : int
        Analysis year (for the attrition-log description).
    attrition_log : AttritionLog
        Mutable attrition log; one entry is appended.

    Returns
    -------
    tuple[pd.DataFrame, pd.DataFrame]
        (df_fiar, df_unmatched) — df_fiar is the tract-level DataFrame with
        FIAR columns added (one row per matched tract); df_unmatched is the
        classified output of diagnose_unmatched_tracts() (one row per
        dropped tract, with its "category" and "year").
    """
    # Load only the columns needed from ACS (all 50 states + DC)
    acs_cols = ["fips11", "median_hh_income"] + B19001_COLS + ["hh_total"]
    df_acs = pd.read_parquet(acs_path, columns=acs_cols)

    # Defensive normalisation: zero-pad both FIPS columns to 11 characters.
    # In the FEMA NFIP parquet file censusTract is stored as a string and is
    # already 11 digits, so this is a no-op in practice.  The two steps below
    # guard against edge cases where the column might be int64 (drops the
    # leading zero for states 01–09) or float64 (appends ".0"):
    #   int64   6037204500   → str() → "6037204500"   → zfill(11) → "06037204500"
    #   float64 6037204500.0 → str() → "6037204500.0" → split(".")[0] → zfill(11) → "06037204500"
    # Verified 2026-06-16: diagnostic confirmed len=11 for all NFIP tracts; the
    # normalisation made no change to Filter D counts.
    df_tract["fips11"] = df_tract["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    df_acs["fips11"]   = df_acs["fips11"].astype(str).str.split(".").str[0].str.zfill(11)

    # Re-derive state_fips from the normalised fips11 (the DuckDB query computed
    # state_fips as LEFT(censusTract, 2) on a numeric column, which gives wrong
    # results for states 01–09; re-deriving here corrects the output parquet).
    df_tract["state_fips"] = df_tract["fips11"].str[:2]

    # Capture the unmatched rows BEFORE filtering (apply_filter discards them),
    # apply the drop, then explain it: the action ("removed N") prints first,
    # immediately followed by the indented "why" breakdown for that N — so the
    # console reads cause-and-effect in order, not the reverse. The FIPS format
    # itself is correct (all len=11 after the normalisation above);
    # diagnose_unmatched_tracts classifies what's left.
    acs_fips     = set(df_acs["fips11"])
    is_matched   = df_tract["fips11"].isin(acs_fips)
    df_unmatched = df_tract.loc[~is_matched]

    df_tract = apply_filter(
        df_tract, is_matched,
        "D", "no ACS match (territory/CT/income/vintage)",
        attrition_log,
    )
    raw_income = pd.read_parquet(raw_acs_income_path, columns=["fips11"])
    raw_acs_fips = set(raw_income["fips11"].astype(str).str.split(".").str[0].str.zfill(11))
    df_unmatched = diagnose_unmatched_tracts(df_unmatched, raw_acs_fips, year)

    # Guard: duplicate fips11 in df_acs would silently multiply rows on merge.
    dup = df_acs["fips11"].duplicated().sum()
    if dup:
        raise ValueError(f"df_acs has {dup} duplicate fips11 values for year {year}")
    # Inner join is now safe (all remaining fips11 have an ACS match)
    df = df_tract.merge(df_acs, on="fips11", how="inner")

    # D1: FIAR_median = median_premium / median_hh_income — CBO (2017) analog.
    # CBO uses tract median premium (not mean) and equally weights tracts nationally.
    # This is the main indicator the rest of the analysis focuses on.
    df["FIAR_median"] = df["median_premium"] / df["median_hh_income"]

    # D1b: FIAR_mean = mean_premium / median_hh_income (B19013) — Choi et al. (2024) analog
    df["FIAR_mean"] = df["mean_premium"] / df["median_hh_income"]

    # D2: FIAR_k = mean_premium / midpoint_k  (B19001, 16 income brackets)
    for col, midpoint in B19001_MIDPOINTS.items():
        df[f"FIAR_{col}"] = df["mean_premium"] / midpoint

    return df, df_unmatched


# =============================================================
# STEP E — national policy-weighted distribution and percentiles
# =============================================================

def policy_weighted_quantiles(
    fiar: np.ndarray,
    weights: np.ndarray,
    quantiles: list[float],
) -> list[float]:
    """
    Compute policy-weighted quantiles of *fiar*, using *weights* (n_policies)
    to weight each tract's contribution.

    Tracts with NaN FIAR or non-positive weight are excluded.

    Parameters
    ----------
    fiar : np.ndarray
        Per-tract FIAR_median values.
    weights : np.ndarray
        Per-tract policy counts (n_policies).
    quantiles : list of float
        Quantile levels, e.g. [50, 75, 90, 95] (in percent).

    Returns
    -------
    list of float
        Quantile values in the same order as *quantiles*.
    """
    valid = np.isfinite(fiar) & np.isfinite(weights) & (weights > 0)
    fiar    = fiar[valid]
    weights = weights[valid]

    sorter  = np.argsort(fiar)
    fiar    = fiar[sorter]
    weights = weights[sorter]

    # Midpoint-based cumulative proportion for smooth interpolation.
    # cumulative weight at the MIDPOINT of each tract's weight interval.
    cum      = np.cumsum(weights)
    cum_mid  = (cum - 0.5 * weights) / cum[-1]

    return [float(np.interp(q / 100.0, cum_mid, fiar)) for q in quantiles]


def policy_weighted_rank(fiar: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """
    For each tract, its own percentile rank (0-100) within the policy-
    weighted national distribution formed by ALL valid (fiar, weights) pairs
    — the inverse of policy_weighted_quantiles(): that function answers
    "what FIAR value sits at quantile q"; this answers "what quantile does
    THIS tract's own FIAR value sit at". Uses the same midpoint-of-weight-
    interval convention, so a tract exactly at the policy-weighted P90 gets
    rank ~90 from either function. Used by Step H (H2) to rank every tract
    within the national distribution before summarising by state.

    Parameters
    ----------
    fiar : np.ndarray
        Per-tract FIAR_median values (or any other ratio to rank).
    weights : np.ndarray
        Per-tract policy counts (n_policies).

    Returns
    -------
    np.ndarray
        Same shape as *fiar*. NaN where fiar/weights are invalid (NaN FIAR
        or non-positive weight) — that tract is excluded from the national
        distribution it would otherwise be ranked within.
    """
    rank  = np.full(fiar.shape, np.nan, dtype=float)
    valid = np.isfinite(fiar) & np.isfinite(weights) & (weights > 0)
    v_fiar, v_w = fiar[valid], weights[valid]

    sorter   = np.argsort(v_fiar)
    w_sorted = v_w[sorter]
    cum      = np.cumsum(w_sorted)
    cum_mid  = (cum - 0.5 * w_sorted) / cum[-1]

    valid_ranks = np.empty_like(cum_mid)
    valid_ranks[sorter] = cum_mid * 100.0
    rank[valid] = valid_ranks
    return rank


def compute_national_percentiles(
    df_fiar: pd.DataFrame,
    year: int,
) -> dict[str, object]:
    """
    Step E: compute the national distribution of FIAR_median (policy-weighted)
    and literature-comparable aggregates, and return a row dict for
    fiar_national_percentiles.csv.

    Parameters
    ----------
    df_fiar : pd.DataFrame
        Tract-level FIAR DataFrame from Step D.
    year : int
        Analysis year.

    Returns
    -------
    dict
        One record: year, P{q} for FIAR_median (policy-weighted),
        CBO/Choi equally-weighted medians, n_policies_total, n_tracts.
    """
    fiar    = df_fiar["FIAR_median"].to_numpy(dtype=float)
    weights = df_fiar["n_policies"].to_numpy(dtype=float)

    pct_values = policy_weighted_quantiles(fiar, weights, FIAR_PERCENTILES)

    # Equally-weighted tract medians for literature comparison
    # CBO (2017): median_premium / median_hh_income, equal-weighted across tracts
    cbo_ew_p50  = float(np.nanmedian(df_fiar["FIAR_median"].to_numpy(dtype=float)))
    # Choi et al. (2024): mean_premium / median_hh_income, equal-weighted
    # (their exact aggregation is undocumented; equally-weighted median is our best analog)
    choi_ew_p50 = float(np.nanmedian(df_fiar["FIAR_mean"].to_numpy(dtype=float)))

    row: dict[str, object] = {"year": year}
    for q, val in zip(FIAR_PERCENTILES, pct_values):
        row[f"P{q}"] = round(val, 6)
    row["FIAR_cbo_ew_median"]  = round(cbo_ew_p50,  6)
    row["FIAR_choi_ew_median"] = round(choi_ew_p50, 6)
    row["n_policies_total"]    = int(df_fiar["n_policies"].sum())
    row["n_tracts"]            = len(df_fiar)

    p50 = pct_values[FIAR_PERCENTILES.index(50)] if 50 in FIAR_PERCENTILES else float("nan")

    print(f"\n  Literature-comparable aggregates ({year}):")
    print(f"    CBO-analog  (median_prem / median_inc, equal-weighted median): "
          f"{cbo_ew_p50:.4f} ({100*cbo_ew_p50:.2f}%)  "
          f"[CBO 2017 benchmark: {100*CBO_BENCHMARK:.1f}%]")
    print(f"    Choi-analog (mean_prem   / median_inc, equal-weighted median): "
          f"{choi_ew_p50:.4f} ({100*choi_ew_p50:.2f}%)  "
          f"[Choi 2024 benchmark: {100*CHOI_BENCHMARK:.1f}%; aggregation unclear in paper]")
    print(f"\n  Policy-weighted national distribution of FIAR_median ({year}):")
    for q, val in zip(FIAR_PERCENTILES, pct_values):
        print(f"    P{q:<2}: {val:.4f} ({100*val:.2f}%)")
    print(f"    (policy-weighted P50: {p50:.4f} = {100*p50:.2f}%)")

    return row


# =============================================================
# ROBUSTNESS 1 — 1-year ACS income denominator
# =============================================================

def run_robustness_oneyear(
    df_fiar_by_year: dict[int, pd.DataFrame],
) -> pd.DataFrame:
    """
    Robustness 1: compare FIAR computed with 5-year vs. 1-year ACS income denominator
    at national and state level (states controlled by ROBUSTNESS_STATES).

    National/state-level computations only — ACS 1-year has no tract-level data.

    Parameters
    ----------
    df_fiar_by_year : dict[int, pd.DataFrame]
        Mapping year → tract-level FIAR DataFrame (from Step D).

    Returns
    -------
    pd.DataFrame
        Comparison table for fiar_robustness_oneyear.csv.
    """
    print("\n--- ROBUSTNESS 1: 1-YEAR ACS INCOME ---")
    print("  Note: all metrics in this section are national/state-level only.")
    print("  ACS 1-year does not provide tract-level data.")

    rows = []
    geographies: list[tuple[str, str]] = [("National", "national")]
    for state_abbr in ROBUSTNESS_STATES:
        geographies.append((state_abbr, "state"))

    for year in YEARS:
        df = df_fiar_by_year[year]

        # National aggregate premium from retained tracts
        # mean: exact weighted sum; median: approx. (policy-weighted median of tract medians)
        total_policies   = float(df["n_policies"].to_numpy(dtype=float).sum())
        nat_mean_premium = float(
            np.dot(df["mean_premium"].to_numpy(dtype=float),
                   df["n_policies"].to_numpy(dtype=float)) / total_policies
        )
        nat_median_premium_approx = float(
            policy_weighted_quantiles(
                df["median_premium"].to_numpy(dtype=float),
                df["n_policies"].to_numpy(dtype=float),
                [50],
            )[0]
        )

        # Policy-weighted P50 FIAR from Step E (tract distribution)
        pwm_p50 = float(
            policy_weighted_quantiles(
                df["FIAR_median"].to_numpy(dtype=float),
                df["n_policies"].to_numpy(dtype=float),
                [50],
            )[0]
        )

        for geo_label, geo_type in geographies:
            # State-level: restrict premium stats to tracts in that state
            if geo_type == "state":
                df_state     = df[df["propertyState"] == geo_label]
                if len(df_state) == 0:
                    continue
                st_total     = float(df_state["n_policies"].to_numpy(dtype=float).sum())
                mean_premium = float(
                    np.dot(df_state["mean_premium"].to_numpy(dtype=float),
                           df_state["n_policies"].to_numpy(dtype=float)) / st_total
                )
                median_prem  = float(
                    policy_weighted_quantiles(
                        df_state["median_premium"].to_numpy(dtype=float),
                        df_state["n_policies"].to_numpy(dtype=float),
                        [50],
                    )[0]
                )
                pwm_p50_geo = float(
                    policy_weighted_quantiles(
                        df_state["FIAR_median"].to_numpy(dtype=float),
                        df_state["n_policies"].to_numpy(dtype=float),
                        [50],
                    )[0]
                )
            else:
                mean_premium = nat_mean_premium
                median_prem  = nat_median_premium_approx
                pwm_p50_geo  = pwm_p50

            income_5y = _ACS_MEDIAN_INCOME[geo_label][year]["acs5"]
            income_1y = _ACS_MEDIAN_INCOME[geo_label][year]["acs1"]
            fiar_5y   = mean_premium / income_5y
            fiar_1y   = mean_premium / income_1y

            print(f"\n  {geo_label} {year}:")
            print(f"    Mean premium:       ${mean_premium:>10,.2f}")
            print(f"    ACS 5-yr income:    ${income_5y:>10,.0f}")
            print(f"    ACS 1-yr income:    ${income_1y:>10,.0f}")
            print(f"    FIAR (5-yr):        {fiar_5y:.4f} ({100*fiar_5y:.2f}%)")
            print(f"    FIAR (1-yr):        {fiar_1y:.4f} ({100*fiar_1y:.2f}%)")
            print(f"    Tract-distr P50:    {pwm_p50_geo:.4f} ({100*pwm_p50_geo:.2f}%)"
                  if np.isfinite(pwm_p50_geo) else "    Tract-distr P50:    N/A")

            rows.append({
                "year":                           year,
                "geography":                      geo_label,
                "mean_premium":                   round(mean_premium, 2),
                "median_premium_approx":          round(median_prem, 2),
                "income_acs5":                    round(income_5y, 0),
                "income_acs1":                    round(income_1y, 0),
                "FIAR_national_5y":               round(fiar_5y, 6),
                "FIAR_national_1y":               round(fiar_1y, 6),
                "FIAR_pwm_p50":                   round(pwm_p50_geo, 6),
                "CBO_benchmark":                  CBO_BENCHMARK,
                "Choi_benchmark":                 CHOI_BENCHMARK,
            })

    return pd.DataFrame(rows)


# =============================================================
# ROBUSTNESS 2 — building-only premium
# =============================================================

def compute_building_only_robustness(
    con: duckdb.DuckDBPyConnection,
    nfip_path: str,
    proc_dir: str,
    years: list[int],
    df_fiar_by_year: dict[int, pd.DataFrame],
    min_policies: int,
) -> pd.DataFrame:
    """
    Robustness 2: building-only premium check.

    policyCost in the main analysis includes any contents premium where contents
    coverage was purchased (totalContentsInsuranceCoverage > 0). The redacted
    NFIP data carry no building/contents premium split, so the building-only
    subsample (totalContentsInsuranceCoverage == 0) is the only available check
    on how much the contents component inflates the measured burden. This step
    re-runs Steps A–D on that subsample (no cross-year rescue; same ACS join and
    minimum-policies threshold), then reports the CBO/Choi-analog equally-weighted
    medians and policy-weighted P50/P90/P95 alongside the full-sample equivalents.

    No hypothesis test is conducted: the building-only subsample (18% of total) is by construction
    a non-representative slice of NFIP policies (households without contents coverage
    tend to carry lower coverage amounts and may differ systematically in risk and
    income), so any departure from the full-sample values reflects both the contents
    premium effect AND selection. The comparison is therefore purely descriptive.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Active DuckDB connection (same as used in Steps A+B).
    nfip_path : str
        Absolute path to nfip_sfh_analysis.parquet.
    proc_dir : str
        Absolute path to the processed-data directory.
    years : list[int]
        Analysis years.
    df_fiar_by_year : dict[int, pd.DataFrame]
        Full-sample tract-level FIAR DataFrames (Step D output) — used to
        compute the comparison full-sample statistics without re-running Step D.
    min_policies : int
        Minimum in-force policies per tract (MIN_POLICIES_PER_TRACT). Applied
        to the building-only subsample per year without cross-year rescue.

    Returns
    -------
    pd.DataFrame
        One row per year: n_tracts and n_policies for building-only and full
        sample; CBO-analog, mean-analog, and PW-P50/P90/P95 for both.
        Persisted to fiar_robustness_building_only.csv.
    """
    print("\n--- ROBUSTNESS 2: BUILDING-ONLY PREMIUM ---")
    print("  Subsample: totalContentsInsuranceCoverage == 0.")
    print("  No cross-year rescue; same min-policies threshold and ACS join as Steps A–D.")
    print("  Comparison is DESCRIPTIVE only — see docstring for the selection caveat.")

    rows = []
    for year in years:
        # Step A/B: building-only aggregate
        df_bo = aggregate_year(con, nfip_path, year, building_only=True)
        df_bo["fips11"] = df_bo["fips11"].astype(str).str.split(".").str[0].str.zfill(11)

        # Step C (no cross-year rescue for this robustness check)
        n_before_c = len(df_bo)
        df_bo = df_bo[df_bo["n_policies"] >= min_policies].copy()
        print(f"  [{year}] min-policies filter: {n_before_c:,} → {len(df_bo):,} tracts")

        # Step D: ACS join
        acs_path     = os.path.join(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=year))
        df_acs = pd.read_parquet(acs_path, columns=["fips11", "median_hh_income"])
        df_acs["fips11"]    = df_acs["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
        acs_fips = set(df_acs["fips11"])
        n_before_d = len(df_bo)
        df_bo = df_bo[df_bo["fips11"].isin(acs_fips)].merge(df_acs, on="fips11", how="inner")
        print(f"  [{year}] ACS join: {n_before_d:,} → {len(df_bo):,} tracts")

        df_bo["FIAR_median"] = df_bo["median_premium"] / df_bo["median_hh_income"]
        df_bo["FIAR_mean"]   = df_bo["mean_premium"]   / df_bo["median_hh_income"]

        fiar_bo = df_bo["FIAR_median"].to_numpy(dtype=float)
        mean_bo = df_bo["FIAR_mean"].to_numpy(dtype=float)
        wts_bo  = df_bo["n_policies"].to_numpy(dtype=float)

        cbo_ew_bo   = float(np.nanmedian(fiar_bo))
        choi_ew_bo  = float(np.nanmedian(mean_bo))
        p50_bo, p90_bo, p95_bo = policy_weighted_quantiles(fiar_bo, wts_bo, [50, 90, 95])

        # Full-sample comparison values (already computed in Step D/E)
        df_full      = df_fiar_by_year[year]
        fiar_full    = df_full["FIAR_median"].to_numpy(dtype=float)
        mean_full    = df_full["FIAR_mean"].to_numpy(dtype=float)
        wts_full     = df_full["n_policies"].to_numpy(dtype=float)
        cbo_ew_full  = float(np.nanmedian(fiar_full))
        choi_ew_full = float(np.nanmedian(mean_full))
        p50_full, p90_full, p95_full = policy_weighted_quantiles(fiar_full, wts_full, [50, 90, 95])

        print(f"\n  [{year}] Building-only vs full sample:")
        print(f"    n_tracts:         BO = {len(df_bo):>6,}     full = {len(df_full):>6,}")
        print(f"    n_policies:       BO = {int(wts_bo.sum()):>9,}  full = {int(wts_full.sum()):>9,}")
        print(f"    CBO-analog (ew median):  BO={cbo_ew_bo:.4f}  full={cbo_ew_full:.4f}  "
              f"benchmark={CBO_BENCHMARK:.4f}")
        print(f"    Choi-analog (ew median): BO={choi_ew_bo:.4f}  full={choi_ew_full:.4f}  "
              f"benchmark={CHOI_BENCHMARK:.4f}")
        print(f"    PW-P50:      BO={p50_bo:.4f}  full={p50_full:.4f}")
        p90p50_bo   = p90_bo / p50_bo   if p50_bo   else float("nan")
        p95p50_bo   = p95_bo / p50_bo   if p50_bo   else float("nan")
        p90p50_full = p90_full / p50_full if p50_full else float("nan")
        p95p50_full = p95_full / p50_full if p50_full else float("nan")
        print(f"    PW-P90/P50:  BO={p90p50_bo:.3f}  full={p90p50_full:.3f}")
        print(f"    PW-P95/P50:  BO={p95p50_bo:.3f}  full={p95p50_full:.3f}")

        rows.append({
            "year":                      year,
            "n_tracts_building_only":    len(df_bo),
            "n_policies_building_only":  int(wts_bo.sum()),
            "n_tracts_full":             len(df_full),
            "n_policies_full":           int(wts_full.sum()),
            "CBO_ew_median_bo":          round(cbo_ew_bo,    6),
            "CBO_ew_median_full":        round(cbo_ew_full,  6),
            "Choi_ew_median_bo":         round(choi_ew_bo,   6),
            "Choi_ew_median_full":       round(choi_ew_full, 6),
            "pwm_P50_bo":                round(p50_bo,   6),
            "pwm_P50_full":              round(p50_full, 6),
            "pwm_P90_P50_bo":            round(p90p50_bo,   4),
            "pwm_P90_P50_full":          round(p90p50_full, 4),
            "pwm_P95_P50_bo":            round(p95p50_bo,   4),
            "pwm_P95_P50_full":          round(p95p50_full, 4),
            "CBO_benchmark":             CBO_BENCHMARK,
            "Choi_benchmark":            CHOI_BENCHMARK,
        })

    return pd.DataFrame(rows)


# =============================================================
# STEP G — balanced-panel dispersion check (H1)
# =============================================================

def _build_panel_and_bins(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: tuple[int, int],
    n_bins: int,
) -> tuple[pd.DataFrame, pd.DataFrame, "pd.Series[str]"]:
    """
    Shared setup for compute_panel_dispersion() and bootstrap_dispersion_test():
    restrict both years to the balanced panel (tracts present in BOTH years)
    and assign each panel tract a share_RR2 quantile-bin label, cut on the
    EARLIER year (see compute_panel_dispersion docstring for why the earlier
    year, not the later one, carries the usable cross-tract variation).

    Returns
    -------
    tuple[pd.DataFrame, pd.DataFrame, pd.Series]
        (p0, p1, bin_of_tract) — p0/p1 are the years[0]/years[1] FIAR frames
        restricted to the panel and row-aligned by fips11 (same index order
        in both); bin_of_tract is indexed like p0/p1 with each tract's bin
        label (string), or all "pooled" if qcut found too few distinct
        share_RR2 values to form n_bins groups.
    """
    y0, y1 = years
    df0, df1 = df_fiar_by_year[y0], df_fiar_by_year[y1]
    panel_fips = set(df0["fips11"]) & set(df1["fips11"])

    p0 = df0[df0["fips11"].isin(panel_fips)].set_index("fips11")
    p1 = df1[df1["fips11"].isin(panel_fips)].set_index("fips11")
    p1 = p1.loc[p0.index]

    tier_labels = [f"RR2-T{i+1}" for i in range(n_bins)]
    tier_meaning = {
        f"RR2-T{i+1}": ("low", "mid", "high")[i] if n_bins == 3 else f"Q{i+1}"
        for i in range(n_bins)
    }
    try:
        bin_of_tract = pd.qcut(
            p0["share_RR2"], q=n_bins, labels=tier_labels, duplicates="drop"
        ).astype(str)
        boundaries = pd.qcut(p0["share_RR2"], q=n_bins, duplicates="drop").cat.categories
        print(f"  share_RR2 stratification ({n_bins} quantile bins, cut on year {y0}):")
        for label, interval in zip(tier_labels, boundaries):
            meaning = tier_meaning[label]
            n_bin = int((bin_of_tract == label).sum())
            print(f"    {label} ({meaning:>4} RR2.0 adoption): "
                  f"share_RR2 in [{interval.left:.3f}, {interval.right:.3f}]"
                  f"  — {n_bin:,} tracts")
    except ValueError:
        bin_of_tract = pd.Series("pooled", index=p0.index)
        print("  share_RR2 stratification: insufficient variation — all tracts pooled.")

    return p0, p1, bin_of_tract


def bootstrap_dispersion_test(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: tuple[int, int],
    n_bins: int = 3,
    n_boot: int = 5_000,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    Step G significance test: is the year-over-year change in P90/P50 and
    P95/P50 reported by compute_panel_dispersion() distinguishable from
    sampling noise, or could it plausibly be zero?

    Resamples TRACTS (not individual policies) with replacement from the
    balanced panel — a nonparametric bootstrap with the tract as the
    resampling unit, matching the granularity the whole FIAR pipeline
    already operates at (Step D's output is one row per tract).
    Note: this is NOT a cluster bootstrap (which would resample counties). The SAME
    resampled tract indices are reused for both years within a replicate
    (a paired bootstrap), so each replicate's year-over-year delta keeps
    each tract's own within-tract year-to-year correlation intact; resampling
    each year independently would inflate the variance of the delta and bias
    the test toward finding "no significant change" even when one exists.

    Run once on the whole balanced panel ("pooled") and again within each
    RR2.0-share stratum used by compute_panel_dispersion(), so the
    significance test is subject to the same RR2.0 control as the point
    estimates — a pooled-only test could find "significant" purely because
    RR2.0's mechanical re-rating dominates the variance.

    Parameters
    ----------
    df_fiar_by_year : dict[int, pd.DataFrame]
        Mapping year -> tract-level FIAR DataFrame (Step D output).
    years : tuple[int, int]
        (earlier_year, later_year), e.g. (2023, 2024).
    n_bins : int
        Number of share_RR2 quantile strata (must match the call to
        compute_panel_dispersion() for the two outputs to line up).
    n_boot : int
        Number of bootstrap replicates per bin. Default 2,000.
    seed : int
        Seed for np.random.default_rng, so the bootstrap distribution (and
        therefore the CI/p-value) is reproducible run to run.

    Returns
    -------
    pd.DataFrame
        One row per bin: the point-estimate delta, bootstrap standard error,
        95% percentile confidence interval, and a two-sided bootstrap
        p-value (2x the smaller tail-share of replicates on the opposite
        side of zero, capped at 1.0) for both Delta(P90/P50) and
        Delta(P95/P50). Persisted to fiar_panel_dispersion_bootstrap.csv.
    """
    y0, y1 = years
    p0, p1, bin_of_tract = _build_panel_and_bins(df_fiar_by_year, years, n_bins)
    rng = np.random.default_rng(seed)

    fiar0, fiar1 = p0["FIAR_median"].to_numpy(dtype=float), p1["FIAR_median"].to_numpy(dtype=float)
    wts0,  wts1  = p0["n_policies"].to_numpy(dtype=float),  p1["n_policies"].to_numpy(dtype=float)
    bin_arr = bin_of_tract.to_numpy()
    n = len(p0)

    print(f"\n--- STEP G (bootstrap): nonparametric bootstrap on {n:,} balanced-panel "
          f"tracts, {n_boot:,} replicates ({y0} vs {y1}) ---")

    def _ratios(idx: np.ndarray) -> tuple[float, float]:
        p50_0, p90_0, p95_0 = policy_weighted_quantiles(fiar0[idx], wts0[idx], [50, 90, 95])
        p50_1, p90_1, p95_1 = policy_weighted_quantiles(fiar1[idx], wts1[idx], [50, 90, 95])
        return (p90_1 / p50_1) - (p90_0 / p50_0), (p95_1 / p50_1) - (p95_0 / p50_0)

    def _summarize(boot: np.ndarray) -> tuple[float, float, float, float]:
        lo, hi = np.percentile(boot, [2.5, 97.5])
        p_val = min(2 * min((boot <= 0).mean(), (boot >= 0).mean()), 1.0)
        return float(np.std(boot)), float(lo), float(hi), float(p_val)

    rows = []
    for bin_name in ["pooled"] + [b for b in sorted(bin_of_tract.unique()) if b != "pooled"]:
        idx_bin = np.arange(n) if bin_name == "pooled" else np.flatnonzero(bin_arr == bin_name)
        n_bin = len(idx_bin)
        if n_bin == 0:
            continue

        boot_d90 = np.empty(n_boot)
        boot_d95 = np.empty(n_boot)
        for b in range(n_boot):
            draw = rng.choice(idx_bin, size=n_bin, replace=True)
            boot_d90[b], boot_d95[b] = _ratios(draw)

        d90_point, d95_point = _ratios(idx_bin)

        se90, lo90, hi90, p90v = _summarize(boot_d90)
        se95, lo95, hi95, p95v = _summarize(boot_d95)

        rows.append({
            "bin":             bin_name,
            "n_tracts":        n_bin,
            "delta_P90_P50":   round(d90_point, 4),
            "se_P90_P50":      round(se90, 4),
            "ci_lo_P90_P50":   round(lo90, 4),
            "ci_hi_P90_P50":   round(hi90, 4),
            "p_value_P90_P50": round(p90v, 4),
            "delta_P95_P50":   round(d95_point, 4),
            "se_P95_P50":      round(se95, 4),
            "ci_lo_P95_P50":   round(lo95, 4),
            "ci_hi_P95_P50":   round(hi95, 4),
            "p_value_P95_P50": round(p95v, 4),
        })
        print(f"  [{bin_name:<14}] n={n_bin:>6,}  "
              f"dP90/P50={d90_point:+.4f} [{lo90:+.4f},{hi90:+.4f}] p={p90v:.3f}   "
              f"dP95/P50={d95_point:+.4f} [{lo95:+.4f},{hi95:+.4f}] p={p95v:.3f}")

    return pd.DataFrame(rows)


def compute_panel_dispersion(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: tuple[int, int],
    n_bins: int = 3,
) -> pd.DataFrame:
    """
    Step G: H1 — did the national, policy-weighted FIAR_median distribution
    grow more dispersed (P90/P50, P95/P50 both higher) from years[0] to
    years[1], net of (a) sample-composition change and (b) NFIP Risk
    Rating 2.0's known mechanical re-rating of upper-tail premiums?

    (a) is handled by restricting to the BALANCED PANEL: tracts present in
    BOTH years (the intersection of fips11 across df_fiar_by_year[years[0]]
    and df_fiar_by_year[years[1]]). This is stricter than Step C's
    cross-year rescue, which keeps a tract for year Y as long as it clears
    the threshold in SOME other year — the right rule for maximising each
    year's own usable coverage, but the wrong rule here, where the same set
    of tracts must underlie both years' percentiles.

    (b) is handled by stratifying the balanced panel into n_bins quantile
    groups of share_RR2 (each tract's share of in-force policies rated
    under RR2.0; see aggregate_year()). Bins are cut on the EARLIER year's
    share_RR2 and applied to both years, so a given tract carries the same
    bin label in years[0] and years[1]. The earlier year is used
    deliberately, not the later one: empirically (2023 vs. 2024) RR2.0
    adoption is already near-universal by the later year (mean share_RR2
    ~100%, almost no cross-tract variation left to stratify on), whereas
    the earlier year still has real spread (2023: P10=84%, median=92%,
    max=100%) — that spread is exactly each tract's remaining exposure to
    FURTHER mechanical RR2.0 re-rating as its pre-RR2.0 policies renew.
    Comparing P90/P50 and P95/P50 within a bin holds that exposure roughly
    fixed; if the ratios still rise from years[0] to years[1] even in the
    stratum that had already transitioned the most by years[0] (least
    remaining mechanical re-rating headroom), the dispersion growth is not
    solely RR2.0's mechanical effect.

    Parameters
    ----------
    df_fiar_by_year : dict[int, pd.DataFrame]
        Mapping year -> tract-level FIAR DataFrame (Step D output); must
        include fips11, FIAR_median, n_policies, share_RR2.
    years : tuple[int, int]
        (earlier_year, later_year) to compare, e.g. (2023, 2024).
    n_bins : int
        Number of share_RR2 quantile strata. Default 3 (terciles).

    Returns
    -------
    pd.DataFrame
        One row per (bin, year): n_tracts, n_policies, mean_share_RR2, P50,
        P90, P95, P90_P50, P95_P50. bin == "pooled" covers the whole
        balanced panel (no RR2.0 stratification); the rest are quantile
        strata of share_RR2. Persisted to fiar_panel_dispersion.csv.
    """
    y0, y1 = years
    p0, p1, bin_of_tract = _build_panel_and_bins(df_fiar_by_year, years, n_bins)
    print(f"\n--- STEP G: BALANCED-PANEL DISPERSION CHECK (H1, {y0} vs {y1}) ---")
    print(f"  {y0} tracts: {len(df_fiar_by_year[y0]):,} | {y1} tracts: {len(df_fiar_by_year[y1]):,} | "
          f"balanced panel (both years): {len(p0):,}")

    rows = []
    for bin_name in ["pooled"] + [b for b in sorted(bin_of_tract.unique()) if b != "pooled"]:
        mask = pd.Series(True, index=p0.index) if bin_name == "pooled" else (bin_of_tract == bin_name)
        n_tracts = int(mask.sum())
        if n_tracts == 0:
            continue
        for year, df_year in ((y0, p0), (y1, p1)):
            sub = df_year.loc[mask]
            p50, p90, p95 = policy_weighted_quantiles(
                sub["FIAR_median"].to_numpy(dtype=float),
                sub["n_policies"].to_numpy(dtype=float),
                [50, 90, 95],
            )
            rows.append({
                "bin":            bin_name,
                "year":           year,
                "n_tracts":       n_tracts,
                "n_policies":     int(sub["n_policies"].sum()),
                "mean_share_RR2": round(float(sub["share_RR2"].mean()), 4),
                "P50":            round(p50, 6),
                "P90":            round(p90, 6),
                "P95":            round(p95, 6),
                "P90_P50":        round(p90 / p50, 4) if p50 else float("nan"),
                "P95_P50":        round(p95 / p50, 4) if p50 else float("nan"),
            })

    df_out = pd.DataFrame(rows)

    print(f"\n  {'Bin':<20} {'Year':<6} {'n_tracts':>9} {'mean_shareRR2':>14} "
          f"{'P90/P50':>9} {'P95/P50':>9}")
    for _, r in df_out.iterrows():
        print(f"  {r['bin']:<20} {r['year']:<6} {r['n_tracts']:>9,} "
              f"{r['mean_share_RR2']:>14.2%} {r['P90_P50']:>9.3f} {r['P95_P50']:>9.3f}")

    print(f"\n  Year-over-year change in dispersion ratios, by stratum ({y0} -> {y1}):")
    for bin_name in df_out["bin"].unique():
        sub = df_out[df_out["bin"] == bin_name].set_index("year")
        if y0 in sub.index and y1 in sub.index:
            d90 = sub.loc[y1, "P90_P50"] - sub.loc[y0, "P90_P50"]
            d95 = sub.loc[y1, "P95_P50"] - sub.loc[y0, "P95_P50"]
            print(f"    [{bin_name:<18}] Delta P90/P50: {d90:+.3f}  Delta P95/P50: {d95:+.3f}")

    return df_out


# =============================================================
# STEP H — FL vs AZ rank gap and 51-state NRI-EAL correlation (H2)
# =============================================================

# Same three hazards as 13_fema_nri_flood_risk.py's FLOOD_HAZARDS, kept in
# sync deliberately so "FEMA NRI flood EAL" means the same dollar figure
# everywhere in this project. HRCN (hurricane) is excluded there for a
# documented reason (storm-surge damage only).
NRI_FLOOD_HAZARD_PREFIXES: list[str] = ["CFLD", "IFLD", "TSUN"]
NRI_CSV_FILENAME = "NRI_Table_CensusTracts.csv"


def load_fema_nri_state_eal(raw_dir: str) -> pd.DataFrame:
    """
    Step H support: state-level FEMA NRI flood EAL (Expected Annual Loss),
    summed over CFLD + IFLD + TSUN — same three hazards and definition as
    13_fema_nri_flood_risk.py. Read directly from the raw NRI Census Tract
    CSV (not from that script's output workbook) so this script has no
    run-order dependency on a higher-numbered one.

    Parameters
    ----------
    raw_dir : str
        Absolute path to RAW_DATA_DIR; must contain NRI_Table_CensusTracts.csv
        — see 13_fema_nri_flood_risk.py's module docstring for the download
        URL (hazards.fema.gov is not reachable from this environment, so the
        download cannot be automated here).

    Returns
    -------
    pd.DataFrame
        One row per state (51 states + DC): state_abbr, FLOOD_EALT ($/yr,
        summed over all tracts in the state), n_tracts_nri,
        FLOOD_EALT_per_tract ($/yr per tract — a size-normalised companion
        figure, since the state TOTAL is partly just a function of how many
        tracts/how much area a state has, not flood risk per se).
    """
    nri_path = os.path.join(raw_dir, NRI_CSV_FILENAME)
    if not os.path.exists(nri_path):
        raise FileNotFoundError(
            f"{nri_path} not found — see 13_fema_nri_flood_risk.py's module "
            f"docstring for the download URL."
        )
    nri_path_sql = nri_path.replace("\\", "/")
    eal_sum_sql  = " + ".join(f"COALESCE({p}_EALT, 0)" for p in NRI_FLOOD_HAZARD_PREFIXES)

    con = duckdb.connect()
    df = con.execute(f"""
        SELECT
            STATEABBRV         AS state_abbr,
            SUM({eal_sum_sql}) AS FLOOD_EALT,
            COUNT(*)           AS n_tracts_nri
        FROM read_csv('{nri_path_sql}')
        WHERE CAST(STATEFIPS AS INTEGER) <= 56
        GROUP BY STATEABBRV
    """).df()
    con.close()

    df["FLOOD_EALT_per_tract"] = df["FLOOD_EALT"] / df["n_tracts_nri"]
    return df


def compute_state_rank_summary(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: list[int],
    df_nri: pd.DataFrame,
) -> pd.DataFrame:
    """
    Step H: H2 point estimates. For each analysis year (independently — H2
    is explicitly not pooled across years), ranks every tract within that
    year's national policy-weighted FIAR_median distribution
    (policy_weighted_rank()), then takes the EQUAL-TRACT-WEIGHTED median of
    those ranks within each state. "FL and AZ differ in where their tracts
    fall in the national rank distribution" is a statement about the
    distribution of per-tract ranks within each state, so tracts (not
    policies) are the unit here — matching the CBO-style
    equal-tract-weighted aggregates already used elsewhere in this file
    (e.g. FIAR_cbo_ew_median in compute_national_percentiles()).

    Restricted to US_STATES_AND_DC (50 states + DC) — the same analysis-
    state universe as the rest of this project — then merged with the FEMA
    NRI flood EAL for those same states.

    Parameters
    ----------
    df_fiar_by_year : dict[int, pd.DataFrame]
        Mapping year -> tract-level FIAR DataFrame (Step D output); must
        include propertyState, FIAR_median, n_policies.
    years : list[int]
        Analysis years to summarise independently.
    df_nri : pd.DataFrame
        Output of load_fema_nri_state_eal().

    Returns
    -------
    pd.DataFrame
        One row per (year, state): n_tracts, median_rank, FLOOD_EALT,
        FLOOD_EALT_per_tract. Persisted to fiar_h2_state_rank_summary.csv.
    """
    rows = []
    for year in years:
        df = df_fiar_by_year[year]
        df = df[df["propertyState"].isin(US_STATES_AND_DC)].copy()
        df["fiar_rank"] = policy_weighted_rank(
            df["FIAR_median"].to_numpy(dtype=float),
            df["n_policies"].to_numpy(dtype=float),
        )
        state_summary = (
            df.groupby("propertyState")["fiar_rank"]
            .agg(median_rank="median", n_tracts="count")
            .reset_index()
            .rename(columns={"propertyState": "state_abbr"})
        )
        state_summary["year"] = year
        rows.append(state_summary)

    df_out = pd.concat(rows, ignore_index=True)
    df_out = df_out.merge(df_nri, on="state_abbr", how="left")

    missing = df_out.loc[df_out["FLOOD_EALT"].isna(), "state_abbr"].unique()
    if len(missing):
        print(f"  WARNING: no FEMA NRI flood EAL match for: {', '.join(missing)} — "
              f"excluded from the H2 state correlation.")

    return df_out


def test_fl_az_rank_gap(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: list[int],
    n_boot: int = 5_000,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    Step H significance test (H2, part 1): do FL and AZ differ systematically
    in their median national FIAR_median rank, separately in each year, beyond
    what tract-level sampling noise could produce? Two-sided test — no
    directional assumption is made about which state ranks higher.

    FL and AZ tracts are not the same units across years (unlike Step G's
    balanced panel), so this is an unpaired, two-sample bootstrap: FL's
    tracts and AZ's tracts are resampled with replacement INDEPENDENTLY of
    each other, the median rank is recomputed for each state in each
    replicate, and the FL-minus-AZ gap is recorded (signed: positive means
    FL ranks higher nationally). Run once per year — H2 is tested
    independently per year, not pooled.

    Parameters
    ----------
    df_fiar_by_year : dict[int, pd.DataFrame]
        Mapping year -> tract-level FIAR DataFrame (Step D output); must
        include propertyState, FIAR_median, n_policies.
    years : list[int]
        Analysis years, tested independently.
    n_boot : int
        Bootstrap replicates per year. Default 2,000.
    seed : int
        np.random.default_rng seed, for a reproducible bootstrap distribution.

    Returns
    -------
    pd.DataFrame
        One row per year: FL/AZ n_tracts and median_rank, the point-estimate
        gap, bootstrap SE, 95% percentile CI, and a two-sided bootstrap
        p-value. Persisted to fiar_h2_fl_az_rank_test.csv.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for year in years:
        # Filter to the same 51-state reference universe as compute_state_rank_summary
        # so FL and AZ ranks are comparable between the two functions.
        df    = df_fiar_by_year[year]
        df    = df[df["propertyState"].isin(US_STATES_AND_DC)].copy()
        ranks = policy_weighted_rank(
            df["FIAR_median"].to_numpy(dtype=float),
            df["n_policies"].to_numpy(dtype=float),
        )
        fl_ranks = ranks[(df["propertyState"] == "FL").to_numpy() & np.isfinite(ranks)]
        az_ranks = ranks[(df["propertyState"] == "AZ").to_numpy() & np.isfinite(ranks)]

        gap_point = float(np.median(fl_ranks) - np.median(az_ranks))
        boot_gap  = np.empty(n_boot)
        for b in range(n_boot):
            fl_draw = rng.choice(fl_ranks, size=len(fl_ranks), replace=True)
            az_draw = rng.choice(az_ranks, size=len(az_ranks), replace=True)
            boot_gap[b] = np.median(fl_draw) - np.median(az_draw)

        lo, hi = np.percentile(boot_gap, [2.5, 97.5])
        p_val  = min(2 * min((boot_gap <= 0).mean(), (boot_gap >= 0).mean()), 1.0)

        rows.append({
            "year":            year,
            "n_tracts_FL":     len(fl_ranks),
            "n_tracts_AZ":     len(az_ranks),
            "median_rank_FL":  round(float(np.median(fl_ranks)), 2),
            "median_rank_AZ":  round(float(np.median(az_ranks)), 2),
            "gap_FL_minus_AZ": round(gap_point, 2),
            "se_gap":          round(float(np.std(boot_gap)), 2),
            "ci_lo":           round(float(lo), 2),
            "ci_hi":           round(float(hi), 2),
            "p_value":         round(float(p_val), 4),
        })
        print(f"  [{year}] FL median rank={np.median(fl_ranks):.1f} (n={len(fl_ranks):,})  "
              f"AZ median rank={np.median(az_ranks):.1f} (n={len(az_ranks):,})  "
              f"gap={gap_point:+.2f} [{lo:+.2f},{hi:+.2f}] p={p_val:.4f}")

    return pd.DataFrame(rows)


def test_state_rank_eal_correlation(
    df_state_rank_summary: pd.DataFrame,
    years: list[int],
    eal_col: str = "FLOOD_EALT",
    n_perm: int = 5_000,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    Step H significance test (H2, part 2): across the 50 states + DC, does a
    state's median national FIAR_median rank correlate positively with its
    FEMA NRI flood EAL — separately in each year, not pooled?

    Spearman's rho (Pearson correlation of the two variables' own across-
    state ranks) is used rather than Pearson's r on the raw values, since
    FLOOD_EALT is a dollar total and heavily right-skewed (a handful of
    large/high-risk states dominate); H2 only claims a monotonic association
    ("correlates positively"), which rho tests directly without that skew
    distorting the result the way Pearson's r would.

    Significance is from a permutation test (shuffle which state each
    median_rank belongs to relative to its EAL, recompute rho, repeat n_perm
    times) rather than the textbook t-based formula for rho's significance —
    avoids adding a scipy dependency and makes no distributional assumption
    beyond exchangeability under the null of "no association", consistent
    with the bootstrap approach used for H1 (Step G) and H2 part 1 above.

    Parameters
    ----------
    df_state_rank_summary : pd.DataFrame
        Output of compute_state_rank_summary(); must include year,
        median_rank, and *eal_col*.
    years : list[int]
        Analysis years, tested independently.
    eal_col : str
        Which EAL column to correlate against: "FLOOD_EALT" (state total —
        the literal reading of H2) or "FLOOD_EALT_per_tract" (size-
        normalised companion, since the state total is partly just a
        function of tract count/area, not flood risk per se).
    n_perm : int
        Permutation replicates per year. Default 5,000.
    seed : int
        np.random.default_rng seed, for reproducibility.

    Returns
    -------
    pd.DataFrame
        One row per year: n_states, Spearman's rho, and a two-sided
        permutation p-value. Persisted to fiar_h2_state_rank_eal_corr.csv
        (covers both eal_col choices — see main()).
    """
    rng = np.random.default_rng(seed)
    rows = []
    for year in years:
        df = df_state_rank_summary[
            (df_state_rank_summary["year"] == year) & df_state_rank_summary[eal_col].notna()
        ]
        rank_a = df["median_rank"].rank().to_numpy()
        rank_b = df[eal_col].rank().to_numpy()
        n = len(df)

        rho_point = float(np.corrcoef(rank_a, rank_b)[0, 1])

        # Permutation null: shuffle the EAL-rank pairing: under H0 ("no
        # association"), this null distribution is centred at rho = 0, so
        # the two-sided p-value is the share of |perm rho| at least as
        # extreme as the observed |rho| — NOT the same "reflect around the
        # point estimate" formula used for the bootstraps above, which are
        # centred at the point estimate rather than at a fixed null.
        perm_rho = np.empty(n_perm)
        for p in range(n_perm):
            perm_rho[p] = np.corrcoef(rank_a, rng.permutation(rank_b))[0, 1]
        p_val = float((np.abs(perm_rho) >= abs(rho_point)).mean())

        rows.append({
            "year":         year,
            "eal_col":      eal_col,
            "n_states":     n,
            "spearman_rho": round(rho_point, 4),
            "p_value":      round(p_val, 4),
        })
        print(f"  [{year}] n_states={n}  Spearman rho({eal_col})={rho_point:+.4f}  p={p_val:.4f}")

    return pd.DataFrame(rows)


# =============================================================
# STEP I — fully-implemented distribution vs. pre-reform benchmarks (H1)
# =============================================================

def test_benchmark_comparison(
    df_fiar_by_year: dict[int, pd.DataFrame],
    year: int,
    n_boot: int = 5_000,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    Step I: H1 primary test — under fully implemented risk-based pricing
    (*year*, e.g. 2024; mean share_RR2 ~100% nationally by 2024, the clean
    "fully implemented" cross-section unlike 2023's ~92%), does the national
    burden distribution depart from pre-reform literature benchmarks (CBO 2017,
    Choi et al. 2024), and does it show upper-tail burden concentrations that
    the aggregate benchmark measures conceal?

    H1: "Fully implemented risk-based pricing is associated with a policy-weighted
    FIAR_median distribution that departs systematically from pre-reform literature
    benchmarks, especially through distributional dispersion and upper-tail burden
    concentrations that remain obscured in aggregate benchmark measures."

    Two-component test:
      (a) Median departure from each benchmark: tests the SAME aggregation each
          benchmark itself uses (CBO and Choi are both equally-weighted tract
          medians — see module constants). One-sample, one-sided bootstrap:
          resample tracts with replacement, recompute the equally-weighted median,
          test H0: true median == benchmark vs. H1: true median > benchmark.
          One-sample because the published benchmarks are fixed scalars with no
          reported uncertainty. The 95% bootstrap CI is the primary inferential
          quantity: if the CI's lower bound exceeds the benchmark, the departure
          is significant at p < 0.025 one-sided (exactly what "benchmark below
          95% CI" means). The one-sided p-value is a complementary summary.
      (b) Upper-tail concentrations: policy-weighted P90/P50 and P95/P50 with
          their own bootstrap 95% CI. No benchmark to test against; reported
          descriptively to document the long upper tail H1 claims is "obscured
          in aggregate benchmark measures."

    Parameters
    ----------
    df_fiar_by_year : dict[int, pd.DataFrame]
        Mapping year -> tract-level FIAR DataFrame (Step D output).
    year : int
        The "fully implemented" analysis year to test (2024).
    n_boot : int
        Bootstrap replicates. Default 2,000.
    seed : int
        np.random.default_rng seed, for reproducibility.

    Returns
    -------
    pd.DataFrame
        One row per metric ("CBO_ew_median", "mean_ew_median", "P90_P50_pw",
        "P95_P50_pw"): point estimate, benchmark constant (NaN for the two
        upper-tail rows), bootstrap SE, 95% CI lower/upper bound,
        benchmark_in_ci (True/False/NaN), and a one-sided bootstrap p-value
        (NaN for the upper-tail rows) testing whether the estimate exceeds the
        benchmark. Persisted to fiar_h1_benchmark_test.csv.
    """
    df = df_fiar_by_year[year]
    fiar_vals = df["FIAR_median"].to_numpy(dtype=float)
    mean_vals = df["FIAR_mean"].to_numpy(dtype=float)
    weights   = df["n_policies"].to_numpy(dtype=float)
    n = len(df)
    rng = np.random.default_rng(seed)

    print(f"\n--- STEP I: {year} DISTRIBUTION vs. PRE-REFORM BENCHMARKS (H1) ---")
    print(f"  H1: FIAR distribution departs from benchmarks via median level AND upper-tail concentration.")
    print(f"  Primary inference: 95% bootstrap CI vs benchmark (CI below benchmark => not confirmed;")
    print(f"  benchmark below CI lower bound => departure significant at p<0.025 one-sided).")

    boot_cbo, boot_mean      = np.empty(n_boot), np.empty(n_boot)
    boot_p90_50, boot_p95_50 = np.empty(n_boot), np.empty(n_boot)
    for b in range(n_boot):
        draw = rng.integers(0, n, size=n)
        boot_cbo[b]    = np.nanmedian(fiar_vals[draw])
        boot_mean[b]   = np.nanmedian(mean_vals[draw])
        p50, p90, p95  = policy_weighted_quantiles(fiar_vals[draw], weights[draw], [50, 90, 95])
        boot_p90_50[b] = p90 / p50
        boot_p95_50[b] = p95 / p50

    point_cbo, point_mean = float(np.nanmedian(fiar_vals)), float(np.nanmedian(mean_vals))
    p50, p90, p95 = policy_weighted_quantiles(fiar_vals, weights, [50, 90, 95])
    point_p90_50, point_p95_50 = p90 / p50, p95 / p50

    def _one_sided_p(boot: np.ndarray, benchmark: float) -> float:
        return float((boot <= benchmark).mean())

    def _ci_verdict(ci_lo: float, ci_hi: float, benchmark: float) -> str:
        if benchmark < ci_lo:
            return "benchmark BELOW 95% CI → estimate exceeds benchmark (p<0.025)"
        elif benchmark > ci_hi:
            return "benchmark ABOVE 95% CI → estimate below benchmark (p<0.025)"
        else:
            return "benchmark WITHIN 95% CI → cannot rule out sampling error"

    def _benchmark_in_ci(ci_lo: float, ci_hi: float, benchmark: float) -> bool:
        return ci_lo <= benchmark <= ci_hi

    rows = []
    for metric, point, boot, benchmark in [
        ("CBO_ew_median",  point_cbo,     boot_cbo,     CBO_BENCHMARK),
        ("mean_ew_median", point_mean,    boot_mean,    CHOI_BENCHMARK),
        ("P90_P50_pw",     point_p90_50,  boot_p90_50,  float("nan")),
        ("P95_P50_pw",     point_p95_50,  boot_p95_50,  float("nan")),
    ]:
        ci_lo = float(np.percentile(boot, 2.5))
        ci_hi = float(np.percentile(boot, 97.5))
        has_benchmark = np.isfinite(benchmark)
        p_one = round(_one_sided_p(boot, benchmark), 4) if has_benchmark else float("nan")
        in_ci = _benchmark_in_ci(ci_lo, ci_hi, benchmark) if has_benchmark else float("nan")
        rows.append({
            "metric":              metric,
            "year":                year,
            "point_estimate":      round(point, 6) if has_benchmark else round(point, 4),
            "benchmark":           benchmark,
            "se":                  round(float(np.std(boot)), 6 if has_benchmark else 4),
            "ci_lo":               round(ci_lo, 6 if has_benchmark else 4),
            "ci_hi":               round(ci_hi, 6 if has_benchmark else 4),
            "benchmark_in_ci":     in_ci,
            "p_value_one_sided":   p_one,
        })

        if has_benchmark:
            verdict = _ci_verdict(ci_lo, ci_hi, benchmark)
            print(f"\n  {metric}:")
            print(f"    point estimate = {point:.4f}  ({100*point:.2f}%)")
            print(f"    95% CI         = [{ci_lo:.4f}, {ci_hi:.4f}]")
            print(f"    benchmark      = {benchmark:.4f}  ({100*benchmark:.1f}%)")
            print(f"    → {verdict}  (p_one_sided={p_one:.4f})")
        else:
            label = "upper-tail concentration (no published benchmark)"
            print(f"\n  {metric} [{label}]:")
            print(f"    point estimate = {point:.4f}")
            print(f"    95% CI         = [{ci_lo:.4f}, {ci_hi:.4f}]")

    return pd.DataFrame(rows)


# =============================================================
# STEP K — coastal vs. inland FIAR comparison
# =============================================================

def _coastal_states_from_nri(nri_csv_path: str) -> set[str]:
    """
    Derive coastal states from FEMA NRI: a state is coastal if at least one
    of its census tracts has CFLD_EALT > 0. US territories are excluded.
    Classification is fully data-driven — no hardcoded state lists.
    """
    df = pd.read_csv(
        nri_csv_path,
        usecols=["STATEABBRV", "STATEFIPS", "CFLD_EALT"],
        low_memory=False,
    )
    df["STATEFIPS"] = df["STATEFIPS"].astype(str).str.zfill(2)
    df = df[~df["STATEFIPS"].isin(TERRITORY_STATE_FIPS)]
    return set(df.loc[df["CFLD_EALT"] > 0, "STATEABBRV"].unique())


def _mwu_normal_approx(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """
    Two-sided Mann-Whitney U statistic with normal-approximation p-value
    (tie-corrected). Returns (U, p_value). Valid for large samples.
    """
    nx, ny   = len(x), len(y)
    combined = np.concatenate([x, y])
    ranks    = combined.argsort().argsort() + 1.0
    u1       = ranks[:nx].sum() - nx * (nx + 1) / 2.0
    _, tc    = np.unique(combined, return_counts=True)
    N        = nx + ny
    var_u    = (nx * ny / (N * (N - 1))) * ((N ** 3 - N) / 12.0
               - ((tc ** 3 - tc)).sum() / 12.0)
    z        = (u1 - nx * ny / 2.0) / math.sqrt(max(var_u, 1e-12))
    p_val    = 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))
    return float(u1), float(p_val)


def compute_coastal_inland_comparison(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: list[int],
    nri_csv_path: str,
    n_boot: int = 5_000,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    Step K: test whether FIAR differs between coastal and inland states.

    Coastal classification is derived from the FEMA NRI (CFLD_EALT > 0 in at
    least one census tract per state). Two tests are run per year:
      - Mann-Whitney U (tract-level, unweighted, two-sided): overall rank shift
      - Nonparametric bootstrap for the policy-weighted P50 gap (coastal minus
        inland), with 95% percentile CI and two-tailed p-value.

    Parameters
    ----------
    df_fiar_by_year : dict[int, pd.DataFrame]
        Tract-level FIAR DataFrames from Step D.
    years : list[int]
        Analysis years.
    nri_csv_path : str
        Absolute path to NRI_Table_CensusTracts.csv.
    n_boot : int
        Bootstrap replicates (default 5,000).
    seed : int
        np.random.default_rng seed.

    Returns
    -------
    pd.DataFrame
        One row per year: group sizes, PW-P50 for each group, gap, SE,
        95% CI, bootstrap p-value, Mann-Whitney U and p-value, and
        rank-biserial effect size r. Persisted to fiar_coastal_inland_comparison.csv.
    """
    coastal_states = _coastal_states_from_nri(nri_csv_path)
    n_coastal      = len(coastal_states)
    rng            = np.random.default_rng(seed)

    print(f"\n--- STEP K: COASTAL vs. INLAND FIAR COMPARISON ---")
    print(f"  Classification: CFLD_EALT > 0 in FEMA NRI ({n_coastal} coastal states)")
    print(f"  {sorted(coastal_states)}")

    rows = []
    for year in years:
        df = df_fiar_by_year[year].copy()
        df["_coastal"] = df["propertyState"].isin(coastal_states)

        coast = df[df["_coastal"]]
        inl   = df[~df["_coastal"]]

        fc = coast["FIAR_median"].to_numpy(dtype=float)
        wc = coast["n_policies"].to_numpy(dtype=float)
        fi = inl["FIAR_median"].to_numpy(dtype=float)
        wi = inl["n_policies"].to_numpy(dtype=float)

        p50c = policy_weighted_quantiles(fc, wc, [50])[0]
        p50i = policy_weighted_quantiles(fi, wi, [50])[0]
        gap  = p50c - p50i

        # Bootstrap for PW-P50 gap
        nc, ni = len(fc), len(fi)
        boot   = np.empty(n_boot)
        for b in range(n_boot):
            ic = rng.integers(nc, size=nc)
            ii = rng.integers(ni, size=ni)
            boot[b] = (
                policy_weighted_quantiles(fc[ic], wc[ic], [50])[0]
                - policy_weighted_quantiles(fi[ii], wi[ii], [50])[0]
            )
        ci_lo, ci_hi = float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))
        p_boot = min(2 * min((boot <= 0).mean(), (boot >= 0).mean()), 1.0)

        # Mann-Whitney U (tract-level, unweighted)
        u_stat, p_mw = _mwu_normal_approx(fc, fi)
        r_rb = 1.0 - 2.0 * u_stat / (nc * ni)

        print(f"\n  {year}: coastal n={nc:,}  inland n={ni:,}")
        print(f"    PW-P50 coastal={p50c:.4f}  inland={p50i:.4f}  gap={gap:+.4f}")
        print(f"    95%-CI [{ci_lo:.4f}, {ci_hi:.4f}]  p={p_boot:.4f}")
        print(f"    Mann-Whitney U={u_stat:.0f}  p={p_mw:.4f}  r={r_rb:+.3f}")

        rows.append({
            "year":                           year,
            "n_coastal_states":               n_coastal,
            "n_tracts_coastal":               nc,
            "n_tracts_inland":                ni,
            "pw_p50_coastal":                 round(p50c, 6),
            "pw_p50_inland":                  round(p50i, 6),
            "pw_p50_gap_coastal_minus_inland": round(gap,  6),
            "pw_p50_gap_se":                  round(float(boot.std()), 6),
            "pw_p50_gap_ci_lo":               round(ci_lo, 6),
            "pw_p50_gap_ci_hi":               round(ci_hi, 6),
            "pw_p50_gap_p_value":             round(float(p_boot), 6),
            "mw_u_stat":                      round(u_stat, 0),
            "mw_p_value":                     round(p_mw, 6),
            "rank_biserial_r":                round(r_rb, 4),
        })

    return pd.DataFrame(rows)


# =============================================================
# OUTPUT COLUMN ORDER
# =============================================================

def _reorder_output(df: pd.DataFrame) -> pd.DataFrame:
    """Enforce canonical column order for the tract-level output parquet."""
    static_cols = [
        "fips11", "state_fips", "propertyState", "analysis_year",
        "n_policies", "mean_premium", "median_premium", "share_with_contents",
        "share_RR2", "median_hh_income", "FIAR_median", "FIAR_mean",
    ]
    fiar_k_cols  = FIAR_K_COLS
    bracket_cols = B19001_COLS + ["hh_total"]
    ordered = static_cols + fiar_k_cols + bracket_cols
    # Keep any extra columns at the end (e.g. ACS flag columns)
    extra = [c for c in df.columns if c not in ordered]
    return df[ordered + extra]


# =============================================================
# MAIN
# =============================================================

def main() -> None:
    """
    Entry point: run Steps A–J for all years, write output files.
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(base_dir, PROCESSED_DATA_DIR)
    raw_dir  = os.path.join(base_dir, RAW_DATA_DIR)
    os.makedirs(proc_dir, exist_ok=True)

    nfip_path = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME)

    print("Script started.")
    print(f"\nNFIP analysis file: {nfip_path}")

    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")

    # ------------------------------------------------------------------
    # Steps A+B (all years up front): Step C's cross-year rescue below
    # needs every year's passing set before any single year is filtered.
    # ------------------------------------------------------------------
    print("\nSteps A+B — in-force filter and tract aggregation (all years)...")
    df_tracts_by_year: dict[int, pd.DataFrame] = {}
    for year in YEARS:
        df_raw = aggregate_year(con, nfip_path, year)
        df_raw["fips11"] = df_raw["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
        df_tracts_by_year[year] = df_raw

    # ------------------------------------------------------------------
    # Step C support: which tracts pass the threshold in each year ON
    # THEIR OWN. The actual filter (own-pass OR rescued-by-another-year)
    # is applied per year below, with the rescue printed as its own
    # clearly-labelled line — see compute_per_year_passing_tracts().
    # ------------------------------------------------------------------
    print(f"\nStep C — minimum-policies filter (threshold {MIN_POLICIES_PER_TRACT})...")
    passing_by_year = compute_per_year_passing_tracts(df_tracts_by_year, MIN_POLICIES_PER_TRACT)

    percentile_rows: list[dict[str, object]] = []
    df_fiar_by_year: dict[int, pd.DataFrame] = {}
    unmatched_rows: list[pd.DataFrame] = []

    for year in YEARS:
        print(f"\n{'=' * 70}")
        print(f"Analysis Year {year}")
        print(f"{'=' * 70}")

        df_tract = df_tracts_by_year[year].copy()
        n_start  = len(df_tract)
        n_policies_raw = int(df_tract["n_policies"].sum())
        attrition_log: AttritionLog = []

        # ------------------------------------------------------------------
        # Step C: keep a tract if it passes the threshold THIS year, OR if
        # it passes in ANY OTHER analysis year ("cross-year rescue" — kept
        # despite failing on its own, printed separately and explicitly so
        # this never hides inside Filter C's removed/remaining count).
        # ------------------------------------------------------------------
        own_pass     = df_tract["fips11"].isin(passing_by_year[year])
        other_pass   = set().union(*(s for y, s in passing_by_year.items() if y != year))
        rescued_mask = (~own_pass) & df_tract["fips11"].isin(other_pass)
        df_rescued   = df_tract.loc[rescued_mask]

        df_tract = apply_filter(
            df_tract, own_pass | rescued_mask,
            "C", f"n_policies < {MIN_POLICIES_PER_TRACT} in {year} AND every other year",
            attrition_log,
        )
        if len(df_rescued):
            print(f"    Cross-year rescue ({year}): {len(df_rescued):,} of the tracts just kept have")
            print(f"      < {MIN_POLICIES_PER_TRACT} policies in {year} alone "
                  f"({int(df_rescued['n_policies'].sum()):,} policies) — retained only")
            print(f"      because they passed the threshold in another analysis year.")

        # ------------------------------------------------------------------
        # Step D: ACS inner join and FIAR computation
        # ------------------------------------------------------------------
        print("\nStep D — ACS join and FIAR computation...")
        acs_path     = os.path.join(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=year))
        raw_acs_path = os.path.join(raw_dir, ACS_RAW_INCOME_FILENAME_TMPL.format(year=year))
        df_fiar, df_unmatched = compute_fiar(df_tract, acs_path, raw_acs_path, year, attrition_log)
        unmatched_rows.append(df_unmatched)

        # Print attrition report covering Steps C and D together
        print_attrition_report(attrition_log, n_start, len(df_fiar))

        # Tracts per state after ACS matching
        state_counts = (
            df_fiar.groupby("propertyState")["fips11"]
            .count()
            .rename("n_tracts")
            .reset_index()
            .sort_values("n_tracts")
        )
        print(f"\n  Tracts retained per state after ACS matching ({year}):")
        rows = list(state_counts.itertuples(index=False))
        n_cols = 3
        col_w = (len(rows) + n_cols - 1) // n_cols
        cols = [rows[i * col_w:(i + 1) * col_w] for i in range(n_cols)]
        for i in range(col_w):
            line = "  "
            for col in cols:
                if i < len(col):
                    line += f"    {col[i].propertyState:<4} {col[i].n_tracts:>5,}"
                else:
                    line += " " * 15
            print(line)
        print(f"    {'Total':<4} {state_counts['n_tracts'].sum():>5,}")

        # ------------------------------------------------------------------
        # Step E: national policy-weighted distribution
        # ------------------------------------------------------------------
        print(f"\nStep E — national policy-weighted FIAR distribution ({year})...")
        pct_row = compute_national_percentiles(df_fiar, year)
        # Carry the pre-filter (Steps A+B) totals alongside the final sample so
        # fiar_national_percentiles.csv can be reconciled without re-running the
        # script — see the reconciliation block below.
        pct_row["n_policies_raw"] = n_policies_raw
        pct_row["n_tracts_raw"]   = n_start
        percentile_rows.append(pct_row)

        # ------------------------------------------------------------------
        # Save tract-level output
        # ------------------------------------------------------------------
        df_out       = _reorder_output(df_fiar)
        output_path  = os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=year))
        df_out.to_parquet(output_path, index=False)
        print(f"\nSaved {len(df_out):,} tracts to {FIAR_TRACT_FILENAME_TMPL.format(year=year)}")

        df_fiar_by_year[year] = df_fiar

    # ------------------------------------------------------------------
    # Save unmatched-tract classification (Step D) — persisted so the
    # by-state mismatch breakdown doesn't live only in console output
    # (e.g. used by 10_figures.py).
    # ------------------------------------------------------------------
    df_unmatched_all = pd.concat(unmatched_rows, ignore_index=True)
    unmatched_cols   = ["year", "fips11", "state_fips", "propertyState", "n_policies", "category"]
    unmatched_path   = os.path.join(proc_dir, FIAR_UNMATCHED_FILENAME)
    df_unmatched_all[unmatched_cols].to_csv(unmatched_path, index=False)
    print(f"\nSaved {len(df_unmatched_all):,} unmatched-tract rows to {FIAR_UNMATCHED_FILENAME}")

    # Verify whether vintage-mismatch orphans confirm the re-geocoding hypothesis
    verify_vintage_orphan_hypothesis(df_unmatched_all)

    # ------------------------------------------------------------------
    # Save national percentiles CSV
    # ------------------------------------------------------------------
    df_pct = pd.DataFrame(percentile_rows)
    pct_path = os.path.join(proc_dir, FIAR_PERCENTILES_FILENAME)
    df_pct.to_csv(pct_path, index=False)
    print(f"\nSaved national percentiles to {FIAR_PERCENTILES_FILENAME}")
    print(df_pct.to_string(index=False))

    # ------------------------------------------------------------------
    # Reconciliation: does a year-over-year change in the FIAR analysis
    # sample (n_policies_total, post Steps C+D) reflect the underlying NFIP
    # book of business (n_policies_raw, Steps A+B only), or is it introduced
    # by the Step C/D filters? Computed fresh every run — see the per-year
    # Step D unmatched-tract breakdown above for the mechanism if the sign
    # flips between raw and final.
    # ------------------------------------------------------------------
    if len(YEARS) > 1:
        y0, y1 = YEARS[0], YEARS[-1]
        raw0 = int(df_pct.loc[df_pct["year"] == y0, "n_policies_raw"].iloc[0])
        raw1 = int(df_pct.loc[df_pct["year"] == y1, "n_policies_raw"].iloc[0])
        fin0 = int(df_pct.loc[df_pct["year"] == y0, "n_policies_total"].iloc[0])
        fin1 = int(df_pct.loc[df_pct["year"] == y1, "n_policies_total"].iloc[0])
        raw_delta, fin_delta = raw1 - raw0, fin1 - fin0
        print(f"\n  Reconciliation — raw (Steps A+B) vs. final analysis sample ({y0}->{y1}):")
        print(f"    Raw in-force policies: {raw0:>10,} -> {raw1:>10,}  "
              f"({raw_delta:+,}, {100 * raw_delta / raw0:+.2f}%)")
        print(f"    Final analysis sample: {fin0:>10,} -> {fin1:>10,}  "
              f"({fin_delta:+,}, {100 * fin_delta / fin0:+.2f}%)")
        if (raw_delta > 0) != (fin_delta > 0):
            print(f"    NOTE: sign flips between raw and final samples. This is a Step C/D")
            print(f"    filtering effect, not a change in underlying flood-insurance uptake —")
            print(f"    see the per-year Step D unmatched-tract breakdown printed above: the")
            print(f"    same set of tract-vintage-mismatched tracts carries far fewer policies")
            print(f"    in {y1} than in {y0}, and Step D excludes them from the final sample.")

    # ------------------------------------------------------------------
    # Step G: balanced-panel dispersion check (secondary finding — did
    # within-state burden inequality change during the RR2.0 rollout?
    # NOT the RQ's H1 test; see Step I below for that).
    # ------------------------------------------------------------------
    if len(YEARS) > 1:
        print(f"\n{'=' * 70}")
        print("Step G — balanced-panel dispersion check (secondary: RR2.0-transition inequality)")
        print(f"{'=' * 70}")
        df_dispersion = compute_panel_dispersion(df_fiar_by_year, (YEARS[0], YEARS[-1]))
        dispersion_path = os.path.join(proc_dir, FIAR_PANEL_DISPERSION_FILENAME)
        df_dispersion.to_csv(dispersion_path, index=False)
        print(f"\nSaved panel dispersion table to {FIAR_PANEL_DISPERSION_FILENAME}")

        df_boot = bootstrap_dispersion_test(df_fiar_by_year, (YEARS[0], YEARS[-1]))
        boot_path = os.path.join(proc_dir, FIAR_PANEL_DISPERSION_BOOTSTRAP_FILENAME)
        df_boot.to_csv(boot_path, index=False)
        print(f"\nSaved bootstrap significance test to {FIAR_PANEL_DISPERSION_BOOTSTRAP_FILENAME}")

    # ------------------------------------------------------------------
    # Step H: FL vs AZ rank gap and 51-state NRI-EAL correlation (H2)
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}")
    print("Step H — FL vs AZ rank gap and 51-state NRI-EAL correlation (H2)")
    print(f"{'=' * 70}")

    df_nri = load_fema_nri_state_eal(raw_dir)
    df_state_rank = compute_state_rank_summary(df_fiar_by_year, YEARS, df_nri)
    state_rank_path = os.path.join(proc_dir, FIAR_H2_STATE_RANK_FILENAME)
    df_state_rank.to_csv(state_rank_path, index=False)
    print(f"\nSaved state rank summary to {FIAR_H2_STATE_RANK_FILENAME}")

    print("\nH2 part 1 — FL vs AZ median national rank gap (bootstrap test):")
    df_flaz = test_fl_az_rank_gap(df_fiar_by_year, YEARS)
    flaz_path = os.path.join(proc_dir, FIAR_H2_FLAZ_TEST_FILENAME)
    df_flaz.to_csv(flaz_path, index=False)
    print(f"\nSaved FL-AZ rank test to {FIAR_H2_FLAZ_TEST_FILENAME}")

    print("\nH2 part 2 — state median rank vs. FEMA NRI flood EAL (permutation test):")
    df_corr = pd.concat([
        test_state_rank_eal_correlation(df_state_rank, YEARS, eal_col="FLOOD_EALT"),
        test_state_rank_eal_correlation(df_state_rank, YEARS, eal_col="FLOOD_EALT_per_tract"),
    ], ignore_index=True)
    corr_path = os.path.join(proc_dir, FIAR_H2_CORR_FILENAME)
    df_corr.to_csv(corr_path, index=False)
    print(f"\nSaved state rank-EAL correlation test to {FIAR_H2_CORR_FILENAME}")

    # ------------------------------------------------------------------
    # Step I: fully-implemented distribution vs. pre-reform benchmarks (H1,
    # the RQ's primary test — see module docstring)
    # ------------------------------------------------------------------
    rq_year = YEARS[-1]  # "fully implemented" cross-section, see Step I docstring
    print(f"\n{'=' * 70}")
    print(f"Step I — {rq_year} distribution vs. pre-reform benchmarks (H1)")
    print(f"{'=' * 70}")
    df_h1_benchmark = test_benchmark_comparison(df_fiar_by_year, rq_year)
    h1_benchmark_path = os.path.join(proc_dir, FIAR_H1_BENCHMARK_FILENAME)
    df_h1_benchmark.to_csv(h1_benchmark_path, index=False)
    print(f"\nSaved H1 benchmark test to {FIAR_H1_BENCHMARK_FILENAME}")

    # ------------------------------------------------------------------
    # Step K: coastal vs. inland FIAR comparison
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}")
    print("Step K — coastal vs. inland FIAR comparison (CFLD_EALT > 0 in FEMA NRI)")
    print(f"{'=' * 70}")
    nri_path = os.path.join(raw_dir, NRI_CSV_FILENAME)
    df_coastal_inland = compute_coastal_inland_comparison(
        df_fiar_by_year, YEARS, nri_path
    )
    coastal_path = os.path.join(proc_dir, FIAR_COASTAL_INLAND_FILENAME)
    df_coastal_inland.to_csv(coastal_path, index=False)
    print(f"\nSaved coastal/inland comparison to {FIAR_COASTAL_INLAND_FILENAME}")

    # ------------------------------------------------------------------
    # Robustness 1: 1-year ACS income
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}")
    print("Robustness 1 — 1-year ACS income (national/state level)")
    print(f"{'=' * 70}")
    df_rob = run_robustness_oneyear(df_fiar_by_year)
    rob_path = os.path.join(proc_dir, FIAR_ROBUSTNESS_FILENAME)
    df_rob.to_csv(rob_path, index=False)
    print(f"\nSaved robustness table to {FIAR_ROBUSTNESS_FILENAME}")

    # ------------------------------------------------------------------
    # Robustness 2: building-only premium
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}")
    print("Robustness 2 — building-only premium (totalContentsInsuranceCoverage == 0)")
    print(f"{'=' * 70}")
    df_bo_rob = compute_building_only_robustness(
        con, nfip_path, proc_dir, YEARS, df_fiar_by_year, MIN_POLICIES_PER_TRACT
    )
    bo_rob_path = os.path.join(proc_dir, FIAR_BUILDING_ONLY_FILENAME)
    df_bo_rob.to_csv(bo_rob_path, index=False)
    print(f"\nSaved building-only robustness table to {FIAR_BUILDING_ONLY_FILENAME}")

    # ------------------------------------------------------------------
    # RQ summary: consolidate the three RQ clauses (distribution, benchmark
    # comparison, FL/AZ location) for the "fully implemented" year into one
    # block, pulling from results already computed above — no new analysis.
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}")
    print(f"RESEARCH QUESTION SUMMARY — {rq_year} (fully implemented RR2.0)")
    print(f"{'=' * 70}")

    pct_row = next(r for r in percentile_rows if r["year"] == rq_year)
    print(f"\n1. National policy-weighted FIAR_median distribution ({rq_year}):")
    for q in FIAR_PERCENTILES:
        print(f"     P{q:<2}: {pct_row[f'P{q}']:.4f} ({100*pct_row[f'P{q}']:.2f}%)")

    print(f"\n2. H1 — departure from pre-reform benchmarks (median level + upper-tail):")
    for _, r in df_h1_benchmark.iterrows():
        if np.isfinite(r["benchmark"]):
            in_ci    = r.get("benchmark_in_ci", float("nan"))
            ci_label = ("benchmark within 95% CI" if in_ci is True
                        else "benchmark outside 95% CI" if in_ci is False
                        else "")
            sig = "significant" if r["p_value_one_sided"] < 0.05 else "not significant"
            print(f"     {r['metric']:<16} {r['point_estimate']:.4f}  "
                  f"95%CI=[{r['ci_lo']:.4f},{r['ci_hi']:.4f}]  "
                  f"benchmark={r['benchmark']:.4f}  [{ci_label}]  "
                  f"({sig}, p={r['p_value_one_sided']:.4f})")
        else:
            print(f"     {r['metric']:<16} {r['point_estimate']:.4f}  "
                  f"95%CI=[{r['ci_lo']:.4f},{r['ci_hi']:.4f}]  "
                  f"(upper-tail concentration — no published benchmark)")

    fl_az_row = df_state_rank[
        (df_state_rank["year"] == rq_year) & df_state_rank["state_abbr"].isin(["FL", "AZ"])
    ]
    print(f"\n3. Florida and Arizona within this distribution ({rq_year}):")
    for _, r in fl_az_row.iterrows():
        print(f"     {r['state_abbr']}: median national rank = {r['median_rank']:.1f} "
              f"(n_tracts={int(r['n_tracts']):,})")
    flaz_row = df_flaz[df_flaz["year"] == rq_year].iloc[0]
    print(f"     Gap (FL - AZ) = {flaz_row['gap_FL_minus_AZ']:+.2f}  "
          f"[{flaz_row['ci_lo']:+.2f}, {flaz_row['ci_hi']:+.2f}]  p={flaz_row['p_value']:.4f}")

    print("\nScript finished.")


if __name__ == "__main__":
    main()
