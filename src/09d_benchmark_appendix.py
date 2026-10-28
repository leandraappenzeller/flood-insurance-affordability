"""09d_benchmark_appendix.py - SQ1 appendix: the Choi (2024) 1 % reference, no benchmark

PURPOSE   Answers one question, in an appendix: is the SQ1 result sensitive to
          replacing the tract MEDIAN premium with the tract MEAN premium, and
          where does that measure sit relative to the 1 % value reported by
          Choi et al. (2024)? It does not state, restate, qualify or contradict
          the H1 verdict, which 09_SQ1_national.py owns on the CBO (2017)
          benchmark alone: this script never writes a primary output and 09
          never reads an appendix output.
INPUTS    data/processed/fiar_tract_B19013_<year>.parquet  <- 09
          output/tables/sq1/primary/01_sample_and_rr2_audit.csv  <- 09
          output/tables/sq1/primary/03_benchmark_comparison_<year>.csv  <- 09
          output/tables/sq1/primary/sq1_primary_manifest.json  <- 09
          output/tables/sq1/robustness/r02_no_contents_coverage_subsample.csv  <- 09b
          output/tables/sq1/robustness/r03_minimum_policy_floor.csv  <- 09b
            the tract files, 09's manifest (income basis and counting unit) and tables 01 and 03
            are required; 09b's two tables are optional (section D is omitted without them). The
            tables' digests go under input_hashes
OUTPUTS   output/tables/sq1/appendix/a01_choi_definition_comparison.csv
          output/tables/sq1/appendix/a02_choi_benchmark_comparison.csv
          output/tables/sq1/appendix/a03_choi_distribution_<year>.csv
          output/tables/sq1/appendix/a04_choi_robustness_summary.csv
          output/tables/sq1/appendix/a05_choi_appendix_summary.csv
          output/tables/sq1/appendix/sq1_choi_appendix_manifest.json
            a01-a05 are reported only. --output-dir moves all six and the log into one directory
            (the tests pass tmp_path; AppendixOutputs)
            log output/logs/sq1_choi_appendix.log
RUN       python src/09d_benchmark_appendix.py [--report-mode summary|full|debug]
            [--allow-dirty] [--force] [--output-dir DIR]; after 07 and
            09 --income-basis B19013 (and 09b for section D). Primary-only
            (core_io.PRIMARY_ONLY_STAGES; refuses a pass).
CONTENTS  1 IMPORTS AND RUN CONTEXT                    (imports)
          2 CONSTANTS                                  AppendixOutputs
          3 INPUT LOADING, VALIDATION AND UPSTREAM PROTECTION   stage_inputs
          4 SECTION A - DEFINITION COMPARISON (a01)    build_definition_comparison
          5 SECTION B - REFERENCE COMPARISON (a02)     build_benchmark_comparison
          6 SECTION C - APPENDIX DISTRIBUTION (a03)    build_distribution
          7 SECTION D - ROBUSTNESS SYNTHESIS (a04)     _a04_specs
          8 SECTION E - CONCLUSION AND SUMMARY (a05)   _conclusion_inputs
          9 REPORTING                                  _wrap
          10 OUTPUT                                    write_manifest
          11 MAIN                                      _resolve_run_dirs
CONTRACT  It does not reconstruct the NFIP sample, redo the ACS match or the
          vintage rescue (it reads the tract files 09 wrote), re-run ROB1-ROB5
          (section D reads 09b's outputs), or write any tract file, primary or
          robustness output or their manifests. Every upstream table it reads
          (tract files, primary and robustness tables) is hashed before and after
          the run, and a difference is a hard failure. It never imports 07's
          matcher: the income basis is B19013 only (ANALYSIS_INCOME_BASIS),
          read back from 09's primary manifest. Text pin: PRIMARY_YEAR is a
          literal (test_pass_safety). Tests run it as a subprocess
          (test_sq1_appendix) and monkeypatch _resolve_run_dirs,
          set_basis_from_primary_manifest and FORCE.
REGISTER  A8.2; X-025; PASS-1; F-65
"""

# =============================================================
# 1  IMPORTS AND RUN CONTEXT
# =============================================================
import argparse
import json
import os
import sys
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd

import core_io
from config import (
    EXCLUDE_CANCELLED_AT_SNAPSHOT,
    IN_FORCE_MODE,
    IN_FORCE_SNAPSHOT_MONTH_DAY,
    MIN_POLICIES_PER_TRACT,
    PROCESSED_DATA_DIR,
)

# YEARS and RUN_ROOT come from the run context (core_io). 09d is primary-only
# (core_io.PRIMARY_ONLY_STAGES), so whenever it runs they equal config.YEARS and
# the repository root (core_io.repo_root()).
YEARS = list(core_io.run_context().years)
RUN_ROOT: str = core_io.run_root()
import core_stats
import labels as GL  # noqa: E402

# --- the shared SQ1 library is a NORMAL import: it carries no pipeline number,
#     because a library has no position in the stage ordering. This file imports
#     no numbered stage, so it needs no file-path import shim at all. ---
import sq1_core as core

# =============================================================
# 2  CONSTANTS
# =============================================================
ANALYSIS_NAME: str = ("SQ1 appendix — supplementary Choi et al. (2024) "
                      "mean-premium comparison")

APPENDIX_TITLE: str = (f"Appendix: supplementary {GL.label('premium_mean', False)} "
                       f"comparison with Choi et al. (2024)")

APPENDIX_PURPOSE: str = (
    f"Evaluate whether the SQ1 burden result is sensitive to replacing the tract "
    f"{GL.label('premium', False)} with the tract {GL.label('premium_mean', False)}, "
    "and locate the resulting "
    "measure relative to the 1% value reported by Choi et al. (2024).")

# H1 is a statement about ONE cross-section, and WHICH one is a design decision
# (docs/preregistration_sq1.md), not a consequence of whatever YEARS happens to
# hold. It is a literal on purpose: `max(YEARS)` would silently re-point H1 to
# 2025 under the [2024, 2025] pass — a different hypothesis wearing the same
# name. A pass never re-points H1.
PRIMARY_YEAR: int = 2024

_ctx = core_io.run_context()
if _ctx.is_primary and PRIMARY_YEAR not in YEARS:
    raise ValueError(
        f"PRIMARY_YEAR is pinned to {PRIMARY_YEAR} but the primary pass runs "
        f"YEARS={YEARS}. Either config.YEARS moved or the pin is stale; both "
        f"are author decisions, not things this stage may resolve.")
CONTEXT_YEAR: int = min(YEARS)      # transition-year context only

# --- the reference value ---------------------------------------------------
# Read from the canonical constant, never re-typed here, so the appendix and any
# other consumer can never disagree about what the value is.
CHOI_REFERENCE: float = core.CHOI_BENCHMARK          # 0.0100
CHOI_REFERENCE_SOURCE: str = core.CHOI_BENCHMARK_SOURCE
CHOI_REFERENCE_LABEL: str = GL.label("bench_choi")

# --- comparability posture -------------------------------------------------
COMPARABILITY_STATUS: str = core.COMPARABILITY_APPROX_OPERATIONAL
EXACT_REPLICATION: bool = False
INFERENTIAL_ROLE: str = "supplementary"
AFFECTS_PRIMARY_H1_VERDICT: bool = False
CAUSAL_CLAIM_PERMITTED: bool = False

# --- inference: identical to the primary CBO comparison --------------------
BOOTSTRAP_UNIT: str = "county (complete 5-digit FIPS blocks)"
N_BOOT: int = 2_000
RANDOM_SEED: int = 42
MIN_VALID_DRAW_SHARE: float = 0.99

# FIAR_mean must equal mean_premium / median_hh_income to this relative
# tolerance. Not zero: the parquet round-trips float64 through Arrow.
RATIO_TOLERANCE: float = 1e-9

# The single burden threshold this appendix reports exceedance against.
APPENDIX_THRESHOLD: float = CHOI_REFERENCE

# Percentiles of the appendix distribution.
APPENDIX_PERCENTILES: tuple[int, ...] = (10, 25, 50, 75, 90, 95, 99)

# A robustness estimate is called quantitatively sensitive when it moves the
# appendix measure by more than this share of the primary estimate. Fixed in
# advance, and equal to 09b's own STABILITY_TOLERANCE_REL, so the appendix and
# the robustness battery cannot call the same movement by two different names.
SENSITIVITY_TOLERANCE_REL_PERCENT: float = 10.0

# --- inputs ----------------------------------------------------------------
# THE DOCUMENTED SINGLE EXTENSION POINT for the income basis. This appendix reads
# the tract files of ONE basis and describes its numbers in prose as that basis's
# denominator. Switching the appendix to another basis requires changing this
# constant and nothing else: the input filename template and the formula strings
# below are both derived from it.
ANALYSIS_INCOME_BASIS: str = "B19013"

FIAR_TRACT_FILENAME_TMPL = core.fiar_tract_filename_tmpl(ANALYSIS_INCOME_BASIS)

# The denominator's full definition, resolved from the PRIMARY MANIFEST by
# set_basis_from_primary_manifest() before any table is built.
#
# It is read back from 09's manifest rather than from 07_acs_nfip_match, because
# this appendix is forbidden by design from referencing 07's matcher at all:
# importing it is one of the two ways a synthesis turns into a second pipeline.
# 09 wrote that block FROM 07's INCOME_DEFINITIONS, so this is the same
# definition, and it has the further advantage of describing the run that
# actually produced the tables being read.
BASIS: core.BasisSpec | None = None


SQ1_TABLE_ROOT    = os.path.join("output", "tables", "sq1")
PRIMARY_DIR       = os.path.join(SQ1_TABLE_ROOT, "primary")
ROBUSTNESS_DIR    = os.path.join(SQ1_TABLE_ROOT, "robustness")
APPENDIX_DIR      = os.path.join(SQ1_TABLE_ROOT, "appendix")
APPENDIX_MANIFEST = os.path.join(APPENDIX_DIR, "sq1_choi_appendix_manifest.json")
LOG_PATH          = os.path.join("output", "logs", "sq1_choi_appendix.log")
PRIMARY_MANIFEST_PATH = os.path.join(PRIMARY_DIR, core_io.SQ1_PRIMARY_MANIFEST)
ROBUSTNESS_MANIFEST_PATH = os.path.join(ROBUSTNESS_DIR, core_io.SQ1_ROBUSTNESS_MANIFEST)

# The producers of what this appendix reads, for a producer-input check
# (core_io.assert_producer_inputs_current): 09 wrote the tract files and the
# primary tables, and its manifest at PRIMARY_MANIFEST_PATH lists what they were
# derived from; 09b wrote the robustness tables, and its manifest at
# ROBUSTNESS_MANIFEST_PATH lists both what it read and, under depends_on_primary,
# the primary tables it compared against.
PRIMARY_STAGE_SCRIPT: str = "09_SQ1_national.py"
ROBUSTNESS_STAGE_SCRIPT: str = "09b_SQ1_robustness.py"

MANIFEST_FILENAME = os.path.basename(APPENDIX_MANIFEST)
LOG_FILENAME      = os.path.basename(LOG_PATH)


class AppendixOutputs:
    """WHERE this run writes: the table directory, the manifest and the log.

    All three are absolute. `resolve()` with no output_dir returns the PUBLISHED
    tree, so an argument-free run writes the published paths; passing one moves
    all three together, because redirecting the
    tables while the log kept going to output/logs/ would leave the run half
    published.

    WHY THIS EXISTS
    ---------------
    tests/test_sq1_appendix.py executes this script for real — "it reproduces"
    and "it touches nothing upstream" are claims about what the code DOES, and
    asserting them in prose would prove nothing. A test run that wrote to the
    fixed paths and put the thesis's appendix back afterwards would be weaker
    than not writing: an interrupt, a failing assertion or a crash between the
    run and the restore would leave the published appendix overwritten, and a
    published manifest carrying the TEST interpreter's Python version is what
    that looks like. With this parameter the test run never opens the published
    files at all, so there is nothing to put back.
    """

    __slots__ = ("dir", "manifest", "log", "dir_rel", "log_rel")

    def __init__(self, base_dir: str, output_dir: str | None = None) -> None:
        if output_dir is None:
            self.dir  = os.path.join(base_dir, APPENDIX_DIR)
            self.log  = os.path.join(base_dir, LOG_PATH)
        else:
            self.dir  = os.path.abspath(output_dir)
            self.log  = os.path.join(self.dir, LOG_FILENAME)
        self.manifest = os.path.join(self.dir, MANIFEST_FILENAME)
        # The forms assert_appendix_only() compares against. Built with the same
        # function that builds the `written` entries, so the two cannot disagree
        # about how a path outside the project root is spelled.
        self.dir_rel = core_io.project_relative(self.dir, base_dir)
        self.log_rel = core_io.project_relative(self.log, base_dir)


def _counting_unit_from_primary_manifest(base_dir: str) -> dict[str, object]:
    """The counting-unit block 09 recorded, echoed into the appendix manifest."""
    path = os.path.join(base_dir, PRIMARY_MANIFEST_PATH)
    if not os.path.exists(path):
        return {"status": "unavailable", "reason": f"{PRIMARY_MANIFEST_PATH} absent"}
    with open(path, encoding="utf-8") as fh:
        block = json.load(fh).get("counting_unit")
    if not isinstance(block, dict):
        return {"status": "unavailable",
                "reason": "the primary manifest records no counting_unit block"}
    return {**block, "read_from": PRIMARY_MANIFEST_PATH.replace(os.sep, "/")}


def set_basis_from_primary_manifest(base_dir: str) -> core.BasisSpec:
    """Resolve the income basis of the primary run this appendix reads.

    *base_dir* is the repository root. Reads 09's primary manifest, sets the
    module's BASIS and SAMPLE_DEFINITION from its income_basis, and returns the
    BasisSpec. Raises FileNotFoundError when the manifest is missing and
    ValueError when its basis is not ANALYSIS_INCOME_BASIS, which this
    appendix's prose describes."""
    global BASIS, SAMPLE_DEFINITION  # noqa: PLW0603 - module state set once by main()
    path = os.path.join(base_dir, PRIMARY_MANIFEST_PATH)
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing {PRIMARY_MANIFEST_PATH}; run "
            f"`python src/09_SQ1_national.py --income-basis {ANALYSIS_INCOME_BASIS}` "
            "before this appendix.")
    with open(path, encoding="utf-8") as fh:
        manifest = json.load(fh)
    spec = core.basis_spec_from_manifest(
        manifest.get("income_basis"), PRIMARY_MANIFEST_PATH)
    if spec.basis != ANALYSIS_INCOME_BASIS:
        raise ValueError(
            f"INCOME-BASIS MISMATCH: {PRIMARY_MANIFEST_PATH} records basis "
            f"{spec.basis!r}, but this appendix is written for "
            f"{ANALYSIS_INCOME_BASIS!r} and describes its numbers as that "
            "denominator in prose. Refusing to run.")
    BASIS = spec
    # The ONE sample text (sq1_core.sample_definition, F-115) for the basis the
    # primary run recorded, plus what this appendix adds to it.
    SAMPLE_DEFINITION = core.sample_definition(
        spec, min_policies=MIN_POLICIES_PER_TRACT, in_force_mode=IN_FORCE_MODE,
        snapshot_month_day=IN_FORCE_SNAPSHOT_MONTH_DAY,
        exclude_cancelled=EXCLUDE_CANCELLED_AT_SNAPSHOT) + APPENDIX_SAMPLE_NOTE
    return spec


PRIMARY_AUDIT     = core_io.SQ1_AUDIT_TABLE
PRIMARY_BENCHMARK = f"03_benchmark_comparison_{PRIMARY_YEAR}.csv"
REQUIRED_PRIMARY  = [PRIMARY_AUDIT, PRIMARY_BENCHMARK]

ROB_NO_CONTENTS     = core_io.SQ1_R02_TABLE
ROB_POLICY_FLOOR    = core_io.SQ1_R03_TABLE
OPTIONAL_ROBUSTNESS = [ROB_NO_CONTENTS, ROB_POLICY_FLOOR]

# ROB1 (ACS income vintage) is deliberately NOT read. It carries no mean-premium
# analog of the kind this appendix reports: ACS 1-year publishes no tract-level
# estimates at all, so its figure is a national aggregate mean premium over a
# national median income, not the equally-weighted median of tract-level
# FIAR_mean. Listing it beside the others would invite a reader to compare a
# different estimand against the 1% value. It is named in the output as not
# applicable rather than silently omitted.
ROB1_EXCLUSION_REASON: str = (
    "ACS 1-year publishes no tract-level estimates, so no tract-level "
    "mean-premium analog exists for this check; ROB1's aggregate ratio is a "
    "different estimand and is not comparable to the 1% reference")

# --- outputs (appendix directory only) -------------------------------------
OUT_A01 = "a01_choi_definition_comparison.csv"
OUT_A02 = "a02_choi_benchmark_comparison.csv"
OUT_A03 = f"a03_choi_distribution_{PRIMARY_YEAR}.csv"
OUT_A04 = "a04_choi_robustness_summary.csv"
OUT_A05 = "a05_choi_appendix_summary.csv"

# The sample text is sq1_core.sample_definition's for the recorded basis (F-115,
# CL-4.12), set by set_basis_from_primary_manifest() before any table is built;
# this appendix adds one sentence to it.
APPENDIX_SAMPLE_NOTE: str = (
    ". This is the primary SQ1 sample, read from the shared fiar_tract files rather "
    "than rebuilt")
SAMPLE_DEFINITION: str | None = None

# The two definitions compared in section A. Only the premium statistic differs.
DEFINITIONS: tuple[tuple[str, str, str, str], ...] = (
    ("CBO_analog",  GL.label("fiar_median_def"),
     core.FIAR_DEF_CBO,  core.FIAR_NUMERATOR_PHRASE[core.FIAR_DEF_CBO]),
    ("Choi_analog", GL.label("fiar_mean_def"),
     core.FIAR_DEF_CHOI, core.FIAR_NUMERATOR_PHRASE[core.FIAR_DEF_CHOI]),
)

INCOME_DENOMINATOR: str = "ACS 5-year B19013 tract median household income"
AGGREGATION: str = "equally-weighted median across retained tracts"

REPORT_MODES = ("summary", "full", "debug")

# Set from --allow-dirty before main() runs. The appendix refuses to start on a
# dirty working tree unless this is True; the manifest records both.
ALLOW_DIRTY: bool = False

# Set from --force before main() runs. The producer-input check refuses to start
# when 09's or 09b's manifest records an input that has since changed
# unless this is True; the manifest records what was overridden under
# stale_inputs_overridden.
FORCE: bool = False

# The permitted appendix conclusion categories. The conclusion is selected from
# these mechanically; no free-text conclusion is ever written by hand.
CONCLUSION_ABOVE_STABLE     = "above_reference_stable"
CONCLUSION_ABOVE_SENSITIVE  = "above_reference_quantitatively_sensitive"
CONCLUSION_POSITION_CHANGES = "position_relative_to_reference_changes"
CONCLUSION_REFERENCE_IN_CI  = "reference_inside_confidence_interval"
CONCLUSION_BELOW_REFERENCE  = "below_reference"
CONCLUSION_UNAVAILABLE      = "comparison_unavailable"


# The console tee (core_io.Tee), under the name __main__ uses.
_Tee = core_io.Tee


# =============================================================
# 3  INPUT LOADING, VALIDATION AND UPSTREAM PROTECTION
# =============================================================

def stage_inputs(proc_dir: str, base_dir: str) -> list[core_io.StageInput]:
    """Every file this appendix reads, with the script that produces it.

    First the tract files, the two _load_and_validate digests into the manifest's
    inputs; then the reads whose digests go under input_hashes or nowhere: the two
    required primary tables, the optional robustness tables (their absence is a
    recorded warning, see load_robustness) and the primary manifest (read for the
    basis and the counting unit). This is the list a producer-input check and
    validate_inputs work from; what the manifest hashes is unchanged.
    """
    primary_run = f"{PRIMARY_STAGE_SCRIPT} --income-basis {ANALYSIS_INCOME_BASIS}"
    inputs = [
        core_io.StageInput(
            path=os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=year)),
            produced_by=primary_run)
        for year in YEARS
    ]
    for name in REQUIRED_PRIMARY:
        inputs.append(core_io.StageInput(
            path=os.path.join(base_dir, PRIMARY_DIR, name), produced_by=primary_run))
    for name in OPTIONAL_ROBUSTNESS:
        inputs.append(core_io.StageInput(
            path=os.path.join(base_dir, ROBUSTNESS_DIR, name),
            produced_by=ROBUSTNESS_STAGE_SCRIPT, optional=True))
    inputs.append(core_io.StageInput(
        path=os.path.join(base_dir, PRIMARY_MANIFEST_PATH), produced_by=primary_run))
    return inputs


def producer_manifests(base_dir: str) -> list[tuple[str, str]]:
    """The manifests a producer-input check reads for this appendix, each with the
    script that writes it: 09's and 09b's."""
    return [
        (os.path.join(base_dir, PRIMARY_MANIFEST_PATH), PRIMARY_STAGE_SCRIPT),
        (os.path.join(base_dir, ROBUSTNESS_MANIFEST_PATH), ROBUSTNESS_STAGE_SCRIPT),
    ]


def robustness_manifest_entries(
    manifest: dict[str, object], manifest_label: str, produced_by: str,
) -> list[tuple[str, str]]:
    """The (path, sha256) pairs of 09b's manifest as a producer-input check reads
    them: its inputs, plus the primary tables it compared against, which it
    records under depends_on_primary as a directory and a name-to-digest map. A
    robustness table is current only if both sets still hash as recorded: the
    files 09b read, and the primary tables its comparison was made against.

    *manifest* is 09b's loaded manifest, *manifest_label* and *produced_by* name
    it and its writer in an error. Returns the list of (path, sha256); raises
    RuntimeError when depends_on_primary is missing or malformed.
    """
    pairs = core_io.recorded_input_hashes(manifest, manifest_label, produced_by)
    block = manifest.get("depends_on_primary")
    if (not isinstance(block, dict) or not isinstance(block.get("directory"), str)
            or not isinstance(block.get("sha256"), dict)):
        raise RuntimeError(
            f"{manifest_label} (written by {produced_by}) records no usable "
            "depends_on_primary block; the primary tables its robustness tables were "
            "compared against cannot be verified.")
    directory = str(block["directory"]).rstrip("/")
    for name, digest in block["sha256"].items():
        if not isinstance(name, str) or not isinstance(digest, str):
            raise RuntimeError(
                f"{manifest_label} (written by {produced_by}): depends_on_primary/sha256 "
                "carries an entry that is not a name-to-digest pair.")
        pairs.append((f"{directory}/{name}", digest))
    return pairs


def _equal_weighted_median(values: np.ndarray) -> float:
    """The appendix aggregate: the equally-weighted median across tracts, via the
    canonical core implementation — the SAME function and the same interpolation
    rule the primary CBO comparison uses. Two implementations would put a code
    difference inside a comparison that is supposed to isolate the premium
    statistic."""
    return core_stats.weighted_quantiles(values, core.equal_weights(len(values)), [50])[0]


def load_tract_year(proc_dir: str, year: int,
                    validation: list[dict[str, object]]) -> pd.DataFrame:
    """
    Read one shared tract file and validate every structural invariant the
    appendix depends on, recording a counted result for each check.

    Nothing is dropped here. If a row is unusable the run FAILS; an appendix that
    silently discarded tracts would report a different sample from the primary
    analysis while claiming to report the same one.

    *proc_dir* is the run's data/processed, *year* the analysis year;
    *validation* is extended in place with one record per check. Returns the
    tract frame as read.
    """
    path = os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=year))
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing required input {path}. Run `python src/09_SQ1_national.py` "
            "before this appendix.")

    df = pd.read_parquet(path)

    # WHICH DENOMINATOR this file carries, asserted rather than assumed. The
    # appendix describes its numbers in prose as ANALYSIS_INCOME_BASIS's
    # denominator; a mismatched file would make every one of those sentences
    # false while every number still looked plausible.
    core.assert_frame_basis(df, BASIS, f"fiar_tract_{ANALYSIS_INCOME_BASIS}_{year}")

    required = ["fips11", "n_policies", "mean_premium", "median_premium",
                "median_hh_income", core.FIAR_DEF_CBO, core.FIAR_DEF_CHOI]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"fiar_tract_{year} is missing required column(s) {missing}")

    df = df.copy()
    df["fips11"] = df["fips11"].astype(str).str.split(".").str[0].str.zfill(11)

    # The shared structural validation (11-digit unique FIPS, positive income and
    # policy weights, non-negative premiums and ratios).
    core.validate_fiar_frame(df, f"fiar_tract_{year}")

    def _record(check: str, n_fail: int) -> None:
        validation.append({"year": year, "check": check, "n_failing": int(n_fail),
                           "n_rows": int(len(df)),
                           "outcome": "pass" if not n_fail else "FAIL"})

    # Explicit, counted re-checks of the invariants this appendix relies on. They
    # overlap validate_fiar_frame deliberately: the appendix REPORTS the counts,
    # and a count of zero is the evidence, not the docstring.
    fips = df["fips11"]
    _record("fips11 is exactly 11 digits", int((fips.str.len() != 11).sum()))
    _record("fips11 is unique within the year", int(fips.duplicated().sum()))
    _record("n_policies > 0", int((df["n_policies"] <= 0).sum()))

    inc = df["median_hh_income"].to_numpy(dtype=float)
    _record("median_hh_income finite and positive",
            int((~np.isfinite(inc) | (inc <= 0)).sum()))

    for col in ("mean_premium", "median_premium"):
        v = df[col].to_numpy(dtype=float)
        _record(f"{col} finite and non-negative", int((~np.isfinite(v) | (v < 0)).sum()))

    # The two ratios must be exactly what their names claim. This is the check
    # that would catch a stale or hand-edited tract file.
    for col, numerator in ((core.FIAR_DEF_CHOI, "mean_premium"),
                           (core.FIAR_DEF_CBO, "median_premium")):
        stored   = df[col].to_numpy(dtype=float)
        expected = df[numerator].to_numpy(dtype=float) / inc
        _record(f"{col} finite and non-negative",
                int((~np.isfinite(stored)).sum() + (stored < 0).sum()))
        bad_value = int((~np.isclose(stored, expected, rtol=RATIO_TOLERANCE,
                                     atol=0.0, equal_nan=True)).sum())
        _record(f"{col} == {numerator} / median_hh_income (rtol {RATIO_TOLERANCE:g})",
                bad_value)
        if bad_value:
            raise ValueError(
                f"[fiar_tract_{year}] {bad_value:,} tract(s) where {col} does not equal "
                f"{numerator} / median_hh_income. The shared tract file is inconsistent "
                "with its own column definitions; refusing to build an appendix on it.")

    failures = [v for v in validation if v["year"] == year and v["outcome"] == "FAIL"]
    if failures:
        raise ValueError(
            f"[fiar_tract_{year}] validation failed: "
            + "; ".join(f"{f['check']} ({f['n_failing']} rows)" for f in failures))
    return df


def assert_identical_samples(df: pd.DataFrame, year: int,
                             validation: list[dict[str, object]]) -> None:
    """
    Prove that the CBO analog and the Choi analog are computed on IDENTICAL tract
    sets, so any difference between them is attributable to the premium statistic
    and to nothing else.

    Both analogs are read from the same frame, so this cannot fail by
    construction — which is exactly why it is worth asserting: it converts a
    structural property into a checked one, and it would fail immediately if the
    appendix were ever refactored to build the two sides separately.

    *df* is one year's tract frame, *year* names it; *validation* is extended
    with the check's record. Raises when the two analogs' tract sets differ;
    returns nothing.
    """
    usable_cbo  = set(df.loc[np.isfinite(df[core.FIAR_DEF_CBO].to_numpy(dtype=float)),
                             "fips11"])
    usable_choi = set(df.loc[np.isfinite(df[core.FIAR_DEF_CHOI].to_numpy(dtype=float)),
                             "fips11"])
    only_cbo  = usable_cbo - usable_choi
    only_choi = usable_choi - usable_cbo

    validation.append({
        "year": year,
        "check": "CBO and Choi analogs use identical tract IDs",
        "n_failing": int(len(only_cbo) + len(only_choi)),
        "n_rows": int(len(df)),
        "outcome": "pass" if not (only_cbo or only_choi) else "FAIL",
    })
    if only_cbo or only_choi:
        raise ValueError(
            f"[{year}] the CBO and Choi analogs would be computed on DIFFERENT tract "
            f"sets ({len(only_cbo):,} CBO-only, {len(only_choi):,} Choi-only). The "
            "definition comparison would then confound the premium statistic with a "
            "sample difference. Refusing to report it.")


def load_primary(base_dir: str) -> dict[str, object]:
    """Read the primary artefacts this appendix RECONCILES AGAINST and hash them,
    so the end of the run can prove none was modified. The appendix never writes
    them; this is the mechanical guarantee, not a promise.

    *base_dir* is the repository root. Returns {tables: {name: frame},
    hashes: {path: sha256}, dir}; raises FileNotFoundError naming 09 when a
    required table is missing."""
    primary_dir = os.path.join(base_dir, PRIMARY_DIR)
    missing = [f for f in REQUIRED_PRIMARY
               if not os.path.exists(os.path.join(primary_dir, f))]
    if missing:
        raise FileNotFoundError(
            f"Missing primary SQ1 output(s) {missing} in {PRIMARY_DIR}. "
            "Run `python src/09_SQ1_national.py` before this appendix.")

    tables = {n: pd.read_csv(os.path.join(primary_dir, n)) for n in REQUIRED_PRIMARY}
    hashes = {os.path.join(PRIMARY_DIR, n).replace(os.sep, "/"):
              core_io.sha256_file(os.path.join(primary_dir, n)) for n in REQUIRED_PRIMARY}

    bench = tables[PRIMARY_BENCHMARK]
    if "Choi" in set(bench["benchmark_id"].astype(str)):
        raise ValueError(
            f"{PRIMARY_BENCHMARK} still carries a Choi row. That comparison is "
            "appendix-only; a stale thesis-facing Choi row in the "
            "primary benchmark table would present it as a co-equal test of H1. "
            "Re-run `python src/09_SQ1_national.py`.")
    return {"tables": tables, "hashes": hashes, "dir": primary_dir}


def load_robustness(base_dir: str, warnings: list[str]) -> dict[str, object]:
    """
    Read 09b's outputs for the section-D synthesis. OPTIONAL: if 09b has not been
    run the appendix still produces every other section and says so, rather than
    failing or — worse — recomputing the robustness checks itself.

    *base_dir* is the repository root; *warnings* is extended with a line per
    absent or outdated table. Returns {tables, hashes, dir} over the tables
    present.
    """
    rob_dir = os.path.join(base_dir, ROBUSTNESS_DIR)
    tables: dict[str, pd.DataFrame] = {}
    hashes: dict[str, str] = {}
    for name in OPTIONAL_ROBUSTNESS:
        path = os.path.join(rob_dir, name)
        if not os.path.exists(path):
            warnings.append(
                f"{name} absent from {ROBUSTNESS_DIR.replace(os.sep, '/')}; the "
                "corresponding appendix robustness row is omitted. Run "
                "`python src/09b_SQ1_robustness.py` for the full appendix.")
            continue
        df = pd.read_csv(path)
        needed = {"robustness_id", "year",
                  "fiar_mean_analog_primary", "fiar_mean_analog_robust"}
        if not needed.issubset(df.columns):
            warnings.append(
                f"{name} does not carry the mean-premium analog columns "
                f"{sorted(needed - set(df.columns))}; its appendix row is omitted. "
                "This 09b output predates the 2026-07-27 column rename — re-run 09b.")
            continue
        tables[name] = df
        hashes[os.path.join(ROBUSTNESS_DIR, name).replace(os.sep, "/")] = \
            core_io.sha256_file(path)
    return {"tables": tables, "hashes": hashes, "dir": rob_dir}


def assert_upstream_unchanged(hashes: dict[str, str], base_dir: str) -> None:
    """Re-hash every upstream file the appendix read and fail loudly on any
    difference. Covers the shared tract files, the primary tables and the
    robustness tables in one pass."""
    for rel, digest in hashes.items():
        path = os.path.join(base_dir, rel.replace("/", os.sep))
        if not os.path.exists(path):
            raise RuntimeError(f"UPSTREAM FILE DISAPPEARED during the appendix run: {rel}")
        now = core_io.sha256_file(path)
        if now != digest:
            raise RuntimeError(
                f"UPSTREAM OUTPUT MODIFIED: {rel} changed during the appendix run "
                f"({digest[:12]} -> {now[:12]}). 09d must never write an upstream file.")


def assert_appendix_only(written: list[str],
                         outputs: "AppendixOutputs | None" = None) -> None:
    """Every path this run wrote must sit under the appendix directory or be the
    run log. Fails loudly otherwise — this is what makes "appendix-only" a
    property of the code rather than of the docstring.

    The guard follows the output directory rather than being relaxed for it: with
    a custom --output-dir it refuses anything outside THAT directory, exactly as
    strictly as it refuses anything outside the published one. Defaulting to the
    published tree keeps the check meaningful for a caller that has no
    AppendixOutputs to hand."""
    allowed = ((APPENDIX_DIR.replace(os.sep, "/"), LOG_PATH.replace(os.sep, "/"))
               if outputs is None else (outputs.dir_rel, outputs.log_rel))
    stray = [p for p in written if not p.startswith(allowed)]
    if stray:
        raise RuntimeError(
            f"Appendix run wrote outside {allowed[0]}: {stray}")


def reconcile_with_primary(primary: dict[str, object], df: pd.DataFrame,
                           year: int, validation: list[dict[str, object]]) -> None:
    """
    Check that the appendix's tract and policy totals equal the primary
    analysis's. If they differ, the appendix is describing a different sample
    from the one the thesis's primary result describes, and every "the only
    difference is the premium statistic" claim in this file would be false.
    """
    bench: pd.DataFrame = primary["tables"][PRIMARY_BENCHMARK]      # type: ignore[index]
    row = bench[bench["benchmark_id"] == "CBO"].iloc[0]
    exp_tracts, exp_policies = int(row["n_tracts"]), int(row["n_policies"])
    got_tracts, got_policies = int(len(df)), int(df["n_policies"].sum())

    ok = (exp_tracts == got_tracts) and (exp_policies == got_policies)
    validation.append({
        "year": year,
        "check": "tract and policy totals reconcile with the primary benchmark table",
        "n_failing": 0 if ok else 1,
        "n_rows": got_tracts,
        "outcome": "pass" if ok else "FAIL",
    })
    if not ok:
        raise ValueError(
            f"[{year}] appendix sample ({got_tracts:,} tracts, {got_policies:,} policies) "
            f"does not reconcile with the primary benchmark table "
            f"({exp_tracts:,} tracts, {exp_policies:,} policies).")


# =============================================================
# 4  SECTION A — DEFINITION COMPARISON
# =============================================================

def build_definition_comparison(df_by_year: dict[int, pd.DataFrame]) -> pd.DataFrame:
    """
    Appendix table a01. For each year and each of the two FIAR definitions, the
    point estimate under the SAME aggregation, sample and denominator.

    Reading the two rows of a year against each other isolates the ONLY thing
    that differs between them: median premium versus mean premium in the
    numerator. Every other column is identical by construction, and is written
    out in full precisely so a reader can verify that rather than take it on
    trust.
    """
    rows: list[dict[str, object]] = []
    for year in sorted(df_by_year):
        df = df_by_year[year]
        n_tracts   = int(len(df))
        n_policies = int(df["n_policies"].sum())
        for def_id, def_label, column, premium_stat in DEFINITIONS:
            estimate = _equal_weighted_median(df[column].to_numpy(dtype=float))
            rows.append({
                "year": year,
                "definition_id": def_id,
                "definition_label": def_label,
                "fiar_column": column,
                "fiar_formula": core.fiar_formula(column, BASIS),
                "premium_statistic": premium_stat,
                "income_denominator": INCOME_DENOMINATOR,
                "weighting": core.WEIGHT_EQUAL,
                "aggregation": AGGREGATION,
                "estimate": estimate,
                "estimate_percent": 100.0 * estimate,
                "n_tracts": n_tracts,
                "n_policies": n_policies,
                "sample_definition": SAMPLE_DEFINITION,
                "is_primary_appendix_year": (year == PRIMARY_YEAR),
                "year_role": ("main appendix year" if year == PRIMARY_YEAR
                              else "transition-year context only"),
            })

    out = pd.DataFrame(rows)

    # The Choi-minus-CBO difference, derived once per year FROM THE ROWS ABOVE
    # rather than recomputed from the data, so the table and its own difference
    # column can never disagree.
    per_year = {
        int(y): (float(g[g["definition_id"] == "Choi_analog"]["estimate"].iloc[0])
                 - float(g[g["definition_id"] == "CBO_analog"]["estimate"].iloc[0]))
        for y, g in out.groupby("year")
    }
    out["choi_minus_cbo"] = out["year"].map(per_year)
    out["choi_minus_cbo_percentage_points"] = 100.0 * out["choi_minus_cbo"]
    return out


# =============================================================
# 5  SECTION B — REFERENCE COMPARISON
# =============================================================
# WHY THIS IS AN APPENDIX AND NOT A SECOND BENCHMARK. The Choi comparison is not
# a second benchmark beside CBO, and no disagreement between the two can move the
# H1 verdict. The paper (p. 6) and the first author (J. Choi, personal
# communication, 16 July 2026) describe the 1% value as the unweighted median,
# across tracts with at least one NFIP policy, of the tract mean insurance premium
# (not the total policy cost) over the study period divided by tract median
# household income. This project differs in three ways:
#   * it uses policyCost, which includes fees;
#   * it measures one year, not an average over a study period;
#   * it keeps tracts with at least ten policies, not one.
# The take-up analysis of the source study is restricted to non-SFHA policies
# (p. 3); whether its cost burden is, is not stated. A comparison with these
# differences cannot carry inferential weight; what it can honestly support is
# here: a sensitivity check on the premium statistic, plus a reference point.
#
# WHAT THE 1% VALUE IS - AND IS NOT.
#   IS:     the national median homeowner cost burden reported and used by Choi
#           et al. (2024) as a study-specific high/low burden split.
#   IS NOT: a universal affordability threshold, a normative affordability limit,
#           an exact replication benchmark, or an independently validated welfare
#           threshold. No output of this file may describe it as any of those;
#           sq1_core.assert_no_prohibited_wording() enforces this on every
#           generated narrative string, and the run fails if it is violated.
#
# MEASURE. FIAR_Choi_i = FIAR_mean_i = mean_premium_i / median_household_income_i,
# aggregated as the EQUALLY-WEIGHTED MEDIAN across retained tracts i - identical
# in every respect to the primary CBO comparison except for the premium statistic
# in the numerator. The two analogs are computed from the SAME frame, so the same
# tract IDs, the same policy floor, the same ACS join, the same vintage rescue and
# the same year enter both. assert_identical_samples() proves this rather than
# asserting it in prose.
#
# INFERENCE. The approved primary design, unchanged: 95% percentile confidence
# interval from a bootstrap that resamples COMPLETE COUNTIES (the county count is
# n_counties in table 01), 2,000 draws, seed 42. NO p-value. An ordinary bootstrap
# is centred on the observed estimate rather than on the null, so the share of
# draws beyond the 1% value is not a valid hypothesis-test p-value and is not
# computed here under any name.

def build_benchmark_comparison(
    df: pd.DataFrame,
    year: int,
    n_boot: int = N_BOOT,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    Appendix table a02: the Choi-analog estimate for *year* with its 95%
    county-block bootstrap interval, its three effect-size expressions against
    the 1% reference, and the full comparability posture.

    NO H1 VERDICT AND NO P-VALUE. This table reports where the estimate sits
    relative to a reference value; it does not test a hypothesis. The interval is
    the one inferential statement made, and it covers only this study's sampling
    uncertainty — Choi et al. publish no uncertainty for the 1% value, so it
    enters as a fixed constant and an honest comparison would be wider still.

    *df* is the year's tract frame, *year* the appendix year, *n_boot* and
    *seed* the county-block bootstrap settings. Returns table a02 as a one-row
    frame.
    """
    core.assert_benchmark_definition("Choi", core.FIAR_DEF_CHOI)

    values   = df[core.FIAR_DEF_CHOI].to_numpy(dtype=float)
    counties = core.county_codes(df["fips11"])
    estimate = _equal_weighted_median(values)

    boot = core.county_block_bootstrap(
        counties, lambda idx: _equal_weighted_median(values[idx]), n_boot, seed)
    n_valid = core.valid_draws(boot)
    if n_valid < MIN_VALID_DRAW_SHARE * n_boot:
        raise ValueError(
            f"[appendix {year}] only {n_valid:,}/{n_boot:,} bootstrap draws were finite "
            f"(minimum {MIN_VALID_DRAW_SHARE:.0%}) — refusing to report an interval.")
    ci_lo, ci_hi = core.percentile_ci(boot, 95.0)

    effects   = core.benchmark_effect_sizes(estimate, CHOI_REFERENCE)
    inside    = core.benchmark_inside_ci(ci_lo, ci_hi, CHOI_REFERENCE)
    direction = core.benchmark_direction(estimate, CHOI_REFERENCE)

    interpretation = (
        f"The {year} Choi-analog measure — the equally-weighted median across "
        f"{len(df):,} retained tracts of {GL.label('premium_mean', False)} over tract "
        f"{GL.label('income', False)} — was {100 * estimate:.2f}% "
        f"({GL.ci('county_block_bootstrap', n_draws=n_boot)}: "
        f"{100 * ci_lo:.2f}%-{100 * ci_hi:.2f}%), "
        f"{effects['difference_percentage_points']:+.2f} {GL.PP} "
        f"({effects['relative_difference_percent']:+.1f}%) {direction} the 1.00% "
        f"reference value, which lies {'inside' if inside else 'outside'} the "
        f"interval. The reference is the {CHOI_REFERENCE_LABEL}. Because the "
        f"aggregation behind it cannot be reproduced from the available "
        f"documentation, and because the source study's sample and premium field "
        f"differ from this project's, the comparison is an approximate operational "
        f"one and not an exact replication.")
    core.assert_no_prohibited_wording(interpretation, f"a02 interpretation {year}")

    return pd.DataFrame([{
        "year": year,
        "primary_appendix_year": PRIMARY_YEAR,
        "benchmark_id": "Choi",
        "benchmark_label": CHOI_REFERENCE_LABEL,
        "benchmark_source": CHOI_REFERENCE_SOURCE,
        "benchmark_value": CHOI_REFERENCE,
        "benchmark_value_percent": 100.0 * CHOI_REFERENCE,
        "benchmark_uncertainty": "not published; reference treated as a fixed constant",
        "project_measure": core.FIAR_DEF_CHOI,
        "project_formula": core.fiar_formula(core.FIAR_DEF_CHOI, BASIS),
        "aggregation": AGGREGATION,
        "weighting": core.WEIGHT_EQUAL,
        "estimate": estimate,
        "estimate_percent": 100.0 * estimate,
        "ci_low": ci_lo,
        "ci_high": ci_hi,
        "ci_low_percent": 100.0 * ci_lo,
        "ci_high_percent": 100.0 * ci_hi,
        "absolute_difference": effects["absolute_difference"],
        "difference_percentage_points": effects["difference_percentage_points"],
        "relative_difference_percent": effects["relative_difference_percent"],
        "benchmark_inside_ci": inside,
        "direction": direction,
        "comparability_status": COMPARABILITY_STATUS,
        "exact_replication": EXACT_REPLICATION,
        "inferential_role": INFERENTIAL_ROLE,
        "affects_primary_h1_verdict": AFFECTS_PRIMARY_H1_VERDICT,
        "n_tracts": int(len(df)),
        "n_policies": int(df["n_policies"].sum()),
        "sample_definition": SAMPLE_DEFINITION,
        "bootstrap_unit": BOOTSTRAP_UNIT,
        "bootstrap_draws_requested": n_boot,
        "bootstrap_draws_valid": n_valid,
        "seed": seed,
        "p_value": ("not reported: an ordinary bootstrap is centred on the observed "
                    "estimate, not on the null, so the share of draws beyond the "
                    "reference is not a valid hypothesis-test p-value"),
        "interpretation": interpretation,
    }])


# =============================================================
# 6  SECTION C — APPENDIX DISTRIBUTION
# =============================================================

def build_distribution(df: pd.DataFrame, year: int) -> pd.DataFrame:
    """
    Appendix table a03: the FIAR_mean distribution, tidy, one row per statistic.

    Two DIFFERENT quantities are reported for the exceedance share and they are
    labelled as such, because collapsing them is the easiest way to misread this
    table:

      equal_tract   share of retained TRACTS whose FIAR_mean exceeds 1%
      policy_count  share of retained POLICIES located in such tracts —
                    an exposure share, NOT a count of households

    Neither is a share of individual households facing a burden above 1%: the
    numerator of FIAR_mean is a tract average and the denominator is a tract
    median, so no row here describes any individual household.

    Percentiles and the IQR are reported under equal tract weighting only — the
    appendix's aggregation, matching the headline estimate in a02.

    *df* is the year's tract frame, *year* the appendix year. Returns table a03,
    one row per statistic.
    """
    values     = df[core.FIAR_DEF_CHOI].to_numpy(dtype=float)
    w_equal    = core.equal_weights(len(df))
    w_policy   = df["n_policies"].to_numpy(dtype=float)
    n_tracts   = int(len(df))
    n_policies = int(w_policy.sum())

    def _row(statistic: str, estimate: float, weighting: str, unit: str,
             interpretation: str) -> dict[str, object]:
        return {
            "year": year,
            "fiar_definition": core.FIAR_DEF_CHOI,
            "fiar_formula": core.fiar_formula(core.FIAR_DEF_CHOI, BASIS),
            "weighting": weighting,
            "statistic": statistic,
            "estimate": estimate,
            "estimate_percent": 100.0 * estimate,
            "unit": unit,
            "interpretation": interpretation,
            "n_tracts": n_tracts,
            "n_policies": n_policies,
            "sample_definition": SAMPLE_DEFINITION,
        }

    quantiles = core_stats.weighted_quantiles(values, w_equal, list(APPENDIX_PERCENTILES))
    by_pct = dict(zip(APPENDIX_PERCENTILES, quantiles, strict=True))

    rows: list[dict[str, object]] = [
        _row(f"P{q}", by_pct[q], core.WEIGHT_EQUAL, "share of household income",
             f"the {q}th percentile tract, tracts equally weighted")
        for q in APPENDIX_PERCENTILES
    ]
    rows.append(_row("iqr", by_pct[75] - by_pct[25], core.WEIGHT_EQUAL,
                     "share of household income",
                     "P75 - P25 across equally-weighted tracts"))

    rows.append(_row(
        f"share_above_{APPENDIX_THRESHOLD:g}",
        core.weighted_share_above(values, w_equal, APPENDIX_THRESHOLD),
        core.WEIGHT_EQUAL, "share of retained tracts",
        f"share of retained TRACTS whose {GL.label('fiar_mean_def')} exceeds the 1% "
        "reference; not a share of households"))

    rows.append(_row(
        f"share_above_{APPENDIX_THRESHOLD:g}",
        core.weighted_share_above(values, w_policy, APPENDIX_THRESHOLD),
        core.WEIGHT_POLICY, "share of retained policies",
        "policy-weighted EXPOSURE share: the share of retained in-force policies "
        f"located in tracts whose {GL.label('fiar_mean_def')} exceeds the 1% "
        "reference; not a share of households"))

    return pd.DataFrame(rows)


# =============================================================
# 7  SECTION D — ROBUSTNESS SYNTHESIS  (reads 09b; never recomputes)
# =============================================================

def _a04_specs() -> list[tuple[str, str, str, str, str, str]]:
    """The three 09b checks table a04 reports, with the prose each row carries.

    Nothing here is recomputed from a sample: the estimates come from 09b's written CSVs."""
    specs = [
        # ROB2a, not ROB2: 09b reports the no-contents check as a
        # DECOMPOSITION, and ROB2a is its no-contents-policies row.
        (ROB_NO_CONTENTS, "ROB2a", GL.label("rob_ROB2a"),
         "policies: no-contents only, on the fixed tract set T",
         "premium definition (total policyCost), income definition, policy floor, "
         f"{GL.label('FIAR', False)} formulas, aggregation",
         "selected subsample: the difference reflects premium composition AND "
         "household selection, and does not identify a contents-premium amount"),
        (ROB_POLICY_FLOOR, "ROB3", GL.label("rob_ROB3"),
         "minimum in-force policies per retained tract: 10 -> 25",
         "matching, ACS vintage, cross-year rescue, vintage crosswalk rescue, "
         "FIAR formulas, aggregation",
         "a stricter floor changes which tracts qualify, so this compares two "
         "different tract universes rather than two estimates of one"),
        (ROB_POLICY_FLOOR, "ROB3b", GL.label("rob_ROB3b"),
         "cross-year rescue and vintage crosswalk rescue switched off, floor "
         "held at 10",
         "minimum-policy floor, matching, ACS vintage, FIAR formulas, aggregation",
         "isolates the rescue rules; reported separately from the floor check "
         "because it changes a different assumption"),
    ]
    return specs


def _a04_check_row(
    rows: list[dict[str, object]], r: pd.Series, filename: str, rid: str, label: str,
    changed: str, held: str, limitation: str,
) -> None:
    """One check's a04 row: 09b's two stored estimates, their difference and the
    above/below-1% reading, appended to `rows`."""
    p_est = float(r["fiar_mean_analog_primary"])
    r_est = float(r["fiar_mean_analog_robust"])
    abs_d = r_est - p_est
    rel_d = 100.0 * abs_d / p_est if p_est else float("nan")

    p_above = bool(p_est > CHOI_REFERENCE)
    r_above = bool(r_est > CHOI_REFERENCE)
    reading_changed = bool(p_above != r_above)

    interpretation = (
        f"Changing {changed} moves the {GL.label('premium_mean', False)} measure from "
        f"{100 * p_est:.2f}% to {100 * r_est:.2f}% "
        f"({100 * abs_d:+.2f} {GL.PP}, {rel_d:+.1f}%). Its position "
        f"relative to the 1% reference "
        f"{'CHANGES' if reading_changed else 'does not change'} "
        f"({'above' if p_above else 'at or below'} -> "
        f"{'above' if r_above else 'at or below'}).")
    core.assert_no_prohibited_wording(interpretation, f"a04 {rid}")

    rows.append({
        "robustness_id": rid,
        "robustness_label": label,
        "assumption_changed": changed,
        "assumptions_held_constant": held,
        "year": PRIMARY_YEAR,
        "primary_estimate": p_est,
        "robustness_estimate": r_est,
        "primary_estimate_percent": 100.0 * p_est,
        "robustness_estimate_percent": 100.0 * r_est,
        "absolute_difference": abs_d,
        "difference_percentage_points": 100.0 * abs_d,
        "relative_difference_percent": rel_d,
        "primary_above_1pct": p_above,
        "robustness_above_1pct": r_above,
        "qualitative_reading_changed": reading_changed,
        "n_tracts": int(r.get("n_tracts_robust", -1)),
        "n_policies": int(r.get("n_policies_robust", -1)),
        "interpretation": interpretation,
        "limitation": limitation,
        "source_output_file": os.path.join(ROBUSTNESS_DIR, filename).replace(os.sep, "/"),
        "recomputed_here": False,
    })


def _a04_rob1_row(rows: list[dict[str, object]]) -> None:
    """ROB1's explicit not-applicable row, appended to `rows`."""
    # ROB1 is recorded as an explicit not-applicable row rather than omitted in
    # silence, so a reader can see that it was considered and why it is absent.
    rows.append({
        "robustness_id": "ROB1",
        "robustness_label": GL.label("rob_ROB1"),
        "assumption_changed": "income denominator: ACS 5-year -> ACS 1-year",
        "assumptions_held_constant": "not applicable — check not included",
        "year": PRIMARY_YEAR,
        "primary_estimate": float("nan"),
        "robustness_estimate": float("nan"),
        "primary_estimate_percent": float("nan"),
        "robustness_estimate_percent": float("nan"),
        "absolute_difference": float("nan"),
        "difference_percentage_points": float("nan"),
        "relative_difference_percent": float("nan"),
        "primary_above_1pct": None,
        "robustness_above_1pct": None,
        "qualitative_reading_changed": None,
        "n_tracts": -1,
        "n_policies": -1,
        "interpretation": "not applicable to this appendix — no tract-level "
                          "mean-premium analog exists for this check",
        "limitation": ROB1_EXCLUSION_REASON,
        "source_output_file": "",
        "recomputed_here": False,
    })


def build_robustness_summary(
    robustness: dict[str, object],
    warnings: list[str],
) -> pd.DataFrame:
    """
    Appendix table a04: 09b's own mean-premium analog figures, organised.

    NOTHING IS RECOMPUTED HERE. Every estimate in this table is read from a CSV
    09b wrote; this function selects the primary-year rows, pairs each with its
    primary counterpart, and derives only the differences and the above/below-1%
    readings. If 09b has not run, those rows are absent and the appendix says so.

    ROB1 (ACS income vintage) is excluded by design — see ROB1_EXCLUSION_REASON.
    """
    tables: dict[str, pd.DataFrame] = robustness["tables"]        # type: ignore[assignment]

    specs = _a04_specs()

    rows: list[dict[str, object]] = []
    for filename, rid, label, changed, held, limitation in specs:
        df = tables.get(filename)
        if df is None:
            continue
        sel = df[(df["robustness_id"] == rid) & (df["year"] == PRIMARY_YEAR)]
        if sel.empty:
            warnings.append(f"{filename} carries no {rid} row for {PRIMARY_YEAR}; "
                            "that appendix row is omitted.")
            continue
        r = sel.iloc[0]

        _a04_check_row(rows, r, filename, rid, label, changed, held, limitation)

    _a04_rob1_row(rows)

    return pd.DataFrame(rows)


# =============================================================
# 8  SECTION E — APPENDIX CONCLUSION AND SUMMARY
# =============================================================

def _conclusion_inputs(
    df_bench: pd.DataFrame, df_rob: pd.DataFrame, sensitivity_tolerance_rel: float,
) -> tuple[float, float, float, bool, int, bool, float, bool]:
    """The stored values the conclusion is selected from: the benchmark row, and what the
    assessed sensitivity checks did to it."""
    r = df_bench.iloc[0]
    estimate = float(r["estimate"])
    ci_lo, ci_hi = float(r["ci_low"]), float(r["ci_high"])
    inside = bool(r["benchmark_inside_ci"])

    assessed = (df_rob[df_rob["qualitative_reading_changed"].notna()]
                if not df_rob.empty else df_rob)
    n_assessed = int(len(assessed))
    any_flip = (bool(assessed["qualitative_reading_changed"].astype(bool).any())
                if n_assessed else False)
    max_rel = (float(assessed["relative_difference_percent"].abs().max())
               if n_assessed else float("nan"))
    any_large = bool(np.isfinite(max_rel) and max_rel > sensitivity_tolerance_rel)
    return estimate, ci_lo, ci_hi, inside, n_assessed, any_flip, max_rel, any_large


def _conclusion_category(
    estimate: float, ci_lo: float, ci_hi: float, inside: bool, any_flip: bool,
    any_large: bool,
) -> str:
    """The category, selected mechanically in the fixed order of precedence."""
    if not (np.isfinite(estimate) and np.isfinite(ci_lo) and np.isfinite(ci_hi)):
        category = CONCLUSION_UNAVAILABLE
    elif inside:
        category = CONCLUSION_REFERENCE_IN_CI
    elif estimate < CHOI_REFERENCE:
        category = CONCLUSION_BELOW_REFERENCE
    elif any_flip:
        category = CONCLUSION_POSITION_CHANGES
    elif any_large:
        category = CONCLUSION_ABOVE_SENSITIVE
    else:
        category = CONCLUSION_ABOVE_STABLE
    return category


def _conclusion_text(
    category: str, estimate: float, ci_lo: float, ci_hi: float, n_assessed: int,
    any_flip: bool, max_rel: float, sensitivity_tolerance_rel: float,
) -> tuple[str, str]:
    """The sentence for the selected category, with the standing caveat and the
    robustness reading."""
    stability = ("no sensitivity check carrying a mean-premium analog was available"
                 if not n_assessed else
                 "the qualitative position changes under at least one assessed check"
                 if any_flip else
                 f"the qualitative position held across all {n_assessed} assessed "
                 f"checks, the largest of which moves the estimate by {max_rel:.1f}%")

    caveat = (
        "The source study divides the tract mean insurance premium (not the total "
        "policy cost) over its study period by tract median household income and "
        "takes the unweighted median across tracts with at least one NFIP policy "
        "(Choi et al., 2024, p. 6; J. Choi, personal communication, 16 July 2026). "
        "This project uses policyCost, which includes fees, a single year, and "
        "tracts with at least ten policies, so the result is a supplementary "
        "operational comparison rather than an exact replication. It does not "
        "determine the primary H1 verdict, which rests on the CBO (2017) "
        "comparison alone.")

    head = {
        CONCLUSION_ABOVE_STABLE: (
            f"The {PRIMARY_YEAR} Choi-analog estimate of {100 * estimate:.2f}% lies "
            f"above the 1% reference value and its qualitative position is held "
            f"across the assessed sensitivity checks."),
        CONCLUSION_ABOVE_SENSITIVE: (
            f"The {PRIMARY_YEAR} Choi-analog estimate of {100 * estimate:.2f}% lies "
            f"above the 1% reference value, but it is quantitatively sensitive: at "
            f"least one assessed check moves it by more than "
            f"{sensitivity_tolerance_rel:.0f}%."),
        CONCLUSION_POSITION_CHANGES: (
            f"The {PRIMARY_YEAR} Choi-analog estimate of {100 * estimate:.2f}% lies "
            f"above the 1% reference value, but its position relative to that value "
            f"changes under at least one assessed sensitivity check."),
        CONCLUSION_REFERENCE_IN_CI: (
            f"The 1% reference value lies inside the 95 % confidence interval of the "
            f"{PRIMARY_YEAR} Choi-analog estimate "
            f"({100 * ci_lo:.2f}%-{100 * ci_hi:.2f}%), so the two are not clearly "
            f"distinguishable given this study's sampling uncertainty."),
        CONCLUSION_BELOW_REFERENCE: (
            f"The {PRIMARY_YEAR} Choi-analog estimate of {100 * estimate:.2f}% lies "
            f"below the 1% reference value."),
        CONCLUSION_UNAVAILABLE: (
            "The supplementary comparison could not be completed because the "
            "required estimate or interval is unavailable."),
    }[category]

    conclusion = f"{head} {caveat}"
    core.assert_no_prohibited_wording(conclusion, "appendix conclusion")
    return conclusion, stability


def _conclusion_relation(inside: bool, estimate: float) -> str:
    """How this measure relates to the primary descriptive finding, in the one permitted
    vocabulary."""
    # How the appendix measure relates to the primary DESCRIPTIVE burden finding.
    # The permitted vocabulary is "consistent with" / "not clearly distinguishable
    # from" / "not consistent with" — never "supports H1".
    relation = ("not clearly distinguishable from" if inside
                else "consistent with" if estimate > CHOI_REFERENCE
                else "not consistent with")
    return relation


def derive_conclusion(
    df_bench: pd.DataFrame,
    df_rob: pd.DataFrame,
    sensitivity_tolerance_rel: float = SENSITIVITY_TOLERANCE_REL_PERCENT,
) -> dict[str, object]:
    """
    Select the appendix conclusion MECHANICALLY from the stored values. No branch
    is chosen by inspecting the result and deciding it reads well; the six
    permitted categories are fixed in advance and the data selects one.

    Order of precedence, from the weakest claim to the strongest:
      1. no usable estimate or interval          -> comparison unavailable
      2. reference inside the 95% interval       -> not distinguishable
      3. estimate below the reference            -> below
      4. a sensitivity check flips the position  -> position changes
      5. above, but a check moves it > tolerance -> above but sensitive
      6. above, position held within the tolerance -> above and stable

    *df_bench* is table a02, *df_rob* table a04, *sensitivity_tolerance_rel* the
    relative tolerance in percent. Returns {category, conclusion,
    robustness_reading, n_checks_assessed, ...}.
    """
    estimate, ci_lo, ci_hi, inside, n_assessed, any_flip, max_rel, any_large = (
        _conclusion_inputs(df_bench, df_rob, sensitivity_tolerance_rel))
    category = _conclusion_category(estimate, ci_lo, ci_hi, inside, any_flip, any_large)
    conclusion, stability = _conclusion_text(
        category, estimate, ci_lo, ci_hi, n_assessed, any_flip, max_rel,
        sensitivity_tolerance_rel)
    relation = _conclusion_relation(inside, estimate)

    return {
        "category": category,
        "conclusion": conclusion,
        "robustness_reading": stability,
        "n_checks_assessed": n_assessed,
        "max_relative_difference_percent": max_rel,
        "any_position_change": any_flip,
        "relation_to_primary_finding": relation,
    }


def build_appendix_summary(df_bench: pd.DataFrame,
                           conclusion: dict[str, object]) -> pd.DataFrame:
    """Appendix table a05: the ONE thesis-facing row. Every value is read from
    tables a02 and a04; nothing is recomputed."""
    r = df_bench.iloc[0]
    return pd.DataFrame([{
        "appendix_title": APPENDIX_TITLE,
        "purpose": APPENDIX_PURPOSE,
        "choi_measure_definition": core.fiar_formula(core.FIAR_DEF_CHOI, BASIS),
        "choi_measure_aggregation": AGGREGATION,
        "choi_reference_value": CHOI_REFERENCE,
        "choi_reference_value_percent": 100.0 * CHOI_REFERENCE,
        "choi_reference_description": CHOI_REFERENCE_LABEL,
        "comparability_status": COMPARABILITY_STATUS,
        "exact_replication": EXACT_REPLICATION,
        "inferential_role": INFERENTIAL_ROLE,
        "primary_year": PRIMARY_YEAR,
        "primary_estimate": float(r["estimate"]),
        "primary_estimate_percent": float(r["estimate_percent"]),
        "ci_low": float(r["ci_low"]),
        "ci_high": float(r["ci_high"]),
        "difference_percentage_points": float(r["difference_percentage_points"]),
        "direction": str(r["direction"]),
        "benchmark_inside_ci": bool(r["benchmark_inside_ci"]),
        "conclusion_category": conclusion["category"],
        "robustness_reading": conclusion["robustness_reading"],
        "n_robustness_checks_assessed": conclusion["n_checks_assessed"],
        "relation_to_primary_descriptive_finding": conclusion["relation_to_primary_finding"],
        "affects_primary_h1_verdict": AFFECTS_PRIMARY_H1_VERDICT,
        "causal_claim_permitted": CAUSAL_CLAIM_PERMITTED,
        "main_limitation": (
            "The source study's 1% value uses the mean premium without fees, "
            "averaged over its study period, across tracts with at least one policy "
            "(Choi et al., 2024, p. 6; personal communication, 16 July 2026); this "
            "project uses policyCost, one year and a floor of ten policies. Its "
            "take-up analysis is restricted to non-SFHA policies (p. 3); whether the "
            "cost burden is, is not stated. The 1% value is a study-specific national median "
            "split, not a validated affordability threshold, and it is treated as a "
            "fixed constant because no sampling uncertainty is published for it."),
        "thesis_ready_conclusion": conclusion["conclusion"],
        "inference": (f"{GL.ci('county_block_bootstrap', n_draws=N_BOOT)} (percentile; "
                      f"block = {BOOTSTRAP_UNIT}), seed {RANDOM_SEED}; no p-value "
                      f"reported"),
    }])


# =============================================================
# 9  REPORTING  (printing only — never recomputes a statistic)
# =============================================================

def _wrap(text: str, width: int) -> list[str]:
    """Minimal greedy word wrap for the console conclusion. Avoids a textwrap
    import for one call site and keeps the output width deterministic."""
    words, lines, cur = text.split(), [], ""
    for word in words:
        if cur and len(cur) + 1 + len(word) > width:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    if cur:
        lines.append(cur)
    return lines


def _report_role_and_comparability() -> None:
    """Section 1: what this appendix is and is not."""
    print("\n1. Role and comparability")
    print("   Measure    : mean tract premium / tract median household income")
    print(f"   Aggregation: {AGGREGATION}")
    print(f"   Reference  : {100 * CHOI_REFERENCE:.2f}%")
    print(f"   The reference is the {CHOI_REFERENCE_LABEL}.")
    print(f"   Role       : {INFERENTIAL_ROLE}")
    print(f"   Status     : {COMPARABILITY_STATUS} (exact replication: {EXACT_REPLICATION})")
    print(f"   Affects the primary H1 verdict: {AFFECTS_PRIMARY_H1_VERDICT}")


def _report_main_result(b: pd.Series) -> None:
    """Section 2: the primary-year estimate, its interval and its inference basis."""
    print(f"\n2. Main {PRIMARY_YEAR} result")
    print(f"   Tracts     : {int(b['n_tracts']):,}")
    print(f"   Policies   : {int(b['n_policies']):,}")
    print(f"   Estimate   : {float(b['estimate_percent']):.2f}%")
    print(f"   95% CI     : [{float(b['ci_low_percent']):.2f}%, "
          f"{float(b['ci_high_percent']):.2f}%]")
    print(f"   Difference : {float(b['difference_percentage_points']):+.2f} percentage "
          f"points {b['direction']} {100 * CHOI_REFERENCE:.2f}% "
          f"({float(b['relative_difference_percent']):+.1f}% relative)")
    print(f"   Reference {'INSIDE' if bool(b['benchmark_inside_ci']) else 'outside'} "
          f"the interval")
    print(f"   Inference  : {BOOTSTRAP_UNIT} bootstrap, "
          f"{int(b['bootstrap_draws_valid']):,}/{int(b['bootstrap_draws_requested']):,} "
          f"valid draws, seed {int(b['seed'])}; no p-value reported")


def _report_definition_comparison(df_def: pd.DataFrame) -> None:
    """Section 3: the two premium definitions on the same tracts."""
    print("\n3. Premium-definition comparison (same tracts, same denominator)")
    for year in sorted(df_def["year"].unique()):
        sub  = df_def[df_def["year"] == year]
        cbo  = float(sub[sub["definition_id"] == "CBO_analog"]["estimate"].iloc[0])
        choi = float(sub[sub["definition_id"] == "Choi_analog"]["estimate"].iloc[0])
        role = "MAIN   " if int(year) == PRIMARY_YEAR else "context"
        print(f"   {int(year)} [{role}]  CBO analog : {core.format_pct(cbo)}   "
              f"Choi analog : {core.format_pct(choi)}   "
              f"difference : {100 * (choi - cbo):+.2f} pp")
    print("   The only difference between the two columns is the premium statistic;")
    print("   sample, denominator, weighting and aggregation are identical.")


def _report_distribution(df_dist: pd.DataFrame) -> None:
    """Section 4: the distribution around the reference value."""
    print(f"\n4. Distribution around {100 * CHOI_REFERENCE:.0f}% ({PRIMARY_YEAR})")
    share_key = f"share_above_{APPENDIX_THRESHOLD:g}"
    eq = float(df_dist[(df_dist["statistic"] == share_key)
                       & (df_dist["weighting"] == core.WEIGHT_EQUAL)]["estimate"].iloc[0])
    pw = float(df_dist[(df_dist["statistic"] == share_key)
                       & (df_dist["weighting"] == core.WEIGHT_POLICY)]["estimate"].iloc[0])
    p50 = float(df_dist[df_dist["statistic"] == "P50"]["estimate"].iloc[0])
    p90 = float(df_dist[df_dist["statistic"] == "P90"]["estimate"].iloc[0])
    print(f"   Equal-tract share above {100 * CHOI_REFERENCE:.0f}% : {core.format_pct(eq, 1)}"
          f"   (share of retained TRACTS)")
    print(f"   Policy-weighted share      : {core.format_pct(pw, 1)}"
          f"   (share of retained POLICIES in such tracts)")
    print(f"   Median tract {core.format_pct(p50)}, P90 {core.format_pct(p90)}")
    print("   These are two different quantities; neither is a share of individual")
    print("   households, because FIAR_mean has a tract-average numerator and a")
    print("   tract-median denominator.")


def _report_robustness(df_rob: pd.DataFrame, conclusion: dict[str, object]) -> None:
    """Section 5: 09b's readings, as stored."""
    print("\n5. Robustness synthesis (read from 09b; nothing recomputed here)")
    labels = {
        "ROB1":  "ACS income vintage   ",
        "ROB2a": "No-contents subsample",
        "ROB3":  "Minimum-policy floor ",
        "ROB3b": "Rescue rules removed ",
    }
    for rid in ("ROB1", "ROB2a", "ROB3", "ROB3b"):
        sel = df_rob[df_rob["robustness_id"] == rid]
        if sel.empty:
            print(f"   {labels[rid]}: not available (09b output missing)")
            continue
        r = sel.iloc[0]
        if pd.isna(r["qualitative_reading_changed"]):
            print(f"   {labels[rid]}: not applicable")
            continue
        verdict = "CHANGED" if bool(r["qualitative_reading_changed"]) else "held"
        print(f"   {labels[rid]}: {verdict:<7} "
              f"({float(r['primary_estimate_percent']):.2f}% -> "
              f"{float(r['robustness_estimate_percent']):.2f}%, "
              f"{float(r['relative_difference_percent']):+.1f}%)")
    print(f"   Reading: {conclusion['robustness_reading']}.")


def _report_conclusion(conclusion: dict[str, object]) -> None:
    """Section 6: the selected category, its sentence, and the H1 disclaimer."""
    print("\n6. Appendix conclusion")
    print(f"   Category: {conclusion['category']}")
    for line in _wrap(str(conclusion["conclusion"]), 66):
        print(f"   {line}")
    print("\n   Relative to the primary descriptive burden finding, this measure is")
    print(f"   {conclusion['relation_to_primary_finding']} it.")
    print("   This appendix states NO H1 verdict. The H1 verdict is owned by")
    print("   09_SQ1_national.py and rests on the CBO (2017) comparison alone.")


def _report_outputs(written: list[str], manifest: dict[str, object], log_rel: str | None) -> None:
    """Section 7: what this run wrote."""
    print("\n7. Outputs")
    for path in written:
        print(f"   {path}")
    print(f"\n   Manifest : {manifest['manifest_path']}")
    print(f"   Log      : {log_rel or LOG_PATH.replace(os.sep, '/')}")
    print(f"   Runtime  : {manifest['runtime_seconds']:.1f}s   "
          f"git {manifest['git']['commit'] or 'n/a'}"                        # type: ignore[index]
          f"{' (DIRTY working tree)' if manifest['git']['working_tree_dirty'] else ''}")  # type: ignore[index]


def _report_validation(validation: list[dict[str, object]], mode: str) -> None:
    """The validation report. Its mode gate is inside this function, so the gate
    travels with the block it guards; the same holds for _report_input_hashes."""
    if mode in ("full", "debug"):
        print(f"\n{'-' * 70}\n[full] Validation report\n{'-' * 70}")
        v = pd.DataFrame(validation)
        print(v.to_string(index=False))
        print(f"\n[full] {int((v['outcome'] == 'pass').sum())}/{len(v)} checks passed; "
              "0 rows dropped (any failing check aborts the run).")


def _report_input_hashes(manifest: dict[str, object], mode: str) -> None:
    """The upstream hashes, gated on the report mode."""
    if mode == "debug":
        print(f"\n{'-' * 70}\n[debug] Upstream SHA-256 (unchanged by this run)\n{'-' * 70}")
        for path, digest in manifest["input_hashes"].items():                # type: ignore[index]
            print(f"   {digest[:16]}...  {path}")


def report(
    df_def: pd.DataFrame,
    df_bench: pd.DataFrame,
    df_dist: pd.DataFrame,
    df_rob: pd.DataFrame,
    conclusion: dict[str, object],
    written: list[str],
    manifest: dict[str, object],
    validation: list[dict[str, object]],
    mode: str,
    log_rel: str | None = None,
) -> None:
    """Print the appendix report: role and comparability, the definitions, the
    benchmark comparison, the distribution, the robustness rows and the
    conclusion.

    *df_def*, *df_bench*, *df_dist* and *df_rob* are the appendix tables,
    *conclusion* the derived conclusion, *written* the files written, *manifest*
    the manifest, *validation* the input checks; *mode* is one of REPORT_MODES
    ("summary", "full", "debug") and sets the detail, *log_rel* names the log.
    Writes nothing and returns nothing."""
    b = df_bench.iloc[0]

    print("=" * 70)
    print("SQ1 APPENDIX - Supplementary Choi et al. comparison")
    print("=" * 70)
    _report_role_and_comparability()
    _report_main_result(b)
    _report_definition_comparison(df_def)
    _report_distribution(df_dist)
    _report_robustness(df_rob, conclusion)
    _report_conclusion(conclusion)
    _report_outputs(written, manifest, log_rel)
    _report_validation(validation, mode)
    _report_input_hashes(manifest, mode)


# =============================================================
# 10  OUTPUT
# =============================================================

def write_manifest(
    base_dir: str,
    input_hashes: dict[str, str],
    outputs: list[str],
    warnings: list[str],
    validation: list[dict[str, object]],
    runtime_s: float,
    df_bench: pd.DataFrame,
    conclusion: dict[str, object],
    git: dict[str, object],
    input_paths_abs: list[str],
    manifest_path: str | None = None,
    producer_stale: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    """Reproducibility manifest for the APPENDIX run. Every path is
    project-relative; no absolute user path is ever embedded.

    manifest_path defaults to the published location, so a caller that passes
    nothing writes the published manifest.

    *input_hashes* and *input_paths_abs* are the inputs read (by
    project-relative path and absolute), *outputs* the files written, *warnings*,
    *validation*, *runtime_s* and *git* as recorded, *df_bench* and *conclusion*
    the result, *producer_stale* the overridden producer checks. Writes the
    manifest to *manifest_path* and returns it."""
    if manifest_path is None:
        manifest_path = os.path.join(base_dir, APPENDIX_MANIFEST)
    b = df_bench.iloc[0]

    extra: dict[str, object] = {
        "role": "appendix (supplementary)",
        "purpose": APPENDIX_PURPOSE,
        "input_hashes": input_hashes,
        # What ONE counted record is, read back from the PRIMARY manifest rather
        # than from 07: this file may never import 07's matcher (by design),
        # and 09 wrote that block from 07's own
        # helpers, so this is the same facts one step removed. A manifest without
        # it cannot tell a reader whether its counts are policies in force or
        # policy terms, because n_policies keeps its name under both.
        "counting_unit": _counting_unit_from_primary_manifest(base_dir),
        "years": {"primary_appendix_year": PRIMARY_YEAR, "context_year": CONTEXT_YEAR},
        "measure": {
            "fiar_formula": core.fiar_formula(core.FIAR_DEF_CHOI, BASIS),
            "fiar_column": core.FIAR_DEF_CHOI,
            "aggregation": AGGREGATION,
            "weighting": core.WEIGHT_EQUAL,
            "sample_definition": SAMPLE_DEFINITION,
        },
        "reference": {
            "value": CHOI_REFERENCE,
            "value_percent": 100.0 * CHOI_REFERENCE,
            "description": CHOI_REFERENCE_LABEL,
            "source": CHOI_REFERENCE_SOURCE,
            "uncertainty": "not published; treated as a fixed constant",
            "is_normative_threshold": False,
        },
        "comparability": {
            "status": COMPARABILITY_STATUS,
            "exact_replication": EXACT_REPLICATION,
            "inferential_role": INFERENTIAL_ROLE,
            "affects_primary_h1_verdict": AFFECTS_PRIMARY_H1_VERDICT,
            "causal_claim_permitted": CAUSAL_CLAIM_PERMITTED,
            "known_source_differences": [
                "the source study uses the mean insurance premium, not the total "
                "policy cost; this project uses policyCost, which includes fees",
                "the source study averages over its study period; this project "
                "uses one year",
                "the source study keeps tracts with at least one policy; this "
                "project keeps tracts with at least ten",
                "the source study restricts its take-up analysis to non-SFHA "
                "policies (p. 3); whether its cost burden is, is not stated",
            ],
        },
        "inference": {
            "bootstrap_unit": BOOTSTRAP_UNIT,
            "bootstrap_draws_requested": int(b["bootstrap_draws_requested"]),
            "bootstrap_draws_valid": int(b["bootstrap_draws_valid"]),
            "seed": RANDOM_SEED,
            "interval": "95% percentile bootstrap",
            "p_values": ("not reported: an ordinary bootstrap is centred on the "
                         "observed estimate, not on the null, so the share of draws "
                         "beyond the reference is not a valid p-value"),
        },
        "result": {
            "estimate": float(b["estimate"]),
            "ci_low": float(b["ci_low"]),
            "ci_high": float(b["ci_high"]),
            "difference_percentage_points": float(b["difference_percentage_points"]),
            "direction": str(b["direction"]),
            "reference_inside_ci": bool(b["benchmark_inside_ci"]),
            "conclusion_category": conclusion["category"],
            "thesis_ready_conclusion": conclusion["conclusion"],
        },
        "robustness": {
            "recomputed_here": False,
            "read_from": ROBUSTNESS_DIR.replace(os.sep, "/"),
            "excluded": {"ROB1": ROB1_EXCLUSION_REASON},
        },
        "validation": {
            "n_checks": len(validation),
            "n_passed": int(sum(1 for v in validation if v["outcome"] == "pass")),
            "n_rows_dropped": 0,
            "policy": "no row is ever silently dropped; any failing check aborts the run",
            "checks": validation,
        },
    }
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="09d_benchmark_appendix.py",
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


# =============================================================
# 11  MAIN  (orchestration only)
# =============================================================

def _resolve_run_dirs(output_dir: str | None) -> tuple[str, str, AppendixOutputs, str]:
    """Every root and destination main() works with, resolved in ONE place.

    This stage refuses to run outside the primary pass (main()'s first statement),
    as 09 and 09b do (X-025, PASS-1), so the root mixing filed as X-025 cannot
    arise here."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)
    # output_dir=None is the published tree. Everything below reads the three
    # destinations off this object, so there is one decision about where a run
    # writes rather than three places that must be kept in step.
    out = AppendixOutputs(base_dir, output_dir)
    appendix_dir = out.dir
    return base_dir, proc_dir, out, appendix_dir


def _load_and_validate(
    proc_dir: str, base_dir: str, warnings: list[str], validation: list[dict[str, object]],
) -> tuple[dict[int, pd.DataFrame], dict[str, str], list[str], dict[str, object],
           dict[str, object]]:
    """Every upstream input this appendix reads, validated and hashed; nothing is
    recomputed here."""
    # ---- load and validate ---------------------------------------------
    df_by_year: dict[int, pd.DataFrame] = {}
    input_hashes: dict[str, str] = {}
    input_paths_abs: list[str] = []
    for year in YEARS:
        df_by_year[year] = load_tract_year(proc_dir, year, validation)
        assert_identical_samples(df_by_year[year], year, validation)
        tract_path = os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=year))
        input_paths_abs.append(tract_path)
        input_hashes[core_io.project_relative(tract_path, base_dir)] = \
            core_io.sha256_file(tract_path)

    primary    = load_primary(base_dir)
    robustness = load_robustness(base_dir, warnings)
    reconcile_with_primary(primary, df_by_year[PRIMARY_YEAR], PRIMARY_YEAR, validation)

    input_hashes.update(primary["hashes"])        # type: ignore[arg-type]
    input_hashes.update(robustness["hashes"])     # type: ignore[arg-type]
    return df_by_year, input_hashes, input_paths_abs, primary, robustness


def _build_tables(
    df_by_year: dict[int, pd.DataFrame], robustness: dict[str, object], warnings: list[str],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, object],
           pd.DataFrame]:
    """The five appendix tables and the conclusion, in their fixed order."""
    # ---- compute --------------------------------------------------------
    df_def     = build_definition_comparison(df_by_year)
    df_bench   = build_benchmark_comparison(df_by_year[PRIMARY_YEAR], PRIMARY_YEAR)
    df_dist    = build_distribution(df_by_year[PRIMARY_YEAR], PRIMARY_YEAR)
    df_rob     = build_robustness_summary(robustness, warnings)
    conclusion = derive_conclusion(df_bench, df_rob)
    df_summary = build_appendix_summary(df_bench, conclusion)
    return df_def, df_bench, df_dist, df_rob, conclusion, df_summary


def _screen_generated_text(
    df_def: pd.DataFrame, df_bench: pd.DataFrame, df_dist: pd.DataFrame,
    df_rob: pd.DataFrame, df_summary: pd.DataFrame,
) -> None:
    """Screen the generated text of the five tables against the prohibited-wording list.

    Column selection goes through core_io.is_text_column, which reads object AND
    string dtype columns: under pandas 3 the prose these builders produce is dtype
    "str", and a sweep that read object columns alone would see none of it. The
    per-value guards at the construction sites -- a02's interpretation, a04's
    interpretation and the appendix conclusion -- fire independently of this
    sweep."""
    # A last sweep over every generated text field, so a prohibited phrase cannot
    # reach a CSV through a column this file forgot to screen individually.
    for frame, name in ((df_def, "a01"), (df_bench, "a02"), (df_dist, "a03"),
                        (df_rob, "a04"), (df_summary, "a05")):
        for col in frame.columns:
            if not core_io.is_text_column(frame[col]):
                continue
            for value in frame[col].dropna().astype(str):
                core.assert_no_prohibited_wording(value, f"{name}.{col}")


def _write_tables(
    df_def: pd.DataFrame, df_bench: pd.DataFrame, df_dist: pd.DataFrame,
    df_rob: pd.DataFrame, df_summary: pd.DataFrame, appendix_dir: str,
    written: list[str], base_dir: str,
) -> None:
    """The five tables, each written through the one writer that records its path."""
    # ---- write ----------------------------------------------------------
    core_io.write_table(df_def,     appendix_dir, OUT_A01, written, base_dir)
    core_io.write_table(df_bench,   appendix_dir, OUT_A02, written, base_dir)
    core_io.write_table(df_dist,    appendix_dir, OUT_A03, written, base_dir)
    core_io.write_table(df_rob,     appendix_dir, OUT_A04, written, base_dir)
    core_io.write_table(df_summary, appendix_dir, OUT_A05, written, base_dir)


def _print_warnings(warnings: list[str]) -> None:
    """The warning block that closes a run that produced any."""
    if warnings:
        print(f"\n{'-' * 70}\nWarnings ({len(warnings)})\n{'-' * 70}")
        for w in warnings:
            print(f"  ! {w}")


def main(report_mode: str = "summary", output_dir: str | None = None) -> None:
    """Entry point: the Choi et al. appendix (primary run only).

    Checks 09's and 09b's producers, resolves the income basis from 09's
    manifest, builds the five a0x_choi_* tables under output/tables/sq1/appendix/
    (or *output_dir*, which moves every output and the log there), proves that no
    upstream file was written, prints the report in *report_mode* and writes the
    manifest. Returns nothing."""
    # This stage is defined for the primary pass only. Its paths would
    # resolve under a pass, which is exactly why the
    # refusal is explicit — a resolvable path is not a specified design.
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    core_io.require_primary_run("09d_benchmark_appendix")
    started = time.time()
    base_dir, proc_dir, out, appendix_dir = _resolve_run_dirs(output_dir)

    written: list[str] = []
    warnings: list[str] = []
    validation: list[dict[str, object]] = []

    git = core_io.require_clean_working_tree(base_dir, ALLOW_DIRTY,
                                          "09d_benchmark_appendix.py")

    # Every declared input must exist, and the two stages whose outputs this
    # appendix reads must still describe the inputs they read: 09's manifest for
    # the tract files and the primary tables; 09b's for the robustness tables,
    # read through robustness_manifest_entries so the primary tables 09b compared
    # against are checked too. 09b's manifest is consulted only when a robustness
    # table is present: without 09b the appendix runs without section D
    # (load_robustness), and a table without its manifest is refused. Silent when
    # current; a refusal names the producer, the file and both digests.
    core_io.validate_inputs(stage_inputs(proc_dir, base_dir), base_dir)
    producer_stale: list[dict[str, object]] = []
    for manifest_path, produced_by in producer_manifests(base_dir):
        from_robustness = produced_by == ROBUSTNESS_STAGE_SCRIPT
        if from_robustness and not any(
                os.path.exists(os.path.join(base_dir, ROBUSTNESS_DIR, name))
                for name in OPTIONAL_ROBUSTNESS):
            continue
        producer_stale += core_io.assert_producer_inputs_current(
            manifest_path, produced_by, base_dir, FORCE, "09d_benchmark_appendix.py",
            entries=robustness_manifest_entries if from_robustness else None)

    # Which denominator the primary run used, read back from its manifest. Also
    # the guard: this appendix describes its numbers in prose as ANALYSIS_INCOME_BASIS
    # and refuses to run against a primary tree built on anything else.
    set_basis_from_primary_manifest(base_dir)

    # The reference value is a stored constant, never a literal retyped here. If
    # it ever changes without a documented source, this stops the run.
    if CHOI_REFERENCE != 0.0100:
        raise ValueError(
            f"CHOI_REFERENCE is {CHOI_REFERENCE!r}, expected 0.0100. The appendix "
            "reference value may only change with a documented new source.")

    df_by_year, input_hashes, input_paths_abs, primary, robustness = _load_and_validate(
        proc_dir, base_dir, warnings, validation)
    df_def, df_bench, df_dist, df_rob, conclusion, df_summary = _build_tables(
        df_by_year, robustness, warnings)
    _screen_generated_text(df_def, df_bench, df_dist, df_rob, df_summary)
    _write_tables(df_def, df_bench, df_dist, df_rob, df_summary, appendix_dir, written,
                  base_dir)

    manifest = write_manifest(base_dir, input_hashes, written, warnings, validation,
                              time.time() - started, df_bench, conclusion, git,
                              input_paths_abs, out.manifest, producer_stale=producer_stale)
    written.append(core_io.project_relative(out.manifest, base_dir))

    # ---- prove the appendix touched nothing upstream ---------------------
    assert_appendix_only(written, out)
    assert_upstream_unchanged(input_hashes, base_dir)

    # ---- report ----------------------------------------------------------
    report(df_def, df_bench, df_dist, df_rob, conclusion, written, manifest,
           validation, report_mode, out.log_rel)

    _print_warnings(warnings)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=ANALYSIS_NAME)
    parser.add_argument("--report-mode", choices=REPORT_MODES, default="summary",
                        help="summary (default): the appendix answer only. "
                             "full: adds the validation report. "
                             "debug: adds upstream input hashes.")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="run even though the git working tree is dirty. The "
                             "manifest records the flag and the dirty state.")
    parser.add_argument("--force", action="store_true",
                        help="run although 09's or 09b's manifest records an input "
                             "that has since changed. The manifest records what was "
                             "overridden.")
    parser.add_argument("--output-dir", default=None,
                        help=f"write the five appendix CSVs, the manifest and the "
                             f"run log into this directory instead of "
                             f"{APPENDIX_DIR.replace(os.sep, '/')} and "
                             f"{LOG_PATH.replace(os.sep, '/')}. Omit it for the "
                             f"published run; the test suite passes a temporary "
                             f"directory so that executing this script cannot "
                             f"republish the thesis's appendix.")
    args = parser.parse_args()

    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # The log follows the output directory, so --output-dir leaves the published
    # tree completely untouched — a run that redirected the tables but kept
    # writing output/logs/sq1_choi_appendix.log would still be republishing.
    _tee = _Tee(sys.stdout, AppendixOutputs(_base, args.output_dir).log)
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        globals()["ALLOW_DIRTY"] = bool(args.allow_dirty)
        globals()["FORCE"] = bool(args.force)
        main(args.report_mode, args.output_dir)
    finally:
        sys.stdout = _orig
        _tee.close()
