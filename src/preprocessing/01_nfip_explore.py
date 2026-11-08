"""Explore the raw NFIP variables that 00 does not carry forward.

The stage is evidence only. It reads the raw extract, measures the
variables that 00_nfip_data_load.py does not load, and prints what it
finds. Each filter that 03_nfip_filters_applied.py applies to those
variables in its WHERE clause is justified by a measurement here, which is
why the stage stays in the repository although it writes no artefact and
nothing reads it.

Notes
-----
Run::

    python src/preprocessing/01_nfip_explore.py [--allow-dirty]

The stage reads only data/raw/FimaNfipPoliciesV2.parquet, so 00 need not
have run, and writes only the console log output/logs/nfip_explore.log.
It has no manifest and is not part of the SQ1 chain, because it produces
no artefact. It mirrors 00's pre-filter, and
tests/test_in_force_single_definition.py licenses the window condition
here; its occupancy selector and mobile-home code come from nfip_universes.

Filters are applied cumulatively in the order the exclusion criteria were
established. Each check adds the filter for its variable on top of all
earlier ones, mirroring the sequential restriction in 03::

  (1)  BASE_FILTER: occupancyType IN (1, 11), minus occupancyType 1 with
       numberOfFloorsInInsuredBuilding = 5 (the mobile-home proxy),
       policies in force in min(YEARS) or max(YEARS)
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

CUMULATIVE_FILTERS is the single source of this order: each check's WHERE
clause is BASE_FILTER plus all filters established so far. Positions
(2)-(15) are this script's own; 03 numbers the same filters 13-26, after
filters 1-12 from 02_nfip_quality_check.py, and the "FILTER n" labels and
"Generates:" comments use 03's numbers. Filters 18 and 23 drop NULLs
here, while 03 keeps them (the OR ... IS NULL clauses of nfip_universes).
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
import re
import sys

# Provenance layer: files, hashes, git, console.
import core_io
import nfip_universes
from config import NFIP_PATH
from nfip_universes import MOBILE_HOME_FLOOR_CODE

# YEARS comes from the run context, not from config, so a pass runs on its
# own pair. With FIA_PAIR unset it equals config.YEARS, values and list
# type, so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)

import duckdb

BASE_DIR = os.fspath(REPO_ROOT)
# Data and output root. It equals BASE_DIR unless FIA_PAIR is set; then
# data/processed, output/tables and output/logs move under the pass tree,
# and BASE_DIR still names the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 2  PROVENANCE
# #####################################################################
# No manifest: its outputs list would be empty. The stage keeps two guards:
# a clean tree, so the measurements quoted in the filter justifications
# correspond to a commit, and a fixed-path log, so the last run's evidence
# can be found.
LOG_PATH: str = os.path.join("output", "logs", "nfip_explore.log")


# #####################################################################
# 3  CONSTANTS
# #####################################################################
# Bounds of the analysis window, kept as named constants for the SQL.
ANALYSIS_YEAR_MIN = min(YEARS)
ANALYSIS_YEAR_MAX = max(YEARS)

# Cumulative filters (2)-(15), applied in order on top of BASE_FILTER.
# Each entry is (SQL condition, label of the filter in 03).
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
    """Build the base WHERE clause shared by all checks.

    Returns
    -------
    str
        WHERE clause with the owner single-family selector that 00 takes
        from nfip_universes and the in-force window of the analysis years.
    """
    return f"""
    WHERE {nfip_universes.occupancy_predicate(nfip_universes.PRIMARY_UNIVERSE)}
    AND (
        (policyEffectiveDate <= '{ANALYSIS_YEAR_MIN}-12-31'
            AND policyTerminationDate >= '{ANALYSIS_YEAR_MIN}-01-01')
        OR
        (policyEffectiveDate <= '{ANALYSIS_YEAR_MAX}-12-31'
            AND policyTerminationDate >= '{ANALYSIS_YEAR_MAX}-01-01')
    )
"""


def filters_through(n: int) -> str:
    """Return the cumulative filter conditions established so far.

    Parameters
    ----------
    n : int
        Number of leading CUMULATIVE_FILTERS entries to include.

    Returns
    -------
    str
        The conditions of CUMULATIVE_FILTERS[:n], each prefixed with AND:
        every filter established before the check at table position n + 2.
    """
    return "".join(f"\n    AND {condition}" for condition, _ in CUMULATIVE_FILTERS[:n])


def header_from_column(column: str) -> str:
    """Convert a camelCase column name into a spaced upper-case header.

    Parameters
    ----------
    column : str
        NFIP field name, e.g. "rateMethod".

    Returns
    -------
    str
        The name with a space before every inner capital, in upper case,
        e.g. "RATE METHOD".
    """
    return re.sub(r"(?<!^)(?=[A-Z])", " ", column).upper()


def print_distribution(con: duckdb.DuckDBPyConnection, nfip_path: str,
                        column: str, where_clause: str) -> None:
    """Print the value distribution of a column under a WHERE clause.

    The output is a section header and one row per value with its count
    and percentage, most frequent first.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    nfip_path : str
        Parquet file to query.
    column : str
        Field to count.
    where_clause : str
        Full WHERE clause, or "".
    """
    print(f"\n--- {header_from_column(column)} ---")
    print(con.execute(f"""
        SELECT {column}, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {where_clause}
        GROUP BY {column} ORDER BY count DESC
    """).df().to_string(index=False))


def print_skip(column: str, reason: str) -> None:
    """Print a section header noting that a column was not checked.

    The skip is printed so the evidence log shows every column was
    considered.

    Parameters
    ----------
    column : str
        Field that was not checked.
    reason : str
        Completes the sentence "No check performed: ...".
    """
    print(f"\n--- {header_from_column(column)} ---")
    print(f"No check performed: {reason}.")


def run_checks(con: duckdb.DuckDBPyConnection, nfip_path: str) -> None:
    """Run all exploratory variable checks in order.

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
    # The occupancyType filter should exclude agricultural structures; the
    # 261 remaining entries with agricultureStructureIndicator = true are
    # excluded in 03. Generates: FILTER 13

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
    # in 03. Generates: FILTER 14

    # ------------------------------------------------------------------
    # CHECK: construction
    # Filter level: (1)-(3)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "construction",
                        base_filter + filters_through(2))
    # 28,424 entries with construction = true; 03 excludes them. Generates: FILTER 15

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
    # 36 entries with houseOfWorshipIndicator = true excluded in 03.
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
    # 10,241 non-profit entries; 03 excludes them. Generates: FILTER 17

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
    # The 5 remaining entries with occupancyType = 11 and floors = 5 are
    # excluded in 03. Generates: FILTER 18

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
    # 121 entries with non-standard policy term excluded. Generates: FILTER 19

    # ------------------------------------------------------------------
    # CHECK: primaryResidenceIndicator
    # Filter level: (1)-(8)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "primaryResidenceIndicator",
                        base_filter + filters_through(7))
    # 15.96% non-primary residences excluded. Generates: FILTER 20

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
    # 16,351 rental property entries excluded. Generates: FILTER 24

    # ------------------------------------------------------------------
    # CHECK: tenantIndicator
    # Filter level: (1)-(13)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "tenantIndicator",
                        base_filter + filters_through(12))
    # 2,670 tenant entries excluded. Generates: FILTER 25

    # ------------------------------------------------------------------
    # CHECK: stateOwnedIndicator
    # Filter level: (1)-(14)
    # ------------------------------------------------------------------
    print_distribution(con, nfip_path, "stateOwnedIndicator",
                        base_filter + filters_through(13))
    # 652 state-owned building entries excluded. Generates: FILTER 26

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
    # Verification: no Emergency Program observations remain after the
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
    """Run all exploratory checks on the raw extract.

    Parameters
    ----------
    allow_dirty : bool, default False
        Mark the run as deliberately dirty; the run is not refused.
    """
    # Clean-tree guard only: the raw extract derives from nothing in the
    # repository, so there is nothing for a staleness check.
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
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
                         help="mark the run as deliberately dirty; the run is not refused. "
                              "Results from such a run correspond to no commit and must "
                              "not be cited as reproducible from one.")
    _args = _parser.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty)
    finally:
        sys.stdout = _orig
        _tee.close()
