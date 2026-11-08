"""Build the pre-reform FIAR benchmark at year-end 2020 (SQ1-2020).

The stage serves SQ1. It computes the equal-weighted census-tract median
FIAR (B19013 basis, FIAR_median) of the owner single-family policies in
force at 2020-12-31, before the first RR 2.0 policies, with 09's
distribution table, county-block bootstrap and comparison against CBO
(2017). The result is a level benchmark for the 2024 FIAR, not a second H1
test. The stage writes five tables, the 2020 FIAR tract file and its own
ACS 2016-2020 downloads.

Notes
-----
Run::

    python src/analysis/09f_SQ1_benchmark_2020.py [--allow-dirty] [--allow-stale] [--force]

Primary run only (core_io.PRIMARY_ONLY_STAGES); run after 09, whose 2024
distribution table it reads. The stage refuses a stale input unless
--allow-stale; --force downloads the two ACS tables again. On a dirty
working tree it warns, and the manifest records the commit and the changed
files.

The pre-registration in docs/decisions_sq1.md (section SQ1-2020) is
binding; its literals are section 2 below, and
tests/test_sq1_benchmark_2020.py pins them. The stage composes the
functions of 00, 03, 04, 06, 07 and 09 and restates none of their rules.
It departs from 09 in three places: table 01 takes YEAR_LABEL, because
09's year description describes RR 2.0 implementation, which 2020
predates; tables 01-03 carry this sample's definition; and table 03 drops
h1_verdict_this_benchmark, because 2020 is no H1 test.

Inputs:

data/raw/FimaNfipPoliciesV2.parquet
    Raw download.
data/raw/tab20_tract20_tract10_natl.txt
    Raw download.
data/reference/cpi_u_reference.csv
    Reference file.
output/tables/sq1/primary/02_fiar_distribution_<year>.csv
    From 09.

The raw extract is read directly, as in 15; ACS 2016-2020 B19013 and B19001
are downloaded by this stage (outputs below), from the Census API.

Outputs:

data/processed/sq1_benchmark_fiar_tract_<year>.parquet
    Read by 13.
data/raw/benchmark_<year>/sq1_benchmark_acs_B19001_<year>.parquet
    Read by no stage (inspection file).
data/raw/benchmark_<year>/sq1_benchmark_acs_B19013_<year>.parquet
    Read by no stage (inspection file).
data/raw/benchmark_<year>/sq1_benchmark_acs_retrieval_<year>.json
    Read by no stage (inspection file).
output/tables/sq1/benchmark_<year>/sq1_benchmark_01_sample_audit.csv
output/tables/sq1/benchmark_<year>/sq1_benchmark_02_fiar_distribution_<year>.csv
output/tables/sq1/benchmark_<year>/sq1_benchmark_03_benchmark_comparison_<year>.csv
    Read by 13.
output/tables/sq1/benchmark_<year>/sq1_benchmark_04_attrition_<year>.csv
    Read by 13.
output/tables/sq1/benchmark_<year>/sq1_benchmark_05_comparison_<year>_<year>.csv
    Read by 13.
output/tables/sq1/benchmark_<year>/sq1_benchmark_manifest.json

Every file name carries the prefix sq1_benchmark_, so no file of 04 or 09
is overwritten. Log output/logs/sq1_benchmark_2020.log.
"""

# #####################################################################
# 1  IMPORTS AND SIBLINGS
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
import datetime as _dt
import hashlib
import json
import os
import sys
import tempfile
import time

import duckdb
import pandas as pd

import core_geo
import core_io
import nfip_universes
from config import MIN_POLICIES_PER_TRACT, NFIP_PATH, PROCESSED_DATA_DIR, RAW_DATA_DIR

RUN_ROOT: str = core_io.run_root()
BASE_DIR: str = os.fspath(REPO_ROOT)

# The stages whose functions are composed. Each guards its module-level code,
# so loading runs no analysis and writes nothing.
_LOAD = core_io.load_sibling("00_nfip_data_load.py", "_sq1b_00")
_FILTERS = core_io.load_sibling("03_nfip_filters_applied.py", "_sq1b_03")
_ACS = core_io.load_sibling("04_acs_data_load.py", "_sq1b_04")
_ACS_FILTERS = core_io.load_sibling("06_acs_filters_applied.py", "_sq1b_06")
_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_sq1b_07")
_SQ1 = core_io.load_sibling("09_SQ1_national.py", "_sq1b_09")

#: 07's checked in-force wrapper (the project's one in-force definition).
_in_force_sql = _MATCH.in_force_sql_checked

# #####################################################################
# 2  THE PRE-REGISTRATION  (docs/decisions_sq1.md, section SQ1-2020)
# #####################################################################
SNAPSHOT_YEAR: int = 2020
SNAPSHOT_DATE: str = "2020-12-31"
#: CBO's data date is 31 August; table 03 also reports the premium there (09).
CBO_ALIGNED_MONTH_DAY: str = "08-31"
ACS_VINTAGE: int = 2020
ACS_TABLES: tuple[str, ...] = ("B19013", "B19001")
#: 03's Filter 1 bound is min(YEARS) - 1 in the primary run (2022 for 2023);
#: for one snapshot year that is the snapshot year minus one.
EFFECTIVE_DATE_MIN_YEAR: int = SNAPSHOT_YEAR - 1
POLICY_FLOOR: int = 10
N_BOOT: int = 2_000
SEED: int = 42
MIN_VALID_DRAW_SHARE: float = 0.99
#: Connecticut stays in legacy county coding: ACS 2016-2020 tabulates it there.
CT_RELATIONSHIP_PATH: str = ""
INCOME_BASIS: str = "B19013"
CPI_YEARS: tuple[int, ...] = (2016, 2020)
PREFIX: str = "sq1_benchmark_"
YEAR_LABEL: str = "pre-reform (class rating), year-end 2020"
READING: str = ("a level benchmark for the 2024 FIAR (same measure, same sample rules); "
                "not a second H1 test. Attrition differences between 2020 and 2024 are "
                "reported next to the comparison, not corrected.")

# #####################################################################
# 3  PATHS AND STAGE INPUTS
# #####################################################################
ANALYSIS_NAME: str = "SQ1-2020 - the pre-reform FIAR benchmark at year-end 2020"
SCRIPT: str = "09f_SQ1_benchmark_2020.py"
LOG_PATH: str = os.path.join("output", "logs", "sq1_benchmark_2020.log")
OUT_DIR: str = os.path.join("output", "tables", "sq1", "benchmark_2020")
ACS_DIR: str = os.path.join(RAW_DATA_DIR, "benchmark_2020")
ACS_FILENAME_TMPL: str = PREFIX + "acs_{table}_{year}.parquet"
ACS_RETRIEVAL: str = f"{PREFIX}acs_retrieval_{ACS_VINTAGE}.json"
FIAR_TRACT: str = f"{PREFIX}fiar_tract_{SNAPSHOT_YEAR}.parquet"
OUT_AUDIT: str = f"{PREFIX}01_sample_audit.csv"
OUT_DISTRIB: str = f"{PREFIX}02_fiar_distribution_{SNAPSHOT_YEAR}.csv"
OUT_BENCHMARK: str = f"{PREFIX}03_benchmark_comparison_{SNAPSHOT_YEAR}.csv"
OUT_ATTRITION: str = f"{PREFIX}04_attrition_{SNAPSHOT_YEAR}.csv"
OUT_COMPARISON: str = f"{PREFIX}05_comparison_{SNAPSHOT_YEAR}_{_SQ1.PRIMARY_YEAR}.csv"
OUT_MANIFEST: str = f"{PREFIX}manifest.json"
PRIMARY_DISTRIB: str = os.path.join("output", "tables", "sq1", "primary",
                                    f"02_fiar_distribution_{_SQ1.PRIMARY_YEAR}.csv")


def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """Return the files this stage reads but does not write.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    list of core_io.StageInput
        The raw extract, the Census 2020<->2010 relationship file (07's
        vintage rescue), the CPI-U table and 09's 2024 distribution table
        (for table 05). The two ACS tables are this stage's own downloads
        and count as outputs.
    """
    raw = os.path.join(base_dir, RAW_DATA_DIR)
    return [
        core_io.StageInput(path=NFIP_PATH,
                           produced_by="(downloaded from OpenFEMA - FimaNfipPoliciesV2)"),
        core_io.StageInput(path=os.path.join(raw, core_io.CROSSWALK_FILENAME),
                           produced_by="(downloaded from the Census tract relationship files)"),
        core_io.StageInput(path=os.path.join(base_dir, core_io.CPI_U_REFERENCE_PATH),
                           produced_by=core_io.TRACKED_REFERENCE_ORIGIN),
        core_io.StageInput(path=os.path.join(base_dir, PRIMARY_DISTRIB),
                           produced_by="09_SQ1_national.py"),
    ]


def output_paths() -> list[str]:
    """Return every file this stage writes, project-relative and sorted.

    Returns
    -------
    list of str
        The ACS downloads with their retrieval record, the five tables, the
        manifest and the FIAR tract file, with forward slashes.
    """
    acs = [os.path.join(ACS_DIR, ACS_FILENAME_TMPL.format(table=t, year=ACS_VINTAGE))
           for t in ACS_TABLES] + [os.path.join(ACS_DIR, ACS_RETRIEVAL)]
    tables = [os.path.join(OUT_DIR, n) for n in
              (OUT_AUDIT, OUT_DISTRIB, OUT_BENCHMARK, OUT_ATTRITION, OUT_COMPARISON,
               OUT_MANIFEST)]
    return sorted(p.replace("\\", "/") for p in
                  acs + tables + [os.path.join(PROCESSED_DATA_DIR, FIAR_TRACT)])


# #####################################################################
# 4  POLICIES (00, 03)
# #####################################################################

def load_policies(con: duckdb.DuckDBPyConnection, raw_path: str
                  ) -> tuple[pd.DataFrame, dict[str, int]]:
    """Load the owner single-family terms in force at 2020-12-31 or 08-31.

    The 08-31 date is CBO's, for table 03's aligned premium.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    raw_path : str
        Path of the raw NFIP policy extract.

    Returns
    -------
    df : pandas.DataFrame
        00's columns plus the flag `_in_force_snapshot` (in force at
        2020-12-31).
    counts : dict
        The 12-31 rows of the raw extract before (raw_in_force_rows) and
        after (owner_sfh_rows) 00's occupancy selector. The unit is rows,
        not SUM(policyCount).

    Raises
    ------
    RuntimeError
        If the loaded 12-31 rows differ from the counted owner rows.
    """
    occupancy = nfip_universes.occupancy_predicate(nfip_universes.PRIMARY_UNIVERSE)
    snapshot = _in_force_sql(SNAPSHOT_YEAR)
    aligned = _SQ1.in_force_predicate_at(SNAPSHOT_YEAR, CBO_ALIGNED_MONTH_DAY)
    sql_path = raw_path.replace("\\", "/")
    row = con.execute(f"""
        SELECT COUNT(*), COUNT(*) FILTER (WHERE {occupancy})
        FROM read_parquet('{sql_path}') WHERE {snapshot}
    """).fetchone()
    cols = ",\n        ".join(_LOAD.SELECT_COLUMNS)
    df = con.execute(f"""
        SELECT {cols},
               ({snapshot}) AS _in_force_snapshot
        FROM read_parquet('{sql_path}')
        WHERE ({occupancy}) AND (({snapshot}) OR ({aligned}))
    """).df()
    counts = {"raw_in_force_rows": int(row[0]), "owner_sfh_rows": int(row[1])}
    if int(df["_in_force_snapshot"].sum()) != counts["owner_sfh_rows"]:
        raise RuntimeError("the loaded 12-31 rows differ from the counted owner_sfh rows")
    return df, counts


def filter_policies(df: pd.DataFrame, con: duckdb.DuckDBPyConnection, raw_path: str
                    ) -> tuple[pd.DataFrame, list[tuple]]:
    """Apply 03's 26 filters, with Filter 1 at EFFECTIVE_DATE_MIN_YEAR.

    Parameters
    ----------
    df : pandas.DataFrame
        Policies from `load_policies`.
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection, passed to 03's explore filters.
    raw_path : str
        Path of the raw NFIP policy extract, passed to 03's explore filters.

    Returns
    -------
    df : pandas.DataFrame
        The filtered 12-31 rows followed by the filtered 08-31-only rows.
    log : list of tuple
        03's attrition log of the 12-31 stock.

    Notes
    -----
    The protocol is that of the 12-31 stock, the sample. The 08-31-only
    rows pass the same functions with a log of their own and are appended,
    so the policy-level record at 08-31 sees every policy in force there.
    """
    log: list[tuple] = []
    snap = df[df["_in_force_snapshot"]].copy()
    rest = df[~df["_in_force_snapshot"]].copy()
    snap = _FILTERS.apply_quality_filters(snap, log, EFFECTIVE_DATE_MIN_YEAR)
    snap = _FILTERS.apply_explore_filters(snap, con, raw_path, log)
    if len(rest):
        print(f"\n  the {len(rest):,} rows in force at {CBO_ALIGNED_MONTH_DAY} only "
              "(for table 03's aligned premium; not the sample), same filters:")
        rest_log: list[tuple] = []
        rest = _FILTERS.apply_quality_filters(rest, rest_log, EFFECTIVE_DATE_MIN_YEAR)
        rest = _FILTERS.apply_explore_filters(rest, con, raw_path, rest_log)
    return pd.concat([snap, rest], ignore_index=True), log


# #####################################################################
# 5  ACS 2016-2020 (04, 06)
# #####################################################################

def _sha256(path: str) -> str:
    """Return the SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _utc() -> str:
    """Return the current UTC time in ISO format, to the second."""
    return _dt.datetime.now(_dt.UTC).isoformat(timespec="seconds")


def ensure_acs(acs_dir: str, force: bool) -> dict[str, dict[str, object]]:
    """Download or keep B19013 and B19001 of ACS 2016-2020 for all 51 States.

    The download goes through 04's download_table_for_vintage and uses the
    prefixed file names. The retrieval record (start and end time, sha256,
    State count) is written beside the tables and read back for a kept
    table.

    Parameters
    ----------
    acs_dir : str
        Directory of the downloaded tables.
    force : bool
        Download a table again even though it is on disk.

    Returns
    -------
    dict
        Table name -> retrieval record.

    Raises
    ------
    RuntimeError
        If a download is incomplete.
    """
    os.makedirs(acs_dir, exist_ok=True)
    rec_path = os.path.join(acs_dir, ACS_RETRIEVAL)
    records: dict[str, dict[str, object]] = {}
    if os.path.exists(rec_path):
        with open(rec_path, encoding="utf-8") as fh:
            records = json.load(fh)
    for table in ACS_TABLES:
        path = os.path.join(acs_dir, ACS_FILENAME_TMPL.format(table=table, year=ACS_VINTAGE))
        if os.path.exists(path) and not force:
            rec = dict(records.get(table) or {
                "retrieval": "file present before this run; no retrieval record"})
            rec["action"] = "kept"
        else:
            started = _utc()
            missing = _ACS.download_table_for_vintage(
                table, ACS_VINTAGE, _ACS.ALL_STATES, path, analysis_year=ACS_VINTAGE)
            if missing is None or missing:
                raise RuntimeError(f"ACS {table} {ACS_VINTAGE}: incomplete download ({missing})")
            rec = {"retrieval_started_utc": started, "retrieval_finished_utc": _utc(),
                   "n_states": len(_ACS.ALL_STATES), "acs_vintage": ACS_VINTAGE,
                   "api": "Census ACS 5-year (acs/acs5)", "action": "downloaded"}
        rec["sha256"] = _sha256(path)
        rec["path"] = core_io.project_relative(path, BASE_DIR)
        records[table] = rec
    with open(rec_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({t: {k: v for k, v in r.items() if k != "action"}
                   for t, r in records.items()}, fh, indent=1, sort_keys=True)
    return records


def build_acs_frame(acs_dir: str) -> tuple[pd.DataFrame, pd.DataFrame, list[tuple]]:
    """Merge and filter the two ACS 2020 tables with 06's functions.

    Parameters
    ----------
    acs_dir : str
        Directory of the downloaded tables.

    Returns
    -------
    acs : pandas.DataFrame
        ACS analysis frame.
    raw_income : pandas.DataFrame
        The fips11 column of the raw B19013 table, for 07's diagnosis.
    log : list of tuple
        06's attrition log.
    """
    log: list[tuple] = []
    merged = _ACS_FILTERS.load_and_merge(ACS_VINTAGE, acs_dir, tables=ACS_TABLES,
                                         filename_tmpl=ACS_FILENAME_TMPL)
    acs = _ACS_FILTERS.apply_acs_filters(merged, log, ACS_VINTAGE)
    raw_income = pd.read_parquet(
        os.path.join(acs_dir, ACS_FILENAME_TMPL.format(table=INCOME_BASIS, year=ACS_VINTAGE)),
        columns=["fips11"])
    return acs, raw_income, log


# #####################################################################
# 6  TRACTS (07)
# #####################################################################

def match_tracts(con: duckdb.DuckDBPyConnection, policies: pd.DataFrame,
                 acs: pd.DataFrame, raw_income: pd.DataFrame, crosswalk_path: str
                 ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, list[tuple]]:
    """Run 07's tract steps for the snapshot year, in 07's order.

    The steps are aggregation (A+B), the policy floor without cross-year
    retention (C), and the ACS match with diagnosis and vintage rescue (D).

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    policies : pandas.DataFrame
        Filtered policies from `filter_policies`.
    acs : pandas.DataFrame
        ACS analysis frame from `build_acs_frame`.
    raw_income : pandas.DataFrame
        The fips11 column of the raw B19013 table.
    crosswalk_path : str
        Path of the Census 2020<->2010 tract relationship file.

    Returns
    -------
    agg : pandas.DataFrame
        Tract aggregate before the floor.
    matched : pandas.DataFrame
        Matched tracts in 07's column order.
    unmatched : pandas.DataFrame
        Tracts left at the ACS match.
    log : list of tuple
        Attrition log of steps C and D.
    """
    agg = _MATCH.aggregate_year(con, policies, SNAPSHOT_YEAR)
    agg["fips11"] = core_geo.geoids(agg["fips11"], "tract")
    log: list[tuple] = []
    kept, _ = _MATCH.apply_policy_floor(
        agg, POLICY_FLOOR, None, attrition_log=log,
        description=f"n_policies < {POLICY_FLOOR} in {SNAPSHOT_YEAR}")
    spec = _MATCH.INCOME_DEFINITIONS[INCOME_BASIS]
    matched, unmatched = _MATCH.match_acs(
        kept, acs, raw_income, SNAPSHOT_YEAR, log, crosswalk_path,
        ct_relationship_path=CT_RELATIONSHIP_PATH, income_basis=INCOME_BASIS,
        income_col=str(spec["acs_column"]), moe_col=str(spec["moe_column"]),
        rescue_from_brackets=bool(spec["rescue_from_brackets"]))
    matched = matched.copy()
    # 07.main sets these two provenance columns inline, so they are restated.
    matched["income_basis"] = f"{INCOME_BASIS} ({spec['acs_variable']})"
    matched["fiar_level_valid"] = True
    return agg, _MATCH._reorder_output(matched), unmatched, log


# #####################################################################
# 7  STATISTICS (09)
# #####################################################################

def build_fiar_frame(matched: pd.DataFrame) -> pd.DataFrame:
    """Build 09's FIAR tract frame and validate it as 09 does.

    Parameters
    ----------
    matched : pandas.DataFrame
        Matched tracts from `match_tracts`.

    Returns
    -------
    pandas.DataFrame
        One row per tract with its FIAR.
    """
    df = _SQ1.build_fiar_tract(matched)
    label = f"{PREFIX}fiar_tract_{SNAPSHOT_YEAR}"
    _SQ1.core.validate_fiar_frame(df, label)
    _SQ1.core.assert_frame_basis(df, _SQ1.BASIS, label)
    return df


#: The rescue clause of this sample's definition: one snapshot year has no
#: cross-year retention (pre-registration: step C is exactly n_policies >= 10).
SINGLE_YEAR_CLAUSE: str = f"(single snapshot year {SNAPSHOT_YEAR}, no cross-year retention)"
#: The columns of tables 01-03 that carry the sample definition. 09 fills
#: them from its module text, which describes the primary pair, so 09f
#: overwrites them.
SAMPLE_COLUMNS: dict[str, str] = {"audit": "sample", "distribution": "sample_definition",
                                  "benchmark": "project_sample"}
#: Table 03 column 09f drops: 2020 is a benchmark, not an H1 test.
DROPPED_BENCHMARK_COLUMNS: tuple[str, ...] = ("h1_verdict_this_benchmark",)


def sample_definition() -> str:
    """Return this sample's definition text.

    Returns
    -------
    str
        The sq1_core definition text with 09's config values and
        SINGLE_YEAR_CLAUSE as the rescue clause.
    """
    return _SQ1.core.sample_definition(
        _SQ1.BASIS, min_policies=POLICY_FLOOR, in_force_mode=_SQ1.IN_FORCE_MODE,
        snapshot_month_day=_SQ1.IN_FORCE_SNAPSHOT_MONTH_DAY,
        exclude_cancelled=_SQ1.EXCLUDE_CANCELLED_AT_SNAPSHOT,
        rescue_clause=SINGLE_YEAR_CLAUSE)


def build_statistics(df_fiar: pd.DataFrame, counts: dict[str, int],
                     unmatched: pd.DataFrame, coverage: dict[str, float],
                     coverage_aligned: dict[str, float], cpi_u: dict[int, float],
                     primary_distribution: pd.DataFrame,
                     n_boot: int = N_BOOT, seed: int = SEED) -> dict[str, pd.DataFrame]:
    """Build tables 01, 02, 03 and 05 with 09's builders.

    Parameters
    ----------
    df_fiar : pandas.DataFrame
        FIAR tract frame from `build_fiar_frame`.
    counts : dict
        Tract and policy counts of the 12-31 tract aggregate before the
        floor (n_tracts_raw, n_policies_raw).
    unmatched : pandas.DataFrame
        Tracts left at the ACS match.
    coverage : dict
        Policy-level premium and coverage record at 12-31.
    coverage_aligned : dict
        The same record at CBO's 08-31.
    cpi_u : dict
        CPI-U value per year of CPI_YEARS.
    primary_distribution : pandas.DataFrame
        09's 2024 table 02, for table 05.
    n_boot : int, default N_BOOT
        Bootstrap draws.
    seed : int, default SEED
        Bootstrap seed.

    Returns
    -------
    dict
        "audit", "distribution", "benchmark" and "comparison" -> table.

    Raises
    ------
    RuntimeError
        If 09's MIN_VALID_DRAW_SHARE differs from the pre-registered value.
    """
    if _SQ1.MIN_VALID_DRAW_SHARE != MIN_VALID_DRAW_SHARE:
        raise RuntimeError("09's MIN_VALID_DRAW_SHARE moved away from the pre-registration")
    df_counts = pd.DataFrame([{"year": SNAPSHOT_YEAR, **counts}]).set_index("year")
    audit = _SQ1.build_sample_audit({SNAPSHOT_YEAR: df_fiar}, df_counts, unmatched)
    audit["year_description"] = YEAR_LABEL
    dist = _SQ1.build_distribution_table(df_fiar, SNAPSHOT_YEAR, n_boot=n_boot, seed=seed)
    bench = _SQ1.build_benchmark_comparison(df_fiar, SNAPSHOT_YEAR, coverage,
                                            coverage_aligned, cpi_u, n_boot=n_boot, seed=seed)
    bench = bench.drop(columns=list(DROPPED_BENCHMARK_COLUMNS))
    tables = {"audit": audit, "distribution": dist, "benchmark": bench}
    text = sample_definition()
    for key, col in SAMPLE_COLUMNS.items():
        tables[key][col] = text
    tables["comparison"] = build_comparison(dist, primary_distribution)
    return tables


def build_comparison(dist_2020: pd.DataFrame, dist_2024: pd.DataFrame) -> pd.DataFrame:
    """Build table 05, the 2020 distribution next to 09's 2024 table 02.

    Rows join on definition, weighting and statistic. The table places the
    two side by side only; it computes no difference and no interval of a
    difference.

    Parameters
    ----------
    dist_2020 : pandas.DataFrame
        This stage's table 02.
    dist_2024 : pandas.DataFrame
        09's 2024 table 02.

    Returns
    -------
    pandas.DataFrame
        Estimate, interval, unit and counts per year, with a reading column.
    """
    key = ["fiar_definition", "weighting", "statistic"]
    keep = ["estimate", "ci_low", "ci_high", "unit", "n_tracts", "n_policies"]
    y0, y1 = SNAPSHOT_YEAR, _SQ1.PRIMARY_YEAR
    a = dist_2020[key + keep].rename(columns={c: f"{c}_{y0}" for c in keep})
    b = dist_2024[key + keep].rename(columns={c: f"{c}_{y1}" for c in keep})
    out = a.merge(b, on=key, how="outer", validate="one_to_one")
    out["reading"] = READING
    return out


# #####################################################################
# 8  ATTRITION
# #####################################################################

#: Tracts 07's diagnosis leaves as "other", with the cause established for
#: them; 07 itself is not changed.
KNOWN_OTHER_CAUSES: dict[str, str] = {
    "02261000300": (
        "Valdez-Cordova Census Area (02261) was split in 2019 into 02063 and 02066, so "
        "07's county proxy finds no county 02261 in ACS 2016-2020 and cannot route the "
        "tract to the vintage rescue; the Census relationship file holds it with 4 "
        "successors (02020002900, 02063000300, 02122001300, 02170000200), topology "
        "many_to_many: it would be excluded as vintage_requires_allocation anyway"),
}


def build_attrition(counts: dict[str, int], filter_log: list[tuple],
                    agg: pd.DataFrame, tract_log: list[tuple],
                    unmatched: pd.DataFrame, df_fiar: pd.DataFrame) -> pd.DataFrame:
    """Build table 04, the attrition from the raw extract to the sample.

    The table lists the filter protocol (policies), the tract steps (tracts
    and policies), and the reasons a tract left at the ACS match by
    category, vintage topology and unrescued reason.

    Parameters
    ----------
    counts : dict
        Row counts from `load_policies`.
    filter_log : list of tuple
        03's attrition log from `filter_policies`.
    agg : pandas.DataFrame
        Tract aggregate before the floor.
    tract_log : list of tuple
        Attrition log of 07's steps C and D.
    unmatched : pandas.DataFrame
        Tracts left at the ACS match.
    df_fiar : pandas.DataFrame
        Final FIAR tract frame.

    Returns
    -------
    pandas.DataFrame
        One row per step or reason, with tracts, policies and their shares.
    """
    rows: list[dict[str, object]] = []

    def add(section, step, description, tracts, policies):
        rows.append({"section": section, "step": step, "description": description,
                     "tracts": tracts, "policies": policies})

    add("policies", "raw", f"rows in force at {SNAPSHOT_DATE} (all occupancies)",
        pd.NA, counts["raw_in_force_rows"])
    add("policies", "00", "00's owner single-family selector", pd.NA, counts["owner_sfh_rows"])
    for fid, desc, removed, remaining in filter_log:
        # 03 logs filters 13-26 once as "13-26" and then one by one (breakdown)
        breakdown = str(fid).isdigit() and int(fid) >= 13
        add("policies (03 breakdown)" if breakdown else "policies",
            f"03-{fid}", f"{desc} (removed {int(removed):,})", pd.NA, int(remaining))
    add("tracts", "A+B", f"tracts with policies in force at {SNAPSHOT_DATE}",
        len(agg), int(agg["n_policies"].sum()))
    for fid, desc, removed, remaining in tract_log:
        add("tracts", f"07-{fid}", f"{desc} (removed {int(removed):,} tracts)",
            int(remaining), pd.NA)
    add("tracts", "final", "retained FIAR sample", len(df_fiar), int(df_fiar["n_policies"].sum()))
    u = unmatched
    for cat, g in u.groupby("category", dropna=False):
        add("match outcome", "category", str(cat), len(g), int(g["n_policies"].sum()))
    v = u[u["vintage_topology"].notna()]
    for topo, g in v.groupby("vintage_topology"):
        add("vintage topology", "topology", str(topo), len(g), int(g["n_policies"].sum()))
    r = u[u["vintage_unrescued_reason"].notna()]
    for reason, g in r.groupby("vintage_unrescued_reason"):
        add("unrescued reason", "reason", str(reason), len(g), int(g["n_policies"].sum()))
    # Every tract 07 leaves as "other", one row each, with its cause where known.
    for _, t in u[u["category"] == "other"].sort_values("fips11").iterrows():
        add("other (cause)", str(t["fips11"]),
            KNOWN_OTHER_CAUSES.get(str(t["fips11"]), "cause not established"),
            1, int(t["n_policies"]))
    out = pd.DataFrame(rows)
    out["share_of_owner_sfh_policies"] = (
        pd.to_numeric(out["policies"], errors="coerce") / counts["owner_sfh_rows"])
    out["share_of_aggregate_tracts"] = pd.to_numeric(out["tracts"], errors="coerce") / len(agg)
    return out


# #####################################################################
# 9  OUTPUT
# #####################################################################

def write_outputs(root: str, base_dir: str, tables: dict[str, pd.DataFrame],
                  df_fiar: pd.DataFrame) -> list[str]:
    """Write the five tables and the FIAR tract file.

    The ACS files and the manifest are written by `ensure_acs` and `main`.

    Parameters
    ----------
    root : str
        Run root the files are written under.
    base_dir : str
        Repository root, for the project-relative paths.
    tables : dict
        Table key -> table, from `build_statistics` plus "attrition".
    df_fiar : pandas.DataFrame
        FIAR tract frame.

    Returns
    -------
    list of str
        Project-relative paths written.
    """
    written: list[str] = []
    out_dir = os.path.join(root, OUT_DIR)
    for key, name in (("audit", OUT_AUDIT), ("distribution", OUT_DISTRIB),
                      ("benchmark", OUT_BENCHMARK), ("attrition", OUT_ATTRITION),
                      ("comparison", OUT_COMPARISON)):
        core_io.write_table(tables[key], out_dir, name, written, base_dir)
    proc = os.path.join(root, PROCESSED_DATA_DIR)
    os.makedirs(proc, exist_ok=True)
    path = os.path.join(proc, FIAR_TRACT)
    df_fiar.to_parquet(path, index=False)
    written.append(core_io.project_relative(path, base_dir))
    return written


# #####################################################################
# 10  MAIN
# #####################################################################

def main(allow_dirty: bool = False, allow_stale: bool = False, force: bool = False) -> None:
    """Build and write the 2020 benchmark on the primary run.

    The steps are policies (00, 03), ACS (04, 06), tracts (07), statistics
    (09), attrition, output and manifest.

    Parameters
    ----------
    allow_dirty : bool, default False
        Mark the run as deliberately dirty in the manifest; the run is not refused.
    allow_stale : bool, default False
        Run even though a declared input is older than what it was derived
        from; the manifest records it.
    force : bool, default False
        Download the two ACS tables again.

    Raises
    ------
    RuntimeError
        If config.MIN_POLICIES_PER_TRACT differs from the pre-registered
        floor, or the policy-level record does not reach the sample's
        policies.
    """
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    core_io.require_primary_run("09f_SQ1_benchmark_2020")
    started = time.time()
    base_dir = BASE_DIR
    if MIN_POLICIES_PER_TRACT != POLICY_FLOOR:
        raise RuntimeError(f"config.MIN_POLICIES_PER_TRACT = {MIN_POLICIES_PER_TRACT}, "
                           f"the pre-registration fixes {POLICY_FLOOR}")
    git = core_io.require_clean_working_tree(base_dir, allow_dirty, SCRIPT)
    inputs = stage_inputs(base_dir)
    declared = core_io.validate_inputs(inputs, base_dir)
    stale = core_io.assert_inputs_not_stale(inputs, base_dir, allow_stale, SCRIPT)
    cpi_u = core_io.load_cpi_u(base_dir, list(CPI_YEARS))
    crosswalk_path = os.path.join(base_dir, RAW_DATA_DIR, core_io.CROSSWALK_FILENAME)
    _SQ1.set_income_basis(INCOME_BASIS)

    print("=" * 78)
    print(f"SQ1-2020 - the pre-reform FIAR benchmark at {SNAPSHOT_DATE}")
    print("=" * 78)
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    print("\n[1] policies (00's selector, 03's filters)")
    loaded, counts = load_policies(con, NFIP_PATH)
    print(f"  in force {SNAPSHOT_DATE}: {counts['raw_in_force_rows']:,} rows; owner SFH "
          f"{counts['owner_sfh_rows']:,}; loaded incl. {CBO_ALIGNED_MONTH_DAY}: {len(loaded):,}")
    policies, filter_log = filter_policies(loaded, con, NFIP_PATH)
    # 03 logs filters 13-26 once as "13-26" and then one by one; the table
    # shows the combined row only, so Remaining does not jump back.
    steps = [r for r in filter_log if not (str(r[0]).isdigit() and int(r[0]) >= 13)]
    core_io.print_attrition_report(steps, counts["owner_sfh_rows"],
                                   int(policies["_in_force_snapshot"].sum()), unit="records")

    print(f"\n[2] ACS {ACS_VINTAGE - 4}-{ACS_VINTAGE} ({', '.join(ACS_TABLES)})")
    acs_dir = os.path.join(base_dir, ACS_DIR)
    acs_records = ensure_acs(acs_dir, force)
    acs, raw_income, acs_log = build_acs_frame(acs_dir)
    core_io.print_attrition_report(acs_log, len(acs) + sum(r[2] for r in acs_log), len(acs))

    print(f"\n[3] tracts (07, policy floor {POLICY_FLOOR}, CT legacy coding)")
    agg, matched, unmatched, tract_log = match_tracts(con, policies, acs, raw_income,
                                                      crosswalk_path)
    df_fiar = build_fiar_frame(matched)
    core_io.print_attrition_report(tract_log, len(agg), len(df_fiar), unit="tracts")

    print(f"\n[4] statistics (09; {N_BOOT:,} county-block draws, seed {SEED})")
    with tempfile.TemporaryDirectory(prefix=PREFIX) as tmp:
        policy_file = os.path.join(tmp, "policies.parquet")
        policies.to_parquet(policy_file, index=False)
        pf = policy_file.replace("\\", "/")
        coverage = _SQ1.policy_level_premium_and_coverage(
            con, pf, df_fiar["fips11"], SNAPSHOT_YEAR,
            crosswalk_path=crosswalk_path, ct_relationship_path=CT_RELATIONSHIP_PATH)
        coverage_aligned = _SQ1.policy_level_premium_and_coverage(
            con, pf, df_fiar["fips11"], SNAPSHOT_YEAR, CBO_ALIGNED_MONTH_DAY,
            crosswalk_path=crosswalk_path, ct_relationship_path=CT_RELATIONSHIP_PATH)
    con.close()
    if int(coverage["n_policies"]) != int(df_fiar["n_policies"].sum()):
        raise RuntimeError("the policy-level record does not reach the tract sample's policies")
    primary_dist = pd.read_csv(os.path.join(base_dir, PRIMARY_DISTRIB))
    tables = build_statistics(
        df_fiar, {"n_tracts_raw": len(agg), "n_policies_raw": int(agg["n_policies"].sum())},
        unmatched, coverage, coverage_aligned, cpi_u, primary_dist)
    tables["attrition"] = build_attrition(counts, filter_log, agg, tract_log, unmatched,
                                          df_fiar)

    print("\n[5] output")
    written = write_outputs(RUN_ROOT, base_dir, tables, df_fiar)
    written += [str(r["path"]) for r in acs_records.values()]
    written.append(core_io.project_relative(os.path.join(acs_dir, ACS_RETRIEVAL), base_dir))
    median = tables["distribution"].query(
        "weighting == 'equal_tract' and statistic == 'P50'").iloc[0]
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME, script=SCRIPT, base_dir=base_dir,
        input_paths=[i.path for i in inputs], outputs=sorted(written),
        runtime_seconds=time.time() - started, git=git, seed=SEED, stale_inputs=stale,
        extra={
            "role": "SQ1-2020 benchmark (stage 09f, primary-only)",
            "declared_inputs": declared,
            "register": "docs/decisions_sq1.md, SQ1-2020 (2026-10-15)",
            "pre_registration": {
                "snapshot_date": SNAPSHOT_DATE, "acs_vintage": ACS_VINTAGE,
                "acs_tables": list(ACS_TABLES), "income_basis": INCOME_BASIS,
                "effective_date_min_year": EFFECTIVE_DATE_MIN_YEAR,
                "policy_floor": POLICY_FLOOR, "bootstrap_draws": N_BOOT, "seed": SEED,
                "min_valid_draw_share": MIN_VALID_DRAW_SHARE,
                "ct_relationship_path": CT_RELATIONSHIP_PATH, "cpi_years": list(CPI_YEARS),
                "year_label": YEAR_LABEL, "file_prefix": PREFIX},
            "reading": READING,
            "sample_definition": sample_definition(),
            "acs_download": {t: {k: v for k, v in r.items()} for t, r in acs_records.items()},
            "counts": {**counts,
                       "owner_sfh_after_03": int(policies["_in_force_snapshot"].sum()),
                       "tracts_aggregate": len(agg),
                       "tracts_final": len(df_fiar),
                       "policies_final": int(df_fiar["n_policies"].sum())},
            "fiar_median_equal_tract": {"estimate": float(median["estimate"]),
                                        "ci_low": float(median["ci_low"]),
                                        "ci_high": float(median["ci_high"])},
        })
    manifest_rel = core_io.write_manifest(os.path.join(RUN_ROOT, OUT_DIR, OUT_MANIFEST),
                                          manifest, base_dir)
    for w in sorted(written) + [manifest_rel]:
        print(f"  {w}")
    print(f"\n  FIAR median (equal tract) {SNAPSHOT_YEAR}: {100 * float(median['estimate']):.3f} % "
          f"[{100 * float(median['ci_low']):.3f}, {100 * float(median['ci_high']):.3f}]")
    print(f"\nDone in {time.time() - started:.0f}s.")


if __name__ == "__main__":
    # Before the log Tee opens (and truncates) the log.
    core_io.require_primary_run("09f_SQ1_benchmark_2020")
    parser = argparse.ArgumentParser(description=ANALYSIS_NAME)
    parser.add_argument("--allow-dirty", action="store_true",
                        help="mark the run as deliberately dirty in the manifest; the "
                             "run is not refused. Results from such a run correspond to no "
                             "commit and must not be cited as reproducible from one.")
    parser.add_argument("--allow-stale", action="store_true",
                        help="run although a declared input is older than something it "
                             "was derived from. The manifest records which.")
    parser.add_argument("--force", action="store_true",
                        help="download the two ACS tables again although they exist.")
    args = parser.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                      # type: ignore[assignment]
    try:
        main(allow_dirty=args.allow_dirty, allow_stale=args.allow_stale, force=args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
