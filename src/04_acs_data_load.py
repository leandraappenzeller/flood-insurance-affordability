"""04_acs_data_load.py - download the ACS tract tables from the Census API

PURPOSE   Downloads the eight ACS 5-year tract tables for every analysis year,
          all 50 states + DC, and owns the ACS vintage registry (which
          analysis years have a level statistic at all - the 2025 rule).
INPUTS    (no file of the repository tree)
            the Census API (api.census.gov), eight ACS 5-year tables per year
OUTPUTS   data/raw/acs_B17001_<year>.parquet  -> 05, 06, 13
          data/raw/acs_B19001_<year>.parquet  -> 05, 06, 13
          data/raw/acs_B19013_<year>.parquet  -> 05, 06, 07, 09b, 13
          data/raw/acs_B25003_<year>.parquet  -> 05, 06, 13
          data/raw/acs_B25032_<year>.parquet  -> 05, 06
          data/raw/acs_B25091_<year>.parquet  -> 05, 06, 13
          data/raw/acs_B25118_<year>.parquet  -> 05, 06
          data/raw/acs_B25119_<year>.parquet  -> 05, 06, 07, 09b
          output/tables/provenance/acs_data_load_manifest.json
            its manifest's /outputs globs data/raw/acs_*.parquet and so also lists 04b's B01001 and
            B03002 pulls until 04's next run (D4.6-3, fixed in D4.8: own_outputs); they are 04b's
            entries
            log output/logs/acs_data_load.log
RUN       python src/04_acs_data_load.py [--allow-dirty] [--force] [--tables ...]
          [--allow-missing-states]
          --force is accepted for a uniform command line; the stage has no file
          inputs, so it has no effect (F-28).
CONTENTS   1 IMPORTS                                 (imports)
           2 PROVENANCE                              ANALYSIS_NAME
           3 CONSTANTS                               SENTINEL_MAP
           4 THE 2025 DENOMINATOR RULE               ACS_DENOMINATOR_REUSE
           5 HELPERS                                 handle_sentinels
           6 MAIN LOOP                               fetch_state_table
CONTRACT  The Census API key is CENSUS_API_KEY in the gitignored config.py;
          it is passed to the API client and never printed or written.
          04b, 06 and 07 load this module (04b for the API idiom; 06 and 07
          for the vintage registry, acs_level_is_valid).
REGISTER  F-28; PASS-1 (the 2025 denominator rule); D4.4

Tables loaded:
  B19013 — Median Household Income
  B19001 — Household Income Distribution (16 bins)
  B25003 — Tenure (owner vs. renter)
  B17001 — Poverty Status
  B25091 — Mortgage Status and Monthly Housing Costs
  B25119 — Median Household Income by Tenure
  B25032 — Tenure by Units in Structure     (owner-occupied SFH stock)
  B25118 — Tenure by Household Income       (owner-occupied income brackets)

ACS vintage mapping:
  Analysis year 2023 → ACS 5-Year 2019–2023
  Analysis year 2024 → ACS 5-Year 2020–2024

Geographic unit: Census tract (joins to NFIP via 11-digit FIPS code)

Run this script once. Re-run only if you need to refresh ACS data.
"""

# #####################################################################
# 1  IMPORTS
# #####################################################################
import argparse
import os
import sys
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import CENSUS_API_KEY, RAW_DATA_DIR

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# The neutral provenance layer - files, hashes, git, console.
import core_io

# YEARS comes from the RUN CONTEXT, not from config, so a pass runs on its own
# pair. With FIA_PAIR unset this is exactly `config.YEARS` — same values, same
# list type — so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)


import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 2  PROVENANCE
# #####################################################################
ANALYSIS_NAME: str = ("ACS table download: the raw tract tables the analysis sample is built from")
LOG_PATH: str = os.path.join("output", "logs", "acs_data_load.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "provenance",
                                 "acs_data_load_manifest.json")



def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """No file inputs: this stage DOWNLOADS from the Census API.

    The empty list is the honest declaration. Its inputs are an API
    endpoint and a key, neither of which is a file that can be hashed or
    go stale against something in this repository. The manifest still
    records git state, environment and the outputs, which is what ties
    the downloaded tables to a commit; what it cannot record is a digest
    of an input that never existed on disk.
    """
    return []
from collections.abc import Sequence
from typing import Any

# provides FIPS codes and state metadata for all 50 states + DC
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

# Maps each analysis year to the corresponding ACS 5-year estimate vintage.
# ACS 5-year estimates are named by their final year (e.g. "2023" = 2019–2023).
ACS_VINTAGE: dict[int, int] = {
    2023: 2023,   # ACS 2019–2023
    2024: 2024,   # ACS 2020–2024
}

# #####################################################################
# 4  THE 2025 DENOMINATOR RULE
# #####################################################################
# No ACS 5-year vintage ends in 2025 before December 2026, so 2025 has no
# covariates of its own. That is a hard fact about the data, not a gap to be
# filled, and it splits cleanly in two:
#
#   a CHANGE outcome (H6b, H2, H3) is a difference between two NFIP snapshots.
#   Its covariates are measured at the interval's BASELINE year, which for
#   2024→2025 is 2024 — a year that does have a vintage. The 2024 frame is
#   therefore a legitimate DENOMINATOR for the 2025 change models.
#
#   a LEVEL statistic (a FIAR level, H6a, H1) for 2025 would divide a 2025
#   premium by a 2024 income. That is not a 2025 level and must not be produced,
#   however easy it is to compute.
#
# So the reuse is registered EXPLICITLY, per year, rather than inferred from a
# missing file — an absent vintage silently defaulting to the previous one is
# exactly how a level statistic nobody sanctioned would appear in a table.
#
#   ACS_DENOMINATOR_REUSE[y] = v   means: analysis year `y` has NO vintage of
#   its own; vintage `v` may stand in for the DENOMINATOR OF CHANGE-BASED
#   OUTCOMES ONLY, and NO LEVEL STATISTIC IS VALID FOR YEAR `y`.
#
# Stage 04 downloads nothing for such a year; stage 06 writes the frame with
# `acs_vintage_reused = True` and `acs_vintage_source = v`; stage 07 marks every
# such row `fiar_level_valid = False`; stages 09/09b–09e refuse to compute a
# level statistic for it. See docs/decisions_sq2.md D-G item 3.
ACS_DENOMINATOR_REUSE: dict[int, int] = {
    2025: 2024,   # ACS 2020–2024 stands in for the 2024→2025 change denominator
}


def acs_vintage_for(analysis_year: int, *, allow_reuse: bool = False) -> int:
    """The ACS 5-year vintage for *analysis_year*.

    RAISES on an unregistered year rather than defaulting to anything. A default
    here would be a silent decision about which income year a burden is divided
    by, taken by a `dict.get` instead of by the author.

    `allow_reuse=True` additionally accepts a year registered in
    ACS_DENOMINATOR_REUSE and returns the vintage that stands in for it. Callers
    that compute a LEVEL must leave it False, which is why False is the default:
    the safe answer is the one you get by not thinking about it.
    """
    if analysis_year in ACS_VINTAGE:
        return ACS_VINTAGE[analysis_year]
    if analysis_year in ACS_DENOMINATOR_REUSE:
        if allow_reuse:
            return ACS_DENOMINATOR_REUSE[analysis_year]
        raise ValueError(
            f"analysis year {analysis_year} has no ACS vintage of its own: "
            f"vintage {ACS_DENOMINATOR_REUSE[analysis_year]} may stand in for "
            f"the DENOMINATOR of a change outcome, but no LEVEL statistic is "
            f"valid for {analysis_year}. Pass allow_reuse=True only from a "
            f"change-based computation (docs/decisions_sq2.md, D-G item 3).")
    raise ValueError(
        f"analysis year {analysis_year} is not registered in ACS_VINTAGE "
        f"{sorted(ACS_VINTAGE)} or ACS_DENOMINATOR_REUSE "
        f"{sorted(ACS_DENOMINATOR_REUSE)}. Add it deliberately — this is not a "
        f"lookup that may default.")


def acs_level_is_valid(analysis_year: int) -> bool:
    """Whether a LEVEL statistic may be computed for *analysis_year*.

    False exactly for the reuse years. Read by stage 07 (which writes it into
    every row as `fiar_level_valid`) and by the SQ1 stages (which refuse).
    """
    return analysis_year in ACS_VINTAGE


def acs_download_years(years: "Sequence[int]") -> list[int]:
    """The subset of *years* that stage 04 actually downloads.

    A reuse year is skipped: there is nothing at the Census to fetch for it, and
    asking would return the previous vintage under a 2025 filename, which is the
    confusion this registry exists to prevent.
    """
    return [y for y in years if y in ACS_VINTAGE]

def own_outputs(out_dir: str) -> list[str]:
    """The raw files THIS stage writes and finds on disk: one per table of
    TABLE_DEFINITIONS and analysis year. D4.8 (D4.6-3): the manifest listed
    every data/raw/acs_*.parquet and so claimed 04b's B03002 and B01001 pulls,
    which share the directory and the naming."""
    paths = [os.path.join(out_dir, f"acs_{t}_{y}.parquet")
             for t in TABLE_DEFINITIONS for y in YEARS]
    return sorted(p for p in paths if os.path.exists(p))


# Table definitions: variables to pull and their human-readable labels.
# 'E' suffix = estimate; 'M' suffix = margin of error (retained for QC).
# For B19001: bins are labelled by their upper bound in dollars.
TABLE_DEFINITIONS: dict[str, dict[str, Any]] = {

    "B19013": {
        "description": "Median Household Income",
        # EA/MA = annotation columns for estimate and MOE, respectively.
        # Pulled for B19013 only — needed to detect median- / median+
        # (open-ended boundary values where the E column carries a real numeric
        # value but is left-censored at $2,499 or right-censored at $250,001).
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
            "B19001_001M",                           # MOE of total — tract-level QC only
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
        # API universe (verified against
        # api.census.gov/data/{2023,2024}/acs/acs5/groups/B25119.json):
        # "Occupied housing units" — i.e. households, the same universe as
        # B19013. _001 = all occupied units, _002 = owner occupied,
        # _003 = renter occupied.
        # Medians, like B19013, so the EA/MA annotation columns are pulled for
        # ALL THREE estimates: each can be top- or bottom-coded independently.
        # Labels are deliberately distinct from B19013's `median_hh_income`,
        # which remains the FIAR denominator and must stay unambiguous.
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
        # Loaded for the equity reconstruction. Universe (verified against
        # api.census.gov/data/{2023,2024}/acs/acs5/groups/B25032.json in BOTH
        # vintages): "Occupied housing units". Every variable below was located
        # by its OFFICIAL LABEL, not by an assumed id — the labels are written
        # out here so a future vintage that renumbers the table cannot silently
        # change what is being summed:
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
        # The production quantity is the audited D2 construct
        #     owner_occ_sfh = owner_occ_sfh_detached + owner_occ_sfh_attached
        # (= B25032_003E + B25032_004E). The remaining eight owner categories are
        # pulled so that 05_acs_quality_check.py can ASSERT the ten of them add
        # to the published owner total rather than assume it, and so a later
        # decision to move the structure boundary does not need a re-download.
        #
        # MOEs: only the two SFH components carry one here. They are the inputs
        # to the denominator-uncertainty diagnostic; the audit's aggregation of
        # the two ignores their covariance, which the diagnostic states.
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
        # Loaded for the equity reconstruction (H7). Universe (verified against
        # the official group metadata in both vintages): "Occupied housing
        # units" — NOT "Households", which is B19001's. Full title: "Tenure by
        # Household Income in the Past 12 Months (in {year} Inflation-Adjusted
        # Dollars)", i.e. the SAME inflation basis and the SAME 5-year vintage
        # as the B19001 pull beside it.
        #
        # Official labels of the eleven owner-occupied categories, in the order
        # they are pulled — the order IS the bracket order and is asserted in 05:
        #   _003E "Estimate!!Total:!!Owner occupied:!!Less than $5,000"
        #   _004E "$5,000 to $9,999"      _005E "$10,000 to $14,999"
        #   _006E "$15,000 to $19,999"    _007E "$20,000 to $24,999"
        #   _008E "$25,000 to $34,999"    _009E "$35,000 to $49,999"
        #   _010E "$50,000 to $74,999"    _011E "$75,000 to $99,999"
        #   _012E "$100,000 to $149,999"  _013E "$150,000 or more"
        #
        # ELEVEN categories against B19001's sixteen, and the top category opens
        # at $150,000 rather than $200,000. That is not a defect but it is
        # load-bearing: the within-bracket interpolation assumption does more
        # work here, which is why H7 reports assumption-free bounds beside every
        # level statement.
        #
        # Owner-occupied households are NOT NFIP policyholders. B25118 is closer
        # to the thesis's owner-occupied policy population than B19001 is, and
        # is not identical to it; nothing derived from it may be called
        # policyholder income.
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

# All 50 states + DC, using the `us` library for FIPS codes.
# us.states.STATES excludes DC and the territories (Puerto Rico etc.); DC is appended
ALL_STATES = us.states.STATES + [us.states.DC]

# Columns that must remain as strings (not converted to float)
NON_NUMERIC_COLS = {"name", "fips11", "state_fips", "county_fips", "tract_fips", "state_abbr"}


# #####################################################################
# 5  HELPERS
# #####################################################################

def handle_sentinels(df: pd.DataFrame) -> pd.DataFrame:
    """
    Replace Census sentinel integers with NaN and create parallel _flag columns.

    For every median-valued column that has an EA annotation column (B19013's
    median_hh_income; B25119's three tenure medians): flag open-ended boundary
    values via that EA annotation. These carry a valid numeric estimate but are
    censored at the boundary of the open-ended interval — retained in the
    estimate column, not replaced with NaN, which is why the reason is written
    to the _flag column instead of the value being dropped.

    Parameters
    ----------
    df : pd.DataFrame
        ACS DataFrame after numeric conversion.

    Returns
    -------
    pd.DataFrame
        DataFrame with sentinels replaced and _flag columns added.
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
    # The annotation string is written through VERBATIM — the jam-value
    # vocabulary is never hardcoded here. Which strings actually occur, and how
    # often, is measured at run time by print_annotation_values() below; that
    # measurement is what documents the vocabulary, for B19013 and B25119 alike.
    #
    # The mask requires the ESTIMATE to have survived sentinel replacement.
    # A non-null EA on a NaN estimate means "suppressed" (EA = "-"), and the
    # sentinel loop above has already written the specific suppression reason
    # into the flag; overwriting it with the annotation string would lose
    # information. What is added here is the other case: a valid numeric
    # estimate that is nonetheless censored, which the sentinel loop cannot see.
    for ea_col in [c for c in df.columns if c.endswith("_ea")]:
        value_col = ea_col[:-len("_ea")]
        flag_col  = value_col + "_flag"
        if value_col not in df.columns or flag_col not in df.columns:
            continue
        ea_mask = df[ea_col].notna() & df[value_col].notna()
        df.loc[ea_mask, flag_col] = df.loc[ea_mask, ea_col]

    return df


def print_suppression_summary(df: pd.DataFrame) -> None:
    """Print a count of flagged values per _flag column.

    *df* is one ACS table as fetched; every column ending in _flag holds the
    suppression or sentinel reason of a value. Prints each reason with its count
    and share of rows; returns nothing."""
    flag_cols = [col for col in df.columns if col.endswith("_flag")]
    for fcol in flag_cols:
        counts = df[fcol].value_counts(dropna=True)
        if not counts.empty:
            print(f"  {fcol}:")
            for reason, n in counts.items():
                print(f"    {reason}: {n:,} ({n / len(df):.1%})")


def print_annotation_values(df: pd.DataFrame) -> None:
    """
    Print the distinct non-null values, with counts, of every _ea / _ma column.

    This is the measurement that replaces any assumption about which jam-value
    strings a table uses. handle_sentinels() writes EA strings through verbatim,
    so this output is the authoritative record of the vocabulary actually
    present in the pulled vintage — for B19013 and for any further median table.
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
    """
    Compare tract coverage between the two analysis-year vintages.

    Both ACS vintages use 2020 Census tract boundaries. Any difference in
    tract counts between vintages indicates a boundary update or a newly
    tabulated tract.
    """
    if len(YEARS) != 2:
        return

    # B19013 is the reference table only because it is the FIAR denominator.
    # Whether the other tables cover the same tract set is NOT assumed here —
    # it is tested per year by compare_table_coverage() below.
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
    """
    Compare each table's tract set against the reference table B19013, per year.

    Every table is pulled with the same 'for tract:* in state:{fips}' geography
    request, so identical coverage is the expectation — but it is an expectation
    about the API's row output, not a guarantee, and a table whose universe is
    narrower than B19013's (e.g. B25119, occupied housing units by tenure) is
    exactly where it could fail. Coverage is about which tracts have a ROW, not
    about whether that row's estimate is suppressed; a table can return a full
    tract set and still suppress most of its values.

    Any table that does not cover B19013's tract set would be unsafe to
    inner-join in 06_acs_filters_applied.py, since the missing tracts would be
    dropped from the analysis sample.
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
    """
    Pull one ACS table for one state, for all of its tracts.

    Returns None (and logs a warning/error) if no data could be retrieved.
    One failed state does not stop the loop over the others, but run_downloads
    refuses to SAVE a table any state is missing from (D4.4), unless
    --allow-missing-states says otherwise.
    """
    try:
        # Pull all tracts for this state.
        # 'for': 'tract:*' requests all tracts.
        # 'in': f'state:{state.fips}' restricts to this state.
        # National tract pulls are not supported by the Census API.
        raw: list[dict[str, Any]] = dataset.get(
            table_def["variables"],
            {"for": "tract:*", "in": f"state:{state.fips}"},
            year=acs_vintage,
        )

        if not raw:
            print(f"  WARNING: No data returned for {state.abbr}")
            return None

        df_state = pd.DataFrame(raw)

        # Rename variable codes → labels; geography codes → _fips suffixes
        rename_map = dict(zip(table_def["variables"], table_def["labels"], strict=True))
        rename_map["state"]  = "state_fips"
        rename_map["county"] = "county_fips"
        rename_map["tract"]  = "tract_fips"
        df_state = df_state.rename(columns=rename_map)

        # Construct 11-digit FIPS code: state(2) + county(3) + tract(6)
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
    """
    Convert ACS estimate/MOE columns from object (API returns strings) to float.

    Note: pd.to_numeric(..., errors="coerce") does NOT convert Census sentinel
    values to NaN — they are valid integers. Sentinel replacement is handled
    separately by handle_sentinels(). errors="coerce" here only catches
    non-parsable strings.
    """
    for col in df.columns:
        if col in NON_NUMERIC_COLS or col in {"analysis_year", "acs_vintage"}:
            continue
        if col.endswith("_ea") or col.endswith("_ma"):
            continue  # annotation columns are categorical strings
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def save_table(df: pd.DataFrame, table_id: str, analysis_year: int, out_dir: str,
               filename: str | None = None) -> None:
    """Write the combined table to parquet and print a save summary.

    *df* is the table of one *table_id* (e.g. "B19013") and ACS *analysis_year*
    over every State; it is written to <out_dir>/acs_<table_id>_<year>.parquet,
    or to <out_dir>/<filename> when *filename* is given.
    Prints the tract count, the States covered and the file size; returns
    nothing."""
    output_filename = filename or f"acs_{table_id}_{analysis_year}.parquet"
    output_path = os.path.join(out_dir, output_filename)
    df.to_parquet(output_path, index=False)

    print(f"\n  Saved: {output_filename}")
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
    """Download ONE table of TABLE_DEFINITIONS for ONE ACS 5-year *vintage*.

    The body of run_downloads' table loop: fetch_state_table for every State of
    *states* -> convert_numeric_columns -> handle_sentinels -> save_table to
    *out_path* (a file path). No YEARS and no vintage registry are read: the
    caller names the vintage. *analysis_year* (default: *vintage*) is the year
    stamped into the table and printed; *dataset* is an open Census acs5
    client (run_downloads passes its own), otherwise one is opened with
    *api_key* (default: config's CENSUS_API_KEY). *allow_missing_states* as for
    run_downloads.

    Returns the States that returned no data ([] on a complete download), or
    None when no State returned data and nothing was saved.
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

    save_table(df_all, table, analysis_year, os.path.dirname(out_path),
               os.path.basename(out_path))
    return missing_here


def run_downloads(c: Census, out_dir: str,
                  tables: "tuple[str, ...] | None" = None,
                  allow_missing_states: bool = False) -> dict[str, list[str]]:
    """
    Execute the outer (year × table × state) download loop.

    Parameters
    ----------
    c : Census
        Authenticated Census API client.
    out_dir : str
        Absolute path to the directory where parquet files are saved.
    tables : tuple[str, ...] | None
        Restrict the download to these table ids. None (the default) pulls
        every table in TABLE_DEFINITIONS, which is what a full refresh does.

        The restriction exists so that ADDING a table does not force a re-pull
        of the tables the analysis is already frozen on. A re-pull of a
        published 5-year vintage should return identical data, but "should" is
        not a reproducibility argument: the existing raw parquets are inputs to
        frozen results, and rewriting them as a side effect of adding a new
        table would put every downstream artefact on a file that changed for no
        recorded reason. Callers that want a genuine refresh pass nothing.
    allow_missing_states : bool
        D4.4. A table is national: by default it is saved only when EVERY state
        of ALL_STATES returned data, and the run stops (SystemExit, nothing
        written for that table) when one did not. True saves the incomplete
        table anyway, with a warning.

    Returns {"<table_id> <analysis_year>": [missing state abbreviations]} for
    every table saved without some states - empty on a complete run.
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
    """Entry point: initialise API client, run downloads, then compare tract coverage.

    Downloads every table of TABLE_DEFINITIONS (or *tables*, a subset) for each
    analysis year from the Census API into data/raw/, compares their tract
    coverage and writes the manifest and log. A State missing from a table stops
    the run unless *allow_missing_states* (D4.4; recorded in the manifest).
    *allow_dirty* runs although the git tree is dirty (recorded in the manifest);
    *force* is accepted for the shared CLI and changes nothing, as the stage
    declares no file input. Returns nothing."""
    # Artefacts that correspond to no commit cannot support a
    # reproducibility claim; an input superseded by something it was
    # derived from produces numbers about a sample that no longer
    # exists. Both checked before any work.
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    _started = time.time()
    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _git = core_io.require_clean_working_tree(_base, allow_dirty, "04_acs_data_load.py")
    _inputs = stage_inputs(_base)
    _declared = core_io.validate_inputs(_inputs, _base)
    # The same staleness guard as every stage. This stage declares no file
    # inputs, so it always returns [] and --force changes nothing (F-28).
    _stale = core_io.assert_inputs_not_stale(_inputs, _base, force,
                                             "04_acs_data_load.py")
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_dir  = os.path.join(base_dir, RAW_DATA_DIR)
    os.makedirs(out_dir, exist_ok=True)

    c = Census(CENSUS_API_KEY)

    print("Script started.")
    missing = run_downloads(c, out_dir, tables, allow_missing_states)
    compare_tract_coverage(out_dir)
    compare_table_coverage(out_dir)
    print("\nScript finished.")

    # The provenance record. The printed report above says what happened,
    # for a human; it carries no digest, no git state and no environment,
    # so it cannot tie an artefact to a commit. This is the record that can.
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
            # D4.4: only on the --allow-missing-states path; a complete run's
            # manifest is unchanged.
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
                         help="run even though the git working tree is dirty. Outputs "
                              "from such a run correspond to no commit and must not be "
                              "cited as reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="accepted for a uniform command line; this stage declares "
                              "no file inputs, so no input can be stale and the flag "
                              "changes nothing.")
    _parser.add_argument("--tables", default=None,
                         help="comma-separated ACS table ids to download (default: all). "
                              "Use this when ADDING a table: the raw files of the tables "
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
