# =============================================================
# 05_ACS_QUALITY_CHECK.PY — Quality checks on ACS data
# =============================================================
# INPUT:  data/raw/acs_{TABLE}_{YEAR}.parquet (output of 04_acs_load.py)
# OUTPUT: no file output — results printed to console
#
# Purpose: This script conducts variable-level quality checks on the
# ACS data downloaded in 04_acs_load.py. Unlike the NFIP dataset,
# the ACS data are pre-processed by the U.S. Census Bureau prior to
# publication and do not require filtering for invalid codes or
# structural inconsistencies of the same kind. The checks here focus
# on three aspects that remain relevant for external data users:
#   (a) suppression — tracts where the Census Bureau withheld estimates
#       due to insufficient sample size;
#   (b) structural plausibility — values that are mathematically
#       impossible given the variable's definition; and
#   (c) statistical reliability — tracts where the sampling uncertainty
#       is too large for the estimate to be used with confidence.
#
# Checks are conducted separately per table and per analysis year.
#
# Note on suppression vs. NaN:
#   The ACS API returns six distinct sentinel codes for suppressed or
#   inapplicable estimates (see Table 1 in the thesis documentation).
#   All sentinels are recoded to NaN in 04_acs_data_load.py; the
#   suppression reason is preserved in a parallel _flag column per
#   numeric variable (e.g. median_hh_income_flag). For B19013, the
#   EA annotation column is additionally pulled to detect open-ended
#   boundary values (median- at $2,499 / median+ at $250,001), which
#   carry valid numeric estimates but are censored.
#
# Note on data quality filtering:
#   The Census Bureau applies a table-level CV filter (median CV ≤ 61%)
#   to ACS 1-year products but not to 5-year estimates (U.S. Census
#   Bureau, 2024b, Ch. 13.8). Cell-level annotation codes (Table 1)
#   are applied to both 1-year and 5-year estimates. Since 5-year
#   tract-level data are released without table-level quality filtering,
#   this script applies its own reliability checks (CHECK 4).
# =============================================================

# %%
# --- SETUP ---
import sys
import os
# Add project root to path so config.py is importable regardless of
# the working directory from which the script is executed
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import YEARS, RAW_DATA_DIR

import pandas as pd
import numpy as np

# Construct absolute path to data/raw/ from the project root
# os.path.dirname called twice to move two levels up from src/
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR  = os.path.join(BASE_DIR, RAW_DATA_DIR)

print("Script started.")

# %%
# =============================================================
# B19013 — MEDIAN HOUSEHOLD INCOME
# =============================================================
# B19013 provides the median household income in the past 12 months,
# inflation-adjusted to the final year of the ACS vintage (2023 USD
# for the 2019–2023 vintage; 2024 USD for the 2020–2024 vintage).
# It serves as the primary denominator in the FIAR calculation
# (FIAR = mean SFH premium / median household income, per tract)
# and is therefore the most analytically critical ACS variable.
#
# The median is computed via linear interpolation within 101 × $2,500
# intervals ("standard distribution"; ACS Subject Definitions,
# Appendix A). Boundary values: $2,499 (median-, lowest open interval)
# and $250,001 (median+, highest open interval "$250,000 or more").
#
# Variables in this file:
#   median_hh_income       (B19013_001E)  — point estimate in USD
#   median_hh_income_moe   (B19013_001M)  — margin of error at 90% CI
#   median_hh_income_ea    (B19013_001EA) — estimate annotation
#   median_hh_income_ma    (B19013_001MA) — MOE annotation
#   median_hh_income_flag  — suppression reason (from sentinel codes
#                            or EA annotation; see 04_acs_data_load.py)
#   fips11                 — 11-digit FIPS code (join key to NFIP data)
#   state_abbr             — two-letter state abbreviation
#   analysis_year          — analysis year this vintage is matched to
#                            (2023 → ACS 2019–2023; 2024 → ACS 2020–2024)
# =============================================================

for year in YEARS:

    # Load the parquet file for this analysis year
    filepath = os.path.join(RAW_DIR, f"acs_B19013_{year}.parquet")
    df = pd.read_parquet(filepath)

    print(f"\n{'='*60}")
    print(f"B19013 — Median Household Income | Analysis Year {year}")
    print(f"{'='*60}")
    print(f"Total tracts loaded:       {len(df):>10,}")

    # ----------------------------------------------------------
    # CHECK 1: Suppression and missing values
    # ----------------------------------------------------------
    # The Census Bureau suppresses estimates for tracts with
    # insufficient sample size or where disclosure rules apply.
    # In 04_acs_data_load.py, six sentinel codes are recoded to
    # NaN and the reason is preserved in median_hh_income_flag:
    #
    #   -666666666 → suppressed_insufficient_obs
    #   -999999999 → suppressed_small_geography
    #   -888888888 → not_applicable
    #   -222222222 → moe_insufficient_obs       (MOE only)
    #   -333333333 → moe_open_ended_interval    (MOE only)
    #   -555555555 → moe_not_applicable_controlled (MOE only)
    #
    # Source: U.S. Census Bureau, "Notes on ACS Estimate and
    # Annotation Values."
    #
    # A NaN in median_hh_income means the tract has no usable
    # income estimate and must be excluded from FIAR calculations.
    # These tracts are not errors — they are a structural feature
    # of small-population geographies in the ACS.
    # ----------------------------------------------------------
    nan_count = df["median_hh_income"].isna().sum()
    nan_pct   = nan_count / len(df) * 100

    print(f"\n--- CHECK 1: Suppression and missing values ---")
    print(f"  NaN values:              {nan_count:>10,}  ({nan_pct:.2f}%)")

    # Breakdown by suppression reason (from _flag column)
    if "median_hh_income_flag" in df.columns:
        flag_counts = df["median_hh_income_flag"].value_counts(dropna=True)
        if not flag_counts.empty:
            print(f"  Breakdown by flag reason:")
            for reason, n in flag_counts.items():
                print(f"    {reason}: {n:,} ({n / len(df) * 100:.2f}%)")
        else:
            print(f"  No flag reasons recorded.")
    else:
        print(f"  WARNING: median_hh_income_flag column not found.")

    # Also check MOE suppression separately
    nan_moe = df["median_hh_income_moe"].isna().sum()
    print(f"  NaN in MOE:              {nan_moe:>10,}  ({nan_moe / len(df) * 100:.2f}%)")

    if "median_hh_income_moe_flag" in df.columns:
        moe_flag_counts = df["median_hh_income_moe_flag"].value_counts(dropna=True)
        if not moe_flag_counts.empty:
            print(f"  MOE flag breakdown:")
            for reason, n in moe_flag_counts.items():
                print(f"    {reason}: {n:,} ({n / len(df) * 100:.2f}%)")

    # ----------------------------------------------------------
    # CHECK 2: Negative values
    # ----------------------------------------------------------
    # Median household income cannot be negative by definition.
    # After sentinel replacement in 04_acs_data_load.py (all six
    # Census sentinel codes → NaN), no negative values should
    # remain. Any negative value here would indicate an unhandled
    # sentinel or a data-processing error.
    # ----------------------------------------------------------
    neg_count = (df["median_hh_income"] < 0).sum()

    print(f"\n--- CHECK 2: Negative values ---")
    print(f"  Negative values:         {neg_count:>10,}")

    if neg_count > 0:
        # If any negative values are found, print them for
        # manual inspection — they must not enter FIAR calculations
        neg_rows = df[df["median_hh_income"] < 0][
            ["fips11", "state_abbr", "median_hh_income"]
        ]
        print(f"  Affected tracts:")
        print(neg_rows.to_string(index=False))


    # ----------------------------------------------------------
    # CHECK 2b: Open-ended boundary values (median- / median+)
    # ----------------------------------------------------------
    # When the median falls in the lowest ($2,499) or highest
    # ($250,001) interval of the standard distribution, the API
    # returns a valid numeric estimate but flags it via the EA
    # annotation column. These values are censored: $2,499 is a
    # ceiling for very low-income tracts, $250,001 is a floor
    # for very high-income tracts. Both distort FIAR if used
    # as-is (the former inflates FIAR, the latter deflates it).
    # ----------------------------------------------------------
    if "median_hh_income_ea" in df.columns:
        median_minus = (df["median_hh_income_ea"] == "2,500-").sum()
        median_plus  = (df["median_hh_income_ea"] == "250,000+").sum()

        print(f"\n--- CHECK 2b: Open-ended boundary values ---")
        print(f"  median- ($2,499):        {median_minus:>10,}")
        print(f"  median+ ($250,001):      {median_plus:>10,}")

        # Show state distribution if any boundary values exist
        if median_minus > 0:
            minus_states = df[df["median_hh_income_ea"] == "median-"]["state_abbr"].value_counts().head(5)
            print(f"  Top states with median-:")
            for st, n in minus_states.items():
                print(f"    {st}: {n:,}")

        if median_plus > 0:
            plus_states = df[df["median_hh_income_ea"] == "median+"]["state_abbr"].value_counts().head(5)
            print(f"  Top states with median+:")
            for st, n in plus_states.items():
                print(f"    {st}: {n:,}")
    else:
        print(f"\n--- CHECK 2b: Skipped (EA column not in file) ---")
        print(f"  Re-run 04_acs_data_load.py to pull EA annotation column.")

    # ----------------------------------------------------------
    # CHECK 3: Empirical distribution
    # ----------------------------------------------------------
    # No external plausibility bounds are available for tract-level
    # median household income; the range is documented empirically.
    # P1 and P99 capture the tails of the distribution and allow
    # visual identification of extreme values without imposing
    # arbitrary cutoffs. No filter is applied based on these values.
    # ----------------------------------------------------------
    valid = df["median_hh_income"].dropna()

    print(f"\n--- CHECK 3: Empirical distribution ---")
    print(f"  Valid observations:      {len(valid):>10,}")
    print(f"  Minimum:                 {valid.min():>10,.0f} USD")
    print(f"  1st percentile (P1):     {valid.quantile(0.01):>10,.0f} USD")
    print(f"  Median (P50):            {valid.quantile(0.50):>10,.0f} USD")
    print(f"  99th percentile (P99):   {valid.quantile(0.99):>10,.0f} USD")
    print(f"  Maximum:                 {valid.max():>10,.0f} USD")

    # Flag if min or max match known boundary values
    if valid.min() == 2499:
        print(f"  NOTE: Minimum equals $2,499 (median- boundary value).")
    if valid.max() == 250001:
        print(f"  NOTE: Maximum equals $250,001 (median+ boundary value).")

    # ----------------------------------------------------------
    # CHECK 4: CV > 30% (unreliable tracts)
    # ----------------------------------------------------------
    # The coefficient of variation (CV) measures the relative
    # sampling uncertainty of an ACS estimate. It is defined as:
    #
    #   CV = SE / estimate
    #      = MOE / (1.645 × estimate)
    #
    # where SE is the standard error and 1.645 is the z-value for
    # the 90% confidence interval used by all ACS margins of error.
    #
    # The Census Bureau classifies CV > 30% as a "serious data
    # quality issue" (U.S. Census Bureau, Statistical Quality
    # Standards, Requirement F1-7, p. 143, 2026). This threshold
    # is equivalent to MOE > 49.4% of the estimate.
    #
    # This thesis applies a slightly more conservative threshold
    # of MOE ≤ 50% of the estimate (CV ≤ 30.4%), which aligns
    # with the Census Bureau's F1-7 requirement for practical
    # purposes.
    #
    # The CV is undefined for tracts where the estimate is zero
    # (division by zero) or where either the estimate or MOE is
    # missing. These tracts are excluded from the CV calculation
    # but are already captured by CHECK 1 (NaN) above.
    #
    # Tracts where the MOE itself was suppressed (flagged in
    # median_hh_income_moe_flag) are also excluded — they have
    # no usable uncertainty measure.
    # ----------------------------------------------------------
    cv_mask = (
        df["median_hh_income"].notna() &
        df["median_hh_income_moe"].notna() &
        (df["median_hh_income"] > 0)         # exclude zero estimates (CV undefined)
    )
    # Additionally exclude tracts where MOE carries a suppression flag
    if "median_hh_income_moe_flag" in df.columns:
        cv_mask = cv_mask & df["median_hh_income_moe_flag"].isna()

    df_cv = df[cv_mask].copy()

    # Compute CV: convert MOE to SE by dividing by 1.645 (90% CI z-value),
    # then express SE as a fraction of the estimate.
    # .abs() on MOE as defensive measure — after sentinel handling in 04,
    # all negative sentinels should be NaN, but this guards against edge cases.
    df_cv["cv"] = (df_cv["median_hh_income_moe"].abs() / 1.645) / df_cv["median_hh_income"] * 100

    cv_above_30     = (df_cv["cv"] > 30).sum()
    cv_above_30_pct = cv_above_30 / len(df_cv) * 100
    cv_median       = df_cv["cv"].median()
    cv_p90          = df_cv["cv"].quantile(0.90)
    cv_p95          = df_cv["cv"].quantile(0.95)

    print(f"\n--- CHECK 4: CV > 30% (unreliable tracts) ---")
    print(f"  Tracts with valid CV:    {len(df_cv):>10,}")
    print(f"  Median CV:               {cv_median:>10.1f}%")
    print(f"  90th percentile CV:      {cv_p90:>10.1f}%")
    print(f"  95th percentile CV:      {cv_p95:>10.1f}%")
    print(f"  Tracts with CV > 30%:    {cv_above_30:>10,}  ({cv_above_30_pct:.2f}%)")

    # For context: also report the Census Bureau's own threshold
    cv_above_61     = (df_cv["cv"] > 61).sum()
    cv_above_61_pct = cv_above_61 / len(df_cv) * 100
    print(f"  Tracts with CV > 61%:    {cv_above_61:>10,}  ({cv_above_61_pct:.2f}%)")
    print(f"  (Census 1-year threshold; not applied to 5-year data)")

    # Break down by state to identify which geographies drive
    # high CV rates — small states and rural areas typically
    # have more suppressed and unreliable tract-level estimates
    # due to smaller sample sizes relative to urban areas
    df_cv["cv_flag"] = df_cv["cv"] > 30
    state_cv = (
        df_cv.groupby("state_abbr")["cv_flag"]
        .agg(["sum", "count"])
        .assign(pct=lambda x: x["sum"] / x["count"] * 100)
        .sort_values("pct", ascending=False)
        .head(10)
    )
    state_cv.columns = ["High-CV tracts", "Total tracts", "% High-CV"]
    print(f"\n  Top 10 states by share of high-CV tracts:")
    print(state_cv.to_string())

print("\nScript finished.")
# %%
