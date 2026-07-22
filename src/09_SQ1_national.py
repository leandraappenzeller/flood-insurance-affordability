"""
09_SQ1_national.PY — SQ1: affordability overview, FIAR distribution & the H1 benchmark test
============================================================================
SUBQUESTION 1
-------------
"What is the post-RR2.0 distribution of household flood-insurance burden across
U.S. census tracts under fully implemented risk-based pricing, and how does it
compare to pre-reform benchmarks?"

H1
--
Fully implemented risk-based pricing is associated with a 
FIAR that departs systematically from pre-reform literature
benchmarks (CBO 2017, Choi et al. 2024).

SCOPE
--------------
The FIAR calculation itself, the national distribution/
percentiles, its dispersion/concentration, and the H1 benchmark comparison.
Robustness tests live in 09b_SQ1_robustness.py.

This file owns the FIAR CALCULATION: it reads the matched tract file from
07_ACSNFIPMatch.py, computes FIAR_median/FIAR_mean/FIAR_k, and writes the SHARED
fiar_tract_{YEAR}.parquet that the threshold (10), comparison (11), and equity (12)
scripts consume — so 09 must run after 07 and before those downstream scripts.

INPUT
-----
  data/processed/matched_tract_{YEAR}.parquet   (07_ACSNFIPMatch.py) — matched
                                                NFIP premium stats + ACS income +
                                                B19001 brackets, all states, NO FIAR
  data/processed/fiar_sample_counts.csv         (07_ACSNFIPMatch.py) — per-year
                                                raw (Steps A+B) sample counts,
                                                carried through as context columns
  data/processed/nfip_sfh_analysis.parquet      (03_nfip_filters_applied.py) — raw
                                                in-force policy rows; Part 1 top-premium
                                                tables + Part 3 response components
  data/raw/acs_B19013_{YEAR}.parquet            (ACS pull) — tract names + a 2020-ACS
                                                presence flag for the Part 1 overview

OUTPUT
------
  data/processed/fiar_tract_{YEAR}.parquet            SHARED — matched tract file
                                                      with FIAR_median/FIAR_mean/FIAR_k
                                                      added (consumed by every subquestion)
  data/processed/fiar_national_percentiles.csv        national distribution (Step 2)
  data/processed/fiar_panel_dispersion.csv            balanced-panel dispersion (Step 3)
  data/processed/fiar_panel_dispersion_bootstrap.csv  dispersion CIs/p-values (Step 3)
  data/processed/fiar_h1_benchmark_test.csv           H1 benchmark test (Step 4)
  data/processed/fiar_response_gradient.csv           Part 2 dose-response curves
  data/processed/fiar_response_association.csv        Part 2 rank/slope/semi-elasticity
  (the dose-response FIGURES are drawn by 15_figures.py from fiar_response_gradient.csv)
  (Part 1 affordability overview prints console tables only — no files)

STEPS
-----
PART 1 — affordability overview (illustrative; migrated from 16_illustration.py):
  Overview 1  report_top_tracts()       top-N tracts by median premium (raw +
                                        policy-floor robust lists).
  Overview 2  attach_income_fiar()      median HH income + FIAR for those
                                        top-premium tracts.
  Overview 3  top_tracts_by_fiar()      the top-N tracts by FIAR itself (highest
                                        affordability burden).
  Console tables only; reads the shared fiar_tract_{YEAR} written by Step 1.

PART 2 — the national FIAR distribution & the H1 benchmark comparison
  Step 1  compute_fiar_ratios()   [shared foundation — runs first, writes fiar_tract]
          FIAR_median (CBO analog), FIAR_mean (Choi analog), 16 FIAR_k from the
          matched tract file; writes the shared fiar_tract_{YEAR}.parquet.
  Step 2  compute_national_percentiles()
          Policy-weighted national FIAR_median distribution + CBO/Choi-analog
          equally-weighted medians for literature comparison. All states.
  Step 3  compute_panel_dispersion() + bootstrap_dispersion_test()   [descriptive]
          Distribution-shape characterisation (NOT an H1 claim): P90/P50 and
          P95/P50 on the BALANCED PANEL, stratified by tercile of share_RR2 (cut
          on the earlier year), with a cluster-free nonparametric bootstrap. The
          full-cross-section concentration view (no composition restriction) lives
          in 09b_SQ1_robustness.py (ROB5).
  Step 4  test_benchmark_comparison()   [H1 test]
          H1: does the LATER (fully implemented) year's equally-weighted FIAR_median
          depart from CBO (0.8%) / Choi (1.0%)? One-sample, one-sided bootstrap on
          the SAME equally-weighted aggregation each benchmark itself uses; the 95%
          CI lower bound vs. the benchmark is the primary inferential quantity.
          Upper-tail P90/P50, P95/P50 reported descriptively alongside.

Also: a cross-year real-terms premium comparison (BLS CPI-U), documenting the
change in the policy-weighted median premium during the RR2.0 rollout.

PART 3 — the FIAR x coverage-response link (dose-response; migrated from 09_fiar_response.py):
  Step 5  build_link_panel()    attach CER/CDI/DII/CTU responses to the baseline
          fiar_tract on the shared raw-censusTract key.
  Step 6  compute_gradient()    per-outcome FIAR-decile dose-response curve, policy-
          weighted, with county-cluster bootstrap CIs.
  Step 7  compute_association() Spearman rho + per-pp slope + burden semi-elasticity
          (per doubling of FIAR), all county-cluster-robust.
  The SQ1 behavioural premise for 10_SQ2_threshold.py's kink test: does each response
  rise MONOTONICALLY with burden, before 10 asks whether it JUMPS at a threshold?
  National only.
"""

# =============================================================
# IMPORTS
# =============================================================
import sys
import os
import math
from collections.abc import Sequence
from typing import cast, Callable

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import (
    YEARS,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
    FIAR_PERCENTILES,
    MIN_POLICIES_PER_TRACT,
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
#   policy-weighting mentioned).  Analog: FIAR_median = median_premium /
#   median_hh_income; comparable aggregate = equally-weighted tract median.
#   FIAR_median is the main indicator this analysis focuses on.
#
# Choi et al. (2024): "The effect of flood exposure on insurance adoption among
#   US households."  Reports a "calculated national median cost burden of 1%" and
#   uses 1% as a binary high/low cutoff.  Exact aggregation (equal- vs policy-
#   weighted) is not documented in the paper or on Zenodo.  Analog: FIAR_mean =
#   mean_premium / median_hh_income; comparable aggregate = equally-weighted median.
CBO_BENCHMARK:  float = 0.008   # [*] only change with a new source -- CBO (2017), p. 21
CHOI_BENCHMARK: float = 0.010   # [*] only change with a new source -- Choi et al. (2024); aggregation unclear
RANDOM_SEED:    int   = 42      # [~] freely adjustable -- affects bootstrap draws, not point estimates

# BLS CPI-U annual averages (Series CUUR0000SA0, All Urban Consumers, All Items,
# 1982–84=100). Used for cross-year real-terms premium comparison.
# Source: U.S. Bureau of Labor Statistics, "Consumer Price Index for All Urban
#   Consumers: All Items in U.S. City Average" (CUUR0000SA0), Annual average,
#   https://www.bls.gov/cpi/data.htm  (accessed 2026-06-25).
# [*] verify and extend when analysis years change.
CPI_U: dict[int, float] = {
    2023: 304.702,
    2024: 313.689,
}

# --- FIAR calculation constants ---
# B19001 income-bracket dollar midpoints (USD), used to build FIAR_k =
# mean_premium / midpoint_k. The bracket COLUMN NAMES live with the match stage
# (07_ACSNFIPMatch.py, B19001_COLS); the midpoints and the FIAR_k output columns
# live here because they are part of the FIAR calculation.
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
B19001_COLS: list[str] = list(B19001_MIDPOINTS.keys())            # [-] derived -- do not edit
FIAR_K_COLS: list[str] = [f"FIAR_{col}" for col in B19001_COLS]   # [-] derived -- do not edit

# Input filenames (relative to PROCESSED_DATA_DIR)
MATCHED_TRACT_FILENAME_TMPL = "matched_tract_{year}.parquet"   # from 07_ACSNFIPMatch.py
FIAR_SAMPLE_COUNTS_FILENAME = "fiar_sample_counts.csv"         # from 07_ACSNFIPMatch.py

# Output filenames (relative to PROCESSED_DATA_DIR)
# The FIAR calculation writes the SHARED tract file every subquestion consumes.
FIAR_TRACT_FILENAME_TMPL = "fiar_tract_{year}.parquet"
FIAR_PERCENTILES_FILENAME = "fiar_national_percentiles.csv"
FIAR_PANEL_DISPERSION_FILENAME = "fiar_panel_dispersion.csv"
FIAR_PANEL_DISPERSION_BOOTSTRAP_FILENAME = "fiar_panel_dispersion_bootstrap.csv"
FIAR_H1_BENCHMARK_FILENAME = "fiar_h1_benchmark_test.csv"


# =============================================================
# DOSE-RESPONSE CONFIG  (Part 2 — the FIAR x coverage-response link)
# =============================================================
# The behavioural premise for SQ2: does each coverage-erosion response
# (CER/CDI/DII) rise MONOTONICALLY with affordability burden (FIAR) at all,
# before 10_SQ2_threshold.py asks whether that rise is a DISCONTINUITY at a
# threshold tau*? Migrated from the old standalone 09_fiar_response.py.
BASELINE_YEAR: int = min(YEARS)                            # burden + weight year (= response denominator year)
OUTCOME_YEARS: tuple[int, int] = (min(YEARS), max(YEARS))  # (earlier, later) for the responses

# Which FIAR definition(s) to run the whole link on. "CBO" (FIAR_median) is the
# project headline; "Choi" (FIAR_mean) is the sensitivity. Every output row is
# tagged by fiar_definition.
FIAR_DEFINITIONS: list[str] = ["CBO"]            # add "Choi" to also run the mean-premium analog
FIAR_DEFINITION_COL: dict[str, str] = {
    "CBO":  "FIAR_median",
    "Choi": "FIAR_mean",
}

# Which coverage-response outcomes to run the dose-response link on. The DEFAULT
# {CER, CDI, DII} mirrors 10_SQ2_threshold.py's threshold outcomes exactly, so
# this is the SQ1 bivariate premise for 10's SQ2 kink test, outcome-for-outcome.
# Add "CTU" (contents take-up) to run it too: available, but OFF by default (10
# does not test it and it is the noisiest, most combined-deductible-confounded margin).
OUTCOMES: list[str] = ["CER", "CDI", "DII"]

# Per-outcome metadata: (human label, what a POSITIVE value means, which sample
# the outcome is defined on). CER is the only EXTENSIVE-count outcome that retains
# full exits (n_Y1=0 -> 1.0) and gets the re-geocoding safeguard; the others are
# intensive/contents margins defined only on survivors (n_Y1>0). ASCII only
# (Windows cp1252 consoles choke on em-dashes; same convention as 08).
OUTCOME_META: dict[str, dict[str, str]] = {
    "CER": dict(label="Coverage Erosion Rate",
                adverse="policies eroded (extensive count margin)",
                sample="baseline - exits retained (CER=1.0)"),
    "CDI": dict(label="Coverage Decline Index",
                adverse="mean $ coverage per policy fell (intensive margin)",
                sample="survivors - >=1 in-force policy in both years"),
    "DII": dict(label="Deductible Increase Index",
                adverse="mean building deductible rose (intensive margin)",
                sample="survivors - >=1 in-force policy in both years"),
    "CTU": dict(label="Contents Take-Up fall",
                adverse="share buying contents cover fell (extensive contents margin)",
                sample="survivors - >=1 in-force policy in both years"),
}
CER_OUTCOME: str = "CER"   # the one outcome that keeps full-exit tracts + the re-geocoding safeguard

# Dose-response reporting scope. SQ1 is NATIONAL ONLY (see module docstring) — the
# FL/AZ dose-response comparison is SQ3 (11_SQ3_statecomparison.py), so it is NOT run
# here; set RESPONSE_SCOPES=["NATIONAL","FL","AZ"] only to inspect it ad hoc.
RESPONSE_SCOPES: list[str] = ["NATIONAL"]

N_BINS: int = 10                                 # FIAR quantile bins for the gradient (deciles)
N_BOOT: int = 2_000                              # county-cluster bootstrap replicates
N_PERM: int = 999                                # Spearman permutation replicates
MIN_POLICIES: int = MIN_POLICIES_PER_TRACT       # = 10; already imposed upstream — diagnostic check only

# Re-geocoding safeguard (verbatim from 10_SQ2_threshold.py, Section 3.5): a near-1
# |CER| swing offset within its own county is a 2010-vs-2020 boundary artifact, not
# a genuine exit. Removed in the "regeocode_safeguarded" association sample (CER only).
REGEOCODE_CER_THRESHOLD: float = 0.80
REGEOCODE_OFFSET_RATIO: float = 0.50

# Deductible-code -> USD schedule for the building-deductible mean that drives DII.
# Verbatim from 10_SQ2_threshold.py::DEDUCTIBLE_USD (itself a copy of
# 02_nfip_quality_check.py's map). Code 'H' ($200, Group Flood) is excluded upstream
# by 03_ Filter 8 and never matched; NULL codes are ignored by AVG.
DEDUCTIBLE_USD: dict[str, float] = {
    "0": 500.0, "1": 1_000.0, "2": 2_000.0, "3": 3_000.0, "4": 4_000.0,
    "5": 5_000.0, "9": 750.0, "A": 10_000.0, "B": 15_000.0, "C": 20_000.0,
    "D": 25_000.0, "E": 50_000.0, "F": 1_250.0, "G": 1_500.0, "H": 200.0,
}

# Dose-response filenames
NFIP_ANALYSIS_FILENAME = "nfip_sfh_analysis.parquet"          # from 03_nfip_filters_applied.py
GRADIENT_FILENAME = "fiar_response_gradient.csv"
ASSOCIATION_FILENAME = "fiar_response_association.csv"

# Type alias for the dose-response attrition log: (filter_id, description, n_removed, n_remaining)
AttritionLog = list[tuple[str, str, int, int]]

# --- Affordability-overview constants (Part 1 illustrative tables) ---
TOP_N: int = 10                          # rows in each top-N illustration table
MIN_POLICIES_OVERVIEW: int = 10          # policy-count floor for the "robust" top lists
FIAR_OVERVIEW_DEF: str = "FIAR_median"   # headline (CBO); "FIAR_mean" = Choi definition
ACS_B19013_FILENAME_TMPL = "acs_B19013_{year}.parquet"   # raw ACS pull: tract names + 2020-ACS flag


# =============================================================
# PART 1 — AFFORDABILITY OVERVIEW (illustrative top-N tables)
# =============================================================
# Concrete, human-readable examples that anchor the SQ1 narrative BEFORE the formal
# distribution/benchmark analysis: which tracts pay the most, what their income and
# affordability burden (FIAR) look like, and which tracts carry the highest FIAR.
# Console tables only — nothing here feeds the downstream pipeline. Migrated from the
# former 16_illustration.py (Blocks 1-3). Reads the shared fiar_tract_{year} written by
# the FIAR calculation (Step 1), so run_affordability_overview() runs AFTER it in main().

def top_tracts_by_median_premium(
    nfip_path: str, min_policies: int = 1, top_n: int = TOP_N,
    year: "int | None" = None,
) -> pd.DataFrame:
    """Top *top_n* census tracts by median policyCost, keeping tracts with at least
    *min_policies* in-force policies. If *year* is given, only policies IN FORCE in
    that year are counted (effective on/before Dec 31, terminating on/after Jan 1) —
    the same in-force definition used elsewhere in the pipeline."""
    where = ""
    if year is not None:
        where = (f"WHERE policyEffectiveDate  <= '{year}-12-31' "
                 f"AND policyTerminationDate >= '{year}-01-01'")
    con = duckdb.connect()
    try:
        df = con.execute(f"""
            SELECT censusTract,
                   any_value(propertyState) AS state,
                   any_value(countyCode)    AS county_fips,
                   COUNT(*)                 AS n_policies,
                   median(policyCost)       AS median_premium,
                   min(policyCost)          AS min_premium,
                   max(policyCost)          AS max_premium
            FROM read_parquet('{nfip_path}')
            {where}
            GROUP BY censusTract
            HAVING COUNT(*) >= {min_policies}
            ORDER BY median_premium DESC, n_policies DESC
            LIMIT {top_n}
        """).df()
    finally:
        con.close()
    return df


def _print_premium_table(df: pd.DataFrame) -> None:
    """Print a top-premium table with the dollar columns formatted."""
    show = df.copy()
    for col in ("median_premium", "min_premium", "max_premium"):
        show[col] = show[col].map(lambda v: f"${v:,.0f}")
    print(show.to_string(index=False))


def report_top_tracts(nfip_path: str, scope_label: str, year: "int | None" = None) -> None:
    """Print the three standard tables (raw / >=10 / >=30 policies) for one scope."""
    print(f"\n{'=' * 70}\nTop {TOP_N} census tracts by median premium — RAW (no policy floor) "
          f"[{scope_label}]\n{'=' * 70}")
    print("NOTE: most rows carry only 1-4 policies, so the 'median' is one/two contracts.")
    _print_premium_table(top_tracts_by_median_premium(nfip_path, min_policies=1, year=year))
    for floor in (10, 30):
        print(f"\n{'=' * 70}\nTop {TOP_N} census tracts by median premium — >= {floor} policies "
              f"(robust) [{scope_label}]\n{'=' * 70}")
        _print_premium_table(top_tracts_by_median_premium(nfip_path, min_policies=floor, year=year))


def attach_income_fiar(tracts: pd.DataFrame, proc_dir: str, raw_dir: str, year: int) -> pd.DataFrame:
    """Left-join the pipeline's tract income + FIAR_median (fiar_tract_{year}.parquet,
    written by this script's Step 1) and a raw-B19013 presence flag / tract name onto
    *tracts* (keyed by censusTract == fips11, both zero-padded to 11).

    fiar_tract already carries the crosswalk-rescued (imputed-income) 2010-vintage tracts
    that a naive 2020 B19013 join misses, so income/FIAR are present there even when the
    raw B19013 has nothing; `in_2020_acs` flags which tracts came straight from B19013 vs.
    were vintage-rescued (imputed income)."""
    fiar = pd.read_parquet(
        os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=year)),
        columns=["fips11", "median_hh_income", "FIAR_median"],
    )
    fiar["fips11"] = fiar["fips11"].astype(str).str.zfill(11)
    b19 = pd.read_parquet(
        os.path.join(raw_dir, ACS_B19013_FILENAME_TMPL.format(year=year)), columns=["fips11", "name"],
    )
    b19["fips11"] = b19["fips11"].astype(str).str.zfill(11)
    b19["in_2020_acs"] = True

    out = tracts.copy()
    out["censusTract"] = out["censusTract"].astype(str).str.zfill(11)
    out = out.merge(fiar, left_on="censusTract", right_on="fips11", how="left").drop(columns="fips11")
    out = out.merge(b19, left_on="censusTract", right_on="fips11", how="left").drop(columns="fips11")
    out["in_2020_acs"] = out["in_2020_acs"].fillna(False)
    return out


def top_tracts_by_fiar(proc_dir: str, year: int, min_policies: int = 1, top_n: int = TOP_N,
                       fiar_col: str = FIAR_OVERVIEW_DEF) -> pd.DataFrame:
    """Top *top_n* tracts by *fiar_col*, keeping tracts with >= *min_policies* policies,
    read from fiar_tract_{year}.parquet (this script's Step 1). FIAR_median == median_premium
    / median_hh_income, so a tract lands here because the premium is very high, the median
    income very low, or both."""
    fiar = pd.read_parquet(
        os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=year)),
        columns=["fips11", "propertyState", "n_policies", "median_premium",
                 "median_hh_income", "FIAR_median", "FIAR_mean"],
    )
    fiar = fiar[fiar["n_policies"] >= min_policies].copy()
    fiar = fiar.sort_values([fiar_col, "n_policies"], ascending=[False, False]).head(top_n)
    fiar = fiar.rename(columns={"fips11": "censusTract", "propertyState": "state"})
    fiar["censusTract"] = fiar["censusTract"].astype(str).str.zfill(11)
    return fiar.reset_index(drop=True)


def _print_fiar_table(df: pd.DataFrame) -> None:
    """Print a top-FIAR table with dollar/percent columns and the income-source flag."""
    show = df.copy()
    show["median_premium"] = show["median_premium"].map(
        lambda v: "n/a" if pd.isna(v) else f"${v:,.0f}")
    show["median_hh_income"] = show["median_hh_income"].map(
        lambda v: "n/a" if pd.isna(v) else f"${v:,.0f}")
    for col in ("FIAR_median", "FIAR_mean"):
        show[col] = show[col].map(lambda v: "n/a" if pd.isna(v) else f"{v * 100:.2f}%")
    show["income_source"] = show["in_2020_acs"].map(
        lambda b: "2020 ACS" if b else "vintage-rescued (imputed)")
    show["name"] = show["name"].fillna("2010-vintage tract (not in 2020 ACS)")
    print(show[["censusTract", "state", "n_policies", "median_premium", "median_hh_income",
                "FIAR_median", "FIAR_mean", "income_source", "name"]].to_string(index=False))


def run_affordability_overview(proc_dir: str, raw_dir: str) -> None:
    """
    PART 1 — affordability overview (illustrative). Three console tables:
      Overview 1  top-N tracts by median premium (raw + policy-floor robust lists),
                  all years pooled and in force in the later analysis year.
      Overview 2  median HH income + FIAR for those top-premium tracts.
      Overview 3  the top-N tracts by FIAR itself (highest affordability burden).
    Reads the shared fiar_tract_{year}.parquet (Step 1) and the raw NFIP analysis file;
    prints only. Migrated from 16_illustration.py (Blocks 1-3).
    """
    nfip_path = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME)
    later_year = max(YEARS)

    print(f"\n{'#' * 70}\n# PART 1 — AFFORDABILITY OVERVIEW (illustrative)\n{'#' * 70}")

    # --- Overview 1: top census tracts by median premium ---
    print("\n----- Overview 1: top tracts by median premium -----")
    report_top_tracts(nfip_path, "all years pooled")
    report_top_tracts(nfip_path, f"in force in {later_year}", year=later_year)

    # --- Overview 2: income + FIAR for the top-premium tracts ---
    print("\n----- Overview 2: income + FIAR for the top-premium tracts -----")
    top_prem = top_tracts_by_median_premium(nfip_path, min_policies=MIN_POLICIES_OVERVIEW, year=later_year)
    with_income = attach_income_fiar(top_prem, proc_dir, raw_dir, year=later_year)
    print(f"\n{'=' * 70}\nTop {TOP_N} tracts by median premium (in force {later_year}, "
          f">= {MIN_POLICIES_OVERVIEW} policies) + median HH income & FIAR (fiar_tract_{later_year})\n{'=' * 70}")
    show = with_income.copy()
    show["median_premium"] = show["median_premium"].map(lambda v: f"${v:,.0f}")
    show["median_hh_income"] = show["median_hh_income"].map(
        lambda v: "n/a" if pd.isna(v) else f"${v:,.0f}")
    show["FIAR_median"] = show["FIAR_median"].map(lambda v: "n/a" if pd.isna(v) else f"{v * 100:.2f}%")
    show["income_source"] = with_income["in_2020_acs"].map(
        lambda b: "2020 ACS" if b else "vintage-rescued (imputed)")
    show["name"] = show["name"].fillna("2010-vintage tract (not in 2020 ACS)")
    print(show[["censusTract", "state", "county_fips", "n_policies", "median_premium",
                "median_hh_income", "FIAR_median", "income_source", "name"]].to_string(index=False))

    # --- Overview 3: the top-N tracts by FIAR (highest affordability burden) ---
    print("\n----- Overview 3: top tracts by FIAR (highest affordability burden) -----")
    for floor in (1, MIN_POLICIES_OVERVIEW):
        note = "RAW (no policy floor)" if floor == 1 else f">= {floor} policies (robust)"
        top = top_tracts_by_fiar(proc_dir, later_year, min_policies=floor)
        # reuse Overview 2's name / in_2020_acs join (pass a censusTract-only frame)
        named = attach_income_fiar(top[["censusTract"]], proc_dir, raw_dir, year=later_year)
        top = top.merge(named[["censusTract", "name", "in_2020_acs"]], on="censusTract", how="left")
        print(f"\n{'=' * 70}\nTop {TOP_N} tracts by {FIAR_OVERVIEW_DEF} (in force {later_year}) — {note}"
              f"\n{'=' * 70}")
        if floor == 1:
            print("NOTE: most rows carry only 1-4 policies, so the premium (hence FIAR) is one/two contracts.")
        _print_fiar_table(top)


# =============================================================
# STEP 1 — FIAR CALCULATION (shared foundation for all parts)
# =============================================================

def compute_fiar_ratios(df_matched: pd.DataFrame) -> pd.DataFrame:
    """
    Compute the FIAR indicators from a matched tract file (07_ACSNFIPMatch.py's
    matched_tract_{year}.parquet: NFIP premium stats + ACS median_hh_income +
    B19001 brackets). This is the SQ1 FIAR calculation.

      FIAR_median = median_premium / median_hh_income  (B19013)  — CBO (2017) analog
                    (CBO uses tract median premium, equally weights tracts; the main
                    indicator the rest of the analysis focuses on)
      FIAR_mean   = mean_premium   / median_hh_income  (B19013)  — Choi et al. (2024) analog
      FIAR_k      = mean_premium   / midpoint_k        (B19001, 16 income brackets)
    """
    df = df_matched.copy()
    df["FIAR_median"] = df["median_premium"] / df["median_hh_income"]
    df["FIAR_mean"]   = df["mean_premium"]   / df["median_hh_income"]
    for col, midpoint in B19001_MIDPOINTS.items():
        df[f"FIAR_{col}"] = df["mean_premium"] / midpoint
    return df


def _reorder_fiar_output(df: pd.DataFrame) -> pd.DataFrame:
    """Canonical column order for the shared fiar_tract_{year}.parquet output."""
    static_cols = [
        "fips11", "state_fips", "propertyState", "analysis_year",
        "n_policies", "mean_premium", "median_premium", "share_with_contents",
        "share_RR2", "median_hh_income", "FIAR_median", "FIAR_mean",
    ]
    bracket_cols = B19001_COLS + ["hh_total"]
    ordered = static_cols + FIAR_K_COLS + bracket_cols
    extra = [c for c in df.columns if c not in ordered]
    return df[ordered + extra]


# =============================================================
# STEP 2 — national policy-weighted distribution and percentiles
# =============================================================

def policy_weighted_quantiles(
    fiar: np.ndarray,
    weights: np.ndarray,
    quantiles: Sequence[float],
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

    # No usable tracts (e.g. a degenerate bootstrap resample of a thin bin):
    # return NaNs rather than indexing into an empty cumulative-weight array.
    if fiar.size == 0:
        return [float("nan")] * len(quantiles)

    sorter  = np.argsort(fiar)
    fiar    = fiar[sorter]
    weights = weights[sorter]

    # Midpoint-based cumulative proportion for smooth interpolation.
    # cumulative weight at the MIDPOINT of each tract's weight interval.
    cum      = np.cumsum(weights)
    cum_mid  = (cum - 0.5 * weights) / cum[-1]

    return [float(np.interp(q / 100.0, cum_mid, fiar)) for q in quantiles]


def compute_national_percentiles(
    df_fiar: pd.DataFrame,
    year: int,
) -> dict[str, object]:
    """
    Step 2: compute the national distribution of FIAR_median (policy-weighted)
    and literature-comparable aggregates, and return a row dict for
    fiar_national_percentiles.csv.

    Parameters
    ----------
    df_fiar : pd.DataFrame
        Tract-level FIAR DataFrame (fiar_tract_{year}.parquet).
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
# STEP 3 — distribution dispersion across the RR2.0 rollout (descriptive)
# =============================================================

def _build_panel_and_bins(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: tuple[int, int],
    n_bins: int,
    print_strata: bool = True,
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
        if print_strata:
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
        if print_strata:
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
    Step 3 significance test: is the year-over-year change in P90/P50 and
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
        Mapping year -> tract-level FIAR DataFrame.
    years : tuple[int, int]
        (earlier_year, later_year), e.g. (2023, 2024).
    n_bins : int
        Number of share_RR2 quantile strata (must match the call to
        compute_panel_dispersion() for the two outputs to line up).
    n_boot : int
        Number of bootstrap replicates per bin.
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
    # Rebuild the same balanced panel/bins as compute_panel_dispersion(); suppress
    # the stratification printout, which that function already emitted this run.
    p0, p1, bin_of_tract = _build_panel_and_bins(df_fiar_by_year, years, n_bins, print_strata=False)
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
    Step 3 (DESCRIPTIVE — not an H1 test): did the national, policy-weighted
    FIAR_median distribution grow more dispersed (P90/P50, P95/P50 both higher)
    from years[0] to years[1], net of (a) sample-composition change and (b) NFIP
    Risk Rating 2.0's known mechanical re-rating of upper-tail premiums? This
    characterises the distribution's shape (SQ1's "what is the distribution");
    the H1 hypothesis test is the benchmark comparison in Step 4.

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
        Mapping year -> tract-level FIAR DataFrame; must include fips11,
        FIAR_median, n_policies, share_RR2.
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
    print(f"\n--- STEP 3: BALANCED-PANEL DISPERSION (descriptive, {y0} vs {y1}) ---")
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
# STEP 4 — departure from pre-reform benchmarks (H1 test)
# =============================================================

def test_benchmark_comparison(
    df_fiar_by_year: dict[int, pd.DataFrame],
    year: int,
    n_boot: int = 5_000,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    Step 4: H1 test — under fully implemented risk-based pricing (*year*, e.g.
    2024; mean share_RR2 ~100% nationally by 2024, the clean "fully implemented"
    cross-section unlike 2023's ~92%), does the national FIAR_median depart from
    pre-reform literature benchmarks (CBO 2017, Choi et al. 2024)?

    H1: "Fully implemented risk-based pricing is associated with a policy-weighted
    FIAR_median that departs systematically from pre-reform literature benchmarks
    (CBO 2017, Choi et al. 2024)."

    Primary test (the H1 inference):
      Median departure from each benchmark: tests the SAME aggregation each
      benchmark itself uses (CBO and Choi are both equally-weighted tract medians
      — see module constants). The policy-weighted median is the headline
      distribution stat reported in Step 2, but the benchmark test is run on the
      EQUALLY-weighted median so the comparison is like-for-like. One-sample,
      one-sided bootstrap: resample tracts with replacement, recompute the
      equally-weighted median, test H0: true median == benchmark vs. H1: true
      median > benchmark. One-sample because the published benchmarks are fixed
      scalars with no reported uncertainty. The 95% bootstrap CI is the primary
      inferential quantity: if the CI's lower bound exceeds the benchmark, the
      departure is significant at p < 0.025 one-sided (exactly what "benchmark
      below 95% CI" means). The one-sided p-value is a complementary summary.

    Reported descriptively alongside (NOT part of the H1 claim):
      Upper-tail concentrations: policy-weighted P90/P50 and P95/P50 with their
      own bootstrap 95% CI. No benchmark to test against; they characterise the
      distribution's shape (see also Step 3 and 09b ROB5).

    Parameters
    ----------
    df_fiar_by_year : dict[int, pd.DataFrame]
        Mapping year -> tract-level FIAR DataFrame.
    year : int
        The "fully implemented" analysis year to test (2024).
    n_boot : int
        Bootstrap replicates.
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

    print(f"\n--- STEP 4: {year} FIAR_median vs. PRE-REFORM BENCHMARKS (H1 test) ---")
    print(f"  H1: the equally-weighted FIAR_median departs from CBO/Choi benchmarks.")
    print(f"      (Upper-tail P90/P50, P95/P50 reported descriptively, not part of H1.)")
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
        # Two-sided p: probability that the statistic differs from the benchmark
        # by at least as much as observed, in either direction.
        p_two = round(min(2 * p_one, 1.0), 4) if has_benchmark else float("nan")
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
            "p_value_two_sided":   p_two,
        })

        if has_benchmark:
            verdict = _ci_verdict(ci_lo, ci_hi, benchmark)
            print(f"\n  {metric}:")
            print(f"    point estimate = {point:.4f}  ({100*point:.2f}%)")
            print(f"    95% CI         = [{ci_lo:.4f}, {ci_hi:.4f}]")
            print(f"    benchmark      = {benchmark:.4f}  ({100*benchmark:.1f}%)")
            print(f"    → {verdict}  (p_one_sided={p_one:.4f}  p_two_sided={p_two:.4f})")
        else:
            label = "upper-tail concentration (no published benchmark)"
            print(f"\n  {metric} [{label}]:")
            print(f"    point estimate = {point:.4f}")
            print(f"    95% CI         = [{ci_lo:.4f}, {ci_hi:.4f}]")

    return pd.DataFrame(rows)


# =============================================================
# =============================================================
# PART 2 — THE FIAR x COVERAGE-RESPONSE LINK (dose-response, all margins)
# =============================================================
# =============================================================
# The behavioural link between the STATIC affordability burden (FIAR, computed
# above) and the DYNAMIC coverage-erosion responses (CER/CDI/DII, measured in
# 08_CER_CDI_DII_Indicators.py). Where 10_SQ2_threshold.py asks whether the
# responses jump DISCONTINUOUSLY above a burden threshold tau* (SQ2/H3), this
# part answers the prior, first-order SQ1 question: does each coverage response
# rise MONOTONICALLY with affordability burden at all, and how steep is that
# gradient? Deliberately DESCRIPTIVE-BUT-RIGOROUS and BIVARIATE: for each outcome
# the FIAR-response gradient, a rank correlation, and a burden semi-elasticity,
# each with county-cluster-robust inference. Confounder-adjusted slopes and the
# kink test are 10_SQ2_threshold.py's job. Migrated from 09_fiar_response.py.
#
# ENDOGENEITY CAVEAT: FIAR = premium / income, and income also affects the
# coverage-adjustment decision DIRECTLY. The gradients/slopes here are therefore
# ASSOCIATIONAL, not causal — they document that burden and erosion co-move. A
# log-log elasticity is undefined (responses can be <= 0), so a SEMI-elasticity
# (response change per DOUBLING of FIAR) is reported instead.

def print_attrition_report(attrition_log: AttritionLog, n_start: "int | None" = None,
                           n_final: "int | None" = None) -> None:
    """Print the dose-response attrition report table. When omitted, n_start/n_final
    default to the log's first pre-filter and last remaining count."""
    if n_start is None:
        n_start = (attrition_log[0][2] + attrition_log[0][3]) if attrition_log else 0
    if n_final is None:
        n_final = attrition_log[-1][3] if attrition_log else n_start
    w = 100
    print(f"\n{'=' * w}")
    print(f"{'ATTRITION REPORT':^{w}}")
    print(f"{'=' * w}")
    print(f"  Starting sample: {n_start:,} tracts")
    print(f"{'=' * w}")
    print(f"  {'Filter':<8} {'Description':<54} {'Removed':>10} {'Remaining':>12}")
    print(f"  {'-' * 88}")
    for fid, desc, removed, remaining in attrition_log:
        print(f"  {fid:<8} {desc:<54} {removed:>10,} {remaining:>12,}")
    print(f"  {'-' * 88}")
    print(f"  {'Total':<8} {'':<54} {n_start - n_final:>10,} {n_final:>12,}")
    print(f"{'=' * w}")


def weighted_mean(values: np.ndarray, weights: np.ndarray) -> float:
    """Weighted mean over finite (value, weight) pairs with positive weight."""
    valid = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    if not valid.any():
        return float("nan")
    v, w = values[valid], weights[valid]
    return float(np.sum(v * w) / np.sum(w))


def weighted_ols_slope(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> float:
    """
    Slope of the weighted least-squares line y = a + b*x (bivariate), via the
    weighted covariance identity b = cov_w(x, y) / var_w(x). Returns NaN if x has
    no weighted variance. Deliberately bivariate: controls are 10_SQ2_threshold.py's
    job (see the ENDOGENEITY CAVEAT above).
    """
    valid = np.isfinite(x) & np.isfinite(y) & np.isfinite(w) & (w > 0)
    if valid.sum() < 2:
        return float("nan")
    x, y, w = x[valid], y[valid], w[valid]
    wsum = np.sum(w)
    xbar = np.sum(w * x) / wsum
    ybar = np.sum(w * y) / wsum
    var_x = np.sum(w * (x - xbar) ** 2)
    if var_x <= 0:
        return float("nan")
    cov_xy = np.sum(w * (x - xbar) * (y - ybar))
    return float(cov_xy / var_x)


def spearman_rho(x: np.ndarray, y: np.ndarray) -> float:
    """
    Spearman rank correlation = Pearson correlation of the ranks. Implemented via
    pandas rank() (average ties) to avoid a scipy dependency, consistent with the
    rest of this repo (see 11_SQ3_statecomparison.py::test_state_rank_eal_correlation).
    """
    valid = np.isfinite(x) & np.isfinite(y)
    if valid.sum() < 3:
        return float("nan")
    rx = pd.Series(x[valid]).rank().to_numpy()
    ry = pd.Series(y[valid]).rank().to_numpy()
    if rx.std() == 0 or ry.std() == 0:
        return float("nan")
    return float(np.corrcoef(rx, ry)[0, 1])


def spearman_permutation_pvalue(
    x: np.ndarray, y: np.ndarray, n_perm: int, rng: np.random.Generator,
) -> float:
    """
    Two-sided permutation p-value for Spearman rho: shuffle y against x *n_perm*
    times and count how often |rho_perm| >= |rho_obs|. Tract-level label
    permutation (conservative w.r.t. the positive county-level spatial correlation
    in this data — it does not preserve clustering, so it slightly OVER-states
    significance; the cluster-bootstrap CI is the spatially-honest companion).
    """
    valid = np.isfinite(x) & np.isfinite(y)
    xv, yv = x[valid], y[valid]
    rho_obs = spearman_rho(xv, yv)
    if not np.isfinite(rho_obs):
        return float("nan")
    count = 0
    for _ in range(n_perm):
        rho_p = spearman_rho(xv, rng.permutation(yv))
        if np.isfinite(rho_p) and abs(rho_p) >= abs(rho_obs):
            count += 1
    return (count + 1) / (n_perm + 1)


def cluster_bootstrap_ci(
    df: pd.DataFrame, county_col: str, stat_fn: "Callable[[pd.DataFrame], float]",
    n_boot: int, seed: int,
) -> tuple[float, float, float]:
    """
    County-clustered nonparametric bootstrap of an arbitrary scalar statistic.
    Resamples WHOLE counties with replacement (the effective sample size is the
    number of counties, respecting within-county spatial dependence — same design
    as 08_CER_CDI_DII_Indicators.py::county_bootstrap and 10_SQ2_threshold.py's
    cluster-robust inference), recomputes *stat_fn* on each resample, and returns
    the 2.5/97.5 percentiles and the bootstrap SE. All NaN if it never resolves.
    """
    rng = np.random.default_rng(seed)
    counties = df[county_col].to_numpy()
    uniq = np.unique(counties)
    n_clusters = len(uniq)
    # Precompute row indices per county once, then concatenate per replicate.
    rows_by_county = {c: np.flatnonzero(counties == c) for c in uniq}
    draws = np.empty(n_boot)
    for b in range(n_boot):
        pick = uniq[rng.integers(n_clusters, size=n_clusters)]
        idx = np.concatenate([rows_by_county[c] for c in pick])
        draws[b] = stat_fn(df.iloc[idx])
    finite = draws[np.isfinite(draws)]
    if len(finite) == 0:
        return float("nan"), float("nan"), float("nan")
    return (float(np.percentile(finite, 2.5)),
            float(np.percentile(finite, 97.5)),
            float(finite.std()))


def flag_regeocoding_risk(df: pd.DataFrame) -> "pd.Series":
    """
    Re-geocoding safeguard, verbatim from 10_SQ2_threshold.py::flag_regeocoding_risk:
    a near-1 |CER| tract whose swing is absorbed within its own county (county NET
    change small relative to the tract's own absolute swing) is a 2010-vs-2020
    boundary artifact, not a genuine exit. Requires CER, n_policies, n_policies_y1,
    county5.
    """
    abs_change = df["n_policies_y1"] - df["n_policies"]
    county_net = abs_change.groupby(df["county5"]).transform("sum")
    near_one = df["CER"].abs() >= REGEOCODE_CER_THRESHOLD
    offset = (county_net.abs() < REGEOCODE_OFFSET_RATIO * abs_change.abs()) & (abs_change.abs() > 0)
    return (near_one & offset).fillna(False)


# ---------------------------------------------------------------
# Step 5 — build the FIAR x response link panel
# ---------------------------------------------------------------

def _building_deductible_case_sql() -> str:
    """DuckDB CASE mapping buildingDeductibleCode -> USD via DEDUCTIBLE_USD; any code
    not in the map (and NULL) yields NULL, so it is ignored by AVG rather than
    fabricated. Mirrors 10_SQ2_threshold.py's deductible SQL."""
    whens = " ".join(f"WHEN buildingDeductibleCode = '{code}' THEN {amt}"
                     for code, amt in DEDUCTIBLE_USD.items())
    return f"CASE {whens} ELSE NULL END"


def aggregate_year_outcomes(
    con: duckdb.DuckDBPyConnection, nfip_path: str, year: int,
) -> pd.DataFrame:
    """
    Per-census-tract in-force aggregate for *year*, using the SAME in-force filter as
    07_ACSNFIPMatch.py::aggregate_year() (policyEffectiveDate <= 'Y-12-31' AND
    policyTerminationDate >= 'Y-01-01'). Emits the components every outcome needs,
    each defined identically to 10_SQ2_threshold.py's outcome assembly / 08:

      n_policies      COUNT(*)                                        -> CER
      mean_coverage   AVG(building + COALESCE(contents,0))            -> CDI (total)
      mean_deductible AVG(building deductible $, NULL codes ignored)  -> DII (building)
      share_contents  SUM(contents>0) / COUNT(*)                      -> CTU

    Returns fips11 (zero-padded) + those columns.
    """
    ded_case = _building_deductible_case_sql()
    query = f"""
    SELECT
        censusTract AS fips11,
        COUNT(*) AS n_policies,
        AVG(totalBuildingInsuranceCoverage
            + COALESCE(totalContentsInsuranceCoverage, 0))            AS mean_coverage,
        AVG({ded_case})                                               AS mean_deductible,
        AVG(CASE WHEN totalContentsInsuranceCoverage > 0 THEN 1.0 ELSE 0.0 END) AS share_contents
    FROM read_parquet('{nfip_path}')
    WHERE policyEffectiveDate  <= '{year}-12-31'
      AND policyTerminationDate >= '{year}-01-01'
    GROUP BY censusTract
    """
    df = con.execute(query).df()
    df["fips11"] = df["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    print(f"  Year {year}: {len(df):,} tracts with >= 1 in-force policy")
    return df


def build_link_panel(proc_dir: str) -> tuple[pd.DataFrame, AttritionLog]:
    """
    Step 5: load the baseline-year fiar_tract panel (this script's FIAR calc,
    written above) and attach every outcome built on the SAME raw censusTract key
    (see 10_SQ2_threshold.py's outcome assembly for why the raw-code basis — not
    08's 2010->2020 area allocation — keeps the response denominators equal to the
    FIAR weight). n_Y0 is the fiar_tract n_policies (cross-checked against a fresh
    aggregate); later-year components are LEFT-JOINED so full exits get CER = 1.0
    (and NaN CDI/DII/CTU, i.e. they fall out of the intensive-margin sample).

    Returns (panel, attrition_log). panel columns include: fips11, county5,
    propertyState, FIAR_median, FIAR_mean, n_policies, n_policies_y1, CER, CDI,
    DII, CTU, regeocode_flag, survivor.
    """
    y0, y1 = OUTCOME_YEARS
    if y0 != BASELINE_YEAR:
        raise ValueError("OUTCOME_YEARS[0] must equal BASELINE_YEAR for this response construction")

    fiar_path = os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=BASELINE_YEAR))
    nfip_path = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME)
    if not os.path.exists(fiar_path):
        raise FileNotFoundError(f"{fiar_path} not found — the FIAR calculation above writes it.")
    if not os.path.exists(nfip_path):
        raise FileNotFoundError(f"{nfip_path} not found — run 03_nfip_filters_applied.py first.")

    keep = ["fips11", "propertyState", "FIAR_median", "FIAR_mean", "n_policies"]
    panel = pd.read_parquet(fiar_path, columns=keep).copy()
    panel["fips11"] = panel["fips11"].astype(str).str.zfill(11)
    n_start = len(panel)
    print(f"  Loaded fiar_tract_{BASELINE_YEAR}: {n_start:,} tracts (the SQ1 analysis universe)")

    con = duckdb.connect()
    try:
        agg_base = aggregate_year_outcomes(con, nfip_path, y0)
        agg_later = aggregate_year_outcomes(con, nfip_path, y1)
    finally:
        con.close()

    # Baseline components: bring mean_coverage/mean_deductible/share_contents (as _y0)
    # plus a fresh n_policies for the cross-check against the fiar_tract weight.
    base = agg_base.rename(columns={
        "n_policies": "n_policies_fresh",
        "mean_coverage": "mean_coverage_y0",
        "mean_deductible": "mean_deductible_y0",
        "share_contents": "share_contents_y0",
    })
    panel = panel.merge(base, on="fips11", how="left")
    mismatch = (panel["n_policies"] - panel["n_policies_fresh"]).abs().fillna(0) > 0
    if mismatch.any():
        print(f"  WARNING: {int(mismatch.sum()):,} tracts have fiar_tract n_policies != a fresh "
              f"{y0} in-force aggregate — investigate before trusting the responses.")
    panel = panel.drop(columns=["n_policies_fresh"])

    # Later-year components (LEFT join; exits are absent -> NaN, count filled to 0).
    later = agg_later.rename(columns={
        "n_policies": "n_policies_y1",
        "mean_coverage": "mean_coverage_y1",
        "mean_deductible": "mean_deductible_y1",
        "share_contents": "share_contents_y1",
    })
    panel = panel.merge(later, on="fips11", how="left")
    panel["n_policies_y1"] = panel["n_policies_y1"].fillna(0.0)

    panel["county5"] = panel["fips11"].str[:5]
    panel["survivor"] = panel["n_policies_y1"] > 0

    # --- Outcomes (each oriented so positive = adverse; see OUTCOME_META) ---
    # CER on the full sample (exits retained at 1.0); the intensive/contents margins
    # on survivors only — their _y1 components are NaN for exits, so the ratios are
    # NaN and those tracts drop out naturally when the caller filters on a finite outcome.
    panel["CER"] = (panel["n_policies"] - panel["n_policies_y1"]) / panel["n_policies"]
    panel["CDI"] = (panel["mean_coverage_y0"] - panel["mean_coverage_y1"]) / panel["mean_coverage_y0"]
    panel["DII"] = (panel["mean_deductible_y1"] - panel["mean_deductible_y0"]) / panel["mean_deductible_y0"]
    panel["CTU"] = panel["share_contents_y0"] - panel["share_contents_y1"]

    panel["regeocode_flag"] = flag_regeocoding_risk(panel)

    attrition_log: AttritionLog = [("A", f"fiar_tract_{BASELINE_YEAR} x responses link built", 0, len(panel))]

    n_exit = int((panel["n_policies_y1"] == 0).sum())
    n_surv = int(panel["survivor"].sum())
    n_flag = int(panel["regeocode_flag"].sum())
    below_min = int((panel["n_policies"] < MIN_POLICIES).sum())
    if below_min:
        print(f"  NOTE: {below_min:,} tracts carry n_policies < {MIN_POLICIES} (cross-year rescue) -- kept, as upstream.")
    print(f"  Outcomes built: CER retains {n_exit:,} full-exit tracts (CER=1.0); "
          f"CDI/DII/CTU defined on {n_surv:,} survivor tracts (>=1 in-force policy in {y1}); "
          f"{n_flag:,} re-geocoding-flagged (Section 3.5, CER only).")
    return panel, attrition_log


# ---------------------------------------------------------------
# Step 6 — the FIAR -> response dose-response gradient
# ---------------------------------------------------------------

def compute_gradient(
    df: pd.DataFrame, fiar_col: str, y_col: str, scope: str, fiar_definition: str,
) -> pd.DataFrame:
    """
    Step 6: bin the scope's tracts into N_BINS policy-weighted FIAR quantiles and
    report, per bin, the policy-weighted mean response *y_col* (with a county-cluster
    bootstrap 95% CI) plus equally-weighted mean/median response and the bin's
    policy-weighted median FIAR. One row per bin; the whole set is the dose-response
    curve for (outcome=y_col, scope, fiar_definition).
    """
    fiar = df[fiar_col].to_numpy(dtype=float)
    weights = df["n_policies"].to_numpy(dtype=float)
    edges = policy_weighted_quantiles(fiar, weights, [100 * k / N_BINS for k in range(1, N_BINS)])
    # np.searchsorted maps each FIAR value to a 0..N_BINS-1 bin; unique edges guard
    # against degenerate (tied) quantiles collapsing bins in thin samples (e.g. AZ).
    edges_unique = sorted(set(edges))
    bin_idx = np.searchsorted(np.array(edges_unique), fiar, side="right")

    rows = []
    for b in range(len(edges_unique) + 1):
        sub = df[bin_idx == b]
        if sub.empty:
            continue
        y = sub[y_col].to_numpy(dtype=float)
        w = sub["n_policies"].to_numpy(dtype=float)
        fiar_bin = sub[fiar_col].to_numpy(dtype=float)
        lo, hi, se = cluster_bootstrap_ci(
            sub, "county5",
            lambda d: weighted_mean(d[y_col].to_numpy(dtype=float), d["n_policies"].to_numpy(dtype=float)),
            N_BOOT, RANDOM_SEED + b,
        )
        rows.append({
            "outcome": y_col,
            "scope": scope,
            "fiar_definition": fiar_definition,
            "bin": b + 1,
            "n_bins": len(edges_unique) + 1,
            "fiar_lo": float(sub[fiar_col].min()),
            "fiar_hi": float(sub[fiar_col].max()),
            "fiar_pw_median": policy_weighted_quantiles(fiar_bin, w, [50])[0],
            "y_pw_mean": weighted_mean(y, w),
            "y_pw_ci_lo": lo,
            "y_pw_ci_hi": hi,
            "y_pw_se": se,
            "y_ew_mean": float(np.nanmean(y)) if len(y) else float("nan"),
            "y_ew_median": float(np.nanmedian(y)) if len(y) else float("nan"),
            "n_tracts": int(len(sub)),
            "n_policies": float(w.sum()),
            "n_counties": int(sub["county5"].nunique()),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------
# Step 7 — rank correlation, slope, and burden semi-elasticity
# ---------------------------------------------------------------

def compute_association(
    df: pd.DataFrame, fiar_col: str, y_col: str, scope: str,
    fiar_definition: str, sample: str,
) -> dict:
    """
    Step 7: the FIAR x response link as three cluster-robust scalars on one sample.

      - Spearman rho(FIAR, response): rank association, sign-and-monotonicity summary.
        County-cluster bootstrap 95% CI + tract-level permutation p-value.
      - Policy-weighted slope dResponse/dFIAR: change in the response per +1 PERCENTAGE
        POINT of FIAR (FIAR is a ratio, so *100 makes the unit interpretable). Cluster CI.
      - Burden semi-elasticity: policy-weighted slope of response on ln(FIAR), times
        ln 2 = response change per DOUBLING of FIAR. Cluster CI. (A log-log elasticity
        is undefined: every response can be <= 0 — see the ENDOGENEITY CAVEAT above.)
    """
    rng = np.random.default_rng(RANDOM_SEED)
    fiar = df[fiar_col].to_numpy(dtype=float)
    y = df[y_col].to_numpy(dtype=float)
    w = df["n_policies"].to_numpy(dtype=float)

    rho = spearman_rho(fiar, y)
    rho_lo, rho_hi, _ = cluster_bootstrap_ci(
        df, "county5",
        lambda d: spearman_rho(d[fiar_col].to_numpy(dtype=float), d[y_col].to_numpy(dtype=float)),
        N_BOOT, RANDOM_SEED,
    )
    rho_p = spearman_permutation_pvalue(fiar, y, N_PERM, rng)

    # Slope per +1 percentage point of FIAR: regress response on (FIAR*100).
    slope_pp = weighted_ols_slope(fiar * 100.0, y, w)
    slope_lo, slope_hi, _ = cluster_bootstrap_ci(
        df, "county5",
        lambda d: weighted_ols_slope(d[fiar_col].to_numpy(dtype=float) * 100.0,
                                     d[y_col].to_numpy(dtype=float),
                                     d["n_policies"].to_numpy(dtype=float)),
        N_BOOT, RANDOM_SEED + 1,
    )

    # Semi-elasticity: slope on ln(FIAR) * ln(2) = response change per doubling of FIAR.
    # Restrict to FIAR > 0 (all FIAR are positive ratios, but guard defensively).
    def _semi_elasticity(d: pd.DataFrame) -> float:
        f = d[fiar_col].to_numpy(dtype=float)
        pos = f > 0
        if pos.sum() < 2:
            return float("nan")
        b = weighted_ols_slope(np.log(f[pos]), d[y_col].to_numpy(dtype=float)[pos],
                               d["n_policies"].to_numpy(dtype=float)[pos])
        return b * math.log(2.0)

    semi_elast = _semi_elasticity(df)
    se_lo, se_hi, _ = cluster_bootstrap_ci(df, "county5", _semi_elasticity, N_BOOT, RANDOM_SEED + 2)

    return {
        "outcome": y_col,
        "scope": scope,
        "fiar_definition": fiar_definition,
        "sample": sample,
        "n_tracts": int(len(df)),
        "n_counties": int(df["county5"].nunique()),
        "n_policies": float(w.sum()),
        "y_pw_mean": weighted_mean(y, w),
        "spearman_rho": rho,
        "rho_ci_lo": rho_lo,
        "rho_ci_hi": rho_hi,
        "rho_perm_p": rho_p,
        "slope_per_pp_fiar": slope_pp,
        "slope_ci_lo": slope_lo,
        "slope_ci_hi": slope_hi,
        "semi_elasticity_per_doubling": semi_elast,
        "semi_elast_ci_lo": se_lo,
        "semi_elast_ci_hi": se_hi,
    }


def _samples_for_outcome(df_scope: pd.DataFrame, outcome: str) -> "list[tuple[str, pd.DataFrame]]":
    """
    Which association sample(s) an outcome is reported on. CER (the extensive-count
    margin that retains full exits) gets the full sample AND the re-geocoding-
    safeguarded subsample (Section 3.5); every intensive/contents margin is defined
    only on survivors, so it gets a single "survivors" sample.
    """
    if outcome == CER_OUTCOME:
        return [("full", df_scope),
                ("regeocode_safeguarded", df_scope[~df_scope["regeocode_flag"]])]
    return [("survivors", df_scope)]


def run_dose_response(proc_dir: str, verbose: bool = True) -> None:
    """
    Part 2 driver: build the FIAR x response link panel, then for each outcome x
    FIAR definition x scope compute the dose-response gradient (Step 6) and the
    rank/slope/semi-elasticity association (Step 7), write the two CSVs, and print
    the SQ1 dose-response summary. The per-outcome dose-response FIGURES are drawn
    separately by 15_figures.py from fiar_response_gradient.csv.
    National only (RESPONSE_SCOPES); the FL/AZ cut is SQ3 (11_SQ3_statecomparison.py).

    *verbose* controls console output ONLY: the computation, the two CSV writes and
    the return value are identical either way. When False (used by SQ3, which reuses
    this estimator on the FL/AZ subsamples and renders its own compact summary from
    the written CSVs) every progress/summary line is suppressed so the reused
    machinery does not inject a second standalone SQ1 report into the SQ3 output.
    """
    def say(*args: object, **kwargs: object) -> None:
        """print() gated on *verbose*; keeps the estimator itself untouched."""
        if verbose:
            print(*args, **kwargs)

    say(f"\n{'=' * 70}")
    say("PART 2 — FIAR x coverage-response link (SQ1 dose-response premise)")
    say(f"{'=' * 70}")
    say(f"  Outcomes: {', '.join(OUTCOMES)}  |  FIAR definitions: {', '.join(FIAR_DEFINITIONS)}  "
        f"|  scopes: {', '.join(RESPONSE_SCOPES)}")

    say("\n--- Step 5: build the FIAR x responses link panel ---")
    panel, attrition_log = build_link_panel(proc_dir)
    if verbose:
        print_attrition_report(attrition_log, len(panel), len(panel))

    all_gradient_rows: list[pd.DataFrame] = []
    all_assoc_rows: list[dict] = []

    for fiar_definition in FIAR_DEFINITIONS:
        fiar_col = FIAR_DEFINITION_COL[fiar_definition]
        say(f"\n{'#' * 70}\n# FIAR definition: {fiar_definition}  ({fiar_col})\n{'#' * 70}")

        for outcome in OUTCOMES:
            meta = OUTCOME_META.get(outcome, {"label": outcome, "sample": "?"})
            say(f"\n{'=' * 70}\n== OUTCOME: {outcome} - {meta['label']}  "
                f"[sample: {meta['sample']}]\n{'=' * 70}")

            for scope in RESPONSE_SCOPES:
                df_scope = panel if scope == "NATIONAL" else panel[panel["propertyState"] == scope]
                df_scope = df_scope[np.isfinite(df_scope[fiar_col]) & np.isfinite(df_scope[outcome])].copy()
                if len(df_scope) < N_BINS:
                    say(f"\n  [{outcome} | {scope}] only {len(df_scope):,} tracts -- skipped "
                        f"(need >= N_BINS={N_BINS}).")
                    continue
                say(f"\n--- Step 6/7: outcome={outcome}  scope={scope}  ({len(df_scope):,} tracts, "
                    f"{df_scope['county5'].nunique():,} counties) ---")

                grad = compute_gradient(df_scope, fiar_col, outcome, scope, fiar_definition)
                all_gradient_rows.append(grad)
                first, last = grad.iloc[0], grad.iloc[-1]
                say(f"  Gradient: bin 1 {outcome} (pw mean) = {first['y_pw_mean']:+.4f}  ->  "
                    f"bin {int(last['bin'])} {outcome} = {last['y_pw_mean']:+.4f}  "
                    f"(delta = {last['y_pw_mean'] - first['y_pw_mean']:+.4f})")

                for sample, dfs in _samples_for_outcome(df_scope, outcome):
                    if len(dfs) < 3:
                        continue
                    assoc = compute_association(dfs, fiar_col, outcome, scope, fiar_definition, sample)
                    all_assoc_rows.append(assoc)
                    sig = "**" if (np.isfinite(assoc["rho_perm_p"]) and assoc["rho_perm_p"] < 0.05) else \
                          ("*" if (np.isfinite(assoc["rho_perm_p"]) and assoc["rho_perm_p"] < 0.10) else "")
                    say(f"    [{sample:<22}] rho={assoc['spearman_rho']:+.3f} "
                        f"[{assoc['rho_ci_lo']:+.3f},{assoc['rho_ci_hi']:+.3f}] p={assoc['rho_perm_p']:.3f}{sig}  "
                        f"slope/pp={assoc['slope_per_pp_fiar']:+.4f} "
                        f"[{assoc['slope_ci_lo']:+.4f},{assoc['slope_ci_hi']:+.4f}]  "
                        f"semi-elast/doubling={assoc['semi_elasticity_per_doubling']:+.4f} "
                        f"[{assoc['semi_elast_ci_lo']:+.4f},{assoc['semi_elast_ci_hi']:+.4f}]")

    df_gradient = pd.concat(all_gradient_rows, ignore_index=True) if all_gradient_rows else pd.DataFrame()
    df_assoc = pd.DataFrame(all_assoc_rows)
    df_gradient.to_csv(os.path.join(proc_dir, GRADIENT_FILENAME), index=False)
    df_assoc.to_csv(os.path.join(proc_dir, ASSOCIATION_FILENAME), index=False)
    say(f"\n  Wrote {GRADIENT_FILENAME} ({len(df_gradient)} rows) and "
        f"{ASSOCIATION_FILENAME} ({len(df_assoc)} rows).")

    # ---- SQ1 dose-response summary ----
    say(f"\n{'=' * 78}")
    say("SQ1 DOSE-RESPONSE SUMMARY -- does each coverage response rise with FIAR?")
    say(f"{'=' * 78}")
    for fiar_definition in FIAR_DEFINITIONS:
        for outcome in OUTCOMES:
            head_sample = "full" if outcome == CER_OUTCOME else "survivors"
            sub = df_assoc[(df_assoc["sample"] == head_sample) &
                           (df_assoc["fiar_definition"] == fiar_definition) &
                           (df_assoc["outcome"] == outcome)]
            for scope in RESPONSE_SCOPES:
                r = sub[sub["scope"] == scope]
                if r.empty:
                    continue
                r = r.iloc[0]
                verdict = ("supported" if (np.isfinite(r["rho_perm_p"]) and r["rho_perm_p"] < 0.05
                                           and r["spearman_rho"] > 0 and r["slope_ci_lo"] > 0)
                           else "not clearly supported")
                say(f"  [{fiar_definition} | {outcome:<3} | {scope:<8}] "
                    f"rho={r['spearman_rho']:+.3f} (p={r['rho_perm_p']:.3f}), "
                    f"slope/pp={r['slope_per_pp_fiar']:+.4f} (CI excludes 0: "
                    f"{'yes' if r['slope_ci_lo'] > 0 or r['slope_ci_hi'] < 0 else 'no'}) "
                    f"-> monotone positive gradient {verdict}.")
    say(f"\n  Associational only (FIAR embeds income, which affects coverage decisions directly). "
        f"Confounder-adjusted slopes and the burden-THRESHOLD (kink) test: 10_SQ2_threshold.py.")
    say(f"{'=' * 78}")


# =============================================================
# MAIN
# =============================================================

def main() -> None:
    """
    SQ1 national analysis. Shared foundation: load the matched tract files
    (07_ACSNFIPMatch.py) and compute FIAR (Step 1), writing the shared fiar_tract.
    Part 1: the affordability overview (illustrative top-N tables). Part 2: Step 2
    (distribution), Step 3 (dispersion, descriptive) and Step 4 (H1 benchmark test).
    Part 3: the FIAR x coverage-response dose-response link (Steps 5-7). National
    only — no FL/AZ.
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(base_dir, PROCESSED_DATA_DIR)
    raw_dir  = os.path.join(base_dir, RAW_DATA_DIR)

    print("Script started.")

    # ------------------------------------------------------------------
    # FIAR calculation: read each matched tract file (07_ACSNFIPMatch.py),
    # compute the FIAR ratios, and write the SHARED fiar_tract_{year}.parquet
    # that every other subquestion (FL/AZ, equity, threshold reg) consumes.
    # ------------------------------------------------------------------
    df_fiar_by_year: dict[int, pd.DataFrame] = {}
    for year in YEARS:
        matched_path = os.path.join(proc_dir, MATCHED_TRACT_FILENAME_TMPL.format(year=year))
        df_matched = pd.read_parquet(matched_path)
        df_fiar = _reorder_fiar_output(compute_fiar_ratios(df_matched))
        fiar_path = os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=year))
        df_fiar.to_parquet(fiar_path, index=False)
        df_fiar_by_year[year] = df_fiar
        print(f"  {year}: matched {len(df_matched):,} tracts → computed FIAR, "
              f"saved {FIAR_TRACT_FILENAME_TMPL.format(year=year)}")

    # ------------------------------------------------------------------
    # Part 1: affordability overview (illustrative). Runs right after the FIAR
    # calculation because it reads the fiar_tract file just written.
    # ------------------------------------------------------------------
    run_affordability_overview(proc_dir, raw_dir)

    # Per-year raw (Steps A+B) sample counts, for the context columns on the
    # national percentiles CSV (owned by 07; see fiar_sample_counts.csv).
    counts_path = os.path.join(proc_dir, FIAR_SAMPLE_COUNTS_FILENAME)
    df_counts = pd.read_csv(counts_path).set_index("year") if os.path.exists(counts_path) else None

    # ------------------------------------------------------------------
    # Step 2: national policy-weighted distribution (per year).
    # ------------------------------------------------------------------
    percentile_rows: list[dict[str, object]] = []
    for year in YEARS:
        print(f"\n{'=' * 70}")
        print(f"Step 2 — national policy-weighted FIAR distribution ({year})")
        print(f"{'=' * 70}")
        pct_row = compute_national_percentiles(df_fiar_by_year[year], year)
        # Carry the raw (Steps A+B) totals alongside the final sample so
        # fiar_national_percentiles.csv can be reconciled without re-running the
        # matching stage, and the attrition-flow figure keeps its n_tracts_raw.
        if df_counts is not None and year in df_counts.index:
            pct_row["n_policies_raw"] = int(df_counts.loc[year, "n_policies_raw"])
            pct_row["n_tracts_raw"]   = int(df_counts.loc[year, "n_tracts_raw"])
        percentile_rows.append(pct_row)

    df_pct = pd.DataFrame(percentile_rows)
    pct_path = os.path.join(proc_dir, FIAR_PERCENTILES_FILENAME)
    df_pct.to_csv(pct_path, index=False)
    print(f"\nSaved national percentiles to {FIAR_PERCENTILES_FILENAME}")
    print(df_pct.to_string(index=False))

    # ------------------------------------------------------------------
    # Step 3: balanced-panel dispersion (DESCRIPTIVE distribution-shape check,
    # not an H1 test). The full cross-section concentration view (composition-
    # unrestricted) lives in 09b_SQ1_robustness.py (ROB5).
    # ------------------------------------------------------------------
    if len(YEARS) > 1:
        print(f"\n{'=' * 70}")
        print("Step 3 — balanced-panel dispersion (descriptive: RR2.0-transition inequality)")
        print(f"{'=' * 70}")
        df_dispersion = compute_panel_dispersion(df_fiar_by_year, (YEARS[0], YEARS[-1]))
        df_dispersion.to_csv(os.path.join(proc_dir, FIAR_PANEL_DISPERSION_FILENAME), index=False)
        print(f"\nSaved panel dispersion table to {FIAR_PANEL_DISPERSION_FILENAME}")

        df_boot = bootstrap_dispersion_test(df_fiar_by_year, (YEARS[0], YEARS[-1]))
        df_boot.to_csv(os.path.join(proc_dir, FIAR_PANEL_DISPERSION_BOOTSTRAP_FILENAME), index=False)
        print(f"\nSaved bootstrap significance test to {FIAR_PANEL_DISPERSION_BOOTSTRAP_FILENAME}")

    # ------------------------------------------------------------------
    # Step 4: fully-implemented FIAR_median vs. pre-reform benchmarks
    # (the H1 test — the RQ's headline answer).
    # ------------------------------------------------------------------
    rq_year = YEARS[-1]  # "fully implemented" cross-section, see Step 4 docstring
    print(f"\n{'=' * 70}")
    print(f"Step 4 — {rq_year} FIAR_median vs. pre-reform benchmarks (H1 test)")
    print(f"{'=' * 70}")
    df_h1_benchmark = test_benchmark_comparison(df_fiar_by_year, rq_year)
    df_h1_benchmark.to_csv(os.path.join(proc_dir, FIAR_H1_BENCHMARK_FILENAME), index=False)
    print(f"\nSaved H1 benchmark test to {FIAR_H1_BENCHMARK_FILENAME}")

    # ------------------------------------------------------------------
    # SQ1 summary: the national distribution + the H1 departure, for the
    # "fully implemented" year — pulled from results already computed above.
    # (The FL/AZ location clause is a separate subquestion, not reported here.)
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}")
    print(f"SQ1 SUMMARY — {rq_year} (fully implemented RR2.0)")
    print(f"{'=' * 70}")

    pct_row = next(r for r in percentile_rows if r["year"] == rq_year)
    print(f"\n1. National policy-weighted FIAR_median distribution ({rq_year}):")
    for q in FIAR_PERCENTILES:
        p_val = cast(float, pct_row[f'P{q}'])
        print(f"     P{q:<2}: {p_val:.4f} ({100 * p_val:.2f}%)")

    print(f"\n2. H1 — departure from pre-reform benchmarks (equally-weighted median test;")
    print(f"        upper-tail P90/P50, P95/P50 shown descriptively):")
    for _, r in df_h1_benchmark.iterrows():
        if np.isfinite(r["benchmark"]):
            in_ci    = r.get("benchmark_in_ci", float("nan"))
            ci_label = ("benchmark within 95% CI" if in_ci is True
                        else "benchmark outside 95% CI" if in_ci is False
                        else "")
            sig = "significant" if r["p_value_one_sided"] < 0.05 else "not significant"
            p1 = r["p_value_one_sided"]
            p2 = r.get("p_value_two_sided", float("nan"))
            p2_str = f"  p_two={p2:.4f}" if np.isfinite(p2) else ""
            print(f"     {r['metric']:<16} {r['point_estimate']:.4f}  "
                  f"95%CI=[{r['ci_lo']:.4f},{r['ci_hi']:.4f}]  "
                  f"benchmark={r['benchmark']:.4f}  [{ci_label}]  "
                  f"({sig}, p_one={p1:.4f}{p2_str})")
        else:
            print(f"     {r['metric']:<16} {r['point_estimate']:.4f}  "
                  f"95%CI=[{r['ci_lo']:.4f},{r['ci_hi']:.4f}]  "
                  f"(upper-tail concentration — no published benchmark)")

    # ------------------------------------------------------------------
    # Cross-year real-terms premium comparison (BLS CPI-U).
    # Converts each year's policy-weighted median premium to a common price
    # level (most recent analysis year's dollars) using BLS CPI-U annual
    # averages (Series CUUR0000SA0). ACS 5-year income estimates are already
    # expressed in the final survey year's dollars, so no income adjustment is
    # needed — the FIAR ratio is inflation-neutral by construction within a year.
    # ------------------------------------------------------------------
    if len(YEARS) >= 2 and all(y in CPI_U for y in YEARS):
        ref_year = max(YEARS)           # express everything in ref_year dollars
        cpi_ref  = CPI_U[ref_year]

        print(f"\n{'=' * 70}")
        print(f"Cross-year real-terms premium comparison (in {ref_year} dollars)")
        print(f"{'=' * 70}")
        print(f"  CPI-U reference: BLS Series CUUR0000SA0, All Urban Consumers, "
              f"All Items (1982–84=100)")
        print(f"  CPI-U values used: " +
              ", ".join(f"{y}={CPI_U[y]:.3f}" for y in sorted(YEARS)))

        pw_premiums: dict[int, float] = {}
        for year in YEARS:
            df_y = df_fiar_by_year[year].copy()
            if "median_premium" not in df_y.columns or "n_policies" not in df_y.columns:
                print(f"  {year}: median_premium or n_policies column missing — skipped")
                continue
            df_y = df_y.dropna(subset=["median_premium", "n_policies"])
            total_pol = df_y["n_policies"].sum()
            if total_pol == 0:
                continue
            pw_med = float((df_y["median_premium"] * df_y["n_policies"]).sum() / total_pol)
            pw_premiums[year] = pw_med

        for year in sorted(pw_premiums):
            nominal      = pw_premiums[year]
            real_in_ref  = nominal * (cpi_ref / CPI_U[year])
            tag = " ← reference" if year == ref_year else ""
            print(f"  {year}:  nominal = ${nominal:,.2f}  |  "
                  f"real ({ref_year}$) = ${real_in_ref:,.2f}{tag}")

        if len(pw_premiums) == 2:
            y0, y1 = sorted(pw_premiums)
            real0 = pw_premiums[y0] * (cpi_ref / CPI_U[y0])
            real1 = pw_premiums[y1] * (cpi_ref / CPI_U[y1])
            change_pct = 100 * (real1 - real0) / real0 if real0 else float("nan")
            direction  = "increase" if real1 > real0 else "decrease"
            print(f"\n  Real-terms change {y0}→{y1}: {change_pct:+.1f}% ({direction})")

    # ------------------------------------------------------------------
    # Part 2: the FIAR x coverage-response dose-response link (SQ1 premise
    # for 10_SQ2_threshold.py's kink test). Reads the fiar_tract file written
    # by Part 1's FIAR calculation above.
    # ------------------------------------------------------------------
    run_dose_response(proc_dir)

    print("\nScript finished.")


if __name__ == "__main__":
    main()
