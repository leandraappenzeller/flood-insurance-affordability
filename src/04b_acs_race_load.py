"""04b_acs_race_load.py - ACS B03002 race/ethnicity by tract (SQ3 supporting extension)

PURPOSE   Downloads ACS 5-year B03002 (+ B01001_001E as a cross-check) and
          writes validated race/ethnicity counts and shares per tract, for
          SQ3's composition models (11's H6).
INPUTS    (no file of the repository tree)
            the Census API (api.census.gov): B03002, and B01001 for the denominator cross-check
OUTPUTS   data/processed/acs_race_<year>.parquet  -> 11, 11b, 11c
          data/raw/acs_B01001_<year>.parquet  -> no stage (inspection artefact)
          data/raw/acs_B03002_<year>.parquet  -> no stage (inspection artefact)
          output/tables/provenance/acs_race_load_manifest.json
            the two raw pulls enter its manifest's /outputs at its next run (D4.8, D4.6-3)
            log output/logs/acs_race_load.log
RUN       python src/04b_acs_race_load.py [--allow-dirty] [--force]
CONTENTS   1 IMPORTS                                 (imports)
           2 PROVENANCE                              ANALYSIS_NAME
           3 TABLE DEFINITIONS                       RACE_TABLE
           4 DOWNLOAD                                download_table
           5 DERIVATION                              build_race_panel
           6 MAIN                                    main
CONTRACT  The Census API key is CENSUS_API_KEY in the gitignored config.py;
          passed to the API client, never printed or written. The per-state
          fetch, numeric conversion and sentinel handling are 04's, loaded
          through core_io.load_sibling.
REGISTER  (SQ3 composition; H6)

WHY THIS IS A SEPARATE STAGE RATHER THAN A NINTH TABLE IN 04_acs_data_load.py
-----------------------------------------------------------------------------
Adding B03002 to 04's TABLE_DEFINITIONS would be the tidier-looking change, but
04 is consumed by 06_acs_filters_applied.py, which produces
`acs_analysis_{YEAR}.parquet` — the file that defines the tract universe for
SQ1, SQ2 and SQ3 downstream. Re-running 04 and 06 to acquire ONE
supporting extension puts the canonical Equity sample at risk of moving for
reasons that have nothing to do with race.

This stage is therefore ADDITIVE: it writes new files and modifies none. The
race panel joins to SQ3's tract frame (11) on `fips11` at analysis time. The
Census API idiom is NOT duplicated — the per-state fetch, numeric conversion and
sentinel handling are imported from 04 through core_io.load_sibling, so the two
stages cannot drift apart.

RACE CODE ASSIGNMENT — read this before editing the variable list
-----------------------------------------------------------------------------
    B03002_003  Not Hispanic or Latino, White alone
    B03002_004  Not Hispanic or Latino, Black or African American alone
    B03002_005  Not Hispanic or Latino, American Indian and Alaska Native alone
    B03002_006  Not Hispanic or Latino, Asian alone
    B03002_012  Hispanic or Latino (any race)

B03002_005 is AIAN and B03002_006 is Asian. An earlier research-design brief in
this project transposed the two; the labels below are taken from the Census
variable metadata. No test holds them.

`Other` is a RESIDUAL, not a group: total minus White, Black, Hispanic, Asian.
It contains AIAN, NHPI, Some-other-race and Two-or-more-races populations. It
must never be labelled "minority", "other race" or "AIAN". AIAN is carried
separately as `aian_nh` for descriptive transparency only.
"""

# #####################################################################
# 1  IMPORTS
# #####################################################################
import argparse
import os
import sys
import time
from typing import Any

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import CENSUS_API_KEY, PROCESSED_DATA_DIR, RAW_DATA_DIR

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import core_io

# YEARS comes from the RUN CONTEXT, not from config, so a pass runs on its own
# pair. With FIA_PAIR unset this is exactly `config.YEARS` — same values, same
# list type — so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)

import pandas as pd
from census import Census  # type: ignore[import-untyped]

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# The per-state fetch loop, numeric conversion and Census sentinel handling all
# live in 04. Reaching them through the shared loader keeps ONE implementation.
_acs = core_io.load_sibling("04_acs_data_load.py", "acs_data_load")

# #####################################################################
# 2  PROVENANCE
# #####################################################################
ANALYSIS_NAME: str = ("ACS B03002 race/ethnicity by tract "
                      "(H9 supporting equity extension)")
LOG_PATH: str = os.path.join("output", "logs", "acs_race_load.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "provenance",
                                 "acs_race_load_manifest.json")



def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """No file inputs: this stage DOWNLOADS from the Census API.

    *base_dir* is accepted for the shared stage_inputs signature and unused;
    returns an empty list, so the staleness guard has nothing to compare."""
    return []


# #####################################################################
# 3  TABLE DEFINITIONS
# #####################################################################
# Labels follow 04's convention: one label per variable, positionally aligned.
RACE_TABLE: dict[str, Any] = {
    "description": "Hispanic or Latino Origin by Race (B03002)",
    "variables": ("NAME",
                  "B03002_001E",   # Total (the race denominator)
                  "B03002_003E",   # NH White alone
                  "B03002_004E",   # NH Black or African American alone
                  "B03002_005E",   # NH American Indian and Alaska Native alone
                  "B03002_006E",   # NH Asian alone
                  "B03002_012E"),  # Hispanic or Latino (any race)
    "labels":    ("name",
                  "race_total",
                  "white_nh_count",
                  "black_nh_count",
                  "aian_nh_count",
                  "asian_nh_count",
                  "hispanic_count"),
}

# Pulled ONLY to verify the S31 claim that B03002_001 == B01001_001 for
# positive-population tracts. It is not used to build any share.
POP_TABLE: dict[str, Any] = {
    "description": "Total Population (B01001) — denominator cross-check only",
    "variables": ("NAME", "B01001_001E"),
    "labels":    ("name", "total_pop_b01001"),
}

# The four modelled groups. `Other` is derived as a residual, never pulled.
MODELLED_GROUPS: tuple[str, ...] = ("white_nh", "black_nh", "hispanic", "asian_nh")

# Shares must sum to 1 for every positive-population tract. Census counts are
# integers that partition the table total exactly, so the only admissible
# departure is float rounding.
SHARE_SUM_TOLERANCE: float = 1e-9


# #####################################################################
# 4  DOWNLOAD
# #####################################################################
def raw_path(raw_dir: str, table_id: str, analysis_year: int) -> str:
    """Where download_table writes one raw pull: beside 04's tables, same naming.

    *raw_dir* is data/raw, *table_id* the ACS table ("B03002", "B01001"),
    *analysis_year* the year. Returns <raw_dir>/acs_<table_id>_<year>.parquet; main
    lists the same path among this stage's outputs (D4.6-3)."""
    return os.path.join(raw_dir, f"acs_{table_id}_{analysis_year}.parquet")


def download_table(c: Census, table_def: dict[str, Any], table_id: str,
                   analysis_year: int, out_dir: str) -> pd.DataFrame:
    """Pull one ACS table for every state + DC and write it to *out_dir*.

    Delegates to 04's fetch_state_table so the request shape, the FIPS
    construction and the failure semantics (log the state, keep going) are
    identical to the five tables already in the pipeline.

    *c* is the census client, *table_def* the table's TABLE_DEFINITIONS-style
    entry (variables and description), *table_id* the ACS table, *analysis_year*
    the year (its ACS vintage from 04's registry) and *out_dir* data/raw. Returns
    the national table as written; raises RuntimeError when no State returned
    data.
    """
    acs_vintage = _acs.acs_vintage_for(analysis_year)
    print(f"\nLoading {table_id} ({table_def['description']}) "
          f"— ACS {acs_vintage} — analysis year {analysis_year}")

    frames = [df for state in _acs.ALL_STATES
              if (df := _acs.fetch_state_table(
                  c.acs5, state, table_def, analysis_year, acs_vintage)) is not None]
    if not frames:
        raise RuntimeError(
            f"No data collected for {table_id} {analysis_year}. This stage "
            "raises rather than skipping the save: a partial race panel would "
            "silently narrow the H9 extension sample.")

    df = pd.concat(frames, ignore_index=True)
    df = _acs.convert_numeric_columns(df)
    df = _acs.handle_sentinels(df)

    path = raw_path(out_dir, table_id, analysis_year)
    df.to_parquet(path, index=False)
    print(f"  Saved: {os.path.basename(path)}  ({len(df):,} tracts, "
          f"{df['state_abbr'].nunique()} states)")
    return df


# #####################################################################
# 5  DERIVATION
# #####################################################################
def build_race_panel(race: pd.DataFrame, pop: pd.DataFrame) -> pd.DataFrame:
    """Counts -> validated shares, with the residual Other constructed last.

    Zero-population tracts keep their counts and receive NaN shares. They are
    NOT dropped here and NOT assigned zero: a tract with no population has an
    undefined composition, and which analyses can tolerate that is a decision
    for the consumer, not for the loader.
    """
    df = race.copy()
    df["fips11"] = df["fips11"].astype(str).str.zfill(11)

    # ---- S31: verify the denominator claim rather than inheriting it --------
    p = pop[["fips11", "total_pop_b01001"]].copy()
    p["fips11"] = p["fips11"].astype(str).str.zfill(11)
    df = df.merge(p, on="fips11", how="left")
    pos = df["race_total"] > 0
    agree = (df.loc[pos, "race_total"] == df.loc[pos, "total_pop_b01001"])
    df.attrs["denominator_check_n"] = int(pos.sum())
    df.attrs["denominator_check_agree"] = int(agree.sum())
    df.attrs["denominator_check_pct"] = float(100.0 * agree.mean()) if pos.any() else float("nan")
    print(f"\n  B03002_001 == B01001_001 for {int(agree.sum()):,} of "
          f"{int(pos.sum()):,} positive-population tracts "
          f"({100.0 * agree.mean():.4f}%)")

    # ---- residual Other ----------------------------------------------------
    modelled = df[["white_nh_count", "black_nh_count",
                   "hispanic_count", "asian_nh_count"]].sum(axis=1)
    df["other_count"] = df["race_total"] - modelled

    # ---- shares ------------------------------------------------------------
    tot = df["race_total"].astype(float)
    denom = tot.where(tot > 0)                       # 0 -> NaN, never a divide-by-zero
    for grp, col in (("white_nh", "white_nh_count"), ("black_nh", "black_nh_count"),
                     ("hispanic", "hispanic_count"), ("asian_nh", "asian_nh_count"),
                     ("other", "other_count"), ("aian_nh", "aian_nh_count")):
        df[f"{grp}_share"] = df[col] / denom

    df["zero_population"] = ~(tot > 0)
    return df


def validate_race_panel(df: pd.DataFrame) -> dict[str, Any]:
    """S33 composition validation. Reports; asserts only what is genuinely fatal.

    *df* is the tract race panel of one year (build_race_panel): the modelled
    group shares, other_share, zero_population and the B01001 denominator check
    in its attrs. Returns the report dict - tract counts, the largest share-sum
    residual and the counts outside SHARE_SUM_TOLERANCE, negative or out-of-range
    shares, missing shares and the denominator check - which main prints and
    records in the manifest."""
    share_cols = [f"{g}_share" for g in MODELLED_GROUPS] + ["other_share"]
    pos = ~df["zero_population"]
    s = df.loc[pos, share_cols].sum(axis=1)
    resid = (s - 1.0).abs()

    rep: dict[str, Any] = {
        "n_tracts": int(len(df)),
        "n_zero_population": int(df["zero_population"].sum()),
        "n_positive_population": int(pos.sum()),
        "max_abs_share_sum_residual": float(resid.max()) if len(resid) else 0.0,
        "n_share_sum_outside_tolerance": int((resid > SHARE_SUM_TOLERANCE).sum()),
        "n_negative_other_count": int((df["other_count"] < 0).sum()),
        "n_share_below_0": int((df[share_cols] < 0).any(axis=1).sum()),
        "n_share_above_1": int((df[share_cols] > 1).any(axis=1).sum()),
        "n_missing_share_positive_pop": int(df.loc[pos, share_cols].isna().any(axis=1).sum()),
        "denominator_check_n": df.attrs.get("denominator_check_n"),
        "denominator_check_agree": df.attrs.get("denominator_check_agree"),
        "denominator_check_pct": df.attrs.get("denominator_check_pct"),
    }

    print("\n  S33 composition validation")
    for k, v in rep.items():
        print(f"    {k:<34} {v}")

    # A negative residual Other means the five modelled counts exceed the table
    # total, which cannot happen if the variables are what their labels say.
    # That is a substantive inconsistency, not a rounding artefact — no clipping.
    if rep["n_negative_other_count"]:
        raise AssertionError(
            f"{rep['n_negative_other_count']} tracts have a NEGATIVE residual "
            "Other count. White + Black + Hispanic + Asian exceeds B03002_001, "
            "so at least one variable is not the group its label claims. This "
            "is not clipped: fix the variable mapping.")
    if rep["n_share_sum_outside_tolerance"]:
        raise AssertionError(
            f"{rep['n_share_sum_outside_tolerance']} positive-population tracts "
            f"have shares summing outside {SHARE_SUM_TOLERANCE} of 1 "
            f"(max residual {rep['max_abs_share_sum_residual']:.3e}).")
    if df["fips11"].duplicated().any():
        raise AssertionError("duplicate fips11 in the race panel.")
    return rep


# #####################################################################
# 6  MAIN
# #####################################################################
def main(allow_dirty: bool = False, force: bool = False) -> None:
    """Entry point: the race and ethnicity panel (B03002, B01001) for each analysis year.

    Downloads both tables from the Census API into data/raw/, builds and
    validates the tract panel (build_race_panel, validate_race_panel) and writes
    data/processed/acs_race_<year>.parquet under the run root, with its manifest
    (the raw pulls listed among the outputs, D4.8) and log.
    *allow_dirty* runs although the git tree is dirty (recorded in the manifest);
    *force* runs although a declared input is older than what it was derived from
    (the overridden inputs are recorded).
    Returns nothing."""
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    _started = time.time()
    _git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                              "04b_acs_race_load.py")
    _inputs = stage_inputs(BASE_DIR)
    _declared = core_io.validate_inputs(_inputs, BASE_DIR)
    _stale = core_io.assert_inputs_not_stale(_inputs, BASE_DIR, force,
                                             "04b_acs_race_load.py")
    raw_dir = os.path.join(BASE_DIR, RAW_DATA_DIR)
    proc_dir = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(proc_dir, exist_ok=True)

    c = Census(CENSUS_API_KEY)
    written: list[str] = []
    reports: dict[int, dict[str, Any]] = {}

    for analysis_year in YEARS:
        race = download_table(c, RACE_TABLE, "B03002", analysis_year, raw_dir)
        pop = download_table(c, POP_TABLE, "B01001", analysis_year, raw_dir)
        # D4.8 (D4.6-3): the two raw pulls are this stage's outputs too (04's
        # manifest no longer claims them).
        written += [raw_path(raw_dir, t, analysis_year) for t in ("B03002", "B01001")]

        panel = build_race_panel(race, pop)
        rep = validate_race_panel(panel)

        keep = (["fips11", "state_fips", "county_fips", "tract_fips", "state_abbr",
                 "analysis_year", "acs_vintage", "race_total", "total_pop_b01001",
                 "white_nh_count", "black_nh_count", "aian_nh_count",
                 "asian_nh_count", "hispanic_count", "other_count",
                 "zero_population"]
                + [f"{g}_share" for g in MODELLED_GROUPS]
                + ["other_share", "aian_nh_share"])
        out = panel[[c_ for c_ in keep if c_ in panel.columns]].copy()
        path = os.path.join(proc_dir,
                            core_io.ACS_RACE_FILENAME_TMPL.format(year=analysis_year))
        out.to_parquet(path, index=False)
        print(f"\n  Saved: {os.path.relpath(path, BASE_DIR)}  "
              f"({len(out):,} tracts, {rep['n_zero_population']:,} zero-population)")
        written.append(path)
        reports[analysis_year] = rep

    _manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="04b_acs_race_load.py",
        base_dir=BASE_DIR,
        input_paths=[],                 # downloads from the Census API
        outputs=[core_io.project_relative(p, BASE_DIR) for p in written],
        runtime_seconds=time.time() - _started,
        git=_git,
        seed=None,                      # this stage draws no randomness
        stale_inputs=_stale,
        extra={
            "role": ("ACS B03002 race/ethnicity panel for the H9 supporting "
                     "equity extension; ADDITIVE — modifies no canonical file"),
            "declared_inputs": _declared,
            "config": {
                "table": "B03002",
                "denominator": "B03002_001",
                "modelled_groups": list(MODELLED_GROUPS),
                "other": "residual = total - White - Black - Hispanic - Asian",
                "aian_code": "B03002_005",
                "asian_code": "B03002_006",
                "share_sum_tolerance": SHARE_SUM_TOLERANCE,
                "years": list(YEARS),
                "validation": {str(k): v for k, v in reports.items()},
            },
        },
    )
    _rel = core_io.write_manifest(os.path.join(RUN_ROOT, OUT_MANIFEST),
                                  _manifest, BASE_DIR)
    print(f"\n  {'provenance manifest':<44} {_rel}")
    print("\nScript finished.")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(description=ANALYSIS_NAME)
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is stale.")
    _args = _parser.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
