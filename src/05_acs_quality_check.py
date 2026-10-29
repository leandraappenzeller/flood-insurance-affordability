"""Run variable-level quality checks on the raw ACS tables.

The stage prints the evidence behind the single quality filter of 06. For
each analysis year it checks the eight ACS tables for suppression,
structure, distribution and reliability, and adds table-specific
additivity and cross-table checks. It writes no artefact and no manifest,
and no stage reads its output.

Notes
-----
Run::

    python src/05_acs_quality_check.py [--allow-dirty] [--force]

Run after 04. The stage refuses a dirty working tree unless --allow-dirty
and a stale input unless --force. Each check runs once per analysis year
of the run context.

The first six tables get four general checks: suppression and missing
values, structural integrity, the empirical distribution (documented,
never filtered) and, where the table carries MOEs, the CV as a diagnostic
that excludes no tract. The median tables (B19013, B25119) add
boundary-value and annotation checks; B19001, B25003 and B25091 add
additivity, zero-universe and cross-table checks. B17001 counts
individuals, not households, so it gets a bound check and a universe
comparison instead. B25032 and B25118 get identity checks that stop the
run when they fail.

ACS 5-year estimates are released without table-level quality filtering
(unlike 1-year products, which apply a median CV <= 61% threshold;
U.S. Census Bureau, 2024b, Ch. 13.8, p. 13-10). Cell-level annotation codes
are applied to both products. This script therefore applies its own CV
check.

Inputs:

data/raw/acs_B17001_<year>.parquet
    From 04.
data/raw/acs_B19001_<year>.parquet
    From 04.
data/raw/acs_B19013_<year>.parquet
    From 04.
data/raw/acs_B25003_<year>.parquet
    From 04.
data/raw/acs_B25032_<year>.parquet
    From 04.
data/raw/acs_B25091_<year>.parquet
    From 04.
data/raw/acs_B25118_<year>.parquet
    From 04.
data/raw/acs_B25119_<year>.parquet
    From 04.

Outputs:

No file of the repository tree.

Prints only; log output/logs/acs_quality_check.log.
"""
# %%
# #####################################################################
# 1  SETUP
# #####################################################################
import argparse
import os
import sys
from typing import cast

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import pandas as pd

# Provenance layer: files, hashes, git, console.
import core_io
from config import RAW_DATA_DIR

# YEARS comes from the run context, not from config, so a pass runs on its
# own pair. With FIA_PAIR unset it equals config.YEARS, values and list
# type, so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR  = os.path.join(BASE_DIR, RAW_DATA_DIR)

# CV threshold borrowed from Census Statistical Quality Standards, Requirement
# F1-7 (p. 143): a product has a serious data quality issue when the CVs of the
# majority of its key estimates exceed 30%. This script applies the 30% to each
# tract estimate as a flag. CV = MOE / (1.645 x estimate) x 100.
CV_THRESHOLD = 30.0
Z_90CI       = 1.645   # z-value for 90% confidence interval (all ACS MOEs)

# EA boundary strings, as found in acs_B19013_2023/2024.parquet:
# "2,500-"   -> median- (left-censored at $2,499);   5 tracts per vintage
# "250,000+" -> median+ (right-censored at $250,001); ~483-553 tracts per vintage
# "-" marks a suppressed estimate (E = NaN), not a boundary value.
EA_BOUNDARY_MINUS = "2,500-"
EA_BOUNDARY_PLUS  = "250,000+"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Data and output root. It equals BASE_DIR unless FIA_PAIR is set; then
# data/processed, output/tables and output/logs move under the pass tree,
# and BASE_DIR still names the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 2  PROVENANCE
# #####################################################################
# No manifest, as in 01 and 02: the stage writes no artefact. The clean-tree
# guard, the staleness guard and a fixed-path log still tie the findings
# that justify 06's filter to a commit.
LOG_PATH: str = os.path.join("output", "logs", "acs_quality_check.log")



# The eight tables checked, in check order. Each block below names its table
# in its own f-string, so this list must agree with them.
CHECKED_ACS_TABLES: tuple[str, ...] = (
    "B19013", "B19001", "B25003", "B25119", "B25091", "B17001",
    "B25032", "B25118")


def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """Return the raw ACS tables this stage checks, one per table and year.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    list of core_io.StageInput
        One entry per table of CHECKED_ACS_TABLES and analysis year:
        data/raw/acs_<table>_<year>.parquet, produced by 04.
    """
    raw = os.path.join(base_dir, RAW_DATA_DIR)
    return [core_io.StageInput(
        path=os.path.join(raw, f"acs_{table}_{year}.parquet"),
        produced_by="04_acs_data_load.py")
        for year in YEARS for table in CHECKED_ACS_TABLES]

# Bin columns in ascending income order, with their B19001 dollar ranges. A
# module constant, so tests/test_b19001_definitions_agree.py reads the value
# rather than this file's text.
BIN_COLS: list[str] = [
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


def main(allow_dirty: bool = False, force: bool = False) -> None:
    """Run every ACS quality check, table by table.

    The checks run inside this function rather than at import time, so the
    provenance guards run before any work.

    Parameters
    ----------
    allow_dirty : bool, default False
        Run even though the git working tree is dirty.
    force : bool, default False
        Run even though a declared input is older than what it was derived
        from.

    Raises
    ------
    AssertionError
        If a B25032 or B25118 identity check fails.
    """
    # A check run against a superseded input reports on a sample that no
    # longer exists, so both guards run before anything is read.
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                       "05_acs_quality_check.py")
    _inputs = stage_inputs(BASE_DIR)
    core_io.validate_inputs(_inputs, BASE_DIR)
    core_io.assert_inputs_not_stale(_inputs, BASE_DIR, force,
                                    "05_acs_quality_check.py")


    print("Script started.")

    # %%
    # =============================================================
    # B19013 — MEDIAN HOUSEHOLD INCOME
    # =============================================================
    # FIAR denominator: FIAR = mean SFH premium / median_hh_income, per tract,
    # in vintage end-year dollars. Median interpolated within 101 x $2,500
    # intervals (ACS Subject Definitions, Appendix A). Open-ended boundary
    # intervals produce censored values (see CHECK 3).
    #
    # Columns: median_hh_income (B19013_001E), _moe (001M, 90% CI), _ea
    # (001EA) and _ma (001MA, kept but unused) annotations, _flag (reason
    # for suppression or censoring, set by 04 from a sentinel code or the EA
    # annotation), _moe_flag (from sentinel codes), fips11, state_abbr,
    # analysis_year.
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
        # Annotation columns must stay strings and numeric columns float64
        # after sentinel replacement; anything else means 04 went wrong.
        print("\n--- CHECK 1: DataFrame structure ---")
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
            dtype_ok = (expected_dtype == "str" and actual_dtype in {"object", "string", "str"}) \
                       or actual_dtype == expected_dtype
            status = "OK" if dtype_ok else f"UNEXPECTED dtype: {actual_dtype}"
            non_null = df[col].notna().sum()
            print(f"  {col:<40} {actual_dtype:<10} non-null: {non_null:>8,}   {status}")

        # RESULT: All columns present with the expected dtypes. The _ea, _ma,
        # _flag and _moe_flag columns share one non-null count (1,971 in 2023;
        # 2,046 in 2024): Census either suppresses the MOE with the estimate
        # or sets -333333333 when the median falls in an open-ended interval
        # (CHECK 2b).

        # ----------------------------------------------------------
        # CHECK 2: Suppression and missing values
        # ----------------------------------------------------------
        # 04 replaces sentinel codes with NaN and keeps the reason in
        # median_hh_income_flag. A tract with a NaN median has no usable
        # income estimate; Filter 1 of 06 drops it before the join in 07.
        # Small-population tracts cause this; it is not a data error.
        #
        # Sentinel -> flag mapping (from SENTINEL_MAP in 04):
        #   -666666666 -> suppressed_insufficient_obs
        #   -999999999 -> suppressed_small_geography
        #   -888888888 -> not_applicable
        #   -222222222 -> moe_insufficient_obs       (MOE column only)
        #   -333333333 -> moe_open_ended_interval    (MOE column only)
        #   -555555555 -> moe_not_applicable_controlled (MOE column only)
        nan_e   = df["median_hh_income"].isna().sum()
        nan_moe = df["median_hh_income_moe"].isna().sum()

        print("\n--- CHECK 2: Suppression and missing values ---")
        print(f"  NaN in E (excluded from FIAR): {nan_e:>8,}  ({nan_e / len(df) * 100:.2f}%)")
        print(f"  NaN in MOE:                    {nan_moe:>8,}  ({nan_moe / len(df) * 100:.2f}%)")

        print("\n  E-value flag breakdown:")
        flag_counts = df["median_hh_income_flag"].value_counts(dropna=True)
        if not flag_counts.empty:
            for reason, n in flag_counts.items():
                print(f"    {reason:<45} {n:>6,}  ({n / len(df) * 100:.2f}%)")
        else:
            print("    No flags set.")

        print("\n  MOE flag breakdown:")
        moe_flag_counts = df["median_hh_income_moe_flag"].value_counts(dropna=True)
        if not moe_flag_counts.empty:
            for reason, n in moe_flag_counts.items():
                print(f"    {reason:<45} {n:>6,}  ({n / len(df) * 100:.2f}%)")
        else:
            print("    No flags set.")

        # RESULT: Both open-ended EA codes (2,500- and 250,000+) map to one MOE
        # flag, moe_open_ended_interval (-333333333), in both vintages.

        # ----------------------------------------------------------
        # CHECK 2b: Flag consistency (assertion-style)
        # ----------------------------------------------------------
        # Every NaN estimate needs a flag, and a valid estimate may carry only
        # a boundary flag ("2,500-" / "250,000+"). A failure points to
        # handle_sentinels() in 04.
        nan_e_mask      = df["median_hh_income"].isna()
        has_flag        = df["median_hh_income_flag"].notna()
        valid_with_flag = (~nan_e_mask & has_flag).sum()
        nan_without_flag = (nan_e_mask & ~has_flag).sum()

        print("\n--- CHECK 2b: Flag consistency ---")
        print(f"  NaN in E without flag (should be 0):      {nan_without_flag:>6,}")
        print(f"  Valid E with flag (only boundary allowed): {valid_with_flag:>6,}")

        if nan_without_flag > 0:
            print(f"  ERROR: {nan_without_flag:,} suppressed tracts have no flag - "
                  f"check handle_sentinels() in 04_acs_data_load.py")

        # Confirm valid-with-flag tracts are exclusively boundary values
        boundary_flags = {EA_BOUNDARY_MINUS, EA_BOUNDARY_PLUS}
        non_boundary = df[~nan_e_mask & has_flag
                          & ~df["median_hh_income_flag"].isin(boundary_flags)]
        if not non_boundary.empty:
            print(f"  ERROR: {len(non_boundary):,} valid E values carry non-boundary flags:")
            print(non_boundary[["fips11","state_abbr","median_hh_income",
                                 "median_hh_income_flag"]].to_string(index=False))

        # E and MOE NaN asymmetry
        e_nan_moe_valid = (nan_e_mask & df["median_hh_income_moe"].notna()).sum()
        e_valid_moe_nan = (~nan_e_mask & df["median_hh_income_moe"].isna()).sum()
        print(f"\n  E NaN but MOE valid (should be 0):        {e_nan_moe_valid:>6,}")
        print(f"  E valid but MOE NaN (boundary tracts):    {e_valid_moe_nan:>6,}")
        print("  NOTE: E-valid/MOE-NaN tracts are the boundary-value tracts from CHECK 3.")
        print("        They are excluded from the CV calculation in CHECK 6.")

        # RESULT: Whenever E is NaN, MOE is NaN too. The only "E valid but MOE
        # NaN" tracts are the boundary tracts of CHECK 3 (488 in 2023 / 558 in
        # 2024, sentinel -333333333).

        # ----------------------------------------------------------
        # CHECK 3: Open-ended boundary values (median- / median+)
        # ----------------------------------------------------------
        # When the interpolated median falls in the lowest (<$2,500) or
        # highest (>=$250,000) interval, Census reports a boundary value:
        #   median-  EA = "2,500-"   E = $2,499    (left-censored)
        #   median+  EA = "250,000+" E = $250,001  (right-censored)
        # These estimates are valid numbers, not suppressed, but $2,499
        # inflates FIAR in lower-income tracts and $250,001 deflates it in
        # higher-income tracts. The EA annotation flags both.
        if "median_hh_income_ea" not in df.columns:
            print("\n--- CHECK 3: Skipped - EA column absent. Re-run 04_acs_data_load.py. ---")
        else:
            n_minus = (df["median_hh_income_ea"] == EA_BOUNDARY_MINUS).sum()
            n_plus  = (df["median_hh_income_ea"] == EA_BOUNDARY_PLUS).sum()

            print("\n--- CHECK 3: Open-ended boundary values ---")
            print(f"  median- (EA = '{EA_BOUNDARY_MINUS}', E = $2,499):    {n_minus:>6,}  "
                  f"({n_minus / len(df) * 100:.3f}%)")
            print(f"  median+ (EA = '{EA_BOUNDARY_PLUS}', E = $250,001): {n_plus:>6,}  "
                  f"({n_plus / len(df) * 100:.3f}%)")

            if n_minus > 0:
                states = df[df["median_hh_income_ea"] == EA_BOUNDARY_MINUS]["state_abbr"] \
                           .value_counts().head(5)
                print("  Top states (median-):")
                for st, n in states.items():
                    print(f"    {st}: {n:,}")

            if n_plus > 0:
                states = df[df["median_hh_income_ea"] == EA_BOUNDARY_PLUS]["state_abbr"] \
                           .value_counts().head(5)
                print("  Top states (median+):")
                for st, n in states.items():
                    print(f"    {st}: {n:,}")

        # RESULT: median- tracts (5 per vintage) cluster in no state. median+
        # tracts cluster in CA, and their count grows from 2023 to 2024.

        # ----------------------------------------------------------
        # CHECK 3b: median- tracts, listed one by one
        # ----------------------------------------------------------
        # The list is for a manual cross-check on data.census.gov. Use the
        # "Table" view: the "Map" view did not show these tracts as median-,
        # probably because it applies its own undocumented filtering.
        if "median_hh_income_ea" in df.columns:
            minus = df[df["median_hh_income_ea"] == EA_BOUNDARY_MINUS][
                ["fips11", "state_abbr", "median_hh_income", "median_hh_income_ea",
                 "median_hh_income_moe", "median_hh_income_flag"]
            ].sort_values("state_abbr")
            print(f"\n--- CHECK 3b: median- tracts | Analysis Year {year} ---")
            print(minus.to_string(index=False))

        # RESULT: The median- tracts, confirmed in the data.census.gov "Table"
        # view (E = $2,499, EA = "2,500-"):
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
        # A negative median means an unhandled sentinel or an error in 04.
        neg_count = (df["median_hh_income"] < 0).sum()

        print("\n--- CHECK 4: Negative values ---")
        print(f"  Negative values (should be 0): {neg_count:>6,}")
        if neg_count > 0:
            print("  ERROR — affected tracts:")
            print(df[df["median_hh_income"] < 0][
                ["fips11", "state_abbr", "median_hh_income", "median_hh_income_flag"]
            ].to_string(index=False))

        # RESULT: No negative values in either vintage.

        # ----------------------------------------------------------
        # CHECK 5: Empirical distribution
        # ----------------------------------------------------------
        # No external plausibility bounds exist for a tract median, so the
        # range is documented (P1 and P99 for the tails) and nothing is
        # filtered.
        valid = df["median_hh_income"].dropna()

        print("\n--- CHECK 5: Empirical distribution ---")
        print(f"  Valid observations:        {len(valid):>10,}")
        print(f"  Minimum:                   {valid.min():>10,.0f} USD")
        print(f"  P1:                        {valid.quantile(0.01):>10,.0f} USD")
        print(f"  P50 (median):              {valid.quantile(0.50):>10,.0f} USD")
        print(f"  P99:                       {valid.quantile(0.99):>10,.0f} USD")
        print(f"  Maximum:                   {valid.max():>10,.0f} USD")

        if valid.min() == 2499:
            print("  NOTE: Minimum = $2,499 - equals median- boundary value.")
        if valid.max() == 250001:
            print("  NOTE: Maximum = $250,001 - equals median+ boundary value.")

        # RESULT: Minimum and maximum equal the boundary codes ($2,499 /
        # $250,001). The tract-level P50 is $75,313 (2023) and $77,449
        # (2024); it differs from the Census national median because it is
        # an unweighted median across tracts.

        # ----------------------------------------------------------
        # CHECK 6: CV distribution (statistical reliability, diagnostic only)
        # ----------------------------------------------------------
        # CV = SE / estimate = (MOE / 1.645) / estimate x 100, flagged above
        # CV_THRESHOLD. Diagnostic only: the FIAR analysis keeps every tract
        # whatever its CV. The CV is undefined, and the tract left out here,
        # when E or MOE is NaN, the MOE is flagged (this includes the 488/558
        # boundary tracts) or E = 0.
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

        print("\n--- CHECK 6: CV distribution ---")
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
        print("\n  Top 10 states by share of high-CV tracts:")
        print(state_cv.to_string())

        # RESULT: No tract exceeds the Census 1-year threshold of CV > 61%.
        # The share above 30% is stable: 4.97% (2023, n=4,100) and 4.95%
        # (2024, n=4,075), highest in LA, MS, NM, NY, GA, AL and DC in both
        # vintages.

        # ----------------------------------------------------------
        # CHECK 6b: MOE distribution (5% CV bins, 0-61%)
        # ----------------------------------------------------------
        # Shows where the 30% threshold sits in the CV distribution. Reuses
        # df_cv from CHECK 6.
        n_excluded = len(df) - len(df_cv)

        print("\n--- CHECK 6b: MOE distribution (CV bins, 0-61%) ---")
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
        # The _flag columns should carry everything the annotations carry:
        #   EA "2,500-"   -> flag "2,500-"   (boundary, valid E)
        #   EA "250,000+" -> flag "250,000+" (boundary, valid E)
        #   EA "-"        -> flag suppressed_insufficient_obs (E = NaN)
        #   MA "**"       -> moe_flag moe_insufficient_obs
        #   MA "***"      -> moe_flag moe_open_ended_interval
        # The orphan test guards that mapping; if it fails, the annotation
        # columns must not be dropped.
        print("\n--- CHECK 7: EA/MA annotation redundancy ---")

        if "median_hh_income_ea" in df.columns:
            # EA = "-" is a non-null string, so EA and flag should be non-null
            # on exactly the same tracts.
            ea_notnull   = df["median_hh_income_ea"].notna()
            flag_notnull = df["median_hh_income_flag"].notna()
            ea_orphan    = (ea_notnull & ~flag_notnull).sum()
            flag_orphan  = (flag_notnull & ~ea_notnull).sum()
            sync_ea      = (ea_notnull == flag_notnull).all()
            print(f"  EA non-null, flag null (EA orphans):   {ea_orphan:>6,}  (should be 0)")
            print(f"  flag non-null, EA null (flag orphans): {flag_orphan:>6,}  (should be 0)")
            print(f"  EA <-> flag perfectly synchronous:     {sync_ea}")
        else:
            print("  EA column absent — skipping EA redundancy check.")

        if "median_hh_income_ma" in df.columns:
            ma_notnull   = df["median_hh_income_ma"].notna()
            moef_notnull = df["median_hh_income_moe_flag"].notna()
            ma_orphan    = (ma_notnull & ~moef_notnull).sum()
            sync         = (ma_notnull == moef_notnull).all()
            print(f"  MA non-null, moe_flag null (MA orphans): {ma_orphan:>5,}  (should be 0)")
            print(f"  MA <-> moe_flag perfectly synchronous:   {sync}")
            if not sync or ma_orphan > 0:
                print("  WARNING: MA and moe_flag are out of sync — "
                      "do not treat MA as redundant.")
        else:
            print("  MA column absent — skipping MA redundancy check.")

        # RESULT: 0 orphans in both vintages. EA and MA are redundant with the
        # _flag columns; MA stays in the parquet file but nothing reads it.

    print("\nB19013 checks finished.")

    # %%
    # =============================================================
    # B19001 — HOUSEHOLD INCOME DISTRIBUTION (16 BINS)
    # =============================================================
    # Input for HBS(tau*): the mean SFH premium divided by the midpoint of
    # each of the 16 bins (core_stats.B19001_MIDPOINTS) gives 16 ratios per
    # tract, weighted by the bin household counts checked here. B19001 has
    # no annotation columns, so the boundary and annotation checks of
    # B19013 do not apply; bin additivity (CHECK 3) takes their place.
    #
    # Columns: hh_total (B19001_001E) and hh_total_moe (001M, 90% CI), the
    # 16 bins of BIN_COLS (002E-017E), a _flag column for each of these 18
    # (set by handle_sentinels() in 04), fips11, state_abbr, analysis_year.
    # 04 requests no per-bin MOE, so CHECK 7 assesses hh_total only.
    # =============================================================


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
        # Each numeric column must be float64 with a string _flag column
        # beside it; anything else means 04 went wrong.
        print("\n--- CHECK 1: DataFrame structure ---")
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
            dtype_ok = (expected_dtype == "str" and actual_dtype in {"object", "string", "str"})
            status = "OK" if dtype_ok else f"UNEXPECTED dtype: {actual_dtype}"
            print(f"  {col:<22} {actual_dtype:<10}   {status}")

        # RESULT: All 18 numeric columns and their 18 _flag columns are present
        # with the expected dtypes, and every numeric column is fully non-null
        # (84,400 tracts in 2023; 84,401 in 2024).

        # ----------------------------------------------------------
        # CHECK 2: Suppression and missing values
        # ----------------------------------------------------------
        # A suppressed value would appear as NaN with a sentinel flag.
        print("\n--- CHECK 2: Suppression and missing values ---")
        any_flags = False
        for col in ["hh_total", "hh_total_moe"] + BIN_COLS:
            flag_counts = df[f"{col}_flag"].value_counts(dropna=True)
            nan_count = df[col].isna().sum()
            if not flag_counts.empty or nan_count > 0:
                any_flags = True
                print(f"  {col:<14} NaN: {nan_count:>6,}   flags: {dict(flag_counts)}")

        if not any_flags:
            print("  No suppression flags and no NaN values in hh_total, hh_total_moe, "
                  "or any of the 16 bins.")

        # RESULT: 0 flags and 0 NaN in both vintages. Unlike a median, a count
        # (possibly 0) exists for every tract, so nothing is suppressed.

        # ----------------------------------------------------------
        # CHECK 3: Bin additivity (structural integrity)
        # ----------------------------------------------------------
        # B19001_002E to 017E sum to B19001_001E by construction. The
        # HBS(tau*) calculation in 10_SQ2_threshold.py relies on this when it
        # uses the bin counts as weights.
        bin_sum = df[BIN_COLS].sum(axis=1)
        diff = bin_sum - df["hh_total"]
        n_mismatch = (diff != 0).sum()

        print("\n--- CHECK 3: Bin additivity (sum of 16 bins == hh_total) ---")
        print(f"  Tracts checked:                 {len(df):>10,}")
        print(f"  Mismatches (should be 0):       {n_mismatch:>10,}")
        print(f"  Max absolute difference:        {diff.abs().max():>10.0f}")

        if n_mismatch > 0:
            print("  ERROR — affected tracts:")
            mism = df.loc[diff != 0, ["fips11", "state_abbr", "hh_total"]].copy()
            mism["bin_sum"] = bin_sum[diff != 0]
            mism["diff"] = diff[diff != 0]
            print(mism.to_string(index=False))

        # RESULT: 0 mismatches in both vintages (84,400 / 84,401 tracts), so
        # 10_SQ2_threshold.py can use the bin counts as additive weights.

        # ----------------------------------------------------------
        # CHECK 4: Negative values
        # ----------------------------------------------------------
        print("\n--- CHECK 4: Negative values ---")
        neg_total = 0
        for col in ["hh_total", "hh_total_moe"] + BIN_COLS:
            neg_count = (df[col] < 0).sum()
            if neg_count > 0:
                neg_total += neg_count
                print(f"  ERROR: {col} has {neg_count:,} negative values")
        if neg_total == 0:
            print("  Negative values across hh_total, hh_total_moe and all 16 bins: 0")

        # RESULT: No negative values in either vintage.

        # ----------------------------------------------------------
        # CHECK 5: Zero-population tracts
        # ----------------------------------------------------------
        # A tract with hh_total == 0 (e.g. industrial, airport or park
        # tracts) has 0/0 bin shares and must stay out of HBS(tau*) in
        # 10_SQ2_threshold.py, as NaN tracts do for B19013.
        zero_mask = df["hh_total"] == 0
        n_zero = zero_mask.sum()
        bins_also_zero = (df.loc[zero_mask, BIN_COLS].sum(axis=1) == 0).all()

        print("\n--- CHECK 5: Zero-population tracts (hh_total == 0) ---")
        print(f"  Tracts with hh_total == 0:      {n_zero:>10,}  ({n_zero / len(df) * 100:.2f}%)")
        print(f"  All 16 bins also 0 (consistent): {bins_also_zero}")

        states = df.loc[zero_mask, "state_abbr"].value_counts().head(5)
        if n_zero > 0:
            print("  Top states (zero-population tracts):")
            for st, n in states.items():
                print(f"    {st}: {n:,}")

        # RESULT: 1,036 (2023) / 1,042 (2024) tracts, ~1.2%, all bins 0, most
        # in NY, MI, FL, CA and TX.

        # ----------------------------------------------------------
        # CHECK 5b: Zero-population tracts (example per top state)
        # ----------------------------------------------------------
        # The lowest fips11 per top state, for a manual cross-check on
        # data.census.gov as in B19013 CHECK 3b.
        if n_zero > 0:
            print(f"\n--- CHECK 5b: Zero-population tracts | example per state | Analysis Year "
                  f"{year} ---")
            zero_df: pd.DataFrame = df.loc[zero_mask, ["fips11", "state_abbr"]]
            for st in states.index:
                state_tracts = cast(pd.DataFrame, zero_df[zero_df["state_abbr"] == st])
                example = state_tracts.sort_values("fips11").iloc[0]
                print(f"    {st}: fips11 = {example['fips11']}")

        # RESULT: The same five tracts appear in both vintages:
        #   36003940200  NY Allegany County -> Tract 9402.00
        #   26001990000  MI Alcona County -> Tract 9900.00
        #   12005990000  FL Bay County -> Tract 9900.00
        #   06001444303  CA Alameda County -> Tract 4443.03
        #   48001950402  TX Anderson County -> Tract 9504.02

        # ----------------------------------------------------------
        # CHECK 5c: Cross-check against B19013 suppressed tracts
        # ----------------------------------------------------------
        # Zero-population tracts and suppressed B19013 medians share a cause,
        # too few sampled households. If the sets nest, one filter serves
        # both variables.
        print("\n--- CHECK 5c: hh_total == 0 vs. B19013 suppressed tracts ---")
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
                print("\n  Example fips11 only in hh_total == 0 (max 5):")
                for f in sorted(zero_only)[:5]:
                    print(f"    {f}")

            if suppressed_only:
                print("\n  Example fips11 only in B19013-suppressed (max 5):")
                for f in sorted(suppressed_only)[:5]:
                    print(f"    {f}")

        # RESULT: The hh_total == 0 tracts are a strict subset of the B19013
        # suppressed tracts (1,036/1,036 in 2023; 1,042/1,042 in 2024). B19013
        # also suppresses 447 / 446 tracts with hh_total > 0, where the sample
        # was too small for a median. Filter 1 of 06 therefore removes every
        # zero-population tract; no separate hh_total == 0 filter is needed.

        # ----------------------------------------------------------
        # CHECK 6: Empirical distribution (households per tract)
        # ----------------------------------------------------------
        # Documented, not filtered, as in B19013 CHECK 5.
        valid = df["hh_total"]

        print("\n--- CHECK 6: Empirical distribution (hh_total) ---")
        print(f"  Tracts:                     {len(valid):>10,}")
        print(f"  Minimum:                    {valid.min():>10,.0f} households")
        print(f"  P1:                         {valid.quantile(0.01):>10,.0f} households")
        print(f"  P50 (median):               {valid.quantile(0.50):>10,.0f} households")
        print(f"  P99:                        {valid.quantile(0.99):>10,.0f} households")
        print(f"  Maximum:                    {valid.max():>10,.0f} households")

        # RESULT: hh_total runs from 0 (CHECK 5) to roughly 10,500 (2023) /
        # 12,800 (2024) households per tract, with a median around
        # 1,450-1,460, a plausible range for U.S. census tracts (typical
        # target: ~1,500-3,000 households per tract).

        # ----------------------------------------------------------
        # CHECK 7: CV > 30% (statistical reliability of hh_total)
        # ----------------------------------------------------------
        # CV as in B19013 CHECK 6, for hh_total only (no per-bin MOEs), so
        # the reliability of the 16 bin counts that feed HBS(tau*) stays
        # unassessed. Tracts with hh_total == 0 have no CV.
        cv_mask = df["hh_total"] > 0
        df_cv = df[cv_mask].copy()
        df_cv["cv"] = (df_cv["hh_total_moe"].abs() / Z_90CI) / df_cv["hh_total"] * 100

        n_above = (df_cv["cv"] > CV_THRESHOLD).sum()

        print("\n--- CHECK 7: CV distribution (hh_total) ---")
        print(f"  Tracts with computable CV: {len(df_cv):>10,}")
        print(f"  Median CV:                 {df_cv['cv'].median():>10.1f}%")
        print(f"  P90 CV:                    {df_cv['cv'].quantile(0.90):>10.1f}%")
        print(f"  P95 CV:                    {df_cv['cv'].quantile(0.95):>10.1f}%")
        print(f"  CV > {CV_THRESHOLD}%:               {n_above:>10,}  "
              f"({n_above / len(df_cv) * 100:.2f}%)")

        # RESULT: Median CV ~7.7% in both vintages; only 0.39% (2023) / 0.37%
        # (2024) of tracts exceed 30%. hh_total is a robust denominator for
        # the bin shares.

        # ----------------------------------------------------------
        # CHECK 8: National income-bin distribution
        # ----------------------------------------------------------
        # The national share of each bin shows the shape HBS(tau*) weights
        # against and can be compared with the published national
        # distribution.
        national = df[BIN_COLS].sum()
        national_pct = national / national.sum() * 100

        print("\n--- CHECK 8: National income-bin distribution ---")
        print(f"  {'Bin':<14} {'Households':>14}  {'% of total':>10}")
        for col in BIN_COLS:
            print(f"  {col:<14} {national[col]:>14,.0f}  {national_pct[col]:>9.2f}%")

        # RESULT: Right-skewed with a second mass at the top: the largest bins
        # are $75k-$100k (~12.7%/12.6%) and $200k+ (~12.6%/13.4%); <$10k
        # holds ~4.9%/5.0%. The $200k+ share grows from 2023 to 2024,
        # consistent with nominal income growth.

    print("\nB19001 checks finished.")

    # %%
    # =============================================================
    # B25003 — TENURE (OWNER- VS. RENTER-OCCUPIED HOUSING UNITS)
    # =============================================================
    # Homeownership ratio per tract: owner_occupied / tenure_total. B25003
    # carries no mortgage status; the "free and clear" share comes from
    # B25091 below.
    #
    # Columns: tenure_total (B25003_001E, occupied units), owner_occupied
    # (002E), renter_occupied (003E), a _flag column for each (set by
    # handle_sentinels() in 04), fips11, state_abbr, analysis_year. 04
    # requests no MOE for B25003, so no CV check is possible.
    # =============================================================

    for year in YEARS:

        filepath = os.path.join(RAW_DIR, f"acs_B25003_{year}.parquet")
        df = pd.read_parquet(filepath)

        print(f"\n{'='*60}")
        print(f"B25003 - Tenure (owner vs. renter) | Analysis Year {year}")
        print(f"{'='*60}")
        print(f"Total tracts loaded:       {len(df):>10,}")

        # ----------------------------------------------------------
        # CHECK 1: DataFrame structure
        # ----------------------------------------------------------
        # As in B19001 CHECK 1.
        print("\n--- CHECK 1: DataFrame structure ---")
        TENURE_COLS = ["tenure_total", "owner_occupied", "renter_occupied"]

        for col in TENURE_COLS:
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

        for col in ["fips11", "state_abbr"]:
            if col not in df.columns:
                print(f"  MISSING: {col}")
                continue
            actual_dtype = str(df[col].dtype)
            dtype_ok = actual_dtype in {"object", "string", "str"}
            status = "OK" if dtype_ok else f"UNEXPECTED dtype: {actual_dtype}"
            print(f"  {col:<22} {actual_dtype:<10}   {status}")

        # ----------------------------------------------------------
        # CHECK 2: Suppression and missing values
        # ----------------------------------------------------------
        print("\n--- CHECK 2: Suppression and missing values ---")
        any_flags = False
        for col in TENURE_COLS:
            flag_counts = df[f"{col}_flag"].value_counts(dropna=True)
            nan_count = df[col].isna().sum()
            if not flag_counts.empty or nan_count > 0:
                any_flags = True
                print(f"  {col:<16} NaN: {nan_count:>6,}   flags: {dict(flag_counts)}")

        if not any_flags:
            print("  No suppression flags and no NaN values in tenure_total, "
                  "owner_occupied, or renter_occupied.")

        # RESULT: 0 flags and 0 NaN in both vintages, as for B19001.

        # ----------------------------------------------------------
        # CHECK 3: Additivity (structural integrity)
        # ----------------------------------------------------------
        # B25003_002E + B25003_003E = B25003_001E by construction; the
        # homeownership ratio relies on it.
        occ_sum = df["owner_occupied"] + df["renter_occupied"]
        diff = occ_sum - df["tenure_total"]
        n_mismatch = (diff != 0).sum()

        print("\n--- CHECK 3: Additivity (owner + renter == tenure_total) ---")
        print(f"  Tracts checked:                 {len(df):>10,}")
        print(f"  Mismatches (should be 0):       {n_mismatch:>10,}")
        print(f"  Max absolute difference:        {diff.abs().max():>10.0f}")

        if n_mismatch > 0:
            print("  ERROR — affected tracts:")
            mism = df.loc[diff != 0, ["fips11", "state_abbr", "tenure_total",
                                       "owner_occupied", "renter_occupied"]].copy()
            mism["diff"] = diff[diff != 0]
            print(mism.to_string(index=False))

        # RESULT: 0 mismatches in both vintages (84,400 / 84,401 tracts).

        # ----------------------------------------------------------
        # CHECK 4: Negative values
        # ----------------------------------------------------------
        print("\n--- CHECK 4: Negative values ---")
        neg_total = 0
        for col in TENURE_COLS:
            neg_count = (df[col] < 0).sum()
            if neg_count > 0:
                neg_total += neg_count
                print(f"  ERROR: {col} has {neg_count:,} negative values")
        if neg_total == 0:
            print("  Negative values across tenure_total, owner_occupied and "
                  "renter_occupied: 0")

        # RESULT: No negative values in either vintage.

        # ----------------------------------------------------------
        # CHECK 5: Zero-occupancy tracts
        # ----------------------------------------------------------
        # A tract with tenure_total == 0 has an undefined homeownership ratio
        # (0/0) and must stay out of any use of it.
        zero_mask = df["tenure_total"] == 0
        n_zero = zero_mask.sum()
        components_also_zero = (
            (df.loc[zero_mask, "owner_occupied"] == 0) &
            (df.loc[zero_mask, "renter_occupied"] == 0)
        ).all()

        print("\n--- CHECK 5: Zero-occupancy tracts (tenure_total == 0) ---")
        print(f"  Tracts with tenure_total == 0:   {n_zero:>10,}  ({n_zero / len(df) * 100:.2f}%)")
        print(f"  owner + renter also 0 (consistent): {components_also_zero}")

        if n_zero > 0:
            states = df.loc[zero_mask, "state_abbr"].value_counts().head(5)
            print("  Top states (zero-occupancy tracts):")
            for st, n in states.items():
                print(f"    {st}: {n:,}")

        # RESULT: 1,036 (2023) / 1,042 (2024) tracts, ~1.2%, the same count and
        # states as the B19001 zero-population tracts; owner and renter
        # counts are 0 in all of them.

        # ----------------------------------------------------------
        # CHECK 5a: Cross-check against B19013 suppressed tracts
        # ----------------------------------------------------------
        # As B19001 CHECK 5c: does Filter 1 of 06 already remove every
        # zero-occupancy tract?
        print("\n--- CHECK 5a: tenure_total == 0 vs. B19013 suppressed tracts ---")
        b19013_path = os.path.join(RAW_DIR, f"acs_B19013_{year}.parquet")
        if not os.path.exists(b19013_path):
            print(f"  SKIPPED - {os.path.basename(b19013_path)} not found.")
        else:
            df_b19013 = pd.read_parquet(b19013_path, columns=["fips11", "median_hh_income"])

            zero_tenure_fips = set(df.loc[zero_mask, "fips11"])
            suppressed_fips  = set(df_b19013.loc[df_b19013["median_hh_income"].isna(), "fips11"])

            both_only       = zero_tenure_fips & suppressed_fips
            zero_only       = zero_tenure_fips - suppressed_fips
            suppressed_only = suppressed_fips - zero_tenure_fips

            print(f"  B25003 tenure_total == 0 tracts:    {len(zero_tenure_fips):>6,}")
            print(f"  B19013 suppressed (E = NaN) tracts: {len(suppressed_fips):>6,}")
            print(f"  In both sets:                       {len(both_only):>6,}")
            print(f"  Only tenure_total == 0 (B25003):    {len(zero_only):>6,}")
            print(f"  Only suppressed (B19013):           {len(suppressed_only):>6,}")
            print(f"  tenure_total == 0 is subset of suppressed: {zero_only == set()}")

            if zero_only:
                print("\n  Example fips11 only in tenure_total == 0 (max 5):")
                for f in sorted(zero_only)[:5]:
                    print(f"    {f}")

        # ----------------------------------------------------------
        # CHECK 6: Empirical distribution of the homeownership ratio
        # ----------------------------------------------------------
        # Share of occupied units that are owner-occupied, on tracts with
        # tenure_total > 0; documented, not filtered.
        df_ratio = df.loc[~zero_mask].copy()
        df_ratio["owner_ratio"] = df_ratio["owner_occupied"] / df_ratio["tenure_total"]
        ratio = df_ratio["owner_ratio"]

        print("\n--- CHECK 6: Empirical distribution (owner_occupied / tenure_total) ---")
        print(f"  Tracts with defined ratio:  {len(ratio):>10,}")
        print(f"  Minimum:                    {ratio.min():>10.3f}")
        print(f"  P1:                         {ratio.quantile(0.01):>10.3f}")
        print(f"  P50 (median):               {ratio.quantile(0.50):>10.3f}")
        print(f"  P99:                        {ratio.quantile(0.99):>10.3f}")
        print(f"  Maximum:                    {ratio.max():>10.3f}")

        out_of_bounds = ((ratio < 0) | (ratio > 1)).sum()
        print(f"  Ratios outside [0, 1] (should be 0): {out_of_bounds:>6,}")

        # RESULT: 83,364 (2023) / 83,359 (2024) tracts have a defined ratio. It
        # spans [0, 1], with a tract-level median around 0.71; the national
        # homeownership rate is roughly two-thirds, and an unweighted tract
        # median tends to sit slightly above the weighted national figure.

    print("\nB25003 checks finished.")

    # %%
    # =============================================================
    # B25119 — MEDIAN HOUSEHOLD INCOME BY TENURE
    # =============================================================
    # Loaded and checked only: B19013's median_hh_income stays the FIAR
    # denominator and the sole basis of the analysis sample (Filter 1 of 06).
    # The checks report what they measure and decide nothing.
    #
    # The API universe is "Occupied housing units"
    # (api.census.gov/data/{2023,2024}/acs/acs5/groups/B25119.json). ACS
    # defines a household as the occupants of one occupied unit, so
    # B25119_001 and B19013_001 describe the same universe (CHECK 8).
    #
    # Columns: three estimates, median_hh_income_tenure_total (B25119_001E),
    # _owner (002E) and _renter (003E), each with _moe, _ea, _ma, _flag and
    # _moe_flag columns as in B19013; fips11, state_abbr, analysis_year.
    #
    # There is no additivity check, because medians do not add: the median of
    # a union of two groups is no fixed function of the two group medians.
    # CHECKs 1-7 repeat the B19013 battery per estimate; CHECKs 8-12 are
    # specific to this table.
    # =============================================================

    # The three estimates, in table order. Every generic check loops over these.
    B25119_ESTIMATES = [
        "median_hh_income_tenure_total",
        "median_hh_income_owner",
        "median_hh_income_renter",
    ]

    # CHECKs 3b/6b/9/10/12 single out the owner median: owner-occupied
    # households pay NFIP premiums on a single-family home.
    B25119_OWNER = "median_hh_income_owner"

    # Flag labels that come from a sentinel code (the values of SENTINEL_MAP
    # in 04). Any other flag came from an EA annotation, so CHECK 2b can tell
    # a censored estimate from a suppressed one without hardcoding the
    # boundary strings, which CHECK 3 measures.
    SENTINEL_FLAG_LABELS = {
        "suppressed_insufficient_obs",
        "suppressed_small_geography",
        "not_applicable",
        "moe_insufficient_obs",
        "moe_open_ended_interval",
        "moe_not_applicable_controlled",
    }

    for year in YEARS:

        filepath = os.path.join(RAW_DIR, f"acs_B25119_{year}.parquet")
        df = pd.read_parquet(filepath)

        print(f"\n{'='*60}")
        print(f"B25119 - Median Household Income by Tenure | Analysis Year {year}")
        print(f"{'='*60}")
        print(f"Total tracts loaded:       {len(df):>10,}")

        # ----------------------------------------------------------
        # CHECK 1: DataFrame structure
        # ----------------------------------------------------------
        # As B19013 CHECK 1, for the six columns of each estimate.
        print("\n--- CHECK 1: DataFrame structure ---")
        for est in B25119_ESTIMATES:
            expected = {
                est:                 "float64",
                f"{est}_moe":        "float64",
                f"{est}_ea":         "str",
                f"{est}_ma":         "str",
                f"{est}_flag":       "str",
                f"{est}_moe_flag":   "str",
            }
            for col, expected_dtype in expected.items():
                if col not in df.columns:
                    print(f"  MISSING: {col}")
                    continue
                actual_dtype = str(df[col].dtype)
                dtype_ok = (expected_dtype == "str"
                            and actual_dtype in {"object", "string", "str"}) \
                           or actual_dtype == expected_dtype
                status = "OK" if dtype_ok else f"UNEXPECTED dtype: {actual_dtype}"
                non_null = df[col].notna().sum()
                print(f"  {col:<40} {actual_dtype:<10} non-null: {non_null:>8,}   {status}")

        for col in ["fips11", "state_abbr"]:
            if col not in df.columns:
                print(f"  MISSING: {col}")
                continue
            actual_dtype = str(df[col].dtype)
            dtype_ok = actual_dtype in {"object", "string", "str"}
            status = "OK" if dtype_ok else f"UNEXPECTED dtype: {actual_dtype}"
            print(f"  {col:<40} {actual_dtype:<10}   {status}")

        # RESULT: All 18 columns present with the expected dtypes. Non-null
        # estimates fall as the universe narrows, 2023 / 2024 of 84,400 /
        # 84,401 tracts: tenure_total 82,917 / 82,913, owner 80,443 / 80,380,
        # renter 72,249 / 71,951. Within each estimate the _ea, _ma, _flag and
        # _moe_flag columns share one non-null count (tenure_total 1,971 /
        # 2,046, equal to B19013; owner 5,201 / 5,472; renter 12,516 /
        # 12,827).

        # ----------------------------------------------------------
        # CHECK 2: Suppression and missing values, by sentinel category
        # ----------------------------------------------------------
        # As B19013 CHECK 2, per estimate (same sentinel mapping). The owner
        # and renter medians describe a subpopulation of the households, so
        # they can be suppressed more often.
        print("\n--- CHECK 2: Suppression and missing values ---")
        for est in B25119_ESTIMATES:
            nan_e   = df[est].isna().sum()
            nan_moe = df[f"{est}_moe"].isna().sum()
            print(f"\n  {est}:")
            print(f"    NaN in E:   {nan_e:>8,}  ({nan_e / len(df) * 100:.2f}%)")
            print(f"    NaN in MOE: {nan_moe:>8,}  ({nan_moe / len(df) * 100:.2f}%)")

            print("    E-value flag breakdown:")
            flag_counts = df[f"{est}_flag"].value_counts(dropna=True)
            if not flag_counts.empty:
                for reason, n in flag_counts.items():
                    print(f"      {reason:<45} {n:>6,}  ({n / len(df) * 100:.2f}%)")
            else:
                print("      No flags set.")

            print("    MOE flag breakdown:")
            moe_flag_counts = df[f"{est}_moe_flag"].value_counts(dropna=True)
            if not moe_flag_counts.empty:
                for reason, n in moe_flag_counts.items():
                    print(f"      {reason:<45} {n:>6,}  ({n / len(df) * 100:.2f}%)")
            else:
                print("      No flags set.")

        # RESULT: The only E-side sentinel in either vintage is
        # suppressed_insufficient_obs (-666666666). On the MOE side only
        # moe_insufficient_obs (1:1 with the suppressed estimates) and
        # moe_open_ended_interval (1:1 with the boundary values of CHECK 3)
        # occur, as for B19013. Suppression rises as the universe narrows:
        # 1.76% / 1.76% tenure_total, 4.69% / 4.76% owner, 14.40% / 14.75%
        # renter.

        # ----------------------------------------------------------
        # CHECK 2b: Flag consistency (assertion-style)
        # ----------------------------------------------------------
        # As B19013 CHECK 2b, per estimate: (a) every NaN estimate has a flag;
        # (b) a valid estimate carries no sentinel-derived flag (tested
        # against SENTINEL_FLAG_LABELS, so B19013's boundary strings are not
        # assumed); (c) no NaN estimate has a valid MOE; (d) a valid estimate
        # with a NaN MOE is a boundary case of CHECK 3. A failure points to
        # handle_sentinels() in 04.
        print("\n--- CHECK 2b: Flag consistency ---")
        for est in B25119_ESTIMATES:
            nan_e_mask       = df[est].isna()
            has_flag         = df[f"{est}_flag"].notna()
            valid_with_flag  = (~nan_e_mask & has_flag).sum()
            nan_without_flag = (nan_e_mask & ~has_flag).sum()

            print(f"\n  {est}:")
            print(f"    NaN in E without flag (should be 0):        {nan_without_flag:>6,}")
            print(f"    Valid E with flag (annotation-derived only): {valid_with_flag:>6,}")

            if nan_without_flag > 0:
                print(f"    ERROR: {nan_without_flag:,} suppressed tracts have no flag - "
                      f"check handle_sentinels() in 04_acs_data_load.py")

            bad = df[~nan_e_mask & has_flag
                     & df[f"{est}_flag"].isin(SENTINEL_FLAG_LABELS)]
            if not bad.empty:
                print(f"    ERROR: {len(bad):,} valid E values carry a SENTINEL-derived flag:")
                print(bad[["fips11", "state_abbr", est, f"{est}_flag"]].to_string(index=False))
            else:
                print("    Valid E values carrying a sentinel-derived flag "
                      "(should be 0):        0")

            e_nan_moe_valid = (nan_e_mask & df[f"{est}_moe"].notna()).sum()
            e_valid_moe_nan = (~nan_e_mask & df[f"{est}_moe"].isna()).sum()
            print(f"    E NaN but MOE valid (should be 0):          {e_nan_moe_valid:>6,}")
            print(f"    E valid but MOE NaN (boundary tracts):      {e_valid_moe_nan:>6,}")

        print("\n  NOTE: E-valid/MOE-NaN tracts are the boundary-value tracts from "
              "CHECK 3.\n        They are excluded from the CV calculation in CHECK 6.")

        # RESULT: All four tests pass for every estimate in both vintages. The
        # "valid E with flag" counts (tenure_total / owner / renter: 488 /
        # 1,244 / 365 in 2023, 558 / 1,451 / 377 in 2024) equal the
        # E-valid/MOE-NaN counts and the boundary counts of CHECK 3: every
        # flagged valid estimate is a boundary value, none a mislabelled
        # suppression.

        # ----------------------------------------------------------
        # CHECK 3: Open-ended boundary values (via the EA annotation)
        # ----------------------------------------------------------
        # A boundary value is a valid estimate with an EA annotation; it
        # compresses the tails of the income distribution. Each median is
        # interpolated, and can be top- or bottom-coded, on its own, so the
        # check runs per estimate. It prints whichever annotation strings
        # occur with their counts and estimate ranges, so whether B25119
        # shares B19013's strings is measured, not assumed.
        print("\n--- CHECK 3: Open-ended boundary values ---")
        for est in B25119_ESTIMATES:
            ea_col = f"{est}_ea"
            boundary = df[df[est].notna() & df[ea_col].notna()]
            print(f"\n  {est}: {len(boundary):,} boundary tracts "
                  f"({len(boundary) / len(df) * 100:.3f}% of all tracts)")
            if boundary.empty:
                print("    No valid estimate carries an EA annotation.")
                continue
            per_value = boundary.groupby(ea_col)[est].agg(["count", "min", "max"])
            for ea_value, row in per_value.iterrows():
                print(f"    EA = {ea_value!r:<14} n = {row['count']:>6,.0f}  "
                      f"E range: {row['min']:>10,.0f} - {row['max']:>10,.0f} USD")
                states = boundary.loc[boundary[ea_col] == ea_value,
                                      "state_abbr"].value_counts().head(5)
                print("      Top states: "
                      + ", ".join(f"{st} ({n:,})" for st, n in states.items()))

        # RESULT: B25119 uses B19013's strings: '2,500-' always carries E =
        # $2,499 and '250,000+' always E = $250,001, for every estimate in
        # both vintages, and no third value occurs. Boundary counts, 2023 /
        # 2024:
        #   tenure_total    5 /   5 bottom-coded,   483 /   553 top-coded
        #   owner          13 /  15 bottom-coded, 1,231 / 1,436 top-coded
        #   renter        112 / 110 bottom-coded,   253 /   267 top-coded
        # The owner median is top-coded about 2.5x as often as the all-household
        # median (1.46% / 1.70% vs. 0.57% / 0.66% of tracts), mostly in CA and
        # NY. The renter median mirrors this: bottom-coding is 22x as frequent
        # as for tenure_total (112 vs. 5 tracts in 2023).

        # ----------------------------------------------------------
        # CHECK 3b: Bottom-coded owner-occupied medians (specific tracts)
        # ----------------------------------------------------------
        # A list for a manual cross-check, as in B19013 CHECK 3b. The bottom
        # code is taken from the data, as the annotation value with the lowest
        # boundary estimate. With a single annotation value the check says
        # that it reports it as the bottom code by construction.
        print(f"\n--- CHECK 3b: Bottom-coded {B25119_OWNER} tracts | Analysis Year {year} ---")
        ea_col   = f"{B25119_OWNER}_ea"
        boundary = df[df[B25119_OWNER].notna() & df[ea_col].notna()]
        if boundary.empty:
            print(f"  No boundary tracts for {B25119_OWNER} — nothing to list.")
        else:
            per_value = boundary.groupby(ea_col)[B25119_OWNER].agg(["count", "min", "max"])
            bottom_value = per_value["min"].idxmin()
            if len(per_value) == 1:
                print(f"  Only one annotation value occurs ({bottom_value!r}); it is "
                      f"reported as the bottom code by construction.")
            bottom = boundary.loc[
                boundary[ea_col] == bottom_value,
                ["fips11", "state_abbr", B25119_OWNER, ea_col,
                 f"{B25119_OWNER}_moe", f"{B25119_OWNER}_flag"]
            ].sort_values("state_abbr")
            print(f"  Bottom-code annotation value: {bottom_value!r}  "
                  f"({len(bottom):,} tracts)")
            print(bottom.to_string(index=False))

        # RESULT: The bottom code is '2,500-' ($2,499); '250,000+' also occurs,
        # so the identification is not degenerate. 13 (2023) and 15 (2024)
        # tracts have a bottom-coded owner median, against 5 per vintage for
        # median_hh_income. These tracts recur in both vintages:
        #   06019007102  Fresno County, CA
        #   12057010824  Hillsborough County, FL
        #   13121008400  Fulton County, GA
        #   13121010214  Fulton County, GA
        #   13121011430  Fulton County, GA
        #   22071004900  Orleans Parish, LA
        #   26163531300  Wayne County, MI
        #   32031001504  Washoe County, NV
        #   36067004200  Onondaga County, NY
        # Every bottom-coded tract has a NaN MOE, consistent with CHECK 2b.

        # ----------------------------------------------------------
        # CHECK 4: Negative values
        # ----------------------------------------------------------
        # As B19013 CHECK 4, per estimate.
        print("\n--- CHECK 4: Negative values ---")
        neg_total = 0
        for est in B25119_ESTIMATES:
            neg_count = (df[est] < 0).sum()
            if neg_count > 0:
                neg_total += neg_count
                print(f"  ERROR: {est} has {neg_count:,} negative values")
                print(df[df[est] < 0][
                    ["fips11", "state_abbr", est, f"{est}_flag"]
                ].to_string(index=False))
        if neg_total == 0:
            print("  Negative values across all three estimates: 0")

        # RESULT: No negative values in any estimate or vintage.

        # ----------------------------------------------------------
        # CHECK 5: Empirical distribution
        # ----------------------------------------------------------
        # As B19013 CHECK 5: documented, not filtered.
        print("\n--- CHECK 5: Empirical distribution ---")
        print(f"  {'Estimate':<32} {'N valid':>9} {'Min':>10} {'P1':>10} "
              f"{'P50':>10} {'P99':>10} {'Max':>10}")
        for est in B25119_ESTIMATES:
            valid = df[est].dropna()
            if valid.empty:
                print(f"  {est:<32} {0:>9,}  (no valid observations)")
                continue
            print(f"  {est:<32} {len(valid):>9,} "
                  f"{valid.min():>10,.0f} {valid.quantile(0.01):>10,.0f} "
                  f"{valid.quantile(0.50):>10,.0f} {valid.quantile(0.99):>10,.0f} "
                  f"{valid.max():>10,.0f}")

        # RESULT: All three distributions lie between the boundary codes ($2,499,
        # $250,001). The tract-level medians separate by tenure, 2023 / 2024:
        #   tenure_total  P50 $75,313 / $77,449   (identical to B19013, see CHECK 8)
        #   owner         P50 $92,137 / $94,712
        #   renter        P50 $51,953 / $53,634
        # The owner P99 equals the top code ($250,001) in both vintages: more
        # than 1% of tracts have a right-censored owner median (CHECK 3).

        # ----------------------------------------------------------
        # CHECK 6: CV distribution (statistical reliability, diagnostic only)
        # ----------------------------------------------------------
        # Same CV and same exclusions as B19013 CHECK 6, so CHECK 12 can
        # compare the two.
        print("\n--- CHECK 6: CV distribution ---")
        b25119_cv_frames = {}
        for est in B25119_ESTIMATES:
            cv_mask = (
                df[est].notna() &
                df[f"{est}_moe"].notna() &
                (df[est] > 0) &
                df[f"{est}_moe_flag"].isna()
            )
            df_cv = df[cv_mask].copy()
            df_cv["cv"] = (df_cv[f"{est}_moe"].abs() / Z_90CI) / df_cv[est] * 100
            b25119_cv_frames[est] = df_cv

            print(f"\n  {est}:")
            if df_cv.empty:
                print("    No tract has a computable CV.")
                continue
            n_above    = (df_cv["cv"] > CV_THRESHOLD).sum()
            n_above_61 = (df_cv["cv"] > 61).sum()
            print(f"    Tracts with computable CV: {len(df_cv):>10,}")
            print(f"    Median CV:                 {df_cv['cv'].median():>10.1f}%")
            print(f"    P90 CV:                    {df_cv['cv'].quantile(0.90):>10.1f}%")
            print(f"    P95 CV:                    {df_cv['cv'].quantile(0.95):>10.1f}%")
            print(f"    CV > {CV_THRESHOLD}%:               {n_above:>10,}  "
                  f"({n_above / len(df_cv) * 100:.2f}%)")
            print(f"    CV > 61% (Census 1-yr threshold, for reference): "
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
            print("    Top 10 states by share of high-CV tracts:")
            print(state_cv.to_string())

        # RESULT: Reliability falls as the universe narrows. Median CV: 12.4% /
        # 12.5% (tenure_total), 13.3% / 13.5% (owner), 22.1% / 22.4%
        # (renter). Share above 30%: 4.97% / 4.95% (tenure_total, equal to
        # B19013 CHECK 6, as CHECK 8 explains), 9.57% / 9.62% (owner), 31.11%
        # / 32.20% (renter). No estimate exceeds CV > 61%. High-CV tracts
        # cluster in the B19013 states (LA, MS, NM, NY, GA, DC, TX); DC ranks
        # first for the owner median (22.15% / 21.66%).

        # ----------------------------------------------------------
        # CHECK 6b: MOE distribution (5% CV bins, 0-61%)
        # ----------------------------------------------------------
        # As B19013 CHECK 6b, for the owner median, on the CHECK 6 frame.
        df_cv = b25119_cv_frames[B25119_OWNER]
        n_excluded = len(df) - len(df_cv)

        print(f"\n--- CHECK 6b: MOE distribution ({B25119_OWNER}, CV bins, 0-61%) ---")
        print(f"  Tracts with computable CV: {len(df_cv):>8,}")
        print(f"  Tracts excluded:           {n_excluded:>8,}  "
              f"(NaN in E or MOE, E = 0, or flagged MOE)")
        if df_cv.empty:
            print("  No tract has a computable CV — no distribution to bin.")
        else:
            print(f"\n  {'CV bin':<20} {'N':>8}  {'%':>7}  {'cumul. %':>9}")
            print(f"  {'-'*48}")
            bins   = list(range(0, 62, 5))
            labels = [f"{b}-{b+5}%" for b in bins[:-1]] + [">61%"]
            cuts   = pd.cut(
                df_cv["cv"],
                bins=bins + [float("inf")],
                labels=labels,
                right=False
            )
            dist  = cuts.value_counts().reindex(labels, fill_value=0)
            cumul = 0.0
            for label, n in dist.items():
                pct   = n / len(df_cv) * 100
                cumul += pct
                marker = "  <-- CV > 30% threshold" if label == "30-35%" else ""
                print(f"  {label:<20} {n:>8,}  {pct:>6.2f}%  {cumul:>8.2f}%{marker}")

        # RESULT: Unimodal, with its mass at 5-15% (57.83% / 57.08% of tracts
        # below 15%). The 30% threshold sits at the 90.43% / 90.38% cumulative
        # point, so it cuts off roughly the top decile, not a thin tail. 66 /
        # 53 tracts exceed 61%; 5,201 / 5,472 tracts have no CV.

        # ----------------------------------------------------------
        # CHECK 7: EA/MA annotation redundancy
        # ----------------------------------------------------------
        # As B19013 CHECK 7, per estimate.
        print("\n--- CHECK 7: EA/MA annotation redundancy ---")
        for est in B25119_ESTIMATES:
            print(f"\n  {est}:")
            ea_notnull   = df[f"{est}_ea"].notna()
            flag_notnull = df[f"{est}_flag"].notna()
            ea_orphan    = (ea_notnull & ~flag_notnull).sum()
            flag_orphan  = (flag_notnull & ~ea_notnull).sum()
            sync_ea      = bool((ea_notnull == flag_notnull).all())
            print(f"    EA non-null, flag null (EA orphans):   {ea_orphan:>6,}  (should be 0)")
            print(f"    flag non-null, EA null (flag orphans): {flag_orphan:>6,}  (should be 0)")
            print(f"    EA <-> flag perfectly synchronous:     {sync_ea}")

            ma_notnull   = df[f"{est}_ma"].notna()
            moef_notnull = df[f"{est}_moe_flag"].notna()
            ma_orphan    = (ma_notnull & ~moef_notnull).sum()
            sync_ma      = bool((ma_notnull == moef_notnull).all())
            print(f"    MA non-null, moe_flag null (MA orphans): {ma_orphan:>5,}  (should be 0)")
            print(f"    MA <-> moe_flag perfectly synchronous:   {sync_ma}")
            if not sync_ma or ma_orphan > 0:
                print("    WARNING: MA and moe_flag are out of sync — "
                      "do not treat MA as redundant.")

        # RESULT: 0 orphans for every estimate and vintage; the annotation
        # columns are redundant here too and are kept for completeness only.

        # ----------------------------------------------------------
        # CHECK 8: Pull validation against B19013
        # ----------------------------------------------------------
        # B25119_001 and B19013_001 describe the same universe (see the
        # section header) and should agree per tract. A discrepancy would mean
        # a wrong variable list or label mapping in 04, not a finding. Both
        # are whole dollars, so "differ" means by more than 1 USD.
        print("\n--- CHECK 8: median_hh_income_tenure_total vs. B19013 median_hh_income ---")
        b19013_path = os.path.join(RAW_DIR, f"acs_B19013_{year}.parquet")
        if not os.path.exists(b19013_path):
            print(f"  SKIPPED - {os.path.basename(b19013_path)} not found.")
        else:
            df_b19013 = pd.read_parquet(b19013_path, columns=["fips11", "median_hh_income"])
            merged = df[["fips11", "median_hh_income_tenure_total"]].merge(
                df_b19013, on="fips11", how="inner"
            )
            both = merged.dropna(subset=["median_hh_income_tenure_total", "median_hh_income"])
            diff = both["median_hh_income_tenure_total"] - both["median_hh_income"]

            print(f"  Tracts compared (inner join):        {len(merged):>10,}")
            print(f"  Both estimates non-null:             {len(both):>10,}")
            print(f"  B25119_001 non-null, B19013 NaN:     "
                  f"{int((merged['median_hh_income_tenure_total'].notna()
                          & merged['median_hh_income'].isna()).sum()):>10,}")
            print(f"  B19013 non-null, B25119_001 NaN:     "
                  f"{int((merged['median_hh_income'].notna()
                          & merged['median_hh_income_tenure_total'].isna()).sum()):>10,}")
            if both.empty:
                print("  No tract has both estimates — no difference to describe.")
            else:
                n_exact = int((diff == 0).sum())
                n_gt_1  = int((diff.abs() > 1).sum())
                print("  Difference (B25119_001 - B19013_001), USD:")
                print(f"    Exactly equal:                     {n_exact:>10,}  "
                      f"({n_exact / len(both) * 100:.4f}%)")
                print(f"    |difference| > 1 (rounding unit):  {n_gt_1:>10,}  "
                      f"({n_gt_1 / len(both) * 100:.4f}%)")
                print(f"    Min:    {diff.min():>12,.0f}")
                print(f"    P1:     {diff.quantile(0.01):>12,.0f}")
                print(f"    P50:    {diff.quantile(0.50):>12,.0f}")
                print(f"    P99:    {diff.quantile(0.99):>12,.0f}")
                print(f"    Max:    {diff.max():>12,.0f}")
                print(f"    Mean absolute difference: {diff.abs().mean():>10,.2f}")
                if n_gt_1 > 0:
                    worst = both.assign(diff=diff).reindex(
                        diff.abs().sort_values(ascending=False).index
                    ).head(10)
                    print("  10 largest absolute differences:")
                    print(worst.to_string(index=False))

        # RESULT: B25119_001 reproduces B19013_001 exactly: all 82,917 (2023) and
        # 82,913 (2024) tracts with both values agree to the dollar, and the
        # two NaN sets coincide. The pull and label mapping in 04 are correct,
        # and median_hh_income_tenure_total duplicates median_hh_income.

        # ----------------------------------------------------------
        # CHECK 9: Coverage within the analysis sample
        # ----------------------------------------------------------
        # Among the tracts Filter 1 of 06 keeps, how many lack an owner
        # median? Each such tract is one the analysis keeps, so the count
        # decides whether B25119_002 is usable at tract level. The ten
        # largest gaps by owner_occupied (B25003) show whether the gaps are
        # confined to tracts with a handful of owner households.
        print(f"\n--- CHECK 9: {B25119_OWNER} coverage within the Filter-1 sample ---")
        b25003_path = os.path.join(RAW_DIR, f"acs_B25003_{year}.parquet")
        if not os.path.exists(b19013_path) or not os.path.exists(b25003_path):
            print("  SKIPPED - B19013 and/or B25003 parquet not found.")
        else:
            df_b19013 = pd.read_parquet(b19013_path, columns=["fips11", "median_hh_income"])
            df_b25003 = pd.read_parquet(
                b25003_path, columns=["fips11", "tenure_total", "owner_occupied",
                                      "renter_occupied"])

            retained_fips = set(df_b19013.loc[df_b19013["median_hh_income"].notna(), "fips11"])
            in_sample = df[df["fips11"].isin(retained_fips)]

            n_sample  = len(in_sample)
            n_present = int(in_sample[B25119_OWNER].notna().sum())
            n_absent  = n_sample - n_present

            print(f"  Tracts retained by Filter 1:        {len(retained_fips):>10,}")
            print(f"  Of those, present in B25119:        {n_sample:>10,}")
            print(f"  {B25119_OWNER} non-null: {n_present:>10,}  "
                  f"({n_present / n_sample * 100:.2f}% of the retained sample)")
            print(f"  {B25119_OWNER} NaN:      {n_absent:>10,}  "
                  f"({n_absent / n_sample * 100:.2f}% of the retained sample)")

            if n_absent > 0:
                absent = in_sample.loc[in_sample[B25119_OWNER].isna(), ["fips11", "state_abbr"]]
                absent = absent.merge(df_b25003, on="fips11", how="left")
                top = absent.sort_values("owner_occupied", ascending=False).head(10)
                print("\n  10 largest tracts with a suppressed owner median, "
                      "by owner_occupied (B25003):")
                print(top.to_string(index=False))
                print(f"\n  owner_occupied among these {n_absent:,} tracts: "
                      f"min {absent['owner_occupied'].min():,.0f} | "
                      f"P50 {absent['owner_occupied'].quantile(0.50):,.0f} | "
                      f"max {absent['owner_occupied'].max():,.0f} | "
                      f"zero-owner tracts: {int((absent['owner_occupied'] == 0).sum()):,}")

        # RESULT: The owner median is present for 80,263 of 82,917 (96.80%)
        # retained tracts in 2023 and 80,216 of 82,913 (96.75%) in 2024, and
        # absent for 2,654 (3.20%) and 2,697 (3.25%). Of these gaps, 506 / 527
        # have owner_occupied == 0, where no owner median can exist (CHECK
        # 11). The other ~2,150 have owner households: median 85 / 87 units,
        # maximum 2,055 / 2,099 (36061013900, New York County, NY). The gaps
        # are not confined to trivially small tracts.

        # ----------------------------------------------------------
        # CHECK 10: Suppression set relationship
        # ----------------------------------------------------------
        # As B19001 CHECK 5c, B25003 CHECK 5a and B17001 CHECK 8: is the set of
        # suppressed owner medians a subset, a superset or an overlap of the
        # suppressed median_hh_income set? The answer decides whether Filter 1
        # would cover B25119's gaps or B25119 needs its own exclusion set.
        print(f"\n--- CHECK 10: suppressed {B25119_OWNER} vs. suppressed median_hh_income ---")
        if not os.path.exists(b19013_path):
            print(f"  SKIPPED - {os.path.basename(b19013_path)} not found.")
        else:
            df_b19013 = pd.read_parquet(b19013_path, columns=["fips11", "median_hh_income"])

            owner_suppressed = set(df.loc[df[B25119_OWNER].isna(), "fips11"])
            b19013_suppressed = set(
                df_b19013.loc[df_b19013["median_hh_income"].isna(), "fips11"])

            both_sets     = owner_suppressed & b19013_suppressed
            owner_only    = owner_suppressed - b19013_suppressed
            b19013_only   = b19013_suppressed - owner_suppressed

            print(f"  B25119 {B25119_OWNER} == NaN tracts: {len(owner_suppressed):>6,}")
            print(f"  B19013 median_hh_income == NaN tracts:      {len(b19013_suppressed):>6,}")
            print(f"  In both sets:                              {len(both_sets):>6,}")
            print(f"  Only owner-median suppressed:              {len(owner_only):>6,}")
            print(f"  Only B19013 suppressed:                    {len(b19013_only):>6,}")
            print(f"  owner-suppressed is subset of B19013-suppressed: "
                  f"{owner_suppressed <= b19013_suppressed}")
            print(f"  B19013-suppressed is subset of owner-suppressed: "
                  f"{b19013_suppressed <= owner_suppressed}")
            print(f"  Sets identical:                            "
                  f"{owner_suppressed == b19013_suppressed}")

            if owner_only:
                print("\n  Example fips11 only owner-median suppressed (max 5):")
                for f in sorted(owner_only)[:5]:
                    print(f"    {f}")
            if b19013_only:
                print("\n  Example fips11 only B19013 suppressed (max 5):")
                for f in sorted(b19013_only)[:5]:
                    print(f"    {f}")

        # RESULT: The sets do not nest in either direction, unlike the
        # zero-universe sets of B19001, B25003 and B17001.
        #   2023: owner-suppressed 3,957 | B19013-suppressed 1,483 | both 1,303 |
        #         owner-only 2,654 | B19013-only 180
        #   2024: owner-suppressed 4,021 | B19013-suppressed 1,488 | both 1,324 |
        #         owner-only 2,697 | B19013-only 164
        # Filter 1 of 06 does not cover B25119's gaps: 2,654 / 2,697 tracts
        # have a valid median_hh_income and no owner median, and 180 / 164
        # tracts have an owner median but are already outside the sample. Using
        # the owner median would need its own exclusion set.

        # ----------------------------------------------------------
        # CHECK 11: Consistency with B25003
        # ----------------------------------------------------------
        # owner_occupied == 0 => median_hh_income_owner is NaN must always
        # hold; a violation means the tables disagree about one population,
        # i.e. a pull or mapping error. The converse need not hold, because
        # Census also suppresses a median when too few owner households were
        # sampled, so it is reported as a count, not a violation. The same
        # pair of tests runs for renters.
        print("\n--- CHECK 11: consistency with B25003 tenure counts ---")
        if not os.path.exists(b25003_path):
            print(f"  SKIPPED - {os.path.basename(b25003_path)} not found.")
        else:
            df_b25003 = pd.read_parquet(
                b25003_path, columns=["fips11", "owner_occupied", "renter_occupied"])
            merged = df[["fips11", "state_abbr", B25119_OWNER, "median_hh_income_renter"]] \
                .merge(df_b25003, on="fips11", how="inner")
            print(f"  Tracts compared (inner join): {len(merged):>10,}")

            for est, count_col in ((B25119_OWNER, "owner_occupied"),
                                   ("median_hh_income_renter", "renter_occupied")):
                zero_count   = merged[count_col] == 0
                median_valid = merged[est].notna()

                violations = merged[zero_count & median_valid]
                print(f"\n  {count_col} == 0 => {est} is NaN")
                print(f"    Tracts with {count_col} == 0:      {int(zero_count.sum()):>10,}")
                print(f"    VIOLATIONS (count 0 but median defined, should be 0): "
                      f"{len(violations):>6,}")
                if not violations.empty:
                    print("    ERROR — affected tracts (max 10):")
                    print(violations[["fips11", "state_abbr", count_col, est]]
                          .head(10).to_string(index=False))

                converse = merged[~median_valid & (merged[count_col] > 0)]
                print(f"  Converse ({est} NaN with {count_col} > 0) — NOT a violation, "
                      f"count only:")
                print(f"    Tracts:                            {len(converse):>10,}")
                if not converse.empty:
                    print(f"    {count_col} among them: "
                          f"min {converse[count_col].min():,.0f} | "
                          f"P50 {converse[count_col].quantile(0.50):,.0f} | "
                          f"max {converse[count_col].max():,.0f}")

        # RESULT: 0 violations for both tenure groups and vintages (1,653 / 1,664
        # tracts with owner_occupied == 0; 1,286 / 1,250 with renter_occupied
        # == 0). Converse counts: 2,304 / 2,357 tracts have owner households
        # (median 126 / 130, max 2,055 / 2,099) but no owner median, and
        # 10,865 / 11,200 have renter households (median 166 / 169, max 3,035
        # / 2,630) but no renter median.

        # ----------------------------------------------------------
        # CHECK 12: Reliability comparison against B19013
        # ----------------------------------------------------------
        # The owner median comes from a subpopulation of the households behind
        # B19013's median, so its MOE should be larger; the check measures
        # that penalty. The comparison is paired: only tracts where both CVs
        # exist under the CHECK 6 exclusions enter.
        print(f"\n--- CHECK 12: CV of {B25119_OWNER} vs. CV of median_hh_income ---")
        if not os.path.exists(b19013_path):
            print(f"  SKIPPED - {os.path.basename(b19013_path)} not found.")
        else:
            df_b19013_cv = pd.read_parquet(
                b19013_path,
                columns=["fips11", "median_hh_income", "median_hh_income_moe",
                         "median_hh_income_moe_flag"])
            b19013_mask = (
                df_b19013_cv["median_hh_income"].notna() &
                df_b19013_cv["median_hh_income_moe"].notna() &
                (df_b19013_cv["median_hh_income"] > 0) &
                df_b19013_cv["median_hh_income_moe_flag"].isna()
            )
            ref = df_b19013_cv[b19013_mask].copy()
            ref["cv_b19013"] = (ref["median_hh_income_moe"].abs() / Z_90CI) \
                               / ref["median_hh_income"] * 100

            owner_cv = b25119_cv_frames[B25119_OWNER][["fips11", "cv"]] \
                .rename(columns={"cv": "cv_owner"})
            paired = owner_cv.merge(ref[["fips11", "cv_b19013"]], on="fips11", how="inner")

            print(f"  Tracts with a computable owner CV:  "
                  f"{len(b25119_cv_frames[B25119_OWNER]):>10,}")
            print(f"  Tracts with a computable B19013 CV: {len(ref):>10,}")
            print(f"  Paired (both computable):           {len(paired):>10,}")

            if paired.empty:
                print("  No paired tract — no comparison possible.")
            else:
                d = paired["cv_owner"] - paired["cv_b19013"]
                print("\n  CV difference (owner - B19013), percentage points:")
                print(f"    Min:    {d.min():>10.2f}")
                print(f"    P1:     {d.quantile(0.01):>10.2f}")
                print(f"    P25:    {d.quantile(0.25):>10.2f}")
                print(f"    P50:    {d.quantile(0.50):>10.2f}")
                print(f"    P75:    {d.quantile(0.75):>10.2f}")
                print(f"    P99:    {d.quantile(0.99):>10.2f}")
                print(f"    Max:    {d.max():>10.2f}")
                print(f"    Mean:   {d.mean():>10.2f}")
                n_larger = int((d > 0).sum())
                print(f"    Owner CV strictly larger: {n_larger:>8,}  "
                      f"({n_larger / len(paired) * 100:.2f}% of paired tracts)")

                n_owner_30  = int((paired["cv_owner"] > CV_THRESHOLD).sum())
                n_b19013_30 = int((paired["cv_b19013"] > CV_THRESHOLD).sum())
                print(f"\n  Share above the CV > {CV_THRESHOLD}% threshold, "
                      f"on the paired sample:")
                print(f"    {B25119_OWNER}: {n_owner_30:>8,}  "
                      f"({n_owner_30 / len(paired) * 100:.2f}%)")
                print(f"    median_hh_income (B19013) reference:  {n_b19013_30:>8,}  "
                      f"({n_b19013_30 / len(paired) * 100:.2f}%)")
                print(f"    Median CV — owner: {paired['cv_owner'].median():.2f}%  |  "
                      f"B19013: {paired['cv_b19013'].median():.2f}%")

        # RESULT: The penalty is modest at the median and runs both ways. On the
        # paired sample (79,023 tracts in 2023; 78,759 in 2024) the owner CV
        # is larger in 56.67% / 56.72% of tracts; the median difference is
        # +0.77 / +0.78 pp and the mean +2.02 / +2.00 pp, but P1 = -22.22 /
        # -22.54 pp and P99 = +35.04 / +35.01 pp, so in a substantial minority
        # of tracts the owner median is the more precise. The penalty shows at
        # the threshold: 9.48% / 9.54% of paired tracts exceed 30% for the
        # owner median against 4.42% / 4.37% for median_hh_income. Median CV:
        # owner 13.33% / 13.47%, B19013 12.22% / 12.35%.

    print("\nB25119 checks finished.")

    # %%
    # =============================================================
    # B25091 — MORTGAGE STATUS OF OWNER-OCCUPIED HOUSING UNITS
    # =============================================================
    # "Free and clear" ratio per tract: without_mortgage / owner_units_total,
    # the share of owner-occupied units held without a mortgage.
    #
    # Columns: owner_units_total (B25091_001E), with_mortgage (002E, incl.
    # home equity loans and similar debt), without_mortgage (013E), a _flag
    # column for each (set by handle_sentinels() in 04), fips11, state_abbr,
    # analysis_year. 04 requests neither the monthly-housing-cost bins nor
    # any MOE, so neither is checked and no CV check is possible.
    # =============================================================

    for year in YEARS:

        filepath = os.path.join(RAW_DIR, f"acs_B25091_{year}.parquet")
        df = pd.read_parquet(filepath)

        print(f"\n{'='*60}")
        print(f"B25091 - Mortgage Status (owner-occupied units) | Analysis Year {year}")
        print(f"{'='*60}")
        print(f"Total tracts loaded:       {len(df):>10,}")
        print("NOTE: No MOE variables were requested for B25091 (unlike B19013/B19001), "
              "so no CV / statistical-reliability check is possible for this table "
              "(see B25003, same limitation).")

        # ----------------------------------------------------------
        # CHECK 1: DataFrame structure
        # ----------------------------------------------------------
        # As in B19001 CHECK 1.
        print("\n--- CHECK 1: DataFrame structure ---")
        MORTGAGE_COLS = ["owner_units_total", "with_mortgage", "without_mortgage"]

        for col in MORTGAGE_COLS:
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
                print(f"  {c:<24} {actual_dtype:<10} non-null: {non_null:>8,}   {status}")

        for col in ["fips11", "state_abbr"]:
            if col not in df.columns:
                print(f"  MISSING: {col}")
                continue
            actual_dtype = str(df[col].dtype)
            dtype_ok = actual_dtype in {"object", "string", "str"}
            status = "OK" if dtype_ok else f"UNEXPECTED dtype: {actual_dtype}"
            print(f"  {col:<24} {actual_dtype:<10}   {status}")

        # ----------------------------------------------------------
        # CHECK 2: Suppression and missing values
        # ----------------------------------------------------------
        print("\n--- CHECK 2: Suppression and missing values ---")
        any_flags = False
        for col in MORTGAGE_COLS:
            flag_counts = df[f"{col}_flag"].value_counts(dropna=True)
            nan_count = df[col].isna().sum()
            if not flag_counts.empty or nan_count > 0:
                any_flags = True
                print(f"  {col:<18} NaN: {nan_count:>6,}   flags: {dict(flag_counts)}")

        if not any_flags:
            print("  No suppression flags and no NaN values in owner_units_total, "
                  "with_mortgage, or without_mortgage.")

        # RESULT: 0 flags and 0 NaN in both vintages, as for B25003.

        # ----------------------------------------------------------
        # CHECK 3: Additivity (structural integrity)
        # ----------------------------------------------------------
        # with_mortgage + without_mortgage = owner_units_total by construction;
        # the "free and clear" ratio relies on it.
        mortgage_sum = df["with_mortgage"] + df["without_mortgage"]
        diff = mortgage_sum - df["owner_units_total"]
        n_mismatch = (diff != 0).sum()

        print("\n--- CHECK 3: Additivity (with_mortgage + without_mortgage == owner_units_total) "
              "---")
        print(f"  Tracts checked:                 {len(df):>10,}")
        print(f"  Mismatches (should be 0):       {n_mismatch:>10,}")
        print(f"  Max absolute difference:        {diff.abs().max():>10.0f}")

        if n_mismatch > 0:
            print("  ERROR — affected tracts:")
            mism = df.loc[diff != 0, ["fips11", "state_abbr", "owner_units_total",
                                       "with_mortgage", "without_mortgage"]].copy()
            mism["diff"] = diff[diff != 0]
            print(mism.to_string(index=False))

        # RESULT: 0 mismatches in both vintages (84,400 / 84,401 tracts). The
        # identity catches a mapping error in 04 such as pulling B25091_008E,
        # a cost bin of the "with mortgage" group, as without_mortgage instead
        # of B25091_013E.

        # ----------------------------------------------------------
        # CHECK 4: Negative values
        # ----------------------------------------------------------
        print("\n--- CHECK 4: Negative values ---")
        neg_total = 0
        for col in MORTGAGE_COLS:
            neg_count = (df[col] < 0).sum()
            if neg_count > 0:
                neg_total += neg_count
                print(f"  ERROR: {col} has {neg_count:,} negative values")
        if neg_total == 0:
            print("  Negative values across owner_units_total, with_mortgage and "
                  "without_mortgage: 0")

        # RESULT: No negative values in either vintage.

        # ----------------------------------------------------------
        # CHECK 5: Zero-owner tracts
        # ----------------------------------------------------------
        # A tract with owner_units_total == 0 (all renters, or no occupied
        # units) has an undefined "free and clear" ratio (0/0) and must stay
        # out of any use of it.
        zero_mask = df["owner_units_total"] == 0
        n_zero = zero_mask.sum()
        components_also_zero = (
            (df.loc[zero_mask, "with_mortgage"] == 0) &
            (df.loc[zero_mask, "without_mortgage"] == 0)
        ).all()

        print("\n--- CHECK 5: Zero-owner tracts (owner_units_total == 0) ---")
        print(f"  Tracts with owner_units_total == 0: {n_zero:>10,}  "
              f"({n_zero / len(df) * 100:.2f}%)")
        print(f"  with + without mortgage also 0 (consistent): {components_also_zero}")

        if n_zero > 0:
            states = df.loc[zero_mask, "state_abbr"].value_counts().head(5)
            print("  Top states (zero-owner tracts):")
            for st, n in states.items():
                print(f"    {st}: {n:,}")

        # RESULT: 1,653 (2023) / 1,664 (2024) tracts, ~2%, more than the 1,036
        # / 1,042 B25003 zero-occupancy tracts (CHECK 5b explains why); both
        # components are 0 in all of them.

        # ----------------------------------------------------------
        # CHECK 5b: Cross-check against B25003 zero-occupancy tracts
        # ----------------------------------------------------------
        # The zero-owner set should contain the B25003 zero-occupancy tracts
        # plus the occupied tracts with no owners (owner_occupied == 0,
        # tenure_total > 0).
        print("\n--- CHECK 5b: owner_units_total == 0 vs. B25003 zero-occupancy tracts ---")
        b25003_path = os.path.join(RAW_DIR, f"acs_B25003_{year}.parquet")
        if not os.path.exists(b25003_path):
            print(f"  SKIPPED - {os.path.basename(b25003_path)} not found.")
            df_b25003 = None
        else:
            df_b25003 = pd.read_parquet(b25003_path, columns=["fips11", "tenure_total",
                                                              "owner_occupied"])

            zero_owner_fips = set(df.loc[zero_mask, "fips11"])
            zero_tenure_fips = set(df_b25003.loc[df_b25003["tenure_total"] == 0, "fips11"])
            zero_owner_occ_fips = set(df_b25003.loc[df_b25003["owner_occupied"] == 0, "fips11"])

            print(f"  B25091 owner_units_total == 0 tracts: {len(zero_owner_fips):>6,}")
            print(f"  B25003 tenure_total == 0 tracts:      {len(zero_tenure_fips):>6,}")
            print(f"  B25003 owner_occupied == 0 tracts:    {len(zero_owner_occ_fips):>6,}")
            print(f"  B25091 zero-owner is subset of B25003 owner_occupied == 0: "
                  f"{zero_owner_fips <= zero_owner_occ_fips}")
            print(f"  B25003 tenure_total == 0 is subset of B25091 zero-owner: "
                  f"{zero_tenure_fips <= zero_owner_fips}")

        # RESULT: The zero-owner set equals B25003's owner_occupied == 0 set
        # (1,653 in 2023, 1,664 in 2024) and strictly contains its
        # tenure_total == 0 set (1,036 / 1,042). The extra ~600 tracts are
        # occupied by renters only.

        # ----------------------------------------------------------
        # CHECK 5c: Full equality check (owner_units_total == B25003.owner_occupied)
        # ----------------------------------------------------------
        # Both columns count owner-occupied housing units, so they should be
        # equal on every tract, not only on the zero subsets of CHECK 5b.
        print("\n--- CHECK 5c: owner_units_total == B25003.owner_occupied (all tracts) ---")
        if df_b25003 is None:
            print(f"  SKIPPED - {os.path.basename(b25003_path)} not found.")
        else:
            merged = df[["fips11", "owner_units_total"]].merge(
                df_b25003[["fips11", "owner_occupied"]], on="fips11", how="inner"
            )
            diff = merged["owner_units_total"] - merged["owner_occupied"]
            n_mismatch = (diff != 0).sum()

            print(f"  Tracts in B25091:                {len(df):>10,}")
            print(f"  Tracts in B25003:                {len(df_b25003):>10,}")
            print(f"  Tracts compared (inner join):    {len(merged):>10,}")
            print(f"  Mismatches (should be 0):        {n_mismatch:>10,}")

            if n_mismatch > 0:
                print(f"  Max absolute difference:         {diff.abs().max():>10.0f}")
                print("  ERROR — affected tracts (max 10):")
                mism = merged.loc[diff != 0].copy()
                mism["diff"] = diff[diff != 0]
                print(mism.head(10).to_string(index=False))

        # RESULT: 0 mismatches on all 84,400 (2023) / 84,401 (2024) tracts. The
        # "free and clear" ratio and the homeownership ratio rest on the same
        # owner-occupied population.

        # ----------------------------------------------------------
        # CHECK 6: Empirical distribution of the "free and clear" ratio
        # ----------------------------------------------------------
        # On tracts with owner_units_total > 0; documented, not filtered.
        df_ratio = df.loc[~zero_mask].copy()
        df_ratio["free_and_clear_ratio"] = (df_ratio["without_mortgage"]
                                            / df_ratio["owner_units_total"])
        ratio = df_ratio["free_and_clear_ratio"]

        print("\n--- CHECK 6: Empirical distribution (without_mortgage / owner_units_total) ---")
        print(f"  Tracts with defined ratio:  {len(ratio):>10,}")
        print(f"  Minimum:                    {ratio.min():>10.3f}")
        print(f"  P1:                         {ratio.quantile(0.01):>10.3f}")
        print(f"  P50 (median):               {ratio.quantile(0.50):>10.3f}")
        print(f"  P99:                        {ratio.quantile(0.99):>10.3f}")
        print(f"  Maximum:                    {ratio.max():>10.3f}")

        out_of_bounds = ((ratio < 0) | (ratio > 1)).sum()
        print(f"  Ratios outside [0, 1] (should be 0): {out_of_bounds:>6,}")

        # RESULT: 82,747 (2023) / 82,737 (2024) tracts have a defined ratio. It
        # spans [0, 1], with a tract-level median around 0.39.

    print("\nB25091 checks finished.")

    # %%
    # =============================================================
    # B17001 — POVERTY STATUS
    # =============================================================
    # Poverty ratio per tract: below_poverty / poverty_total.
    #
    # The universe is the population for whom poverty status is determined:
    # individuals, not households or housing units, and it includes groups
    # the household tables lack (e.g. children under 5, group-quarters
    # residents). 04 retrieves B17001_001E (that population) and 002E (below
    # the poverty level) but not the at/above category (B17001_031E), so
    # CHECK 3 tests below_poverty <= poverty_total instead of additivity.
    # Because the universe differs, there is no tract-by-tract equality check
    # as in B25091 CHECK 5c; CHECK 7 documents the difference in scale.
    #
    # Columns: poverty_total, below_poverty, a _flag column for each (set by
    # handle_sentinels() in 04), fips11, state_abbr, analysis_year. 04
    # requests no MOE, so no CV check is possible.
    # =============================================================

    for year in YEARS:

        filepath = os.path.join(RAW_DIR, f"acs_B17001_{year}.parquet")
        df = pd.read_parquet(filepath)

        print(f"\n{'='*60}")
        print(f"B17001 - Poverty Status | Analysis Year {year}")
        print(f"{'='*60}")
        print(f"Total tracts loaded:       {len(df):>10,}")
        print("NOTE: No MOE variables were requested for B17001 (as for B25003/"
              "B25091), so no CV / statistical-reliability check is possible "
              "for this table.")

        # ----------------------------------------------------------
        # CHECK 1: DataFrame structure
        # ----------------------------------------------------------
        # As in B19001 CHECK 1.
        print("\n--- CHECK 1: DataFrame structure ---")
        POVERTY_COLS = ["poverty_total", "below_poverty"]

        for col in POVERTY_COLS:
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

        for col in ["fips11", "state_abbr"]:
            if col not in df.columns:
                print(f"  MISSING: {col}")
                continue
            actual_dtype = str(df[col].dtype)
            dtype_ok = actual_dtype in {"object", "string", "str"}
            status = "OK" if dtype_ok else f"UNEXPECTED dtype: {actual_dtype}"
            print(f"  {col:<22} {actual_dtype:<10}   {status}")

        # ----------------------------------------------------------
        # CHECK 2: Suppression and missing values
        # ----------------------------------------------------------
        print("\n--- CHECK 2: Suppression and missing values ---")
        any_flags = False
        for col in POVERTY_COLS:
            flag_counts = df[f"{col}_flag"].value_counts(dropna=True)
            nan_count = df[col].isna().sum()
            if not flag_counts.empty or nan_count > 0:
                any_flags = True
                print(f"  {col:<16} NaN: {nan_count:>6,}   flags: {dict(flag_counts)}")

        if not any_flags:
            print("  No suppression flags and no NaN values in poverty_total "
                  "or below_poverty.")

        # RESULT: 0 flags and 0 NaN in both vintages.

        # ----------------------------------------------------------
        # CHECK 3: Bound check (below_poverty <= poverty_total)
        # ----------------------------------------------------------
        # A violation would mean a processing error or a mismapped variable.
        diff = df["below_poverty"] - df["poverty_total"]
        n_violation = (diff > 0).sum()

        print("\n--- CHECK 3: Bound check (below_poverty <= poverty_total) ---")
        print(f"  Tracts checked:                 {len(df):>10,}")
        print(f"  Violations (should be 0):       {n_violation:>10,}")
        print(f"  Max (below_poverty - poverty_total): {diff.max():>10.0f}")

        if n_violation > 0:
            print("  ERROR — affected tracts:")
            viol = df.loc[diff > 0, ["fips11", "state_abbr", "poverty_total",
                                     "below_poverty"]].copy()
            viol["diff"] = diff[diff > 0]
            print(viol.to_string(index=False))

        # RESULT: 0 violations in both vintages.

        # ----------------------------------------------------------
        # CHECK 4: Negative values
        # ----------------------------------------------------------
        print("\n--- CHECK 4: Negative values ---")
        neg_total = 0
        for col in POVERTY_COLS:
            neg_count = (df[col] < 0).sum()
            if neg_count > 0:
                neg_total += neg_count
                print(f"  ERROR: {col} has {neg_count:,} negative values")
        if neg_total == 0:
            print("  Negative values across poverty_total and below_poverty: 0")

        # RESULT: No negative values in either vintage.

        # ----------------------------------------------------------
        # CHECK 5: Zero-population tracts
        # ----------------------------------------------------------
        # A tract with poverty_total == 0 has an undefined poverty ratio (0/0)
        # and must stay out of any use of it.
        zero_mask = df["poverty_total"] == 0
        n_zero = zero_mask.sum()
        below_also_zero = (df.loc[zero_mask, "below_poverty"] == 0).all()

        print("\n--- CHECK 5: Zero-population tracts (poverty_total == 0) ---")
        print(f"  Tracts with poverty_total == 0:  {n_zero:>10,}  ({n_zero / len(df) * 100:.2f}%)")
        print(f"  below_poverty also 0 (consistent): {below_also_zero}")

        if n_zero > 0:
            states = df.loc[zero_mask, "state_abbr"].value_counts().head(5)
            print("  Top states (zero-population tracts):")
            for st, n in states.items():
                print(f"    {st}: {n:,}")

        # RESULT: 979 (2023) / 983 (2024) tracts, ~1.16%, below_poverty 0 in
        # all of them, mostly in NY, MI, FL, CA and TX as for B19001/B25003.

        # ----------------------------------------------------------
        # CHECK 6: Empirical distribution of the poverty ratio
        # ----------------------------------------------------------
        # On tracts with poverty_total > 0; documented, not filtered.
        df_ratio = df.loc[~zero_mask].copy()
        df_ratio["poverty_ratio"] = df_ratio["below_poverty"] / df_ratio["poverty_total"]
        ratio = df_ratio["poverty_ratio"]

        print("\n--- CHECK 6: Empirical distribution (below_poverty / poverty_total) ---")
        print(f"  Tracts with defined ratio:  {len(ratio):>10,}")
        print(f"  Minimum:                    {ratio.min():>10.3f}")
        print(f"  P1:                         {ratio.quantile(0.01):>10.3f}")
        print(f"  P50 (median):               {ratio.quantile(0.50):>10.3f}")
        print(f"  P99:                        {ratio.quantile(0.99):>10.3f}")
        print(f"  Maximum:                    {ratio.max():>10.3f}")

        out_of_bounds = ((ratio < 0) | (ratio > 1)).sum()
        print(f"  Ratios outside [0, 1] (should be 0): {out_of_bounds:>6,}")

        # RESULT: 83,421 (2023) / 83,418 (2024) tracts have a defined ratio. It
        # spans [0, 1], with a tract-level median around 0.105/0.106.

        # ----------------------------------------------------------
        # CHECK 7: Universe comparison (poverty_total vs. B19001 hh_total)
        # ----------------------------------------------------------
        # Persons per household, as context for reading the poverty indicator
        # beside the income indicators; no equality is expected.
        print("\n--- CHECK 7: Universe comparison (poverty_total vs. B19001 hh_total) ---")
        b19001_path = os.path.join(RAW_DIR, f"acs_B19001_{year}.parquet")
        if not os.path.exists(b19001_path):
            print(f"  SKIPPED - {os.path.basename(b19001_path)} not found.")
        else:
            df_b19001 = pd.read_parquet(b19001_path, columns=["fips11", "hh_total"])
            merged = df[["fips11", "poverty_total"]].merge(
                df_b19001[["fips11", "hh_total"]], on="fips11", how="inner"
            )
            merged = merged[merged["hh_total"] > 0].copy()
            merged["persons_per_hh"] = merged["poverty_total"] / merged["hh_total"]

            print(f"  Tracts compared (inner join, hh_total > 0): {len(merged):>10,}")
            print("  poverty_total / hh_total (persons per household):")
            print(f"    P1:     {merged['persons_per_hh'].quantile(0.01):>8.2f}")
            print(f"    P50:    {merged['persons_per_hh'].quantile(0.50):>8.2f}")
            print(f"    P99:    {merged['persons_per_hh'].quantile(0.99):>8.2f}")

        # RESULT: poverty_total exceeds hh_total in every tract, with a median
        # of ~2.5 persons per household (P1 ~1.5, P99 ~4.1), as expected for a
        # count of individuals.

        # ----------------------------------------------------------
        # CHECK 8: Zero-universe tracts vs. B19001 zero-household / B19013
        #          suppressed tracts
        # ----------------------------------------------------------
        # B17001's universe also includes non-institutional group quarters
        # such as dormitories and shelters, which B19001 lacks, so a tract can
        # have hh_total == 0 and poverty_total > 0. The check tests whether
        # the poverty_total == 0 tracts are a subset of B19001's
        # zero-household tracts and of B19013's suppressed tracts.
        print("\n--- CHECK 8: poverty_total == 0 vs. B19001 hh_total == 0 / B19013 suppressed ---")
        b19001_path = os.path.join(RAW_DIR, f"acs_B19001_{year}.parquet")
        b19013_path = os.path.join(RAW_DIR, f"acs_B19013_{year}.parquet")
        if not os.path.exists(b19001_path) or not os.path.exists(b19013_path):
            print("  SKIPPED - B19001 and/or B19013 parquet not found.")
        else:
            df_b19001_hh = pd.read_parquet(b19001_path, columns=["fips11", "hh_total"])
            df_b19013_med = pd.read_parquet(b19013_path, columns=["fips11", "median_hh_income"])

            poverty_zero_fips = set(df.loc[zero_mask, "fips11"])
            hh_zero_fips      = set(df_b19001_hh.loc[df_b19001_hh["hh_total"] == 0, "fips11"])
            suppressed_fips   = set(df_b19013_med.loc[df_b19013_med["median_hh_income"].isna(),
                                                      "fips11"])

            print(f"  B17001 poverty_total == 0 tracts:   {len(poverty_zero_fips):>6,}")
            print(f"  B19001 hh_total == 0 tracts:        {len(hh_zero_fips):>6,}")
            print(f"  B19013 suppressed (E = NaN) tracts: {len(suppressed_fips):>6,}")
            print(f"  poverty-zero subset of hh-zero:     {poverty_zero_fips <= hh_zero_fips}")
            print(f"  poverty-zero subset of suppressed:  {poverty_zero_fips <= suppressed_fips}")

            only_poverty_zero = poverty_zero_fips - hh_zero_fips
            if only_poverty_zero:
                print("\n  Example fips11 with poverty_total == 0 but hh_total > 0 (max 5):")
                for f in sorted(only_poverty_zero)[:5]:
                    print(f"    {f}")

        # RESULT: The 979 (2023) and 983 (2024) poverty_total == 0 tracts are a
        # strict subset of both B19001's zero-household tracts (1,036 / 1,042)
        # and B19013's suppressed tracts (1,483 / 1,488). Filter 1 of 06
        # therefore also removes every B17001 zero-universe tract; no separate
        # poverty_total == 0 filter is needed.

    print("\nB17001 checks finished.")

    # =============================================================
    # B25032 — TENURE BY UNITS IN STRUCTURE (owner-occupied SFH stock)
    # =============================================================
    # Loaded for the equity reconstruction. The quantity used is the D2
    # construct
    #
    #     owner_occ_sfh = owner_occ_sfh_detached + owner_occ_sfh_attached
    #                   = B25032_003E            + B25032_004E
    #
    # the denominator of the descriptive "relative observed NFIP presence"
    # ratio and the housing-market-size control in the equity models. Each
    # check is an identity, not a tolerance: if one fails, the variable ids no
    # longer mean what 04's labels say, and the run stops rather than sum the
    # wrong categories.
    #
    # D2 is broader than the population that can appear in the NFIP
    # numerator: it includes owner-occupied seasonal and second homes, units
    # in non-participating and emergency-program communities, and condominium
    # units (no ACS variable separates condominium tenure from the "1,
    # attached" structure category; 0 of 1,199 published 2024 5-year table
    # groups and 0 of 28,475 published variables mention condominiums). All
    # three push the same way, so a ratio built on D2 sits below a true
    # policy-per-eligible-unit rate by an unknown amount. It is a
    # policy-to-stock ratio, never a take-up, penetration, insurance or
    # coverage rate.
    # =============================================================
    B25032_OWNER_CATS = [
        "owner_occ_sfh_detached", "owner_occ_sfh_attached",
        "owner_occ_2", "owner_occ_3_4", "owner_occ_5_9",
        "owner_occ_10_19", "owner_occ_20_49", "owner_occ_50plus",
        "owner_occ_mobile", "owner_occ_boat_rv",
    ]

    for year in YEARS:
        print("\n" + "=" * 60)
        print(f"B25032 - Tenure by Units in Structure | Analysis Year {year}")
        print("=" * 60)

        filepath = os.path.join(RAW_DIR, f"acs_B25032_{year}.parquet")
        if not os.path.exists(filepath):
            print(f"  SKIPPED - {os.path.basename(filepath)} not found.")
            continue
        df = pd.read_parquet(filepath)
        print(f"  Tracts: {len(df):,}   Columns: {len(df.columns)}")

        # ----------------------------------------------------------
        # CHECK 1: the ten owner categories add to the published owner total
        # ----------------------------------------------------------
        # The ten structure categories partition the owner subtotal
        # B25032_002E, so they must add to it exactly.
        cat_sum = df[B25032_OWNER_CATS].sum(axis=1)
        d_cat = (cat_sum - df["owner_occ_structure_total"]).abs()
        print("\n--- CHECK 1: owner categories sum to owner total ---")
        print(f"  max |sum(10 categories) - owner_occ_structure_total|: {d_cat.max():.6g}")
        print(f"  tracts violating the identity: {int((d_cat > 0).sum()):,}")
        if d_cat.max() > 0:
            raise AssertionError(
                f"B25032 {year}: the ten owner structure categories do not add to "
                f"B25032_002E (max |diff| {d_cat.max()}). The variable ids no longer "
                f"mean what 04_acs_data_load.py's labels say.")

        # ----------------------------------------------------------
        # CHECK 2: B25032's owner total equals B25003's owner_occupied
        # ----------------------------------------------------------
        # Two tables, one concept. If they agreed only approximately, moving
        # the housing-stock construct from B25003 to a B25032 subset would
        # change the structure restriction and the level at once, and the two
        # effects could not be told apart.
        b25003_path = os.path.join(RAW_DIR, f"acs_B25003_{year}.parquet")
        if os.path.exists(b25003_path):
            t = pd.read_parquet(b25003_path, columns=["fips11", "owner_occupied"])
            m = df[["fips11", "owner_occ_structure_total"]].merge(t, on="fips11", how="inner")
            d_own = (m["owner_occ_structure_total"] - m["owner_occupied"]).abs()
            print("\n--- CHECK 2: B25032 owner total vs B25003 owner_occupied ---")
            print(f"  joined tracts: {len(m):,}   max |diff|: {d_own.max():.6g}")
            if len(m) != len(df) or d_own.max() > 0:
                raise AssertionError(
                    f"B25032 {year}: owner total does not equal B25003 owner_occupied "
                    f"on every tract (joined {len(m):,}/{len(df):,}, max |diff| "
                    f"{d_own.max()}).")
        else:
            print("\n--- CHECK 2: SKIPPED - B25003 parquet not found.")

        # ----------------------------------------------------------
        # CHECK 3: the D2 construct, its zero tracts and its attached share
        # ----------------------------------------------------------
        # Zero D2 is not a data error and no reason to drop a tract: only the
        # ratio is undefined there. The count gives the later "denominator >
        # 0" population flag a measured expectation.
        #
        # The attached share matters because a detached-only denominator was
        # rejected on construct grounds: the NFIP numerator does not exclude
        # attached single-family dwellings, so dropping them from the
        # denominator would count policies whose stock is not in the base. The
        # share is small nationally and very large in a few places.
        d2 = df["owner_occ_sfh_detached"] + df["owner_occ_sfh_attached"]
        n_zero = int((d2 == 0).sum())
        att = float(df["owner_occ_sfh_attached"].sum() / d2.sum())
        print("\n--- CHECK 3: the owner_occ_sfh (D2) construct ---")
        print(f"  national D2 total:                {d2.sum():>14,.0f}")
        print(f"  tracts with D2 == 0:              {n_zero:>14,}  "
              f"({n_zero / len(df) * 100:.2f}%)")
        print(f"  attached share of national D2:    {att:>14.4f}")
        print(f"  tracts with attached > 10% of D2: "
              f"{int((df['owner_occ_sfh_attached'] > 0.10 * d2).sum()):>14,}")
        if bool((d2 < 0).any()) or bool(d2.isna().any()):
            raise AssertionError(f"B25032 {year}: negative or missing D2 values.")

        # ----------------------------------------------------------
        # CHECK 4: MOE availability on the two SFH components
        # ----------------------------------------------------------
        # The MOEs serve the denominator-uncertainty diagnostic; 04 already
        # maps MOE sentinels to NaN. The check counts how many are missing.
        for c in ("owner_occ_sfh_detached_moe", "owner_occ_sfh_attached_moe"):
            n_na = int(df[c].isna().sum())
            print(f"  {c:<32} missing: {n_na:>7,}  median: {df[c].median():,.0f}")

    print("\nB25032 checks finished.")

    # =============================================================
    # B25118 — TENURE BY HOUSEHOLD INCOME (owner-occupied brackets)
    # =============================================================
    # Loaded for the equity reconstruction. B25118 is the primary H7
    # income-distribution universe; B19001 stays unchanged as the H7
    # sensitivity.
    #
    # Universe: "Occupied housing units" (B19001's is "Households"), same
    # 5-year vintage and inflation basis as the B19001 pull.
    #
    # Eleven owner categories against B19001's sixteen, and the top category
    # opens at $150,000, not $200,000. The interpolator walks the brackets in
    # order, so CHECK 2 asserts a contiguous increasing partition rather than
    # trusting the id sequence.
    #
    # Owner-occupied households are not NFIP policyholders; nothing derived
    # from this table may be called policyholder income.
    # =============================================================
    B25118_BRACKETS = [
        ("owner_hh_lt5k",        0.0,      5000.0),
        ("owner_hh_5k_10k",      5000.0,  10000.0),
        ("owner_hh_10k_15k",    10000.0,  15000.0),
        ("owner_hh_15k_20k",    15000.0,  20000.0),
        ("owner_hh_20k_25k",    20000.0,  25000.0),
        ("owner_hh_25k_35k",    25000.0,  35000.0),
        ("owner_hh_35k_50k",    35000.0,  50000.0),
        ("owner_hh_50k_75k",    50000.0,  75000.0),
        ("owner_hh_75k_100k",   75000.0, 100000.0),
        ("owner_hh_100k_150k", 100000.0, 150000.0),
        ("owner_hh_150k_plus", 150000.0,     None),
    ]

    for year in YEARS:
        print("\n" + "=" * 60)
        print(f"B25118 - Tenure by Household Income | Analysis Year {year}")
        print("=" * 60)

        filepath = os.path.join(RAW_DIR, f"acs_B25118_{year}.parquet")
        if not os.path.exists(filepath):
            print(f"  SKIPPED - {os.path.basename(filepath)} not found.")
            continue
        df = pd.read_parquet(filepath)
        cols = [c for c, _lo, _hi in B25118_BRACKETS]
        print(f"  Tracts: {len(df):,}   Owner brackets: {len(cols)}")

        # ----------------------------------------------------------
        # CHECK 1: the eleven owner brackets add to the owner subtotal
        # ----------------------------------------------------------
        d_br = (df[cols].sum(axis=1) - df["owner_hh_total"]).abs()
        print("\n--- CHECK 1: owner brackets sum to owner_hh_total ---")
        print(f"  max |sum(11 brackets) - owner_hh_total|: {d_br.max():.6g}")
        if d_br.max() > 0:
            raise AssertionError(
                f"B25118 {year}: the eleven owner income brackets do not add to "
                f"B25118_002E (max |diff| {d_br.max()}).")

        # ----------------------------------------------------------
        # CHECK 2: bracket edges are contiguous and strictly increasing
        # ----------------------------------------------------------
        # The interpolator assumes bracket k covers [edge_lo_k, edge_hi_k) and
        # edge_hi_k == edge_lo_{k+1}.
        ok = True
        for i in range(len(B25118_BRACKETS) - 1):
            _c, lo, hi = B25118_BRACKETS[i]
            _c2, lo2, _hi2 = B25118_BRACKETS[i + 1]
            if hi is None or hi != lo2 or not (lo < hi):
                ok = False
        top_lo = B25118_BRACKETS[-1][1]
        print("\n--- CHECK 2: bracket edges contiguous and increasing ---")
        print(f"  contiguous / increasing: {ok}")
        print(f"  top category open above ${top_lo:,.0f}: "
              f"{B25118_BRACKETS[-1][2] is None}")
        if not ok or B25118_BRACKETS[-1][2] is not None:
            raise AssertionError(
                f"B25118 {year}: declared bracket edges are not a contiguous "
                f"increasing partition with an open top category.")

        # ----------------------------------------------------------
        # CHECK 3: owner subtotal vs the project's independent tenure count
        # ----------------------------------------------------------
        b25003_path = os.path.join(RAW_DIR, f"acs_B25003_{year}.parquet")
        if os.path.exists(b25003_path):
            t = pd.read_parquet(b25003_path, columns=["fips11", "owner_occupied"])
            m = df[["fips11", "owner_hh_total"]].merge(t, on="fips11", how="inner")
            d_own = (m["owner_hh_total"] - m["owner_occupied"]).abs()
            print("\n--- CHECK 3: B25118 owner subtotal vs B25003 owner_occupied ---")
            print(f"  joined tracts: {len(m):,}   max |diff|: {d_own.max():.6g}")
            if len(m) != len(df) or d_own.max() > 0:
                raise AssertionError(
                    f"B25118 {year}: owner subtotal does not equal B25003 "
                    f"owner_occupied on every tract (max |diff| {d_own.max()}).")
        else:
            print("\n--- CHECK 3: SKIPPED - B25003 parquet not found.")

        # ----------------------------------------------------------
        # CHECK 4: coverage against B19001, and the open-top mass
        # ----------------------------------------------------------
        # Reported, not filtered. The open-top share makes the low end of the
        # H7 burden grid uncertain under this universe, so it is measured here.
        b19001_path = os.path.join(RAW_DIR, f"acs_B19001_{year}.parquet")
        if os.path.exists(b19001_path):
            h = pd.read_parquet(b19001_path, columns=["fips11", "hh_total"])
            m = df[["fips11", "owner_hh_total"]].merge(h, on="fips11", how="inner")
            cov = float(m["owner_hh_total"].sum() / m["hh_total"].sum())
            print("\n--- CHECK 4: universe size against B19001 ---")
            print(f"  owner-occupied units: {m['owner_hh_total'].sum():>14,.0f}")
            print(f"  all households:       {m['hh_total'].sum():>14,.0f}")
            print(f"  coverage:             {cov:>14.4f}")
        n_zero = int((df["owner_hh_total"] == 0).sum())
        top_share = float(df["owner_hh_150k_plus"].sum() / df["owner_hh_total"].sum())
        print(f"  tracts with owner_hh_total == 0: {n_zero:,}")
        print(f"  share of owner units in the open top category "
              f"(>= ${top_lo:,.0f}): {top_share:.4f}")

    print("\nB25118 checks finished.")
    print("\nScript finished.")


# %%



if __name__ == "__main__":
    _parser = argparse.ArgumentParser(
        description="Variable-level quality checks on the raw ACS tables (stage 05).")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. The findings "
                              "printed by such a run correspond to no commit.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than something it "
                              "was derived from.")
    _args = _parser.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
