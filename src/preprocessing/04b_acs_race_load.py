"""Download ACS B03002 race and ethnicity counts and shares per tract.

The stage serves SQ3's composition models (11's H6). It downloads the ACS
5-year table B03002, and B01001_001E as a denominator cross-check, from
the Census API and writes validated race and ethnicity counts and shares
per tract and year.

Notes
-----
Run::

    python src/preprocessing/04b_acs_race_load.py [--allow-dirty] [--force]

The stage runs on the primary run only and refuses a pass, because the
pass's second year has no ACS vintage of its own (04's
ACS_DENOMINATOR_REUSE). It declares no file input, so --force is accepted
for a uniform command line and changes nothing. The Census API key is
CENSUS_API_KEY in the gitignored config.py; the stage passes it to the API
client and never prints or writes it.

B03002 is a separate stage, not a ninth table in 04, because 04 feeds 06,
which defines the tract universe for SQ1-SQ3; re-running both for a
supporting table would risk moving that sample for reasons unrelated to
race. The stage writes new files only, and 11 joins the panel on fips11.
The per-state fetch, numeric conversion and sentinel handling come from 04
through core_io.load_sibling, so the two stages cannot drift apart.

The variable codes follow the Census variable metadata; no test holds
them. B03002_005 is non-Hispanic AIAN and B03002_006 non-Hispanic Asian.
`Other` is a residual, not a group: the total minus White, Black,
Hispanic and Asian, so it contains AIAN, NHPI, Some-other-race and
Two-or-more-races populations. It must not be labelled "minority", "other
race" or "AIAN". AIAN is carried separately as `aian_nh` for descriptive
transparency only.

Inputs:

No tracked file.

The Census API (api.census.gov): B03002, and B01001 for the denominator
cross-check.

Outputs:

data/processed/acs_race_<year>.parquet
    Read by 11, 11b, 11c.
data/raw/acs_B01001_<year>.parquet
    Read by no stage (inspection file).
data/raw/acs_B03002_<year>.parquet
    Read by no stage (inspection file).
output/tables/provenance/acs_race_load_manifest.json

The committed manifest predates the raw-pull listing; a re-run adds the
two raw pulls to its outputs. Log output/logs/acs_race_load.log.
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
from typing import Any

import core_io
from config import CENSUS_API_KEY, PROCESSED_DATA_DIR, RAW_DATA_DIR

# YEARS comes from the run context. main() refuses a pass, so whenever the
# stage runs it equals config.YEARS, values and list type (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)

import pandas as pd
from census import Census  # type: ignore[import-untyped]

BASE_DIR = os.fspath(REPO_ROOT)
# Data and output root. It equals BASE_DIR unless FIA_PAIR is set; then
# data/processed, output/tables and output/logs move under the pass tree,
# and BASE_DIR still names the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# The per-state fetch, numeric conversion and sentinel handling live in 04;
# the shared loader keeps one implementation.
_acs = core_io.load_sibling("04_acs_data_load.py", "acs_data_load")

# #####################################################################
# 2  PROVENANCE
# #####################################################################
ANALYSIS_NAME: str = ("ACS B03002 race/ethnicity by tract "
                      "(H6 supporting equity extension)")
LOG_PATH: str = os.path.join("output", "logs", "acs_race_load.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "provenance",
                                 "acs_race_load_manifest.json")



def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """Return no file inputs, because the stage downloads from the Census API.

    Parameters
    ----------
    base_dir : str
        Repository root; unused, accepted for the shared signature.

    Returns
    -------
    list of core_io.StageInput
        An empty list, so the staleness guard has nothing to compare.
    """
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

# Pulled only to verify that B03002_001 == B01001_001 for positive-population
# tracts. It is not used to build any share.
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
    """Return the path of one raw pull, named like 04's tables.

    Parameters
    ----------
    raw_dir : str
        The data/raw directory.
    table_id : str
        ACS table, "B03002" or "B01001".
    analysis_year : int
        Analysis year.

    Returns
    -------
    str
        <raw_dir>/acs_<table_id>_<analysis_year>.parquet; main() lists the
        same path among the stage's outputs.
    """
    return os.path.join(raw_dir, f"acs_{table_id}_{analysis_year}.parquet")


def download_table(c: Census, table_def: dict[str, Any], table_id: str,
                   analysis_year: int, out_dir: str) -> pd.DataFrame:
    """Pull one ACS table for every state and DC and write it to disk.

    Parameters
    ----------
    c : census.Census
        Census API client.
    table_def : dict
        Table entry in 04's TABLE_DEFINITIONS form, with variables, labels
        and description.
    table_id : str
        ACS table, "B03002" or "B01001".
    analysis_year : int
        Analysis year; 04's registry maps it to its ACS vintage.
    out_dir : str
        The data/raw directory.

    Returns
    -------
    pandas.DataFrame
        The national table as written.

    Raises
    ------
    RuntimeError
        If any state returned no data.

    Notes
    -----
    The function delegates to 04's fetch_state_table, so the request shape
    and the FIPS construction match 04's tables. A state without data
    stops the stage, whereas 04 can save a table without it
    (--allow-missing-states): validate_race_panel checks shares per tract,
    not state coverage, so a panel without a state would pass it.
    """
    acs_vintage = _acs.acs_vintage_for(analysis_year)
    print(f"\nLoading {table_id} ({table_def['description']}) "
          f"— ACS {acs_vintage} — analysis year {analysis_year}")

    frames: list[pd.DataFrame] = []
    missing: list[str] = []
    for state in _acs.ALL_STATES:
        df_state = _acs.fetch_state_table(c.acs5, state, table_def, analysis_year,
                                          acs_vintage)
        if df_state is None:
            missing.append(state.abbr)
        else:
            frames.append(df_state)
    if missing:
        raise RuntimeError(
            f"{table_id} {analysis_year}: {len(missing)} of {len(_acs.ALL_STATES)} "
            f"states returned no data ({', '.join(missing)}). The stage saves "
            "nothing: a partial race panel would silently narrow the H6 sample. "
            "Re-run; the Census API failure is usually transient.")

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
    """Turn the race counts into shares, with the residual Other built last.

    Parameters
    ----------
    race : pandas.DataFrame
        B03002 table of one year from `download_table`.
    pop : pandas.DataFrame
        B01001 table of the same year, with fips11 and total_pop_b01001.

    Returns
    -------
    pandas.DataFrame
        The race table with total_pop_b01001, other_count, a share column
        per group (modelled groups, other, aian_nh) and zero_population;
        its attrs hold the B03002/B01001 denominator check.

    Notes
    -----
    Zero-population tracts keep their counts and get NaN shares; they are
    neither dropped nor set to zero. Their composition is undefined, and
    which analyses can tolerate that is for the consumer to decide.
    """
    df = race.copy()
    df["fips11"] = df["fips11"].astype(str).str.zfill(11)

    # ---- verify the denominator claim rather than assume it ------------------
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
    """Validate the composition of one year's race panel and print a report.

    Parameters
    ----------
    df : pandas.DataFrame
        Race panel of one year from `build_race_panel`.

    Returns
    -------
    dict
        Tract counts, the largest share-sum residual and the count outside
        SHARE_SUM_TOLERANCE, counts of negative Other and out-of-range or
        missing shares, and the denominator check; main() records it in
        the manifest.

    Raises
    ------
    AssertionError
        If a tract has a negative residual Other, a positive-population
        tract's shares do not sum to 1 within SHARE_SUM_TOLERANCE, or a
        fips11 is duplicated.
    """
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

    print("\n  Race composition validation")
    for k, v in rep.items():
        print(f"    {k:<34} {v}")

    # A negative residual Other means the modelled counts exceed the table
    # total, which cannot happen if the variables are what their labels say.
    # That is an inconsistency, not a rounding artefact, so nothing is clipped.
    if rep["n_negative_other_count"]:
        raise AssertionError(
            f"{rep['n_negative_other_count']} tracts have a negative residual "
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
    """Build the race and ethnicity panel of each analysis year.

    Parameters
    ----------
    allow_dirty : bool, default False
        Mark the run as deliberately dirty in the manifest; the run is not refused.
    force : bool, default False
        Accepted for the shared command line; changes nothing, because the
        stage declares no file input.

    Notes
    -----
    The function refuses a pass before it downloads anything.
    For each year the function downloads B03002 and B01001 into data/raw/,
    builds and validates the tract panel, and writes
    data/processed/acs_race_<year>.parquet under the run root. The manifest
    lists the raw pulls among the outputs.
    """
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    core_io.require_primary_run("04b_acs_race_load")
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
        # The two raw pulls are this stage's outputs too; 04's manifest does
        # not claim them.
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
            "role": ("ACS B03002 race/ethnicity panel for the H6 supporting "
                     "equity extension; adds new files only and changes no file "
                     "of 04 or 06"),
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
                         help="mark the run as deliberately dirty in the manifest; the "
                              "run is not refused. Results from such a run correspond to no "
                              "commit and must not be cited as reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="accepted for a uniform command line; this stage declares "
                              "no file inputs, so no input can be stale and the flag "
                              "changes nothing.")
    _args = _parser.parse_args()
    # Before the log opens, so a refused pass leaves no log behind.
    core_io.require_primary_run("04b_acs_race_load")
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
