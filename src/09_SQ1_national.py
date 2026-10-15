"""09_SQ1_national.py - SQ1 primary: the FIAR distribution and H1 against CBO (2017)

PURPOSE   Answers SQ1 ("What is the post-RR 2.0 distribution of household
          flood-insurance burden across U.S. census tracts under fully
          implemented risk-based pricing, and how does it compare to pre-reform
          benchmarks?") and tests H1 (directional: the FIAR lies ABOVE the
          pre-reform CBO 2017 benchmark). In order: which FIAR measure and sample
          are used (01); the national 2024 FIAR distribution (02); the aggregate
          against CBO (2017), with the coverage the sample buys, the only input
          to the H1 verdict (03); premium and coverage against CBO without an
          income denominator (03, supplementary); where the bulk of the
          distribution sits against CBO's 0.5-1.5 % range (07, descriptive,
          outside the verdict path); the H1 conclusion (04). It writes the shared
          fiar_tract file.
INPUTS    data/processed/fiar_sample_counts_B19013.csv  <- 07
          data/processed/fiar_sample_counts_B25119_owner.csv  <- 07
          data/processed/fiar_unmatched_tracts_B19013.csv  <- 07
          data/processed/fiar_unmatched_tracts_B25119_owner.csv  <- 07
          data/processed/matched_tract_B19013_<year>.parquet  <- 07
          data/processed/matched_tract_B25119_owner_<year>.parquet  <- 07
          data/processed/nfip_sfh_analysis.parquet  <- 03
          data/raw/acs22_cousub22_tract22_st09.txt  <- raw download
          data/raw/tab20_tract20_tract10_natl.txt  <- raw download
          data/reference/cpi_u_reference.csv  <- reference
            one basis per run (--income-basis): B19013 reads the B19013 files, B25119_owner the
            B25119_owner files; both runs are listed. 07's manifest is read for the producer-input
            check
OUTPUTS   data/processed/fiar_tract_B19013_<year>.parquet
              -> 09b, 09c, 09d, 09e, 10_SQ2_indicators, sq2_hls, 10_SQ2_threshold, 10b, 11, 11c,
                 14, 14b, 13, c20_rescue_code_diagnostic, sq2_cap_diagnostic, sq2_dii_diagnostic
          data/processed/fiar_tract_B25119_owner_<year>.parquet  -> 09b, 09e
          output/tables/sq1/appendix/illustrative/top_fiar_tracts_<year>.csv
          output/tables/sq1/appendix/illustrative/top_premium_tracts_<year>.csv
          output/tables/sq1/diagnostics/income_denominator_precision.csv
          output/tables/sq1/diagnostics/income_weighting_replication.csv
          output/tables/sq1/diagnostics/sample_attrition_reconciliation.csv
          output/tables/sq1/diagnostics/top_fiar_tracts_<year>_no_policy_floor_UNSTABLE.csv
          output/tables/sq1/owner_income_B25119/appendix/illustrative/top_fiar_tracts_<year>.csv
          output/tables/sq1/owner_income_B25119/appendix/illustrative/top_premium_tracts_<year>.csv
          output/tables/sq1/owner_income_B25119/diagnostics/income_denominator_precision.csv
          output/tables/sq1/owner_income_B25119/diagnostics/income_weighting_replication.csv
          output/tables/sq1/owner_income_B25119/diagnostics/sample_attrition_reconciliation.csv
          output/tables/sq1/owner_income_B25119/diagnostics/top_fiar_tracts_<year>_no_policy_floor_UNSTABLE.csv
          output/tables/sq1/owner_income_B25119/primary/01_sample_and_rr2_audit.csv
          output/tables/sq1/owner_income_B25119/primary/02_fiar_distribution_<year>.csv
          output/tables/sq1/owner_income_B25119/primary/03_benchmark_comparison_<year>.csv
          output/tables/sq1/owner_income_B25119/primary/04_h1_summary_<year>.csv
          output/tables/sq1/owner_income_B25119/primary/05_context_change_<year>_<year>.csv
          output/tables/sq1/owner_income_B25119/primary/06_fiar_percentiles_by_year.csv
          output/tables/sq1/owner_income_B25119/primary/07_burden_band_comparison_<year>.csv
          output/tables/sq1/owner_income_B25119/primary/sq1_primary_manifest.json
          output/tables/sq1/primary/01_sample_and_rr2_audit.csv  -> 09b, 09d, 13
          output/tables/sq1/primary/02_fiar_distribution_<year>.csv  -> 09b
          output/tables/sq1/primary/03_benchmark_comparison_<year>.csv  -> 09b, 09d, 13
          output/tables/sq1/primary/04_h1_summary_<year>.csv  -> 09b
          output/tables/sq1/primary/05_context_change_<year>_<year>.csv  -> 09b, 13
          output/tables/sq1/primary/06_fiar_percentiles_by_year.csv  -> 09b, 13
          output/tables/sq1/primary/07_burden_band_comparison_<year>.csv  -> 09b
          output/tables/sq1/primary/sq1_primary_manifest.json  -> 09b, 09d
            <tree> = output/tables/sq1/ (B19013) or sq1/owner_income_B25119/ (B25119_owner), the
            same file names in both: primary/01-07 (07 is descriptive, not part of the verdict),
            appendix/illustrative/ (top-N tracts, illustration only), diagnostics/ (attrition,
            unstable no-floor rankings, the income-denominator precision grid, the CBO 2017 p. 2
            weighting replication)
            logs output/logs/sq1_national.log, sq1_B25119.log
RUN       python src/09_SQ1_national.py [--income-basis B19013|B25119_owner]
            [--report-mode summary|full|debug] [--allow-dirty] [--force]; after 07
            (one run, both bases). 09b, 09c, 09d and 09e are separate stages,
            never run from here. Primary-only (core_io.PRIMARY_ONLY_STAGES; refuses
            a pass before reading anything).
CONTENTS  1 IMPORTS AND CONFIGURATION                (imports, constants, basis)
          2 INPUTS AND THE FIAR TRACT FILE           load_matched_tracts
          3 TABLE 01 - SAMPLE AND RR 2.0 AUDIT       build_sample_audit
          4 TABLE 02 - THE FIAR DISTRIBUTION         _distribution_vector
          5 TABLE 03 - BENCHMARK COMPARISON          _equal_weighted_median
          6 TABLE 04 - THE H1 SUMMARY                _h1_qualitative_position
          7 TABLE 07 - THE BURDEN BAND               _band_statistics
          8 TABLE 05 - POLICY-LEVEL CONTEXT          _snapshot_month_day
          9 DIAGNOSTIC AND ILLUSTRATIVE TABLES       _rel
          10 REPORTING                               report_header
          11 OUTPUT                                  write_manifest
          12 MAIN                                    _resolve_run_dirs
CONTRACT  This file may never: run, read or conclude anything about robustness
          (09b's); write another income basis's data file (asserted); report a
          distribution statistic without an interval; produce artefacts that
          correspond to no commit without saying so (every stage of the chain
          refuses a dirty tree unless --allow-dirty, and the manifest records the
          flag and the state). Tests import it by path and monkeypatch
          _resolve_run_dirs, RUN_ROOT and FORCE. Text pins (test_pass_safety):
          PRIMARY_YEAR is a literal 2024; "_ctx.is_primary and PRIMARY_YEAR not
          in YEARS"; "fiar_level_valid" and "refusing to compute a LEVEL
          statistic"; no load_sibling of 04; require_primary_run before the Tee
          in __main__. Table 04's main_limitation is byte-checked against the
          baseline (test_sq1_core).
REGISTER  D1; D2; D-CU; X-025; PASS-1; A8.2; A8.4; CL-2
"""

# =============================================================
# 1  IMPORTS AND CONFIGURATION
# =============================================================
import argparse
import contextlib
import os
import sys
import time
from collections.abc import Sequence

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import duckdb
import numpy as np
import pandas as pd

import core_io
from config import (
    EXCLUDE_CANCELLED_AT_SNAPSHOT,
    IN_FORCE_MODE,
    IN_FORCE_SNAPSHOT_MONTH_DAY,
    MIN_POLICIES_PER_TRACT,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
)

# YEARS and RUN_ROOT come from the run context (core_io). 09 is primary-only
# (core_io.PRIMARY_ONLY_STAGES; main() calls require_primary_run), so whenever it
# runs they equal config.YEARS and the repository root (core_io.repo_root()).
YEARS = list(core_io.run_context().years)
RUN_ROOT: str = core_io.run_root()
# The project's one Census-geography harmonisation: the policy-level record
# renames the policies' Connecticut tract codes exactly as 07 renamed the tract
# keys it is joined to (F-137).
import core_geo
import core_stats
import labels as GL  # noqa: E402
import nfip_universes

# --- the shared SQ1 library is a NORMAL import: it carries no pipeline number,
#     because a library has no position in the stage ordering. ---
import sq1_core as core
from core_stats import B19001_COLS, B19001_MIDPOINTS

# --- 07_acs_nfip_match IS a numbered pipeline stage, so it keeps its position in
#     the ordering and must still be imported BY FILE PATH ("07_acs_nfip_match" is
#     not a valid import identifier). It guards its module-level code, so this
#     executes no analysis, prints nothing and writes nothing. ---
_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_acsnfip_match")

# --- constants ------------------------------------------------
ANALYSIS_NAME: str = "SQ1 primary — post-RR 2.0 FIAR distribution and benchmark comparison"

RESEARCH_QUESTION: str = (
    f"What is the post-RR 2.0 distribution of household flood-insurance burden, "
    f"the {GL.label('FIAR', False)}, across U.S. census tracts under fully "
    f"implemented risk-based pricing, and how does it compare to pre-reform "
    f"benchmarks?")

HYPOTHESIS: str = (
    "H1 (directional): fully implemented risk-based pricing is associated with "
    "a FIAR above the pre-reform literature benchmark (CBO 2017).")

# The one-line pointer the primary console prints instead of carrying the
# supplementary mean-premium comparison itself.
APPENDIX_POINTER: str = (
    f"A supplementary {GL.label('premium_mean', False)} comparison with the 1% value "
    "reported by "
    "Choi et al. (2024) is provided by src/09d_benchmark_appendix.py.")

# H1 is a statement about ONE cross-section, and WHICH one is a design decision
# (docs/preregistration_sq1.md), not a consequence of whatever YEARS happens to
# hold. It is a literal, not max(YEARS), so no YEARS configuration can re-point
# it.
PRIMARY_YEAR: int = 2024

_ctx = core_io.run_context()
if _ctx.is_primary and PRIMARY_YEAR not in YEARS:
    raise ValueError(
        f"PRIMARY_YEAR is pinned to {PRIMARY_YEAR} but the primary pass runs "
        f"YEARS={YEARS}. Either config.YEARS moved or the pin is stale; both "
        f"are author decisions, not things this stage may resolve.")
CONTEXT_YEAR: int = min(YEARS)      # context only, never the H1 year

# Inference settings.
BOOTSTRAP_UNIT: str = "county (complete 5-digit FIPS blocks)"
N_BOOT: int = 2_000                 # replicates for the primary 95% CI
RANDOM_SEED: int = 42               # affects intervals, never point estimates
MIN_VALID_DRAW_SHARE: float = 0.99  # fail loudly below this share of finite draws

# The share of policies that must be RR 2.0-rated before a year may be called
# "fully implemented". What each year actually measures is NOT recorded here: it
# depends on the counting unit (an annual window retains legacy-rated terms that
# expire early in the year; a point-in-time snapshot does not), so a hardcoded
# share goes stale the moment the in-force definition changes. The measured value
# is in table 01, and every phrase describing a year is generated from it by
# sq1_core.rr2_year_description.
RR2_FULL_IMPLEMENTATION_THRESHOLD: float = 0.999

# Why NO year in this dataset can serve as a pre-reform counterfactual. This is a
# fact about the SAMPLE, not about any year's measured RR 2.0 share, so it holds
# under either counting unit. Filter 1 in 03_nfip_filters_applied.py keeps only
# policy effective dates from 2022 onwards (POLICY_EFFECTIVE_DATE_MIN_YEAR =
# ANALYSIS_YEAR_MIN - 1 = 2022), and RR 2.0 applied to renewals from 1 April 2022.
NO_PRE_REFORM_YEAR_REASON: str = (
    "the dataset contains no pre-RR 2.0 year at all: Filter 1 in "
    "03_nfip_filters_applied.py removes policy effective dates before 2022, and "
    "RR 2.0 applied to renewals from April 2022, so no analysis year in this "
    "project can serve as a pre-reform counterfactual")

# B19001 income-bracket dollar midpoints (USD) for FIAR_k. No stage under src/
# or scripts/ reads a FIAR_<bracket> column; the ratios remain part of the
# shared fiar_tract schema, so they are produced here with the rest of the FIAR
# calculation. Open-ended brackets: < $10,000 -> 5,000; $200,000+ -> 250,000 --
# both are midpoint ASSUMPTIONS, not published figures. B19001_MIDPOINTS
# and B19001_COLS come from core_stats (imported above), where the midpoints
# are defined and the column list is their key order. That order is what fixes
# the column order of the shared fiar_tract file.
FIAR_K_COLS: list[str] = [f"FIAR_{c}" for c in B19001_COLS]       # derived

# BLS CPI-U annual averages, for the real-terms premium context. NOT hardcoded:
# the values live in data/reference/cpi_u_reference.csv with their series ID,
# geography, seasonal-adjustment status, source URL and retrieval date, and are
# read and validated by core_io.load_cpi_u() inside main(). The table is passed
# to the functions that need it rather than held as a module global, so this
# module still reads no file at import and no caller can deflate with a table
# nothing validated. 09b's ROB1b reads the SAME file through the same loader:
# two copies of a deflator are two things that can drift, and a robustness check
# deflating differently from the analysis it checks would report the difference
# as a finding.

# The snapshot date at which the CBO PREMIUM comparison is additionally computed.
# CBO's data snapshot is 31 August 2016 (Box 3, p. 20); this project's primary
# snapshot is 31 December. The within-year median premium was measured to move
# 13-15% between June and December (03b_counting_unit_A_window_vs_snapshot.csv),
# so a calendar-day mismatch would inject roughly 7 percentage points into an
# eight-year comparison. This date is used ONLY for the premium comparison; it
# changes no sample, no ratio and no verdict.

# Preregistered in docs/preregistration_sq1.md A8.4: §2's 31 December snapshot
# stands unchanged for the FIAR distribution, the band comparison and the H1
# verdict; 31 August applies to the premium comparison alone, which is reported
# at both dates.
CBO_ALIGNED_SNAPSHOT_MONTH_DAY: str = "08-31"

# Statutory maximum NFIP building coverage for a single-family dwelling
# (42 U.S.C. 4013; $250,000 since 1994, never indexed). Reported as a share of
# policies AT the limit rather than assumed: a sample whose median policy sits
# on the cap has an almost degenerate coverage distribution, which is what makes
# its premium-to-income ratios comparable across tracts at all.
NFIP_BUILDING_COVERAGE_LIMIT: float = float(nfip_universes.NFIP_MAX_BUILDING_COVERAGE_USD)

# Every ACS margin of error is published at the 90% confidence level, so the
# standard error is MOE / 1.645. Same constant 05_acs_quality_check.py uses.
ACS_MOE_Z_90: float = 1.645

# --- income basis (which ACS median is the FIAR denominator) ---
# ONE run resolves exactly ONE basis and writes exactly ONE tract file. There is
# deliberately no multi-basis loop: a script that writes another basis's data
# file is a second owner of that artefact, and two owners of one artefact is how
# a stale file survives a re-run of the script that was supposed to replace it.
#
# Neither the basis DEFINITION nor the output TREE is restated here:
#   definition -> 07_acs_nfip_match.INCOME_DEFINITIONS, via core.basis_spec()
#   output tree -> core.basis_paths()
# so adding a basis is one edit in 07 plus one entry in core's _BASIS_TREE.
#
#   B19013        median_hh_income, all households (B19013_001E) - the DEFAULT,
#                 and the basis every downstream script reads
#   B25119_owner  median_hh_income_owner, owner-occupied units (B25119_002E)
#
# Running the other basis is a second invocation: a second data file and a
# second set of tables, never a second H1 verdict, because the verdict belongs to
# whichever basis the thesis reports.
INCOME_BASIS_CHOICES: tuple[str, ...] = core.INCOME_BASIS_CHOICES
DEFAULT_INCOME_BASIS: str = core.INCOME_BASIS_DEFAULT

# --- input filenames (relative to PROCESSED_DATA_DIR) ---
# Read from core so 09, 09b, 09c, 09d and 09e cannot disagree about what a
# tract file for a given basis is called.
MATCHED_TRACT_FILENAME_TMPL      = core.MATCHED_TRACT_FILENAME_TMPL
FIAR_SAMPLE_COUNTS_FILENAME_TMPL = core.FIAR_SAMPLE_COUNTS_FILENAME_TMPL
UNMATCHED_TRACTS_FILENAME_TMPL   = core.UNMATCHED_TRACTS_FILENAME_TMPL
FIAR_TRACT_FILENAME_TMPL         = core.FIAR_TRACT_FILENAME_TMPL
NFIP_ANALYSIS_FILENAME           = core_io.NFIP_ANALYSIS_FILENAME

# The stage whose outputs the matched tract files are, and its manifest: a
# producer-input check re-hashes the files that manifest lists under /inputs and
# refuses when any has changed since that stage ran
# (core_io.assert_producer_inputs_current).
MATCH_STAGE_SCRIPT: str = "07_acs_nfip_match.py"
MATCH_STAGE_MANIFEST_PATH: str = _MATCH.OUT_MANIFEST

# --- the resolved basis and its output tree ---
# Module-level so the reporting and output functions can read them without every
# signature growing two parameters. Initialised to the default basis so that an
# import (by a test) always sees a coherent pair, and
# re-resolved by set_income_basis() before main() does any work.
BASIS: core.BasisSpec = core.basis_spec(DEFAULT_INCOME_BASIS, _MATCH.INCOME_DEFINITIONS)
PATHS: core.BasisPaths = core.basis_paths(DEFAULT_INCOME_BASIS)


def set_income_basis(basis: str) -> None:
    """Resolve *basis* for this run: its definition (from 07) and its output
    tree (from core). Must be called before main(); calling it twice in one
    process is safe and simply re-resolves."""
    global BASIS, PATHS, SAMPLE_DEFINITION  # noqa: PLW0603 - module state set once by main()
    BASIS = core.basis_spec(basis, _MATCH.INCOME_DEFINITIONS)
    PATHS = core.basis_paths(basis)
    SAMPLE_DEFINITION = _sample_definition(BASIS)

OUT_AUDIT       = core_io.SQ1_AUDIT_TABLE
OUT_DISTRIB     = f"02_fiar_distribution_{PRIMARY_YEAR}.csv"
OUT_BENCHMARK   = f"03_benchmark_comparison_{PRIMARY_YEAR}.csv"
OUT_H1          = f"04_h1_summary_{PRIMARY_YEAR}.csv"
OUT_CONTEXT     = f"05_context_change_{CONTEXT_YEAR}_{PRIMARY_YEAR}.csv"
OUT_PERCENTILES = core_io.SQ1_PERCENTILES_TABLE
OUT_BAND        = f"07_burden_band_comparison_{PRIMARY_YEAR}.csv"

# Illustrative / diagnostic outputs.
OUT_TOP_FIAR    = f"top_fiar_tracts_{PRIMARY_YEAR}.csv"
OUT_TOP_PREMIUM = f"top_premium_tracts_{PRIMARY_YEAR}.csv"
OUT_TOP_NOFLOOR = f"top_fiar_tracts_{PRIMARY_YEAR}_no_policy_floor_UNSTABLE.csv"
OUT_ATTRITION   = "sample_attrition_reconciliation.csv"
OUT_INCOME_MOE  = "income_denominator_precision.csv"
# The income-weighting replication (CBO 2017, p. 2). A DIAGNOSTIC: it replicates
# a pattern CBO reports, on this project's sample, and states no conclusion.
OUT_INCOME_WEIGHTING = "income_weighting_replication.csv"
TOP_N: int = 10

# The sample definition's ONE text is sq1_core.sample_definition (F-115, CL-4.12);
# 09d reads the same function. This stage passes its config.
def _sample_definition(spec: core.BasisSpec) -> str:
    return core.sample_definition(
        spec, min_policies=MIN_POLICIES_PER_TRACT, in_force_mode=IN_FORCE_MODE,
        snapshot_month_day=IN_FORCE_SNAPSHOT_MONTH_DAY,
        exclude_cancelled=EXCLUDE_CANCELLED_AT_SNAPSHOT)


# Recomputed by set_income_basis(): the sample definition names the ACS table and
# the denominator it was matched to, both of which are basis-dependent.
SAMPLE_DEFINITION: str = _sample_definition(BASIS)

REPORT_MODES = ("summary", "full", "debug")

# Set from --allow-dirty before main() runs. A run refuses to start
# on a dirty working tree unless this is True; the manifest records both.
ALLOW_DIRTY: bool = False

# Set from --force before main() runs. The producer-input check refuses to start
# when 07's manifest records an input that has since changed
# unless this is True; the manifest records what was overridden under
# stale_inputs_overridden.
FORCE: bool = False


# --- console logging -----------------------------------------
# The console tee (core_io.Tee), under the name __main__ uses.
_Tee = core_io.Tee


# =============================================================
# 2  INPUTS AND THE FIAR TRACT FILE
# =============================================================
# Sections 2-9 are COMPUTATION: no printing, no file writing.

def load_matched_tracts(proc_dir: str, year: int, basis: str) -> pd.DataFrame:
    """Read one matched tract file from 07_acs_nfip_match.py, for one income
    basis, and normalise the FIPS key. No FIAR is computed here.

    *proc_dir* is the run's data/processed, *year* the analysis year, *basis*
    the income basis. Returns the tract frame with fips11 as a padded string."""
    path = os.path.join(
        proc_dir, MATCHED_TRACT_FILENAME_TMPL.format(basis=basis, year=year))
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing input {path}. Run 07_acs_nfip_match.py before 09_SQ1_national.py.")
    df = pd.read_parquet(path)
    # The level-validity flag travels IN the file (07 writes it), so this stage
    # needs no second opinion about which ACS vintage answers for which year —
    # and no sibling other than 07 loaded by path (tests/test_pass_safety.py
    # asserts 04 is not). A year whose denominator is a REUSED vintage has no
    # valid level statistic, and every table this stage writes is a level.
    if "fiar_level_valid" in df.columns and not bool(df["fiar_level_valid"].all()):
        raise SystemExit(
            f"refusing to compute a LEVEL statistic for {year}: "
            f"{os.path.basename(path)} is marked fiar_level_valid=False, i.e. "
            f"its income denominator is a reused ACS vintage. That is "
            f"admissible for CHANGE outcomes only "
            f"(docs/decisions_sq2.md, D-G item 3).")
    df["fips11"] = df["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    return df


def build_fiar_tract(df_matched: pd.DataFrame) -> pd.DataFrame:
    """Add the FIAR ratios (via the canonical sq1_core implementation) and put
    the columns in the order every downstream consumer expects. The resulting
    schema is the SHARED contract with 10/11/13/14 and must not change.

    FIAR_mean is written here even though the primary SQ1 tables do not report
    it: 09b, 09d_benchmark_appendix.py and 13_figures read it, and this is the
    only stage that writes it into the shared fiar_tract file.

    The counting_unit column travels from 07_acs_nfip_match.aggregate_year through
    the matched file into this one (it lands among the trailing extra columns, so
    the established column order is unchanged). Every consumer of
    fiar_tract_{basis}_{year}.parquet can therefore read what n_policies counts instead
    of inferring it."""
    df = core.compute_fiar_ratios(df_matched, B19001_MIDPOINTS)
    if "counting_unit" not in df.columns:
        raise ValueError(
            "matched tract file carries no counting_unit column — it was produced "
            "by a pre-correction 07_acs_nfip_match.py. Re-run 07 before 09, so that "
            "the counting unit of the analysis sample is recorded rather than assumed.")
    static_cols = [
        "fips11", "state_fips", "propertyState", "analysis_year",
        "n_policies", "mean_premium", "median_premium", "share_with_contents",
        "share_RR2", "median_hh_income", core.FIAR_DEF_CBO, core.FIAR_DEF_MEAN,
    ]
    bracket_cols = B19001_COLS + ["hh_total"]
    ordered = static_cols + FIAR_K_COLS + bracket_cols
    extra = [c for c in df.columns if c not in ordered]
    return df[[c for c in ordered if c in df.columns] + extra]


# =============================================================
# 3  TABLE 01 - SAMPLE AND RR 2.0 AUDIT
# =============================================================

def build_sample_audit(
    df_fiar_by_year: dict[int, pd.DataFrame],
    df_counts: pd.DataFrame | None,
    df_unmatched: pd.DataFrame | None,
) -> pd.DataFrame:
    """
    The sample + RR 2.0 implementation audit (primary table 01).

    Every quantity is MEASURED from the retained data or reconciled from
    07_acs_nfip_match.py's own attrition record; nothing is asserted. In
    particular share_policies_rr2 is what licenses (or refuses) the phrase
    "fully implemented" for a given year.

    *df_fiar_by_year* maps each year to its retained FIAR frame;
    *df_counts* and *df_unmatched* are 07's sample counts and unmatched-tract
    table (None when absent). Returns table 01, one row per year.
    """
    rows: list[dict[str, object]] = []
    for year in sorted(df_fiar_by_year):
        df = df_fiar_by_year[year]
        core.validate_fiar_frame(df, f"fiar_tract_{year}")

        rec = core.rr2_audit(df, year, SAMPLE_DEFINITION)
        rec["min_policies_floor"] = MIN_POLICIES_PER_TRACT
        rec["fiar_cbo_formula"]   = core.fiar_formula(core.FIAR_DEF_CBO, BASIS)
        rec["n_counties"]         = int(pd.Series(core.county_codes(df["fips11"])).nunique())
        rec["year_description"]   = core.rr2_year_description(
            rec, RR2_FULL_IMPLEMENTATION_THRESHOLD)
        rec["is_primary_h1_year"] = (year == PRIMARY_YEAR)

        # UNKNOWN is pd.NA, never -1. A count column whose "unknown" marker is a
        # number is a column with two meanings in one dtype, and -1 in particular
        # collides with build_attrition_table's use of negative values to mean
        # "removed". value_status says which of the two a row is, so no reader
        # has to infer it from a magic value.
        if df_counts is not None and year in df_counts.index:
            rec["n_tracts_in_force_raw"]   = int(df_counts.loc[year, "n_tracts_raw"])
            rec["n_policies_in_force_raw"] = int(df_counts.loc[year, "n_policies_raw"])
            rec["raw_in_force_totals_status"] = "measured"
        else:
            rec["n_tracts_in_force_raw"]   = pd.NA
            rec["n_policies_in_force_raw"] = pd.NA
            rec["raw_in_force_totals_status"] = "unavailable"

        # ACS match rate and vintage rescue, reconciled from 07's unmatched log.
        # Tracts that reached the ACS join = retained + unmatched-and-not-rescued.
        if df_unmatched is not None:
            u = df_unmatched[df_unmatched["year"] == year]
            n_rescued  = int((u["category"] == "vintage_rescued").sum())
            n_dropped  = int((u["category"] != "vintage_rescued").sum())
            n_entering = int(rec["n_tracts"]) + n_dropped          # type: ignore[arg-type]
            rec["n_tracts_entering_acs_join"] = n_entering
            rec["n_tracts_dropped_no_acs"]    = n_dropped
            rec["acs_match_rate"] = (  # type: ignore[operator]
        rec["n_tracts"] / n_entering if n_entering else float("nan"))
            rec["n_tracts_vintage_rescued"]   = n_rescued
            rec["share_tracts_vintage_rescued"] = (  # type: ignore[operator]
        n_rescued / rec["n_tracts"] if rec["n_tracts"] else float("nan"))
            if rec["raw_in_force_totals_status"] == "measured":
                rec["n_tracts_removed_by_policy_floor"] = (
                    int(rec["n_tracts_in_force_raw"]) - n_entering)  # type: ignore[arg-type]
            else:
                rec["n_tracts_removed_by_policy_floor"] = pd.NA
        rows.append(rec)

    return pd.DataFrame(rows)


# =============================================================
# 4  TABLE 02 - THE FIAR DISTRIBUTION
# =============================================================
# INFERENCE. 95% percentile confidence intervals from a bootstrap that
# resamples COMPLETE COUNTIES (the county count is n_counties in table 01),
# not individual tracts. Premiums are strongly correlated within a county
# (flood zone, rate class, WYO carrier), so an i.i.d. tract bootstrap
# understates the interval. The benchmark is treated as a FIXED constant
# because the source publishes no sampling uncertainty for it - stated as a
# limitation in every output. NO p-value is reported: an ordinary bootstrap
# is centred on the observed estimate rather than on the null, so the
# proportion of draws below the benchmark is not a valid hypothesis-test
# p-value.

def _distribution_vector(
    values: np.ndarray,
    weights: np.ndarray,
    names: Sequence[str],
) -> tuple[float, ...]:
    """Every statistic of the distribution table, as ONE vector in a fixed order.

    Exists so a single bootstrap replicate produces all of them together. If each
    statistic were resampled separately, the P50 interval and the P90 interval
    would come from different draws, and no statement combining them (P90/P50, or
    "the IQR of the same distribution whose median is X") would be coherent.
    """
    stats = core.distribution_stats(values, weights)
    return tuple(float(stats[n]) for n in names)


def _distribution_interval(
    counties: np.ndarray, values: np.ndarray, w: np.ndarray, names: list[str],
    weighting: str, year: int, n_boot: int, seed: int,
) -> tuple[np.ndarray, int]:
    """ONE shared county-block resample for every statistic of one weighting: the draws
    and how many of them were finite."""
    # w is bound as a default so the closure cannot pick up the NEXT
    # weighting's array if this loop is ever made lazy.
    boot = core.county_block_bootstrap(
        counties,
        lambda idx, w=w: _distribution_vector(values[idx], w[idx], names),
        n_boot, seed)
    n_valid = core.valid_draws(boot)
    if n_valid < MIN_VALID_DRAW_SHARE * n_boot:
        raise ValueError(
            f"[distribution {weighting} {year}] only {n_valid:,}/{n_boot:,} "
            f"bootstrap draws were finite (minimum {MIN_VALID_DRAW_SHARE:.0%}) "
            "- refusing to report intervals.")
    return boot, n_valid


def _distribution_row(
    year: int, definition: str, weighting: str, name: str, est: float, ci_lo: float,
    ci_hi: float, is_ratio: bool, share_stats: set[str], n_tracts: int, n_policies: int,
    n_boot: int, n_valid: int, seed: int,
) -> dict[str, object]:
    """One row of table 02, in column order."""
    return {
        "year": year,
        "fiar_definition": definition,
        "fiar_formula": core.fiar_formula(definition, BASIS),
        "weighting": weighting,
        "weighting_interpretation": core.WEIGHTING_INTERPRETATION[weighting],
        "statistic": name,
        "estimate": est,
        # percent form only where the statistic IS a share of income
        # or a share of the sample; a ratio-of-percentiles has none.
        "estimate_percent": (
            float("nan") if is_ratio else 100.0 * est),
        "ci_low": ci_lo,
        "ci_high": ci_hi,
        "ci_low_percent": float("nan") if is_ratio else 100.0 * ci_lo,
        "ci_high_percent": float("nan") if is_ratio else 100.0 * ci_hi,
        "unit": ("ratio of percentiles" if is_ratio
                 else "share of sample" if name in share_stats
                 else "share of household income"),
        "n_tracts": n_tracts,
        "n_policies": n_policies,
        "sample_definition": SAMPLE_DEFINITION,
        "ci_level": 95.0,
        "bootstrap_unit": BOOTSTRAP_UNIT,
        "bootstrap_draws": n_boot,
        "valid_draws": n_valid,
        "seed": seed,
        "shared_resample": (
            "every statistic under this weighting comes from ONE "
            "resample, so the intervals are mutually coherent"),
    }


def build_distribution_table(
    df: pd.DataFrame,
    year: int,
    n_boot: int = N_BOOT,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    The national FIAR distribution (primary table 02), tidy: ONE ROW PER
    STATISTIC, each row self-describing its FIAR definition, weighting, sample
    and counts, so no row can be read under the wrong estimand.

    Both weighting estimands are reported, and they are NOT the same quantity:

      equal_tract   each retained tract counts once -> the burden of the
                    typical retained insured census tract
      policy_count  each tract counts in proportion to its in-force policy
                    count -> the burden of the tract in which a typical
                    retained policy is located

    ONE FIAR definition only: FIAR_median, the CBO analog, reported in full
    under both weightings. The mean-premium ratio FIAR_mean is not reported
    here; its distribution belongs entirely to the appendix
    (09d_benchmark_appendix.py, table a03), so this table carries a single
    definition and cannot be read as offering two competing headline measures.

    Estimates are stored as DECIMAL RATIOS in `estimate`; `estimate_percent`
    carries the same number as a percentage of household income for reading.
    Ratio statistics (P90/P50, P95/P50) have no percent form.

    INFERENCE. EVERY statistic carries a 95% county-block bootstrap interval —
    the percentiles, the IQR, both percentile ratios and both exceedance shares.
    Reporting the benchmark comparison with an interval and the distribution that
    surrounds it as bare point estimates invited exactly one reading: that the
    spread was known more precisely than the centre.

    ONE SHARED RESAMPLE PER WEIGHTING. Within a weighting, every statistic is
    computed on the same drawn counties in the same replicate, so the intervals
    are mutually coherent rather than a set of independently drawn ones. The
    interval columns use the same names as table 03 (ci_low, ci_high, ci_level,
    bootstrap_unit, bootstrap_draws, valid_draws, seed), so the two tables are
    read the same way.

    *df* is the year's FIAR frame, *year* the analysis year, *n_boot* and
    *seed* the county-block bootstrap. Returns table 02, one row per statistic and
    weighting.
    """
    n_tracts   = int(len(df))
    n_policies = int(df["n_policies"].sum())
    counties = core.county_codes(df["fips11"])
    weights = {
        core.WEIGHT_EQUAL:  core.equal_weights(n_tracts),
        core.WEIGHT_POLICY: df["n_policies"].to_numpy(dtype=float),
    }
    ratio_stats = {"p90_p50", "p95_p50"}
    share_stats = set(core.share_above_keys())

    rows: list[dict[str, object]] = []
    for definition in (core.FIAR_DEF_CBO,):
        values = df[definition].to_numpy(dtype=float)
        for weighting, w in weights.items():
            stats = core.distribution_stats(values, w)
            names = [k for k in stats if k not in ("n_obs", "sum_weights")]

            boot, n_valid = _distribution_interval(
                counties, values, w, names, weighting, year, n_boot, seed)

            for col, name in enumerate(names):
                est = stats[name]
                ci_lo, ci_hi = core.percentile_ci(boot[:, col], 95.0)
                is_ratio = name in ratio_stats
                rows.append(_distribution_row(
                    year, definition, weighting, name, est, ci_lo, ci_hi, is_ratio,
                    share_stats, n_tracts, n_policies, n_boot, n_valid, seed))
    return pd.DataFrame(rows)


# =============================================================
# 5  TABLE 03 - BENCHMARK COMPARISON
# =============================================================
# BENCHMARK DESIGN. CBO (2017) is the single benchmark of this analysis and the
# only input to the H1 verdict. Comparability is a "close analog", and what that
# phrase covers is held in three separate categories so that no item appears in
# two of them:
#
#   DOCUMENTED FROM THE SOURCE. The report has been read, so CBO's universe, its
#     minimum-policy floor of 25, its income concept, its denominator population
#     and its counting unit (policies in effect on 2016-08-31, a point-in-time
#     snapshot) are all recorded facts. They are held once as the Box 3 constants
#     in sq1_core and stated in table 03.
#   DIFFERENT HERE, AND KNOWN TO BE. Two, both documented on each side rather than
#     unknown. (i) The DENOMINATOR POPULATION: CBO divides by the median income of
#     households in single-family residences, DERIVED from the 2010-2014 ACS
#     rather than taken from a published table, so it cannot be reconstructed and
#     this analysis divides by the all-household ACS median instead. The direction
#     is known - this project's ratio is inflated relative to CBO's - so a reported
#     difference reads as an upper bound on the true one. This is the single
#     difference that cannot be closed. (ii) The FLOOR: min-10 here against CBO's
#     25, a deliberate choice, with the CBO-aligned floor carried as a sensitivity
#     in ROB 3. The COUNTING UNIT is NOT on this list: CBO counts policies in
#     effect on one date and so does this analysis, and only the date differs.
#   UNKNOWN ABOUT THE SOURCE. CBO publishes no sampling uncertainty for the 0.8%,
#     so the benchmark enters as a fixed constant and every interval reported here
#     covers this study's estimate alone.
#
# MEDIAN COVERAGE. The comparison is a premium-to-income ratio, so it is only
# readable if the amount of insurance behind the premium is known: a higher
# ratio means something different when it buys more cover. Table 03 therefore
# carries the retained sample's policy-level median building coverage, its
# median building+contents coverage, and the share of policies sitting at the
# $250,000 statutory single-family building limit.
#
# TWO COMPARISONS WITHOUT THE INCOME DENOMINATOR. Table 03 also sets this
# sample's policy-level median PREMIUM against CBO's $450 for primary
# single-family non-condominium policies, and its median COVERAGE against CBO's
# $280,000 (both p. 19). Neither uses the income denominator, so neither carries
# the gap that keeps the ratio comparison a close analog. The premium comparison
# is reported nominal and real - CBO's 2016 dollars restated with the CPI-U
# reference table - and at two snapshot dates: this project's primary
# 31 December and CBO's 31 August, the latter marked as the aligned one because
# the within-year median premium moves 13-15% between June and December. The
# coverage comparison is nominal only: the statutory building limit is a nominal
# cap that has never been indexed. Each carries its limitations as a column.
#
# The mean-premium comparison, Choi et al. (2024), is APPENDIX-ONLY, in
# 09d_benchmark_appendix.py: correspondence with that study's authors
# established that their design differs structurally from this project's
# (non-SFHA focus, a different premium field), so it cannot bear inferential
# weight and cannot reach the H1 verdict. FIAR_mean is still computed and
# written to the shared tract files, because the appendix and other downstream
# analyses read it - it simply has no primary-table role.

def _equal_weighted_median(values: np.ndarray) -> float:
    """The benchmark-aligned aggregate: the equally-weighted median across
    tracts.

    WHY EQUAL AND NOT POLICY WEIGHTING. Box 3 (p. 20) does record a policy
    weighting, but for a different quantity — the comparison of NFIP household
    income against all single-family households. The premium-to-income RATIO,
    which is where the 0.8% headline comes from, is described as computed per
    tract with no weighting stated. See core.CBO_AGGREGATION_JUSTIFICATION."""
    return core_stats.weighted_quantiles(values, core.equal_weights(len(values)), [50])[0]


def _pct_diff_vs(project: object, reference: float) -> object:
    if project is pd.NA or not reference:
        return pd.NA if project is pd.NA else float("nan")
    return 100.0 * (float(project) / reference - 1.0)


def _cbo_premium_keys(
    year: int,
    cpi_u: dict[int, float],
    deflator_year: int,
    cbo_premium_nominal: float,
    cbo_premium_real: float,
    deflator: float,
    project_1231: object,
    project_0831: object,
    aligned_available: bool,
) -> dict[str, object]:
    """The PREMIUM keys of build_cbo_premium_and_coverage_comparison, in column order."""
    return {
        # ---------- premium comparison ----------
        "cbo_premium_benchmark_usd": cbo_premium_nominal,
        "cbo_premium_benchmark_universe": (
            f"primary single-family non-condominium, "
            f"{100 * core.CBO_UNIVERSE_SHARE_PRIMARY_SF_NONCONDO:.0f}% of residential "
            f"policies"),
        "cbo_premium_benchmark_data_date": core.CBO_DATA_SNAPSHOT,
        "cbo_premium_benchmark_source": core.CBO_SOURCE_PREMIUMS,
        "cbo_premium_benchmark_real_usd": cbo_premium_real,
        "premium_deflator_source": core_io.CPI_U_REFERENCE_PATH.replace(os.sep, "/"),
        "premium_deflator_series_id": core_io.CPI_U_SERIES_ID,
        "premium_deflator_from_year": deflator_year,
        "premium_deflator_to_year": year,
        "premium_deflator": deflator,
        "cpi_u_benchmark_year": cpi_u.get(deflator_year, float("nan")),
        "cpi_u_analysis_year": cpi_u.get(year, float("nan")),

        # The project's own median at BOTH dates.
        "project_median_premium_primary_snapshot_usd": project_1231,
        "project_median_premium_primary_snapshot_date":
            _MATCH.in_force_snapshot_date(year),
        "project_median_premium_cbo_aligned_usd": project_0831,
        "project_median_premium_cbo_aligned_date":
            (f"{year}-{CBO_ALIGNED_SNAPSHOT_MONTH_DAY}" if aligned_available else pd.NA),
        "premium_comparison_aligned_snapshot":
            (CBO_ALIGNED_SNAPSHOT_MONTH_DAY if aligned_available else pd.NA),
        "premium_comparison_aligned_available": aligned_available,
        "premium_comparison_aligned_unavailable_reason": (
            "" if aligned_available else
            f"IN_FORCE_MODE = {IN_FORCE_MODE!r}: the counting unit is an overlap "
            f"condition over the whole calendar year, so there is no snapshot date "
            f"to align and a CBO-aligned median premium is not a quantity this mode "
            f"can produce"),

        "premium_difference_nominal_percent_primary_snapshot":
            _pct_diff_vs(project_1231, cbo_premium_nominal),
        "premium_difference_real_percent_primary_snapshot":
            _pct_diff_vs(project_1231, cbo_premium_real),
        "premium_difference_nominal_percent_cbo_aligned":
            _pct_diff_vs(project_0831, cbo_premium_nominal),
        "premium_difference_real_percent_cbo_aligned":
            _pct_diff_vs(project_0831, cbo_premium_real),

        "premium_comparison_limitations": (
            "this project additionally excludes manufactured homes, caps contents "
            "coverage at $100,000 and excludes one deductible code; whether CBO's "
            "group includes manufactured homes is not documented in the source. "
            f"Premium components are only partially aligned: "
            f"{core.CBO_PREMIUM_COMPONENT_ALIGNMENT}"),
        "premium_comparison_snapshot_note": (
            (f"reported at both {_MATCH.in_force_snapshot_date(year)} (this "
             f"project's primary snapshot) and {year}-"
             f"{CBO_ALIGNED_SNAPSHOT_MONTH_DAY} (CBO's snapshot date, and the "
             f"CBO-aligned figure). Only the date moves between the two; the "
             f"sample, the cancellation rule and the retained tracts do not")
            if aligned_available else
            (f"reported at the counting unit's own definition only. There is no "
             f"CBO-aligned figure under IN_FORCE_MODE = {IN_FORCE_MODE!r}, "
             f"because that mode has no snapshot date to align")),
    }


def _cbo_coverage_keys(project_coverage: float, cbo_coverage: float) -> dict[str, object]:
    """The COVERAGE keys of build_cbo_premium_and_coverage_comparison, in column order."""
    return {
        # ---------- coverage comparison ----------
        "cbo_coverage_benchmark_usd": cbo_coverage,
        "cbo_coverage_benchmark_source": core.CBO_SOURCE_PREMIUMS,
        "project_median_total_coverage_usd": project_coverage,
        "coverage_difference_nominal_percent": _pct_diff_vs(project_coverage, cbo_coverage),
        "coverage_comparison_deflated": False,
        "coverage_comparison_deflation_reason": (
            f"NOMINAL ONLY. The ${NFIP_BUILDING_COVERAGE_LIMIT:,.0f} statutory "
            f"single-family building limit is a nominal cap that has never been "
            f"indexed, so this distribution is right-censored at a nominal number. "
            f"Deflating it would compare a censored quantity against a moving one"),
        "coverage_comparison_limitations": (
            "CBO's single-family non-condominium coverage figure covers PRIMARY AND "
            "NONPRIMARY residences together, while this project's sample is primary "
            "only. How CBO treated policies carrying no contents coverage is not "
            "documented; this project counts contents as zero when none was "
            "purchased, so its figure is a median TOTAL cover per policy rather than "
            "a median among buyers of contents cover"),
    }


def build_cbo_premium_and_coverage_comparison(
    year: int,
    coverage: dict[str, float],
    coverage_cbo_aligned: dict[str, float] | None,
    cpi_u: dict[int, float],
) -> dict[str, object]:
    """
    Two comparisons against CBO that do NOT involve the income denominator, and
    are therefore free of the one gap that keeps the ratio comparison a "close
    analog" rather than a replication: CBO's denominator population.

    PREMIUM (p. 19). CBO's median annual premium for PRIMARY single-family
    non-condominium policies is $450, on policies in effect 2016-08-31. The
    project analog is the policy-level median policyCost over the retained
    sample. Reported nominal AND real; real restates CBO's $450 in
    analysis-year dollars with the CPI-U annual averages, so the two figures are
    in the same dollars before they are differenced.

    AT TWO SNAPSHOT DATES, and 31 AUGUST is the aligned one. This project's
    primary snapshot is 31 December; CBO's is 31 August. The within-year median
    premium was measured to move 13-15% between June and December
    (03b_counting_unit_A_window_vs_snapshot.csv), so comparing a 31 December
    median against a 31 August one would inject roughly 7 percentage points of
    pure calendar-day mismatch into an eight-year comparison. Both dates are
    reported; only 31 August is marked as the CBO-aligned one. Nothing else about
    the sample changes with the date.

    COVERAGE (p. 19). CBO's median coverage, structure plus contents, for
    single-family non-condominium policies is $280,000. NOMINAL ONLY, and
    deliberately so: the $250,000 statutory building limit is a NOMINAL cap that
    has never been indexed, so deflating a distribution that is right-censored at
    a nominal number would compare a censored quantity against a moving one.

    Both comparisons carry their limitations as columns rather than as prose in a
    docstring, because the table outlives this file.

    *year* is the analysis year, *coverage* and *coverage_cbo_aligned* the
    policy-level records at 31 December and 31 August
    (policy_level_premium_and_coverage), *cpi_u* the CPI-U annual averages.
    Returns the comparison as one dict of columns.
    """
    deflator_year = core.CBO_BENCHMARK_YEAR
    cbo_premium_nominal = core.CBO_PREMIUM_PRIMARY_SF_NONCONDO
    # CBO's 2016 dollars restated in analysis-year dollars. deflate_to takes the
    # validated table; it returns NaN rather than guessing if a year is absent.
    # It lives in core_stats, the neutral numerical layer.
    cbo_premium_real = core_stats.deflate_to(cbo_premium_nominal, deflator_year, year, cpi_u)
    deflator = (cpi_u[year] / cpi_u[deflator_year]
                if year in cpi_u and deflator_year in cpi_u else float("nan"))

    project_1231 = coverage["policy_level_median_premium"]
    # None under IN_FORCE_MODE = "window": that mode has no snapshot date, so the
    # CBO-aligned figure does not exist and is reported as absent with a reason
    # rather than filled with a number that answers a different question.
    aligned_available = coverage_cbo_aligned is not None
    project_0831 = (coverage_cbo_aligned["policy_level_median_premium"]
                    if aligned_available else pd.NA)

    project_coverage = coverage["policy_level_median_total_coverage"]
    cbo_coverage = core.CBO_COVERAGE_SF_NONCONDO_TOTAL

    out: dict[str, object] = {
        **_cbo_premium_keys(year, cpi_u, deflator_year, cbo_premium_nominal,
                            cbo_premium_real, deflator, project_1231, project_0831,
                            aligned_available),
        **_cbo_coverage_keys(project_coverage, cbo_coverage),
    }
    for key in ("premium_comparison_limitations", "premium_comparison_snapshot_note",
                "coverage_comparison_deflation_reason", "coverage_comparison_limitations"):
        core.assert_no_prohibited_wording(str(out[key]), f"{key} {year}")
    return out


def _benchmark_specs() -> list[tuple]:
    """The benchmarks table 03 compares against: ONE, by design (see the caller)."""
    specs = [
        ("CBO", GL.label("bench_cbo"),
         core.CBO_BENCHMARK, core.CBO_BENCHMARK_YEAR, core.CBO_BENCHMARK_SOURCE,
         core.COMPARABILITY_CLOSE, "primary"),
    ]
    return specs


def _benchmark_coverage_context(year: int, med_building: float, med_total: float,
                                at_limit: float, with_contents: float) -> str:
    """The coverage-context sentence of table 03 (the caller screens its wording)."""
    coverage_context = (
        f"Median in-force building coverage in the retained {year} sample was "
        f"${med_building:,.0f} and median building+contents coverage "
        f"${med_total:,.0f}; {100 * at_limit:.1f}% of policies sat at the "
        f"${NFIP_BUILDING_COVERAGE_LIMIT:,.0f} statutory single-family building "
        f"limit and {100 * with_contents:.1f}% carried contents cover. Coverage in "
        f"this sample is therefore close to uniform and right-censored at the "
        f"limit, so differences in the ratio reflect price rather than how much "
        f"insurance was bought. CBO's median coverage for single-family "
        f"non-condominium policies is ${core.CBO_COVERAGE_SF_NONCONDO_TOTAL:,.0f} "
        f"({core.CBO_SOURCE_PREMIUMS}); the comparison is reported in the "
        f"coverage columns of this table with its two stated limitations.")
    return coverage_context


def _benchmark_interval(bid: str, year: int, counties: np.ndarray, values: np.ndarray,
                        n_boot: int, seed: int) -> tuple[int, float, float]:
    """County-block bootstrap of the equal-weighted median: (valid draws, 95% CI)."""
    boot = core.county_block_bootstrap(
        counties, lambda idx: _equal_weighted_median(values[idx]), n_boot, seed)
    n_valid = core.valid_draws(boot)
    if n_valid < MIN_VALID_DRAW_SHARE * n_boot:
        raise ValueError(
            f"[{bid} {year}] only {n_valid:,}/{n_boot:,} bootstrap draws were finite "
            f"(minimum {MIN_VALID_DRAW_SHARE:.0%}) - refusing to report an interval.")
    ci_lo, ci_hi = core.percentile_ci(boot, 95.0)
    return n_valid, ci_lo, ci_hi


def _benchmark_conclusion(year: int, bid: str, estimate: float, benchmark: float,
                          effects: dict[str, float], inside: bool,
                          n_boot: int = N_BOOT) -> str:
    """The conclusion sentence of one benchmark row (the caller screens its wording)."""
    conclusion = (
        f"The {year} {bid}-analog equally-weighted tract median was "
        f"{100 * estimate:.2f}%, which is "
        f"{effects['difference_percentage_points']:+.2f} {GL.PP}, or "
        f"{effects['relative_difference_percent']:+.1f}%, "
        f"{core.benchmark_direction(estimate, benchmark)} the "
        f"{100 * benchmark:.2f}% benchmark "
        f"({'benchmark inside' if inside else 'benchmark outside'} the "
        f"{GL.ci('county_block_bootstrap', n_draws=n_boot)}). "
        f"The benchmark describes policies in force on "
        f"{core.CBO_BENCHMARK_DATA_DATE}, published in "
        f"{core.CBO_BENCHMARK_PUBLICATION_YEAR}.")
    return conclusion


def _benchmark_estimate_keys(
    bid: str, label: str, byear: int, benchmark: float, source: str, role: str,
    definition: str, comparability: str, year: int, estimate: float,
    ci_lo: float, ci_hi: float, effects: dict[str, float], inside: bool,
    verdict: str, conclusion: str,
) -> dict[str, object]:
    """Table 03, first key block: the benchmark, the estimate, its interval, the verdict."""
    return {
        "benchmark_id": bid,
        "benchmark_label": label,
        # DATA year, not publication year: the compared policies were in
        # force on benchmark_data_date. The bibliographic citation in
        # benchmark_label and benchmark_source remains CBO (2017).
        "benchmark_year": byear,
        "benchmark_data_date": core.CBO_BENCHMARK_DATA_DATE,
        "benchmark_publication_year": core.CBO_BENCHMARK_PUBLICATION_YEAR,
        "benchmark_value": benchmark,
        "benchmark_source": source,
        "benchmark_role": role,
        "project_fiar_definition": definition,
        "project_fiar_formula": core.fiar_formula(definition, BASIS),
        "project_aggregation": "equally-weighted median across retained tracts",
        # WHY that aggregation, from the source rather than from its silence.
        "project_aggregation_justification": core.CBO_AGGREGATION_JUSTIFICATION,
        "project_sample": SAMPLE_DEFINITION,
        "comparability_status": comparability,
        "year": year,
        "estimate": estimate,
        "estimate_percent": 100.0 * estimate,
        "ci_low": ci_lo,
        "ci_high": ci_hi,
        "absolute_difference": effects["absolute_difference"],
        "difference_percentage_points": effects["difference_percentage_points"],
        "relative_difference_percent": effects["relative_difference_percent"],
        "benchmark_inside_ci": inside,
        "direction": core.benchmark_direction(estimate, benchmark),
        "inferential_status": core.benchmark_inferential_status(ci_lo, ci_hi, benchmark),
        "h1_verdict_this_benchmark": verdict,
        "conclusion": conclusion,
    }


def _benchmark_sample_keys(coverage: dict[str, float], med_building: float, med_total: float,
                           at_limit: float, with_contents: float,
                           coverage_context: str) -> dict[str, object]:
    """Table 03, second key block: what the compared sample buys."""
    return {
        # What the compared sample buys. Descriptive context for the ratio
        # above; no effect size, interval or verdict reads these.
        "sample_median_building_coverage": med_building,
        "sample_mean_building_coverage": coverage["policy_level_mean_building_coverage"],
        "sample_median_total_coverage": med_total,
        "sample_median_premium_policy_level": coverage["policy_level_median_premium"],
        "statutory_building_coverage_limit": NFIP_BUILDING_COVERAGE_LIMIT,
        "share_policies_at_building_limit": at_limit,
        "share_policies_with_contents": with_contents,
        "coverage_context": coverage_context,
    }


def _benchmark_run_keys(n_tracts: int, n_policies: int, n_boot: int, n_valid: int,
                        seed: int) -> dict[str, object]:
    """Table 03, last key block: sample size and bootstrap settings."""
    return {
        "n_tracts": n_tracts,
        "n_policies": n_policies,
        "bootstrap_unit": BOOTSTRAP_UNIT,
        "bootstrap_draws": n_boot,
        "valid_draws": n_valid,
        "seed": seed,
        "benchmark_uncertainty": "not available; benchmark treated as fixed",
    }


def build_benchmark_comparison(
    df: pd.DataFrame,
    year: int,
    coverage: dict[str, float],
    coverage_cbo_aligned: dict[str, float],
    cpi_u: dict[int, float],
    n_boot: int = N_BOOT,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    The benchmark comparison (primary table 03).

    ONE benchmark: CBO (2017). The project analog, its 95% county-block
    bootstrap interval, all three effect-size expressions, whether the fixed
    benchmark falls inside the interval, the direction, and an explicit
    comparability status. No p-value — see the module docstring.

    The benchmark-to-definition mapping is asserted, so the CBO benchmark can
    never be compared against FIAR_mean.

    *coverage* is the policy-level premium/coverage record for the SAME year and
    the SAME retained sample (policy_level_premium_and_coverage). Its coverage
    figures are carried here rather than left in the context table because a
    premium-to-income ratio is not interpretable without the amount of insurance
    behind it: the columns describe what the compared sample buys, and are
    descriptive only — they enter no effect size, no interval and no verdict.

    The table is a one-row table by design: the mean-premium comparison belongs
    to output/tables/sq1/appendix/ (09d_benchmark_appendix.py) and must not be
    added here, because a supplementary comparison sharing a table with the
    primary benchmark reads as a co-equal test of H1.

    *df*, *year*, *n_boot* and *seed* as for build_distribution_table;
    *coverage_cbo_aligned* and *cpi_u* feed build_cbo_premium_and_coverage_comparison.
    Returns table 03 as a one-row frame.
    """
    counties = core.county_codes(df["fips11"])
    n_tracts = int(len(df))
    n_policies = int(df["n_policies"].sum())

    med_building = coverage["policy_level_median_building_coverage"]
    med_total    = coverage["policy_level_median_total_coverage"]
    at_limit     = coverage["share_policies_at_building_limit"]
    with_contents = coverage["share_policies_with_contents"]
    coverage_context = _benchmark_coverage_context(
        year, med_building, med_total, at_limit, with_contents)
    core.assert_no_prohibited_wording(coverage_context, f"coverage context {year}")

    specs = _benchmark_specs()

    rows: list[dict[str, object]] = []
    for bid, label, benchmark, byear, source, comparability, role in specs:
        definition = core.BENCHMARK_DEFINITION[bid]
        core.assert_benchmark_definition(bid, definition)

        values = df[definition].to_numpy(dtype=float)
        estimate = _equal_weighted_median(values)

        n_valid, ci_lo, ci_hi = _benchmark_interval(bid, year, counties, values, n_boot, seed)

        effects = core.benchmark_effect_sizes(estimate, benchmark)
        inside  = core.benchmark_inside_ci(ci_lo, ci_hi, benchmark)
        verdict = core.benchmark_verdict_directional(estimate, ci_lo, ci_hi, benchmark)

        conclusion = _benchmark_conclusion(year, bid, estimate, benchmark, effects, inside,
                                           n_boot)
        core.assert_no_prohibited_wording(conclusion, f"{bid} {year} conclusion")

        rows.append({
            **_benchmark_estimate_keys(
                bid, label, byear, benchmark, source, role, definition, comparability,
                year, estimate, ci_lo, ci_hi, effects, inside, verdict, conclusion),
            **_benchmark_sample_keys(coverage, med_building, med_total, at_limit,
                                     with_contents, coverage_context),
            # Two comparisons against CBO that do not involve the income
            # denominator: the policy-level median premium (nominal and real, at
            # both snapshot dates) and the median coverage. See
            # build_cbo_premium_and_coverage_comparison.
            **build_cbo_premium_and_coverage_comparison(
                year, coverage, coverage_cbo_aligned, cpi_u),
            **_benchmark_run_keys(n_tracts, n_policies, n_boot, n_valid, seed),
        })
    return pd.DataFrame(rows)


# =============================================================
# 6  TABLE 04 - THE H1 SUMMARY
# =============================================================

def _h1_qualitative_position(cbo: pd.Series) -> tuple[str, str, bool, str]:
    """Where the estimate and the benchmark fall against CBO's own characterisation of its
    result, and the sentence that says so (the caller screens its wording)."""
    # CBO'S OWN CHARACTERISATION OF ITS RESULT, and where each quantity actually
    # falls against it.
    #
    # A reader who knows the source will ask whether this project's result differs
    # from CBO's own summary at all, and the conclusion should answer that rather
    # than leave it open. What it must NOT do is assert the answer: every clause
    # below is computed from the numbers in this table.
    #
    # The one percent is CBO's description of what it measured, not a standard.
    # It enters no verdict: overall comes from h1_overall_verdict, which reads the
    # CBO benchmark alone.
    est_pos = core.qualitative_summary_position(float(cbo["estimate"]))
    bench_pos = core.qualitative_summary_position(float(cbo["benchmark_value"]))
    ci_spans = (float(cbo["ci_low"]) < core.CBO_QUALITATIVE_SUMMARY_VALUE
                < float(cbo["ci_high"]))
    ci_clause = (
        "and its 95 % interval spans that one-percent mark"
        if ci_spans else
        f"and its whole 95 % interval lies {est_pos} it")
    qualitative = (
        f"CBO characterises its own result as: {core.CBO_QUALITATIVE_SUMMARY} "
        f"({core.CBO_SOURCE_SUMMARY}). Measured against that characterisation, "
        f"the {100 * float(cbo['benchmark_value']):.2f}% benchmark falls "
        f"{bench_pos} it, while this project's "
        f"{100 * float(cbo['estimate']):.2f}% estimate falls {est_pos} it, "
        f"{ci_clause}. That one percent is CBO's description of its own result "
        f"and is not an affordability standard; it enters no verdict here.")
    return est_pos, bench_pos, ci_spans, qualitative


def _h1_thesis_sentence(cbo: pd.Series, year: int, overall: str, qualitative: str) -> str:
    """The thesis-ready conclusion of table 04 (the caller screens its wording)."""
    thesis = (
        f"Under fully implemented risk-based pricing ({year}), the CBO-analog "
        f"equally-weighted tract median flood-insurance burden was "
        f"{100 * float(cbo['estimate']):.2f}% of household income "
        f"({GL.ci('county_block_bootstrap', n_draws=int(cbo.get('bootstrap_draws', N_BOOT)))}: "
        f"{100 * float(cbo['ci_low']):.2f}%-{100 * float(cbo['ci_high']):.2f}%), "
        f"{float(cbo['difference_percentage_points']):+.2f} {GL.PP} "
        f"({float(cbo['relative_difference_percent']):+.1f}%) "
        f"{cbo['direction']} the {100 * float(cbo['benchmark_value']):.2f}% benchmark "
        f"reported by CBO ({core.CBO_BENCHMARK_PUBLICATION_YEAR}) for policies in "
        f"force on {core.CBO_BENCHMARK_DATA_DATE}. {overall}. {qualitative} "
        f"The comparison is "
        f"associational: the post-RR 2.0 measure is higher than the historical "
        f"benchmark, which is not evidence about what produced the difference.")
    return thesis


def _denominator_clause(spec: core.BasisSpec) -> str:
    """The comparability clause of table 04's main_limitation for *spec*.

    For the all-household basis (core.INCOME_BASIS_DEFAULT) the clause is the
    fixed text: the direction of the bias against CBO's single-family-residence
    population is known (docs/preregistration_sq1.md, "Named comparability
    limitation"), so a reported difference is an upper bound. For every other
    basis the denominator is named by spec.fiar_denominator_phrase, and no
    source used here orders that median against CBO's population, so neither
    the direction nor a bound is established, and the clause says so.
    """
    if spec.basis == core.INCOME_BASIS_DEFAULT:
        return ("this analysis divides by the all-household ACS median because "
                "CBO's denominator population - households in single-family "
                "residences - is derived rather than published and cannot be "
                "reconstructed, which inflates this ratio relative to CBO's and "
                "makes any reported difference an upper bound on the true one; "
                "and the floor is 10 here against CBO's 25, with ")
    return (f"this analysis divides by the {spec.fiar_denominator_phrase}, while "
            "CBO's denominator population - households in single-family residences "
            "- is derived rather than published and cannot be reconstructed, and no "
            "source used here orders that median against it, so the direction of "
            "the difference is not established for this basis and a reported "
            "difference is not established as an upper or a lower bound on the "
            "true one; and the floor is 10 here against CBO's 25, with ")


def _h1_identity_keys(year: int, cbo: pd.Series, overall: str) -> dict[str, object]:
    """Table 04, first key block: question, hypothesis, benchmark, verdict, limitation."""
    return {
        "research_question": RESEARCH_QUESTION,
        "hypothesis": HYPOTHESIS,
        "primary_year": year,
        # Cited by publication year; DATED by the year of the compared data.
        "primary_benchmark": "CBO (2017)",
        "benchmark_year": core.CBO_BENCHMARK_YEAR,
        "benchmark_data_date": core.CBO_BENCHMARK_DATA_DATE,
        "cbo_verdict": cbo["h1_verdict_this_benchmark"],
        "overall_h1_verdict": overall,
        "causal_claim_permitted": False,
        "main_limitation": (
            "Benchmark comparability is a close analog, not a replication. The "
            "source has been read, so CBO's universe, its floor of 25 policies "
            "per tract, its income concept, its denominator population and its "
            "counting unit (policies in effect 2016-08-31) are documented facts "
            "(see the Box 3 constants in sq1_core). Two things DIFFER here, both "
            "known rather than unknown: " + _denominator_clause(BASIS) +
            "the CBO-aligned floor carried as a sensitivity in ROB 3. The "
            "counting unit is not one of them: both count policies in force on a "
            "single date. What remains unknown about the source is its sampling "
            "uncertainty, which CBO does not publish, so the benchmark is treated "
            "as a fixed constant and the interval covers only this study's "
            "estimate."),
    }


def _h1_characterisation_keys(est_pos: str, bench_pos: str, ci_spans: bool,
                              thesis: str) -> dict[str, object]:
    """Table 04, second key block: CBO's own characterisation, the measured positions,
    the conclusion and the inference note."""
    return {
        # CBO's own words about its result, so a reader who knows the source does
        # not have to ask whether this project's estimate differs from CBO's
        # characterisation at all. A quoted characterisation, never a computed
        # value: nothing downstream may treat it as a threshold.
        "benchmark_qualitative_characterisation": core.CBO_QUALITATIVE_SUMMARY,
        "benchmark_qualitative_characterisation_source": core.CBO_SOURCE_SUMMARY,
        "benchmark_qualitative_characterisation_value": core.CBO_QUALITATIVE_SUMMARY_VALUE,
        "benchmark_qualitative_characterisation_is_normative":
            core.CBO_QUALITATIVE_SUMMARY_IS_NORMATIVE,
        # MEASURED positions, so a reader of the table does not have to redo the
        # comparison and a later edit cannot make the sentence disagree with them.
        "estimate_vs_qualitative_characterisation": est_pos,
        "benchmark_vs_qualitative_characterisation": bench_pos,
        "ci_spans_qualitative_characterisation": ci_spans,
        "thesis_ready_conclusion": thesis,
        "inference": f"{GL.ci('county_block_bootstrap', n_draws=N_BOOT)} (percentile; "
                     f"block = {BOOTSTRAP_UNIT}), seed {RANDOM_SEED}; no p-value "
                     f"reported",
        "supplementary_appendix": APPENDIX_POINTER,
    }


def build_h1_summary(df_benchmark: pd.DataFrame, year: int) -> pd.DataFrame:
    """
    The single H1 verdict (primary table 04), derived entirely from table 03 —
    no statistic is recomputed here.

    The verdict is associational. Nothing in this design identifies a
    counterfactual, so no causal claim is permitted: the outputs may say the
    post-RR 2.0 measure is higher than the historical benchmark, never that
    RR 2.0 raised FIAR by any amount.

    The verdict is a function of the CBO comparison ALONE. No supplementary
    comparison enters it — see the module docstring.
    """
    cbo = df_benchmark[df_benchmark["benchmark_id"] == "CBO"].iloc[0]

    overall = core.h1_overall_verdict(
        str(cbo["h1_verdict_this_benchmark"]),
        str(cbo["comparability_status"]),
    )

    est_pos, bench_pos, ci_spans, qualitative = _h1_qualitative_position(cbo)
    core.assert_no_prohibited_wording(qualitative, f"H1 qualitative {year}")

    thesis = _h1_thesis_sentence(cbo, year, overall, qualitative)
    core.assert_no_prohibited_wording(thesis, f"H1 summary {year}")

    return pd.DataFrame([{
        **_h1_identity_keys(year, cbo, overall),
        **_h1_characterisation_keys(est_pos, bench_pos, ci_spans, thesis),
    }])


# =============================================================
# 7  TABLE 07 - THE BURDEN BAND
# =============================================================
# CBO reports both a central value (0.8% of household income, p. 18) and a range
# holding the central two thirds of its RATIOS, i.e. of tracts (0.5%-1.5%,
# p. 18). Only the FIRST decides H1, which is a hypothesis about a central
# tendency. The band comparison (table 07) is DESCRIPTIVE: it says where the bulk
# of the distribution sits and how that compares with CBO's range, and it is
# computed, printed and stored entirely outside the verdict path - it never enters
# build_h1_summary and cannot change the verdict. Because the reference share
# counts TRACTS, only the equal-weighted row of table 07 is differenced against
# it; the policy-weighted row measures a share of policies and is flagged as not
# comparable.

def _band_statistics(values: np.ndarray, weights: np.ndarray) -> tuple[float, float, float]:
    """
    The three band quantities, computed together so ONE bootstrap draw serves
    all three and their intervals come from the same resample:

        share of the distribution inside CBO's 0.5%-1.5% range
        lower edge of the interval holding the central two thirds
        upper edge of that interval
    """
    inside = core.weighted_share_within(values, weights, *core.CBO_BENCHMARK_BAND)
    lo, hi = core.central_interval(values, weights, core.CENTRAL_MASS_SHARE)
    return (inside, lo, hi)


def _band_comparability(weighting: str) -> tuple[bool, str]:
    """Whether a weighting's share may be differenced against CBO's, and if not, why."""
    # ESTIMAND RESTRICTION. CBO's reference share is a share of TRACTS
    # (p. 18: two thirds of the ratios, and a ratio is a per-tract quantity).
    # The equal-weighted share inside the band is also a share of tracts, so
    # the two are the same estimand and may be differenced. The
    # policy-weighted share is a share of POLICIES; setting it against a
    # share of tracts compares two different quantities and the difference
    # would measure the weighting, not the distribution.
    #
    # The row is kept, because the policy-weighted share is a meaningful
    # description of this project's own distribution. What is withheld is the
    # DIFFERENCE against the reference, which is set to pd.NA rather than
    # computed — a number in that cell would invite exactly the comparison
    # the estimands do not support.
    comparable = (weighting == core.WEIGHT_EQUAL)
    non_comparability_reason = ("" if comparable else (
        f"NOT comparable to the CBO reference share. CBO's two thirds is a "
        f"share of {core.CBO_BENCHMARK_BAND_SHARE_UNIT} "
        f"({core.CBO_SOURCE_BAND}); this row's share is a share of policies. "
        f"The two are different estimands, so their difference would measure "
        f"the weighting rather than the distribution. The row is reported "
        f"because the policy-weighted share describes this project's own "
        f"distribution; only the comparison against the reference is "
        f"withheld."))
    return comparable, non_comparability_reason


def _band_interval(
    counties: np.ndarray, values: np.ndarray, w: np.ndarray, weighting: str, year: int,
    n_boot: int, seed: int,
) -> tuple[int, tuple[float, float], tuple[float, float], tuple[float, float]]:
    """One shared county-block resample for the three band statistics: valid draws and
    the 95% CIs of the share inside the band, the lower edge and the upper edge."""
    # w is bound as a default so the closure cannot pick up the NEXT
    # weighting's array if this loop is ever made lazy.
    boot = core.county_block_bootstrap(
        counties, lambda idx, w=w: _band_statistics(values[idx], w[idx]), n_boot, seed)
    n_valid = core.valid_draws(boot)
    if n_valid < MIN_VALID_DRAW_SHARE * n_boot:
        raise ValueError(
            f"[band {weighting} {year}] only {n_valid:,}/{n_boot:,} bootstrap draws "
            f"were finite (minimum {MIN_VALID_DRAW_SHARE:.0%}) - refusing to report "
            "an interval.")
    inside_ci = core.percentile_ci(boot[:, 0], 95.0)
    lo_ci     = core.percentile_ci(boot[:, 1], 95.0)
    hi_ci     = core.percentile_ci(boot[:, 2], 95.0)
    return n_valid, inside_ci, lo_ci, hi_ci


def _band_conclusion(
    comparable: bool, inside: float, year: int, weighting: str, ref_lo: float, ref_hi: float,
    ref_share: float, share_diff_pp: object, band_lo: float, band_hi: float,
    metrics: dict[str, float],
) -> str:
    """The conclusion sentence of one band row (the caller screens its wording)."""
    # Reading 1 is the share comparison and exists only for the comparable
    # estimand; reading 2 (the central interval) is a property of THIS
    # project's distribution under either weighting and is always reported.
    if comparable:
        reading_1 = (
            f"{100 * inside:.1f}% of the {year} retained tracts ({weighting} "
            f"weighting) had a ratio inside the CBO range of "
            f"{100 * ref_lo:.1f}%-{100 * ref_hi:.1f}% of household income, against "
            f"the roughly {100 * ref_share:.0f}% of "
            f"{core.CBO_BENCHMARK_BAND_SHARE_UNIT} CBO places there "
            f"({share_diff_pp:+.1f} {GL.PP}). ")
    else:
        reading_1 = (
            f"{100 * inside:.1f}% of the {year} in-force policies ({weighting} "
            f"weighting) sat in tracts whose ratio was inside the CBO range of "
            f"{100 * ref_lo:.1f}%-{100 * ref_hi:.1f}% of household income. This share "
            f"is NOT differenced against CBO's roughly {100 * ref_share:.0f}% of "
            f"{core.CBO_BENCHMARK_BAND_SHARE_UNIT}: a share of policies and a share "
            f"of tracts are different estimands. ")

    conclusion = (
        reading_1 +
        f"Read the other way, "
        f"the central two thirds of this distribution ran from {100 * band_lo:.2f}% to "
        f"{100 * band_hi:.2f}%, i.e. {metrics['band_low_shift_pp']:+.2f} pp at its lower "
        f"edge and {metrics['band_high_shift_pp']:+.2f} pp at its upper edge, "
        f"{metrics['band_width_ratio']:.2f}x as wide as the CBO range, and overlapping it "
        f"over {100 * metrics['band_overlap_coefficient']:.0f}% of their combined span. "
        f"That interval is a property of this project's own distribution and is "
        f"meaningful under either weighting. "
        f"This describes the spread of the distribution; it is not a test of H1, which "
        f"is decided by the median comparison alone.")
    return conclusion


def _band_reading1_keys(
    year: int, weighting: str, ref_lo: float, ref_hi: float, ref_share: float,
    inside: float, inside_ci: tuple[float, float], share_diff_pp: object,
    comparable: bool, non_comparability_reason: str,
) -> dict[str, object]:
    """Table 07, first key block: identity and reading 1 (fixed range, measured share)."""
    return {
        "year": year,
        "fiar_definition": core.FIAR_DEF_CBO,
        "fiar_formula": core.fiar_formula(core.FIAR_DEF_CBO, BASIS),
        "weighting": weighting,
        "weighting_interpretation": core.WEIGHTING_INTERPRETATION[weighting],
        "role": "descriptive distributional comparison; does not enter the H1 verdict",
        # --- reading 1: fixed range, measured share ---
        "reference_band_low": ref_lo,
        "reference_band_high": ref_hi,
        "reference_band_share": ref_share,
        # The UNIT of the reference share, carried as a column so no reader
        # of this table has to go to the source to learn that CBO's two
        # thirds counts tracts and not households.
        "reference_band_share_unit": core.CBO_BENCHMARK_BAND_SHARE_UNIT,
        "reference_band_source": core.CBO_BENCHMARK_BAND_SOURCE,
        "share_inside_reference_band": inside,
        "share_inside_reference_band_ci_low": inside_ci[0],
        "share_inside_reference_band_ci_high": inside_ci[1],
        # pd.NA on the policy-weighted row: see the estimand restriction above.
        "share_difference_percentage_points": share_diff_pp,
        "comparable_to_reference": comparable,
        "non_comparability_reason": non_comparability_reason,
    }


def _band_reading2_keys(lo_q: float, hi_q: float, band_lo: float, lo_ci: tuple[float, float],
                        band_hi: float, hi_ci: tuple[float, float]) -> dict[str, object]:
    """Table 07, second key block: reading 2 (fixed share, measured range)."""
    return {
        # --- reading 2: fixed share, measured range ---
        "central_mass_share": core.CENTRAL_MASS_SHARE,
        "central_mass_percentiles": f"P{lo_q:.1f}-P{hi_q:.1f}",
        "central_band_low": band_lo,
        "central_band_low_ci_low": lo_ci[0],
        "central_band_low_ci_high": lo_ci[1],
        "central_band_high": band_hi,
        "central_band_high_ci_low": hi_ci[0],
        "central_band_high_ci_high": hi_ci[1],
    }


def _band_run_keys(df: pd.DataFrame, conclusion: str, n_boot: int, n_valid: int,
                   seed: int) -> dict[str, object]:
    """Table 07, last key block: status, conclusion, sample size, bootstrap settings."""
    return {
        "comparability_status": core.COMPARABILITY_CLOSE,
        "conclusion": conclusion,
        "n_tracts": int(len(df)),
        "n_policies": int(df["n_policies"].sum()),
        "bootstrap_unit": BOOTSTRAP_UNIT,
        "bootstrap_draws": n_boot,
        "valid_draws": n_valid,
        "seed": seed,
        "benchmark_uncertainty": "not available; the CBO range is treated as fixed",
    }


def _band_table(rows: list[dict[str, object]]) -> pd.DataFrame:
    """The rows as table 07, with its caveat carried as a column."""
    out = pd.DataFrame(rows)
    # Carried as a COLUMN, not as DataFrame.attrs: to_csv does not persist attrs,
    # and a caveat that does not reach the file is not a caveat.
    out["table_note"] = (
        "Descriptive. The CBO range is a published range with no sampling "
        "uncertainty attached; differences from it are described, not tested. "
        "CBO's reference share counts TRACTS, not households, so only the "
        "equal-weighted row is differenced against it; see "
        "comparable_to_reference and non_comparability_reason.")
    return out


def build_band_comparison(
    df: pd.DataFrame,
    year: int,
    n_boot: int = N_BOOT,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    Where the bulk of the distribution sits, against CBO's range (table 07).

    DESCRIPTIVE, AND OUTSIDE THE VERDICT. H1 is a hypothesis about a central
    tendency and is decided by table 03 alone. This table answers a different
    question — how the SPREAD compares — and is deliberately built by a function
    that build_h1_summary() never calls and whose output it never receives, so
    the separation is structural rather than a matter of discipline.

    Two readings of the same comparison, because either one alone misleads:

      share inside the reference band   CBO's range is fixed at 0.5%-1.5% and the
                                        share of THIS distribution inside it is
                                        measured, then set against the roughly
                                        two thirds OF TRACTS CBO reports.
      central two-thirds interval       the share is fixed at two thirds and the
                                        range holding it is measured, then set
                                        against CBO's edges.

    Both weightings are reported, and they are different estimands (see
    core.WEIGHTING_INTERPRETATION). All three statistics get 95% county-block
    bootstrap intervals from a SINGLE shared resample.

    THE REFERENCE SHARE COUNTS TRACTS. CBO (2017), p. 18, reports the central two
    thirds OF THE RATIOS, and a ratio there is one tract's median premium over
    that tract's median income. The reference is therefore a share of tracts, and
    only the EQUAL-WEIGHTED row of this table is the same estimand. The
    policy-weighted row is a share of policies: it keeps its share, its interval
    and its central interval, but its difference against the reference is pd.NA
    and it carries comparable_to_reference = False with a stated reason. The
    restriction applies to READING 1 only — the central two-thirds interval is a
    property of this project's own distribution and is meaningful under both
    weightings.

    The CBO range, like the CBO median, is treated as a FIXED published quantity:
    the source attaches no sampling uncertainty to it, so a gap between the bands
    is described, never tested.

    *df*, *year*, *n_boot* and *seed* as for build_distribution_table.
    Returns table 07, one row per weighting.
    """
    counties = core.county_codes(df["fips11"])
    values   = df[core.FIAR_DEF_CBO].to_numpy(dtype=float)
    policy_w = df["n_policies"].to_numpy(dtype=float)
    ref_lo, ref_hi = core.CBO_BENCHMARK_BAND
    ref_share = core.CBO_BENCHMARK_BAND_SHARE
    lo_q, hi_q = core.central_mass_percentiles(core.CENTRAL_MASS_SHARE)

    rows: list[dict[str, object]] = []
    for weighting in (core.WEIGHT_EQUAL, core.WEIGHT_POLICY):
        w = core.equal_weights(len(values)) if weighting == core.WEIGHT_EQUAL else policy_w
        inside, band_lo, band_hi = _band_statistics(values, w)

        comparable, non_comparability_reason = _band_comparability(weighting)
        n_valid, inside_ci, lo_ci, hi_ci = _band_interval(
            counties, values, w, weighting, year, n_boot, seed)

        metrics = core.band_comparison_metrics(band_lo, band_hi, ref_lo, ref_hi)
        share_diff_pp = 100.0 * (inside - ref_share) if comparable else pd.NA

        conclusion = _band_conclusion(comparable, inside, year, weighting, ref_lo, ref_hi,
                                      ref_share, share_diff_pp, band_lo, band_hi, metrics)
        core.assert_no_prohibited_wording(conclusion, f"band {weighting} {year}")

        rows.append({
            **_band_reading1_keys(year, weighting, ref_lo, ref_hi, ref_share, inside,
                                  inside_ci, share_diff_pp, comparable,
                                  non_comparability_reason),
            **_band_reading2_keys(lo_q, hi_q, band_lo, lo_ci, band_hi, hi_ci),
            # --- the comparison metrics themselves ---
            **metrics,
            **_band_run_keys(df, conclusion, n_boot, n_valid, seed),
        })

    return _band_table(rows)


# =============================================================
# 8  TABLE 05 - POLICY-LEVEL CONTEXT
# =============================================================

@contextlib.contextmanager
def _snapshot_month_day(month_day: str):
    """Evaluate 07's in-force predicate at a DIFFERENT snapshot date.

    The CBO premium comparison needs the policy-level median at 31 August, the
    date CBO's data snapshot carries, while this project's primary snapshot is
    31 December. Two dates need two predicates — and the one thing that must not
    happen is a second in-force condition written out in this file. The in-force
    condition has exactly one definition, 07_acs_nfip_match.in_force_predicate, and
    restating it here is one of the two ways a stage becomes a second pipeline.

    So the date is swapped on 07's own module and its own function is asked
    again. The global is restored in a finally block, and the caller asserts that
    the returned predicate actually names the requested date, so a silent failure
    to swap cannot pass for a successful one.
    """
    original = _MATCH.IN_FORCE_SNAPSHOT_MONTH_DAY
    _MATCH.IN_FORCE_SNAPSHOT_MONTH_DAY = month_day
    try:
        yield
    finally:
        _MATCH.IN_FORCE_SNAPSHOT_MONTH_DAY = original


def in_force_predicate_at(year: int, month_day: str, alias: str = "") -> str:
    """07's in-force predicate, evaluated at *month_day* of *year*.

    *year* is the analysis year, *month_day* the snapshot day ("12-31", "08-31")
    and *alias* the table alias the columns are qualified with. Returns the SQL
    condition 07's in_force_predicate builds for that date - the one counting
    definition, asked of 07 rather than restated here."""
    with _snapshot_month_day(month_day):
        predicate = _MATCH.in_force_predicate(year, alias=alias)
    expected = f"{year}-{month_day}"
    if expected not in predicate:
        raise RuntimeError(
            f"in_force_predicate_at: asked 07 for a predicate at {expected} and got "
            f"one that does not name that date. The snapshot-date swap did not take "
            f"effect, so the premium comparison would silently use the wrong date.\n"
            f"    predicate: {predicate}")
    return predicate


def policy_level_premium_and_coverage(
    con: duckdb.DuckDBPyConnection,
    nfip_path: str,
    retained_fips: pd.Series,
    year: int,
    snapshot_month_day: str | None = None,
    *,
    crosswalk_path: str,
    ct_relationship_path: str,
) -> dict[str, float]:
    """
    The TRUE policy-level premium AND coverage distribution for the retained
    sample — i.e. what a policy in this sample costs and what it buys.

    The premium half keeps the policy-level median premium apart from sum(tract
    median premium x tract policy count) / sum(tract policy count), which is a
    policy-weighted MEAN OF TRACT MEDIANS and not a median at all. Both are
    computed here and returned under names that say exactly what they are.

    The coverage half exists because FIAR is a price-to-income ratio with the
    QUANTITY left implicit. Two samples can show the same burden while insuring
    very different amounts, so the benchmark comparison reports the median
    coverage behind its premiums:

      policy_level_median_building_coverage
          median totalBuildingInsuranceCoverage across in-force policies
      policy_level_median_total_coverage
          median of building + contents coverage, contents counted as 0 when
          none was purchased (so it is the median TOTAL cover per policy, not
          the median among buyers of contents cover)
      share_policies_at_building_limit
          share sitting at the $250,000 statutory single-family limit
      share_policies_with_contents
          share carrying any contents cover at all

    Every figure is POLICY-level and unweighted by tract, matching the premium
    statistics beside it. NFIP coverage is right-censored at the statutory limit,
    so the mean building coverage is reported alongside the median: on a censored
    variable the median can sit exactly on the cap while the mean still moves.

    THE POLICIES ON 07's TRACT KEYS (F-137). The retained tracts carry 07's
    keys, on which Connecticut is renamed to the planning-region GEOIDs; the
    policies carry the raw codes, on which it is not. The policies' codes are
    therefore renamed with the SAME function and the SAME two Census files 07
    uses (core_geo.harmonize_ct_tracts) before the join, so every policy of a
    retained tract is counted and the policy count equals the sample's.
    *crosswalk_path* and *ct_relationship_path* are those two files; an empty
    *ct_relationship_path* runs without the rename, deliberately, exactly as
    07.match_acs does.

    *con* is an open DuckDB connection, *nfip_path* the analysis extract,
    *retained_fips* the retained tracts, *year* the analysis year and
    *snapshot_month_day* the snapshot (default: config's). Returns the dict of
    counts, premium and coverage statistics named above.
    """
    # snapshot_month_day=None is the project's primary snapshot, i.e. exactly the
    # predicate every other stage uses. A value moves ONLY the date; the sample,
    # the cancellation rule and the retained tracts are untouched.
    predicate = (_MATCH.in_force_predicate(year, alias="p") if snapshot_month_day is None
                 else in_force_predicate_at(year, snapshot_month_day, alias="p"))

    keys = pd.DataFrame({"fips11": pd.Series(retained_fips).astype(str).str.zfill(11)})
    # The policies' raw tract codes, each with the key 07 gives it.
    tract_keys = con.execute(f"""
        SELECT DISTINCT lpad(CAST(p.censusTract AS VARCHAR), 11, '0') AS policy_fips11
        FROM read_parquet('{nfip_path}') p
        WHERE {predicate}
    """).df()
    if ct_relationship_path:
        if not os.path.exists(ct_relationship_path):
            raise FileNotFoundError(
                f"Connecticut relationship file not found at {ct_relationship_path}. "
                "Without it the policies' Connecticut codes cannot be renamed to "
                "07's tract keys; pass ct_relationship_path='' to run without the "
                "rename deliberately.")
        tract_keys["fips11"], _ = core_geo.harmonize_ct_tracts(
            tract_keys["policy_fips11"], crosswalk_path, ct_relationship_path)
    else:
        tract_keys["fips11"] = tract_keys["policy_fips11"]
    con.register("retained_tracts", keys)
    con.register("policy_tract_keys", tract_keys)
    try:
        row = con.execute(f"""
            SELECT COUNT(*)             AS n_policies,
                   median(p.policyCost) AS policy_level_median_premium,
                   avg(p.policyCost)    AS policy_level_mean_premium,
                   median(p.totalBuildingInsuranceCoverage)
                       AS policy_level_median_building_coverage,
                   avg(p.totalBuildingInsuranceCoverage)
                       AS policy_level_mean_building_coverage,
                   median(p.totalBuildingInsuranceCoverage
                          + COALESCE(p.totalContentsInsuranceCoverage, 0))
                       AS policy_level_median_total_coverage,
                   avg(CASE WHEN p.totalBuildingInsuranceCoverage
                                 >= {NFIP_BUILDING_COVERAGE_LIMIT}
                            THEN 1.0 ELSE 0.0 END)
                       AS share_policies_at_building_limit,
                   avg(CASE WHEN COALESCE(p.totalContentsInsuranceCoverage, 0) > 0
                            THEN 1.0 ELSE 0.0 END)
                       AS share_policies_with_contents
            FROM read_parquet('{nfip_path}') p
            JOIN policy_tract_keys k
              ON lpad(CAST(p.censusTract AS VARCHAR), 11, '0') = k.policy_fips11
            JOIN retained_tracts r
              ON k.fips11 = r.fips11
            WHERE {predicate}
        """).df().iloc[0]
    finally:
        con.unregister("retained_tracts")
        con.unregister("policy_tract_keys")
    return {name: float(row[name]) for name in (
        "n_policies",
        "policy_level_median_premium",
        "policy_level_mean_premium",
        "policy_level_median_building_coverage",
        "policy_level_mean_building_coverage",
        "policy_level_median_total_coverage",
        "share_policies_at_building_limit",
        "share_policies_with_contents",
    )}


def build_context_table(
    df_fiar_by_year: dict[int, pd.DataFrame],
    premium_by_year: dict[int, dict[str, float]],
    cpi_u: dict[int, float],
) -> pd.DataFrame:
    """
    Limited context on the earlier year (primary table 05): what the same
    quantities looked like then, and how they moved.

    This is CONTEXT, not part of H1. How a year may be DESCRIBED is derived from
    its measured RR 2.0 share (sq1_core.rr2_year_description) and never asserted
    here, because the share depends on the counting unit: an annual window
    retains legacy-rated terms that expire early in the year, a point-in-time
    snapshot does not, so the same calendar year reads differently under the two
    definitions.

    Why no year here identifies an RR 2.0 effect is a separate point, and it does
    NOT depend on any year's measured share: NO_PRE_REFORM_YEAR_REASON.

    Premiums are also expressed in the primary year's dollars using BLS CPI-U,
    so the nominal and real movements are distinguishable. ACS 5-year income is
    already published in the final survey year's dollars, so the FIAR ratio
    needs no deflation within a year.

    *df_fiar_by_year* maps each year to its FIAR frame, *premium_by_year* to
    its policy-level record, *cpi_u* holds the CPI-U averages. Returns table 05,
    one row per quantity.
    """
    ref_year = PRIMARY_YEAR
    rows: list[dict[str, object]] = []
    for year in sorted(df_fiar_by_year):
        df = df_fiar_by_year[year]
        w  = df["n_policies"].to_numpy(dtype=float)
        cbo_vals  = df[core.FIAR_DEF_CBO].to_numpy(dtype=float)
        prem = premium_by_year.get(year, {})

        deflator = (cpi_u[ref_year] / cpi_u[year]
                    if year in cpi_u and ref_year in cpi_u else float("nan"))
        nominal_median = prem.get("policy_level_median_premium", float("nan"))

        # The policy-weighted mean of tract medians, named as what it is so
        # it is never read as a median.
        pw_mean_of_tract_medians = float(
            (df["median_premium"] * df["n_policies"]).sum() / df["n_policies"].sum())

        # The label a year may carry is a FUNCTION of its measured RR 2.0 share,
        # not of the calendar year. Under the annual window the earlier year
        # reads as a transition year; under a point-in-time snapshot the
        # legacy-rated terms have expired and it does not. Generating the phrase
        # is what stops the label from surviving a change of counting unit.
        share_rr2 = float((df["share_RR2"] * w).sum() / w.sum())
        year_description = core.rr2_year_description(
            {"share_policies_rr2": share_rr2}, RR2_FULL_IMPLEMENTATION_THRESHOLD)

        rows.append({
            "year": year,
            "role": ("primary H1 year" if year == PRIMARY_YEAR
                     else f"context year - {year_description}"),
            "n_tracts": int(len(df)),
            "n_policies": int(w.sum()),
            "share_policies_rr2": share_rr2,
            "fiar_cbo_equal_weighted_median": _equal_weighted_median(cbo_vals),
            "fiar_cbo_policy_weighted_p50": core_stats.weighted_quantiles(cbo_vals, w, [50])[0],
            "policy_level_median_premium_nominal": nominal_median,
            "policy_level_median_premium_real": nominal_median * deflator,
            "policy_level_mean_premium_nominal": prem.get("policy_level_mean_premium",
                                                          float("nan")),
            "policy_weighted_mean_of_tract_median_premiums": pw_mean_of_tract_medians,
            # Coverage is NOT deflated: the $250,000 statutory limit is a nominal
            # cap, so a real-terms coverage series would drift away from the very
            # limit that most of the distribution sits on.
            "policy_level_median_building_coverage": prem.get(
                "policy_level_median_building_coverage", float("nan")),
            "policy_level_mean_building_coverage": prem.get(
                "policy_level_mean_building_coverage", float("nan")),
            "policy_level_median_total_coverage": prem.get(
                "policy_level_median_total_coverage", float("nan")),
            "share_policies_at_building_limit": prem.get(
                "share_policies_at_building_limit", float("nan")),
            "share_policies_with_contents": prem.get(
                "share_policies_with_contents", float("nan")),
            "cpi_u": cpi_u.get(year, float("nan")),
            "real_terms_reference_year": ref_year,
        })

    out = pd.DataFrame(rows)
    # A COLUMN, for the same reason as table 07: to_csv drops attrs, and this is
    # the caveat that stops the table being read as an RR 2.0 effect.
    out["table_note"] = (
        f"Context only: {NO_PRE_REFORM_YEAR_REASON}. Each year's own label is in "
        "the role column and is derived from its measured RR 2.0 share. No row "
        "here supports a causal claim.")
    return out


# =============================================================
# 9  DIAGNOSTIC AND ILLUSTRATIVE TABLES
# =============================================================

def _rel(a: float, b: float) -> float:
    return 100.0 * (a / b - 1.0) if b else float("nan")


def _income_weighting_estimates(
    df: pd.DataFrame, year: int, n_boot: int, seed: int,
) -> tuple[np.ndarray, float, float, float, float, int, tuple[float, float], tuple[float, float]]:
    """One year of the income-weighting replication: the four levels, the valid draws and
    the two difference intervals, all from ONE shared county-block resample."""
    counties = core.county_codes(df["fips11"])
    income = df["median_hh_income"].to_numpy(dtype=float)
    policy_w = df["n_policies"].to_numpy(dtype=float)
    equal_w = core.equal_weights(len(income))

    def _stats(idx: np.ndarray) -> tuple[float, float, float, float]:
        """The four quantities, from one resample so their intervals cohere."""
        v, pw, ew = income[idx], policy_w[idx], equal_w[idx]
        ew_med = core_stats.weighted_quantiles(v, ew, [50])[0]
        pw_med = core_stats.weighted_quantiles(v, pw, [50])[0]
        valid_e = np.isfinite(v) & np.isfinite(ew) & (ew > 0)
        valid_p = np.isfinite(v) & np.isfinite(pw) & (pw > 0)
        ew_mean = (float(np.average(v[valid_e], weights=ew[valid_e]))
                   if valid_e.any() else float("nan"))
        pw_mean = (float(np.average(v[valid_p], weights=pw[valid_p]))
                   if valid_p.any() else float("nan"))
        return (ew_med, pw_med, ew_mean, pw_mean)

    ew_med, pw_med, ew_mean, pw_mean = _stats(np.arange(len(income)))

    # The bootstrap resamples counties and returns the four statistics AND
    # the two differences, so the interval on a difference comes from the
    # same draw as the levels rather than from two independent ones.
    def _draw(idx: np.ndarray) -> tuple[float, ...]:
        e_med, p_med, e_mean, p_mean = _stats(idx)
        return (e_med, p_med, e_mean, p_mean, p_med - e_med, p_mean - e_mean)

    boot = core.county_block_bootstrap(counties, _draw, n_boot, seed)
    n_valid = core.valid_draws(boot)
    if n_valid < MIN_VALID_DRAW_SHARE * n_boot:
        raise ValueError(
            f"[income weighting {year}] only {n_valid:,}/{n_boot:,} bootstrap "
            f"draws were finite (minimum {MIN_VALID_DRAW_SHARE:.0%}) - refusing "
            "to report an interval.")
    med_diff_ci = core.percentile_ci(boot[:, 4], 95.0)
    mean_diff_ci = core.percentile_ci(boot[:, 5], 95.0)
    return (policy_w, ew_med, pw_med, ew_mean, pw_mean, n_valid, med_diff_ci, mean_diff_ci)


def _income_weighting_row(
    year: int, df: pd.DataFrame, policy_w: np.ndarray, ew_med: float, pw_med: float,
    ew_mean: float, pw_mean: float, n_boot: int, n_valid: int, seed: int,
    med_diff_ci: tuple[float, float], mean_diff_ci: tuple[float, float],
) -> dict[str, object]:
    """One row of the income-weighting replication table, in column order."""
    return {
        "year": year,
        "quantity": "tract median household income",
        "sample": SAMPLE_DEFINITION,
        "n_tracts": int(len(df)),
        "n_policies": int(policy_w.sum()),
        # --- medians ---
        "equal_weighted_median_income_usd": ew_med,
        "policy_weighted_median_income_usd": pw_med,
        "median_difference_usd": pw_med - ew_med,
        "median_difference_percent": _rel(pw_med, ew_med),
        "median_difference_ci_low_usd": med_diff_ci[0],
        "median_difference_ci_high_usd": med_diff_ci[1],
        # --- means, because CBO says "weighted averages" in Box 3 ---
        "equal_weighted_mean_income_usd": ew_mean,
        "policy_weighted_mean_income_usd": pw_mean,
        "mean_difference_usd": pw_mean - ew_mean,
        "mean_difference_percent": _rel(pw_mean, ew_mean),
        "mean_difference_ci_low_usd": mean_diff_ci[0],
        "mean_difference_ci_high_usd": mean_diff_ci[1],
        # --- what is being replicated, and what is not ---
        "cbo_statement": core.CBO_INCOME_WEIGHTING_FINDING,
        "cbo_statement_source": core.CBO_SOURCE_SUMMARY,
        "cbo_weighting_note": (
            f"CBO's Box 3 income comparison uses weighted averages — "
            f"policy-share weights for the NFIP figure and "
            f"single-family-residence-share weights for the population figure "
            f"({core.CBO_SOURCE_BOX3}). Both the median and the mean are "
            f"reported here because the p. 2 sentence does not say which it "
            f"refers to"),
        "replication_scope": (
            "a PATTERN, not a number: the sample is this project's retained "
            "sample — its counting unit, its minimum-policy floor, its filters "
            "and its analysis years — and not CBO's, so a difference in "
            "magnitude against CBO is uninformative about either analysis"),
        "interpretation": (
            "none stated here. This table reports two weightings of the same "
            "income variable and their difference; it draws no conclusion and "
            f"carries no {GL.label('FIAR', False)} figure"),
        "bootstrap_unit": BOOTSTRAP_UNIT,
        "bootstrap_draws": n_boot,
        "valid_draws": n_valid,
        "seed": seed,
        "weighting_equal": core.WEIGHTING_INTERPRETATION[core.WEIGHT_EQUAL],
        "weighting_policy": core.WEIGHTING_INTERPRETATION[core.WEIGHT_POLICY],
    }


def build_income_weighting_replication(
    df_fiar_by_year: dict[int, pd.DataFrame],
    n_boot: int = N_BOOT,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    A REPLICATION OF A PATTERN CBO REPORTS, on this project's own sample.

    CBO's summary states (p. 2) that, on average, NFIP policyholders live in
    census tracts whose median income is somewhat higher than median income
    averaged across all tracts. That is a statement about exactly the two
    weightings this project already computes — equal-tract and policy — applied
    to TRACT INCOME rather than to FIAR.

    So it can be checked here directly, and it is worth checking because it is
    the one CBO finding that bears on the DENOMINATOR rather than the numerator.

    WHAT IS COMPUTED. Per year, over the retained sample:

        equal-weighted   median and mean of tract median household income
        policy-weighted  median and mean of the same
        the difference, in dollars and in percent, with a 95% county-block
        bootstrap interval from ONE shared resample per year

    Both the median and the mean are reported because CBO says "weighted
    averages" in Box 3 (p. 20) while the burden ratio itself is a median; which
    of the two its p. 2 sentence refers to is not stated, so both are given and
    neither is presented as the match.

    WHAT THIS IS NOT. The sample is THIS PROJECT'S retained sample — its
    counting unit, its minimum-policy floor, its filters, its analysis years —
    not CBO's. So this replicates a PATTERN, not a number, and a difference in
    magnitude against CBO carries no information about either analysis. The
    table states no conclusion, and the FIAR figures are deliberately absent
    from it: putting a burden ratio in the same row as an income difference
    invites a reading of one against the other that nothing here supports.

    *df_fiar_by_year* maps each year to its FIAR frame; *n_boot* and *seed*
    the county-block bootstrap. Returns one row per year.
    """
    rows: list[dict[str, object]] = []
    for year in sorted(df_fiar_by_year):
        df = df_fiar_by_year[year]
        (policy_w, ew_med, pw_med, ew_mean, pw_mean, n_valid, med_diff_ci,
         mean_diff_ci) = _income_weighting_estimates(df, year, n_boot, seed)
        rows.append(_income_weighting_row(
            year, df, policy_w, ew_med, pw_med, ew_mean, pw_mean, n_boot, n_valid, seed,
            med_diff_ci, mean_diff_ci))
    return pd.DataFrame(rows)


def build_percentiles_by_year(df_fiar_by_year: dict[int, pd.DataFrame]) -> pd.DataFrame:
    """
    Primary table 06 — the DOWNSTREAM INTERFACE file.

    Wide, one row per year, carrying the policy-weighted percentile spread and
    the equally-weighted benchmark analogs. It is a serialisation of the same
    statistics as table 02 (the same quantile function,
    core_stats.weighted_quantiles, in the same run), kept in a wide per-year
    shape because 09b_SQ1_robustness.py and 13_figures.py index percentiles by
    year. remove_stale_outputs deletes the retired flat file
    data/processed/fiar_national_percentiles.csv.
    """
    rows: list[dict[str, object]] = []
    for year in sorted(df_fiar_by_year):
        df = df_fiar_by_year[year]
        w  = df["n_policies"].to_numpy(dtype=float)
        cbo_vals  = df[core.FIAR_DEF_CBO].to_numpy(dtype=float)

        rec: dict[str, object] = {"year": year}
        for q in core.DISTRIBUTION_PERCENTILES:
            rec[f"P{q}"] = core_stats.weighted_quantiles(cbo_vals, w, [q])[0]
        rec["FIAR_cbo_ew_median"]  = _equal_weighted_median(cbo_vals)
        rec["n_tracts"]            = int(len(df))
        rec["n_policies_total"]    = int(w.sum())
        rec["weighting_percentiles"] = core.WEIGHT_POLICY
        rec["weighting_ew_medians"]  = core.WEIGHT_EQUAL
        rec["fiar_definition_percentiles"] = core.FIAR_DEF_CBO
        rows.append(rec)
    return pd.DataFrame(rows)


def build_attrition_table(
    df_audit: pd.DataFrame,
    df_unmatched: pd.DataFrame | None,
) -> pd.DataFrame:
    """
    Sample attrition and reconciliation (diagnostics): raw in-force universe ->
    policy floor -> ACS join -> retained, with the drop causes itemised, so the
    retained totals can be reconciled without re-running 07.

    ONE MEANING PER COLUMN. The removed counts, the remaining counts, direction
    and value_status are separate columns, so no reader or consumer has to know
    the row to tell what a cell means, and every count is non-negative:

      n_tracts_removed / n_policies_removed    how many this stage took OUT
      n_tracts_remaining / n_policies_remaining  how many are left AFTER it
      direction        "removed" | "restored" | "level", what the stage does
      value_status     "measured" | "unavailable", never a sentinel number

    A cell whose value is genuinely unknown is pd.NA with value_status
    "unavailable"; it is never 0 and never -1, because both are real counts.
    """
    rows: list[dict[str, object]] = []
    for _, a in df_audit.iterrows():
        year = int(a["year"])
        raw_known = str(a.get("raw_in_force_totals_status", "unavailable")) == "measured"
        entering = a.get("n_tracts_entering_acs_join", pd.NA)
        entering_known = not pd.isna(entering)

        rows.append({
            "year": year,
            "stage": "A+B in-force universe",
            "direction": "level",
            "n_tracts_removed": pd.NA,
            "n_policies_removed": pd.NA,
            "n_tracts_remaining": int(a["n_tracts_in_force_raw"]) if raw_known else pd.NA,
            "n_policies_remaining": int(a["n_policies_in_force_raw"]) if raw_known else pd.NA,
            "value_status": "measured" if raw_known else "unavailable",
            "cause": "",
        })

        floor_removed = (
            int(a["n_tracts_in_force_raw"]) - int(entering)
            if (raw_known and entering_known) else pd.NA)
        rows.append({
            "year": year,
            "stage": f"C minimum-policy floor (>= {MIN_POLICIES_PER_TRACT}, cross-year rescue)",
            "direction": "removed",
            "n_tracts_removed": floor_removed,
            # 07's attrition record carries no policy count for the tracts the
            # floor removes, so this is genuinely unknown rather than zero.
            "n_policies_removed": pd.NA,
            "n_tracts_remaining": int(entering) if entering_known else pd.NA,
            "n_policies_remaining": pd.NA,
            "value_status": "measured" if entering_known else "unavailable",
            "cause": "tracts below the floor in every analysis year",
        })

        if df_unmatched is not None:
            u = df_unmatched[df_unmatched["year"] == year]
            for cause, grp in u.groupby("category"):
                restored = (cause == "vintage_rescued")
                rows.append({
                    "year": year,
                    "stage": "D ACS join",
                    "direction": "restored" if restored else "removed",
                    "n_tracts_removed": 0 if restored else int(len(grp)),
                    "n_policies_removed": 0 if restored else int(grp["n_policies"].sum()),
                    "n_tracts_remaining": pd.NA,
                    "n_policies_remaining": pd.NA,
                    "value_status": "measured",
                    "cause": (f"{cause} (rescued back into the sample)" if restored
                              else f"{cause} (dropped)"),
                })

        rows.append({
            "year": year,
            "stage": "retained analysis sample",
            "direction": "level",
            "n_tracts_removed": pd.NA,
            "n_policies_removed": pd.NA,
            "n_tracts_remaining": int(a["n_tracts"]),
            "n_policies_remaining": int(a["n_policies"]),
            "value_status": "measured",
            "cause": "",
        })
    return pd.DataFrame(rows)


def build_income_moe_diagnostic(
    df_fiar_by_year: dict[int, pd.DataFrame],
) -> pd.DataFrame:
    """
    How precisely the FIAR DENOMINATOR is measured (diagnostics).

    FIAR divides a premium by an ACS 5-year tract median income, and that income
    is an ESTIMATE with a published sampling error; 07 carries its MOE
    (income_moe) into the tract file. On a small tract the income is far from
    exact.

    The coefficient of variation is the standard measure:

        CV = (MOE / 1.645) / estimate

    1.645 because every ACS margin of error is published at the 90% level;
    dividing by it recovers the standard error. CV > 0.30 is the Census Bureau's
    own conventional marker of an estimate too imprecise to use on its own, and
    is the share reported here — as a MEASUREMENT, not as an exclusion rule. No
    tract is dropped by this function.

    Reported for the retained sample as a whole and, separately, for the TOP and
    BOTTOM FIAR deciles. The tails are where a denominator error matters most: a
    tract reaches the top decile either by having a genuinely high premium-to-
    income ratio or by having an understated income, and the two are
    indistinguishable from the ratio alone. If imprecision were concentrated in
    the tails, the shape of the distribution would be partly an artefact of
    measurement — which is a fact worth reporting whether or not it holds.
    """
    rows: list[dict[str, object]] = []
    for year in sorted(df_fiar_by_year):
        df = df_fiar_by_year[year]
        if "income_moe" not in df.columns:
            continue
        moe = df["income_moe"].to_numpy(dtype=float)
        inc = df["median_hh_income"].to_numpy(dtype=float)
        fiar = df[core.FIAR_DEF_CBO].to_numpy(dtype=float)
        with np.errstate(divide="ignore", invalid="ignore"):
            cv = (moe / ACS_MOE_Z_90) / inc
        usable = np.isfinite(cv) & (cv >= 0)

        d10, d90 = core_stats.weighted_quantiles(
            fiar, core.equal_weights(len(fiar)), [10, 90])
        all_label = "all retained tracts"     # the row the MOE counts sit on
        groups = {
            all_label: usable,
            GL.label("fiar_decile_low"): usable & (fiar <= d10),
            GL.label("fiar_decile_high"): usable & (fiar >= d90),
        }
        for label, mask in groups.items():
            sel = cv[mask]
            q = (core_stats.weighted_quantiles(sel, core.equal_weights(len(sel)),
                                         [10, 25, 50, 75, 90, 95])
                 if sel.size else [float("nan")] * 6)
            rows.append({
                "year": year,
                "group": label,
                "n_tracts_in_group": int(mask.sum()),
                "n_tracts_without_moe": int((~usable).sum()) if label == all_label else pd.NA,
                "share_without_moe": (float((~usable).mean())
                                      if label == all_label else pd.NA),
                "cv_p10": q[0], "cv_p25": q[1], "cv_p50": q[2],
                "cv_p75": q[3], "cv_p90": q[4], "cv_p95": q[5],
                "cv_mean": float(np.mean(sel)) if sel.size else float("nan"),
                "share_cv_above_30pct": (float((sel > 0.30).mean())
                                         if sel.size else float("nan")),
                "n_cv_above_30pct": int((sel > 0.30).sum()) if sel.size else 0,
                "cv_definition": "CV = (MOE / 1.645) / estimate; MOE published at 90%",
                "moe_source_column": (str(df["income_moe_source_column"].iloc[0])
                                      if "income_moe_source_column" in df.columns
                                      else "unknown"),
                "role": (f"DIAGNOSTIC: measures how precisely the "
                         f"{GL.label('FIAR', False)} denominator is "
                         "estimated. No tract is excluded by this table, and no SQ1 "
                         "result depends on it."),
                "tail_note": (
                    "a tract reaches the top FIAR decile either by a genuinely high "
                    "ratio or by an understated income; the two cannot be told apart "
                    "from the ratio alone, which is why the tails are reported "
                    "separately"),
            })
    return pd.DataFrame(rows)


def build_illustrative_tables(
    df: pd.DataFrame,
    year: int,
    top_n: int = TOP_N,
) -> dict[str, pd.DataFrame]:
    """
    Illustrative tract rankings. NOT a robustness check and NOT part of the H1
    answer — concrete examples that anchor the narrative.

    The thesis-facing rankings use the approved min-10 sample (the retained
    frame is already floored at 10). A no-floor ranking is also produced but is
    written only to diagnostics/ under an explicitly UNSTABLE name, because
    with one or two policies a tract "median" is a single contract.

    *df* is the year's FIAR frame, *year* the analysis year, *top_n* the
    rows per ranking. Returns {top_fiar, top_premium}.
    """
    cols = ["fips11", "propertyState", "n_policies", "median_premium",
            "mean_premium", "median_hh_income", core.FIAR_DEF_CBO]
    keep = [c for c in cols if c in df.columns]

    top_fiar = (df.sort_values([core.FIAR_DEF_CBO, "n_policies"], ascending=[False, False])
                  .head(top_n)[keep].reset_index(drop=True))
    top_prem = (df.sort_values(["median_premium", "n_policies"], ascending=[False, False])
                  .head(top_n)[keep].reset_index(drop=True))
    for t in (top_fiar, top_prem):
        t.insert(0, "year", year)
        t["fiar_cbo_percent"]  = 100.0 * t[core.FIAR_DEF_CBO]
        t["sample_definition"] = SAMPLE_DEFINITION
    return {"top_fiar": top_fiar, "top_premium": top_prem}


def build_unstable_ranking(
    con: duckdb.DuckDBPyConnection,
    nfip_path: str,
    year: int,
    top_n: int = TOP_N,
) -> pd.DataFrame:
    """The no-policy-floor top-premium ranking, for diagnostics only. Labelled
    UNSTABLE in the filename and in a column, because most rows carry 1-4
    policies and their 'median' is one contract.

    *con* is an open DuckDB connection, *nfip_path* the analysis extract,
    *year* the analysis year, *top_n* the rows. Returns the ranking frame."""
    df = con.execute(f"""
        SELECT lpad(CAST(censusTract AS VARCHAR), 11, '0') AS fips11,
               any_value(propertyState)  AS propertyState,
               COUNT(*)                  AS n_policies,
               median(policyCost)        AS median_premium
        FROM read_parquet('{nfip_path}')
        WHERE {_MATCH.in_force_predicate(year)}
        GROUP BY 1
        ORDER BY median_premium DESC, n_policies DESC
        LIMIT {top_n}
    """).df()
    df.insert(0, "year", year)
    df["stability_warning"] = (
        "UNSTABLE: no minimum-policy floor; a tract median may rest on a single "
        "contract. Never use for thesis-facing rankings.")
    return df


# =============================================================
# 10  REPORTING  (printing only — never recomputes a statistic)
# =============================================================

def report_header() -> None:
    """Print the report header: the SQ1 research question and the hypothesis
    (RESEARCH_QUESTION, HYPOTHESIS). No argument; returns nothing."""
    print("=" * 70)
    print("SQ1 - Post-RR 2.0 flood-insurance affordability burden")
    print("=" * 70)
    print(f"\nSQ1: {RESEARCH_QUESTION}")
    print(f"\n{HYPOTHESIS}")


def report_sample_and_definitions(df_audit: pd.DataFrame) -> None:
    """Print section 1, sample and definitions: per year its role (primary H1 year
    or context), tracts and policies retained, the year description derived from
    its Risk Rating 2.0 share and the ACS match rate.

    *df_audit* is table 01. Returns nothing."""
    print(f"\n{'-' * 70}\n1. Sample and definitions\n{'-' * 70}")
    for _, a in df_audit.iterrows():
        role = "PRIMARY H1 YEAR" if a["is_primary_h1_year"] else "context"
        print(f"  {int(a['year'])} [{role}]: {int(a['n_tracts']):,} tracts, "
              f"{int(a['n_policies']):,} policies, "
              f"{100 * float(a['share_policies_rr2']):.4f}% RR 2.0-rated "
              f"({int(a['n_policies_not_rr2']):,} not RR 2.0-rated).")
        print(f"        {a['year_description']}")
        if "acs_match_rate" in a and np.isfinite(float(a.get("acs_match_rate", np.nan))):
            print(f"        ACS match rate {100 * float(a['acs_match_rate']):.2f}%; "
                  f"{int(a['n_tracts_vintage_rescued']):,} tracts vintage-rescued; "
                  f"{int(a['n_counties']):,} counties.")
    print(f"\n  Counting unit        : {_MATCH.counting_unit_label(PRIMARY_YEAR)}")
    if IN_FORCE_MODE == "window":
        print("  !! IN_FORCE_MODE = 'window' counts policy TERMS, not policies in")
        print("     force. Window mode is retired (docs/decisions_sq1.md D-CU) and")
        print("     must NOT be used for thesis-facing numbers.")
    print(f"  Minimum-policy floor : {MIN_POLICIES_PER_TRACT} in-force policies per tract")
    print(f"  FIAR_CBO             : {core.fiar_formula(core.FIAR_DEF_CBO, BASIS)}")
    print(f"  Equal tract weighting: {core.WEIGHTING_INTERPRETATION[core.WEIGHT_EQUAL]}")
    print(f"  Policy weighting     : {core.WEIGHTING_INTERPRETATION[core.WEIGHT_POLICY]}")
    print(f"  Sample               : {SAMPLE_DEFINITION}")


def report_distribution(df_dist: pd.DataFrame, year: int, mode: str) -> None:
    """Print section 2, the national FIAR distribution of *year*.

    *df_dist* is table 02; *mode* is one of REPORT_MODES ("summary", "full", "debug"). The
    summary shows the headline statistics with their intervals, full and debug every row.
    Returns nothing."""
    print(f"\n{'-' * 70}\n2. National {year} FIAR distribution\n{'-' * 70}")
    print(f"  FIAR_CBO = {core.fiar_formula(core.FIAR_DEF_CBO, BASIS)}, as % of household income.")

    cbo = df_dist[df_dist["fiar_definition"] == core.FIAR_DEF_CBO]
    # The percentile and threshold columns are GENERATED from the same constants
    # the producer used, so adding or moving a burden threshold cannot leave
    # this reporter indexing a key that is not there.
    pct_cols = list(core.DISTRIBUTION_PERCENTILES)
    thr_keys = core.share_above_keys()
    head = ("  Weighting     "
            + "".join(f"{'P' + str(q):>7}" for q in pct_cols)
            + f"{'IQR':>8}{'P90/P50':>9}{'P95/P50':>9}"
            + "".join(f"{'>' + f'{100 * t:g}%':>9}" for t in core.BURDEN_THRESHOLDS))
    print("\n" + head)
    for weighting, label in ((core.WEIGHT_EQUAL, "Tract (equal)"),
                             (core.WEIGHT_POLICY, "Policy")):
        s = cbo[cbo["weighting"] == weighting].set_index("statistic")["estimate"]
        print(f"  {label:<14}"
              + "".join(f"{100 * s[f'P{q}']:7.2f}" for q in pct_cols)
              + f"{100 * s['iqr']:8.2f}"
              + f"{s['p90_p50']:9.2f}{s['p95_p50']:9.2f}"
              + "".join(f"{100 * s[k]:8.1f}%" for k in thr_keys))

    row0 = cbo.iloc[0]
    print(f"\n  n_tracts = {int(row0['n_tracts']):,}   n_policies = {int(row0['n_policies']):,}")
    print("  The two rows are DIFFERENT estimands, not two views of one number:")
    print(f"    Tract (equal) = {core.WEIGHTING_INTERPRETATION[core.WEIGHT_EQUAL]}")
    print(f"    Policy        = {core.WEIGHTING_INTERPRETATION[core.WEIGHT_POLICY]}")

    if mode in ("full", "debug"):
        print("\n  [full] every statistic, as stored (decimal ratios):")
        show = df_dist[["fiar_definition", "weighting", "statistic",
                        "estimate", "ci_low", "ci_high",
                        "estimate_percent", "unit"]]
        print(show.to_string(index=False, float_format=lambda v: f"{v:.6f}"))
        r0 = df_dist.iloc[0]
        print(f"\n  [full] every statistic carries a {float(r0['ci_level']):.0f}% "
              f"{r0['bootstrap_unit']} bootstrap interval "
              f"({int(r0['valid_draws']):,}/{int(r0['bootstrap_draws']):,} valid draws, "
              f"seed {int(r0['seed'])}). {r0['shared_resample']}.")


def report_benchmarks(df_bench: pd.DataFrame, mode: str) -> None:
    """Print section 3, the comparison with the CBO (2017) benchmark: the
    aggregation, the inference and the fixed-benchmark caveat, then the
    estimate, its interval, the benchmark and the effect sizes.

    *df_bench* is table 03; *mode* is one of REPORT_MODES ("summary", "full", "debug"). Returns
    nothing."""
    print(f"\n{'-' * 70}\n3. Comparison with the pre-reform benchmark\n{'-' * 70}")
    print("  Aggregation: equally-weighted median across retained tracts.")
    print(f"  {core.CBO_AGGREGATION_JUSTIFICATION}.")
    print(f"  Inference  : 95% percentile CI, {BOOTSTRAP_UNIT} bootstrap, "
          f"{int(df_bench['bootstrap_draws'].iloc[0]):,} draws.")
    print("  The benchmark is FIXED: the source publishes no sampling uncertainty,")
    print("  so the interval covers only this study's estimate.")

    print(f"\n  {'Bench':<6} {'Role':<10} {'Estimate':>9} {'95% CI':>17} {'Bench':>7} "
          f"{'Diff pp':>8} {'Rel %':>7}  Reading")
    for _, r in df_bench.iterrows():
        ci = f"[{100 * float(r['ci_low']):.2f}, {100 * float(r['ci_high']):.2f}]"
        print(f"  {r['benchmark_id']:<6} {r['benchmark_role']:<10} "
              f"{100 * float(r['estimate']):8.2f}% {ci:>17} "
              f"{100 * float(r['benchmark_value']):6.2f}% "
              f"{float(r['difference_percentage_points']):+8.2f} "
              f"{float(r['relative_difference_percent']):+6.1f}%  "
              f"{'benchmark OUTSIDE CI' if not r['benchmark_inside_ci'] else 'benchmark inside CI'}"
              f", {r['direction']}")

    for _, r in df_bench.iterrows():
        print(f"\n  {r['benchmark_id']} ({r['comparability_status']}) - {r['benchmark_source']}")
        print(f"    project analog : {r['project_fiar_formula']}")
        print(f"    {r['conclusion']}")
        print(f"    what the sample buys: median building coverage "
              f"${float(r['sample_median_building_coverage']):,.0f} "
              f"(mean ${float(r['sample_mean_building_coverage']):,.0f}); "
              f"median building+contents ${float(r['sample_median_total_coverage']):,.0f}; "
              f"{100 * float(r['share_policies_at_building_limit']):.1f}% at the "
              f"${float(r['statutory_building_coverage_limit']):,.0f} statutory limit, "
              f"{100 * float(r['share_policies_with_contents']):.1f}% with contents cover.")
        if mode in ("full", "debug"):
            print(f"    [full] n_tracts={int(r['n_tracts']):,} n_policies={int(r['n_policies']):,} "
                  f"valid_draws={int(r['valid_draws']):,}/{int(r['bootstrap_draws']):,} "
                  f"seed={int(r['seed'])}")
            print(f"    [full] inferential status: {r['inferential_status']}")

    report_premium_and_coverage_benchmarks(df_bench)


def report_premium_and_coverage_benchmarks(df_bench: pd.DataFrame) -> None:
    """The two comparisons that do not involve the income denominator.

    Printed under their own heading because they answer a different question
    from the ratio above: not "is the burden higher", but "are the price and the
    quantity behind that burden comparable at all".
    """
    r = df_bench.iloc[0]
    print(f"\n{'-' * 70}\n3a. Premium and coverage against CBO (no income denominator)"
          f"\n{'-' * 70}")
    print("  These comparisons do not use the income denominator, so they are free of")
    print("  the gap that keeps the ratio comparison a close analog rather than a")
    print("  replication: CBO's denominator population.")

    print("\n  PREMIUM — policy-level median annual premium")
    print(f"    CBO benchmark : ${float(r['cbo_premium_benchmark_usd']):,.0f} nominal "
          f"({r['cbo_premium_benchmark_data_date']}), "
          f"${float(r['cbo_premium_benchmark_real_usd']):,.0f} in "
          f"{int(r['premium_deflator_to_year'])} dollars")
    print(f"    deflator      : CPI-U {int(r['premium_deflator_from_year'])}"
          f"->{int(r['premium_deflator_to_year'])} = "
          f"{float(r['premium_deflator']):.4f} "
          f"({float(r['cpi_u_analysis_year']):.3f} / "
          f"{float(r['cpi_u_benchmark_year']):.3f}, {r['premium_deflator_series_id']})")
    print(f"    universe      : {r['cbo_premium_benchmark_universe']}")
    print(f"\n    {'Snapshot':<26} {'Median':>10} {'vs CBO nominal':>16} {'vs CBO real':>13}")
    for date_col, val_col, nom_col, real_col, tag in (
        ("project_median_premium_cbo_aligned_date",
         "project_median_premium_cbo_aligned_usd",
         "premium_difference_nominal_percent_cbo_aligned",
         "premium_difference_real_percent_cbo_aligned", "  <- CBO-ALIGNED"),
        ("project_median_premium_primary_snapshot_date",
         "project_median_premium_primary_snapshot_usd",
         "premium_difference_nominal_percent_primary_snapshot",
         "premium_difference_real_percent_primary_snapshot", "  (primary snapshot)"),
    ):
        # A row is ABSENT, not zero, when the counting unit cannot produce it:
        # under IN_FORCE_MODE = "window" there is no snapshot date to align, so
        # the CBO-aligned median does not exist and is not invented here.
        if pd.isna(r[val_col]):
            continue
        print(f"    {str(r[date_col]):<26} ${float(r[val_col]):9,.0f} "
              f"{float(r[nom_col]):+15.1f}% {float(r[real_col]):+12.1f}%{tag}")
    if not bool(r["premium_comparison_aligned_available"]):
        print(f"    CBO-aligned date NOT AVAILABLE: "
              f"{r['premium_comparison_aligned_unavailable_reason']}.")
    print(f"\n    {r['premium_comparison_snapshot_note']}.")
    print(f"    Limitations: {r['premium_comparison_limitations']}.")

    print("\n  COVERAGE — median structure + contents, NOMINAL ONLY")
    print(f"    CBO benchmark : ${float(r['cbo_coverage_benchmark_usd']):,.0f}")
    print(f"    this project  : ${float(r['project_median_total_coverage_usd']):,.0f} "
          f"({float(r['coverage_difference_nominal_percent']):+.1f}%)")
    print(f"    {r['coverage_comparison_deflation_reason']}.")
    print(f"    Limitations: {r['coverage_comparison_limitations']}.")


def report_band(df_band: pd.DataFrame, mode: str) -> None:
    """Print section 3b, where the bulk of the distribution sits: the share inside
    CBO's band and the central two-thirds interval, with the unit (tracts) and
    the reminder that this does not enter the H1 verdict.

    *df_band* is table 07; *mode* is one of REPORT_MODES ("summary", "full", "debug"). Returns
    nothing."""
    r0 = df_band.iloc[0]
    ref_lo, ref_hi = 100 * float(r0["reference_band_low"]), 100 * float(r0["reference_band_high"])
    unit = str(r0["reference_band_share_unit"])
    print(f"\n{'-' * 70}\n3b. Where the bulk of the distribution sits (descriptive)\n{'-' * 70}")
    print(f"  CBO reports about {100 * float(r0['reference_band_share']):.0f}% of {unit} "
          f"between {ref_lo:.1f}% and {ref_hi:.1f}% of income.")
    print(f"  The unit is {unit.upper()}: CBO's two thirds is two thirds of the RATIOS, and a")
    print("  ratio is one tract's median premium over that tract's median income.")
    print("  This is a comparison of SPREAD and does NOT enter the H1 verdict, which")
    print("  is decided by the median comparison in section 3 alone.")

    comparable = df_band[df_band["comparable_to_reference"].astype(bool)]
    other      = df_band[~df_band["comparable_to_reference"].astype(bool)]

    header = (f"\n  {'Weighting':<14} {'In CBO range':>13} {'vs CBO':>8}   "
              f"{'Central 2/3 ({})'.format(str(r0['central_mass_percentiles'])):>26} "
              f"{'Width':>7} {'Overlap':>8}")

    def _row(r: pd.Series) -> None:
        label = "Tract (equal)" if r["weighting"] == core.WEIGHT_EQUAL else "Policy"
        band = (f"{100 * float(r['central_band_low']):.2f}% - "
                f"{100 * float(r['central_band_high']):.2f}%")
        # "n/a" rather than a number wherever the estimands do not match. A dash
        # in this column is the whole point of the restriction.
        diff = r["share_difference_percentage_points"]
        diff_s = "    n/a" if pd.isna(diff) else f"{float(diff):+7.1f}"
        print(f"  {label:<14} {100 * float(r['share_inside_reference_band']):12.1f}% "
              f"{diff_s}   "
              f"{band:>26} "
              f"{float(r['band_width_ratio']):6.2f}x "
              f"{100 * float(r['band_overlap_coefficient']):7.0f}%")

    print(f"\n  COMPARABLE TO THE CBO REFERENCE SHARE (a share of {unit}):")
    print(header)
    for _, r in comparable.iterrows():
        _row(r)

    if len(other):
        print("\n  NOT COMPARABLE TO THE CBO REFERENCE SHARE — reported for this")
        print("  project's own distribution only. These rows measure a share of POLICIES;")
        print(f"  CBO's two thirds is a share of {unit}. The two are different estimands, so")
        print("  the 'vs CBO' cell is n/a by construction and not by absence of data.")
        print(header)
        for _, r in other.iterrows():
            _row(r)

    print(f"\n  'vs CBO' is percentage points against CBO's ~"
          f"{100 * float(r0['reference_band_share']):.0f}% of {unit}; 'Width' is the "
          f"central-two-thirds")
    print("  span relative to the CBO range; 'Overlap' is the shared span as a share of the")
    print("  combined span. The central-two-thirds interval IS comparable under both")
    print("  weightings: it is a property of this project's own distribution.")
    print("  The CBO range is FIXED: the source publishes no uncertainty for it.")

    for _, r in df_band.iterrows():
        label = "Tract (equal)" if r["weighting"] == core.WEIGHT_EQUAL else "Policy"
        print(f"\n  {label}: {r['conclusion']}")
        if mode in ("full", "debug"):
            print(f"    [full] 95% CI: share in range "
                  f"[{100 * float(r['share_inside_reference_band_ci_low']):.1f}%, "
                  f"{100 * float(r['share_inside_reference_band_ci_high']):.1f}%]; "
                  f"lower edge [{100 * float(r['central_band_low_ci_low']):.2f}%, "
                  f"{100 * float(r['central_band_low_ci_high']):.2f}%]; "
                  f"upper edge [{100 * float(r['central_band_high_ci_low']):.2f}%, "
                  f"{100 * float(r['central_band_high_ci_high']):.2f}%] "
                  f"({int(r['valid_draws']):,}/{int(r['bootstrap_draws']):,} valid draws)")
            print(f"    [full] midpoint shift "
                  f"{float(r['band_midpoint_shift_pp']):+.2f} pp "
                  f"({100 * float(r['band_midpoint']):.2f}% vs "
                  f"{100 * float(r['reference_band_midpoint']):.2f}%)")


def report_h1(df_h1: pd.DataFrame) -> None:
    """Print section 4, the H1 conclusion: the hypothesis, the CBO benchmark, the
    verdict, the thesis-ready sentence, whether a causal claim is permitted and
    the main limitation.

    *df_h1* is table 04 (one row). Returns nothing."""
    r = df_h1.iloc[0]
    print(f"\n{'-' * 70}\n4. H1 conclusion\n{'-' * 70}")
    print(f"  {HYPOTHESIS}")
    print(f"\n  CBO (2017), {core.COMPARABILITY_CLOSE} - the ONLY benchmark deciding H1: "
          f"H1 {r['cbo_verdict']}")
    print(f"\n  VERDICT: {r['overall_h1_verdict']}")
    print(f"\n  {r['thesis_ready_conclusion']}")
    print(f"\n  Causal claim permitted: {bool(r['causal_claim_permitted'])}.")
    print(f"  Limitation: {r['main_limitation']}")
    print(f"\n  {APPENDIX_POINTER}")
    print("  That comparison is supplementary and does not enter this verdict.")


def report_context(df_ctx: pd.DataFrame, mode: str) -> None:
    """Print the context on the earlier year (table 05): one line in summary
    mode, every quantity otherwise.

    *df_ctx* is table 05; *mode* is one of REPORT_MODES ("summary", "full", "debug"). Returns
    nothing."""
    if mode == "summary":
        return
    # The heading names the earlier year by what its RR 2.0 share MEASURES, read
    # out of the table rather than assumed: under the annual window that year is
    # a transition year, under a snapshot it is not, and a fixed heading would be
    # wrong in one of the two cases.
    ctx_rows = df_ctx[df_ctx["year"] == CONTEXT_YEAR]
    ctx_label = (str(ctx_rows.iloc[0]["role"]).replace("context year - ", "")
                 if len(ctx_rows) else "context year")
    print(f"\n{'-' * 70}\n[full] Earlier-year context ({CONTEXT_YEAR} -> "
          f"{PRIMARY_YEAR})\n{'-' * 70}")
    print(f"  Context only. {CONTEXT_YEAR} measures as: {ctx_label}.")
    print(f"  Nothing here identifies an RR 2.0 effect, because "
          f"{NO_PRE_REFORM_YEAR_REASON}.")
    print(f"\n  {'Year':<6} {'RR2.0':>8} {'CBO ew':>8} {'PW P50':>8} "
          f"{'Median premium (policy level)':>32}")
    for _, r in df_ctx.iterrows():
        print(f"  {int(r['year']):<6} {100 * float(r['share_policies_rr2']):7.2f}% "
              f"{core.format_pct(float(r['fiar_cbo_equal_weighted_median'])):>8} "
              f"{core.format_pct(float(r['fiar_cbo_policy_weighted_p50'])):>8} "
              f"  ${float(r['policy_level_median_premium_nominal']):>8,.0f} nominal / "
              f"${float(r['policy_level_median_premium_real']):>8,.0f} real")
    print(f"\n  {'Year':<6} {'Median building cover':>22} {'At $250k limit':>15} "
          f"{'With contents':>14} {'Median bldg+contents':>21}")
    for _, r in df_ctx.iterrows():
        print(f"  {int(r['year']):<6} "
              f"${float(r['policy_level_median_building_coverage']):>21,.0f} "
              f"{100 * float(r['share_policies_at_building_limit']):14.1f}% "
              f"{100 * float(r['share_policies_with_contents']):13.1f}% "
              f"${float(r['policy_level_median_total_coverage']):>20,.0f}")
    print("  Coverage is NOT deflated: the statutory limit is a nominal cap.")

    print("\n  NOTE: 'median premium' above is the TRUE policy-level median of in-force")
    print("  policyCost in the retained sample. The column")
    print("  policy_weighted_mean_of_tract_median_premiums in table 05 is a weighted")
    print("  MEAN of tract medians - a different statistic, named accordingly.")


def report_illustrations(tables: dict[str, pd.DataFrame], mode: str) -> None:
    """Print the illustrative tract rankings - full and debug modes only; they
    are illustration, not robustness and not part of H1.

    *tables* is build_illustrative_tables' {top_fiar, top_premium}; *mode* is one of
    REPORT_MODES ("summary", "full", "debug"). Returns nothing."""
    if mode not in ("full", "debug"):
        return
    print(f"\n{'-' * 70}\n[full] Illustrative tract rankings ({PRIMARY_YEAR}, min-"
          f"{MIN_POLICIES_PER_TRACT} sample)\n{'-' * 70}")
    print("  Illustration only - not a robustness check and not part of the H1 answer.")
    for key, title in (("top_fiar", f"Top {TOP_N} tracts by FIAR_median"),
                       ("top_premium", f"Top {TOP_N} tracts by median premium")):
        t = tables[key].copy()
        t["median_premium"] = t["median_premium"].map(lambda v: f"${v:,.0f}")
        t["median_hh_income"] = t["median_hh_income"].map(lambda v: f"${v:,.0f}")
        t["FIAR"] = t["fiar_cbo_percent"].map(lambda v: f"{v:.2f}%")
        print(f"\n  {title}")
        print(t[["fips11", "propertyState", "n_policies", "median_premium",
                 "median_hh_income", "FIAR"]].to_string(index=False))


def report_robustness_pointer() -> None:
    """Print section 5: where the robustness checks (09b, for this basis) and the
    Choi appendix (09d) live, and that this run neither executes nor reads them.
    No argument; returns nothing."""
    print(f"\n{'-' * 70}\n5. Robustness and supplementary analyses\n{'-' * 70}")
    print("  Robustness checks are implemented separately in")
    print(f"      src/09b_SQ1_robustness.py --income-basis {BASIS.basis}")
    print("  They are not executed, read, or concluded on by this script. No")
    print("  statement about robustness may be made from this run alone.")
    print(f"\n  {APPENDIX_POINTER}")
    print("  It is likewise not executed or read here.")


def report_manifest(manifest: dict[str, object], written: list[str]) -> None:
    """Print section 6: every output written, the manifest, the log and the
    runtime, flagging a dirty working tree.

    *manifest* is the run's manifest, *written* the files written. Returns
    nothing."""
    print(f"\n{'-' * 70}\n6. Primary outputs\n{'-' * 70}")
    for path in written:
        print(f"  {path}")
    print(f"\n  Manifest : {manifest['manifest_path']}")
    print(f"  Log      : {PATHS.primary_log.replace(os.sep, '/')}")
    print(f"  Runtime  : {manifest['runtime_seconds']:.1f}s   "
          f"git {manifest['git']['commit'] or 'n/a'}"                       # type: ignore[index]
          f"{' (DIRTY working tree)' if manifest['git']['working_tree_dirty'] else ''}")  # type: ignore[index]


def report_debug(df_attrition: pd.DataFrame, input_hashes: dict[str, str], mode: str) -> None:
    """Print the attrition table and the input digests - debug mode only.

    *df_attrition* is the sample attrition and reconciliation table, *input_hashes* maps each
    input to its sha256; *mode* is one of REPORT_MODES ("summary", "full", "debug"). Returns
    nothing."""
    if mode != "debug":
        return
    print(f"\n{'-' * 70}\n[debug] Sample attrition and reconciliation\n{'-' * 70}")
    print(df_attrition.to_string(index=False))
    print("\n[debug] Input SHA-256:")
    for path, digest in input_hashes.items():
        print(f"  {digest[:16]}...  {path}")


# =============================================================
# 11  OUTPUT  (receives completed result objects; performs no computation)
# =============================================================

def write_manifest(
    base_dir: str,
    inputs: dict[str, str],
    outputs: list[str],
    warnings: list[str],
    runtime_s: float,
    df_bench: pd.DataFrame,
    df_audit: pd.DataFrame,
    df_band: pd.DataFrame,
    stale_log: list[dict[str, str]],
    git: dict[str, object],
    input_paths_abs: list[str],
    producer_stale: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    """Reproducibility manifest for the PRIMARY run. Contains no absolute user
    paths: every path is project-relative.

    *inputs* maps each input's project-relative path to its sha256 (recorded
    through core_io.input_record), *input_paths_abs* lists them absolute;
    *outputs*, *warnings*, *runtime_s*, *stale_log*, *git* and *producer_stale*
    are recorded as given; *df_bench*, *df_audit* and *df_band* give the result
    blocks. Writes the basis's sq1_primary_manifest.json and returns it."""
    manifest_path = os.path.join(base_dir, PATHS.primary_manifest)

    extra: dict[str, object] = {
        "role": "primary",
        "research_question": RESEARCH_QUESTION,
        "hypothesis": HYPOTHESIS,
        "hypothesis_direction": "one-sided (above benchmark), approved 2026-07-27",
        # D4.4: with content_sha256 for an untracked intermediate (F-135)
        "inputs": [core_io.input_record(p, h, base_dir) for p, h in inputs.items()],
        "years": {"primary_h1_year": PRIMARY_YEAR, "context_year": CONTEXT_YEAR},
        # WHICH DENOMINATOR this run used. Recorded because the FIAR numerator
        # and the aggregation are identical across bases: without this block, two
        # manifests describing two different estimands are indistinguishable.
        # 09b reads it and refuses to run against a primary tree built on another
        # basis.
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
        # What ONE counted record is. Recorded here because n_policies keeps its
        # name across the counting-unit correction: a manifest without this block
        # cannot tell a reader whether its counts are policies or policy terms.
        "counting_unit": {
            "in_force_mode": IN_FORCE_MODE,
            "snapshot_month_day": IN_FORCE_SNAPSHOT_MONTH_DAY,
            "exclude_cancelled_at_snapshot": EXCLUDE_CANCELLED_AT_SNAPSHOT,
            "resolved_snapshot_date": {
                str(y): _MATCH.in_force_snapshot_date(y) for y in YEARS
            },
            "sql_predicate": {str(y): _MATCH.in_force_predicate(y) for y in YEARS},
            "label": {str(y): _MATCH.counting_unit_label(y) for y in YEARS},
            "defined_in": "07_acs_nfip_match.in_force_predicate",
            "note": (
                "window mode counts policy TERMS, not policies, and exists only to "
                "reproduce pre-correction results; it must not be used for thesis "
                "outputs"),
        },
        "fiar_definitions": core.fiar_formulas(BASIS),
        "weighting_definitions": core.WEIGHTING_INTERPRETATION,
        "sample": {
            "definition": SAMPLE_DEFINITION,
            "min_policies_floor": MIN_POLICIES_PER_TRACT,
            "cross_year_rescue": (
                "a tract is retained for year Y if it clears the policy floor in ANY "
                "analysis year (applied in 07_acs_nfip_match.py)"),
            "vintage_rescue": (
                "a retired 2010-vintage tract receives an income reconstructed from "
                "its 2020 successors only where the Census 2020<->2010 relationship "
                "file defines a complete exact partition into available 2020 "
                "successors; tracts requiring geographic allocation, or lacking "
                "complete successor data, are excluded (applied in "
                "07_acs_nfip_match.py)"
                if BASIS.rescue_from_brackets else
                "this basis receives no vintage rescue: it has no bracket table that "
                "can be summed over an exact partition, and the one other estimator, "
                "an area-weighted average of successor medians, is withdrawn, so "
                "retired 2010-vintage tracts are excluded (applied in "
                "07_acs_nfip_match.py)"),
            "per_year": df_audit[[
                "year", "n_tracts", "n_policies", "share_policies_rr2",
                "n_policies_not_rr2", "year_description",
            ]].to_dict("records"),
        },
        "benchmarks": [
            {
                "id": r["benchmark_id"], "role": r["benchmark_role"],
                "value": r["benchmark_value"], "source": r["benchmark_source"],
                "project_fiar_definition": r["project_fiar_definition"],
                "project_aggregation": r["project_aggregation"],
                "comparability_status": r["comparability_status"],
                "estimate": r["estimate"], "ci_low": r["ci_low"], "ci_high": r["ci_high"],
                "benchmark_inside_ci": bool(r["benchmark_inside_ci"]),
                "verdict": r["h1_verdict_this_benchmark"],
            }
            for _, r in df_bench.iterrows()
        ],
        "sample_coverage": {
            "note": ("what the compared sample buys; descriptive context for the "
                     "premium-to-income ratio, not an input to any estimate"),
            "statutory_building_coverage_limit": NFIP_BUILDING_COVERAGE_LIMIT,
            "primary_year": {
                "year": PRIMARY_YEAR,
                "median_building_coverage":
                    float(df_bench["sample_median_building_coverage"].iloc[0]),
                "mean_building_coverage":
                    float(df_bench["sample_mean_building_coverage"].iloc[0]),
                "median_total_coverage":
                    float(df_bench["sample_median_total_coverage"].iloc[0]),
                "share_policies_at_building_limit":
                    float(df_bench["share_policies_at_building_limit"].iloc[0]),
                "share_policies_with_contents":
                    float(df_bench["share_policies_with_contents"].iloc[0]),
            },
        },
        "distributional_comparison": {
            "role": ("descriptive comparison of SPREAD against CBO's published "
                     "range; does not enter the H1 verdict"),
            "reference_band": list(core.CBO_BENCHMARK_BAND),
            "reference_band_share": core.CBO_BENCHMARK_BAND_SHARE,
            "reference_band_source": core.CBO_BENCHMARK_BAND_SOURCE,
            "central_mass_share": core.CENTRAL_MASS_SHARE,
            "per_weighting": df_band[[
                "weighting", "share_inside_reference_band",
                "share_inside_reference_band_ci_low", "share_inside_reference_band_ci_high",
                "share_difference_percentage_points", "central_band_low", "central_band_high",
                "band_width_ratio", "band_midpoint_shift_pp", "band_overlap_coefficient",
            ]].to_dict("records"),
        },
        "inference": {
            "bootstrap_unit": BOOTSTRAP_UNIT,
            "bootstrap_draws": N_BOOT,
            "valid_draws": {str(r["benchmark_id"]): int(r["valid_draws"])
                            for _, r in df_bench.iterrows()},
            "seed": RANDOM_SEED,
            "interval": "95% percentile bootstrap",
            "p_values": ("not reported: an ordinary bootstrap is centred on the observed "
                         "estimate, not on the null, so the share of draws beyond the "
                         "benchmark is not a valid hypothesis-test p-value"),
            "benchmark_uncertainty": "not available; benchmarks treated as fixed constants",
        },
        # Every superseded file considered, with BOTH paths and what was done
        # about it. A deletion announced only on the console is not a record.
        "superseded_outputs": stale_log,
        "robustness": {
            "executed_here": False,
            "implemented_in": f"src/09b_SQ1_robustness.py --income-basis {BASIS.basis}",
            "note": "This run makes no robustness claim.",
        },
    }
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="09_SQ1_national.py",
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
    core_io.write_manifest(manifest_path, manifest, base_dir)
    return manifest


def assert_no_other_basis_written(written: list[str]) -> None:
    """Fail loudly if this run wrote a tract file belonging to another basis.

    One owner per artefact: a run touches only its own basis's tract files,
    which is cheap enough to assert rather than to document.
    """
    others = [b for b in core.INCOME_BASIS_CHOICES if b != BASIS.basis]
    stray = [
        path for path in written
        if os.path.basename(path).startswith("fiar_tract_")
        and not os.path.basename(path).startswith(f"fiar_tract_{BASIS.basis}_")
    ]
    if stray:
        raise RuntimeError(
            f"Run for income basis {BASIS.basis!r} wrote tract file(s) belonging to "
            f"another basis: {stray}. Each run writes exactly one basis's data file "
            f"(other known bases: {others}).")


def remove_stale_outputs(base_dir: str, warnings: list[str]) -> list[dict[str, str]]:
    """
    Delete outputs that a canonical replacement supersedes, so a stale file can
    never sit beside its canonical replacement and be read by mistake — but ONLY
    when the canonical replacement actually exists on disk, and ONLY when this
    script owns it.

    The guard is the point. Deleting unconditionally would mean that a run which
    fails before writing its replacement leaves NEITHER file, turning a
    stale-data problem into a missing-data problem; and deleting a file whose
    replacement is produced by ANOTHER script would mean this script destroys an
    artefact it cannot recreate.

    Entries carry a concrete replacement PATH and the script that owns it:

      owner == this script  delete once the replacement exists; skip with a
                            warning if it does not
      owner == another      never delete; warn, naming the file and the script
                            that should produce its replacement

    Returns one record per file considered, for the manifest, so a deletion is
    recorded with both paths rather than only announced on the console.
    """
    this_script = "09_SQ1_national.py"
    # Each entry: RETIRED file -> (replacement path, the script that owns it).
    # Every key below is a superseded output that this run deletes or warns about;
    # none is ever read.
    superseded: dict[str, tuple[str, str]] = {
        # superseded by primary table 06
        "fiar_national_percentiles.csv": (
            f"{PATHS.primary_dir}/{OUT_PERCENTILES}".replace(os.sep, "/"), this_script),
        # superseded by primary table 03
        "fiar_h1_benchmark_test.csv": (
            f"{PATHS.primary_dir}/{OUT_BENCHMARK}".replace(os.sep, "/"), this_script),
        # superseded by 09c's gradient table (owned by 09c, never deleted here)
        "fiar_cer_gradient.csv": (
            f"output/tables/sq1/primary/response/{core_io.FIAR_RESPONSE_GRADIENT_TABLE}",
            "09c_FIAR_response_link.py"),
        # superseded by 09c's association table (owned by 09c, never deleted here)
        "fiar_cer_association.csv": (
            f"output/tables/sq1/primary/response/{core_io.FIAR_RESPONSE_ASSOCIATION_TABLE}",
            "09c_FIAR_response_link.py"),
    }

    log: list[dict[str, str]] = []
    for name, (replacement, owner) in superseded.items():
        stale_rel = f"{PROCESSED_DATA_DIR}{name}".replace(os.sep, "/")
        path = os.path.join(base_dir, PROCESSED_DATA_DIR, name)
        if not os.path.exists(path):
            continue

        replacement_exists = os.path.exists(os.path.join(base_dir, replacement))

        if owner != this_script:
            warnings.append(
                f"stale output {stale_rel} left in place: its replacement "
                f"{replacement} is produced by {owner}, not by this script. Run "
                f"{owner} and delete {stale_rel} there or by hand.")
            log.append({"stale_path": stale_rel, "replacement_path": replacement,
                        "owner": owner, "action": "kept (owned by another script)"})
            continue

        if not replacement_exists:
            warnings.append(
                f"stale output {stale_rel} left in place: its replacement "
                f"{replacement} does not exist yet, and deleting the old file "
                f"would leave neither.")
            log.append({"stale_path": stale_rel, "replacement_path": replacement,
                        "owner": owner, "action": "kept (replacement absent)"})
            continue

        os.remove(path)
        warnings.append(f"removed stale output {stale_rel} "
                        f"(superseded by {replacement})")
        log.append({"stale_path": stale_rel, "replacement_path": replacement,
                    "owner": owner, "action": "deleted"})
    return log


# =============================================================
# 12  MAIN  (orchestration only)
# =============================================================

def _resolve_run_dirs() -> tuple[str, str, str, str, str, str]:
    """Every root and directory main() works with, resolved in ONE place.

    09 is primary-only (PASS-1), so base_dir and RUN_ROOT coincide;
    docs/decisions_sq1.md X-025 records why the result tables join base_dir."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)
    primary_dir = os.path.join(base_dir, PATHS.primary_dir)
    illus_dir   = os.path.join(base_dir, PATHS.illustrative_dir)
    diag_dir    = os.path.join(base_dir, PATHS.diagnostics_dir)
    nfip_path   = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME)
    return base_dir, proc_dir, primary_dir, illus_dir, diag_dir, nfip_path


def _build_and_write_tract_files(proc_dir: str, base_dir: str,
                                 written: list[str]) -> dict[int, pd.DataFrame]:
    """The shared fiar_tract file of every year, built, validated and written."""
    # ---- compute ------------------------------------------------------
    # EXACTLY ONE basis, EXACTLY ONE tract file per year. Every frame is checked
    # against the basis this run was invoked with before anything is written, so
    # a mismatched matched_tract file fails here rather than producing a table
    # whose denominator column says one thing and whose numbers say another.
    df_fiar_by_year: dict[int, pd.DataFrame] = {}
    for year in YEARS:
        label   = f"fiar_tract_{BASIS.basis}_{year}"
        df_fiar = build_fiar_tract(load_matched_tracts(proc_dir, year, BASIS.basis))
        core.validate_fiar_frame(df_fiar, label)
        core.assert_frame_basis(df_fiar, BASIS, label)
        out_path = os.path.join(
            proc_dir, FIAR_TRACT_FILENAME_TMPL.format(basis=BASIS.basis, year=year))
        df_fiar.to_parquet(out_path, index=False)
        written.append(core_io.project_relative(out_path, base_dir))
        df_fiar_by_year[year] = df_fiar
    return df_fiar_by_year


def _read_match_bookkeeping(
    proc_dir: str, warnings: list[str],
) -> tuple[str, pd.DataFrame | None, str, pd.DataFrame | None]:
    """07's two bookkeeping tables (raw in-force counts, unmatched tracts), where present."""
    counts_name = FIAR_SAMPLE_COUNTS_FILENAME_TMPL.format(basis=BASIS.basis)
    counts_path = os.path.join(proc_dir, counts_name)
    df_counts = (pd.read_csv(counts_path).set_index("year")
                 if os.path.exists(counts_path) else None)
    unmatched_name = UNMATCHED_TRACTS_FILENAME_TMPL.format(basis=BASIS.basis)
    unmatched_path = os.path.join(proc_dir, unmatched_name)
    df_unmatched = (pd.read_csv(unmatched_path, dtype={"fips11": str})
                    if os.path.exists(unmatched_path) else None)
    if df_counts is None:
        warnings.append(f"{counts_name} absent — raw in-force totals unavailable")
    if df_unmatched is None:
        warnings.append(f"{unmatched_name} absent — ACS match rate unavailable")
    return counts_path, df_counts, unmatched_path, df_unmatched


def _audit_primary_year(
    df_fiar_by_year: dict[int, pd.DataFrame], df_counts: pd.DataFrame | None,
    df_unmatched: pd.DataFrame | None, warnings: list[str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Table 01 and the primary-year frame; refuses a primary year that is not fully
    rated under RR 2.0 and reconciles its counts."""
    df_audit = build_sample_audit(df_fiar_by_year, df_counts, df_unmatched)

    primary = df_fiar_by_year[PRIMARY_YEAR]
    audit_primary = df_audit[df_audit["year"] == PRIMARY_YEAR].iloc[0]
    if float(audit_primary["share_policies_rr2"]) < RR2_FULL_IMPLEMENTATION_THRESHOLD:
        raise ValueError(
            f"{PRIMARY_YEAR} is only {100 * float(audit_primary['share_policies_rr2']):.2f}% "
            f"RR 2.0-rated, below the {100 * RR2_FULL_IMPLEMENTATION_THRESHOLD:.1f}% threshold "
            "required to describe it as fully implemented. Refusing to report it as the "
            "post-RR 2.0 year.")
    if int(audit_primary["n_policies_not_rr2"]) > 0:
        warnings.append(
            f"{PRIMARY_YEAR} retains {int(audit_primary['n_policies_not_rr2']):,} non-RR 2.0 "
            f"policies across {int(audit_primary['n_tracts_with_any_non_rr2']):,} tracts "
            f"({100 * float(audit_primary['share_policies_not_rr2']):.5f}% of policies); "
            "the year is described as effectively, not literally, 100% RR 2.0.")

    core.reconcile_counts(int(audit_primary["n_tracts"]), int(audit_primary["n_policies"]),
                          primary, f"{PRIMARY_YEAR} primary sample")
    return df_audit, primary


def _policy_level_block(
    nfip_path: str, df_fiar_by_year: dict[int, pd.DataFrame], primary: pd.DataFrame,
    cpi_u: dict[int, float], geo_paths: tuple[str, str],
) -> tuple[dict, dict, pd.DataFrame, dict[str, pd.DataFrame], pd.DataFrame]:
    """Everything that needs the policy-level file, inside ONE DuckDB connection.
    *geo_paths* is ct_geography_paths(): the two Census files the policy-level
    record renames Connecticut with (F-137)."""
    crosswalk_path, ct_relationship_path = geo_paths
    # The policy-level premium/coverage record is read FIRST: the benchmark
    # table reports the coverage behind its ratio, so the query has to precede
    # it.
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    try:
        premium_by_year = {
            year: policy_level_premium_and_coverage(
                con, nfip_path, df["fips11"], year,
                crosswalk_path=crosswalk_path, ct_relationship_path=ct_relationship_path)
            for year, df in df_fiar_by_year.items()
        }
        # The same statistics at CBO's snapshot date, for the premium comparison
        # in table 03. Only the date differs; the retained sample does not.
        #
        # SNAPSHOT MODE ONLY. Under IN_FORCE_MODE = "window" there is no snapshot
        # date to move: the counting unit is an overlap condition over a whole
        # calendar year, so "the median premium on 31 August" is not a quantity
        # that mode can produce. The comparison is then reported as unavailable
        # with that reason, rather than silently computed against a window figure
        # that would answer a different question.
        premium_cbo_aligned_by_year = (
            {
                year: policy_level_premium_and_coverage(
                    con, nfip_path, df["fips11"], year,
                    snapshot_month_day=CBO_ALIGNED_SNAPSHOT_MONTH_DAY,
                    crosswalk_path=crosswalk_path,
                    ct_relationship_path=ct_relationship_path)
                for year, df in df_fiar_by_year.items()
            }
            if IN_FORCE_MODE == "snapshot" else
            {year: None for year in df_fiar_by_year}
        )
        df_ctx = build_context_table(df_fiar_by_year, premium_by_year, cpi_u)
        illustrations = build_illustrative_tables(primary, PRIMARY_YEAR)
        df_unstable = build_unstable_ranking(con, nfip_path, PRIMARY_YEAR)
    finally:
        con.close()
    return premium_by_year, premium_cbo_aligned_by_year, df_ctx, illustrations, df_unstable


def _build_tables(
    primary: pd.DataFrame, df_fiar_by_year: dict[int, pd.DataFrame], premium_by_year: dict,
    premium_cbo_aligned_by_year: dict, cpi_u: dict[int, float], df_audit: pd.DataFrame,
    df_unmatched: pd.DataFrame | None,
) -> tuple[pd.DataFrame, ...]:
    """The primary and diagnostic tables, in build order (table 07 after table 04)."""
    df_dist  = build_distribution_table(primary, PRIMARY_YEAR)
    df_bench = build_benchmark_comparison(primary, PRIMARY_YEAR,
                                          premium_by_year[PRIMARY_YEAR],
                                          premium_cbo_aligned_by_year[PRIMARY_YEAR],
                                          cpi_u)
    df_h1    = build_h1_summary(df_bench, PRIMARY_YEAR)
    # Built AFTER the verdict and never passed into it — the band comparison is
    # descriptive and must not be able to reach build_h1_summary.
    df_band  = build_band_comparison(primary, PRIMARY_YEAR)
    df_pct   = build_percentiles_by_year(df_fiar_by_year)

    df_attrition = build_attrition_table(df_audit, df_unmatched)
    df_moe       = build_income_moe_diagnostic(df_fiar_by_year)
    df_incw      = build_income_weighting_replication(df_fiar_by_year)
    return df_dist, df_bench, df_h1, df_band, df_pct, df_attrition, df_moe, df_incw


def _write_tables(
    df_audit: pd.DataFrame, df_dist: pd.DataFrame, df_bench: pd.DataFrame, df_h1: pd.DataFrame,
    df_ctx: pd.DataFrame, df_pct: pd.DataFrame, df_band: pd.DataFrame,
    illustrations: dict[str, pd.DataFrame], df_unstable: pd.DataFrame,
    df_attrition: pd.DataFrame, df_moe: pd.DataFrame, df_incw: pd.DataFrame,
    primary_dir: str, illus_dir: str, diag_dir: str, written: list[str], base_dir: str,
) -> None:
    """Every table this stage writes, in the order the manifest lists them."""
    # ---- write --------------------------------------------------------
    core_io.write_table(df_audit,  primary_dir, OUT_AUDIT,       written, base_dir)
    core_io.write_table(df_dist,   primary_dir, OUT_DISTRIB,     written, base_dir)
    core_io.write_table(df_bench,  primary_dir, OUT_BENCHMARK,   written, base_dir)
    core_io.write_table(df_h1,     primary_dir, OUT_H1,          written, base_dir)
    core_io.write_table(df_ctx,    primary_dir, OUT_CONTEXT,     written, base_dir)
    core_io.write_table(df_pct,    primary_dir, OUT_PERCENTILES, written, base_dir)
    core_io.write_table(df_band,   primary_dir, OUT_BAND,        written, base_dir)
    core_io.write_table(illustrations["top_fiar"],    illus_dir, OUT_TOP_FIAR,    written, base_dir)
    core_io.write_table(illustrations["top_premium"], illus_dir, OUT_TOP_PREMIUM, written, base_dir)
    core_io.write_table(df_unstable,  diag_dir, OUT_TOP_NOFLOOR, written, base_dir)
    core_io.write_table(df_attrition, diag_dir, OUT_ATTRITION,   written, base_dir)
    if not df_moe.empty:
        core_io.write_table(df_moe, diag_dir, OUT_INCOME_MOE, written, base_dir)
        core_io.write_table(df_incw, diag_dir, OUT_INCOME_WEIGHTING, written, base_dir)


def _hashed_inputs(proc_dir: str, base_dir: str, counts_path: str, unmatched_path: str,
                   nfip_path: str) -> tuple[list[str], dict[str, str]]:
    """The inputs of this run's basis, and the hash of each one that exists."""
    # The manifest hashes the inputs of THIS run's basis — the only basis whose
    # files this run read or wrote.
    input_paths = [
        os.path.join(proc_dir, MATCHED_TRACT_FILENAME_TMPL.format(
            basis=BASIS.basis, year=y))
        for y in YEARS
    ] + [counts_path, unmatched_path, nfip_path,
         os.path.join(base_dir, core_io.CPI_U_REFERENCE_PATH),
         *ct_geography_paths(base_dir)]
    input_hashes = {
        core_io.project_relative(p, base_dir): core_io.sha256_file(p)
        for p in input_paths if os.path.exists(p)
    }
    return input_paths, input_hashes


def ct_geography_paths(base_dir: str) -> tuple[str, str]:
    """(crosswalk, Connecticut relationship file): the two Census files 07
    renames Connecticut tract keys with, and therefore the two the policy-level
    record renames the policies' codes with (F-137). *base_dir* is the
    repository root; both live in its data/raw, as for 07."""
    raw = os.path.join(base_dir, RAW_DATA_DIR)
    return (os.path.join(raw, core_io.CROSSWALK_FILENAME),
            os.path.join(raw, core_geo.CT_RELATIONSHIP_FILENAME))


def stage_inputs(proc_dir: str, base_dir: str) -> list[core_io.StageInput]:
    """Every file this stage reads, with the script that produces it.

    The same eight files _hashed_inputs digests into the manifest, declared in
    the project's StageInput form: the matched tract files and 07's two
    bookkeeping tables (optional: their absence is a recorded warning, see
    _read_match_bookkeeping), the NFIP analysis extract, the CPI-U reference
    table and the two Census files of the Connecticut rename (F-137).
    _hashed_inputs stays the list the manifest hashes, in its order; this is the
    list a producer-input check and validate_inputs work from.
    """
    basis = BASIS.basis
    inputs = [
        core_io.StageInput(
            path=os.path.join(proc_dir, MATCHED_TRACT_FILENAME_TMPL.format(basis=basis, year=year)),
            produced_by=MATCH_STAGE_SCRIPT)
        for year in YEARS
    ]
    inputs.append(core_io.StageInput(
        path=os.path.join(proc_dir, FIAR_SAMPLE_COUNTS_FILENAME_TMPL.format(basis=basis)),
        produced_by=MATCH_STAGE_SCRIPT, optional=True))
    inputs.append(core_io.StageInput(
        path=os.path.join(proc_dir, UNMATCHED_TRACTS_FILENAME_TMPL.format(basis=basis)),
        produced_by=MATCH_STAGE_SCRIPT, optional=True))
    inputs.append(core_io.StageInput(
        path=os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME),
        produced_by="03_nfip_filters_applied.py"))
    inputs.append(core_io.StageInput(
        path=os.path.join(base_dir, core_io.CPI_U_REFERENCE_PATH),
        produced_by=core_io.TRACKED_REFERENCE_ORIGIN))
    crosswalk_path, ct_relationship_path = ct_geography_paths(base_dir)
    # () by decision, as in 07: manual Census downloads nothing in src/ writes.
    inputs.append(core_io.StageInput(
        path=crosswalk_path,
        produced_by="(downloaded from the Census tract relationship files)",
        depends_on=()))
    inputs.append(core_io.StageInput(
        path=ct_relationship_path,
        produced_by="(downloaded from the Census 2022 Connecticut relationship files)",
        depends_on=()))
    return inputs


def producer_manifest(root: str) -> tuple[str, str]:
    """The manifest a producer-input check reads for this stage, with the script
    that writes it: 07's, under *root* (07 writes it under its run root).

    *root* is the run root 07 wrote under. Returns (manifest path, script
    name)."""
    return os.path.join(root, MATCH_STAGE_MANIFEST_PATH), MATCH_STAGE_SCRIPT


def _print_report(
    df_audit: pd.DataFrame, df_dist: pd.DataFrame, df_bench: pd.DataFrame, df_band: pd.DataFrame,
    df_h1: pd.DataFrame, df_ctx: pd.DataFrame, illustrations: dict[str, pd.DataFrame],
    manifest: dict, written: list[str], df_attrition: pd.DataFrame,
    input_hashes: dict[str, str], warnings: list[str], report_mode: str,
) -> None:
    """The console report, in its fixed order, and the warnings after it."""
    # ---- report -------------------------------------------------------
    report_header()
    report_sample_and_definitions(df_audit)
    report_distribution(df_dist, PRIMARY_YEAR, report_mode)
    report_benchmarks(df_bench, report_mode)
    report_band(df_band, report_mode)
    report_h1(df_h1)
    report_context(df_ctx, report_mode)
    report_illustrations(illustrations, report_mode)
    report_robustness_pointer()
    report_manifest(manifest, written)
    report_debug(df_attrition, input_hashes, report_mode)

    if warnings:
        print(f"\n{'-' * 70}\nWarnings ({len(warnings)})\n{'-' * 70}")
        for w in warnings:
            print(f"  ! {w}")


def main(report_mode: str = "summary") -> None:
    """Entry point: SQ1 for one income basis (primary run only).

    Refuses to run in a pass. Checks 07's producer record, builds and writes the
    basis's fiar_tract_<basis>_<year>.parquet files and tables 01-07 with the
    appendix illustrations and the diagnostics under the basis's tree
    (output/tables/sq1/ or sq1/owner_income_B25119/), prints the report in
    *report_mode* (one of REPORT_MODES) and writes the manifest. The basis is set
    from the command line before main runs. Returns nothing."""
    # PASS-1: defined for the primary pass only; raises before
    # anything is read or any log is opened.
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    core_io.require_primary_run("09_SQ1_national")
    started = time.time()
    base_dir, proc_dir, primary_dir, illus_dir, diag_dir, nfip_path = _resolve_run_dirs()

    written: list[str] = []
    warnings: list[str] = []

    # Refuse to produce artefacts that correspond to no commit. Checked
    # BEFORE any work, so a dirty tree costs nothing but the message.
    git = core_io.require_clean_working_tree(base_dir, ALLOW_DIRTY, "09_SQ1_national.py")

    # Every declared input must exist, and 07's outputs must still describe the
    # inputs 07 read: the digests its manifest recorded are re-hashed against the
    # files on disk before any work is done. Silent when current; a refusal names
    # the producer, the file and both digests.
    core_io.validate_inputs(stage_inputs(proc_dir, base_dir), base_dir)
    manifest_path, produced_by = producer_manifest(RUN_ROOT)
    producer_stale = core_io.assert_producer_inputs_current(
        manifest_path, produced_by, base_dir, FORCE, "09_SQ1_national.py")

    # The CPI-U annual averages, read and validated from the version-controlled
    # reference table BEFORE any work: a missing or malformed deflator should cost
    # the run its first second, not its last. The table is passed to the functions
    # that deflate; nothing reaches for a global.
    cpi_u = core_io.load_cpi_u(base_dir, YEARS)

    df_fiar_by_year = _build_and_write_tract_files(proc_dir, base_dir, written)

    assert_no_other_basis_written(written)

    counts_path, df_counts, unmatched_path, df_unmatched = _read_match_bookkeeping(
        proc_dir, warnings)

    df_audit, primary = _audit_primary_year(df_fiar_by_year, df_counts, df_unmatched,
                                            warnings)

    (premium_by_year, premium_cbo_aligned_by_year, df_ctx, illustrations,
     df_unstable) = _policy_level_block(nfip_path, df_fiar_by_year, primary, cpi_u,
                                        ct_geography_paths(base_dir))

    (df_dist, df_bench, df_h1, df_band, df_pct, df_attrition, df_moe,
     df_incw) = _build_tables(primary, df_fiar_by_year, premium_by_year,
                              premium_cbo_aligned_by_year, cpi_u, df_audit, df_unmatched)

    _write_tables(df_audit, df_dist, df_bench, df_h1, df_ctx, df_pct, df_band, illustrations,
                  df_unstable, df_attrition, df_moe, df_incw, primary_dir, illus_dir,
                  diag_dir, written, base_dir)

    # AFTER the tables are written, never before: the guard deletes a superseded
    # file only once its canonical replacement exists on disk, and the
    # replacements are the tables above.
    stale_log = remove_stale_outputs(base_dir, warnings)

    input_paths, input_hashes = _hashed_inputs(proc_dir, base_dir, counts_path,
                                               unmatched_path, nfip_path)
    manifest = write_manifest(base_dir, input_hashes, written, warnings,
                              time.time() - started, df_bench, df_audit, df_band,
                              stale_log, git, input_paths, producer_stale=producer_stale)

    _print_report(df_audit, df_dist, df_bench, df_band, df_h1, df_ctx, illustrations,
                  manifest, written, df_attrition, input_hashes, warnings, report_mode)


if __name__ == "__main__":
    # Before the log Tee below opens (and truncates) the primary log.
    core_io.require_primary_run("09_SQ1_national")
    parser = argparse.ArgumentParser(description=ANALYSIS_NAME)
    parser.add_argument("--report-mode", choices=REPORT_MODES, default="summary",
                        help="summary (default): the SQ1/H1 answer only. "
                             "full: adds earlier-year context, illustrative "
                             "rankings and every distribution statistic. "
                             "debug: adds attrition, reconciliation and input hashes.")
    parser.add_argument("--income-basis", choices=INCOME_BASIS_CHOICES,
                        default=DEFAULT_INCOME_BASIS,
                        help="which ACS median is the FIAR denominator. "
                             f"{DEFAULT_INCOME_BASIS} (default) reproduces the analysis "
                             "read by every downstream script; B25119_owner writes its "
                             "own separate output tree and data file and produces no "
                             "second H1 verdict.")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="run even though the git working tree is dirty. The "
                             "manifest records the flag and the dirty state; outputs "
                             "from such a run correspond to no commit and must not be "
                             "cited as reproducible from one.")
    parser.add_argument("--force", action="store_true",
                        help="run although 07's manifest records an input "
                             "that has since changed. The manifest records what was "
                             "overridden.")
    args = parser.parse_args()

    # Resolved BEFORE the log is opened: the log path itself is basis-dependent.
    set_income_basis(args.income_basis)

    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _tee = _Tee(sys.stdout, os.path.join(_base, PATHS.primary_log))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        globals()["ALLOW_DIRTY"] = bool(args.allow_dirty)
        globals()["FORCE"] = bool(args.force)
        main(args.report_mode)
    finally:
        sys.stdout = _orig
        _tee.close()
