"""Download the ACS 5-year tract tables from the Census API.

The stage downloads the eight ACS 5-year tract tables of TABLE_DEFINITIONS
(B19013, B19001, B25003, B17001, B25091, B25119, B25032, B25118) for every
analysis year with a vintage of its own, for all 50 states and DC, and
writes one raw parquet per table and year. Tracts carry the 11-digit FIPS
code that joins them to the NFIP data. The stage also owns the ACS vintage
registry, which says which analysis years admit a level statistic.

Notes
-----
Run::

    python src/preprocessing/04_acs_data_load.py [--allow-dirty] [--force]
        [--tables B25032,B25118] [--allow-missing-states]

Run first in the ACS chain; re-run only to refresh the ACS data. It
declares no file input, so --force is accepted for a uniform command line
and changes nothing. The Census API key is CENSUS_API_KEY in the
gitignored config.py; the stage passes it to the API client and never
prints or writes it. On a dirty working tree it warns, and the manifest
records the commit and the changed files.

04b and 09f load this module for the download code, and 06 and 07 for
the vintage registry (acs_vintage_for, acs_level_is_valid).

Inputs:

No tracked file.

The Census API (api.census.gov), eight ACS 5-year tables per year.

Outputs:

data/raw/acs_B17001_<year>.parquet
    Read by 05, 06.
data/raw/acs_B19001_<year>.parquet
    Read by 05, 06.
data/raw/acs_B19013_<year>.parquet
    Read by 05, 06, 07, 09b.
data/raw/acs_B25003_<year>.parquet
    Read by 05, 06.
data/raw/acs_B25032_<year>.parquet
    Read by 05, 06.
data/raw/acs_B25091_<year>.parquet
    Read by 05, 06.
data/raw/acs_B25118_<year>.parquet
    Read by 05, 06.
data/raw/acs_B25119_<year>.parquet
    Read by 05, 06, 07, 09b.
output/tables/provenance/acs_data_load_manifest.json

The manifest lists only this stage's own files (own_outputs), not 04b's
B01001 and B03002 pulls in the same directory. The committed manifest
predates own_outputs and still lists them until the next ACS re-pull.

Log output/logs/acs_data_load.log.
"""

# #####################################################################
# 1  IMPORTS
# #####################################################################
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

# The repository root holds config.py; src/lib holds the shared modules and
# the other src/ folders hold the stages that load each other.
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO_ROOT)] + [str(REPO_ROOT / "src" / folder) for folder in
                                   ("lib", "preprocessing", "analysis", "figures",
                                    "validation")]

import argparse
import os
import sys
import time

# Provenance layer: files, hashes, git, console.
import core_io
from config import CENSUS_API_KEY, RAW_DATA_DIR

# YEARS comes from the run context, not from config, so a pass runs on its
# own pair. With FIA_PAIR unset it equals config.YEARS, values and list
# type, so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)


import pandas as pd

# Data and output root. It equals the repository root unless FIA_PAIR is
# set; then data/processed, output/tables and output/logs move under the
# pass tree, and main's `_base` still names the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 2  PROVENANCE
# #####################################################################
ANALYSIS_NAME: str = ("ACS table download: the raw tract tables the analysis sample is built from")
LOG_PATH: str = os.path.join("output", "logs", "acs_data_load.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "provenance",
                                 "acs_data_load_manifest.json")



def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """Return no file inputs, because the stage downloads from the API.

    An API endpoint and a key cannot be hashed or go stale. The manifest
    still records git state, environment and outputs, which ties the
    downloaded tables to a commit.

    Parameters
    ----------
    base_dir : str
        Repository root; unused.

    Returns
    -------
    list of core_io.StageInput
        An empty list.
    """
    return []
from collections.abc import Sequence
from typing import Any

# FIPS codes and state metadata for the 50 states and DC.
import us  # type: ignore[import-untyped]
from census import Census  # type: ignore[import-untyped]

# #####################################################################
# 3  CONSTANTS
# #####################################################################
# Census API sentinel values for suppressed or inapplicable estimates.
# Source: U.S. Census Bureau, "Notes on ACS Estimate and Annotation Values."
# https://www.census.gov/data/developers/data-sets/acs-1year/
#         notes-on-acs-estimate-and-annotation-values.html
SENTINEL_MAP = {
    -666666666: "suppressed_insufficient_obs",
    -999999999: "suppressed_small_geography",
    -888888888: "not_applicable",
    -222222222: "moe_insufficient_obs",
    -333333333: "moe_open_ended_interval",
    -555555555: "moe_not_applicable_controlled",
}

# Analysis year -> ACS 5-year vintage, named by its final year
# ("2023" = 2019-2023).
ACS_VINTAGE: dict[int, int] = {
    2023: 2023,   # ACS 2019–2023
    2024: 2024,   # ACS 2020–2024
}

# #####################################################################
# 4  THE 2025 DENOMINATOR RULE
# #####################################################################
# No ACS 5-year vintage ends in 2025 before December 2026, so 2025 has no
# covariates of its own. A change outcome (H6b, H2, H3) measures its
# covariates at the interval's baseline year, 2024 for 2024->2025, so the
# 2024 frame is a valid denominator for the 2025 change models. A level
# statistic (a FIAR level, H6a, H1) for 2025 would divide a 2025 premium by
# a 2024 income and is not a 2025 level.
#
# ACS_DENOMINATOR_REUSE[y] = v means: year y has no vintage of its own,
# vintage v may stand in as the denominator of change outcomes only, and no
# level statistic is valid for y. The reuse is registered per year, not
# inferred from a missing file, so that an absent vintage cannot silently
# produce a level statistic.
#
# Stage 04 downloads nothing for such a year and no stage writes an ACS frame
# for it (06 needs each year's own raw tables): the pass reads the primary
# tree's frame of vintage v. 07 sets fiar_level_valid = False on such rows
# (acs_level_is_valid); 09 refuses a level statistic for the year, and
# 09b-09e are primary-only and read 09's output (docs/decisions_sq2.md,
# D-G item 3).
ACS_DENOMINATOR_REUSE: dict[int, int] = {
    2025: 2024,   # ACS 2020–2024 stands in for the 2024→2025 change denominator
}


def acs_vintage_for(analysis_year: int, *, allow_reuse: bool = False) -> int:
    """Return the ACS 5-year vintage for an analysis year.

    The function raises on an unregistered year instead of defaulting,
    because a default would silently decide which income year a burden is
    divided by.

    Parameters
    ----------
    analysis_year : int
        Analysis year.
    allow_reuse : bool, default False
        Also accept a year of ACS_DENOMINATOR_REUSE and return the vintage
        that stands in for it. Callers that compute a level must leave it
        False.

    Returns
    -------
    int
        The ACS vintage (its final year).

    Raises
    ------
    ValueError
        If the year is a reuse year and `allow_reuse` is False, or if the
        year is not registered.
    """
    if analysis_year in ACS_VINTAGE:
        return ACS_VINTAGE[analysis_year]
    if analysis_year in ACS_DENOMINATOR_REUSE:
        if allow_reuse:
            return ACS_DENOMINATOR_REUSE[analysis_year]
        raise ValueError(
            f"analysis year {analysis_year} has no ACS vintage of its own: "
            f"vintage {ACS_DENOMINATOR_REUSE[analysis_year]} may stand in for "
            f"the denominator of a change outcome, but no level statistic is "
            f"valid for {analysis_year}. Pass allow_reuse=True only from a "
            f"change-based computation (docs/decisions_sq2.md, D-G item 3).")
    raise ValueError(
        f"analysis year {analysis_year} is not registered in ACS_VINTAGE "
        f"{sorted(ACS_VINTAGE)} or ACS_DENOMINATOR_REUSE "
        f"{sorted(ACS_DENOMINATOR_REUSE)}. Add it deliberately — this is not a "
        f"lookup that may default.")


def acs_level_is_valid(analysis_year: int) -> bool:
    """Check whether a level statistic may be computed for a year.

    Stage 07 writes the result into every row as `fiar_level_valid`. Stage
    09 refuses a level statistic when it is False; 09b-09e are
    primary-only and read 09's output.

    Parameters
    ----------
    analysis_year : int
        Analysis year.

    Returns
    -------
    bool
        True when the year has an ACS vintage of its own.
    """
    return analysis_year in ACS_VINTAGE


def acs_download_years(years: "Sequence[int]") -> list[int]:
    """Return the analysis years that stage 04 downloads.

    A reuse year is skipped: the Census has nothing to fetch for it, and a
    request would store the previous vintage under the reuse year's name.

    Parameters
    ----------
    years : sequence of int
        Analysis years of the run.

    Returns
    -------
    list of int
        The years registered in ACS_VINTAGE, in input order.
    """
    return [y for y in years if y in ACS_VINTAGE]

def own_outputs(out_dir: str) -> list[str]:
    """Return the raw files this stage writes that exist on disk.

    04b writes its B03002 and B01001 pulls to the same directory under the
    same naming, so the list is built from TABLE_DEFINITIONS, not a glob.

    Parameters
    ----------
    out_dir : str
        Directory of the raw ACS files.

    Returns
    -------
    list of str
        Sorted paths, one per table of TABLE_DEFINITIONS and year of YEARS.
    """
    paths = [os.path.join(out_dir, f"acs_{t}_{y}.parquet")
             for t in TABLE_DEFINITIONS for y in YEARS]
    return sorted(p for p in paths if os.path.exists(p))


# Variables to pull per table and their column labels. Suffix E is the
# estimate, M the margin of error (kept for QC).
TABLE_DEFINITIONS: dict[str, dict[str, Any]] = {

    "B19013": {
        "description": "Median Household Income",
        # EA/MA are the annotation columns of estimate and MOE. They detect
        # median- and median+: open-ended boundary values whose E column
        # holds a number left-censored at $2,499 or right-censored at
        # $250,001.
        "variables": ("NAME", "B19013_001E", "B19013_001M",
                      "B19013_001EA", "B19013_001MA"),
        "labels":    ("name", "median_hh_income", "median_hh_income_moe",
                      "median_hh_income_ea", "median_hh_income_ma"),
    },

    "B19001": {
        "description": "Household Income Distribution (16 bins)",
        "variables": (
            "NAME",
            "B19001_001E",                           # Total households
            "B19001_001M",                           # MOE of total, tract-level QC only
            "B19001_002E", "B19001_003E",            # < $10k, $10k–$15k
            "B19001_004E", "B19001_005E",            # $15k–$20k, $20k–$25k
            "B19001_006E", "B19001_007E",            # $25k–$30k, $30k–$35k
            "B19001_008E", "B19001_009E",            # $35k–$40k, $40k–$45k
            "B19001_010E", "B19001_011E",            # $45k–$50k, $50k–$60k
            "B19001_012E", "B19001_013E",            # $60k–$75k, $75k–$100k
            "B19001_014E", "B19001_015E",            # $100k–$125k, $125k–$150k
            "B19001_016E", "B19001_017E",            # $150k–$200k, $200k+
        ),
        "labels": (
            "name",
            "hh_total",
            "hh_total_moe",
            "hh_lt10k",    "hh_10k_15k",
            "hh_15k_20k",  "hh_20k_25k",
            "hh_25k_30k",  "hh_30k_35k",
            "hh_35k_40k",  "hh_40k_45k",
            "hh_45k_50k",  "hh_50k_60k",
            "hh_60k_75k",  "hh_75k_100k",
            "hh_100k_125k","hh_125k_150k",
            "hh_150k_200k","hh_200k_plus",
        ),
    },

    "B25003": {
        "description": "Tenure (owner vs. renter)",
        "variables": ("NAME", "B25003_001E", "B25003_002E", "B25003_003E"),
        "labels":    ("name", "tenure_total", "owner_occupied", "renter_occupied"),
    },

    "B17001": {
        "description": "Poverty Status",
        "variables": ("NAME", "B17001_001E", "B17001_002E"),
        "labels":    ("name", "poverty_total", "below_poverty"),
    },

    "B25091": {
        "description": "Mortgage Status and Monthly Housing Costs",
        # _001E = total owner-occupied units
        # _002E = with mortgage, _013E = without mortgage (free and clear)
        "variables": ("NAME", "B25091_001E", "B25091_002E", "B25091_013E"),
        "labels":    ("name", "owner_units_total", "with_mortgage", "without_mortgage"),
    },

    "B25119": {
        "description": "Median Household Income by Tenure",
        # Universe per api.census.gov/data/{2023,2024}/acs/acs5/groups/B25119.json:
        # "Occupied housing units", i.e. households, as for B19013. _001 = all
        # occupied units, _002 = owner occupied, _003 = renter occupied.
        # Each of the three medians can be top- or bottom-coded on its own, so
        # each gets its EA/MA columns. The labels differ from B19013's
        # median_hh_income, which stays the FIAR denominator.
        "variables": ("NAME",
                      "B25119_001E", "B25119_001M", "B25119_001EA", "B25119_001MA",
                      "B25119_002E", "B25119_002M", "B25119_002EA", "B25119_002MA",
                      "B25119_003E", "B25119_003M", "B25119_003EA", "B25119_003MA"),
        "labels":    ("name",
                      "median_hh_income_tenure_total",     "median_hh_income_tenure_total_moe",
                      "median_hh_income_tenure_total_ea",  "median_hh_income_tenure_total_ma",
                      "median_hh_income_owner",            "median_hh_income_owner_moe",
                      "median_hh_income_owner_ea",         "median_hh_income_owner_ma",
                      "median_hh_income_renter",           "median_hh_income_renter_moe",
                      "median_hh_income_renter_ea",        "median_hh_income_renter_ma"),
    },

    "B25032": {
        "description": "Tenure by Units in Structure (owner-occupied SFH stock)",
        # Checked by 05, read by no analysis stage. Universe per
        # api.census.gov/data/{2023,2024}/acs/acs5/groups/B25032.json, both
        # vintages: "Occupied housing units". Each variable was located by its
        # official label, listed here so that a renumbering in a later vintage
        # is visible:
        #
        #   B25032_001E  "Estimate!!Total:"
        #   B25032_002E  "Estimate!!Total:!!Owner-occupied housing units:"
        #   B25032_003E  "...!!Owner-occupied housing units:!!1, detached"
        #   B25032_004E  "...!!Owner-occupied housing units:!!1, attached"
        #   B25032_005E  "...!!2"                  _006E "...!!3 or 4"
        #   B25032_007E  "...!!5 to 9"             _008E "...!!10 to 19"
        #   B25032_009E  "...!!20 to 49"           _010E "...!!50 or more"
        #   B25032_011E  "...!!Mobile home"        _012E "...!!Boat, RV, van, etc."
        #
        # 05 checks owner_occ_sfh = owner_occ_sfh_detached +
        # owner_occ_sfh_attached (B25032_003E + B25032_004E); no analysis
        # stage reads it. The other eight owner categories let
        # 05_acs_quality_check.py assert that the ten add up to the owner
        # total, and let the structure boundary move without a
        # re-download. Only the two SFH components carry an MOE; 05 reports
        # how many are missing.
        "variables": ("NAME",
                      "B25032_001E", "B25032_002E",
                      "B25032_003E", "B25032_003M",
                      "B25032_004E", "B25032_004M",
                      "B25032_005E", "B25032_006E", "B25032_007E",
                      "B25032_008E", "B25032_009E", "B25032_010E",
                      "B25032_011E", "B25032_012E"),
        "labels":    ("name",
                      "structure_occupied_total", "owner_occ_structure_total",
                      "owner_occ_sfh_detached", "owner_occ_sfh_detached_moe",
                      "owner_occ_sfh_attached", "owner_occ_sfh_attached_moe",
                      "owner_occ_2", "owner_occ_3_4", "owner_occ_5_9",
                      "owner_occ_10_19", "owner_occ_20_49", "owner_occ_50plus",
                      "owner_occ_mobile", "owner_occ_boat_rv"),
    },

    "B25118": {
        "description": "Tenure by Household Income in the Past 12 Months",
        # 06 joins it into the ACS frame; no stage after 06 reads its columns.
        # Universe per the official group metadata, both vintages: "Occupied
        # housing units" (= households), split by tenure. Full title: "Tenure
        # by Household Income in the Past 12 Months (in {year}
        # Inflation-Adjusted Dollars)", so the inflation basis and vintage
        # match the B19001 pull.
        #
        # Official labels of the eleven owner-occupied categories, in bracket
        # order (05 asserts that they add up to the owner subtotal):
        #   _003E "Estimate!!Total:!!Owner occupied:!!Less than $5,000"
        #   _004E "$5,000 to $9,999"      _005E "$10,000 to $14,999"
        #   _006E "$15,000 to $19,999"    _007E "$20,000 to $24,999"
        #   _008E "$25,000 to $34,999"    _009E "$35,000 to $49,999"
        #   _010E "$50,000 to $74,999"    _011E "$75,000 to $99,999"
        #   _012E "$100,000 to $149,999"  _013E "$150,000 or more"
        #
        # Eleven categories against B19001's sixteen, with the top one opening
        # at $150,000, not $200,000, so any within-bracket interpolation on
        # them would carry more weight than on B19001.
        #
        # Owner-occupied households are not NFIP policyholders. B25118 is
        # closer to the owner-occupied policy population than B19001, but
        # nothing derived from it may be called policyholder income.
        "variables": ("NAME",
                      "B25118_001E", "B25118_002E", "B25118_002M",
                      "B25118_003E", "B25118_004E", "B25118_005E",
                      "B25118_006E", "B25118_007E", "B25118_008E",
                      "B25118_009E", "B25118_010E", "B25118_011E",
                      "B25118_012E", "B25118_013E"),
        "labels":    ("name",
                      "tenure_income_total", "owner_hh_total", "owner_hh_total_moe",
                      "owner_hh_lt5k", "owner_hh_5k_10k", "owner_hh_10k_15k",
                      "owner_hh_15k_20k", "owner_hh_20k_25k", "owner_hh_25k_35k",
                      "owner_hh_35k_50k", "owner_hh_50k_75k", "owner_hh_75k_100k",
                      "owner_hh_100k_150k", "owner_hh_150k_plus"),
    },
}

# us.states.STATES excludes DC and the territories, so DC is appended.
ALL_STATES = us.states.STATES + [us.states.DC]

# Columns that stay strings.
NON_NUMERIC_COLS = {"name", "fips11", "state_fips", "county_fips", "tract_fips", "state_abbr"}


# #####################################################################
# 5  HELPERS
# #####################################################################

def handle_sentinels(df: pd.DataFrame) -> pd.DataFrame:
    """Replace Census sentinel values with NaN and add _flag columns.

    A median column with an EA annotation column (B19013's
    median_hh_income, B25119's three tenure medians) can hold a valid
    estimate censored at an open-ended interval. That value is kept, and
    the EA annotation goes into the _flag column.

    Parameters
    ----------
    df : pandas.DataFrame
        One ACS table after numeric conversion; modified in place.

    Returns
    -------
    pandas.DataFrame
        The table with sentinels replaced and one _flag column per numeric
        column.
    """
    numeric_cols = [
        col for col in df.columns
        if col not in NON_NUMERIC_COLS
        and col not in {"analysis_year", "acs_vintage"}
        and not col.endswith("_ea") and not col.endswith("_ma")
    ]

    for col in numeric_cols:
        flag_col = col + "_flag"
        df[flag_col] = None
        for sentinel_val, flag_label in SENTINEL_MAP.items():
            mask = df[col] == sentinel_val
            df.loc[mask, flag_col] = flag_label
        df[col] = df[col].replace(list(SENTINEL_MAP.keys()), float("nan"))

    # Open-ended boundary flag, one pass per EA annotation column.
    # Source: ACS Subject Definitions, "Derived Measures — Median."
    #
    # The annotation string is copied verbatim, so no jam-value vocabulary is
    # hardcoded; print_annotation_values reports which strings occur.
    #
    # The mask requires a surviving estimate. A non-null EA on a NaN estimate
    # means suppressed (EA = "-"), and the sentinel loop has already written
    # the specific reason, which the annotation must not overwrite. This pass
    # adds the case the sentinel loop cannot see: a valid but censored value.
    for ea_col in [c for c in df.columns if c.endswith("_ea")]:
        value_col = ea_col[:-len("_ea")]
        flag_col  = value_col + "_flag"
        if value_col not in df.columns or flag_col not in df.columns:
            continue
        ea_mask = df[ea_col].notna() & df[value_col].notna()
        df.loc[ea_mask, flag_col] = df.loc[ea_mask, ea_col]

    return df


def print_suppression_summary(df: pd.DataFrame) -> None:
    """Print each flag reason with its count and share, per _flag column.

    Parameters
    ----------
    df : pandas.DataFrame
        One ACS table after `handle_sentinels`.
    """
    flag_cols = [col for col in df.columns if col.endswith("_flag")]
    for fcol in flag_cols:
        counts = df[fcol].value_counts(dropna=True)
        if not counts.empty:
            print(f"  {fcol}:")
            for reason, n in counts.items():
                print(f"    {reason}: {n:,} ({n / len(df):.1%})")


def print_annotation_values(df: pd.DataFrame) -> None:
    """Print the distinct non-null values and counts of each _ea/_ma column.

    `handle_sentinels` copies EA strings verbatim, so this output records
    which jam-value strings the pulled vintage uses.

    Parameters
    ----------
    df : pandas.DataFrame
        One ACS table.
    """
    annot_cols = [c for c in df.columns if c.endswith("_ea") or c.endswith("_ma")]
    if not annot_cols:
        return

    print("  Annotation values (_ea / _ma), distinct non-null:")
    for acol in annot_cols:
        counts = df[acol].value_counts(dropna=True)
        if counts.empty:
            print(f"    {acol}: (no non-null values)")
            continue
        print(f"    {acol}:")
        for value, n in counts.items():
            print(f"      {value!r}: {n:,} ({n / len(df):.2%})")


def compare_tract_coverage(out_dir: str) -> None:
    """Print the B19013 tract sets of the two analysis years and their difference.

    Both vintages use 2020 tract boundaries, so a difference means a
    boundary update or a newly tabulated tract. The function does nothing
    unless the run has exactly two years.

    Parameters
    ----------
    out_dir : str
        Directory of the raw ACS files.
    """
    if len(YEARS) != 2:
        return

    # B19013 is the reference because it is the FIAR denominator;
    # compare_table_coverage checks the other tables against it.
    ref_table = "B19013"
    y1, y2 = sorted(YEARS)

    path_y1 = os.path.join(out_dir, f"acs_{ref_table}_{y1}.parquet")
    path_y2 = os.path.join(out_dir, f"acs_{ref_table}_{y2}.parquet")

    if not (os.path.exists(path_y1) and os.path.exists(path_y2)):
        print("\nWARNING: Cannot compare tract coverage — one or both parquet files not found.")
        return

    fips_y1 = set(pd.read_parquet(path_y1, columns=["fips11"])["fips11"].astype(str))
    fips_y2 = set(pd.read_parquet(path_y2, columns=["fips11"])["fips11"].astype(str))

    only_y1 = sorted(fips_y1 - fips_y2)
    only_y2 = sorted(fips_y2 - fips_y1)
    in_both = fips_y1 & fips_y2

    print(f"\n{'=' * 60}")
    print(f"TRACT COMPARISON: {y1} vs. {y2} (using {ref_table})")
    print(f"{'=' * 60}")
    print(f"  Tracts in {y1} only:     {len(only_y1):>6,}")
    print(f"  Tracts in {y2} only:     {len(only_y2):>6,}")
    print(f"  Tracts in both:          {len(in_both):>6,}")

    if only_y1:
        print(f"\n  FIPS codes only in {y1}:")
        for fips in only_y1:
            print(f"    {fips}  (state FIPS: {fips[:2]})")

    if only_y2:
        print(f"\n  FIPS codes only in {y2}:")
        for fips in only_y2:
            print(f"    {fips}  (state FIPS: {fips[:2]})")

    if not only_y1 and not only_y2:
        print("\n  Tract coverage is identical across both vintages.")
    # Known difference: FIPS 36111954401 appears only in 2024.


def compare_table_coverage(out_dir: str) -> None:
    """Print, per year, each table's tract set against B19013's.

    Every table uses the same geography request, but identical coverage
    is not guaranteed, e.g. for B25119, whose tenure medians are
    suppressed more often; this check concerns rows only. A table that
    misses B19013 tracts would drop them from the sample in 06's inner
    join. Coverage concerns which tracts have a row, not whether its
    estimate is suppressed.

    Parameters
    ----------
    out_dir : str
        Directory of the raw ACS files.
    """
    ref_table = "B19013"
    other_tables = [t for t in TABLE_DEFINITIONS if t != ref_table]

    print(f"\n{'=' * 60}")
    print(f"TRACT COVERAGE vs. {ref_table}, per analysis year")
    print(f"{'=' * 60}")

    for analysis_year in YEARS:
        ref_path = os.path.join(out_dir, f"acs_{ref_table}_{analysis_year}.parquet")
        if not os.path.exists(ref_path):
            print(f"\n  {analysis_year}: SKIPPED — acs_{ref_table}_{analysis_year}.parquet not "
                  f"found.")
            continue
        ref_fips = set(pd.read_parquet(ref_path, columns=["fips11"])["fips11"].astype(str))

        print(f"\n  Analysis year {analysis_year} — {ref_table}: {len(ref_fips):,} tracts")
        for table_id in other_tables:
            path = os.path.join(out_dir, f"acs_{table_id}_{analysis_year}.parquet")
            if not os.path.exists(path):
                print(f"    {table_id}: SKIPPED — file not found.")
                continue
            fips = set(pd.read_parquet(path, columns=["fips11"])["fips11"].astype(str))
            missing = ref_fips - fips
            extra   = fips - ref_fips
            verdict = "identical" if not missing and not extra else "DIFFERS"
            print(f"    {table_id}: {len(fips):>7,} tracts | "
                  f"missing vs. {ref_table}: {len(missing):>5,} | "
                  f"extra: {len(extra):>5,} | {verdict}")
            for label, diff in (("missing", missing), ("extra", extra)):
                if diff:
                    examples = ", ".join(sorted(diff)[:5])
                    print(f"      example {label} fips11 (max 5): {examples}")


# #####################################################################
# 6  MAIN LOOP
# #####################################################################

def fetch_state_table(
    dataset: Any,
    state: Any,
    table_def: dict[str, Any],
    analysis_year: int,
    acs_vintage: int,
) -> pd.DataFrame | None:
    """Pull one ACS table for all tracts of one state.

    A failed state does not stop the loop over the others; the caller
    decides whether a table with missing states may be saved.

    Parameters
    ----------
    dataset : Any
        Census acs5 client.
    state : Any
        State object of the `us` library.
    table_def : dict
        One entry of TABLE_DEFINITIONS.
    analysis_year : int
        Analysis year stamped into the rows.
    acs_vintage : int
        ACS vintage requested from the API.

    Returns
    -------
    pandas.DataFrame or None
        One row per tract with labelled columns, fips11, state_abbr,
        analysis_year and acs_vintage; None when the API returned nothing
        or raised, after printing a warning.
    """
    try:
        # The Census API does not serve national tract pulls, so the request
        # asks for every tract of one state.
        raw: list[dict[str, Any]] = dataset.get(
            table_def["variables"],
            {"for": "tract:*", "in": f"state:{state.fips}"},
            year=acs_vintage,
        )

        if not raw:
            print(f"  WARNING: No data returned for {state.abbr}")
            return None

        df_state = pd.DataFrame(raw)

        rename_map = dict(zip(table_def["variables"], table_def["labels"], strict=True))
        rename_map["state"]  = "state_fips"
        rename_map["county"] = "county_fips"
        rename_map["tract"]  = "tract_fips"
        df_state = df_state.rename(columns=rename_map)

        # 11-digit FIPS: state (2) + county (3) + tract (6).
        df_state["fips11"] = (
            df_state["state_fips"].astype(str).str.zfill(2) +
            df_state["county_fips"].astype(str).str.zfill(3) +
            df_state["tract_fips"].astype(str).str.zfill(6)
        )
        df_state["state_abbr"]    = state.abbr
        df_state["analysis_year"] = analysis_year
        df_state["acs_vintage"]   = acs_vintage

        print(f"  {state.abbr}: {len(df_state):,} tracts")
        return df_state

    except Exception as e:
        # Log and continue: the loop collects every failed state, and
        # run_downloads decides whether the table may be saved without them.
        print(f"  ERROR {state.abbr}: {e}")
        return None


def convert_numeric_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Convert the estimate and MOE columns from API strings to numbers.

    Sentinel values parse as valid integers and survive this step;
    `handle_sentinels` replaces them. errors="coerce" only turns
    unparsable strings into NaN.

    Parameters
    ----------
    df : pandas.DataFrame
        One ACS table as fetched; modified in place.

    Returns
    -------
    pandas.DataFrame
        The table with numeric estimate and MOE columns.
    """
    for col in df.columns:
        if col in NON_NUMERIC_COLS or col in {"analysis_year", "acs_vintage"}:
            continue
        if col.endswith("_ea") or col.endswith("_ma"):
            continue  # annotation columns are categorical strings
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def save_table(df: pd.DataFrame, output_path: str) -> None:
    """Write one national table to parquet and print a save summary.

    Parameters
    ----------
    df : pandas.DataFrame
        The table over all states.
    output_path : str
        Path of the parquet file to write.
    """
    df.to_parquet(output_path, index=False)

    print(f"\n  Saved: {os.path.basename(output_path)}")
    print(f"  Total tracts:   {len(df):>10,}")
    print(f"  States covered: {df['state_abbr'].nunique():>10,}")
    print(f"  File size:      {os.path.getsize(output_path) / 1e6:>9.1f} MB")


def download_table_for_vintage(
    table: str,
    vintage: int,
    states: "Sequence[Any]",
    out_path: str,
    api_key: str | None = None,
    *,
    analysis_year: int | None = None,
    dataset: Any = None,
    allow_missing_states: bool = False,
) -> list[str] | None:
    """Download one table of TABLE_DEFINITIONS for one ACS 5-year vintage.

    The function fetches every state, converts the columns, replaces
    sentinels and saves the table. It reads neither YEARS nor the vintage
    registry: the caller names the vintage.

    Parameters
    ----------
    table : str
        ACS table id, a key of TABLE_DEFINITIONS.
    vintage : int
        ACS 5-year vintage to request.
    states : sequence of Any
        State objects of the `us` library.
    out_path : str
        Path of the parquet file to write.
    api_key : str or None, optional
        Census API key used when `dataset` is None; config's
        CENSUS_API_KEY when None. No current caller passes it.
    analysis_year : int or None, optional
        Year stamped into the table and printed; `vintage` when None.
    dataset : Any, optional
        Open Census acs5 client; opened from `api_key` when None.
    allow_missing_states : bool, default False
        Save the table although some states returned no data.

    Returns
    -------
    list of str or None
        Abbreviations of the states that returned no data (empty on a
        complete download); None when no state returned data and nothing
        was saved.

    Raises
    ------
    SystemExit
        If some states returned no data and `allow_missing_states` is
        False.
    """
    table_def = TABLE_DEFINITIONS[table]
    if analysis_year is None:
        analysis_year = vintage
    if dataset is None:
        dataset = Census(api_key if api_key is not None else CENSUS_API_KEY).acs5
    print(f"\nLoading {table} ({table_def['description']}) "
          f"— ACS {vintage} — analysis year {analysis_year}")

    state_frames = []
    missing_here: list[str] = []
    for state in states:
        df_state = fetch_state_table(dataset, state, table_def,
                                     analysis_year, vintage)
        if df_state is None:
            missing_here.append(state.abbr)
        else:
            state_frames.append(df_state)

    if not state_frames:
        print(f"  ERROR: No data collected for {table} "
              f"{analysis_year} — skipping save.")
        return None
    if missing_here:
        what = (f"{table} {analysis_year}: {len(missing_here)} of "
                f"{len(states)} states returned no data "
                f"({', '.join(missing_here)})")
        if not allow_missing_states:
            raise SystemExit(
                f"[04_acs_data_load.py] refusing to save {what}. A national "
                f"table without them would be read downstream as complete. "
                f"Re-run (the Census API failure is usually transient), or "
                f"pass --allow-missing-states to save it anyway; the manifest "
                f"then records the missing states.")
        print(f"  WARNING: saving {what} (--allow-missing-states)")

    df_all = pd.concat(state_frames, ignore_index=True)
    df_all = convert_numeric_columns(df_all)
    df_all = handle_sentinels(df_all)
    print_suppression_summary(df_all)
    print_annotation_values(df_all)

    save_table(df_all, out_path)
    return missing_here


def run_downloads(c: Census, out_dir: str,
                  tables: "tuple[str, ...] | None" = None,
                  allow_missing_states: bool = False) -> dict[str, list[str]]:
    """Run the download loop over years, tables and states.

    Parameters
    ----------
    c : Census
        Authenticated Census API client.
    out_dir : str
        Absolute path of the directory for the parquet files.
    tables : tuple of str or None, optional
        Table ids to download; every table of TABLE_DEFINITIONS when None.
        The restriction lets a new table be added without rewriting the
        raw files that frozen results were computed from.
    allow_missing_states : bool, default False
        Save a table although some states returned no data. Otherwise the
        run stops with SystemExit and writes nothing for that table.

    Returns
    -------
    dict
        Missing state abbreviations keyed by "<table_id> <analysis_year>",
        for every table saved without some states; empty on a complete run.

    Raises
    ------
    ValueError
        If `tables` names an unknown table id.
    """
    print(f"States to process: {len(ALL_STATES)}")
    if tables is not None:
        unknown = [t for t in tables if t not in TABLE_DEFINITIONS]
        if unknown:
            raise ValueError(f"unknown ACS table id(s): {unknown}. "
                             f"Known: {sorted(TABLE_DEFINITIONS)}")
        print(f"Restricted to tables: {', '.join(tables)} "
              f"(the remaining raw files are left untouched)")

    download_years = acs_download_years(YEARS)
    skipped = [y for y in YEARS if y not in download_years]
    if skipped:
        print(f"Skipping {skipped}: no ACS vintage of its own; the denominator "
              f"reuses {[ACS_DENOMINATOR_REUSE[y] for y in skipped]} "
              f"(change outcomes only, no level statistic).")

    missing: dict[str, list[str]] = {}
    for analysis_year in download_years:
        acs_vintage = acs_vintage_for(analysis_year)
        dataset: Any = c.acs5  # 5-year estimates

        for table_id in TABLE_DEFINITIONS:
            if tables is not None and table_id not in tables:
                continue
            missing_here = download_table_for_vintage(
                table_id, acs_vintage, ALL_STATES,
                os.path.join(out_dir, f"acs_{table_id}_{analysis_year}.parquet"),
                analysis_year=analysis_year, dataset=dataset,
                allow_missing_states=allow_missing_states)
            if missing_here:
                missing[f"{table_id} {analysis_year}"] = missing_here
    return missing


def main(allow_dirty: bool = False, force: bool = False,
         tables: "tuple[str, ...] | None" = None,
         allow_missing_states: bool = False) -> None:
    """Download the tables, compare their tract coverage and write the manifest.

    Parameters
    ----------
    allow_dirty : bool, default False
        Mark the run as deliberately dirty in the manifest; the run is not refused.
    force : bool, default False
        Accepted for the shared command line; changes nothing.
    tables : tuple of str or None, optional
        Table ids to download; all when None.
    allow_missing_states : bool, default False
        Save a table although some states returned no data; the manifest
        records the missing states.
    """
    # Outputs of no commit cannot support a reproducibility claim, and a
    # stale input describes a sample that no longer exists; both are checked
    # before any work.
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    _started = time.time()
    _base = os.fspath(REPO_ROOT)
    _git = core_io.require_clean_working_tree(_base, allow_dirty, "04_acs_data_load.py")
    _inputs = stage_inputs(_base)
    _declared = core_io.validate_inputs(_inputs, _base)
    # The shared staleness guard; with no declared inputs it returns [].
    _stale = core_io.assert_inputs_not_stale(_inputs, _base, force,
                                             "04_acs_data_load.py")
    out_dir  = os.path.join(_base, RAW_DATA_DIR)
    os.makedirs(out_dir, exist_ok=True)

    c = Census(CENSUS_API_KEY)

    print("Script started.")
    missing = run_downloads(c, out_dir, tables, allow_missing_states)
    compare_tract_coverage(out_dir)
    compare_table_coverage(out_dir)
    print("\nScript finished.")

    # The printed report has no digest, git state or environment; the
    # manifest ties the outputs to a commit.
    _manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="04_acs_data_load.py",
        base_dir=_base,
        input_paths=[i.path for i in _inputs if os.path.exists(i.path)],
        outputs=[core_io.project_relative(p, _base) for p in own_outputs(out_dir)],
        runtime_seconds=time.time() - _started,
        git=_git,
        seed=None,          # this stage draws no randomness
        stale_inputs=_stale,
        extra={
            "role": "ACS raw-table download (stage 04)",
            "declared_inputs": _declared,
            "config": {"years": list(YEARS), "api": "Census ACS 5-year"},
            # Present only when --allow-missing-states saved an incomplete table.
            **({"missing_states": missing} if missing else {}),
        },
    )
    _manifest_rel = core_io.write_manifest(
        os.path.join(RUN_ROOT, OUT_MANIFEST), _manifest, _base)
    print(f"  {'provenance manifest':<44} {_manifest_rel}")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(
        description="Download the raw ACS tract tables (stage 04).")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="mark the run as deliberately dirty in the manifest; the "
                              "run is not refused. Results from such a run correspond to no "
                              "commit and must not be cited as reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="accepted for a uniform command line; this stage declares "
                              "no file inputs, so no input can be stale and the flag "
                              "changes nothing.")
    _parser.add_argument("--tables", default=None,
                         help="comma-separated ACS table ids to download (default: all). "
                              "Use this when adding a table: the raw files of the tables "
                              "not named are left exactly as they are, so frozen results "
                              "keep the inputs they were computed from.")
    _parser.add_argument("--allow-missing-states", action="store_true",
                         help="save a national table even though some states returned "
                              "no data (default: refuse). The manifest records which.")
    _args = _parser.parse_args()
    _tables = (tuple(t.strip() for t in _args.tables.split(",") if t.strip())
               if _args.tables else None)
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force, tables=_tables,
             allow_missing_states=_args.allow_missing_states)
    finally:
        sys.stdout = _orig
        _tee.close()
