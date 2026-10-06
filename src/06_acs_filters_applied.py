"""06_acs_filters_applied.py - merge the ACS tables and apply the one quality filter

PURPOSE   Merges the eight ACS tables on fips11 and applies the single filter
          motivated by 05 (median_hh_income suppressed); writes the
          analysis-ready ACS file per year.
INPUTS    data/raw/acs_{TABLE}_{YEAR}.parquet -> 04 (B19013, B19001, B25003,
            B25091, B17001, B25119, B25032, B25118)
OUTPUTS   data/processed/acs_analysis_{YEAR}.parquet -> 07, 07b, 09b,
            10_SQ2_indicators, 10, 11, 11b, sq1_core; manifest
            output/tables/provenance/acs_filters_applied_manifest.json; log
            output/logs/acs_filters_applied.log
RUN       python src/06_acs_filters_applied.py [--allow-dirty] [--force]
CONTENTS   1 IMPORTS                                 (imports)
           2 PROVENANCE                              ANALYSIS_NAME
           3 CONSTANTS                               ACS_TABLES
           4 HELPERS                                 apply_filter
CONTRACT  The retained tract set is decided by B19013's median_hh_income
          alone; every other table joins INNER (asserted row count) except
          B25119, which joins LEFT and is never filtered.
REGISTER  (05 CHECK 5a, 5c, 8)

Merges the eight ACS tables on fips11 and applies the single filter
motivated by 05_acs_quality_check.py.

B25032 (tenure by units in structure) and B25118 (tenure by household income)
are loaded for the equity reconstruction. Both are ADDITIVE: the retained tract
set is decided by B19013's median_hh_income alone, and 05_acs_quality_check.py
measures that each covers B19013's tract set exactly in both vintages (84,400 /
84,401, zero missing, zero extra), which is why they join INNER like B25003 and
B25091 rather than LEFT like B25119. The row-count assertion in
load_and_merge() is what enforces that, on every run.

  B25032 supplies the audited owner-occupied single-family denominator
         owner_occ_sfh = owner_occ_sfh_detached + owner_occ_sfh_attached
         (B25032_003E + B25032_004E), plus the remaining eight owner
         structure categories so the additivity identity can be asserted.
  B25118 supplies the owner-occupied household-income bracket distribution
         used by the H7 affordability-measurement block. It does NOT replace
         B19001, which stays the all-household universe and the H7 sensitivity.

B25119 (median household income by tenure) is carried along for later
inspection only. It is joined LEFT, not inner, and no filter is applied to
any of its columns, so it cannot alter the analysis sample: the retained
tract set is determined exactly as before, by B19013's median_hh_income.
Its universe (occupied housing units split by tenure) is a subpopulation
universe, so a tract can carry a valid median_hh_income and still have a
suppressed owner- or renter-occupied median; under an inner join such a
tract would be silently dropped. See JOIN_TYPES below.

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
  - tracts with a suppressed B25119 tenure median (median_hh_income_owner /
    median_hh_income_renter / median_hh_income_tenure_total = NaN). No filter
    is applied on any B25119 column — see the note above.
  - tracts with owner_occ_sfh == 0 (B25032). Zero owner-occupied single-family
    stock makes the relative-presence RATIO undefined, not the tract invalid:
    the tract keeps its poverty, income, race and flood-risk values and stays in
    every model that does not divide by it. The ratio is left undefined there
    and the count is reported, rather than the tract being dropped.

The attrition report below is far less informative than its NFIP counterpart
(03_nfip_filters_applied.py) — ACS data are pre-processed by the Census
Bureau and only one filter applies — but is included for consistency and
to document the exact tract counts removed per vintage.
"""

# #####################################################################
# 1  IMPORTS
# #####################################################################
import argparse
import os
import sys
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import PROCESSED_DATA_DIR, RAW_DATA_DIR

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# The neutral provenance layer - files, hashes, git, console.
import core_io

# YEARS comes from the RUN CONTEXT, not from config, so a pass runs on its own
# pair. With FIA_PAIR unset this is exactly `config.YEARS` — same values, same
# list type — so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)

import pandas as pd

# 04 owns the vintage registry; reaching it keeps ONE definition of which
# ACS year answers for which analysis year.
_acs = core_io.load_sibling("04_acs_data_load.py", "_acs_for_06")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 2  PROVENANCE
# #####################################################################
ANALYSIS_NAME: str = ("ACS analysis sample: table merge and quality filters")
LOG_PATH: str = os.path.join("output", "logs", "acs_filters_applied.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "provenance",
                                 "acs_filters_applied_manifest.json")



def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """Every raw ACS table this stage merges, one per (table, year)."""
    raw = os.path.join(base_dir, RAW_DATA_DIR)
    return [core_io.StageInput(
        path=os.path.join(raw, f"acs_{table}_{year}.parquet"),
        produced_by="04_acs_data_load.py")
        for year in YEARS for table in ACS_TABLES]

# #####################################################################
# 3  CONSTANTS
# #####################################################################
# ACS tables merged on fips11. B19013 is the base table (provides the
# FIAR denominator, median_hh_income, used for the quality filter).
ACS_TABLES: list[str] = ["B19013", "B19001", "B25003", "B25091", "B17001", "B25119",
                         "B25032", "B25118"]

# Join type per table, applied when merging onto the B19013 base. Tables not
# listed here default to "inner", the correct choice for tables whose universe
# is at least as wide as B19013's.
#
# B25119 is the exception. Its universe is occupied housing units SPLIT BY
# TENURE, i.e. two subpopulations, and subpopulation medians are suppressed
# more often than the all-household median. Under an inner join, any tract
# absent from B25119 would be dropped from acs_analysis_{year}.parquet even
# when its median_hh_income is perfectly valid — silently shrinking the
# analysis sample behind the existing FIAR results. A left join makes the
# missing rows NaN instead of dropping the tract, and load_and_merge() asserts
# the row count is unchanged, so a duplicate-key join cannot inflate it either.
JOIN_TYPES: dict[str, str] = {
    "B25119": "left",
}

# Columns duplicated across tables (added per-table in 04_acs_data_load.py);
# dropped from all but the base table before merging.
DUPLICATE_COLS: list[str] = [
    "name", "state_abbr", "analysis_year", "acs_vintage",
    "state_fips", "county_fips", "tract_fips",
]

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

    Each merge uses the join type from JOIN_TYPES (default "inner") and then
    ASSERTS that the row count is unchanged. The row count is the analysis
    sample: an inner join that drops rows, or a left join that duplicates them,
    silently changes which tracts the downstream FIAR results describe. That
    must abort the run, not print a warning and continue.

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

        how = JOIN_TYPES.get(table, "inner")
        n_before = len(df)
        df = df.merge(df_table, on="fips11", how=how)
        if len(df) != n_before:
            raise ValueError(
                f"merge with {table} (how='{how}') changed the row count "
                f"({n_before:,} -> {len(df):,}). The analysis sample must not "
                f"change when a table is joined; fix the join before continuing.")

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


def main(allow_dirty: bool = False, force: bool = False) -> None:
    """Entry point: load, merge, filter, report, and save analysis-ready ACS datasets."""
    # Artefacts that correspond to no commit cannot support a
    # reproducibility claim; an input superseded by something it was
    # derived from produces numbers about a sample that no longer
    # exists. Both checked before any work.
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    _started = time.time()
    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _git = core_io.require_clean_working_tree(_base, allow_dirty, "06_acs_filters_applied.py")
    _inputs = stage_inputs(_base)
    _declared = core_io.validate_inputs(_inputs, _base)
    _stale = core_io.assert_inputs_not_stale(_inputs, _base, force, "06_acs_filters_applied.py")
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    raw_dir  = os.path.join(base_dir, RAW_DATA_DIR)
    out_dir  = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)
    os.makedirs(out_dir, exist_ok=True)

    print("Setup complete.")

    for year in YEARS:
        print(f"\n{'=' * 60}")
        print(f"Analysis Year {year}")
        print(f"{'=' * 60}")

        # A year with no ACS vintage of its own (2025) is not built from raw
        # tables — there are none. Its frame is the SOURCE vintage's frame,
        # copied and flagged, so that every downstream reader can see that the
        # covariates are not contemporaneous. The flags travel IN THE DATA
        # rather than in a note, because the note is what gets lost.
        if not _acs.acs_level_is_valid(year):
            source = _acs.ACS_DENOMINATOR_REUSE[year]
            src_path = os.path.join(out_dir,
                                    core_io.ACS_ANALYSIS_FILENAME_TMPL.format(year=source))
            if not os.path.exists(src_path):
                raise FileNotFoundError(
                    f"analysis year {year} reuses the {source} vintage as its "
                    f"denominator, but {src_path} does not exist. Run stage 06 "
                    f"for {source} first.")
            df = pd.read_parquet(src_path)
            df["acs_vintage_reused"] = True
            df["acs_vintage_source"] = source
            df["fiar_level_valid"] = False
            out_path = os.path.join(out_dir, core_io.ACS_ANALYSIS_FILENAME_TMPL.format(year=year))
            df.to_parquet(out_path, index=False)
            print(f"  no ACS vintage ends in {year}: reusing the {source} frame "
                  f"as the CHANGE denominator ({len(df):,} tracts).")
            print(f"  acs_vintage_reused=True, acs_vintage_source={source}, "
                  f"fiar_level_valid=False — no level statistic is valid for "
                  f"{year} (docs/decisions_sq2.md, D-G item 3).")
            continue

        joins = ", ".join(
            f"{t} ({JOIN_TYPES.get(t, 'inner')})" for t in ACS_TABLES[1:])
        print(f"\nLoading and merging {len(ACS_TABLES)} ACS tables "
              f"(base {ACS_TABLES[0]}; {joins})...")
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

        # The same three columns on every frame, so a reader never has to know
        # which kind of year they are looking at to ask the question.
        df["acs_vintage_reused"] = False
        df["acs_vintage_source"] = _acs.acs_vintage_for(year)
        df["fiar_level_valid"] = True

        output_path = os.path.join(out_dir,
                                   core_io.ACS_ANALYSIS_FILENAME_TMPL.format(year=year))
        df.to_parquet(output_path, index=False)
        print(f"\nSaved {len(df):,} tracts to acs_analysis_{year}.parquet.")

    # The provenance record. The printed report above says what happened,
    # for a human; it carries no digest, no git state and no environment,
    # so it cannot tie an artefact to a commit. This is the record that can.
    _manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="06_acs_filters_applied.py",
        base_dir=_base,
        input_paths=[i.path for i in _inputs if os.path.exists(i.path)],
        outputs=[core_io.project_relative(
                     os.path.join(out_dir, core_io.ACS_ANALYSIS_FILENAME_TMPL.format(year=y)),
                     _base)
                 for y in YEARS],
        runtime_seconds=time.time() - _started,
        git=_git,
        seed=None,          # this stage draws no randomness
        stale_inputs=_stale,
        extra={
            "role": "ACS analysis-sample construction (stage 06)",
            "declared_inputs": _declared,
            "config": {"years": list(YEARS), "acs_tables": list(ACS_TABLES)},
        },
    )
    _manifest_rel = core_io.write_manifest(
        os.path.join(RUN_ROOT, OUT_MANIFEST), _manifest, _base)
    print(f"  {'provenance manifest':<44} {_manifest_rel}")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(
        description="Merge and filter the ACS tables into the analysis sample (stage 06).")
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
