"""
07_acs_nfip_match.PY — NFIP ↔ ACS tract matching (SHARED upstream input)
======================================================================
Produces the matched tract-level file that the SQ1 FIAR calculation reads. This
is the *matching* stage only: in-force aggregation, the minimum-policies filter
with its explicit CROSS-YEAR RESCUE, the ACS income join, the unmatched-tract
diagnosis, and the 2010↔2020 tract-vintage CROSSWALK RESCUE. It stops at the
matched premium+income tract file; the FIAR ratios are NOT computed here.

Split out of the old monolithic 07_fiar.py during the SQ1–SQ4 restructure. What
moved on:
  * the FIAR CALCULATION (FIAR_median/FIAR_mean/FIAR_k) + national distribution /
    dispersion / H1 benchmark                          → 09_SQ1_national.py
    (09 reads this file, computes the ratios, and writes the SHARED
    fiar_tract_{YEAR}.parquet that the other subquestions consume)
  * SQ1 robustness (income vintage, building-only, min-policies) → 09b_SQ1_robustness.py
  * FL/AZ rank tests (H2)                              → the FL/AZ subquestion
  * the FEMA NRI flood index                           → 08_NRI.py

INPUT
-----
  data/processed/nfip_sfh_analysis.parquet      (03_nfip_filters_applied.py)
  data/processed/acs_analysis_{YEAR}.parquet    (06_acs_filters_applied.py)
  data/raw/acs_B19013_{YEAR}.parquet            raw pre-06-filter income, used
                                                only to split "suppressed income"
                                                from "tract-vintage mismatch"
  data/raw/tab20_tract20_tract10_natl.txt       Census 2020↔2010 tract crosswalk
                                                (optional; rescue is skipped if absent)

OUTPUT  (one complete set per INCOME BASIS — see INCOME DEFINITIONS below)
--------------------------------------------------------------------------
  data/processed/matched_tract_{BASIS}_{YEAR}.parquet
                                                the matched tract file, one row
                                                per matched/rescued tract: NFIP
                                                premium stats (mean/median), ACS
                                                median_hh_income, the 16 B19001
                                                brackets, and four PROVENANCE
                                                columns — NO FIAR ratios:
                                                  income_basis  which ACS variable
                                                    median_hh_income IS
                                                  income_vintage_rescued  whether
                                                    that income was IMPUTED by the
                                                    vintage crosswalk rescue rather
                                                    than read from ACS
                                                  income_moe / income_moe_source_column
                                                    the ACS 90% margin of error for
                                                    the denominator, and the column
                                                    it came from
                                                  counting_unit  what one counted
                                                    record is
                                                (09_SQ1_national.py adds those)
  data/processed/fiar_unmatched_tracts_{BASIS}.csv
                                                every dropped tract, labelled by
                                                cause (territory / CT reorg /
                                                suppressed income / vintage[_rescued])
  data/processed/fiar_sample_counts_{BASIS}.csv per-year raw (A+B) vs. final (C+D)
                                                tract/policy counts (attrition)

INCOME DEFINITIONS
------------------
Steps A-C are income-independent: they aggregate NFIP policies and apply the
minimum-policies filter, which knows nothing about ACS. Only Step D (the ACS
join) depends on which median income is the FIAR denominator, so the script
runs Step D once per entry in INCOME_DEFINITIONS and writes one output set per
entry. The files are named after the ACS table the denominator comes from:

  B19013        median_hh_income        (B19013_001E, universe "Households")
                the analysis denominator; every SQ1-SQ4 result is built on it
  B25119_owner  median_hh_income_owner  (B25119_002E, universe "Occupied
                housing units — owner occupied") — carried for inspection

The B25119_owner set is produced so the owner-occupied denominator can be
examined; it does NOT feed the primary SQ1 analysis. B25119_001 (all occupied
units) is deliberately NOT among the definitions: 05_acs_quality_check.py
CHECK 8 measured it as an EXACT duplicate of B19013_001 in every tract, so a
FIAR built on it would reproduce the B19013 numbers to the dollar.

FIAR INDICATORS (computed downstream in 09_SQ1_national.py from these files)
----------------------------------------------------------------------------
  FIAR_median  = median_premium / median_hh_income  — CBO (2017) analog
  FIAR_mean    = mean_premium   / median_hh_income  — Choi et al. (2024) analog
  FIAR_k       = mean_premium   / midpoint_k        (B19001, 16 brackets)

In every matched file the denominator column is called median_hh_income
regardless of which ACS variable it was read from — the income_basis column
records which one that was. Keeping the column NAME fixed is what lets
09_SQ1_national.py compute the ratios through the one canonical
sq1_core.compute_fiar_ratios() for every basis, instead of growing a parallel
formula per variable. FIAR_k is income-basis-independent: its denominators are
B19001 bracket midpoints, not the tract median.

policyCost is the total out-of-pocket cost (calculated premium + reserve fund
assessment + federal policy fee + HFIAA surcharge), including any contents
premium. A building/contents split is not available in the redacted data;
share_with_contents documents the contents-coverage rate per tract.

STEPS
-----
  A+B  aggregate_year()                     in-force filter + tract aggregation
  C    compute_per_year_passing_tracts()    min-policies, with an explicit
       + cross-year rescue applied in main() cross-year rescue (a tract kept in
                                             year Y can depend on year Y+1's count)
  D    match_acs()                          ACS inner join (no FIAR ratios);
       diagnose_unmatched_tracts()          classify every dropped tract;
       rescue_vintage_tracts()              impute income for retired 2010 tracts
       + verify_vintage_orphan_hypothesis()  via the 2020↔2010 crosswalk

AUDIT TRAIL
-----------
  apply_filter() + print_attrition_report() give a consistent, auditable record
  of what each filter removed. The unmatched "why" (Step D) and the raw-vs-final
  reconciliation are computed fresh on every run — never hardcoded — because a
  hardcoded narrative went stale once when the upstream extracts were regenerated.

COUNTING UNIT  (corrected 2026-07-27; see docs/preregistration_sq1.md)
----------------------------------------------------------------------
  What one counted record IS depends on config.IN_FORCE_MODE, and every query in
  this project asks in_force_predicate() rather than spelling the condition out:

    snapshot  policies in force on one date (IN_FORCE_SNAPSHOT_MONTH_DAY),
              excluding records already cancelled on that date when
              EXCLUDE_CANCELLED_AT_SNAPSHOT is set. One record = one policy in
              force. This is the analysis definition.
    window    every policy term overlapping the calendar year. Because NFIP terms
              are annual (03 Filter 19), a continuously insured household
              contributes TWO records — the term begun in Y-1 and the term begun
              in Y — so this counts policy TERMS, not policies, and mixes two rate
              generations inside one analysis year. Measured window/snapshot
              ratio: 1.9993-2.0421 across six dates
              (03b_counting_unit_A_window_vs_snapshot.csv). Retained only to
              reproduce pre-correction results; never for thesis outputs.

  Every output frame carries a counting_unit column stating which of the two it
  is, because n_policies keeps its name in both.

LIMITATION
----------
  The redacted NFIP data carry no stable property identifier, so records cannot
  be linked into household histories: the snapshot counts policies in force, not
  distinct insured households, and a household that switches carrier or rewrites
  its policy mid-term cannot be traced across the change. The analysis is framed
  as policies-in-force at tract level, consistent with the proposal.
"""

# =============================================================
# IMPORTS
# =============================================================
import sys
import os
import time
import argparse
import glob

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import (
    YEARS,
    RAW_DATA_DIR,
    PROCESSED_DATA_DIR,
    MIN_POLICIES_PER_TRACT,
    IN_FORCE_MODE,
    IN_FORCE_SNAPSHOT_MONTH_DAY,
    EXCLUDE_CANCELLED_AT_SNAPSHOT,
)

import numpy as np
import pandas as pd
import duckdb

# The neutral provenance layer - files, hashes, git, console.
import core_io

# =============================================================
# CONSTANTS
# =============================================================

# Deterministic mapping from 2-digit Census state FIPS code to 2-letter
# postal abbreviation. Replaces MODE(propertyState) from the DuckDB query,
# which was fragile for the 71 tracts with mixed source-data state labels.
# Territories (AS/GU/MP/PR/VI) included for completeness; they are dropped
# at Filter D before any state-level analysis.
# Source: U.S. Census Bureau, "State FIPS Codes",
#   https://www.census.gov/library/reference/code-lists/ansi.html
FIPS_TO_STATE_ABBR: dict[str, str] = {
    "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA",
    "08": "CO", "09": "CT", "10": "DE", "11": "DC", "12": "FL",
    "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN",
    "19": "IA", "20": "KS", "21": "KY", "22": "LA", "23": "ME",
    "24": "MD", "25": "MA", "26": "MI", "27": "MN", "28": "MS",
    "29": "MO", "30": "MT", "31": "NE", "32": "NV", "33": "NH",
    "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND",
    "39": "OH", "40": "OK", "41": "OR", "42": "PA", "44": "RI",
    "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT",
    "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI",
    "56": "WY",
    "60": "AS", "66": "GU", "69": "MP", "72": "PR", "78": "VI",
}

# B19001 income-bracket column names (from 04_acs_data_load.py labels). These 16
# household-count columns accompany each matched tract for two downstream uses:
# the vintage crosswalk rescue re-derives a combined median from the bracket
# distribution (here), and the FIAR calculation builds FIAR_k from them
# (09_SQ1_national.py). The bracket->dollar midpoints and the FIAR_k columns
# themselves live WITH the FIAR calculation in 09_SQ1_national.py, not here.
B19001_COLS: list[str] = [
    "hh_lt10k", "hh_10k_15k", "hh_15k_20k", "hh_20k_25k", "hh_25k_30k",
    "hh_30k_35k", "hh_35k_40k", "hh_40k_45k", "hh_45k_50k", "hh_50k_60k",
    "hh_60k_75k", "hh_75k_100k", "hh_100k_125k", "hh_125k_150k",
    "hh_150k_200k", "hh_200k_plus",
]

# =============================================================
# INCOME DEFINITIONS  (the FIAR denominator, one output set each)
# =============================================================
# Which ACS median income the FIAR denominator is read from. Steps A-C are
# income-independent, so only Step D runs once per entry here.
#
# acs_column       column in acs_analysis_{year}.parquet (06_acs_filters_applied.py)
# acs_variable     the ACS variable id, recorded in the output for provenance
# raw_filename     RAW pre-06-filter parquet, used ONLY by
#                  diagnose_unmatched_tracts() to test whether a tract exists at
#                  all in this ACS vintage. 04's compare_table_coverage measured
#                  B19013 and B25119 to have identical tract coverage in both
#                  vintages, so this choice cannot change the classification —
#                  it is per-basis so the file is self-consistent, not because
#                  the two would disagree.
# rescue_from_brackets
#                  may the vintage crosswalk rescue re-derive this median by
#                  interpolating the combined B19001 bracket distribution?
#                  TRUE only for B19013: B19001 is the all-household income
#                  distribution, so its interpolated median estimates B19013's
#                  quantity and nothing else. No owner-occupied income bracket
#                  table is pulled, so B25119_owner has to fall back to the
#                  area-weighted average of its successors' medians — a biased
#                  estimator (the median is not linear), which is why the
#                  rescued tracts are counted and printed separately.
# acs_table        the ACS table id the variable belongs to
# moe_column       the ACS 90% margin of error for acs_column, carried into the
#                  matched frame so the SAMPLING UNCERTAINTY of the FIAR
#                  DENOMINATOR is available downstream. Without it the tract
#                  income is used as though it were measured exactly, which for a
#                  5-year estimate on a small tract it is not.
# fiar_denominator_phrase
#                  how this denominator is NAMED inside a FIAR formula string.
#                  Written verbatim into the fiar_formula / project_fiar_formula
#                  columns of every SQ1 table and into the run manifest, so it
#                  must describe the denominator that was actually divided by.
# universe         WHOSE income the median describes. Carried because the FIAR
#                  denominator's universe is what a reader needs in order to
#                  know what a ratio built on it means: an owner-occupied median
#                  is a median over a different (and richer) population than an
#                  all-household median, so the two ratios are not two estimates
#                  of one quantity.
#
# This dict is the SINGLE SOURCE OF TRUTH for what an income basis is.
# 09_SQ1_national.py and 09b_SQ1_robustness.py read it through
# sq1_core.basis_spec() rather than restating any of these fields.
INCOME_DEFINITIONS: dict[str, dict[str, object]] = {
    "B19013": {
        "acs_column":           "median_hh_income",
        "moe_column":           "median_hh_income_moe",
        "acs_variable":         "B19013_001E",
        "acs_table":            "B19013",
        "universe":             "households (all occupied housing units)",
        "description":          "median household income, all households",
        "fiar_denominator_phrase": "tract median household income",
        "raw_filename":         "acs_B19013_{year}.parquet",
        "rescue_from_brackets": True,
    },
    "B25119_owner": {
        "acs_column":           "median_hh_income_owner",
        "moe_column":           "median_hh_income_owner_moe",
        "acs_variable":         "B25119_002E",
        "acs_table":            "B25119",
        "universe":             "owner-occupied housing units",
        "description":          "median household income, owner-occupied units",
        "fiar_denominator_phrase":
            "tract median household income of owner-occupied units (B25119_002E)",
        "raw_filename":         "acs_B25119_{year}.parquet",
        "rescue_from_brackets": False,
    },
}

# The basis every SQ1-SQ4 result is built on. Used for the console sections that
# would otherwise be printed once per basis (the vintage-orphan hypothesis
# verification, the raw-vs-final reconciliation), and by downstream scripts as
# the default file to read.
PRIMARY_INCOME_BASIS = "B19013"

# Parquet / CSV filenames (relative to PROCESSED_DATA_DIR)
NFIP_ANALYSIS_FILENAME = "nfip_sfh_analysis.parquet"
ACS_ANALYSIS_FILENAME_TMPL = "acs_analysis_{year}.parquet"
# The matched tract file this stage produces, one per income basis per year:
# NFIP premium stats + ACS income + B19001 brackets, but NO FIAR ratios (those
# are computed in 09_SQ1_national.py, which reads these files and writes the
# shared fiar_tract_{basis}_{year}.parquet).
MATCHED_TRACT_FILENAME_TMPL = "matched_tract_{basis}_{year}.parquet"
FIAR_UNMATCHED_FILENAME_TMPL = "fiar_unmatched_tracts_{basis}.csv"
# Per-year raw (Steps A+B) vs. final (Steps C+D) sample counts. This is
# matching/attrition accounting, so it is owned here; downstream scripts (the
# SQ1 distribution, the attrition-flow figure) read it instead of recomputing
# the raw in-force totals. Steps A+B are income-independent, so the raw columns
# are identical across bases; the final columns are not.
FIAR_SAMPLE_COUNTS_FILENAME_TMPL = "fiar_sample_counts_{basis}.csv"

# Census 2020↔2010 tract relationship file (relative to RAW_DATA_DIR).
# Download from https://www2.census.gov/geo/docs/maps-data/data/rel2020/tract/
# tab20_tract20_tract10_natl.txt and place it at raw_dir/<filename>.
# If absent the crosswalk rescue is silently skipped.
CROSSWALK_FILENAME = "tab20_tract20_tract10_natl.txt"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# =============================================================
# PROVENANCE
# =============================================================
ANALYSIS_NAME: str = ("ACS x NFIP tract match: the matched per-tract panel, one set per income basis")
LOG_PATH: str = os.path.join("output", "logs", "acs_nfip_match.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "provenance",
                                 "acs_nfip_match_manifest.json")

# Set from the CLI in __main__; read by main().
ALLOW_DIRTY: bool = False
FORCE_STALE: bool = False


def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """The NFIP analysis extract, the ACS analysis tables, and the crosswalk."""
    proc = os.path.join(base_dir, PROCESSED_DATA_DIR)
    raw = os.path.join(base_dir, RAW_DATA_DIR)
    nfip = os.path.join(proc, NFIP_ANALYSIS_FILENAME)
    inputs = [core_io.StageInput(
        path=nfip, produced_by="03_nfip_filters_applied.py")]
    for year in YEARS:
        inputs.append(core_io.StageInput(
            path=os.path.join(proc, ACS_ANALYSIS_FILENAME_TMPL.format(year=year)),
            produced_by="06_acs_filters_applied.py"))
    inputs.append(core_io.StageInput(
        path=os.path.join(raw, CROSSWALK_FILENAME),
        produced_by="(downloaded from the Census tract relationship files)"))
    return inputs

# The RAW (pre-06-filter) ACS income parquet is named per income basis in
# INCOME_DEFINITIONS["<basis>"]["raw_filename"]. It is used only by
# diagnose_unmatched_tracts() to tell apart "tract genuinely doesn't exist in
# this ACS vintage" (true 2010-vs-2020 boundary mismatch) from "tract exists in
# raw ACS but was dropped for a suppressed/missing median" — two different
# causes that both look the same from inside acs_analysis_{year}.parquet alone.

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
    n_start: "int | None" = None,
    n_final: "int | None" = None,
    unit: str = "tracts",
) -> None:
    """Print the full attrition report table to stdout. When omitted, *n_start*/*n_final*
    default to the log's own first pre-filter count and last remaining count, so the
    table is internally consistent by construction."""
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
        removed_str = f"{removed:+,}" if removed < 0 else f"{removed:,}"
        print(f"  {fid:<8} {desc:<50} {removed_str:>10} "
              f"{pct_removed:>10.2f}% {remaining:>12,} {pct_remaining:>10.2f}%")
    print(f"  {'-' * 96}")
    total_removed = n_start - n_final
    print(f"  {'Total':<8} {'':<50} {total_removed:>10,} "
          f"{100 * total_removed / n_start if n_start else 0:>10.2f}% "
          f"{n_final:>12,} {100 * n_final / n_start if n_start else 0:>10.2f}%")
    print(f"{'=' * w}")


# =============================================================
# THE IN-FORCE DEFINITION  (one function, three call sites)
# =============================================================
# Before this existed the condition was spelled out by hand here and twice more
# in 09_SQ1_national.py. Three copies of a definition are three things that can
# drift apart, and the counting-unit correction had to change all of them at
# once. Everything that asks "is this record in force in year Y" now asks here.

def in_force_snapshot_date(year: int) -> str:
    """The resolved snapshot date for *year*, e.g. '2024-12-31'. Meaningful in
    snapshot mode only; returned in either mode so manifests can record what the
    date WOULD be."""
    return f"{year}-{IN_FORCE_SNAPSHOT_MONTH_DAY}"


def in_force_predicate(year: int, alias: str = "") -> str:
    """The single SQL definition of 'in force in year Y' for the whole project.

    mode == "window":   every policy term overlapping calendar year Y. Counts policy
                        TERMS, not policies: with annual terms a continuously insured
                        household contributes two records. Retained only so that
                        pre-correction results can be reproduced exactly.
    mode == "snapshot": policies in force on IN_FORCE_SNAPSHOT_MONTH_DAY of year Y,
                        optionally excluding records already cancelled on that date.

    Parameters
    ----------
    year : int
        Analysis year.
    alias : str
        Table alias to prefix every column with, for queries that join (the
        aliased query in 09_SQ1_national.policy_level_premium_and_coverage uses
        "p"). Empty string means unaliased columns.

    Returns
    -------
    str
        A SQL boolean expression, ready to follow WHERE. No trailing semicolon,
        no leading WHERE.

    Notes
    -----
    Window mode returns EXACTLY the condition the pipeline used before the
    counting-unit correction, and ignores EXCLUDE_CANCELLED_AT_SNAPSHOT under
    every setting. That is deliberate: bit-identical reproduction of the frozen
    pre-correction results is the only reason window mode exists, and
    tests/test_regression_counting_unit.py checks it.
    """
    p = f"{alias}." if alias else ""

    if IN_FORCE_MODE == "window":
        return (f"{p}policyEffectiveDate  <= '{year}-12-31'\n"
                f"      AND {p}policyTerminationDate >= '{year}-01-01'")

    d = in_force_snapshot_date(year)
    predicate = (f"{p}policyEffectiveDate  <= DATE '{d}'\n"
                 f"      AND {p}policyTerminationDate  > DATE '{d}'")
    if EXCLUDE_CANCELLED_AT_SNAPSHOT:
        predicate += (f"\n      AND ({p}cancellationDateOfFloodPolicy IS NULL\n"
                      f"           OR {p}cancellationDateOfFloodPolicy > DATE '{d}')")
    return predicate


def counting_unit_label(year: int) -> str:
    """A short, self-describing statement of what ONE retained record is, carried
    into every artefact as the `counting_unit` column and into every manifest.

    n_policies keeps its name because five downstream scripts read it; this
    string is what stops the name from being read as a fact about the data."""
    if IN_FORCE_MODE == "window":
        return (f"policy terms overlapping calendar year {year} "
                f"(effective <= {year}-12-31 and termination >= {year}-01-01); "
                "counts TERMS, not policies — with annual terms a continuously "
                "insured household contributes two records; regression mode only")
    d = in_force_snapshot_date(year)
    if EXCLUDE_CANCELLED_AT_SNAPSHOT:
        return (f"policies in force at {d}, excluding records cancelled on or "
                "before that date")
    return (f"policies in force at {d}, including records already cancelled on "
            "that date")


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

    "In force in year Y" is defined by in_force_predicate() and by nothing
    here — see that function for the two modes and for why the annual-window
    mode counts policy terms rather than policies. The resulting frame carries a
    `counting_unit` column stating, in words, what one counted record is, so a
    tract aggregate can never be read under the wrong definition.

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
        (building-only policies; contents coverage not purchased). Used by the
        SQ1 building-only robustness (09b_SQ1_robustness.py), which re-runs
        Steps A–D on that subsample.

    Returns
    -------
    pd.DataFrame
        One row per census tract with columns: fips11, state_fips,
        n_policies, mean_premium, median_premium, share_with_contents,
        share_RR2, analysis_year, counting_unit. (propertyState is added later
        in match_acs() via FIPS_TO_STATE_ABBR.)
    """
    contents_filter = "AND totalContentsInsuranceCoverage = 0" if building_only else ""
    query = f"""
    SELECT
        censusTract                                          AS fips11,
        -- propertyState is NOT derived here; it is mapped deterministically
        -- from the normalised fips11 FIPS prefix via FIPS_TO_STATE_ABBR in
        -- match_acs() (Step D). This avoids MODE() fragility on the 71
        -- tracts that carry mixed source-data state labels.
        LEFT(censusTract, 2)                                 AS state_fips,
        -- NOTE: if censusTract is stored as a numeric type (int64/float64) in
        -- the NFIP parquet file, LEFT() casts to VARCHAR without zero-padding,
        -- so LEFT(6037204500, 2) = '60' instead of the correct '06' for CA.
        -- state_fips is therefore re-derived from the normalised fips11 column
        -- in match_acs() (Step D) after zero-padding is applied.
        COUNT(*)                                             AS n_policies,
        AVG(policyCost)                                      AS mean_premium,
        MEDIAN(policyCost)                                   AS median_premium,
        SUM(CASE WHEN totalContentsInsuranceCoverage > 0
                 THEN 1.0 ELSE 0.0 END) / COUNT(*)          AS share_with_contents,
        -- Share of in-force policies rated under NFIP Risk Rating 2.0
        -- (rateMethod = 'RatingEngine'; see 02_nfip_quality_check.py). Used by
        -- the SQ1 dispersion check to stratify tracts and rule out RR2.0's
        -- known mechanical re-rating of upper-tail premiums as the sole driver.
        SUM(CASE WHEN rateMethod = 'RatingEngine'
                 THEN 1.0 ELSE 0.0 END) / COUNT(*)          AS share_RR2,
        {year}                                               AS analysis_year
    FROM read_parquet('{nfip_path}')
    WHERE {in_force_predicate(year)}
      {contents_filter}
    GROUP BY censusTract
    ORDER BY censusTract
    """
    df = con.execute(query).df()
    # What one counted record IS, carried with the counts rather than left to a
    # docstring. n_policies is NOT renamed (10/11/12/13/09b read that name); this
    # column is what carries the meaning downstream.
    df["counting_unit"] = counting_unit_label(year)
    label = " (building-only)" if building_only else ""
    print(f"  Year {year}{label}: {len(df):,} tracts, "
          f"{int(df['n_policies'].sum()):,} in-force records "
          f"[{counting_unit_label(year)}]")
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
        the by-state mismatch figures in the figures script — so this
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
    # Include both "vintage" (still unrescued) and "vintage_rescued" (recovered via
    # crosswalk rescue in Step D) so the hypothesis test sees the full set of retired
    # 2010-boundary tracts, not just the residual that rescue couldn't recover.
    vintage = df_unmatched_all[
        df_unmatched_all["category"].isin(["vintage", "vintage_rescued"])
    ].copy()

    years_present = sorted(vintage["year"].unique())
    if len(years_present) < 2:
        print(f"  Only {len(years_present)} year(s) of vintage orphans — cannot pivot.")
        return

    y0, y1 = years_present[0], years_present[-1]
    tracts_y0 = set(vintage[vintage["year"] == y0]["fips11"])
    tracts_y1 = set(vintage[vintage["year"] == y1]["fips11"])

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
        n_rescued_shown = int((df_unmatched_all["category"] == "vintage_rescued").sum())
        if n_rescued_shown:
            print(f"    Crosswalk rescue (Step D) already applied: {n_rescued_shown:,} vintage tracts "
                  f"recovered via the 2020<->2010 Census Tract Relationship File.")
        else:
            print(f"    Remedy: crosswalk via the 2020<->2010 Census Tract Relationship File before drop.")
    else:
        print(f"\n  CONCLUSION: Pattern does not clearly confirm re-geocoding hypothesis.")
        print(f"    Stable overlap: {len(overlap):,}/{len(tracts_y0):,} (cond1={'✓' if cond1 else '✗'}),  "
              f"policy change={pct_change:+.1f}% (cond2={'✓' if cond2 else '✗'}),  "
              f"new orphans in {y1}={len(only_y1):,} (cond3={'✓' if cond3 else '✗'})")


def _interpolate_median_from_b19001(counts: dict[str, float]) -> float:
    """
    Interpolate median household income from B19001 income-bracket counts
    using the standard grouped-data median formula:

        median = L + ((n/2 − F) / f) × w

    where L = lower bracket boundary, n = total households, F = cumulative
    count below the median bracket, f = count in the median bracket,
    w = bracket width.

    Used in rescue_vintage_tracts() to derive the median of the *combined*
    income distribution of a retired 2010 tract's 2020 successors. This
    avoids the bias inherent in a weighted average of successor-tract medians:
    weighted_avg(medians) ≠ median(combined distribution) because the median
    is not a linear operator. Summing the B19001 bracket counts across
    successors gives the exact grouped distribution of the combined geography,
    and interpolating from that sum gives the correct combined median.

    The open upper bracket ($200k+) uses $300,000 as the implied upper bound
    (consistent with the $200k+ bracket midpoint of $250,000 used for FIAR_k in
    09_SQ1_national.py).
    Returns NaN if total count ≤ 0 or the median bracket has zero count.
    """
    brackets: list[tuple[str, float, float]] = [
        ("hh_lt10k",        0,        10_000),
        ("hh_10k_15k",     10_000,    15_000),
        ("hh_15k_20k",     15_000,    20_000),
        ("hh_20k_25k",     20_000,    25_000),
        ("hh_25k_30k",     25_000,    30_000),
        ("hh_30k_35k",     30_000,    35_000),
        ("hh_35k_40k",     35_000,    40_000),
        ("hh_40k_45k",     40_000,    45_000),
        ("hh_45k_50k",     45_000,    50_000),
        ("hh_50k_60k",     50_000,    60_000),
        ("hh_60k_75k",     60_000,    75_000),
        ("hh_75k_100k",    75_000,   100_000),
        ("hh_100k_125k",  100_000,   125_000),
        ("hh_125k_150k",  125_000,   150_000),
        ("hh_150k_200k",  150_000,   200_000),
        ("hh_200k_plus",  200_000,   300_000),   # open bracket: $300k as implied upper bound
    ]
    total = sum(counts.get(col, 0.0) for col, _, _ in brackets)
    if total <= 0:
        return float("nan")
    target    = total / 2.0
    cumulative = 0.0
    for col, lower, upper in brackets:
        f = counts.get(col, 0.0)
        if cumulative + f >= target:
            if f <= 0:
                return float("nan")
            return lower + ((target - cumulative) / f) * (upper - lower)
        cumulative += f
    return float("nan")


def rescue_vintage_tracts(
    df_vintage: pd.DataFrame,
    df_acs: pd.DataFrame,
    crosswalk_path: str,
    rescue_from_brackets: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Impute ACS income for vintage-mismatch tracts via the Census 2020↔2010
    tract relationship file (tab20_tract20_tract10_natl.txt).

    For each retired 2010 FIPS, locates its 2020 successor(s) in the crosswalk,
    fetches their ACS data from df_acs (already loaded in match_acs), and
    computes an area-weighted average of median_hh_income. B19001 household
    counts and hh_total are summed across successors (they are counts, not
    rates). Tracts whose every successor lacks ACS income remain unrescued.

    *rescue_from_brackets* selects how the combined median is obtained, and is
    the one part of this function that depends on which ACS variable
    median_hh_income was read from:
      True   interpolate it from the summed B19001 bracket distribution. Exact
             within the grouped-data assumption. Valid ONLY when the median
             being rescued is the all-household median (B19013), because B19001
             is the all-household income distribution.
      False  go straight to the area-weighted average of the successors'
             medians. Used for any subpopulation median (e.g. B25119's
             owner-occupied median), for which no matching bracket table is
             pulled. This estimator is biased — the median is not a linear
             operator — so callers print the affected tract count rather than
             letting the imputation pass unremarked.

    The known outlier 36103146105 (Suffolk County, NY — boundary unchanged
    2010→2020 but absent from ACS for an unrelated reason) is handled
    automatically: it appears in both crosswalk columns, its "successor" is
    itself, and it still fails the ACS join — so it falls into df_unrescued
    without any special-case logic needed here.

    Parameters
    ----------
    df_vintage : pd.DataFrame
        Rows classified "vintage" by diagnose_unmatched_tracts(), with
        "category" and "year" columns already dropped.
    df_acs : pd.DataFrame
        ACS analysis DataFrame already loaded in match_acs (fips11,
        median_hh_income, B19001_COLS, hh_total).
    crosswalk_path : str
        Absolute path to tab20_tract20_tract10_natl.txt.

    Returns
    -------
    tuple[pd.DataFrame, pd.DataFrame]
        (df_rescued, df_unrescued) — df_rescued has the same columns as a
        normally matched tract row (NFIP columns + imputed ACS columns);
        df_unrescued contains tracts whose successors all lack ACS data.
    """
    if df_vintage.empty:
        return df_vintage.iloc[0:0].copy(), df_vintage.copy()

    rel = pd.read_csv(
        crosswalk_path, sep="|", dtype=str,
        usecols=["GEOID_TRACT_10", "GEOID_TRACT_20", "AREALAND_PART"],
    )
    rel["GEOID_TRACT_10"] = rel["GEOID_TRACT_10"].str.zfill(11)
    rel["GEOID_TRACT_20"] = rel["GEOID_TRACT_20"].str.zfill(11)
    rel["AREALAND_PART"]  = rel["AREALAND_PART"].astype(float)

    vintage_fips = set(df_vintage["fips11"])
    sub = rel[rel["GEOID_TRACT_10"].isin(vintage_fips)].copy()

    acs_rescue_cols = [c for c in ["fips11", "median_hh_income"] + B19001_COLS + ["hh_total"]
                       if c in df_acs.columns]
    sub = sub.merge(
        df_acs[acs_rescue_cols].rename(columns={"fips11": "GEOID_TRACT_20"}),
        on="GEOID_TRACT_20",
        how="left",
    )

    sub_with_acs = sub[sub["median_hh_income"].notna()].copy()

    imputed_rows: list[dict[str, object]] = []
    for old_fips, grp in sub_with_acs.groupby("GEOID_TRACT_10"):
        row: dict[str, object] = {"fips11": old_fips}

        # Sum B19001 bracket counts across all matched successors.
        # Summing gives the combined income distribution of the merged geography —
        # which equals the original 2010 tract's distribution (same land area).
        b19001_counts = {col: float(grp[col].sum()) for col in B19001_COLS if col in grp.columns}
        for col, val in b19001_counts.items():
            row[col] = val
        if "hh_total" in grp.columns:
            row["hh_total"] = float(grp["hh_total"].sum())

        # Interpolate the median from the combined B19001 distribution.
        # This is exact within the grouped-data assumption and avoids the bias
        # of a weighted average of medians (median is not a linear operator).
        # Falls back to area-weighted average of successor medians only if
        # B19001 counts are missing or degenerate — or, for a subpopulation
        # median, always (rescue_from_brackets=False; see the docstring).
        median_interp = (_interpolate_median_from_b19001(b19001_counts)
                         if rescue_from_brackets else float("nan"))
        if np.isfinite(median_interp) and median_interp > 0:
            row["median_hh_income"] = median_interp
        else:
            total_area = grp["AREALAND_PART"].sum()
            w = (grp["AREALAND_PART"].to_numpy(dtype=float) / total_area
                 if total_area > 0 else np.ones(len(grp)) / len(grp))
            row["median_hh_income"] = float(np.dot(w, grp["median_hh_income"].to_numpy(dtype=float)))

        imputed_rows.append(row)

    if not imputed_rows:
        return df_vintage.iloc[0:0].copy(), df_vintage.copy()

    df_imputed    = pd.DataFrame(imputed_rows)
    rescuable     = set(df_imputed["fips11"])
    df_rescued    = (
        df_vintage[df_vintage["fips11"].isin(rescuable)]
        .copy()
        .merge(df_imputed, on="fips11", how="inner")
    )
    df_unrescued  = df_vintage[~df_vintage["fips11"].isin(rescuable)].copy()
    return df_rescued, df_unrescued


def match_acs(
    df_tract: pd.DataFrame,
    acs_path: str,
    raw_acs_income_path: str,
    year: int,
    attrition_log: AttritionLog,
    crosswalk_path: str = "",
    income_col: str = "median_hh_income",
    moe_col: str = "",
    rescue_from_brackets: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Step D: inner-join the tract aggregate with the ACS analysis file, applying
    the vintage crosswalk rescue. Returns the MATCHED tract file (NFIP premium
    stats + ACS median income + B19001 brackets); the FIAR ratios are NOT
    computed here — 09_SQ1_national.py reads this file and computes them.

    *income_col* names the ACS column to use as the FIAR denominator. It is
    RENAMED to median_hh_income immediately after loading, so everything below
    this point — the suppression drop, the crosswalk rescue, the merge, the
    output column order, and 09's sq1_core.compute_fiar_ratios — is written once
    and works for every income basis. The caller records which variable it
    actually was in the income_basis column.

    Tracts whose *income_col* is NaN are dropped from the ACS side BEFORE the
    match, so they leave through Step D's normal route and are classified by
    diagnose_unmatched_tracts() as "suppressed" (they do exist in the raw ACS
    extract) rather than silently entering the output with a NaN denominator.
    For B19013 this is a no-op: 06_acs_filters_applied.py Filter 1 already
    removed every NaN. For a subpopulation median it is the step that keeps the
    two samples honest — B25119's owner median is suppressed in ~3.2% of the
    tracts B19013 retains, and those sets are not nested in either direction
    (05_acs_quality_check.py CHECK 10).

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
        (df_matched, df_unmatched) — df_matched is the tract-level DataFrame
        with ACS income + B19001 brackets joined on (one row per matched or
        vintage-rescued tract, NO FIAR columns); df_unmatched is the classified
        output of diagnose_unmatched_tracts() (one row per dropped tract, with
        its "category" and "year").
    """
    # Load only the columns needed from ACS (all 50 states + DC), plus the
    # denominator's 90% MARGIN OF ERROR where the basis names one. The MOE is
    # carried, not used here: without it every downstream consumer treats the
    # tract income as measured exactly, which for a 5-year estimate on a small
    # tract it is not. It is renamed to a FIXED schema position (income_moe) and
    # the ACS column it came from is recorded beside it, so the column order is
    # basis-independent while the provenance stays unambiguous.
    acs_cols = ["fips11", income_col] + B19001_COLS + ["hh_total"]
    if moe_col:
        acs_cols.append(moe_col)
    df_acs = pd.read_parquet(acs_path, columns=acs_cols)
    if income_col != "median_hh_income":
        df_acs = df_acs.rename(columns={income_col: "median_hh_income"})
    if moe_col:
        df_acs = df_acs.rename(columns={moe_col: "income_moe"})
    else:
        df_acs["income_moe"] = float("nan")
    df_acs["income_moe_source_column"] = moe_col or "not available for this basis"

    # Drop tracts with no usable denominator before the match (see docstring).
    n_acs_before = len(df_acs)
    df_acs = df_acs[df_acs["median_hh_income"].notna()]
    n_income_suppressed = n_acs_before - len(df_acs)
    if n_income_suppressed:
        print(f"    ACS rows dropped for a suppressed {income_col}: "
              f"{n_income_suppressed:,} of {n_acs_before:,} "
              f"({n_income_suppressed / n_acs_before:.2%}). These leave via Step D "
              f"and are classified below.")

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
    df_tract["state_fips"]    = df_tract["fips11"].str[:2]
    # Derive propertyState deterministically from state_fips via the lookup
    # table (replaces the fragile MODE(propertyState) that was in the SQL).
    df_tract["propertyState"] = df_tract["state_fips"].map(FIPS_TO_STATE_ABBR)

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

    # Vintage crosswalk rescue: impute ACS income for retired 2010 tract codes
    # using the Census 2020↔2010 tract relationship file. Silently skipped if
    # the crosswalk file has not been downloaded (crosswalk_path empty or absent).
    df_rescued_vintage = pd.DataFrame()
    if crosswalk_path and os.path.exists(crosswalk_path):
        df_vintage_rows = (
            df_unmatched[df_unmatched["category"] == "vintage"]
            .drop(columns=["category", "year"])
        )
        df_rescued_vintage, df_unrescued_vintage = rescue_vintage_tracts(
            df_vintage_rows, df_acs, crosswalk_path, rescue_from_brackets
        )
        n_rescued   = len(df_rescued_vintage)
        n_unrescued = len(df_unrescued_vintage)
        n_vintage   = len(df_vintage_rows)
        pol_rescued = int(df_rescued_vintage["n_policies"].sum()) if n_rescued else 0
        method = ("median interpolated from the combined B19001 brackets"
                  if rescue_from_brackets
                  else "AREA-WEIGHTED AVERAGE of successor medians (biased; no "
                       "bracket table exists for this subpopulation)")
        print(f"    Vintage crosswalk rescue: {n_rescued:,} / {n_vintage:,} tracts recovered "
              f"({pol_rescued:,} policies); "
              f"{n_unrescued:,} tracts unrescuable (successors all absent from ACS).")
        if n_rescued:
            print(f"      Imputation method: {method}.")
        # Mark rescued tracts in df_unmatched with category "vintage_rescued" rather
        # than dropping them entirely — verify_vintage_orphan_hypothesis needs the full
        # vintage set (rescued + unrescued) to test the re-geocoding hypothesis, and
        # the figures script benefits from knowing which vintage tracts were resolved.
        if n_rescued:
            rescued_fips = set(df_rescued_vintage["fips11"])
            df_unmatched = df_unmatched.copy()
            df_unmatched.loc[df_unmatched["fips11"].isin(rescued_fips), "category"] = "vintage_rescued"
        # Log the rescue as a negative-removal entry so the attrition report's
        # per-filter rows and its Total line stay arithmetically consistent.
        if n_rescued:
            n_after_rescue = len(df_tract) + n_rescued
            attrition_log.append((
                "D_rescue",
                f"vintage crosswalk rescue ({n_rescued:,} tracts recovered)",
                -n_rescued,
                n_after_rescue,
            ))

    # Guard: duplicate fips11 in df_acs would silently multiply rows on merge.
    dup = df_acs["fips11"].duplicated().sum()
    if dup:
        raise ValueError(f"df_acs has {dup} duplicate fips11 values for year {year}")
    # Inner join is now safe (all remaining fips11 have an ACS match)
    df = df_tract.merge(df_acs, on="fips11", how="inner")

    # PROVENANCE OF THE DENOMINATOR, carried per tract rather than reconstructed
    # downstream from the unmatched CSV. A rescued tract's income is IMPUTED, not
    # read from ACS, and the imputation differs by basis: interpolated from the
    # combined B19001 brackets where a bracket table for the subpopulation exists,
    # and otherwise an area-weighted average of successor medians, which is biased
    # because the median is not linear. A cross-basis comparison that ignores this
    # measures the estimator as well as the denominator, so the flag has to travel
    # with the data (09e restricts to income_vintage_rescued == False to isolate
    # the denominator).
    df["income_vintage_rescued"] = False

    # Append rescued vintage tracts — they already carry imputed ACS columns
    # from rescue_vintage_tracts(), so they slot in alongside matched rows.
    if not df_rescued_vintage.empty:
        df_rescued_vintage = df_rescued_vintage.copy()
        df_rescued_vintage["income_vintage_rescued"] = True
        df = pd.concat([df, df_rescued_vintage], ignore_index=True)
    df["income_vintage_rescued"] = df["income_vintage_rescued"].astype(bool)

    # NOTE: the FIAR ratios (FIAR_median, FIAR_mean, the 16 FIAR_k) are NOT
    # computed here. df now carries median/mean premium and median_hh_income +
    # B19001 brackets; 09_SQ1_national.py reads this matched file and computes
    # the ratios there (that is the SQ1 FIAR calculation).
    return df, df_unmatched


# =============================================================
# OUTPUT COLUMN ORDER
# =============================================================

def _reorder_output(df: pd.DataFrame) -> pd.DataFrame:
    """Enforce canonical column order for the matched tract output parquet.
    No FIAR columns here — those are added downstream by 09_SQ1_national.py."""
    static_cols = [
        "fips11", "state_fips", "propertyState", "analysis_year",
        "n_policies", "mean_premium", "median_premium", "share_with_contents",
        "share_RR2", "median_hh_income",
    ]
    bracket_cols = B19001_COLS + ["hh_total"]
    ordered = static_cols + bracket_cols
    # Keep any extra columns at the end (e.g. ACS flag columns)
    extra = [c for c in df.columns if c not in ordered]
    return df[ordered + extra]


# =============================================================
# MAIN
# =============================================================

def main(allow_dirty: bool = False, force: bool = False) -> None:
    """
    Entry point: run Steps A–D for all years and write one output set per income
    basis — matched_tract_{BASIS}_{YEAR}.parquet plus the unmatched-tract
    classification and per-year sample counts. 09_SQ1_national.py reads the
    matched files and computes FIAR; no FIAR happens here.

    Steps A+B (in-force aggregation) and Step C (minimum-policies filter) are
    income-independent and therefore run ONCE per year; only Step D repeats per
    income basis. That ordering is what guarantees every basis describes the
    same NFIP sample, so a difference between two output sets can only come from
    the ACS join.
    """
    # Artefacts that correspond to no commit cannot support a
    # reproducibility claim; an input superseded by something it was
    # derived from produces numbers about a sample that no longer
    # exists. Both checked before any work.
    _started = time.time()
    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _git = core_io.require_clean_working_tree(_base, allow_dirty, "07_acs_nfip_match.py")
    _inputs = stage_inputs(_base)
    _declared = core_io.validate_inputs(_inputs, _base)
    _stale = core_io.assert_inputs_not_stale(_inputs, _base, force, "07_acs_nfip_match.py")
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

    # basis -> list of per-year unmatched frames, and basis -> year -> per-year
    # raw (Steps A+B) vs. final (Steps C+D) tract/policy counts. The latter feeds
    # the raw-vs-final reconciliation below and fiar_sample_counts_{basis}.csv,
    # so the SQ1 distribution and the attrition-flow figure never recompute the
    # raw in-force totals.
    unmatched_rows: dict[str, list[pd.DataFrame]] = {b: [] for b in INCOME_DEFINITIONS}
    sample_counts: dict[str, dict[int, dict[str, int]]] = {b: {} for b in INCOME_DEFINITIONS}

    for year in YEARS:
        print(f"\n{'=' * 70}")
        print(f"Analysis Year {year}")
        print(f"{'=' * 70}")

        df_tract_year = df_tracts_by_year[year].copy()
        n_start  = len(df_tract_year)
        n_policies_raw = int(df_tract_year["n_policies"].sum())
        attrition_log: AttritionLog = []
        df_tract = df_tract_year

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
        # Step D: ACS inner join (match), ONCE PER INCOME BASIS. Steps A-C
        # above are income-independent, so every basis starts from the same
        # df_tract and the same Step C attrition entry — copied per basis so
        # the reports do not accumulate across bases. FIAR ratios are computed
        # downstream in 09_SQ1_national.py from the files written here.
        # ------------------------------------------------------------------
        acs_path       = os.path.join(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=year))
        crosswalk_path = os.path.join(raw_dir, CROSSWALK_FILENAME)
        step_c_log: AttritionLog = list(attrition_log)

        for basis, spec in INCOME_DEFINITIONS.items():
            income_col = str(spec["acs_column"])
            print(f"\n{'-' * 70}")
            print(f"Step D — ACS join (match) | income basis {basis} "
                  f"({spec['acs_variable']}, {spec['description']})")
            print(f"{'-' * 70}")

            raw_acs_path = os.path.join(
                raw_dir, str(spec["raw_filename"]).format(year=year))
            basis_log: AttritionLog = list(step_c_log)

            df_matched, df_unmatched = match_acs(
                df_tract, acs_path, raw_acs_path, year, basis_log, crosswalk_path,
                income_col=income_col,
                moe_col=str(spec.get("moe_column", "")),
                rescue_from_brackets=bool(spec["rescue_from_brackets"]),
            )
            unmatched_rows[basis].append(df_unmatched)

            # Provenance: which ACS variable this file's median_hh_income IS.
            # Travels into fiar_tract_{basis}_{year}.parquet the same way
            # counting_unit does, so no consumer has to infer it from the name.
            df_matched = df_matched.copy()
            df_matched["income_basis"] = f"{basis} ({spec['acs_variable']})"

            # Print attrition report covering Steps C and D together
            print_attrition_report(basis_log, n_start, len(df_matched))

            # Tracts per state after ACS matching
            state_counts = (
                df_matched.groupby("propertyState")["fips11"]
                .count()
                .rename("n_tracts")
                .reset_index()
                .sort_values("n_tracts")
            )
            print(f"\n  Tracts retained per state after ACS matching "
                  f"({year}, {basis}):")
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

            # --------------------------------------------------------------
            # Save the matched tract file (shared upstream artifact; FIAR
            # ratios are added by 09_SQ1_national.py).
            # --------------------------------------------------------------
            filename    = MATCHED_TRACT_FILENAME_TMPL.format(basis=basis, year=year)
            df_out      = _reorder_output(df_matched)
            df_out.to_parquet(os.path.join(proc_dir, filename), index=False)
            print(f"\nSaved {len(df_out):,} tracts to {filename}")

            sample_counts[basis][year] = {
                "year":             year,
                "n_tracts_raw":     n_start,
                "n_policies_raw":   n_policies_raw,
                "n_tracts_final":   len(df_matched),
                "n_policies_final": int(df_matched["n_policies"].sum()),
            }

    # ------------------------------------------------------------------
    # Save unmatched-tract classification (Step D) and per-year raw-vs-final
    # sample counts, one file per income basis — persisted so the by-state
    # mismatch breakdown doesn't live only in console output.
    # ------------------------------------------------------------------
    unmatched_cols = ["year", "fips11", "state_fips", "propertyState", "n_policies", "category"]
    unmatched_by_basis: dict[str, pd.DataFrame] = {}
    for basis in INCOME_DEFINITIONS:
        df_unmatched_all = pd.concat(unmatched_rows[basis], ignore_index=True)
        unmatched_by_basis[basis] = df_unmatched_all
        unmatched_name = FIAR_UNMATCHED_FILENAME_TMPL.format(basis=basis)
        df_unmatched_all[unmatched_cols].to_csv(
            os.path.join(proc_dir, unmatched_name), index=False)
        print(f"\nSaved {len(df_unmatched_all):,} unmatched-tract rows to {unmatched_name}")

        counts_name = FIAR_SAMPLE_COUNTS_FILENAME_TMPL.format(basis=basis)
        pd.DataFrame([sample_counts[basis][y] for y in YEARS]).to_csv(
            os.path.join(proc_dir, counts_name), index=False)
        print(f"Saved per-year sample counts to {counts_name}")

    # Verify whether vintage-mismatch orphans confirm the re-geocoding
    # hypothesis. Run for the PRIMARY basis only: the vintage category is about
    # tract geography, which is identical across bases, so repeating this long
    # printout per basis would add noise rather than information.
    verify_vintage_orphan_hypothesis(unmatched_by_basis[PRIMARY_INCOME_BASIS])

    # Cross-basis summary: what the choice of denominator costs in sample size.
    print(f"\n{'=' * 70}")
    print(f"RETAINED SAMPLE BY INCOME BASIS")
    print(f"{'=' * 70}")
    print(f"  {'Basis':<16} {'Year':>6} {'Tracts':>10} {'Policies':>14} "
          f"{'vs. ' + PRIMARY_INCOME_BASIS:>18}")
    for basis in INCOME_DEFINITIONS:
        for y in YEARS:
            rec  = sample_counts[basis][y]
            ref  = sample_counts[PRIMARY_INCOME_BASIS][y]["n_tracts_final"]
            diff = rec["n_tracts_final"] - ref
            delta = "reference" if basis == PRIMARY_INCOME_BASIS else \
                    f"{diff:+,} ({100 * diff / ref:+.2f}%)"
            print(f"  {basis:<16} {y:>6} {rec['n_tracts_final']:>10,} "
                  f"{rec['n_policies_final']:>14,} {delta:>18}")

    # ------------------------------------------------------------------
    # Reconciliation: does a year-over-year change in the FIAR analysis
    # sample (final policies, post Steps C+D) reflect the underlying NFIP
    # book of business (raw policies, Steps A+B only), or is it introduced
    # by the Step C/D filters? Computed fresh every run — see the per-year
    # Step D unmatched-tract breakdown above for the mechanism if the sign
    # flips between raw and final.
    # ------------------------------------------------------------------
    if len(YEARS) > 1:
        counts = sample_counts[PRIMARY_INCOME_BASIS]
        y0, y1 = YEARS[0], YEARS[-1]
        raw0, fin0 = counts[y0]["n_policies_raw"], counts[y0]["n_policies_final"]
        raw1, fin1 = counts[y1]["n_policies_raw"], counts[y1]["n_policies_final"]
        raw_delta, fin_delta = raw1 - raw0, fin1 - fin0
        print(f"\n  Reconciliation — raw (Steps A+B) vs. final analysis sample "
              f"({y0}->{y1}, income basis {PRIMARY_INCOME_BASIS}):")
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

    print("\nScript finished.")

    # The provenance record. The printed report above says what happened,
    # for a human; it carries no digest, no git state and no environment,
    # so it cannot tie an artefact to a commit. This is the record that can.
    _manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="07_acs_nfip_match.py",
        base_dir=_base,
        input_paths=[i.path for i in _inputs if os.path.exists(i.path)],
        outputs=[core_io.project_relative(p, _base)
                 for p in sorted(glob.glob(os.path.join(
                     _base, PROCESSED_DATA_DIR, "matched_tract_*.parquet")))],
        runtime_seconds=time.time() - _started,
        git=_git,
        seed=None,          # this stage draws no randomness
        stale_inputs=_stale,
        extra={
            "role": "ACS x NFIP tract match (stage 07)",
            "declared_inputs": _declared,
            "config": {"years": list(YEARS), "income_bases": list(INCOME_DEFINITIONS)},
        },
    )
    _manifest_rel = core_io.write_manifest(
        os.path.join(_base, OUT_MANIFEST), _manifest, _base)
    print(f"  {'provenance manifest':<44} {_manifest_rel}")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(
        description="Match the ACS tract tables to the NFIP extract (stage 07).")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. Outputs "
                              "from such a run correspond to no commit and must not be "
                              "cited as reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than something "
                              "it was derived from. The manifest records which.")
    _args = _parser.parse_args()
    ALLOW_DIRTY = _args.allow_dirty
    FORCE_STALE = _args.force
    _tee = core_io.Tee(sys.stdout, os.path.join(BASE_DIR, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
