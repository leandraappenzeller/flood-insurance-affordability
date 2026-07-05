"""
00_NFIP_DATA_LOAD.PY — Filter and store NFIP data
==================================================
INPUT:  FimaNfipPoliciesV2.parquet (raw NFIP dataset, 71,194,889 records)
OUTPUT: nfip_sfh_primary.parquet (pre-filtered dataset, ~9.3M records)

Applies two structural pre-filters before the iterative quality checks
in 01_nfip_explore.py and 02_nfip_quality_check.py:
  (1) occupancyType IN (1, 11): single-family residences only
  (2) Policies in force during 2023 and/or 2024

All further filters — motivated by findings in 01_nfip_explore.py and
02_nfip_quality_check.py — are applied in 03_nfip_filters_applied.py.
"""

# =============================================================
# IMPORTS
# =============================================================
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import NFIP_PATH, PROCESSED_DATA_DIR, YEARS, OCCUPANCY_TYPE

import duckdb

# =============================================================
# CONSTANTS
# =============================================================
# Mobile-home floor code under pre-RR2.0 occupancyType = 1 coding
MOBILE_HOME_FLOOR_CODE = 5
# Analysis window boundaries (derived from config for single source of truth)
ANALYSIS_YEAR_MIN = min(YEARS)
ANALYSIS_YEAR_MAX = max(YEARS)
# SQL-ready occupancyType list, e.g. "1, 11" (derived from config)
OCCUPANCY_TYPE_SQL = ", ".join(str(code) for code in OCCUPANCY_TYPE)


def load_and_filter(nfip_path: str, output_path: str) -> int:
    """
    Apply structural pre-filters to the raw NFIP parquet file and write
    the result to *output_path*.

    Parameters
    ----------
    nfip_path : str
        Absolute path to the raw parquet file (FimaNfipPoliciesV2.parquet).
    output_path : str
        Destination path for the pre-filtered parquet output.

    Returns
    -------
    int
        Number of records in the pre-filtered output.
    """
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")

    print(f"Reading from: {nfip_path}")

    query = f"""
    SELECT
        -- Sample Definition (pre-filter variables — loaded for verification only)
        occupancyType,
        policyEffectiveDate,
        policyTerminationDate,

        -- Identification & Geography
        id,
        censusTract,
        countyCode,
        propertyState,
        reportedZipCode,
        nfipRatedCommunityNumber,

        -- Premium & Coverage
        policyCost,
        totalBuildingInsuranceCoverage,
        totalContentsInsuranceCoverage,
        buildingReplacementCost,
        buildingDeductibleCode,
        contentsDeductibleCode,

        -- Temporal
        cancellationDateOfFloodPolicy,

        -- Risk & Zone
        ratedFloodZone,
        floodZoneCurrent,
        crsClassCode,

        -- Control Variables
        postFIRMConstructionIndicator,
        elevatedBuildingIndicator,
        floodproofedIndicator,
        mandatoryPurchaseFlag,
        grandfatheringTypeCode,
        subsidizedRateType,
        rateMethod,
        rolloverTransferCode,
        disasterAssistanceCoverageRequiredCode,
        cancellationVoidanceReasonCode,
        communityProbationSurcharge

    FROM read_parquet('{nfip_path}')

    -- PRE-FILTER 1: Single-family residences only.
    -- occupancyType = 1:  pre-RR2.0 SFH code (also covers mobile homes under old coding)
    -- occupancyType = 11: post-RR2.0 explicit SFH code
    WHERE occupancyType IN ({OCCUPANCY_TYPE_SQL})

    -- Mobile home exclusion under legacy occupancyType = 1:
    -- FEMA used numberOfFloorsInInsuredBuilding = {MOBILE_HOME_FLOOR_CODE} as a proxy
    -- for mobile homes under the pre-RR2.0 coding system.
    AND NOT (occupancyType = 1 AND numberOfFloorsInInsuredBuilding = {MOBILE_HOME_FLOOR_CODE})

    -- PRE-FILTER 2: Policies in force during {ANALYSIS_YEAR_MIN} and/or {ANALYSIS_YEAR_MAX}.
    -- A policy is "in force" if it was active at any point during the calendar year,
    -- i.e. effective before year-end AND terminating after year-start.
    AND (
        (policyEffectiveDate <= '{ANALYSIS_YEAR_MIN}-12-31'
            AND policyTerminationDate >= '{ANALYSIS_YEAR_MIN}-01-01')
        OR
        (policyEffectiveDate <= '{ANALYSIS_YEAR_MAX}-12-31'
            AND policyTerminationDate >= '{ANALYSIS_YEAR_MAX}-01-01')
    )
    """

    df = con.execute(query).df()
    print(f"Loaded {len(df):,} records")
    print(df.head())

    df.to_parquet(output_path, index=False)
    print(f"Saved to: {output_path}")

    # --- Record count summary ---
    count_query = f"SELECT COUNT(*) FROM read_parquet('{nfip_path}')"
    row = con.execute(count_query).fetchone()
    if row is None:
        raise RuntimeError("COUNT(*) query returned no rows — check nfip_path.")
    total: int = row[0]
    filtered = len(df)
    print(f"\nRecord count summary:")
    print(f"  Total raw records:     {total:>15,}")
    print(f"  After pre-filters:     {filtered:>15,}")
    print(f"  Removed:               {total - filtered:>15,} "
          f"({100 * (total - filtered) / total:.1f}%)")

    return filtered


def main() -> None:
    """Entry point: resolve paths and run the load-and-filter pipeline."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.makedirs(os.path.join(base_dir, PROCESSED_DATA_DIR), exist_ok=True)
    output_path = os.path.join(base_dir, PROCESSED_DATA_DIR, "nfip_sfh_primary.parquet")

    print("Script started.")
    try:
        load_and_filter(NFIP_PATH, output_path)
    except Exception as e:
        print(f"ERROR: {e}")
        raise
    print("Script finished.")


if __name__ == "__main__":
    main()

