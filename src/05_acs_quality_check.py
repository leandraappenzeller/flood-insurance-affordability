"""
05_ACS_QUALITY_CHECK.PY — Quality checks on ACS data
=====================================================
INPUT:  data/raw/acs_{TABLE}_{YEAR}.parquet (output of 04_acs_data_load.py)
OUTPUT: no file output — results printed to console

Checks per variable:
  (a) Suppression and missing values  — tracts excluded from FIAR by design
  (b) Structural integrity            — flag consistency, negative values
  (c) Boundary values                 — censored median- / median+ estimates
  (d) Empirical distribution          — range documentation, no filtering
  (e) Statistical reliability         — CV > 30% per Census F1-7 standard
  (f) Annotation redundancy           — EA/MA vs. _flag column consistency

The checks (a) - (f) are first performed on the vintage representing 2023 and
then 2024 respectively. 

Unlike the NFIP dataset, ACS data are pre-processed by the Census Bureau
and do not require filtering for invalid codes or structural inconsistencies
of the same kind. Checks focus on aspects relevant for external data users.

ACS 5-year estimates are released without table-level quality filtering
(unlike 1-year products, which apply a median CV ≤ 61% threshold;
U.S. Census Bureau, 2024b, Ch. 13.8). Cell-level annotation codes are
applied to both products. This script therefore applies its own CV check.
"""
# %%
# =============================================================
# SETUP
# =============================================================
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import YEARS, RAW_DATA_DIR

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR  = os.path.join(BASE_DIR, RAW_DATA_DIR)

# CV threshold per Census Statistical Quality Standards Requirement F1-7 (p. 143).
# CV = MOE / (1.645 × estimate) × 100. Threshold: CV > 30% = serious data quality issue.
CV_THRESHOLD = 30.0
Z_90CI       = 1.645   # z-value for 90% confidence interval (all ACS MOEs)

# EA boundary strings — empirically verified against acs_B19013_2023/2024.parquet.
# "2,500-"   → median- (left-censored at $2,499);   5 tracts per vintage
# "250,000+" → median+ (right-censored at $250,001); ~483–553 tracts per vintage
# "-"        → suppressed estimate (E = NaN); NOT a boundary value
EA_BOUNDARY_MINUS = "2,500-"
EA_BOUNDARY_PLUS  = "250,000+"

print("Script started.")

# %%
# =============================================================
# B19013 — MEDIAN HOUSEHOLD INCOME
# =============================================================
# Primary FIAR denominator: FIAR = mean SFH premium / median_hh_income, per tract.
# Inflation-adjusted to vintage end year (2023 USD / 2024 USD respectively).
# Median interpolated within 101 × $2,500 intervals (ACS Subject Definitions,
# Appendix A). Open-ended boundary intervals produce censored values (see CHECK 3).
#
# Columns in parquet file:
#   median_hh_income       (B19013_001E)  — point estimate, USD
#   median_hh_income_moe   (B19013_001M)  — margin of error at 90% CI
#   median_hh_income_ea    (B19013_001EA) — estimate annotation string
#   median_hh_income_ma    (B19013_001MA) — MOE annotation string (retained, not used)
#   median_hh_income_flag  — suppression/censoring reason; set by 04_acs_data_load.py
#                            from sentinel codes (E suppressed → NaN) or EA annotation
#                            (boundary values → valid numeric but censored)
#   median_hh_income_moe_flag — MOE suppression reason; set from sentinel codes
#   fips11                 — 11-digit FIPS (join key to NFIP)
#   state_abbr, analysis_year
# =============================================================

for year in YEARS:

    filepath = os.path.join(RAW_DIR, f"acs_B19013_{year}.parquet")
    df = pd.read_parquet(filepath)

    print(f"\n{'='*60}")
    print(f"B19013 — Median Household Income | Analysis Year {year}")
    print(f"{'='*60}")
    print(f"Total tracts loaded:       {len(df):>10,}")

    # ----------------------------------------------------------
    # CHECK 1: DataFrame structure
    # ----------------------------------------------------------
    # Verifies that all expected columns are present and have the
    # correct dtypes. Annotation columns must remain strings;
    # numeric columns must be float64 after sentinel replacement.
    # Any unexpected dtype indicates a processing error in 04.
    # ----------------------------------------------------------
    print(f"\n--- CHECK 1: DataFrame structure ---")
    expected = {
        "median_hh_income":         "float64",
        "median_hh_income_moe":     "float64",
        "median_hh_income_ea":      "str",
        "median_hh_income_ma":      "str",
        "median_hh_income_flag":    "str",
        "median_hh_income_moe_flag":"str",
        "fips11":                   "str",
        "state_abbr":               "str",
    }
    for col, expected_dtype in expected.items():
        if col not in df.columns:
            print(f"  MISSING: {col}")
            continue
        actual_dtype = str(df[col].dtype)
        # pandas stores string columns as 'object'; both are acceptable
        dtype_ok = (expected_dtype == "str" and actual_dtype in {"object", "string"}) \
                   or actual_dtype == expected_dtype
        status = "OK" if dtype_ok else f"UNEXPECTED dtype: {actual_dtype}"
        non_null = df[col].notna().sum()
        print(f"  {col:<40} {actual_dtype:<10} non-null: {non_null:>8,}   {status}")

    # RESULT: All columns are present with correct expected datatypes. The variables
    # median_hh_income_ea, median_hh_income_ma, median_hh_income_flag, median_hh_income_moe_flag
    # all have 1971 tracts in 2023 and 2046 in 2024. This is because every tract that receives an E-side
    # flag necessarily receives a MOE-side flag. Census either suppresses the MOE alongside the estimate
    # or assigns sentinel code -333333333 when the median falls in an open-ended interval that prevents MOE
    # interpolation. 

    # ----------------------------------------------------------
    # CHECK 2: Suppression and missing values
    # ----------------------------------------------------------
    # Sentinel codes in 04_acs_data_load.py are replaced with NaN;
    # the reason is preserved in median_hh_income_flag. A NaN in
    # median_hh_income means the tract has no usable income estimate
    # and will be excluded from FIAR calculations at the join in
    # 06_fiar.py. This is a structural feature of small-population
    # geographies, not a data error.
    #
    # Sentinel → flag mapping (from SENTINEL_MAP in 04):
    #   -666666666 → suppressed_insufficient_obs
    #   -999999999 → suppressed_small_geography
    #   -888888888 → not_applicable
    #   -222222222 → moe_insufficient_obs       (MOE column only)
    #   -333333333 → moe_open_ended_interval    (MOE column only)
    #   -555555555 → moe_not_applicable_controlled (MOE column only)
    # ----------------------------------------------------------
    nan_e   = df["median_hh_income"].isna().sum()
    nan_moe = df["median_hh_income_moe"].isna().sum()

    print(f"\n--- CHECK 2: Suppression and missing values ---")
    print(f"  NaN in E (excluded from FIAR): {nan_e:>8,}  ({nan_e / len(df) * 100:.2f}%)")
    print(f"  NaN in MOE:                    {nan_moe:>8,}  ({nan_moe / len(df) * 100:.2f}%)")

    print(f"\n  E-value flag breakdown:")
    flag_counts = df["median_hh_income_flag"].value_counts(dropna=True)
    if not flag_counts.empty:
        for reason, n in flag_counts.items():
            print(f"    {reason:<45} {n:>6,}  ({n / len(df) * 100:.2f}%)")
    else:
        print(f"    No flags set.")

    print(f"\n  MOE flag breakdown:")
    moe_flag_counts = df["median_hh_income_moe_flag"].value_counts(dropna=True)
    if not moe_flag_counts.empty:
        for reason, n in moe_flag_counts.items():
            print(f"    {reason:<45} {n:>6,}  ({n / len(df) * 100:.2f}%)")
    else:
        print(f"    No flags set.")
    # RESULT: The annotations 250000+ and 2500- for the estimates are summarised 
    # in one variable (moe_open_ended_interval) in the MOE annotations, this is consistent
    # for both vintages. 

    # ----------------------------------------------------------
    # CHECK 2b: Flag consistency (assertion-style)
    # ----------------------------------------------------------
    # Every NaN in the E column must have a corresponding flag.
    # No valid E value should carry a sentinel-derived flag
    # (boundary flags "2,500-" / "250,000+" are the only permitted
    # exception — valid numeric E with a flag).
    # Failure here indicates a processing error in handle_sentinels().
    # ----------------------------------------------------------
    nan_e_mask      = df["median_hh_income"].isna()
    has_flag        = df["median_hh_income_flag"].notna()
    valid_with_flag = (~nan_e_mask & has_flag).sum()
    nan_without_flag = (nan_e_mask & ~has_flag).sum()

    print(f"\n--- CHECK 2b: Flag consistency ---")
    print(f"  NaN in E without flag (should be 0):      {nan_without_flag:>6,}")
    print(f"  Valid E with flag (only boundary allowed): {valid_with_flag:>6,}")

    if nan_without_flag > 0:
        print(f"  ERROR: {nan_without_flag:,} suppressed tracts have no flag — "
              f"check handle_sentinels() in 04_acs_data_load.py")

    # Confirm valid-with-flag tracts are exclusively boundary values
    boundary_flags = {EA_BOUNDARY_MINUS, EA_BOUNDARY_PLUS}
    non_boundary = df[~nan_e_mask & has_flag & ~df["median_hh_income_flag"].isin(boundary_flags)]
    if not non_boundary.empty:
        print(f"  ERROR: {len(non_boundary):,} valid E values carry non-boundary flags:")
        print(non_boundary[["fips11","state_abbr","median_hh_income",
                             "median_hh_income_flag"]].to_string(index=False))

    # E and MOE NaN asymmetry
    e_nan_moe_valid = (nan_e_mask & df["median_hh_income_moe"].notna()).sum()
    e_valid_moe_nan = (~nan_e_mask & df["median_hh_income_moe"].isna()).sum()
    print(f"\n  E NaN but MOE valid (should be 0):        {e_nan_moe_valid:>6,}")
    print(f"  E valid but MOE NaN (boundary tracts):    {e_valid_moe_nan:>6,}")
    print(f"  NOTE: E-valid/MOE-NaN tracts are the boundary-value tracts from CHECK 3.")
    print(f"        They are excluded from the CV calculation in CHECK 5.")

    # RESULT: When there is no valid estimate, there should also be no corresponding 
    # margin of error, which is consistent with the results from this check. 
    # Valid estimates and non-valid margin of error is expected (488 entries for 2023 / 558 for 2024) 
    # for the tracts with open-ended intervals (corresponding to code -333333333 in the raw data). 

    # ----------------------------------------------------------
    # CHECK 3: Open-ended boundary values (median- / median+)
    # ----------------------------------------------------------
    # When the interpolated median falls in the lowest (<$2,500) or
    # highest (≥$250,000) interval, the Census Bureau cannot compute
    # a precise median and reports a boundary value instead:
    #   median-  EA = "2,500-"   E = $2,499    (left-censored)
    #   median+  EA = "250,000+" E = $250,001  (right-censored)
    #
    # These are NOT suppressed (E is numeric and non-NaN) but are
    # analytically problematic: $2,499 inflates FIAR for low-income
    # tracts; $250,001 deflates FIAR for high-income tracts.
    # Both are flagged in median_hh_income_flag via EA annotation.
    
    # ABER TEILWEILSE GLEICHT SICH DAS GLAUBE ICH AUS WEIL ICH MIT EINEM
    # WERT INNERHALB DER RANGE ALSO ZB 1750 VERGLEICHE?

    # ----------------------------------------------------------
    if "median_hh_income_ea" not in df.columns:
        print(f"\n--- CHECK 3: Skipped — EA column absent. Re-run 04_acs_data_load.py. ---")
    else:
        n_minus = (df["median_hh_income_ea"] == EA_BOUNDARY_MINUS).sum()
        n_plus  = (df["median_hh_income_ea"] == EA_BOUNDARY_PLUS).sum()

        print(f"\n--- CHECK 3: Open-ended boundary values ---")
        print(f"  median- (EA = '{EA_BOUNDARY_MINUS}', E = $2,499):    {n_minus:>6,}  "
              f"({n_minus / len(df) * 100:.3f}%)")
        print(f"  median+ (EA = '{EA_BOUNDARY_PLUS}', E = $250,001): {n_plus:>6,}  "
              f"({n_plus / len(df) * 100:.3f}%)")

        if n_minus > 0:
            states = df[df["median_hh_income_ea"] == EA_BOUNDARY_MINUS]["state_abbr"] \
                       .value_counts().head(5)
            print(f"  Top states (median-):")
            for st, n in states.items():
                print(f"    {st}: {n:,}")

        if n_plus > 0:
            states = df[df["median_hh_income_ea"] == EA_BOUNDARY_PLUS]["state_abbr"] \
                       .value_counts().head(5)
            print(f"  Top states (median+):")
            for st, n in states.items():
                print(f"    {st}: {n:,}")

    # RESULT: There is no state with particularly concentrated median- tracts. CA although
    # has a lot of median+ tracts (and even growing from 2023 to 2024 vintage). 
    # As a double-check the median- entries are abgeglichen with the data environment
    # providing charts based on the data by the U.S. Census Bureau. 
    # The checks didnt succeed, thats why we check which are the exact FIPS of the tracts that
    # are median-:
    

    # ----------------------------------------------------------
    # CHECK 3b: Open-ended boundary values median- (specific census Tracts)
    # ----------------------------------------------------------

    for year in YEARS:
        df = pd.read_parquet(os.path.join(RAW_DIR, f"acs_B19013_{year}.parquet"))
        minus = df[df["median_hh_income_ea"] == "2,500-"][
            ["fips11", "state_abbr", "median_hh_income", "median_hh_income_ea",
            "median_hh_income_moe", "median_hh_income_flag"]
        ].sort_values("state_abbr")
        print(f"\n--- median- Tracts | Analysis Year {year} ---")
        print(minus.to_string(index=False))
    
    # Census-Tracts with median- for 2023:
    # 04013723306 Maricopa County, AZ -> Tract 7233.06 E: 2500- (2023)
    # 17019000401 Champaign County, IL -> Tract 0004.01 
    # 34017006900 Hudson County, NJ -> Tract 69
    # 36119981000 Westchester County, NY -> Tract 9810
    # 47093000902 Knox County, TN -> Tract 90.2
    
    # Census-Tracts with median- for 2024:
    # 17019000401 Champaign County, IL -> Tract 0004.01
    # 24005490605 Baltimore County, MD -> Tract 906.05 (Uni?)
    # 36119981000 Westchester County, NY -> Tract 9810
    # 47093000902 Knox County, TN -> Tract 90.2 (Uni?)
    # 48309003300 McLennan County, TX -> Tract 33: Airport https://www.geocod.io/geoids/texas/mc-lennan-county-48309/003300
    
    # ----------------------------------------------------------
    # CHECK 4: Negative values
    # ----------------------------------------------------------
    # Median household income is non-negative by definition.
    # After sentinel replacement, no negative values should remain.
    # A negative value here indicates an unhandled sentinel or a
    # processing error in 04_acs_data_load.py.
    # ----------------------------------------------------------
    neg_count = (df["median_hh_income"] < 0).sum()

    print(f"\n--- CHECK 4: Negative values ---")
    print(f"  Negative values (should be 0): {neg_count:>6,}")
    if neg_count > 0:
        print(f"  ERROR — affected tracts:")
        print(df[df["median_hh_income"] < 0][
            ["fips11", "state_abbr", "median_hh_income", "median_hh_income_flag"]
        ].to_string(index=False))

    # RESULT: There are no negative values in both vintages, which is expected, 
    # as the U.S. Census Bureau samples the income with bins, and no bin is negative. 

    # ----------------------------------------------------------
    # CHECK 5: Empirical distribution
    # ----------------------------------------------------------
    # No external plausibility bounds exist for tract-level median
    # household income. The range is documented empirically.
    # P1 and P99 characterise the tails without imposing arbitrary
    # cutoffs. No filtering is applied based on these values.
    # ----------------------------------------------------------
    valid = df["median_hh_income"].dropna()

    print(f"\n--- CHECK 5: Empirical distribution ---")
    print(f"  Valid observations:        {len(valid):>10,}")
    print(f"  Minimum:                   {valid.min():>10,.0f} USD")
    print(f"  P1:                        {valid.quantile(0.01):>10,.0f} USD")
    print(f"  P50 (median):              {valid.quantile(0.50):>10,.0f} USD")
    print(f"  P99:                       {valid.quantile(0.99):>10,.0f} USD")
    print(f"  Maximum:                   {valid.max():>10,.0f} USD")

    if valid.min() == 2499:
        print(f"  NOTE: Minimum = $2,499 — equals median- boundary value.")
    if valid.max() == 250001:
        print(f"  NOTE: Maximum = $250,001 — equals median+ boundary value.")

    # RESULT: The minimum and maximum values are the codes for the open boundaries, 
    # as expected. The P50 median is 74313 USD for 2023 and 77449 USD for 2024. 
    # These are differing values from the one-value median published by the U.S. Census Bureau
    # because P50 in this check is not gewichtet nach Haushalt and on tract level. 

    # ----------------------------------------------------------
    # CHECK 6: CV > 30% (statistical reliability)
    # ----------------------------------------------------------
    # CV = SE / estimate = (MOE / 1.645) / estimate × 100
    # Threshold: CV > 30% = serious data quality issue per Census
    # Statistical Quality Standards Requirement.
    # Tracts above threshold are excluded from FIAR calculations.
    #
    # Excluded from CV calculation:
    #   — tracts with NaN in E (already captured in CHECK 2)
    #   — tracts with NaN in MOE (captured in moe_flag; includes
    #     all 488/558 boundary-value tracts where MOE = -333333333)
    #   — tracts where E = 0 (CV undefined: division by zero)
    #
    # ----------------------------------------------------------
    cv_mask = (
        df["median_hh_income"].notna() &
        df["median_hh_income_moe"].notna() &
        (df["median_hh_income"] > 0) &
        df["median_hh_income_moe_flag"].isna()   # exclude flagged MOEs
    )
    df_cv = df[cv_mask].copy()
    df_cv["cv"] = (df_cv["median_hh_income_moe"].abs() / Z_90CI) \
                  / df_cv["median_hh_income"] * 100

    n_above = (df_cv["cv"] > CV_THRESHOLD).sum()
    n_above_61 = (df_cv["cv"] > 61).sum()

    print(f"\n--- CHECK 6: CV > {CV_THRESHOLD}% (unreliable tracts) ---")
    print(f"  Tracts with computable CV: {len(df_cv):>10,}")
    print(f"  Median CV:                 {df_cv['cv'].median():>10.1f}%")
    print(f"  P90 CV:                    {df_cv['cv'].quantile(0.90):>10.1f}%")
    print(f"  P95 CV:                    {df_cv['cv'].quantile(0.95):>10.1f}%")
    print(f"  CV > {CV_THRESHOLD}%:               {n_above:>10,}  "
          f"({n_above / len(df_cv) * 100:.2f}%)")
    print(f"  CV > 61% (Census 1-yr threshold, for reference): "
          f"{n_above_61:>6,}  ({n_above_61 / len(df_cv) * 100:.2f}%)")

    df_cv["cv_flag"] = df_cv["cv"] > CV_THRESHOLD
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
    
    # RESULT:Empirical finding (both vintages): CV > 61% = 0 tracts. All
    # unreliable tracts fall in the 30–61% range, well below the Census 1-year threshold. 
    # High-CV tracts (in top 5 states by share of high-CV tracts) are concentrated in:
    # LA (2023/2024), MS (2023/2024), NM (2023/2024), GA (2023), AL (2023), NY (2024), DC (2024)
    # The share of tracts with CV > 30 % stays somewhat similar in the vintages for 2023 and 2024.
    # 2023: 4.97% and 2024: 4.95%. 
    
    # ----------------------------------------------------------
    # CHECK 7: EA/MA annotation redundancy
    # ----------------------------------------------------------
    # Verifies the empirically established relationship between
    # annotation columns and _flag columns (Diagnostics 1–4, June 2025):
    #
    #   median_hh_income_ea → information fully captured in median_hh_income_flag
    #     "2,500-"   → flag = "2,500-"   (boundary, valid E)
    #     "250,000+" → flag = "250,000+" (boundary, valid E)
    #     "-"        → flag = suppressed_insufficient_obs (E = NaN)
    #
    #   median_hh_income_ma → information fully captured in median_hh_income_moe_flag
    #     "**"       → moe_flag = moe_insufficient_obs
    #     "***"      → moe_flag = moe_open_ended_interval
    #     (perfect synchrony verified: 0 orphan cases in both vintages)
    #
    # This check re-runs the orphan test as a regression guard.
    # If any assertion fails, the annotation columns must NOT be dropped.
    # ----------------------------------------------------------
    print(f"\n--- CHECK 7: EA/MA annotation redundancy ---")

    if "median_hh_income_ea" in df.columns:
        # EA: every non-null EA value should be covered by _flag, and vice versa.
        # Both counts should be identical: EA = "-" (suppressed tracts) is a valid
        # non-null string in pandas, so EA non-null and flag non-null are expected
        # to be perfectly synchronous. Verified empirically (Diagnostic 4, June 2025):
        # EA non-null = flag non-null = 1,971 (2023) and 2,046 (2024), 0 orphans.
        ea_notnull   = df["median_hh_income_ea"].notna()
        flag_notnull = df["median_hh_income_flag"].notna()
        ea_orphan    = (ea_notnull & ~flag_notnull).sum()
        flag_orphan  = (flag_notnull & ~ea_notnull).sum()
        sync_ea      = (ea_notnull == flag_notnull).all()
        print(f"  EA non-null, flag null (EA orphans):   {ea_orphan:>6,}  (should be 0)")
        print(f"  flag non-null, EA null (flag orphans): {flag_orphan:>6,}  (should be 0)")
        print(f"  EA ↔ flag perfectly synchronous:       {sync_ea}")
    else:
        print(f"  EA column absent — skipping EA redundancy check.")

    if "median_hh_income_ma" in df.columns:
        ma_notnull   = df["median_hh_income_ma"].notna()
        moef_notnull = df["median_hh_income_moe_flag"].notna()
        ma_orphan    = (ma_notnull & ~moef_notnull).sum()
        sync         = (ma_notnull == moef_notnull).all()
        print(f"  MA non-null, moe_flag null (MA orphans): {ma_orphan:>5,}  (should be 0)")
        print(f"  MA ↔ moe_flag perfectly synchronous:     {sync}")
        if not sync or ma_orphan > 0:
            print(f"  WARNING: MA and moe_flag are out of sync — "
                  f"do not treat MA as redundant.")
    else:
        print(f"  MA column absent — skipping MA redundancy check.")
    
    #RESULT: EA / MA annotations and the flag columns are synchronous in both vintages. 
    # MA annotation is redundant with moe_flag and is retained in the parquet file for completeness only. 
    
print("\nScript finished.")

# %%
