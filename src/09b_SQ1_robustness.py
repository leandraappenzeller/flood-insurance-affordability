"""Test whether the SQ1 results of 09 stay stable under alternative choices.

The stage runs the SQ1 robustness battery (ROB1-ROB7) for one income
basis. Each check changes a single assumption, states what it holds
constant, and compares its estimate with the primary estimate read from
09's tables. The checks cover the income vintage, the no-contents
subsample, the policy floor and rescue rules, the vintage crosswalk, the
upper tail and the income precision; r06 summarises them. The stage never
decides H1.

Notes
-----
Run::

    python src/09b_SQ1_robustness.py --income-basis B19013
        [--report-mode summary|full|debug] [--allow-dirty] [--force]

Run after 09 on the same basis. The stage refuses a basis mismatch,
checked against every fiar_tract file's income_basis and the primary
manifest. It is primary-only (core_io.PRIMARY_ONLY_STAGES) and refuses a
pass. It refuses a dirty working tree unless --allow-dirty and a stale
producer input unless --force.

The stage never redefines H1, the FIAR formulas (sq1_core) or the
weighted-quantile algorithm (core_stats); never writes a fiar_tract file
or a primary SQ1 table; never selects a specification by its result; and
never bundles several changed assumptions under one label. Every input is
required: without the two Census geography files the rebuilt samples of
ROB2, ROB3 and ROB3b would not reproduce the primary geography, ROB1b
could not rebuild a legacy-key tract's denominator, and ROB4 could not
audit the classification.

Inputs:

data/processed/acs_analysis_<year>.parquet
    From 06.
data/processed/fiar_tract_B19013_<year>.parquet
    From 09.
data/processed/fiar_tract_B25119_owner_<year>.parquet
    From 09.
data/processed/fiar_unmatched_tracts_B19013.csv
    From 07.
data/processed/fiar_unmatched_tracts_B25119_owner.csv
    From 07.
data/processed/nfip_sfh_analysis.parquet
    From 03.
data/raw/acs22_cousub22_tract22_st09.txt
    Raw download.
data/raw/acs_B19013_<year>.parquet
    From 04.
data/raw/acs_B25119_<year>.parquet
    From 04.
data/raw/tab20_tract20_tract10_natl.txt
    Raw download.
data/reference/acs_income_reference.csv
    Reference file.
data/reference/cpi_u_reference.csv
    Reference file.
output/tables/sq1/primary/01_sample_and_rr2_audit.csv
    From 09.
output/tables/sq1/primary/02_fiar_distribution_<year>.csv
    From 09.
output/tables/sq1/primary/03_benchmark_comparison_<year>.csv
    From 09.
output/tables/sq1/primary/04_h1_summary_<year>.csv
    From 09.
output/tables/sq1/primary/05_context_change_<year>_<year>.csv
    From 09.
output/tables/sq1/primary/06_fiar_percentiles_by_year.csv
    From 09.
output/tables/sq1/primary/07_burden_band_comparison_<year>.csv
    From 09.
output/tables/sq1/primary/sq1_primary_manifest.json
    From 09.

Per basis the stage reads that basis's tract and unmatched files and 09's
tables of its tree (the B19013 tree is listed); the primary tables'
digests go under depends_on_primary.

Outputs:

output/tables/sq1/owner_income_B25119/robustness/r01_income_vintage.csv
output/tables/sq1/owner_income_B25119/robustness/r01b_income_vintage_tract_level.csv
output/tables/sq1/owner_income_B25119/robustness/r02_no_contents_coverage_subsample.csv
output/tables/sq1/owner_income_B25119/robustness/r03_minimum_policy_floor.csv
output/tables/sq1/owner_income_B25119/robustness/r04_vintage_crosswalk_audit.csv
output/tables/sq1/owner_income_B25119/robustness/r04_vintage_crosswalk_tract_diagnostic.csv
output/tables/sq1/owner_income_B25119/robustness/r05_upper_tail_concentration.csv
output/tables/sq1/owner_income_B25119/robustness/r06_robustness_summary.csv
output/tables/sq1/owner_income_B25119/robustness/r07_burden_band_robustness.csv
output/tables/sq1/owner_income_B25119/robustness/r08_income_denominator_precision.csv
output/tables/sq1/owner_income_B25119/robustness/sq1_robustness_manifest.json
output/tables/sq1/robustness/r01_income_vintage.csv
output/tables/sq1/robustness/r01b_income_vintage_tract_level.csv
output/tables/sq1/robustness/r02_no_contents_coverage_subsample.csv
    Read by 09d.
output/tables/sq1/robustness/r03_minimum_policy_floor.csv
    Read by 09d.
output/tables/sq1/robustness/r04_vintage_crosswalk_audit.csv
output/tables/sq1/robustness/r04_vintage_crosswalk_tract_diagnostic.csv
output/tables/sq1/robustness/r05_upper_tail_concentration.csv
output/tables/sq1/robustness/r06_robustness_summary.csv
output/tables/sq1/robustness/r07_burden_band_robustness.csv
output/tables/sq1/robustness/r08_income_denominator_precision.csv
output/tables/sq1/robustness/sq1_robustness_manifest.json

r06 has one row per check and statistic; r08 is a grid, and no row of it
is the result. The stage also removes superseded flat files from the
processed-data directory. Log: PATHS.robustness_log.
"""

# =============================================================
# 1  IMPORTS AND CONFIGURATION
# =============================================================
import argparse
import contextlib
import io
import json
import os
import sys
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import duckdb
import numpy as np
import pandas as pd

import core_geo
import core_io
from config import (
    EXCLUDE_CANCELLED_AT_SNAPSHOT,
    IN_FORCE_MODE,
    IN_FORCE_SNAPSHOT_MONTH_DAY,
    MIN_POLICIES_PER_TRACT,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
)

# YEARS and RUN_ROOT come from the run context (core_io). 09b is primary-only
# (core_io.PRIMARY_ONLY_STAGES), so whenever it runs they equal config.YEARS and
# the repository root (core_io.repo_root()).
YEARS = list(core_io.run_context().years)
RUN_ROOT: str = core_io.run_root()
import core_stats
import labels as GL  # noqa: E402

# The shared SQ1 library.
import sq1_core as core

# 07 is loaded by file path, because "07_acs_nfip_match" is not a valid
# import name. 07 guards its main(), so loading it runs and writes nothing.
_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_acsnfip_match")

# --- constants ------------------------------------------------
ANALYSIS_NAME: str = "SQ1 robustness — stability of the national FIAR results"

# H1 is a statement about one cross-section, and which one is a design
# decision (docs/preregistration_sq1.md), not a consequence of YEARS. It is a
# literal on purpose: max(YEARS) would re-point H1 to 2025 under the
# [2024, 2025] pass, a different hypothesis under the same name.
PRIMARY_YEAR: int = 2024

_ctx = core_io.run_context()
if _ctx.is_primary and PRIMARY_YEAR not in YEARS:
    raise ValueError(
        f"PRIMARY_YEAR is pinned to {PRIMARY_YEAR} but the primary pass runs "
        f"YEARS={YEARS}. Either config.YEARS moved or the pin is stale; both "
        f"are author decisions, not things this stage may resolve.")
CONTEXT_YEAR: int = min(YEARS)

RANDOM_SEED: int = 42                 # same stream design as the primary analysis
N_BOOT: int = 2_000
BOOTSTRAP_UNIT: str = "county (complete 5-digit FIPS blocks)"
MIN_VALID_DRAW_SHARE: float = 0.99

ROB3_MIN_POLICIES: int = 25           # the stricter floor ROB3 tests

# Every ACS margin of error is published at the 90% confidence level, so the
# standard error is MOE / 1.645. Same constant 05_acs_quality_check.py uses.
ACS_MOE_Z_90: float = 1.645

# ROB7's CV grid, declared before the check first ran and not derived from
# the data, so it cannot be tuned to the answer. 0.30 is the Census Bureau's
# conventional marker and sits in the middle of the grid, so the grid does
# not privilege it. The grid is the result; no row on it is (see
# run_rob7_income_precision).
ROB7_CV_GRID: tuple[float, ...] = (0.15, 0.20, 0.25, 0.30, 0.40, 0.50)

# ROB1 geographies: national only, because SQ1 is a national question.
ROB1_GEOGRAPHIES: list[str] = ["National"]

# A robustness estimate is called "stable" when it stays within this relative
# distance of the primary estimate AND does not change the benchmark reading.
# Fixed in advance so no check can be declared stable after seeing its result.
STABILITY_TOLERANCE_REL: float = 0.10   # 10% of the primary estimate

# What a row's robustness_estimate is compared against; only these two
# strings may appear in comparison_target. ROB1's reference is its own ACS
# 5-year aggregate, computed inside the check, so it is never written into a
# column called primary_estimate.
COMPARE_PRIMARY: str = "primary analysis estimate"
COMPARE_INTERNAL: str = "internal reference within check"

# Every sample-based check (ROB2, ROB3, ROB3b) reports the mean-premium ratio
# beside the CBO analog, under the same aggregation, for
# 09d_benchmark_appendix.py's appendix synthesis. They are computed here so
# that 09d never re-runs a check; the definition column names the estimand.
FIAR_MEAN_ANALOG_DEFINITION: str = (
    f"equally-weighted median across retained tracts of the "
    f"{GL.label('FIAR', False)} in its mean form, "
    f"FIAR_mean = tract {GL.label('premium_mean', False)} / tract "
    f"{GL.label('income', False)}")

# --- income basis (which ACS median is the FIAR denominator) ---
# Selected with --income-basis and resolved once, as in 09. The definition
# comes from 07_acs_nfip_match.INCOME_DEFINITIONS via core.basis_spec() and
# the output tree from core.basis_paths(). ROB3 and ROB3b pass the
# denominator to 07's match_acs(), and ROB2 takes it from the primary frame,
# so the same code runs on whichever income column the spec names.
INCOME_BASIS_CHOICES: tuple[str, ...] = core.INCOME_BASIS_CHOICES
DEFAULT_INCOME_BASIS: str = core.INCOME_BASIS_DEFAULT

BASIS: core.BasisSpec = core.basis_spec(DEFAULT_INCOME_BASIS, _MATCH.INCOME_DEFINITIONS)
PATHS: core.BasisPaths = core.basis_paths(DEFAULT_INCOME_BASIS)


def set_income_basis(basis: str) -> None:
    """Resolve the income basis for this run.

    Call it before main(); the log path and every input path depend on it.

    Parameters
    ----------
    basis : str
        One of INCOME_BASIS_CHOICES; sets the module's BASIS and PATHS.
    """
    global BASIS, PATHS  # noqa: PLW0603 - module state set once by main()
    BASIS = core.basis_spec(basis, _MATCH.INCOME_DEFINITIONS)
    PATHS = core.basis_paths(basis)


# --- inputs ---
NFIP_ANALYSIS_FILENAME     = core_io.NFIP_ANALYSIS_FILENAME
ACS_ANALYSIS_FILENAME_TMPL = core_io.ACS_ANALYSIS_FILENAME_TMPL
# The categories 07 assigns to a tract whose ACS join failed because its
# code is a retired 2010-vintage one. ROB4 validates the classification, not
# the rescue, so it audits every outcome: "vintage_rescued",
# "vintage_requires_allocation" (a deliberate exclusion: a 2020 successor is
# shared with another 2010 tract) and "vintage_unrescued" (an exact partition
# whose ACS successors are unavailable, or an unmapped GEOID). "vintage" lets
# ROB4 read an unmatched CSV that carries the undivided label.
VINTAGE_CATEGORIES: tuple[str, ...] = (
    "vintage", "vintage_rescued", "vintage_requires_allocation",
    "vintage_unrescued")

# The two Census geography files, both required (module docstring). The CT
# file name comes from core_geo, so 07, 10 and this stage name the same file.
CROSSWALK_FILENAME         = core_io.CROSSWALK_FILENAME
CROSSWALK_SOURCE_URL       = ("https://www2.census.gov/geo/docs/maps-data/data/rel2020/"
                              "tract/tab20_tract20_tract10_natl.txt")
CT_RELATIONSHIP_FILENAME   = core_geo.CT_RELATIONSHIP_FILENAME
ACS_REFERENCE_PATH         = os.path.join("data", "reference", "acs_income_reference.csv")

# The producer manifests of what this battery reads, for a producer-input check
# (core_io.assert_producer_inputs_current): 09's, resolved with the basis as
# PATHS.primary_manifest, and 07's at MATCH_STAGE_MANIFEST_PATH.
PRIMARY_STAGE_SCRIPT: str = "09_SQ1_national.py"
MATCH_STAGE_SCRIPT: str = "07_acs_nfip_match.py"
MATCH_STAGE_MANIFEST_PATH: str = _MATCH.OUT_MANIFEST


def fiar_tract_filename(year: int) -> str:
    """Return the name of 09's tract file for the resolved basis.

    Parameters
    ----------
    year : int
        Analysis year.

    Returns
    -------
    str
        File name fiar_tract_<basis>_<year>.parquet, without a directory.
    """
    return core.FIAR_TRACT_FILENAME_TMPL.format(basis=BASIS.basis, year=year)


def unmatched_tracts_filename() -> str:
    """Return the name of 07's unmatched-tract log for the resolved basis.

    Returns
    -------
    str
        File name fiar_unmatched_tracts_<basis>.csv, without a directory;
        ROB4 reads it.
    """
    return core.UNMATCHED_TRACTS_FILENAME_TMPL.format(basis=BASIS.basis)


def acs_raw_income_filename(year: int) -> str:
    """Return the name of the raw pre-06 ACS file for the resolved basis.

    07's vintage rescue inside _rebuild_sample() reads it.

    Parameters
    ----------
    year : int
        Analysis year.

    Returns
    -------
    str
        File name, without a directory.
    """
    return BASIS.raw_filename_tmpl.format(year=year)

PRIMARY_AUDIT       = core_io.SQ1_AUDIT_TABLE
PRIMARY_DISTRIB     = f"02_fiar_distribution_{PRIMARY_YEAR}.csv"
PRIMARY_BENCHMARK   = f"03_benchmark_comparison_{PRIMARY_YEAR}.csv"
PRIMARY_H1          = f"04_h1_summary_{PRIMARY_YEAR}.csv"
PRIMARY_CONTEXT     = f"05_context_change_{CONTEXT_YEAR}_{PRIMARY_YEAR}.csv"
PRIMARY_PERCENTILES = core_io.SQ1_PERCENTILES_TABLE
PRIMARY_BAND        = f"07_burden_band_comparison_{PRIMARY_YEAR}.csv"
# All seven primary tables, 05 and 07 included: table 07, the band
# comparison, is a reported result and needs robustness coverage.
REQUIRED_PRIMARY = [PRIMARY_AUDIT, PRIMARY_DISTRIB, PRIMARY_BENCHMARK,
                    PRIMARY_H1, PRIMARY_CONTEXT, PRIMARY_PERCENTILES,
                    PRIMARY_BAND]

# --- outputs (robustness directory only) ---
OUT_R01 = "r01_income_vintage.csv"
OUT_R01B = "r01b_income_vintage_tract_level.csv"
OUT_R02 = core_io.SQ1_R02_TABLE
OUT_R03 = core_io.SQ1_R03_TABLE
OUT_R04 = "r04_vintage_crosswalk_audit.csv"
OUT_R04_TRACT = "r04_vintage_crosswalk_tract_diagnostic.csv"
OUT_R05 = core_io.SQ1_R05_TABLE
OUT_R07 = "r07_burden_band_robustness.csv"
# File numbers and check ids are not required to coincide: r06 is the summary,
# r07 the band coverage produced by ROB3/ROB3b, and r08 the ROB7 grid.
OUT_R08 = "r08_income_denominator_precision.csv"
OUT_R06 = "r06_robustness_summary.csv"

REPORT_MODES = ("summary", "full", "debug")

# Set from --allow-dirty before main() runs; the manifest records it.
ALLOW_DIRTY: bool = False

# Set from --force before main() runs. Without it the run refuses to start
# when 09's or 07's manifest records an input that has since changed; the
# manifest lists what was overridden under stale_inputs_overridden.
FORCE: bool = False


# The console tee (core_io.Tee), under the name __main__ uses.
_Tee = core_io.Tee


# =============================================================
# 2  PRIMARY-INPUT VALIDATION AND PROTECTION
# =============================================================

def require_geography_inputs(base_dir: str) -> list[core_io.StageInput]:
    """Validate the geography inputs up front and return them.

    A missing file raises here, before a rebuilt sample can differ from the
    primary one, and the error names what produces it.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    list of core_io.StageInput
        The list from `geography_inputs`.
    """
    inputs = geography_inputs(base_dir)
    core_io.validate_inputs(inputs, base_dir)
    return inputs


def geography_inputs(base_dir: str) -> list[core_io.StageInput]:
    """Return the geography files and the per-year ACS files read beside them.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    list of core_io.StageInput
        The crosswalk and CT relationship files, and per year the ACS
        analysis table and the raw income extract.
    """
    raw = os.path.join(base_dir, RAW_DATA_DIR)
    inputs = [
        core_io.StageInput(
            path=os.path.join(raw, CROSSWALK_FILENAME),
            produced_by=f"(downloaded from {CROSSWALK_SOURCE_URL})"),
        core_io.StageInput(
            path=os.path.join(raw, CT_RELATIONSHIP_FILENAME),
            produced_by="(downloaded from the Census 2022 Connecticut relationship files)"),
    ]
    for year in YEARS:
        inputs.append(core_io.StageInput(
            path=os.path.join(base_dir, PROCESSED_DATA_DIR,
                              ACS_ANALYSIS_FILENAME_TMPL.format(year=year)),
            produced_by="06_acs_filters_applied.py"))
        inputs.append(core_io.StageInput(
            path=os.path.join(raw, acs_raw_income_filename(year)),
            produced_by="04_acs_data_load.py"))
    return inputs


def stage_inputs(base_dir: str, proc_dir: str, nfip_path: str) -> list[core_io.StageInput]:
    """Return every file this stage reads, with the script that produces it.

    Parameters
    ----------
    base_dir : str
        Repository root.
    proc_dir : str
        The run's data/processed directory.
    nfip_path : str
        Path of the NFIP analysis extract.

    Returns
    -------
    list of core_io.StageInput
        The files `_hashed_inputs` digests, plus the primary tables and
        the primary manifest. The producer-input check and validate_inputs
        work from this list.
    """
    primary_dir = os.path.join(base_dir, PATHS.primary_dir)
    primary_run = f"{PRIMARY_STAGE_SCRIPT} --income-basis {BASIS.basis}"
    inputs = [
        core_io.StageInput(path=nfip_path, produced_by="03_nfip_filters_applied.py"),
        core_io.StageInput(path=os.path.join(base_dir, ACS_REFERENCE_PATH),
                           produced_by=core_io.TRACKED_REFERENCE_ORIGIN),
        core_io.StageInput(path=os.path.join(base_dir, core_io.CPI_U_REFERENCE_PATH),
                           produced_by=core_io.TRACKED_REFERENCE_ORIGIN),
        core_io.StageInput(path=os.path.join(proc_dir, unmatched_tracts_filename()),
                           produced_by=MATCH_STAGE_SCRIPT),
    ]
    inputs += geography_inputs(base_dir)
    for year in YEARS:
        inputs.append(core_io.StageInput(
            path=os.path.join(proc_dir, fiar_tract_filename(year)), produced_by=primary_run))
    for name in REQUIRED_PRIMARY:
        inputs.append(core_io.StageInput(
            path=os.path.join(primary_dir, name), produced_by=primary_run))
    inputs.append(core_io.StageInput(
        path=os.path.join(base_dir, PATHS.primary_manifest), produced_by=primary_run))
    return inputs


def producer_manifests(root: str) -> list[tuple[str, str]]:
    """Return the producer manifests the producer-input check reads.

    Parameters
    ----------
    root : str
        Repository root.

    Returns
    -------
    list of tuple of str
        (manifest path, writing script) for 09's primary manifest of the
        resolved basis and for 07's manifest.
    """
    return [
        (os.path.join(root, PATHS.primary_manifest), PRIMARY_STAGE_SCRIPT),
        (os.path.join(root, MATCH_STAGE_MANIFEST_PATH), MATCH_STAGE_SCRIPT),
    ]


def load_and_validate_primary(base_dir: str) -> dict[str, object]:
    """Read, validate and hash every primary table the stage compares with.

    The hashes let the end of the run prove that no primary table changed.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    dict
        Keys tables (name -> DataFrame), hashes (name -> SHA-256) and dir.

    Raises
    ------
    FileNotFoundError
        If a primary table is missing.
    ValueError
        If table 03 lacks a required column or has any benchmark row other
        than CBO.
    """
    primary_dir = os.path.join(base_dir, PATHS.primary_dir)
    missing = [f for f in REQUIRED_PRIMARY
               if not os.path.exists(os.path.join(primary_dir, f))]
    if missing:
        raise FileNotFoundError(
            f"Missing primary SQ1 output(s) {missing} in {PATHS.primary_dir}. "
            f"Run `python src/09_SQ1_national.py --income-basis {BASIS.basis}` "
            "before this script.")

    tables = {name: pd.read_csv(os.path.join(primary_dir, name)) for name in REQUIRED_PRIMARY}
    hashes = {name: core_io.sha256_file(os.path.join(primary_dir,
                                                     name)) for name in REQUIRED_PRIMARY}

    bench = tables[PRIMARY_BENCHMARK]
    for required_col in ("benchmark_id", "estimate", "ci_low", "ci_high",
                         "comparability_status", "h1_verdict_this_benchmark"):
        if required_col not in bench.columns:
            raise ValueError(
                f"{PRIMARY_BENCHMARK} has no {required_col!r} column — the primary "
                "output does not match the schema this robustness battery expects.")
    # CBO is the only benchmark of the primary analysis; the mean-premium
    # literature comparison is appendix-only (output/tables/sq1/appendix/).
    if set(bench["benchmark_id"]) != {"CBO"}:
        raise ValueError(
            f"{PRIMARY_BENCHMARK} must carry exactly one benchmark row (CBO); "
            f"found {sorted(set(bench['benchmark_id']))}.")

    return {"tables": tables, "hashes": hashes, "dir": primary_dir}


def assert_counting_unit_matches_config(df_fiar_by_year: dict[int, pd.DataFrame]) -> str:
    """Check that every tract file used the configured counting unit.

    Parameters
    ----------
    df_fiar_by_year : dict
        Year mapped to the primary FIAR tract frame.

    Returns
    -------
    str
        The primary year's counting-unit label (not used in this file).

    Raises
    ------
    ValueError
        If a frame has no counting_unit column or a unit other than the
        one 07 derives from the current config.

    Notes
    -----
    ROB2 and ROB3 re-aggregate the raw policy rows through 07's
    aggregate_year under the current config, while the primary frames come
    from an earlier 09 run. If the config changed in between, every
    relative difference would measure a change of definition, not of
    assumption, and the numbers would still look plausible.
    """
    expected = {year: _MATCH.counting_unit_label(year) for year in df_fiar_by_year}
    for year, df in df_fiar_by_year.items():
        if "counting_unit" not in df.columns:
            raise ValueError(
                f"fiar_tract_{year}.parquet carries no counting_unit column: it was "
                "produced by a pre-correction 09_SQ1_national.py. Re-run 07 and 09 "
                "before this battery, so the counting unit of the primary sample is "
                "recorded rather than assumed.")
        found = set(df["counting_unit"].dropna().unique())
        if found != {expected[year]}:
            raise ValueError(
                f"COUNTING-UNIT MISMATCH for {year}: fiar_tract_{year}.parquet was "
                f"produced under {sorted(found)}, but this run is configured for "
                f"{expected[year]!r} (IN_FORCE_MODE={IN_FORCE_MODE!r}, "
                f"IN_FORCE_SNAPSHOT_MONTH_DAY={IN_FORCE_SNAPSHOT_MONTH_DAY!r}, "
                f"EXCLUDE_CANCELLED_AT_SNAPSHOT={EXCLUDE_CANCELLED_AT_SNAPSHOT!r}). "
                "Re-run 07 and 09 under the current config; a robustness result must "
                "never be compared against a primary result counted differently.")
    return expected[PRIMARY_YEAR]


def assert_primary_manifest_basis(base_dir: str) -> None:
    """Check that the primary manifest records this run's income basis.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Raises
    ------
    FileNotFoundError
        If the primary manifest is missing.
    ValueError
        If the manifest has no income_basis block or records another
        basis.

    Notes
    -----
    _load_primary_frames checks the income_basis column of every tract
    file (core.assert_frame_basis); this function checks what 09's manifest
    says. Either alone can pass by accident. A basis mismatch would make
    every relative difference in r06 measure the denominator rather than
    the assumption under test.
    """
    manifest_path = os.path.join(base_dir, PATHS.primary_manifest)
    if not os.path.exists(manifest_path):
        raise FileNotFoundError(
            f"Missing primary manifest {PATHS.primary_manifest}. Run "
            f"`python src/09_SQ1_national.py --income-basis {BASIS.basis}` first.")
    with open(manifest_path, encoding="utf-8") as fh:
        manifest = json.load(fh)

    block = manifest.get("income_basis")
    if not isinstance(block, dict) or "basis" not in block:
        raise ValueError(
            f"{PATHS.primary_manifest} records no income_basis block: it was written "
            "by a pre-refactor 09. Re-run 09 so the denominator of the primary "
            "analysis is recorded rather than assumed.")

    recorded = str(block["basis"])
    if recorded != BASIS.basis:
        raise ValueError(
            f"INCOME-BASIS MISMATCH: the primary tree at {PATHS.primary_dir} was "
            f"produced on basis {recorded!r}, but this robustness run was invoked "
            f"with --income-basis {BASIS.basis!r}. Refusing to compare a robustness "
            "estimate against a primary estimate built on a different denominator.")


def assert_primary_unchanged(primary: dict[str, object]) -> None:
    """Re-hash every primary table and fail on any difference.

    Called at the end of the run, to prove that 09b changed no primary
    output.

    Parameters
    ----------
    primary : dict
        The result of `load_and_validate_primary`.

    Raises
    ------
    RuntimeError
        If a table's hash changed.
    """
    primary_dir = str(primary["dir"])
    before: dict[str, str] = primary["hashes"]        # type: ignore[assignment]
    for name, digest in before.items():
        now = core_io.sha256_file(os.path.join(primary_dir, name))
        if now != digest:
            raise RuntimeError(
                f"PRIMARY OUTPUT MODIFIED: {name} changed during the robustness run "
                f"({digest[:12]} -> {now[:12]}). 09b must never write a primary output.")


def assert_robustness_only(written: list[str]) -> None:
    """Check that every written path is a robustness output.

    Parameters
    ----------
    written : list of str
        Repository-relative paths the run wrote.

    Raises
    ------
    RuntimeError
        If a path lies outside the robustness directory, manifest and log.
    """
    allowed_prefixes = (
        PATHS.robustness_dir.replace(os.sep, "/"),
        PATHS.robustness_manifest.replace(os.sep, "/"),
        PATHS.robustness_log.replace(os.sep, "/"),
    )
    stray = [p for p in written if not p.startswith(allowed_prefixes)]
    if stray:
        raise RuntimeError(
            f"Robustness run wrote outside the robustness directory: {stray}")


def primary_estimate(primary: dict[str, object], benchmark_id: str) -> dict[str, float]:
    """Read the primary estimate and interval for one benchmark from table 03.

    Parameters
    ----------
    primary : dict
        The result of `load_and_validate_primary`.
    benchmark_id : str
        Benchmark id ("CBO").

    Returns
    -------
    dict
        Keys estimate, ci_low, ci_high, benchmark_value, n_tracts,
        n_policies and benchmark_inside_ci.
    """
    bench: pd.DataFrame = primary["tables"][PRIMARY_BENCHMARK]        # type: ignore[index]
    r = bench[bench["benchmark_id"] == benchmark_id].iloc[0]
    return {
        "estimate": float(r["estimate"]),
        "ci_low": float(r["ci_low"]),
        "ci_high": float(r["ci_high"]),
        "benchmark_value": float(r["benchmark_value"]),
        "n_tracts": int(r["n_tracts"]),
        "n_policies": int(r["n_policies"]),
        "benchmark_inside_ci": bool(r["benchmark_inside_ci"]),
    }


def primary_distribution_stat(primary: dict[str, object], weighting: str,
                              statistic: str,
                              definition: str = core.FIAR_DEF_CBO) -> float:
    """Read one statistic from the primary distribution table 02.

    Parameters
    ----------
    primary : dict
        The result of `load_and_validate_primary`.
    weighting : str
        Value of the weighting column.
    statistic : str
        Value of the statistic column.
    definition : str, default core.FIAR_DEF_CBO
        FIAR definition of the row.

    Returns
    -------
    float
        The row's estimate, or NaN when table 02 has no such row.
    """
    dist: pd.DataFrame = primary["tables"][PRIMARY_DISTRIB]           # type: ignore[index]
    sel = dist[(dist["fiar_definition"] == definition)
               & (dist["weighting"] == weighting)
               & (dist["statistic"] == statistic)]
    if sel.empty:
        return float("nan")
    return float(sel.iloc[0]["estimate"])


# =============================================================
# 3  SHARED HELPERS
# =============================================================

def equal_weighted_median(values: np.ndarray) -> float:
    """Return the equally weighted median, the benchmark-aligned aggregate.

    It equals the primary analysis's, because both call
    core_stats.weighted_quantiles.

    Parameters
    ----------
    values : numpy.ndarray
        FIAR values, one per tract.

    Returns
    -------
    float
        The median.
    """
    return core_stats.weighted_quantiles(values, core.equal_weights(len(values)), [50])[0]


def concentration_ratios(values: np.ndarray, weights: np.ndarray) -> tuple[float, float]:
    """Return P90/P50 and P95/P50 under the given weights.

    Parameters
    ----------
    values : numpy.ndarray
        FIAR values.
    weights : numpy.ndarray
        Weights; unit weights give equal tracts.

    Returns
    -------
    tuple of float
        (P90/P50, P95/P50), or (NaN, NaN) when the weighted median is
        zero.
    """
    p50, p90, p95 = core_stats.weighted_quantiles(values, weights, [50, 90, 95])
    if not p50:
        return (float("nan"), float("nan"))
    return (p90 / p50, p95 / p50)


def holm_adjust(pvalues: list[float]) -> list[float]:
    """Apply the Holm-Bonferroni step-down adjustment.

    ROB5 applies it across the two upper-tail ratios, so testing both
    P90/P50 and P95/P50 cannot inflate the family-wise error rate.

    Parameters
    ----------
    pvalues : list of float
        Raw p-values; non-finite values are skipped.

    Returns
    -------
    list of float
        Adjusted p-values in input order, monotone and capped at 1; NaN
        where the input was not finite.
    """
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: (np.inf if not np.isfinite(pvalues[i]) else pvalues[i]))
    out = [float("nan")] * m
    running = 0.0
    for rank, i in enumerate(order):
        p = pvalues[i]
        if not np.isfinite(p):
            continue
        adj = min(1.0, (m - rank) * p)
        running = max(running, adj)          # enforce monotonicity
        out[i] = running
    return out


def compare_to_primary(
    primary_value: float,
    robust_value: float,
    tolerance: float = STABILITY_TOLERANCE_REL,
) -> tuple[float, float, bool]:
    """Compare a robustness estimate with its reference value.

    Parameters
    ----------
    primary_value : float
        Reference value; may be pd.NA.
    robust_value : float
        Robustness estimate; may be pd.NA.
    tolerance : float, default STABILITY_TOLERANCE_REL
        Relative tolerance, as a ratio.

    Returns
    -------
    tuple
        (absolute difference, relative difference in percent, within
        tolerance). NaN, NaN, False when either value is missing or not
        finite.

    Notes
    -----
    A difference row has no primary estimate by construction and an audit
    row has neither, so pd.NA is caught before np.isfinite, which would
    raise on it.
    """
    if pd.isna(primary_value) or pd.isna(robust_value):
        return (float("nan"), float("nan"), False)
    primary_value, robust_value = float(primary_value), float(robust_value)
    if not (np.isfinite(primary_value) and np.isfinite(robust_value)):
        return (float("nan"), float("nan"), False)
    abs_d = robust_value - primary_value
    rel_d = 100.0 * abs_d / primary_value if primary_value else float("nan")
    return (abs_d, rel_d, bool(np.isfinite(rel_d) and abs(rel_d) <= 100 * tolerance))


# =============================================================
# 4  ROB1 — INCOME VINTAGE, ACS 5-year vs ACS 1-year (r01)
# =============================================================
# Reference income values live in data/reference/acs_income_reference.csv,
# not in this source file.

def load_acs_reference(base_dir: str) -> pd.DataFrame:
    """Read the ACS reference table and check that it covers ROB1's needs.

    The check runs before any calculation, so a missing vintage fails with
    a clear message rather than a KeyError mid-loop.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    pandas.DataFrame
        The reference table.

    Raises
    ------
    FileNotFoundError
        If the table is missing.
    ValueError
        If a column is missing, or a year and geography of ROB1 lacks an
        ACS 5-year or 1-year value or has a non-positive one.
    """
    path = os.path.join(base_dir, ACS_REFERENCE_PATH)
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing {ACS_REFERENCE_PATH}. ROB1's reference income values are "
            "version-controlled in that file, not hardcoded in this script.")
    df = pd.read_csv(path)
    needed_cols = {"geography", "year", "acs_product", "variable", "value_usd",
                   "source", "retrieval_date"}
    missing_cols = needed_cols - set(df.columns)
    if missing_cols:
        raise ValueError(f"{ACS_REFERENCE_PATH} is missing column(s) {sorted(missing_cols)}")

    for geo in ROB1_GEOGRAPHIES:
        for year in YEARS:
            for product in ("ACS 5-year", "ACS 1-year"):
                sel = df[(df["geography"] == geo) & (df["year"] == year)
                         & (df["acs_product"] == product)]
                if sel.empty:
                    raise ValueError(
                        f"{ACS_REFERENCE_PATH} has no {product} value for "
                        f"{geo} {year}; ROB1 cannot run.")
                if float(sel.iloc[0]["value_usd"]) <= 0:
                    raise ValueError(
                        f"{ACS_REFERENCE_PATH}: non-positive income for {geo} {year} {product}")
    return df


def run_rob1_income_vintage(
    df_fiar_by_year: dict[int, pd.DataFrame],
    df_reference: pd.DataFrame,
) -> pd.DataFrame:
    """Run ROB1: the income denominator from ACS 5-year to ACS 1-year.

    ROB1 holds constant the sample, the premium definition, the policy
    floor, the rescue rules and the FIAR formulas.

    Parameters
    ----------
    df_fiar_by_year : dict
        Year mapped to the primary FIAR tract frame.
    df_reference : pandas.DataFrame
        ACS reference table, as from `load_acs_reference`.

    Returns
    -------
    pandas.DataFrame
        One row per year and geography.

    Notes
    -----
    ACS 1-year publishes estimates only for geographies of 65,000+
    population, so it has no tract-level data. ROB1 therefore compares
    aggregates (national policy-weighted mean premium over national median
    income) and is not comparable to the tract-distribution statistics of
    the primary table. It bounds how much the denominator vintage could
    move a burden ratio.
    """
    rows: list[dict[str, object]] = []
    for year in YEARS:
        df = df_fiar_by_year[year]
        w  = df["n_policies"].to_numpy(dtype=float)
        agg_mean_premium = float(np.dot(df["mean_premium"].to_numpy(dtype=float), w) / w.sum())

        for geo in ROB1_GEOGRAPHIES:
            def _value(product: str, geo: str = geo, year: int = year) -> float:
                sel = df_reference[(df_reference["geography"] == geo)
                                   & (df_reference["year"] == year)
                                   & (df_reference["acs_product"] == product)]
                return float(sel.iloc[0]["value_usd"])

            income_5y, income_1y = _value("ACS 5-year"), _value("ACS 1-year")
            fiar_5y, fiar_1y = agg_mean_premium / income_5y, agg_mean_premium / income_1y
            abs_d, rel_d, stable = compare_to_primary(fiar_5y, fiar_1y)

            rows.append({
                "robustness_id": "ROB1",
                "year": year,
                "geography": geo,
                "assumption_changed": "income denominator: ACS 5-year -> ACS 1-year",
                "aggregate_mean_premium": agg_mean_premium,
                "income_acs5": income_5y,
                "income_acs1": income_1y,
                "aggregate_fiar_acs5": fiar_5y,
                "aggregate_fiar_acs1": fiar_1y,
                "absolute_difference": abs_d,
                "relative_difference_percent": rel_d,
                "within_tolerance": stable,
                "n_tracts": int(len(df)),
                "n_policies": int(w.sum()),
                "estimand": (f"aggregate national {GL.label('premium_mean', False)} / "
                             f"national {GL.label('income', False)} — NOT a tract "
                             f"distribution statistic"),
                "limitation": ("ACS 1-year publishes no tract-level estimates (65,000+ "
                               "population geographies only), so the tract-level "
                               f"{GL.label('FIAR', False)} "
                               "distribution cannot be reproduced on a 1-year denominator"),
            })
    return pd.DataFrame(rows)


# =============================================================
# 5  ROB1b — PREVIOUS ACS 5-year VINTAGE, tract level (r01b)
# =============================================================
# run_rob1b_income_vintage_tract_level documents the design of every
# _rob1b_* part.

def _rob1b_prior_vintage_frame(acs_path: str) -> pd.DataFrame:
    """Read the previous ACS vintage: key, basis income and bracket counts.

    Parameters
    ----------
    acs_path : str
        Path of the previous year's ACS analysis file.

    Returns
    -------
    pandas.DataFrame
        Columns fips11 (11-digit string), median_hh_income (the basis
        column, renamed) and the B19001 bracket columns with hh_total;
        rows with a missing income are dropped.
    """
    # The bracket columns are what 07's exact-partition reconstruction sums
    # for a legacy-key tract, so the previous vintage goes through the same
    # function as the primary one.
    prior_cols = (["fips11", BASIS.acs_column] + list(_MATCH.B19001_COLS) + ["hh_total"])
    prior = pd.read_parquet(acs_path, columns=prior_cols)
    prior = prior.rename(columns={BASIS.acs_column: "median_hh_income"})
    prior = prior[prior["median_hh_income"].notna()].copy()
    prior["fips11"] = prior["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    return prior


def _rob1b_recover_legacy_keys(
    full: pd.DataFrame, prior: pd.DataFrame, raw_dir: str, warnings: list[str],
) -> tuple[pd.DataFrame, int]:
    """Recover previous-vintage incomes for tracts missing under their key.

    Parameters
    ----------
    full : pandas.DataFrame
        Primary FIAR tract frame of the primary year.
    prior : pandas.DataFrame
        Previous vintage, as from `_rob1b_prior_vintage_frame`.
    raw_dir : str
        Directory of the geography files.
    warnings : list of str
        Extended in place when tracts cannot be offered to the
        reconstruction.

    Returns
    -------
    recovered : pandas.DataFrame
        Primary rows of the reconstructed tracts with income_prior_vintage.
    n_refused_by_gate : int
        Number of tracts 07's gate refused.

    Notes
    -----
    Every missing primary tract is offered to 07's rescue_vintage_tracts: a
    retired 2010 code with a complete exact partition is reconstructed, and
    anything else is refused by the rules of the primary pipeline. A
    non-vintage GEOID is unmapped in the relationship file and refused too,
    so no pre-filter is needed. Only a basis in 07.VINTAGE_RESCUE_BASES is
    offered.
    """
    crosswalk_path = os.path.join(raw_dir, CROSSWALK_FILENAME)
    ct_path = os.path.join(raw_dir, CT_RELATIONSHIP_FILENAME)
    missing = full[~full["fips11"].isin(set(prior["fips11"]))]
    recovered = pd.DataFrame()
    n_refused_by_gate = 0
    if (len(missing) and BASIS.rescue_from_brackets
            and os.path.exists(crosswalk_path) and os.path.exists(ct_path)):
        topo = core_geo.classify_vintage_topology(crosswalk_path, ct_path)
        with contextlib.redirect_stdout(io.StringIO()):
            rec, refused = _MATCH.rescue_vintage_tracts(
                missing[["fips11", "n_policies"]].copy(), prior, crosswalk_path,
                rescue_from_brackets=BASIS.rescue_from_brackets,
                ct_relationship_path=ct_path, topology=topo)
        n_refused_by_gate = int(len(refused))
        if len(rec):
            recovered = full[full["fips11"].isin(set(rec["fips11"]))].merge(
                rec[["fips11", "median_hh_income"]].rename(
                    columns={"median_hh_income": "income_prior_vintage"}),
                on="fips11", how="inner")
    elif len(missing) and not BASIS.rescue_from_brackets:
        warnings.append(
            f"ROB1b: {len(missing):,} primary tract(s) whose key the previous ACS "
            f"vintage does not publish were not offered to the vintage "
            f"reconstruction: basis {BASIS.basis} is not in "
            "07.VINTAGE_RESCUE_BASES, so no valid estimator exists for it "
            "(the area-weighted successor-median average is withdrawn, "
            "2026-08-09). The common support is the direct matches alone.")
    elif len(missing):
        warnings.append(
            f"ROB1b: {CROSSWALK_FILENAME} or {CT_RELATIONSHIP_FILENAME} is absent, so "
            f"{len(missing):,} primary tract(s) whose key the previous ACS vintage does "
            "not publish could not be offered to the exact-partition reconstruction. "
            "The common support is narrower than it would otherwise be.")
    return recovered, n_refused_by_gate


def _rob1b_coverage(
    joined: pd.DataFrame, n_primary_full: int, n_direct: int, n_recovered: int,
    warnings: list[str],
) -> tuple[int, int, float, bool]:
    """Count the common support and warn when coverage is incomplete.

    Parameters
    ----------
    joined : pandas.DataFrame
        Tracts with both vintages' income (direct and recovered).
    n_primary_full : int
        Number of primary tracts.
    n_direct : int
        Number of direct key matches.
    n_recovered : int
        Number of reconstructed tracts.
    warnings : list of str
        Extended in place when coverage is incomplete.

    Returns
    -------
    n_common : int
        Tracts in the common support.
    n_unavailable : int
        Primary tracts without a previous-vintage income.
    share_covered : float
        Share n_common / n_primary_full.
    coverage_complete : bool
        True when every primary tract is covered.
    """
    n_common = int(len(joined))
    n_unavailable = n_primary_full - n_common
    share_covered = n_common / n_primary_full if n_primary_full else float("nan")
    coverage_complete = n_common == n_primary_full
    if not coverage_complete:
        warnings.append(
            f"ROB1b: the previous ACS vintage covers {n_common:,} of {n_primary_full:,} "
            f"primary tracts ({100 * share_covered:.3f}%). {n_direct:,} matched directly, "
            f"{n_recovered:,} were reconstructed from their 2020 successors under the "
            f"exact-partition rule, and {n_unavailable:,} have no usable previous-vintage "
            "denominator. Both estimates are computed on that common-support subset, so "
            "the comparison isolates the denominator vintage; it is NOT a statement "
            "about the full primary sample.")
    return n_common, n_unavailable, share_covered, coverage_complete


def _rob1b_estimates(
    joined: pd.DataFrame, cpi_u: dict[int, float], prior_year: int,
) -> tuple[float, float, float, float, float, bool]:
    """Compute both vintages' CBO analog on the same rows.

    Parameters
    ----------
    joined : pandas.DataFrame
        Common-support tracts with median_premium, median_hh_income and
        income_prior_vintage.
    cpi_u : dict
        Year mapped to the CPI-U annual average.
    prior_year : int
        Year of the previous vintage.

    Returns
    -------
    est_common_current : float
        Current vintage on the common support.
    est_prior_real : float
        Previous vintage, restated in PRIMARY_YEAR dollars.
    est_prior_nominal : float
        Previous vintage, not deflated.
    abs_d : float
        Difference est_prior_real - est_common_current.
    rel_d : float
        That difference in percent of est_common_current.
    within : bool
        Whether rel_d is within STABILITY_TOLERANCE_REL.
    """
    med_prem = joined["median_premium"].to_numpy(dtype=float)
    inc_now = joined["median_hh_income"].to_numpy(dtype=float)
    inc_prior_nominal = joined["income_prior_vintage"].to_numpy(dtype=float)
    inc_prior_real = inc_prior_nominal * cpi_u[PRIMARY_YEAR] / cpi_u[prior_year]

    # The reference is the current vintage on the common support, not the
    # full-sample primary estimate, so a composition difference cannot be
    # read as a vintage effect.
    est_common_current = equal_weighted_median(med_prem / inc_now)
    est_prior_real = equal_weighted_median(med_prem / inc_prior_real)
    est_prior_nominal = equal_weighted_median(med_prem / inc_prior_nominal)
    abs_d, rel_d, within = compare_to_primary(est_common_current, est_prior_real)
    return est_common_current, est_prior_real, est_prior_nominal, abs_d, rel_d, within


def _rob1b_row(
    full: pd.DataFrame, joined: pd.DataFrame, cpi_u: dict[int, float], prior_year: int,
    n_primary_full: int, n_common: int, n_unavailable: int, share_covered: float,
    coverage_complete: bool, n_direct: int, n_recovered: int, n_refused_by_gate: int,
    est_common_current: float, est_prior_real: float, est_prior_nominal: float,
    abs_d: float, rel_d: float, within: bool,
) -> pd.DataFrame:
    """Build the one r01b row.

    Parameters
    ----------
    full : pandas.DataFrame
        Primary FIAR tract frame of the primary year.
    joined : pandas.DataFrame
        Common-support tracts.
    cpi_u : dict
        Year mapped to the CPI-U annual average.
    prior_year : int
        Year of the previous vintage.
    n_primary_full, n_common, n_unavailable : int
        Counts, as from `_rob1b_coverage`.
    share_covered : float
        Share of primary tracts in the common support.
    coverage_complete : bool
        Whether every primary tract is covered.
    n_direct, n_recovered, n_refused_by_gate : int
        Direct matches, reconstructed tracts and tracts 07's gate refused.
    est_common_current, est_prior_real, est_prior_nominal : float
        Estimates, as from `_rob1b_estimates`.
    abs_d, rel_d : float
        Absolute difference and relative difference in percent.
    within : bool
        Whether the difference is within tolerance.

    Returns
    -------
    pandas.DataFrame
        One row.
    """
    same_tracts_claim = (
        "the SAME primary tracts" if coverage_complete else
        f"a common-support subset of {n_common:,} of the {n_primary_full:,} primary "
        f"tracts ({100 * share_covered:.3f}%)")

    return pd.DataFrame([{
        "robustness_id": "ROB1b",
        "year": PRIMARY_YEAR,
        "assumption_changed": (
            f"income denominator: ACS 5-year {PRIMARY_YEAR} vintage -> "
            f"ACS 5-year {prior_year} vintage, restated in {PRIMARY_YEAR} dollars, "
            f"on {same_tracts_claim}"),
        "acs_vintage_primary": PRIMARY_YEAR,
        "acs_vintage_robust": prior_year,
        # Coverage accounting: what the comparison actually rests on.
        "n_tracts_primary_full": n_primary_full,
        "n_tracts_common_support": n_common,
        "share_primary_covered": share_covered,
        "coverage_complete": coverage_complete,
        "n_tracts_direct_prior_match": n_direct,
        "n_tracts_recovered_exact_partition": n_recovered,
        "n_tracts_prior_income_unavailable": n_unavailable,
        "n_tracts_refused_by_vintage_gate": n_refused_by_gate,
        "vintage_recovery_method": (
            "07_acs_nfip_match.rescue_vintage_tracts on the previous ACS vintage: "
            "exact-partition topology only, all successors required, grouped-data "
            "median from the summed B19001 counts; no allocation and no averaging "
            "of successor medians"),
        # Read by _summary_rows_rob1b; they describe the common-support subset.
        "n_tracts_robust": n_common,
        "n_tracts_primary": n_primary_full,
        "n_policies_robust": int(joined["n_policies"].sum()),
        "n_policies_primary": int(full["n_policies"].sum()),
        "tract_match_rate": share_covered,
        "cbo_analog_primary": est_common_current,
        "cbo_analog_robust": est_prior_real,
        "cbo_analog_robust_undeflated": est_prior_nominal,
        "reference_estimate_scope": (
            "current ACS vintage on the same common-support subset"
            if not coverage_complete else
            "current ACS vintage on the full primary sample"),
        "deflator_applied": cpi_u[PRIMARY_YEAR] / cpi_u[prior_year],
        "cpi_u_primary_year": cpi_u[PRIMARY_YEAR],
        "cpi_u_prior_year": cpi_u[prior_year],
        "cpi_u_source": core_io.CPI_U_REFERENCE_PATH.replace(os.sep, "/"),
        "cpi_u_series_id": core_io.CPI_U_SERIES_ID,
        "deflation_effect_pp": 100.0 * (est_prior_real - est_prior_nominal),
        "absolute_difference": abs_d,
        "relative_difference_percent": rel_d,
        "within_tolerance": within,
        "estimand": (
            "tract-level CBO analog: equally-weighted median across the "
            f"common-support tracts of {GL.label('premium', False)} / "
            f"{GL.label('income', False)}, "
            "computed on the same rows under both ACS vintages"),
        "dollar_year_note": (
            f"ACS 5-year estimates are published in their final survey year's "
            f"dollars, so the {prior_year} vintage is in {prior_year} dollars. It is "
            f"restated in {PRIMARY_YEAR} dollars with CPI-U before any ratio is "
            f"formed; cbo_analog_robust_undeflated shows what the answer would have "
            f"been without that correction."),
        "limitation": (
            "a change of ACS vintage moves both the dollar year and the survey "
            "window. The dollar year is corrected with CPI-U; the survey window is "
            "a real difference in the population surveyed and is not corrected for, "
            "because it cannot be"
            + ("" if coverage_complete else
               f". The comparison also rests on {n_common:,} of {n_primary_full:,} "
               f"primary tracts: the remainder have no usable previous-vintage "
               f"denominator even after exact-partition reconstruction, and missing "
               f"previous-vintage ACS data are not a denominator-vintage effect")),
    }])


def run_rob1b_income_vintage_tract_level(
    proc_dir: str,
    raw_dir: str,
    df_fiar_by_year: dict[int, pd.DataFrame],
    warnings: list[str],
    cpi_u: dict[int, float],
) -> pd.DataFrame:
    """Run ROB1b: the previous ACS 5-year vintage as tract denominator.

    ROB1b changes the ACS 5-year vintage of the income denominator at
    tract level for the primary year, and holds constant the tract set,
    the premium definition, the policy floor, the FIAR formulas and the
    aggregation. It asks ROB1's vintage question in the form the primary
    estimand takes.

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.
    raw_dir : str
        The run's data/raw directory.
    df_fiar_by_year : dict
        Year mapped to the primary FIAR tract frame.
    warnings : list of str
        Extended in place.
    cpi_u : dict
        Year mapped to the CPI-U annual average.

    Returns
    -------
    pandas.DataFrame
        The ROB1b row, or an empty frame when the check is skipped (no
        previous-vintage ACS file, no CPI-U value, or no match).

    Notes
    -----
    Some primary tracts carry a retired 2010 GEOID that 07 rebuilt from
    their 2020 successors, while the previous vintage uses the current
    geography; a merge on fips11 would drop them silently. Their
    denominator is rebuilt with 07's own exact-partition function on the
    previous vintage, with no new estimator and no reallocation of
    policies. Both estimates are computed on the same common-support
    subset, so the difference isolates the vintage; "same primary tracts"
    is claimed only at full coverage. ACS 5-year incomes are in the dollars
    of the final survey year, so the earlier income is restated with CPI-U
    before any ratio is formed, and the nominal result is reported too.
    The change of survey window is not corrected, because it cannot be.
    """
    prior_year = PRIMARY_YEAR - 1
    acs_path = os.path.join(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=prior_year))
    if not os.path.exists(acs_path):
        warnings.append(
            f"ROB1b SKIPPED: {ACS_ANALYSIS_FILENAME_TMPL.format(year=prior_year)} is "
            f"absent, so the previous ACS 5-year vintage's tract income is not held "
            f"in this repository. The tract-level income-vintage check cannot run and "
            f"no substitute was fabricated.")
        return pd.DataFrame()
    if prior_year not in cpi_u or PRIMARY_YEAR not in cpi_u:
        warnings.append(
            f"ROB1b SKIPPED: no CPI-U value for {prior_year} or {PRIMARY_YEAR}, so the "
            f"earlier vintage's income cannot be restated in {PRIMARY_YEAR} dollars.")
        return pd.DataFrame()

    prior = _rob1b_prior_vintage_frame(acs_path)

    full = df_fiar_by_year[PRIMARY_YEAR]
    n_primary_full = int(len(full))

    # Direct matches: the tract's own key exists in the previous vintage.
    direct = full.merge(
        prior[["fips11", "median_hh_income"]].rename(
            columns={"median_hh_income": "income_prior_vintage"}),
        on="fips11", how="inner")
    n_direct = int(len(direct))

    recovered, n_refused_by_gate = _rob1b_recover_legacy_keys(full, prior, raw_dir, warnings)
    n_recovered = int(len(recovered))

    joined = (pd.concat([direct, recovered], ignore_index=True)
              if n_recovered else direct)
    if joined.empty:
        warnings.append("ROB1b SKIPPED: no tract matched the previous ACS vintage.")
        return pd.DataFrame()

    n_common, n_unavailable, share_covered, coverage_complete = _rob1b_coverage(
        joined, n_primary_full, n_direct, n_recovered, warnings)
    est_common_current, est_prior_real, est_prior_nominal, abs_d, rel_d, within = (
        _rob1b_estimates(joined, cpi_u, prior_year))
    return _rob1b_row(
        full, joined, cpi_u, prior_year, n_primary_full, n_common, n_unavailable,
        share_covered, coverage_complete, n_direct, n_recovered, n_refused_by_gate,
        est_common_current, est_prior_real, est_prior_nominal, abs_d, rel_d, within)


#: Every function ROB1b is made of, the entry point included.
#: tests/test_09b_upstream_alignment.py reads the source of all of them.
_ROB1B_PARTS: tuple = (
    _rob1b_prior_vintage_frame, _rob1b_recover_legacy_keys, _rob1b_coverage,
    _rob1b_estimates, _rob1b_row, run_rob1b_income_vintage_tract_level,
)


# =============================================================
# 6  ROB2 — NO-CONTENTS-COVERAGE SUBSAMPLE (r02)
# =============================================================
# run_rob2_no_contents documents the design of every _rob2_* part; it calls
# each once per year.

def _rob2_no_contents_subsample(
    con: duckdb.DuckDBPyConnection, nfip_path: str, raw_dir: str, year: int,
) -> pd.DataFrame:
    """Aggregate one year's no-contents policies to tracts above the floor.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    nfip_path : str
        Path of the NFIP analysis extract.
    raw_dir : str
        Directory of the geography files.
    year : int
        Analysis year.

    Returns
    -------
    pandas.DataFrame
        One row per tract with at least MIN_POLICIES_PER_TRACT
        no-contents policies, keys Connecticut-harmonised.

    Raises
    ------
    ValueError
        If the Connecticut rename produces a duplicate tract key.
    """
    # 07's aggregate_year with building_only=True: the primary Steps A+B
    # with the one added contents condition.
    with contextlib.redirect_stdout(io.StringIO()):
        df_sub = _MATCH.aggregate_year(con, nfip_path, year, building_only=True)
    df_sub["fips11"] = df_sub["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    df_sub = df_sub[df_sub["n_policies"] >= MIN_POLICIES_PER_TRACT].copy()

    # Connecticut, in the position 07 puts it: after the floor and before
    # any join. The rename is injective, so no tract merges into another and
    # the floor's verdict cannot change.
    df_sub["fips11"], _ct_report = core_geo.harmonize_ct_tracts(
        df_sub["fips11"],
        os.path.join(raw_dir, CROSSWALK_FILENAME),
        os.path.join(raw_dir, CT_RELATIONSHIP_FILENAME))
    dup = int(df_sub["fips11"].duplicated().sum())
    if dup:
        raise ValueError(
            f"ROB2 {year}: the Connecticut rename produced {dup} duplicate tract "
            "key(s); the mapping is meant to be injective and a duplicate would "
            "silently multiply rows through the merge below.")
    return df_sub


def _rob2_reference_set(
    df_sub: pd.DataFrame, full: pd.DataFrame,
) -> tuple[list[str], pd.DataFrame, pd.DataFrame]:
    """Build the reference tract set T and both frames restricted to it.

    Parameters
    ----------
    df_sub : pandas.DataFrame
        No-contents tracts, as from `_rob2_no_contents_subsample`.
    full : pandas.DataFrame
        Primary FIAR tract frame of the year.

    Returns
    -------
    T : list of str
        Sorted tract keys in both frames.
    sub_T : pandas.DataFrame
        No-contents tracts with FIAR ratios, restricted to T in T's order.
    full_T : pandas.DataFrame
        Primary tracts restricted to T in T's order.
    """
    # The denominator comes from the primary frame, not a second ACS join.
    # The income is identical for a directly matched tract, and this route
    # also carries the exact-partition income of a retired 2010 GEOID,
    # which an ACS join on the modern geography cannot see.
    df_sub = df_sub.merge(full[["fips11", "median_hh_income"]],
                          on="fips11", how="inner")
    df_sub = core.compute_fiar_ratios(df_sub)

    # T, the fixed reference tract set. ROB2a and ROB2b are both computed on
    # T, so their difference cannot be a difference of tract set.
    T = sorted(set(df_sub["fips11"]) & set(full["fips11"]))
    sub_T  = df_sub[df_sub["fips11"].isin(T)].set_index("fips11").loc[T].reset_index()
    full_T = full[full["fips11"].isin(T)].set_index("fips11").loc[T].reset_index()
    return T, sub_T, full_T


def _rob2_intervals(
    T: list[str], full: pd.DataFrame, v_a: np.ndarray, v_b: np.ndarray, v_p: np.ndarray,
    year: int,
) -> tuple[int, tuple[float, float], np.ndarray, np.ndarray, tuple[float, float]]:
    """Bootstrap the within-T and the selection difference intervals.

    Parameters
    ----------
    T : list of str
        Reference tract set.
    full : pandas.DataFrame
        Primary FIAR tract frame of the year.
    v_a : numpy.ndarray
        CBO-analog values of the no-contents tracts on T.
    v_b : numpy.ndarray
        CBO-analog values of all policies on T.
    v_p : numpy.ndarray
        CBO-analog values of the full primary sample.
    year : int
        Analysis year, for the error message.

    Returns
    -------
    n_valid_T : int
        Finite within-T draws.
    ci_comp : tuple of float
        95% interval of ROB2a - ROB2b.
    boot_b : numpy.ndarray
        Replicate medians of v_b.
    boot_p : numpy.ndarray
        Replicate medians of v_p.
    ci_sel : tuple of float
        95% interval of ROB2b - primary.

    Raises
    ------
    ValueError
        If fewer than MIN_VALID_DRAW_SHARE of the within-T draws are
        finite.
    """
    # The within-T interval is paired: both sides share the tract set, so
    # one resample of T's counties serves both.
    counties_T = core.county_codes(pd.Series(T))

    def _within_T(idx: np.ndarray) -> tuple[float, float, float]:
        a = equal_weighted_median(v_a[idx])
        b = equal_weighted_median(v_b[idx])
        return (a, b, a - b)

    boot_T = core.county_block_bootstrap(counties_T, _within_T, N_BOOT, RANDOM_SEED)
    n_valid_T = core.valid_draws(boot_T)
    if n_valid_T < MIN_VALID_DRAW_SHARE * N_BOOT:
        raise ValueError(
            f"ROB2 {year}: only {n_valid_T:,}/{N_BOOT:,} within-T bootstrap draws "
            f"were finite (minimum {MIN_VALID_DRAW_SHARE:.0%}).")
    ci_comp = core.percentile_ci(boot_T[:, 2], 95.0)

    # The selection interval (T vs the full sample) is unpaired: the samples
    # are nested, so each side is resampled on its own county set.
    counties_full = core.county_codes(full["fips11"])
    boot_b = core.county_block_bootstrap(
        counties_T, lambda idx: equal_weighted_median(v_b[idx]), N_BOOT, RANDOM_SEED)
    boot_p = core.county_block_bootstrap(
        counties_full, lambda idx: equal_weighted_median(v_p[idx]), N_BOOT, RANDOM_SEED)
    ci_sel = core.percentile_ci(boot_b - boot_p, 95.0)
    return n_valid_T, ci_comp, boot_b, boot_p, ci_sel


def _rob2_shared_columns(year: int, T: list[str], full: pd.DataFrame) -> dict[str, object]:
    """Return the columns all four ROB2 rows of one year carry.

    Parameters
    ----------
    year : int
        Analysis year.
    T : list of str
        Reference tract set.
    full : pandas.DataFrame
        Primary FIAR tract frame of the year.

    Returns
    -------
    dict
        Column name mapped to value.
    """
    shared = {
        "year": year,
        "reference_tract_set": (
            "T = tracts clearing the minimum-policy floor in the no-contents "
            "subsample"),
        "n_tracts_reference_set": len(T),
        "n_tracts_primary": int(len(full)),
        "n_policies_primary": int(full["n_policies"].sum()),
        "fiar_mean_analog_definition": FIAR_MEAN_ANALOG_DEFINITION,
        # The mean-premium analog of the full primary sample; 09d reads the
        # pair (…_primary / …_robust).
        "fiar_mean_analog_primary": equal_weighted_median(
            full[core.FIAR_DEF_MEAN].to_numpy(dtype=float)),
        "premium_definition": (
            "total policyCost (unchanged; no building/contents split exists)"),
        "limitation": (
            "the premium field cannot be decomposed into building and contents "
            "components — the observed premium is total policyCost throughout — "
            "and households declining contents cover are not a random subset, so "
            "the composition difference is a difference between self-selected "
            "groups and never the price of contents cover"),
        "bootstrap_unit": BOOTSTRAP_UNIT,
        "bootstrap_draws": N_BOOT,
        "seed": RANDOM_SEED,
    }
    return shared


def _rob2_rows(
    rows: list[dict[str, object]], shared: dict[str, object], T: list[str],
    full: pd.DataFrame, sub_T: pd.DataFrame, full_T: pd.DataFrame,
    v_a: np.ndarray, v_b: np.ndarray, est_a: float, est_b: float, est_p: float,
    n_valid_T: int, ci_comp: tuple[float, float], boot_b: np.ndarray, boot_p: np.ndarray,
    ci_sel: tuple[float, float],
) -> None:
    """Append one year's four ROB2 rows: two levels and two differences.

    Parameters
    ----------
    rows : list of dict
        Row list, extended in place.
    shared : dict
        Columns from `_rob2_shared_columns`.
    T : list of str
        Reference tract set.
    full : pandas.DataFrame
        Primary FIAR tract frame of the year.
    sub_T, full_T : pandas.DataFrame
        No-contents and all-policy tracts on T.
    v_a, v_b : numpy.ndarray
        CBO-analog values of sub_T and full_T.
    est_a, est_b, est_p : float
        ROB2a, ROB2b and full-sample estimates.
    n_valid_T : int
        Finite within-T draws.
    ci_comp : tuple of float
        Interval of ROB2a - ROB2b.
    boot_b, boot_p : numpy.ndarray
        Replicate medians on T and of the full sample.
    ci_sel : tuple of float
        Interval of ROB2b - primary.
    """
    rows.append({**shared,
        "robustness_id": "ROB2a",
        "row_kind": "estimate",
        "assumption_changed": ("policies: no-contents only, on the fixed tract "
                               "set T"),
        "assumptions_held_constant": ("tract set (T), income definition, FIAR "
                                      "formulas, aggregation"),
        "estimate": est_a,
        "n_tracts": int(len(sub_T)),
        "n_policies": int(sub_T["n_policies"].sum()),
        "fiar_mean_analog": equal_weighted_median(
            sub_T[core.FIAR_DEF_MEAN].to_numpy(dtype=float)),
        "fiar_mean_analog_robust": equal_weighted_median(
            sub_T[core.FIAR_DEF_MEAN].to_numpy(dtype=float)),
        "policy_weighted_p50": core_stats.weighted_quantiles(
            v_a, sub_T["n_policies"].to_numpy(dtype=float), [50])[0],
        "valid_draws": n_valid_T,
    })
    rows.append({**shared,
        "robustness_id": "ROB2b",
        "row_kind": "estimate",
        "assumption_changed": "tract set: T instead of the full sample",
        "assumptions_held_constant": ("policies (all), income definition, FIAR "
                                      "formulas, aggregation"),
        "estimate": est_b,
        "n_tracts": int(len(full_T)),
        "n_policies": int(full_T["n_policies"].sum()),
        "fiar_mean_analog": equal_weighted_median(
            full_T[core.FIAR_DEF_MEAN].to_numpy(dtype=float)),
        "fiar_mean_analog_robust": equal_weighted_median(
            full_T[core.FIAR_DEF_MEAN].to_numpy(dtype=float)),
        "policy_weighted_p50": core_stats.weighted_quantiles(
            v_b, full_T["n_policies"].to_numpy(dtype=float), [50])[0],
        "valid_draws": core.valid_draws(boot_b),
    })
    rows.append({**shared,
        "robustness_id": "ROB2a-ROB2b",
        "row_kind": "difference",
        "assumption_changed": "POLICY COMPOSITION (within T)",
        "assumptions_held_constant": "the tract set, which is identical on both sides",
        "estimate": est_a - est_b,
        "difference_ci_low": ci_comp[0],
        "difference_ci_high": ci_comp[1],
        "difference_interval_kind": (
            "paired: both sides share the tract set, so one resample of T's "
            "counties serves both"),
        "n_tracts": len(T),
        "valid_draws": n_valid_T,
    })
    rows.append({**shared,
        "robustness_id": "ROB2b-primary",
        "row_kind": "difference",
        "assumption_changed": "TRACT SELECTION (T vs the full sample)",
        "assumptions_held_constant": "the policies, which are all policies on both sides",
        "estimate": est_b - est_p,
        "difference_ci_low": ci_sel[0],
        "difference_ci_high": ci_sel[1],
        "difference_interval_kind": (
            "unpaired: the two samples are nested, so each side is resampled on "
            "its own county set"),
        "n_tracts": int(len(full)),
        "valid_draws": min(core.valid_draws(boot_b), core.valid_draws(boot_p)),
    })


def run_rob2_no_contents(
    con: duckdb.DuckDBPyConnection,
    nfip_path: str,
    raw_dir: str,
    df_fiar_by_year: dict[int, pd.DataFrame],
) -> pd.DataFrame:
    """Run ROB2: the no-contents-coverage subsample, as a decomposition.

    ROB2 restricts the sample to policies without contents coverage
    (totalContentsInsuranceCoverage == 0). Flooring that subsample changes
    the retained tracts as well as the policies, so ROB2 fixes a reference
    tract set T, the tracts that clear the floor in the subsample and are
    in the primary sample, and reports four rows per year: ROB2a (T,
    no-contents policies), ROB2b (T, all policies), ROB2a - ROB2b (policy
    composition within T) and ROB2b - primary (tract selection).

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    nfip_path : str
        Path of the NFIP analysis extract.
    raw_dir : str
        The run's data/raw directory.
    df_fiar_by_year : dict
        Year mapped to the primary FIAR tract frame.

    Returns
    -------
    pandas.DataFrame
        The ROB2a, ROB2b and difference rows of every year.

    Notes
    -----
    ROB2 does not isolate a contents premium: the premium is total
    policyCost, since the extract has no building/contents split, and
    households declining contents cover self-select. The geography stays
    the primary one: the CT rename runs through core_geo in 07's position,
    and the denominator comes from the primary frame, so CT tracts and
    rebuilt retired-2010 tracts do not drop out of T for reasons unrelated
    to contents coverage, and no vintage rule is re-implemented here.
    """
    rows: list[dict[str, object]] = []
    for year in YEARS:
        df_sub = _rob2_no_contents_subsample(con, nfip_path, raw_dir, year)

        full = df_fiar_by_year[year]

        T, sub_T, full_T = _rob2_reference_set(df_sub, full)

        v_a = sub_T[core.FIAR_DEF_CBO].to_numpy(dtype=float)     # T, no-contents policies
        v_b = full_T[core.FIAR_DEF_CBO].to_numpy(dtype=float)    # T, all policies
        v_p = full[core.FIAR_DEF_CBO].to_numpy(dtype=float)      # full sample, all policies

        est_a = equal_weighted_median(v_a)
        est_b = equal_weighted_median(v_b)
        est_p = equal_weighted_median(v_p)

        n_valid_T, ci_comp, boot_b, boot_p, ci_sel = _rob2_intervals(
            T, full, v_a, v_b, v_p, year)
        shared = _rob2_shared_columns(year, T, full)
        _rob2_rows(rows, shared, T, full, sub_T, full_T, v_a, v_b, est_a, est_b, est_p,
                   n_valid_T, ci_comp, boot_b, boot_p, ci_sel)
    return pd.DataFrame(rows)



# =============================================================
# 7  ROB3 / ROB3b — FLOOR AND RESCUE RULES (r03)
# =============================================================
def _rebuild_sample(
    con: duckdb.DuckDBPyConnection,
    nfip_path: str,
    proc_dir: str,
    raw_dir: str,
    min_policies: int,
    cross_year_rescue: bool,
    vintage_rescue: bool,
) -> dict[int, pd.DataFrame]:
    """Rebuild the analysis sample with 07's own Step C and Step D.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    nfip_path : str
        Path of the NFIP analysis extract.
    proc_dir : str
        The run's data/processed directory.
    raw_dir : str
        The run's data/raw directory.
    min_policies : int
        Minimum-policy floor per tract.
    cross_year_rescue : bool
        Keep a tract that clears the floor in another year.
    vintage_rescue : bool
        Keep the tracts 07 rebuilt from their 2020 successors.

    Returns
    -------
    dict
        Year mapped to the rebuilt tract frame with FIAR ratios.

    Notes
    -----
    Every rule reaching the frame is the primary pipeline's own code, so
    with both rescues on only `min_policies` differs from the primary
    sample. Both geography files are always passed: the CT rename is
    canonical geography, not a rescue, and income_basis keeps the vintage
    gate right for a basis that may not be reconstructed
    (07.VINTAGE_RESCUE_BASES). vintage_rescue=False therefore drops the
    rows 07 marked income_vintage_rescued after the same Step D; match_acs
    only appends rebuilt rows, so this is the sample without the
    reconstruction.
    """
    with contextlib.redirect_stdout(io.StringIO()):
        raw_by_year = {}
        for year in YEARS:
            df_raw = _MATCH.aggregate_year(con, nfip_path, year)
            df_raw["fips11"] = df_raw["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
            raw_by_year[year] = df_raw

        passing = _MATCH.compute_per_year_passing_tracts(raw_by_year, min_policies)

        crosswalk_path = os.path.join(raw_dir, CROSSWALK_FILENAME)
        ct_relationship_path = os.path.join(raw_dir, CT_RELATIONSHIP_FILENAME)

        out: dict[int, pd.DataFrame] = {}
        for year in YEARS:
            df_tract = raw_by_year[year].copy()
            own = df_tract["fips11"].isin(passing[year])
            if cross_year_rescue:
                other = set().union(*(s for y, s in passing.items() if y != year))
                keep = own | df_tract["fips11"].isin(other)
            else:
                keep = own
            df_tract = df_tract.loc[keep].copy()

            attrition: list = []
            df_matched, _ = _MATCH.match_acs(
                df_tract,
                os.path.join(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=year)),
                os.path.join(raw_dir, acs_raw_income_filename(year)),
                year, attrition, crosswalk_path,
                ct_relationship_path=ct_relationship_path,
                income_basis=BASIS.basis,
                income_col=BASIS.acs_column,
                moe_col=BASIS.moe_column,
                rescue_from_brackets=BASIS.rescue_from_brackets,
            )
            if not vintage_rescue:
                df_matched = df_matched[~df_matched["income_vintage_rescued"]].copy()
            out[year] = core.compute_fiar_ratios(df_matched)
    return out


def _sample_summary(df: pd.DataFrame) -> dict[str, float]:
    """Compute the statistics every sample-based check reports.

    Parameters
    ----------
    df : pandas.DataFrame
        Tract frame with the FIAR ratios and n_policies.

    Returns
    -------
    dict
        Keys cbo_analog, fiar_mean_analog, policy_weighted_p50, p90_p50,
        p95_p50 (policy-weighted), n_tracts and n_policies.
    """
    values = df[core.FIAR_DEF_CBO].to_numpy(dtype=float)
    means  = df[core.FIAR_DEF_MEAN].to_numpy(dtype=float)
    w      = df["n_policies"].to_numpy(dtype=float)
    p90_p50, p95_p50 = concentration_ratios(values, w)
    return {
        "cbo_analog": equal_weighted_median(values),
        "fiar_mean_analog": equal_weighted_median(means),
        "policy_weighted_p50": core_stats.weighted_quantiles(values, w, [50])[0],
        "p90_p50": p90_p50,
        "p95_p50": p95_p50,
        "n_tracts": float(len(df)),
        "n_policies": float(w.sum()),
    }


def run_rob3_policy_floor(
    con: duckdb.DuckDBPyConnection,
    nfip_path: str,
    proc_dir: str,
    raw_dir: str,
    df_fiar_by_year: dict[int, pd.DataFrame],
) -> pd.DataFrame:
    """Run ROB3 (policy floor 10 -> 25) and ROB3b (rescue rules removed).

    ROB3 changes only the minimum-policy floor and holds the final 07
    geography and everything else constant; at the primary floor the
    rebuild reproduces the primary sample exactly, which licenses the
    one-factor reading. ROB3b removes cross-year retention and the vintage
    income reconstruction at the primary floor; the CT harmonisation and
    the ACS join stay on, as canonical geography. ROB3b changes two rules,
    so it is a separate row and never labelled ROB3.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    nfip_path : str
        Path of the NFIP analysis extract.
    proc_dir : str
        The run's data/processed directory.
    raw_dir : str
        The run's data/raw directory.
    df_fiar_by_year : dict
        Year mapped to the primary FIAR tract frame.

    Returns
    -------
    rows : pandas.DataFrame
        One row per variant and year.
    rebuilt_by_variant : dict
        Variant id mapped to its rebuilt samples by year, so that the band
        coverage is computed on the same frames.
    """
    variants = [
        ("ROB3", "minimum-policy floor 10 -> 25",
         dict(min_policies=ROB3_MIN_POLICIES, cross_year_rescue=True, vintage_rescue=True),
         "Stage-07 geography (Connecticut harmonisation, exact-partition vintage "
         "reconstruction), matching, ACS vintage, cross-year retention, "
         "FIAR definitions, aggregation"),
        ("ROB3b", "rescue rules removed (no cross-year retention, no vintage "
                   "income reconstruction)",
         dict(min_policies=MIN_POLICIES_PER_TRACT, cross_year_rescue=False, vintage_rescue=False),
         "minimum-policy floor (unchanged at 10), Connecticut harmonisation, "
         "matching, ACS vintage, FIAR definitions, aggregation"),
    ]

    rows: list[dict[str, object]] = []
    rebuilt_by_variant: dict[str, dict[int, pd.DataFrame]] = {}
    for rid, label, kwargs, held in variants:
        rebuilt = _rebuild_sample(con, nfip_path, proc_dir, raw_dir,
                                  **kwargs)  # type: ignore[arg-type]
        # build_band_robustness recomputes table 07's statistics on these
        # samples instead of rebuilding them.
        rebuilt_by_variant[rid] = rebuilt
        for year in YEARS:
            rob = _sample_summary(rebuilt[year])
            pri = _sample_summary(df_fiar_by_year[year])
            abs_d, rel_d, stable = compare_to_primary(pri["cbo_analog"], rob["cbo_analog"])
            rows.append({
                "robustness_id": rid,
                "year": year,
                "assumption_changed": label,
                "assumptions_held_constant": held,
                "min_policies_robust": kwargs["min_policies"],
                "min_policies_primary": MIN_POLICIES_PER_TRACT,
                "cross_year_rescue": kwargs["cross_year_rescue"],
                "vintage_rescue": kwargs["vintage_rescue"],
                "n_tracts_robust": int(rob["n_tracts"]),
                "n_policies_robust": int(rob["n_policies"]),
                "n_tracts_primary": int(pri["n_tracts"]),
                "n_policies_primary": int(pri["n_policies"]),
                # A floor of 10 or 25 means different things for a policy in
                # force and a policy term, so the row records the counting unit.
                "counting_unit": _MATCH.counting_unit_label(year),
                "in_force_mode": IN_FORCE_MODE,
                "snapshot_date": _MATCH.in_force_snapshot_date(year),
                "tract_retention": rob["n_tracts"] / pri["n_tracts"],
                "policy_retention": rob["n_policies"] / pri["n_policies"],
                "cbo_analog_robust": rob["cbo_analog"],
                "cbo_analog_primary": pri["cbo_analog"],
                "fiar_mean_analog_robust": rob["fiar_mean_analog"],
                "fiar_mean_analog_primary": pri["fiar_mean_analog"],
                "fiar_mean_analog_definition": FIAR_MEAN_ANALOG_DEFINITION,
                "policy_weighted_p50_robust": rob["policy_weighted_p50"],
                "policy_weighted_p50_primary": pri["policy_weighted_p50"],
                "p90_p50_robust": rob["p90_p50"],
                "p90_p50_primary": pri["p90_p50"],
                "p95_p50_robust": rob["p95_p50"],
                "p95_p50_primary": pri["p95_p50"],
                "absolute_difference": abs_d,
                "relative_difference_percent": rel_d,
                "within_tolerance": stable,
            })
    return pd.DataFrame(rows), rebuilt_by_variant


# =============================================================
# 8  ROB4 — VINTAGE-CROSSWALK AUDIT (r04)
# =============================================================
# run_rob4_vintage_crosswalk documents the design of every _rob4_* part.

def _txt(value: object) -> str:
    """Return a cell as text, with every kind of missing value as "".

    Parameters
    ----------
    value : object
        Cell value.

    Returns
    -------
    str
        The value as str, or "" for None and NA values.
    """
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value)


def _rob4_rule_sets() -> tuple[set[str], set[str], set[str]]:
    """Return the audit's rule sets from 07's and core_geo's constants.

    Returns
    -------
    allowed_reasons : set of str
        The reasons 07 allows for an unrescued tract.
    exact_topologies : set of str
        The exact-partition topologies of core_geo.
    allocation_topologies : set of str
        The merge and many_to_many topologies.
    """
    # 07's vocabulary, imported: a reason code made up here would audit
    # nothing.
    allowed_reasons = {
        _MATCH.UNRESCUED_MISSING_SUCCESSOR_ACS,
        _MATCH.UNRESCUED_DEGENERATE_BRACKETS,
        _MATCH.UNRESCUED_NO_RELATIONSHIP,
        _MATCH.UNRESCUED_BASIS_WITHHELD,
    }
    exact_topologies = set(core_geo.EXACT_PARTITION_TOPOLOGIES)
    allocation_topologies = {core_geo.TOPOLOGY_MERGE, core_geo.TOPOLOGY_MANY_TO_MANY}
    return allowed_reasons, exact_topologies, allocation_topologies


def _rob4_tract_violations(
    category: str, recorded_topology: str, true_topology: str, max_preds: float,
    method: str, reason: str, in_sample: bool, allowed_reasons: set[str],
    exact_topologies: set[str], allocation_topologies: set[str],
) -> list[str]:
    """List the audit rules one vintage candidate contradicts.

    Parameters
    ----------
    category : str
        07's vintage outcome for the tract.
    recorded_topology : str
        Topology 07 recorded; "" if none.
    true_topology : str
        Topology from the relationship file.
    max_preds : float
        Largest number of 2010 predecessors of any 2020 successor.
    method : str
        Income rescue method from the FIAR frame; "" if none.
    reason : str
        07's unrescued reason; "" if none.
    in_sample : bool
        Whether the tract is in the retained analysis sample.
    allowed_reasons, exact_topologies, allocation_topologies : set of str
        The rule sets from `_rob4_rule_sets`.

    Returns
    -------
    list of str
        Violation codes; empty when the tract contradicts no rule.
    """
    v: list[str] = []
    if recorded_topology and recorded_topology != true_topology:
        v.append("topology_disagrees_with_relationship_file")

    if category == _MATCH.VINTAGE_RESCUED:
        if true_topology not in exact_topologies:
            v.append("rescued_topology_not_exact_partition")
        if max_preds > 1:
            v.append("rescued_shared_successor")
        if method and method != _MATCH.INCOME_RESCUE_METHOD_EXACT:
            v.append("rescued_without_exact_method")
        if not in_sample:
            v.append("rescued_absent_from_analysis_sample")
    elif category == _MATCH.VINTAGE_REQUIRES_ALLOCATION:
        if true_topology not in allocation_topologies:
            v.append("allocation_topology_does_not_require_allocation")
        if reason:
            v.append("allocation_carries_data_gap_reason")
        if in_sample:
            v.append("excluded_tract_present_in_analysis_sample")
    elif category == _MATCH.VINTAGE_UNRESCUED:
        if reason not in allowed_reasons:
            v.append("unrescued_without_allowed_reason")
        if in_sample:
            v.append("excluded_tract_present_in_analysis_sample")
    else:
        # The transient label 07 assigns before an outcome is decided.
        # Reaching the CSV means no vintage routing ran for this basis.
        v.append("unresolved_vintage_label")
    return v


def _rob4_audit_tract(
    r: pd.Series, year: int, topo: pd.DataFrame, method_of: dict[str, str],
    retained_fips: set[str], n_by_outcome: dict[str, int], year_violations: list[str],
    tract_rows: list[dict[str, object]], allowed_reasons: set[str],
    exact_topologies: set[str], allocation_topologies: set[str],
) -> None:
    """Count, judge and record one vintage candidate.

    Parameters
    ----------
    r : pandas.Series
        Row of 07's unmatched-tract log.
    year : int
        Analysis year.
    topo : pandas.DataFrame
        Relationship-file topology, indexed by the 2010 tract code.
    method_of : dict
        Tract code mapped to its income rescue method.
    retained_fips : set of str
        Tracts of the retained analysis sample.
    n_by_outcome : dict
        Outcome counts, updated in place.
    year_violations : list of str
        The year's violation codes, extended in place.
    tract_rows : list of dict
        Per-tract audit rows, extended in place.
    allowed_reasons, exact_topologies, allocation_topologies : set of str
        The rule sets from `_rob4_rule_sets`.
    """
    code = str(r["fips11"])
    category = str(r["category"])
    n_by_outcome[category] = n_by_outcome.get(category, 0) + 1

    recorded_topology = _txt(r.get("vintage_topology"))
    true_topology = (str(topo.loc[code, "vintage_topology"])
                     if code in topo.index else core_geo.TOPOLOGY_UNMAPPED)
    max_preds = (float(topo.loc[code, "max_predecessors_per_successor"])
                 if code in topo.index else 0.0)
    n_succ = float(topo.loc[code, "n_successors"]) if code in topo.index else 0.0
    reason = _txt(r.get("vintage_unrescued_reason"))
    method = _txt(method_of.get(code, ""))
    in_sample = code in retained_fips

    v = _rob4_tract_violations(
        category, recorded_topology, true_topology, max_preds, method, reason, in_sample,
        allowed_reasons, exact_topologies, allocation_topologies)

    year_violations.extend(v)
    tract_rows.append({
        "robustness_id": "ROB4",
        "fips11": code,
        "year": year,
        "propertyState": r.get("propertyState", ""),
        "n_policies": int(r["n_policies"]),
        "category": category,
        "vintage_topology_recorded": recorded_topology,
        "vintage_topology_relationship_file": true_topology,
        "n_successors": int(n_succ),
        "max_predecessors_per_successor": int(max_preds),
        "vintage_unrescued_reason": reason,
        "income_rescue_method": method,
        "in_retained_sample": in_sample,
        "audit_ok": not v,
        "violations": ";".join(v),
    })


def _rob4_year_summary(
    year: int, vintage: pd.DataFrame, tract_rows: list[dict[str, object]],
    n_by_outcome: dict[str, int], year_violations: list[str],
    summary_rows: list[dict[str, object]], warnings: list[str],
) -> None:
    """Append one year's accounting identity and verdict to the summary.

    Parameters
    ----------
    year : int
        Analysis year.
    vintage : pandas.DataFrame
        The year's vintage candidates.
    tract_rows : list of dict
        Per-tract audit rows of all years so far.
    n_by_outcome : dict
        The year's outcome counts.
    year_violations : list of str
        The year's violation codes.
    summary_rows : list of dict
        Summary rows, extended in place.
    warnings : list of str
        Extended in place when the outcomes do not partition the
        candidates or a tract violates a rule.
    """
    rows_year = [t for t in tract_rows if t["year"] == year]
    n_candidates = len(vintage)
    n_rescued = n_by_outcome.get(_MATCH.VINTAGE_RESCUED, 0)
    n_alloc = n_by_outcome.get(_MATCH.VINTAGE_REQUIRES_ALLOCATION, 0)
    n_unresc = n_by_outcome.get(_MATCH.VINTAGE_UNRESCUED, 0)
    n_bare = n_by_outcome.get("vintage", 0)
    n_bad = sum(1 for t in rows_year if not t["audit_ok"])
    # Exhaustive and mutually exclusive: the outcomes must sum to the
    # candidate set, and no GEOID may appear twice within one year.
    balanced = (n_rescued + n_alloc + n_unresc + n_bare == n_candidates
                and len({t["fips11"] for t in rows_year}) == n_candidates)

    summary_rows.append({
        "robustness_id": "ROB4",
        "year": year,
        "n_vintage_candidates": n_candidates,
        "n_rescued": n_rescued,
        "n_requires_allocation": n_alloc,
        "n_unrescued": n_unresc,
        "n_unresolved_vintage_label": n_bare,
        "accounting_balanced": balanced,
        "n_tracts_with_violations": n_bad,
        "n_policies_in_violation": int(sum(t["n_policies"] for t in rows_year
                                           if not t["audit_ok"])),
        "share_consistent": ((n_candidates - n_bad) / n_candidates
                             if n_candidates else float("nan")),
        "audit_pass": bool(balanced and n_bad == 0),
        "violation_kinds": ";".join(sorted(set(year_violations))),
        "n_rescued_in_analysis_sample": int(sum(
            1 for t in rows_year
            if t["category"] == _MATCH.VINTAGE_RESCUED and t["in_retained_sample"])),
        "assumption_checked": (
            "07_acs_nfip_match.py's vintage classification, against the Census "
            "2020<->2010 relationship topology (core_geo) and 07's "
            "exact-partition reconstruction contract"),
        "effect_on_sq1_results": (
            "none: every vintage candidate is classified consistently with the "
            "relationship file and the approved reconstruction rules"
            if balanced and n_bad == 0 else
            f"AUDIT FAILED: {n_bad} tract(s) contradict the classification rules"
            + ("" if balanced else "; the per-outcome counts do not sum to the "
                                   "candidate set")),
    })

    if not balanced:
        warnings.append(
            f"ROB4 {year}: the vintage outcomes do not partition the candidate set "
            f"({n_rescued} + {n_alloc} + {n_unresc} + {n_bare} against "
            f"{n_candidates} candidates). A vintage tract is unaccounted for.")
    if n_bad:
        warnings.append(
            f"ROB4 {year}: {n_bad} of {n_candidates} vintage tract(s) contradict the "
            f"classification rules ({';'.join(sorted(set(year_violations)))}). See "
            f"{OUT_R04_TRACT} for the per-tract verdicts. This is an AUDIT FAILURE, "
            "not a sensitivity: the classification is corrected upstream in 07.")


def run_rob4_vintage_crosswalk(
    proc_dir: str,
    raw_dir: str,
    df_fiar_by_year: dict[int, pd.DataFrame],
) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    """Run ROB4: audit 07's vintage classification.

    ROB4 is a data-integrity audit, not a second reconstruction: it
    computes no income and no FIAR estimate. It checks that 07 routed every
    retired-2010 candidate into an outcome that the Census relationship
    topology (core_geo) and 07's reconstruction rules support.

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.
    raw_dir : str
        The run's data/raw directory.
    df_fiar_by_year : dict
        Year mapped to the primary FIAR tract frame.

    Returns
    -------
    summary : pandas.DataFrame
        One row per year.
    tracts : pandas.DataFrame
        One row per vintage candidate.
    warnings : list of str
        Skip and audit-failure warnings.

    Notes
    -----
    A rescued tract must have an exact-partition topology, no shared
    successor, the exact-partition rescue method where the frame records
    it, and be in the sample. An allocation-required tract must have merge
    or many_to_many topology and no data-gap reason, since its exclusion
    is a decision, not missing data. An unrescued tract must carry one of
    07's allowed reasons and be out of the sample. Per year the outcomes
    must partition the candidate set exactly. A contradiction is an audit
    failure (a warning and audit_pass=False), to be fixed in 07.
    """
    warnings: list[str] = []
    unmatched_path = os.path.join(proc_dir, unmatched_tracts_filename())
    crosswalk_path = os.path.join(raw_dir, CROSSWALK_FILENAME)
    ct_path = os.path.join(raw_dir, CT_RELATIONSHIP_FILENAME)

    if not os.path.exists(unmatched_path):
        warnings.append(f"ROB4 SKIPPED: {unmatched_tracts_filename()} absent (run 07 first).")
        return pd.DataFrame(), pd.DataFrame(), warnings
    for path, label in ((crosswalk_path, CROSSWALK_FILENAME),
                        (ct_path, CT_RELATIONSHIP_FILENAME)):
        if not os.path.exists(path):
            warnings.append(
                f"ROB4 SKIPPED: {label} absent from data/raw. It is a REQUIRED input "
                f"(the relationship file from {CROSSWALK_SOURCE_URL}, and the Census "
                "2022 Connecticut relationship file named by core_geo), so the vintage "
                "classification is UNVALIDATED this run.")
            return pd.DataFrame(), pd.DataFrame(), warnings

    df_unmatched = pd.read_csv(unmatched_path, dtype={"fips11": str})
    df_unmatched["fips11"] = df_unmatched["fips11"].str.zfill(11)

    # The topology comes from core_geo. The CT file is passed for the reason
    # 07 passes it: the successors of a retired CT tract are legacy-coded in
    # the relationship file, and only the rename matches them to the ACS.
    topo = core_geo.classify_vintage_topology(
        crosswalk_path, ct_path).set_index("legacy_fips11")

    allowed_reasons, exact_topologies, allocation_topologies = _rob4_rule_sets()

    tract_rows: list[dict[str, object]] = []
    summary_rows: list[dict[str, object]] = []

    for year in sorted(int(y) for y in df_unmatched["year"].unique()):
        vintage = df_unmatched[(df_unmatched["year"] == year)
                               & (df_unmatched["category"].isin(VINTAGE_CATEGORIES))]
        if vintage.empty:
            continue

        retained = df_fiar_by_year.get(year)
        retained_fips = set(retained["fips11"]) if retained is not None else set()
        # The rescue method 07 stamps per row proves that the grouped-data
        # reconstruction ran, rather than the income coming some other way.
        method_of: dict[str, str] = {}
        if retained is not None and "income_rescue_method" in retained.columns:
            method_of = dict(zip(retained["fips11"], retained["income_rescue_method"], strict=True))

        n_by_outcome: dict[str, int] = {}
        year_violations: list[str] = []

        for _, r in vintage.iterrows():
            _rob4_audit_tract(r, year, topo, method_of, retained_fips, n_by_outcome,
                              year_violations, tract_rows, allowed_reasons,
                              exact_topologies, allocation_topologies)

        _rob4_year_summary(year, vintage, tract_rows, n_by_outcome, year_violations,
                           summary_rows, warnings)

    return pd.DataFrame(summary_rows), pd.DataFrame(tract_rows), warnings


# =============================================================
# 9  ROB5 — UPPER-TAIL CONCENTRATION (r05)
# =============================================================
# run_rob5_concentration documents the design of every _rob5_* part. Each
# bootstrap call seeds its own generator with `seed`.

def _rob5_full_sample_levels(
    rows: list[dict[str, object]], df_fiar_by_year: dict[int, pd.DataFrame],
    n_boot: int, seed: int,
) -> None:
    """Append both ratios per year on the full cross-section.

    Parameters
    ----------
    rows : list of dict
        Row list, extended in place.
    df_fiar_by_year : dict
        Year mapped to the primary FIAR tract frame.
    n_boot : int
        Bootstrap draws.
    seed : int
        Bootstrap seed.

    Raises
    ------
    ValueError
        If fewer than MIN_VALID_DRAW_SHARE of the draws are finite.
    """
    for year in YEARS:
        df = df_fiar_by_year[year]
        values = df[core.FIAR_DEF_CBO].to_numpy(dtype=float)
        w = df["n_policies"].to_numpy(dtype=float)
        counties = core.county_codes(df["fips11"])
        point90, point95 = concentration_ratios(values, w)

        boot = core.county_block_bootstrap(
            counties, lambda idx, values=values, w=w: concentration_ratios(
                values[idx], w[idx]), n_boot, seed)
        n_valid = core.valid_draws(boot)
        if n_valid < MIN_VALID_DRAW_SHARE * n_boot:
            raise ValueError(f"ROB5 {year}: only {n_valid}/{n_boot} finite bootstrap draws")

        for ratio, point, col in (("P90/P50", point90, 0), ("P95/P50", point95, 1)):
            lo, hi = core.percentile_ci(boot[:, col], 95.0)
            rows.append({
                "robustness_id": "ROB5", "kind": "level", "ratio": ratio,
                "year": year, "year_pair": "",
                "sample": "full cross-section",
                "estimate": point, "ci_low": lo, "ci_high": hi,
                "p_value_raw": float("nan"), "p_value_holm": float("nan"),
                "n_tracts": int(len(df)), "n_policies": int(w.sum()),
                "bootstrap_unit": BOOTSTRAP_UNIT, "bootstrap_draws": n_boot,
                "valid_draws": n_valid, "seed": seed,
                "inference_note": (f"descriptive level with a "
                                   f"{GL.ci('county_block_bootstrap', n_draws=n_boot)}; "
                                   f"no test"),
            })


def _rob5_balanced_panel_levels(
    rows: list[dict[str, object]], df_fiar_by_year: dict[int, pd.DataFrame],
    df0: pd.DataFrame, df1: pd.DataFrame, n_boot: int, seed: int,
) -> list[str]:
    """Append both ratios per year on the balanced panel.

    Compared with the full-cross-section level, the composition-fixed
    level shows whether the concentration depends on sample composition.

    Parameters
    ----------
    rows : list of dict
        Row list, extended in place.
    df_fiar_by_year : dict
        Year mapped to the primary FIAR tract frame.
    df0, df1 : pandas.DataFrame
        Frames of the first and the last year.
    n_boot : int
        Bootstrap draws.
    seed : int
        Bootstrap seed.

    Returns
    -------
    list of str
        Sorted tract keys present in both years (the panel).
    """
    panel_fips_lvl = sorted(set(df0["fips11"]) & set(df1["fips11"]))
    for year in YEARS:
        dfy = df_fiar_by_year[year]
        sub = dfy[dfy["fips11"].isin(panel_fips_lvl)]
        values = sub[core.FIAR_DEF_CBO].to_numpy(dtype=float)
        w = sub["n_policies"].to_numpy(dtype=float)
        counties = core.county_codes(sub["fips11"])
        pt90, pt95 = concentration_ratios(values, w)
        boot = core.county_block_bootstrap(
            counties, lambda idx, values=values, w=w: concentration_ratios(
                values[idx], w[idx]), n_boot, seed)
        for ratio, point, col in (("P90/P50", pt90, 0), ("P95/P50", pt95, 1)):
            lo, hi = core.percentile_ci(boot[:, col], 95.0)
            rows.append({
                "robustness_id": "ROB5", "kind": "level_balanced_panel", "ratio": ratio,
                "year": year, "year_pair": "",
                "sample": "balanced panel (tracts present in both years)",
                "estimate": point, "ci_low": lo, "ci_high": hi,
                "p_value_raw": float("nan"), "p_value_holm": float("nan"),
                "n_tracts": int(len(sub)), "n_policies": int(w.sum()),
                "bootstrap_unit": BOOTSTRAP_UNIT, "bootstrap_draws": n_boot,
                "valid_draws": core.valid_draws(boot), "seed": seed,
                "inference_note": ("composition-fixed level; compare against the "
                                   "full-cross-section level for the same year"),
            })
    return panel_fips_lvl


def _rob5_paired_change(
    rows: list[dict[str, object]], df0: pd.DataFrame, df1: pd.DataFrame,
    panel_fips_lvl: list[str], y0: int, y1: int, n_boot: int, seed: int,
) -> None:
    """Append the tested paired change of both ratios on the balanced panel.

    Parameters
    ----------
    rows : list of dict
        Row list, extended in place.
    df0, df1 : pandas.DataFrame
        Frames of the first and the last year.
    panel_fips_lvl : list of str
        Panel tract keys, as from `_rob5_balanced_panel_levels`.
    y0, y1 : int
        First and last year.
    n_boot : int
        Bootstrap draws.
    seed : int
        Bootstrap seed.
    """
    panel_fips = panel_fips_lvl
    p0 = df0.set_index("fips11").loc[panel_fips]
    p1 = df1.set_index("fips11").loc[panel_fips]
    v0, w0 = p0[core.FIAR_DEF_CBO].to_numpy(dtype=float), p0["n_policies"].to_numpy(dtype=float)
    v1, w1 = p1[core.FIAR_DEF_CBO].to_numpy(dtype=float), p1["n_policies"].to_numpy(dtype=float)
    counties_panel = core.county_codes(pd.Series(panel_fips))

    def _paired_delta(idx: np.ndarray) -> tuple[float, float]:
        a90, a95 = concentration_ratios(v0[idx], w0[idx])
        b90, b95 = concentration_ratios(v1[idx], w1[idx])
        return (b90 - a90, b95 - a95)

    point_delta = _paired_delta(np.arange(len(panel_fips)))
    boot_delta = core.county_block_bootstrap(counties_panel, _paired_delta, n_boot, seed)
    n_valid = core.valid_draws(boot_delta)

    raw_p: list[float] = []
    for col in (0, 1):
        draws = boot_delta[:, col]
        draws = draws[np.isfinite(draws)]
        # Recentring the replicates on H0 (delta = 0) makes the two-sided tail
        # proportion a valid p-value; the plus-one correction keeps p above 0.
        centred = draws - point_delta[col]
        extreme = int((np.abs(centred) >= abs(point_delta[col])).sum())
        raw_p.append((extreme + 1) / (len(draws) + 1))
    holm_p = holm_adjust(raw_p)

    for col, ratio in ((0, "P90/P50"), (1, "P95/P50")):
        lo, hi = core.percentile_ci(boot_delta[:, col], 95.0)
        rows.append({
            "robustness_id": "ROB5", "kind": "paired_change", "ratio": ratio,
            "year": float("nan"), "year_pair": GL.period(y0, y1),
            "sample": "balanced panel (tracts present in both years)",
            "estimate": point_delta[col], "ci_low": lo, "ci_high": hi,
            "p_value_raw": raw_p[col], "p_value_holm": holm_p[col],
            "n_tracts": len(panel_fips),
            "n_policies": int(w1.sum()),
            "bootstrap_unit": BOOTSTRAP_UNIT, "bootstrap_draws": n_boot,
            "valid_draws": n_valid, "seed": seed,
            "inference_note": ("paired county-block bootstrap on a fixed tract set; "
                               "null-centred p-value with plus-one correction, "
                               "Holm-adjusted across the two ratios"),
        })


def _rob5_unpaired_change(
    rows: list[dict[str, object]], df0: pd.DataFrame, df1: pd.DataFrame,
    y0: int, y1: int, seed: int,
) -> None:
    """Append the descriptive full-cross-section year difference.

    Parameters
    ----------
    rows : list of dict
        Row list, extended in place.
    df0, df1 : pandas.DataFrame
        Frames of the first and the last year.
    y0, y1 : int
        First and last year.
    seed : int
        Seed, recorded in the row only.
    """
    for ratio, col in (("P90/P50", 0), ("P95/P50", 1)):
        a = concentration_ratios(df0[core.FIAR_DEF_CBO].to_numpy(dtype=float),
                                 df0["n_policies"].to_numpy(dtype=float))[col]
        b = concentration_ratios(df1[core.FIAR_DEF_CBO].to_numpy(dtype=float),
                                 df1["n_policies"].to_numpy(dtype=float))[col]
        rows.append({
            "robustness_id": "ROB5", "kind": "unpaired_change", "ratio": ratio,
            "year": float("nan"), "year_pair": GL.period(y0, y1),
            "sample": "full cross-section (composition changes between years)",
            "estimate": b - a, "ci_low": float("nan"), "ci_high": float("nan"),
            "p_value_raw": float("nan"), "p_value_holm": float("nan"),
            "n_tracts": int(len(df1)), "n_policies": int(df1["n_policies"].sum()),
            "bootstrap_unit": "", "bootstrap_draws": 0, "valid_draws": 0, "seed": seed,
            "inference_note": ("DESCRIPTIVE ONLY: sample composition changes between "
                               "years, so this difference confounds tail growth with "
                               "tract entry and exit and is not tested"),
        })


def run_rob5_concentration(
    df_fiar_by_year: dict[int, pd.DataFrame],
    n_boot: int = N_BOOT,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """Run ROB5: the upper-tail concentration P90/P50 and P95/P50.

    ROB5 is not part of H1, which concerns the level of FIAR relative to
    the CBO benchmark. Each ratio is reported separately, policy-weighted,
    with its own county-block bootstrap 95% interval.

    Parameters
    ----------
    df_fiar_by_year : dict
        Year mapped to the primary FIAR tract frame.
    n_boot : int, default N_BOOT
        Bootstrap draws.
    seed : int, default RANDOM_SEED
        Bootstrap seed.

    Returns
    -------
    pandas.DataFrame
        One row per kind, year and ratio. Kinds: "level" (full
        cross-section, descriptive), "level_balanced_panel" (descriptive),
        "paired_change" and "unpaired_change"; only the level rows when
        there is one year.

    Notes
    -----
    Only the paired change on the balanced panel is tested, because only
    its composition is fixed; one county resample serves both years, so
    each tract's year-to-year correlation is kept. Its p-value comes from
    a null-centred bootstrap with a plus-one correction, Holm-adjusted
    across the two ratios. The unpaired full-cross-section change has no
    interval and no test, because it confounds tail growth with tract
    entry and exit.
    """
    rows: list[dict[str, object]] = []

    _rob5_full_sample_levels(rows, df_fiar_by_year, n_boot, seed)

    if len(YEARS) < 2:
        return pd.DataFrame(rows)

    y0, y1 = min(YEARS), max(YEARS)
    df0, df1 = df_fiar_by_year[y0], df_fiar_by_year[y1]

    panel_fips_lvl = _rob5_balanced_panel_levels(rows, df_fiar_by_year, df0, df1, n_boot, seed)
    _rob5_paired_change(rows, df0, df1, panel_fips_lvl, y0, y1, n_boot, seed)
    _rob5_unpaired_change(rows, df0, df1, y0, y1, seed)
    return pd.DataFrame(rows)


# =============================================================
# 10  ROB7 — INCOME PRECISION GRID (r08)
# =============================================================
# run_rob7_income_precision documents the design of every _rob7_* part.

def _rob7_shared_columns(est_primary: float, n_all: int) -> dict[str, object]:
    """Return the columns every ROB7 row carries.

    Parameters
    ----------
    est_primary : float
        CBO analog of the full primary sample.
    n_all : int
        Number of primary tracts.

    Returns
    -------
    dict
        Column name mapped to value.
    """
    shared = {
        "year": PRIMARY_YEAR,
        "robustness_id": "ROB7",
        "assumption_changed": ("sample: tracts whose income denominator has a "
                               "coefficient of variation above the threshold are "
                               "excluded"),
        "assumptions_held_constant": ("premium definition, income definition, policy "
                                      f"floor, {GL.label('FIAR', False)} formulas, "
                                      "aggregation"),
        "cv_definition": "CV = (MOE / 1.645) / estimate; ACS MOE published at 90%",
        "primary_estimate": est_primary,
        "n_tracts_primary": n_all,
        "threshold_status": (
            "REPORTED AS A GRID — NO row on this grid is the result. The estimate "
            "is reported as a function of the CV threshold over the pre-declared "
            "grid, because that is the complete answer to whether the estimate "
            "depends on the precision of the income denominator; naming one "
            "cut-off after seeing the grid would be a post-hoc selection."),
        "limitation": (
            "excluded tracts are not a random subset: a large CV reflects a small or "
            "heterogeneous tract population, which is itself associated with the "
            "burden being measured. A difference across the grid is therefore a "
            "difference between systematically different tracts, not a bias estimate"),
    }
    return shared


def _rob7_no_moe_row(
    rows: list[dict[str, object]], shared: dict[str, object], fiar: np.ndarray,
    has_cv: np.ndarray, est_primary: float, n_all: int,
) -> None:
    """Append the row that excludes the tracts with no published MOE.

    Parameters
    ----------
    rows : list of dict
        Row list, extended in place.
    shared : dict
        Columns from `_rob7_shared_columns`.
    fiar : numpy.ndarray
        CBO-analog values per tract.
    has_cv : numpy.ndarray
        Boolean mask of tracts with a finite, non-negative CV.
    est_primary : float
        CBO analog of the full primary sample.
    n_all : int
        Number of primary tracts.
    """
    n_no_cv = int((~has_cv).sum())
    est_with_cv = equal_weighted_median(fiar[has_cv])
    abs_d, rel_d, within = compare_to_primary(est_primary, est_with_cv)
    rows.append({**shared,
        "cv_threshold": pd.NA,
        "rule": "exclude tracts with NO published MOE (no threshold applied)",
        "n_tracts_excluded": n_no_cv,
        "share_tracts_excluded": n_no_cv / n_all if n_all else float("nan"),
        "n_tracts_retained": int(has_cv.sum()),
        "robustness_estimate": est_with_cv,
        "absolute_difference": abs_d,
        "relative_difference_percent": rel_d,
        "within_tolerance": within,
    })


def _rob7_grid_rows(
    rows: list[dict[str, object]], shared: dict[str, object], fiar: np.ndarray,
    cv: np.ndarray, has_cv: np.ndarray, est_primary: float, n_all: int,
) -> None:
    """Append one row per threshold of ROB7_CV_GRID.

    Parameters
    ----------
    rows : list of dict
        Row list, extended in place.
    shared : dict
        Columns from `_rob7_shared_columns`.
    fiar : numpy.ndarray
        CBO-analog values per tract.
    cv : numpy.ndarray
        Coefficient of variation of the income per tract.
    has_cv : numpy.ndarray
        Boolean mask of tracts with a finite, non-negative CV.
    est_primary : float
        CBO analog of the full primary sample.
    n_all : int
        Number of primary tracts.
    """
    for thr in ROB7_CV_GRID:
        keep = has_cv & (cv <= thr)
        est = equal_weighted_median(fiar[keep])
        abs_d, rel_d, within = compare_to_primary(est_primary, est)
        n_excl = n_all - int(keep.sum())
        rows.append({**shared,
            "cv_threshold": thr,
            "rule": f"exclude tracts with CV > {thr:.2f} (and those with no MOE)",
            "n_tracts_excluded": n_excl,
            "share_tracts_excluded": n_excl / n_all if n_all else float("nan"),
            "n_tracts_retained": int(keep.sum()),
            "robustness_estimate": est,
            "absolute_difference": abs_d,
            "relative_difference_percent": rel_d,
            "within_tolerance": within,
        })


def run_rob7_income_precision(
    df_fiar_by_year: dict[int, pd.DataFrame],
    warnings: list[str],
) -> pd.DataFrame:
    """Run ROB7: exclude tracts whose income has a CV above a threshold.

    ROB7 holds constant the premium definition, the income definition, the
    policy floor, the FIAR formulas and the aggregation. It is reported as
    a grid over ROB7_CV_GRID, and no threshold is the result
    (preregistration A4).

    Parameters
    ----------
    df_fiar_by_year : dict
        Year mapped to the primary FIAR tract frame; the primary year's
        frame is used.
    warnings : list of str
        Extended in place when the frame has no income_moe column.

    Returns
    -------
    pandas.DataFrame
        The no-MOE row and one row per grid threshold, or an empty frame
        when the check is skipped.

    Notes
    -----
    The question is whether the estimate depends on the precision of the
    income denominator; the grid answers it at every cut-off, while one
    threshold answers it at one point. A threshold chosen after seeing the
    grid would be a post-hoc selection, and the Census Bureau's CV > 0.30
    convention is on the grid but is not this project's pre-declared
    choice. ROB7 therefore has no stability verdict and is absent from r06,
    where a row would designate a threshold by placement. A flat grid means
    the choice does not matter. Tracts with no published MOE fit neither
    side of any threshold and get their own row.
    """
    rows: list[dict[str, object]] = []
    df = df_fiar_by_year[PRIMARY_YEAR]
    if "income_moe" not in df.columns:
        warnings.append(
            "ROB7 SKIPPED: fiar_tract carries no income_moe column, so the income "
            "denominator's precision is unknown. Re-run 07 and 09.")
        return pd.DataFrame()

    moe = df["income_moe"].to_numpy(dtype=float)
    inc = df["median_hh_income"].to_numpy(dtype=float)
    fiar = df[core.FIAR_DEF_CBO].to_numpy(dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        cv = (moe / ACS_MOE_Z_90) / inc
    has_cv = np.isfinite(cv) & (cv >= 0)

    est_primary = equal_weighted_median(fiar)
    n_all = int(len(df))

    shared = _rob7_shared_columns(est_primary, n_all)
    _rob7_no_moe_row(rows, shared, fiar, has_cv, est_primary, n_all)
    _rob7_grid_rows(rows, shared, fiar, cv, has_cv, est_primary, n_all)
    return pd.DataFrame(rows)


# =============================================================
# 11  BAND COVERAGE OF PRIMARY TABLE 07 (r07)
# =============================================================

def _band_summary(df: pd.DataFrame) -> dict[str, dict[str, float]]:
    """Compute the band comparison's three quantities per weighting.

    The same core functions as primary table 07 are used, so a robustness
    band and a primary band are the same construction.

    Parameters
    ----------
    df : pandas.DataFrame
        Tract frame with the FIAR ratios and n_policies.

    Returns
    -------
    dict
        Weighting (equal, policy) mapped to share_inside_reference_band
        (share of the distribution inside core.CBO_BENCHMARK_BAND) and
        central_band_low / central_band_high (the interval holding
        core.CENTRAL_MASS_SHARE of it).
    """
    values = df[core.FIAR_DEF_CBO].to_numpy(dtype=float)
    policy_w = df["n_policies"].to_numpy(dtype=float)
    out: dict[str, dict[str, float]] = {}
    for weighting in (core.WEIGHT_EQUAL, core.WEIGHT_POLICY):
        w = core.equal_weights(len(values)) if weighting == core.WEIGHT_EQUAL else policy_w
        lo, hi = core.central_interval(values, w, core.CENTRAL_MASS_SHARE)
        out[weighting] = {
            "share_inside_reference_band": core.weighted_share_within(
                values, w, *core.CBO_BENCHMARK_BAND),
            "central_band_low": lo,
            "central_band_high": hi,
        }
    return out


def build_band_robustness(
    rebuilt_by_variant: dict[str, dict[int, pd.DataFrame]],
    df_fiar_by_year: dict[int, pd.DataFrame],
) -> pd.DataFrame:
    """Recompute primary table 07's band statistics on the ROB3 samples.

    Parameters
    ----------
    rebuilt_by_variant : dict
        Variant id (ROB3, ROB3b) mapped to its rebuilt samples by year.
    df_fiar_by_year : dict
        Year mapped to the primary FIAR tract frame.

    Returns
    -------
    pandas.DataFrame
        One row per variant, weighting and statistic for the primary year.

    Notes
    -----
    The primary values are computed with `_band_summary` on the primary
    tract frame, not read from table 07. The rows are descriptive, like
    the primary band comparison: point estimates and differences, no
    interval and no test. The CBO range is a fixed published quantity.
    """
    rows: list[dict[str, object]] = []
    primary_band = _band_summary(df_fiar_by_year[PRIMARY_YEAR])

    # The labels describe the parent check and are not copies of the variant
    # labels in run_rob3_policy_floor, which stay the one definition.
    for rid, label in (("ROB3", "parent check: stricter minimum-policy floor"),
                       ("ROB3b", "parent check: no cross-year and no vintage rescue")):
        rebuilt = rebuilt_by_variant.get(rid)
        if rebuilt is None:
            continue
        robust_band = _band_summary(rebuilt[PRIMARY_YEAR])
        for weighting in (core.WEIGHT_EQUAL, core.WEIGHT_POLICY):
            for stat in ("share_inside_reference_band",
                         "central_band_low", "central_band_high"):
                p_val = primary_band[weighting][stat]
                r_val = robust_band[weighting][stat]
                abs_d, rel_d, within = compare_to_primary(p_val, r_val)
                rows.append({
                    "robustness_id": f"{rid}-band",
                    "parent_check": rid,
                    "year": PRIMARY_YEAR,
                    "assumption_changed": label,
                    "weighting": weighting,
                    "weighting_interpretation": core.WEIGHTING_INTERPRETATION[weighting],
                    "statistic": stat,
                    "primary_estimate": p_val,
                    "robustness_estimate": r_val,
                    "absolute_difference": abs_d,
                    "relative_difference_percent": rel_d,
                    "within_tolerance": within,
                    "reference_band_low": core.CBO_BENCHMARK_BAND[0],
                    "reference_band_high": core.CBO_BENCHMARK_BAND[1],
                    "reference_band_share": core.CBO_BENCHMARK_BAND_SHARE,
                    "reference_band_source": core.CBO_BENCHMARK_BAND_SOURCE,
                    "n_tracts_robust": int(len(rebuilt[PRIMARY_YEAR])),
                    "n_tracts_primary": int(len(df_fiar_by_year[PRIMARY_YEAR])),
                    "role": ("descriptive distributional comparison; does not enter "
                             "the H1 verdict, and this row adds no inferential claim"),
                    "inference_note": (
                        "point estimates only, no interval and no test: the band "
                        "comparison is descriptive in the primary analysis and the "
                        "CBO range is a fixed published quantity with no sampling "
                        "uncertainty attached"),
                })
    return pd.DataFrame(rows)


# =============================================================
# 12  ROB6 — THE ROBUSTNESS SUMMARY (r06)
# =============================================================
# build_summary documents what every r06 row declares about itself. Each
# _summary_rows_* helper takes `_row`, build_summary's row writer: a closure
# over that call's row list and CBO estimate, hence not a module function.

def _summary_rows_rob1(_row, r01: pd.DataFrame) -> None:
    """Append ROB1's r06 row.

    Parameters
    ----------
    _row : callable
        The row writer of build_summary.
    r01 : pandas.DataFrame
        The ROB1 table.
    """
    # The reference is ROB1's own ACS 5-year aggregate, not the primary
    # estimate. A national mean premium over a national median income is not
    # comparable to the CBO benchmark, so no benchmark reading applies.
    if not r01.empty:
        r = r01[r01["year"] == PRIMARY_YEAR].iloc[0]
        _row("ROB1", GL.label("rob_ROB1"),
             str(r["assumption_changed"]),
             f"sample, premium definition, policy floor, rescue rules, "
             f"{GL.label('FIAR', False)} formulas",
             PRIMARY_YEAR, f"aggregate national FIAR ({GL.label('premium_mean', False)} / "
                           f"{GL.label('income', False)})",
             float(r["aggregate_fiar_acs5"]), float(r["aggregate_fiar_acs1"]),
             int(r["n_tracts"]), int(r["n_tracts"]),
             int(r["n_policies"]), int(r["n_policies"]),
             bool(r["within_tolerance"]),
             "main descriptive conclusion stable" if r["within_tolerance"]
             else "result sensitive to this assumption",
             str(r["limitation"]),
             comparison_target=COMPARE_INTERNAL)


def _summary_rows_rob1b(_row, r01b: pd.DataFrame) -> None:
    """Append ROB1b's r06 row.

    Parameters
    ----------
    _row : callable
        The row writer of build_summary.
    r01b : pandas.DataFrame
        The ROB1b table.
    """
    if not r01b.empty:
        sub = r01b[r01b["year"] == PRIMARY_YEAR]
        if not sub.empty:
            r = sub.iloc[0]
            # The reference is the current vintage on the same rows. Without
            # full coverage the comparison is internal to the check: against
            # the published primary estimate it would measure composition.
            complete = bool(r.get("coverage_complete", False))
            _row("ROB1b", GL.label("rob_ROB1b"),
                 str(r["assumption_changed"]),
                 ("tract set, premium definition, policy floor, FIAR formulas, "
                  "aggregation" if complete else
                  "premium definition, policy floor, FIAR formulas, aggregation, and "
                  "the tract set itself (both estimates share one common-support subset)"),
                 PRIMARY_YEAR, "CBO analog (equally-weighted tract median)",
                 float(r["cbo_analog_primary"]), float(r["cbo_analog_robust"]),
                 int(r["n_tracts_primary"]), int(r["n_tracts_robust"]),
                 int(r["n_policies_primary"]), int(r["n_policies_robust"]),
                 bool(r["within_tolerance"]),
                 "CBO benchmark conclusion stable" if r["within_tolerance"]
                 else "result sensitive to this assumption",
                 str(r["limitation"]),
                 comparison_target=(COMPARE_PRIMARY if complete else COMPARE_INTERNAL),
                 benchmark_comparable=True)


def _summary_rows_rob2(_row, cbo: dict[str, float], r02: pd.DataFrame) -> None:
    """Append ROB2's r06 rows: two levels and two differences.

    The level rows are compared with the primary estimate; the difference
    rows are computed inside the check and carry their own intervals.

    Parameters
    ----------
    _row : callable
        The row writer of build_summary.
    cbo : dict
        Primary CBO estimate, as from `primary_estimate`.
    r02 : pandas.DataFrame
        The ROB2 table.
    """
    if not r02.empty:
        labels = {rid: GL.label(f"rob_{rid}") for rid in
                  ("ROB2a", "ROB2b", "ROB2a-ROB2b", "ROB2b-primary")}
        for _, r in r02[r02["year"] == PRIMARY_YEAR].iterrows():
            rid = str(r["robustness_id"])
            if str(r["row_kind"]) == "difference":
                interp = (f"{r['assumption_changed']}: "
                          f"{100 * float(r['estimate']):+.4f} pp "
                          f"({GL.ci('county_block_bootstrap',
                                    n_draws=int(r.get('bootstrap_draws', N_BOOT)))}: "
                          f"{100 * float(r['difference_ci_low']):+.4f} to "
                          f"{100 * float(r['difference_ci_high']):+.4f} pp; "
                          f"{r['difference_interval_kind']})")
                _row(rid, labels[rid], str(r["assumption_changed"]),
                     str(r["assumptions_held_constant"]),
                     PRIMARY_YEAR, f"difference in the CBO analog ({GL.PP})",
                     pd.NA, float(r["estimate"]),
                     int(r["n_tracts_primary"]), int(r["n_tracts"]),
                     int(r["n_policies_primary"]), pd.NA,
                     pd.NA, interp, str(r["limitation"]),
                     comparison_target=COMPARE_INTERNAL)
            else:
                p_est = cbo["estimate"]
                _, _, within = compare_to_primary(p_est, float(r["estimate"]))
                _row(rid, labels[rid], str(r["assumption_changed"]),
                     str(r["assumptions_held_constant"]),
                     PRIMARY_YEAR, "CBO analog (equally-weighted tract median)",
                     p_est, float(r["estimate"]),
                     int(r["n_tracts_primary"]), int(r["n_tracts"]),
                     int(r["n_policies_primary"]), int(r["n_policies"]),
                     within,
                     "CBO benchmark conclusion stable" if within
                     else "result sensitive to this assumption",
                     str(r["limitation"]),
                     benchmark_comparable=True)


def _summary_rows_rob3(_row, r03: pd.DataFrame) -> None:
    """Append the r06 rows of ROB3 and ROB3b.

    Parameters
    ----------
    _row : callable
        The row writer of build_summary.
    r03 : pandas.DataFrame
        The ROB3 table.
    """
    for rid, label in (("ROB3", GL.label("rob_ROB3")),
                       ("ROB3b", GL.label("rob_ROB3b"))):
        sub = r03[(r03["robustness_id"] == rid) & (r03["year"] == PRIMARY_YEAR)]
        if sub.empty:
            continue
        r = sub.iloc[0]
        _row(rid, label, str(r["assumption_changed"]), str(r["assumptions_held_constant"]),
             PRIMARY_YEAR, "CBO analog (equally-weighted tract median)",
             float(r["cbo_analog_primary"]), float(r["cbo_analog_robust"]),
             int(r["n_tracts_primary"]), int(r["n_tracts_robust"]),
             int(r["n_policies_primary"]), int(r["n_policies_robust"]),
             bool(r["within_tolerance"]),
             "CBO benchmark conclusion stable" if r["within_tolerance"]
             else "result sensitive to this assumption",
             "one factor changed; the other rescue/floor variant is reported separately",
             benchmark_comparable=True)


def _summary_rows_rob4(_row, cbo: dict[str, float], r04: pd.DataFrame) -> None:
    """Append ROB4's r06 row, an audit row.

    Both estimate columns stay pd.NA and the number goes to audit_value
    beside its criterion, so a classification measure cannot be read as a
    FIAR ratio. The primary year's row is used, else the last row.

    Parameters
    ----------
    _row : callable
        The row writer of build_summary.
    cbo : dict
        Primary CBO estimate, as from `primary_estimate`.
    r04 : pandas.DataFrame
        The ROB4 summary table.
    """
    if not r04.empty:
        r = r04[r04["year"] == PRIMARY_YEAR].iloc[0] if (r04["year"] == PRIMARY_YEAR).any() \
            else r04.iloc[-1]
        _row("ROB4", GL.label("rob_ROB4"),
             str(r["assumption_checked"]),
             "the entire analysis sample (this row measures a classification, not a sample)",
             int(r["year"]),
             "share of vintage candidates classified consistently with the "
             "relationship topology and the reconstruction contract",
             pd.NA, pd.NA,
             cbo["n_tracts"], int(r["n_vintage_candidates"]),
             cbo["n_policies"], int(r["n_policies_in_violation"]),
             pd.NA,
             str(r.get("effect_on_sq1_results", "")),
             "classification audit, not an estimate; a violation is an upstream "
             "defect in 07 to be corrected, never a new sensitivity model",
             row_kind="audit",
             comparison_target=COMPARE_INTERNAL,
             audit_metric=("share of vintage candidates consistent with the Census "
                           "relationship topology and 07's reconstruction contract"),
             audit_value=float(r["share_consistent"]),
             audit_criterion=(
                 "PASSES when the three vintage outcomes partition the candidate set "
                 "exactly and no tract contradicts the rules; measured "
                 f"{int(r['n_tracts_with_violations'])} contradiction(s), accounting "
                 f"balanced={bool(r['accounting_balanced'])}. This is NOT the stability "
                 "tolerance, and the word 'stable' does not apply to this row."))


def _summary_rows_rob5(_row, cbo: dict[str, float], primary: dict[str, object],
                       r05: pd.DataFrame) -> None:
    """Append ROB5's r06 rows, one per ratio.

    The primary estimate is the policy-weighted full-cross-section level
    from table 02; the robustness estimate is the same ratio on the
    balanced panel. A Holm-significant paired change makes the row not
    stable.

    Parameters
    ----------
    _row : callable
        The row writer of build_summary.
    cbo : dict
        Primary CBO estimate, as from `primary_estimate`.
    primary : dict
        The result of `load_and_validate_primary`.
    r05 : pandas.DataFrame
        The ROB5 table.
    """
    for ratio, stat_key in (("P90/P50", "p90_p50"), ("P95/P50", "p95_p50")):
        panel = r05[(r05["kind"] == "level_balanced_panel") & (r05["ratio"] == ratio)
                    & (r05["year"] == PRIMARY_YEAR)]
        chg = r05[(r05["kind"] == "paired_change") & (r05["ratio"] == ratio)]
        if panel.empty:
            continue
        p_full = primary_distribution_stat(primary, core.WEIGHT_POLICY, stat_key)
        r_panel = float(panel.iloc[0]["estimate"])
        _, rel_d, stable = compare_to_primary(p_full, r_panel)

        interp = (f"{ratio} is {r_panel:.3f} on the composition-fixed balanced panel vs "
                  f"{p_full:.3f} in the full cross-section")
        if not chg.empty:
            c = chg.iloc[0]
            sig = np.isfinite(c["p_value_holm"]) and float(c["p_value_holm"]) < 0.05
            interp += (f"; the {GL.period(CONTEXT_YEAR, PRIMARY_YEAR)} paired change is "
                       f"{float(c['estimate']):+.4f} "
                       f"({'Holm-significant' if sig else 'not Holm-significant'})")
            stable = stable and not sig
        _row("ROB5", GL.label("rob_ROB5").format(ratio=ratio),
             "reporting sample: full cross-section -> balanced panel (composition fixed)",
             "FIAR definition, policy weighting, policy floor, rescue rules, year",
             PRIMARY_YEAR, ratio,
             p_full, r_panel,
             cbo["n_tracts"], int(panel.iloc[0]["n_tracts"]),
             cbo["n_policies"], int(panel.iloc[0]["n_policies"]),
             stable, interp,
             "not part of H1: H1 concerns the LEVEL of FIAR relative to the benchmarks, "
             "not the shape of the upper tail")


def _summary_rows_bands(_row, r07: pd.DataFrame) -> None:
    """Append the r06 rows of the burden-band comparison.

    Parameters
    ----------
    _row : callable
        The row writer of build_summary.
    r07 : pandas.DataFrame
        The band table, as from `build_band_robustness`.
    """
    if not r07.empty:
        stat_label = {
            "share_inside_reference_band": "share inside the CBO 0.5%-1.5% range",
            "central_band_low": "lower edge of the central two thirds",
            "central_band_high": "upper edge of the central two thirds",
        }
        for _, r in r07.iterrows():
            _row(str(r["robustness_id"]),
                 GL.label("rob_band").format(
                     statistic=stat_label[str(r["statistic"])],
                     weighting=GL.label(f"weight_{r['weighting']}")),
                 str(r["assumption_changed"]),
                 "FIAR definition, income definition, aggregation, reference band",
                 int(r["year"]), f"{r['statistic']} ({r['weighting']})",
                 float(r["primary_estimate"]), float(r["robustness_estimate"]),
                 int(r["n_tracts_primary"]), int(r["n_tracts_robust"]),
                 pd.NA, pd.NA,
                 bool(r["within_tolerance"]),
                 "band description stable" if r["within_tolerance"]
                 else "band description sensitive to this assumption",
                 str(r["inference_note"]),
                 comparison_target=COMPARE_PRIMARY)


def build_summary(
    primary: dict[str, object],
    r01: pd.DataFrame, r01b: pd.DataFrame, r02: pd.DataFrame,
    r03: pd.DataFrame, r04: pd.DataFrame, r05: pd.DataFrame,
    r07: pd.DataFrame,
) -> pd.DataFrame:
    """Build table r06 (ROB6), one row per check and statistic.

    Each row states what changed, what was held constant, the primary and
    robustness estimates, retention and whether the conclusion is stable.
    The table gives no H1 verdict; that is 09's, in 04_h1_summary.

    Parameters
    ----------
    primary : dict
        The result of `load_and_validate_primary`.
    r01, r01b, r02, r03, r04, r05, r07 : pandas.DataFrame
        The check tables (r04 is the ROB4 summary).

    Returns
    -------
    pandas.DataFrame
        Table r06.

    Notes
    -----
    row_kind is "estimate" or "audit"; an audit row measures a
    classification, has pd.NA estimates and its number in audit_value, and
    is not judged by the tolerance. comparison_target says whether the
    reference is the primary estimate or one computed inside the check.
    conclusion_stable requires the tolerance and, for CBO-analog rows, an
    unchanged benchmark reading, so that a check cannot cross the
    benchmark and still be called stable. The reading is
    core.benchmark_verdict_directional at the robustness estimate with the
    primary interval shifted by the difference in point estimates; this
    holds sampling variability fixed and re-estimates no interval.
    """
    cbo = primary_estimate(primary, "CBO")
    rows: list[dict[str, object]] = []

    # Only a CBO-analog row has a benchmark reading: an upper-tail ratio or a
    # band share is not comparable to a burden benchmark.
    def _reading(p_est: float, r_est: float) -> tuple[object, object, object]:
        if pd.isna(p_est) or pd.isna(r_est):
            return (pd.NA, pd.NA, pd.NA)
        p_est, r_est = float(p_est), float(r_est)
        if not (np.isfinite(p_est) and np.isfinite(r_est)):
            return (pd.NA, pd.NA, pd.NA)
        bench = cbo["benchmark_value"]
        before = core.benchmark_verdict_directional(
            p_est, cbo["ci_low"], cbo["ci_high"], bench)
        delta = r_est - cbo["estimate"]
        after = core.benchmark_verdict_directional(
            r_est, cbo["ci_low"] + delta, cbo["ci_high"] + delta, bench)
        return (before, after, before == after)

    def _row(rid, label, changed, held, year, stat, p_est, r_est,
             p_tracts, r_tracts, p_pol, r_pol, stable, interp, limitation,
             *, row_kind="estimate", comparison_target=COMPARE_PRIMARY,
             benchmark_comparable=False,
             audit_metric=pd.NA, audit_value=pd.NA, audit_criterion=pd.NA):
        abs_d, rel_d, _ = compare_to_primary(p_est, r_est)

        if benchmark_comparable:
            before, after, unchanged = _reading(p_est, r_est)
            # A row whose reading flips is sensitive however small the
            # relative difference is.
            if unchanged is not pd.NA:
                stable = bool(stable) and bool(unchanged)
        else:
            before = after = unchanged = pd.NA

        rows.append({
            "robustness_id": rid, "robustness_label": label,
            "row_kind": row_kind,
            "comparison_target": comparison_target,
            "assumption_changed": changed, "assumptions_held_constant": held,
            "year": year, "benchmark_or_statistic": stat,
            "primary_estimate": p_est, "robustness_estimate": r_est,
            "absolute_difference": abs_d, "relative_difference": rel_d,
            "primary_sample_tracts": p_tracts, "robustness_sample_tracts": r_tracts,
            "primary_sample_policies": p_pol, "robustness_sample_policies": r_pol,
            "benchmark_reading_primary": before,
            "benchmark_reading_robust": after,
            "reading_unchanged": unchanged,
            "benchmark_reading_basis": (
                "core.benchmark_verdict_directional at the robustness estimate, with "
                "the primary 95 % interval transported by the difference in point "
                "estimates; sampling variability held fixed, no interval re-estimated"
                if benchmark_comparable else
                "not applicable: this statistic is not comparable to the CBO burden "
                "benchmark"),
            "stability_criterion": (
                "within the relative tolerance AND the benchmark reading unchanged"
                if benchmark_comparable else
                "within the relative tolerance (no benchmark reading applies)"),
            "audit_metric": audit_metric,
            "audit_value": audit_value,
            "audit_criterion": audit_criterion,
            "conclusion_stable": stable, "interpretation": interp,
            "limitation": limitation,
        })

    _summary_rows_rob1(_row, r01)
    _summary_rows_rob1b(_row, r01b)
    _summary_rows_rob2(_row, cbo, r02)
    _summary_rows_rob3(_row, r03)
    _summary_rows_rob4(_row, cbo, r04)
    _summary_rows_rob5(_row, cbo, primary, r05)
    _summary_rows_bands(_row, r07)

    return pd.DataFrame(rows)


# =============================================================
# 13  REPORTING
# =============================================================

def report_validation(primary: dict[str, object]) -> None:
    """Print section 1: the validated primary tables and 09's H1 verdict.

    Parameters
    ----------
    primary : dict
        The result of `load_and_validate_primary`.
    """
    print("=" * 70)
    print("SQ1 ROBUSTNESS - stability of the national FIAR results")
    print("=" * 70)
    print("\n1. Primary inputs validated")
    hashes: dict[str, str] = primary["hashes"]                   # type: ignore[assignment]
    for name, digest in hashes.items():
        print(f"   OK  {PATHS.primary_dir.replace(os.sep, '/')}/{name}  sha256 {digest[:16]}...")
    h1: pd.DataFrame = primary["tables"][PRIMARY_H1]             # type: ignore[index]
    print(f"\n   Primary H1 verdict (owned by 09, not re-decided here): "
          f"{h1.iloc[0]['overall_h1_verdict']}")


def _fmt(value: object, width: int, dp: int = 4) -> str:
    """Format a number right-aligned, or "n/a" for a missing value.

    Parameters
    ----------
    value : object
        Number or NA.
    width : int
        Field width.
    dp : int, default 4
        Decimal places.

    Returns
    -------
    str
        The formatted field; a missing value never prints as 0.0.
    """
    if pd.isna(value):
        return "n/a".rjust(width)
    return f"{float(value):{width}.{dp}f}"


def report_checks(df_summary: pd.DataFrame) -> None:
    """Print section 2: the estimate rows, then the audit rows.

    The two blocks name their own criteria, so "stable" never appears
    against an audit row, which the tolerance does not judge.

    Parameters
    ----------
    df_summary : pandas.DataFrame
        Table r06.
    """
    estimates = df_summary[df_summary["row_kind"] != "audit"]
    audits = df_summary[df_summary["row_kind"] == "audit"]

    print("\n2. Robustness checks — ESTIMATES")
    print(f"   Criterion: within {100 * STABILITY_TOLERANCE_REL:.0f}% of the comparison "
          f"target AND the benchmark reading unchanged.")
    print(f"\n   {'Check':<36} {'Compared to':<32} {'Target est.':>11} "
          f"{'Robust est.':>12} {'Rel diff':>9}  Reading")
    for _, r in estimates.iterrows():
        rel = r["relative_difference"]
        rel_s = "n/a".rjust(8) if pd.isna(rel) or not np.isfinite(float(rel)) \
            else f"{float(rel):8.1f}%"
        if pd.isna(r["conclusion_stable"]):
            verdict = "descriptive"
        else:
            verdict = "stable" if bool(r["conclusion_stable"]) else "SENSITIVE"
        print(f"   {str(r['robustness_label'])[:35]:<36} "
              f"{str(r['comparison_target'])[:31]:<32} "
              f"{_fmt(r['primary_estimate'], 11)} {_fmt(r['robustness_estimate'], 12)} "
              f"{rel_s:>9}  {verdict}")

    flipped = estimates[estimates["reading_unchanged"].apply(
        lambda v: (not pd.isna(v)) and (not bool(v)))]
    if len(flipped):
        print("\n   BENCHMARK READING FLIPPED (reported SENSITIVE regardless of the "
              "relative difference):")
        for _, r in flipped.iterrows():
            print(f"     [{r['robustness_id']}] {r['benchmark_reading_primary']} "
                  f"-> {r['benchmark_reading_robust']}")

    if len(audits):
        print("\n2b. Robustness checks — AUDITS")
        print("   These measure a CLASSIFICATION, not a burden ratio. They carry no "
              "estimate,")
        print("   and the stability tolerance does not apply to them; each states its "
              "own criterion.")
        for _, r in audits.iterrows():
            print(f"\n   [{r['robustness_id']}] {r['robustness_label']}")
            print(f"     metric   : {r['audit_metric']}")
            print(f"     value    : {_fmt(r['audit_value'], 0, 4).strip()}")
            print(f"     criterion: {r['audit_criterion']}")
            print(f"     finding  : {r['interpretation']}")


def report_stability(df_summary: pd.DataFrame, primary: dict[str, object]) -> None:
    """Print section 3: each row's interpretation and the stable count.

    Parameters
    ----------
    df_summary : pandas.DataFrame
        Table r06.
    primary : dict
        The result of `load_and_validate_primary`.
    """
    print("\n3. Do the substantive conclusions hold?")
    for _, r in df_summary.iterrows():
        print(f"   [{str(r['robustness_id']):<14}] {r['interpretation']}")

    # Only rows the tolerance judges are counted; audit and descriptive
    # difference rows have no stability verdict.
    judged = df_summary[df_summary["conclusion_stable"].notna()]
    stable = judged[judged["conclusion_stable"].astype(bool)]
    n_audit = int((df_summary["row_kind"] == "audit").sum())
    n_descriptive = int(len(df_summary) - len(judged) - n_audit)
    print(f"\n   ROB7 (income-denominator precision) is reported as a GRID in {OUT_R08}")
    print("   and carries no stability verdict. NO row on that grid is the result: the grid")
    print("   IS the result, because the question is whether the estimate depends on the")
    print("   precision of the income denominator and the grid answers that at every cut-off.")
    print(f"\n   {len(stable)}/{len(judged)} judged checks stable at the pre-set "
          f"{100 * STABILITY_TOLERANCE_REL:.0f}% tolerance, with the benchmark reading "
          f"unchanged.")
    print(f"   {n_audit} audit row(s) and {n_descriptive} descriptive difference row(s) "
          f"carry no stability verdict and are excluded from that count.")
    h1: pd.DataFrame = primary["tables"][PRIMARY_H1]             # type: ignore[index]
    print(f"   This file states no H1 verdict. The verdict remains 09's: "
          f"{h1.iloc[0]['overall_h1_verdict']}")


def report_warnings(warnings: list[str]) -> None:
    """Print section 4: the warnings requiring interpretation, or "none".

    Parameters
    ----------
    warnings : list of str
        The run's warnings.
    """
    print(f"\n4. Warnings requiring interpretation ({len(warnings)})")
    if not warnings:
        print("   none")
    for w in warnings:
        print(f"   ! {w}")


def report_outputs(written: list[str], manifest_path: str, runtime: float) -> None:
    """Print section 5: the outputs written, the manifest, log and runtime.

    Parameters
    ----------
    written : list of str
        Project-relative paths written.
    manifest_path : str
        Path of the manifest.
    runtime : float
        Runtime in seconds.
    """
    print("\n5. Robustness outputs")
    for p in written:
        print(f"   {p}")
    print(f"\n   Manifest : {manifest_path}")
    print(f"   Log      : {PATHS.robustness_log.replace(os.sep, '/')}")
    print(f"   Runtime  : {runtime:.1f}s")


def report_detail(tables: dict[str, pd.DataFrame], mode: str) -> None:
    """Print every check table in full, in the full and debug modes only.

    Parameters
    ----------
    tables : dict
        Table name mapped to its frame; empty frames are skipped.
    mode : str
        One of REPORT_MODES.
    """
    if mode not in ("full", "debug"):
        return
    for name, df in tables.items():
        if df.empty:
            continue
        print(f"\n[full] {name}")
        with pd.option_context("display.width", 200, "display.max_columns", 40):
            print(df.to_string(index=False, float_format=lambda v: f"{v:.6f}"))


# =============================================================
# 14  OUTPUT
# =============================================================

def remove_stale_robustness_outputs(base_dir: str, warnings: list[str]) -> None:
    """Delete the superseded flat robustness CSVs in data/processed.

    Leaving them would put two versions of the same check side by side.
    Only the listed files of this analysis are removed.

    Parameters
    ----------
    base_dir : str
        Repository root.
    warnings : list of str
        Extended in place with one line per removed file.
    """
    superseded = {
        "fiar_robustness_oneyear.csv":          OUT_R01,
        "fiar_robustness_building_only.csv":    OUT_R02,
        "fiar_robustness_min_policies.csv":     OUT_R03,
        "fiar_robustness_vintage_crosswalk.csv": OUT_R04,
        "fiar_concentration_full_sample.csv":   OUT_R05,
        # The balanced-panel dispersion files; ROB5's paired-change rows
        # replace them.
        "fiar_panel_dispersion.csv":            OUT_R05,
        "fiar_panel_dispersion_bootstrap.csv":  OUT_R05,
    }
    for name, replacement in superseded.items():
        path = os.path.join(base_dir, PROCESSED_DATA_DIR, name)
        if os.path.exists(path):
            os.remove(path)
            warnings.append(f"removed stale output data/processed/{name} "
                            f"(superseded by "
                            f"{PATHS.robustness_dir.replace(os.sep, '/')}/{replacement})")


def write_table(df: pd.DataFrame, directory: str, filename: str,
                written: list[str], base_dir: str) -> None:
    """Write one check table as CSV with LF line endings and record it.

    Unlike core_io.write_table, this writer skips an empty frame, so a
    check without rows writes no header-only CSV and appears in no
    manifest.

    Parameters
    ----------
    df : pandas.DataFrame
        The table; an empty frame is not written.
    directory : str
        Output directory; created if needed.
    filename : str
        File name.
    written : list of str
        Extended in place with the project-relative path.
    base_dir : str
        Repository root.
    """
    if df.empty:
        return
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, filename)
    df.to_csv(path, index=False, lineterminator="\n")
    written.append(core_io.project_relative(path, base_dir))


def write_manifest(
    base_dir: str, primary: dict[str, object], inputs: dict[str, str],
    outputs: list[str], warnings: list[str], runtime_s: float,
    df_summary: pd.DataFrame, git: dict[str, object], r08: pd.DataFrame,
    input_paths_abs: list[str],
    producer_stale: list[dict[str, object]] | None = None,
) -> str:
    """Write the run's manifest, sq1_robustness_manifest.json of the basis.

    Parameters
    ----------
    base_dir : str
        Repository root.
    primary : dict
        The result of `load_and_validate_primary`; gives the
        depends_on_primary digests and 09's H1 verdict.
    inputs : dict
        Project-relative input path mapped to its SHA-256.
    outputs : list of str
        Project-relative paths written.
    warnings : list of str
        The run's warnings.
    runtime_s : float
        Runtime in seconds.
    df_summary : pandas.DataFrame
        Table r06, recorded under checks.
    git : dict
        Git state from core_io.require_clean_working_tree.
    r08 : pandas.DataFrame
        The ROB7 grid, recorded under grid_reported_checks.
    input_paths_abs : list of str
        Absolute paths of all inputs.
    producer_stale : list of dict or None, optional
        Stale producer inputs overridden with --force.

    Returns
    -------
    str
        Project-relative path of the manifest.
    """
    path = os.path.join(base_dir, PATHS.robustness_manifest)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    h1: pd.DataFrame = primary["tables"][PRIMARY_H1]             # type: ignore[index]
    extra: dict[str, object] = {
        "role": "robustness",
        # The denominator of every estimate; assert_primary_manifest_basis
        # checks it against the primary manifest before any check runs.
        "income_basis": {
            "basis": BASIS.basis,
            "acs_table": BASIS.acs_table,
            "acs_variable": BASIS.acs_variable,
            "acs_column": BASIS.acs_column,
            "universe": BASIS.universe,
            "description": BASIS.description,
            "fiar_denominator_phrase": BASIS.fiar_denominator_phrase,
            "raw_filename": BASIS.raw_filename_tmpl,
            "vintage_rescue_from_brackets": BASIS.rescue_from_brackets,
            "income_basis_column_value": BASIS.income_basis_value,
            "defined_in": "07_acs_nfip_match.INCOME_DEFINITIONS",
        },
        "depends_on_primary": {
            "directory": PATHS.primary_dir.replace(os.sep, "/"),
            "sha256": primary["hashes"],
            "primary_h1_verdict": str(h1.iloc[0]["overall_h1_verdict"]),
            "note": ("read-only. This run states no H1 verdict of its own and "
                     "writes no primary output."),
        },
        # With content_sha256 for an untracked intermediate.
        "inputs": [core_io.input_record(p, h, base_dir) for p, h in inputs.items()],
        # What one counted record is, here and in the primary artefacts;
        # assert_counting_unit_matches_config() has checked that they agree.
        "counting_unit": {
            "in_force_mode": IN_FORCE_MODE,
            "snapshot_month_day": IN_FORCE_SNAPSHOT_MONTH_DAY,
            "exclude_cancelled_at_snapshot": EXCLUDE_CANCELLED_AT_SNAPSHOT,
            "resolved_snapshot_date": {
                str(y): _MATCH.in_force_snapshot_date(y) for y in YEARS},
            "label": {str(y): _MATCH.counting_unit_label(y) for y in YEARS},
            "verified_against_primary": (
                "fiar_tract_{year}.parquet checked against this config at load; a "
                "mismatch aborts the run"),
            "defined_in": "07_acs_nfip_match.in_force_predicate",
        },
        "fiar_definitions": core.fiar_formulas(BASIS),
        "weighting_definitions": core.WEIGHTING_INTERPRETATION,
        # Checks whose specification is not settled. The key is written even
        # when empty, so "no open decisions" is stated, not inferred. ROB7 is
        # absent from `checks` and gets its own block below.
        "open_decisions": [],
        "grid_reported_checks": [
            {
                "check": "ROB7",
                "what_varies": (
                    "the CV threshold above which a tract's income denominator is "
                    "too imprecise to retain"),
                "reporting_form": "GRID — no row on the grid is the result",
                "grid": list(ROB7_CV_GRID),
                "reported_in": OUT_R08,
                "why_a_grid": (
                    "the question is whether the estimate depends on the precision "
                    "of the income denominator, which the grid answers at every "
                    "cut-off; a single threshold answers it at one arbitrary point. "
                    "The threshold also determines which tracts leave, and those "
                    "tracts are systematically the least precisely measured, so a "
                    "cut-off named after seeing the grid would be a post-hoc "
                    "selection"),
                "grid_declared": (
                    "in ROB7_CV_GRID, before the check was first executed and not "
                    "derived from the data"),
                "grid_rows": (
                    [] if r08.empty else
                    r08[["cv_threshold", "n_tracts_excluded", "robustness_estimate",
                         "relative_difference_percent"]].to_dict("records")),
            },
        ],
        "checks": [
            {
                "robustness_id": r["robustness_id"],
                "label": r["robustness_label"],
                # Missing values of audit and difference rows are written as
                # null, not coerced to a number or False.
                "row_kind": r["row_kind"],
                "comparison_target": r["comparison_target"],
                "assumption_changed": r["assumption_changed"],
                "assumptions_held_constant": r["assumptions_held_constant"],
                "primary_estimate": (None if pd.isna(r["primary_estimate"])
                                     else float(r["primary_estimate"])),
                "robustness_estimate": (None if pd.isna(r["robustness_estimate"])
                                        else float(r["robustness_estimate"])),
                "conclusion_stable": (None if pd.isna(r["conclusion_stable"])
                                      else bool(r["conclusion_stable"])),
                "stability_criterion": r["stability_criterion"],
                "benchmark_reading_primary": (None if pd.isna(r["benchmark_reading_primary"])
                                              else str(r["benchmark_reading_primary"])),
                "benchmark_reading_robust": (None if pd.isna(r["benchmark_reading_robust"])
                                             else str(r["benchmark_reading_robust"])),
                "reading_unchanged": (None if pd.isna(r["reading_unchanged"])
                                      else bool(r["reading_unchanged"])),
                "audit_metric": (None if pd.isna(r["audit_metric"])
                                 else str(r["audit_metric"])),
                "audit_value": (None if pd.isna(r["audit_value"])
                                else float(r["audit_value"])),
                "limitation": r["limitation"],
            }
            for _, r in df_summary.iterrows()
        ],
        "inference": {
            "bootstrap_unit": BOOTSTRAP_UNIT,
            "bootstrap_draws": N_BOOT,
            "seed": RANDOM_SEED,
            "stability_tolerance_relative": STABILITY_TOLERANCE_REL,
            "p_values": ("reported only for the paired balanced-panel change in ROB5, "
                         "from a null-centred bootstrap with a plus-one correction and "
                         "Holm adjustment across the two ratios"),
        },
    }
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="09b_SQ1_robustness.py",
        base_dir=base_dir,
        input_paths=input_paths_abs,
        outputs=outputs,
        runtime_seconds=runtime_s,
        git=git,
        seed=RANDOM_SEED,
        warnings=warnings,
        stale_inputs=producer_stale or (),
        extra=extra,
    )
    return core_io.write_manifest(path, manifest, base_dir)


# =============================================================
# 15  MAIN  (orchestration only)
# =============================================================

def _resolve_run_dirs() -> tuple[str, str, str, str, str]:
    """Resolve every root and directory main() works with.

    09b is primary-only, so the base_dir joins cannot diverge from
    RUN_ROOT; data/raw is repository-level.

    Returns
    -------
    base_dir : str
        Repository root.
    proc_dir : str
        The data/processed directory under RUN_ROOT.
    raw_dir : str
        The data/raw directory.
    rob_dir : str
        The basis's robustness directory.
    nfip_path : str
        Path of the NFIP analysis extract.
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)
    raw_dir  = os.path.join(base_dir, RAW_DATA_DIR)
    rob_dir  = os.path.join(base_dir, PATHS.robustness_dir)
    nfip_path = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME)
    return base_dir, proc_dir, raw_dir, rob_dir, nfip_path


def _load_primary_frames(proc_dir: str) -> dict[int, pd.DataFrame]:
    """Load and validate every year's tract file for this run's basis.

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.

    Returns
    -------
    dict
        Year mapped to the fiar_tract frame.

    Raises
    ------
    FileNotFoundError
        If a year's tract file is missing.
    """
    df_fiar_by_year: dict[int, pd.DataFrame] = {}
    for year in YEARS:
        path = os.path.join(proc_dir, fiar_tract_filename(year))
        if not os.path.exists(path):
            raise FileNotFoundError(
                f"Missing {path}; run "
                f"`python src/09_SQ1_national.py --income-basis {BASIS.basis}` first.")
        df = pd.read_parquet(path)
        core.validate_fiar_frame(df, f"fiar_tract_{year}")
        core.assert_frame_basis(df, BASIS, f"fiar_tract_{BASIS.basis}_{year}")
        df_fiar_by_year[year] = df
    return df_fiar_by_year


def _run_checks(
    proc_dir: str, raw_dir: str, nfip_path: str, df_fiar_by_year: dict[int, pd.DataFrame],
    df_reference: pd.DataFrame, cpi_u: dict[int, float], warnings: list[str],
    primary: dict[str, object],
) -> tuple[pd.DataFrame, ...]:
    """Run the checks in their fixed order.

    The DuckDB connection is opened and closed here.

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.
    raw_dir : str
        The run's data/raw directory.
    nfip_path : str
        Path of the NFIP analysis extract.
    df_fiar_by_year : dict
        Year mapped to the primary FIAR tract frame.
    df_reference : pandas.DataFrame
        ACS reference table.
    cpi_u : dict
        Year mapped to the CPI-U annual average.
    warnings : list of str
        Extended in place.
    primary : dict
        The result of `load_and_validate_primary`.

    Returns
    -------
    tuple of pandas.DataFrame
        The tables r01, r01b, r02, r03, r04, r04_tract, r05, r06, r07 and
        r08.
    """
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    try:
        r01 = run_rob1_income_vintage(df_fiar_by_year, df_reference)
        r01b = run_rob1b_income_vintage_tract_level(proc_dir, raw_dir, df_fiar_by_year,
                                                    warnings, cpi_u)
        r08 = run_rob7_income_precision(df_fiar_by_year, warnings)
        r02 = run_rob2_no_contents(con, nfip_path, raw_dir, df_fiar_by_year)
        r03, rebuilt_by_variant = run_rob3_policy_floor(
            con, nfip_path, proc_dir, raw_dir, df_fiar_by_year)
        r07 = build_band_robustness(rebuilt_by_variant, df_fiar_by_year)
    finally:
        con.close()

    r04, r04_tract, r04_warn = run_rob4_vintage_crosswalk(proc_dir, raw_dir, df_fiar_by_year)
    warnings.extend(r04_warn)
    r05 = run_rob5_concentration(df_fiar_by_year)
    r06 = build_summary(primary, r01, r01b, r02, r03, r04, r05, r07)
    return r01, r01b, r02, r03, r04, r04_tract, r05, r06, r07, r08


def _write_tables(
    r01: pd.DataFrame, r01b: pd.DataFrame, r02: pd.DataFrame, r03: pd.DataFrame,
    r04: pd.DataFrame, r04_tract: pd.DataFrame, r05: pd.DataFrame, r06: pd.DataFrame,
    r07: pd.DataFrame, r08: pd.DataFrame, rob_dir: str, written: list[str], base_dir: str,
    warnings: list[str],
) -> None:
    """Remove superseded files, write the ten tables and check their paths.

    Parameters
    ----------
    r01, r01b, r02, r03, r04, r04_tract, r05, r06, r07, r08 : pandas.DataFrame
        The ten tables, as returned by `_run_checks`.
    rob_dir : str
        The basis's robustness directory.
    written : list of str
        Extended in place with the paths written.
    base_dir : str
        Repository root.
    warnings : list of str
        Extended in place.
    """
    remove_stale_robustness_outputs(base_dir, warnings)
    write_table(r01, rob_dir, OUT_R01, written, base_dir)
    write_table(r01b, rob_dir, OUT_R01B, written, base_dir)
    write_table(r02, rob_dir, OUT_R02, written, base_dir)
    write_table(r03, rob_dir, OUT_R03, written, base_dir)
    write_table(r04, rob_dir, OUT_R04, written, base_dir)
    write_table(r04_tract, rob_dir, OUT_R04_TRACT, written, base_dir)
    write_table(r05, rob_dir, OUT_R05, written, base_dir)
    write_table(r07, rob_dir, OUT_R07, written, base_dir)
    write_table(r08, rob_dir, OUT_R08, written, base_dir)
    write_table(r06, rob_dir, OUT_R06, written, base_dir)
    assert_robustness_only(written)


def _hashed_inputs(base_dir: str, proc_dir: str, raw_dir: str,
                   nfip_path: str) -> tuple[list[str], dict[str, str]]:
    """List the files the manifest hashes and hash each one that exists.

    The geography files and per-year ACS inputs are included because
    ROB1b, ROB2, ROB3/ROB3b and ROB4 rebuild 07's geography from them.

    Parameters
    ----------
    base_dir : str
        Repository root.
    proc_dir : str
        The run's data/processed directory.
    raw_dir : str
        The run's data/raw directory.
    nfip_path : str
        Path of the NFIP analysis extract.

    Returns
    -------
    input_paths : list of str
        Absolute paths of the inputs.
    inputs : dict
        Project-relative path mapped to SHA-256, for the existing files.
    """
    input_paths = [nfip_path, os.path.join(base_dir, ACS_REFERENCE_PATH),
                   os.path.join(base_dir, core_io.CPI_U_REFERENCE_PATH),
                   os.path.join(proc_dir, unmatched_tracts_filename()),
                   os.path.join(raw_dir, CROSSWALK_FILENAME),
                   os.path.join(raw_dir, CT_RELATIONSHIP_FILENAME)] + [
        os.path.join(proc_dir, fiar_tract_filename(y)) for y in YEARS] + [
        os.path.join(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=y)) for y in YEARS] + [
        os.path.join(raw_dir, acs_raw_income_filename(y)) for y in YEARS]
    inputs = {core_io.project_relative(p, base_dir): core_io.sha256_file(p)
              for p in input_paths if os.path.exists(p)}
    return input_paths, inputs


def _print_report(
    primary: dict[str, object], r06: pd.DataFrame, warnings: list[str], written: list[str],
    manifest_path: str, started: float, r01: pd.DataFrame, r01b: pd.DataFrame,
    r02: pd.DataFrame, r03: pd.DataFrame, r04: pd.DataFrame, r04_tract: pd.DataFrame,
    r05: pd.DataFrame, r07: pd.DataFrame, r08: pd.DataFrame, report_mode: str,
) -> None:
    """Print the console report in its fixed order.

    Parameters
    ----------
    primary : dict
        The result of `load_and_validate_primary`.
    r06 : pandas.DataFrame
        The summary table.
    warnings : list of str
        The run's warnings.
    written : list of str
        Paths written.
    manifest_path : str
        Path of the manifest.
    started : float
        Start time from time.time().
    r01, r01b, r02, r03, r04, r04_tract, r05, r07, r08 : pandas.DataFrame
        The check tables, printed in full by `report_detail`.
    report_mode : str
        One of REPORT_MODES.
    """
    report_validation(primary)
    report_checks(r06)
    report_stability(r06, primary)
    report_warnings(warnings)
    report_outputs(written, manifest_path, time.time() - started)
    report_detail({OUT_R01: r01, OUT_R01B: r01b, OUT_R02: r02, OUT_R03: r03, OUT_R04: r04,
                   OUT_R04_TRACT: r04_tract, OUT_R05: r05, OUT_R07: r07,
                   OUT_R08: r08, OUT_R06: r06}, report_mode)


def main(report_mode: str = "summary") -> None:
    """Run the SQ1 robustness battery for one income basis.

    The function validates the inputs and producer records, runs the
    checks, writes the tables and the manifest, proves that no primary
    table changed and prints the report.

    Parameters
    ----------
    report_mode : str, default "summary"
        One of REPORT_MODES.
    """
    # Primary pass only; raises before anything is read or a log is opened.
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    core_io.require_primary_run("09b_SQ1_robustness")
    started = time.time()
    base_dir, proc_dir, raw_dir, rob_dir, nfip_path = _resolve_run_dirs()

    written: list[str] = []
    warnings: list[str] = []

    git = core_io.require_clean_working_tree(base_dir, ALLOW_DIRTY, "09b_SQ1_robustness.py")

    # Every declared input must exist, and 09's and 07's manifests must still
    # describe the inputs they read. A refusal names the producer, the file
    # and both digests.
    core_io.validate_inputs(stage_inputs(base_dir, proc_dir, nfip_path), base_dir)
    producer_stale: list[dict[str, object]] = []
    for manifest_path, produced_by in producer_manifests(base_dir):
        producer_stale += core_io.assert_producer_inputs_current(
            manifest_path, produced_by, base_dir, FORCE, "09b_SQ1_robustness.py")

    primary = load_and_validate_primary(base_dir)
    # The geography this battery must reproduce, checked before any check runs.
    require_geography_inputs(base_dir)

    df_fiar_by_year = _load_primary_frames(proc_dir)

    # Before any check: the primary frames and the re-aggregations must use
    # the same counting unit and income denominator.
    assert_counting_unit_matches_config(df_fiar_by_year)
    assert_primary_manifest_basis(base_dir)

    df_reference = load_acs_reference(base_dir)
    # CPI-U annual averages, with the same file and loader as 09.
    cpi_u = core_io.load_cpi_u(base_dir, YEARS)

    r01, r01b, r02, r03, r04, r04_tract, r05, r06, r07, r08 = _run_checks(
        proc_dir, raw_dir, nfip_path, df_fiar_by_year, df_reference, cpi_u, warnings, primary)

    _write_tables(r01, r01b, r02, r03, r04, r04_tract, r05, r06, r07, r08, rob_dir, written,
                  base_dir, warnings)

    input_paths, inputs = _hashed_inputs(base_dir, proc_dir, raw_dir, nfip_path)
    manifest_path = write_manifest(base_dir, primary, inputs, written, warnings,
                                   time.time() - started, r06, git, r08,
                                   input_paths, producer_stale=producer_stale)

    assert_primary_unchanged(primary)

    _print_report(primary, r06, warnings, written, manifest_path, started, r01, r01b, r02,
                  r03, r04, r04_tract, r05, r07, r08, report_mode)

    print("\n   Primary outputs re-hashed after the run: unchanged.")



if __name__ == "__main__":
    # Before the log Tee below opens (and truncates) the robustness log.
    core_io.require_primary_run("09b_SQ1_robustness")
    parser = argparse.ArgumentParser(description=ANALYSIS_NAME)
    parser.add_argument("--report-mode", choices=REPORT_MODES, default="summary")
    parser.add_argument("--income-basis", choices=INCOME_BASIS_CHOICES,
                        default=DEFAULT_INCOME_BASIS,
                        help="which ACS median the FIAR denominator is. Must match the "
                             "basis the primary tree was produced on; the run refuses "
                             "to start otherwise.")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="run even though the git working tree is dirty. The "
                             "manifest records the flag and the dirty state; outputs "
                             "from such a run correspond to no commit and must not be "
                             "cited as reproducible from one.")
    parser.add_argument("--force", action="store_true",
                        help="run although 09's or 07's manifest records an input "
                             "that has since changed. The manifest records what was "
                             "overridden.")
    args = parser.parse_args()

    # Resolved before the log is opened: the log path depends on the basis.
    set_income_basis(args.income_basis)

    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _tee = _Tee(sys.stdout, os.path.join(_base, PATHS.robustness_log))
    _orig = sys.stdout
    sys.stdout = _tee                                            # type: ignore[assignment]
    try:
        globals()["ALLOW_DIRTY"] = bool(args.allow_dirty)
        globals()["FORCE"] = bool(args.force)
        main(args.report_mode)
    finally:
        sys.stdout = _orig
        _tee.close()
