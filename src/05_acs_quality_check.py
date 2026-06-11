"""
05_ACS_QUALITY_CHECK.PY — Quality checks on ACS data
=====================================================
INPUT:  data/raw/acs_{TABLE}_{YEAR}.parquet (output of 04_acs_data_load.py)
OUTPUT: no file output — results printed to console

Variables checked:
  B19013 — Median Household Income (1 value/tract)
           FIAR core indicator: mean SFH premium / median HH income.
  B19001 — Household Income Distribution (16 bins/tract)
           Input for HBS(tau*): mean SFH premium / income-class midpoint,
           evaluated separately for each of the 16 bins to capture
           within-tract burden heterogeneity.

General checks applied to both variables:
  (a) Suppression and missing values  — tracts excluded from FIAR by design
  (b) Structural integrity            — flag consistency, negative values
  (c) Empirical distribution          — range documentation, no filtering
  (d) Statistical reliability         — CV documented per Census
                                          standard (diagnostic only; not
                                          used to exclude tracts from FIAR)

Variable-specific checks:
  B19013 (e) Boundary values    — censored median- / median+ estimates
         (f) Annotation redundancy — EA/MA vs. _flag column consistency
  B19001 (g) Bin additivity     — sum of 16 income bins == hh_total
         (h) Zero-population tracts — undefined income shares (0/0)

Each check is run once for the 2023 vintage and once for the 2024 vintage.

Unlike the NFIP dataset, ACS data are pre-processed by the Census Bureau
and do not require filtering for invalid codes or structural inconsistencies
of the same kind. Checks focus on aspects relevant for external data users.

ACS 5-year estimates are released without table-level quality filtering
(unlike 1-year products, which apply a median CV <= 61% threshold;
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
# CV = MOE / (1.645 x estimate) x 100. Threshold: CV > 30% = serious data quality issue.
CV_THRESHOLD = 30.0
Z_90CI       = 1.645   # z-value for 90% confidence interval (all ACS MOEs)

# EA boundary strings — empirically verified against acs_B19013_2023/2024.parquet.
# "2,500-"   -> median- (left-censored at $2,499);   5 tracts per vintage
# "250,000+" -> median+ (right-censored at $250,001); ~483-553 tracts per vintage
# "-"        -> suppressed estimate (E = NaN); NOT a boundary value
EA_BOUNDARY_MINUS = "2,500-"
EA_BOUNDARY_PLUS  = "250,000+"

print("Script started.")

# %%
# =============================================================
# B19013 — MEDIAN HOUSEHOLD INCOME
# =============================================================
# Primary FIAR denominator: FIAR = mean SFH premium / median_hh_income, per tract.
# Inflation-adjusted to vintage end year (2023 USD / 2024 USD respectively).
# Median interpolated within 101 x $2,500 intervals (ACS Subject Definitions,
# Appendix A). Open-ended boundary intervals produce censored values (see CHECK 3).
#
# Columns in parquet file:
#   median_hh_income       (B19013_001E)  — point estimate, USD
#   median_hh_income_moe   (B19013_001M)  — margin of error at 90% CI
#   median_hh_income_ea    (B19013_001EA) — estimate annotation string
#   median_hh_income_ma    (B19013_001MA) — MOE annotation string (retained, not used)
#   median_hh_income_flag  — suppression/censoring reason; set by 04_acs_data_load.py
#                            from sentinel codes (E suppressed -> NaN) or EA annotation
#                            (boundary values -> valid numeric but censored)
#   median_hh_income_moe_flag — MOE suppression reason; set from sentinel codes
#   fips11                 — 11-digit FIPS (join key to NFIP)
#   state_abbr, analysis_year
# =============================================================

for year in YEARS:

    filepath = os.path.join(RAW_DIR, f"acs_B19013_{year}.parquet")
    df = pd.read_parquet(filepath)

    print(f"\n{'='*60}")
    print(f"B19013 - Median Household Income | Analysis Year {year}")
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

    # RESULT: All columns are present with the expected dtypes. The columns
    # median_hh_income_ea, median_hh_income_ma, median_hh_income_flag and
    # median_hh_income_moe_flag have an identical non-null count (1,971 tracts
    # in 2023; 2,046 in 2024). This is expected: every tract that receives an
    # E-side flag necessarily receives a MOE-side flag — Census either
    # suppresses the MOE alongside the estimate, or assigns sentinel
    # -333333333 when the median falls in an open-ended interval that
    # prevents MOE interpolation (see CHECK 2b).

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
    # Sentinel -> flag mapping (from SENTINEL_MAP in 04):
    #   -666666666 -> suppressed_insufficient_obs
    #   -999999999 -> suppressed_small_geography
    #   -888888888 -> not_applicable
    #   -222222222 -> moe_insufficient_obs       (MOE column only)
    #   -333333333 -> moe_open_ended_interval    (MOE column only)
    #   -555555555 -> moe_not_applicable_controlled (MOE column only)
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

    # RESULT: The two open-ended-interval EA codes (2,500- and 250,000+) are
    # both summarised under a single MOE flag, "moe_open_ended_interval"
    # (sentinel -333333333), consistently across both vintages.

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
        print(f"  ERROR: {nan_without_flag:,} suppressed tracts have no flag - "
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
    print(f"        They are excluded from the CV calculation in CHECK 6.")

    # RESULT: Whenever E is NaN, MOE is NaN too — the only "E valid but MOE NaN"
    # cases are the open-ended-interval (boundary) tracts (488 in 2023 / 558 in
    # 2024, sentinel -333333333), which are exactly the tracts flagged in CHECK 3.

    # ----------------------------------------------------------
    # CHECK 3: Open-ended boundary values (median- / median+)
    # ----------------------------------------------------------
    # When the interpolated median falls in the lowest (<$2,500) or
    # highest (>=$250,000) interval, the Census Bureau cannot compute
    # a precise median and reports a boundary value instead:
    #   median-  EA = "2,500-"   E = $2,499    (left-censored)
    #   median+  EA = "250,000+" E = $250,001  (right-censored)
    #
    # These are NOT suppressed (E is numeric and non-NaN) but are
    # analytically problematic: $2,499 inflates FIAR for low-income
    # tracts; $250,001 deflates FIAR for high-income tracts.
    # Both are flagged in median_hh_income_flag via the EA annotation.
    # ----------------------------------------------------------
    if "median_hh_income_ea" not in df.columns:
        print(f"\n--- CHECK 3: Skipped - EA column absent. Re-run 04_acs_data_load.py. ---")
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

    # RESULT: median- tracts (n=5 per vintage) are not concentrated in any single
    # state. median+ tracts are concentrated in CA, and the count grows from the
    # 2023 to the 2024 vintage. The exact median- tracts are listed in CHECK 3b
    # for manual cross-checking.

    # ----------------------------------------------------------
    # CHECK 3b: Open-ended boundary values median- (specific census tracts)
    # ----------------------------------------------------------
    # Lists the individual median- tracts (E = $2,499) for manual
    # cross-referencing against the Census Bureau's own data tools.
    # NOTE: a manual cross-check against the Census Bureau's data
    # visualisation tool ("Map" view, data.census.gov) did NOT reproduce
    # these tracts as median- — that tool likely applies its own
    # (undocumented) filtering. The "Table" view did reproduce these
    # tracts as median- and is therefore used as the cross-check
    # reference (see RESULT below).
    # ----------------------------------------------------------
    if "median_hh_income_ea" in df.columns:
        minus = df[df["median_hh_income_ea"] == EA_BOUNDARY_MINUS][
            ["fips11", "state_abbr", "median_hh_income", "median_hh_income_ea",
             "median_hh_income_moe", "median_hh_income_flag"]
        ].sort_values("state_abbr")
        print(f"\n--- CHECK 3b: median- tracts | Analysis Year {year} ---")
        print(minus.to_string(index=False))

    # RESULT — manually identified census tracts with median- (E = $2,499),
    # successfully cross-checked against the U.S. Census Bureau's data table
    # tool (data.census.gov "Table" view), which reproduces these tracts as
    # median- (E = $2,499, EA = "2,500-"):
    #   2023:
    #     04013723306  Maricopa County, AZ    — Tract 7233.06
    #     17019000401  Champaign County, IL   — Tract 0004.01
    #     34017006900  Hudson County, NJ      — Tract 69
    #     36119981000  Westchester County, NY — Tract 9810
    #     47093000902  Knox County, TN        — Tract 90.2
    #   2024:
    #     17019000401  Champaign County, IL   — Tract 0004.01
    #     24005490605  Baltimore County, MD   — Tract 906.05
    #     36119981000  Westchester County, NY — Tract 9810
    #     47093000902  Knox County, TN        — Tract 90.2
    #     48309003300  McLennan County, TX    — Tract 33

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

    # RESULT: No negative values in either vintage, as expected — Census
    # estimates the median from non-negative income bins (B19001).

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
        print(f"  NOTE: Minimum = $2,499 - equals median- boundary value.")
    if valid.max() == 250001:
        print(f"  NOTE: Maximum = $250,001 - equals median+ boundary value.")

    # RESULT: The minimum and maximum equal the open-interval boundary codes
    # ($2,499 / $250,001), as expected from CHECK 3. The tract-level P50 is
    # $75,313 (2023) and $77,449 (2024). These differ from the single
    # household-weighted national median published by the Census Bureau,
    # because P50 here is the unweighted median across tracts.

    # ----------------------------------------------------------
    # CHECK 6: CV distribution (statistical reliability, diagnostic only)
    # ----------------------------------------------------------
    # CV = SE / estimate = (MOE / 1.645) / estimate x 100
    # Threshold: CV > 30% = serious data quality issue per Census
    # Statistical Quality Standards Requirement.
    # This check is diagnostic only: the main FIAR analysis uses all
    # tracts regardless of MOE/CV. Income-class bins (low/middle/high)
    # may apply their own CV ranges at a later analysis stage.
    #
    # Excluded from this CV calculation (not from FIAR):
    #   — tracts with NaN in E (already captured in CHECK 2)
    #   — tracts with NaN in MOE (captured in moe_flag; includes
    #     all 488/558 boundary-value tracts where MOE = -333333333)
    #   — tracts where E = 0 (CV undefined: division by zero)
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

    print(f"\n--- CHECK 6: CV distribution ---")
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

    # RESULT: Tracts with CV > 30% fall mostly in the 30-61% range, well below
    # the Census 1-year threshold (CV > 61% = 0 tracts in both vintages). The
    # share of tracts with CV > 30% is stable across vintages: 4.97% (2023,
    # n=4,100) and 4.95% (2024, n=4,075). Tracts with CV > 30% are concentrated
    # in the same states in both vintages: LA, MS, NM, NY, GA, AL and DC rank
    # highest.

    # ----------------------------------------------------------
    # CHECK 6b: MOE distribution (5% CV bins, 0-61%)
    # ----------------------------------------------------------
    # Documents the distribution of sampling uncertainty across
    # tracts with a computable CV. Bins of 5 percentage points
    # give a granular picture of where the CV > 30% threshold
    # sits within the overall distribution.
    # Tracts excluded from CV calculation (NaN in E or MOE,
    # E = 0, flagged MOE) are reported separately for transparency.
    # Re-uses df_cv from CHECK 6 — the mask is identical.
    # ----------------------------------------------------------
    n_excluded = len(df) - len(df_cv)

    print(f"\n--- CHECK 6b: MOE distribution (CV bins, 0-61%) ---")
    print(f"  Tracts with computable CV: {len(df_cv):>8,}")
    print(f"  Tracts excluded:           {n_excluded:>8,}  "
          f"(NaN in E or MOE, E = 0, or flagged MOE)")
    print(f"\n  {'CV bin':<20} {'N':>8}  {'%':>7}  {'cumul. %':>9}")
    print(f"  {'-'*48}")

    bins  = list(range(0, 62, 5))
    labels = [f"{b}-{b+5}%" for b in bins[:-1]] + [">61%"]
    cuts  = pd.cut(
        df_cv["cv"],
        bins=bins + [float("inf")],
        labels=labels,
        right=False
    )
    dist = cuts.value_counts().reindex(labels, fill_value=0)
    cumul = 0
    for label, n in dist.items():
        pct   = n / len(df_cv) * 100
        cumul += pct
        marker = "  <-- CV > 30% threshold" if label == "30-35%" else ""
        print(f"  {label:<20} {n:>8,}  {pct:>6.2f}%  {cumul:>8.2f}%{marker}")

    # ----------------------------------------------------------
    # CHECK 7: EA/MA annotation redundancy
    # ----------------------------------------------------------
    # Verifies the empirically established relationship between
    # annotation columns and _flag columns (Diagnostics 1-4, June 2025):
    #
    #   median_hh_income_ea -> information fully captured in median_hh_income_flag
    #     "2,500-"   -> flag = "2,500-"   (boundary, valid E)
    #     "250,000+" -> flag = "250,000+" (boundary, valid E)
    #     "-"        -> flag = suppressed_insufficient_obs (E = NaN)
    #
    #   median_hh_income_ma -> information fully captured in median_hh_income_moe_flag
    #     "**"       -> moe_flag = moe_insufficient_obs
    #     "***"      -> moe_flag = moe_open_ended_interval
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
        print(f"  EA <-> flag perfectly synchronous:     {sync_ea}")
    else:
        print(f"  EA column absent — skipping EA redundancy check.")

    if "median_hh_income_ma" in df.columns:
        ma_notnull   = df["median_hh_income_ma"].notna()
        moef_notnull = df["median_hh_income_moe_flag"].notna()
        ma_orphan    = (ma_notnull & ~moef_notnull).sum()
        sync         = (ma_notnull == moef_notnull).all()
        print(f"  MA non-null, moe_flag null (MA orphans): {ma_orphan:>5,}  (should be 0)")
        print(f"  MA <-> moe_flag perfectly synchronous:   {sync}")
        if not sync or ma_orphan > 0:
            print(f"  WARNING: MA and moe_flag are out of sync — "
                  f"do not treat MA as redundant.")
    else:
        print(f"  MA column absent — skipping MA redundancy check.")

    # RESULT: EA/MA annotations and the corresponding _flag columns are perfectly
    # synchronous in both vintages (0 orphans). MA is therefore fully redundant
    # with median_hh_income_moe_flag and is retained in the parquet file for
    # completeness only — it is not used downstream.

print("\nB19013 checks finished.")

# %%
# =============================================================
# B19001 — HOUSEHOLD INCOME DISTRIBUTION (16 BINS)
# =============================================================
# Input for HBS(tau*): for each tract, the mean SFH premium is divided by
# the income-class midpoint of each of the 16 B19001 bins, giving 16
# premium-to-income ratios per tract. Their spread captures within-tract
# burden heterogeneity. The midpoints themselves are defined in 06_fiar.py;
# this script only validates the household COUNTS per bin, which serve as
# weights when aggregating across the 16 ratios.
#
# Unlike B19013, B19001 has no EA/MA annotation columns (none requested in
# 04_acs_data_load.py — ACS does not publish median-style censoring
# annotations for simple count tables), so checks (e)/(f) from B19013 do
# not apply. Instead, the 16 bins must sum exactly to hh_total for every
# tract (CHECK 3) — this additivity is the structural guarantee the
# downstream HBS(tau*) calculation relies on.
#
# Columns in parquet file:
#   hh_total            (B19001_001E)  — total households, denominator for bin shares
#   hh_total_moe        (B19001_001M)  — margin of error of hh_total at 90% CI
#   hh_lt10k ... hh_200k_plus  (B19001_002E-017E) — 16 household-count bins
#                                  (see BIN_COLS below for bin boundaries)
#   <col>_flag          — suppression reason for each of the 18 numeric
#                          columns above; set by handle_sentinels() in
#                          04_acs_data_load.py from sentinel codes
#   fips11              — 11-digit FIPS (join key to NFIP)
#   state_abbr, analysis_year
#
# Note: per-bin MOEs are NOT retrieved (not requested in 04_acs_data_load.py)
# — only hh_total has a MOE. CHECK 7 (CV) is therefore limited to the tract
# total and does not assess the reliability of individual income-class counts.
# =============================================================

# Bin columns in ascending income order, with their B19001 dollar ranges:
BIN_COLS = [
    "hh_lt10k",     # < $10,000
    "hh_10k_15k",   # $10,000-$14,999
    "hh_15k_20k",   # $15,000-$19,999
    "hh_20k_25k",   # $20,000-$24,999
    "hh_25k_30k",   # $25,000-$29,999
    "hh_30k_35k",   # $30,000-$34,999
    "hh_35k_40k",   # $35,000-$39,999
    "hh_40k_45k",   # $40,000-$44,999
    "hh_45k_50k",   # $45,000-$49,999
    "hh_50k_60k",   # $50,000-$59,999
    "hh_60k_75k",   # $60,000-$74,999
    "hh_75k_100k",  # $75,000-$99,999
    "hh_100k_125k", # $100,000-$124,999
    "hh_125k_150k", # $125,000-$149,999
    "hh_150k_200k", # $150,000-$199,999
    "hh_200k_plus", # >= $200,000
]

for year in YEARS:

    filepath = os.path.join(RAW_DIR, f"acs_B19001_{year}.parquet")
    df = pd.read_parquet(filepath)

    print(f"\n{'='*60}")
    print(f"B19001 - Household Income Distribution | Analysis Year {year}")
    print(f"{'='*60}")
    print(f"Total tracts loaded:       {len(df):>10,}")

    # ----------------------------------------------------------
    # CHECK 1: DataFrame structure
    # ----------------------------------------------------------
    # Verifies that hh_total, hh_total_moe and all 16 income bins are
    # present as float64, that each has a corresponding _flag column,
    # and that the join keys are present. Any missing column or
    # unexpected dtype indicates a processing error in 04.
    # ----------------------------------------------------------
    print(f"\n--- CHECK 1: DataFrame structure ---")
    expected_numeric = ["hh_total", "hh_total_moe"] + BIN_COLS
    expected_other = {
        "fips11":     "str",
        "state_abbr": "str",
    }

    for col in expected_numeric:
        for c in (col, f"{col}_flag"):
            if c not in df.columns:
                print(f"  MISSING: {c}")
                continue
            actual_dtype = str(df[c].dtype)
            if c.endswith("_flag"):
                dtype_ok = actual_dtype in {"object", "string"}
            else:
                dtype_ok = actual_dtype == "float64"
            status = "OK" if dtype_ok else f"UNEXPECTED dtype: {actual_dtype}"
            non_null = df[c].notna().sum()
            print(f"  {c:<22} {actual_dtype:<10} non-null: {non_null:>8,}   {status}")

    for col, expected_dtype in expected_other.items():
        if col not in df.columns:
            print(f"  MISSING: {col}")
            continue
        actual_dtype = str(df[col].dtype)
        dtype_ok = (expected_dtype == "str" and actual_dtype in {"object", "string"})
        status = "OK" if dtype_ok else f"UNEXPECTED dtype: {actual_dtype}"
        print(f"  {col:<22} {actual_dtype:<10}   {status}")

    # RESULT: All 18 numeric columns (hh_total, hh_total_moe, 16 bins) and
    # their 18 _flag columns are present with the expected dtypes (float64
    # for values, object for flags). All numeric columns are fully non-null
    # (84,400 tracts in 2023; 84,401 in 2024) — unlike B19013, B19001 cell
    # counts are never suppressed (see CHECK 2).

    # ----------------------------------------------------------
    # CHECK 2: Suppression and missing values
    # ----------------------------------------------------------
    # handle_sentinels() in 04_acs_data_load.py creates a _flag column for
    # every numeric column (hh_total, hh_total_moe, and all 16 bins) and
    # would record any sentinel-coded (suppressed) value there. This check
    # confirms whether B19001 — unlike B19013's median — is published
    # without tract-level suppression.
    # ----------------------------------------------------------
    print(f"\n--- CHECK 2: Suppression and missing values ---")
    any_flags = False
    for col in ["hh_total", "hh_total_moe"] + BIN_COLS:
        flag_counts = df[f"{col}_flag"].value_counts(dropna=True)
        nan_count = df[col].isna().sum()
        if not flag_counts.empty or nan_count > 0:
            any_flags = True
            print(f"  {col:<14} NaN: {nan_count:>6,}   flags: {dict(flag_counts)}")

    if not any_flags:
        print(f"  No suppression flags and no NaN values in hh_total, hh_total_moe, "
              f"or any of the 16 bins.")

    # RESULT: 0 flags and 0 NaN across hh_total, hh_total_moe and all 16 bins,
    # in both vintages. Unlike B19013's median (which can be undefined for
    # small-population tracts), B19001 reports a count — possibly 0 — for
    # every tract, so no sentinel-based suppression occurs at this level.

    # ----------------------------------------------------------
    # CHECK 3: Bin additivity (structural integrity)
    # ----------------------------------------------------------
    # The 16 income bins must sum exactly to hh_total for every tract —
    # this is an internal Census Bureau identity (B19001_002E through
    # B19001_017E sum to B19001_001E by construction) and the structural
    # guarantee the HBS(tau*) calculation in 06_fiar.py relies on when
    # using the 16 bin counts as weights for the within-tract premium-to-
    # income ratios.
    # ----------------------------------------------------------
    bin_sum = df[BIN_COLS].sum(axis=1)
    diff = bin_sum - df["hh_total"]
    n_mismatch = (diff != 0).sum()

    print(f"\n--- CHECK 3: Bin additivity (sum of 16 bins == hh_total) ---")
    print(f"  Tracts checked:                 {len(df):>10,}")
    print(f"  Mismatches (should be 0):       {n_mismatch:>10,}")
    print(f"  Max absolute difference:        {diff.abs().max():>10.0f}")

    if n_mismatch > 0:
        print(f"  ERROR — affected tracts:")
        mism = df.loc[diff != 0, ["fips11", "state_abbr", "hh_total"]].copy()
        mism["bin_sum"] = bin_sum[diff != 0]
        mism["diff"] = diff[diff != 0]
        print(mism.to_string(index=False))

    # RESULT: 0 mismatches in both vintages — the 16 bins sum exactly to
    # hh_total for all 84,400 (2023) / 84,401 (2024) tracts. The bin counts
    # can therefore be used directly as additive weights in 06_fiar.py.

    # ----------------------------------------------------------
    # CHECK 4: Negative values
    # ----------------------------------------------------------
    # Household counts are non-negative by definition. After sentinel
    # replacement (CHECK 2 found none to replace), no negative values
    # should remain in hh_total, hh_total_moe, or any of the 16 bins.
    # ----------------------------------------------------------
    print(f"\n--- CHECK 4: Negative values ---")
    neg_total = 0
    for col in ["hh_total", "hh_total_moe"] + BIN_COLS:
        neg_count = (df[col] < 0).sum()
        if neg_count > 0:
            neg_total += neg_count
            print(f"  ERROR: {col} has {neg_count:,} negative values")
    if neg_total == 0:
        print(f"  Negative values across hh_total, hh_total_moe and all 16 bins: 0")

    # RESULT: No negative values in either vintage, as expected for count data.

    # ----------------------------------------------------------
    # CHECK 5: Zero-population tracts
    # ----------------------------------------------------------
    # Tracts with hh_total == 0 (no occupied households — e.g. industrial,
    # airport, or park tracts) have an undefined income distribution
    # (each bin share is 0/0). By CHECK 3, all 16 bins are 0 in these
    # tracts too. These tracts must be excluded from the within-tract
    # heterogeneity calculation (HBS(tau*)) in 06_fiar.py, the same way
    # NaN tracts are excluded for B19013.
    # ----------------------------------------------------------
    zero_mask = df["hh_total"] == 0
    n_zero = zero_mask.sum()
    bins_also_zero = (df.loc[zero_mask, BIN_COLS].sum(axis=1) == 0).all()

    print(f"\n--- CHECK 5: Zero-population tracts (hh_total == 0) ---")
    print(f"  Tracts with hh_total == 0:      {n_zero:>10,}  ({n_zero / len(df) * 100:.2f}%)")
    print(f"  All 16 bins also 0 (consistent): {bins_also_zero}")

    if n_zero > 0:
        states = df.loc[zero_mask, "state_abbr"].value_counts().head(5)
        print(f"  Top states (zero-population tracts):")
        for st, n in states.items():
            print(f"    {st}: {n:,}")

    # RESULT: 1,036 tracts (2023) / 1,042 tracts (2024) have hh_total == 0
    # (~1.2% of all tracts), and all 16 bins are 0 in every one of these
    # tracts, consistent with CHECK 3. Most concentrated in NY, MI, FL, CA
    # and TX in both vintages.

    # ----------------------------------------------------------
    # CHECK 5b: Zero-population tracts (example per top state)
    # ----------------------------------------------------------
    # Lists the topmost zero-population tract (by fips11) for each of
    # the top states from CHECK 5, for manual cross-referencing against
    # the Census Bureau's own data tools — analogous to CHECK 3b for the
    # median- tracts of B19013.
    # ----------------------------------------------------------
    if n_zero > 0:
        print(f"\n--- CHECK 5b: Zero-population tracts | example per state | Analysis Year {year} ---")
        zero_df = df.loc[zero_mask, ["fips11", "state_abbr"]]
        for st in states.index:
            example = zero_df[zero_df["state_abbr"] == st].sort_values("fips11").iloc[0]
            print(f"    {st}: fips11 = {example['fips11']}")

    # RESULT — example zero-population tracts (hh_total == 0), one per top
    # state from CHECK 5. The same five fips11 codes recur identically in
    # both vintages (2023 and 2024), i.e. these tracts have hh_total == 0
    # in both years:
    #   36003940200  NY
    #   26001990000  MI
    #   12005990000  FL
    #   06001444303  CA
    #   48001950402  TX

    # ----------------------------------------------------------
    # CHECK 5c: Cross-check against B19013 suppressed tracts
    # ----------------------------------------------------------
    # B19001 zero-population tracts (hh_total == 0, CHECK 5) and B19013
    # suppressed tracts (median_hh_income == NaN, see B19013 CHECK 2)
    # both stem from the same underlying cause - too few sampled
    # households for a reliable estimate. This check tests whether the
    # two tract sets are identical, which would imply a single,
    # consistent exclusion set for FIAR across both variables.
    # ----------------------------------------------------------
    print(f"\n--- CHECK 5c: hh_total == 0 vs. B19013 suppressed tracts ---")
    b19013_path = os.path.join(RAW_DIR, f"acs_B19013_{year}.parquet")
    if not os.path.exists(b19013_path):
        print(f"  SKIPPED - {os.path.basename(b19013_path)} not found.")
    else:
        df_b19013 = pd.read_parquet(b19013_path, columns=["fips11", "median_hh_income"])

        zero_fips       = set(df.loc[zero_mask, "fips11"])
        suppressed_fips = set(df_b19013.loc[df_b19013["median_hh_income"].isna(), "fips11"])

        both_only      = zero_fips & suppressed_fips
        zero_only      = zero_fips - suppressed_fips
        suppressed_only = suppressed_fips - zero_fips

        print(f"  B19001 hh_total == 0 tracts:        {len(zero_fips):>6,}")
        print(f"  B19013 suppressed (E = NaN) tracts: {len(suppressed_fips):>6,}")
        print(f"  In both sets:                       {len(both_only):>6,}")
        print(f"  Only hh_total == 0 (B19001):        {len(zero_only):>6,}")
        print(f"  Only suppressed (B19013):           {len(suppressed_only):>6,}")
        print(f"  Sets identical:                     {zero_fips == suppressed_fips}")

        if zero_only:
            print(f"\n  Example fips11 only in hh_total == 0 (max 5):")
            for f in sorted(zero_only)[:5]:
                print(f"    {f}")

        if suppressed_only:
            print(f"\n  Example fips11 only in B19013-suppressed (max 5):")
            for f in sorted(suppressed_only)[:5]:
                print(f"    {f}")

    # RESULT: The two exclusion sets are not identical, but B19001's
    # hh_total == 0 tracts are a strict subset of B19013's suppressed
    # (E = NaN) tracts — every zero-population tract is also suppressed
    # in B19013 (1,036/1,036 in 2023; 1,042/1,042 in 2024). B19013 additionally
    # suppresses 447 (2023) / 446 (2024) tracts with hh_total > 0, where
    # household counts exist but the sample was too small for a reliable
    # median income estimate. Implication for 06_fiar.py: filtering on
    # B19013's median_hh_income == NaN (the FIAR denominator) already
    # excludes all B19001 zero-population tracts — no separate hh_total == 0
    # filter is needed for the join.

    # ----------------------------------------------------------
    # CHECK 6: Empirical distribution (households per tract)
    # ----------------------------------------------------------
    # No external plausibility bounds exist for the number of households
    # per tract. The range is documented empirically; P1/P99 characterise
    # the tails (including the zero-population tracts from CHECK 5) without
    # imposing arbitrary cutoffs. No filtering is applied based on these values.
    # ----------------------------------------------------------
    valid = df["hh_total"]

    print(f"\n--- CHECK 6: Empirical distribution (hh_total) ---")
    print(f"  Tracts:                     {len(valid):>10,}")
    print(f"  Minimum:                    {valid.min():>10,.0f} households")
    print(f"  P1:                         {valid.quantile(0.01):>10,.0f} households")
    print(f"  P50 (median):               {valid.quantile(0.50):>10,.0f} households")
    print(f"  P99:                        {valid.quantile(0.99):>10,.0f} households")
    print(f"  Maximum:                    {valid.max():>10,.0f} households")

    # RESULT: hh_total ranges from 0 (zero-population tracts, CHECK 5) to
    # roughly 10,500 (2023) / 12,800 (2024) households per tract, with a
    # median around 1,450-1,460 — a plausible range for U.S. census tracts
    # (typical target: ~1,500-3,000 households per tract).

    # ----------------------------------------------------------
    # CHECK 7: CV > 30% (statistical reliability of hh_total)
    # ----------------------------------------------------------
    # CV = SE / estimate = (MOE / 1.645) / estimate x 100
    # Threshold: CV > 30% = serious data quality issue per Census
    # Statistical Quality Standards Requirement.
    #
    # LIMITATION: per-bin MOEs are not available (not requested in
    # 04_acs_data_load.py), so this check assesses only the reliability
    # of hh_total — the denominator used for bin shares. It does NOT
    # assess the reliability of the individual 16 bin counts that feed
    # HBS(tau*).
    #
    # Excluded from CV calculation:
    #   — tracts where hh_total == 0 (CV undefined: division by zero;
    #     these are the zero-population tracts from CHECK 5)
    # ----------------------------------------------------------
    cv_mask = df["hh_total"] > 0
    df_cv = df[cv_mask].copy()
    df_cv["cv"] = (df_cv["hh_total_moe"].abs() / Z_90CI) / df_cv["hh_total"] * 100

    n_above = (df_cv["cv"] > CV_THRESHOLD).sum()

    print(f"\n--- CHECK 7: CV distribution (hh_total) ---")
    print(f"  Tracts with computable CV: {len(df_cv):>10,}")
    print(f"  Median CV:                 {df_cv['cv'].median():>10.1f}%")
    print(f"  P90 CV:                    {df_cv['cv'].quantile(0.90):>10.1f}%")
    print(f"  P95 CV:                    {df_cv['cv'].quantile(0.95):>10.1f}%")
    print(f"  CV > {CV_THRESHOLD}%:               {n_above:>10,}  "
          f"({n_above / len(df_cv) * 100:.2f}%)")

    # RESULT: hh_total has a low CV — median ~7.7% (2023) / 7.7% (2024), with
    # only 0.39% (2023) / 0.37% (2024) of tracts above the 30% threshold.
    # hh_total is therefore a robust denominator for the bin shares used in
    # HBS(tau*); the per-bin CV (see LIMITATION above) is not assessed here.

    # ----------------------------------------------------------
    # CHECK 8: National income-bin distribution
    # ----------------------------------------------------------
    # Aggregates household counts across all tracts for each of the 16
    # bins, expressed as a share of the national total. This documents
    # the overall shape of the income distribution that HBS(tau*) will
    # weight against, and serves as a plausibility check against the
    # Census Bureau's published national income distribution.
    # ----------------------------------------------------------
    national = df[BIN_COLS].sum()
    national_pct = national / national.sum() * 100

    print(f"\n--- CHECK 8: National income-bin distribution ---")
    print(f"  {'Bin':<14} {'Households':>14}  {'% of total':>10}")
    for col in BIN_COLS:
        print(f"  {col:<14} {national[col]:>14,.0f}  {national_pct[col]:>9.2f}%")

    # RESULT: The distribution is right-skewed with a secondary mass at the
    # top end, consistent with U.S. household income data: the largest single
    # bins are $75k-$100k (~12.7%/12.6%) and $200k+ (~12.6%/13.4%), while the
    # bottom bin (<$10k) accounts for ~4.9%/5.0%. The $200k+ share grows from
    # 2023 to 2024, consistent with nominal income growth between vintages.

print("\nB19001 checks finished.")
print("\nScript finished.")

# %%
