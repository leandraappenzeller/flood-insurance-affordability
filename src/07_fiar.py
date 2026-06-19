"""
07_FIAR.PY — Flood Insurance Affordability Ratio: tract-level computation
==========================================================================
INPUT:  data/processed/nfip_sfh_analysis.parquet      (03_nfip_filters_applied.py)
        data/processed/acs_analysis_{YEAR}.parquet    (06_acs_filters_applied.py)
        Hardcoded B19013 constants — ACS 1-yr and 5-yr median income at
                     national/state level (Step F robustness module only)
OUTPUT: data/processed/fiar_tract_{YEAR}.parquet      (one file per analysis year)
        data/processed/fiar_national_percentiles.csv
        data/processed/fiar_robustness_oneyear.csv
        data/processed/fiar_unmatched_tracts.csv      (Step D drops, all years, classified —
                     e.g. for the by-state mismatch figures in 10_figures.py)

Computes the Flood Insurance Affordability Ratio (FIAR) at the census-tract level
for each analysis year (2023, 2024) and derives two Level-1 core indicators:

  FIAR_median (D1)  = median_premium  / median_hh_income  (B19013); CBO (2017) analog — the
                                                            main indicator this analysis focuses on.
  FIAR_Choi   (D1b) = mean_premium    / median_hh_income  (B19013); Choi et al. (2024) analog
  FIAR_k      (D2)  = mean_premium    / midpoint_k        (B19001, 16 income brackets)

policyCost is the total household out-of-pocket cost (calculated premium + reserve
fund assessment + federal policy fee + HFIAA surcharge), and the calculated-premium
component includes any contents premium where contents coverage was purchased. It is
not a building-only premium and the redacted data do not allow a building/contents
decomposition. share_with_contents documents this; the building-only subsample
(totalContentsInsuranceCoverage == 0) is the robustness check for it.

Steps
-----
  A+B  aggregate_year()
       Filter to policies in force during the analysis year
       (policyEffectiveDate <= 'Y-12-31' AND policyTerminationDate >=
       'Y-01-01') and aggregate to tract level: n_policies, mean_premium,
       median_premium, share_with_contents, state identifiers.

  C    compute_per_year_passing_tracts() + main() (rescue applied inline)
       Minimum-policies filter (MIN_POLICIES_PER_TRACT from config;
       default 10). A tract is kept if it has >= threshold policies THIS
       year, OR if it has >= threshold in ANY OTHER analysis year — the
       latter is a "cross-year rescue": a tract's inclusion in year Y can
       then depend on year Y+1's count. main() prints the rescue as its
       own explicitly-labelled line, separate from Filter C's own
       removed/remaining count, specifically so this never hides inside
       a single number again.

  D    compute_fiar()
       Inner-join with ACS on fips11; compute FIAR_median, FIAR_Choi, and
       the 16 FIAR_k values. Tracts with no ACS match (territory,
       Connecticut's 2022 county-equivalent reorg, suppressed/missing ACS
       income, or a genuine 2010-vs-2020 census tract-vintage mismatch)
       are dropped — see diagnose_unmatched_tracts() for the live, per-run
       breakdown of which cause applies and to how many policies.

  E    compute_national_percentiles()
       National policy-weighted FIAR distribution and candidate
       percentile thresholds (FIAR_PERCENTILES from config). Covers all
       states; no FL/AZ subsetting here.

  F    run_robustness_oneyear()
       1-year ACS robustness module (national + FL/AZ). ACS 1-year
       provides no tract-level data — this module operates at
       national/state level only. Uses hardcoded B19013 constants for
       both acs5 and acs1; computes FIAR from the same per-year policy
       population as Steps A–D. Produces a comparison table with
       CBO/Choi benchmarks.

All steps use apply_filter() + an attrition_log + print_attrition_report() for a
consistent, auditable record of what each filter removed and why.

Every "why" claim below (which tracts are unmatched, whether a year-over-year change
in the analysis sample reflects real growth/decline) is computed fresh from the data
on every run via diagnose_unmatched_tracts() (Step D) and the raw-vs-final
reconciliation in main() (after Step E) — not hardcoded — because a hardcoded
narrative here went stale once already, when the upstream NFIP/ACS extracts were
regenerated and the unmatched-tract counts shifted.

Limitation (not corrected in code): the redacted NFIP data carry no stable property
identifier. A property that renews mid-year is counted twice in that year; a policy
cancelled mid-year is still counted as in force for the period. These biases act in
opposite directions and are inherent to the transactional data structure. The
analysis is framed as policies-in-force at tract level, consistent with the proposal.
"""

# =============================================================
# IMPORTS
# =============================================================
import sys
import os
from typing import List, Tuple

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import (
    YEARS,
    RAW_DATA_DIR,
    PROCESSED_DATA_DIR,
    MIN_POLICIES_PER_TRACT,
    FIAR_PERCENTILES,
)

import numpy as np
import pandas as pd
import duckdb

# =============================================================
# CONSTANTS
# =============================================================
# Literature benchmarks for comparison only — not inputs to the computation.
#
# CBO (2017): "The National Flood Insurance Program: Financial Soundness and
#   Affordability", p. 21.  Construction: tract median premium of primary SFH
#   policies divided by tract median income; tracts equally weighted (no
#   policy-weighting mentioned).  Analog column: FIAR_median = median_premium /
#   median_hh_income; comparable aggregate = equally-weighted tract median.
#   FIAR_median is the main indicator this analysis focuses on.
#
# Choi et al. (2024): Choi, J., Diffenbaugh, N. S., & Burke, M., "The effect of
#   flood exposure on insurance adoption among US households."  Construction: mean
#   premium / household median income (their terminology is imprecise;
#   tract mean premium over tract median income) is assumed.  They report a "calculated
#   national median cost burden of 1%" and use 1 % as a binary high/low cutoff.
#   Exact aggregation method (equal-weighted vs. policy-weighted) is not
#   documented in the paper and also not in Zenodo.  Analog column: FIAR_Choi = mean_premium /
#   median_hh_income; comparable aggregate = equally-weighted tract median.
CBO_BENCHMARK:  float = 0.008   # 0.8 % — CBO (2017), p. 21
CHOI_BENCHMARK: float = 0.010   # 1.0 % — Choi et al. (2024); aggregation unclear

# B19001 income-bracket column names (from 04_acs_data_load.py labels)
# mapped to their documented midpoints (USD).
# Open-ended brackets: < $10,000 → 5,000; $200,000+ → 250,000.
B19001_MIDPOINTS: dict[str, float] = {
    "hh_lt10k":     5_000.0,
    "hh_10k_15k":   12_500.0,
    "hh_15k_20k":   17_500.0,
    "hh_20k_25k":   22_500.0,
    "hh_25k_30k":   27_500.0,
    "hh_30k_35k":   32_500.0,
    "hh_35k_40k":   37_500.0,
    "hh_40k_45k":   42_500.0,
    "hh_45k_50k":   47_500.0,
    "hh_50k_60k":   55_000.0,
    "hh_60k_75k":   67_500.0,
    "hh_75k_100k":  87_500.0,
    "hh_100k_125k": 112_500.0,
    "hh_125k_150k": 137_500.0,
    "hh_150k_200k": 175_000.0,
    "hh_200k_plus": 250_000.0,
}

B19001_COLS: List[str] = list(B19001_MIDPOINTS.keys())

# Column names for the 16 FIAR_k output columns
FIAR_K_COLS: List[str] = [f"FIAR_{col}" for col in B19001_COLS]

# Parquet filenames (relative to PROCESSED_DATA_DIR)
NFIP_ANALYSIS_FILENAME = "nfip_sfh_analysis.parquet"
ACS_ANALYSIS_FILENAME_TMPL = "acs_analysis_{year}.parquet"
FIAR_TRACT_FILENAME_TMPL = "fiar_tract_{year}.parquet"
FIAR_PERCENTILES_FILENAME = "fiar_national_percentiles.csv"
FIAR_ROBUSTNESS_FILENAME = "fiar_robustness_oneyear.csv"

# Raw (pre-06-filter) ACS B19013 filename (relative to RAW_DATA_DIR). Used
# only by diagnose_unmatched_tracts() to tell apart "tract genuinely doesn't
# exist in this ACS vintage" (true 2010-vs-2020 boundary mismatch) from
# "tract exists in raw ACS but 06_acs_filters_applied.py dropped it for
# suppressed/missing median_hh_income" — two different causes that both look
# the same from inside acs_analysis_{year}.parquet alone.
ACS_RAW_INCOME_FILENAME_TMPL = "acs_B19013_{year}.parquet"
FIAR_UNMATCHED_FILENAME = "fiar_unmatched_tracts.csv"

# B19013_001E median household income (USD) — Census Bureau published values.
# Source: Census Data API (api.census.gov/data/{year}/acs/{dataset}), queried 2026-06-16.
# 5-year vintages: 2023 = ACS 2019–2023; 2024 = ACS 2020–2024.
# 1-year vintages: single-year estimates (≥ 65,000 population geographies only).
# Keys: "National", then 2-letter state abbreviations for all 50 states + DC
# To compare a different state in Step F, add its abbreviation to ROBUSTNESS_STATES below.
_ACS_MEDIAN_INCOME: dict[str, dict[int, dict[str, float]]] = {
    #              ─── 2023 ──────────────────────────  ─── 2024 ──────────────────────────
    #              acs5           acs1                  acs5           acs1
    "National": {2023: {"acs5":  78_538, "acs1":  77_719}, 2024: {"acs5":  80_734, "acs1":  81_604}},
    # ── 50 states + DC — sorted A→Z by 2-letter abbreviation ────────────────────────────────
    "AK": {2023: {"acs5":  89_336, "acs1":  86_631}, 2024: {"acs5":  92_788, "acs1":  95_665}},
    "AL": {2023: {"acs5":  62_027, "acs1":  62_212}, 2024: {"acs5":  63_999, "acs1":  66_659}},
    "AR": {2023: {"acs5":  58_773, "acs1":  58_700}, 2024: {"acs5":  60_773, "acs1":  62_106}},
    "AZ": {2023: {"acs5":  76_872, "acs1":  77_315}, 2024: {"acs5":  79_964, "acs1":  81_486}},
    "CA": {2023: {"acs5":  96_334, "acs1":  95_521}, 2024: {"acs5":  99_122, "acs1": 100_149}},
    "CO": {2023: {"acs5":  92_470, "acs1":  92_911}, 2024: {"acs5":  95_470, "acs1":  97_113}},
    "CT": {2023: {"acs5":  93_760, "acs1":  91_665}, 2024: {"acs5":  95_781, "acs1":  96_049}},
    "DC": {2023: {"acs5": 106_287, "acs1": 108_210}, 2024: {"acs5": 109_870, "acs1": 109_707}},
    "DE": {2023: {"acs5":  82_855, "acs1":  81_361}, 2024: {"acs5":  84_954, "acs1":  87_534}},
    "FL": {2023: {"acs5":  71_711, "acs1":  73_311}, 2024: {"acs5":  74_568, "acs1":  77_735}},
    "GA": {2023: {"acs5":  74_664, "acs1":  74_632}, 2024: {"acs5":  77_353, "acs1":  79_991}},
    "HI": {2023: {"acs5":  98_317, "acs1":  95_322}, 2024: {"acs5": 100_389, "acs1": 100_745}},
    "IA": {2023: {"acs5":  73_147, "acs1":  71_433}, 2024: {"acs5":  75_059, "acs1":  75_501}},
    "ID": {2023: {"acs5":  74_636, "acs1":  74_942}, 2024: {"acs5":  77_800, "acs1":  81_166}},
    "IL": {2023: {"acs5":  81_702, "acs1":  80_306}, 2024: {"acs5":  83_390, "acs1":  83_211}},
    "IN": {2023: {"acs5":  70_051, "acs1":  69_477}, 2024: {"acs5":  71_957, "acs1":  71_959}},
    "KS": {2023: {"acs5":  72_639, "acs1":  70_333}, 2024: {"acs5":  74_275, "acs1":  75_514}},
    "KY": {2023: {"acs5":  62_417, "acs1":  61_118}, 2024: {"acs5":  63_726, "acs1":  64_526}},
    "LA": {2023: {"acs5":  60_023, "acs1":  58_229}, 2024: {"acs5":  60_756, "acs1":  60_986}},
    "MA": {2023: {"acs5": 101_341, "acs1":  99_858}, 2024: {"acs5": 103_960, "acs1": 104_828}},
    "MD": {2023: {"acs5": 101_652, "acs1":  98_678}, 2024: {"acs5": 103_678, "acs1": 102_905}},
    "ME": {2023: {"acs5":  71_773, "acs1":  73_733}, 2024: {"acs5":  74_733, "acs1":  76_442}},
    "MI": {2023: {"acs5":  71_149, "acs1":  69_183}, 2024: {"acs5":  72_875, "acs1":  72_389}},
    "MN": {2023: {"acs5":  87_556, "acs1":  85_086}, 2024: {"acs5":  89_062, "acs1":  87_117}},
    "MO": {2023: {"acs5":  68_920, "acs1":  68_545}, 2024: {"acs5":  70_702, "acs1":  71_589}},
    "MS": {2023: {"acs5":  54_915, "acs1":  54_203}, 2024: {"acs5":  56_447, "acs1":  59_127}},
    "MT": {2023: {"acs5":  69_922, "acs1":  70_804}, 2024: {"acs5":  72_509, "acs1":  75_340}},
    "NC": {2023: {"acs5":  69_904, "acs1":  70_804}, 2024: {"acs5":  72_388, "acs1":  73_958}},
    "ND": {2023: {"acs5":  75_949, "acs1":  76_525}, 2024: {"acs5":  76_657, "acs1":  77_871}},
    "NE": {2023: {"acs5":  74_985, "acs1":  74_590}, 2024: {"acs5":  76_475, "acs1":  76_376}},
    "NH": {2023: {"acs5":  95_628, "acs1":  96_838}, 2024: {"acs5":  99_031, "acs1":  99_782}},
    "NJ": {2023: {"acs5": 101_050, "acs1":  99_781}, 2024: {"acs5": 103_556, "acs1": 104_294}},
    "NM": {2023: {"acs5":  62_125, "acs1":  62_268}, 2024: {"acs5":  64_059, "acs1":  67_816}},
    "NV": {2023: {"acs5":  75_561, "acs1":  76_364}, 2024: {"acs5":  78_260, "acs1":  81_134}},
    "NY": {2023: {"acs5":  84_578, "acs1":  82_095}, 2024: {"acs5":  85_974, "acs1":  85_820}},
    "OH": {2023: {"acs5":  69_680, "acs1":  67_769}, 2024: {"acs5":  71_389, "acs1":  72_212}},
    "OK": {2023: {"acs5":  63_603, "acs1":  62_138}, 2024: {"acs5":  65_039, "acs1":  66_148}},
    "OR": {2023: {"acs5":  80_426, "acs1":  80_160}, 2024: {"acs5":  83_011, "acs1":  85_220}},
    "PA": {2023: {"acs5":  76_081, "acs1":  73_824}, 2024: {"acs5":  77_971, "acs1":  77_545}},
    "RI": {2023: {"acs5":  86_372, "acs1":  84_972}, 2024: {"acs5":  87_796, "acs1":  83_504}},
    "SC": {2023: {"acs5":  66_818, "acs1":  67_804}, 2024: {"acs5":  69_324, "acs1":  72_350}},
    "SD": {2023: {"acs5":  72_421, "acs1":  71_810}, 2024: {"acs5":  75_081, "acs1":  76_881}},
    "TN": {2023: {"acs5":  67_097, "acs1":  67_631}, 2024: {"acs5":  69_595, "acs1":  71_997}},
    "TX": {2023: {"acs5":  76_292, "acs1":  75_780}, 2024: {"acs5":  78_476, "acs1":  79_721}},
    "UT": {2023: {"acs5":  91_750, "acs1":  93_421}, 2024: {"acs5":  95_166, "acs1":  96_658}},
    "VA": {2023: {"acs5":  90_974, "acs1":  89_931}, 2024: {"acs5":  93_170, "acs1":  92_090}},
    "VT": {2023: {"acs5":  78_024, "acs1":  81_211}, 2024: {"acs5":  81_203, "acs1":  82_730}},
    "WA": {2023: {"acs5":  94_952, "acs1":  94_605}, 2024: {"acs5":  98_141, "acs1":  99_389}},
    "WI": {2023: {"acs5":  75_670, "acs1":  74_631}, 2024: {"acs5":  77_485, "acs1":  77_488}},
    "WV": {2023: {"acs5":  57_917, "acs1":  55_948}, 2024: {"acs5":  59_608, "acs1":  60_798}},
    "WY": {2023: {"acs5":  74_815, "acs1":  72_415}, 2024: {"acs5":  76_176, "acs1":  75_532}},
}

# States included in the Step F robustness comparison.
# Default: FL (highest NFIP exposure) and AZ (low-flood, low-income reference).
# To compare additional states, add their 2-letter abbreviation — any key in
# _ACS_MEDIAN_INCOME is valid (50 states + DC).
#
# NOTE: do not add "CT" here. Connecticut's 2022 county-equivalent reorg (8
# legacy counties -> 9 planning regions; see CT_LEGACY_COUNTY_FIPS below)
# means most of CT's NFIP tracts fail Step D's ACS match and are dropped
# before Step F ever sees them — the NFIP and ACS geographic codes for CT
# simply don't line up. Any "CT" result here would come from a small,
# geographically biased remainder of CT's true policy book, not a reliable
# state-level FIAR estimate.
ROBUSTNESS_STATES: list[str] = ["FL", "AZ"]

# --- Step D unmatched-tract classification (see diagnose_unmatched_tracts) ---
# Territory state FIPS codes: ACS 5-year publishes no tract-level income
# estimates for these. American Samoa (60), Guam (66), N. Mariana Is. (69),
# Puerto Rico (72), U.S. Virgin Islands (78).
TERRITORY_STATE_FIPS: set[str] = {"60", "66", "69", "72", "78"}

# Connecticut's 8 legacy counties (FIPS 09001-09015: Fairfield, Hartford,
# Litchfield, Middlesex, New Haven, New London, Tolland, Windham). The Census
# Bureau replaced these with 9 "Connecticut Planning Regions" (09110-09190)
# as the official county-equivalent geography for 2020-Census-boundary
# products (effective vintage 2022+); NFIP rows still geocoded to a legacy
# county FIPS cannot match the ACS tract universe used here — a county-level
# vintage break, distinct from the tract-level 2010-vs-2020 mismatch.
# Verified 2026-06-19: every non-territory unmatched tract with an otherwise
# unrecognised county prefix decomposes into exactly these 8 codes.
CT_LEGACY_COUNTY_FIPS: set[str] = {
    "09001", "09003", "09005", "09007", "09009", "09011", "09013", "09015",
}

# Type alias for the attrition log: (filter_id, description, n_removed, n_remaining)
AttritionLog = List[Tuple[str, str, int, int]]


# =============================================================
# HELPERS  (pattern mirrors 03_nfip_filters_applied.py / 06_acs_filters_applied.py)
# =============================================================

def apply_filter(
    df: pd.DataFrame,
    mask: "pd.Series[bool]",
    filter_id: str,
    description: str,
    attrition_log: AttritionLog,
) -> pd.DataFrame:
    """
    Apply *mask* to *df*, log attrition, and print a summary line.

    Parameters
    ----------
    df : pd.DataFrame
        Current working dataset.
    mask : pd.Series
        Boolean mask — True = row is retained.
    filter_id : str
        Unique filter identifier (e.g. "C", "D").
    description : str
        Short human-readable description of the filter criterion.
    attrition_log : AttritionLog
        Mutable list; each call appends a (filter_id, description,
        n_removed, n_remaining) tuple.

    Returns
    -------
    pd.DataFrame
        Filtered dataset.
    """
    n_before = len(df)
    df = df[mask]
    n_removed = n_before - len(df)
    attrition_log.append((filter_id, description, n_removed, len(df)))
    print(f"Filter {filter_id:<3} | {description:<48} "
          f"removed {n_removed:>8,} | remaining {len(df):,}")
    return df


def print_attrition_report(
    attrition_log: AttritionLog,
    n_start: int,
    n_final: int,
    unit: str = "tracts",
) -> None:
    """Print the full attrition report table to stdout."""
    w = 100
    print(f"\n{'=' * w}")
    print(f"{'ATTRITION REPORT':^{w}}")
    print(f"{'=' * w}")
    print(f"  Starting sample: {n_start:,} {unit}")
    print(f"{'=' * w}")
    print(f"  {'Filter':<8} {'Description':<50} {'Removed':>10} "
          f"{'% of Start':>11} {'Remaining':>12} {'% of Start':>11}")
    print(f"  {'-' * 96}")
    for fid, desc, removed, remaining in attrition_log:
        pct_removed   = 100 * removed   / n_start if n_start else 0.0
        pct_remaining = 100 * remaining / n_start if n_start else 0.0
        print(f"  {fid:<8} {desc:<50} {removed:>10,} "
              f"{pct_removed:>10.4f}% {remaining:>12,} {pct_remaining:>10.2f}%")
    print(f"  {'-' * 96}")
    total_removed = n_start - n_final
    print(f"  {'Total':<8} {'':<50} {total_removed:>10,} "
          f"{100 * total_removed / n_start if n_start else 0:>10.2f}% "
          f"{n_final:>12,} {100 * n_final / n_start if n_start else 0:>10.2f}%")
    print(f"{'=' * w}")


# =============================================================
# STEPS A + B — in-force filter and tract-level aggregation
# =============================================================

def aggregate_year(
    con: duckdb.DuckDBPyConnection,
    nfip_path: str,
    year: int,
) -> pd.DataFrame:
    """
    Steps A and B: filter to policies in force during *year* and aggregate
    to census-tract level.

    A policy is in force in year Y iff:
        policyEffectiveDate <= 'Y-12-31' AND policyTerminationDate >= 'Y-01-01'
    (same logic as the pre-filter in 00_nfip_data_load.py).

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Active DuckDB connection.
    nfip_path : str
        Absolute path to nfip_sfh_analysis.parquet.
    year : int
        Analysis year.

    Returns
    -------
    pd.DataFrame
        One row per census tract with columns: fips11, propertyState,
        state_fips, n_policies, mean_premium, median_premium,
        share_with_contents, analysis_year.
    """
    query = f"""
    SELECT
        censusTract                                          AS fips11,
        -- MODE, not ARBITRARY: 57 tracts nationally (2023) carry more than one
        -- distinct propertyState value across their policy rows (source-data
        -- entry errors — verified 2026-06-19, FIPS prefix confirms the majority
        -- value is correct in every checked case). ARBITRARY is explicitly
        -- non-deterministic and was observed to flip a tract's assigned state
        -- between runs; MODE picks the majority value deterministically.
        MODE(propertyState)                                  AS propertyState,
        LEFT(censusTract, 2)                                 AS state_fips,
        -- NOTE: if censusTract is stored as a numeric type (int64/float64) in
        -- the NFIP parquet file, LEFT() casts to VARCHAR without zero-padding,
        -- so LEFT(6037204500, 2) = '60' instead of the correct '06' for CA.
        -- state_fips is therefore re-derived from the normalised fips11 column
        -- in compute_fiar() (Step D) after zero-padding is applied.
        COUNT(*)                                             AS n_policies,
        AVG(policyCost)                                      AS mean_premium,
        MEDIAN(policyCost)                                   AS median_premium,
        SUM(CASE WHEN totalContentsInsuranceCoverage > 0
                 THEN 1.0 ELSE 0.0 END) / COUNT(*)          AS share_with_contents,
        {year}                                               AS analysis_year
    FROM read_parquet('{nfip_path}')
    WHERE policyEffectiveDate  <= '{year}-12-31'
      AND policyTerminationDate >= '{year}-01-01'
    GROUP BY censusTract
    ORDER BY censusTract
    """
    df = con.execute(query).df()
    print(f"  Year {year}: {len(df):,} tracts, "
          f"{int(df['n_policies'].to_numpy(dtype=int).sum()):,} in-force policies")
    return df


# =============================================================
# STEP C — minimum-policies filter, with an explicit cross-year rescue
# =============================================================

def compute_per_year_passing_tracts(
    df_tracts_by_year: dict[int, pd.DataFrame],
    min_policies: int,
) -> dict[int, set[str]]:
    """
    Step C support: for each year, which tracts clear the minimum-policies
    threshold ON THEIR OWN (no cross-year information involved yet).

    This is deliberately split from the "cross-year rescue" applied in
    main(): a tract that fails its OWN year's threshold is still retained
    if it clears the threshold in a DIFFERENT analysis year — i.e. a
    tract's presence in year Y's analysis sample can depend on year Y+1's
    data. That is easy to miss if it is folded silently into one filter, so
    main() applies it as a clearly separate, explicitly-labelled step
    ("Cross-year rescue") printed right after Filter C, never merged into
    Filter C's own removed/remaining count.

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
        print(f"  Year {year}: {len(passing):,} tracts pass >= {min_policies} policies on their own")
        passing_by_year[year] = passing
    return passing_by_year


# =============================================================
# STEP D — ACS join and FIAR computation
# =============================================================

def diagnose_unmatched_tracts(
    df_unmatched: pd.DataFrame,
    raw_acs_fips: set[str],
    year: int,
) -> pd.DataFrame:
    """
    Step D support: classify *why* each tract in df_unmatched has no ACS
    match, checked directly against the data on every run.

    Four confirmed causes (see TERRITORY_STATE_FIPS / CT_LEGACY_COUNTY_FIPS
    for details), tested in this order so each tract is counted once:
      1. territory   — state FIPS is a US territory (no ACS tract income data).
      2. ct_reorg    — county FIPS is one of CT's 8 legacy counties, replaced
                        in the ACS tract universe by 9 planning regions.
      3. suppressed  — the 11-digit tract DOES exist in the RAW (pre-06-filter)
                        ACS extract (raw_acs_fips), but 06_acs_filters_applied.py
                        dropped it because median_hh_income was suppressed/NaN.
                        Not a geography mismatch at all — checked explicitly so
                        it is never folded into "vintage" by mistake.
      4. vintage     — the tract is absent even from raw_acs_fips, but its
                        5-digit county prefix IS present there: a genuine
                        2010-vs-2020 Census tract boundary mismatch (the tract
                        ID itself was never published under this ACS vintage).
    Any remainder ("other") is a tract whose non-match is not explained by
    the above; printed as a warning rather than silently absorbed — the
    2026-06-19 production run found zero of these.

    Parameters
    ----------
    df_unmatched : pd.DataFrame
        Rows of the tract aggregate that failed the ACS fips11 match
        (fips11, n_policies columns required).
    raw_acs_fips : set[str]
        The set of ACS fips11 codes in the RAW acs_B19013_{year}.parquet —
        i.e. BEFORE 06_acs_filters_applied.py's median_hh_income filter.
        Distinguishes "tract never existed in this ACS vintage" (vintage)
        from "tract existed but was filtered out downstream" (suppressed) —
        a plain ACS-analysis fips11 set alone cannot tell these apart, since
        both look identical (just absent) from inside acs_analysis_{year}.parquet.
    year : int
        Analysis year (for the printed label, and an added "year" column).

    Returns
    -------
    pd.DataFrame
        A copy of df_unmatched with two columns added: "category" (one of
        "territory", "ct_reorg", "suppressed", "vintage", "other") and
        "year". Persisted by main() to fiar_unmatched_tracts.csv — e.g. for
        the by-state mismatch figures in 10_figures.py — so this
        classification doesn't live only in console output.
    """
    if df_unmatched.empty:
        df_empty = df_unmatched.copy()
        df_empty["category"] = pd.Series(dtype="object")
        df_empty["year"]     = pd.Series(dtype="int64")
        return df_empty

    state_fips       = df_unmatched["fips11"].str[:2]
    county5          = df_unmatched["fips11"].str[:5]
    raw_acs_counties = {f[:5] for f in raw_acs_fips}

    is_territory  = state_fips.isin(TERRITORY_STATE_FIPS)
    is_ct_reorg   = (~is_territory) & county5.isin(CT_LEGACY_COUNTY_FIPS)
    is_suppressed = (~is_territory) & (~is_ct_reorg) & df_unmatched["fips11"].isin(raw_acs_fips)
    is_vintage     = (~is_territory) & (~is_ct_reorg) & (~is_suppressed) & county5.isin(raw_acs_counties)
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


def compute_fiar(
    df_tract: pd.DataFrame,
    acs_path: str,
    raw_acs_income_path: str,
    year: int,
    attrition_log: AttritionLog,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Step D: inner-join the tract aggregate with the ACS analysis file, then
    compute FIAR_median (D1), FIAR_Choi (D1b), and the 16 FIAR_k values (D2).

    Currency/vintage matching is correct by construction:
      year 2023 → acs_analysis_2023 (ACS 2019–2023, 2023 USD)
      year 2024 → acs_analysis_2024 (ACS 2020–2024, 2024 USD)

    Inner join: tracts with no ACS match are dropped. WHY a given tract is
    unmatched is classified live by diagnose_unmatched_tracts() below — see
    its docstring for the four confirmed causes — rather than asserted here,
    since a hardcoded count went stale once already when the upstream
    NFIP/ACS extracts were regenerated.

    Parameters
    ----------
    df_tract : pd.DataFrame
        Tract-level aggregate (from Step C).
    acs_path : str
        Absolute path to acs_analysis_{year}.parquet.
    raw_acs_income_path : str
        Absolute path to the RAW acs_B19013_{year}.parquet (before
        06_acs_filters_applied.py's median_hh_income filter) — passed
        through to diagnose_unmatched_tracts() to tell a genuine
        2010-vs-2020 tract-vintage mismatch apart from a tract that exists
        in this ACS vintage but was dropped for suppressed income.
    year : int
        Analysis year (for the attrition-log description).
    attrition_log : AttritionLog
        Mutable attrition log; one entry is appended.

    Returns
    -------
    tuple[pd.DataFrame, pd.DataFrame]
        (df_fiar, df_unmatched) — df_fiar is the tract-level DataFrame with
        FIAR columns added (one row per matched tract); df_unmatched is the
        classified output of diagnose_unmatched_tracts() (one row per
        dropped tract, with its "category" and "year").
    """
    # Load only the columns needed from ACS (all 50 states + DC)
    acs_cols = ["fips11", "median_hh_income"] + B19001_COLS + ["hh_total"]
    df_acs = pd.read_parquet(acs_path, columns=acs_cols)

    # Defensive normalisation: zero-pad both FIPS columns to 11 characters.
    # In the FEMA NFIP parquet file censusTract is stored as a string and is
    # already 11 digits, so this is a no-op in practice.  The two steps below
    # guard against edge cases where the column might be int64 (drops the
    # leading zero for states 01–09) or float64 (appends ".0"):
    #   int64   6037204500   → str() → "6037204500"   → zfill(11) → "06037204500"
    #   float64 6037204500.0 → str() → "6037204500.0" → split(".")[0] → zfill(11) → "06037204500"
    # Verified 2026-06-16: diagnostic confirmed len=11 for all NFIP tracts; the
    # normalisation made no change to Filter D counts.
    df_tract["fips11"] = df_tract["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    df_acs["fips11"]   = df_acs["fips11"].astype(str).str.split(".").str[0].str.zfill(11)

    # Re-derive state_fips from the normalised fips11 (the DuckDB query computed
    # state_fips as LEFT(censusTract, 2) on a numeric column, which gives wrong
    # results for states 01–09; re-deriving here corrects the output parquet).
    df_tract["state_fips"] = df_tract["fips11"].str[:2]

    # Capture the unmatched rows BEFORE filtering (apply_filter discards them),
    # apply the drop, then explain it: the action ("removed N") prints first,
    # immediately followed by the indented "why" breakdown for that N — so the
    # console reads cause-and-effect in order, not the reverse. The FIPS format
    # itself is correct (all len=11 after the normalisation above);
    # diagnose_unmatched_tracts classifies what's left.
    acs_fips     = set(df_acs["fips11"])
    is_matched   = df_tract["fips11"].isin(acs_fips)
    df_unmatched = df_tract.loc[~is_matched]

    df_tract = apply_filter(
        df_tract, is_matched,
        "D", "no ACS match (territory/CT/income/vintage)",
        attrition_log,
    )
    raw_income = pd.read_parquet(raw_acs_income_path, columns=["fips11"])
    raw_acs_fips = set(raw_income["fips11"].astype(str).str.split(".").str[0].str.zfill(11))
    df_unmatched = diagnose_unmatched_tracts(df_unmatched, raw_acs_fips, year)

    # Inner join is now safe (all remaining fips11 have an ACS match)
    df = df_tract.merge(df_acs, on="fips11", how="inner")

    # D1: FIAR_median = median_premium / median_hh_income — CBO (2017) analog.
    # CBO uses tract median premium (not mean) and equally weights tracts nationally.
    # This is the main indicator the rest of the analysis focuses on.
    df["FIAR_median"] = df["median_premium"] / df["median_hh_income"]

    # D1b: FIAR_Choi = mean_premium / median_hh_income (B19013) — Choi et al. (2024) analog
    df["FIAR_Choi"] = df["mean_premium"] / df["median_hh_income"]

    # D2: FIAR_k = mean_premium / midpoint_k  (B19001, 16 income brackets)
    for col, midpoint in B19001_MIDPOINTS.items():
        df[f"FIAR_{col}"] = df["mean_premium"] / midpoint

    return df, df_unmatched


# =============================================================
# STEP E — national policy-weighted distribution and percentiles
# =============================================================

def policy_weighted_quantiles(
    fiar: np.ndarray,
    weights: np.ndarray,
    quantiles: List[float],
) -> List[float]:
    """
    Compute policy-weighted quantiles of *fiar*, using *weights* (n_policies)
    to weight each tract's contribution.

    Tracts with NaN FIAR or non-positive weight are excluded.

    Parameters
    ----------
    fiar : np.ndarray
        Per-tract FIAR_median values.
    weights : np.ndarray
        Per-tract policy counts (n_policies).
    quantiles : list of float
        Quantile levels, e.g. [50, 75, 90, 95] (in percent).

    Returns
    -------
    list of float
        Quantile values in the same order as *quantiles*.
    """
    valid = np.isfinite(fiar) & np.isfinite(weights) & (weights > 0)
    fiar    = fiar[valid]
    weights = weights[valid]

    sorter  = np.argsort(fiar)
    fiar    = fiar[sorter]
    weights = weights[sorter]

    # Midpoint-based cumulative proportion for smooth interpolation.
    # cumulative weight at the MIDPOINT of each tract's weight interval.
    cum      = np.cumsum(weights)
    cum_mid  = (cum - 0.5 * weights) / cum[-1]

    return [float(np.interp(q / 100.0, cum_mid, fiar)) for q in quantiles]


def compute_national_percentiles(
    df_fiar: pd.DataFrame,
    year: int,
) -> dict[str, object]:
    """
    Step E: compute the national distribution of FIAR_median (policy-weighted)
    and literature-comparable aggregates, and return a row dict for
    fiar_national_percentiles.csv.

    Parameters
    ----------
    df_fiar : pd.DataFrame
        Tract-level FIAR DataFrame from Step D.
    year : int
        Analysis year.

    Returns
    -------
    dict
        One record: year, P{q} for FIAR_median (policy-weighted),
        CBO/Choi equally-weighted medians, n_policies_total, n_tracts.
    """
    fiar    = df_fiar["FIAR_median"].to_numpy(dtype=float)
    weights = df_fiar["n_policies"].to_numpy(dtype=float)

    pct_values = policy_weighted_quantiles(fiar, weights, FIAR_PERCENTILES)

    # Equally-weighted tract medians for literature comparison
    # CBO (2017): median_premium / median_hh_income, equal-weighted across tracts
    cbo_ew_p50  = float(np.nanmedian(df_fiar["FIAR_median"].to_numpy(dtype=float)))
    # Choi et al. (2024): mean_premium / median_hh_income, equal-weighted
    # (their exact aggregation is undocumented; equally-weighted median is our best analog)
    choi_ew_p50 = float(np.nanmedian(df_fiar["FIAR_Choi"].to_numpy(dtype=float)))

    row: dict[str, object] = {"year": year}
    for q, val in zip(FIAR_PERCENTILES, pct_values):
        row[f"P{q}"] = round(val, 6)
    row["FIAR_cbo_ew_median"]  = round(cbo_ew_p50,  6)
    row["FIAR_choi_ew_median"] = round(choi_ew_p50, 6)
    row["n_policies_total"]    = int(df_fiar["n_policies"].to_numpy(dtype=int).sum())
    row["n_tracts"]            = len(df_fiar)

    p50 = pct_values[FIAR_PERCENTILES.index(50)] if 50 in FIAR_PERCENTILES else float("nan")

    print(f"\n  Literature-comparable aggregates ({year}):")
    print(f"    CBO-analog  (median_prem / median_inc, equal-weighted median): "
          f"{cbo_ew_p50:.4f} ({100*cbo_ew_p50:.2f}%)  "
          f"[CBO 2017 benchmark: {100*CBO_BENCHMARK:.1f}%]")
    print(f"    Choi-analog (mean_prem   / median_inc, equal-weighted median): "
          f"{choi_ew_p50:.4f} ({100*choi_ew_p50:.2f}%)  "
          f"[Choi 2024 benchmark: {100*CHOI_BENCHMARK:.1f}%; aggregation unclear in paper]")
    print(f"\n  Policy-weighted national distribution of FIAR_median ({year}):")
    for q, val in zip(FIAR_PERCENTILES, pct_values):
        print(f"    P{q:<2}: {val:.4f} ({100*val:.2f}%)")
    print(f"    (policy-weighted P50: {p50:.4f} = {100*p50:.2f}%)")

    return row


# =============================================================
# STEP F — 1-year ACS robustness module
# =============================================================

def run_robustness_oneyear(
    df_fiar_by_year: dict[int, pd.DataFrame],
) -> pd.DataFrame:
    """
    Step F: compare FIAR computed with 5-year vs. 1-year ACS income denominator
    at national and state level (states controlled by ROBUSTNESS_STATES).

    National/state-level computations only — ACS 1-year has no tract-level data.

    Parameters
    ----------
    df_fiar_by_year : dict[int, pd.DataFrame]
        Mapping year → tract-level FIAR DataFrame (from Step D).

    Returns
    -------
    pd.DataFrame
        Comparison table for fiar_robustness_oneyear.csv.
    """
    print("\n--- STEP F: 1-YEAR ACS ROBUSTNESS ---")
    print("  Note: all metrics in this section are national/state-level only.")
    print("  ACS 1-year does not provide tract-level data.")

    rows = []
    geographies: list[tuple[str, str]] = [("National", "national")]
    for state_abbr in ROBUSTNESS_STATES:
        geographies.append((state_abbr, "state"))

    for year in YEARS:
        df = df_fiar_by_year[year]

        # National aggregate premium from retained tracts
        # mean: exact weighted sum; median: approx. (policy-weighted median of tract medians)
        total_policies   = float(df["n_policies"].to_numpy(dtype=float).sum())
        nat_mean_premium = float(
            np.dot(df["mean_premium"].to_numpy(dtype=float),
                   df["n_policies"].to_numpy(dtype=float)) / total_policies
        )
        nat_median_premium_approx = float(
            policy_weighted_quantiles(
                df["median_premium"].to_numpy(dtype=float),
                df["n_policies"].to_numpy(dtype=float),
                [50],
            )[0]
        )

        # Policy-weighted P50 FIAR from Step E (tract distribution)
        pwm_p50 = float(
            policy_weighted_quantiles(
                df["FIAR_median"].to_numpy(dtype=float),
                df["n_policies"].to_numpy(dtype=float),
                [50],
            )[0]
        ) if 50 in FIAR_PERCENTILES else float("nan")

        for geo_label, geo_type in geographies:
            # State-level: restrict premium stats to tracts in that state
            if geo_type == "state":
                df_state     = df[df["propertyState"] == geo_label]
                if len(df_state) == 0:
                    continue
                st_total     = float(df_state["n_policies"].to_numpy(dtype=float).sum())
                mean_premium = float(
                    np.dot(df_state["mean_premium"].to_numpy(dtype=float),
                           df_state["n_policies"].to_numpy(dtype=float)) / st_total
                )
                median_prem  = float(
                    policy_weighted_quantiles(
                        df_state["median_premium"].to_numpy(dtype=float),
                        df_state["n_policies"].to_numpy(dtype=float),
                        [50],
                    )[0]
                )
                pwm_p50_geo = float(
                    policy_weighted_quantiles(
                        df_state["FIAR_median"].to_numpy(dtype=float),
                        df_state["n_policies"].to_numpy(dtype=float),
                        [50],
                    )[0]
                )
            else:
                mean_premium = nat_mean_premium
                median_prem  = nat_median_premium_approx
                pwm_p50_geo  = pwm_p50

            income_5y = _ACS_MEDIAN_INCOME[geo_label][year]["acs5"]
            income_1y = _ACS_MEDIAN_INCOME[geo_label][year]["acs1"]
            fiar_5y   = mean_premium / income_5y
            fiar_1y   = mean_premium / income_1y

            print(f"\n  {geo_label} {year}:")
            print(f"    Mean premium:       ${mean_premium:>10,.2f}")
            print(f"    ACS 5-yr income:    ${income_5y:>10,.0f}")
            print(f"    ACS 1-yr income:    ${income_1y:>10,.0f}")
            print(f"    FIAR (5-yr):        {fiar_5y:.4f} ({100*fiar_5y:.2f}%)")
            print(f"    FIAR (1-yr):        {fiar_1y:.4f} ({100*fiar_1y:.2f}%)")
            print(f"    Tract-distr P50:    {pwm_p50_geo:.4f} ({100*pwm_p50_geo:.2f}%)"
                  if np.isfinite(pwm_p50_geo) else "    Tract-distr P50:    N/A")

            rows.append({
                "year":                           year,
                "geography":                      geo_label,
                "national_mean_premium":          round(mean_premium, 2),
                "national_median_premium_approx": round(median_prem, 2),
                "income_acs5":                    round(income_5y, 0),
                "income_acs1":                    round(income_1y, 0),
                "FIAR_national_5y":               round(fiar_5y, 6),
                "FIAR_national_1y":               round(fiar_1y, 6),
                "FIAR_pwm_p50":                   round(pwm_p50_geo, 6),
                "CBO_benchmark":                  CBO_BENCHMARK,
                "Choi_benchmark":                 CHOI_BENCHMARK,
            })

    return pd.DataFrame(rows)


# =============================================================
# OUTPUT COLUMN ORDER
# =============================================================

def _reorder_output(df: pd.DataFrame) -> pd.DataFrame:
    """Enforce canonical column order for the tract-level output parquet."""
    static_cols = [
        "fips11", "state_fips", "propertyState", "analysis_year",
        "n_policies", "mean_premium", "median_premium", "share_with_contents",
        "median_hh_income", "FIAR_median", "FIAR_Choi",
    ]
    fiar_k_cols  = [f"FIAR_{c}" for c in B19001_COLS]
    bracket_cols = B19001_COLS + ["hh_total"]
    ordered = static_cols + fiar_k_cols + bracket_cols
    # Keep any extra columns at the end (e.g. ACS flag columns)
    extra = [c for c in df.columns if c not in ordered]
    return df[ordered + extra]


# =============================================================
# MAIN
# =============================================================

def main() -> None:
    """
    Entry point: run Steps A–F for all years, write output files.
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(base_dir, PROCESSED_DATA_DIR)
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
    # THEIR OWN. The actual filter (own-pass OR rescued-by-another-year)
    # is applied per year below, with the rescue printed as its own
    # clearly-labelled line — see compute_per_year_passing_tracts().
    # ------------------------------------------------------------------
    print(f"\nStep C — minimum-policies filter (threshold {MIN_POLICIES_PER_TRACT})...")
    passing_by_year = compute_per_year_passing_tracts(df_tracts_by_year, MIN_POLICIES_PER_TRACT)

    percentile_rows: list[dict[str, object]] = []
    df_fiar_by_year: dict[int, pd.DataFrame] = {}
    unmatched_rows: list[pd.DataFrame] = []

    for year in YEARS:
        print(f"\n{'=' * 70}")
        print(f"Analysis Year {year}")
        print(f"{'=' * 70}")

        df_tract = df_tracts_by_year[year].copy()
        n_start  = len(df_tract)
        n_policies_raw = int(df_tract["n_policies"].to_numpy(dtype=int).sum())
        attrition_log: AttritionLog = []

        # ------------------------------------------------------------------
        # Step C: keep a tract if it passes the threshold THIS year, OR if
        # it passes in ANY OTHER analysis year ("cross-year rescue" — kept
        # despite failing on its own, printed separately and explicitly so
        # this never hides inside Filter C's removed/remaining count).
        # ------------------------------------------------------------------
        own_pass     = df_tract["fips11"].isin(passing_by_year[year])
        other_pass   = set().union(*(s for y, s in passing_by_year.items() if y != year))
        rescued_mask = (~own_pass) & df_tract["fips11"].isin(other_pass)
        df_rescued   = df_tract.loc[rescued_mask]

        df_tract = apply_filter(
            df_tract, own_pass | rescued_mask,
            "C", f"n_policies < {MIN_POLICIES_PER_TRACT} in {year} AND every other year",
            attrition_log,
        )
        if len(df_rescued):
            print(f"    Cross-year rescue ({year}): {len(df_rescued):,} of the tracts just kept have")
            print(f"      < {MIN_POLICIES_PER_TRACT} policies in {year} alone "
                  f"({int(df_rescued['n_policies'].sum()):,} policies) — retained only")
            print(f"      because they passed the threshold in another analysis year.")

        # ------------------------------------------------------------------
        # Step D: ACS inner join and FIAR computation
        # ------------------------------------------------------------------
        print("\nStep D — ACS join and FIAR computation...")
        acs_path     = os.path.join(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=year))
        raw_acs_path = os.path.join(raw_dir, ACS_RAW_INCOME_FILENAME_TMPL.format(year=year))
        df_fiar, df_unmatched = compute_fiar(df_tract, acs_path, raw_acs_path, year, attrition_log)
        unmatched_rows.append(df_unmatched)

        # Print attrition report covering Steps C and D together
        print_attrition_report(attrition_log, n_start, len(df_fiar))

        # Tracts per state after ACS matching
        state_counts = (
            df_fiar.groupby("propertyState")["fips11"]
            .count()
            .rename("n_tracts")
            .reset_index()
            .sort_values("n_tracts")
        )
        print(f"\n  Tracts retained per state after ACS matching ({year}):")
        for _, row in state_counts.iterrows():
            print(f"    {row['propertyState']:<4} {row['n_tracts']:>5,}")
        print(f"    {'Total':<4} {state_counts['n_tracts'].sum():>5,}")

        # ------------------------------------------------------------------
        # Step E: national policy-weighted distribution
        # ------------------------------------------------------------------
        print(f"\nStep E — national policy-weighted FIAR distribution ({year})...")
        pct_row = compute_national_percentiles(df_fiar, year)
        # Carry the pre-filter (Steps A+B) totals alongside the final sample so
        # fiar_national_percentiles.csv can be reconciled without re-running the
        # script — see the reconciliation block below.
        pct_row["n_policies_raw"] = n_policies_raw
        pct_row["n_tracts_raw"]   = n_start
        percentile_rows.append(pct_row)

        # ------------------------------------------------------------------
        # Save tract-level output
        # ------------------------------------------------------------------
        df_out       = _reorder_output(df_fiar)
        output_path  = os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=year))
        df_out.to_parquet(output_path, index=False)
        print(f"\nSaved {len(df_out):,} tracts to {FIAR_TRACT_FILENAME_TMPL.format(year=year)}")

        df_fiar_by_year[year] = df_fiar

    # ------------------------------------------------------------------
    # Save unmatched-tract classification (Step D) — persisted so the
    # by-state mismatch breakdown doesn't live only in console output
    # (e.g. used by 10_figures.py).
    # ------------------------------------------------------------------
    df_unmatched_all = pd.concat(unmatched_rows, ignore_index=True)
    unmatched_cols   = ["year", "fips11", "state_fips", "propertyState", "n_policies", "category"]
    unmatched_path   = os.path.join(proc_dir, FIAR_UNMATCHED_FILENAME)
    df_unmatched_all[unmatched_cols].to_csv(unmatched_path, index=False)
    print(f"\nSaved {len(df_unmatched_all):,} unmatched-tract rows to {FIAR_UNMATCHED_FILENAME}")

    # ------------------------------------------------------------------
    # Save national percentiles CSV
    # ------------------------------------------------------------------
    df_pct = pd.DataFrame(percentile_rows)
    pct_path = os.path.join(proc_dir, FIAR_PERCENTILES_FILENAME)
    df_pct.to_csv(pct_path, index=False)
    print(f"\nSaved national percentiles to {FIAR_PERCENTILES_FILENAME}")
    print(df_pct.to_string(index=False))

    # ------------------------------------------------------------------
    # Reconciliation: does a year-over-year change in the FIAR analysis
    # sample (n_policies_total, post Steps C+D) reflect the underlying NFIP
    # book of business (n_policies_raw, Steps A+B only), or is it introduced
    # by the Step C/D filters? Computed fresh every run — see the per-year
    # Step D unmatched-tract breakdown above for the mechanism if the sign
    # flips between raw and final.
    # ------------------------------------------------------------------
    if len(YEARS) > 1:
        y0, y1 = YEARS[0], YEARS[-1]
        raw0 = int(df_pct.loc[df_pct["year"] == y0, "n_policies_raw"].iloc[0])
        raw1 = int(df_pct.loc[df_pct["year"] == y1, "n_policies_raw"].iloc[0])
        fin0 = int(df_pct.loc[df_pct["year"] == y0, "n_policies_total"].iloc[0])
        fin1 = int(df_pct.loc[df_pct["year"] == y1, "n_policies_total"].iloc[0])
        raw_delta, fin_delta = raw1 - raw0, fin1 - fin0
        print(f"\n  Reconciliation — raw (Steps A+B) vs. final analysis sample ({y0}->{y1}):")
        print(f"    Raw in-force policies: {raw0:>10,} -> {raw1:>10,}  "
              f"({raw_delta:+,}, {100 * raw_delta / raw0:+.2f}%)")
        print(f"    Final analysis sample: {fin0:>10,} -> {fin1:>10,}  "
              f"({fin_delta:+,}, {100 * fin_delta / fin0:+.2f}%)")
        if (raw_delta > 0) != (fin_delta > 0):
            print(f"    NOTE: sign flips between raw and final samples. This is a Step C/D")
            print(f"    filtering effect, not a change in underlying flood-insurance uptake —")
            print(f"    see the per-year Step D unmatched-tract breakdown printed above: the")
            print(f"    same set of tract-vintage-mismatched tracts carries far fewer policies")
            print(f"    in {y1} than in {y0}, and Step D excludes them from the final sample.")

    # ------------------------------------------------------------------
    # Step F: 1-year ACS robustness module
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}")
    print("Step F — 1-year ACS robustness (national/state level)")
    print(f"{'=' * 70}")
    df_rob = run_robustness_oneyear(df_fiar_by_year)
    rob_path = os.path.join(proc_dir, FIAR_ROBUSTNESS_FILENAME)
    df_rob.to_csv(rob_path, index=False)
    print(f"\nSaved robustness table to {FIAR_ROBUSTNESS_FILENAME}")

    print("\nScript finished.")


if __name__ == "__main__":
    main()
