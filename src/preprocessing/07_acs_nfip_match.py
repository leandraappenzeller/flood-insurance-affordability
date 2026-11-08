"""Match NFIP tract aggregates to ACS income, the shared input of SQ1.

The stage builds the matched tract panel from which 09_SQ1_national.py
computes FIAR. It aggregates the policies in force to tracts, applies the
minimum-policies filter with cross-year retention, joins ACS income once
per income basis, classifies every tract that fails the join, and
reconstructs retired 2010 tracts from their 2020 successors; it computes
no FIAR ratio. It also holds in_force_predicate, the project's single SQL
definition of "in force in year Y", which 07b, 09, 09b (via aggregate_year),
09f, 11b, 13, 15 and sq2_core load from here.

Notes
-----
Run::

    python src/preprocessing/07_acs_nfip_match.py [--allow-dirty] [--force]

Run after 03, 04 and 06, on the primary run only: stage_inputs declares
and hashes the processed files of the primary run, so a run under a pass
would hash files it did not read. The stage refuses a stale input unless
--force. Every input is required, and all are hashed into the manifest.
On a dirty working tree it warns, and the manifest records the commit
and the changed files.

Steps A-C (in-force aggregation, minimum-policies filter) do not depend
on income and run once per year. Step D, the ACS join, runs once per
entry of INCOME_DEFINITIONS, so every basis describes the same NFIP
sample. B19013 is the analysis denominator; B25119_owner is kept for
inspection only. B25119_001 is not a basis because
05_acs_quality_check.py CHECK 8 found it identical to B19013_001 in
every tract. The denominator column is always median_hh_income, with
income_basis naming the variable, so that 09 computes every basis
through sq1_core.compute_fiar_ratios:

  FIAR_median  = median_premium / median_hh_income  — CBO (2017) analog
  FIAR_mean    = mean_premium   / median_hh_income  — Choi et al. (2024) analog
  FIAR_k       = mean_premium   / midpoint_k        (B19001, 16 brackets)

policyCost is the total out-of-pocket cost (calculated premium + reserve fund
assessment + federal policy fee + HFIAA surcharge), including any contents
premium. A building/contents split is not available in the redacted data;
share_with_contents documents the contents-coverage rate per tract.

"Rescue" names two unrelated mechanisms: cross-year retention (step C)
keeps a tract below the policy floor in one year because it clears the
floor in another; vintage reconstruction (step D) rebuilds the ACS income
of a retired 2010 tract from its 2020 successors (section 5 lists the
outcomes). The redacted NFIP data carry no stable property identifier,
so the counts are policies in force at tract level, not households
(see docs/preregistration_sq1.md for the counting unit).

Inputs:

data/processed/acs_analysis_<year>.parquet
    From 06.
data/processed/nfip_sfh_analysis.parquet
    From 03.
data/raw/acs22_cousub22_tract22_st09.txt
    Raw download.
data/raw/acs_B19013_<year>.parquet
    From 04.
data/raw/acs_B25119_<year>.parquet
    From 04.
data/raw/tab20_tract20_tract10_natl.txt
    Raw download.

The raw income tables (B19013, B25119) only separate a suppressed income
from a tract-vintage mismatch; the two relationship files drive the CT
rename and the 2010-vintage reconstruction (step D).

Outputs:

data/processed/fiar_sample_counts_B19013.csv
    Read by 09.
data/processed/fiar_sample_counts_B25119_owner.csv
    Read by 09.
data/processed/fiar_unmatched_tracts_B19013.csv
    Read by 09, 09b, 13.
data/processed/fiar_unmatched_tracts_B25119_owner.csv
    Read by 09, 09b.
data/processed/matched_tract_B19013_<year>.parquet
    Read by 07b, 09.
data/processed/matched_tract_B25119_owner_<year>.parquet
    Read by 09.
output/tables/provenance/acs_nfip_match_manifest.json

fiar_unmatched_tracts_<basis> classifies every tract-year that fails the
direct ACS join, and fiar_sample_counts_<basis> gives the raw and final
counts per year. Log output/logs/acs_nfip_match.log.
"""

# #####################################################################
# 1  IMPORTS AND RUN CONTEXT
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

import duckdb
import numpy as np
import pandas as pd

# The neutral provenance layer - files, hashes, git, console.
import core_io

# The neutral numerical layer: the B19001 bracket bounds the vintage rescue
# interpolates on, defined once (core_stats.B19001_BOUNDS).
import core_stats
from config import (
    EXCLUDE_CANCELLED_AT_SNAPSHOT,
    IN_FORCE_MODE,
    IN_FORCE_SNAPSHOT_MONTH_DAY,
    MIN_POLICIES_PER_TRACT,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
)

# YEARS comes from the run context, not from config, so a pass runs on its own
# pair; with FIA_PAIR unset it equals config.YEARS (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)
# The project's single Census-geography harmonisation, shared with
# 10_SQ2_indicators.
import core_geo

# 04 owns the ACS vintage registry, the one definition of which analysis
# years have a level statistic.
_acs = core_io.load_sibling("04_acs_data_load.py", "_acs_for_07")

# #####################################################################
# 2  CONSTANTS
# #####################################################################

# Deterministic mapping from 2-digit Census state FIPS code to 2-letter
# postal abbreviation, used instead of MODE(propertyState) because 68 tracts
# carry mixed state labels in the analysis file. Territories (AS/GU/MP/PR/VI)
# are included for completeness; Filter D drops them.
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

# The 16 B19001 household-count columns (core_stats.B19001_COLS). Each matched
# tract carries them for the vintage reconstruction here; 09 passes them
# through into fiar_tract.
B19001_COLS: list[str] = list(core_stats.B19001_COLS)

# #####################################################################
# 3  INCOME DEFINITIONS  (the FIAR denominator, one output set each)
# #####################################################################
# Which ACS median income the FIAR denominator is read from; step D runs once
# per entry. This dict is the single definition of an income basis: 09 and 09b
# read it through sq1_core.basis_spec().
#
# acs_column       column in acs_analysis_{year}.parquet (06_acs_filters_applied.py)
# acs_variable     the ACS variable id, recorded in the output for provenance
# raw_filename     raw pre-06-filter parquet, read only by
#                  diagnose_unmatched_tracts() to test whether a tract exists in
#                  this ACS vintage. 04's compare_table_coverage found identical
#                  tract coverage for B19013 and B25119 in both vintages, so the
#                  choice cannot change the classification.
# rescue_from_brackets
#                  whether a retired 2010 tract's median may be estimated from
#                  the summed B19001 distribution of its 2020 successors. True
#                  only for B19013: B19001 is the all-household distribution, so
#                  it estimates B19013's quantity alone (see VINTAGE_RESCUE_BASES).
# acs_table        the ACS table id the variable belongs to
# moe_column       the ACS 90% margin of error for acs_column, carried so that
#                  the sampling uncertainty of the denominator is available
#                  downstream.
# fiar_denominator_phrase
#                  the denominator's name in a FIAR formula string, written
#                  verbatim into the fiar_formula / project_fiar_formula columns
#                  of every SQ1 table and into the run manifest.
# universe         whose income the median describes: the ACS universe label of
#                  the variable, written into the SQ1 manifests. An
#                  owner-occupied median describes a different, higher-income
#                  population, so the two ratios are not two estimates of one
#                  quantity.
INCOME_DEFINITIONS: dict[str, dict[str, object]] = {
    "B19013": {
        "acs_column":           "median_hh_income",
        "moe_column":           "median_hh_income_moe",
        "acs_variable":         "B19013_001E",
        "acs_table":            "B19013",
        "universe":             "Households",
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

# The basis every SQ1-SQ3 result is built on. It selects the basis for the
# console sections printed once (the re-geocoding diagnostic, the raw-vs-final
# reconciliation) and is the default file downstream scripts read.
PRIMARY_INCOME_BASIS = "B19013"

# Parquet / CSV filenames (relative to PROCESSED_DATA_DIR)
NFIP_ANALYSIS_FILENAME = core_io.NFIP_ANALYSIS_FILENAME
ACS_ANALYSIS_FILENAME_TMPL = core_io.ACS_ANALYSIS_FILENAME_TMPL
MATCHED_TRACT_FILENAME_TMPL = core_io.MATCHED_TRACT_FILENAME_TMPL
FIAR_UNMATCHED_FILENAME_TMPL = core_io.UNMATCHED_TRACTS_FILENAME_TMPL
# Per-year raw (steps A+B) and final (steps C+D) sample counts, so downstream
# scripts (the SQ1 distribution, the attrition-flow figure) need not recompute
# the raw in-force totals. The raw columns are identical across bases; the
# final columns are not.
FIAR_SAMPLE_COUNTS_FILENAME_TMPL = core_io.FIAR_SAMPLE_COUNTS_FILENAME_TMPL

# Census 2020↔2010 tract relationship file (relative to RAW_DATA_DIR). Download
# from https://www2.census.gov/geo/docs/maps-data/data/rel2020/tract/
# tab20_tract20_tract10_natl.txt and place it at raw_dir/<filename>. It is a
# required input, so the vintage reconstruction is never skipped silently; the
# os.path.exists() guards below serve direct callers (tests, ad-hoc runs) that
# bypass main().
CROSSWALK_FILENAME = core_io.CROSSWALK_FILENAME

# Census 2022 Connecticut relationship file (relative to RAW_DATA_DIR), the
# second input to the CT tract rename. Download from
# https://www2.census.gov/geo/docs/maps-data/data/rel2022/ and place it at
# raw_dir/<filename>. See core_geo for the rename. It is required too: without
# it every Connecticut tract fails the ACS match.
CT_RELATIONSHIP_FILENAME = core_geo.CT_RELATIONSHIP_FILENAME

BASE_DIR = os.fspath(REPO_ROOT)
# The data and output root: BASE_DIR unless FIA_PAIR is set, in which case
# data/processed, output/tables and output/logs move under the pass tree
# while BASE_DIR still names the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 4  PROVENANCE AND STAGE INPUTS
# #####################################################################
ANALYSIS_NAME: str = ("ACS x NFIP tract match: the matched per-tract panel, one set per income "
                      "basis")
LOG_PATH: str = os.path.join("output", "logs", "acs_nfip_match.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "provenance",
                                 "acs_nfip_match_manifest.json")



def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """Declare every file the stage reads.

    All inputs are required, so core_io.validate_inputs() raises on a
    missing one, and all are hashed and checked for staleness. The raw
    income extracts are included because step D's classification depends
    on them: a stale one would move tracts between "suppressed" and
    "vintage".

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    list of core_io.StageInput
        The NFIP extract, the ACS analysis table of each year, the raw
        per-basis ACS income extract of each year and the two Census
        relationship files, each with its producer and the files it is
        derived from.

    Raises
    ------
    RuntimeError
        If 06 does not declare one raw ACS table per entry of its
        ACS_TABLES for a year.
    """
    proc = os.path.join(base_dir, PROCESSED_DATA_DIR)
    raw = os.path.join(base_dir, RAW_DATA_DIR)
    nfip = os.path.join(proc, NFIP_ANALYSIS_FILENAME)
    # depends_on: what each input is derived from, read off the code that
    # writes it, so that core_io.assert_inputs_not_stale has something to
    # compare. 03 writes the analysis extract from the prefilter only.
    inputs = [core_io.StageInput(
        path=nfip, produced_by="03_nfip_filters_applied.py",
        depends_on=(os.path.join(proc, core_io.NFIP_PRIMARY_FILENAME),))]
    # 06 builds acs_analysis_{year} from its raw ACS tables of that year. The set
    # is 06's own declaration (its stage_inputs over ACS_TABLES), not a copy.
    _acs06 = core_io.load_sibling("06_acs_filters_applied.py", "_acs_filters_for_07")
    _acs06_inputs = _acs06.stage_inputs(base_dir)
    for year in YEARS:
        _acs_raw = tuple(i.path for i in _acs06_inputs
                         if i.path.endswith(f"_{year}.parquet"))
        if len(_acs_raw) != len(_acs06.ACS_TABLES):
            raise RuntimeError(
                f"06 declares {len(_acs_raw)} raw ACS tables for {year}, expected "
                f"{len(_acs06.ACS_TABLES)}; acs_analysis_{year} would go unchecked.")
        inputs.append(core_io.StageInput(
            path=os.path.join(proc, ACS_ANALYSIS_FILENAME_TMPL.format(year=year)),
            produced_by="06_acs_filters_applied.py",
            depends_on=_acs_raw))
        # (): 04 writes these from the Census API and declares no file
        # input, so nothing can be newer.
        for spec in INCOME_DEFINITIONS.values():
            inputs.append(core_io.StageInput(
                path=os.path.join(raw, str(spec["raw_filename"]).format(year=year)),
                produced_by="04_acs_data_load.py",
                depends_on=()))
    # (): both Census files are manual downloads that nothing in src/ writes.
    inputs.append(core_io.StageInput(
        path=os.path.join(raw, CROSSWALK_FILENAME),
        produced_by="(downloaded from the Census tract relationship files)",
        depends_on=()))
    inputs.append(core_io.StageInput(
        path=os.path.join(raw, CT_RELATIONSHIP_FILENAME),
        produced_by="(downloaded from the Census 2022 Connecticut relationship files)",
        depends_on=()))
    return inputs


# #####################################################################
# 5  STEP D VOCABULARY (unmatched classes, vintage outcomes, rescue bases)
# #####################################################################

# --- Step D unmatched-tract classification (see diagnose_unmatched_tracts) ---
# Territory state FIPS codes: ACS 5-year publishes no tract-level income
# estimates for these. American Samoa (60), Guam (66), N. Mariana Is. (69),
# Puerto Rico (72), U.S. Virgin Islands (78).
# Census definitions -- do not edit
TERRITORY_STATE_FIPS: set[str] = {"60", "66", "69", "72", "78"}

# Connecticut's 8 legacy counties, replaced by 9 planning regions from the 2022
# vintage (see core_geo). match_acs applies the rename, so a tract that still
# reaches diagnose_unmatched_tracts with a legacy prefix is labelled ct_reorg,
# which is where a regression in the rename would show up.
CT_LEGACY_COUNTY_FIPS: set[str] = set(core_geo.CT_LEGACY_COUNTY_FIPS)

# --- Step D vintage outcomes ------------------------------------------------
# Every tract that fails the ACS match on a 2010-vs-2020 boundary mismatch ends
# in exactly one of three outcomes, recorded in fiar_unmatched_tracts_{basis}.csv.
# core_geo.classify_vintage_topology() decides the topology from the official
# relationship file alone.
#
#   vintage_rescued               one_to_one or pure_split, with every 2020
#                                 successor present with usable ACS data: the
#                                 successors partition the legacy tract, and
#                                 the median is estimated from their summed
#                                 B19001 counts.
#   vintage_requires_allocation   merge or many_to_many: a successor also
#                                 contains another legacy tract, or the land
#                                 parts of a split do not exhaust the legacy
#                                 tract, so a reconstruction would need an
#                                 allocation rule, which the project does not
#                                 have. A deliberate exclusion, not a failed
#                                 rescue.
#   vintage_unrescued             an exact partition with a missing or unusable
#                                 successor or no usable grouped-data median, a
#                                 GEOID absent from the relationship file, or a
#                                 basis without reconstruction
#                                 (vintage_unrescued_reason says which).
VINTAGE_RESCUED = "vintage_rescued"
VINTAGE_REQUIRES_ALLOCATION = "vintage_requires_allocation"
VINTAGE_UNRESCUED = "vintage_unrescued"

# The re-geocoding diagnostic reads all three outcomes. "vintage" is the
# transient label diagnose_unmatched_tracts() assigns before the outcome is
# decided; it reaches the CSV only if no vintage routing ran.
VINTAGE_DIAGNOSTIC_CATEGORIES: tuple[str, ...] = (
    "vintage", VINTAGE_RESCUED, VINTAGE_REQUIRES_ALLOCATION, VINTAGE_UNRESCUED)

# Why a tract was left unrescued, carried per row into
# fiar_unmatched_tracts_{basis}.csv. A VINTAGE_REQUIRES_ALLOCATION row carries
# none of these: it is a decision about geography, not a gap in the data.
UNRESCUED_MISSING_SUCCESSOR_ACS: str = "missing_successor_acs"
UNRESCUED_DEGENERATE_BRACKETS: str = "degenerate_b19001_distribution"
UNRESCUED_NO_RELATIONSHIP: str = "no_official_relationship"
UNRESCUED_BASIS_WITHHELD: str = "income_basis_not_vintage_rescued"

# How the income on a row was obtained, so that a consumer can tell a
# reconstructed denominator from a measured one. INCOME_RESCUE_METHOD_EXACT is
# stamped only where the grouped-data reconstruction returned a usable median.
INCOME_RESCUE_METHOD_EXACT: str = (
    "B19001 successor brackets summed over exact partition; grouped-data "
    "median interpolated")
INCOME_RESCUE_METHOD_NONE: str = "not rescued - ACS median read directly"

# The income bases that may be vintage-reconstructed: only B19013, whose
# bracket distribution (B19001) is summed over an exact partition.
# B25119_owner is not reconstructed: its owner bracket table B25118 is read
# by no analysis stage, and an area-weighted average of successor medians is
# not a reconstruction: a median is not linear, so that average carries an
# allocation assumption. B25119_owner
# feeds no SQ1-SQ3 result, so no downstream number depends on this.
VINTAGE_RESCUE_BASES: frozenset[str] = frozenset({"B19013"})

# Type alias for the attrition log: (filter_id, description, n_removed, n_remaining)
AttritionLog = core_io.AttritionLog


# #####################################################################
# 6  HELPERS  (pattern mirrors 03 / 06)
# #####################################################################

#: core_io's filter helper, shared with 03, 06 and 10_SQ2_threshold.
apply_filter = core_io.apply_filter


# #####################################################################
# 7  THE IN-FORCE DEFINITION  (one function, every call site in the project)
# #####################################################################
# Every question "is this record in force in year Y" is answered here; the
# condition is written once, and tests/test_in_force_single_definition.py
# keeps it that way.

def in_force_snapshot_date(year: int) -> str:
    """Return the snapshot date of a year.

    The date matters in snapshot mode only but is returned in either mode,
    so that manifests can record it.

    Parameters
    ----------
    year : int
        Analysis year.

    Returns
    -------
    str
        The date, e.g. '2024-12-31'.
    """
    return f"{year}-{IN_FORCE_SNAPSHOT_MONTH_DAY}"


def in_force_predicate(year: int, alias: str = "") -> str:
    """Return the project's single SQL definition of "in force in year Y".

    Parameters
    ----------
    year : int
        Analysis year.
    alias : str, default ""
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
    The mode is config.IN_FORCE_MODE. "snapshot", the analysis definition,
    selects the policies in force on IN_FORCE_SNAPSHOT_MONTH_DAY of year Y,
    excluding records already cancelled on that date when
    EXCLUDE_CANCELLED_AT_SNAPSHOT is set; one record is one policy.
    "window" selects every policy term overlapping year Y. With annual terms
    (03 Filter 19) a continuously insured household contributes two terms,
    so window mode counts terms, not policies (about two terms per
    policy). It returns exactly the condition used
    before the counting-unit correction and ignores
    EXCLUDE_CANCELLED_AT_SNAPSHOT, because it exists only to reproduce those
    results bit for bit (tests/test_regression_counting_unit.py).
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


def in_force_sql_checked(year: int, alias: str = "") -> str:
    """Return the in-force predicate after checking it against config.

    This is the project's one checked wrapper; it never writes the
    condition itself. The failure it catches is silent: a predicate that
    drifted back to the window would count policy terms on one side of a
    join and policies on the other, and the numbers would not look wrong.
    tests/test_in_force_single_definition.py counts its call sites.

    Parameters
    ----------
    year : int
        Analysis year.
    alias : str, default ""
        Table alias, as for `in_force_predicate`.

    Returns
    -------
    str
        The predicate of `in_force_predicate`.

    Raises
    ------
    RuntimeError
        If the predicate does not match config.IN_FORCE_MODE: under
        "snapshot" it must contain the snapshot date and not the window's
        year-open bound, under "window" the reverse.
    """
    predicate = in_force_predicate(year, alias=alias)
    window_bound = f">= '{year}-01-01'"
    if IN_FORCE_MODE == "snapshot":
        required, forbidden = f"DATE '{in_force_snapshot_date(year)}'", window_bound
    else:
        required, forbidden = window_bound, "DATE '"
    if required not in predicate or forbidden in predicate:
        raise RuntimeError(
            f"in-force predicate disagrees with config.IN_FORCE_MODE = "
            f"{IN_FORCE_MODE!r}: expected it to contain {required!r} and not "
            f"{forbidden!r}.\n    predicate: {predicate}\n"
            f"  07_acs_nfip_match.in_force_predicate and config have diverged; this "
            f"run would mix two counting units.")
    return predicate


def counting_unit_label(year: int) -> str:
    """Return a statement of what one retained record is.

    Every artefact carries it as the `counting_unit` column and every
    manifest records it. n_policies keeps its name because downstream
    scripts read it; this string stops the name from being read as a fact
    about the data.

    Parameters
    ----------
    year : int
        Analysis year.

    Returns
    -------
    str
        The statement for the configured in-force mode.
    """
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


# #####################################################################
# 8  STEPS A + B - in-force filter and tract-level aggregation
# #####################################################################

def aggregate_year(
    con: duckdb.DuckDBPyConnection,
    nfip_path: "str | pd.DataFrame",
    year: int,
    building_only: bool = False,
) -> pd.DataFrame:
    """Run steps A and B: select the records in force and aggregate to tracts.

    in_force_predicate() alone defines "in force in year Y". The returned
    frame carries a `counting_unit` column, so that a tract aggregate cannot
    be read under the wrong definition.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Active DuckDB connection.
    nfip_path : str or pandas.DataFrame
        Absolute path to nfip_sfh_analysis.parquet, or a frame with the same
        columns (registered on `con` for the query and unregistered after).
    year : int
        Analysis year.
    building_only : bool, default False
        If True, keep only policies with totalContentsInsuranceCoverage == 0.
        The SQ1 building-only robustness (09b_SQ1_robustness.py) re-runs
        steps A-D on that subsample.

    Returns
    -------
    pandas.DataFrame
        One row per census tract with columns: fips11, state_fips,
        n_policies, mean_premium, median_premium, share_with_contents,
        share_RR2, analysis_year, counting_unit. match_acs() adds
        propertyState.
    """
    contents_filter = "AND totalContentsInsuranceCoverage = 0" if building_only else ""
    if isinstance(nfip_path, pd.DataFrame):
        con.register("_aggregate_year_frame", nfip_path)
        source = "_aggregate_year_frame"
    else:
        source = f"read_parquet('{nfip_path}')"
    query = f"""
    SELECT
        censusTract                                          AS fips11,
        -- state_fips here is PROVISIONAL: if censusTract is stored numerically,
        -- LEFT() casts to VARCHAR without zero-padding and returns '60' instead
        -- of '06' for CA. Both state_fips and propertyState are therefore
        -- re-derived in match_acs() (Step D) from the zero-padded fips11, via
        -- FIPS_TO_STATE_ABBR rather than MODE(propertyState), which was fragile
        -- for the 71 tracts carrying mixed source-data state labels.
        LEFT(censusTract, 2)                                 AS state_fips,
        COUNT(*)                                             AS n_policies,
        AVG(policyCost)                                      AS mean_premium,
        MEDIAN(policyCost)                                   AS median_premium,
        SUM(CASE WHEN totalContentsInsuranceCoverage > 0
                 THEN 1.0 ELSE 0.0 END) / COUNT(*)          AS share_with_contents,
        -- Share of in-force policies rated under NFIP Risk Rating 2.0
        -- (rateMethod = 'RatingEngine'; see 02_nfip_quality_check.py). 09
        -- reads it for the RR 2.0 implementation audit (table 01,
        -- sq1_core.rr2_audit) and the year labels of table 05.
        SUM(CASE WHEN rateMethod = 'RatingEngine'
                 THEN 1.0 ELSE 0.0 END) / COUNT(*)          AS share_RR2,
        {year}                                               AS analysis_year
    FROM {source}
    WHERE {in_force_predicate(year)}
      {contents_filter}
    GROUP BY censusTract
    ORDER BY censusTract
    """
    try:
        df = con.execute(query).df()
    finally:
        if isinstance(nfip_path, pd.DataFrame):
            con.unregister("_aggregate_year_frame")
    # n_policies keeps its name (10, 11, 13 and 09b read it), so this column is what
    # carries the meaning of the count downstream.
    df["counting_unit"] = counting_unit_label(year)
    label = " (building-only)" if building_only else ""
    print(f"  Year {year}{label}: {len(df):,} tracts, "
          f"{int(df['n_policies'].sum()):,} counted "
          f"[{counting_unit_label(year)}]")
    return df


# #####################################################################
# 9  STEP C - minimum-policies filter, with explicit cross-year retention
# #####################################################################

def compute_per_year_passing_tracts(
    df_tracts_by_year: dict[int, pd.DataFrame],
    min_policies: int,
) -> dict[int, set[str]]:
    """Find, per year, the tracts that clear the policy floor on their own.

    The cross-year retention is kept apart: main() retains a tract that
    fails its own year's floor if it clears the floor in another analysis
    year, so a tract's presence in year Y can depend on year Y+1's data.
    main() therefore prints the retention as a separate step and keeps it
    out of Filter C's counts.

    Parameters
    ----------
    df_tracts_by_year : dict
        Mapping year -> raw tract aggregate from `aggregate_year`, each with
        fips11 and n_policies columns.
    min_policies : int
        Minimum in-force policies per tract per year (MIN_POLICIES_PER_TRACT).

    Returns
    -------
    dict
        Mapping year -> set of fips11 codes with n_policies >= min_policies
        in that year alone.
    """
    passing_by_year: dict[int, set[str]] = {}
    for year, df in df_tracts_by_year.items():
        passing = set(df.loc[df["n_policies"] >= min_policies, "fips11"])
        print(f"  Year {year}: {len(passing):,} tracts pass >= {min_policies} "
              "policies on their own")
        passing_by_year[year] = passing
    return passing_by_year


def apply_policy_floor(
    df_tract: pd.DataFrame,
    min_policies: int,
    retained_keys: "set[str] | None" = None,
    *,
    attrition_log: "AttritionLog | None" = None,
    description: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Apply step C, the minimum-policies floor, to one year's aggregate.

    Parameters
    ----------
    df_tract : pandas.DataFrame
        Tract aggregate with fips11 and n_policies.
    min_policies : int
        A tract is kept when n_policies >= min_policies.
    retained_keys : set of str or None, optional
        Tracts kept even below the floor; main() passes those that clear it
        in any other analysis year (cross-year retention). With None the
        floor alone decides.
    attrition_log : AttritionLog or None, optional
        Log to which the removal is appended as filter "C"; a throwaway
        list when None.
    description : str or None, optional
        Description of the log entry; "n_policies < <min_policies>" when
        None.

    Returns
    -------
    df_kept : pandas.DataFrame
        The kept rows.
    df_rescued : pandas.DataFrame
        The rows kept only through `retained_keys`, so that main() can
        print the retention apart.
    """
    own_pass = df_tract["n_policies"] >= min_policies
    if retained_keys is None:
        rescued_mask = pd.Series(False, index=df_tract.index)
    else:
        rescued_mask = (~own_pass) & df_tract["fips11"].isin(retained_keys)
    df_rescued = df_tract.loc[rescued_mask]
    df_kept = apply_filter(
        df_tract, own_pass | rescued_mask,
        "C", description or f"n_policies < {min_policies}",
        attrition_log if attrition_log is not None else [],
    )
    return df_kept, df_rescued


# #####################################################################
# 10  STEP D - ACS matching and vintage-income reconstruction
# #####################################################################

# --- D1  vintage reconstruction (exact-partition successors) ---

def interpolate_median_from_b19001(counts: dict[str, float]) -> float:
    """Estimate the median household income from B19001 bracket counts.

    Parameters
    ----------
    counts : dict
        Household count per B19001 column; a missing column counts as 0.

    Returns
    -------
    float
        The grouped-data median; NaN if the total count is <= 0 or the
        median bracket has zero count.

    Notes
    -----
    The standard grouped-data formula is median = L + ((n/2 − F) / f) × w,
    with L the lower bound of the median bracket, n the total households,
    F the cumulative count below that bracket, f its count and w its width.
    rescue_vintage_tracts() applies it to the summed counts of a retired
    tract's successors. Summing whole bracket counts over an exact partition
    is exact; the median is an interpolation under within-bracket
    uniformity. It is still preferable to a weighted average of successor
    medians, which is biased because the median is not linear. The open top
    class is closed at core_stats.B19001_OPEN_TOP_CLOSE, as for its midpoint
    in core_stats.B19001_MIDPOINTS, so this estimate and FIAR_k in
    09_SQ1_national.py rest on one assumption.
    """
    brackets: list[tuple[str, float, float]] = [
        (col, lo, hi) for col, (lo, hi) in core_stats.B19001_BOUNDS.items()]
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
    ct_relationship_path: str = "",
    topology: "pd.DataFrame | None" = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Reconstruct the ACS income of retired 2010 tracts from 2020 successors.

    For each accepted tract the function sums the B19001 counts and
    hh_total of its 2020 successors (counts, never rates) and estimates the
    median from the summed distribution with
    `interpolate_median_from_b19001`.

    Parameters
    ----------
    df_vintage : pandas.DataFrame
        Rows classified "vintage" by diagnose_unmatched_tracts(), with
        "category" and "year" columns already dropped.
    df_acs : pandas.DataFrame
        ACS analysis frame loaded in match_acs (fips11, median_hh_income,
        B19001_COLS, hh_total).
    crosswalk_path : str
        Absolute path to tab20_tract20_tract10_natl.txt.
    rescue_from_brackets : bool, default True
        Must be True; False raises, so that the refusal of an area-weighted
        average of successor medians is explicit (see VINTAGE_RESCUE_BASES).
    ct_relationship_path : str, default ""
        Census 2022 Connecticut relationship file; when it exists, the
        successor GEOIDs are renamed to planning-region GEOIDs.
    topology : pandas.DataFrame or None, optional
        The output of core_geo.classify_vintage_topology(). Required:
        without it an exact partition cannot be told from a shared
        successor.

    Returns
    -------
    df_rescued : pandas.DataFrame
        The reconstructed rows, with the columns of a matched tract row plus
        vintage_topology and income_rescue_method (match_acs sets
        income_vintage_rescued).
    df_not_rescued : pandas.DataFrame
        The other rows, with vintage_outcome (VINTAGE_REQUIRES_ALLOCATION or
        VINTAGE_UNRESCUED) and vintage_unrescued_reason. Every input row is
        in exactly one of the two frames.

    Raises
    ------
    ValueError
        If `rescue_from_brackets` is False, if `topology` is None for a
        non-empty input, or if a tract with a shared successor reaches the
        reconstruction.

    Notes
    -----
    Only one_to_one and pure_split tracts are reconstructed: their
    successors partition the tract without gap or overlap. A merge or
    many_to_many tract is refused, because a shared successor describes a
    larger geography; on the live files it inflates the median by a factor
    of about 1.5 at the median and up to 147x. The partition must also
    be complete: the successor set of the relationship file is compared as a
    set of GEOIDs with the successors that carry every ACS field read, and
    any gap refuses the tract (UNRESCUED_MISSING_SUCCESSOR_ACS). A summed
    distribution without a usable median is refused
    (UNRESCUED_DEGENERATE_BRACKETS); no other estimator replaces it. The
    outlier 36103146105 (Suffolk County, NY; boundary unchanged, absent from
    ACS) would be its own successor and end unrescued without a special
    case.
    """
    if not rescue_from_brackets:
        raise ValueError(
            "rescue_vintage_tracts was called with rescue_from_brackets=False, "
            "which selects an area-weighted average of successor medians. "
            "That estimator carries an allocation assumption; only "
            "bases in VINTAGE_RESCUE_BASES may be vintage-rescued, and they "
            "all use the B19001 bracket sum.")
    empty = df_vintage.iloc[0:0].copy()
    if df_vintage.empty:
        out = df_vintage.copy()
        out["vintage_outcome"] = pd.Series(dtype="object")
        out["vintage_unrescued_reason"] = pd.Series(dtype="object")
        return empty, out
    if topology is None:
        raise ValueError(
            "rescue_vintage_tracts requires the topology table: without it an "
            "exact partition cannot be told from a shared successor, and this "
            "function does not guess.")

    # Only the two GEOID columns are read. The reconstruction needs the
    # relationship and nothing else; no quantity here is weighted by area.
    rel = pd.read_csv(
        crosswalk_path, sep="|", dtype=str,
        usecols=["GEOID_TRACT_10", "GEOID_TRACT_20"],
    )
    rel["GEOID_TRACT_10"] = rel["GEOID_TRACT_10"].str.zfill(11)
    rel["GEOID_TRACT_20"] = rel["GEOID_TRACT_20"].str.zfill(11)

    # Connecticut on the successor side. The relationship file carries CT under
    # the legacy county codes, so without the rename the df_acs merge would
    # find no CT successor; a CT tract can have a vintage problem too and then
    # reaches this branch. The order is forced: a 2010-only CT code is not in
    # core_geo's bijection, so the path is vintage relationship -> legacy-coded
    # 2020 successor -> CT rename -> ACS GEOID. GEOID_TRACT_10 is not renamed:
    # a retired CT code has no planning-region identity and keeps its GEOID.

    if ct_relationship_path and os.path.exists(ct_relationship_path):
        rel["GEOID_TRACT_20"], _ = core_geo.harmonize_ct_tracts(
            rel["GEOID_TRACT_20"], crosswalk_path, ct_relationship_path)

    # --- the gate: only exact-partition geography proceeds ------------------
    look = topology.set_index("legacy_fips11")
    topo_of = (df_vintage["fips11"].map(look["vintage_topology"])
               .fillna(core_geo.TOPOLOGY_UNMAPPED))
    is_exact = topo_of.isin(core_geo.EXACT_PARTITION_TOPOLOGIES)
    df_alloc = df_vintage[~is_exact & (topo_of != core_geo.TOPOLOGY_UNMAPPED)].copy()
    df_unmapped = df_vintage[topo_of == core_geo.TOPOLOGY_UNMAPPED].copy()
    df_eligible = df_vintage[is_exact].copy()
    df_alloc["vintage_outcome"] = VINTAGE_REQUIRES_ALLOCATION
    df_alloc["vintage_unrescued_reason"] = pd.NA
    df_unmapped["vintage_outcome"] = VINTAGE_UNRESCUED
    df_unmapped["vintage_unrescued_reason"] = UNRESCUED_NO_RELATIONSHIP
    for frame in (df_alloc, df_unmapped, df_eligible):
        frame["vintage_topology"] = frame["fips11"].map(
            look["vintage_topology"]).fillna(core_geo.TOPOLOGY_UNMAPPED)

    if df_eligible.empty:
        rest = pd.concat([df_alloc, df_unmapped], ignore_index=True)
        return empty, rest

    # Re-assert the exact partition rather than trust the caller: a tract that
    # shared a successor would sum another tract's households into its own.
    bad = df_eligible.loc[
        df_eligible["fips11"].map(look["max_predecessors_per_successor"]).fillna(0) > 1,
        "fips11"].tolist()
    if bad:
        raise ValueError(
            f"{len(bad)} tracts reached the reconstruction with a shared "
            f"successor, e.g. {bad[:5]}. An exact partition cannot have one; "
            "refusing to sum another tract's households into them.")

    vintage_fips = set(df_eligible["fips11"])
    sub = rel[rel["GEOID_TRACT_10"].isin(vintage_fips)].copy()

    acs_rescue_cols = [c for c in ["fips11", "median_hh_income"] + B19001_COLS + ["hh_total"]
                       if c in df_acs.columns]
    sub = sub.merge(
        df_acs[acs_rescue_cols].rename(columns={"fips11": "GEOID_TRACT_20"}),
        on="GEOID_TRACT_20",
        how="left",
    )

    # --- completeness guard: the whole partition, or nothing ---------------
    # A successor is usable only if it carries every field read: the median
    # that proves the ACS row exists, all 16 bracket counts and hh_total.
    # Sets of GEOIDs, not counts, so a duplicated successor id cannot make an
    # incomplete partition look complete.
    required_cols = [c for c in acs_rescue_cols if c != "fips11"]
    sub_with_acs = sub[sub[required_cols].notna().all(axis=1)].copy()
    expected_successors = sub.groupby("GEOID_TRACT_10")["GEOID_TRACT_20"].apply(
        frozenset)
    usable_successors = sub_with_acs.groupby("GEOID_TRACT_10")["GEOID_TRACT_20"].apply(
        frozenset)
    complete = {f for f, exp in expected_successors.items()
                if usable_successors.get(f, frozenset()) == exp}
    # The reason for each refused tract, keyed by legacy GEOID, for the caller
    # to persist.
    reasons: dict[str, str] = {
        f: UNRESCUED_MISSING_SUCCESSOR_ACS
        for f in set(expected_successors.index) - complete}
    sub_with_acs = sub_with_acs[sub_with_acs["GEOID_TRACT_10"].isin(complete)]

    imputed_rows: list[dict[str, object]] = []
    for old_fips, grp in sub_with_acs.groupby("GEOID_TRACT_10"):
        row: dict[str, object] = {"fips11": old_fips}

        # Sum the B19001 counts over all successors. The gates above make
        # this valid: the successors exhaust the tract's land, contain no
        # other 2010 tract, and are all present with usable data.
        b19001_counts = {col: float(grp[col].sum()) for col in B19001_COLS if col in grp.columns}
        for col, val in b19001_counts.items():
            row[col] = val
        if "hh_total" in grp.columns:
            row["hh_total"] = float(grp["hh_total"].sum())

        # A degenerate distribution refuses the tract rather than switching
        # estimator, which keeps INCOME_RESCUE_METHOD_EXACT truthful.
        median_interp = interpolate_median_from_b19001(b19001_counts)
        if not (np.isfinite(median_interp) and median_interp > 0):
            reasons[old_fips] = UNRESCUED_DEGENERATE_BRACKETS
            continue
        row["median_hh_income"] = median_interp

        imputed_rows.append(row)

    def _rest(unrescued_eligible):
        """Return the three non-reconstructed groups, each with its reason."""
        u = unrescued_eligible.copy()
        if len(u):
            u["vintage_outcome"] = VINTAGE_UNRESCUED
            u["vintage_unrescued_reason"] = (
                u["fips11"].map(reasons).fillna(UNRESCUED_NO_RELATIONSHIP))
        return pd.concat([u, df_alloc, df_unmapped], ignore_index=True)

    if not imputed_rows:
        return empty, _rest(df_eligible)

    df_imputed    = pd.DataFrame(imputed_rows)
    rescuable     = set(df_imputed["fips11"])
    df_rescued    = (
        df_eligible[df_eligible["fips11"].isin(rescuable)]
        .copy()
        .merge(df_imputed, on="fips11", how="inner")
    )
    # Provenance: the method by which this row's income was obtained.
    df_rescued["income_rescue_method"] = INCOME_RESCUE_METHOD_EXACT
    return df_rescued, _rest(df_eligible[~df_eligible["fips11"].isin(rescuable)])


# --- D2  unmatched-tract diagnostics ---

def diagnose_unmatched_tracts(
    df_unmatched: pd.DataFrame,
    raw_acs_fips: set[str],
    year: int,
    crosswalk_2010_fips: "set[str] | None" = None,
    topology: "pd.DataFrame | None" = None,
) -> pd.DataFrame:
    """Classify why each unmatched tract has no ACS match.

    The function derives independent properties first and assigns the
    category afterwards, because a tract can be both a Connecticut
    identifier problem and a vintage problem (four are), and the first
    matching label must not erase what the reconstruction needs.

    Parameters
    ----------
    df_unmatched : pandas.DataFrame
        Rows of the tract aggregate that failed the ACS fips11 match
        (fips11 and n_policies required).
    raw_acs_fips : set of str
        The fips11 codes of the raw per-basis income parquet, before 06's
        median_hh_income filter. They separate a tract absent from this ACS
        vintage from one that was filtered out; both are simply absent from
        acs_analysis_{year}.parquet.
    year : int
        Analysis year, for the printed label and the added "year" column.
    crosswalk_2010_fips : set of str or None, optional
        Every GEOID_TRACT_10 of the Census 2020<->2010 relationship file,
        used only for Connecticut (see Notes). None classifies by the county
        proxy alone.
    topology : pandas.DataFrame or None, optional
        The output of core_geo.classify_vintage_topology(). When given, every
        vintage row gains vintage_topology, n_successors and
        max_predecessors_per_successor, so the caller can route the tract
        without re-deriving the relationship.

    Returns
    -------
    pandas.DataFrame
        A copy of `df_unmatched` with "category" ("territory", "ct_reorg",
        "suppressed", "vintage" or "other"), "year", the three topology
        columns and an empty vintage_unrescued_reason. match_acs() later
        relabels the vintage rows with their outcome.

    Notes
    -----
    The categories are tested in order, so each tract counts once:
    territory (state FIPS in TERRITORY_STATE_FIPS, no ACS tract income);
    ct_reorg (a CT legacy county prefix and not a retired 2010 code);
    suppressed (present in `raw_acs_fips` but dropped by 06 for a
    suppressed median); vintage (absent from `raw_acs_fips` while its county
    is present: a 2010-vs-2020 tract boundary mismatch). The rest is
    "other" and is printed as a warning. The county proxy fails in
    Connecticut, whose county equivalents were replaced, so a CT tract with
    a legacy prefix that appears in `crosswalk_2010_fips` reaches "vintage"
    by a second route, which no tract outside Connecticut can take.
    """
    if df_unmatched.empty:
        df_empty = df_unmatched.copy()
        df_empty["category"] = pd.Series(dtype="object")
        df_empty["year"]     = pd.Series(dtype="int64")
        # Same columns as the populated path, so a caller concatenating an empty
        # year with a populated one still gets the full schema.
        for col in ("vintage_topology", "n_successors",
                    "max_predecessors_per_successor", "vintage_unrescued_reason"):
            df_empty[col] = pd.Series(dtype="object")
        return df_empty

    state_fips       = df_unmatched["fips11"].str[:2]
    county5          = df_unmatched["fips11"].str[:5]
    raw_acs_counties = {f[:5] for f in raw_acs_fips}

    # --- independent properties, before any category is assigned -----------
    is_territory = state_fips.isin(TERRITORY_STATE_FIPS)
    # A property, not yet a category: whether the legacy prefix is the reason
    # for the failed match is decided after the vintage question.
    is_ct_legacy = (~is_territory) & county5.isin(CT_LEGACY_COUNTY_FIPS)
    # Connecticut's own vintage evidence, from the official relationship file
    # rather than from the county-prefix proxy the rest of the country uses.
    if crosswalk_2010_fips:
        is_ct_vintage = is_ct_legacy & df_unmatched["fips11"].isin(crosswalk_2010_fips)
    else:
        is_ct_vintage = pd.Series(False, index=df_unmatched.index)

    # --- categories ---------------------------------------------------------
    is_suppressed = (~is_territory) & (~is_ct_legacy) & df_unmatched["fips11"].isin(raw_acs_fips)
    is_vintage    = ((~is_territory) & (~is_ct_legacy) & (~is_suppressed)
                     & county5.isin(raw_acs_counties)) | is_ct_vintage
    # ct_reorg: a Connecticut identifier that neither the rename nor the
    # vintage route resolves.
    is_ct_reorg   = is_ct_legacy & (~is_ct_vintage)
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

    # --- attach the topology to every vintage row --------------------------
    # The category says why the tract failed the match; the topology says
    # whether it can be reconstructed without an allocation assumption.
    df_classified["vintage_topology"] = pd.NA
    df_classified["n_successors"] = pd.NA
    df_classified["max_predecessors_per_successor"] = pd.NA
    # Filled by match_acs() once the reconstruction has decided each tract's
    # outcome; NA for every category that is not an unrescued vintage tract.
    df_classified["vintage_unrescued_reason"] = pd.NA
    if topology is not None and len(df_classified):
        look = topology.set_index("legacy_fips11")
        is_v = df_classified["category"] == "vintage"
        f = df_classified.loc[is_v, "fips11"]
        df_classified.loc[is_v, "vintage_topology"] = (
            f.map(look["vintage_topology"]).fillna(core_geo.TOPOLOGY_UNMAPPED).to_numpy())
        df_classified.loc[is_v, "n_successors"] = (
            f.map(look["n_successors"]).fillna(0).to_numpy())
        df_classified.loc[is_v, "max_predecessors_per_successor"] = (
            f.map(look["max_predecessors_per_successor"]).fillna(0).to_numpy())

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
    """Print the re-geocoding consistency diagnostic for retired 2010 tracts.

    The function pivots the unmatched-tract table across the analysis years
    and reports (1) whether the same retired GEOIDs appear in both years and
    (2) whether policies in force within that stable set decline. Both
    together are consistent with FEMA re-geocoding 2010-GEOID policies onto
    2020 tracts, but they do not establish that mechanism: lapsing coverage
    would produce the same pattern.

    Parameters
    ----------
    df_unmatched_all : pandas.DataFrame
        The classified unmatched tracts of all years, as written to
        fiar_unmatched_tracts_{basis}.csv.

    Notes
    -----
    The pivot reads every vintage outcome (VINTAGE_DIAGNOSTIC_CATEGORIES),
    because the question concerns tract geography, which comes before
    reconstructibility. Restricting it to reconstructed tracts would make
    the overlap partly mechanical. A per-year breakdown by outcome is
    printed first.
    """
    print("\n--- RE-GEOCODING CONSISTENCY DIAGNOSTIC ---\n"
          "  Scope: all identified retired-2010 tract-year observations, in "
          "every vintage outcome.")
    vintage = df_unmatched_all[
        df_unmatched_all["category"].isin(VINTAGE_DIAGNOSTIC_CATEGORIES)
    ].copy()

    years_present = sorted(vintage["year"].unique())
    if len(years_present) < 2:
        print(f"  Only {len(years_present)} year(s) of vintage tracts — cannot pivot.")
        return

    print("  Vintage outcomes per year (tract-year observations):")
    for y in years_present:
        vy = vintage[vintage["year"] == y]
        parts = ", ".join(
            f"{cat}={int((vy['category'] == cat).sum()):,}"
            for cat in VINTAGE_DIAGNOSTIC_CATEGORIES
            if int((vy["category"] == cat).sum()))
        print(f"    {y}: {len(vy):,} total ({parts})")

    y0, y1 = years_present[0], years_present[-1]
    tracts_y0 = set(vintage[vintage["year"] == y0]["fips11"])
    tracts_y1 = set(vintage[vintage["year"] == y1]["fips11"])

    overlap  = tracts_y0 & tracts_y1
    only_y0  = tracts_y0 - tracts_y1
    only_y1  = tracts_y1 - tracts_y0
    pct_overlap = 100 * len(overlap) / max(len(tracts_y0), 1)

    print(f"\n  Retired-2010 tracts {y0}:              {len(tracts_y0):>6,}")
    print(f"  Retired-2010 tracts {y1}:              {len(tracts_y1):>6,}")
    print(f"  In BOTH years (stable overlap):       {len(overlap):>6,}  ({pct_overlap:.1f}% of "
          f"{y0})")
    print(f"  Only in {y0}:                        {len(only_y0):>6,}")
    print(f"  Only in {y1}:                        {len(only_y1):>6,}")

    # Change in policies in force within the stable overlap set
    v0 = vintage[(vintage["year"] == y0) & vintage["fips11"].isin(overlap)]
    v1 = vintage[(vintage["year"] == y1) & vintage["fips11"].isin(overlap)]
    pol0, pol1 = int(v0["n_policies"].sum()), int(v1["n_policies"].sum())
    med0, med1 = float(v0["n_policies"].median()), float(v1["n_policies"].median())
    pct_change = 100 * (pol1 - pol0) / pol0 if pol0 else float("nan")

    print(f"\n  Policies in force per tract — stable overlap ({len(overlap):,} tracts):")
    print(f"    {y0}: total = {pol0:>9,}  median per-tract = {med0:.0f}")
    print(f"    {y1}: total = {pol1:>9,}  median per-tract = {med1:.0f}")
    print(f"    Change: {pol1 - pol0:>+9,}  ({pct_change:+.1f}%)")

    cond1 = len(overlap) > len(only_y0)   # majority of y0 tracts are stable
    cond2 = pol1 < pol0                   # any decline in policies in force
    cond3 = len(only_y1) == 0            # no tracts entered the set in y1
    if cond1 and cond2:
        stability = ("no tracts entered the set in the later year"
                     if cond3 else "some tracts entered the set in the later year")
        print(f"\n  RESULT: evidence consistent with the re-geocoding hypothesis, "
              f"and {stability}.")
        print(f"    {len(overlap):,} of {len(tracts_y0):,} {y0} tracts ({pct_overlap:.1f}%) are "
              f"present "
              f"in both years (observation 1 ✓).")
        print(f"    Policies in force in the stable set fell by {abs(pct_change):.1f}% "
              f"(observation 2 ✓).")
        if not cond3:
            print(f"    NOTE: {len(only_y1):,} tracts appear in {y1} that were absent in {y0} "
                  f"(observation 3 ✗).")
            print("    Entrants are not expected under simple progressive re-geocoding — inspect "
                  "only_y1.")
        print("    The pattern is consistent with FEMA re-geocoding 2010-GEOID policies onto 2020 "
              "boundaries; it does not establish that mechanism.")
        n_rescued_shown = int((df_unmatched_all["category"] == "vintage_rescued").sum())
        if n_rescued_shown:
            print(f"    Vintage reconstruction (Step D) already applied: {n_rescued_shown:,} "
                  f"vintage "
                  f"tract-year observations reconstructed via the 2020<->2010 Census Tract "
                  f"Relationship File.")
        else:
            print("    No reconstruction applied for this basis; retired-2010 tracts leave at Step "
                  "D.")
    else:
        print("\n  RESULT: the two observations do not jointly support the "
          "re-geocoding hypothesis.")
        print(f"    Stable overlap: {len(overlap):,}/{len(tracts_y0):,} (obs 1 "
              f"{'✓' if cond1 else '✗'}),  "
              f"change in policies in force={pct_change:+.1f}% (obs 2 {'✓' if cond2 else '✗'}),  "
              f"entrants in {y1}={len(only_y1):,} (obs 3 {'✓' if cond3 else '✗'})")


# --- D3  the ACS join (the Step D driver) ---

def match_acs(
    df_tract: pd.DataFrame,
    acs_path: "str | pd.DataFrame",
    raw_acs_income_path: "str | pd.DataFrame",
    year: int,
    attrition_log: AttritionLog,
    crosswalk_path: str = "",
    ct_relationship_path: str = "",
    income_basis: str = "B19013",
    income_col: str = "median_hh_income",
    moe_col: str = "",
    rescue_from_brackets: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run step D: join the tract aggregate to ACS and add reconstructed tracts.

    The denominator column is renamed to median_hh_income on loading, so
    the suppression drop, the reconstruction, the merge and 09's
    sq1_core.compute_fiar_ratios work unchanged for every basis. The
    caller's frame is copied on entry, so each basis starts from the same
    step C frame and the order of INCOME_DEFINITIONS cannot change any
    output.

    Parameters
    ----------
    df_tract : pandas.DataFrame
        Tract-level aggregate after step C.
    acs_path : str or pandas.DataFrame
        Absolute path to acs_analysis_{year}.parquet, or a frame with its
        columns (only the columns read from the file are taken from it).
    raw_acs_income_path : str or pandas.DataFrame
        Absolute path to this basis's raw income parquet (before 06's
        median_hh_income filter), or a frame with its fips11 column; passed
        to diagnose_unmatched_tracts().
    year : int
        Analysis year.
    attrition_log : AttritionLog
        Mutable attrition log; one or two entries are appended.
    crosswalk_path : str, default ""
        Census 2020-to-2010 tract relationship file; without an existing
        file there is no vintage classification or reconstruction.
    ct_relationship_path : str, default ""
        Census 2022 Connecticut relationship file; "" runs without the CT
        rename.
    income_basis : str, default "B19013"
        Key of INCOME_DEFINITIONS; only bases in VINTAGE_RESCUE_BASES are
        reconstructed.
    income_col : str, default "median_hh_income"
        ACS column used as the FIAR denominator.
    moe_col : str, default ""
        ACS column of its 90% margin of error; "" gives a NaN income_moe.
    rescue_from_brackets : bool, default True
        Passed to `rescue_vintage_tracts`.

    Returns
    -------
    df_matched : pandas.DataFrame
        One row per directly matched or reconstructed tract, with ACS income,
        income_moe, the B19001 brackets and the provenance columns, and no
        FIAR column.
    df_unmatched : pandas.DataFrame
        The classified output of diagnose_unmatched_tracts(), with the
        vintage rows relabelled by their outcome; it includes the
        reconstructed tracts, which are also in `df_matched`.

    Raises
    ------
    FileNotFoundError
        If `ct_relationship_path` is given but does not exist.
    ValueError
        If the ACS frame has duplicate fips11 values.

    Notes
    -----
    Tracts whose denominator is NaN are dropped from the ACS side before the
    match, so they are classified "suppressed" instead of entering with a
    NaN denominator. For B19013 this is a no-op (06 Filter 1); B25119's owner
    median is suppressed in ~3.2% of the tracts B19013 retains, and the sets
    are not nested in either direction (05_acs_quality_check.py CHECK 10).
    Year 2023 matches acs_analysis_2023 (ACS 2019–2023, 2023 USD) and 2024
    matches acs_analysis_2024 (ACS 2020–2024, 2024 USD).
    """
    # Load only the needed ACS columns, plus the denominator's 90% margin of
    # error where the basis names one. The MOE is carried, not used here, so
    # that downstream consumers need not treat the income as exact. It moves
    # to a fixed column (income_moe), with its source column recorded beside
    # it.
    # Copy on entry (see the docstring).
    df_tract = df_tract.copy()

    acs_cols = ["fips11", income_col] + B19001_COLS + ["hh_total"]
    if moe_col:
        acs_cols.append(moe_col)
    df_acs = (acs_path[acs_cols].copy() if isinstance(acs_path, pd.DataFrame)
              else pd.read_parquet(acs_path, columns=acs_cols))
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

    # Zero-pad both FIPS columns to 11 characters. censusTract is an 11-digit
    # string in the NFIP parquet, so this is a no-op on the current data; it
    # guards against int64 (drops the leading zero for states 01–09) or
    # float64 (appends ".0"):
    #   int64   6037204500   → str() → "6037204500"   → zfill(11) → "06037204500"
    #   float64 6037204500.0 → str() → "6037204500.0" → split(".")[0] → zfill(11) → "06037204500"
    df_tract["fips11"] = df_tract["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    df_acs["fips11"]   = df_acs["fips11"].astype(str).str.split(".").str[0].str.zfill(11)

    # Connecticut: NFIP records can carry legacy county-based tract GEOIDs,
    # which match nothing in the ACS universe; core_geo renames them. The rename
    # runs after the zero-padding (the mapping is keyed on 11-digit strings) and
    # before the match, and leaves rows outside Connecticut unchanged
    # (tests/test_ct_geography.py).
    if ct_relationship_path and os.path.exists(ct_relationship_path):
        df_tract["fips11"], _ct_report = core_geo.harmonize_ct_tracts(
            df_tract["fips11"], crosswalk_path, ct_relationship_path)
        if _ct_report["n_ct_legacy"]:
            print(core_geo.format_ct_report(_ct_report, f"NFIP tracts {year}"))
    elif ct_relationship_path:
        raise FileNotFoundError(
            f"Connecticut relationship file not found at {ct_relationship_path}. "
            "Without it every CT tract fails the ACS match; see core_geo for the "
            "download URL. Pass ct_relationship_path='' to run without the "
            "rename deliberately.")

    # Both state columns come from the normalised, CT-harmonised fips11 (see
    # aggregate_year()).
    df_tract["state_fips"]    = df_tract["fips11"].str[:2]
    df_tract["propertyState"] = df_tract["state_fips"].map(FIPS_TO_STATE_ABBR)

    # Capture the unmatched rows before apply_filter discards them; the console
    # prints the drop first and its breakdown by cause right after.
    acs_fips     = set(df_acs["fips11"])
    is_matched   = df_tract["fips11"].isin(acs_fips)
    df_unmatched = df_tract.loc[~is_matched]

    df_tract = apply_filter(
        df_tract, is_matched,
        "D", "no ACS match (territory/CT/income/vintage)",
        attrition_log,
    )
    raw_income = (raw_acs_income_path[["fips11"]]
                  if isinstance(raw_acs_income_path, pd.DataFrame)
                  else pd.read_parquet(raw_acs_income_path, columns=["fips11"]))
    raw_acs_fips = set(raw_income["fips11"].astype(str).str.split(".").str[0].str.zfill(11))
    # The retired-2010 GEOIDs, from the same official file the reconstruction
    # reads. Only Connecticut consults them (see diagnose_unmatched_tracts).
    crosswalk_2010_fips: set[str] = set()
    vintage_topology: pd.DataFrame | None = None
    if crosswalk_path and os.path.exists(crosswalk_path):
        crosswalk_2010_fips = set(
            pd.read_csv(crosswalk_path, sep="|", dtype=str,
                        usecols=["GEOID_TRACT_10"])["GEOID_TRACT_10"].str.zfill(11))
        # One classification, shared by the diagnosis and the reconstruction,
        # so the CSV label and the rescue decision cannot disagree.
        vintage_topology = core_geo.classify_vintage_topology(
            crosswalk_path, ct_relationship_path or None)
    df_unmatched = diagnose_unmatched_tracts(df_unmatched, raw_acs_fips, year,
                                             crosswalk_2010_fips,
                                             topology=vintage_topology)

    # Vintage reconstruction, gated twice: the geography must be an exact
    # partition (rescue_vintage_tracts) and the basis must be in
    # VINTAGE_RESCUE_BASES.
    df_rescued_vintage = pd.DataFrame()
    n_rescued = 0
    basis_may_rescue = income_basis in VINTAGE_RESCUE_BASES
    if crosswalk_path and os.path.exists(crosswalk_path) and basis_may_rescue:
        df_vintage_rows = (
            df_unmatched[df_unmatched["category"] == "vintage"]
            .drop(columns=["category", "year", "vintage_topology", "n_successors",
                           "max_predecessors_per_successor",
                           "vintage_unrescued_reason"], errors="ignore")
        )
        df_rescued_vintage, df_not_rescued = rescue_vintage_tracts(
            df_vintage_rows, df_acs, crosswalk_path, rescue_from_brackets,
            ct_relationship_path=ct_relationship_path,
            topology=vintage_topology,
        )
        n_rescued = len(df_rescued_vintage)
        n_vintage = len(df_vintage_rows)
        outcome = (df_not_rescued["vintage_outcome"] if len(df_not_rescued)
                   else pd.Series(dtype="object"))
        n_alloc = int((outcome == VINTAGE_REQUIRES_ALLOCATION).sum())
        n_unresc = int((outcome == VINTAGE_UNRESCUED).sum())
        pol_rescued = int(df_rescued_vintage["n_policies"].sum()) if n_rescued else 0
        pol_alloc = (float(df_not_rescued.loc[outcome == VINTAGE_REQUIRES_ALLOCATION,
                                              "n_policies"].sum())
                     if len(df_not_rescued) else 0.0)
        unit = counting_unit_label(year)
        print(f"    Vintage rescue (exact-partition geography only), {year}. "
              f"Counts in brackets are {unit}:")
        print(f"      {n_rescued:,} of {n_vintage:,} retired-2010 tracts reconstructed "
              f"({pol_rescued:,}).")
        print(f"      {n_alloc:,} excluded as {VINTAGE_REQUIRES_ALLOCATION} "
              f"({pol_alloc:,.0f}) — a successor is shared with another "
              f"2010 tract, or the split does not exhaust the 2010 tract, so "
              f"reconstruction would need an allocation rule.")
        print(f"      {n_unresc:,} {VINTAGE_UNRESCUED} (ACS successors unavailable, "
              f"or no official relationship).")
        if n_rescued:
            print("      Method: B19001 successor brackets summed over the exact "
                  "partition; median estimated from the summed grouped counts.")
        # Relabel in df_unmatched; the rows stay, so every vintage tract's
        # outcome remains visible to the figures and the diagnostic.
        df_unmatched = df_unmatched.copy()
        if n_rescued:
            rescued_fips = set(df_rescued_vintage["fips11"])
            df_unmatched.loc[df_unmatched["fips11"].isin(rescued_fips),
                             "category"] = VINTAGE_RESCUED
        if len(df_not_rescued):
            for label in (VINTAGE_REQUIRES_ALLOCATION, VINTAGE_UNRESCUED):
                ids = set(df_not_rescued.loc[outcome == label, "fips11"])
                if ids:
                    df_unmatched.loc[df_unmatched["fips11"].isin(ids),
                                     "category"] = label
            # Carry the reason for each refused tract into the unmatched CSV.
            reason_of = df_not_rescued.set_index("fips11")["vintage_unrescued_reason"]
            df_unmatched["vintage_unrescued_reason"] = (
                df_unmatched["fips11"].map(reason_of))
            for reason, n_reason in (df_not_rescued["vintage_unrescued_reason"]
                                     .value_counts().items()):
                print(f"        {VINTAGE_UNRESCUED} — {reason}: {n_reason:,} tracts.")
    elif crosswalk_path and os.path.exists(crosswalk_path):
        n_vintage = int((df_unmatched["category"] == "vintage").sum())
        if n_vintage:
            print(f"    Vintage rescue WITHHELD for income basis {income_basis}: "
                  f"{n_vintage:,} retired-2010 tracts left unrescued. Only "
                  f"{sorted(VINTAGE_RESCUE_BASES)} is reconstructed from its "
                  f"bracket distribution over an exact partition; averaging "
                  f"successor medians for this basis would be an estimator, not "
                  f"a reconstruction.")
            df_unmatched = df_unmatched.copy()
            is_vintage_row = df_unmatched["category"] == "vintage"
            df_unmatched.loc[is_vintage_row, "vintage_unrescued_reason"] = (
                UNRESCUED_BASIS_WITHHELD)
            df_unmatched.loc[is_vintage_row, "category"] = VINTAGE_UNRESCUED
    # Log the reconstruction as a negative removal, so the attrition report's
    # rows and its Total line stay consistent.
    if crosswalk_path and os.path.exists(crosswalk_path) and n_rescued:
        n_after_rescue = len(df_tract) + n_rescued
        attrition_log.append((
            "D_rescue",
            f"vintage rescue, exact-partition geography "
            f"({n_rescued:,} tracts reconstructed)",
            -n_rescued,
            n_after_rescue,
        ))

    # Guard: duplicate fips11 in df_acs would silently multiply rows on merge.
    dup = df_acs["fips11"].duplicated().sum()
    if dup:
        raise ValueError(f"df_acs has {dup} duplicate fips11 values for year {year}")
    # Inner join is now safe (all remaining fips11 have an ACS match)
    df = df_tract.merge(df_acs, on="fips11", how="inner")

    # Provenance of the denominator, per tract. A reconstructed median is
    # estimated, not read from ACS, so the flag travels with the data (09e
    # restricts to income_vintage_rescued == False); the two string columns
    # say how the row was obtained.
    df["income_vintage_rescued"] = False
    df["vintage_topology"] = "direct_match"
    df["income_rescue_method"] = INCOME_RESCUE_METHOD_NONE

    # Append the reconstructed tracts, which already carry their ACS columns.
    if not df_rescued_vintage.empty:
        df_rescued_vintage = df_rescued_vintage.copy()
        df_rescued_vintage["income_vintage_rescued"] = True
        df = pd.concat([df, df_rescued_vintage], ignore_index=True)
    df["income_vintage_rescued"] = df["income_vintage_rescued"].astype(bool)
    df["vintage_topology"] = df["vintage_topology"].fillna("direct_match")
    df["income_rescue_method"] = df["income_rescue_method"].fillna(
        INCOME_RESCUE_METHOD_NONE)

    return df, df_unmatched


# #####################################################################
# 11  OUTPUT COLUMN ORDER
# #####################################################################

def _reorder_output(df: pd.DataFrame) -> pd.DataFrame:
    """Put the matched tract frame into the canonical column order."""
    static_cols = [
        "fips11", "state_fips", "propertyState", "analysis_year",
        "n_policies", "mean_premium", "median_premium", "share_with_contents",
        "share_RR2", "median_hh_income",
    ]
    bracket_cols = B19001_COLS + ["hh_total"]
    ordered = static_cols + bracket_cols
    extra = [c for c in df.columns if c not in ordered]
    return df[ordered + extra]


# #####################################################################
# 12  MAIN
# #####################################################################

def manifest_outputs(proc_dir: str) -> list[str]:
    """List the stage's outputs that exist, for the manifest.

    Parameters
    ----------
    proc_dir : str
        Directory of the processed data.

    Returns
    -------
    list of str
        Sorted paths of the existing files: per income basis the matched
        tract file of each year, the unmatched-tract table and the sample
        counts.
    """
    paths = [os.path.join(proc_dir, MATCHED_TRACT_FILENAME_TMPL.format(basis=b, year=y))
             for b in INCOME_DEFINITIONS for y in YEARS]
    paths += [os.path.join(proc_dir, t.format(basis=b)) for b in INCOME_DEFINITIONS
              for t in (FIAR_UNMATCHED_FILENAME_TMPL, FIAR_SAMPLE_COUNTS_FILENAME_TMPL)]
    return sorted(p for p in paths if os.path.exists(p))


def main(allow_dirty: bool = False, force: bool = False) -> None:
    """Run steps A-D for all years and write one output set per income basis.

    Parameters
    ----------
    allow_dirty : bool, default False
        Mark the run as deliberately dirty in the manifest; the run is not refused.
    force : bool, default False
        Run although a declared input is stale.
    """
    # The clean tree and the input freshness are checked before any work.
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    _started = time.time()
    _base = os.fspath(REPO_ROOT)
    _git = core_io.require_clean_working_tree(_base, allow_dirty, "07_acs_nfip_match.py")
    _inputs = stage_inputs(_base)
    _declared = core_io.validate_inputs(_inputs, _base)
    _stale = core_io.assert_inputs_not_stale(_inputs, _base, force, "07_acs_nfip_match.py")
    base_dir = os.fspath(REPO_ROOT)
    proc_dir = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)
    raw_dir  = os.path.join(base_dir, RAW_DATA_DIR)
    os.makedirs(proc_dir, exist_ok=True)

    nfip_path = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME)

    print("Script started.")
    print(f"\nNFIP analysis file: {nfip_path}")

    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")

    # ------------------------------------------------------------------
    # Steps A+B for all years first: step C's cross-year retention needs
    # every year's passing set.
    # ------------------------------------------------------------------
    print("\nSteps A+B — in-force filter and tract aggregation (all years)...")
    df_tracts_by_year: dict[int, pd.DataFrame] = {}
    for year in YEARS:
        df_raw = aggregate_year(con, nfip_path, year)
        df_raw["fips11"] = df_raw["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
        df_tracts_by_year[year] = df_raw

    # ------------------------------------------------------------------
    # Step C: the tracts that pass on their own in each year; the filter
    # itself is applied per year below.
    # ------------------------------------------------------------------
    print(f"\nStep C — minimum-policies filter (threshold {MIN_POLICIES_PER_TRACT})...")
    passing_by_year = compute_per_year_passing_tracts(df_tracts_by_year, MIN_POLICIES_PER_TRACT)

    # basis -> per-year unmatched frames, and basis -> year -> raw (steps A+B)
    # and final (steps C+D) tract and policy counts, for the reconciliation
    # below and fiar_sample_counts_{basis}.csv.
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
        # Step C: keep a tract that passes this year or in any other analysis
        # year (cross-year retention, printed separately from Filter C).
        # ------------------------------------------------------------------
        other_pass   = set().union(*(s for y, s in passing_by_year.items() if y != year))
        df_tract, df_rescued = apply_policy_floor(
            df_tract, MIN_POLICIES_PER_TRACT, other_pass,
            attrition_log=attrition_log,
            description=(f"n_policies < {MIN_POLICIES_PER_TRACT} in {year} "
                         f"AND every other year"),
        )
        if len(df_rescued):
            print(f"    Cross-year retention ({year}): {len(df_rescued):,} of the tracts just kept "
                  f"have")
            print(f"      < {MIN_POLICIES_PER_TRACT} policies in force in {year} alone "
                  f"({int(df_rescued['n_policies'].sum()):,} in total) — retained only")
            print("      because they passed the threshold in another analysis year.")

        # ------------------------------------------------------------------
        # Step D: ACS match once per income basis. Every basis starts from the
        # same step C frame and attrition entry, copied per basis so nothing
        # accumulates across bases.
        # ------------------------------------------------------------------
        acs_path       = os.path.join(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=year))
        crosswalk_path = os.path.join(raw_dir, CROSSWALK_FILENAME)
        ct_relationship_path = os.path.join(raw_dir, CT_RELATIONSHIP_FILENAME)
        step_c_log: AttritionLog = list(attrition_log)

        for basis, spec in INCOME_DEFINITIONS.items():
            income_col = str(spec["acs_column"])
            print(f"\n{'-' * 70}")
            print(f"Step D — ACS matching | income basis {basis} "
                  f"({spec['acs_variable']}, {spec['description']})")
            print(f"{'-' * 70}")

            raw_acs_path = os.path.join(
                raw_dir, str(spec["raw_filename"]).format(year=year))
            basis_log: AttritionLog = list(step_c_log)

            df_matched, df_unmatched = match_acs(
                df_tract, acs_path, raw_acs_path, year, basis_log, crosswalk_path,
                ct_relationship_path=ct_relationship_path,
                income_basis=basis,
                income_col=income_col,
                moe_col=str(spec.get("moe_column", "")),
                rescue_from_brackets=bool(spec["rescue_from_brackets"]),
            )
            unmatched_rows[basis].append(df_unmatched)

            # Provenance: the ACS variable behind median_hh_income, carried
            # into fiar_tract_{basis}_{year}.parquet like counting_unit.
            df_matched = df_matched.copy()
            df_matched["income_basis"] = f"{basis} ({spec['acs_variable']})"

            # Whether a level statistic is defined for this year: False when the
            # year has no ACS vintage of its own and reuses another (2025). It
            # travels in the file, so no consumer infers it from the filename.
            df_matched["fiar_level_valid"] = _acs.acs_level_is_valid(year)

            core_io.print_attrition_report(basis_log, n_start, len(df_matched),
                                           removed_pct_decimals=2, signed_removed=True)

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

            filename    = MATCHED_TRACT_FILENAME_TMPL.format(basis=basis, year=year)
            df_out      = _reorder_output(df_matched)
            df_out.to_parquet(os.path.join(proc_dir, filename), index=False)
            print(f"\nSaved {len(df_out):,} tracts to {filename}")

            sample_counts[basis][year] = {
                "year":             year,
                "fiar_level_valid": _acs.acs_level_is_valid(year),
                "n_tracts_raw":     n_start,
                "n_policies_raw":   n_policies_raw,
                "n_tracts_final":   len(df_matched),
                "n_policies_final": int(df_matched["n_policies"].sum()),
            }

    # ------------------------------------------------------------------
    # Save the step D classification and the sample counts per basis. The
    # vintage columns record the topology and the unrescued reason; other
    # categories leave them empty.
    # ------------------------------------------------------------------
    unmatched_cols = ["year", "fips11", "state_fips", "propertyState", "n_policies",
                      "category", "vintage_topology", "n_successors",
                      "max_predecessors_per_successor", "vintage_unrescued_reason"]
    unmatched_by_basis: dict[str, pd.DataFrame] = {}
    for basis in INCOME_DEFINITIONS:
        df_unmatched_all = pd.concat(unmatched_rows[basis], ignore_index=True)
        unmatched_by_basis[basis] = df_unmatched_all
        unmatched_name = FIAR_UNMATCHED_FILENAME_TMPL.format(basis=basis)
        df_unmatched_all[unmatched_cols].to_csv(
            os.path.join(proc_dir, unmatched_name), index=False, lineterminator="\n")
        print(f"\nSaved {len(df_unmatched_all):,} tract-year rows that failed the direct "
              f"ACS match to {unmatched_name}")

        counts_name = FIAR_SAMPLE_COUNTS_FILENAME_TMPL.format(basis=basis)
        pd.DataFrame([sample_counts[basis][y] for y in YEARS]).to_csv(
            os.path.join(proc_dir, counts_name), index=False, lineterminator="\n")
        print(f"Saved per-year sample counts to {counts_name}")

    # Primary basis only: the vintage category depends on tract geography,
    # which is identical across bases.
    verify_vintage_orphan_hypothesis(unmatched_by_basis[PRIMARY_INCOME_BASIS])

    # Cross-basis summary: what the choice of denominator costs in sample size.
    print(f"\n{'=' * 70}")
    print("RETAINED SAMPLE BY INCOME BASIS")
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
    # Reconciliation: does the year-over-year change of the final sample
    # follow the raw NFIP book (steps A+B), or do steps C/D introduce it?
    # ------------------------------------------------------------------
    if len(YEARS) > 1:
        counts = sample_counts[PRIMARY_INCOME_BASIS]
        y0, y1 = YEARS[0], YEARS[-1]
        raw0, fin0 = counts[y0]["n_policies_raw"], counts[y0]["n_policies_final"]
        raw1, fin1 = counts[y1]["n_policies_raw"], counts[y1]["n_policies_final"]
        raw_delta, fin_delta = raw1 - raw0, fin1 - fin0
        print(f"\n  Reconciliation — raw (Steps A+B) vs. final analysis sample "
              f"({y0}->{y1}, income basis {PRIMARY_INCOME_BASIS}):")
        print(f"    Raw policies in force: {raw0:>10,} -> {raw1:>10,}  "
              f"({raw_delta:+,}, {100 * raw_delta / raw0:+.2f}%)")
        print(f"    Final analysis sample: {fin0:>10,} -> {fin1:>10,}  "
              f"({fin_delta:+,}, {100 * fin_delta / fin0:+.2f}%)")
        if (raw_delta > 0) != (fin_delta > 0):
            print("    NOTE: the sign flips between the raw and the final sample, so the change")
            print("    is a Step C/D effect rather than a change in underlying flood-insurance")
            print("    uptake. See the per-year Step D breakdown above: retired-2010 tracts")
            print(f"    carry far fewer policies in force in {y1} than in {y0}, and those not")
            print("    reconstructed leave the sample at Step D.")

    print("\nScript finished.")

    # The manifest ties the artefacts to a commit, which the printed report
    # cannot.
    _manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="07_acs_nfip_match.py",
        base_dir=_base,
        input_paths=[i.path for i in _inputs if os.path.exists(i.path)],
        outputs=[core_io.project_relative(p, _base)
                 for p in manifest_outputs(os.path.join(RUN_ROOT, PROCESSED_DATA_DIR))],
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
        os.path.join(RUN_ROOT, OUT_MANIFEST), _manifest, _base)
    print(f"  {'provenance manifest':<44} {_manifest_rel}")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(
        description="Match the ACS tract tables to the NFIP extract (stage 07).")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="mark the run as deliberately dirty in the manifest; the "
                              "run is not refused. Results from such a run correspond to no "
                              "commit and must not be cited as reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than something "
                              "it was derived from. The manifest records which.")
    _args = _parser.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
