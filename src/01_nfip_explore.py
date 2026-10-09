"""01_nfip_explore.py - exploratory checks on the variables 00 does not carry

PURPOSE   EVIDENCE ONLY: reads the raw extract, measures the variables 00
          does not carry forward, and prints what it finds. It writes no
          artefact and no manifest, nothing reads it, and re-running it
          changes no number. Each filter 03 applies on those variables is
          justified by a measurement here.
INPUTS    data/raw/FimaNfipPoliciesV2.parquet (73,601,802 records, 2026-08
            re-pull); 00 need not have run
OUTPUTS   none (console; log output/logs/nfip_explore.log)
RUN       python src/01_nfip_explore.py [--allow-dirty]
CONTENTS   1 IMPORTS                                 (imports)
           2 PROVENANCE                              LOG_PATH
           3 CONSTANTS                               MOBILE_HOME_FLOOR_CODE
CONTRACT  Mirrors 00's pre-filter (the window condition is licensed here by
          tests/test_in_force_single_definition.py). Filters 18 and 23 drop
          NULLs here; 03 keeps them (F-29). MOBILE_HOME_FLOOR_CODE is a copy
          (F-66).
REGISTER  D-S3; F-29; F-66

ROLE IN THE PIPELINE (D-S3): THIS STAGE PRODUCES NO ARTEFACT AND FEEDS
NOTHING. It is a one-off EVIDENCE stage: it reads the raw extract, measures
the variables that 00_nfip_data_load.py does not carry forward, and prints
what it finds. Nothing downstream reads it, and re-running it changes no
number anywhere in the project.

Its output is an ARGUMENT, not data. Each filter that
03_nfip_filters_applied.py applies in its WHERE clause is justified by a
measurement taken here, and this file is where a reader checks that the
justification matches the data. That is why it stays in the repository
rather than being deleted as dead weight, and why it is not part of the SQ1
chain: that chain exists to keep artefacts in dependency order, and this
stage produces no artefact and has no place in that order.

Examines variables that are NOT loaded into the analytical dataset
in 00_nfip_data_load.py. Checks motivate additional filters applied
directly in the WHERE clause of 03_nfip_filters_applied.py, since these
variables are not available in nfip_sfh_primary.parquet.

Filters are applied cumulatively in the order in which exclusion
criteria were established. Each check adds the filter for the
variable being examined on top of all previously established
filters, mirroring the sequential sample restriction in 00_nfip_data_load.py:
  (1)  BASE_FILTER: occupancyType IN (1, 11), policies in force 2023/2024
  (2)  + agricultureStructureIndicator = false
  (3)  + condominiumCoverageTypeCode = 'N'
  (4)  + construction = false
  (5)  + houseOfWorshipIndicator = false
  (6)  + nonProfitIndicator = false
  (7)  + numberOfFloorsInInsuredBuilding NOT IN (5)
  (8)  + policyTermIndicator = 1
  (9)  + primaryResidenceIndicator = true
  (10) + regularEmergencyProgramIndicator = 'R'
  (11) + smallBusinessIndicatorBuilding = false
  (12) + buildingDescriptionCode IN (1, 20, 0)
  (13) + rentalPropertyIndicator = false
  (14) + tenantIndicator = false
  (15) + stateOwnedIndicator = false

The cumulative filters (2)-(15) below are the single source of truth for
this ordering: each check's WHERE clause is built from BASE_FILTER plus
all filters established so far, so the SQL always mirrors the table above.

Note: positions (2)-(15) refer to this script's own cumulative chain only.
In 03_nfip_filters_applied.py, these same filters are renumbered Filter
13-26 (applied after Filter 1-12 from 02_nfip_quality_check.py), since
the analysis-ready dataset combines both scripts' findings into a single
sequence. The "FILTER n" labels in CUMULATIVE_FILTERS and the "Generates:"
comments below already use the 03_nfip_filters_applied.py numbering (13-26).
Filters 18 and 23 differ in one respect: this script drops NULLs, 03 keeps
them (the OR ... IS NULL clauses of nfip_universes).

Reads only the raw extract; 00_nfip_data_load.py need not have run.
"""

# #####################################################################
# 1  IMPORTS
# #####################################################################
import argparse
import os
import re
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import NFIP_PATH

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# The neutral provenance layer - files, hashes, git, console.
import core_io

# YEARS comes from the RUN CONTEXT, not from config, so a pass runs on its own
# pair. With FIA_PAIR unset this is exactly `config.YEARS` — same values, same
# list type — so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)

import duckdb

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 2  PROVENANCE
# #####################################################################
# NO MANIFEST, deliberately. This stage writes no artefact (see the ROLE
# header above): a manifest whose outputs list is empty would record that
# nothing was produced, which the absence of a manifest already says. What
# it does get is the two guards that mean something here - a clean tree, so
# the measurements quoted in the filter justifications correspond to a
# commit, and a fixed-path log, so the last run's evidence is findable.
LOG_PATH: str = os.path.join("output", "logs", "nfip_explore.log")


# #####################################################################
# 3  CONSTANTS
# #####################################################################
# Mobile-home floor code under pre-RR2.0 occupancyType = 1 coding
MOBILE_HOME_FLOOR_CODE = 5
# Year bounds for analysis window (derived from config.YEARS for robustness,
# but retained here as explicit constants for SQL generation clarity)
ANALYSIS_YEAR_MIN = min(YEARS)
ANALYSIS_YEAR_MAX = max(YEARS)

# Cumulative filters (2)-(15), applied in order on top of BASE_FILTER.
# Each entry is (SQL condition, label for the resulting filter in
# 03_nfip_filters_applied.py). filters_through(n) returns the AND-joined
# conditions for entries [0, n), i.e. everything established before
# the check at table position (n + 2).
CUMULATIVE_FILTERS: list[tuple[str, str]] = [
    ("agricultureStructureIndicator = false", "FILTER 13"),
    ("condominiumCoverageTypeCode = 'N'", "FILTER 14"),
    ("construction = false", "FILTER 15"),
    ("houseOfWorshipIndicator = false", "FILTER 16"),
    ("nonProfitIndicator = false", "FILTER 17"),
    (f"numberOfFloorsInInsuredBuilding NOT IN ({MOBILE_HOME_FLOOR_CODE})", "FILTER 18"),
    ("policyTermIndicator = 1", "FILTER 19"),
    ("primaryResidenceIndicator = true", "FILTER 20"),
    ("regularEmergencyProgramIndicator = 'R'", "FILTER 21"),
    ("smallBusinessIndicatorBuilding = false", "FILTER 22"),
    ("buildingDescriptionCode IN (1, 20, 0)", "FILTER 23"),
    ("rentalPropertyIndicator = false", "FILTER 24"),
    ("tenantIndicator = false", "FILTER 25"),
    ("stateOwnedIndicator = false", "FILTER 26"),
]


def build_base_filter() -> str:
    """
    Construct the cumulative base WHERE clause shared across all exploratory checks.
    Uses module-level constants; the SQL restates the owner single-family selector
    that 00_nfip_data_load.py takes from nfip_universes.
    """
    return f"""
    WHERE occupancyType IN (1, 11)
    AND NOT (occupancyType = 1 AND numberOfFloorsInInsuredBuilding = {MOBILE_HOME_FLOOR_CODE})
    AND (
        (policyEffectiveDate <= '{ANALYSIS_YEAR_MIN}-12-31'
            AND policyTerminationDate >= '{ANALYSIS_YEAR_MIN}-01-01')
        OR
        (policyEffectiveDate <= '{ANALYSIS_YEAR_MAX}-12-31'
            AND policyTerminationDate >= '{ANALYSIS_YEAR_MAX}-01-01')
    )
"""


def filters_through(n: int) -> str:
    """
    Return the AND-joined SQL conditions for CUMULATIVE_FILTERS[0:n], i.e.
    every filter established before the check at table position (n + 2).
    """
    return "".join(f"\n    AND {condition}" for condition, _ in CUMULATIVE_FILTERS[:n])


def header_from_column(column: str) -> str:
    """Convert a camelCase column name into a 'SPACED UPPER CASE' section header.

    *column* is an NFIP field name such as "rateMethod"; returns "RATE METHOD":
    a space before every inner capital, then upper case."""
    return re.sub(r"(?<!^)(?=[A-Z])", " ", column).upper()


def print_distribution(con: duckdb.DuckDBPyConnection, nfip_path: str,
                        column: str, where_clause: str) -> None:
    """Print the value distribution of *column* under *where_clause*.

    *con* is an open DuckDB connection, *nfip_path* the parquet file queried,
    *column* the field counted and *where_clause* a full WHERE clause (or "").
    Prints a section header and one row per value with its count and percentage,
    most frequent first; returns nothing."""
    print(f"\n--- {header_from_column(column)} ---")
    print(con.execute(f"""
        SELECT {column}, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {where_clause}
        GROUP BY {column} ORDER BY count DESC
    """).df().to_string(index=False))


def print_skip(column: str, reason: str) -> None:
    """Print a section header noting that no check was performed for *column*.

    *reason* completes the sentence "No check performed: ...". Returns nothing; the
    skip is printed so the evidence log shows every column was considered."""
    print(f"\n--- {header_from_column(column)} ---")
    print(f"No check performed: {reason}.")


def run_checks(con: duckdb.DuckDBPyConnection, nfip_path: str) -> None:
    """
    Execute all exploratory variable checks sequentially.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Active in-memory DuckDB connection.
    nfip_path : str
        Absolute path to the raw NFIP parquet file.
    """
    base_filter = build_base_filter()

    # ------------------------------------------------------------------
    # CHECK: agricultureStructureIndicator
    # Filter level: (1) BASE_FILTER
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "agricultureStructureIndicator",
                        base_filter + filters_through(0))
    # Agricultural structures are excluded by the occupancyType filter.
    # This check should confirm no agricultural structures remain in the sample.
    # The 261 remaining entries with agricultureStructureIndicator = true are
    # excluded in 03_nfip_filters_applied.py. Generates: FILTER 13

    # ------------------------------------------------------------------
    # CHECK: baseFloodElevation
    # ------------------------------------------------------------------
    print_skip("baseFloodElevation", "variable is too property-specific for this analysis")

    # ------------------------------------------------------------------
    # CHECK: basementEnclosureCrawlspaceType
    # ------------------------------------------------------------------
    print_skip("basementEnclosureCrawlspaceType", "variable is too property-specific for this "
                                                  "analysis")

    # ------------------------------------------------------------------
    # CHECK: condominiumCoverageTypeCode
    # Filter level: (1)-(2)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "condominiumCoverageTypeCode",
                        base_filter + filters_through(1))
    # 0.08% condominium unit policies (codes other than 'N') remain; excluded
    # in 03_nfip_filters_applied.py. Generates: FILTER 14

    # ------------------------------------------------------------------
    # CHECK: construction
    # Filter level: (1)-(3)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "construction",
                        base_filter + filters_through(2))
    # 29,012 entries with construction = true excluded in 03_nfip_filters_applied.py.
    # Generates: FILTER 15

    # ------------------------------------------------------------------
    # CHECK: elevationCertificateIndicator
    # ------------------------------------------------------------------
    print_skip("elevationCertificateIndicator", "not relevant for the affordability analysis")

    # ------------------------------------------------------------------
    # CHECK: elevationDifference
    # ------------------------------------------------------------------
    print_skip("elevationDifference", "not relevant for the affordability analysis")

    # ------------------------------------------------------------------
    # CHECK: federalPolicyFee
    # ------------------------------------------------------------------
    print_skip("federalPolicyFee", "already captured in the policyCost variable")

    # ------------------------------------------------------------------
    # CHECK: hfiaaSurcharge
    # ------------------------------------------------------------------
    print_skip("hfiaaSurcharge", "already captured in the policyCost variable")

    # ------------------------------------------------------------------
    # CHECK: houseOfWorshipIndicator
    # Filter level: (1)-(4)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "houseOfWorshipIndicator",
                        base_filter + filters_through(3))
    # 36 entries with houseOfWorshipIndicator = true excluded in 03_nfip_filters_applied.py.
    # Generates: FILTER 16

    # ------------------------------------------------------------------
    # CHECK: locationOfContents
    # ------------------------------------------------------------------
    print_skip("locationOfContents", "location of contents is a technical rating input; dollar "
                                     "coverage is captured in totalContentsInsuranceCoverage")

    # ------------------------------------------------------------------
    # CHECK: lowestAdjacentGrade
    # ------------------------------------------------------------------
    print_skip("lowestAdjacentGrade", "effect already incorporated into the premium calculation")

    # ------------------------------------------------------------------
    # CHECK: lowestFloorElevation
    # ------------------------------------------------------------------
    print_skip("lowestFloorElevation", "influence already embedded in the premium calculation")

    # ------------------------------------------------------------------
    # CHECK: nonProfitIndicator
    # Filter level: (1)-(5)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "nonProfitIndicator",
                        base_filter + filters_through(4))
    # 10,282 non-profit entries excluded in 03_nfip_filters_applied.py.
    # Generates: FILTER 17

    # ------------------------------------------------------------------
    # CHECK: numberOfFloorsInInsuredBuilding
    # Filter level: (1)-(6)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "numberOfFloorsInInsuredBuilding",
                        base_filter + filters_through(5))

    print(con.execute(f"""
        SELECT occupancyType, COUNT(*) AS count
        FROM read_parquet('{nfip_path}')
        {base_filter + filters_through(5)}
        AND numberOfFloorsInInsuredBuilding = {MOBILE_HOME_FLOOR_CODE}
        GROUP BY occupancyType ORDER BY count DESC
    """).df().to_string(index=False))
    # BASE_FILTER excludes occupancyType = 1 AND floors = 5 (mobile homes).
    # 5 remaining entries with occupancyType = 11 and floors = 5 excluded
    # in 03_nfip_filters_applied.py. Generates: FILTER 18

    # ------------------------------------------------------------------
    # CHECK: obstructionType
    # ------------------------------------------------------------------
    print_skip("obstructionType",
               "technical building characteristic not relevant for this analysis")

    # ------------------------------------------------------------------
    # CHECK: originalConstructionDate
    # ------------------------------------------------------------------
    print_skip("originalConstructionDate", "already captured by postFirmConstructionIndicator")

    # ------------------------------------------------------------------
    # CHECK: originalNBDate
    # ------------------------------------------------------------------
    print_skip("originalNBDate", "temporal dimension already captured by policyEffectiveDate / "
                                 "policyTerminationDate")

    # ------------------------------------------------------------------
    # CHECK: policyCount
    # Filter level: (1)-(7)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "policyCount",
                        base_filter + filters_through(6))
    # After SFH pre-filtering, policyCount = 1 for all entries. No additional filter needed.

    # ------------------------------------------------------------------
    # CHECK: policyTermIndicator
    # Filter level: (1)-(7)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "policyTermIndicator",
                        base_filter + filters_through(6))
    # 190 entries with non-standard policy term excluded. Generates: FILTER 19

    # ------------------------------------------------------------------
    # CHECK: primaryResidenceIndicator
    # Filter level: (1)-(8)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "primaryResidenceIndicator",
                        base_filter + filters_through(7))
    # 15.94% non-primary residences excluded. Generates: FILTER 20

    # ------------------------------------------------------------------
    # CHECK: regularEmergencyProgramIndicator
    # Filter level: (1)-(9)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "regularEmergencyProgramIndicator",
                        base_filter + filters_through(8))
    # Generates: FILTER 21

    # ------------------------------------------------------------------
    # CHECK: smallBusinessIndicatorBuilding
    # Filter level: (1)-(10)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "smallBusinessIndicatorBuilding",
                        base_filter + filters_through(9))
    # Generates: FILTER 22

    # ------------------------------------------------------------------
    # CHECK: buildingDescriptionCode
    # Filter level: (1)-(11)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "buildingDescriptionCode",
                        base_filter + filters_through(10))
    # Only codes 1 (Main House), 20 (Townhouse/Rowhouse), and 0 retained.
    # Generates: FILTER 23

    # ------------------------------------------------------------------
    # CHECK: insuranceToValueCode
    # ------------------------------------------------------------------
    print_skip("insuranceToValueCode",
               "coverage ratio is computed directly from buildingReplacementCost "
               "and totalBuildingInsuranceCoverage")

    # ------------------------------------------------------------------
    # CHECK: postFIRMVZoneIndicator
    # ------------------------------------------------------------------
    print_skip("postFIRMVZoneIndicator",
               "relates to coastal velocity flood zones; not directly relevant "
               "for the affordability analysis")

    # ------------------------------------------------------------------
    # CHECK: waitingPeriodType
    # ------------------------------------------------------------------
    print_skip("waitingPeriodType",
               "primarily administrative; does not directly influence affordability outcomes")

    # ------------------------------------------------------------------
    # CHECK: endorsementEffectiveDate
    # ------------------------------------------------------------------
    print_skip("endorsementEffectiveDate",
               "endorsement changes are not documented separately; the analysis "
               "considers current observed policy characteristics")

    # ------------------------------------------------------------------
    # CHECK: propertyPurchaseDate
    # ------------------------------------------------------------------
    print_skip("propertyPurchaseDate", "not directly relevant for the affordability analysis")

    # ------------------------------------------------------------------
    # CHECK: rentalPropertyIndicator
    # Filter level: (1)-(12)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "rentalPropertyIndicator",
                        base_filter + filters_through(11))
    # 18,141 rental property entries excluded. Generates: FILTER 24

    # ------------------------------------------------------------------
    # CHECK: tenantIndicator
    # Filter level: (1)-(13)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "tenantIndicator",
                        base_filter + filters_through(12))
    # 3,130 tenant entries excluded. Generates: FILTER 25

    # ------------------------------------------------------------------
    # CHECK: stateOwnedIndicator
    # Filter level: (1)-(14)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "stateOwnedIndicator",
                        base_filter + filters_through(13))
    # 655 state-owned building entries excluded. Generates: FILTER 26

    # ------------------------------------------------------------------
    # CHECK: nfipCommunityNumberCurrent
    # ------------------------------------------------------------------
    print_skip("nfipCommunityNumberCurrent",
               "analysis uses nfipRatedCommunityNumber, which reflects the community "
               "identifier used for the actual premium calculation")

    # ------------------------------------------------------------------
    # CHECK: nfipCommunityName
    # ------------------------------------------------------------------
    print_skip("nfipCommunityName",
               "community identification already captured through nfipRatedCommunityNumber")

    # ------------------------------------------------------------------
    # CHECK: programTypeIndicator  (verification step)
    # Filter level: (1)-(15)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "programTypeIndicator",
                        base_filter + filters_through(14))
    # Verification: confirms no Emergency Program observations remain after
    # regularEmergencyProgramIndicator = 'R' filter.

    # ------------------------------------------------------------------
    # Non-spatial administrative variables — no checks needed
    # ------------------------------------------------------------------
    for var, reason in [
        ("mapPanelNumber",  "technical FIRM field not relevant for the affordability analysis"),
        ("mapPanelSuffix",  "technical FIRM field not relevant for the affordability analysis"),
        ("femaRegion",      "broad administrative classification not required for the analysis"),
        ("reportedCity",    "geographic identification is conducted at the census-tract level"),
        ("censusBlockGroups", "block groups are a smaller unit than the census-tract level used"),
        ("latitude / longitude",
         "geographic identification is conducted at the census-tract level"),
    ]:
        print(f"\n--- {var.upper()} ---")
        print(f"No check performed: {reason}.")

    print("\nAll non-loaded variables checked.")


def main(allow_dirty: bool = False) -> None:
    """Entry point: set up DuckDB connection and run all exploratory checks.

    *allow_dirty* runs although the git tree is dirty. Opens a DuckDB connection
    (3 GB, two threads) and runs run_checks on the raw extract (NFIP_PATH): the
    printed evidence behind 03's filters. Writes no file and returns nothing."""
    # Clean-tree guard only: this stage reads the raw extract, which is
    # derived from nothing in the repository, so there is no upstream
    # artefact that could supersede it and nothing for a staleness check.
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                       "01_nfip_explore.py")
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    print("Setup complete.")
    run_checks(con, NFIP_PATH)


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(
        description="Exploratory checks on non-analytical NFIP variables (stage 01).")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. The "
                              "measurements printed by such a run correspond to no "
                              "commit and must not be cited as reproducible from one.")
    _args = _parser.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty)
    finally:
        sys.stdout = _orig
        _tee.close()
