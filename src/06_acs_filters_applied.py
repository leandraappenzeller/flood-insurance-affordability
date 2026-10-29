"""Merge the ACS tables and apply the median-income quality filter.

The stage builds the ACS analysis sample that the later stages share. It
merges the eight ACS tables of each analysis year on fips11, drops tracts
whose median household income (B19013) is suppressed, and writes one
analysis-ready ACS file per year. A year without an ACS vintage of its own
gets a flagged copy of its source vintage's file instead.

Notes
-----
Run::

    python src/06_acs_filters_applied.py [--allow-dirty] [--force]

Run after 04. The stage refuses a dirty working tree unless --allow-dirty
and a stale input unless --force, and the manifest records either
override.

B19013's median_hh_income alone decides the retained tract set. Every
other table joins inner, except B25119, which joins left and is never
filtered; `load_and_merge` asserts on every run that no join changes the
row count.

B25032 (tenure by units in structure) and B25118 (tenure by household
income) serve the equity reconstruction. 05_acs_quality_check.py measures
that each covers B19013's tract set exactly in both vintages (84,400 /
84,401, zero missing, zero extra), which is why they join inner like
B25003 and B25091. B25032 supplies the owner-occupied single-family
denominator owner_occ_sfh = owner_occ_sfh_detached +
owner_occ_sfh_attached (B25032_003E + B25032_004E) and the other eight
owner structure categories, so that the additivity identity can be
asserted. B25118 supplies the owner-occupied household-income bracket
distribution for the H7 affordability-measurement block; B19001 stays the
all-household universe and the H7 sensitivity.

B25119 (median household income by tenure) is kept for inspection only.
Its universe splits occupied housing units by tenure, so a tract can have
a valid median_hh_income and a suppressed owner or renter median; an
inner join would drop such a tract (see JOIN_TYPES).

One filter suffices. 05_acs_quality_check.py (B19001 CHECK 5c, B25003
CHECK 5a, B17001 CHECK 8) shows that the zero-population, zero-occupancy
and zero-universe tracts of B19001, B25003, B25091 and B17001 are strict
subsets of the tracts with a suppressed median_hh_income. The filter
therefore removes every tract with an undefined FIAR, homeownership,
"free and clear" or poverty ratio.

The stage keeps, for the main analysis, censored median- and median+
values of median_hh_income, tracts with a CV above 30%, tracts with a
suppressed B25119 tenure median, and tracts with owner_occ_sfh == 0;
robustness checks may exclude them later. A zero owner-occupied
single-family stock leaves the relative-presence ratio undefined, not the
tract invalid: the tract keeps its poverty, income, race and flood-risk
values and stays in every model that does not divide by it. The printed
attrition report gives the tract count removed per vintage, as in
03_nfip_filters_applied.py.

Inputs:

data/raw/acs_B17001_<year>.parquet
    From 04.
data/raw/acs_B19001_<year>.parquet
    From 04.
data/raw/acs_B19013_<year>.parquet
    From 04.
data/raw/acs_B25003_<year>.parquet
    From 04.
data/raw/acs_B25032_<year>.parquet
    From 04.
data/raw/acs_B25091_<year>.parquet
    From 04.
data/raw/acs_B25118_<year>.parquet
    From 04.
data/raw/acs_B25119_<year>.parquet
    From 04.

Outputs:

data/processed/acs_analysis_<year>.parquet
    Read by 07, 07b, 09b, 10_SQ2_indicators, sq2_hls, 10_SQ2_threshold,
    10b, 11, 11b, 11c.
output/tables/provenance/acs_filters_applied_manifest.json

Log output/logs/acs_filters_applied.log.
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

# Provenance layer: files, hashes, git, console.
import core_io

# YEARS comes from the run context, not from config, so a pass runs on its
# own pair. With FIA_PAIR unset it equals config.YEARS, values and list
# type, so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)

import pandas as pd

# 04 owns the vintage registry; loading it keeps one definition of which
# ACS year serves which analysis year.
_acs = core_io.load_sibling("04_acs_data_load.py", "_acs_for_06")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Data and output root. It equals BASE_DIR unless FIA_PAIR is set; then
# data/processed, output/tables and output/logs move under the pass tree,
# and BASE_DIR still names the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 2  PROVENANCE
# #####################################################################
ANALYSIS_NAME: str = ("ACS analysis sample: table merge and quality filters")
LOG_PATH: str = os.path.join("output", "logs", "acs_filters_applied.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "provenance",
                                 "acs_filters_applied_manifest.json")



def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """Return the raw ACS tables this stage merges, one per table and year.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    list of core_io.StageInput
        One entry per table of ACS_TABLES and analysis year:
        data/raw/acs_<table>_<year>.parquet, produced by 04.
    """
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

# Join type per table when merging onto the B19013 base. Unlisted tables
# join "inner", which suits tables whose universe is at least as wide as
# B19013's.
#
# B25119 joins "left". Its universe splits occupied housing units by
# tenure, and these subpopulation medians are suppressed more often than
# the all-household median. An inner join would drop a tract absent from
# B25119 from acs_analysis_{year}.parquet even when its median_hh_income is
# valid. A left join sets the missing values to NaN instead, and
# load_and_merge() asserts that the row count is unchanged, so a
# duplicate-key join cannot inflate it either.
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
AttritionLog = core_io.AttritionLog


# #####################################################################
# 4  HELPERS
# #####################################################################

#: Filter helper from core_io, shared with 03, 07 and 10_SQ2_threshold.
apply_filter = core_io.apply_filter


def load_and_merge(year: int, raw_dir: str,
                   tables: list[str] | tuple[str, ...] = ACS_TABLES,
                   filename_tmpl: str = "acs_{table}_{year}.parquet") -> pd.DataFrame:
    """Load the ACS tables of one year and merge them on fips11.

    Parameters
    ----------
    year : int
        Analysis year.
    raw_dir : str
        Absolute path of the directory that holds the table files.
    tables : list of str or tuple of str, default ACS_TABLES
        Tables to merge, base table first; main() merges all eight.
    filename_tmpl : str, default "acs_{table}_{year}.parquet"
        File name of one table, with {table} and {year} filled in; the
        default is 04's naming, which main() reads.

    Returns
    -------
    pandas.DataFrame
        Merged data, one row per census tract.

    Raises
    ------
    ValueError
        If a merge changes the row count.

    Notes
    -----
    The base table (B19013 in main()) supplies fips11, state_abbr,
    analysis_year and acs_vintage. The other tables lose the columns in
    DUPLICATE_COLS before merging, because every table carries the same
    values there (set per state in 04_acs_data_load.py). Each merge uses
    the join type from JOIN_TYPES (default "inner"). The row count is the
    analysis sample, so a join that drops or duplicates rows aborts the run
    instead of silently changing which tracts the FIAR results describe.
    """
    base_path = os.path.join(raw_dir, filename_tmpl.format(table=tables[0], year=year))
    df = pd.read_parquet(base_path)
    df = df.drop(columns=["name"])

    for table in tables[1:]:
        table_path = os.path.join(raw_dir, filename_tmpl.format(table=table, year=year))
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


def apply_acs_filters(df: pd.DataFrame, attrition_log: AttritionLog,
                      acs_vintage_source: int) -> pd.DataFrame:
    """Apply the ACS quality filter to one merged year and add vintage flags.

    Parameters
    ----------
    df : pandas.DataFrame
        One merged year from `load_and_merge`.
    attrition_log : core_io.AttritionLog
        Mutable log to which the filter appends its entry.
    acs_vintage_source : int
        ACS 5-year vintage the frame was built from; main() passes
        acs_vintage_for(year).

    Returns
    -------
    pandas.DataFrame
        Tracts with a non-missing median_hh_income, with
        acs_vintage_reused=False, acs_vintage_source and
        fiar_level_valid=True.
    """
    # Filter 1: median_hh_income missing (suppressed, E = NaN), from
    # 05_acs_quality_check.py, B19013 CHECK 2. It removes every tract with
    # an undefined FIAR denominator and with them the zero-population,
    # zero-occupancy and zero-universe tracts of B19001, B25003, B25091 and
    # B17001 (strict subsets, see 05 CHECKs 5c/5a/8).
    df = apply_filter(
        df,
        df["median_hh_income"].notna(),
        "1", "median_hh_income missing (suppressed)",
        attrition_log,
    )

    # Every frame carries the same three columns, so a reader can query them
    # without knowing which kind of year the frame holds.
    df["acs_vintage_reused"] = False
    df["acs_vintage_source"] = acs_vintage_source
    df["fiar_level_valid"] = True
    return df


def main(allow_dirty: bool = False, force: bool = False) -> None:
    """Build the analysis-ready ACS file of each year with its manifest.

    Parameters
    ----------
    allow_dirty : bool, default False
        Run even though the git working tree is dirty; the manifest records
        it.
    force : bool, default False
        Run even though a declared input is older than what it was derived
        from; the manifest records the overridden inputs.

    Raises
    ------
    FileNotFoundError
        If a year that reuses another vintage finds no file for that
        vintage.

    Notes
    -----
    For each analysis year the function reads the raw ACS tables, merges
    them on the tract key, applies the filter, prints the attrition report
    and writes data/processed/acs_analysis_<year>.parquet under the run
    root. A year without an ACS vintage of its own gets a flagged copy of
    its source vintage's file.
    """
    # Artefacts that correspond to no commit cannot support a
    # reproducibility claim, and an input superseded by something it was
    # derived from yields numbers about a sample that no longer exists.
    # Both are checked before any work.
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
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

        # A year with no ACS vintage of its own (2025) has no raw tables. Its
        # frame is the source vintage's frame, copied and flagged, so every
        # downstream reader sees that the covariates are not
        # contemporaneous. The flags travel in the data rather than in a
        # note, because a note gets lost.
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

        df = apply_acs_filters(df, attrition_log, _acs.acs_vintage_for(year))

        core_io.print_attrition_report(attrition_log, n_start, len(df))

        output_path = os.path.join(out_dir,
                                   core_io.ACS_ANALYSIS_FILENAME_TMPL.format(year=year))
        df.to_parquet(output_path, index=False)
        print(f"\nSaved {len(df):,} tracts to acs_analysis_{year}.parquet.")

    # The printed report is for a human and carries no digest, git state or
    # environment; the manifest ties the artefacts to a commit.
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
