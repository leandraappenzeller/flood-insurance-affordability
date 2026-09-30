"""
09c_FIAR_RESPONSE_LINK.PY — the FIAR x coverage-response dose-response link
============================================================================
WHY THIS IS ITS OWN FILE
------------------------
This analysis does not answer SQ1's distribution-and-benchmark question, so it
is not part of 09_SQ1_national.py; it is NOT a robustness check either, so it
is not part of 09b_SQ1_robustness.py.

It remains an SQ1-owned analysis: it establishes the FIRST-ORDER behavioural
premise that 10_SQ2_threshold.py's kink test presupposes — does each coverage
response rise MONOTONICALLY with affordability burden at all, before SQ2 asks
whether it JUMPS at a threshold tau*?

SCOPE: NATIONAL ONLY. Every estimate this file produces is computed on the full
national retained sample; no state subsample is built, reported or written here.
State-level cuts live in 14_casestudies.py (appendix case studies).

The estimator, its outputs and their schemas are UNCHANGED from the version that
lived in 09_SQ1_national.py, so 13_figures.py and 14_casestudies.py
(which reuses run_dose_response for its own state-level analysis) keep working
untouched.

C20 - TREATMENT A (merged tract units, 2026-09-30)
--------------------------------------------------
The link panel is one row per UNIT, not per tract code: 07b_tract_units.py
merges every retired 2010 tract code carrying policies with its 2020 successors
(connected components of the Census relationship file), because FEMA's
re-geocoding between the snapshots otherwise reads as exit at the old code and
gain at the new ones. The panel, the change outcomes CER/CDI/DII/CTU and the
unit FIAR come from data/processed/unit_panel_{pair}.parquet; an unmerged unit
is the tract it always was, and its FIAR level is checked against fiar_tract.
Level outcomes (09's FIAR distribution and benchmark) are untouched.

INPUT
-----
  data/processed/unit_panel_{Y0}_{Y1}.parquet, tract_units_{Y0}_{Y1}.parquet
                                            (07b_tract_units.py; the panel)
  data/processed/fiar_tract_B19013_{YEAR}.parquet   (09_SQ1_national.py)
  data/processed/nfip_sfh_analysis.parquet   (03_nfip_filters_applied.py)
  data/raw/tab20_tract20_tract10_natl.txt    Census 2020<->2010 tract relationship
  data/raw/acs22_cousub22_tract22_st09.txt   Census 2022 Connecticut relationship
                                              (both read by core_geo for the
                                              Connecticut tract-key rename in
                                              build_link_panel)

INCOME BASIS
------------
B19013 ONLY, declared as ANALYSIS_INCOME_BASIS and ASSERTED against the
income_basis column of the tract file before anything is read. It is deliberately
not a CLI argument: the two outputs below have fixed names with no basis in them,
so a second basis would overwrite the first rather than sit beside it.

OUTPUT
------
  output/tables/sq1/primary/response/fiar_response_gradient.csv     per-outcome
                                                FIAR-decile curves
  output/tables/sq1/primary/response/fiar_response_association.csv  rank / slope /
                                                semi-elasticity
  output/tables/sq1/primary/response/fiar_response_slope_diagnostics.csv   W6: one row
                                                per reported slope — weighted R2,
                                                influence, bivariate RESET,
                                                block Moran's I
  output/tables/sq1/primary/response/fiar_response_slope_residuals.parquet W6:
                                                per-observation fitted / residual
                                                / weight / leverage / Cook's D
                                                (input of the W6 diagnostics
                                                figures, which 13_figures.py
                                                DEFERS: nothing reads it, and the
                                                file is gitignored)
  output/tables/sq1/primary/response/sq1_response_link_manifest.json   the run's provenance record
  output/logs/sq1_response_link.log                   the run transcript

RUN ORDER
---------
  python src/07_acs_nfip_match.py
  python src/09_SQ1_national.py --income-basis B19013
                               (writes fiar_tract_B19013_{YEAR}.parquet)
  python src/09c_FIAR_response_link.py [--allow-dirty] [--force]

THIS FILE MAY NEVER
-------------------
  * rebuild a sample, or call 07's matcher, or aggregate a year of raw NFIP
    records into a new tract universe. It imports 07 for three DEFINITION
    helpers — in_force_predicate, in_force_snapshot_date and
    counting_unit_label — so that its outcome aggregate asks the one in-force
    definition rather than restating it, and its manifest can record what one
    counted record is without restating that either;
  * run on a basis other than ANALYSIS_INCOME_BASIS (asserted);
  * produce artefacts that correspond to no commit without --allow-dirty.
"""

# =============================================================
# IMPORTS
# =============================================================
import math
import os
import sys
import time
from collections.abc import Callable

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config import (
    YEARS,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
    MIN_POLICIES_PER_TRACT,
    IN_FORCE_MODE,
    IN_FORCE_SNAPSHOT_MONTH_DAY,
    EXCLUDE_CANCELLED_AT_SNAPSHOT,
)

import numpy as np
import pandas as pd
import duckdb
from scipy import stats          # W6 slope diagnostics: the RESET F distribution

import argparse

# --- the shared SQ1 library is a NORMAL import: it carries no pipeline number,
#     because a library has no position in the stage ordering. ---
import core_geo
import core_io
# YEARS comes from the RUN CONTEXT, not from config, so a pass runs on its own
# pair. With FIA_PAIR unset this is exactly `config.YEARS` — same values, same
# list type — so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
import core_stats
import sq1_core as _core

# --- 07_acs_nfip_match, by file path, for THREE DEFINITION HELPERS AND NOTHING
#     ELSE: in_force_predicate(), in_force_snapshot_date() and
#     counting_unit_label(). The predicate is the project's single SQL definition
#     of "in force in year Y"; this file's outcome aggregate asks for it instead
#     of spelling the condition out, because a second copy of the condition is
#     how this file came to select policy TERMS under the annual window while
#     reading tract files built on the snapshot. The manifest has to say what one
#     counted record IS, and n_policies keeps its name across the counting-unit
#     correction, so a manifest without that block cannot tell a reader whether
#     its counts are policies in force or policy terms. Reading all three from 07
#     is the only way to record them that cannot drift. 07 guards its
#     module-level code, so this executes no analysis, prints nothing and writes
#     nothing — and this file still builds no sample of its own (see THIS FILE
#     MAY NEVER, above). ---
_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_acsnfip_match")

# 07b, the C20 unit stage: its unit panel is this stage's panel (treatment A),
# read through its one reader, read_unit_files.
_UNITS = core_io.load_sibling("07b_tract_units.py", "_tract_units_for_09c")


def _in_force_sql(year: int, alias: str = "") -> str:
    """07's in-force predicate for *year*, checked against config before use.

    The condition itself is defined once, in 07_acs_nfip_match.in_force_predicate,
    and is never written out here. This wrapper only ASSERTS that what came back
    is the condition config.IN_FORCE_MODE declares: under "snapshot" it must name
    the resolved snapshot date and must not carry the annual window's year-open
    bound, and under "window" the reverse.

    The check exists because the failure it catches is SILENT. This file reads
    tract files that 07 built under the snapshot definition; a predicate that
    drifted back to the window would select policy TERMS on one side of the join
    and policies in force on the other, and nothing in the numbers would look
    wrong.
    """
    predicate = _MATCH.in_force_predicate(year, alias=alias)
    window_bound = f">= '{year}-01-01'"
    if IN_FORCE_MODE == "snapshot":
        required, forbidden = f"DATE '{_MATCH.in_force_snapshot_date(year)}'", window_bound
    else:
        required, forbidden = window_bound, "DATE '"
    if required not in predicate or forbidden in predicate:
        raise RuntimeError(
            f"in-force predicate disagrees with config.IN_FORCE_MODE = "
            f"{IN_FORCE_MODE!r}: expected it to contain {required!r} and not "
            f"{forbidden!r}.\n    predicate: {predicate}\n"
            f"  07_acs_nfip_match.in_force_predicate and config have diverged; this "
            f"run would mix two counting units.")
    return predicate

# The canonical weighted-quantile implementation, shared with 09 and 09b. Equal
# tract weighting is the same function called with unit weights; the dose-response
# gradient uses policy weights.
policy_weighted_quantiles = core_stats.weighted_quantiles

# Bootstrap seed. Same value as the primary SQ1 analysis so the county-cluster
# intervals here and there are drawn from the same stream design.
RANDOM_SEED: int = 42

# THE DOCUMENTED SINGLE EXTENSION POINT for the income basis. This file reads the
# tract files of ONE basis and describes its FIAR as that basis's denominator
# throughout. Switching it to another basis requires changing this constant and
# nothing else: the input filename template below is derived from it, and the
# assertion in load_fiar_panel() checks the file actually carries it.
#
# It is deliberately NOT a CLI argument. Every consumer of this file's outputs
# (13_figures.py, 14_casestudies.py) reads them by fixed path with no
# basis in the name, so a second basis would silently overwrite the first.
ANALYSIS_INCOME_BASIS: str = "B19013"

# The shared tract file this analysis reads (owned and written by 09).
FIAR_TRACT_FILENAME_TMPL = _core.fiar_tract_filename_tmpl(ANALYSIS_INCOME_BASIS)

def _assert_income_basis(path: str) -> None:
    """Fail loudly unless *path* carries ANALYSIS_INCOME_BASIS.

    Reads only the income_basis column, so the check costs nothing on a
    multi-hundred-megabyte file.
    """
    basis = pd.read_parquet(path, columns=["income_basis"])
    found = set(basis["income_basis"].dropna().unique())
    expected = {v for v in found if str(v).startswith(ANALYSIS_INCOME_BASIS + " (")}
    if not found or found != expected:
        raise ValueError(
            f"INCOME-BASIS MISMATCH in {os.path.basename(path)}: the file carries "
            f"{sorted(found)}, but this analysis is written for "
            f"{ANALYSIS_INCOME_BASIS!r} and describes its FIAR as that denominator "
            "throughout. Refusing to run.")


# =============================================================
# DOSE-RESPONSE CONFIG  (Part 2 — the FIAR x coverage-response link)
# =============================================================
# The behavioural premise for SQ2: does each coverage-erosion response
# (CER/CDI/DII) rise MONOTONICALLY with affordability burden (FIAR) at all,
# before 10_SQ2_threshold.py asks whether that rise is a DISCONTINUITY at a
# threshold tau*?
BASELINE_YEAR: int = min(YEARS)                            # burden + weight year (= response denominator year)
OUTCOME_YEARS: tuple[int, int] = (min(YEARS), max(YEARS))  # (earlier, later) for the responses

# Which FIAR definition(s) to run the whole link on. "CBO" (FIAR_median) is the
# project headline; "mean" (FIAR_mean) is the mean-premium sensitivity. Every
# output row is tagged by fiar_definition.
FIAR_DEFINITIONS: list[str] = ["CBO"]            # add "mean" to also run the mean-premium ratio
FIAR_DEFINITION_COL: dict[str, str] = {
    "CBO":  "FIAR_median",
    "mean": "FIAR_mean",
}

# Which coverage-response outcomes to run the dose-response link on. The DEFAULT
# {CER, CDI, DII} mirrors 10_SQ2_threshold.py's threshold outcomes exactly, so
# this is the SQ1 bivariate premise for 10's SQ2 kink test, outcome-for-outcome.
# Add "CTU" (contents take-up) to run it too: available, but OFF by default (10
# does not test it and it is the noisiest, most combined-deductible-confounded margin).
OUTCOMES: list[str] = ["CER", "CDI", "DII"]

# Per-outcome metadata: (human label, what a POSITIVE value means, which sample
# the outcome is defined on). CER is the only EXTENSIVE-count outcome that retains
# full exits (n_Y1=0 -> 1.0) and gets the re-geocoding safeguard; the others are
# intensive/contents margins defined only on survivors (n_Y1>0). ASCII only
# (Windows cp1252 consoles choke on em-dashes; same convention as 08).
OUTCOME_META: dict[str, dict[str, str]] = {
    "CER": dict(label="Coverage Erosion Rate",
                adverse="policies eroded (extensive count margin)",
                sample="baseline - exits retained (CER=1.0)"),
    "CDI": dict(label="Coverage Decline Index",
                adverse="mean $ coverage per policy fell (intensive margin)",
                sample="survivors - >=1 in-force policy in both years"),
    "DII": dict(label="Deductible Increase Index",
                adverse="mean building deductible rose (intensive margin)",
                sample="survivors - >=1 in-force policy in both years"),
    "CTU": dict(label="Contents Take-Up fall",
                adverse="share buying contents cover fell (extensive contents margin)",
                sample="survivors - >=1 in-force policy in both years"),
}
CER_OUTCOME: str = "CER"   # the one outcome that keeps full-exit tracts + the re-geocoding safeguard

# Dose-response reporting scope. SQ1 is NATIONAL ONLY (see module docstring): any
# state-level dose-response comparison is SQ3's question and is implemented in
# 14_casestudies.py, never here. This list is fixed at the national scope
# and no state code may be added to it.
RESPONSE_SCOPES: list[str] = ["NATIONAL"]

N_BINS: int = 10                                 # FIAR quantile bins for the gradient (deciles)
N_BOOT: int = 2_000                              # county-cluster bootstrap replicates
N_PERM: int = 999                                # Spearman permutation replicates
MIN_POLICIES: int = MIN_POLICIES_PER_TRACT       # = 10; already imposed upstream — diagnostic check only

# Re-geocoding safeguard (verbatim from 10_SQ2_threshold.py, Section 3.5): a near-1
# |CER| swing offset within its own county is a 2010-vs-2020 boundary artifact, not
# a genuine exit. Removed in the "regeocode_safeguarded" association sample (CER only).
REGEOCODE_CER_THRESHOLD: float = 0.80
REGEOCODE_OFFSET_RATIO: float = 0.50

# Deductible-code -> USD schedule for the building-deductible mean that drives DII.
# Verbatim from 10_SQ2_threshold.py::DEDUCTIBLE_USD (itself a copy of
# 02_nfip_quality_check.py's map). Code 'H' ($200, Group Flood) is excluded upstream
# by 03_ Filter 8 and never matched; NULL codes are ignored by AVG.
DEDUCTIBLE_USD: dict[str, float] = {
    "0": 500.0, "1": 1_000.0, "2": 2_000.0, "3": 3_000.0, "4": 4_000.0,
    "5": 5_000.0, "9": 750.0, "A": 10_000.0, "B": 15_000.0, "C": 20_000.0,
    "D": 25_000.0, "E": 50_000.0, "F": 1_250.0, "G": 1_500.0, "H": 200.0,
}

# Dose-response filenames
NFIP_ANALYSIS_FILENAME = "nfip_sfh_analysis.parquet"          # from 03_nfip_filters_applied.py

# The two Census geography files core_geo builds the Connecticut tract-key
# mapping from. Both outcome aggregates in build_link_panel are renamed
# through it; stage_inputs declares both files.
CROSSWALK_FILENAME = "tab20_tract20_tract10_natl.txt"
CT_RELATIONSHIP_FILENAME = core_geo.CT_RELATIONSHIP_FILENAME

# These are RESULTS and live where results live; 13_figures reads the gradient
# table from here.
RESPONSE_RESULTS_SUBDIR = os.path.join("output", "tables", "sq1", "primary", "response")
GRADIENT_FILENAME = "fiar_response_gradient.csv"
ASSOCIATION_FILENAME = "fiar_response_association.csv"
# W6 diagnostics: slope diagnostics, one row per reported slope, and the
# per-observation residual export meant for the W6 diagnostics figures, which
# 13_figures.py DEFERS, so nothing reads the export. They sit BESIDE the two
# CSVs above under RESPONSE_RESULTS_SUBDIR: this stage's outputs are not split
# across two directories.
SLOPE_DIAGNOSTICS_FILENAME = "fiar_response_slope_diagnostics.csv"
SLOPE_RESIDUALS_FILENAME = "fiar_response_slope_residuals.parquet"

# =============================================================
# PROVENANCE
# =============================================================
ANALYSIS_NAME: str = ("SQ1 dose-response link — FIAR x coverage-response "
                      "gradient and association")

# Fixed paths, one per artefact. The log is opened in write mode, so a re-run
# replaces it instead of leaving a second file behind.
LOG_PATH: str = os.path.join("output", "logs", "sq1_response_link.log")
OUT_MANIFEST: str = os.path.join(RESPONSE_RESULTS_SUBDIR, "sq1_response_link_manifest.json")

# Set from the CLI in __main__.
ALLOW_DIRTY: bool = False
FORCE_STALE: bool = False


def _baseline_fiar_path(proc_dir: str) -> str:
    """fiar_tract_{BASELINE_YEAR}: under *proc_dir* on the primary pass; in a pass
    (PASS-1, ruling 2) the PRIMARY tree's copy, read through core_io.primary_input
    - 09 is primary-only (X-025), so a pass has no fiar_tract of its own."""
    name = FIAR_TRACT_FILENAME_TMPL.format(year=BASELINE_YEAR)
    if core_io.run_context().is_primary:
        return os.path.join(proc_dir, name)
    return core_io.primary_input(PROCESSED_DATA_DIR + name)


def stage_inputs(base_dir: str, run_root: "str | None" = None) -> list[core_io.StageInput]:
    """Every file this stage declares it reads, with the script that produces it
    and the files it is derived FROM.

    The staleness guard needs the second relationship. fiar_tract_{year} is
    derived from the matched tract files, which are derived from the raw NFIP
    analysis parquet; if 03 or 07 has re-run since 09 last did, the tract file on
    disk describes a sample that no longer exists and every number below would be
    computed on it without a single error.

    The two Census geography files are declared for the same reason
    10_SQ2_threshold.py declares them: without the rename every Connecticut
    join in build_link_panel misses, and the staleness guard must see a file
    this stage's outcomes depend on.

    PASS-1: the NFIP file and the unit files are the run's own (*run_root*,
    *base_dir* when omitted). A pass declares only the baseline-year fiar_tract,
    the primary tree's, with no depends_on: its producers are primary-tree files
    the pass neither rebuilds nor dates against its own NFIP extract.
    """
    proc = os.path.join(run_root or base_dir, PROCESSED_DATA_DIR)
    nfip = os.path.join(proc, NFIP_ANALYSIS_FILENAME)
    matched = [os.path.join(proc, _core.MATCHED_TRACT_FILENAME_TMPL.format(
        basis=ANALYSIS_INCOME_BASIS, year=y)) for y in YEARS]

    inputs = [core_io.StageInput(
        path=nfip,
        produced_by="03_nfip_filters_applied.py",
        depends_on=())]
    if core_io.run_context().is_primary:
        for year in YEARS:
            inputs.append(core_io.StageInput(
                path=os.path.join(proc, FIAR_TRACT_FILENAME_TMPL.format(year=year)),
                produced_by="09_SQ1_national.py --income-basis " + ANALYSIS_INCOME_BASIS,
                depends_on=tuple(matched) + (nfip,)))
    else:
        inputs.append(core_io.StageInput(
            path=_baseline_fiar_path(proc),
            produced_by="09_SQ1_national.py (primary tree; read-only in a pass)"))
    # The two Census files core_geo builds the Connecticut mapping from. Declared
    # NON-OPTIONAL, as 10_SQ2_threshold.py declares them: without the rename every
    # Connecticut join in build_link_panel misses, and the staleness guard must
    # see a file this stage's outcomes depend on.
    # C20: the unit files 07b writes, derived from the NFIP extract.
    pair = _UNITS.pair_label(YEARS)
    for tmpl in (_UNITS.TRACT_UNITS_TMPL, _UNITS.UNIT_PANEL_TMPL):
        inputs.append(core_io.StageInput(
            path=os.path.join(proc, tmpl.format(pair=pair)),
            produced_by="07b_tract_units.py", depends_on=(nfip,)))
    raw = os.path.join(base_dir, RAW_DATA_DIR)
    inputs.append(core_io.StageInput(
        path=os.path.join(raw, CROSSWALK_FILENAME),
        produced_by=("a manual Census download - tab20_tract20_tract10_natl.txt, "
                     "the 2020<->2010 tract relationship file")))
    inputs.append(core_io.StageInput(
        path=os.path.join(raw, CT_RELATIONSHIP_FILENAME),
        produced_by=("a manual Census download - acs22_cousub22_tract22_st09.txt, "
                     "the 2022 Connecticut relationship file")))
    return inputs


def _geo_paths(crosswalk_path: "str | None" = None,
               ct_relationship_path: "str | None" = None) -> tuple[str, str]:
    """The two Census geography files, defaulting to RAW_DATA_DIR under the
    repository root - the files stage_inputs declares. Overridable so a unit
    test can hand in a synthetic pair."""
    raw = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       RAW_DATA_DIR)
    return (crosswalk_path or os.path.join(raw, CROSSWALK_FILENAME),
            ct_relationship_path or os.path.join(raw, CT_RELATIONSHIP_FILENAME))

# Type alias for the dose-response attrition log: (filter_id, description, n_removed, n_remaining)
AttritionLog = list[tuple[str, str, int, int]]

# =============================================================
# =============================================================
# PART 2 — THE FIAR x COVERAGE-RESPONSE LINK (dose-response, all margins)
# =============================================================
# =============================================================
# The behavioural link between the STATIC affordability burden (FIAR, computed
# by 09_SQ1_national.py) and the DYNAMIC coverage-erosion responses (CER/CDI/DII,
# whose national indicators are 10_SQ2_indicators.py's). Where
# 10_SQ2_threshold.py asks whether the responses jump DISCONTINUOUSLY above a
# burden threshold tau* (SQ2/H3), this part answers the prior, first-order SQ1
# question: does each coverage response
# rise MONOTONICALLY with affordability burden at all, and how steep is that
# gradient? Deliberately DESCRIPTIVE-BUT-RIGOROUS and BIVARIATE: for each outcome
# the FIAR-response gradient, a rank correlation, and a burden semi-elasticity,
# each with county-cluster-robust inference. Confounder-adjusted slopes and the
# kink test are 10_SQ2_threshold.py's job. Migrated from 09_fiar_response.py.
#
# ENDOGENEITY CAVEAT: FIAR = premium / income, and income also affects the
# coverage-adjustment decision DIRECTLY. The gradients/slopes here are therefore
# ASSOCIATIONAL, not causal — they document that burden and erosion co-move. A
# log-log elasticity is undefined (responses can be <= 0), so a SEMI-elasticity
# (response change per DOUBLING of FIAR) is reported instead.

def print_attrition_report(attrition_log: AttritionLog, n_start: "int | None" = None,
                           n_final: "int | None" = None) -> None:
    """Print the dose-response attrition report table. When omitted, n_start/n_final
    default to the log's first pre-filter and last remaining count."""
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
    print(f"  {'Filter':<8} {'Description':<54} {'Removed':>10} {'Remaining':>12}")
    print(f"  {'-' * 88}")
    for fid, desc, removed, remaining in attrition_log:
        print(f"  {fid:<8} {desc:<54} {removed:>10,} {remaining:>12,}")
    print(f"  {'-' * 88}")
    print(f"  {'Total':<8} {'':<54} {n_start - n_final:>10,} {n_final:>12,}")
    print(f"{'=' * w}")


def weighted_mean(values: np.ndarray, weights: np.ndarray) -> float:
    """Weighted mean over finite (value, weight) pairs with positive weight."""
    valid = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    if not valid.any():
        return float("nan")
    v, w = values[valid], weights[valid]
    return float(np.sum(v * w) / np.sum(w))


def weighted_ols_slope(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> float:
    """
    Slope of the weighted least-squares line y = a + b*x (bivariate), via the
    weighted covariance identity b = cov_w(x, y) / var_w(x). Returns NaN if x has
    no weighted variance. Deliberately bivariate: controls are 10_SQ2_threshold.py's
    job (see the ENDOGENEITY CAVEAT above).
    """
    valid = np.isfinite(x) & np.isfinite(y) & np.isfinite(w) & (w > 0)
    if valid.sum() < 2:
        return float("nan")
    x, y, w = x[valid], y[valid], w[valid]
    wsum = np.sum(w)
    xbar = np.sum(w * x) / wsum
    ybar = np.sum(w * y) / wsum
    var_x = np.sum(w * (x - xbar) ** 2)
    if var_x <= 0:
        return float("nan")
    cov_xy = np.sum(w * (x - xbar) * (y - ybar))
    return float(cov_xy / var_x)


# Spearman rank correlation. THE canonical implementation now lives in
# sq1_core, so that this file and 09e_income_basis_comparison.py cannot drift
# into two rank correlations differing in their tie handling. Aliased rather
# than wrapped, exactly as policy_weighted_quantiles is above.
spearman_rho = _core.spearman_rho


# =============================================================
# W6 — SLOPE DIAGNOSTICS, proportionate to a BIVARIATE weighted design
# =============================================================
# The battery here is deliberately smaller than 12b's. That is not laziness about
# SQ1: the diagnostics that apply are the ones the design admits. Each slope below
# is ONE weighted bivariate fit y = a + b*x with weights w = baseline policies, so
#   * VIF is undefined — there is one regressor, and nothing to inflate;
#   * the "overall F" is the square of the slope's own t, carrying no information
#     beyond the interval 09c already reports by county-cluster bootstrap;
#   * leverage and Cook's distance have CLOSED FORMS (below) rather than needing a
#     hat matrix, because the design is two columns wide.
# What DOES apply, and is therefore computed: weighted R-squared, the influence
# summary, a bivariate RESET, and block Moran's I of the weighted residuals.
#
# RESET applies here for the same reason it applies to family A and not to the
# threshold family: this model asserts LINEARITY in x, so evidence of curvature is
# evidence against the specification. (The threshold models assert a break, so a
# pooled-linear RESET rejecting there would be evidence FOR them — see the note at
# the family-C hook in 10_SQ2_threshold.py.)
#
# Diagnostics are REPORTED. Any reaction is the author's later documented decision.

def weighted_bivariate_fit(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> dict:
    """The weighted bivariate fit behind weighted_ols_slope, with its residuals.

    weighted_ols_slope returns only b = cov_w(x,y)/var_w(x); every diagnostic needs
    the fitted line as well, so the intercept is recovered here from the same two
    weighted means. Nothing is re-estimated: b is that function's own expression, so
    a slope printed by 09c and a residual exported here cannot describe two
    different lines.

    Returns the valid-observation mask, x/y/w restricted to it, a, b, fitted and
    resid; or None if the fit is undefined (fewer than three valid points, or no
    weighted variance in x — three because the influence formulas below divide by
    n - 2).
    """
    valid = np.isfinite(x) & np.isfinite(y) & np.isfinite(w) & (w > 0)
    if valid.sum() < 3:
        return {}
    xv, yv, wv = x[valid], y[valid], w[valid]
    wsum = float(np.sum(wv))
    xbar = float(np.sum(wv * xv) / wsum)
    ybar = float(np.sum(wv * yv) / wsum)
    var_x = float(np.sum(wv * (xv - xbar) ** 2))
    if var_x <= 0:
        return {}
    b = float(np.sum(wv * (xv - xbar) * (yv - ybar)) / var_x)
    a = ybar - b * xbar
    fitted = a + b * xv
    return {"valid": valid, "x": xv, "y": yv, "w": wv, "a": a, "b": b,
            "xbar": xbar, "ybar": ybar, "var_x": var_x, "wsum": wsum,
            "fitted": fitted, "resid": yv - fitted}


def weighted_bivariate_influence(fit: dict) -> dict:
    """Closed-form weighted leverage and Cook's distance for a bivariate WLS fit.

    For the two-column design Z = [1, x] with weight matrix W, the hat matrix is
    H = W^(1/2) Z (Z'WZ)^-1 Z' W^(1/2), and because Z'WZ is 2x2 its diagonal has a
    closed form — no matrix is ever built:

        h_i = w_i * [ 1/sum(w) + (x_i - xbar_w)^2 / var_w(x) ]

    with xbar_w the weighted mean and var_w(x) = sum_i w_i (x_i - xbar_w)^2. The
    identity sum_i h_i = k = 2 holds exactly and is asserted in the unit tests: the
    first term sums to 1 and the second to var_x/var_x = 1.

    Cook's distance uses the same definition as the family-A battery, with the
    weighted residual in place of the unweighted one:

        sigma^2 = sum_i w_i r_i^2 / (n - 2)
        r*_i    = sqrt(w_i) * r_i / (sigma * sqrt(1 - h_i))        (studentised)
        D_i     = (r*_i^2 / 2) * h_i / (1 - h_i)

    so a value here and a value in 12b's r09_influence table mean the same thing.
    """
    w, resid, x = fit["w"], fit["resid"], fit["x"]
    n = len(resid)
    h = w * (1.0 / fit["wsum"] + (x - fit["xbar"]) ** 2 / fit["var_x"])
    one_minus_h = np.clip(1.0 - h, 1e-12, None)
    sse_w = float(np.sum(w * resid ** 2))
    sigma2 = sse_w / max(n - 2, 1)
    std_resid = (np.sqrt(w) * resid / (np.sqrt(sigma2) * np.sqrt(one_minus_h))
                 if sigma2 > 0 else np.zeros_like(resid))
    cooks = (std_resid ** 2 / 2.0) * (h / one_minus_h)
    return {"leverage": h, "std_resid": std_resid, "cooks_d": cooks,
            "sse_w": sse_w, "sigma2": sigma2}


def weighted_reset(fit: dict) -> dict:
    """Bivariate RESET: does the squared fitted value add anything, weighted?

    The bivariate-appropriate form of Ramsey (1969) — ONE added regressor, yhat^2,
    rather than family A's yhat^2 and yhat^3, because with a single x the cubic
    term is nearly collinear with the quadratic at this n and the test loses power
    without gaining coverage. Fitted values are rescaled by their SD first, which
    changes no F (c*yhat squared spans the same column space) and keeps the
    normal equations well conditioned.

    Weighted F with df = (1, n - 3), comparing weighted SSE with and without the
    term. Classical/homoskedastic, exactly as in family A; 09c's reported interval
    is a county-cluster bootstrap and is unaffected by this screen.
    """
    x, y, w, fitted = fit["x"], fit["y"], fit["w"], fit["fitted"]
    n = len(y)
    if n <= 3:
        return {"reset_F": float("nan"), "reset_df1": 1, "reset_df2": 0,
                "reset_p": float("nan")}
    sd = float(np.std(fitted))
    f2 = (fitted / sd) ** 2 if sd > 0 else fitted ** 2
    sw = np.sqrt(w)
    Z0 = np.column_stack([np.ones(n), x]) * sw[:, None]
    Z1 = np.column_stack([np.ones(n), x, f2]) * sw[:, None]
    yw = y * sw
    r0 = yw - Z0 @ np.linalg.lstsq(Z0, yw, rcond=None)[0]
    r1 = yw - Z1 @ np.linalg.lstsq(Z1, yw, rcond=None)[0]
    ssr0, ssr1 = float(r0 @ r0), float(r1 @ r1)
    df2 = n - 3
    if ssr1 <= 0 or df2 <= 0:
        return {"reset_F": float("nan"), "reset_df1": 1, "reset_df2": max(df2, 0),
                "reset_p": float("nan")}
    F = (ssr0 - ssr1) / (ssr1 / df2)
    return {"reset_F": float(F), "reset_df1": 1, "reset_df2": int(df2),
            "reset_p": float(stats.f.sf(F, 1, df2))}


def slope_diagnostics(df: pd.DataFrame, x: np.ndarray, y: np.ndarray,
                      w: np.ndarray, county: np.ndarray,
                      **labels) -> "tuple[dict, pd.DataFrame]":
    """The W6 battery for ONE reported slope. Returns (summary row, per-obs frame).

    *x* is passed already on the reported scale (FIAR*100 for the level slope,
    ln FIAR for the semi-elasticity), so the diagnostics describe exactly the line
    09c reports rather than a rescaled cousin of it.
    """
    fit = weighted_bivariate_fit(x, y, w)
    if not fit:
        return {**labels, "n": 0, "estimable": False}, pd.DataFrame()
    inf = weighted_bivariate_influence(fit)
    n = len(fit["resid"])
    cty = np.asarray(county)[fit["valid"]]

    sst_w = float(np.sum(fit["w"] * (fit["y"] - fit["ybar"]) ** 2))
    r2_w = 1.0 - inf["sse_w"] / sst_w if sst_w > 0 else float("nan")
    mI, mE, mz, mp = core_stats.morans_i_block_residuals(fit["resid"], cty)

    row = {
        **labels, "n": int(n), "estimable": True,
        "n_counties": int(pd.unique(cty).size),
        "slope": fit["b"], "intercept": fit["a"],
        "r2_weighted": r2_w,
        "leverage_max": float(inf["leverage"].max()),
        "leverage_p99": float(np.percentile(inf["leverage"], 99)),
        "cooks_d_max": float(inf["cooks_d"].max()),
        "cooks_d_p99": float(np.percentile(inf["cooks_d"], 99)),
        **weighted_reset(fit),
        "reset_variance_estimator": ("classical weighted F (Ramsey 1969, bivariate "
                                     "form); the reported interval is a "
                                     "county-cluster bootstrap"),
        "moran_I": mI, "moran_E": mE, "moran_z": mz, "moran_p": mp,
        "normality_note": ("not tested: the reported interval is a county-cluster "
                           "bootstrap, so normality is not an inference "
                           "assumption; the residual export is an outlier screen"),
        "vif_note": "undefined: one regressor (bivariate design by construction)",
    }
    per_obs = pd.DataFrame({
        **{k: v for k, v in labels.items()},
        "unit_id": df["unit_id"].to_numpy()[fit["valid"]] if "unit_id" in df else np.nan,
        "county5": cty,
        "x": fit["x"], "y": fit["y"], "weight": fit["w"],
        "fitted": fit["fitted"], "resid": fit["resid"],
        "std_resid": inf["std_resid"], "leverage": inf["leverage"],
        "cooks_d": inf["cooks_d"],
    })
    return row, per_obs


def spearman_permutation_pvalue(
    x: np.ndarray, y: np.ndarray, n_perm: int, rng: np.random.Generator,
) -> float:
    """
    Two-sided permutation p-value for Spearman rho: shuffle y against x *n_perm*
    times and count how often |rho_perm| >= |rho_obs|. Tract-level label
    permutation (conservative w.r.t. the positive county-level spatial correlation
    in this data — it does not preserve clustering, so it slightly OVER-states
    significance; the cluster-bootstrap CI is the spatially-honest companion).
    """
    valid = np.isfinite(x) & np.isfinite(y)
    xv, yv = x[valid], y[valid]
    rho_obs = spearman_rho(xv, yv)
    if not np.isfinite(rho_obs):
        return float("nan")
    count = 0
    for _ in range(n_perm):
        rho_p = spearman_rho(xv, rng.permutation(yv))
        if np.isfinite(rho_p) and abs(rho_p) >= abs(rho_obs):
            count += 1
    return (count + 1) / (n_perm + 1)


def cluster_bootstrap_ci(
    df: pd.DataFrame, county_col: str, stat_fn: "Callable[[pd.DataFrame], float]",
    n_boot: int, seed: int,
) -> tuple[float, float, float]:
    """
    County-clustered nonparametric bootstrap of an arbitrary scalar statistic.
    Resamples WHOLE counties with replacement (the effective sample size is the
    number of counties, respecting within-county spatial dependence — same design
    as 10_SQ2_indicators.py::county_bootstrap and 10_SQ2_threshold.py's
    cluster-robust inference), recomputes *stat_fn* on each resample, and returns
    the 2.5/97.5 percentiles and the bootstrap SE. All NaN if it never resolves.
    """
    rng = np.random.default_rng(seed)
    counties = df[county_col].to_numpy()
    uniq = np.unique(counties)
    n_clusters = len(uniq)
    # Precompute row indices per county once, then concatenate per replicate.
    rows_by_county = {c: np.flatnonzero(counties == c) for c in uniq}
    draws = np.empty(n_boot)
    for b in range(n_boot):
        pick = uniq[rng.integers(n_clusters, size=n_clusters)]
        idx = np.concatenate([rows_by_county[c] for c in pick])
        draws[b] = stat_fn(df.iloc[idx])
    finite = draws[np.isfinite(draws)]
    if len(finite) == 0:
        return float("nan"), float("nan"), float("nan")
    return (float(np.percentile(finite, 2.5)),
            float(np.percentile(finite, 97.5)),
            float(finite.std()))


def flag_regeocoding_risk(df: pd.DataFrame) -> "pd.Series":
    """
    Re-geocoding safeguard, verbatim from 10_SQ2_threshold.py::flag_regeocoding_risk:
    a near-1 |CER| tract whose swing is absorbed within its own county (county NET
    change small relative to the tract's own absolute swing) is a 2010-vs-2020
    boundary artifact, not a genuine exit. Requires CER, n_policies, n_policies_y1,
    county5.
    """
    abs_change = df["n_policies_y1"] - df["n_policies"]
    county_net = abs_change.groupby(df["county5"]).transform("sum")
    near_one = df["CER"].abs() >= REGEOCODE_CER_THRESHOLD
    offset = (county_net.abs() < REGEOCODE_OFFSET_RATIO * abs_change.abs()) & (abs_change.abs() > 0)
    return (near_one & offset).fillna(False)


# ---------------------------------------------------------------
# Step 5 — build the FIAR x response link panel
# ---------------------------------------------------------------

def _building_deductible_case_sql() -> str:
    """DuckDB CASE mapping buildingDeductibleCode -> USD via DEDUCTIBLE_USD; any code
    not in the map (and NULL) yields NULL, so it is ignored by AVG rather than
    fabricated. Mirrors 10_SQ2_threshold.py's deductible SQL."""
    whens = " ".join(f"WHEN buildingDeductibleCode = '{code}' THEN {amt}"
                     for code, amt in DEDUCTIBLE_USD.items())
    return f"CASE {whens} ELSE NULL END"


def aggregate_year_outcomes(
    con: duckdb.DuckDBPyConnection, nfip_path: str, year: int,
) -> pd.DataFrame:
    """
    Per-census-tract in-force aggregate for *year*, using the SAME in-force filter as
    07_acs_nfip_match.py::aggregate_year(), because it asks the same function for it:
    07_acs_nfip_match.in_force_predicate, the project's single definition of "in force
    in year Y" (a point-in-time snapshot under config.IN_FORCE_MODE = "snapshot").
    The condition is not restated here. Emits the components every outcome needs,
    each defined identically to 10_SQ2_threshold.py's outcome assembly / 08:

      n_policies      COUNT(*)                                        -> CER
      mean_coverage   AVG(building + COALESCE(contents,0))            -> CDI (total)
      mean_deductible AVG(building deductible $, NULL codes ignored)  -> DII (building)
      share_contents  SUM(contents>0) / COUNT(*)                      -> CTU

    Returns fips11 (zero-padded) + those columns.
    """
    ded_case = _building_deductible_case_sql()
    query = f"""
    SELECT
        censusTract AS fips11,
        COUNT(*) AS n_policies,
        AVG(totalBuildingInsuranceCoverage
            + COALESCE(totalContentsInsuranceCoverage, 0))            AS mean_coverage,
        AVG({ded_case})                                               AS mean_deductible,
        AVG(CASE WHEN totalContentsInsuranceCoverage > 0 THEN 1.0 ELSE 0.0 END) AS share_contents
    FROM read_parquet('{nfip_path}')
    WHERE {_in_force_sql(year)}
    GROUP BY censusTract
    """
    df = con.execute(query).df()
    df["fips11"] = df["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    print(f"  Year {year}: {len(df):,} tracts with >= 1 in-force policy")
    return df


def _harmonise_ct_key(agg: pd.DataFrame, year: int, crosswalk_path: str,
                      ct_relationship_path: str) -> pd.DataFrame:
    """Rename the aggregate's tract key onto the Connecticut identifier
    vintage of 07's fiar_tract panel.

    Raw NFIP censusTract carries Connecticut's legacy county GEOIDs
    (core_geo.CT_LEGACY_COUNTY_FIPS); the panel carries the planning-region
    GEOIDs that 07_acs_nfip_match.py renamed them to through
    core_geo.harmonize_ct_tracts. Without the same rename here every
    Connecticut tract misses both joins in build_link_panel: the baseline
    cross-check finds no fresh count and the later year reads as a full exit.

    This is the rename sq2_core.aggregate_outcome_year_ct_harmonised applies,
    with the same duplicate-key assertion. It is a rename and nothing else:
    no row is created or dropped, no quantity is read, and every
    non-Connecticut row passes through bit-identically. A legacy key the
    mapping does not know keeps its value (core_geo lists it in the report).
    The console line is core_geo.format_ct_report's.
    """
    harmonised, report = core_geo.harmonize_ct_tracts(
        agg["fips11"], crosswalk_path, ct_relationship_path)
    out = agg.copy()
    # .astype(agg["fips11"].dtype) keeps the key's ORIGINAL dtype: pandas 3
    # would otherwise hand back `str` where the aggregate had `object`, a
    # silent dtype change on a join key.
    out["fips11"] = pd.Series(harmonised.to_numpy(), index=out.index).astype(
        agg["fips11"].dtype)
    dup = out["fips11"].duplicated()
    if bool(dup.any()):
        offenders = sorted(out.loc[dup, "fips11"].unique().tolist())[:8]
        raise AssertionError(
            f"Connecticut harmonisation produced {int(dup.sum())} duplicate tract "
            f"key(s) in the {year} aggregate: {offenders}. core_geo's mapping is a "
            f"bijection, so this cannot happen unless the relationship files "
            f"changed shape; the aggregate is NOT summed here, so a duplicate "
            f"would mean two rows claiming one tract.")
    print(core_geo.format_ct_report(report, f"NFIP outcome aggregate {year}"))
    return out


def _code_to_unit_counts(agg: pd.DataFrame, code_unit: pd.Series) -> pd.Series:
    """This stage's own per-code counts (aggregate_year_outcomes, CT-renamed)
    summed per unit through the 07b map; codes in no unit are left out."""
    u = agg["fips11"].map(code_unit)
    return agg.loc[u.notna(), "n_policies"].groupby(u[u.notna()]).sum()


def build_link_panel(proc_dir: str, crosswalk_path: "str | None" = None,
                     ct_relationship_path: "str | None" = None,
                     ) -> tuple[pd.DataFrame, AttritionLog]:
    """
    Step 5: the FIAR x response link panel, one row per C20 UNIT (07b).

    The panel is 07b's unit_panel_{pair}.parquet restricted to in_fiar_panel
    (at least MIN_POLICIES_PER_TRACT policies at either snapshot and a finite
    unit FIAR_median). Every outcome is built from the unit's pooled policies:
    n_policies at both snapshots, mean coverage (building + contents), mean
    building deductible and the contents share, each a pooled sum over its
    non-null count. A unmerged unit is a tract and reads exactly as before.

    TWO CROSS-CHECKS, both raise:
      unit counts   this stage's own per-code aggregate (aggregate_year_outcomes,
                    CT-renamed) summed per unit through 07b's map must equal the
                    unit panel's n_policies at BOTH snapshots, for every panel
                    unit ("unit count divergence");
      fiar_tract    every unmerged unit that is a fiar_tract_{baseline} tract has
                    that tract's n_policies and FIAR_median, so the SQ1 FIAR
                    level of a tract untouched by C20 is the one 09 reports
                    ("fiar_tract divergence").

    Returns (panel, attrition_log). panel columns include: unit_id, is_merged,
    n_tracts_2020, county5, propertyState, FIAR_median, FIAR_mean, n_policies,
    n_policies_y1, CER, CDI, DII, CTU, regeocode_flag, survivor.
    """
    y0, y1 = OUTCOME_YEARS
    if y0 != BASELINE_YEAR:
        raise ValueError("OUTCOME_YEARS[0] must equal BASELINE_YEAR for this response construction")

    fiar_path = _baseline_fiar_path(proc_dir)
    nfip_path = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME)
    if not os.path.exists(fiar_path):
        raise FileNotFoundError(f"{fiar_path} not found — 09_SQ1_national.py writes it.")
    if not os.path.exists(nfip_path):
        raise FileNotFoundError(f"{nfip_path} not found — run 03_nfip_filters_applied.py first.")

    # WHICH DENOMINATOR the tract file carries, asserted rather than assumed: the
    # unmerged units' FIAR is checked against it below.
    _assert_income_basis(fiar_path)
    tract = pd.read_parquet(fiar_path, columns=["fips11", "n_policies", "FIAR_median"])
    tract["fips11"] = tract["fips11"].astype(str).str.zfill(11)

    tu, up = _UNITS.read_unit_files(proc_dir, (y0, y1))
    up = up[up["in_fiar_panel"].astype(bool)]
    panel = pd.DataFrame({
        "unit_id": up["unit_id"].to_numpy(),
        "is_merged": up["is_merged"].astype(bool).to_numpy(),
        "n_tracts_2020": up["n_tracts_2020"].to_numpy(),
        "county5": up["county5"].astype(str).to_numpy(),
        "propertyState": up["propertyState"].to_numpy(),
        "FIAR_median": up["FIAR_median"].to_numpy(dtype=float),
        "FIAR_mean": up["FIAR_mean"].to_numpy(dtype=float),
        "n_policies": up["n_policies_y0"].to_numpy(dtype=float),
        "n_policies_y1": up["n_policies_y1"].to_numpy(dtype=float),
        "mean_coverage_y0": up["mean_coverage_y0"].to_numpy(dtype=float),
        "mean_coverage_y1": up["mean_coverage_y1"].to_numpy(dtype=float),
        "mean_deductible_y0": up["mean_deductible_building_y0"].to_numpy(dtype=float),
        "mean_deductible_y1": up["mean_deductible_building_y1"].to_numpy(dtype=float),
        "share_contents_y0": up["share_contents_y0"].to_numpy(dtype=float),
        "share_contents_y1": up["share_contents_y1"].to_numpy(dtype=float),
    })
    n_start = len(panel)
    print(f"  Loaded {_UNITS.UNIT_PANEL_TMPL.format(pair=_UNITS.pair_label((y0, y1)))}: "
          f"{n_start:,} units in the FIAR panel "
          f"({int(panel['is_merged'].sum()):,} merged; C20 treatment A)")

    # --- cross-check 1: the unit counts against this stage's own aggregate ----
    xw, ctrel = _geo_paths(crosswalk_path, ct_relationship_path)
    con = duckdb.connect()
    try:
        agg_base = _harmonise_ct_key(
            aggregate_year_outcomes(con, nfip_path, y0), y0, xw, ctrel)
        agg_later = _harmonise_ct_key(
            aggregate_year_outcomes(con, nfip_path, y1), y1, xw, ctrel)
    finally:
        con.close()
    code_unit = tu.drop_duplicates("code").set_index("code")["unit_id"]
    for year, agg, col in ((y0, agg_base, "n_policies"), (y1, agg_later, "n_policies_y1")):
        fresh = panel["unit_id"].map(_code_to_unit_counts(agg, code_unit)).fillna(0.0)
        bad = (panel[col] - fresh).abs() > 0
        if bad.any():
            ex = panel.loc[bad].iloc[0]
            raise RuntimeError(
                f"unit count divergence ({year}): {int(bad.sum()):,} of {len(panel):,} "
                f"units have n_policies in the 07b unit panel != this stage's per-code "
                f"aggregate summed per unit.\n    example: unit {ex['unit_id']}  "
                f"unit panel={ex[col]}  per-code sum={fresh[bad].iloc[0]}")

    # --- cross-check 2: unmerged units are the fiar_tract tracts ---------------
    t = tract.set_index("fips11")
    unm = panel[~panel["is_merged"] & panel["unit_id"].isin(t.index)]
    d_n = (unm["n_policies"].to_numpy() != t.loc[unm["unit_id"], "n_policies"].to_numpy())
    d_f = ~np.isclose(unm["FIAR_median"].to_numpy(),
                      t.loc[unm["unit_id"], "FIAR_median"].to_numpy(dtype=float),
                      rtol=1e-12, atol=0.0)
    if (d_n | d_f).any():
        ex = unm.loc[d_n | d_f].iloc[0]
        raise RuntimeError(
            f"fiar_tract divergence: {int((d_n | d_f).sum()):,} of {len(unm):,} unmerged "
            f"units differ from {os.path.basename(fiar_path)} in n_policies or "
            f"FIAR_median.\n    example: unit {ex['unit_id']}  unit n={ex['n_policies']}  "
            f"FIAR={ex['FIAR_median']}")

    panel["survivor"] = panel["n_policies_y1"] > 0
    # --- Outcomes (each oriented so positive = adverse; see OUTCOME_META) ---
    # CER on the full sample (exits retained at 1.0); the intensive/contents margins
    # on survivors only — their _y1 means are NaN for exits.
    panel["CER"] = (panel["n_policies"] - panel["n_policies_y1"]) / panel["n_policies"]
    panel["CDI"] = (panel["mean_coverage_y0"] - panel["mean_coverage_y1"]) / panel["mean_coverage_y0"]
    panel["DII"] = (panel["mean_deductible_y1"] - panel["mean_deductible_y0"]) / panel["mean_deductible_y0"]
    panel["CTU"] = panel["share_contents_y0"] - panel["share_contents_y1"]
    exits = ~panel["survivor"]
    panel.loc[exits, ["CDI", "DII", "CTU"]] = np.nan

    panel["regeocode_flag"] = flag_regeocoding_risk(panel)

    attrition_log: AttritionLog = [("A", f"unit_panel {y0}_{y1} (in_fiar_panel) x responses link built",
                                    0, len(panel))]

    n_exit = int(exits.sum())
    n_surv = int(panel["survivor"].sum())
    n_flag = int(panel["regeocode_flag"].sum())
    below_min = int((panel["n_policies"] < MIN_POLICIES).sum())
    if below_min:
        print(f"  NOTE: {below_min:,} units carry n_policies < {MIN_POLICIES} (cross-year retention) -- kept, as upstream.")
    print(f"  Outcomes built: CER retains {n_exit:,} full-exit units (CER=1.0); "
          f"CDI/DII/CTU defined on {n_surv:,} survivor units (>=1 in-force policy in {y1}); "
          f"{n_flag:,} re-geocoding-flagged (Section 3.5, CER only).")
    return panel, attrition_log


# ---------------------------------------------------------------
# Step 6 — the FIAR -> response dose-response gradient
# ---------------------------------------------------------------

def compute_gradient(
    df: pd.DataFrame, fiar_col: str, y_col: str, scope: str, fiar_definition: str,
) -> pd.DataFrame:
    """
    Step 6: bin the scope's tracts into N_BINS policy-weighted FIAR quantiles and
    report, per bin, the policy-weighted mean response *y_col* (with a county-cluster
    bootstrap 95% CI) plus equally-weighted mean/median response and the bin's
    policy-weighted median FIAR. One row per bin; the whole set is the dose-response
    curve for (outcome=y_col, scope, fiar_definition).
    """
    fiar = df[fiar_col].to_numpy(dtype=float)
    weights = df["n_policies"].to_numpy(dtype=float)
    edges = policy_weighted_quantiles(fiar, weights, [100 * k / N_BINS for k in range(1, N_BINS)])
    # np.searchsorted maps each FIAR value to a 0..N_BINS-1 bin; unique edges guard
    # against degenerate (tied) quantiles collapsing bins in thin samples.
    edges_unique = sorted(set(edges))
    bin_idx = np.searchsorted(np.array(edges_unique), fiar, side="right")

    rows = []
    for b in range(len(edges_unique) + 1):
        sub = df[bin_idx == b]
        if sub.empty:
            continue
        y = sub[y_col].to_numpy(dtype=float)
        w = sub["n_policies"].to_numpy(dtype=float)
        fiar_bin = sub[fiar_col].to_numpy(dtype=float)
        lo, hi, se = cluster_bootstrap_ci(
            sub, "county5",
            lambda d: weighted_mean(d[y_col].to_numpy(dtype=float), d["n_policies"].to_numpy(dtype=float)),
            N_BOOT, RANDOM_SEED + b,
        )
        rows.append({
            "outcome": y_col,
            "scope": scope,
            "fiar_definition": fiar_definition,
            "bin": b + 1,
            "n_bins": len(edges_unique) + 1,
            "fiar_lo": float(sub[fiar_col].min()),
            "fiar_hi": float(sub[fiar_col].max()),
            "fiar_pw_median": policy_weighted_quantiles(fiar_bin, w, [50])[0],
            "y_pw_mean": weighted_mean(y, w),
            "y_pw_ci_lo": lo,
            "y_pw_ci_hi": hi,
            "y_pw_se": se,
            "y_ew_mean": float(np.nanmean(y)) if len(y) else float("nan"),
            "y_ew_median": float(np.nanmedian(y)) if len(y) else float("nan"),
            "n_tracts": int(len(sub)),
            "n_policies": float(w.sum()),
            "n_counties": int(sub["county5"].nunique()),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------
# Step 7 — rank correlation, slope, and burden semi-elasticity
# ---------------------------------------------------------------

def compute_association(
    df: pd.DataFrame, fiar_col: str, y_col: str, scope: str,
    fiar_definition: str, sample: str,
) -> dict:
    """
    Step 7: the FIAR x response link as three cluster-robust scalars on one sample.

      - Spearman rho(FIAR, response): rank association, sign-and-monotonicity summary.
        County-cluster bootstrap 95% CI + tract-level permutation p-value.
      - Policy-weighted slope dResponse/dFIAR: change in the response per +1 PERCENTAGE
        POINT of FIAR (FIAR is a ratio, so *100 makes the unit interpretable). Cluster CI.
      - Burden semi-elasticity: policy-weighted slope of response on ln(FIAR), times
        ln 2 = response change per DOUBLING of FIAR. Cluster CI. (A log-log elasticity
        is undefined: every response can be <= 0 — see the ENDOGENEITY CAVEAT above.)
    """
    rng = np.random.default_rng(RANDOM_SEED)
    fiar = df[fiar_col].to_numpy(dtype=float)
    y = df[y_col].to_numpy(dtype=float)
    w = df["n_policies"].to_numpy(dtype=float)

    rho = spearman_rho(fiar, y)
    rho_lo, rho_hi, _ = cluster_bootstrap_ci(
        df, "county5",
        lambda d: spearman_rho(d[fiar_col].to_numpy(dtype=float), d[y_col].to_numpy(dtype=float)),
        N_BOOT, RANDOM_SEED,
    )
    rho_p = spearman_permutation_pvalue(fiar, y, N_PERM, rng)

    # Slope per +1 percentage point of FIAR: regress response on (FIAR*100).
    slope_pp = weighted_ols_slope(fiar * 100.0, y, w)
    slope_lo, slope_hi, _ = cluster_bootstrap_ci(
        df, "county5",
        lambda d: weighted_ols_slope(d[fiar_col].to_numpy(dtype=float) * 100.0,
                                     d[y_col].to_numpy(dtype=float),
                                     d["n_policies"].to_numpy(dtype=float)),
        N_BOOT, RANDOM_SEED + 1,
    )

    # Semi-elasticity: slope on ln(FIAR) * ln(2) = response change per doubling of FIAR.
    # Restrict to FIAR > 0 (all FIAR are positive ratios, but guard defensively).
    def _semi_elasticity(d: pd.DataFrame) -> float:
        f = d[fiar_col].to_numpy(dtype=float)
        pos = f > 0
        if pos.sum() < 2:
            return float("nan")
        b = weighted_ols_slope(np.log(f[pos]), d[y_col].to_numpy(dtype=float)[pos],
                               d["n_policies"].to_numpy(dtype=float)[pos])
        return b * math.log(2.0)

    semi_elast = _semi_elasticity(df)
    se_lo, se_hi, _ = cluster_bootstrap_ci(df, "county5", _semi_elasticity, N_BOOT, RANDOM_SEED + 2)

    return {
        "outcome": y_col,
        "scope": scope,
        "fiar_definition": fiar_definition,
        "sample": sample,
        "n_tracts": int(len(df)),
        "n_counties": int(df["county5"].nunique()),
        "n_policies": float(w.sum()),
        "y_pw_mean": weighted_mean(y, w),
        "spearman_rho": rho,
        "rho_ci_lo": rho_lo,
        "rho_ci_hi": rho_hi,
        "rho_perm_p": rho_p,
        "slope_per_pp_fiar": slope_pp,
        "slope_ci_lo": slope_lo,
        "slope_ci_hi": slope_hi,
        "semi_elasticity_per_doubling": semi_elast,
        "semi_elast_ci_lo": se_lo,
        "semi_elast_ci_hi": se_hi,
    }


def _slope_diagnostics_for_association(
    df: pd.DataFrame, fiar_col: str, y_col: str, scope: str,
    fiar_definition: str, sample: str,
) -> "tuple[list[dict], list[pd.DataFrame]]":
    """W6: diagnose BOTH slopes compute_association reports on this sample.

    The two are separate fits on separate x scales and are diagnosed separately:

      slope_per_pp_fiar             x = FIAR * 100      (all tracts on the sample)
      semi_elasticity_per_doubling  x = ln(FIAR)        (FIAR > 0 only, as in
                                                         compute_association)

    The ln variant restricts to FIAR > 0 exactly as _semi_elasticity does, so its
    n can be smaller than the level variant's; the row reports its own n rather
    than inheriting the sample's.
    """
    y = df[y_col].to_numpy(dtype=float)
    w = df["n_policies"].to_numpy(dtype=float)
    fiar = df[fiar_col].to_numpy(dtype=float)
    county = df["county5"].to_numpy()
    base = {"outcome": y_col, "scope": scope, "fiar_definition": fiar_definition,
            "sample": sample}

    rows, obs = [], []
    row, per_obs = slope_diagnostics(
        df, fiar * 100.0, y, w, county,
        **base, slope_variant="level", x_definition="FIAR * 100 (percentage points)")
    rows.append(row)
    if len(per_obs):
        obs.append(per_obs)

    pos = fiar > 0
    if pos.sum() >= 3:
        row, per_obs = slope_diagnostics(
            df[pos], np.log(fiar[pos]), y[pos], w[pos], county[pos],
            **base, slope_variant="log",
            x_definition="ln(FIAR); semi-elasticity is this slope * ln 2")
        rows.append(row)
        if len(per_obs):
            obs.append(per_obs)
    return rows, obs


def _samples_for_outcome(df_scope: pd.DataFrame, outcome: str) -> "list[tuple[str, pd.DataFrame]]":
    """
    Which association sample(s) an outcome is reported on. CER (the extensive-count
    margin that retains full exits) gets the full sample AND the re-geocoding-
    safeguarded subsample (Section 3.5); every intensive/contents margin is defined
    only on survivors, so it gets a single "survivors" sample.
    """
    if outcome == CER_OUTCOME:
        return [("full", df_scope),
                ("regeocode_safeguarded", df_scope[~df_scope["regeocode_flag"]])]
    return [("survivors", df_scope)]


def _response_results_dir(base_dir: str) -> str:
    """Where this stage's RESULT tables go, created on demand (D-RULE)."""
    d = os.path.join(base_dir, RESPONSE_RESULTS_SUBDIR)
    os.makedirs(d, exist_ok=True)
    return d


def declared_outputs(base_dir: str, run_root: "str | None" = None) -> list[str]:
    """Every file a run of this stage writes, project-relative, in write order: the
    gradient and association tables, the run log, then the slope-diagnostics table
    and the per-observation residual export (git-ignored, written on every run).
    The manifest's /outputs is this list, so the record and the write sites cannot
    drift apart. *run_root* is where they are written (PASS-1; *base_dir* when
    omitted, which is the primary pass); paths stay relative to *base_dir*."""
    root = run_root or base_dir
    res_dir = _response_results_dir(root)
    outputs = [core_io.project_relative(os.path.join(res_dir, f), base_dir)
               for f in (GRADIENT_FILENAME, ASSOCIATION_FILENAME)]
    outputs.append(core_io.project_relative(os.path.join(root, LOG_PATH), base_dir))
    outputs += [core_io.project_relative(os.path.join(res_dir, f), base_dir)
                for f in (SLOPE_DIAGNOSTICS_FILENAME, SLOPE_RESIDUALS_FILENAME)]
    return outputs


def _dose_response_panel(proc_dir: str, say, verbose: bool) -> pd.DataFrame:
    """Step 5: the FIAR x responses link panel, with its attrition report.

    `say` is run_dose_response's own print-gate closure, passed in under its own name;
    *verbose* gates the attrition report."""
    say("\n--- Step 5: build the FIAR x responses link panel ---")
    panel, attrition_log = build_link_panel(proc_dir)
    if verbose:
        print_attrition_report(attrition_log, len(panel), len(panel))
    return panel


def _dose_response_estimates(
    panel: pd.DataFrame, say,
) -> tuple[list[pd.DataFrame], list[dict], list[dict], list[pd.DataFrame]]:
    """Steps 6 and 7 for every FIAR definition x outcome x scope: the gradients, the
    associations and the W6 slope diagnostics they carry."""
    all_gradient_rows: list[pd.DataFrame] = []
    all_assoc_rows: list[dict] = []
    all_diag_rows: list[dict] = []            # W6 slope diagnostics, one row/slope
    all_diag_obs: list[pd.DataFrame] = []     # W6 per-observation residual export

    for fiar_definition in FIAR_DEFINITIONS:
        fiar_col = FIAR_DEFINITION_COL[fiar_definition]
        say(f"\n{'#' * 70}\n# FIAR definition: {fiar_definition}  ({fiar_col})\n{'#' * 70}")

        for outcome in OUTCOMES:
            meta = OUTCOME_META.get(outcome, {"label": outcome, "sample": "?"})
            say(f"\n{'=' * 70}\n== OUTCOME: {outcome} - {meta['label']}  "
                f"[sample: {meta['sample']}]\n{'=' * 70}")

            for scope in RESPONSE_SCOPES:
                df_scope = panel if scope == "NATIONAL" else panel[panel["propertyState"] == scope]
                df_scope = df_scope[np.isfinite(df_scope[fiar_col]) & np.isfinite(df_scope[outcome])].copy()
                if len(df_scope) < N_BINS:
                    say(f"\n  [{outcome} | {scope}] only {len(df_scope):,} tracts -- skipped "
                        f"(need >= N_BINS={N_BINS}).")
                    continue
                say(f"\n--- Step 6/7: outcome={outcome}  scope={scope}  ({len(df_scope):,} tracts, "
                    f"{df_scope['county5'].nunique():,} counties) ---")

                grad = compute_gradient(df_scope, fiar_col, outcome, scope, fiar_definition)
                all_gradient_rows.append(grad)
                first, last = grad.iloc[0], grad.iloc[-1]
                say(f"  Gradient: bin 1 {outcome} (pw mean) = {first['y_pw_mean']:+.4f}  ->  "
                    f"bin {int(last['bin'])} {outcome} = {last['y_pw_mean']:+.4f}  "
                    f"(delta = {last['y_pw_mean'] - first['y_pw_mean']:+.4f})")

                for sample, dfs in _samples_for_outcome(df_scope, outcome):
                    if len(dfs) < 3:
                        continue
                    assoc = compute_association(dfs, fiar_col, outcome, scope, fiar_definition, sample)
                    all_assoc_rows.append(assoc)
                    # --- W6: the same two slopes, diagnosed (no re-estimation:
                    #     weighted_bivariate_fit reproduces weighted_ols_slope's
                    #     own expression, and the x here is the reported scale).
                    d_rows, d_obs = _slope_diagnostics_for_association(
                        dfs, fiar_col, outcome, scope, fiar_definition, sample)
                    all_diag_rows.extend(d_rows)
                    all_diag_obs.extend(d_obs)
                    sig = "**" if (np.isfinite(assoc["rho_perm_p"]) and assoc["rho_perm_p"] < 0.05) else \
                          ("*" if (np.isfinite(assoc["rho_perm_p"]) and assoc["rho_perm_p"] < 0.10) else "")
                    say(f"    [{sample:<22}] rho={assoc['spearman_rho']:+.3f} "
                        f"[{assoc['rho_ci_lo']:+.3f},{assoc['rho_ci_hi']:+.3f}] p={assoc['rho_perm_p']:.3f}{sig}  "
                        f"slope/pp={assoc['slope_per_pp_fiar']:+.4f} "
                        f"[{assoc['slope_ci_lo']:+.4f},{assoc['slope_ci_hi']:+.4f}]  "
                        f"semi-elast/doubling={assoc['semi_elasticity_per_doubling']:+.4f} "
                        f"[{assoc['semi_elast_ci_lo']:+.4f},{assoc['semi_elast_ci_hi']:+.4f}]")
    return all_gradient_rows, all_assoc_rows, all_diag_rows, all_diag_obs


def _write_response_tables(df_gradient: pd.DataFrame, df_assoc: pd.DataFrame, say) -> str:
    """The two result CSVs; returns the results directory the W6 files also go to.

    Constraint for run_dose_response and all its parts: 14_casestudies.py rebinds
    RESPONSE_SCOPES (to its COMPARED_STATES) and GRADIENT_FILENAME and
    ASSOCIATION_FILENAME (through its _FLAZ_DOSE_REDIRECTS) on this module before
    calling run_dose_response. All three must therefore be read from the module at
    call time, never captured in a default argument or bound at import."""
    # D-RULE: results under output/tables/, not beside the intermediates they
    # were built from. proc_dir stays the READ root; only the writes move.
    # PASS-1: under RUN_ROOT, which is the repository root on the primary pass.
    res_dir = _response_results_dir(RUN_ROOT)
    df_gradient.to_csv(os.path.join(res_dir, GRADIENT_FILENAME), index=False)
    df_assoc.to_csv(os.path.join(res_dir, ASSOCIATION_FILENAME), index=False)
    say(f"\n  Wrote {GRADIENT_FILENAME} ({len(df_gradient)} rows) and "
        f"{ASSOCIATION_FILENAME} ({len(df_assoc)} rows).")
    return res_dir


def _write_slope_diagnostics(
    all_diag_rows: list[dict], all_diag_obs: list[pd.DataFrame], res_dir: str, say,
) -> None:
    """The W6 slope diagnostics and the per-observation residual export."""
    # ---- W6 slope diagnostics (NEW files; the two CSVs above are untouched) ----
    # No figure reads this family; NO figure is produced in this stage.
    df_diag = pd.DataFrame(all_diag_rows)
    df_diag_obs = (pd.concat(all_diag_obs, ignore_index=True) if all_diag_obs
                   else pd.DataFrame())
    df_diag.to_csv(os.path.join(res_dir, SLOPE_DIAGNOSTICS_FILENAME), index=False)
    df_diag_obs.to_parquet(os.path.join(res_dir, SLOPE_RESIDUALS_FILENAME),
                           index=False)
    say(f"  Wrote {SLOPE_DIAGNOSTICS_FILENAME} ({len(df_diag)} slopes) and "
        f"{SLOPE_RESIDUALS_FILENAME} ({len(df_diag_obs):,} rows).")
    if len(df_diag):
        say("\n  W6 slope diagnostics (bivariate weighted; RESET applies, VIF does not):")
        say(f"    {'outcome':<6}{'sample':<24}{'variant':<8}{'n':>8}{'R2_w':>9}"
            f"{'RESET p':>11}{'Moran p':>11}{'maxCook':>10}")
        for _, r in df_diag.iterrows():
            if not r.get("estimable", False):
                continue
            say(f"    {r['outcome']:<6}{r['sample']:<24}{r['slope_variant']:<8}"
                f"{int(r['n']):>8,}{r['r2_weighted']:>9.4f}{r['reset_p']:>11.1e}"
                f"{r['moran_p']:>11.1e}{r['cooks_d_max']:>10.4f}")
        say("    normality is not tested — the reported intervals are county-cluster")
        say("    bootstraps; the residual export is an outlier screen for 13_figures.")


def _gradient_verdict(r: "pd.Series | dict") -> str:
    """The verdict word for one association row against the pre-registered
    POSITIVE gradient. The rule tests sign and significance, not monotonicity:

      supported                       rho > 0, permutation p < 0.05, slope CI above 0
      not supported, significant in the opposite direction
                                      rho < 0, permutation p < 0.05, slope CI below 0
      not clearly supported           everything else, including a p that is not finite
    """
    p = r["rho_perm_p"]
    if not np.isfinite(p) or p >= 0.05:
        return "not clearly supported"
    if r["spearman_rho"] > 0 and r["slope_ci_lo"] > 0:
        return "supported"
    if r["spearman_rho"] < 0 and r["slope_ci_hi"] < 0:
        return "not supported, significant in the opposite direction"
    return "not clearly supported"


def _print_dose_response_summary(df_assoc: pd.DataFrame, say) -> None:
    """The SQ1 dose-response summary block."""
    # ---- SQ1 dose-response summary ----
    say(f"\n{'=' * 78}")
    say("SQ1 DOSE-RESPONSE SUMMARY -- does each coverage response rise with FIAR?")
    say(f"{'=' * 78}")
    for fiar_definition in FIAR_DEFINITIONS:
        for outcome in OUTCOMES:
            head_sample = "full" if outcome == CER_OUTCOME else "survivors"
            sub = df_assoc[(df_assoc["sample"] == head_sample) &
                           (df_assoc["fiar_definition"] == fiar_definition) &
                           (df_assoc["outcome"] == outcome)]
            for scope in RESPONSE_SCOPES:
                r = sub[sub["scope"] == scope]
                if r.empty:
                    continue
                r = r.iloc[0]
                verdict = _gradient_verdict(r)
                say(f"  [{fiar_definition} | {outcome:<3} | {scope:<8}] "
                    f"rho={r['spearman_rho']:+.3f} (p={r['rho_perm_p']:.3f}), "
                    f"slope/pp={r['slope_per_pp_fiar']:+.4f} (CI excludes 0: "
                    f"{'yes' if r['slope_ci_lo'] > 0 or r['slope_ci_hi'] < 0 else 'no'}) "
                    f"-> positive gradient: {verdict}.")
    say(f"\n  Associational only (FIAR embeds income, which affects coverage decisions directly). "
        f"Confounder-adjusted slopes and the burden-THRESHOLD (kink) test: 10_SQ2_threshold.py.")
    say(f"{'=' * 78}")


def run_dose_response(proc_dir: str, verbose: bool = True) -> None:
    """
    Part 2 driver: build the FIAR x response link panel, then for each outcome x
    FIAR definition x scope compute the dose-response gradient (Step 6) and the
    rank/slope/semi-elasticity association (Step 7), write the four result files, and print
    the SQ1 dose-response summary. The per-outcome dose-response FIGURES are drawn
    separately by 13_figures.py from fiar_response_gradient.csv.
    National only (RESPONSE_SCOPES); any state-level cut belongs to the
    appendix case studies (14_casestudies.py).

    *verbose* controls console output ONLY: the computation, the four file writes and
    the return value are identical either way. When False (used by 14_casestudies.py, which reuses
    this estimator on its own state-level subsamples and renders its own compact
    summary from the written CSVs) every progress/summary line is suppressed so the
    reused machinery does not inject a second standalone SQ1 report into the case-study output.
    """
    def say(*args: object, **kwargs: object) -> None:
        """print() gated on *verbose*; keeps the estimator itself untouched."""
        if verbose:
            print(*args, **kwargs)

    say(f"\n{'=' * 70}")
    say("PART 2 — FIAR x coverage-response link (SQ1 dose-response premise)")
    say(f"{'=' * 70}")
    say(f"  Outcomes: {', '.join(OUTCOMES)}  |  FIAR definitions: {', '.join(FIAR_DEFINITIONS)}  "
        f"|  scopes: {', '.join(RESPONSE_SCOPES)}")

    panel = _dose_response_panel(proc_dir, say, verbose)
    all_gradient_rows, all_assoc_rows, all_diag_rows, all_diag_obs = (
        _dose_response_estimates(panel, say))

    df_gradient = pd.concat(all_gradient_rows, ignore_index=True) if all_gradient_rows else pd.DataFrame()
    df_assoc = pd.DataFrame(all_assoc_rows)
    res_dir = _write_response_tables(df_gradient, df_assoc, say)
    _write_slope_diagnostics(all_diag_rows, all_diag_obs, res_dir, say)
    _print_dose_response_summary(df_assoc, say)


# =============================================================
# MAIN
# =============================================================

def write_manifest(base_dir: str, inputs: list[core_io.StageInput],
                   outputs: list[str], runtime_s: float,
                   git: dict[str, object],
                   stale: list[dict[str, object]],
                   declared: list[dict[str, object]],
                   run_root: "str | None" = None) -> str:
    """This run's provenance record. Built by core_io.stage_manifest, so the
    fixed part — environment, git, per-input SHA-256, outputs, seed — has the
    same shape here as in every other stage's manifest. Written under
    *run_root* (PASS-1; *base_dir* when omitted)."""
    path = os.path.join(run_root or base_dir, OUT_MANIFEST)
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="09c_FIAR_response_link.py",
        base_dir=base_dir,
        input_paths=[i.path for i in inputs],
        outputs=outputs,
        runtime_seconds=runtime_s,
        git=git,
        seed=RANDOM_SEED,
        stale_inputs=stale,
        extra={
            "role": "SQ1 dose-response premise",
            "states_hypothesis_verdict": False,
            "scope": RESPONSE_SCOPES,
            "income_basis": ANALYSIS_INCOME_BASIS,
            "declared_inputs": declared,
            **core_io.primary_reads_extra([i.path for i in inputs]),   # PASS-1
            # What ONE counted record is. Every SQ1 manifest carries this:
            # n_policies keeps its name across the counting-unit correction, so a
            # manifest without this block cannot tell a reader whether its counts
            # are policies in force or policy terms. Read from 07's own helpers,
            # never restated.
            "counting_unit": {
                "in_force_mode": IN_FORCE_MODE,
                "snapshot_month_day": IN_FORCE_SNAPSHOT_MONTH_DAY,
                "exclude_cancelled_at_snapshot": EXCLUDE_CANCELLED_AT_SNAPSHOT,
                "resolved_snapshot_date": {
                    str(y): _MATCH.in_force_snapshot_date(y) for y in YEARS},
                "label": {str(y): _MATCH.counting_unit_label(y) for y in YEARS},
                "defined_in": "07_acs_nfip_match.in_force_predicate",
            },
            "estimand": {
                "outcomes": OUTCOMES,
                "fiar_definitions": [FIAR_DEFINITION_COL[d] for d in FIAR_DEFINITIONS],
                "baseline_year": BASELINE_YEAR,
                "outcome_years": list(OUTCOME_YEARS),
                "bins": N_BINS,
                "bootstrap_unit": "county (complete 5-digit FIPS blocks)",
                "bootstrap_draws": N_BOOT,
                "permutation_draws": N_PERM,
            },
            "interpretation_guard": (
                "associational only: FIAR embeds income, which affects coverage "
                "decisions directly. Confounder-adjusted slopes and the burden "
                "THRESHOLD test are 10_SQ2_threshold.py's, not this file's."),
        },
    )
    return core_io.write_manifest(path, manifest, base_dir)


def main(allow_dirty: bool = False, force: bool = False) -> None:
    """Build the FIAR x response link panel and write the gradient and
    association tables. Orchestration only."""
    # PASS-1 (R3, 2026-09-30): this stage is in the 2024->2025 pass chain; it
    # writes under RUN_ROOT (the primary tree on the primary pass).
    started = time.time()
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)

    # A7: outputs that correspond to no commit cannot support a reproducibility
    # claim. Checked before any work is done.
    git = core_io.require_clean_working_tree(base_dir, allow_dirty,
                                             "09c_FIAR_response_link.py")

    # Every declared input must exist, and none may be superseded by something it
    # was derived from. Both checked before any work is done, and both name the
    # script to re-run rather than only the offending path.
    inputs = stage_inputs(base_dir, RUN_ROOT)
    declared = core_io.validate_inputs(inputs, base_dir)
    stale = core_io.assert_inputs_not_stale(inputs, base_dir, force,
                                            "09c_FIAR_response_link.py")

    print("Script started.")
    run_dose_response(proc_dir)

    # The result tables live under RESPONSE_RESULTS_SUBDIR, not beside the
    # intermediates; declared_outputs lists every written file from the same
    # constants the write sites use, so the manifest cannot drift from them.
    outputs = declared_outputs(base_dir, RUN_ROOT)
    manifest_rel = write_manifest(base_dir, inputs, outputs,
                                  time.time() - started, git, stale, declared,
                                  run_root=RUN_ROOT)
    print(f"\n  Manifest: {manifest_rel}")
    print(f"  Log:      {LOG_PATH.replace(os.sep, '/')}")
    print("\nScript finished.")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. Outputs "
                              "from such a run correspond to no commit and must not be "
                              "cited as reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than something "
                              "it was derived from. The manifest records which.")
    _args = _parser.parse_args()
    ALLOW_DIRTY = _args.allow_dirty
    FORCE_STALE = _args.force

    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
