"""
06_ACS_FILTERS_APPLIED.PY — Merge ACS tables and apply quality filter
======================================================================
INPUT:  data/raw/acs_{TABLE}_{YEAR}.parquet (output of 04_acs_data_load.py),
        for TABLE in (B19013, B19001, B25003, B25091, B17001)
OUTPUT: data/processed/acs_analysis_{YEAR}.parquet (analysis-ready dataset,
        one file per analysis year)

Merges the five ACS tables on fips11 and applies the single filter
motivated by 05_acs_quality_check.py.

Filter history:
  Filter 1: median_hh_income missing (suppressed, E = NaN) — source: 05_acs_quality_check.py

As established in 05_acs_quality_check.py (B19001 CHECK 5c, B25003 CHECK 5a,
B17001 CHECK 8), the zero-population / zero-occupancy / zero-universe tracts
of B19001, B25003, B25091 and B17001 are all strict subsets of B19013's
suppressed (median_hh_income == NaN) tracts. Filtering on this single
condition therefore removes every tract with an undefined FIAR ratio,
homeownership ratio, "free and clear" ratio or poverty ratio — no separate
per-table filter is needed.

NOT excluded at this stage (retained for the main analysis; may be excluded
later as a robustness check):
  - median- / median+ boundary (censored) values in median_hh_income
  - tracts with CV > 30%

The attrition report below is far less informative than its NFIP counterpart
(03_nfip_filters_applied.py) — ACS data are pre-processed by the Census
Bureau and only one filter applies — but is included for consistency and
to document the exact tract counts removed per vintage.
"""

# =============================================================
# IMPORTS
# =============================================================
import sys
import os
from typing import List, Tuple

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import YEARS, RAW_DATA_DIR, PROCESSED_DATA_DIR

import pandas as pd

# =============================================================
# CONSTANTS
# =============================================================
# ACS tables merged on fips11. B19013 is the base table (provides the
# FIAR denominator, median_hh_income, used for the quality filter).
ACS_TABLES: List[str] = ["B19013", "B19001", "B25003", "B25091", "B17001"]

# Columns duplicated across tables (added per-table in 04_acs_data_load.py);
# dropped from all but the base table before merging.
DUPLICATE_COLS: List[str] = [
    "name", "state_abbr", "analysis_year", "acs_vintage",
    "state_fips", "county_fips", "tract_fips",
]

# Type alias for the attrition log entries: (filter_id, description, n_removed, n_remaining)
AttritionLog = List[Tuple[str, str, int, int]]


# =============================================================
# HELPERS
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
        Unique filter identifier.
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


def load_and_merge(year: int, raw_dir: str) -> pd.DataFrame:
    """
    Load all ACS_TABLES for *year* and merge them on fips11.

    The base table (B19013) supplies fips11, state_abbr, analysis_year and
    acs_vintage. For all other tables, the duplicated metadata columns
    (DUPLICATE_COLS) are dropped before merging, since every table carries
    identical values for these columns (set per-state in 04_acs_data_load.py).

    Parameters
    ----------
    year : int
        Analysis year.
    raw_dir : str
        Absolute path to the directory containing acs_{TABLE}_{year}.parquet files.

    Returns
    -------
    pd.DataFrame
        Merged dataset, one row per census tract.
    """
    base_path = os.path.join(raw_dir, f"acs_{ACS_TABLES[0]}_{year}.parquet")
    df = pd.read_parquet(base_path)
    df = df.drop(columns=["name"])

    for table in ACS_TABLES[1:]:
        table_path = os.path.join(raw_dir, f"acs_{table}_{year}.parquet")
        df_table = pd.read_parquet(table_path)
        df_table = df_table.drop(columns=[c for c in DUPLICATE_COLS if c in df_table.columns])

        n_before = len(df)
        df = df.merge(df_table, on="fips11", how="inner")
        if len(df) != n_before:
            print(f"  WARNING: merge with {table} changed row count "
                  f"({n_before:,} -> {len(df):,})")

    return df


def print_attrition_report(
    attrition_log: AttritionLog,
    n_start: "int | None" = None,
    n_final: "int | None" = None,
) -> None:
    """Print the full attrition report table to stdout. When omitted, *n_start*/*n_final*
    default to the log's own first pre-filter count and last remaining count, so the
    table is internally consistent by construction."""
    if n_start is None:
        n_start = (attrition_log[0][2] + attrition_log[0][3]) if attrition_log else 0
    if n_final is None:
        n_final = attrition_log[-1][3] if attrition_log else n_start
    w = 100
    print(f"\n{'=' * w}")
    print(f"{'ATTRITION REPORT':^{w}}")
    print(f"{'=' * w}")
    print(f"  Starting sample: {n_start:,} tracts")
    print(f"{'=' * w}")
    print(f"  {'Filter':<8} {'Description':<50} {'Removed':>10} "
          f"{'% of Start':>11} {'Remaining':>12} {'% of Start':>11}")
    print(f"  {'-' * 96}")
    for fid, desc, removed, remaining in attrition_log:
        pct_removed   = 100 * removed / n_start
        pct_remaining = 100 * remaining / n_start
        print(f"  {fid:<8} {desc:<50} {removed:>10,} "
              f"{pct_removed:>10.4f}% {remaining:>12,} {pct_remaining:>10.2f}%")
    print(f"  {'-' * 96}")
    total_removed = n_start - n_final
    print(f"  {'Total':<8} {'':<50} {total_removed:>10,} "
          f"{100 * total_removed / n_start:>10.2f}% "
          f"{n_final:>12,} {100 * n_final / n_start:>10.2f}%")
    print(f"{'=' * w}")


def main() -> None:
    """Entry point: load, merge, filter, report, and save analysis-ready ACS datasets."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    raw_dir  = os.path.join(base_dir, RAW_DATA_DIR)
    out_dir  = os.path.join(base_dir, PROCESSED_DATA_DIR)
    os.makedirs(out_dir, exist_ok=True)

    print("Setup complete.")

    for year in YEARS:
        print(f"\n{'=' * 60}")
        print(f"Analysis Year {year}")
        print(f"{'=' * 60}")

        print(f"\nLoading and merging {len(ACS_TABLES)} ACS tables "
              f"({', '.join(ACS_TABLES)})...")
        df = load_and_merge(year, raw_dir)
        n_start = len(df)
        print(f"Tracts after merge: {n_start:,}")

        attrition_log: AttritionLog = []

        # Filter 1: median_hh_income missing (suppressed, E = NaN)
        # Source: 05_acs_quality_check.py — B19013 CHECK 2. Removes all
        # tracts with an undefined FIAR denominator, which also covers the
        # zero-population/zero-occupancy/zero-universe tracts of B19001,
        # B25003, B25091 and B17001 (strict subsets, see 05 CHECKs 5c/5a/8).
        df = apply_filter(
            df,
            df["median_hh_income"].notna(),
            "1", "median_hh_income missing (suppressed)",
            attrition_log,
        )

        print_attrition_report(attrition_log, n_start, len(df))

        output_path = os.path.join(out_dir, f"acs_analysis_{year}.parquet")
        df.to_parquet(output_path, index=False)
        print(f"\nSaved {len(df):,} tracts to acs_analysis_{year}.parquet.")


if __name__ == "__main__":
    main()
