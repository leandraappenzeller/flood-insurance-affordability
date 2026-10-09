"""02_nfip_quality_check.py - quality checks on the pre-filtered NFIP extract

PURPOSE   EVIDENCE ONLY: variable-by-variable checks (nulls, invalid values,
          implausible entries) on 00's output, printed; the findings motivate
          03's filters 1-12. Writes no artefact and no manifest; nothing reads
          it.
INPUTS    data/processed/nfip_sfh_primary.parquet  <- 00
            check_policy_cost also re-reads the raw extract (config.NFIP_PATH)
OUTPUTS   (no file of the repository tree)
            prints only; log output/logs/nfip_quality_check.log
RUN       python src/02_nfip_quality_check.py [--allow-dirty] [--force]
CONTENTS   1 IMPORTS                                 (imports)
           2 PROVENANCE                              LOG_PATH
           3 CONSTANTS                               NFIP_FOUNDING_YEAR
           4 CHECK FUNCTIONS                         check_occupancy_type
           5 MAIN                                    main
CONTRACT  Mirrors 00's pre-filter (the window condition is licensed here by
          tests/test_in_force_single_definition.py). MOBILE_HOME_FLOOR_CODE is
          a copy (F-66).
REGISTER  F-66

Performs variable-by-variable quality checks on the variables loaded in
00_nfip_data_load.py. Checks cover null values, invalid values, and
implausible entries. Findings motivate iterative filter additions in
03_nfip_filters_applied.py.

The pre-filtered dataset reflects two structural filters only:
  (1) occupancyType IN (1, 11): single-family residences
  (2) Policies in force during 2023 and/or 2024

Checks follow the variable order of the SELECT block in 00_nfip_data_load.py.
Please make sure to run 00_nfip_data_load.py before this script.
Each section is self-contained and can be run independently.
"""

# #####################################################################
# 1  IMPORTS
# #####################################################################
import argparse
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import NFIP_PATH, PROCESSED_DATA_DIR

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# The neutral provenance layer - files, hashes, git, console.
import core_io

# The NFIP schema layer: the one deductible code -> USD table (F-125).
import nfip_universes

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
# NO MANIFEST, for the same reason as 01: this stage writes no artefact, so
# a manifest would record an empty outputs list. It DOES get the staleness
# guard, which 01 does not need: it reads nfip_sfh_primary.parquet, a
# repository artefact that 00 produces, and a quality check run against a
# superseded pre-filter describes a sample that no longer exists.
LOG_PATH: str = os.path.join("output", "logs", "nfip_quality_check.log")



def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """The pre-filtered extract this stage checks, and the raw file behind it.

    *base_dir* is the repository root. Returns one StageInput:
    data/processed/nfip_sfh_primary.parquet, produced by 00 and derived from the
    raw extract (NFIP_PATH), which the staleness guard compares it against."""
    proc = os.path.join(base_dir, PROCESSED_DATA_DIR)
    return [core_io.StageInput(
        path=os.path.join(proc, core_io.NFIP_PRIMARY_FILENAME),
        produced_by="00_nfip_data_load.py",
        depends_on=(NFIP_PATH,))]
import numpy as np
import pandas as pd

# #####################################################################
# 3  CONSTANTS
# #####################################################################
# NFIP inception year — lower bound for plausibility checks on policy dates
NFIP_FOUNDING_YEAR = 1968
# Maximum plausible annual policy duration in days (366 = leap year tolerance)
MAX_POLICY_DURATION_DAYS = 366
# NFIP maximum building coverage for SFH
NFIP_MAX_BUILDING_COVERAGE = nfip_universes.NFIP_MAX_BUILDING_COVERAGE_USD
# NFIP maximum contents coverage for residential policies
NFIP_MAX_CONTENTS_COVERAGE = nfip_universes.NFIP_MAX_CONTENTS_COVERAGE_USD
# Analysis window (derived from config to keep a single source of truth)
ANALYSIS_YEAR_MIN = min(YEARS)
ANALYSIS_YEAR_MAX = max(YEARS)
# CRS class valid range (1 = highest discount, 10 = no participation)
CRS_CLASS_MIN = 1
CRS_CLASS_MAX = 10
# Mobile-home floor code under pre-RR2.0 occupancyType = 1 coding
MOBILE_HOME_FLOOR_CODE = 5

# #####################################################################
# 4  CHECK FUNCTIONS
# #####################################################################

def check_occupancy_type(df: pd.DataFrame) -> None:
    """Verify that occupancyType contains only values 1 and 11 after pre-filtering.

    *df* is the pre-filtered extract (nfip_sfh_primary.parquet, one row per policy record).
    Prints the null count, the value distribution and the share rated by
    the Rating Engine per value; returns nothing."""
    print("\n--- OCCUPANCY TYPE CHECK ---")
    missing = df['occupancyType'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    print("\nValue distribution:")
    print(df['occupancyType'].value_counts(dropna=False).sort_index())

    print("\nRatingEngine share by occupancyType:")
    print(df.groupby('occupancyType')['rateMethod'].apply(
        lambda x: round(100 * (x == 'RatingEngine').sum() / len(x), 1)
    ).rename('pct_RatingEngine'))
    # No anomalies expected.


def check_policy_effective_date(df: pd.DataFrame) -> None:
    """
    Verify date range and detect implausible entries.
    Finding motivates Filter 1 in 03_nfip_filters_applied.py.
    """
    print("\n--- POLICY EFFECTIVE DATE CHECK ---")
    missing = df['policyEffectiveDate'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    print("\nDistribution by year:")
    print(df['policyEffectiveDate'].dt.year.value_counts().sort_index())

    implausible = df[
        (df['policyEffectiveDate'].dt.year < NFIP_FOUNDING_YEAR) |
        (df['policyEffectiveDate'].dt.year > ANALYSIS_YEAR_MAX)
    ]
    print(f"\nImplausible dates (before {NFIP_FOUNDING_YEAR} or after "
          f"{ANALYSIS_YEAR_MAX}): {len(implausible):,}")
    # 14 entries in 2021 — outside analysis window; eliminated in Filter 1.


def check_policy_termination_date(df: pd.DataFrame) -> None:
    """
    Check for invalid termination dates and overlong policy durations.
    Finding motivates Filter 2.
    """
    print("\n--- POLICY TERMINATION DATE CHECK ---")
    missing = df['policyTerminationDate'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    print("\nDistribution by year:")
    print(df['policyTerminationDate'].dt.year.value_counts().sort_index())

    invalid_order = df[
        df['policyTerminationDate'].notnull() &
        (df['policyTerminationDate'] < df['policyEffectiveDate'])
    ]
    print(f"\nTermination before effective date: {len(invalid_order):,}")

    valid_dates = df[df['policyTerminationDate'].notnull()].copy()
    valid_dates['duration_days'] = (
        valid_dates['policyTerminationDate'] - valid_dates['policyEffectiveDate']
    ).dt.days

    long_policies = valid_dates[valid_dates['duration_days'] > MAX_POLICY_DURATION_DAYS]
    print(f"Policies > {MAX_POLICY_DURATION_DAYS} days duration: {len(long_policies):,}")
    print("\nDuration distribution for outliers:")
    print(long_policies['duration_days'].value_counts().head(10))
    # 113 policies with duration > 366 days eliminated in Filter 2.


def check_id(df: pd.DataFrame) -> None:
    """Verify uniqueness of the policy ID field.

    *df* is the pre-filtered extract (nfip_sfh_primary.parquet, one row per policy record).
    Prints the null and duplicate counts of id, each with its share of
    records; returns nothing. (The id is regenerated with every OpenFEMA
    release and links no two extracts.)"""
    print("\n--- ID CHECK ---")
    missing = df['id'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")
    duplicates = df['id'].duplicated().sum()
    print(f"Duplicate values: {duplicates:,} ({100 * duplicates / len(df):.2f}%)")
    # No additional filter needed.


def check_census_tract(df: pd.DataFrame) -> None:
    """
    Verify 11-digit FIPS format and detect missing census tract values.
    Finding motivates Filter 3.
    """
    print("\n--- CENSUS TRACT CHECK ---")
    missing_tract = df[df['censusTract'].isnull()]
    print(f"Missing censusTract: {len(missing_tract):,} "
          f"({100 * len(missing_tract) / len(df):.2f}%)")
    print("\nBy state:")
    print(missing_tract['propertyState'].value_counts().head(10))

    non_null = df[df['censusTract'].notnull()]
    invalid_len = non_null[non_null['censusTract'].astype(str).str.len() != 11]
    print(f"\nInvalid length (not 11 digits): {len(invalid_len):,} "
          f"({100 * len(invalid_len) / len(df):.2f}%)")
    # 0.35% missing entries eliminated in Filter 3; no invalid-length entries.


def check_county_code(df: pd.DataFrame) -> None:
    """Check county code completeness and 5-digit format.

    *df* is the pre-filtered extract (nfip_sfh_primary.parquet, one row per policy record).
    Prints the null count, the codes that are not five digits, and how
    many records without a county carry a census tract; returns nothing."""
    print("\n--- COUNTY CODE CHECK ---")
    missing = df['countyCode'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    non_null = df[df['countyCode'].notnull()].copy()
    non_null['county_length'] = non_null['countyCode'].astype(str).str.len()
    invalid = non_null[non_null['county_length'] != 5]
    print(f"Invalid length (not 5 digits): {len(invalid):,} "
          f"({100 * len(invalid) / len(df):.2f}%)")

    missing_county_df = df[df['countyCode'].isnull()]
    has_tract = missing_county_df[missing_county_df['censusTract'].notnull()]
    print(f"\nOf missing countyCode, have censusTract: {len(has_tract):,}")
    print(f"Of missing countyCode, missing censusTract too: "
          f"{len(missing_county_df) - len(has_tract):,}")
    # 23,172 entries with valid censusTract but missing countyCode are retained.


def check_property_state(df: pd.DataFrame) -> None:
    """Verify that all state codes are valid 2-letter US codes.

    *df* is the pre-filtered extract (nfip_sfh_primary.parquet, one row per policy record).
    Prints the null count, the number of distinct codes and every code
    with its record count; returns nothing."""
    print("\n--- PROPERTY STATE CHECK ---")
    missing = df['propertyState'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")
    print(f"\nUnique state codes in dataset: {df['propertyState'].nunique()}")
    print("\nAll state codes in dataset:")
    print(df['propertyState'].value_counts())
    # No anomalies.


def check_zip_code(df: pd.DataFrame) -> None:
    """Verify 5-digit ZIP code format.

    *df* is the pre-filtered extract (nfip_sfh_primary.parquet, one row per policy record).
    Prints the null count of reportedZipCode and the codes that are not
    five characters long; returns nothing."""
    print("\n--- ZIP CODE CHECK ---")
    missing = df['reportedZipCode'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    non_null = df[df['reportedZipCode'].notnull()].copy()
    non_null['zip_length'] = non_null['reportedZipCode'].astype(str).str.len()
    invalid = non_null[non_null['zip_length'] != 5]
    print(f"Invalid length (not 5 digits): {len(invalid):,} "
          f"({100 * len(invalid) / len(df):.2f}%)")
    # 47 invalid entries retained — ZIP code is not a critical analysis variable.


def check_nfip_rated_community_number(df: pd.DataFrame) -> None:
    """
    Check for missing and malformed community numbers.
    Finding motivates Filter 4.
    """
    print("\n--- NFIP RATED COMMUNITY NUMBER CHECK ---")
    missing = df['nfipRatedCommunityNumber'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    non_null = df[df['nfipRatedCommunityNumber'].notnull()]
    community_str = non_null['nfipRatedCommunityNumber'].astype(str)

    print("\nDistribution of community number lengths:")
    print(community_str.str.len().value_counts().sort_index())

    valid_format = community_str.str.match(r'^\d{6}[A-Z]?$')
    invalid = non_null[~valid_format]
    print(f"\nInvalid format: {len(invalid):,} ({100 * len(invalid) / len(df):.2f}%)")
    if len(invalid) > 0:
        print("\nExamples of invalid values:")
        print(invalid['nfipRatedCommunityNumber'].value_counts().head(10))
    # 35 missing values eliminated in Filter 4 (required for CRS matching).


def check_policy_cost(df: pd.DataFrame, con: duckdb.DuckDBPyConnection,
                      nfip_path: str) -> None:
    """
    Compare policyCost against totalInsurancePremiumOfThePolicy and detect
    zero/negative entries.
    Finding motivates Filter 5.

    *df* is the pre-filtered extract; *con* an open DuckDB connection and
    *nfip_path* the raw extract, which carries totalInsurancePremiumOfThePolicy.
    Prints the comparison and the zero / negative counts; returns nothing.
    """
    print("\n--- POLICY COST CHECK ---")

    # policyCost = total household out-of-pocket cost (building + contents premium,
    #              fees, and surcharges); not decomposable into building vs. contents
    # totalInsurancePremiumOfThePolicy = net premium before fees
    # policyCost is the correct affordability burden variable (~21% higher on average)
    year_min, year_max = ANALYSIS_YEAR_MIN, ANALYSIS_YEAR_MAX
    diff_query = f"""
        SELECT
            AVG(policyCost - totalInsurancePremiumOfThePolicy),
            MEDIAN(policyCost - totalInsurancePremiumOfThePolicy),
            MIN(policyCost - totalInsurancePremiumOfThePolicy),
            MAX(policyCost - totalInsurancePremiumOfThePolicy),
            COUNT(*) FILTER (WHERE policyCost < totalInsurancePremiumOfThePolicy)
        FROM read_parquet('{nfip_path}')
        WHERE occupancyType IN (1, 11)
        AND NOT (occupancyType = 1 AND numberOfFloorsInInsuredBuilding = {MOBILE_HOME_FLOOR_CODE})
        AND (
            (policyEffectiveDate <= '{year_min}-12-31'
             AND policyTerminationDate >= '{year_min}-01-01')
            OR
            (policyEffectiveDate <= '{year_max}-12-31'
             AND policyTerminationDate >= '{year_max}-01-01')
        )
    """
    row = con.execute(diff_query).fetchone()
    if row is None:
        raise RuntimeError("Policy cost comparison query returned no rows — check nfip_path.")

    print(f"Mean difference (policyCost - totalInsurancePremium): ${row[0]:,.0f}")
    print(f"Median difference:                                    ${row[1]:,.0f}")
    print(f"Min difference:                                       ${row[2]:,.0f}")
    print(f"Max difference:                                       ${row[3]:,.0f}")
    print(f"\npolicyCost < totalInsurancePremium (unexpected): "
          f"{row[4]:,} ({100 * row[4] / len(df):.2f}%)")

    missing = df['policyCost'].isnull().sum()
    print(f"\nNull values: {missing:,} ({100 * missing / len(df):.2f}%)")

    negative = (df['policyCost'] < 0).sum()
    zero     = (df['policyCost'] == 0).sum()
    print(f"Negative values: {negative:,}")
    print(f"Zero values:     {zero:,}")
    print(f"Positive values: {(df['policyCost'] > 0).sum():,}")

    anomalous = df[df['policyCost'] <= 0][
        ['id', 'policyCost', 'rateMethod', 'propertyState', 'policyEffectiveDate']
    ]
    if len(anomalous) > 0:
        print("\nAnomalous entries (zero or negative policyCost):")
        print(anomalous.to_string(index=False))
    # 2 negative + 1 zero entry eliminated in Filter 5.


def check_total_building_coverage(df: pd.DataFrame) -> None:
    """
    Verify building coverage does not exceed NFIP maximum.
    Finding motivates Filter 6.
    """
    print("\n--- TOTAL BUILDING INSURANCE COVERAGE CHECK ---")
    missing = df['totalBuildingInsuranceCoverage'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    negative = (df['totalBuildingInsuranceCoverage'] < 0).sum()
    print(f"Negative values: {negative:,}")

    above_max = df[df['totalBuildingInsuranceCoverage'] > NFIP_MAX_BUILDING_COVERAGE]
    print(f"Above NFIP maximum (${NFIP_MAX_BUILDING_COVERAGE:,}): "
          f"{len(above_max):,} ({100 * len(above_max) / len(df):.2f}%)")
    if len(above_max) > 0:
        print("\nExamples above maximum:")
        print(above_max['totalBuildingInsuranceCoverage'].value_counts().head(10))
    # 94 entries excluded in Filter 6.


def check_total_contents_coverage(df: pd.DataFrame) -> None:
    """
    Verify contents coverage does not exceed NFIP maximum.
    Finding motivates Filter 7.
    """
    print("\n--- TOTAL CONTENTS INSURANCE COVERAGE CHECK ---")
    missing = df['totalContentsInsuranceCoverage'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    negative = (df['totalContentsInsuranceCoverage'] < 0).sum()
    print(f"Negative values: {negative:,}")

    zeros = (df['totalContentsInsuranceCoverage'] == 0).sum()
    print(f"Zero values (no contents coverage purchased): {zeros:,} "
          f"({100 * zeros / len(df):.2f}%)")

    above_max = df[df['totalContentsInsuranceCoverage'] > NFIP_MAX_CONTENTS_COVERAGE]
    print(f"Above NFIP maximum (${NFIP_MAX_CONTENTS_COVERAGE:,}): "
          f"{len(above_max):,} ({100 * len(above_max) / len(df):.2f}%)")
    if len(above_max) > 0:
        print("\nExamples above maximum:")
        print(above_max['totalContentsInsuranceCoverage'].value_counts().head(10))
    # Entries above NFIP maximum excluded in Filter 7.


def check_building_replacement_cost(df: pd.DataFrame) -> None:
    """Inspect null rate and compute coverage ratios for buildingReplacementCost.

    *df* is the pre-filtered extract (nfip_sfh_primary.parquet, one row per policy record).
    Prints the null and zero counts, the share of coverage above
    replacement cost (expected: the USD 250,000 cap), the null rate by
    policy year and in Florida and Arizona; returns nothing."""
    print("\n--- BUILDING REPLACEMENT COST CHECK ---")
    missing = df['buildingReplacementCost'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    zeros = (df['buildingReplacementCost'] == 0).sum()
    print(f"Zero values: {zeros:,} ({100 * zeros / len(df):.2f}%)")

    valid_rc = df[
        (df['buildingReplacementCost'] > 0) &
        (df['totalBuildingInsuranceCoverage'] > 0)
    ].copy()
    valid_rc['coverage_ratio'] = (
        valid_rc['totalBuildingInsuranceCoverage'] / valid_rc['buildingReplacementCost']
    )
    above_one = (valid_rc['coverage_ratio'] > 1.0).sum()
    print(f"Coverage > replacement cost (ratio > 1.0): {above_one:,} "
          f"({100 * above_one / len(valid_rc):.2f}%)")
    # Ratios > 1.0 are structurally expected: NFIP caps SFH coverage at
    # $250,000 regardless of property value.

    print("\nNull rate by policy year:")
    null_by_year = (df[df['buildingReplacementCost'].isnull()]
                    ['policyEffectiveDate'].dt.year.value_counts().sort_index())
    total_by_year = df['policyEffectiveDate'].dt.year.value_counts().sort_index()
    print((null_by_year / total_by_year).mul(100).round(2))

    print("\nFL and AZ null rates:")
    null_by_state = (df[df['buildingReplacementCost'].isnull()]
                     ['propertyState'].value_counts())
    total_by_state = df['propertyState'].value_counts()
    null_rate = (null_by_state / total_by_state).mul(100).round(2)
    for state in ['FL', 'AZ']:
        print(f"  {state}: {null_rate.get(state, 0.0)}%")
    # 22.33% null values; retained for now — filter decision deferred to analysis step.


def check_building_deductible_code(df: pd.DataFrame) -> None:
    """
    Map deductible codes to dollar amounts and flag code H (Group Flood only).
    Finding motivates Filter 8.
    """
    print("\n--- BUILDING DEDUCTIBLE CODE CHECK ---")
    missing = df['buildingDeductibleCode'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    df_work = df.copy()
    df_work['buildingDeductibleAmt'] = (
        df_work['buildingDeductibleCode'].astype(str).map(nfip_universes.DEDUCTIBLE_USD)
    )
    ded_table = (
        df_work.groupby('buildingDeductibleCode', dropna=False)
        .agg(dollar_amount=('buildingDeductibleAmt', 'first'),
             count=('buildingDeductibleCode', 'count'))
        .sort_index()
    )
    ded_table['share_pct'] = (100 * ded_table['count'] / len(df_work)).round(2)
    print("\nDeductible code distribution:")
    print(ded_table.to_string())
    # Code H ($200) is exclusive to Group Flood Insurance Policies (excluded).
    # Generates: Filter 8.


def check_contents_deductible_code(df: pd.DataFrame) -> None:
    """Map contents deductible codes to dollar amounts and flag code H (Group Flood only).

    *df* is the pre-filtered extract (nfip_sfh_primary.parquet, one row per policy record).
    Prints the null count and, per code, its dollar amount
    (nfip_universes.DEDUCTIBLE_USD), record count and share; returns
    nothing."""
    print("\n--- CONTENTS DEDUCTIBLE CODE CHECK ---")
    missing = df['contentsDeductibleCode'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    df_work = df.copy()
    df_work['contentsDeductibleAmt'] = (
        df_work['contentsDeductibleCode'].astype(str).map(nfip_universes.DEDUCTIBLE_USD)
    )
    ded_table = (
        df_work.groupby('contentsDeductibleCode', dropna=False)
        .agg(dollar_amount=('contentsDeductibleAmt', 'first'),
             count=('contentsDeductibleCode', 'count'))
        .sort_index()
    )
    ded_table['share_pct'] = (100 * ded_table['count'] / len(df_work)).round(2)
    print("\nDeductible code distribution:")
    print(ded_table.to_string())
    # Code H ($200) is exclusive to Group Flood Insurance Policies (excluded).


def check_cancellation_date(df: pd.DataFrame) -> None:
    """Check logical consistency of cancellation date against policy period.

    *df* is the pre-filtered extract (nfip_sfh_primary.parquet, one row per policy record).
    Prints the share of cancelled records, the cancellation years and the
    dates outside the policy period; returns nothing."""
    print("\n--- CANCELLATION DATE CHECK ---")
    missing = df['cancellationDateOfFloodPolicy'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    non_null = df[df['cancellationDateOfFloodPolicy'].notnull()]
    print(f"Non-null (cancelled policies): {len(non_null):,} "
          f"({100 * len(non_null) / len(df):.2f}%)")

    print("\nCancellation year distribution:")
    print(non_null['cancellationDateOfFloodPolicy'].dt.year.value_counts().sort_index())

    invalid = non_null[
        (non_null['cancellationDateOfFloodPolicy'] < non_null['policyEffectiveDate']) |
        (non_null['cancellationDateOfFloodPolicy'] > non_null['policyTerminationDate'])
    ]
    print(f"\nCancellation outside policy period: {len(invalid):,} "
          f"({100 * len(invalid) / len(df):.2f}%)")

    has_date = df['cancellationDateOfFloodPolicy'].notnull()
    has_code = df['cancellationVoidanceReasonCode'].notnull()
    print(f"\nHas cancellation date AND reason code: {(has_date & has_code).sum():,}")
    print(f"Has cancellation date BUT NO reason code: {(has_date & ~has_code).sum():,}")
    print(f"Has reason code BUT NO cancellation date: {(~has_date & has_code).sum():,}")
    # Only 3.3% policies cancelled; date/code linkage consistent. No filter applied.


def check_rated_flood_zone(df: pd.DataFrame) -> None:
    """
    Categorise flood zones into risk groups and check for null entries.
    Finding motivates Filter 9.
    """
    print("\n--- RATED FLOOD ZONE CHECK ---")
    missing = df['ratedFloodZone'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    null_zone = df[df['ratedFloodZone'].isnull()]
    has_current = null_zone['floodZoneCurrent'].notnull().sum()
    print(f"Of null ratedFloodZone, have floodZoneCurrent: "
          f"{has_current:,} ({100 * has_current / len(null_zone):.2f}%)")

    z = df['ratedFloodZone'].astype(str)
    conditions = [
        df['ratedFloodZone'].isnull() | (z == 'D'),
        z == 'C',
        z == 'B',
        z == 'X',
        z.str.startswith(('A', 'V')),
    ]
    choices = ['Undetermined', 'Minimal', 'Moderate', 'Moderate/Minimal', 'High (SFHA)']
    df_work = df.copy()
    df_work['flood_zone_category'] = np.select(conditions, choices, default='Unknown')

    print("\nRisk category distribution:")
    print(df_work['flood_zone_category'].value_counts())
    # 318 of 321 null entries have no floodZoneCurrent fallback; excluded in Filter 9.


def check_flood_zone_current(df: pd.DataFrame) -> None:
    """Validate floodZoneCurrent codes and check consistency with ratedFloodZone.

    *df* is the pre-filtered extract (nfip_sfh_primary.parquet, one row per policy record).
    Prints the codes outside the FEMA zone prefixes and how often the
    current zone differs from the rated one; returns nothing."""
    print("\n--- FLOOD ZONE CURRENT CHECK ---")
    missing = df['floodZoneCurrent'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    valid_prefixes = ('A', 'AE', 'AH', 'AHB', 'AO', 'AOB', 'AR', 'ARE', 'ARH',
                      'ARO', 'ARA', 'V', 'VE', 'X', 'B', 'C', 'D')
    non_null = df[df['floodZoneCurrent'].notnull()].copy()
    invalid = non_null[
        ~non_null['floodZoneCurrent'].str.startswith(valid_prefixes, na=False)
    ]
    print(f"Invalid zone codes: {len(invalid):,} ({100 * len(invalid) / len(df):.2f}%)")
    if len(invalid) > 0:
        print(invalid['floodZoneCurrent'].value_counts().head(10))

    both_present = df[df['floodZoneCurrent'].notnull() & df['ratedFloodZone'].notnull()]
    differs = both_present[both_present['floodZoneCurrent'] != both_present['ratedFloodZone']]
    print(f"\nDiffers from ratedFloodZone: {len(differs):,} "
          f"({100 * len(differs) / len(both_present):.2f}%)")

    print("\nTop 5 mismatch combinations:")
    mismatch = (
        differs.groupby(['ratedFloodZone', 'floodZoneCurrent']).size()
        .reset_index(name='count')
        .sort_values('count', ascending=False)
        .head(5)
    )
    mismatch['pct'] = (100 * mismatch['count'] / len(differs)).round(2)
    print(mismatch.to_string(index=False))
    # 19.59% null; variable retained (not critical for main analysis).


def check_crs_class_code(df: pd.DataFrame) -> None:
    """Check CRS class code completeness and validity (classes 1 to 10).

    *df* is the pre-filtered extract (nfip_sfh_primary.parquet, one row per policy record).
    Prints the null rates in Florida and Arizona and the distribution of
    the classes present (NULL = outside the CRS, D-M1); returns nothing."""
    print("\n--- CRS CLASS CODE CHECK ---")
    missing = df[df['crsClassCode'].isnull()]
    print(f"Null values: {len(missing):,} ({100 * len(missing) / len(df):.2f}%)")

    print("\nFL and AZ null rates:")
    null_by_state = df[df['crsClassCode'].isnull()]['propertyState'].value_counts()
    total_by_state = df['propertyState'].value_counts()
    null_rate = (null_by_state / total_by_state).mul(100).round(2)
    for state in ['FL', 'AZ']:
        print(f"  {state}: {null_rate.get(state, 0.0)}%")

    non_null = df[df['crsClassCode'].notnull()]
    invalid = non_null[~non_null['crsClassCode'].between(CRS_CLASS_MIN, CRS_CLASS_MAX)]
    print(f"\nInvalid values (not between {CRS_CLASS_MIN}–{CRS_CLASS_MAX}): "
          f"{len(invalid):,} ({100 * len(invalid) / len(df):.2f}%)")
    if len(invalid) > 0:
        print("\nInvalid value distribution:")
        print(invalid['crsClassCode'].value_counts().head(10))

    print("\nValid value distribution (1–10):")
    print(non_null['crsClassCode'].value_counts().sort_index())
    # ~25% null for RR2.0 policies; retained — null entries linked to 0% CRS discount
    # or excluded in the CRS-specific analysis.


def check_post_firm_indicator(df: pd.DataFrame) -> None:
    """Verify postFIRMConstructionIndicator completeness.

    *df* is the pre-filtered extract (nfip_sfh_primary.parquet, one row per policy record).
    Prints its value distribution, nulls included; returns nothing."""
    print("\n--- POST-FIRM CONSTRUCTION INDICATOR CHECK ---")
    missing = df['postFIRMConstructionIndicator'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")
    print("\nValue distribution:")
    print(df['postFIRMConstructionIndicator'].value_counts(dropna=False))


def check_elevated_building(df: pd.DataFrame) -> None:
    """Verify elevatedBuildingIndicator completeness.

    *df* is the pre-filtered extract (nfip_sfh_primary.parquet, one row per policy record).
    Prints its value distribution, nulls included; returns nothing."""
    print("\n--- ELEVATED BUILDING INDICATOR CHECK ---")
    missing = df['elevatedBuildingIndicator'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")
    print("\nValue distribution:")
    print(df['elevatedBuildingIndicator'].value_counts(dropna=False))


def check_floodproofed_indicator(df: pd.DataFrame) -> None:
    """
    Verify floodproofedIndicator and cross-check mutual exclusivity
    with elevatedBuildingIndicator.
    """
    print("\n--- FLOODPROOFED INDICATOR CHECK ---")
    missing = df['floodproofedIndicator'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")
    print("\nValue distribution:")
    print(df['floodproofedIndicator'].value_counts(dropna=False))

    both_true = df[
        df['floodproofedIndicator'].eq(True) &
        df['elevatedBuildingIndicator'].eq(True)
    ]
    print(f"\nBoth floodproofed AND elevated: {len(both_true):,}")
    # floodproofedIndicator = true very rare (96 policies).


def check_mandatory_purchase_flag(df: pd.DataFrame) -> None:
    """Cross-check mandatory purchase flag against SFHA zone classification.

    *df* is the pre-filtered extract (nfip_sfh_primary.parquet, one row per policy record).
    Prints the flag's distribution and the flag by SFHA (A and V zones)
    against non-SFHA rated zones; returns nothing."""
    print("\n--- MANDATORY PURCHASE FLAG CHECK ---")
    missing = df['mandatoryPurchaseFlag'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")
    print("\nValue distribution:")
    print(df['mandatoryPurchaseFlag'].value_counts(dropna=False))

    high_risk_prefixes = ('A', 'AE', 'AH', 'AHB', 'AO', 'AOB', 'AR', 'V', 'VE')
    df_work = df.copy()
    df_work['is_sfha'] = df_work['ratedFloodZone'].str.startswith(
        high_risk_prefixes, na=False
    )
    print("\nMandatory purchase by flood zone (SFHA vs. non-SFHA):")
    print(pd.crosstab(df_work['is_sfha'], df_work['mandatoryPurchaseFlag'],
                      normalize='index').round(3))


def check_grandfathering_type_code(df: pd.DataFrame) -> None:
    """Analyse grandfathering codes and consistency with rated vs. current flood zone.

    *df* is the pre-filtered extract (nfip_sfh_primary.parquet, one row per policy record).
    Prints the code distribution and, for grandfathered records (codes 2
    and 3), how often the rated zone differs from the current one;
    returns nothing."""
    print("\n--- GRANDFATHERING TYPE CODE CHECK ---")
    missing = df['grandfatheringTypeCode'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")
    print("\nValue distribution:")
    print(df['grandfatheringTypeCode'].value_counts(dropna=False))

    grandfathered = df[df['grandfatheringTypeCode'].isin([2, 3])]
    zone_differs = grandfathered[
        grandfathered['floodZoneCurrent'].notnull() &
        (grandfathered['ratedFloodZone'] != grandfathered['floodZoneCurrent'])
    ]
    print(f"Of grandfathered (code 2+3), zone differs: "
          f"{len(zone_differs):,} ({100 * len(zone_differs) / len(grandfathered):.2f}%)")

    null_fzc = grandfathered['floodZoneCurrent'].isnull().sum()
    print(f"Null floodZoneCurrent among grandfathered (2+3): "
          f"{null_fzc:,} ({100 * null_fzc / len(grandfathered):.2f}%)")
    # 5.41% of grandfathered policies show zone differences; retained as binary
    # control variable (continuous-coverage lock-in effect on CER).


def check_subsidized_rate_type(df: pd.DataFrame) -> None:
    """
    Check subsidizedRateType distribution and flag emergency program entries.
    Finding motivates Filter 10.
    """
    print("\n--- SUBSIDIZED RATE TYPE CHECK ---")
    missing = df['subsidizedRateType'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")
    print("\nValue distribution:")
    print(df['subsidizedRateType'].value_counts(dropna=False))
    # 49 entries with code 'E' (emergency program) excluded in Filter 10.


def check_rate_method(df: pd.DataFrame) -> None:
    """
    Validate rateMethod codes against FEMA-defined set and flag code I.
    Finding motivates Filter 11.
    """
    print("\n--- RATE METHOD CHECK ---")
    missing = df['rateMethod'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    valid_codes = {
        'A': 'Actuarial (Pre-FIRM)',
        'B': 'Pre-FIRM subsidised',
        'C': 'Leased Federal Property',
        'D': 'Pre-FIRM with V-Zone Risk Factor Rating Form',
        'E': 'AR Zone',
        'G': 'Group Flood Insurance Policy',
        'H': 'Indeterminate Risk',
        'I': 'Intermediate Rates (no longer valid — post-2022)',
        'J': 'Newly Mapped',
        'L': 'Low Rise Residential',
        'M': 'Provisional/Actuarial',
        'N': 'Submit-for-Rate',
        'O': 'Old rolled-over/transferred',
        'P': 'Preferred Risk Policy (PRP)',
        'Q': 'PRP - Subsequent renewals',
        'R': 'Newly Mapped into SFHA',
        'S': 'FEMA Special Rates',
        'T': 'Severe Repetitive Loss (invalid post Oct 2013)',
        'W': 'Pre-FIRM with elevation rating (Submit-for-Rate)',
        'RatingEngine': 'Risk Rated (RR2.0)',
    }

    observed = set(df['rateMethod'].dropna().astype(str).unique())
    defined = set(valid_codes.keys())

    print("\nObserved codes covered by FEMA definition:")
    for code in sorted(observed & defined):
        count = (df['rateMethod'].astype(str) == code).sum()
        pct = round(100 * count / len(df), 2)
        print(f"  {code:<15} {valid_codes[code]:<45} {pct}%")

    unexpected = observed - defined
    print("\nObserved codes NOT in FEMA definition:")
    if unexpected:
        for code in sorted(unexpected):
            count = (df['rateMethod'].astype(str) == code).sum()
            print(f"  {code:<15} {100 * count / len(df):.2f}%")
    else:
        print("  None — all observed codes are defined.")

    missing_codes = defined - observed
    print("\nFEMA-defined codes not observed in dataset:")
    if missing_codes:
        for code in sorted(missing_codes):
            print(f"  {code:<15} {valid_codes[code]}")
    else:
        print("  None — all defined codes are present.")

    rr20 = (df['rateMethod'] == 'RatingEngine').sum()
    print(f"\nRR2.0 (RatingEngine): {rr20:,} ({100 * rr20 / len(df):.2f}%)")

    df_work = df.copy()
    df_work['policy_year'] = df_work['policyEffectiveDate'].dt.year
    print("\nRatingEngine share by policy year:")
    print(df_work.groupby('policy_year')['rateMethod'].apply(
        lambda x: round(100 * (x == 'RatingEngine').sum() / len(x), 1)
    ).rename('pct_RatingEngine'))
    # Code I (undefined post-2022) excluded in Filter 11.


def check_rollover_transfer_code(df: pd.DataFrame) -> None:
    """Check for deprecated rollover/transfer codes E and O.

    *df* is the pre-filtered extract (nfip_sfh_primary.parquet, one row per policy record).
    Prints their counts and code O by policy effective date around the
    2022-03-31 cutoff; returns nothing."""
    print("\n--- ROLLOVER TRANSFER CODE CHECK ---")
    missing = df['rolloverTransferCode'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    invalid = df[df['rolloverTransferCode'].isin(['E', 'O'])]
    print(f"\nInvalid/deprecated codes (E, O): {len(invalid):,}")
    if len(invalid) > 0:
        print(invalid['rolloverTransferCode'].value_counts())

    code_o = df[df['rolloverTransferCode'] == 'O'].copy()
    print("Code O by policy effective date:")
    cutoff = '2022-03-31'
    print(f"  Effective before {cutoff}: "
          f"{(code_o['policyEffectiveDate'] < cutoff).sum():,}")
    print(f"  Effective on/after {cutoff}: "
          f"{(code_o['policyEffectiveDate'] >= cutoff).sum():,}")
    # 8,942 policies with code O pre-date the March 2022 cutoff and are retained.


def check_disaster_assistance_code(df: pd.DataFrame) -> None:
    """
    Validate disasterAssistanceCoverageRequiredCode and flag undefined code 3.
    Finding motivates Filter 12.
    """
    print("\n--- DISASTER ASSISTANCE COVERAGE REQUIRED CODE CHECK ---")
    missing = df['disasterAssistanceCoverageRequiredCode'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")
    print("\nValue distribution:")
    print(df['disasterAssistanceCoverageRequiredCode'].value_counts(dropna=False).sort_index())

    # Code 4 (HHS) was canceled October 1, 2009
    invalid = df[df['disasterAssistanceCoverageRequiredCode'] == 4]
    print(f"\nDeprecated code 4 (HHS, canceled 2009): {len(invalid):,}")
    # Code 4 absent (consistent with expectations).
    # 28 entries with undefined code 3 excluded in Filter 12.


def check_cancellation_voidance_reason_code(df: pd.DataFrame) -> None:
    """
    Validate cancellationVoidanceReasonCode against FEMA definitions and
    identify affordability-relevant cancellation codes.
    """
    print("\n--- CANCELLATION VOIDANCE REASON CODE CHECK ---")
    missing = df['cancellationVoidanceReasonCode'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    valid_codes = {
        '01': 'Building Sold or Removed',
        '02': 'Contents Sold or Removed',
        '03': 'Policy Canceled and Rewritten for Common Expiration Date',
        '04': 'Duplicate Policies (NFIP)',
        '05': 'Non-Payment',
        '06': 'Ineligible Risk',
        '08': 'No Insurable Interest',
        '09': 'PMR or LOMR with Lender Release',
        '10': 'Closed Basin Lake (ineligible)',
        '16': 'FEMA Letter of Determination with Lender Release',
        '17': 'Duplicate Policy from Source Other than NFIP (Legacy)',
        '20': 'LOMA with Lender Release',
        '21': 'SRL Written with Incorrect Insurer',
        '22': 'Cancel/Rewrite Due to Misrating',
        '23': 'Fraud',
        '24': 'Cancel/Rewrite to PRP after Map Revision',
        '25': 'Cancel/Rewrite to Process HFIAA Refund',
        '26': 'Duplicate Policy from Source Other than NFIP',
        '27': 'Property becomes ineligible during policy term (post 10/1/2021)',
        '28': 'Insurance no longer required by lender (post 10/1/2021)',
        '29': 'Building altered and no longer eligible (post 10/1/2021)',
        '30': 'Insufficient premium to retain coverage (post 10/1/2021)',
        '45': 'Condominium Unit covered by Dwelling Policy and RCBAP',
        '50': 'Policy Required by Mortgagee in Error',
        '52': 'Mortgage Paid Off',
        '60': 'Voidance Prior to Effective Date',
        '70': 'Voidance Due to Credit Card Error (Legacy)',
        'UN': 'Unknown',
    }

    observed = set(df['cancellationVoidanceReasonCode'].dropna().astype(str).unique())
    defined = set(valid_codes.keys())

    print("\nObserved codes NOT in FEMA definition:")
    unexpected = observed - defined
    if unexpected:
        for code in sorted(unexpected):
            count = (df['cancellationVoidanceReasonCode'].astype(str) == code).sum()
            print(f"  {code:<5} {100 * count / len(df):.2f}%")
    else:
        print("  None — all observed codes are defined.")

    print("\nFEMA-defined codes not observed in dataset:")
    missing_codes = defined - observed
    if missing_codes:
        for code in sorted(missing_codes):
            print(f"  {code:<5} {valid_codes[code]}")
    else:
        print("  None — all defined codes are present.")

    print(f"\nNon-null reason codes:       "
          f"{df['cancellationVoidanceReasonCode'].notnull().sum():,}")
    print(f"Non-null cancellation dates: {df['cancellationDateOfFloodPolicy'].notnull().sum():,}")

    # Affordability-relevant cancellation codes
    # 05 = Non-Payment; 30 = Insufficient premium to retain coverage (post 10/1/2021)
    affordability_codes = ['05', '30']
    aff = df[df['cancellationVoidanceReasonCode'].isin(affordability_codes)]
    non_null_total = df['cancellationVoidanceReasonCode'].notnull().sum()
    print("\nAffordability-relevant cancellations (05, 30):")
    print(aff['cancellationVoidanceReasonCode'].value_counts().sort_index())
    print(f"Total: {len(aff):,} ({100 * len(aff) / non_null_total:.2f}% of non-null entries)")
    # Codes 05 and 30 account for 2.6% of non-null entries.


def check_community_probation_surcharge(df: pd.DataFrame) -> None:
    """
    Check completeness and value distribution of communityProbationSurcharge.

    Flat surcharge applied to policies in communities under CRS probation
    (historically $50; non-zero values are expected to be rare).
    """
    print("\n--- COMMUNITY PROBATION SURCHARGE CHECK ---")
    missing = df['communityProbationSurcharge'].isnull().sum()
    print(f"Null values: {missing:,} ({100 * missing / len(df):.2f}%)")

    print("\nValue distribution:")
    print(df['communityProbationSurcharge'].value_counts(dropna=False).sort_index())

    non_zero = df[df['communityProbationSurcharge'].notnull() &
                   (df['communityProbationSurcharge'] != 0)]
    print(f"\nNon-zero surcharge: {len(non_zero):,} "
          f"({100 * len(non_zero) / len(df):.2f}%)")


# #####################################################################
# 5  MAIN
# #####################################################################

def main(allow_dirty: bool = False, force: bool = False) -> None:
    """
    Entry point: load the pre-filtered dataset and run all variable-level
    quality checks in the order of the SELECT block in 00_nfip_data_load.py.
    """
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    filtered_path = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR, core_io.NFIP_PRIMARY_FILENAME)

    # A quality check on a superseded input reports on a sample that no
    # longer exists, so both guards run before anything is read.
    core_io.require_clean_working_tree(base_dir, allow_dirty,
                                       "02_nfip_quality_check.py")
    _inputs = stage_inputs(base_dir)
    core_io.validate_inputs(_inputs, base_dir)
    core_io.assert_inputs_not_stale(_inputs, base_dir, force,
                                    "02_nfip_quality_check.py")

    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")

    print("Loading filtered dataset...")
    df = con.execute(f"SELECT * FROM read_parquet('{filtered_path}')").df()
    print(f"Loaded {len(df):,} records")

    # --- SAMPLE DEFINING VARIABLES ---
    check_occupancy_type(df)

    # --- DATES ---
    check_policy_effective_date(df)
    check_policy_termination_date(df)

    # --- IDENTIFICATION & GEOGRAPHY ---
    check_id(df)
    check_census_tract(df)
    check_county_code(df)
    check_property_state(df)
    check_zip_code(df)
    check_nfip_rated_community_number(df)

    # --- PREMIUM & COVERAGE ---
    check_policy_cost(df, con, NFIP_PATH)
    check_total_building_coverage(df)
    check_total_contents_coverage(df)
    check_building_replacement_cost(df)
    check_building_deductible_code(df)
    check_contents_deductible_code(df)

    # --- TEMPORAL ---
    check_cancellation_date(df)

    # --- RISK & ZONE ---
    check_rated_flood_zone(df)
    check_flood_zone_current(df)
    check_crs_class_code(df)

    # --- CONTROL VARIABLES ---
    check_post_firm_indicator(df)
    check_elevated_building(df)
    check_floodproofed_indicator(df)
    check_mandatory_purchase_flag(df)
    check_grandfathering_type_code(df)
    check_subsidized_rate_type(df)
    check_rate_method(df)
    check_rollover_transfer_code(df)
    check_disaster_assistance_code(df)
    check_cancellation_voidance_reason_code(df)
    check_community_probation_surcharge(df)

    print("\nQuality check for all loaded variables complete.")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(
        description="Variable-level quality checks on the pre-filtered NFIP data (stage 02).")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. The findings "
                              "printed by such a run correspond to no commit.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though the pre-filtered extract is older than the "
                              "raw file it was derived from.")
    _args = _parser.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
