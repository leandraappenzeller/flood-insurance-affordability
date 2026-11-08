"""Apply the NFIP quality and exploratory filters to the SFH extract.

The stage applies every filter motivated by the measurements in
01_nfip_explore.py and 02_nfip_quality_check.py and writes the
analysis-ready owner-occupied single-family extract. Filters 1-12 act on
variables that 00 loads and run on nfip_sfh_primary.parquet. Filters
13-26 act on variables 00 does not load and run on the raw parquet
through a DuckDB join on id.

Notes
-----
Run::

    python src/preprocessing/03_nfip_filters_applied.py [--allow-dirty] [--force]

Run after 00, on the primary run or in a pass. The stage refuses a stale
input unless --force, and the manifest records the override. On a dirty
working tree it warns, and the manifest records the commit and the
changed files.

The stage holds no in-force code: "in force in year Y" is
07_acs_nfip_match.in_force_predicate. Filters 13-26 come from
nfip_universes, the one universe definition that 00 also reads. Filters
18 (numberOfFloorsInInsuredBuilding) and 23 (buildingDescriptionCode)
keep NULL values, which 01 drops. Filters 1-12 note their motivating
finding where they are applied, with the counts 02 measures on 00's file
(before any filter) for the 2026-08 re-pull of the OpenFEMA extract.

Inputs:

data/processed/nfip_sfh_primary.parquet
    From 00.

Also the raw extract, for the variables 00 does not carry (joined on
id). In a pass the stage declares and reads the pass tree's
nfip_sfh_primary.

Outputs:

data/processed/nfip_sfh_analysis.parquet
    Read by 07, 07b, 09, 09b, 10_SQ2_indicators, sq2_hls, 10_SQ2_threshold,
    10b, 10d, 10e, 11, 11b, 11c, 13, 15.
output/tables/provenance/nfip_filters_applied_manifest.json

Log output/logs/nfip_filters_applied.log.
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
import sys
import time

# Provenance layer: files, hashes, git, console.
import core_io
from config import NFIP_PATH, PROCESSED_DATA_DIR

# YEARS comes from the run context, not from config, so a pass runs on its
# own pair. With FIA_PAIR unset it equals config.YEARS, values and list
# type, so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)

import duckdb

# Data and output root. It equals the repository root unless FIA_PAIR is
# set; then data/processed, output/tables and output/logs move under the
# pass tree, and main's `_base` still names the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 2  PROVENANCE
# #####################################################################
ANALYSIS_NAME: str = ("NFIP analysis sample: quality and exploratory filters applied")
LOG_PATH: str = os.path.join("output", "logs", "nfip_filters_applied.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "provenance",
                                 "nfip_filters_applied_manifest.json")



def stage_inputs(base_dir: str, run_root: str | None = None) -> list[core_io.StageInput]:
    """Return the pre-filtered extract of the run's own tree.

    Parameters
    ----------
    base_dir : str
        Repository root.
    run_root : str or None, optional
        Data root of the run; `base_dir` when None. In a pass the stage
        thus declares, and hashes, the file it reads.

    Returns
    -------
    list of core_io.StageInput
        One entry: data/processed/nfip_sfh_primary.parquet, produced by
        00 from the raw extract.
    """
    proc = os.path.join(run_root or base_dir, PROCESSED_DATA_DIR)
    return [core_io.StageInput(
        path=os.path.join(proc, core_io.NFIP_PRIMARY_FILENAME),
        produced_by="00_nfip_data_load.py",
        depends_on=(NFIP_PATH,))]
import pandas as pd

# Stage 00 reads the same universe module, so the occupancy selector and
# filter 18 cannot drift apart.
import nfip_universes

# The one universe: owner-occupied SFH.
UNIVERSE: str = nfip_universes.PRIMARY_UNIVERSE

# #####################################################################
# 3  CONSTANTS
# #####################################################################
ANALYSIS_YEAR_MIN = min(YEARS)
# A policy that terminates on the last day of ANALYSIS_YEAR_MIN can have
# started up to MAX_POLICY_DURATION_DAYS earlier, in the prior calendar year.
POLICY_EFFECTIVE_DATE_MIN_YEAR: int = ANALYSIS_YEAR_MIN - 1  # 2022 on the primary pair
# Maximum plausible annual policy duration; 366 allows for a leap year.
MAX_POLICY_DURATION_DAYS: int = 366
# NFIP maximum building coverage for SFH (float to match the parquet column).
NFIP_MAX_BUILDING_COVERAGE: float = nfip_universes.NFIP_MAX_BUILDING_COVERAGE_USD
# NFIP maximum contents coverage for residential policies.
NFIP_MAX_CONTENTS_COVERAGE: float = nfip_universes.NFIP_MAX_CONTENTS_COVERAGE_USD

# Attrition log entries: (filter_id, description, n_removed, n_remaining).
AttritionLog = core_io.AttritionLog
# Prefix of the per-filter breakdown rows of filters 13-26 in the log. Those
# rows restate the combined "13-26" row, so the report prints them apart.
BREAKDOWN_PREFIX: str = "fails: "


# #####################################################################
# 4  HELPERS
# #####################################################################

#: core_io's helper, also used by 06, 07, 09f and 10_SQ2_threshold.
apply_filter = core_io.apply_filter


def _split_breakdown(
    attrition_log: AttritionLog,
) -> tuple[AttritionLog, AttritionLog]:
    """Split the log into the filter steps and the breakdown of 13-26.

    Notes
    -----
    The breakdown rows are those whose description starts with
    BREAKDOWN_PREFIX. They stay in the shared log, which 09f writes in
    full, and only the printed report keeps them apart, so the Removed
    column of the main table adds up to its total.
    """
    steps = [r for r in attrition_log if not r[1].startswith(BREAKDOWN_PREFIX)]
    breakdown = [r for r in attrition_log if r[1].startswith(BREAKDOWN_PREFIX)]
    return steps, breakdown


def apply_quality_filters(
    df: pd.DataFrame,
    attrition_log: AttritionLog,
    effective_date_min_year: int = POLICY_EFFECTIVE_DATE_MIN_YEAR,
) -> pd.DataFrame:
    """Apply filters 1-12, derived from 02_nfip_quality_check.py.

    Parameters
    ----------
    df : pandas.DataFrame
        Pre-filtered records from nfip_sfh_primary.parquet.
    attrition_log : AttritionLog
        Attrition log; one row per filter is appended in place.
    effective_date_min_year : int, optional
        Filter 1's lower bound on the policyEffectiveDate year; defaults
        to POLICY_EFFECTIVE_DATE_MIN_YEAR, which main uses. A caller that
        filters another snapshot year passes its own bound.

    Returns
    -------
    pandas.DataFrame
        Records that pass all twelve filters.
    """
    # Filter 1: policyEffectiveDate before effective_date_min_year.
    # Finding: 14 entries with policyEffectiveDate before 2022.
    df = apply_filter(
    df,
    df['policyEffectiveDate'].dt.year >= effective_date_min_year,
    "1", f"policyEffectiveDate < {effective_date_min_year}",
    attrition_log,
    )


    # Filter 2: policyTerminationDate — policies longer than MAX_POLICY_DURATION_DAYS
    # Finding: 53 policies with duration > 366 days.
    valid_dates = df['policyTerminationDate'].notnull()
    duration = (df['policyTerminationDate'] - df['policyEffectiveDate']).dt.days
    df = apply_filter(
        df,
        ~(valid_dates & (duration > MAX_POLICY_DURATION_DAYS)),
        "2", f"policy duration > {MAX_POLICY_DURATION_DAYS} days",
        attrition_log,
    )

    # Filter 3: censusTract — missing values
    # Finding: 32,705 records (0.35%) with no census tract.
    df = apply_filter(
        df,
        df['censusTract'].notnull(),
        "3", "censusTract missing",
        attrition_log,
    )

    # Filter 4: nfipRatedCommunityNumber — missing values
    # Finding: 35 missing entries (required for CRS matching); the earlier
    # filters already remove them.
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
    # Finding: 139 entries exceed the NFIP SFH maximum of $250,000.
    df = apply_filter(
        df,
        df['totalBuildingInsuranceCoverage'] <= NFIP_MAX_BUILDING_COVERAGE,
        "6", f"totalBuildingInsuranceCoverage > ${NFIP_MAX_BUILDING_COVERAGE:,.0f}",
        attrition_log,
    )

    # Filter 7: totalContentsInsuranceCoverage — above NFIP maximum
    # Finding: 13 entries exceed the NFIP residential contents maximum of $100,000.
    df = apply_filter(
        df,
        df['totalContentsInsuranceCoverage'] <= NFIP_MAX_CONTENTS_COVERAGE,
        "7", f"totalContentsInsuranceCoverage > ${NFIP_MAX_CONTENTS_COVERAGE:,.0f}",
        attrition_log,
    )

    # Filter 8: buildingDeductibleCode — code H
    # Finding: code H (53 entries) applies exclusively to Group Flood Insurance
    # Policies, which are excluded by design.
    df = apply_filter(
        df,
        (df['buildingDeductibleCode'] != 'H') | df['buildingDeductibleCode'].isnull(),
        "8", "buildingDeductibleCode = 'H'",
        attrition_log,
    )

    # Filter 9: ratedFloodZone — null without floodZoneCurrent fallback
    # Finding: 314 of 317 null ratedFloodZone entries have no fallback.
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
    """Apply filters 13-26, derived from 01_nfip_explore.py.

    The filters act on variables that 00 does not load, so the function
    joins the raw parquet on id in DuckDB. It then logs how many records
    each clause removes in turn.

    Parameters
    ----------
    df : pandas.DataFrame
        Records after the quality filters.
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    nfip_path : str
        Absolute path of the raw NFIP parquet file.
    attrition_log : AttritionLog
        Attrition log; rows are appended in place.

    Returns
    -------
    pandas.DataFrame
        Records that pass all fourteen filters.

    Raises
    ------
    ValueError
        If no record passes the filters.
    AssertionError
        If the per-filter breakdown keeps a different number of rows than
        the combined WHERE clause.
    """
    print("\nApplying explore filters via join on raw parquet...")

    # A registered view avoids unnesting a large id array.
    ids_df = df[['id']].copy()
    con.register('ids_to_keep_view', ids_df)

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
        "13-26", "filters 13-26 (01_nfip_explore.py, 14 variables)",
        attrition_log,
    )

    # Per-filter attrition breakdown, for reporting only. It uses the same
    # clause list as the WHERE above, so it reports the universe that ran.
    # Each flag means "this clause removes the row", with NULL counted as
    # removed as in the WHERE; the reconciliation below checks the two agree.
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
    for (filter_id, clause), flag_col in zip(_clauses, _flag_cols, strict=True):
        n_before = len(flags_working)
        # No fillna: SQL already resolved NULL by the rule the WHERE uses.
        flags_working = flags_working[~flags_working[flag_col].astype(bool)]
        n_removed = n_before - len(flags_working)
        attrition_log.append((filter_id, f"{BREAKDOWN_PREFIX}{clause}", n_removed,
                              len(flags_working)))
        print(f"  Filter {filter_id:<3} | {clause[:48]:<48} "
              f"removed {n_removed:>8,} | remaining {len(flags_working):,}")

    # Reconciliation: the breakdown applies the clauses one at a time, the
    # WHERE all at once, and both must keep the same rows.
    n_breakdown, n_applied = len(flags_working), len(filtered_df)
    if n_breakdown != n_applied:
        raise AssertionError(
            f"per-filter breakdown does not reconcile with the applied filter: "
            f"the breakdown keeps {n_breakdown:,} rows, the WHERE kept "
            f"{n_applied:,} (difference {n_breakdown - n_applied:+,}). The two "
            f"are built from the same clause list, so a difference means the "
            f"NULL handling of the flags and of the conjunction have diverged. "
            f"Universe: {UNIVERSE}.")
    print(f"  reconciliation: breakdown and applied filter both keep "
          f"{n_applied:,} rows")

    return df


def main(allow_dirty: bool = False, force: bool = False) -> None:
    """Filter the extract, print the attrition report and save the result.

    Parameters
    ----------
    allow_dirty : bool, default False
        Mark the run as deliberately dirty in the manifest; the run is not refused.
    force : bool, default False
        Run although a declared input is older than what it was derived
        from; the manifest records the overridden inputs.
    """
    # Outputs of no commit cannot support a reproducibility claim, and a
    # stale input describes a sample that no longer exists; both are checked
    # before any work.
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    _started = time.time()
    _base = os.fspath(REPO_ROOT)
    _git = core_io.require_clean_working_tree(_base, allow_dirty, "03_nfip_filters_applied.py")
    _inputs = stage_inputs(_base, RUN_ROOT)
    _declared = core_io.validate_inputs(_inputs, _base)
    _stale = core_io.assert_inputs_not_stale(_inputs, _base, force, "03_nfip_filters_applied.py")
    # Read the file that stage_inputs declares, through the same path.
    filtered_path = _inputs[0].path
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

    _steps, _breakdown = _split_breakdown(attrition_log)
    core_io.print_attrition_report(_steps, n_start, len(df), unit="records")
    if _breakdown:
        # The clauses applied in turn; their sum is the "13-26" row above.
        print("\nBreakdown of filters 13-26 (included in the 13-26 row above):")
        _n_in = _breakdown[0][2] + _breakdown[0][3]
        core_io.print_attrition_report(_breakdown, _n_in, _breakdown[-1][3],
                                       unit="records")

    print(f"\nSaving analysis dataset to {output_path}...")
    df.to_parquet(output_path, index=False)
    print(f"Saved {len(df):,} records to nfip_sfh_analysis.parquet.")

    # The printed report has no digest, git state or environment; the
    # manifest ties the output to a commit.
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
                         help="mark the run as deliberately dirty in the manifest; the "
                              "run is not refused. Results from such a run correspond to no "
                              "commit and must not be cited as reproducible from one.")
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
