"""
01_NFIP_EXPLORE.PY — Exploratory checks on non-analytical variables
=====================================================================
INPUT:  FimaNfipPoliciesV2.parquet (raw NFIP dataset, 71,194,889 records)
OUTPUT: no file output — results printed to console

Examines variables that are NOT loaded into the analytical dataset
in 00_nfip_data_load.py. Checks motivate additional filters applied
directly in the WHERE clause of 03_filters_applied.py, since these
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

Please make sure to run 02_nfip_data_load.py before this script.
"""

# =============================================================
# IMPORTS
# =============================================================
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import NFIP_PATH, YEARS

import duckdb

# =============================================================
# CONSTANTS
# =============================================================
# Analysis window: NFIP inception year (lower bound for plausibility checks)
NFIP_FOUNDING_YEAR = 1968
# Mobile-home floor code under pre-RR2.0 occupancyType = 1 coding
MOBILE_HOME_FLOOR_CODE = 5
# Year bounds for analysis window (derived from config.YEARS for robustness,
# but retained here as explicit constants for SQL generation clarity)
ANALYSIS_YEAR_MIN = min(YEARS)
ANALYSIS_YEAR_MAX = max(YEARS)
# NFIP maximum building coverage for SFH
NFIP_MAX_BUILDING_COVERAGE = 250_000
# Maximum plausible annual policy duration in days (366 = leap year tolerance)
MAX_POLICY_DURATION_DAYS = 366


def build_base_filter() -> str:
    """
    Construct the cumulative base WHERE clause shared across all exploratory checks.
    Uses module-level constants so the filter mirrors 00_nfip_data_load.py exactly.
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
    print("\n--- AGRICULTURE STRUCTURE INDICATOR ---")
    print(con.execute(f"""
        SELECT agricultureStructureIndicator, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {base_filter}
        GROUP BY agricultureStructureIndicator ORDER BY count DESC
    """).df().to_string(index=False))
    # Agricultural structures are excluded by the occupancyType filter.
    # This check should confirm no agricultural structures remain in the sample.
    # The 261 remaining entries with agricultureStructureIndicator = true are
    # excluded in 03_nfip_filters_applied.py. Generates: FILTER 2

    # ------------------------------------------------------------------
    # CHECK: baseFloodElevation
    # ------------------------------------------------------------------
    print("\n--- BASE FLOOD ELEVATION ---")
    print("No check performed: variable is too property-specific for this analysis.")

    # ------------------------------------------------------------------
    # CHECK: basementEnclosureCrawlspaceType
    # ------------------------------------------------------------------
    print("\n--- BASEMENT ENCLOSURE CRAWLSPACE TYPE ---")
    print("No check performed: variable is too property-specific for this analysis.")

    # ------------------------------------------------------------------
    # CHECK: condominiumCoverageTypeCode
    # Filter level: (1)-(2)
    # ------------------------------------------------------------------
    print("\n--- CONDOMINIUM COVERAGE TYPE CODE ---")
    print(con.execute(f"""
        SELECT condominiumCoverageTypeCode, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {base_filter}
        AND agricultureStructureIndicator = false
        GROUP BY condominiumCoverageTypeCode ORDER BY count DESC
    """).df().to_string(index=False))
    # 0.08% condominium unit policies (codes other than 'N') remain; excluded
    # in 03_nfip_filters_applied.py. Generates: FILTER 3

    # ------------------------------------------------------------------
    # CHECK: construction
    # Filter level: (1)-(3)
    # ------------------------------------------------------------------
    print("\n--- CONSTRUCTION INDICATOR ---")
    print(con.execute(f"""
        SELECT construction, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {base_filter}
        AND agricultureStructureIndicator = false
        AND condominiumCoverageTypeCode = 'N'
        GROUP BY construction ORDER BY count DESC
    """).df().to_string(index=False))
    # 29,012 entries with construction = true excluded in 03_nfip_filters_applied.py.
    # Generates: FILTER 4

    # ------------------------------------------------------------------
    # CHECK: elevationCertificateIndicator
    # ------------------------------------------------------------------
    print("\n--- ELEVATION CERTIFICATE INDICATOR ---")
    print("No check performed: not relevant for the affordability analysis.")

    # ------------------------------------------------------------------
    # CHECK: elevationDifference
    # ------------------------------------------------------------------
    print("\n--- ELEVATION DIFFERENCE ---")
    print("No check performed: not relevant for the affordability analysis.")

    # ------------------------------------------------------------------
    # CHECK: federalPolicyFee
    # ------------------------------------------------------------------
    print("\n--- FEDERAL POLICY FEE ---")
    print("No check performed: already captured in the policyCost variable.")

    # ------------------------------------------------------------------
    # CHECK: hfiaaSurcharge
    # ------------------------------------------------------------------
    print("\n--- HFIAA SURCHARGE ---")
    print("No check performed: already captured in the policyCost variable.")

    # ------------------------------------------------------------------
    # CHECK: houseOfWorshipIndicator
    # Filter level: (1)-(4)
    # ------------------------------------------------------------------
    print("\n--- HOUSE OF WORSHIP INDICATOR ---")
    print(con.execute(f"""
        SELECT houseOfWorshipIndicator, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {base_filter}
        AND agricultureStructureIndicator = false
        AND condominiumCoverageTypeCode = 'N'
        AND construction = false
        GROUP BY houseOfWorshipIndicator ORDER BY count DESC
    """).df().to_string(index=False))
    # 36 entries with houseOfWorshipIndicator = true excluded in 03_nfip_filters_applied.py.
    # Generates: FILTER 5

    # ------------------------------------------------------------------
    # CHECK: locationOfContents
    # ------------------------------------------------------------------
    print("\n--- LOCATION OF CONTENTS ---")
    print("No check performed: analysis focuses on building insurance coverage.")

    # ------------------------------------------------------------------
    # CHECK: lowestAdjacentGrade
    # ------------------------------------------------------------------
    print("\n--- LOWEST ADJACENT GRADE ---")
    print("No check performed: effect already incorporated into the premium calculation.")

    # ------------------------------------------------------------------
    # CHECK: lowestFloorElevation
    # ------------------------------------------------------------------
    print("\n--- LOWEST FLOOR ELEVATION ---")
    print("No check performed: influence already embedded in the premium calculation.")

    # ------------------------------------------------------------------
    # CHECK: nonProfitIndicator
    # Filter level: (1)-(5)
    # ------------------------------------------------------------------
    print("\n--- NON-PROFIT INDICATOR ---")
    print(con.execute(f"""
        SELECT nonProfitIndicator, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {base_filter}
        AND agricultureStructureIndicator = false
        AND condominiumCoverageTypeCode = 'N'
        AND construction = false
        AND houseOfWorshipIndicator = false
        GROUP BY nonProfitIndicator ORDER BY count DESC
    """).df().to_string(index=False))
    # 10,282 non-profit entries excluded in 03_nfip_filters_applied.py.
    # Generates: FILTER 6

    # ------------------------------------------------------------------
    # CHECK: numberOfFloorsInInsuredBuilding
    # Filter level: (1)-(6)
    # ------------------------------------------------------------------
    print("\n--- NUMBER OF FLOORS IN INSURED BUILDING ---")
    print(con.execute(f"""
        SELECT numberOfFloorsInInsuredBuilding, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {base_filter}
        AND agricultureStructureIndicator = false
        AND condominiumCoverageTypeCode = 'N'
        AND construction = false
        AND houseOfWorshipIndicator = false
        AND nonProfitIndicator = false
        GROUP BY numberOfFloorsInInsuredBuilding ORDER BY count DESC
    """).df().to_string(index=False))

    print(con.execute(f"""
        SELECT occupancyType, COUNT(*) AS count
        FROM read_parquet('{nfip_path}')
        {base_filter}
        AND agricultureStructureIndicator = false
        AND condominiumCoverageTypeCode = 'N'
        AND construction = false
        AND houseOfWorshipIndicator = false
        AND nonProfitIndicator = false
        AND numberOfFloorsInInsuredBuilding = {MOBILE_HOME_FLOOR_CODE}
        GROUP BY occupancyType ORDER BY count DESC
    """).df().to_string(index=False))
    # BASE_FILTER excludes occupancyType = 1 AND floors = 5 (mobile homes).
    # 5 remaining entries with occupancyType = 11 and floors = 5 excluded
    # in 03_nfip_filters_applied.py. Generates: FILTER 7

    # ------------------------------------------------------------------
    # CHECK: obstructionType
    # ------------------------------------------------------------------
    print("\n--- OBSTRUCTION TYPE ---")
    print("No check performed: technical building characteristic not relevant for this analysis.")

    # ------------------------------------------------------------------
    # CHECK: originalConstructionDate
    # ------------------------------------------------------------------
    print("\n--- ORIGINAL CONSTRUCTION DATE ---")
    print("No check performed: already captured by postFirmConstructionIndicator.")

    # ------------------------------------------------------------------
    # CHECK: originalNBDate
    # ------------------------------------------------------------------
    print("\n--- ORIGINAL NB DATE ---")
    print("No check performed: temporal dimension already captured by policyEffectiveDate / policyTerminationDate.")

    # ------------------------------------------------------------------
    # CHECK: policyCount
    # Filter level: (1)-(7)
    # ------------------------------------------------------------------
    print("\n--- POLICY COUNT ---")
    print(con.execute(f"""
        SELECT policyCount, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {base_filter}
        AND agricultureStructureIndicator = false
        AND condominiumCoverageTypeCode = 'N'
        AND construction = false
        AND houseOfWorshipIndicator = false
        AND nonProfitIndicator = false
        AND numberOfFloorsInInsuredBuilding NOT IN ({MOBILE_HOME_FLOOR_CODE})
        GROUP BY policyCount ORDER BY count DESC
    """).df().to_string(index=False))
    # After SFH pre-filtering, policyCount = 1 for all entries. No additional filter needed.

    # ------------------------------------------------------------------
    # CHECK: policyTermIndicator
    # Filter level: (1)-(7)
    # ------------------------------------------------------------------
    print("\n--- POLICY TERM INDICATOR ---")
    print(con.execute(f"""
        SELECT policyTermIndicator, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {base_filter}
        AND agricultureStructureIndicator = false
        AND condominiumCoverageTypeCode = 'N'
        AND construction = false
        AND houseOfWorshipIndicator = false
        AND nonProfitIndicator = false
        AND numberOfFloorsInInsuredBuilding NOT IN ({MOBILE_HOME_FLOOR_CODE})
        GROUP BY policyTermIndicator ORDER BY count DESC
    """).df().to_string(index=False))
    # 190 entries with non-standard policy term excluded. Generates: FILTER 8

    # ------------------------------------------------------------------
    # CHECK: primaryResidenceIndicator
    # Filter level: (1)-(8)
    # ------------------------------------------------------------------
    print("\n--- PRIMARY RESIDENCE INDICATOR ---")
    print(con.execute(f"""
        SELECT primaryResidenceIndicator, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {base_filter}
        AND agricultureStructureIndicator = false
        AND condominiumCoverageTypeCode = 'N'
        AND construction = false
        AND houseOfWorshipIndicator = false
        AND nonProfitIndicator = false
        AND numberOfFloorsInInsuredBuilding NOT IN ({MOBILE_HOME_FLOOR_CODE})
        AND policyTermIndicator = 1
        GROUP BY primaryResidenceIndicator ORDER BY count DESC
    """).df().to_string(index=False))
    # 15.94% non-primary residences excluded. Generates: FILTER 9

    # ------------------------------------------------------------------
    # CHECK: regularEmergencyProgramIndicator
    # Filter level: (1)-(9)
    # ------------------------------------------------------------------
    print("\n--- REGULAR EMERGENCY PROGRAM INDICATOR ---")
    print(con.execute(f"""
        SELECT regularEmergencyProgramIndicator, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {base_filter}
        AND agricultureStructureIndicator = false
        AND condominiumCoverageTypeCode = 'N'
        AND construction = false
        AND houseOfWorshipIndicator = false
        AND nonProfitIndicator = false
        AND numberOfFloorsInInsuredBuilding NOT IN ({MOBILE_HOME_FLOOR_CODE})
        AND policyTermIndicator = 1
        AND primaryResidenceIndicator = true
        GROUP BY regularEmergencyProgramIndicator ORDER BY count DESC
    """).df().to_string(index=False))
    # Generates: FILTER 10

    # ------------------------------------------------------------------
    # CHECK: smallBusinessIndicatorBuilding
    # Filter level: (1)-(10)
    # ------------------------------------------------------------------
    print("\n--- SMALL BUSINESS INDICATOR BUILDING ---")
    print(con.execute(f"""
        SELECT smallBusinessIndicatorBuilding, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {base_filter}
        AND agricultureStructureIndicator = false
        AND condominiumCoverageTypeCode = 'N'
        AND construction = false
        AND houseOfWorshipIndicator = false
        AND nonProfitIndicator = false
        AND numberOfFloorsInInsuredBuilding NOT IN ({MOBILE_HOME_FLOOR_CODE})
        AND policyTermIndicator = 1
        AND primaryResidenceIndicator = true
        AND regularEmergencyProgramIndicator = 'R'
        GROUP BY smallBusinessIndicatorBuilding ORDER BY count DESC
    """).df().to_string(index=False))
    # Generates: FILTER 11

    # ------------------------------------------------------------------
    # CHECK: buildingDescriptionCode
    # Filter level: (1)-(11)
    # ------------------------------------------------------------------
    print("\n--- BUILDING DESCRIPTION CODE ---")
    print(con.execute(f"""
        SELECT buildingDescriptionCode, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {base_filter}
        AND agricultureStructureIndicator = false
        AND condominiumCoverageTypeCode = 'N'
        AND construction = false
        AND houseOfWorshipIndicator = false
        AND nonProfitIndicator = false
        AND numberOfFloorsInInsuredBuilding NOT IN ({MOBILE_HOME_FLOOR_CODE})
        AND policyTermIndicator = 1
        AND primaryResidenceIndicator = true
        AND regularEmergencyProgramIndicator = 'R'
        AND smallBusinessIndicatorBuilding = false
        GROUP BY buildingDescriptionCode ORDER BY count DESC
    """).df().to_string(index=False))
    # Only codes 1 (Main House), 20 (Townhouse/Rowhouse), and 0 retained.
    # Generates: FILTER 12

    # ------------------------------------------------------------------
    # CHECK: insuranceToValueCode
    # ------------------------------------------------------------------
    print("\n--- INSURANCE TO VALUE CODE ---")
    print("No check performed: coverage ratio is computed directly from "
          "buildingReplacementCost and totalBuildingInsuranceCoverage.")

    # ------------------------------------------------------------------
    # CHECK: postFIRMVZoneIndicator
    # ------------------------------------------------------------------
    print("\n--- POST-FIRM V-ZONE INDICATOR ---")
    print("No check performed: relates to coastal velocity flood zones; "
          "not directly relevant for the affordability analysis.")

    # ------------------------------------------------------------------
    # CHECK: waitingPeriodType
    # ------------------------------------------------------------------
    print("\n--- WAITING PERIOD TYPE ---")
    print("No check performed: primarily administrative; "
          "does not directly influence affordability outcomes.")

    # ------------------------------------------------------------------
    # CHECK: endorsementEffectiveDate
    # ------------------------------------------------------------------
    print("\n--- ENDORSEMENT EFFECTIVE DATE ---")
    print("No check performed: endorsement changes are not documented separately; "
          "the analysis considers current observed policy characteristics.")

    # ------------------------------------------------------------------
    # CHECK: propertyPurchaseDate
    # ------------------------------------------------------------------
    print("\n--- PROPERTY PURCHASE DATE ---")
    print("No check performed: not directly relevant for the affordability analysis.")

    # ------------------------------------------------------------------
    # CHECK: rentalPropertyIndicator
    # Filter level: (1)-(12)
    # ------------------------------------------------------------------
    print("\n--- RENTAL PROPERTY INDICATOR ---")
    print(con.execute(f"""
        SELECT rentalPropertyIndicator, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {base_filter}
        AND agricultureStructureIndicator = false
        AND condominiumCoverageTypeCode = 'N'
        AND construction = false
        AND houseOfWorshipIndicator = false
        AND nonProfitIndicator = false
        AND numberOfFloorsInInsuredBuilding NOT IN ({MOBILE_HOME_FLOOR_CODE})
        AND policyTermIndicator = 1
        AND primaryResidenceIndicator = true
        AND regularEmergencyProgramIndicator = 'R'
        AND smallBusinessIndicatorBuilding = false
        AND buildingDescriptionCode IN (1, 20, 0)
        GROUP BY rentalPropertyIndicator ORDER BY count DESC
    """).df().to_string(index=False))
    # 18,141 rental property entries excluded. Generates: FILTER 13

    # ------------------------------------------------------------------
    # CHECK: tenantIndicator
    # Filter level: (1)-(13)
    # ------------------------------------------------------------------
    print("\n--- TENANT INDICATOR ---")
    print(con.execute(f"""
        SELECT tenantIndicator, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {base_filter}
        AND agricultureStructureIndicator = false
        AND condominiumCoverageTypeCode = 'N'
        AND construction = false
        AND houseOfWorshipIndicator = false
        AND nonProfitIndicator = false
        AND numberOfFloorsInInsuredBuilding NOT IN ({MOBILE_HOME_FLOOR_CODE})
        AND policyTermIndicator = 1
        AND primaryResidenceIndicator = true
        AND regularEmergencyProgramIndicator = 'R'
        AND smallBusinessIndicatorBuilding = false
        AND buildingDescriptionCode IN (1, 20, 0)
        AND rentalPropertyIndicator = false
        GROUP BY tenantIndicator ORDER BY count DESC
    """).df().to_string(index=False))
    # 3,130 tenant entries excluded. Generates: FILTER 14

    # ------------------------------------------------------------------
    # CHECK: stateOwnedIndicator
    # Filter level: (1)-(14)
    # ------------------------------------------------------------------
    print("\n--- STATE OWNED INDICATOR ---")
    print(con.execute(f"""
        SELECT stateOwnedIndicator, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {base_filter}
        AND agricultureStructureIndicator = false
        AND condominiumCoverageTypeCode = 'N'
        AND construction = false
        AND houseOfWorshipIndicator = false
        AND nonProfitIndicator = false
        AND numberOfFloorsInInsuredBuilding NOT IN ({MOBILE_HOME_FLOOR_CODE})
        AND policyTermIndicator = 1
        AND primaryResidenceIndicator = true
        AND regularEmergencyProgramIndicator = 'R'
        AND smallBusinessIndicatorBuilding = false
        AND buildingDescriptionCode IN (1, 20, 0)
        AND rentalPropertyIndicator = false
        AND tenantIndicator = false
        GROUP BY stateOwnedIndicator ORDER BY count DESC
    """).df().to_string(index=False))
    # 655 state-owned building entries excluded. Generates: FILTER 15

    # ------------------------------------------------------------------
    # CHECK: nfipCommunityNumberCurrent
    # ------------------------------------------------------------------
    print("\n--- NFIP COMMUNITY NUMBER CURRENT ---")
    print("No check performed: analysis uses nfipRatedCommunityNumber, "
          "which reflects the community identifier used for the actual premium calculation.")

    # ------------------------------------------------------------------
    # CHECK: nfipCommunityName
    # ------------------------------------------------------------------
    print("\n--- NFIP COMMUNITY NAME ---")
    print("No check performed: community identification already captured "
          "through nfipRatedCommunityNumber.")

    # ------------------------------------------------------------------
    # CHECK: programTypeIndicator  (verification step)
    # Filter level: (1)-(15)
    # ------------------------------------------------------------------
    print("\n--- PROGRAM TYPE INDICATOR ---")
    print(con.execute(f"""
        SELECT programTypeIndicator, COUNT(*) AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
        FROM read_parquet('{nfip_path}')
        {base_filter}
        AND agricultureStructureIndicator = false
        AND condominiumCoverageTypeCode = 'N'
        AND construction = false
        AND houseOfWorshipIndicator = false
        AND nonProfitIndicator = false
        AND numberOfFloorsInInsuredBuilding NOT IN ({MOBILE_HOME_FLOOR_CODE})
        AND policyTermIndicator = 1
        AND primaryResidenceIndicator = true
        AND regularEmergencyProgramIndicator = 'R'
        AND smallBusinessIndicatorBuilding = false
        AND buildingDescriptionCode IN (1, 20, 0)
        AND rentalPropertyIndicator = false
        AND tenantIndicator = false
        AND stateOwnedIndicator = false
        GROUP BY programTypeIndicator ORDER BY count DESC
    """).df().to_string(index=False))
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
        ("latitude / longitude", "geographic identification is conducted at the census-tract level"),
    ]:
        print(f"\n--- {var.upper()} ---")
        print(f"No check performed: {reason}.")

    print("\nAll non-loaded variables checked.")


def main() -> None:
    """Entry point: set up DuckDB connection and run all exploratory checks."""
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    print("Setup complete.")
    run_checks(con, NFIP_PATH)


if __name__ == "__main__":
    main()