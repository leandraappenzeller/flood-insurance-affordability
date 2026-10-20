"""15_nfip_long_run_policy_count.py - national NFIP policies in force, 2009-2025

PURPOSE   Builds the annual national NFIP policies-in-force series at
          calendar-year-end point-in-time snapshots, as DESCRIPTIVE CONTEXT for
          the thesis. It answers one question - how large was the NFIP book on
          31 December of each year - and nothing else. No hypothesis is tested
          here and no equity quantity is computed.
INPUTS    data/processed/nfip_sfh_analysis.parquet  <- 03
          data/raw/FimaNfipPoliciesV2.parquet  <- raw download
          data/reference/cpi_u_reference.csv  <- reference
          data/reference/fema_policies_in_force_<year>_<year>.csv  <- reference
          data/reference/nfip_reform_events.csv  <- reference
          output/tables/pipeline/nfip_long_run/feasibility_<year>_<year>/annual_policy_snapshot_counts_<year>_<year>.csv
              <- tracked table
            the local OpenFEMA v2 extract (pulled 2026-08-25, refreshed 2026-06-01); the OpenFEMA
            v2 API (frozen 2026-06-01) for the years the extract cannot support and the
            source-vintage bridge, every response cached under data/raw/openfema_v2_api/;
            nfip_sfh_analysis for the 2023/2024 median check - so 15 runs after 03. The feasibility
            table is reproduced in section [6], declared since D4.8 (D4.6-2)
OUTPUTS   output/figures/diagnostics/nfip_policies_in_force_<year>_<year>.png
          output/figures/diagnostics/nfip_policies_in_force_<year>_<year>_plain.png
          output/figures/diagnostics/nfip_sfh_median_premium_<year>_<year>.png
          output/figures/diagnostics/nfip_sfh_portfolio_<year>_<year>.png
          output/tables/pipeline/nfip_long_run/nfip_<year>_source_bridge.csv
          output/tables/pipeline/nfip_long_run/nfip_diagnostic_reproduction.csv
          output/tables/pipeline/nfip_long_run/nfip_jurisdiction_scope.csv
          output/tables/pipeline/nfip_long_run/nfip_long_run_policy_count_manifest.json
          output/tables/pipeline/nfip_long_run/nfip_policies_in_force_<year>_<year>.csv
          output/tables/pipeline/nfip_long_run/nfip_policies_in_force_validation_<year>_<year>.csv
          output/tables/pipeline/nfip_long_run/nfip_policycount_counting_unit_diagnostic.csv
          output/tables/pipeline/nfip_long_run/nfip_puerto_rico_diagnostic.csv
          output/tables/pipeline/nfip_long_run/nfip_reform_events.csv
          output/tables/pipeline/nfip_long_run/nfip_sfh_counting_unit_safety_check.csv
          output/tables/pipeline/nfip_long_run/nfip_sfh_median_premium_<year>_<year>.csv
          output/tables/pipeline/nfip_long_run/nfip_sfh_portfolio_<year>_<year>.csv
          output/tables/pipeline/nfip_long_run/nfip_source_completeness.csv
          output/tables/pipeline/nfip_long_run/provenance.json
            the series 2009-2025; its validation against FEMA's published series 2009-2018; why
            rows are not policies; local vs API at the same date; monthly effective-date coverage;
            50+DC vs territories; Puerto Rico 2013-2015; the reproduction; why SQ1-SQ3 are
            unaffected; the owner-SFH median premium (CL-4.11) and portfolio (CL-4.12).
            provenance.json is a copy of the manifest. Figures drawn here, not by 13
            log output/logs/nfip_long_run_policy_count.log
RUN       python src/15_nfip_long_run_policy_count.py --allow-dirty
          python src/15_nfip_long_run_policy_count.py --allow-dirty --api-all-years
          python src/15_nfip_long_run_policy_count.py --allow-dirty --no-api
          also [--force] [--offline] (cached responses only). Primary-only
          (core_io.PRIMARY_ONLY_STAGES).
CONTENTS  1 IMPORTS                       (imports)
          2 PROVENANCE                    ANALYSIS_NAME
          3 CONSTANTS                     RAW_RELPATH
          4 STAGE INPUTS                  stage_inputs
          5 THE IN-FORCE RULE             _in_force_sql
          6 THE OPENFEMA API CLIENT       OpenFemaClient
          7 THE LOCAL EXTRACT             local_series,
                                          sfh_safety_and_premium,
                                          sfh_portfolio_reference,
                                          sfh_portfolio_table
          8 SERIES ASSEMBLY               sanity_check, gate_verdicts
          9 FIGURE                        write_diagnostic_figure,
                                          write_sfh_premium_figure,
                                          write_sfh_portfolio_figure,
                                          long_run_table, draw_reform_events,
                                          write_long_run_figure
          10 MAIN                         main
CONTRACT  EVERY YEAR 2009-2025 COMES FROM THE LOCAL EXTRACT (author decision
          2026-10-05, closing F-105). 2025 is published only behind TWO
          local-vs-API checks, at 2024-12-31 (the source-vintage bridge) and at
          2025-12-31, both against VINTAGE_BRIDGE_MAX_ABS_PCT fixed before the
          comparison (GATE_YEARS); a difference beyond it at either date stops
          the run, because the two sources are then not the same object. Without
          an API answer for 2025 (--no-api, or an offline cache without it) 2025
          is NA, not a number, in the count, premium and portfolio tables alike;
          tests/test_nfip_long_run_policy_count.py locks the rule. The in-force
          rule is asked of 07_acs_nfip_match.in_force_predicate through the one
          checked wrapper (test_in_force_single_definition counts its sites).
          THE SFH SERIES - the median premium (CL-4.11) and the portfolio
          (CL-4.12) - come from the SAME per-snapshot queries as the SFH safety
          check, on nfip_universes' owner_sfh predicate restricted to 50 states
          + DC. The 2023/2024 medians must equal 03's nfip_sfh_analysis.parquet;
          the portfolio statistics, computed on 03's own rows of the extract
          (joined by the row id 03 carries through), must equal 03's file
          exactly (counts and shares to 1e-9, dollar means to 1 USD), or the
          stage stops. The portfolio reuses 10_SQ2_indicators' coverage
          expression, deductible CASE and high-deductible levels, and the one
          code -> USD table nfip_universes.DEDUCTIBLE_USD. owner_sfh keeps the
          rows 03's quality filters 1-12 drop (0.31 % in 2023, 0.07 % in 2024,
          almost all a NULL censusTract; F-130), stated in the notes and the
          footnotes. Real columns need a CPI-U annual average for every year: a
          missing year stops the run before the scan (scripts/cpi_u_fetch.py).
REGISTER  D2 (closed 2026-10-05: 2025 from the extract, F-105); D-CU; author
          decision 3 (2026-08-25, primary-only); CL-4.11; CL-4.12; F-125; F-130;
          FIG-LR; FIG-PR2 (the SFH premium figure in the long-run layout)

WHAT THIS STAGE OWNS, AND WHAT IT DELIBERATELY DOES NOT
-------------------------------------------------------
It owns the ALL-NFIP national stock: every occupancy type, every program, every
jurisdiction. It does NOT own, and must never be read as, the thesis analytical
sample: that sample is owner-occupied single-family, built by 00 -> 03 -> 07,
and it is roughly half of this. The two are reconciled in the implementation
doc; they are not interchangeable.

It is also NOT the CER. CER is a tract-level 2023->2024 change measure inside
the analytical panel. This is a national stock at annual snapshots. Same word
"policies", different population, different unit, different years.

The local extract's path is resolved HERE rather than from config.NFIP_PATH,
which points at a directory that does not exist on this machine. Repairing that
constant is 00_nfip_data_load.py's business, not this stage's, and doing it here
would change a file this analysis has no reason to touch.

WHY THE SERIES BEGINS IN 2009
------------------------------
OpenFEMA's v2 policy dataset declares its temporal coverage as "Beginning
January 1, 2009 (ongoing)", and FEMA states that because of data-retention
policy in place before 2009 it does not hold complete earlier policy records.
The local extract contains no record with an effective date before 2009-01-01.
2000-2008 is therefore not a hard year — it is an absent one, and this stage
emits no row for it rather than a zero that would read as a measurement.

THE COUNTING UNIT, AND WHY IT IS NOT THE ROW COUNT
---------------------------------------------------
The national quantity is SUM(policyCount). FEMA defines policyCount as "insured
units in an active status", and it is not 1 nationally: a Residential
Condominium Building Association Policy is one row covering up to 1,203 units.
Counting rows understates FEMA's own published series by about 20% in every
year; summing policyCount matches it to within about 2%. The row count is kept
in every output as a diagnostic column, never as the headline.

Inside the thesis SFH universe policyCount is exactly 1 in every year, so
COUNT(*) and SUM(policyCount) coincide there and the SQ1-SQ4 results are
untouched by this. That equivalence is a property of the SFH filter — which is
what removes condominium master policies — not of the NFIP book, and this stage
re-measures it rather than assuming it.

THE IN-FORCE RULE
-----------------
Asked of 07_acs_nfip_match.in_force_predicate through the checked wrapper
_in_force_sql() below, exactly as every other stage does. The rule is not
written out here in any form. The OpenFEMA API needs the same rule in OData
rather than SQL, so _api_snapshot_filter() builds it and then ASSERTS that the
canonical SQL predicate carries the same three clauses — a translation that
checks itself against the definition instead of drifting from it.

SOURCE VINTAGES, AND WHERE EACH YEAR COMES FROM
------------------------------------------------
Every year 2009-2025 comes from the local extract. It is checksummed,
archived, and will still exist after OpenFEMA v2 is withdrawn on 2026-10-15,
which the API will not.

Until 2026-10-05 2025 came from the API: the rule was set when the local
extract was right-censored at approximately 2025-09. The 2026-08-25 re-pull
covers 2025 in full (nfip_source_completeness.csv: local = API in every
effective month through 2025-12), and the author decided (2026-10-05, closing
F-105 and the D2 question) that 2025 is taken from the extract like every other
year. The API keeps its role as the independent cross-check: both sources are
computed at 2024-12-31 (the source-vintage bridge) and at 2025-12-31, and each
date is compared against a tolerance fixed BEFORE the comparison
(VINTAGE_BRIDGE_MAX_ABS_PCT). If either check fails the run stops: the two
sources are then not the same object, and the stage reports rather than picks
one. Without an API answer for 2025 the 2025 check cannot be evaluated, and
2025 is NA in every table.

--api-all-years additionally recomputes the local years from the API as an
independent single-vintage cross-check. It is best effort: the required years
(the bridge year and 2025, the two check dates) must succeed, but the endpoint sheds load under
sustained querying, and losing a cross-check year weakens the evidence without
touching the deliverable, so it is recorded rather than fatal.

Every API response is cached under data/raw/openfema_v2_api/, so a re-run
resumes rather than restarts and costs seconds; the cache is hashed into the
manifest, which is what keeps the 2025 check reproducible after the endpoint
is withdrawn.
"""

# #####################################################################
# 1  IMPORTS
# #####################################################################
from __future__ import annotations

import argparse
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import duckdb
import pandas as pd

import core_io
import core_stats
import labels as GL
import nfip_universes
from config import IN_FORCE_MODE, IN_FORCE_SNAPSHOT_MONTH_DAY

# The project's single in-force definition. Reached through the wrapper below,
# never called anywhere else in this file.
_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_longrun_match")
# 10_SQ2_indicators, for its coverage and deductible DEFINITIONS only: the SFH
# portfolio (CL-4.12) reuses its coverage expression, deductible CASE and
# high-deductible levels rather than retyping them. Import-side-effect free;
# nothing of that stage's pipeline runs here.
_IND = core_io.load_sibling("10_SQ2_indicators.py", "_longrun_indicators")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 2  PROVENANCE
# #####################################################################
ANALYSIS_NAME: str = ("national NFIP policies in force at calendar-year-end "
                      "snapshots, 2009-2025 (descriptive context)")
LOG_PATH: str = os.path.join("output", "logs", "nfip_long_run_policy_count.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "pipeline", "nfip_long_run",
                                 "nfip_long_run_policy_count_manifest.json")
OUT_DIR: str = os.path.join("output", "tables", "pipeline", "nfip_long_run")
FIG_DIR: str = os.path.join("output", "figures", "diagnostics")
# The figure with the FEMA published series overlaid, and the same figure
# with the reconstructed series only.
FIG_FILES: tuple[str, ...] = ("nfip_policies_in_force_2009_2025.png",
                              "nfip_policies_in_force_2009_2025_plain.png")
# CL-4.11: the median annual premium of owner-occupied single-family policies.
SFH_PREMIUM_TABLE: str = "nfip_sfh_median_premium_2009_2025.csv"
SFH_PREMIUM_FIG: str = "nfip_sfh_median_premium_2009_2025.png"
# CL-4.12: coverage, deductibles and contents take-up of owner-SFH policies.
SFH_PORTFOLIO_TABLE: str = "nfip_sfh_portfolio_2009_2025.csv"
SFH_PORTFOLIO_FIG: str = "nfip_sfh_portfolio_2009_2025.png"
# FIG-LR: policies in force 1978-2025, FEMA's published counts to 2008 and this
# stage's series from 2009, one line; the reform events it marks, copied beside it.
LONG_RUN_TABLE: str = "nfip_policies_in_force_1978_2025.csv"
LONG_RUN_FIG: str = "nfip_policies_in_force_1978_2025.png"
REFORM_EVENTS_COPY: str = "nfip_reform_events.csv"

# #####################################################################
# 3  CONSTANTS
# #####################################################################

# The local raw extract, relative to the repository root. Resolved here because
# config.NFIP_PATH is stale (see the header).
RAW_RELPATH: str = os.path.join("data", "raw", "FimaNfipPoliciesV2.parquet")

# --- the SFH median premium (CL-4.11) ------------------------------------------
#: 03's analysis file: the 2023/2024 reference the SFH median must reproduce.
ANALYSIS_RELPATH: str = os.path.join("data", "processed", core_io.NFIP_ANALYSIS_FILENAME)
#: The CPI-U annual averages (BLS CUUR0000SA0), the series 03, 09 and 13 deflate with.
CPI_RELPATH: str = core_io.CPI_U_REFERENCE_PATH
#: The completed feasibility diagnostic section [6] reproduces (tracked; D4.8
#: declares it, D4.6-2).
FEASIBILITY_RELPATH: str = os.path.join(
    "output", "tables", "pipeline", "nfip_long_run", "feasibility_2000_2025",
    "annual_policy_snapshot_counts_2000_2025.csv")
#: The universe: the owner-occupied single-family predicate stages 00 and 03 apply.
SFH_UNIVERSE: str = "owner_sfh"
#: Real values are stated in this year's dollars (core_stats.deflate_to).
SFH_PREMIUM_REAL_YEAR: int = 2024
#: The real-dollar median premium column of the published table.
SFH_PREMIUM_REAL_COLUMN: str = f"median_premium_real_{SFH_PREMIUM_REAL_YEAR}"
#: The years whose median must equal 03's file exactly (the years it holds).
SFH_PREMIUM_CHECK_YEARS: tuple[int, ...] = (2023, 2024)
#: Table 05 reports these for the FIAR sample only (09 joins the retained tracts).
TABLE05_POLICY_LEVEL_MEDIAN: dict[int, float] = {2023: 797.0, 2024: 907.0}
#: Risk Rating 2.0: new policies from 2021-10-01, renewals from 2022-04-01.
RR2_NEW_POLICIES: str = "2021-10-01"
RR2_RENEWALS: str = "2022-04-01"
#: CBO (2017) p. 19: the 2016 median premium of primary single-family non-condo
#: policies at 31 August 2016 - a cross-check note, not an input.
CBO_2016_MEDIAN_PREMIUM: float = 450.0
#: The snapshot year that cross-check note is attached to.
CBO_2016_MEDIAN_PREMIUM_YEAR: int = 2016
#: main(): the months the effective-date completeness check covers, and the
#: snapshot year of the counting-unit diagnostics (the primary year).
COMPLETENESS_FIRST_MONTH: str = "2024-01"
COMPLETENESS_LAST_MONTH: str = "2026-06"
COUNTING_UNIT_YEAR: int = 2024

# --- the SFH portfolio (CL-4.12) -------------------------------------------------
#: "Has contents cover", as 10_SQ2_indicators.aggregate_year writes it for
#: n_contents and the contents-deductible pool (a local string there, so restated
#: here; tests/test_nfip_sfh_portfolio.py pins the two equal).
HAS_CONTENTS_SQL: str = "totalContentsInsuranceCoverage > 0"
#: The high-deductible levels: 10_SQ2_indicators.HIGH_DEDUCTIBLE_THRESHOLDS.
PORTFOLIO_HIGH_DEDUCTIBLE_USD: tuple[int, ...] = tuple(
    int(t) for t in _IND.HIGH_DEDUCTIBLE_THRESHOLDS)
#: Equality with 03's file on 03's own rows: counts and shares to this, ...
PORTFOLIO_SHARE_TOL: float = 1e-9
#: ... dollar means to this (USD).
PORTFOLIO_USD_TOL: float = 1.0
#: F-131 (D4.1, 2026-10-06), measured in the raw extract (owner-SFH, the
#: definitions above): building deductible code 0 (500 USD) is 57.6 % of the
#: policies in force at 2009-12-31 and 0.34 % at 2010-12-31; by effective month
#: it is 67-79 % for January-September 2009 and 0.6 % from October 2009. Text
#: verified by the author against FEMA's change package
#: (https://www.fema.gov/txt/nfip/change_pkg_main.txt).
DEDUCTIBLE_2009_YEAR: int = 2009
DEDUCTIBLE_2009_NOTE: str = (
    "2009: 58 % of policies in force at year end carry the 500 USD standard "
    "deductible that the NFIP eliminated for policies effective from 1 October "
    "2009 (standard deductibles raised to 1,000 USD, pre-FIRM SFHA 2,000 USD; "
    "FEMA, NFIP Flood Insurance Manual change package, October 2009); the step "
    "to 2010 is that programme change, not a data artefact.")
#: F-47 (D4.1, 2026-10-06), measured in the raw extract: the share of records
#: whose coverage is a whole multiple of 1,000 USD is 0.78-0.91 in 2009-2021,
#: 0.98 in 2022 and 0.996-1.000 from 2023 (contents 1.000).
COVERAGE_THOUSANDS_FROM: int = 2023
COVERAGE_THOUSANDS_NOTE: str = (
    "From 2023 FEMA records coverage amounts in whole thousands of dollars "
    "(99.6-100 % of records; 78-91 % in 2009-2021), so the 2023-2025 sums end "
    "in 000 by construction.")

# The first year OpenFEMA v2 can support, and why. Not a tuning parameter: it is
# the dataset's declared temporal coverage.
FIRST_OBSERVABLE_YEAR: int = 2009
FIRST_OBSERVABLE_REASON: str = (
    "OpenFEMA v2 declares its temporal coverage as 'Beginning January 1, 2009 "
    "(ongoing)'; FEMA states it does not hold complete policy records from "
    "before 2009 because of data-retention policy then in force.")

# The requested range, carried into every output so a reader never has to infer
# which years were asked for and which could be answered.
REQUESTED_YEARS: tuple[int, ...] = tuple(range(2009, 2026))
# The broader range the feasibility work covered, documented but not computed.
NOT_OBSERVABLE_YEARS: tuple[int, ...] = tuple(range(2000, 2009))

# The index base for the presentation column.
INDEX_BASE_YEAR: int = 2009

# FEMA, "Total Policies in Force by Calendar Year", measured at calendar
# year-end. The page was retired from fema.gov during 2020; these values are
# from the Internet Archive capture of 2020-06-01, whose own "Last Updated"
# stamp is 05/08/2020. The whole table, 1978-2018, is the tracked reference
# FEMA_PIF_RELPATH (FIG-LR) - its one home. The validation reads the overlap with
# the microdata, 2009-2018; 1978-2008 is drawn in the long-run figure only, since
# no microdata exist to compare it against.
FEMA_PIF_RELPATH: str = os.path.join("data", "reference",
                                     "fema_policies_in_force_1978_2018.csv")
#: The reform events the long-run figure marks (dates, labels, citations).
REFORM_EVENTS_RELPATH: str = os.path.join("data", "reference", "nfip_reform_events.csv")
#: The validation years: FEMA's published series overlaps the microdata here.
FEMA_VALIDATION_YEARS: tuple[int, ...] = tuple(range(2009, 2019))


def fema_published_pif(base_dir: str,
                       years: tuple[int, ...] = FEMA_VALIDATION_YEARS) -> dict[int, int]:
    """FEMA's published year-end counts of *years*, read from FEMA_PIF_RELPATH.

    *base_dir* is the repository root. Returns {year: policies in force}."""
    t = pd.read_csv(os.path.join(base_dir, FEMA_PIF_RELPATH))
    t = t[t["year"].isin(years)]
    return {int(y): int(v) for y, v in zip(t["year"], t["policies_in_force"], strict=True)}


FEMA_PUBLISHED_PIF: dict[int, int] = fema_published_pif(BASE_DIR)
FEMA_PUBLISHED_SOURCE: str = (
    "FEMA, 'Total Policies in Force by Calendar Year', "
    "https://www.fema.gov/total-policies-force-calendar-year "
    "(page since retired; Internet Archive capture 2020-06-01, "
    "page 'Last Updated: 05/08/2020'). Measured at calendar year-end.")

# The 50 states plus the District of Columbia, as propertyState codes. The
# jurisdiction split is reported rather than chosen silently: FEMA's published
# series turns out to match the ALL-jurisdiction total more closely, which is
# evidence about what that series counts.
# The split string is kept on purpose (SIM905): 51 codes read as a list here.
STATES_50_DC: frozenset[str] = frozenset(
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN "  # noqa: SIM905
    "MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA "
    "WV WI WY".split())
TERRITORIES: frozenset[str] = frozenset({"PR", "VI", "GU", "AS", "MP"})

# The years the Puerto Rico break is examined over.
PR_WINDOW: tuple[int, ...] = (2012, 2013, 2014, 2015, 2016)

# --- the source-vintage gate -------------------------------------------------
# Fixed BEFORE the bridge was computed, and stated here so it cannot be chosen
# after seeing the answer. The series exists to be read for year-over-year
# movement; the smallest absolute year-over-year change it carries is 0.16
# percentage points. A vintage difference an order of magnitude below that
# cannot change the sign or the magnitude of any reading taken from the series,
# so it is not a version break. Anything larger is, and stops the run.
VINTAGE_BRIDGE_YEAR: int = 2024
#: The last requested year: taken from the extract, published only behind its own
#: local-vs-API check at its snapshot date (author decision 2026-10-05, F-105).
LAST_YEAR: int = REQUESTED_YEARS[-1]
#: The two dates both sources are compared at, each against the same tolerance.
GATE_YEARS: tuple[int, ...] = (VINTAGE_BRIDGE_YEAR, LAST_YEAR)
VINTAGE_BRIDGE_MAX_ABS_PCT: float = 0.10
VINTAGE_BRIDGE_RATIONALE: str = (
    "Gate fixed before the bridge was computed. The series is read for "
    "year-over-year movement and its smallest |YoY| is 0.16 pp; a vintage "
    "difference below 0.10% cannot alter the sign or magnitude of any such "
    "reading, so it is a revision rather than a version break.")

# --- OpenFEMA API ------------------------------------------------------------
API_BASE: str = "https://www.fema.gov/api/open/v2/FimaNfipPolicies"
API_DATASET: str = "FimaNfipPolicies"
API_VERSION: int = 2
API_UA: str = "Mozilla/5.0 (research; ETH Zurich masters thesis, NFIP descriptive series)"
API_PAGE: int = 10000
API_TIMEOUT: int = 420
# The endpoint sheds load with HTTP 503 under sustained querying, so the client
# both throttles and retries. These are not arbitrary: at API_TRIES = 6 and a
# 60 s backoff ceiling a single year's run was shed mid-pass, and the throttle
# is what stops the burst that provokes it in the first place.
API_TRIES: int = 9
API_MAX_BACKOFF: float = 120.0
API_MIN_INTERVAL_S: float = 0.35
API_CACHE_RELPATH: str = os.path.join("data", "raw", "openfema_v2_api",
                                      "nfip_snapshot_partitions.json")
# Months of effective-date history each snapshot is partitioned over. NFIP terms
# are annual, but the Flood Insurance Application also offers a 3-year term, so a
# policy effective up to three years before a snapshot can still be in force at
# it. 48 months covers that with a year to spare, and the partition sum is
# checked against an independent total so the coverage is proved, not assumed.
API_LOOKBACK_MONTHS: int = 48
# Wall-clock budget for the OPTIONAL cross-check years (--api-all-years). The
# required years are outside it: they are the deliverable and must succeed or
# stop the run.
API_OPTIONAL_BUDGET_S: float = 900.0


# #####################################################################
# 4  STAGE INPUTS
# #####################################################################

def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """Every repository file this stage reads: the local OpenFEMA extract, 03's
    analysis file, the CPI-U reference, the feasibility table and, since FIG-LR,
    FEMA's published counts and the reform events.

    The extract's depends_on is empty: it is a downloaded OpenFEMA release, derived
    from nothing inside this repository, so no upstream artefact can supersede
    it. The API is not a StageInput because it is not a file; its identity is
    recorded in the manifest instead, together with the digest of the cache the
    responses were written to.
    """
    raw = os.path.join(base_dir, RAW_RELPATH)
    return [
        core_io.StageInput(
            path=raw,
            produced_by="(downloaded from OpenFEMA - FimaNfipPoliciesV2)"),
        # CL-4.11: the reference for the 2023/2024 SFH median, and the deflator.
        core_io.StageInput(
            path=os.path.join(base_dir, ANALYSIS_RELPATH),
            produced_by="03_nfip_filters_applied.py", depends_on=(raw,)),
        core_io.StageInput(
            path=os.path.join(base_dir, CPI_RELPATH),
            produced_by="(tracked; BLS CPI-U annual averages, scripts/cpi_u_fetch.py)"),
        # D4.8 (D4.6-2): section [6] reproduces this table; read, now declared.
        core_io.StageInput(
            path=os.path.join(base_dir, FEASIBILITY_RELPATH),
            produced_by="(tracked; the completed 2000-2025 feasibility diagnostic)"),
        # FIG-LR: the validation counts 2009-2018 and the long-run figure.
        core_io.StageInput(
            path=os.path.join(base_dir, FEMA_PIF_RELPATH),
            produced_by="(tracked; FEMA's published counts 1978-2018, archived page)"),
        core_io.StageInput(
            path=os.path.join(base_dir, REFORM_EVENTS_RELPATH),
            produced_by="(tracked; the reform events of the chapter 2 figure)"),
    ]


# #####################################################################
# 5  THE IN-FORCE RULE  (one wrapper, checked, used at every site)
# #####################################################################

#: 07's checked in-force wrapper (D4.4: the one copy). The name stays, so the
#: call sites below and the callers outside this file keep reading it.
_in_force_sql = _MATCH.in_force_sql_checked


def _require_snapshot_mode() -> None:
    """This stage is a point-in-time series and has no meaning under the window.

    Refusing is the whole point: under "window" the same code would emit a
    number about policy TERMS and call it a stock.
    """
    if IN_FORCE_MODE != "snapshot":
        raise RuntimeError(
            f"15_nfip_long_run_policy_count requires config.IN_FORCE_MODE == "
            f"'snapshot'; it is {IN_FORCE_MODE!r}. This stage reports a "
            f"point-in-time stock, which the annual window does not define.")


def _api_snapshot_filter(year: int) -> str:
    """The canonical in-force rule for *year*, expressed as an OData filter.

    The OpenFEMA API speaks OData, not SQL, so the rule has to be written in a
    second syntax. To stop the two from drifting, the canonical SQL predicate is
    fetched from the checked wrapper and its clauses are asserted here: same
    snapshot date, same three conditions, same cancellation handling. If 07 or
    config changes in a way this translation does not follow, the assertion
    fails instead of the API quietly answering a different question.
    """
    _require_snapshot_mode()
    d = _MATCH.in_force_snapshot_date(year)
    sql = " ".join(_in_force_sql(year).split())          # normalise whitespace

    clauses = [f"policyEffectiveDate <= DATE '{d}'",
               f"policyTerminationDate > DATE '{d}'"]
    odata = (f"policyEffectiveDate le '{d}T00:00:00.000Z'"
             f" and policyTerminationDate gt '{d}T00:00:00.000Z'")

    cancels = "cancellationDateOfFloodPolicy" in sql
    if cancels:
        clauses.append(f"OR cancellationDateOfFloodPolicy > DATE '{d}'")
        odata += (f" and (cancellationDateOfFloodPolicy eq null"
                  f" or cancellationDateOfFloodPolicy gt '{d}T00:00:00.000Z')")

    missing = [c for c in clauses if c not in sql]
    if missing:
        raise RuntimeError(
            "the OData translation of the in-force rule no longer matches the "
            "canonical SQL predicate. Missing clause(s):\n"
            + "\n".join(f"    {c}" for c in missing)
            + f"\n  canonical SQL: {sql}\n  OData built:   {odata}\n"
              "  Update _api_snapshot_filter to follow 07, or stop using the API.")
    return odata


def _eff_window_odata(start: str, end: str) -> str:
    """OData clause restricting policyEffectiveDate to [start, end)."""
    return (f" and policyEffectiveDate ge '{start}T00:00:00.000Z'"
            f" and policyEffectiveDate lt '{end}T00:00:00.000Z'")


def month_windows(year: int, months_back: int) -> list[tuple[str, str]]:
    """Half-open [start, end) month windows ending with *year*-12.

    *year* is the last year, *months_back* the number of months. Returns the
    (start, end) ISO dates, ascending."""
    out: list[tuple[str, str]] = []
    y, m = year, 12
    for _ in range(months_back):
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        out.append((f"{y}-{m:02d}-01", f"{ny}-{nm:02d}-01"))
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return sorted(out)


# #####################################################################
# 6  THE OPENFEMA API CLIENT
# #####################################################################

class OpenFemaClient:
    """A retrying, caching reader for the OpenFEMA v2 policy endpoint.

    Every result is cached to disk by query, for three reasons: the API is slow
    and rate-limited, a re-run must not depend on the service being up, and
    OpenFEMA v2 is withdrawn on 2026-10-15 — after which the cache is the only
    way this series can be reproduced at all. The cache is hashed into the run
    manifest so it is an auditable artefact rather than a convenience.
    """

    def __init__(self, cache_path: str, offline: bool = False) -> None:
        self.cache_path = cache_path
        self.offline = offline
        self.requests = 0
        self.cache_hits = 0
        self.cache: dict[str, object] = {}
        self._last_call = 0.0
        if os.path.exists(cache_path):
            with open(cache_path, encoding="utf-8") as fh:
                self.cache = json.load(fh)

    # --- plumbing ---------------------------------------------------------
    def _get(self, params: dict[str, str]) -> dict:
        url = API_BASE + "?" + urllib.parse.urlencode(params)
        delay, last = 4.0, "no attempt made"
        for attempt in range(API_TRIES):
            gap = API_MIN_INTERVAL_S - (time.time() - self._last_call)
            if gap > 0:
                time.sleep(gap)
            try:
                req = urllib.request.Request(url, headers={"User-Agent": API_UA})
                with urllib.request.urlopen(req, timeout=API_TIMEOUT) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                self.requests += 1
                self._last_call = time.time()
                return body
            # D4.4: network, HTTP, timeout and decode failures retry; a bug raises.
            except (OSError, ValueError, http.client.HTTPException) as exc:
                self._last_call = time.time()
                code = getattr(exc, "code", None)
                last = f"{type(exc).__name__}{f' {code}' if code else ''}"
                if attempt < API_TRIES - 1:
                    time.sleep(delay)
                    delay = min(delay * 2, API_MAX_BACKOFF)
        raise RuntimeError(
            f"OpenFEMA API failed after {API_TRIES} attempts ({last}).\n    {url}\n"
            f"  The endpoint sheds load under sustained querying. Everything "
            f"already fetched is in the cache, so re-running resumes rather than "
            f"restarts; --no-api produces the local-extract years only.")

    def _cached(self, key: str, fn):
        if key in self.cache:
            self.cache_hits += 1
            return self.cache[key]
        if self.offline:
            raise RuntimeError(
                f"--offline was requested but the API cache has no entry for:\n"
                f"    {key}\n  Run once without --offline to populate the cache.")
        value = fn()
        self.cache[key] = value
        return value

    def save(self) -> None:
        """Write the response cache to its JSON file (sorted keys, LF), creating the
        directory. No argument; returns nothing."""
        os.makedirs(os.path.dirname(self.cache_path), exist_ok=True)
        with open(self.cache_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(self.cache, fh, indent=1, sort_keys=True)

    # --- queries ----------------------------------------------------------
    def count(self, filt: str) -> int:
        """Number of records matching *filt*. One cheap request.

        Cached; under --offline a miss raises RuntimeError. Returns the count."""
        def _run() -> int:
            body = self._get({"$inlinecount": "allpages", "$top": "1",
                              "$select": "id", "$filter": filt})
            return int(body["metadata"]["count"])
        return int(self._cached("count|" + filt, _run))

    def sum_extra_units(self, filt: str, expected_rows: int) -> int:
        """sum(policyCount - 1) over records matching *filt*, which must already
        restrict to policyCount > 1.

        Paged, and the page walk is checked against the count the API reported
        for the same filter: a short read would silently undercount the stock,
        and that is exactly the failure this whole stage exists to avoid.
        """
        def _run() -> int:
            values: list[int] = []
            skip = 0
            while True:
                params = {"$top": str(API_PAGE), "$select": "policyCount",
                          "$orderby": "id", "$filter": filt}
                if skip:
                    params["$skip"] = str(skip)
                recs = self._get(params).get(API_DATASET, [])
                values.extend(int(r["policyCount"]) for r in recs)
                if len(recs) < API_PAGE:
                    break
                skip += API_PAGE
            if len(values) != expected_rows:
                raise RuntimeError(
                    f"paged {len(values)} rows but the API counted {expected_rows} "
                    f"for the same filter. Refusing to sum an incomplete page walk.\n"
                    f"    {filt}")
            return sum(v - 1 for v in values)
        return int(self._cached(f"extra|{expected_rows}|" + filt, _run))

    def snapshot(self, year: int) -> dict[str, object]:
        """One year's national stock, with its coverage proof.

        SUM(policyCount) = COUNT(*) + sum(policyCount - 1 | policyCount > 1).
        The API will not scan `policyCount gt 1` across the whole table, but it
        will inside an effective-date window, so the snapshot is partitioned by
        month and the parts are added up. The partition sum is then checked
        against an independently obtained total for the same snapshot: if the
        two agree, the windows demonstrably covered every active record.

        *year* is the snapshot year. Raises RuntimeError when the partition leaves
        records uncovered. Returns {year, snapshot_date, active_rows,
        policies_in_force, rows_policycount_gt1, extra_units_from_policycount,
        partition_residual_rows}.
        """
        base = _api_snapshot_filter(year)
        total_rows = self.count(base)

        rows_in_parts = 0
        extra_units = 0
        n_pc_gt1 = 0
        for start, end in month_windows(year, API_LOOKBACK_MONTHS):
            win = base + _eff_window_odata(start, end)
            n = self.count(win)
            if n == 0:
                continue
            rows_in_parts += n
            gt1 = self.count(win + " and policyCount gt 1")
            if gt1:
                n_pc_gt1 += gt1
                extra_units += self.sum_extra_units(win + " and policyCount gt 1", gt1)

        uncovered = total_rows - rows_in_parts
        if uncovered != 0:
            raise RuntimeError(
                f"{year}-12-31: the {API_LOOKBACK_MONTHS}-month effective-date "
                f"partition covered {rows_in_parts:,} of {total_rows:,} active "
                f"records, leaving {uncovered:,} unaccounted for. Widen "
                f"API_LOOKBACK_MONTHS; do not publish a partial sum.")
        return {
            "year": year,
            "snapshot_date": _MATCH.in_force_snapshot_date(year),
            "active_rows": total_rows,
            "policies_in_force": total_rows + extra_units,
            "rows_policycount_gt1": n_pc_gt1,
            "extra_units_from_policycount": extra_units,
            "partition_residual_rows": uncovered,
        }


# #####################################################################
# 7  THE LOCAL EXTRACT  (one pass over the parquet, all years at once)
# #####################################################################

def local_series(con: duckdb.DuckDBPyConnection, raw_sql_path: str,
                 years: tuple[int, ...] | list[int]) -> pd.DataFrame:
    """Per-jurisdiction active rows and policyCount for every year, in ONE scan.

    The parquet is 4.7 GB. Seventeen separate scans would read it seventeen
    times for no gain: the snapshot conditions are independent column
    comparisons, so they can all be evaluated as FILTER clauses in a single
    grouped aggregate. Only the four columns the rule and the unit need are
    projected.

    *con* is an open DuckDB connection, *raw_sql_path* the extract's path in
    SQL form, *years* the snapshot years. Returns one row per (propertyState,
    year) with any active row: active_rows, policies_in_force, year.
    """
    _require_snapshot_mode()
    parts = []
    for y in years:
        pred = _in_force_sql(y)
        parts.append(
            f"COUNT(*) FILTER (WHERE {pred}) AS rows_{y}, "
            f"SUM(policyCount) FILTER (WHERE {pred}) AS pc_{y}")
    sql = ("SELECT COALESCE(propertyState, '(null)') AS propertyState, "
           + ", ".join(parts)
           + f" FROM read_parquet('{raw_sql_path}') GROUP BY 1")
    wide = con.execute(sql).df()

    frames = []
    for y in years:
        f = wide[["propertyState", f"rows_{y}", f"pc_{y}"]].copy()
        f.columns = ["propertyState", "active_rows", "policies_in_force"]
        f["year"] = y
        frames.append(f[f.active_rows > 0])
    out = pd.concat(frames, ignore_index=True)
    out["policies_in_force"] = out["policies_in_force"].fillna(0).astype("int64")
    out["active_rows"] = out["active_rows"].astype("int64")
    return out


def national_from_jurisdictions(juris: pd.DataFrame) -> pd.DataFrame:
    """Collapse the per-jurisdiction frame to national totals and scope splits.

    *juris* is local_series' frame. Returns one row per year: totals, the 50
    states + DC and territory splits, and the jurisdictions present or
    missing."""
    def _scope(df: pd.DataFrame, keep) -> pd.Series:
        sub = df[df.propertyState.isin(keep)]
        return pd.Series({"active_rows": int(sub.active_rows.sum()),
                          "policies_in_force": int(sub.policies_in_force.sum())})

    rows = []
    for y, g in juris.groupby("year"):
        all_j = _scope(g, set(g.propertyState))
        dc50 = _scope(g, STATES_50_DC)
        terr = _scope(g, TERRITORIES)
        rows.append({
            "year": int(y),
            "active_rows": all_j.active_rows,
            "policies_in_force": all_j.policies_in_force,
            "policies_in_force_50_states_dc": dc50.policies_in_force,
            "active_rows_50_states_dc": dc50.active_rows,
            "policies_in_force_territories": terr.policies_in_force,
            "active_rows_territories": terr.active_rows,
            "n_states_50_dc_present": int(
                g[g.propertyState.isin(STATES_50_DC)].propertyState.nunique()),
            "states_50_dc_missing": "|".join(
                sorted(STATES_50_DC - set(g.propertyState))),
            "territories_present": "|".join(
                sorted(TERRITORIES & set(g.propertyState))),
            "other_state_codes_present": "|".join(
                sorted(set(g.propertyState) - STATES_50_DC - TERRITORIES)),
        })
    return pd.DataFrame(rows).sort_values("year").reset_index(drop=True)


def counting_unit_diagnostic(con: duckdb.DuckDBPyConnection, raw_sql_path: str,
                             year: int) -> pd.DataFrame:
    """Why one row is not one insured unit: the policyCount distribution, and
    the structural reason for the large values.

    Descriptive only. Nothing here becomes a filter — the whole point of the
    series is that condominium master policies are counted as the units they
    insure, not dropped for being awkward.

    *con* is an open DuckDB connection, *raw_sql_path* the extract's path in
    SQL form, *year* the snapshot year. Returns the integrity, distribution and
    structure rows in one frame.
    """
    pred = _in_force_sql(year)
    dist = con.execute(f"""
        SELECT 'value_distribution' AS section,
               CASE WHEN policyCount = 1 THEN '1'
                    WHEN policyCount = 2 THEN '2'
                    WHEN policyCount BETWEEN 3 AND 10 THEN '3-10'
                    WHEN policyCount BETWEEN 11 AND 100 THEN '11-100'
                    ELSE '>100' END AS bucket,
               NULL::SMALLINT AS occupancyType,
               NULL::VARCHAR AS condominiumCoverageTypeCode,
               COUNT(*) AS n_rows, SUM(policyCount)::BIGINT AS sum_policyCount
        FROM read_parquet('{raw_sql_path}') WHERE {pred}
        GROUP BY 1, 2
        ORDER BY CASE bucket WHEN '1' THEN 1 WHEN '2' THEN 2 WHEN '3-10' THEN 3
                             WHEN '11-100' THEN 4 ELSE 5 END""").df()
    struct = con.execute(f"""
        SELECT 'structure_of_policycount_gt1' AS section, '>1' AS bucket,
               occupancyType, condominiumCoverageTypeCode,
               COUNT(*) AS n_rows, SUM(policyCount)::BIGINT AS sum_policyCount
        FROM read_parquet('{raw_sql_path}') WHERE {pred} AND policyCount > 1
        GROUP BY 1, 2, 3, 4 HAVING COUNT(*) >= 100
        ORDER BY sum_policyCount DESC""").df()
    integrity = con.execute(f"""
        SELECT 'integrity' AS section, 'all_active_rows' AS bucket,
               NULL::SMALLINT AS occupancyType, NULL::VARCHAR AS condominiumCoverageTypeCode,
               COUNT(*) AS n_rows, SUM(policyCount)::BIGINT AS sum_policyCount,
               MIN(policyCount) AS min_policyCount, MAX(policyCount) AS max_policyCount,
               SUM(policyCount IS NULL)::BIGINT AS n_null,
               SUM(policyCount = 0)::BIGINT AS n_zero,
               SUM(policyCount < 0)::BIGINT AS n_negative,
               SUM(policyCount <> FLOOR(policyCount))::BIGINT AS n_non_integer,
               SUM(policyCount = 1)::BIGINT AS n_eq_1,
               SUM(policyCount > 1)::BIGINT AS n_gt_1
        FROM read_parquet('{raw_sql_path}') WHERE {pred}""").df()
    out = pd.concat([integrity, dist, struct], ignore_index=True)
    out.insert(0, "snapshot_date", _MATCH.in_force_snapshot_date(year))
    return out


def sfh_where_sql() -> str:
    """owner_sfh (nfip_universes: stage 00's occupancy selector and stage 03's
    filters 13-26) restricted to the 50 states + DC, as one SQL boolean."""
    states = ", ".join(f"'{s}'" for s in sorted(STATES_50_DC))
    return (f"({nfip_universes.occupancy_predicate(SFH_UNIVERSE)})\n"
            f"      AND {nfip_universes.explore_filter_sql(SFH_UNIVERSE, alias='')}\n"
            f"      AND propertyState IN ({states})")


def sfh_safety_check(con: duckdb.DuckDBPyConnection, raw_sql_path: str,
                     years: tuple[int, ...] | list[int]) -> pd.DataFrame:
    """policyCount inside the thesis SFH universe, per year.

    This is a code-safety check on the EXISTING analyses, not a historical
    series: it shows that within occupancyType in (1, 11) the row count and the
    insured-unit count coincide, so the national counting-unit finding does not
    reach back into SQ1-SQ4. No trend is computed from it and none should be.

    *con*, *raw_sql_path* and *years* as for local_series. Returns one row per
    year.
    """
    return _sfh_snapshot_queries(con, raw_sql_path, years, sfh_where=None)[0]


def sfh_safety_and_premium(con: duckdb.DuckDBPyConnection, raw_sql_path: str,
                           years: tuple[int, ...] | list[int]
                           ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """sfh_safety_check, plus the SFH median premium from the SAME per-snapshot
    queries (CL-4.11).

    owner_sfh AND 50 states + DC is a subset of the occupancyType IN (1, 11)
    rows those queries already select, so FILTER clauses add the owner-SFH
    count, median(policyCost) and the count with a NULL buildingDescriptionCode
    (filter 23 keeps those rows) without another pass over the extract. A
    national median in the per-state scan (local_series) would cost minutes:
    it is per state there. The safety table keeps its columns; the premium
    frame also carries each year's in-force predicate, so the consistency check
    asks 03's file under the identical condition. The SFH portfolio (CL-4.12)
    rides in the same queries: its sums and counts are FILTER clauses too.

    *con*, *raw_sql_path* and *years* as for local_series. Returns (the safety
    table, the premium and portfolio frame).
    """
    return _sfh_snapshot_queries(con, raw_sql_path, years, sfh_where=sfh_where_sql())


def _portfolio_aggregates(where: str) -> str:
    """The portfolio's sums and counts over the rows *where* selects, as SQL.

    Every definition is 10_SQ2_indicators': coverage = its _coverage_expr at its
    COVERAGE_SCOPE and CONTENTS_CAP (building + contents); deductible dollars =
    its _deductible_case_sql, i.e. nfip_universes.DEDUCTIBLE_USD with a NULL for
    an unmapped code; the building mean over non-null building codes, the
    contents mean over policies with contents cover and a non-null contents
    code, the combined deductible (building + contents where covered) over
    non-null building codes, the high-deductible shares over non-null building
    codes at HIGH_DEDUCTIBLE_THRESHOLDS."""
    cov = _IND._coverage_expr(_IND.COVERAGE_SCOPE, _IND.CONTENTS_CAP)
    b = _IND._deductible_case_sql("buildingDeductibleCode")
    c = _IND._deductible_case_sql("contentsDeductibleCode")
    hc = HAS_CONTENTS_SQL
    parts = [
        f"SUM({cov}) FILTER (WHERE {where}) AS pf_cov_sum",
        f"COUNT(*) FILTER (WHERE ({where}) AND {hc}) AS pf_n_contents",
        f"COUNT(*) FILTER (WHERE ({where}) AND ({b}) IS NOT NULL) AS pf_n_ded_b",
        f"SUM({b}) FILTER (WHERE {where}) AS pf_ded_b_sum",
        f"COUNT(*) FILTER (WHERE ({where}) AND {hc} AND ({c}) IS NOT NULL) AS pf_n_ded_c",
        f"SUM({c}) FILTER (WHERE ({where}) AND {hc}) AS pf_ded_c_sum",
        f"SUM({b} + CASE WHEN {hc} THEN COALESCE({c}, 0) ELSE 0 END) "
        f"FILTER (WHERE {where}) AS pf_ded_k_sum",
    ] + [f"COUNT(*) FILTER (WHERE ({where}) AND ({b}) >= {t}) AS pf_n_b_ge_{t}"
         for t in PORTFOLIO_HIGH_DEDUCTIBLE_USD]
    return ",\n                   ".join(parts)


def _portfolio_stats(n: int, r) -> dict[str, float]:
    """Counts and the per-policy statistics from one row of _portfolio_aggregates
    (*n* = the policy count of the same rows). A zero denominator gives NaN."""
    def ratio(a, b):
        return float(a) / float(b) if b else float("nan")
    out = {
        "n_policies_sfh": int(n),
        "n_contents": int(r["pf_n_contents"]),
        "n_building_deductible": int(r["pf_n_ded_b"]),
        "n_contents_deductible": int(r["pf_n_ded_c"]),
        "coverage_total_nominal": float(r["pf_cov_sum"] or 0),
        "coverage_per_policy_nominal": ratio(r["pf_cov_sum"] or 0, n),
        "building_deductible_per_policy_nominal": ratio(r["pf_ded_b_sum"] or 0,
                                                        r["pf_n_ded_b"]),
        "contents_deductible_per_contents_policy_nominal": ratio(r["pf_ded_c_sum"] or 0,
                                                                 r["pf_n_ded_c"]),
        "combined_deductible_per_policy_nominal": ratio(r["pf_ded_k_sum"] or 0,
                                                        r["pf_n_ded_b"]),
        "share_with_contents_cover": ratio(r["pf_n_contents"], n),
    }
    for t in PORTFOLIO_HIGH_DEDUCTIBLE_USD:
        out[f"n_building_deductible_ge_{t}"] = int(r[f"pf_n_b_ge_{t}"])
        out[f"share_building_deductible_ge_{t}"] = ratio(r[f"pf_n_b_ge_{t}"],
                                                         r["pf_n_ded_b"])
    return out


def _sfh_snapshot_queries(con: duckdb.DuckDBPyConnection, raw_sql_path: str,
                          years: tuple[int, ...] | list[int], sfh_where: str | None
                          ) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    rows, prem = [], []
    safety = ["sfh_active_rows", "sfh_sum_policyCount", "min_policyCount",
              "max_policyCount", "n_rows_policycount_ne_1"]
    for y in years:
        pred = _in_force_sql(y)
        extra = ("" if sfh_where is None else
                 f""",
                   COUNT(*) FILTER (WHERE {sfh_where}) AS sfh_n,
                   median(policyCost) FILTER (WHERE {sfh_where}) AS sfh_med,
                   COUNT(*) FILTER (WHERE ({sfh_where})
                                    AND buildingDescriptionCode IS NULL)
                       AS sfh_bdc_null,
                   {_portfolio_aggregates(sfh_where)}""")
        r = con.execute(f"""
            SELECT COUNT(*) AS sfh_active_rows,
                   SUM(policyCount)::BIGINT AS sfh_sum_policyCount,
                   MIN(policyCount) AS min_policyCount,
                   MAX(policyCount) AS max_policyCount,
                   SUM(policyCount <> 1)::BIGINT AS n_rows_policycount_ne_1{extra}
            FROM read_parquet('{raw_sql_path}')
            WHERE {pred} AND occupancyType IN (1, 11)""").df().iloc[0]
        rows.append({"year": y,
                     "snapshot_date": _MATCH.in_force_snapshot_date(y),
                     **{k: int(r[k]) for k in safety}})
        if sfh_where is not None:
            prem.append({
                "year": y,
                "n_policies_sfh": int(r["sfh_n"]),
                "median_premium_nominal": (float(r["sfh_med"]) if pd.notna(r["sfh_med"])
                                           else float("nan")),
                "n_building_description_null": int(r["sfh_bdc_null"]),
                "predicate": pred,
                **{k: v for k, v in _portfolio_stats(int(r["sfh_n"]), r).items()
                   if k != "n_policies_sfh"},
            })
    out = pd.DataFrame(rows)
    out["count_equals_sum"] = out.sfh_active_rows == out.sfh_sum_policyCount
    return out, (pd.DataFrame(prem) if sfh_where is not None else None)


def sfh_analysis_medians(con: duckdb.DuckDBPyConnection, analysis_sql_path: str,
                         sfh: pd.DataFrame,
                         years: tuple[int, ...] = SFH_PREMIUM_CHECK_YEARS
                         ) -> dict[int, float]:
    """median(policyCost) of 03's nfip_sfh_analysis.parquet at each check year,
    under the in-force predicate the scan used (read from *sfh*, never rebuilt)
    and the same 50 states + DC restriction. A query over 03's 2.5M-row file,
    not a second pass over the extract.

    *con* is an open DuckDB connection, *analysis_sql_path* 03's file in SQL
    form, *sfh* the premium frame (its predicate column), *years* the check
    years. Returns {year: median}."""
    states = ", ".join(f"'{s}'" for s in sorted(STATES_50_DC))
    pred = sfh.set_index("year")["predicate"]
    return {y: float(con.execute(
        f"SELECT median(policyCost) FROM read_parquet('{analysis_sql_path}') "
        f"WHERE ({pred[y]}) AND propertyState IN ({states})").fetchone()[0])
        for y in years}


def assert_sfh_matches_analysis(sfh: pd.DataFrame, reference: dict[int, float]) -> None:
    """The 2023/2024 SFH medians must EQUAL 03's file's. Same universe, same
    snapshot rule, same in-force predicate: a difference is a universe or
    predicate mismatch, and the run stops rather than publishing it."""
    got = sfh.set_index("year")["median_premium_nominal"]
    bad = {y: (float(got[y]), v) for y, v in reference.items() if float(got[y]) != v}
    if bad:
        raise RuntimeError(
            "SFH median premium differs from 03's nfip_sfh_analysis.parquet "
            + "; ".join(f"{y}: extract {a} vs 03 {b}"
                        for y, (a, b) in sorted(bad.items()))
            + ". Same universe, snapshot and predicate should give the same median:"
            " check nfip_universes' owner_sfh, 03's quality filters 1-12 and the"
            " in-force predicate before publishing this series.")


def sfh_portfolio_reference(con: duckdb.DuckDBPyConnection, raw_sql_path: str,
                            analysis_sql_path: str, sfh: pd.DataFrame,
                            years: tuple[int, ...] = SFH_PREMIUM_CHECK_YEARS
                            ) -> dict[int, dict[str, dict]]:
    """At each check year, the portfolio statistics of THE SAME ROWS twice: the
    extract's owner_sfh rows that 03's nfip_sfh_analysis.parquet holds (joined
    by `id`, the row identifier 03 carries through from the extract), and 03's
    file itself, under the in-force predicate the scan used (read from *sfh*)
    and the 50 states + DC restriction. Same rows, same formulas: the two must
    be equal (assert_portfolio_matches_analysis). Also the universe gap: the
    owner_sfh rows 03 does not hold, and how many of them have no censusTract
    (03's filter 3).

    *con* is an open DuckDB connection, *raw_sql_path* and
    *analysis_sql_path* the extract and 03's file in SQL form, *sfh* the premium
    frame and *years* the check years. Returns {year: {extract_on_03_rows,
    analysis_file, gap}}."""
    states = ", ".join(f"'{s}'" for s in sorted(STATES_50_DC))
    pred = sfh.set_index("year")["predicate"]
    ids = f"(SELECT id FROM read_parquet('{analysis_sql_path}'))"
    sel = f"COUNT(*) AS sfh_n, {_portfolio_aggregates('TRUE')}"
    out: dict[int, dict[str, dict]] = {}
    for y in years:
        raw_where = f"({pred[y]}) AND {sfh_where_sql()}"
        on_03 = con.execute(f"SELECT {sel} FROM read_parquet('{raw_sql_path}') "
                            f"WHERE {raw_where} AND id IN {ids}").df().iloc[0]
        ref = con.execute(f"SELECT {sel} FROM read_parquet('{analysis_sql_path}') "
                          f"WHERE ({pred[y]}) AND propertyState IN ({states})").df().iloc[0]
        gap = con.execute(
            f"SELECT COUNT(*), COUNT(*) FILTER (WHERE censusTract IS NULL) "
            f"FROM read_parquet('{raw_sql_path}') "
            f"WHERE {raw_where} AND id NOT IN {ids}").fetchone()
        n_03 = int(ref["sfh_n"])
        out[y] = {"extract_on_03_rows": _portfolio_stats(int(on_03["sfh_n"]), on_03),
                  "analysis_file": _portfolio_stats(n_03, ref),
                  "gap": {"n_rows": int(gap[0]), "n_census_tract_null": int(gap[1]),
                          "pct": (100 * int(gap[0]) / n_03 if n_03 else float("nan"))}}
    return out


def assert_portfolio_matches_analysis(reference: dict[int, dict[str, dict]]) -> None:
    """On 03's own rows every portfolio statistic must EQUAL 03's file: counts
    exactly, shares to PORTFOLIO_SHARE_TOL, dollar means to PORTFOLIO_USD_TOL.
    A difference is a definition mismatch, and the run stops."""
    bad = []
    for y, sides in sorted(reference.items()):
        a, b = sides["extract_on_03_rows"], sides["analysis_file"]
        for k in b:
            tol = (0 if k.startswith("n_") else PORTFOLIO_SHARE_TOL
                   if k.startswith("share_") else PORTFOLIO_USD_TOL)
            if k == "coverage_total_nominal":
                tol = 0
            if not abs(a[k] - b[k]) <= tol:
                bad.append(f"{y} {k}: extract {a[k]} vs 03 {b[k]}")
    if bad:
        raise RuntimeError(
            "SFH portfolio differs from 03's nfip_sfh_analysis.parquet on 03's own "
            "rows: " + "; ".join(bad) + ". Same rows and the same definitions must "
            "give the same statistics: check the coverage and deductible definitions "
            "against 10_SQ2_indicators before publishing this series.")


def load_sfh_cpi(base_dir: str, years: list[int]) -> dict[int, float]:
    """The CPI-U annual averages the real column needs, or a stop with the fix.

    No silent nominal-only series: every year of the table needs its BLS annual
    average in data/reference/cpi_u_reference.csv before the scan starts.

    *base_dir* is the repository root, *years* the table's years. Returns
    {year: CPI-U annual average}."""
    need = sorted(set(years) | {SFH_PREMIUM_REAL_YEAR})
    try:
        return core_io.load_cpi_u(base_dir, required_years=need)
    except ValueError as exc:
        raise SystemExit(
            f"15 needs a CPI-U annual average for every year {need[0]}-{need[-1]} "
            f"to deflate the SFH median premium, and refuses to write a nominal-only "
            f"series.\n  {exc}\n  Fetch the missing years with\n"
            f"    python scripts/cpi_u_fetch.py --year <YYYY> [--year <YYYY> ...]\n"
            f"  add each printed value to {CPI_RELPATH.replace(os.sep, '/')} with its "
            f"retrieval_date, check with\n    python scripts/cpi_u_fetch.py --verify\n"
            f"  and run 15 again.") from exc


def sfh_premium_table(sfh: pd.DataFrame, cpi: dict[int, float],
                      cbo_value: float = CBO_2016_MEDIAN_PREMIUM,
                      withheld: dict[int, str] | None = None) -> pd.DataFrame:
    """The published table: one row per snapshot, real values through
    core_stats.deflate_to, the notes a reader needs in each row. A year in
    *withheld* (2025 without its API check) is NA with the reason as its note.

    *sfh* is the premium frame, *cpi* the CPI-U averages, *cbo_value* the CBO
    2016 median premium the rows are read against."""
    withheld = withheld or {}
    rows = []
    for _, r in sfh.iterrows():
        y = int(r.year)
        if y in withheld:
            continue
        nominal = float(r.median_premium_nominal)
        share_null = (r.n_building_description_null / r.n_policies_sfh
                      if r.n_policies_sfh else float("nan"))
        notes = [f"owner_sfh, 50 states + DC; buildingDescriptionCode NULL on "
                 f"{share_null:.1%} of rows (filter 23 keeps them)"]
        if y in TABLE05_POLICY_LEVEL_MEDIAN:
            notes.append(f"table 05 reports {TABLE05_POLICY_LEVEL_MEDIAN[y]:,.0f}: "
                         "09's median is over policies in FIAR-sample tracts only")
        if y == CBO_2016_MEDIAN_PREMIUM_YEAR:
            notes.append(f"CBO (2017) reports {cbo_value:,.0f} for 2016 (primary "
                         "single-family non-condo, 31 August 2016)")
        rows.append({
            "year": y,
            "snapshot_date": _MATCH.in_force_snapshot_date(y),
            "n_policies_sfh": int(r.n_policies_sfh),
            "median_premium_nominal": nominal,
            SFH_PREMIUM_REAL_COLUMN: core_stats.deflate_to(
                nominal, y, SFH_PREMIUM_REAL_YEAR, cpi),
            "cpi_u": cpi[y],
            "source": "local OpenFEMA v2 extract (pulled 2026-08-25)",
            "notes": "; ".join(notes),
        })
    done = {int(r["year"]) for r in rows}
    for y in [y for y in REQUESTED_YEARS if y not in done]:
        rows.append({
            "year": y, "snapshot_date": _MATCH.in_force_snapshot_date(y),
            "n_policies_sfh": pd.NA, "median_premium_nominal": float("nan"),
            SFH_PREMIUM_REAL_COLUMN: float("nan"), "cpi_u": float("nan"),
            "source": "not computed",
            "notes": withheld.get(y, "not computed in this run"),
        })
    return pd.DataFrame(rows).sort_values("year", ignore_index=True)


PORTFOLIO_COLUMNS: tuple[str, ...] = (
    "year", "snapshot_date", "n_policies_sfh",
    "coverage_total_nominal", "coverage_per_policy_nominal",
    f"coverage_per_policy_real_{SFH_PREMIUM_REAL_YEAR}",
    "building_deductible_per_policy_nominal",
    "contents_deductible_per_contents_policy_nominal",
    "combined_deductible_per_policy_nominal",
    f"building_deductible_per_policy_real_{SFH_PREMIUM_REAL_YEAR}",
    f"contents_deductible_per_contents_policy_real_{SFH_PREMIUM_REAL_YEAR}",
    f"combined_deductible_per_policy_real_{SFH_PREMIUM_REAL_YEAR}",
    "share_with_contents_cover",
    *(f"share_building_deductible_ge_{t}" for t in PORTFOLIO_HIGH_DEDUCTIBLE_USD),
    "cpi_u", "notes")
#: nominal column -> its real 2024 twin (core_stats.deflate_to).
_PORTFOLIO_REAL: dict[str, str] = {
    "coverage_per_policy_nominal": f"coverage_per_policy_real_{SFH_PREMIUM_REAL_YEAR}",
    "building_deductible_per_policy_nominal":
        f"building_deductible_per_policy_real_{SFH_PREMIUM_REAL_YEAR}",
    "contents_deductible_per_contents_policy_nominal":
        f"contents_deductible_per_contents_policy_real_{SFH_PREMIUM_REAL_YEAR}",
    "combined_deductible_per_policy_nominal":
        f"combined_deductible_per_policy_real_{SFH_PREMIUM_REAL_YEAR}",
}


def portfolio_gap_note(gap: dict[int, dict] | None) -> str:
    """The universe-gap sentence (F-130) for a notes cell or a footnote.

    *gap* maps a year to its universe gap (n_rows, pct, n_census_tract_null).
    Returns the sentence, or "" when there is no gap."""
    if not gap:
        return ""
    return ("owner_sfh keeps the rows 03's quality filters 1-12 drop: "
            + ", ".join(f"{g['n_rows']:,} in {y} ({g['pct']:.2f} %, "
                        f"{g['n_census_tract_null']:,} without a censusTract)"
                        for y, g in sorted(gap.items())))


def sfh_portfolio_table(sfh: pd.DataFrame, cpi: dict[int, float],
                        gap: dict[int, dict] | None = None,
                        withheld: dict[int, str] | None = None) -> pd.DataFrame:
    """The published portfolio table (PORTFOLIO_COLUMNS), one row per snapshot
    2009-2025, from the same per-snapshot queries as the premium table; real
    columns through core_stats.deflate_to. *gap* (the 2023/2024 universe gap
    against 03's file) goes into those years' notes; a year in *withheld* is NA
    with the reason as its note.

    *sfh* is the premium and portfolio frame, *cpi* the CPI-U averages."""
    withheld = withheld or {}
    gap = gap or {}
    rows = []
    for _, r in sfh.iterrows():
        y = int(r.year)
        if y in withheld:
            continue
        row = {"year": y, "snapshot_date": _MATCH.in_force_snapshot_date(y),
               "n_policies_sfh": int(r.n_policies_sfh)}
        for k in PORTFOLIO_COLUMNS:
            if k in r.index and k not in row:
                row[k] = float(r[k])
        for nom, real in _PORTFOLIO_REAL.items():
            row[real] = core_stats.deflate_to(row[nom], y, SFH_PREMIUM_REAL_YEAR, cpi)
        row["cpi_u"] = cpi[y]
        notes = ["owner_sfh, 50 states + DC; deductible dollars through "
                 "nfip_universes.DEDUCTIBLE_USD"]
        if y in gap:
            notes.append(portfolio_gap_note({y: gap[y]})
                         + "; on 03's own rows every statistic equals "
                           "nfip_sfh_analysis.parquet")
        if y == DEDUCTIBLE_2009_YEAR:
            notes.append(DEDUCTIBLE_2009_NOTE)
        if y >= COVERAGE_THOUSANDS_FROM:
            notes.append(COVERAGE_THOUSANDS_NOTE)
        row["notes"] = "; ".join(notes)
        rows.append(row)
    done = {r["year"] for r in rows}
    for y in [y for y in REQUESTED_YEARS if y not in done]:
        rows.append({"year": y, "snapshot_date": _MATCH.in_force_snapshot_date(y),
                     "n_policies_sfh": pd.NA,
                     "notes": withheld.get(y, "not computed in this run")})
    return (pd.DataFrame(rows).reindex(columns=list(PORTFOLIO_COLUMNS))
            .sort_values("year", ignore_index=True))


def monthly_effective_completeness(con: duckdb.DuckDBPyConnection, raw_sql_path: str,
                                   client: OpenFemaClient | None,
                                   first_month: str, last_month: str) -> pd.DataFrame:
    """Records by effective month in each source, side by side.

    This is what makes any right-censoring of a source visible rather than
    inferred (the 2026-08-25 extract shows none): a source that has stopped
    receiving records shows a collapse in
    the months before its as-of date, and the comparison names which source it
    is happening in.

    *con* is an open DuckDB connection, *raw_sql_path* the extract's path in
    SQL form, *client* the API client (None: local column only, no API
    columns), *first_month* and *last_month* the range. Returns one row per
    effective month.
    """
    y0, m0 = (int(x) for x in first_month.split("-"))
    y1, m1 = (int(x) for x in last_month.split("-"))
    months: list[tuple[str, str]] = []
    y, m = y0, m0
    while (y, m) <= (y1, m1):
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        months.append((f"{y}-{m:02d}-01", f"{ny}-{nm:02d}-01"))
        y, m = ny, nm

    loc = con.execute(f"""
        SELECT strftime(policyEffectiveDate, '%Y-%m') AS ym, COUNT(*) AS n
        FROM read_parquet('{raw_sql_path}')
        WHERE policyEffectiveDate >= DATE '{months[0][0]}'
          AND policyEffectiveDate < DATE '{months[-1][1]}'
        GROUP BY 1""").df().set_index("ym")["n"].to_dict()

    rows = []
    for start, end in months:
        ym = start[:7]
        rec = {"effective_month": ym,
               "local_extract_records": int(loc.get(ym, 0)),
               "api_records": None}
        if client is not None:
            rec["api_records"] = client.count(
                f"policyEffectiveDate ge '{start}T00:00:00.000Z' and "
                f"policyEffectiveDate lt '{end}T00:00:00.000Z'")
        rows.append(rec)
    out = pd.DataFrame(rows)
    if client is not None:
        out["local_as_share_of_api_pct"] = (
            100 * out.local_extract_records / out.api_records.replace(0, pd.NA)
        ).round(2)
    return out


# #####################################################################
# 8  SERIES ASSEMBLY
# #####################################################################

def add_derived_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Year-over-year change and the 2009 = 100 index, from exact counts.

    Rounding happens here and only here: the differences are formed from the
    unrounded integers, then the presentation columns are rounded, so a reader
    who re-derives a change from the rounded columns gets the same answer.
    """
    out = df.sort_values("year").reset_index(drop=True).copy()
    obs = out.policies_in_force.astype("Float64")
    out["yoy_absolute_change"] = obs.diff().astype("Int64")
    out["yoy_pct_change"] = (100 * (obs - obs.shift()) / obs.shift()).round(4)
    base = out.loc[out.year == INDEX_BASE_YEAR, "policies_in_force"]
    if len(base) == 1 and pd.notna(base.iloc[0]) and base.iloc[0] > 0:
        out["index_2009_100"] = (100 * obs / float(base.iloc[0])).round(3)
    else:
        out["index_2009_100"] = pd.NA
    out["policies_per_active_row"] = (
        obs / out.active_rows.astype("Float64")).round(6)
    return out


def sanity_check(df: pd.DataFrame) -> list[str]:
    """Structural checks on every observed year. Violations are reported, not
    silently repaired: a stock below its own row count means the counting unit
    broke, and quietly clamping it would hide exactly that."""
    problems: list[str] = []
    for _, r in df.iterrows():
        if pd.isna(r.policies_in_force):
            continue
        y = int(r.year)
        if r.policies_in_force <= 0:
            problems.append(f"{y}: policies_in_force = {r.policies_in_force} (must be > 0)")
        if r.active_rows <= 0:
            problems.append(f"{y}: active_rows = {r.active_rows} (must be > 0)")
        if r.policies_in_force < r.active_rows:
            problems.append(
                f"{y}: policies_in_force ({r.policies_in_force:,}) < active_rows "
                f"({r.active_rows:,}); SUM(policyCount) cannot be below COUNT(*) "
                f"when policyCount >= 1")
        if r.policies_per_active_row < 1:
            problems.append(f"{y}: policies_per_active_row = {r.policies_per_active_row} (< 1)")
    return problems


def validation_table(series: pd.DataFrame) -> pd.DataFrame:
    """The series against FEMA's published calendar-year-end counts.

    Levels AND movements: a reconstruction can sit a fixed distance below a
    published aggregate and still reproduce its dynamics exactly, and that is a
    different — and for a descriptive trend, more relevant — claim than matching
    the level. Both are reported so neither can be quoted alone.
    """
    s = series.set_index("year")
    rows = []
    for y in sorted(FEMA_PUBLISHED_PIF):
        if y not in s.index or pd.isna(s.at[y, "policies_in_force"]):
            continue
        official = FEMA_PUBLISHED_PIF[y]
        recon = int(s.at[y, "policies_in_force"])
        prev_off = FEMA_PUBLISHED_PIF.get(y - 1)
        recon_yoy = s.at[y, "yoy_pct_change"] if y - 1 in s.index else pd.NA
        off_yoy = (100 * (official - prev_off) / prev_off) if prev_off else pd.NA
        rows.append({
            "year": y,
            "snapshot_date": s.at[y, "snapshot_date"],
            "reconstructed_policies_in_force": recon,
            "reconstructed_active_rows": int(s.at[y, "active_rows"]),
            "fema_published_count": official,
            "fema_published_count_date": f"{y}-12-31 (calendar year-end)",
            "date_difference_days": 0,
            "absolute_difference": recon - official,
            "pct_difference": round(100 * (recon - official) / official, 4),
            "pct_difference_if_rows_were_used": round(
                100 * (int(s.at[y, "active_rows"]) - official) / official, 4),
            "reconstructed_yoy_pct": (round(float(recon_yoy), 4)
                                      if pd.notna(recon_yoy) else pd.NA),
            "official_yoy_pct": (round(float(off_yoy), 4)
                                 if pd.notna(off_yoy) else pd.NA),
            "yoy_difference_pp": (round(float(recon_yoy) - float(off_yoy), 4)
                                  if pd.notna(recon_yoy) and pd.notna(off_yoy) else pd.NA),
            "source": FEMA_PUBLISHED_SOURCE,
        })
    return pd.DataFrame(rows)


def bridge_table(local: pd.DataFrame, api: pd.DataFrame) -> pd.DataFrame:
    """Local vintage against API vintage, at every year both can see.

    The design requires one bridge year. Sixteen are reported because the
    question the bridge answers — are these two sources the same statistical
    object — is answered far better by sixteen agreements than by one.
    """
    loc_y = local.set_index("year")
    a = api.set_index("year")
    rows = []
    for y in sorted(set(loc_y.index) & set(a.index)):
        lp, ap = int(loc_y.at[y, "policies_in_force"]), int(a.at[y, "policies_in_force"])
        lr, ar = int(loc_y.at[y, "active_rows"]), int(a.at[y, "active_rows"])
        rows.append({
            "year": y,
            "snapshot_date": loc_y.at[y, "snapshot_date"],
            "local_policies_in_force": lp,
            "api_policies_in_force": ap,
            "policies_absolute_difference": ap - lp,
            "policies_pct_difference": round(100 * (ap - lp) / lp, 5),
            "local_active_rows": lr,
            "api_active_rows": ar,
            "rows_absolute_difference": ar - lr,
            "rows_pct_difference": round(100 * (ar - lr) / lr, 5),
            "is_designated_bridge_year": y == VINTAGE_BRIDGE_YEAR,
            "is_gate_year": y in GATE_YEARS,
            "gate_max_abs_pct": VINTAGE_BRIDGE_MAX_ABS_PCT,
            "gate_rationale": VINTAGE_BRIDGE_RATIONALE,
            "gate_passed": abs(100 * (ap - lp) / lp) <= VINTAGE_BRIDGE_MAX_ABS_PCT,
        })
    return pd.DataFrame(rows)


def gate_verdicts(bridge: pd.DataFrame) -> dict[int, bool | None]:
    """Each GATE_YEARS date: True/False if both sources answered there, None if
    the bridge has no row for it (no API answer). The stage stops on a False,
    and publishes LAST_YEAR only on a True.

    *bridge* is the local-vs-API bridge table (empty: every verdict None)."""
    rows = bridge.set_index("year") if not bridge.empty else pd.DataFrame()
    return {y: (bool(rows.at[y, "gate_passed"]) if y in rows.index else None)
            for y in GATE_YEARS}


def reproduction_table(new: pd.DataFrame, prior_csv: str) -> pd.DataFrame:
    """This stage against the completed feasibility diagnostic, year by year.

    Production code that silently disagrees with the diagnostic it was built
    from has changed something nobody decided to change, so the comparison is an
    artefact rather than a console check.
    """
    if not os.path.exists(prior_csv):
        return pd.DataFrame([{"note": f"prior diagnostic not found at {prior_csv}"}])
    prior = pd.read_csv(prior_csv)
    prior = prior[prior.n_policies_in_force.notna()][
        ["year", "n_policies_in_force", "n_contracts_rows_after_cancellation"]]
    prior.columns = ["year", "diagnostic_policies_in_force", "diagnostic_active_rows"]
    m = new.merge(prior, on="year", how="inner")
    m["policies_difference"] = (m.policies_in_force
                                - m.diagnostic_policies_in_force).astype("Int64")
    m["rows_difference"] = (m.active_rows - m.diagnostic_active_rows).astype("Int64")
    m["exact_match"] = (m.policies_difference == 0) & (m.rows_difference == 0)
    return m[["year", "snapshot_date", "policies_in_force", "diagnostic_policies_in_force",
              "policies_difference", "active_rows", "diagnostic_active_rows",
              "rows_difference", "exact_match"]]


def puerto_rico_table(juris: pd.DataFrame, national: pd.DataFrame) -> pd.DataFrame:
    """Puerto Rico across the break, and what it contributed nationally.

    No cause is asserted. The prior diagnostic could not establish one from
    available documentation, and inventing one here would be worse than saying
    so in a column.
    """
    nat = national.set_index("year")["policies_in_force"].to_dict()
    pr = (juris[juris.propertyState == "PR"]
          .set_index("year")["policies_in_force"].to_dict())
    rows = []
    for y in sorted(pr):
        prev_pr, prev_nat = pr.get(y - 1), nat.get(y - 1)
        d_pr = pr[y] - prev_pr if prev_pr is not None else None
        d_nat = nat[y] - prev_nat if prev_nat is not None else None
        rows.append({
            "year": y,
            "puerto_rico_policies_in_force": int(pr[y]),
            "pr_yoy_absolute_change": d_pr,
            "pr_yoy_pct_change": (round(100 * d_pr / prev_pr, 3)
                                  if prev_pr else None),
            "national_policies_in_force": int(nat[y]),
            "pr_share_of_national_pct": round(100 * pr[y] / nat[y], 4),
            "national_yoy_absolute_change": d_nat,
            "pr_contribution_to_national_change_pct": (
                round(100 * d_pr / d_nat, 2)
                if d_pr is not None and d_nat not in (None, 0) else None),
            "in_break_window": y in PR_WINDOW,
            "cause_established": False,
            "note": ("unexplained in available data and documentation; no cause "
                     "asserted. Puerto Rico is retained in the all-jurisdiction "
                     "series — an unusual pattern is not grounds for removal."),
        })
    return pd.DataFrame(rows)


# #####################################################################
# 9  FIGURE  (diagnostic only; the frozen figure pipeline is untouched)
# #####################################################################

def write_diagnostic_figure(series: pd.DataFrame, path: str,
                            with_published: bool = True) -> bool:
    """A plain line chart of the series for human review.

    with_published=False draws the reconstructed series only: no FEMA published
    series and no legend, on the same axes, under the first title line only.

    Project plotting defaults, deliberately: this figure exists to let a person
    look at the numbers, and the thesis-facing version belongs to the figure
    refactor, not here. A year with no observation is shaded and annotated;
    the line itself joins the observed years (no year of 2009-2025 is missing).

    *series* is the national series, *path* the PNG written. Returns False
    when matplotlib is unavailable (the figure is skipped), True otherwise.
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:     # D4.4: only a missing matplotlib skips the figure
        print(f"  figure skipped: matplotlib unavailable ({type(exc).__name__}: {exc})")
        return False

    obs = series[series.policies_in_force.notna()]
    missing = series[series.policies_in_force.isna()]

    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.plot(obs.year, obs.policies_in_force / 1e6, marker="o", label="Reconstructed (OpenFEMA "
                                                                     "microdata)")
    off_years = [y for y in FEMA_PUBLISHED_PIF if y in set(series.year)]
    if with_published and off_years:
        ax.plot(off_years, [FEMA_PUBLISHED_PIF[y] / 1e6 for y in off_years],
                marker="s", linestyle="--", label="FEMA published (calendar year-end)")
    for _, r in missing.iterrows():
        ax.axvspan(r.year - 0.4, r.year + 0.4, alpha=0.12, color="grey")
        ax.annotate("no\nobservation", (r.year, ax.get_ylim()[0]),
                    ha="center", va="bottom", fontsize=GL.STYLE_ANNOT)
    ax.set_xlabel("Year")
    ax.set_ylabel(f"{GL.label('policies_in_force').capitalize()} at 31 December (million)")
    title = f"National NFIP {GL.label('policies_in_force')}, 31 December of each year"
    if with_published:
        title += "\nSUM(policyCount); all NFIP jurisdictions"
    ax.set_title(title)
    ax.set_xticks(list(series.year))
    ax.tick_params(axis="x", rotation=45)
    ax.grid(alpha=0.3)
    if with_published:
        ax.legend()
    fig.tight_layout()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return True


def _sfh_footnote(prem_tbl: pd.DataFrame, statistic: str,
                  gap: dict[int, dict] | None = None, extra: str = "") -> str:
    """The SFH portfolio figure's footnote (the premium figure carries
    SFH_PREMIUM_NOTE since FIG-PR2): universe, snapshot, *statistic*,
    deflator, source, the NULL buildingDescriptionCode range (read from the
    premium table's notes), *extra*, the 2025 rule and the universe gap."""
    nulls = [n for n in prem_tbl.notes.dropna() if "NULL on" in n]
    shares = [float(n.split("NULL on ")[1].split("%")[0]) for n in nulls]
    gap_sentence = portfolio_gap_note(gap)
    return (
        "Universe: owner-occupied single-family policies (nfip_universes owner_sfh, the "
        "predicate stages 00 and 03 apply), 50 states + DC. Snapshot: policies in force "
        "at 31 December (07_acs_nfip_match.in_force_predicate; cancelled policies "
        f"excluded); statistic: {statistic}. Deflator: BLS "
        f"CPI-U annual average (CUUR0000SA0), to {SFH_PREMIUM_REAL_YEAR} {GL.USD}. "
        "Source: OpenFEMA FimaNfipPoliciesV2, local extract pulled 2026-08-25. "
        f"buildingDescriptionCode is NULL on {min(shares):.0f}-{max(shares):.0f} % "
        "of the "
        "rows depending on the year; filter 23 keeps them, so the predicate screens "
        "building types unevenly across years. "
        + (f"{extra} " if extra else "")
        + f"{LAST_YEAR} is taken from the extract and shown only when its "
          f"local-vs-API check at 31 December {LAST_YEAR} passed."
        + (f" {gap_sentence[0].upper()}{gap_sentence[1:]} (F-130)." if gap_sentence else ""))


#: FIG-PR2: the SFH median premium figure in the long-run layout. Its x-limits
#: (half a year of margin either side of 2009-2025) and y-axis top; the event
#: labels sit at the policies figure's shares of the axis (LONG_RUN_LABEL_Y).
SFH_PREMIUM_XLIM: tuple[str, str] = ("2009-07-01", "2026-07-01")
SFH_PREMIUM_Y_MAX: float = 1200.0
SFH_PREMIUM_YLABEL: str = (f"Median premium, owner-occupied single-family policies "
                           f"(USD {SFH_PREMIUM_REAL_YEAR})")
SFH_PREMIUM_NOTE: str = (
    "Median policyCost of owner-occupied single-family NFIP policies in force at "
    "calendar year-end, 50 states + DC, OpenFEMA v2 (this thesis); CPI-U, "
    f"{SFH_PREMIUM_REAL_YEAR} dollars")


def write_sfh_premium_figure(tbl: pd.DataFrame, events: pd.DataFrame, path: str) -> bool:
    """The SFH median premium in 2024 dollars (SFH_PREMIUM_REAL_COLUMN), one solid
    line with markers at the year-ends, in the long-run figure's layout
    (write_long_run_figure, FIG-PR2): the three periods in the header strip, the
    reform lines inside SFH_PREMIUM_XLIM with their labels along the bottom, y
    from 0, horizontal grid only, no grey span (no year is missing), no title.
    Nominal is not drawn (author ruling). Years without a value are not drawn.

    *tbl* is the premium table, *events* read_reform_events', *path* the PNG
    written. Returns write_long_run_figure's value."""
    obs = tbl[tbl[SFH_PREMIUM_REAL_COLUMN].notna()].reset_index(drop=True)
    return write_long_run_figure(
        obs, events, path, note=SFH_PREMIUM_NOTE, xlim=SFH_PREMIUM_XLIM, no_data_note=None,
        tick_years=None, column=SFH_PREMIUM_REAL_COLUMN, scale=1.0, y_max=SFH_PREMIUM_Y_MAX,
        label_y=tuple(v / LONG_RUN_Y_MAX * SFH_PREMIUM_Y_MAX for v in LONG_RUN_LABEL_Y),
        ylabel=SFH_PREMIUM_YLABEL,
        title=(f"Median premium of owner-occupied single-family NFIP policies, "
               f"{int(obs['year'].min())}\u2013{int(obs['year'].max())}"))


def write_sfh_portfolio_figure(tbl: pd.DataFrame, prem_tbl: pd.DataFrame, path: str,
                               gap: dict[int, dict] | None = None) -> bool:
    """Three panels: coverage per policy and the combined deductible per policy,
    nominal (solid) and real 2024 USD (dashed), and the share with contents
    cover; y from 0 in every panel, the two RR 2.0 dates marked. Years without a
    value are not drawn. The footnote is the premium figure's plus the
    deductible-mapping sentence.

    *tbl* is the portfolio table, *prem_tbl* the premium table (for the
    footnote), *path* the PNG written, *gap* the universe gap. Returns False
    when matplotlib is unavailable, True otherwise."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:     # D4.4: only a missing matplotlib skips the figure
        print(f"  figure skipped: matplotlib unavailable ({type(exc).__name__}: {exc})")
        return False

    obs = tbl[tbl.coverage_per_policy_nominal.notna()]
    fig, axes = plt.subplots(3, 1, figsize=(10, 11.5), sharex=True)
    panels = (
        (axes[0], "coverage_per_policy_nominal",
         f"coverage_per_policy_real_{SFH_PREMIUM_REAL_YEAR}",
         f"Coverage per policy ({GL.USD})"),
        (axes[1], "combined_deductible_per_policy_nominal",
         f"combined_deductible_per_policy_real_{SFH_PREMIUM_REAL_YEAR}",
         f"Combined deductible per policy ({GL.USD})"),
    )
    for ax, nom, real, ylabel in panels:
        ax.plot(obs.year, obs[nom], "-", marker="o", color="#1f4e79", label="nominal")
        ax.plot(obs.year, obs[real], "--", marker="o", color="#1f4e79", mfc="white",
                label=f"real, {SFH_PREMIUM_REAL_YEAR} {GL.USD}")
        ax.set_ylim(0, 1.15 * float(obs[[nom, real]].max().max()))
        ax.set_ylabel(ylabel)
        ax.legend(loc="lower left")
    axes[2].plot(obs.year, obs.share_with_contents_cover, "-", marker="o",
                 color="#1f4e79")
    axes[2].set_ylim(0, 1.05)
    axes[2].set_ylabel("Share with contents cover")
    for ax in axes:
        for date in (RR2_NEW_POLICIES, RR2_RENEWALS):
            y, m, d = (int(x) for x in date.split("-"))
            ax.axvline(y + (m - 1) / 12 + (d - 1) / 365, color="#555555", lw=0.8, ls=":")
        ax.grid(alpha=0.3)
    axes[0].text(0.98, 0.98, "Risk Rating 2.0 (new policies Oct 2021, renewals Apr 2022)",
                 transform=axes[0].transAxes, ha="right", va="top", fontsize=GL.STYLE_ANNOT,
                 color="#555555", bbox=dict(facecolor="white", edgecolor="none", pad=1.5),
                 zorder=5)
    axes[2].set_xticks(list(obs.year))
    axes[2].tick_params(axis="x", rotation=45)
    axes[2].set_xlabel("Year (snapshot at 31 December)")
    axes[0].set_title(f"NFIP owner-occupied single-family policies: coverage, "
                      f"deductible and contents cover, {int(obs.year.min())}-"
                      f"{int(obs.year.max())}")
    note = _sfh_footnote(
        prem_tbl,
        "means across policies of building plus contents coverage and of the combined "
        "deductible (building plus contents where covered), and the share of policies "
        "with contents cover (10_SQ2_indicators' definitions)",
        gap,
        extra=("Deductible dollars: FEMA's deductible codes mapped to USD through "
               "nfip_universes.DEDUCTIBLE_USD, the project's one code table; a NULL or "
               "unmapped code is left out of the deductible means."
               + (" " + DEDUCTIBLE_2009_NOTE
                  if DEDUCTIBLE_2009_YEAR in set(obs.year) else "")))
    fig.text(0.01, 0.01, GL.wrap(note, 0.94 * fig.get_figwidth(), 7.0), ha="left",
             va="bottom", fontsize=7.0, color="#555555")
    fig.tight_layout(rect=(0, 0.12, 1, 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return True


# --- FIG-LR: policies in force 1978-2025 (chapter 2 background) -------------
#: The three narrative periods of the chapter: (title, start, end).
LONG_RUN_PERIODS: tuple[tuple[str, str, str], ...] = (
    ("Part 1: 1968-2012", "1968-01-01", "2012-07-06"),
    ("Part 2: 2012-2021", "2012-07-06", "2021-10-01"),
    ("Part 3: 2021-present", "2021-10-01", "2026-01-01"))
#: The header strip the period titles sit in (FIG-LR-d): its height as a share
#: of the figure, directly on top of the plot.
LONG_RUN_HEADER_FRAC: float = 0.05
#: The x-limits: half a year of margin either side (FIG-LR-b).
LONG_RUN_XLIM: tuple[str, str] = ("1967-07-01", "2026-07-01")
#: The policies figure's y-axis top (millions) and the two heights its event
#: labels alternate between; the SFH premium figure keeps the same shares.
LONG_RUN_Y_MAX: float = 6.5
LONG_RUN_LABEL_Y: tuple[float, float] = (0.12, 1.55)
#: The last year drawn from FEMA's published counts; the stage's series follows.
LONG_RUN_FEMA_LAST_YEAR: int = 2008
#: The header note over the no-data span (FIG-LR-e).
LONG_RUN_NO_DATA_NOTE: str = "no published annual series before 1978"
LONG_RUN_SOURCE_FEMA: str = "FEMA"
LONG_RUN_SOURCE_OWN: str = "OpenFEMA reconstruction"
LONG_RUN_NOTE: str = (
    "1978-2008: FEMA, Total Policies in Force by Calendar Year; 2009-2025: OpenFEMA v2 "
    "year-end snapshots (this thesis), about 2 % below FEMA's published counts in the "
    "overlap years 2009-2018")


def read_reform_events(path: str) -> pd.DataFrame:
    """The reform events, every column as text (a month-precision date stays YYYY-MM).

    *path* is the events file. Returns the frame."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def event_date(date: str) -> pd.Timestamp:
    """An event's date; a month-precision date (YYYY-MM) is drawn on the 15th.

    *date* is the events file's date cell. Returns the timestamp."""
    return pd.Timestamp(date if len(date) == 10 else f"{date}-15")


def long_run_table(fema: pd.DataFrame, series: pd.DataFrame) -> pd.DataFrame:
    """One row per year 1978-2025: FEMA's published count to LONG_RUN_FEMA_LAST_YEAR,
    the stage's own series from the next year on, joined without any adjustment.

    *fema* is the FEMA_PIF_RELPATH table, *series* the stage's series. Returns
    year, policies_in_force, source and fema_published (FEMA's count in the
    overlap years 2009-2018, empty elsewhere)."""
    a = fema.loc[fema["year"] <= LONG_RUN_FEMA_LAST_YEAR, ["year", "policies_in_force"]]
    a = a.assign(source=LONG_RUN_SOURCE_FEMA)
    b = series.loc[series["year"] > LONG_RUN_FEMA_LAST_YEAR, ["year", "policies_in_force"]]
    b = b.assign(source=LONG_RUN_SOURCE_OWN)
    out = pd.concat([a, b], ignore_index=True)
    out["year"] = out["year"].astype(int)
    out["policies_in_force"] = out["policies_in_force"].astype("Int64")
    overlap = fema.set_index("year")["policies_in_force"]
    out["fema_published"] = [overlap[y] if y > LONG_RUN_FEMA_LAST_YEAR and y in overlap.index
                             else pd.NA for y in out["year"]]
    out["fema_published"] = out["fema_published"].astype("Int64")
    return out.sort_values("year", ignore_index=True)


def draw_reform_events(ax, events: pd.DataFrame, label_y: tuple[float, float],
                       xlim: tuple[str, str]) -> None:
    """The reform lines of the long-run layout, one home for FIG-LR and the SFH
    premium figure (FIG-PR2): a thin vertical line per event inside *xlim*, the
    period boundaries (BW-12, Risk Rating 2.0) heavier, each short label rotated
    and right-aligned against its line, alternating between the two heights of
    *label_y* (data units) in date order.

    *ax* is the plot, *events* read_reform_events' frame. Returns nothing."""
    x_lo, x_hi = (pd.Timestamp(d) for d in xlim)
    inside = [e for _, e in events.iterrows() if x_lo <= event_date(e["date"]) <= x_hi]
    for i, e in enumerate(inside):
        d = event_date(e["date"])
        boundary = bool(e["period_boundary"])
        ax.axvline(d, color="#444444" if boundary else "#666666",
                   lw=1.3 if boundary else 0.7, zorder=2)
        ax.text(d, label_y[i % 2], f"{e['short_label']} ", rotation=90, ha="right",
                va="bottom", fontsize=7.0, color="#333333", zorder=5)


def draw_long_run(ax, table: pd.DataFrame, events: pd.DataFrame,
                  column: str = "policies_in_force", scale: float = 1e6,
                  y_max: float = LONG_RUN_Y_MAX,
                  label_y: tuple[float, float] = LONG_RUN_LABEL_Y,
                  ylabel: str = "Policies in force (millions)",
                  xlim: tuple[str, str] = LONG_RUN_XLIM, shade_no_data: bool = True) -> None:
    """Draw the plot of the long-run figure on *ax*: one line of the policies in
    force at each year-end, a thin vertical line per event with its short label
    staggered along the bottom - the two period boundaries (BW-12, Risk Rating
    2.0) drawn heavier (draw_reform_events) - and the no-data span from the
    programme's start to the first data point shaded (FIG-LR-c). The period
    titles and the pre-1978 note are not drawn here: they sit in the header
    strip above the plot (draw_period_header, FIG-LR-d, FIG-LR-e).

    *table* is long_run_table's frame, *events* read_reform_events'. The rest
    draws another series in the same layout (FIG-PR2, the SFH median premium):
    *column* of *table* divided by *scale* is the line, *y_max* the top of the
    y-axis, *label_y* the two event-label heights, *ylabel* the y-axis label,
    *xlim* the x-limits, *shade_no_data* whether the no-data span is drawn; the
    defaults are the policies figure's. The data line carries gid *column*.
    Returns nothing."""
    x_lo, x_hi = (pd.Timestamp(d) for d in xlim)
    x = [pd.Timestamp(int(y), 12, 31) for y in table["year"]]
    if shade_no_data:
        ax.axvspan(pd.Timestamp(LONG_RUN_PERIODS[0][1]), x[0], color="#ececec", zorder=0,
                   lw=0)
    ax.plot(x, table[column].astype(float) / scale, "-", color="#1f4e79",
            lw=1.8, marker="o", ms=3, zorder=3, gid=column)
    draw_reform_events(ax, events, label_y, xlim)
    # half a year of margin: the 2025 marker clears the right spine, NFIA 1968
    # the left one (FIG-LR-b)
    ax.set_xlim(x_lo, x_hi)
    ax.set_ylim(0, y_max)
    ax.set_ylabel(ylabel, fontsize=GL.STYLE_AXIS_LABEL)
    ax.tick_params(labelsize=GL.STYLE_TICK)
    ax.grid(axis="y", alpha=0.3)
    ax.grid(axis="x", visible=False)


def draw_period_header(fig, ax, table: pd.DataFrame,
                       xlim: tuple[str, str] = LONG_RUN_XLIM,
                       no_data_note: str | None = LONG_RUN_NO_DATA_NOTE) -> list[tuple]:
    """The header strip of the long-run figure (FIG-LR-d): a thin axes of
    LONG_RUN_HEADER_FRAC of the figure's height on top of *ax* (shared x, no
    gap, no ticks, no spines), one box per period spanning its dates - the first
    from the left x-limit, the open-ended last to the right one, so the strip
    spans the plot's full width - light grey with a thin
    dark border, adjacent boxes sharing their border line, the title centred in
    one line at GL.STYLE_ANNOT. Inside the Part 1 box, above the plot's grey
    no-data span (the left x-limit to the first data point), the pre-1978 note,
    left-aligned at 7 pt (FIG-LR-e).

    *fig* is the figure, *ax* the plot, already laid out, *table* long_run_table's
    frame (its first year-end bounds the note). *xlim* is the plot's x-limits
    and *no_data_note* the note (None: no note, for a figure without a no-data
    span - FIG-PR2); the defaults are the policies figure's. Returns one (text,
    x0, x1, fallback text, fallback size) per label, x in date numbers, for
    fit_period_titles."""
    import matplotlib.dates as mdates
    import matplotlib.transforms as mtransforms
    from matplotlib.patches import Rectangle
    pos = ax.get_position()
    hax = fig.add_axes((pos.x0, pos.y1, pos.width, LONG_RUN_HEADER_FRAC), sharex=ax)
    hax.set_ylim(0, 1)
    hax.set_axis_off()
    x_lo, x_hi = (pd.Timestamp(d) for d in xlim)
    out = []
    for k, (title, start, end) in enumerate(LONG_RUN_PERIODS):
        last = k == len(LONG_RUN_PERIODS) - 1
        # the outer boxes run to the x-limits, so the strip spans the plot's full
        # width, flush with both spines (FIG-LR-d2)
        x0 = mdates.date2num(x_lo if k == 0 else pd.Timestamp(start))
        x1 = mdates.date2num(x_hi if last else pd.Timestamp(end))
        hax.add_patch(Rectangle((x0, 0), x1 - x0, 1, facecolor="#e8e8e8",
                                edgecolor="#333333", lw=0.8, clip_on=False))
        text = hax.text(x0 + (x1 - x0) / 2, 0.5, title.replace(": ", "  "), ha="center",
                        va="center", fontsize=GL.STYLE_ANNOT, color="#333333")
        out.append((text, x0, x1, title.replace(": ", "\n"), 7.0))
    if no_data_note is None:
        return out
    # the pre-1978 note, left-aligned 3 pt inside the box, over the no-data span
    x0 = mdates.date2num(x_lo)
    x1 = mdates.date2num(pd.Timestamp(int(table["year"].min()), 12, 31))
    pad = mtransforms.ScaledTranslation(3 / 72, 0, fig.dpi_scale_trans)
    note = hax.text(x0, 0.5, no_data_note, ha="left", va="center", fontsize=7.0,
                    color="#555555", transform=hax.transData + pad)
    out.append((note, x0, x1, no_data_note.replace(" series", "\nseries"), 7.0))
    return out


def fit_period_titles(header: list[tuple]) -> None:
    """Fall back to the two-line form (at its own size) for each header label
    whose one line is wider than its span less a 3 pt pad on either side
    (measured on the drawn figure, after layout): a period title in its box,
    the pre-1978 note over the no-data span.

    *header* is draw_period_header's list. Returns nothing."""
    for text, x0, x1, fallback, fallback_size in header:
        fig = text.figure
        r = fig.canvas.get_renderer()
        hax = text.axes
        box = abs(hax.transData.transform((x1, 0))[0] - hax.transData.transform((x0, 0))[0])
        if text.get_window_extent(renderer=r).width > box - 2 * 3 * fig.dpi / 72:
            text.set_text(fallback)
            text.set_fontsize(fallback_size)


def write_long_run_figure(table: pd.DataFrame, events: pd.DataFrame, path: str,
                          note: str = LONG_RUN_NOTE, xlim: tuple[str, str] = LONG_RUN_XLIM,
                          no_data_note: str | None = LONG_RUN_NO_DATA_NOTE,
                          tick_years: int | None = 5, title: str | None = None,
                          **draw) -> bool:
    """The chapter 2 background figure: NFIP policies in force 1978-2025 as one
    line, the reforms marked (draw_long_run), the three periods titled in a
    header strip on top of the plot (draw_period_header, fit_period_titles), the
    title above the strip, the source note printed for the caption, not drawn
    (author ruling 2026-10-20).

    *table* is long_run_table's frame, *events* read_reform_events', *path* the
    PNG written. The rest draws another series in the same layout (FIG-PR2, the
    SFH median premium): *note* is the source note, *xlim* the x-limits,
    *no_data_note* the header note over the grey no-data span (None: neither is
    drawn), *tick_years* the x-tick step in years (None: one tick at each
    plotted year-end, labelled with its year), *title* the figure title
    (None: none), and *draw* passes on to
    draw_long_run; the defaults are the policies figure's. Returns False when
    matplotlib is unavailable, True otherwise."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.dates as mdates
        import matplotlib.pyplot as plt
    except ImportError as exc:     # D4.4: only a missing matplotlib skips the figure
        print(f"  figure skipped: matplotlib unavailable ({type(exc).__name__}: {exc})")
        return False

    fig, ax = plt.subplots(figsize=(10, 5.6))
    draw_long_run(ax, table, events, xlim=xlim, shade_no_data=no_data_note is not None,
                  **draw)
    if tick_years is None:
        ax.set_xticks([pd.Timestamp(int(y), 12, 31) for y in table["year"]])
    else:
        ax.xaxis.set_major_locator(mdates.YearLocator(tick_years))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    print("  caption note: " + " ".join(note.split()))
    title_frac = 0.0
    if title:
        fig.suptitle(title, fontsize=GL.STYLE_TITLE, y=0.995, va="top")
        title_frac = 0.06
    # the plot is laid out first, leaving the strip's height (and the title's)
    # free at the top; the strip is then placed on the plot's top spine (FIG-LR-d)
    fig.tight_layout(rect=(0, 0, 1, 1 - LONG_RUN_HEADER_FRAC - title_frac))
    fit_period_titles(draw_period_header(fig, ax, table, xlim=xlim,
                                         no_data_note=no_data_note))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return True


# #####################################################################
# 10  MAIN
# #####################################################################

def main(allow_dirty: bool = False, force: bool = False,
         use_api: bool = True, offline: bool = False,
         api_all_years: bool = False) -> None:
    """Build the series, validate it, and write the tables. Orchestration only.

    Primary run only. Checks a clean working tree (unless *allow_dirty*) and
    the declared inputs (stale ones refused unless *force*); stops before the
    scan when a CPI-U year is missing. *use_api* runs the OpenFEMA pass (without
    it the last year is written as NA), *offline* uses the cached responses
    only, *api_all_years* also queries every year the extract covers. Writes the
    tables under output/tables/pipeline/nfip_long_run/, the figures under
    output/figures/diagnostics/ and the manifest. Returns nothing."""
    # Author decision 3, 2026-08-25: this stage is defined for the primary
    # pass on the primary universe only. Its paths would resolve under a
    # pass, which is exactly why the refusal is explicit — a resolvable
    # path is not a specified design.
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    core_io.require_primary_run("15_nfip_long_run_policy_count")
    started = time.time()
    base_dir = BASE_DIR
    _require_snapshot_mode()

    git = core_io.require_clean_working_tree(base_dir, allow_dirty,
                                             "15_nfip_long_run_policy_count.py")
    inputs = stage_inputs(base_dir)
    declared = core_io.validate_inputs(inputs, base_dir)
    stale = core_io.assert_inputs_not_stale(inputs, base_dir, force,
                                            "15_nfip_long_run_policy_count.py")

    raw_path = os.path.join(base_dir, RAW_RELPATH)
    raw_sql_path = raw_path.replace("\\", "/")
    # CL-4.11: stop BEFORE the scan if a CPI-U year is missing (no nominal-only).
    # Every requested year comes from the extract (F-105, 2026-10-05); LAST_YEAR
    # is published only behind its own API check (below).
    local_years = list(REQUESTED_YEARS)
    sfh_cpi = load_sfh_cpi(base_dir, local_years)
    out_dir = os.path.join(RUN_ROOT, OUT_DIR)
    os.makedirs(out_dir, exist_ok=True)
    written: list[str] = []
    warnings: list[str] = []

    print("=" * 78)
    print("NATIONAL NFIP POLICIES IN FORCE — calendar-year-end snapshots")
    print("=" * 78)
    print(f"  in-force mode        {IN_FORCE_MODE}")
    print(f"  snapshot month-day   {IN_FORCE_SNAPSHOT_MONTH_DAY}")
    print(f"  counting unit        SUM(policyCount) — {_MATCH.counting_unit_label(2024)}")
    print(f"  requested years      {REQUESTED_YEARS[0]}-{REQUESTED_YEARS[-1]} "
          f"({len(REQUESTED_YEARS)} snapshots)")
    print(f"  not observable       {NOT_OBSERVABLE_YEARS[0]}-{NOT_OBSERVABLE_YEARS[-1]}"
          f" — {FIRST_OBSERVABLE_REASON}")

    con = duckdb.connect()
    con.execute("SET memory_limit='6GB'")
    con.execute("SET threads=4")

    # --- the local extract, one pass -------------------------------------
    print("\n[1] local extract — one pass, all years")
    t0 = time.time()
    juris_local = local_series(con, raw_sql_path, local_years)
    nat_local = national_from_jurisdictions(juris_local)
    nat_local["snapshot_date"] = [_MATCH.in_force_snapshot_date(int(y))
                                  for y in nat_local.year]
    nat_local["data_source"] = "local OpenFEMA v2 parquet extract"
    nat_local["source_vintage"] = ("local extract, pulled 2026-08-25, dataset refreshed "
                                   "2026-06-01")
    print(f"    {len(nat_local)} years in {time.time() - t0:.0f}s")
    for _, r in nat_local.iterrows():
        print(f"      {int(r.year)}  rows={r.active_rows:>10,}  "
              f"policies={r.policies_in_force:>10,}")

    # --- the API, single vintage -----------------------------------------
    # The API is REQUIRED for the two GATE_YEARS and optional for the rest: both
    # sources are compared at VINTAGE_BRIDGE_YEAR and at LAST_YEAR; without both,
    # LAST_YEAR cannot be published at all.
    # Every other year is a cross-check, so a third-party outage there degrades
    # the evidence rather than the deliverable — it is recorded as a warning
    # instead of failing a run whose required output is already complete.
    client = None
    nat_api = pd.DataFrame()
    api_failures: dict[int, str] = {}
    if use_api:
        print("\n[2] OpenFEMA v2 API — refreshed source (dataset frozen 2026-06-01)")
        client = OpenFemaClient(os.path.join(base_dir, API_CACHE_RELPATH), offline=offline)
        required = list(GATE_YEARS)
        # Required years FIRST, deliberately. The endpoint sheds load and a
        # cross-check year can take many minutes of backoff; querying in year
        # order would leave the deliverable queued behind work that is optional
        # by construction, and an outage late in the run would then cost the
        # series rather than the cross-check it was supposed to cost.
        optional = [y for y in REQUESTED_YEARS if y not in required] if api_all_years else []
        recs = []
        optional_started = None
        for y in required + optional:
            # The optional phase is bounded. A shed request retries with backoff,
            # and a year that keeps being shed can absorb hours across its ~50
            # partition queries — for evidence that is, by construction, a bonus.
            # Cached years cost nothing and are always taken; the budget only
            # stops the run from chasing an endpoint that is refusing to serve.
            if y in optional:
                if optional_started is None:
                    optional_started = time.time()
                elif time.time() - optional_started > API_OPTIONAL_BUDGET_S:
                    remaining = [z for z in optional if z >= y and z not in api_failures]
                    for z in remaining:
                        api_failures[z] = "optional-phase time budget exhausted"
                    print(f"      cross-check budget exhausted; skipping "
                          f"{', '.join(str(z) for z in remaining)}")
                    break
            t0 = time.time()
            try:
                r = client.snapshot(y)
            except RuntimeError as exc:
                client.save()
                if y in required:
                    raise RuntimeError(
                        f"[STOP] the API could not deliver {y}, which is required: "
                        f"{VINTAGE_BRIDGE_YEAR} and "
                        f"{LAST_YEAR} are the two local-vs-API check dates. Without "
                        f"both, {LAST_YEAR} must not be published.\n{exc}") from exc
                api_failures[y] = str(exc).splitlines()[0]
                print(f"      {y}  cross-check unavailable ({api_failures[y]})")
                continue
            client.save()
            recs.append(r)
            print(f"      {y}  rows={r['active_rows']:>10,}  "
                  f"policies={r['policies_in_force']:>10,}  "
                  f"residual={r['partition_residual_rows']}  [{time.time() - t0:.0f}s]")
        nat_api = pd.DataFrame(recs)
        nat_api["data_source"] = "OpenFEMA v2 API"
        nat_api["source_vintage"] = "API, dataset frozen 2026-06-01"
        if api_failures:
            warnings.append(
                "OpenFEMA API shed load on the optional cross-check years "
                + ", ".join(str(y) for y in sorted(api_failures))
                + "; the required years and the vintage bridge completed, so the "
                  "series is unaffected and the cross-check is narrower than intended.")
    else:
        print("\n[2] OpenFEMA v2 API — SKIPPED (--no-api)")
        warnings.append(f"API pass skipped; {LAST_YEAR} cannot be checked against the "
                        f"API, so it is NA in the count, premium and portfolio tables.")

    # --- the bridge -------------------------------------------------------
    bridge = pd.DataFrame()
    gate_passed = None
    if not nat_api.empty:
        print(f"\n[3] source-vintage bridge (gate fixed in advance: "
              f"|diff| <= {VINTAGE_BRIDGE_MAX_ABS_PCT}%)")
        bridge = bridge_table(nat_local, nat_api)
        for _, r in bridge.iterrows():
            mark = "  <== designated bridge year" if r.is_designated_bridge_year else ""
            print(f"      {int(r.year)}  local={r.local_policies_in_force:>10,}  "
                  f"api={r.api_policies_in_force:>10,}  "
                  f"diff={r.policies_pct_difference:+.5f}%{mark}")
        for gy, passed in gate_verdicts(bridge).items():
            if passed is None:
                raise RuntimeError(
                    f"the check date {gy} is not present in both sources; the "
                    f"local-vs-API gate cannot be evaluated.")
            row = bridge[bridge.year == gy].iloc[0]
            print(f"    gate {gy}: {'PASSED' if passed else 'FAILED'} "
                  f"({row.policies_pct_difference:+.5f}% vs "
                  f"+/-{VINTAGE_BRIDGE_MAX_ABS_PCT}%)")
            if not passed:
                raise RuntimeError(
                    f"[STOP] local and API differ by {row.policies_pct_difference:+.5f}% "
                    f"at {gy}-12-31, outside the gate of +/-{VINTAGE_BRIDGE_MAX_ABS_PCT}% "
                    f"fixed before the comparison.\n  {VINTAGE_BRIDGE_RATIONALE}\n"
                    f"  The two sources are not the same statistical object. Do not "
                    f"pick one; return this to the author.")
        gate_passed = True

    # --- the published series --------------------------------------------
    # Every year comes from the local extract: a checksummed, archived file that
    # reproduces the completed diagnostic exactly and will still exist after
    # OpenFEMA v2 is withdrawn (author decision 2026-10-05, F-105). LAST_YEAR is
    # published only when its own local-vs-API check passed (a failed check has
    # already stopped the run); without an API answer it is NA in the count,
    # premium and portfolio tables alike.
    publish_last = bool(gate_passed) and not nat_api.empty
    withheld: dict[int, str] = {} if publish_last else {LAST_YEAR: (
        f"{LAST_YEAR} not published: no API answer was read in this run, so its "
        f"local-vs-API check at {_MATCH.in_force_snapshot_date(LAST_YEAR)} could not "
        f"be evaluated")}
    series = nat_local[["year", "snapshot_date", "policies_in_force", "active_rows",
                        "data_source", "source_vintage",
                        "policies_in_force_50_states_dc",
                        "policies_in_force_territories"]].copy()
    series["completeness_status"] = "COMPLETE"
    series["notes"] = ""
    if publish_last:
        diff = float(bridge.set_index("year").at[LAST_YEAR, "policies_pct_difference"])
        series.loc[series.year == LAST_YEAR, "notes"] = (
            f"from the local extract; published after the local-vs-API checks at "
            f"{_MATCH.in_force_snapshot_date(VINTAGE_BRIDGE_YEAR)} and "
            f"{_MATCH.in_force_snapshot_date(LAST_YEAR)} passed a gate fixed before "
            f"the comparison ({LAST_YEAR}: {diff:+.5f}%)")
    else:
        series = pd.concat([series[series.year != LAST_YEAR], pd.DataFrame([{
            "year": LAST_YEAR, "snapshot_date": _MATCH.in_force_snapshot_date(LAST_YEAR),
            "policies_in_force": pd.NA, "active_rows": pd.NA,
            "data_source": "none", "source_vintage": "n/a",
            "policies_in_force_50_states_dc": pd.NA,
            "policies_in_force_territories": pd.NA,
            "completeness_status": "INCOMPLETE SOURCE",
            "notes": withheld[LAST_YEAR],
        }])], ignore_index=True)
    series["validation_status"] = [
        "validated against FEMA published series" if y in FEMA_PUBLISHED_PIF
        else ("not observed" if pd.isna(v)
              else "no official FEMA aggregate located for this year")
        for y, v in zip(series.year, series.policies_in_force, strict=True)]

    series = add_derived_columns(series)
    series["counting_method"] = "SUM(policyCount)"
    series["in_force_mode"] = IN_FORCE_MODE
    series["snapshot_month_day"] = IN_FORCE_SNAPSHOT_MONTH_DAY
    series["requested_range"] = (f"{REQUESTED_YEARS[0]}-{REQUESTED_YEARS[-1]} "
                                 f"({len(REQUESTED_YEARS)} snapshots)")
    series["pre_2009_status"] = "NOT OBSERVABLE FROM OPENFEMA MICRODATA"
    cols = ["year", "snapshot_date", "policies_in_force", "active_rows",
            "policies_per_active_row", "yoy_absolute_change", "yoy_pct_change",
            "index_2009_100", "counting_method", "data_source", "source_vintage",
            "completeness_status", "validation_status",
            "policies_in_force_50_states_dc", "policies_in_force_territories",
            "in_force_mode", "snapshot_month_day", "requested_range",
            "pre_2009_status", "notes"]
    series = series[cols]

    print("\n[4] sanity checks")
    problems = sanity_check(series)
    if problems:
        for p in problems:
            print(f"    VIOLATION  {p}")
        raise RuntimeError(
            "structural sanity checks failed:\n" + "\n".join(f"    {p}" for p in problems)
            + "\n  These are not rounding issues. Investigate before publishing.")
    print("    all observed years: policies > 0, rows > 0, policies >= rows, "
          "policies/row >= 1")

    # --- validation, reproduction, scope, PR, completeness ----------------
    print("\n[5] validation against FEMA's published series")
    val = validation_table(series)
    if not val.empty:
        print(f"    years {int(val.year.min())}-{int(val.year.max())}  "
              f"mean level deviation {val.pct_difference.mean():+.3f}%  "
              f"max |deviation| {val.pct_difference.abs().max():.3f}%")
        yoy = val.yoy_difference_pp.dropna()
        if len(yoy):
            print(f"    max |YoY difference| {yoy.abs().max():.4f} pp "
                  f"(row-count would deviate "
                  f"{val.pct_difference_if_rows_were_used.mean():+.2f}% on average)")

    print("\n[6] reproduction of the completed feasibility diagnostic")
    prior_csv = os.path.join(RUN_ROOT, FEASIBILITY_RELPATH)
    repro = reproduction_table(nat_local, prior_csv)
    if "exact_match" in repro.columns:
        n_ok = int(repro.exact_match.sum())
        print(f"    {n_ok}/{len(repro)} years reproduce the diagnostic exactly")
        if n_ok != len(repro):
            bad = repro[~repro.exact_match]
            for _, r in bad.iterrows():
                print(f"      {int(r.year)}: policies {r.policies_difference:+}, "
                      f"rows {r.rows_difference:+}")
            raise RuntimeError(
                "[STOP] production does not reproduce the completed diagnostic. "
                "Something changed that nobody decided to change; resolve before "
                "publishing.")
    else:
        warnings.append("prior diagnostic counts not found; reproduction not checked")

    print("\n[7] jurisdiction scope, Puerto Rico, source completeness")
    scope_tbl = nat_local[[
        "year", "policies_in_force", "policies_in_force_50_states_dc",
        "policies_in_force_territories", "active_rows", "active_rows_50_states_dc",
        "active_rows_territories", "n_states_50_dc_present", "states_50_dc_missing",
        "territories_present", "other_state_codes_present"]].copy()
    scope_tbl["territories_share_of_all_pct"] = (
        100 * scope_tbl.policies_in_force_territories / scope_tbl.policies_in_force).round(4)
    scope_tbl["fema_published_matches_scope"] = [
        ("all jurisdictions closer" if y in FEMA_PUBLISHED_PIF and
         abs(scope_tbl.loc[scope_tbl.year == y,
                           "policies_in_force"].iloc[0] - FEMA_PUBLISHED_PIF[y])
         < abs(scope_tbl.loc[scope_tbl.year == y,
                             "policies_in_force_50_states_dc"].iloc[0] - FEMA_PUBLISHED_PIF[y])
         else ("50+DC closer" if y in FEMA_PUBLISHED_PIF else "no official comparator"))
        for y in scope_tbl.year]
    pr = puerto_rico_table(juris_local, nat_local)
    completeness = monthly_effective_completeness(
        con, raw_sql_path, client, COMPLETENESS_FIRST_MONTH, COMPLETENESS_LAST_MONTH)

    print("\n[8] counting-unit diagnostics")
    cu = counting_unit_diagnostic(con, raw_sql_path, COUNTING_UNIT_YEAR)
    integ = cu[cu.section == "integrity"].iloc[0]
    print(f"    policyCount at 2024-12-31: min={int(integ.min_policyCount)}, "
          f"max={int(integ.max_policyCount)}, null={int(integ.n_null)}, "
          f"zero={int(integ.n_zero)}, negative={int(integ.n_negative)}, "
          f"non-integer={int(integ.n_non_integer)}")
    share_gt1 = 100 * int(integ.n_gt_1) / int(integ.n_rows)
    print(f"    share of active rows with policyCount > 1: {share_gt1:.3f}%")
    if int(integ.n_null) or int(integ.n_zero) or int(integ.n_negative) or int(integ.n_non_integer):
        raise RuntimeError(
            "[STOP] policyCount has null, zero, negative or non-integer values among "
            "active rows. The national total is a sum of this field; publishing it "
            "without understanding those values would be unsound.")
    sfh, sfh_prem = sfh_safety_and_premium(con, raw_sql_path, local_years)
    # CL-4.11: the SFH median must reproduce 03's file at 2023 and 2024.
    sfh_reference = sfh_analysis_medians(
        con, os.path.join(base_dir, ANALYSIS_RELPATH).replace(os.sep, "/"), sfh_prem)
    assert_sfh_matches_analysis(sfh_prem, sfh_reference)
    sfh_tbl = sfh_premium_table(sfh_prem, sfh_cpi, withheld=withheld)
    # CL-4.12: on 03's own rows the portfolio must equal 03's file exactly.
    pf_reference = sfh_portfolio_reference(
        con, raw_sql_path, os.path.join(base_dir, ANALYSIS_RELPATH).replace(os.sep, "/"),
        sfh_prem)
    assert_portfolio_matches_analysis(pf_reference)
    pf_gap = {y: v["gap"] for y, v in pf_reference.items()}
    pf_tbl = sfh_portfolio_table(sfh_prem, sfh_cpi, gap=pf_gap, withheld=withheld)
    print("    SFH portfolio on 03's own rows equals nfip_sfh_analysis.parquet at "
          + ", ".join(str(y) for y in sorted(pf_reference)) + "; "
          + portfolio_gap_note(pf_gap))
    print("    SFH median premium (owner_sfh, 50 states + DC): "
          + ", ".join(f"{int(r.year)} {r.median_premium_nominal:,.0f}"
                      for _, r in sfh_prem.iterrows())
          + f"; 2023/2024 equal 03's file ({sfh_reference})")
    if not bool(sfh.count_equals_sum.all()):
        warnings.append("policyCount is not identically 1 in the SFH universe in "
                        "every year; the SQ1-SQ4 safety claim needs re-examination")
    print(f"    SFH universe: COUNT(*) == SUM(policyCount) in "
          f"{int(sfh.count_equals_sum.sum())}/{len(sfh)} years")

    # --- write ------------------------------------------------------------
    print("\n[9] writing")
    core_io.write_table(series, out_dir, "nfip_policies_in_force_2009_2025.csv",
                        written, base_dir)
    core_io.write_table(val, out_dir,
                        "nfip_policies_in_force_validation_2009_2018.csv",
                        written, base_dir)
    core_io.write_table(cu, out_dir,
                        "nfip_policycount_counting_unit_diagnostic.csv",
                        written, base_dir)
    core_io.write_table(bridge if not bridge.empty
                        else pd.DataFrame([{"note": "API pass not run (--no-api)"}]),
                        out_dir, "nfip_2025_source_bridge.csv", written, base_dir)
    core_io.write_table(completeness, out_dir, "nfip_source_completeness.csv",
                        written, base_dir)
    core_io.write_table(scope_tbl, out_dir, "nfip_jurisdiction_scope.csv",
                        written, base_dir)
    core_io.write_table(pr, out_dir, "nfip_puerto_rico_diagnostic.csv",
                        written, base_dir)
    core_io.write_table(repro, out_dir, "nfip_diagnostic_reproduction.csv",
                        written, base_dir)
    core_io.write_table(sfh, out_dir, "nfip_sfh_counting_unit_safety_check.csv",
                        written, base_dir)
    core_io.write_table(sfh_tbl, out_dir, SFH_PREMIUM_TABLE, written, base_dir)
    core_io.write_table(pf_tbl, out_dir, SFH_PORTFOLIO_TABLE, written, base_dir)
    # FIG-LR: the long-run table and the events it marks, copied with LF line
    # endings (the reference is CRLF in an autocrlf checkout; F-49).
    fema_ref = pd.read_csv(os.path.join(base_dir, FEMA_PIF_RELPATH))
    events = read_reform_events(os.path.join(base_dir, REFORM_EVENTS_RELPATH))
    long_run = long_run_table(fema_ref, series)
    core_io.write_table(long_run, out_dir, LONG_RUN_TABLE, written, base_dir)
    events_copy = os.path.join(out_dir, REFORM_EVENTS_COPY)
    with open(os.path.join(base_dir, REFORM_EVENTS_RELPATH), encoding="utf-8",
              newline="") as fh:
        events_text = fh.read().replace("\r\n", "\n")
    with open(events_copy, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(events_text)
    written.append(core_io.project_relative(events_copy, base_dir))

    fig_written: list[str] = []
    for fig_name, with_published in zip(FIG_FILES, (True, False), strict=True):
        fig_path = os.path.join(base_dir, FIG_DIR, fig_name)
        if write_diagnostic_figure(series, fig_path, with_published=with_published):
            written.append(core_io.project_relative(fig_path, base_dir))
            fig_written.append(fig_path)
    fig_path = os.path.join(base_dir, FIG_DIR, SFH_PREMIUM_FIG)
    if write_sfh_premium_figure(sfh_tbl, events, fig_path):
        written.append(core_io.project_relative(fig_path, base_dir))
        fig_written.append(fig_path)
    fig_path = os.path.join(base_dir, FIG_DIR, SFH_PORTFOLIO_FIG)
    if write_sfh_portfolio_figure(pf_tbl, sfh_tbl, fig_path, gap=pf_gap):
        written.append(core_io.project_relative(fig_path, base_dir))
        fig_written.append(fig_path)
    fig_path = os.path.join(base_dir, FIG_DIR, LONG_RUN_FIG)
    lr_years = long_run.loc[long_run["policies_in_force"].notna(), "year"]
    if write_long_run_figure(long_run, events, fig_path,
                             title=(f"NFIP policies in force, {int(lr_years.min())}"
                                    f"\u2013{int(lr_years.max())}")):
        written.append(core_io.project_relative(fig_path, base_dir))
        fig_written.append(fig_path)

    # --- manifest ---------------------------------------------------------
    cache_abs = os.path.join(base_dir, API_CACHE_RELPATH)
    api_block: dict[str, object] = {"used": bool(use_api)}
    if client is not None:
        client.save()
        api_block.update({
            "endpoint": API_BASE,
            "dataset": API_DATASET,
            "dataset_version": API_VERSION,
            "http_requests_made": client.requests,
            "cache_hits": client.cache_hits,
            "cache_path": core_io.project_relative(cache_abs, base_dir),
            "cache_sha256": core_io.sha256_file(cache_abs),
            "cache_entries": len(client.cache),
            "queried_utc": pd.Timestamp.now("UTC").isoformat(),
            "deprecation": "v2 frozen 2026-06-01; withdrawn 2026-10-15; successor v3",
            "filter_shape": ("canonical in-force rule translated to OData and "
                             "asserted against 07's SQL predicate; snapshot "
                             "partitioned by effective-date month, partition sum "
                             "checked against an independent total"),
            "lookback_months": API_LOOKBACK_MONTHS,
            "required_years": list(GATE_YEARS),
            "cross_check_years_requested": bool(api_all_years),
            "cross_check_years_delivered": sorted(
                int(y) for y in nat_api.year if int(y) not in GATE_YEARS),
            "cross_check_years_unavailable": {str(k): v for k, v in api_failures.items()},
        })

    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="15_nfip_long_run_policy_count.py",
        base_dir=base_dir,
        input_paths=[i.path for i in inputs if os.path.exists(i.path)],
        outputs=written,
        runtime_seconds=time.time() - started,
        git=git,
        seed=None,
        warnings=warnings,
        stale_inputs=stale,
        extra={
            "role": "descriptive national context (stage 15); not a hypothesis test",
            "declared_inputs": declared,
            "requested_years": list(REQUESTED_YEARS),
            "years_not_observable": list(NOT_OBSERVABLE_YEARS),
            "pre_2009_microdata": {
                "available": False,
                "reason": FIRST_OBSERVABLE_REASON,
                "emitted_as": "no row; documented as NOT OBSERVABLE FROM OPENFEMA MICRODATA",
            },
            "counting_unit": {
                "primary": "SUM(policyCount)",
                "definition": ("FEMA: 'Insured units in an active status. A policy "
                               "contract ceases to be in an active status as of the "
                               "cancellation date or the expiration date.'"),
                "definition_source": ("OpenFEMA DataSetFields API, openFemaDataSet="
                                      "FimaNfipPolicies, datasetVersion=2"),
                "row_count_role": "diagnostic only, never the headline",
                "deduplication_applied": False,
                "deduplication_reason": ("id is a per-row UUID and no policy "
                                         "identifier survives redaction; at a "
                                         "point-in-time snapshot the file behaves as "
                                         "term-level, so collapsing rows would "
                                         "invent a key that does not exist"),
            },
            "in_force": {
                "mode": IN_FORCE_MODE,
                "snapshot_month_day": IN_FORCE_SNAPSHOT_MONTH_DAY,
                "dates": {str(y): _MATCH.in_force_snapshot_date(y) for y in REQUESTED_YEARS},
                "label": {str(y): _MATCH.counting_unit_label(y) for y in REQUESTED_YEARS},
                "defined_in": "07_acs_nfip_match.in_force_predicate",
            },
            "sources": {
                "local_extract": {
                    "path": core_io.project_relative(raw_path, base_dir),
                    "role": (f"source for every year {REQUESTED_YEARS[0]}-{LAST_YEAR}; "
                             f"{LAST_YEAR} published only behind its local-vs-API "
                             f"check (author decision 2026-10-05, F-105)"),
                },
                "openfema_api": api_block,
                "fema_published_aggregate": {
                    "source": FEMA_PUBLISHED_SOURCE,
                    "years": sorted(FEMA_PUBLISHED_PIF),
                    "values": FEMA_PUBLISHED_PIF,
                },
            },
            "source_vintage_gate": {
                "bridge_year": VINTAGE_BRIDGE_YEAR,
                "max_abs_pct": VINTAGE_BRIDGE_MAX_ABS_PCT,
                "rationale": VINTAGE_BRIDGE_RATIONALE,
                "fixed_before_comparison": True,
                "check_dates": [_MATCH.in_force_snapshot_date(y) for y in GATE_YEARS],
                "passed": gate_passed,
                "last_year_published": publish_last,
            },
            "sfh_portfolio_check": {
                "rows": "the extract's owner_sfh rows 03 holds, joined by id",
                "equal_to_03": True,
                "tolerance": {"counts": 0, "shares": PORTFOLIO_SHARE_TOL,
                              "dollar_means_usd": PORTFOLIO_USD_TOL},
                "universe_gap": {str(y): g for y, g in pf_gap.items()},
            },
            "scope": {
                "headline": "all NFIP jurisdictions (50 states + DC + territories)",
                "alternative_reported": "50 states + DC, as a column",
                "reason": ("FEMA's published series sits closer to the "
                           "all-jurisdiction total, which is evidence about what "
                           "that series counts"),
            },
            "interpretation_guard": (
                "descriptive only. This is a national stock at annual snapshots, not "
                "the thesis analytical sample and not the CER. It identifies no "
                "causal effect of Risk Rating 2.0 or of any other reform; movements "
                "around a reform date are description, not estimation."),
            # Figures are untracked; their sha256 is tracked here (CL-3.5).
            "figure_sha256": core_io.figure_hashes(fig_written, base_dir),
        },
    )
    manifest_rel = core_io.write_manifest(os.path.join(RUN_ROOT, OUT_MANIFEST),
                                          manifest, base_dir)
    core_io.write_manifest(os.path.join(out_dir, "provenance.json"), manifest, base_dir)
    written.append(manifest_rel)

    for w in written:
        print(f"    {w}")
    print(f"\nDone in {time.time() - started:.0f}s.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="National NFIP policies in force at calendar-year-end "
                    "snapshots, 2009-2025 (stage 15, descriptive context).")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="run even though the git working tree is dirty. Outputs "
                             "from such a run correspond to no commit and must not be "
                             "cited as reproducible from one.")
    parser.add_argument("--force", action="store_true",
                        help="run even though a declared input is older than something "
                             "it was derived from. The manifest records which.")
    parser.add_argument("--no-api", action="store_true",
                        help="skip the OpenFEMA API pass. The 2025 local-vs-API check "
                             "then cannot be evaluated, so 2025 is written as NA in the "
                             "count, premium and portfolio tables.")
    parser.add_argument("--offline", action="store_true",
                        help="use only the cached API responses; fail rather than "
                             "make a request. For reproducing a previous run.")
    parser.add_argument("--api-all-years", action="store_true",
                        help="also query the API for every year the local extract "
                             "already covers, as an independent single-vintage "
                             "cross-check. Best effort: the required years still "
                             "have to succeed, but a shed request on a cross-check "
                             "year is recorded rather than fatal.")
    args = parser.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                      # type: ignore[assignment]
    try:
        main(allow_dirty=args.allow_dirty, force=args.force,
             use_api=not args.no_api, offline=args.offline,
             api_all_years=args.api_all_years)
    finally:
        sys.stdout = _orig
        _tee.close()
