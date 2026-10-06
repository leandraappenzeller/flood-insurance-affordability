"""03_nfip_filters_applied.py - the NFIP quality filters: the analysis-ready extract

PURPOSE   Applies every filter motivated by the measurements in 01 and 02 and
          writes the analysis-ready single-family extract.
INPUTS    data/processed/nfip_sfh_primary.parquet (~9.3M records) -> 00; the
            raw extract (the variables 00 does not carry, joined on id)
OUTPUTS   data/processed/nfip_sfh_analysis.parquet -> 03b, 03c, 07, 07b, 09,
            09b, 09c, 10_SQ2_indicators, 10, 10d, 10e, 11, 11b, 13, 14,
            sq2_core, sq2_hls; manifest
            output/tables/provenance/nfip_filters_applied_manifest.json; log
            output/logs/nfip_filters_applied.log
RUN       python src/03_nfip_filters_applied.py [--allow-dirty] [--force]
CONTENTS   1 IMPORTS                                 (imports)
           2 PROVENANCE                              ANALYSIS_NAME
           3 CONSTANTS                               ANALYSIS_YEAR_MIN
           4 HELPERS                                 apply_filter
CONTRACT  No in-force code here: "in force in year Y" is
          07_acs_nfip_match.in_force_predicate. Pass-capable (F-46; runs in
          the pass with 00). MOBILE_HOME_FLOOR_CODE is read by
          tests/test_universe_filters.py and duplicated in 00/01/02 (F-66;
          the import consolidation is post hand-in). Filters 18 and 23 keep
          NULLs where 01 drops them (F-29).
REGISTER  F-29; F-46; F-66; CL-4.1

Applies all filters motivated by findings in 01_nfip_explore.py and
02_nfip_quality_check.py. Filters based on variables not loaded into
nfip_sfh_primary.parquet (identified in 01_nfip_explore.py) are applied
directly on the raw parquet via DuckDB join on id. Filters based on loaded
variables (identified in 02_nfip_quality_check.py) are applied on
nfip_sfh_primary.parquet.

Each filter block documents the source script and finding that motivated it.

Filter history:
  Filter  1: policyEffectiveDate — entries before min(YEARS) - 1 (2022 on the primary run) — source:
             02_nfip_quality_check.py
  Filter  2: policyTerminationDate — policies longer than 366 days — source:
             02_nfip_quality_check.py
  Filter  3: censusTract — missing values — source: 02_nfip_quality_check.py
  Filter  4: nfipRatedCommunityNumber — missing values — source: 02_nfip_quality_check.py
  Filter  5: policyCost — zero or negative values — source: 02_nfip_quality_check.py
  Filter  6: totalBuildingInsuranceCoverage — above NFIP maximum of $250,000 — source:
             02_nfip_quality_check.py
  Filter  7: totalContentsInsuranceCoverage — above NFIP maximum of $100,000 — source:
             02_nfip_quality_check.py
  Filter  8: buildingDeductibleCode — code H — source: 02_nfip_quality_check.py
  Filter  9: ratedFloodZone — null entries without floodZoneCurrent fallback — source:
             02_nfip_quality_check.py
  Filter 10: subsidizedRateType — emergency program entries (code E) — source:
             02_nfip_quality_check.py
  Filter 11: rateMethod — deprecated code I — source: 02_nfip_quality_check.py
  Filter 12: disasterAssistanceCoverageRequiredCode — undefined code 3 (28 entries) — source:
             02_nfip_quality_check.py
  Filter 13: agricultureStructureIndicator = false — source: 01_nfip_explore.py
  Filter 14: condominiumCoverageTypeCode = 'N' — source: 01_nfip_explore.py
  Filter 15: construction = false — source: 01_nfip_explore.py
  Filter 16: houseOfWorshipIndicator = false — source: 01_nfip_explore.py
  Filter 17: nonProfitIndicator = false — source: 01_nfip_explore.py
  Filter 18: numberOfFloorsInInsuredBuilding != 5 OR IS NULL — source: 01_nfip_explore.py
             (NULL kept here; 01 drops it)
  Filter 19: policyTermIndicator = 1 — source: 01_nfip_explore.py
  Filter 20: primaryResidenceIndicator = true — source: 01_nfip_explore.py
  Filter 21: regularEmergencyProgramIndicator = 'R' — source: 01_nfip_explore.py
  Filter 22: smallBusinessIndicatorBuilding = false — source: 01_nfip_explore.py
  Filter 23: buildingDescriptionCode IN (1, 20, 0) OR IS NULL — source: 01_nfip_explore.py
             (NULL kept here; 01 drops it)
  Filter 24: rentalPropertyIndicator = false — source: 01_nfip_explore.py
  Filter 25: tenantIndicator = false — source: 01_nfip_explore.py
  Filter 26: stateOwnedIndicator = false — source: 01_nfip_explore.py
"""

# #####################################################################
# 1  IMPORTS
# #####################################################################
import argparse
import os
import sys
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import NFIP_PATH, PROCESSED_DATA_DIR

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
ANALYSIS_NAME: str = ("NFIP analysis sample: quality and exploratory filters applied")
LOG_PATH: str = os.path.join("output", "logs", "nfip_filters_applied.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "provenance",
                                 "nfip_filters_applied_manifest.json")



def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """The pre-filtered extract."""
    proc = os.path.join(base_dir, PROCESSED_DATA_DIR)
    return [core_io.StageInput(
        path=os.path.join(proc, core_io.NFIP_PRIMARY_FILENAME),
        produced_by="00_nfip_data_load.py",
        depends_on=(NFIP_PATH,))]
import pandas as pd

# The one definition of what each universe is; stage 00 reads the same
# module, so the occupancy selector and filter 18 cannot drift apart.
import nfip_universes

# The one universe (owner-occupied SFH); FIA_UNIVERSE was removed in CL-4.1.
UNIVERSE: str = nfip_universes.PRIMARY_UNIVERSE

# #####################################################################
# 3  CONSTANTS
# #####################################################################
# Analysis window lower bound for date-validity filter
ANALYSIS_YEAR_MIN = min(YEARS)
# Earliest possible effective date for a policy in force during the analysis window.
# A policy terminating on the last day of ANALYSIS_YEAR_MIN could have started
# up to MAX_POLICY_DURATION_DAYS earlier — i.e. in the prior calendar year.
POLICY_EFFECTIVE_DATE_MIN_YEAR: int = ANALYSIS_YEAR_MIN - 1  # = 2022
# Maximum plausible annual policy duration in days (366 = leap year tolerance)
MAX_POLICY_DURATION_DAYS: int = 366
# NFIP maximum building coverage for SFH (float to match parquet column type)
NFIP_MAX_BUILDING_COVERAGE: float = nfip_universes.NFIP_MAX_BUILDING_COVERAGE_USD
# NFIP maximum contents coverage for residential policies
NFIP_MAX_CONTENTS_COVERAGE: float = nfip_universes.NFIP_MAX_CONTENTS_COVERAGE_USD
# Mobile-home floor code under pre-RR2.0 occupancyType = 1 coding
MOBILE_HOME_FLOOR_CODE: int = 5

# Type alias for the attrition log entries: (filter_id, description, n_removed, n_remaining)
AttritionLog = list[tuple[str, str, int, int]]


# #####################################################################
# 4  HELPERS
# #####################################################################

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
        Unique filter identifier (e.g. "1", "12-25").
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


def apply_quality_filters(
    df: pd.DataFrame,
    attrition_log: AttritionLog,
) -> pd.DataFrame:
    """
    Apply all filters derived from 02_nfip_quality_check.py (loaded variables).

    Parameters
    ----------
    df : pd.DataFrame
        Pre-filtered dataset (from nfip_sfh_primary.parquet).
    attrition_log : AttritionLog
        Mutable attrition log; rows are appended in place.

    Returns
    -------
    pd.DataFrame
        Dataset after all quality filters.
    """
    # Filter 1: policyEffectiveDate — entries before 2022
    # Finding: 14 entries with policyEffectiveDate before 2022.
    df = apply_filter(
    df,
    df['policyEffectiveDate'].dt.year >= POLICY_EFFECTIVE_DATE_MIN_YEAR,
    "1", f"policyEffectiveDate < {POLICY_EFFECTIVE_DATE_MIN_YEAR}",
    attrition_log,
    )


    # Filter 2: policyTerminationDate — policies longer than MAX_POLICY_DURATION_DAYS
    # Finding: 113 policies with duration > 366 days.
    valid_dates = df['policyTerminationDate'].notnull()
    duration = (df['policyTerminationDate'] - df['policyEffectiveDate']).dt.days
    df = apply_filter(
        df,
        ~(valid_dates & (duration > MAX_POLICY_DURATION_DAYS)),
        "2", f"policy duration > {MAX_POLICY_DURATION_DAYS} days",
        attrition_log,
    )

    # Filter 3: censusTract — missing values
    # Finding: 32,633 records with no census tract.
    df = apply_filter(
        df,
        df['censusTract'].notnull(),
        "3", "censusTract missing",
        attrition_log,
    )

    # Filter 4: nfipRatedCommunityNumber — missing values
    # Finding: 35 missing entries (required for CRS matching).
    df = apply_filter(
        df,
        df['nfipRatedCommunityNumber'].notnull(),
        "4", "nfipRatedCommunityNumber missing",
        attrition_log,
    )

    # Filter 5: policyCost — zero or negative values
    # Finding: 2 negative and 1 zero policyCost entry.
    df = apply_filter(
        df,
        df['policyCost'] > 0,
        "5", "policyCost <= 0",
        attrition_log,
    )

    # Filter 6: totalBuildingInsuranceCoverage — above NFIP maximum
    # Finding: 94 entries exceed the NFIP SFH maximum of $250,000.
    df = apply_filter(
        df,
        df['totalBuildingInsuranceCoverage'] <= NFIP_MAX_BUILDING_COVERAGE,
        "6", f"totalBuildingInsuranceCoverage > ${NFIP_MAX_BUILDING_COVERAGE:,.0f}",
        attrition_log,
    )

    # Filter 7: totalContentsInsuranceCoverage — above NFIP maximum
    # Finding: entries exceeding the NFIP residential contents maximum of $100,000.
    df = apply_filter(
        df,
        df['totalContentsInsuranceCoverage'] <= NFIP_MAX_CONTENTS_COVERAGE,
        "7", f"totalContentsInsuranceCoverage > ${NFIP_MAX_CONTENTS_COVERAGE:,.0f}",
        attrition_log,
    )

    # Filter 8: buildingDeductibleCode — code H
    # Finding: code H (113 entries) applies exclusively to Group Flood Insurance
    # Policies, which are excluded by design.
    df = apply_filter(
        df,
        (df['buildingDeductibleCode'] != 'H') | df['buildingDeductibleCode'].isnull(),
        "8", "buildingDeductibleCode = 'H'",
        attrition_log,
    )

    # Filter 9: ratedFloodZone — null without floodZoneCurrent fallback
    # Finding: 318 of 321 null ratedFloodZone entries have no fallback.
    df = apply_filter(
        df,
        ~(df['ratedFloodZone'].isnull() & df['floodZoneCurrent'].isnull()),
        "9", "ratedFloodZone null (no fallback)",
        attrition_log,
    )

    # Filter 10: subsidizedRateType — emergency program entries
    # Finding: 49 entries with subsidizedRateType = 'E'.
    df = apply_filter(
        df,
        (df['subsidizedRateType'] != 'E') | df['subsidizedRateType'].isnull(),
        "10", "subsidizedRateType = 'E'",
        attrition_log,
    )

    # Filter 11: rateMethod — deprecated code I
    # Finding: undocumented rateMethod code I present.
    df = apply_filter(
        df,
        (df['rateMethod'] != 'I') | df['rateMethod'].isnull(),
        "11", "rateMethod = 'I'",
        attrition_log,
    )

    # Filter 12: disasterAssistanceCoverageRequiredCode — undefined code 3
    # Finding: 28 entries with code 3 (not defined in FEMA documentation).
    df = apply_filter(
        df,
        (df['disasterAssistanceCoverageRequiredCode'] != 3) |
        df['disasterAssistanceCoverageRequiredCode'].isnull(),
        "12", "disasterAssistanceCoverageRequiredCode = 3",
        attrition_log,
    )

    return df


def apply_explore_filters(
    df: pd.DataFrame,
    con: duckdb.DuckDBPyConnection,
    nfip_path: str,
    attrition_log: AttritionLog,
) -> pd.DataFrame:
    """
    Apply filters derived from 01_nfip_explore.py (non-loaded variables) via
    a DuckDB join on the raw parquet, then compute per-filter attrition counts.

    Parameters
    ----------
    df : pd.DataFrame
        Dataset after quality filters.
    con : duckdb.DuckDBPyConnection
        Active in-memory DuckDB connection.
    nfip_path : str
        Absolute path to the raw NFIP parquet file.
    attrition_log : AttritionLog
        Mutable attrition log; rows are appended in place.

    Returns
    -------
    pd.DataFrame
        Dataset after all explore filters.
    """
    print("\nApplying explore filters via join on raw parquet...")

    # Register current IDs as a DuckDB view to avoid large-array unnest
    ids_df = df[['id']].copy()
    con.register('ids_to_keep_view', ids_df)

    # Filters 13-26 come from the SINGLE universe definition rather than being
    # spelled out here. Under owner_sfh the clauses are exactly the ones that
    # stood in this query, which tests/test_universe_filters.py checks by
    # parsing THIS FILE — a copy in the test would drift with what it pins.
    _explore_sql = nfip_universes.explore_filter_sql(UNIVERSE, alias="r")

    filtered_df = con.execute(f"""
        SELECT k.id
        FROM ids_to_keep_view k
        JOIN read_parquet('{nfip_path}') r ON k.id = r.id
        WHERE {_explore_sql}
    """).df()

    print(f"  IDs surviving explore filters: {len(filtered_df):,}")
    if len(filtered_df) == 0:
        raise ValueError(
            "Explore filter returned 0 rows — check NFIP_PATH and column names."
        )

    df = apply_filter(
        df,
        df['id'].isin(set(filtered_df['id'])),
        "13-26", "explore.py filters (14 variables)",
        attrition_log,
    )

    # --- Per-filter attrition breakdown (reporting only; does not modify df) ---
    # Built from the SAME clause list as the WHERE above, so it reports the
    # universe that actually ran and cannot enumerate a filter that did not.
    # Each flag is "this row is REMOVED by this clause" under the applied
    # semantics — NULL counts as removed, EQ22-004 — and the reconciliation
    # assertion below is what stops the two from drifting again.
    print(f"\nComputing per-filter breakdown for explore filters "
          f"(universe: {UNIVERSE})...")
    _clauses = nfip_universes.explore_filter_clauses(UNIVERSE, alias="r")
    _flag_cols = [f"f_{fid}" for fid, _ in _clauses]
    _flag_sql = ",\n            ".join(
        f"{nfip_universes.failure_flag_sql(clause)} AS f_{fid}"
        for fid, clause in _clauses)
    flags_df = con.execute(f"""
        SELECT
            k.id,
            {_flag_sql}
        FROM ids_to_keep_view k
        JOIN read_parquet('{nfip_path}') r ON k.id = r.id
    """).df()

    flags_working = flags_df.copy()
    for (filter_id, clause), flag_col in zip(_clauses, _flag_cols):
        n_before = len(flags_working)
        # the flag is already "removed"; no fillna, because NULL was resolved
        # in SQL by the same rule the WHERE used
        flags_working = flags_working[~flags_working[flag_col].astype(bool)]
        n_removed = n_before - len(flags_working)
        attrition_log.append((filter_id, f"fails: {clause}", n_removed,
                              len(flags_working)))
        print(f"  Filter {filter_id:<3} | {clause[:48]:<48} "
              f"removed {n_removed:>8,} | remaining {len(flags_working):,}")

    # RECONCILIATION (EQ22-004). The breakdown applies the clauses one at a
    # time; the WHERE applies them at once. Those must end at the same number,
    # and when they did not it was invisible because nothing compared them.
    n_breakdown, n_applied = len(flags_working), len(filtered_df)
    if n_breakdown != n_applied:
        raise AssertionError(
            f"per-filter breakdown does not reconcile with the applied filter: "
            f"the breakdown keeps {n_breakdown:,} rows, the WHERE kept "
            f"{n_applied:,} (difference {n_breakdown - n_applied:+,}). The two "
            f"are built from the same clause list, so a difference means the "
            f"NULL handling of the flags and of the conjunction have diverged "
            f"(EQ22-004). Universe: {UNIVERSE}.")
    print(f"  reconciliation: breakdown and applied filter both keep "
          f"{n_applied:,} rows")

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
    print(f"  Starting sample: {n_start:,} records")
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


def main(allow_dirty: bool = False, force: bool = False) -> None:
    """Entry point: load, filter, report, and save the analysis-ready dataset."""
    # Artefacts that correspond to no commit cannot support a
    # reproducibility claim; an input superseded by something it was
    # derived from produces numbers about a sample that no longer
    # exists. Both checked before any work.
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    _started = time.time()
    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _git = core_io.require_clean_working_tree(_base, allow_dirty, "03_nfip_filters_applied.py")
    _inputs = stage_inputs(_base)
    _declared = core_io.validate_inputs(_inputs, _base)
    _stale = core_io.assert_inputs_not_stale(_inputs, _base, force, "03_nfip_filters_applied.py")
    filtered_path = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR, core_io.NFIP_PRIMARY_FILENAME)
    output_path   = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR, core_io.NFIP_ANALYSIS_FILENAME)

    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")

    print("Setup complete.")

    print("\nLoading pre-filtered dataset...")
    df = con.execute(f"SELECT * FROM read_parquet('{filtered_path}')").df()
    n_start = len(df)
    print(f"Records loaded: {n_start:,}")

    attrition_log: AttritionLog = []

    df = apply_quality_filters(df, attrition_log)
    df = apply_explore_filters(df, con, NFIP_PATH, attrition_log)

    print_attrition_report(attrition_log, n_start, len(df))

    print(f"\nSaving analysis dataset to {output_path}...")
    df.to_parquet(output_path, index=False)
    print(f"Saved {len(df):,} records to nfip_sfh_analysis.parquet.")

    # The provenance record. The printed report above says what happened,
    # for a human; it carries no digest, no git state and no environment,
    # so it cannot tie an artefact to a commit. This is the record that can.
    _manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="03_nfip_filters_applied.py",
        base_dir=_base,
        input_paths=[i.path for i in _inputs if os.path.exists(i.path)],
        outputs=[core_io.project_relative(output_path, _base)],
        runtime_seconds=time.time() - _started,
        git=_git,
        seed=None,          # this stage draws no randomness
        stale_inputs=_stale,
        extra={
            "role": "analysis-sample construction (stage 03)",
            "declared_inputs": _declared,
            "config": {"years": list(YEARS)},
        },
    )
    _manifest_rel = core_io.write_manifest(
        os.path.join(RUN_ROOT, OUT_MANIFEST), _manifest, _base)
    print(f"  {'provenance manifest':<44} {_manifest_rel}")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(
        description="Apply the NFIP quality and exploratory filters (stage 03).")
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
