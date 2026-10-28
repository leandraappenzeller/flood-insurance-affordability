"""07_acs_nfip_match.py - NFIP x ACS tract matching, the shared upstream input

PURPOSE   Builds the matched tract-level panel the SQ1 FIAR calculation reads.
          This stage owns the MATCHING and nothing beyond it: in-force
          aggregation, the minimum-policies filter with its cross-year
          retention, the ACS income join, the classification of every tract
          that fails that join, and the reconstruction of retired 2010-vintage
          tracts from their 2020 successors. No FIAR ratio is computed here.
INPUTS    data/processed/acs_analysis_<year>.parquet  <- 06
          data/processed/nfip_sfh_analysis.parquet  <- 03
          data/raw/acs22_cousub22_tract22_st09.txt  <- raw download
          data/raw/acs_B19013_<year>.parquet  <- 04
          data/raw/acs_B25119_<year>.parquet  <- 04
          data/raw/tab20_tract20_tract10_natl.txt  <- raw download
            the raw income tables are the matched bases' (B19013 and B25119); the two relationship
            files drive the 2010-vintage reconstruction (step D)
OUTPUTS   data/processed/fiar_sample_counts_B19013.csv  -> 09
          data/processed/fiar_sample_counts_B25119_owner.csv  -> 09
          data/processed/fiar_unmatched_tracts_B19013.csv  -> 09, 09b, 13
          data/processed/fiar_unmatched_tracts_B25119_owner.csv  -> 09, 09b
          data/processed/matched_tract_B19013_<year>.parquet  -> 07b, 09
          data/processed/matched_tract_B25119_owner_<year>.parquet  -> 09
          output/tables/provenance/acs_nfip_match_manifest.json
            one matched_tract file per basis and year; fiar_unmatched_tracts_<basis> (every
            tract-year that fails the ACS join, classified) and fiar_sample_counts_<basis> are
            written beside them but are not in the manifest's /outputs until its D4.8 run (D4.6-1;
            manifest_outputs)
            log output/logs/acs_nfip_match.log
RUN       python src/07_acs_nfip_match.py [--allow-dirty] [--force]; after 03,
            04 and 06. Pass-capable.
CONTENTS  1 IMPORTS AND RUN CONTEXT                 (imports)
          2 CONSTANTS                               FIPS_TO_STATE_ABBR
          3 INCOME DEFINITIONS                      INCOME_DEFINITIONS
          4 PROVENANCE AND STAGE INPUTS             ANALYSIS_NAME, stage_inputs
          5 STEP D VOCABULARY                       TERRITORY_STATE_FIPS
          6 HELPERS                                 apply_filter
          7 THE IN-FORCE DEFINITION                 in_force_predicate
          8 STEPS A + B                             aggregate_year
          9 STEP C                                  compute_per_year_passing_tracts
          10 STEP D: D1 vintage reconstruction,     interpolate_median_from_b19001
             D2 unmatched-tract diagnostics,        diagnose_unmatched_tracts
             D3 the ACS join (the driver, last)     match_acs
          11 OUTPUT COLUMN ORDER                    _reorder_output
          12 MAIN                                   main
CONTRACT  in_force_predicate (section 7) is THE single SQL definition of "in
          force in year Y" for the whole project: 07b, 09, 09b, 09e, 11b,
          13, 15 and sq2_core load this module and ask it, and
          tests/test_in_force_single_definition.py counts their call sites.
          Its window branch (and counting_unit_label's) is RETIRED (D-CU,
          F-84): config.IN_FORCE_MODE = "snapshot" is the analysis definition,
          the window text stays only because the test licenses this file to
          state it; not deleted, because removing it changes behaviour.
          interpolate_median_from_b19001 is read by 07b_tract_units.py, an
          interface, and public by name since CL-4.12 (F-111).
          VINTAGE_DIAGNOSTIC_CATEGORIES is re-typed in 09b as
          VINTAGE_CATEGORIES (F-76). Also read from outside: INCOME_DEFINITIONS
          (09, 09b, 09d, 09e), the VINTAGE_* outcome names (09b),
          counting_unit_label (07b, 09, 09b, 09e, 15) and
          in_force_snapshot_date (07b, 09, 09b, 09e, 13, 15, sq2_core).
REGISTER  D-CU; F-46; F-76; F-84; C20; PASS-1; F-111

WHAT THE DOWNSTREAM STAGES OWN
  09_SQ1_national.py     the FIAR calculation (FIAR_median / FIAR_mean /
                         FIAR_k), the national distribution and the H1
                         benchmark. It reads the files written here and writes
                         the shared fiar_tract_{basis}_{year}.parquet that the
                         other subquestions consume.
  09b_SQ1_robustness.py  SQ1 robustness (income vintage, building-only,
                         minimum-policies).
  08_NRI.py              the FEMA NRI flood index.

INPUT
-----
  data/processed/nfip_sfh_analysis.parquet      (03_nfip_filters_applied.py)
  data/processed/acs_analysis_{YEAR}.parquet    (06_acs_filters_applied.py)
  data/raw/tab20_tract20_tract10_natl.txt       Census 2020↔2010 tract
                                                relationship file
  data/raw/acs22_cousub22_tract22_st09.txt      Census 2022 Connecticut
                                                relationship file — the second
                                                half of the CT legacy-county →
                                                planning-region tract rename
                                                (see core_geo)
  data/raw/acs_{TABLE}_{YEAR}.parquet           (04_acs_data_load.py) the RAW
                                                pre-06-filter income extract of
                                                each income basis, read only to
                                                separate "suppressed income"
                                                from "tract-vintage mismatch"

Every one of them is declared in stage_inputs() and checked by
core_io.validate_inputs() before any work begins: a missing input raises and
names its producer, and all of them are hashed into the manifest and tested for
staleness. Nothing this stage reads is optional.

OUTPUT  (one complete set per INCOME BASIS — see INCOME DEFINITIONS below)
--------------------------------------------------------------------------
  data/processed/matched_tract_{BASIS}_{YEAR}.parquet
      One row per tract in the analysis sample, directly matched or
      vintage-reconstructed: NFIP premium statistics, ACS median_hh_income, the
      16 B19001 bracket counts, and the provenance a downstream reader needs in
      order to know what the denominator IS —
        income_basis             which ACS variable median_hh_income holds
        income_moe /             the ACS 90% margin of error for that variable,
        income_moe_source_column and the column it was read from
        income_vintage_rescued   True where the income was reconstructed from
                                 2020 successors instead of read from ACS
        vintage_topology         "direct_match", or the official Census
                                 relationship class of the reconstruction
        income_rescue_method     in words, how the income was obtained
        counting_unit            what one counted record is
      No FIAR ratios; 09_SQ1_national.py adds those.
  data/processed/fiar_unmatched_tracts_{BASIS}.csv
      One row per tract-YEAR that failed the DIRECT ACS match, labelled by
      cause: territory, ct_reorg, suppressed, other, and the three vintage
      outcomes (vintage_rescued, vintage_requires_allocation,
      vintage_unrescued). Not a list of dropped tracts: vintage_rescued rows
      were reconstructed afterwards and DO appear in the matched file. Columns
      written: year, fips11, state_fips, propertyState, n_policies, category,
      vintage_topology, n_successors, max_predecessors_per_successor,
      vintage_unrescued_reason — the last four empty outside the vintage
      categories, so an exclusion can be read off the file itself.
  data/processed/fiar_sample_counts_{BASIS}.csv
      per-year raw (Steps A+B) vs. final (Steps C+D) tract and policy counts.

INCOME DEFINITIONS
------------------
Steps A-C are income-independent: they aggregate NFIP policies and apply the
minimum-policies filter, which knows nothing about ACS. Only Step D (the ACS
join) depends on which median income is the FIAR denominator, so the script
runs Step D once per entry in INCOME_DEFINITIONS and writes one output set per
entry. The files are named after the ACS table the denominator comes from:

  B19013        median_hh_income        (B19013_001E, universe "Households")
                the analysis denominator; every SQ1-SQ3 result is built on it
  B25119_owner  median_hh_income_owner  (B25119_002E, universe "Occupied
                housing units — owner occupied") — carried for inspection

The B25119_owner set is produced so the owner-occupied denominator can be
examined; it does NOT feed the primary SQ1 analysis, and it receives no vintage
reconstruction (see VINTAGE_RESCUE_BASES). B25119_001 (all occupied units) is
deliberately NOT among the definitions: 05_acs_quality_check.py CHECK 8 measured
it as an EXACT duplicate of B19013_001 in every tract, so a FIAR built on it
would reproduce the B19013 numbers to the dollar.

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
  C    compute_per_year_passing_tracts()    minimum-policies threshold, with the
       + cross-year retention in main()     cross-year retention applied as a
                                            separate, explicitly printed step
  D    match_acs()                          ACS inner join (no FIAR ratios);
       diagnose_unmatched_tracts()          classify every unmatched tract;
       rescue_vintage_tracts()              reconstruct income for retired 2010
                                            tracts from exact-partition
                                            successors;
       verify_vintage_orphan_hypothesis()   re-geocoding consistency diagnostic

  "Rescue" appears in this file for two unrelated mechanisms, and they are not
  statistically related: CROSS-YEAR RETENTION (Step C) keeps a tract that fails
  the policy threshold in one year because it clears it in another, while
  VINTAGE RECONSTRUCTION (Step D) rebuilds an ACS income for a retired 2010
  GEOID from its 2020 successors.

VINTAGE OUTCOME CONTRACT
------------------------
  Every tract that fails the ACS match on a 2010-vs-2020 boundary mismatch ends
  in exactly one of three outcomes, and none of them is silent:

    vintage_rescued              exact-partition topology (one_to_one or
                                 pure_split), EVERY official 2020 successor
                                 present with usable ACS data, and a usable
                                 grouped-data median estimated from their summed
                                 B19001 counts.
    vintage_requires_allocation  merge or many_to_many topology: a successor is
                                 shared with another legacy tract, so any
                                 reconstruction would need an allocation rule.
                                 A methodological exclusion, not a failure.
    vintage_unrescued            exact-partition topology but a required
                                 successor is missing or unusable, or the summed
                                 B19001 distribution yields no usable median, or
                                 the GEOID has no official relationship, or the
                                 income basis is not vintage-reconstructed at
                                 all. vintage_unrescued_reason says which.

  A partial partition is never reconstructed and a failed grouped-data median is
  never replaced by another estimator: both are refusals.

AUDIT TRAIL
-----------
  apply_filter() + print_attrition_report() give a consistent, auditable record
  of what each filter removed. The unmatched "why" (Step D) and the raw-vs-final
  reconciliation are computed fresh on every run rather than hardcoded, because
  a hardcoded narrative went stale once when the upstream extracts were
  regenerated.

COUNTING UNIT  (see docs/preregistration_sq1.md)
------------------------------------------------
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
              (03b_counting_unit_A_window_vs_snapshot.csv; 03b deleted in CL-5.3). Retained only to
              reproduce pre-correction results; never for thesis outputs.

  Every output frame carries a counting_unit column stating which of the two it
  is, because n_policies keeps its name in both.

LIMITATION
----------
  The redacted NFIP data carry no stable property identifier, so records cannot
  be linked into household histories: the snapshot counts policies in force, not
  distinct insured households, and a household that switches carrier or rewrites
  its policy mid-term cannot be traced across the change. The analysis is framed
  as policies in force at tract level, consistent with the proposal.
"""

# #####################################################################
# 1  IMPORTS AND RUN CONTEXT
# #####################################################################
import argparse
import os
import sys
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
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

# YEARS comes from the RUN CONTEXT, not from config, so a pass runs on its own
# pair. With FIA_PAIR unset this is exactly `config.YEARS` — same values, same
# list type — so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)
# The project's single Census-geography harmonisation. 07 and 10_SQ2_indicators
# are the two paths that turn an NFIP tract key into one the ACS/NRI universe
# can be joined on, and they call the SAME mapping from here.
import core_geo

# 04 owns the ACS vintage registry. Reaching it keeps ONE definition of
# which analysis years have a level statistic at all.
_acs = core_io.load_sibling("04_acs_data_load.py", "_acs_for_07")

# #####################################################################
# 2  CONSTANTS
# #####################################################################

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
# the vintage reconstruction estimates a combined median from the summed bracket
# distribution (here), and the FIAR calculation builds FIAR_k from them
# (09_SQ1_national.py). The names are core_stats.B19001_COLS, the key order of
# core_stats.B19001_BOUNDS; the bracket->dollar midpoints are
# core_stats.B19001_MIDPOINTS, and the FIAR_k columns themselves are built by
# the FIAR calculation 09_SQ1_national.py runs, not here.
B19001_COLS: list[str] = list(core_stats.B19001_COLS)

# #####################################################################
# 3  INCOME DEFINITIONS  (the FIAR denominator, one output set each)
# #####################################################################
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
#                  may a retired 2010 tract's median for this basis be estimated
#                  from the summed B19001 bracket distribution of its 2020
#                  successors? TRUE only for B19013: B19001 is the all-household
#                  income distribution, so a median estimated from it estimates
#                  B19013's quantity and nothing else. No owner-occupied bracket
#                  table is pulled, so B25119_owner has no such distribution and
#                  receives no vintage reconstruction at all — see
#                  VINTAGE_RESCUE_BASES, which is the rule match_acs() enforces.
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
# universe         WHOSE income the median describes, written verbatim into the
#                  SQ1 manifests. A reader needs it to know what a ratio built
#                  on this denominator means: an owner-occupied median describes
#                  a different (and richer) population than the all-household
#                  median, so the two ratios are not two estimates of one
#                  quantity. The value is the ACS universe label of the
#                  variable itself, not a project gloss.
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

# The basis every SQ1-SQ3 result is built on. Used for the console sections that
# would otherwise be printed once per basis (the re-geocoding diagnostic, the
# raw-vs-final reconciliation), and by downstream scripts as the default file to
# read.
PRIMARY_INCOME_BASIS = "B19013"

# Parquet / CSV filenames (relative to PROCESSED_DATA_DIR)
NFIP_ANALYSIS_FILENAME = core_io.NFIP_ANALYSIS_FILENAME
ACS_ANALYSIS_FILENAME_TMPL = core_io.ACS_ANALYSIS_FILENAME_TMPL
MATCHED_TRACT_FILENAME_TMPL = core_io.MATCHED_TRACT_FILENAME_TMPL
FIAR_UNMATCHED_FILENAME_TMPL = core_io.UNMATCHED_TRACTS_FILENAME_TMPL
# Per-year raw (Steps A+B) vs. final (Steps C+D) sample counts. Attrition
# accounting is owned here, so downstream scripts (the SQ1 distribution, the
# attrition-flow figure) read this file instead of recomputing the raw in-force
# totals. Steps A+B are income-independent, so the raw columns are identical
# across bases; the final columns are not.
FIAR_SAMPLE_COUNTS_FILENAME_TMPL = core_io.FIAR_SAMPLE_COUNTS_FILENAME_TMPL

# Census 2020↔2010 tract relationship file (relative to RAW_DATA_DIR). Download
# from https://www2.census.gov/geo/docs/maps-data/data/rel2020/tract/
# tab20_tract20_tract10_natl.txt and place it at raw_dir/<filename>. Declared in
# stage_inputs() as a required input: core_io.validate_inputs() raises if it is
# absent, so the vintage reconstruction is never silently skipped. The
# os.path.exists() guards further down are for direct callers (tests, ad-hoc
# runs) that bypass main().
CROSSWALK_FILENAME = core_io.CROSSWALK_FILENAME

# Census 2022 Connecticut relationship file (relative to RAW_DATA_DIR), the
# second input to the CT tract rename. Download from
# https://www2.census.gov/geo/docs/maps-data/data/rel2022/ and place it at
# raw_dir/<filename>. See core_geo for what the rename is and why it is a rename.
# Also required: without it every Connecticut tract fails the ACS match, and a
# geography fix that fails quietly is what produced 867 apparent zero-policy CT
# tracts in SQ3.
CT_RELATIONSHIP_FILENAME = core_geo.CT_RELATIONSHIP_FILENAME

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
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
    """Every file this stage reads: the NFIP extract, the ACS analysis tables,
    the RAW per-basis ACS income extracts, and the two Census relationship files.

    All are declared non-optional, so core_io.validate_inputs() raises on a
    missing one before the stage runs, and all are hashed into the manifest and
    checked for staleness. The raw extracts belong here because Step D's
    classification depends on them: they are what separates a suppressed income
    from a tract-vintage mismatch, so a stale one silently moves tracts between
    two categories."""
    proc = os.path.join(base_dir, PROCESSED_DATA_DIR)
    raw = os.path.join(base_dir, RAW_DATA_DIR)
    nfip = os.path.join(proc, NFIP_ANALYSIS_FILENAME)
    # depends_on (C25): what each input is DERIVED FROM, read off the code that
    # writes it, so core_io.assert_inputs_not_stale has something to compare.
    # 03 writes the analysis extract from the prefilter (03:461-483). The
    # prefilter only, exactly as 03b declares the same file (03b:170-173).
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
        # () by decision: 04 writes these from the Census API (04:657-661) and
        # declares no file input (04:69-79), so nothing here can be newer.
        for spec in INCOME_DEFINITIONS.values():
            inputs.append(core_io.StageInput(
                path=os.path.join(raw, str(spec["raw_filename"]).format(year=year)),
                produced_by="04_acs_data_load.py",
                depends_on=()))
    # () by decision for both Census files: manual downloads, which nothing in
    # src/ writes, so there is no file they could be derived from.
    inputs.append(core_io.StageInput(
        path=os.path.join(raw, CROSSWALK_FILENAME),
        produced_by="(downloaded from the Census tract relationship files)",
        depends_on=()))
    inputs.append(core_io.StageInput(
        path=os.path.join(raw, CT_RELATIONSHIP_FILENAME),
        produced_by="(downloaded from the Census 2022 Connecticut relationship files)",
        depends_on=()))
    return inputs

# The RAW (pre-06-filter) ACS income parquet is named per income basis in
# INCOME_DEFINITIONS["<basis>"]["raw_filename"] and read only by
# diagnose_unmatched_tracts(). It separates "the tract does not exist in this ACS
# vintage" (a 2010-vs-2020 boundary mismatch) from "the tract exists but was
# dropped for a suppressed median" — two causes that look identical from inside
# acs_analysis_{year}.parquet alone.

# #####################################################################
# 5  STEP D VOCABULARY (unmatched classes, vintage outcomes, rescue bases)
# #####################################################################

# --- Step D unmatched-tract classification (see diagnose_unmatched_tracts) ---
# Territory state FIPS codes: ACS 5-year publishes no tract-level income
# estimates for these. American Samoa (60), Guam (66), N. Mariana Is. (69),
# Puerto Rico (72), U.S. Virgin Islands (78).
# Census definitions -- do not edit
TERRITORY_STATE_FIPS: set[str] = {"60", "66", "69", "72", "78"}

# Connecticut's 8 legacy counties (FIPS 09001-09015: Fairfield, Hartford,
# Litchfield, Middlesex, New Haven, New London, Tolland, Windham). The Census
# Bureau replaced these with 9 "Connecticut Planning Regions" (09110-09190)
# as the official county-equivalent geography for 2020-Census-boundary
# products (effective vintage 2022+); an NFIP row still geocoded to a legacy
# county FIPS cannot match the ACS tract universe used here — a county-level
# vintage break, distinct from the tract-level 2010-vs-2020 mismatch.
#
# The rename is applied (core_geo, called from match_acs below), so this set no
# longer describes tracts that are lost. It stays live for the classification:
# diagnose_unmatched_tracts labels anything that still reaches it with a legacy
# prefix as ct_reorg, which is where a regression in the rename would show up.
# Imported from core_geo rather than redefined, so 07 and 10_SQ2_indicators
# cannot drift apart on which eight codes these are.
CT_LEGACY_COUNTY_FIPS: set[str] = set(core_geo.CT_LEGACY_COUNTY_FIPS)

# --- Step D vintage outcomes ------------------------------------------------
# A retired 2010 tract can be reconstructed from its 2020 successors only where
# the official Census relationship makes those successors an exact partition of
# it; core_geo.classify_vintage_topology() decides that from the relationship
# file alone. The three outcomes below are what a reader of
# fiar_unmatched_tracts_{basis}.csv sees.
#
#   vintage_rescued               one_to_one or pure_split, reconstructed. The
#                                 successors partition the legacy tract with no
#                                 gap and no overlap, so their summed B19001
#                                 counts describe the legacy tract's own
#                                 geography — the median is then ESTIMATED from
#                                 those grouped counts (see
#                                 interpolate_median_from_b19001).
#   vintage_requires_allocation   merge or many_to_many. NOT a failed rescue and
#                                 must never be described as one: at least one
#                                 successor also contains another legacy tract,
#                                 so any reconstruction would have to split that
#                                 successor between them. This project has no
#                                 allocation rule and does not invent one, so the
#                                 tract is excluded deliberately.
#   vintage_unrescued             an exact-partition tract whose ACS successors
#                                 are unavailable, or a GEOID the relationship
#                                 file does not contain at all.
VINTAGE_RESCUED = "vintage_rescued"
VINTAGE_REQUIRES_ALLOCATION = "vintage_requires_allocation"
VINTAGE_UNRESCUED = "vintage_unrescued"

# Every retired-2010 tract ends in exactly one of the three outcomes above, so
# the diagnostic that pivots them across years reads all of them. "vintage" is
# the transient label diagnose_unmatched_tracts() assigns before the outcome is
# decided; it reaches the CSV only if no vintage routing ran at all.
VINTAGE_DIAGNOSTIC_CATEGORIES: tuple[str, ...] = (
    "vintage", VINTAGE_RESCUED, VINTAGE_REQUIRES_ALLOCATION, VINTAGE_UNRESCUED)

# WHY a tract was left unrescued, carried per row into
# fiar_unmatched_tracts_{basis}.csv so the exclusion never has to be re-derived.
# A VINTAGE_REQUIRES_ALLOCATION row carries none of these: it is a
# methodological decision about geography, not a gap in the data.
UNRESCUED_MISSING_SUCCESSOR_ACS: str = "missing_successor_acs"
UNRESCUED_DEGENERATE_BRACKETS: str = "degenerate_b19001_distribution"
UNRESCUED_NO_RELATIONSHIP: str = "no_official_relationship"
UNRESCUED_BASIS_WITHHELD: str = "income_basis_not_vintage_rescued"

# How the income on a row was obtained, stamped per row so a downstream consumer
# can tell a reconstructed denominator from a directly measured one without
# re-deriving the geography. INCOME_RESCUE_METHOD_EXACT is stamped ONLY on a row
# whose grouped-data reconstruction actually ran and returned a usable median.
INCOME_RESCUE_METHOD_EXACT: str = (
    "B19001 successor brackets summed over exact partition; grouped-data "
    "median interpolated")
INCOME_RESCUE_METHOD_NONE: str = "not rescued - ACS median read directly"

# WHICH INCOME BASES MAY BE VINTAGE-RECONSTRUCTED AT ALL.
# Only B19013, because only it has a bracket DISTRIBUTION (B19001) that can be
# summed over an exact partition. B25119_owner has no owner-occupied bracket
# table, and an AREA-WEIGHTED AVERAGE OF SUCCESSOR MEDIANS is not a
# reconstruction: a median is not a linear operator, so that average is an
# estimator carrying an allocation assumption, and it is not used. B25119_owner
# therefore receives no vintage rescue at all: it is an inspection basis feeding
# no SQ1-SQ3 result, so no downstream number depends on it.
VINTAGE_RESCUE_BASES: frozenset[str] = frozenset({"B19013"})

# Type alias for the attrition log: (filter_id, description, n_removed, n_remaining)
AttritionLog = core_io.AttritionLog


# #####################################################################
# 6  HELPERS  (pattern mirrors 03 / 06)
# #####################################################################

#: core_io's (D4.4: one copy for 03, 06, 07 and 10_SQ2_threshold).
apply_filter = core_io.apply_filter


# #####################################################################
# 7  THE IN-FORCE DEFINITION  (one function, every call site in the project)
# #####################################################################
# Everything that asks "is this record in force in year Y" asks here. The
# condition is written once, and tests/test_in_force_single_definition.py
# keeps it that way.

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


def in_force_sql_checked(year: int, alias: str = "") -> str:
    """in_force_predicate(*year*, alias=*alias*), checked against config before use.

    The ONE checked wrapper of the project (D4.4; before, five private copies in
    07b, 09c, 13, 15 and sq2_core; 09c deleted in CL-5.3). It never writes the
    condition out: it asserts
    that what in_force_predicate returned is the condition config.IN_FORCE_MODE
    declares - under "snapshot" the resolved snapshot date and not the annual
    window's year-open bound, under "window" the reverse - and raises otherwise.

    The check exists because the failure it catches is SILENT: a predicate that
    drifted back to the window would count policy TERMS on one side of a join
    with the tract files and policies in force on the other (or report a
    national stock roughly twice the size), and nothing in the numbers would
    look wrong. tests/test_in_force_single_definition.py holds it as the only
    definition and counts its call sites per module.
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
    """A short, self-describing statement of what ONE retained record is, carried
    into every artefact as the `counting_unit` column and into every manifest.

    n_policies keeps its name because downstream scripts read it; this string is
    what stops the name from being read as a fact about the data."""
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
    """
    Steps A and B: filter to the records in force in *year* and aggregate them
    to census-tract level.

    "In force in year Y" is defined by in_force_predicate() and by nothing here.
    The returned frame carries a `counting_unit` column stating in words what
    one counted record is, so a tract aggregate cannot be read under the wrong
    definition.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Active DuckDB connection.
    nfip_path : str | pd.DataFrame
        Absolute path to nfip_sfh_analysis.parquet, or a frame with the same
        columns (registered on *con* for the query and unregistered after).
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
        -- (rateMethod = 'RatingEngine'; see 02_nfip_quality_check.py). Used by
        -- the SQ1 dispersion check to stratify tracts and rule out RR2.0's
        -- known mechanical re-rating of upper-tail premiums as the sole driver.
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
    # n_policies keeps its name (10/11/12/13/09b read it), so this column is what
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
    """
    Step C support: for each year, which tracts clear the minimum-policies
    threshold ON THEIR OWN (no cross-year information involved yet).

    Deliberately split from the CROSS-YEAR RETENTION applied in main(): a tract
    that fails its own year's threshold is retained anyway if it clears the
    threshold in a different analysis year, so a tract's presence in year Y's
    sample can depend on year Y+1's data. That is easy to miss if it is folded
    into one filter, so main() prints it as a separate labelled step right after
    Filter C and never merges it into Filter C's removed/remaining count.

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
    """Step C on one year's tract aggregate: the minimum-policies floor.

    A tract is kept when n_policies >= *min_policies*. With *retained_keys*
    (main() passes the tracts that clear the floor in ANY OTHER analysis year:
    the CROSS-YEAR RETENTION) a tract below the floor is kept too when its
    fips11 is among them; with None, the floor alone decides. The removal is
    logged as filter "C" in *attrition_log* (a throwaway list when None) under
    *description* (default "n_policies < <min_policies>").

    Returns (kept frame, the rows kept ONLY through *retained_keys*), the
    second taken before the filter so main() can print the retention apart.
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
    """
    ESTIMATE median household income from B19001 income-bracket counts, using
    the standard grouped-data median formula:

        median = L + ((n/2 − F) / f) × w

    where L = lower bracket boundary, n = total households, F = cumulative
    count below the median bracket, f = count in the median bracket,
    w = bracket width.

    Used by rescue_vintage_tracts() on the summed bracket counts of a retired
    2010 tract's 2020 successors. Two distinct claims are involved and only the
    first is exact: summing whole successor bracket COUNTS over a verified exact
    partition reconstructs the legacy tract's grouped income distribution
    without any spatial allocation, whereas recovering a continuous median from
    grouped brackets is an INTERPOLATION under the within-bracket uniformity
    assumption, not an observed median.

    The estimate is nevertheless preferable to a weighted average of the
    successors' published medians, which is biased because the median is not a
    linear operator: weighted_avg(medians) ≠ median(combined distribution).

    The open top class is closed at core_stats.B19001_OPEN_TOP_CLOSE, the same
    closure its midpoint in core_stats.B19001_MIDPOINTS is computed under, so
    this estimate and FIAR_k in 09_SQ1_national.py rest on one assumption.
    Returns NaN if the total count ≤ 0 or the median bracket has zero count.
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
    """
    Reconstruct ACS income for a retired 2010 tract from its 2020 successors,
    using the Census 2020↔2010 tract relationship file
    (tab20_tract20_tract10_natl.txt).

    ONLY EXACT-PARTITION GEOGRAPHY IS ACCEPTED. A tract is reconstructed only
    where core_geo classifies it one_to_one or pure_split: its 2020 successors
    then partition it with no gap and no overlap, so summing their WHOLE B19001
    bracket counts describes the legacy tract's own geography and no other. What
    is deterministic here is the GEOGRAPHY — the official relationship topology
    and the bracket-count sum over it. The median is then ESTIMATED from those
    grouped counts by interpolate_median_from_b19001(); a grouped-data median
    is an interpolation, not an observed value.

    A merge or many_to_many tract is REFUSED, not approximated. There at least
    one successor also contains another 2010 tract, so its bracket counts
    describe a larger geography; attributing them to the legacy tract inflated
    its median by a factor of about 1.5 at the median and by up to 147x on the
    live data. Using such a successor would require splitting it between its
    predecessors — an allocation assumption this project does not make. Those
    tracts come back in the second return value carrying
    VINTAGE_REQUIRES_ALLOCATION, and the caller reports them as a deliberate
    exclusion rather than a failure.

    THE PARTITION MUST BE COMPLETE. Summing an exact partition reconstructs the
    legacy tract only if EVERY official successor is there: with one missing, the
    sum covers a sub-area of the tract while claiming to describe the whole of
    it. So the successor set required by the relationship file is compared, as a
    SET of GEOIDs rather than a count, against the successors that carry every
    ACS field the reconstruction reads. Any difference and the tract is refused
    with UNRESCUED_MISSING_SUCCESSOR_ACS — never reconstructed from whichever
    successors happen to be available.

    A FAILED RECONSTRUCTION IS NOT A LICENCE TO CHANGE ESTIMATOR. If the summed
    distribution cannot yield a usable grouped-data median (non-finite or
    non-positive), the tract is refused with UNRESCUED_DEGENERATE_BRACKETS. There
    is no fallback: no area weighting, no averaging of successor medians, no
    dominant-successor choice. INCOME_RESCUE_METHOD_EXACT is therefore stamped
    only where the grouped-data method actually produced the number.

    For each accepted tract this locates its 2020 successors, fetches their ACS
    rows from df_acs (already loaded in match_acs), sums the B19001 counts and
    hh_total across them (counts, never rates), and estimates the median from
    the summed distribution.

    *rescue_from_brackets* must be True: the bracket sum is defined only for the
    all-household median (B19013), because B19001 is the all-household income
    distribution. False raises: the only other estimator, an area-weighted
    average of successor medians, is not used (see VINTAGE_RESCUE_BASES for why,
    and why B25119_owner receives no reconstruction at all). The argument is
    kept so the refusal is explicit rather than implied by a missing branch.

    The known outlier 36103146105 (Suffolk County, NY — boundary unchanged
    2010→2020 but absent from ACS for an unrelated reason) needs no special
    case: it appears in both crosswalk columns, its "successor" is itself, and
    it still fails the ACS join, so it falls into df_unrescued on its own.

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
    topology : pd.DataFrame | None
        core_geo.classify_vintage_topology() output. Required: without it an
        exact partition cannot be told from a shared successor, and this
        function raises rather than guessing.

    Returns
    -------
    tuple[pd.DataFrame, pd.DataFrame]
        (df_rescued, df_not_rescued). df_rescued carries the columns of a
        normally matched tract row plus vintage_topology and
        income_rescue_method (match_acs sets income_vintage_rescued).
        df_not_rescued carries vintage_outcome, separating
        VINTAGE_REQUIRES_ALLOCATION (a deliberate exclusion) from
        VINTAGE_UNRESCUED, and vintage_unrescued_reason, which says which of the
        three unrescued conditions applied. Every input row comes back in
        exactly one of the two frames.
    """
    if not rescue_from_brackets:
        raise ValueError(
            "rescue_vintage_tracts was called with rescue_from_brackets=False, "
            "which selected the withdrawn area-weighted average of successor "
            "medians. That estimator carries an allocation assumption; only "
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

    # CONNECTICUT GEOGRAPHY, on the SUCCESSOR side. The relationship file
    # predates the county-equivalent change, so its 2020 column carries
    # Connecticut under the LEGACY county codes; without the rename the df_acs
    # merge below would find nothing for any CT successor. This branch IS
    # REACHED BY CONNECTICUT, because a tract can carry a CT identifier problem
    # and a 2010->2020 vintage problem at once, and diagnose_unmatched_tracts
    # routes such a tract to "vintage" like any other.
    #
    # THE ORDER IS FORCED BY THE IDENTIFIERS, not chosen. A 2010-only CT code is
    # not in core_geo's bijection (which covers the 879 legacy-2020 tracts), so
    # renaming it first would be a no-op. The required order is
    #     vintage relationship -> legacy-coded 2020 successor -> CT
    #     harmonisation -> ACS GEOID
    # and the harmonisation is a rename of identifiers, never an allocation.
    # Verified per tract in ctr03_transformation_order.csv.
    #
    # GEOID_TRACT_10 is deliberately NOT renamed: a retired CT code has no
    # planning-region identity, and a reconstructed row keeps its own GEOID as
    # its key, exactly as in every other state.

    if ct_relationship_path and os.path.exists(ct_relationship_path):
        rel["GEOID_TRACT_20"], _ = core_geo.harmonize_ct_tracts(
            rel["GEOID_TRACT_20"], crosswalk_path, ct_relationship_path)

    # --- THE GATE: only exact-partition geography proceeds ------------------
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

    # Everything below is reached only by an exact partition; re-asserted here
    # rather than trusted from the caller, because a tract that got this far
    # while sharing a successor would silently sum another tract's households
    # into its own.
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

    # --- COMPLETENESS GUARD: the whole partition, or nothing ---------------
    # A successor is USABLE only if it carries every field the reconstruction
    # reads: the median that proves the ACS row exists, all 16 bracket counts,
    # and hh_total. Compared as SETS of GEOIDs rather than as counts, so a
    # duplicated successor id cannot make an incomplete partition look complete.
    required_cols = [c for c in acs_rescue_cols if c != "fips11"]
    sub_with_acs = sub[sub[required_cols].notna().all(axis=1)].copy()
    expected_successors = sub.groupby("GEOID_TRACT_10")["GEOID_TRACT_20"].apply(
        frozenset)
    usable_successors = sub_with_acs.groupby("GEOID_TRACT_10")["GEOID_TRACT_20"].apply(
        frozenset)
    complete = {f for f, exp in expected_successors.items()
                if usable_successors.get(f, frozenset()) == exp}
    # WHY each refused tract was refused, keyed by legacy GEOID, so the caller
    # can persist the reason instead of leaving it to be re-derived.
    reasons: dict[str, str] = {
        f: UNRESCUED_MISSING_SUCCESSOR_ACS
        for f in set(expected_successors.index) - complete}
    sub_with_acs = sub_with_acs[sub_with_acs["GEOID_TRACT_10"].isin(complete)]

    imputed_rows: list[dict[str, object]] = []
    for old_fips, grp in sub_with_acs.groupby("GEOID_TRACT_10"):
        row: dict[str, object] = {"fips11": old_fips}

        # Sum B19001 bracket counts across the successors — all of them.
        #
        # VALID ONLY BECAUSE OF THE TWO GATES ABOVE. The successors of a
        # one_to_one or pure_split tract form an EXACT PARTITION of the legacy
        # tract: they exhaust its land (checked per tract by core_geo) and none
        # of them contains any other 2010 tract (checked by the predecessor
        # count). The completeness guard has then established that every one of
        # them is present with usable data. Under those conditions the summed
        # counts describe the legacy tract's own geography, no larger and no
        # smaller. For a merge or many_to_many tract the same sum would describe
        # a LARGER geography than the tract it is attributed to — measured
        # median inflation about 1.5x, up to 147x — which is why those tracts
        # never reach here.
        b19001_counts = {col: float(grp[col].sum()) for col in B19001_COLS if col in grp.columns}
        for col, val in b19001_counts.items():
            row[col] = val
        if "hh_total" in grp.columns:
            row["hh_total"] = float(grp["hh_total"].sum())

        # Estimate the median from the combined B19001 distribution: the
        # standard grouped-data median, which avoids the bias of averaging
        # medians (a median is not linear) but is an interpolation rather than
        # an observed value.
        #
        # A degenerate distribution is a DATA INSUFFICIENCY, not permission to
        # reach for another estimator. The tract is refused and routed to
        # VINTAGE_UNRESCUED, which is also what keeps
        # INCOME_RESCUE_METHOD_EXACT truthful: no row can carry it without the
        # grouped-data method having produced its median.
        median_interp = interpolate_median_from_b19001(b19001_counts)
        if not (np.isfinite(median_interp) and median_interp > 0):
            reasons[old_fips] = UNRESCUED_DEGENERATE_BRACKETS
            continue
        row["median_hh_income"] = median_interp

        imputed_rows.append(row)

    def _rest(unrescued_eligible):
        """The three non-reconstructed groups, each carrying WHY it was not.

        Kept distinct on purpose: an allocation-requiring tract is a deliberate
        methodological exclusion, an unrescued one is a data gap, and an
        unmapped one is a geography gap. Collapsing them would make the
        unmatched CSV say 'rescue failed' about a decision."""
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
    # Provenance: by which method this row's income was obtained.
    # income_vintage_rescued is a bool and cannot say that much, and a
    # downstream stage should not have to re-derive the topology to find out.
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
    """
    Step D support: classify *why* each tract in df_unmatched has no ACS
    match, checked directly against the data on every run.

    THE CATEGORIES ARE A REPORTING LAYER OVER INDEPENDENT PROPERTIES. A tract
    can be BOTH a Connecticut identifier problem AND a 2010-vs-2020 vintage
    problem; four of them are. Deriving the properties first and assigning the
    category afterwards is what stops the first matching label from erasing the
    information the reconstruction needs.

    Four causes (see TERRITORY_STATE_FIPS / CT_LEGACY_COUNTY_FIPS), tested in
    this order so each tract is counted once:
      1. territory   — state FIPS is a US territory (no ACS tract income data).
      2. ct_reorg    — county FIPS is one of CT's 8 legacy counties, replaced
                        in the ACS tract universe by 9 planning regions, AND the
                        tract is not also a retired 2010 code (if it is, it is
                        a vintage mismatch the reconstruction can reach, and it
                        is classified "vintage" — see the CONNECTICUT note).
      3. suppressed  — the 11-digit tract DOES exist in the RAW (pre-06-filter)
                        ACS extract (raw_acs_fips), but 06_acs_filters_applied.py
                        dropped it because median_hh_income was suppressed/NaN.
                        Not a geography mismatch at all — checked explicitly so
                        it is never folded into "vintage" by mistake.
      4. vintage     — the tract is absent even from raw_acs_fips, but its
                        5-digit county prefix IS present there: a genuine
                        2010-vs-2020 Census tract boundary mismatch (the tract
                        ID itself was never published under this ACS vintage).
    Anything left over is "other" and is printed as a warning rather than
    silently absorbed.

    CONNECTICUT, AND WHY THE COUNTY PROXY NEEDED A SECOND ROUTE. The vintage
    test asks whether the tract's COUNTY still exists in this ACS vintage, as a
    cheap proxy for "the county is fine, it is the tract ID that is retired".
    That proxy is sound everywhere except Connecticut, where the county
    equivalents themselves were replaced: a retired CT 2010 tract has county
    prefix 09001-09015, none of which appears in the ACS universe, so the proxy
    answers "no" for a tract whose only real problem is its vintage. Where
    *crosswalk_2010_fips* is supplied, such a tract reaches "vintage" through a
    second route — direct evidence from the official relationship file. The
    route is gated on the CT legacy prefix, so no tract outside Connecticut can
    take it.

    Parameters
    ----------
    df_unmatched : pd.DataFrame
        Rows of the tract aggregate that failed the ACS fips11 match
        (fips11, n_policies columns required).
    crosswalk_2010_fips : set[str] | None
        Every GEOID_TRACT_10 in the Census 2020<->2010 relationship file. Used
        ONLY for Connecticut (see the CONNECTICUT note above). None, the
        default, disables the second route and classifies by the county proxy
        alone.
    topology : pd.DataFrame | None
        core_geo.classify_vintage_topology() output. When given, every vintage
        row gains vintage_topology, n_successors and
        max_predecessors_per_successor IN THE RETURNED FRAME, so the caller can
        route the tract without re-deriving the relationship. main() does not
        write these three columns to the unmatched CSV.
    raw_acs_fips : set[str]
        The ACS fips11 codes in the RAW per-basis income parquet, i.e. BEFORE
        06_acs_filters_applied.py's median_hh_income filter. Distinguishes
        "tract never existed in this ACS vintage" (vintage) from "tract existed
        but was filtered out downstream" (suppressed); both look identical —
        simply absent — from inside acs_analysis_{year}.parquet.
    year : int
        Analysis year (for the printed label, and an added "year" column).

    Returns
    -------
    pd.DataFrame
        A copy of df_unmatched with "category" (one of "territory", "ct_reorg",
        "suppressed", "vintage", "other"), "year", and the three topology
        columns above. match_acs() relabels the vintage rows afterwards with the
        outcome each one received; main() persists the result to
        fiar_unmatched_tracts_{basis}.csv, which the by-state mismatch figures
        read.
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

    # --- independent PROPERTIES, before any category is assigned -----------
    is_territory = state_fips.isin(TERRITORY_STATE_FIPS)
    # A property, not yet a category: "this tract carries a Connecticut legacy
    # county prefix". Whether that is the reason it failed to match is decided
    # below, after the vintage question has been asked.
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
    # ct_reorg keeps its meaning: a Connecticut identifier that the planning-region
    # rename could not resolve AND that the vintage route cannot reach either.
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
    # The category says WHY the tract failed the ACS match; the topology says
    # whether it can be reconstructed without an allocation assumption. Two
    # different questions, so both travel.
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
    """
    Re-geocoding CONSISTENCY diagnostic: pivot the combined unmatched-tract table
    across the analysis years and report whether the retired-2010 tracts behave
    as a stable set whose policies in force drain away over time.

    Two observations are reported:
      1. whether the same GEOIDs appear in both years, i.e. whether the set is
         stable rather than churning;
      2. whether policies in force within that stable set decline from the
         earlier year to the later one.

    Persistence of retired GEOIDs combined with declining policies in force is
    CONSISTENT WITH progressive FEMA re-geocoding of 2010-GEOID policies onto
    2020 tract identifiers. The diagnostic does not establish that mechanism
    causally: it observes a pattern, and rules out neither lapsing coverage in
    those tracts nor any other cause of the same two observations.

    SCOPE. The pivot reads EVERY vintage outcome — reconstructed,
    allocation-required and unrescued alike (VINTAGE_DIAGNOSTIC_CATEGORIES) —
    because the question is about tract GEOGRAPHY, which is prior to whether a
    given tract turned out to be reconstructible. Restricting it to the
    reconstructed subset would answer a different question, and would make the
    overlap partly mechanical: the same exact-partition tracts qualify in both
    years. The per-year breakdown printed first shows how the population
    divides, so reconstruction eligibility stays visible without being mixed
    into the geography question.

    Prints to stdout; no return value. main() has already written the underlying
    table to fiar_unmatched_tracts_{basis}.csv.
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

    # How the population divides, so the geography question and the
    # reconstruction-eligibility question stay separable.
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
    """
    Step D: inner-join the tract aggregate with the ACS analysis file, then
    append the vintage-reconstructed tracts. Returns the matched tract frame
    (NFIP premium statistics + ACS median income + B19001 brackets).

    *income_col* names the ACS column to use as the FIAR denominator. It is
    RENAMED to median_hh_income immediately after loading, so everything below
    this point — the suppression drop, the reconstruction, the merge, the output
    column order, and 09's sq1_core.compute_fiar_ratios — is written once and
    works for every income basis. The caller records which variable it actually
    was in the income_basis column.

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

    Inner join: tracts with no ACS match leave here. WHY each one is unmatched is
    classified live by diagnose_unmatched_tracts() rather than asserted, and
    retired-2010 tracts on exact-partition geography are then reconstructed and
    appended, so a row in df_unmatched is not necessarily a row lost from the
    sample.

    The caller's frame is NEVER modified: df_tract is copied on entry, so the
    fips11 normalisation, the Connecticut rename and the two state columns all
    happen on this function's own copy. That is what makes the per-basis runs
    independent — each one starts from the same Step C frame and performs its
    own geography harmonisation, so the console report of that harmonisation
    describes this basis rather than what an earlier basis left behind, and the
    order of INCOME_DEFINITIONS cannot influence any output.

    Parameters
    ----------
    df_tract : pd.DataFrame
        Tract-level aggregate (from Step C).
    acs_path : str | pd.DataFrame
        Absolute path to acs_analysis_{year}.parquet, or a frame with its
        columns (only the columns read from the file are taken from it).
    raw_acs_income_path : str | pd.DataFrame
        Absolute path to this basis's RAW income parquet (before
        06_acs_filters_applied.py's median_hh_income filter), or a frame with
        its fips11 column — passed through to
        diagnose_unmatched_tracts() to tell a genuine 2010-vs-2020 tract-vintage
        mismatch apart from a tract that exists in this ACS vintage but was
        dropped for suppressed income.
    year : int
        Analysis year (for the attrition-log description).
    attrition_log : AttritionLog
        Mutable attrition log; one or two entries are appended.

    Returns
    -------
    tuple[pd.DataFrame, pd.DataFrame]
        (df_matched, df_unmatched). df_matched has one row per directly matched
        or vintage-reconstructed tract, with ACS income + B19001 brackets joined
        on and no FIAR columns. df_unmatched is the classified output of
        diagnose_unmatched_tracts(), with the vintage rows relabelled by the
        outcome each received — so it includes the reconstructed tracts, which
        are also present in df_matched.
    """
    # Load only the columns needed from ACS (all 50 states + DC), plus the
    # denominator's 90% MARGIN OF ERROR where the basis names one. The MOE is
    # carried, not used here: without it every downstream consumer treats the
    # tract income as measured exactly, which for a 5-year estimate on a small
    # tract it is not. It is renamed to a FIXED schema position (income_moe) and
    # the ACS column it came from is recorded beside it, so the column order is
    # basis-independent while the provenance stays unambiguous.
    # Copy on entry: see the docstring. Every assignment below writes to this
    # copy, so the caller's Step C frame reaches the next income basis untouched.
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

    # Defensive normalisation: zero-pad both FIPS columns to 11 characters. In
    # the FEMA NFIP parquet censusTract is a string of 11 digits, so this is a
    # no-op on the current data; it guards against the column arriving as int64
    # (drops the leading zero for states 01–09) or float64 (appends ".0"):
    #   int64   6037204500   → str() → "6037204500"   → zfill(11) → "06037204500"
    #   float64 6037204500.0 → str() → "6037204500.0" → split(".")[0] → zfill(11) → "06037204500"
    df_tract["fips11"] = df_tract["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    df_acs["fips11"]   = df_acs["fips11"].astype(str).str.split(".").str[0].str.zfill(11)

    # CONNECTICUT GEOGRAPHY, applied here and nowhere else on this side of the
    # join. The ACS file carries the 2022 planning-region tract GEOIDs while
    # NFIP records can still carry the legacy county-based ones, which match
    # nothing in the ACS universe. core_geo renames the key — a bijection over
    # the two official Census tract universes, so a rename, not an allocation
    # and not an imputation.
    #
    # It runs AFTER the zero-padding (the mapping is keyed on 11-digit strings)
    # and BEFORE the match, the only position where it changes what matches.
    # Rows outside Connecticut are returned unchanged, so this is a no-op for 49
    # states and DC — pinned by tests/test_ct_geography.py.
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

    # Both state columns are derived from the normalised (and CT-harmonised)
    # fips11, replacing the provisional LEFT(censusTract, 2) and the fragile
    # MODE(propertyState) the SQL could have used. See aggregate_year().
    df_tract["state_fips"]    = df_tract["fips11"].str[:2]
    df_tract["propertyState"] = df_tract["state_fips"].map(FIPS_TO_STATE_ABBR)

    # Capture the unmatched rows BEFORE filtering (apply_filter discards them),
    # apply the drop, then explain it: the action ("removed N") prints first,
    # immediately followed by the indented "why" breakdown for that N, so the
    # console reads cause and effect in that order.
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
        # ONE classification, shared by the diagnosis and the reconstruction.
        # Deriving it twice is how the label in the unmatched CSV and the
        # decision in the rescue would come to disagree about the same tract.
        vintage_topology = core_geo.classify_vintage_topology(
            crosswalk_path, ct_relationship_path or None)
    df_unmatched = diagnose_unmatched_tracts(df_unmatched, raw_acs_fips, year,
                                             crosswalk_2010_fips,
                                             topology=vintage_topology)

    # VINTAGE RECONSTRUCTION, gated twice. The GEOGRAPHY must be an exact
    # partition: a retired 2010 tract is reconstructed from its 2020 successors
    # only where those successors partition it, and a merge or many_to_many
    # tract is excluded deliberately because using it would need an allocation
    # rule. The BASIS must be in VINTAGE_RESCUE_BASES, which is B19013 alone —
    # see that constant for why B25119_owner receives no reconstruction.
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
              f"2010 tract, so reconstruction would need an allocation rule.")
        print(f"      {n_unresc:,} {VINTAGE_UNRESCUED} (ACS successors unavailable, "
              f"or no official relationship).")
        if n_rescued:
            print("      Method: B19001 successor brackets summed over the exact "
                  "partition; median estimated from the summed grouped counts.")
        # Relabel in df_unmatched: the rows stay so the outcome of every vintage
        # tract remains visible to the figures script and the diagnostic below —
        # only their category changes.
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
            # WHY each refused tract was refused, carried into the unmatched CSV
            # rather than left for a reader to reconstruct from the topology.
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
                  f"{sorted(VINTAGE_RESCUE_BASES)} have a bracket distribution "
                  f"that can be summed over an exact partition; averaging "
                  f"successor medians for this basis would be an estimator, not "
                  f"a reconstruction.")
            df_unmatched = df_unmatched.copy()
            is_vintage_row = df_unmatched["category"] == "vintage"
            df_unmatched.loc[is_vintage_row, "vintage_unrescued_reason"] = (
                UNRESCUED_BASIS_WITHHELD)
            df_unmatched.loc[is_vintage_row, "category"] = VINTAGE_UNRESCUED
    # Log the reconstruction as a negative-removal entry so the attrition
    # report's per-filter rows and its Total line stay arithmetically
    # consistent. Outside the if/elif because a basis that reconstructs nothing
    # still has to reach it with n_rescued == 0.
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

    # PROVENANCE OF THE DENOMINATOR, carried per tract rather than reconstructed
    # downstream from the unmatched CSV. A reconstructed tract's median is
    # estimated from its successors' summed B19001 brackets, not read from ACS,
    # and an analysis that ignores the difference measures the estimator as well
    # as the denominator — so the flag travels with the data (09e restricts to
    # income_vintage_rescued == False to isolate the denominator). The two
    # string columns say WHAT the row is without a downstream stage having to
    # infer it from a bool.
    df["income_vintage_rescued"] = False
    df["vintage_topology"] = "direct_match"
    df["income_rescue_method"] = INCOME_RESCUE_METHOD_NONE

    # Append the reconstructed vintage tracts — they already carry their ACS
    # columns from rescue_vintage_tracts(), so they slot in alongside the
    # directly matched rows.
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
    """Enforce the canonical column order of the matched tract parquet. Columns
    not listed (provenance, counting unit, MOE) keep their order at the end."""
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
    """Every file this stage writes under *proc_dir* and finds there: per income
    basis the matched tract file of each year, the unmatched-tract table and the
    per-year sample counts. D4.8 (D4.6-1): the manifest listed the tract files
    only (a glob), so the two tables 09, 09b and 13 read had no record."""
    paths = [os.path.join(proc_dir, MATCHED_TRACT_FILENAME_TMPL.format(basis=b, year=y))
             for b in INCOME_DEFINITIONS for y in YEARS]
    paths += [os.path.join(proc_dir, t.format(basis=b)) for b in INCOME_DEFINITIONS
              for t in (FIAR_UNMATCHED_FILENAME_TMPL, FIAR_SAMPLE_COUNTS_FILENAME_TMPL)]
    return sorted(p for p in paths if os.path.exists(p))


def main(allow_dirty: bool = False, force: bool = False) -> None:
    """
    Entry point: run Steps A–D for all years and write one output set per income
    basis — matched_tract_{BASIS}_{YEAR}.parquet plus the unmatched-tract
    classification and the per-year sample counts.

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
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    _started = time.time()
    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _git = core_io.require_clean_working_tree(_base, allow_dirty, "07_acs_nfip_match.py")
    _inputs = stage_inputs(_base)
    _declared = core_io.validate_inputs(_inputs, _base)
    _stale = core_io.assert_inputs_not_stale(_inputs, _base, force, "07_acs_nfip_match.py")
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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
    # THEIR OWN. The filter itself (own-pass OR retained via another year)
    # is applied per year below, with the retention printed on its own
    # labelled line — see compute_per_year_passing_tracts().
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
        # Step C: keep a tract if it passes the threshold THIS year, OR if it
        # passes in ANY OTHER analysis year (CROSS-YEAR RETENTION — kept
        # despite failing on its own, printed separately so it never hides
        # inside Filter C's removed/remaining count).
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
        # Step D: ACS match, ONCE PER INCOME BASIS. Steps A-C are
        # income-independent, so every basis starts from the same Step C frame
        # and the same Step C attrition entry (both copied per basis, so neither
        # the reports nor the tract keys accumulate across bases). match_acs
        # copies df_tract on entry, which is what makes the result independent
        # of the order INCOME_DEFINITIONS happens to be written in.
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

            # Provenance: which ACS variable this file's median_hh_income IS.
            # Travels into fiar_tract_{basis}_{year}.parquet the same way
            # counting_unit does, so no consumer has to infer it from the name.
            df_matched = df_matched.copy()
            df_matched["income_basis"] = f"{basis} ({spec['acs_variable']})"

            # Whether a LEVEL statistic is defined for this year. False when the
            # year has no ACS vintage of its own and its denominator is a reused
            # one (2025). It travels IN THE FILE, beside income_basis, for the
            # same reason: a consumer must not have to infer from the filename
            # that the income in this row is not from this year.
            df_matched["fiar_level_valid"] = _acs.acs_level_is_valid(year)

            # Print attrition report covering Steps C and D together
            core_io.print_attrition_report(basis_log, n_start, len(df_matched),
                                           removed_pct_decimals=2, signed_removed=True)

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

            # Save the matched tract file: the shared upstream artefact that
            # 09_SQ1_national.py reads to compute the FIAR ratios.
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
    # Save the Step D classification and the per-year raw-vs-final sample
    # counts, one file per income basis. The classification carries its own
    # provenance: the topology that decided a vintage tract's outcome and, where
    # the outcome was VINTAGE_UNRESCUED, which of the three unrescued conditions
    # applied — so an exclusion never has to be re-derived from the relationship
    # file. Non-vintage categories leave these fields empty.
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

    # Re-geocoding consistency diagnostic, for the PRIMARY basis only: the
    # vintage category is a property of tract geography, which is identical
    # across bases, so repeating the printout per basis would add noise rather
    # than information.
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
    # Reconciliation: does a year-over-year change in the analysis sample
    # (post Steps C+D) reflect the underlying NFIP book of business (Steps
    # A+B only), or is it introduced by the Step C/D filters? Computed fresh
    # every run.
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

    # The provenance record. The printed report above says what happened,
    # for a human; it carries no digest, no git state and no environment,
    # so it cannot tie an artefact to a commit. This is the record that can.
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
                         help="run even though the git working tree is dirty. Outputs "
                              "from such a run correspond to no commit and must not be "
                              "cited as reproducible from one.")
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
