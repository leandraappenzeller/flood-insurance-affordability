"""
11_SQ3_statecomparison.PY — SQ3: STATE cross-geography comparison of the affordability burden
==========================================================================
SUBQUESTION 3
-------------
Does the flood-insurance affordability burden differ SYSTEMATICALLY across
geographies — between a high-burden case state and one or more low-burden
comparison states (FL vs AZ and IL by default), and between coastal and inland
states — rather than being uniform nationally?

SQ3 has TWO geographic cuts, split across two files so the (fast) STATE cut can
be run without paying for the (heavy) coastal/inland cut:

  * THIS FILE — the STATE COMPARISON (FL vs AZ and IL by default; the case state
    and the comparison-state list are set by the STATE_HIGH / COMPARISON_LOW_STATES
    config block near the top — edit those and the whole comparison re-targets a
    different case and/or set of comparison states).
  * 11_SQ3_coastal_inland.py — the COASTAL vs INLAND cut. It imports THIS module
    and reuses its shared infrastructure (constants, loaders, the coastal helpers,
    the SQ1/SQ2 primitives), so the two files never duplicate machinery. Run it
    separately when the coastal/inland results are needed.

SUBSTANTIVE ORDER (console, result files, and final summary all follow it)
--------------------------------------------------------------------------
  1. FLOOD-RISK PROFILE — the FEMA-NRI flood-RISK profile of the compared states
     (EAL total + national rank, per-tract EAL + rank, coastal flag) as the
     physical-hazard backdrop that motivates the pairing BEFORE any insurance
     ratio enters.
  2. FIAR (Flood Insurance Affordability Ratio) — state FIAR levels, the two
     states' positions in the national FIAR distribution, and the 51-unit FIAR-
     vs-FEMA-flood-risk correlation (H2). Migrated from the old 07_fiar.py.
  3. COVERAGE-RESPONSE INDICATORS — the dynamic coverage-erosion indicators
     (CER/CDI/DII/CTU) in two cuts: (3.2) the direct FL-vs-AZ contrast of the
     indicators themselves (county-as-unit test, reusing 10_SQ2_indicators.py's
     primitives), then (3.3) the FIAR dose-response gradient (09_SQ1_national.py's
     FIAR x coverage-response link) run on the FL and AZ subsamples.
  4. FIAR THRESHOLD ANALYSIS — the SQ2 Hansen (2000) burden-threshold estimator
     from 10_SQ2_threshold.py, run on the FL and AZ subsamples (one full Hansen
     fit per state — own tau_hat, CI, existence test, H3 slope verdict).

Section 2 reads the SHARED FIAR tract file written by 09_SQ1_national.py and is
purely a re-slicing of it by geography. Section 3 re-slices the harmonised
dynamic-indicator panel (dyn_panel_tract.parquet from 10_SQ2_indicators.py) and,
for the dose-response cut, reuses the SQ1 estimator. Section 4 reuses the SQ2
Hansen estimator at FL/AZ scope.

REPORTING ARCHITECTURE
----------------------
Computation is separated from reporting. The compute_*_results() functions return
structured results (dict[str, pd.DataFrame]) and print nothing; the print_*_section()
functions render them. Visible console verbosity is controlled by REPORT_MODE
("summary" | "full" | "debug"); full technical detail always goes to a detailed log
file and to the machine-readable CSVs. The reused SQ1/SQ2 modules never inject their
own standalone reports into the SQ3 console: the dose-response reuse is silenced via
09_SQ1_national.run_dose_response(verbose=...), and the heavier SQ2 threshold pipeline
(10_SQ2_threshold.main(), ~3,300 lines with no compute-only entry point) has its
console output redirected into the detailed log file.

SCOPE NOTE
----------
Section 4 does NOT re-implement the Hansen estimator: it imports 10_SQ2_threshold.py
and re-runs that module's pipeline with the scope config flipped to
REPORT_SCOPES / ANALYSIS_STATES = COMPARISON_STATES (the case state + every
comparison state, e.g. ["FL","AZ","IL"]), so each state's threshold is the identical
estimator on that state's subsample. Every output path is redirected onto a
*_flaz name (and figures into an output/figures/sq3_flaz/ subfolder) so the national
SQ2 artifacts are never overwritten.

INPUT
-----
  data/processed/fiar_tract_B19013_{YEAR}.parquet      (09_SQ1_national.py) — the SHARED
                                                per-tract FIAR file (propertyState,
                                                FIAR_median, n_policies, ...)
  data/processed/dyn_panel_tract.parquet        (10_SQ2_indicators.py) — the
                                                harmonised dynamic-indicator panel
  data/raw/NRI_Table_CensusTracts.csv           FEMA National Risk Index, Census
                                                Tract table (manual download; see
                                                08_NRI.py for the source URL)

OUTPUT
------
  Canonical machine-readable files (names carry the comparison slug "flazil"/"fl_az_il",
  built from the FULL comparison set — case + every comparison state — and re-slug
  automatically when STATE_HIGH / COMPARISON_LOW_STATES change):
    data/processed/sq3_flazil_flood_risk_profile.csv    (section 1)
    data/processed/fiar_h2_state_rank_summary.csv       (section 2)
    data/processed/fiar_h2_fl_az_il_rank_test.csv       (section 2)
    data/processed/fiar_h2_state_rank_eal_corr.csv      (section 2)
    data/processed/fiar_response_gradient_flazil.csv    (section 3)
    data/processed/fiar_response_association_flazil.csv (section 3)
    data/processed/dyn_fl_az_il.csv                     (section 3)
    data/processed/threshold_*_flazil*.csv/.parquet     (section 4, by 10_SQ2_threshold)
    output/figures/sq3_flazil/*.png / .pdf              (section 4 LR figures)

  Organised SQ3 reporting layer (additional, human-oriented; see SQ3_RESULT_SUBDIR):
    output/sq3/fl_az_il/01_flood_risk_profile.csv
    output/sq3/fl_az_il/02_fiar_levels.csv
    output/sq3/fl_az_il/02_fiar_percentile_comparison.csv
    output/sq3/fl_az_il/02_fiar_risk_correlation.csv
    output/sq3/fl_az_il/03_indicator_comparison.csv
    output/sq3/fl_az_il/03_fiar_indicator_association.csv
    output/sq3/fl_az_il/04_threshold_primary.csv
    output/sq3/fl_az_il/04_threshold_secondary.csv
    output/sq3/fl_az_il/04_threshold_robustness.csv
    output/sq3/fl_az_il/sq3_fl_az_il_summary.txt
    output/sq3/fl_az_il/sq3_fl_az_il_detailed.log

Run order: 07 → 09 (writes fiar_tract) → 10_SQ2_indicators (writes dyn panel) →
10_SQ2_threshold → 11_SQ3_statecomparison (state) → 11_SQ3_coastal_inland.
"""

# %%
# =============================================================
# SETUP
# =============================================================
import argparse
import sys
import os
import io
import shutil
import logging
import contextlib
import importlib.util
import time
from pathlib import Path

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))   # for sibling modules
from config import YEARS, PROCESSED_DATA_DIR, RAW_DATA_DIR

import numpy as np
import pandas as pd
import duckdb

# The neutral provenance layer — files, hashes, git, console; nothing about SQ1.
import core_io

# --- reuse shared functions from the numbered sibling scripts (importlib, since
#     "09_SQ1_national" is not a valid import identifier) ---
_SRC_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_sibling(filename: str, alias: str):
    """Import a numbered sibling module by file path and return the module."""
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC_DIR, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# The SQ1 dose-response estimator moved out of 09_SQ1_national.py into its own
# file on 2026-07-27 (09c_FIAR_response_link.py); the estimator, its constants and
# its output schemas are unchanged, so section 3.3 reuses it exactly as before —
# only the module it is loaded from changed.
_SQ1 = _load_sibling("09c_FIAR_response_link.py", "_sq1_response_link")

# The weighted-quantile implementation is the single canonical one in sq1_core.py
# (a plain, side-effect-free module), shared by 09/09b/09c and here. Equal tract
# weighting is the same function called with unit weights.
#
# TODO(author decision): this is the ONE place where an SQ3 stage imports the SQ1
# library, and it is the only symbol it takes from it (weighted_quantiles). The
# layering rule states that only SQ1 stages import sq1_core, so this import
# breaks it. Three ways out, none of which may be taken without the author:
#   (a) leave it as-is and accept SQ3 -> SQ1 coupling for one pure function;
#   (b) move weighted_quantiles into a neutral statistics module that both SQ1
#       and SQ3 import — an extraction of a STATISTICAL helper, deliberately not
#       done here because the brief that introduced core_io.py forbids it;
#   (c) give SQ3 its own copy — rejected on sight: two copies of a weighted
#       quantile are exactly the drift sq1_core.py was created to end.
import sq1_core as _core
policy_weighted_quantiles = _core.weighted_quantiles

# 10_SQ2_indicators.py computes the national dynamic coverage-erosion indicators and writes
# the harmonised tract panel (dyn_panel_tract.parquet). The FL-vs-AZ CONTRAST of those
# indicators (section 3.2) is a comparison, so it lives here in SQ3 (SQ2 is national-only);
# the coastal-vs-inland contrast is in 11_SQ3_coastal_inland.py. We reuse SQ2's own rollup /
# bootstrap primitives so the numbers match the national machinery exactly (same pattern as
# policy_weighted_quantiles above). 11b imports these same bindings from this module.
_IND = _load_sibling("10_SQ2_indicators.py", "_sq2_indicators")
_ind_rollup_cache        = _IND._rollup_cache
_ind_state_county_boot   = _IND._state_county_bootstrap
_ind_cluster_boot_ci     = _IND._cluster_bootstrap_ci
_ind_holm_pvalues        = _IND._holm_pvalues
_ind_mwu_normal_approx   = _IND._mwu_normal_approx   # NaN-filtering variant the dynamic tests need
_ind_print_comparison    = _IND._print_comparison
_IND_INDICATORS          = _IND._INDICATORS
_IND_INDICATOR_META      = _IND.INDICATOR_META       # (code -> (name, one-line meaning)); + = adverse / erosion

# =============================================================
# CONSTANTS
# =============================================================
RANDOM_SEED: int = 42      # [~] freely adjustable -- affects bootstrap draws, not point estimates

# The 51 standard analysis units (50 states + the District of Columbia), same universe
# as every other script in this project. US territories (AS/GU/MP/PR/VI) are excluded.
US_STATES_AND_DC: list[str] = [
    "AK", "AL", "AR", "AZ", "CA", "CO", "CT", "DC", "DE", "FL", "GA", "HI", "IA",
    "ID", "IL", "IN", "KS", "KY", "LA", "MA", "MD", "ME", "MI", "MN", "MO", "MS",
    "MT", "NC", "ND", "NE", "NH", "NJ", "NM", "NV", "NY", "OH", "OK", "OR", "PA",
    "RI", "SC", "SD", "TN", "TX", "UT", "VA", "VT", "WA", "WI", "WV", "WY",
]

# Human-readable description of the reference universe, reused wherever the ranks /
# correlation report their denominator. "50 states plus the District of Columbia,
# 51 units in total" -- NOT "51 states + DC" (DC is not a 51st state).
REFERENCE_UNIVERSE_LABEL: str = "50 states plus the District of Columbia, 51 units in total"

# Census STATEFIPS of the five US territories excluded everywhere in this project.
TERRITORY_STATE_FIPS: set[str] = {"60", "66", "69", "72", "78"}   # [-] Census definitions -- do not edit

# Canonical Census 2-digit STATEFIPS for every analysis-state abbreviation (50
# states + DC). Used where a comparison is keyed on state_fips rather than the
# abbreviation (the dynamic-indicator panel in section 3.2). [-] Census
# definitions -- do not edit.
STATE_ABBR_TO_FIPS: dict[str, str] = {
    "AL": "01", "AK": "02", "AZ": "04", "AR": "05", "CA": "06", "CO": "08",
    "CT": "09", "DE": "10", "DC": "11", "FL": "12", "GA": "13", "HI": "15",
    "ID": "16", "IL": "17", "IN": "18", "IA": "19", "KS": "20", "KY": "21",
    "LA": "22", "ME": "23", "MD": "24", "MA": "25", "MI": "26", "MN": "27",
    "MS": "28", "MO": "29", "MT": "30", "NE": "31", "NV": "32", "NH": "33",
    "NJ": "34", "NM": "35", "NY": "36", "NC": "37", "ND": "38", "OH": "39",
    "OK": "40", "OR": "41", "PA": "42", "RI": "44", "SC": "45", "SD": "46",
    "TN": "47", "TX": "48", "UT": "49", "VT": "50", "VA": "51", "WA": "53",
    "WV": "54", "WI": "55", "WY": "56",
}

# The project's canonical "NRI Flood Risk Indicator" = CFLD + IFLD (coastal +
# inland; same margins as 08_NRI.py's FLOOD_EALT). HRCN is excluded (NRI models it
# as a wind hazard) and TSUN is excluded from the primary indicator (its modelled
# losses cover only ten Pacific states, so national zeros are a coverage gap, not
# absence of hazard). The tsunami-robustness variant (CFLD+IFLD+TSUN) is used only
# by 11b_SQ3_robustness.py, which calls load_fema_nri_state_eal with those margins.
NRI_FLOOD_HAZARD_PREFIXES: list[str] = ["CFLD", "IFLD"]
NRI_FLOOD_TSUN_ROBUST_PREFIXES: list[str] = ["CFLD", "IFLD", "TSUN"]
NRI_CSV_FILENAME = "NRI_Table_CensusTracts.csv"

# =============================================================
# STATE-COMPARISON CONFIG  ← change these to compare a different set
# =============================================================
# The comparison contrasts ONE high-burden ("case") state against ONE OR MORE
# low-burden ("comparison") states. Edit STATE_HIGH / COMPARISON_LOW_STATES and the
# whole analysis adapts automatically — the flood-risk profile opener (1), the
# section-2 rank-gap tests (one FL-vs-each-comparison test), the section-3 dynamic-
# indicator + dose-response contrasts, and the section-4 Hansen threshold re-run
# (one fit per state). Every state must be a distinct member of US_STATES_AND_DC,
# and STATE_HIGH must not also appear in COMPARISON_LOW_STATES.
#
# STATE_HIGH is also the PRIMARY scope: it drives the imposed-tau extras in
# section 4 (CDI/DII imposition, HBS, income-tercile, external comparison). The
# labels "case"/"comparison" are neutral: they encode the sampling design (which
# state motivated the pairing), NOT a pre-judged FIAR result — the burden ordering
# is an OUTPUT of section 2, not an assumption of section 1.
#
# The FIRST comparison state (COMPARISON_LOW_STATES[0], exposed as STATE_LOW) is the
# PRIMARY comparison state: it defines the output-file pair slug (_PAIR_SLUG) and the
# legacy (unsuffixed) rank-gap columns that backward-compatible downstream readers
# (11b_SQ3_robustness.py, 13_figures.py) key on. Any additional comparison state is
# added as extra rows/columns within the SAME output files, so those file names never
# change.
#
# The physical output filenames keep the fixed "*_flaz" / "sq3_flaz" stems (they
# identify "the SQ3 state-comparison outputs" and keep run-order/figure wiring
# stable); only their CONTENTS follow the states configured here.
STATE_HIGH: str = "FL"                        # case state (also PRIMARY scope)
COMPARISON_LOW_STATES: list[str] = ["AZ", "IL"]   # comparison state(s); [0] is primary
STATE_LOW:  str = COMPARISON_LOW_STATES[0]    # primary comparison state (defines the slug)
COMPARISON_STATES: list[str] = [STATE_HIGH, *COMPARISON_LOW_STATES]

# Neutral role label per state, for headings that must not prejudge the FIAR result.
STATE_ROLE_LABEL: dict[str, str] = {
    STATE_HIGH: "case state",
    **{s: "comparison state" for s in COMPARISON_LOW_STATES},
}

# Comparison slug woven into every output filename so each artifact self-documents
# which states it covers. Built from the FULL comparison set (case + every comparison
# state), NOT just a pair, so adding a state re-slugs every output name to match.
# Two forms are kept: _PAIR_SLUG is compact ("flazil"; the figure subdir + the
# threshold/dose stems) and _PAIR_SLUG_US is underscored ("fl_az_il"; the loose
# rank/dyn CSVs and the output/sq3/<slug>/ report folder). At FL + AZ + IL these are
# "flazil" / "fl_az_il"; change STATE_HIGH / COMPARISON_LOW_STATES and every output
# name re-slugs (e.g. FL + TX -> "fltx" / "fl_tx").
_PAIR_SLUG:    str = "".join(COMPARISON_STATES).lower()       # "flazil"
_PAIR_SLUG_US: str = "_".join(COMPARISON_STATES).lower()      # "fl_az_il"

# Filenames (relative to PROCESSED_DATA_DIR)
FIAR_TRACT_FILENAME_TMPL = "fiar_tract_B19013_{year}.parquet"
STATE_FLOOD_PROFILE_FILENAME = f"sq3_{_PAIR_SLUG}_flood_risk_profile.csv"   # section 1 (NRI flood risk)
FIAR_H2_STATE_RANK_FILENAME = "fiar_h2_state_rank_summary.csv"
FIAR_H2_FLAZ_TEST_FILENAME = f"fiar_h2_{_PAIR_SLUG_US}_rank_test.csv"
FIAR_H2_CORR_FILENAME = "fiar_h2_state_rank_eal_corr.csv"
# Dynamic coverage-erosion indicator contrast (section 3.2). The harmonised panel is
# written by 10_SQ2_indicators.py; the contrast re-slices it by geography.
DYN_PANEL_FILENAME = "dyn_panel_tract.parquet"
DYN_FLAZ_FILENAME  = f"dyn_{_PAIR_SLUG_US}.csv"   # pair-slugged (see _PAIR_SLUG_US)

# Organised, human-oriented SQ3 reporting layer (additional to the canonical
# data/processed files). Relative to the project base dir.
ANALYSIS_NAME: str = "SQ3 state comparison — flood risk, FIAR, indicators, threshold"

# The provenance record. It sits beside this stage's own result directory rather
# than under output/tables/, because that is where every other SQ3 artefact
# already lives; moving the tree is out of scope for the pass that added this.
OUT_MANIFEST: str = os.path.join("output", "sq3", _PAIR_SLUG_US,
                                 "sq3_statecomparison_manifest.json")

# Set from the CLI in __main__; read by main().
ALLOW_DIRTY: bool = False
FORCE_STALE: bool = False

SQ3_RESULT_SUBDIR: str = os.path.join("output", "sq3", _PAIR_SLUG_US)
SQ3_SUMMARY_FILENAME: str = f"sq3_{_PAIR_SLUG_US}_summary.txt"
SQ3_DETAILED_LOG_FILENAME: str = f"sq3_{_PAIR_SLUG_US}_detailed.log"


def _validate_comparison_states() -> None:
    """Fail fast if the state-comparison config names an unknown or duplicated state."""
    if not COMPARISON_LOW_STATES:
        raise ValueError(
            "State-comparison config: COMPARISON_LOW_STATES must name at least one "
            "comparison state."
        )
    unknown = [s for s in COMPARISON_STATES if s not in US_STATES_AND_DC]
    if unknown:
        raise ValueError(
            f"State-comparison config: {unknown} not in US_STATES_AND_DC (50 states + DC). "
            f"Set STATE_HIGH / COMPARISON_LOW_STATES to valid analysis-state abbreviations."
        )
    if STATE_HIGH in COMPARISON_LOW_STATES:
        raise ValueError(
            f"State-comparison config: STATE_HIGH ({STATE_HIGH!r}) must not also be a "
            f"comparison state (COMPARISON_LOW_STATES={COMPARISON_LOW_STATES!r})."
        )
    dups = sorted({s for s in COMPARISON_LOW_STATES if COMPARISON_LOW_STATES.count(s) > 1})
    if dups:
        raise ValueError(
            f"State-comparison config: duplicated comparison state(s) {dups} in "
            f"COMPARISON_LOW_STATES={COMPARISON_LOW_STATES!r}."
        )


_validate_comparison_states()


# %%
# =============================================================
# REPORTING INFRASTRUCTURE  (headings, formatting, logging, significance helpers)
# =============================================================
# One consistent hierarchy for the whole SQ3 console output:
#   level 1  main section        print_section(number, title)
#   level 2  numbered subsection  print_subsection("2.1", title)
#   level 3  key result / note    print_key_result(text) / print_note(text)
# No decorative "PART", "Step", "#"-block or "Extension" headings leak in from the
# reused modules — their standalone reports are redirected to the detailed log.

REPORT_WIDTH: int = 88
SIGNIFICANCE_ALPHA: float = 0.05

# Console verbosity. "summary" = thesis-relevant headline results only; "full" =
# headline plus secondary results and robustness summaries; "debug" = every
# diagnostic, attrition table and intermediate value (and the reused modules print
# to the console instead of only to the log file). The detailed log file and the
# machine-readable CSVs always contain the full detail regardless of this setting.
REPORT_MODE: str = "summary"
_VALID_REPORT_MODES: frozenset[str] = frozenset({"summary", "full", "debug"})

# Module logger. Handlers are attached in _configure_logging() (called by main());
# at import time the module stays silent so importing it for tests has no side effects.
log = logging.getLogger("sq3_statecomparison")


def _validate_report_mode() -> None:
    """Fail clearly for an unsupported REPORT_MODE."""
    if REPORT_MODE not in _VALID_REPORT_MODES:
        raise ValueError(
            f"REPORT_MODE={REPORT_MODE!r} is not supported; "
            f"choose one of {sorted(_VALID_REPORT_MODES)}."
        )


def is_full_report() -> bool:
    """True when secondary results and robustness summaries should be shown."""
    return REPORT_MODE in {"full", "debug"}


def is_debug_report() -> bool:
    """True when all diagnostics are shown and the reused modules print to console."""
    return REPORT_MODE == "debug"


def _force_utf8_stdout() -> None:
    """
    Make console output UTF-8 with lossy fallback, so the report never crashes on a
    non-cp1252 glyph (e.g. a Greek letter or math symbol) on a Windows console and
    stays consistent with the UTF-8 summary file the tee writes. Best-effort: silently
    left as-is if the stream does not support reconfiguration.
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass


def _configure_logging(log_path: Path) -> None:
    """
    Route detailed diagnostics to *log_path* (DEBUG and up). A console handler is
    added only in debug mode; in summary/full mode the console stays reserved for
    the thesis-relevant print_* output and the log file carries everything else.
    Idempotent: re-imports/re-runs do not stack duplicate handlers.
    """
    log.setLevel(logging.DEBUG)
    for h in list(log.handlers):
        log.removeHandler(h)
        h.close()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    fh = logging.FileHandler(log_path, mode="w", encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(message)s"))
    log.addHandler(fh)
    if is_debug_report():
        ch = logging.StreamHandler()
        ch.setLevel(logging.DEBUG)
        ch.setFormatter(logging.Formatter("[log] %(levelname)s %(message)s"))
        log.addHandler(ch)
    log.propagate = False


# ---- heading helpers -------------------------------------------------------

def print_report_title(title: str) -> None:
    """Level-0 banner at the very top of the SQ3 report."""
    print("\n" + "=" * REPORT_WIDTH)
    print(title.upper().center(REPORT_WIDTH))
    print("=" * REPORT_WIDTH)


def print_section(number: int, title: str) -> None:
    """Level-1 heading: one of the four numbered top-level sections."""
    print("\n" + "=" * REPORT_WIDTH)
    print(f"{number}. {title.upper()}")
    print("=" * REPORT_WIDTH)


def print_subsection(number: str, title: str) -> None:
    """Level-2 heading: a numbered subsection such as '2.1'."""
    print(f"\n{number}  {title}")
    print("-" * REPORT_WIDTH)


def print_key_result(text: str) -> None:
    """Level-3: the single headline takeaway that closes a section."""
    print(f"\n  Key result: {text}")


def print_note(text: str) -> None:
    """Level-3: a short clarifying note."""
    print(f"  Note: {text}")


def print_plain_block(title: str, lines: list[str]) -> None:
    """A small labelled block of plain-language conclusion lines (level 3)."""
    print(f"\n  {title}")
    for ln in lines:
        print(f"    {ln}")


# ---- value formatting ------------------------------------------------------

def fmt_dollar(value: float) -> str:
    """Whole-dollar-per-year, thousands-separated (e.g. $2,982,705,060/yr)."""
    if not np.isfinite(value):
        return "n/a"
    return f"${value:,.0f}/yr"


def fmt_rank(rank: "float | int", n_ref: "float | int") -> str:
    """A national rank as 'r/n' (e.g. 3/51)."""
    if not np.isfinite(rank) or not np.isfinite(n_ref):
        return "n/a"
    return f"{int(rank)}/{int(n_ref)}"


def fmt_ratio_pct(ratio: float, decimals: int = 2) -> str:
    """
    A FIAR ratio (or a Hansen tau on the FIAR scale) shown as a human-readable
    percentage: 0.0089 -> '0.89%'. The raw decimal is what stays in the machine-
    readable CSVs; only the console/summary presentation is rescaled.
    """
    if not np.isfinite(ratio):
        return "n/a"
    return f"{ratio * 100.0:.{decimals}f}%"


def fmt_signed(value: float, decimals: int = 3) -> str:
    """Signed fixed-point (e.g. +0.038, -1.053); 'n/a' for non-finite."""
    if not np.isfinite(value):
        return "n/a"
    return f"{value:+.{decimals}f}"


def fmt_ci(lo: float, hi: float, decimals: int = 3) -> str:
    """A 95% CI as '[lo, hi]'."""
    if not (np.isfinite(lo) and np.isfinite(hi)):
        return "[n/a]"
    return f"[{lo:+.{decimals}f}, {hi:+.{decimals}f}]"


def fmt_p(p: float) -> str:
    """A p-value at 4 decimals, 'n/a' for non-finite. A positive p smaller than the
    4-decimal grid is shown as '<0.0001' rather than a misleading '0.0000'."""
    if not np.isfinite(p):
        return "n/a"
    if 0.0 <= p < 1e-4:
        return "<0.0001"
    return f"{p:.4f}"


def _print_table(rows: list[list[str]], headers: list[str], indent: int = 2) -> None:
    """
    Render a compact left/right-aligned text table. First column left-aligned,
    the rest right-aligned (numbers). Keeps all tabular output in one place so the
    section renderers never re-implement column widths.
    """
    cols = [headers] + rows
    widths = [max(len(str(r[i])) for r in cols) for i in range(len(headers))]
    pad = " " * indent

    def render(cells: list[str]) -> str:
        out = [str(cells[0]).ljust(widths[0])]
        out += [str(cells[i]).rjust(widths[i]) for i in range(1, len(cells))]
        return pad + "  ".join(out)

    print(render(headers))
    print(pad + "  ".join("-" * w for w in widths))
    for r in rows:
        print(render(r))


# ---- significance / conclusion helpers ------------------------------------

def significance_label(p_value: float, alpha: float = SIGNIFICANCE_ALPHA) -> str:
    """'significant' / 'not significant' / 'n/a', at the given alpha."""
    if not np.isfinite(p_value):
        return "n/a"
    return "significant" if p_value < alpha else "not significant"


def significant_yes_no(p_value: float, alpha: float = SIGNIFICANCE_ALPHA) -> str:
    """'Yes' / 'No' / 'n/a' for a Significant? column."""
    if not np.isfinite(p_value):
        return "n/a"
    return "Yes" if p_value < alpha else "No"


def ci_excludes_zero(ci_low: float, ci_high: float) -> bool:
    """True iff a 95% CI lies strictly on one side of zero."""
    return bool(np.isfinite(ci_low) and np.isfinite(ci_high) and (ci_low > 0 or ci_high < 0))


def threshold_existence_conclusion(p_value: float, alpha: float = SIGNIFICANCE_ALPHA) -> str:
    """'Yes' / 'No' / 'not assessed' for the structural-threshold existence test."""
    if not np.isfinite(p_value):
        return "not assessed"
    return "Yes" if p_value < alpha else "No"


def protective_one_sided_p(p_one_sided_adverse: float) -> float:
    """
    One-sided p-value for the OPPOSITE (protective) alternative — i.e. that the
    FIAR-CER slope is significantly LESS adverse above the threshold than below —
    given the pre-registered adverse-direction one-sided p. For a continuous test
    statistic the two one-sided tails partition the probability mass, so
    p_protective = 1 - p_adverse (equivalently p_two_sided/2 when beta_diff < 0).
    NaN in -> NaN out.
    """
    if not np.isfinite(p_one_sided_adverse):
        return float("nan")
    return 1.0 - p_one_sided_adverse


# ---- output-file manifest --------------------------------------------------

class OutputManifest:
    """
    Collects every 'saved' path so a single OUTPUT FILES block can list them at the
    end, instead of scattering 'Saved ...' lines through the report. add() also logs
    the save at INFO level to the detailed log.

    NOT a provenance manifest, despite the name: it holds paths only — no digest,
    no git state, no environment — and cannot tie an artefact to a commit. The
    provenance record is the JSON that main() writes through core_io at
    OUT_MANIFEST; this class supplies its `outputs` list.
    """

    def __init__(self, base_dir: str) -> None:
        self._base = base_dir
        self._items: list[tuple[str, str]] = []

    def add(self, label: str, path: "str | Path") -> str:
        p = str(path)
        self._items.append((label, p))
        log.info("saved %s -> %s", label, p)
        return p

    def rel_items(self) -> list[tuple[str, str]]:
        out = []
        for label, p in self._items:
            try:
                rel = os.path.relpath(p, self._base)
            except ValueError:
                rel = p
            out.append((label, rel))
        return out


# ---- stdout redirection for reused modules (compatibility shim) ------------

class _Tee(io.TextIOBase):
    """Writes to two text streams at once (console + summary file)."""

    def __init__(self, *streams: io.TextIOBase) -> None:
        self._streams = streams

    def write(self, data: str) -> int:  # type: ignore[override]
        for s in self._streams:
            s.write(data)
        return len(data)

    def flush(self) -> None:  # type: ignore[override]
        for s in self._streams:
            s.flush()


@contextlib.contextmanager
def _tee_stdout_to(path: Path):
    """Duplicate everything printed inside the block to *path* as well as the console."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        old = sys.stdout
        sys.stdout = _Tee(old, fh)
        try:
            yield
        finally:
            sys.stdout = old


def _run_reused_quietly(func, log_path: Path, banner: str) -> None:
    """
    Run *func* (a reused-module driver that prints its own full standalone report)
    with its console output captured and re-emitted to the detailed log, so it never
    leaks a second analysis title / "PART"/"Step" headings into the SQ3 console. In
    debug mode the output is left on the console instead.

    The output is captured to an in-memory buffer and forwarded through the module
    logger (rather than opened as a second handle on the already-open log file), so
    the single logging FileHandler stays the sole writer to *log_path*.

    This is the documented compatibility path for 10_SQ2_threshold.main(), which has
    no compute-only entry point; the SQ1 dose-response reuse instead uses the cleaner
    run_dose_response(verbose=...) interface.
    """
    if is_debug_report():
        func()
        return
    log.info("%s — console output captured to %s", banner, log_path.name)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        func()
    log.debug("----- %s (captured console output) -----", banner)
    for line in buf.getvalue().splitlines():
        log.debug(line)


# %%
# =============================================================
# SECTION 1 — FLOOD-RISK PROFILE
# =============================================================

def load_fema_nri_state_eal(raw_dir: str,
                            prefixes: list[str] = NRI_FLOOD_HAZARD_PREFIXES) -> pd.DataFrame:
    """
    Section-1 support: state-level FEMA NRI flood EAL (Expected Annual Loss),
    summed over the given hazard *prefixes* — by default the canonical NRI Flood
    Risk Indicator margins CFLD + IFLD (coastal + inland; same as 08_NRI.py).
    Read directly from the raw NRI Census Tract CSV so this script has no run-order
    dependency on 08_NRI.py. Used by the flood-risk profile and the section-2
    rank-EAL correlation. 11b_SQ3_robustness.py calls this with
    NRI_FLOOD_TSUN_ROBUST_PREFIXES (CFLD+IFLD+TSUN) for its tsunami-robustness check.

    Parameters
    ----------
    raw_dir : str
        Absolute path to RAW_DATA_DIR; must contain NRI_Table_CensusTracts.csv
        — see 08_NRI.py's module docstring for the download URL.
    prefixes : list[str]
        FEMA NRI hazard prefixes summed into FLOOD_EALT (default: the canonical
        coastal + inland indicator margins).

    Returns
    -------
    pd.DataFrame
        One row per state (50 states + DC = 51 rows): state_abbr, FLOOD_EALT
        ($/yr, summed over all tracts in the state), n_tracts_nri,
        FLOOD_EALT_per_tract ($/yr per tract — a size-normalised companion
        figure, since the state TOTAL is partly just a function of how many
        tracts/how much area a state has, not flood risk per se).
    """
    nri_path = os.path.join(raw_dir, NRI_CSV_FILENAME)
    if not os.path.exists(nri_path):
        raise FileNotFoundError(
            f"{nri_path} not found — see 08_NRI.py's module docstring for the "
            f"download URL."
        )
    # DuckDB reads forward slashes on Windows; the hazard columns come from a
    # trusted in-code constant, and the file path is passed as a bound parameter
    # (never string-interpolated) so no part of the query is built from external text.
    nri_path_sql = nri_path.replace("\\", "/")
    eal_sum_sql  = " + ".join(f"COALESCE({p}_EALT, 0)" for p in prefixes)

    with duckdb.connect() as con:   # context manager guarantees close even on query error
        df = con.execute(f"""
            SELECT
                STATEABBRV         AS state_abbr,
                SUM({eal_sum_sql}) AS FLOOD_EALT,
                COUNT(*)           AS n_tracts_nri
            FROM read_csv(?)
            WHERE CAST(STATEFIPS AS INTEGER) <= 56
            GROUP BY STATEABBRV
        """, [nri_path_sql]).df()

    df["FLOOD_EALT_per_tract"] = df["FLOOD_EALT"] / df["n_tracts_nri"]
    return df


def describe_state_flood_risk_profile(
    df_nri: pd.DataFrame,
    states: list[str],
    coastal_states: set[str],
) -> pd.DataFrame:
    """
    Section 1: the FEMA-NRI flood-RISK profile of each compared state — the
    physical-hazard backdrop against which the affordability-BURDEN contrast
    (sections 2-4) is read. It answers "how much flood risk does each state
    actually carry, and where does it sit nationally?" and so MOTIVATES the
    pairing BEFORE any insurance ratio enters. This is a pure re-slice of the
    same canonical NRI Flood Risk Indicator used everywhere else in the project
    (CFLD+IFLD, via load_fema_nri_state_eal); it recomputes nothing.

    For each state in *states* it reports:
      - FLOOD_EALT            state-total expected annual flood loss ($/yr)
      - eal_rank (of n_ref)   its rank among the 50 states + DC (1 = highest risk)
      - eal_share_pct         its share of the national flood EAL (%)
      - FLOOD_EALT_per_tract  size-normalised EAL ($/yr per census tract)
      - eal_per_tract_rank    rank on the per-tract figure (1 = highest)
      - n_tracts_nri          census tracts in the state
      - coastal               coastal (>=1 tract with CFLD_EALT>0) vs inland

    Prints nothing (diagnostics go to the module logger); the console rendering is
    done by print_flood_risk_section. Ranks are computed against the full 50-states-
    +-DC reference universe (US_STATES_AND_DC), not just the two profiled states.
    """
    ref = df_nri[df_nri["state_abbr"].isin(US_STATES_AND_DC)].copy()
    n_ref        = len(ref)
    national_eal = float(ref["FLOOD_EALT"].sum())
    # method="min": ties share the best (lowest) rank; 1 = highest flood risk.
    ref["eal_rank"]           = ref["FLOOD_EALT"].rank(ascending=False, method="min").astype("Int64")
    ref["eal_per_tract_rank"] = ref["FLOOD_EALT_per_tract"].rank(ascending=False, method="min").astype("Int64")

    rows = []
    for st in states:
        r = ref[ref["state_abbr"] == st]
        if r.empty:
            log.warning("%s not found in FEMA NRI — flood-risk profile row is NaN.", st)
            rows.append({"state_abbr": st, "n_states_ref": n_ref})
            continue
        r = r.iloc[0]
        rows.append({
            "state_abbr":           st,
            "coastal":              st in coastal_states,
            "FLOOD_EALT":           round(float(r["FLOOD_EALT"]), 0),
            "eal_rank":             int(r["eal_rank"]),
            "n_states_ref":         n_ref,
            "eal_share_pct":        round(100.0 * float(r["FLOOD_EALT"]) / national_eal, 2),
            "FLOOD_EALT_per_tract": round(float(r["FLOOD_EALT_per_tract"]), 0),
            "eal_per_tract_rank":   int(r["eal_per_tract_rank"]),
            "n_tracts_nri":         int(r["n_tracts_nri"]),
        })

    df_profile = pd.DataFrame(rows)
    log.debug("flood-risk profile computed for %s (ranked within %d units)", states, n_ref)
    return df_profile


def compute_flood_risk_results(
    df_nri: pd.DataFrame,
    states: list[str],
    coastal_states: set[str],
) -> dict[str, pd.DataFrame]:
    """Section 1 computation: bundle the flood-risk profile frame."""
    return {"profile": describe_state_flood_risk_profile(df_nri, states, coastal_states)}


def print_flood_risk_section(results: dict[str, pd.DataFrame]) -> None:
    """Render section 1: a compact case-vs-comparison flood-risk table + key result."""
    print_section(1, "Flood-risk profile")
    print(f"  NRI Flood Risk Indicator = coastal + inland flood EAL (CFLD+IFLD); "
          f"ranked within {REFERENCE_UNIVERSE_LABEL}.")

    profile = results["profile"]
    by_state = {row["state_abbr"]: row for _, row in profile.iterrows()}

    metrics: list[tuple[str, callable]] = [
        ("Total flood EAL",        lambda r: fmt_dollar(r.get("FLOOD_EALT", np.nan))),
        ("  national rank",        lambda r: fmt_rank(r.get("eal_rank", np.nan), r.get("n_states_ref", np.nan))),
        ("  share of national EAL", lambda r: "n/a" if not np.isfinite(r.get("eal_share_pct", np.nan)) else f"{r['eal_share_pct']:.2f}%"),
        ("Flood EAL per tract",    lambda r: fmt_dollar(r.get("FLOOD_EALT_per_tract", np.nan))),
        ("  national rank",        lambda r: fmt_rank(r.get("eal_per_tract_rank", np.nan), r.get("n_states_ref", np.nan))),
        ("NRI census tracts",      lambda r: "n/a" if not np.isfinite(r.get("n_tracts_nri", np.nan)) else f"{int(r['n_tracts_nri']):,}"),
        ("Classification",         lambda r: ("coastal" if bool(r.get("coastal")) else "inland")),
    ]
    headers = ["Metric"] + [f"{st} ({STATE_ROLE_LABEL[st]})" for st in COMPARISON_STATES]
    table_rows = []
    for label, fn in metrics:
        cells = [label]
        for st in COMPARISON_STATES:
            r = by_state.get(st, {})
            cells.append(fn(r) if len(r) else "n/a")
        table_rows.append(cells)
    print()
    _print_table(table_rows, headers)
    print_note("Classification: coastal = >=1 tract with FEMA coastal-flood (CFLD) EAL > 0. "
               "This rule counts Great-Lakes shoreline, so a Great-Lakes state (e.g. IL) is "
               "flagged coastal even though its coastal-flood EAL is a negligible share of its "
               "total flood risk — its hazard is effectively all inland (IFLD).")

    print_key_result(_flood_risk_key_result(by_state))


def _flood_risk_key_result(by_state: dict) -> str:
    """One neutral sentence contrasting the case state's physical flood-risk profile
    against each comparison state's."""
    hi = by_state.get(STATE_HIGH, {})
    if not len(hi) or "eal_rank" not in hi:
        return "flood-risk profile incomplete for the case state (see log)."
    hi_coast = "coastal" if bool(hi.get("coastal")) else "inland"
    cmp_parts = []
    for st in COMPARISON_LOW_STATES:
        lo = by_state.get(st, {})
        if not len(lo) or "eal_rank" not in lo:
            cmp_parts.append(f"{st} (profile incomplete)")
            continue
        lo_coast = "coastal" if bool(lo.get("coastal")) else "inland"
        cmp_parts.append(
            f"{st} ({lo_coast}) ranks {fmt_rank(lo['eal_rank'], lo['n_states_ref'])} on the total "
            f"but {fmt_rank(lo['eal_per_tract_rank'], lo['n_states_ref'])} on per-tract EAL"
        )
    return (
        f"the states occupy different physical flood-risk profiles — "
        f"{STATE_HIGH} carries the larger state-total flood EAL "
        f"(rank {fmt_rank(hi['eal_rank'], hi['n_states_ref'])}, {hi['eal_share_pct']:.2f}% of the national total; {hi_coast}; "
        f"per-tract rank {fmt_rank(hi['eal_per_tract_rank'], hi['n_states_ref'])}), "
        f"while " + "; ".join(cmp_parts) + "."
    )


# %%
# =============================================================
# SECTION 2 — FLOOD INSURANCE AFFORDABILITY RATIO (FIAR)
# =============================================================

def policy_weighted_rank(fiar: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """
    For each tract, its own percentile rank (0-100) within the policy-
    weighted national distribution formed by ALL valid (fiar, weights) pairs
    — the inverse of policy_weighted_quantiles(): that function answers
    "what FIAR value sits at quantile q"; this answers "what quantile does
    THIS tract's own FIAR value sit at". Uses the same midpoint-of-weight-
    interval convention, so a tract exactly at the policy-weighted P90 gets
    rank ~90 from either function. Used by section 2 (H2) to rank every tract
    within the national distribution before summarising by state.

    Parameters
    ----------
    fiar : np.ndarray
        Per-tract FIAR_median values (or any other ratio to rank).
    weights : np.ndarray
        Per-tract policy counts (n_policies).

    Returns
    -------
    np.ndarray
        Same shape as *fiar*. NaN where fiar/weights are invalid (NaN FIAR
        or non-positive weight).
    """
    rank  = np.full(fiar.shape, np.nan, dtype=float)
    valid = np.isfinite(fiar) & np.isfinite(weights) & (weights > 0)
    v_fiar, v_w = fiar[valid], weights[valid]

    # No valid (fiar, weight) pair -> there is no distribution to rank within;
    # return the all-NaN vector rather than indexing an empty cumulative sum.
    if v_fiar.size == 0:
        return rank

    sorter   = np.argsort(v_fiar)
    w_sorted = v_w[sorter]
    cum      = np.cumsum(w_sorted)
    cum_mid  = (cum - 0.5 * w_sorted) / cum[-1]

    valid_ranks = np.empty_like(cum_mid)
    valid_ranks[sorter] = cum_mid * 100.0
    rank[valid] = valid_ranks
    return rank


def compute_state_fiar_levels(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: list[int],
    states: list[str],
) -> pd.DataFrame:
    """
    Section 2.1: the actual state-level FIAR LEVELS (not percentile positions).
    For each (year, state) it reports the equal-tract-weighted median FIAR and the
    policy-weighted median FIAR, plus the tract count. Computes no new FIAR — it is
    a pure aggregation of the existing per-tract FIAR_median using the project's two
    established weighting conventions (equal-tract for CBO-comparable aggregates;
    policy-weighted via policy_weighted_quantiles for the policyholder-typical level).

    Returns
    -------
    pd.DataFrame
        One row per (year, state): fiar_median_equal_tract, fiar_median_policy_weighted
        (both raw FIAR ratios), n_tracts. Persisted to 02_fiar_levels.csv.
    """
    rows = []
    for year in years:
        df = df_fiar_by_year[year]
        df = df[df["propertyState"].isin(US_STATES_AND_DC)]
        for st in states:
            sub  = df[df["propertyState"] == st]
            fiar = sub["FIAR_median"].to_numpy(dtype=float)
            w    = sub["n_policies"].to_numpy(dtype=float)
            valid = np.isfinite(fiar)
            fiar_v, w_v = fiar[valid], w[valid]
            eq_med = float(np.median(fiar_v)) if fiar_v.size else float("nan")
            pw_med = (float(policy_weighted_quantiles(fiar_v, w_v, [50])[0])
                      if fiar_v.size else float("nan"))
            rows.append({
                "year": year,
                "state_abbr": st,
                "fiar_median_equal_tract": eq_med,
                "fiar_median_policy_weighted": pw_med,
                "n_tracts": int(fiar_v.size),
            })
    return pd.DataFrame(rows)


def compute_state_rank_summary(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: list[int],
    df_nri: pd.DataFrame,
) -> pd.DataFrame:
    """
    Section 2.2: H2 point estimates. For each analysis year (independently — H2
    is explicitly not pooled across years), ranks every tract within that
    year's national policy-weighted FIAR_median distribution
    (policy_weighted_rank()), then takes the EQUAL-TRACT-WEIGHTED median of
    those ranks within each state. Restricted to US_STATES_AND_DC (50 states +
    DC), then merged with the FEMA NRI flood EAL for those same states. Prints
    nothing; rendering is done by print_fiar_section.

    Returns
    -------
    pd.DataFrame
        One row per (year, state): n_tracts, median_rank, FLOOD_EALT,
        FLOOD_EALT_per_tract. Persisted to fiar_h2_state_rank_summary.csv.
    """
    rows = []
    for year in years:
        df = df_fiar_by_year[year]
        df = df[df["propertyState"].isin(US_STATES_AND_DC)].copy()
        df["fiar_rank"] = policy_weighted_rank(
            df["FIAR_median"].to_numpy(dtype=float),
            df["n_policies"].to_numpy(dtype=float),
        )
        state_summary = (
            df.groupby("propertyState")["fiar_rank"]
            .agg(median_rank="median", n_tracts="count")
            .reset_index()
            .rename(columns={"propertyState": "state_abbr"})
        )
        state_summary["year"] = year
        rows.append(state_summary)

    df_out = pd.concat(rows, ignore_index=True)
    df_out = df_out.merge(df_nri, on="state_abbr", how="left")

    missing = df_out.loc[df_out["FLOOD_EALT"].isna(), "state_abbr"].unique()
    if len(missing):
        log.warning("no FEMA NRI flood EAL match for: %s — excluded from the H2 correlation.",
                    ", ".join(missing))

    return df_out


def test_fl_az_rank_gap(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: list[int],
    n_boot: int = 5_000,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    Section 2.2 significance test (H2, part 1): does each comparison state differ
    systematically from the case state (STATE_HIGH) in its median national
    FIAR_median percentile, separately in each year, beyond what tract-level
    sampling noise could produce? Two-sided; no directional assumption about which
    state ranks higher.

    For every comparison state in COMPARISON_LOW_STATES the two states' tracts are
    resampled with replacement INDEPENDENTLY (unpaired, two-sample bootstrap), the
    median percentile is recomputed per state per replicate, and the case-minus-
    comparison gap is recorded (positive means STATE_HIGH sits higher nationally).
    Run once per (year, comparison state) — H2 is tested independently per year, not
    pooled. Prints nothing; rendering is done by print_fiar_section.

    OUTPUT SCHEMA (one row per year; wide). The PRIMARY comparison state
    (STATE_LOW = COMPARISON_LOW_STATES[0]) keeps the historical UNSUFFIXED column
    names — median_rank_<HIGH>/<LOW>, gap_<HIGH>_minus_<LOW>, se_gap, ci_lo/hi,
    p_value, and the pw_-prefixed variants — so downstream readers (13_figures.py)
    need no change. Every ADDITIONAL comparison state C carries the same statistics
    under a "_<C>"-suffixed name (se_gap_<C>, ci_lo_<C>, p_value_<C>, ...);
    median_rank_<C> and gap_<HIGH>_minus_<C> already embed the abbreviation. The
    case-state columns (n_tracts_<HIGH>, median_rank_<HIGH>, pw_median_rank_<HIGH>)
    are written once — they do not depend on the comparison partner. Persisted to
    fiar_h2_fl_az_rank_test.csv.

    A per-comparison RNG offset (seed + 1000*i) keeps the PRIMARY comparison's
    bootstrap draws byte-identical to the original two-state version while making
    each additional comparison independent and reproducible.
    """
    # One accumulating wide row per year; comparison partners fill it in turn.
    per_year: dict[int, dict] = {year: {"year": year} for year in years}

    for cmp_i, cmp_state in enumerate(COMPARISON_LOW_STATES):
        # Primary comparison state (cmp_i == 0) keeps the legacy unsuffixed columns.
        sfx = "" if cmp_state == STATE_LOW else f"_{cmp_state}"
        # Equal-tract RNG continues across years; the policy-weighted RNG is reset
        # per year — the exact stream the original two-state code used at cmp_i == 0.
        rng = np.random.default_rng(seed + 1000 * cmp_i)
        for year in years:
            # Filter to the same reference universe as compute_state_rank_summary
            # so the states' percentiles are comparable between functions.
            df    = df_fiar_by_year[year]
            df    = df[df["propertyState"].isin(US_STATES_AND_DC)].copy()
            n_pol = df["n_policies"].to_numpy(dtype=float)
            ranks = policy_weighted_rank(df["FIAR_median"].to_numpy(dtype=float), n_pol)
            # Equal-tract-weighted (CBO-comparable): "where does the median TRACT
            # in each state sit nationally?". hi_ = STATE_HIGH, lo_ = cmp_state; the
            # signed gap is case-minus-comparison.
            hi_mask  = (df["propertyState"] == STATE_HIGH).to_numpy() & np.isfinite(ranks)
            lo_mask  = (df["propertyState"] == cmp_state).to_numpy() & np.isfinite(ranks)
            hi_ranks = ranks[hi_mask]
            lo_ranks = ranks[lo_mask]
            hi_wts   = n_pol[hi_mask]
            lo_wts   = n_pol[lo_mask]

            # A configured state with no rankable tracts this year would make every
            # downstream median/bootstrap a silent NaN; fail loudly instead. (Checked
            # before any RNG draw, so the bootstrap stream is unchanged.)
            if hi_ranks.size == 0 or lo_ranks.size == 0:
                empty = STATE_HIGH if hi_ranks.size == 0 else cmp_state
                raise ValueError(
                    f"[{year}] no valid FIAR-ranked tracts for {empty} — cannot compute "
                    f"the {STATE_HIGH}-{cmp_state} percentile gap. Check the FIAR tract file "
                    f"and the STATE_HIGH / COMPARISON_LOW_STATES config."
                )

            # Equal-tract-weighted gap and bootstrap
            gap_point = float(np.median(hi_ranks) - np.median(lo_ranks))
            boot_gap  = np.empty(n_boot)
            for b in range(n_boot):
                hi_draw = rng.choice(hi_ranks, size=len(hi_ranks), replace=True)
                lo_draw = rng.choice(lo_ranks, size=len(lo_ranks), replace=True)
                boot_gap[b] = np.median(hi_draw) - np.median(lo_draw)

            lo, hi = np.percentile(boot_gap, [2.5, 97.5])
            p_val  = min(2 * min((boot_gap <= 0).mean(), (boot_gap >= 0).mean()), 1.0)

            # Policy-weighted gap: "where does the median POLICY in each state sit
            # nationally?" — consistent with how policy_weighted_rank() builds the
            # national distribution; gives less weight to low-policy rescued tracts.
            pw_hi_med = policy_weighted_quantiles(hi_ranks, hi_wts, [50])[0]
            pw_lo_med = policy_weighted_quantiles(lo_ranks, lo_wts, [50])[0]
            pw_gap_point = float(pw_hi_med - pw_lo_med)
            pw_boot_gap  = np.empty(n_boot)
            rng2 = np.random.default_rng(seed + 1000 * cmp_i + 1)  # reset per year
            for b in range(n_boot):
                hi_idx = rng2.integers(0, len(hi_ranks), size=len(hi_ranks))
                lo_idx = rng2.integers(0, len(lo_ranks), size=len(lo_ranks))
                pw_boot_gap[b] = (
                    policy_weighted_quantiles(hi_ranks[hi_idx], hi_wts[hi_idx], [50])[0]
                    - policy_weighted_quantiles(lo_ranks[lo_idx], lo_wts[lo_idx], [50])[0]
                )
            pw_lo, pw_hi = np.percentile(pw_boot_gap, [2.5, 97.5])
            pw_p_val     = min(2 * min((pw_boot_gap <= 0).mean(), (pw_boot_gap >= 0).mean()), 1.0)

            row = per_year[year]
            # Case-state stats: written once (identical across comparison partners).
            row.setdefault(f"n_tracts_{STATE_HIGH}",       len(hi_ranks))
            row.setdefault(f"median_rank_{STATE_HIGH}",    round(float(np.median(hi_ranks)), 2))
            row.setdefault(f"pw_median_rank_{STATE_HIGH}", round(float(pw_hi_med), 2))
            # Comparison-side + gap stats (primary state unsuffixed; others "_<C>").
            row[f"n_tracts_{cmp_state}"]                  = len(lo_ranks)
            # equal-tract-weighted (CBO-comparable)
            row[f"median_rank_{cmp_state}"]               = round(float(np.median(lo_ranks)), 2)
            row[f"gap_{STATE_HIGH}_minus_{cmp_state}"]    = round(gap_point, 2)
            row[f"se_gap{sfx}"]                           = round(float(np.std(boot_gap)), 2)
            row[f"ci_lo{sfx}"]                            = round(float(lo), 2)
            row[f"ci_hi{sfx}"]                            = round(float(hi), 2)
            row[f"p_value{sfx}"]                          = round(float(p_val), 4)
            # policy-weighted (consistent with national rank construction)
            row[f"pw_median_rank_{cmp_state}"]            = round(float(pw_lo_med), 2)
            row[f"pw_gap_{STATE_HIGH}_minus_{cmp_state}"] = round(pw_gap_point, 2)
            row[f"pw_se_gap{sfx}"]                        = round(float(np.std(pw_boot_gap)), 2)
            row[f"pw_ci_lo{sfx}"]                         = round(float(pw_lo), 2)
            row[f"pw_ci_hi{sfx}"]                         = round(float(pw_hi), 2)
            row[f"pw_p_value{sfx}"]                       = round(float(pw_p_val), 4)

            log.debug("[%s] eq-tract percentile gap %s-%s = %+.2f [%+.2f,%+.2f] p=%.4f",
                      year, STATE_HIGH, cmp_state, gap_point, lo, hi, p_val)

    return pd.DataFrame([per_year[year] for year in years])


def test_state_rank_eal_correlation(
    df_state_rank_summary: pd.DataFrame,
    years: list[int],
    eal_col: str = "FLOOD_EALT",
    n_perm: int = 5_000,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    Section 2.3 significance test (H2, part 2): across the 50 states + DC, does a
    state's median national FIAR_median percentile correlate positively with its
    FEMA NRI flood EAL — separately in each year, not pooled?

    Spearman's rho (Pearson correlation of across-state ranks) is used rather than
    Pearson's r on the raw values, since FLOOD_EALT is a heavily right-skewed dollar
    total; H2 only claims a monotonic association, which rho tests directly.
    Significance is from a permutation test (shuffle the EAL pairing, recompute rho,
    repeat n_perm times). Prints nothing; rendering is done by print_fiar_section.

    Returns
    -------
    pd.DataFrame
        One row per year: n_states, Spearman's rho, two-sided permutation p-value.
        Persisted (covering both eal_col choices) to fiar_h2_state_rank_eal_corr.csv.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for year in years:
        df = df_state_rank_summary[
            (df_state_rank_summary["year"] == year) & df_state_rank_summary[eal_col].notna()
        ]
        rank_a = df["median_rank"].rank().to_numpy()
        rank_b = df[eal_col].rank().to_numpy()
        n = len(df)

        rho_point = float(np.corrcoef(rank_a, rank_b)[0, 1])

        # Permutation null: under H0 the distribution is centred at rho = 0, so the
        # two-sided p-value is the share of |perm rho| at least as extreme as |rho|.
        perm_rho = np.empty(n_perm)
        for p in range(n_perm):
            perm_rho[p] = np.corrcoef(rank_a, rng.permutation(rank_b))[0, 1]
        p_val = float((np.abs(perm_rho) >= abs(rho_point)).mean())

        rows.append({
            "year":         year,
            "eal_col":      eal_col,
            "n_states":     n,
            "spearman_rho": round(rho_point, 4),
            "p_value":      round(p_val, 4),
        })
        log.debug("[%s] n_states=%d Spearman rho(%s)=%+.4f p=%.4f",
                  year, n, eal_col, rho_point, p_val)

    return pd.DataFrame(rows)


def compute_fiar_results(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: list[int],
    df_nri: pd.DataFrame,
) -> dict[str, pd.DataFrame]:
    """
    Section 2 computation: FIAR levels (2.1), national-distribution positions and the
    case-vs-each-comparison gap tests (2.2), and the FIAR-vs-flood-risk correlation
    (2.3). Returns the frames; prints nothing.
    """
    levels       = compute_state_fiar_levels(df_fiar_by_year, years, COMPARISON_STATES)
    rank_summary = compute_state_rank_summary(df_fiar_by_year, years, df_nri)
    gap          = test_fl_az_rank_gap(df_fiar_by_year, years)
    corr = pd.concat([
        test_state_rank_eal_correlation(rank_summary, years, eal_col="FLOOD_EALT"),
        test_state_rank_eal_correlation(rank_summary, years, eal_col="FLOOD_EALT_per_tract"),
    ], ignore_index=True)
    return {"levels": levels, "rank_summary": rank_summary, "gap": gap, "corr": corr}


def print_fiar_section(results: dict[str, pd.DataFrame]) -> None:
    """Render section 2 in the fixed order: levels -> distribution position -> correlation."""
    print_section(2, "Flood Insurance Affordability Ratio")
    print("  FIAR = annual flood-insurance premium / income (a ratio; 0.01 = 1% of income).")
    print("  Primary definition: median-premium / median-income per tract (CBO convention).")

    # -- 2.1 levels --
    print_subsection("2.1", "FIAR definition and state levels")
    levels = results["levels"]
    rows = []
    for _, r in levels.iterrows():
        rows.append([
            str(int(r["year"])), r["state_abbr"],
            fmt_ratio_pct(r["fiar_median_equal_tract"]),
            fmt_ratio_pct(r["fiar_median_policy_weighted"]),
            f"{int(r['n_tracts']):,}",
        ])
    _print_table(rows, ["Year", "State", "FIAR median (equal-tract)",
                        "FIAR median (policy-weighted)", "n tracts"])

    # -- 2.2 national distribution position --
    print_subsection("2.2", "National FIAR distribution position")
    print(f"  Percentile position (0-100) of each state's median tract/policy within the")
    print(f"  national policy-weighted FIAR distribution — NOT a state rank of 1..51.")
    gap = results["gap"]
    rows = []
    for _, r in gap.iterrows():
        yr = str(int(r["year"]))
        for cmp_state in COMPARISON_LOW_STATES:
            sfx = "" if cmp_state == STATE_LOW else f"_{cmp_state}"
            rows.append([yr, "Equal-tract-weighted", cmp_state,
                         f"{r[f'median_rank_{STATE_HIGH}']:.1f}",
                         f"{r[f'median_rank_{cmp_state}']:.1f}",
                         fmt_signed(r[f'gap_{STATE_HIGH}_minus_{cmp_state}'], 2),
                         f"[{r[f'ci_lo{sfx}']:+.2f}, {r[f'ci_hi{sfx}']:+.2f}]",
                         fmt_p(r[f"p_value{sfx}"])])
            rows.append([yr, "Policy-weighted", cmp_state,
                         f"{r[f'pw_median_rank_{STATE_HIGH}']:.1f}",
                         f"{r[f'pw_median_rank_{cmp_state}']:.1f}",
                         fmt_signed(r[f'pw_gap_{STATE_HIGH}_minus_{cmp_state}'], 2),
                         f"[{r[f'pw_ci_lo{sfx}']:+.2f}, {r[f'pw_ci_hi{sfx}']:+.2f}]",
                         fmt_p(r[f"pw_p_value{sfx}"])])
    _print_table(rows, ["Year", "Weighting", "vs", f"{STATE_HIGH} pctl", "cmp pctl",
                        "Diff", "95% CI", "p-value"])

    # -- 2.3 FIAR vs FEMA flood risk --
    print_subsection("2.3", "FIAR and FEMA flood risk (51-unit correlation)")
    print(f"  Spearman rho between a state's median FIAR percentile and its FEMA flood EAL,")
    print(f"  across the {REFERENCE_UNIVERSE_LABEL}.")
    corr = results["corr"]
    eal_label = {"FLOOD_EALT": "Total state flood EAL",
                 "FLOOD_EALT_per_tract": "Flood EAL per tract"}
    rows = []
    for eal_col, label in eal_label.items():
        for _, r in corr[corr["eal_col"] == eal_col].iterrows():
            rows.append([label, str(int(r["year"])), str(int(r["n_states"])),
                         fmt_signed(r["spearman_rho"], 4), fmt_p(r["p_value"]),
                         significance_label(r["p_value"])])
    _print_table(rows, ["EAL measure", "Year", "n units", "Spearman rho", "p-value", "Conclusion"])

    print_key_result(_fiar_key_result(gap, corr))


def _fiar_key_result(gap: pd.DataFrame, corr: pd.DataFrame) -> str:
    """One sentence from the latest year's gaps (case vs each comparison state), reporting
    BOTH weightings — equal-tract (median tract) and policy-weighted (median policy) — and
    flagging any comparison where the two disagree, plus the total-EAL correlation."""
    g = gap.sort_values("year").iloc[-1]
    yr = int(g["year"])
    fl_eq = g[f"median_rank_{STATE_HIGH}"]
    fl_pw = g[f"pw_median_rank_{STATE_HIGH}"]
    cmp_parts = []
    for cmp_state in COMPARISON_LOW_STATES:
        sfx = "" if cmp_state == STATE_LOW else f"_{cmp_state}"
        eq_gap, eq_p = g[f"gap_{STATE_HIGH}_minus_{cmp_state}"], g[f"p_value{sfx}"]
        pw_gap, pw_p = g[f"pw_gap_{STATE_HIGH}_minus_{cmp_state}"], g[f"pw_p_value{sfx}"]
        eq_signif = np.isfinite(eq_p) and eq_p < SIGNIFICANCE_ALPHA
        pw_signif = np.isfinite(pw_p) and pw_p < SIGNIFICANCE_ALPHA
        diverge = (eq_signif != pw_signif) or (pw_signif and np.sign(eq_gap) != np.sign(pw_gap))
        clause = (f"{cmp_state}: equal-tract gap {eq_gap:+.1f} ({significance_label(eq_p)}), "
                  f"policy-weighted gap {pw_gap:+.1f} ({significance_label(pw_p)})")
        if diverge:
            clause += " — the two weightings DIVERGE"
        cmp_parts.append(clause)
    c = corr[(corr["eal_col"] == "FLOOD_EALT") & (corr["year"] == yr)]
    corr_txt = ""
    if not c.empty:
        cr = c.iloc[0]
        direction = "rises with" if cr["spearman_rho"] > 0 else "falls with"
        corr_txt = (f" Across the 51 units a state's median FIAR percentile {direction} its flood EAL "
                    f"(rho={cr['spearman_rho']:+.2f}, {significance_label(cr['p_value'])}).")
    return (
        f"in {yr}, {STATE_HIGH}'s tracts sit at the {fl_eq:.1f} national FIAR percentile "
        f"equal-tract ({fl_pw:.1f} policy-weighted). Case-minus-comparison — "
        + "; ".join(cmp_parts) + "." + corr_txt
    )


# %%
# =============================================================
# SECTION 3 — COVERAGE-RESPONSE INDICATORS
# =============================================================
# Section 3 groups the two coverage-erosion-indicator cuts of the comparison, in
# reporting order:
#   3.1 indicator definitions and sign interpretation
#   3.2 the direct FL-vs-AZ contrast of the national dynamic indicators
#       (CER/CDI/DII/CTU; county-as-unit test), reusing SQ2's primitives
#   3.3 the FIAR dose-response gradient — 09c_FIAR_response_link.py's FIAR x coverage-
#       response link run on the FL/AZ subsamples

# 09c dose-response output constants -> their FL/AZ-specific replacements.
_FLAZ_DOSE_REDIRECTS: dict[str, str] = {
    "GRADIENT_FILENAME":    f"fiar_response_gradient_{_PAIR_SLUG}.csv",
    "ASSOCIATION_FILENAME": f"fiar_response_association_{_PAIR_SLUG}.csv",
}

# The section-4 threshold LR figures land in this shared subfolder so the national
# SQ1/SQ2 figures are never overwritten. (The section-3 dose-response cut writes
# CSVs only — no figures — see run_flaz_dose_response.)
FLAZ_FIGURE_SUBDIR: str = f"sq3_{_PAIR_SLUG}"

# The primary dose-response statistic is the linear slope per FIAR percentage point
# (matches 09_SQ1_national.py's headline); Spearman rho is a secondary descriptive
# association. The primary FIAR definition is the first configured in SQ1.
PRIMARY_FIAR_DEFINITION: str = _SQ1.FIAR_DEFINITIONS[0]
DOSE_RESPONSE_OUTCOMES: list[str] = list(_SQ1.OUTCOMES)
DOSE_RESPONSE_CER_OUTCOME: str = _SQ1.CER_OUTCOME


def dyn_fl_az_tests(panel: pd.DataFrame, mask_cer: pd.Series, mask_cdidii: pd.Series,
                    n_boot: int, seed: int) -> pd.DataFrame:
    """
    Case state (STATE_HIGH) vs each comparison state (COMPARISON_LOW_STATES; default
    FL vs AZ and IL) on the dynamic indicators, both tests.

    (1) County-as-unit test — each county's own CER/CDI/DII is one observation; the
        case state's distribution is contrasted against each comparison state's via
        Mann-Whitney (one MWU row per comparison state). Legitimate because the unit
        is the county, not the state. Caveats: counties within a state are spatially
        correlated (effective n < nominal), and a low-burden state's county count is
        thin -> suggestive only.
    (2) Descriptive — each state's aggregate indicator with a within-state
        county-bootstrap CI, plus the county-level distributions.

    Emits one aggregate row per (indicator, state) for every state in
    COMPARISON_STATES, and one Mann-Whitney row per (indicator, comparison state)
    labelled "<HIGH>_vs_<comparison>_MWU". Prints nothing; rendering is done by
    print_indicator_section.
    """
    rng = np.random.default_rng(seed)
    roll = _ind_rollup_cache(panel)   # one groupby per (sample, state, level), shared across indicators
    fips = {st: STATE_ABBR_TO_FIPS[st] for st in COMPARISON_STATES}
    fips_high = fips[STATE_HIGH]
    rows = []
    for name, stag, indicator_sample in ([("CER", "cer", mask_cer)] +
                                         [(n, "cdidii", mask_cdidii) for n in _IND_INDICATORS if n != "CER"]):
        # per-state aggregate rows: the case state and every comparison state
        for state in COMPARISON_STATES:
            state_fips = fips[state]
            m = indicator_sample & (panel["state_fips"] == state_fips)
            county_ind = roll(f"{stag}:{state_fips}", m, "county")
            vals = county_ind[name].to_numpy(dtype=float)
            vals = vals[np.isfinite(vals)]
            agg = roll(f"{stag}:{state_fips}", m, "state")
            point = float(agg[name].iloc[0]) if len(agg) else float("nan")
            ci_lo, ci_hi = _ind_state_county_boot(panel, m, name, n_boot, rng)
            rows.append({
                "indicator": name, "state": state,
                "n_counties_eff": int(len(vals)),
                "county_median": float(np.median(vals)) if len(vals) else np.nan,
                "county_mean": float(np.mean(vals)) if len(vals) else np.nan,
                "state_aggregate": point,
                "agg_ci_lo": ci_lo, "agg_ci_hi": ci_hi,
            })
        # case-vs-each-comparison Mann-Whitney (case-state county values reused)
        hi_vals = roll(f"{stag}:{fips_high}", indicator_sample & (panel["state_fips"] == fips_high),
                       "county")[name].to_numpy(dtype=float)
        for cmp_state in COMPARISON_LOW_STATES:
            lo_vals = roll(f"{stag}:{fips[cmp_state]}",
                           indicator_sample & (panel["state_fips"] == fips[cmp_state]),
                           "county")[name].to_numpy(dtype=float)
            u, p = _ind_mwu_normal_approx(hi_vals, lo_vals)
            rows.append({
                "indicator": name, "state": f"{STATE_HIGH}_vs_{cmp_state}_MWU",
                "n_counties_eff": int(np.isfinite(hi_vals).sum() + np.isfinite(lo_vals).sum()),
                "mwu_U": u, "mwu_p": p,
            })
    return pd.DataFrame(rows)


def run_flaz_dose_response(proc_dir: str, verbose: bool = False) -> None:
    """
    Section 3.3 driver: re-run 09_SQ1_national.py's dose-response link (build_link_panel
    -> gradient -> association) on the case + comparison subsamples, so the FIAR ->
    coverage-response gradient can be contrasted across the states on the SAME machinery
    used nationally in SQ1.

    Flips _SQ1.RESPONSE_SCOPES to the two compared states and redirects the two dose-
    response CSV names to *_flaz, then calls _SQ1.run_dose_response(verbose=verbose).
    With verbose=False (the SQ3 default) the reused estimator prints nothing — SQ3
    renders its own compact 3.3 summary from the written association CSV. Reads the
    shared fiar_tract + nfip_sfh_analysis (so 09 must have run).

    Writes:
      fiar_response_gradient_flaz.csv       FL/AZ dose-response curves
      fiar_response_association_flaz.csv    FL/AZ rank/slope/semi-elasticity
    """
    _SQ1.RESPONSE_SCOPES = list(COMPARISON_STATES)           # the two states SQ3 contrasts
    for attr, flaz_name in _FLAZ_DOSE_REDIRECTS.items():
        setattr(_SQ1, attr, flaz_name)
    log.info("section 3.3 dose-response re-run at scopes %s (verbose=%s)", COMPARISON_STATES, verbose)
    _SQ1.run_dose_response(proc_dir, verbose=verbose)


def compute_indicator_results(dyn_panel: "pd.DataFrame | None", proc_dir: str,
                              log_path: Path) -> dict[str, pd.DataFrame]:
    """
    Section 3 computation. (3.2) The direct FL-vs-AZ dynamic-indicator contrast from
    the pre-loaded dyn panel (None -> skipped). (3.3) The FIAR dose-response re-run
    on the FL/AZ subsamples; its detailed console output is captured to the log, and
    the resulting association CSV is read back for the compact summary. Returns the
    frames; the canonical dyn_fl_az.csv is (re)written here as before.
    """
    out: dict[str, pd.DataFrame] = {}

    # 3.2 direct dynamic-indicator contrast
    if dyn_panel is not None:
        mask_cer, mask_cdidii = dyn_panel["in_cer_sample"], dyn_panel["in_cdidii_sample"]
        dyn = dyn_fl_az_tests(dyn_panel, mask_cer, mask_cdidii, _IND.N_BOOT_GRID, _IND.RANDOM_SEED)
        out["dyn"] = dyn
    else:
        out["dyn"] = pd.DataFrame()

    # 3.3 dose-response re-run (detail -> log; compact summary read back from CSV)
    _run_reused_quietly(
        lambda: run_flaz_dose_response(proc_dir, verbose=True),
        log_path,
        "SECTION 3.3 — FL/AZ FIAR dose-response re-run (09_SQ1_national.run_dose_response)",
    )
    assoc_path = os.path.join(proc_dir, _FLAZ_DOSE_REDIRECTS["ASSOCIATION_FILENAME"])
    out["assoc"] = pd.read_csv(assoc_path) if os.path.exists(assoc_path) else pd.DataFrame()
    return out


def print_indicator_section(results: dict[str, pd.DataFrame]) -> None:
    """Render section 3: definitions -> direct contrast -> dose-response."""
    print_section(3, "Coverage-response indicators")

    # -- 3.1 definitions + sign interpretation --
    print_subsection("3.1", "Indicator definitions and sign interpretation")
    print("  All coverage-response indicators share one locked sign convention:")
    print("  POSITIVE = adverse (coverage erosion);  NEGATIVE = improvement (coverage strengthened).")
    print()
    rows = []
    for code in _IND_INDICATORS:
        name, meaning = _IND_INDICATOR_META[code]
        rows.append([code, name, f"+ = {meaning}"])
    _print_table(rows, ["Code", "Indicator", "What a POSITIVE value means"])

    # -- 3.2 direct comparison --
    _cmp_label = " and ".join(COMPARISON_LOW_STATES)
    print_subsection("3.2", f"Direct {STATE_HIGH} vs {_cmp_label} indicator comparison")
    dyn = results["dyn"]
    if dyn.empty:
        print_note("dynamic-indicator panel not available — direct contrast skipped "
                   "(run 10_SQ2_indicators.py).")
    else:
        print("  County-as-unit test (each county's own indicator is one observation; "
              "Mann-Whitney, case state vs each comparison state).")
        agg = {(r["indicator"], r["state"]): r for _, r in dyn.iterrows()}
        rows = []
        for code in _IND_INDICATORS:
            hi = agg.get((code, STATE_HIGH), {})
            cells = [code, fmt_signed(hi.get("state_aggregate", np.nan), 4) if len(hi) else "n/a"]
            for cmp_state in COMPARISON_LOW_STATES:
                lo  = agg.get((code, cmp_state), {})
                mwu = agg.get((code, f"{STATE_HIGH}_vs_{cmp_state}_MWU"), {})
                p   = mwu.get("mwu_p", np.nan) if len(mwu) else np.nan
                cells.append(fmt_signed(lo.get("state_aggregate", np.nan), 4) if len(lo) else "n/a")
                cells.append(fmt_p(p))
                cells.append(significant_yes_no(p))
            rows.append(cells)
        headers = ["Indicator", f"{STATE_HIGH} value"]
        for cmp_state in COMPARISON_LOW_STATES:
            headers += [f"{cmp_state} value", f"p({STATE_HIGH}-{cmp_state})", "sig"]
        _print_table(rows, headers)
        print_key_result(_indicator_direct_key_result(dyn))

    # -- 3.3 dose-response --
    print_subsection("3.3", "FIAR-indicator dose-response relationship")
    print("  Primary statistic: policy-weighted linear slope per +1 FIAR percentage point")
    print("  (95% county-cluster CI). Spearman rho is a secondary descriptive association.")
    assoc = results["assoc"]
    if assoc.empty:
        print_note("dose-response association not available.")
        return
    rows = []
    for outcome in DOSE_RESPONSE_OUTCOMES:
        sample = "full" if outcome == DOSE_RESPONSE_CER_OUTCOME else "survivors"
        for st in COMPARISON_STATES:
            sub = assoc[(assoc["outcome"] == outcome) & (assoc["scope"] == st) &
                        (assoc["sample"] == sample) &
                        (assoc["fiar_definition"] == PRIMARY_FIAR_DEFINITION)]
            if sub.empty:
                continue
            r = sub.iloc[0]
            direction = "increases" if r["slope_per_pp_fiar"] > 0 else "decreases"
            excl = ci_excludes_zero(r["slope_ci_lo"], r["slope_ci_hi"])
            rows.append([
                outcome, st, direction,
                fmt_signed(r["slope_per_pp_fiar"], 4),
                fmt_ci(r["slope_ci_lo"], r["slope_ci_hi"], 4),
                "CI excludes 0" if excl else "CI includes 0",
            ])
    _print_table(rows, ["Outcome", "State", "Direction", "Slope / FIAR pp",
                        "95% CI", "Primary inference"])
    print_note("Primary inference = slope CI (confounder-adjusted thresholds are in section 4).")
    print_note("Secondary descriptive association (Spearman rho) and semi-elasticities: "
               "fiar_response_association_flaz.csv.")
    print_key_result(_dose_response_key_result(assoc))


def _indicator_direct_key_result(dyn: pd.DataFrame) -> str:
    """Summarise, for each comparison state, how many indicators differ significantly
    from the case state on the county-as-unit test."""
    parts = []
    for cmp_state in COMPARISON_LOW_STATES:
        mwu = dyn[dyn["state"] == f"{STATE_HIGH}_vs_{cmp_state}_MWU"]
        total = len(mwu)
        sig = mwu[mwu["mwu_p"] < SIGNIFICANCE_ALPHA]
        sig_names = ", ".join(sig["indicator"].tolist()) if not sig.empty else "none"
        parts.append(f"vs {cmp_state} on {len(sig)} of {total} ({sig_names})")
    return (
        f"on the county-as-unit test, {STATE_HIGH} differs significantly "
        + "; ".join(parts) + "."
    )


def _dose_response_key_result(assoc: pd.DataFrame) -> str:
    """Summarise the primary CER dose-response slope in each state."""
    parts = []
    all_include_zero = True
    for st in COMPARISON_STATES:
        sub = assoc[(assoc["outcome"] == DOSE_RESPONSE_CER_OUTCOME) & (assoc["scope"] == st) &
                    (assoc["sample"] == "full") &
                    (assoc["fiar_definition"] == PRIMARY_FIAR_DEFINITION)]
        if sub.empty:
            continue
        r = sub.iloc[0]
        all_include_zero = all_include_zero and not ci_excludes_zero(r["slope_ci_lo"], r["slope_ci_hi"])
        parts.append(f"{st} {r['slope_per_pp_fiar']:+.4f}/pp")
    if not parts:
        return "dose-response slope unavailable."
    verdict = ("has a 95% CI that includes zero in every state"
               if all_include_zero else "has a 95% CI that excludes zero in at least one state")
    return f"the primary (CER) FIAR dose-response slope {verdict} ({'; '.join(parts)})."


# %%
# =============================================================
# SECTION 4 — FIAR THRESHOLD ANALYSIS  (Hansen 2000, SQ2 machinery)
# =============================================================
# SQ3's threshold arm is the SAME estimator as SQ2, run on the FL and AZ
# subsamples instead of the national panel. Rather than duplicate the ~1,700
# lines of Hansen machinery, we import 10_SQ2_threshold.py and re-run its
# pipeline with the scope config flipped to FL/AZ. Every output path is
# redirected onto a *_flaz name / subfolder so the national SQ2 artifacts are
# never overwritten.

# 10_SQ2 output constants -> their FL/AZ-specific replacement names. Held as data so
# the full redirect is auditable in one place; *_TMPL entries keep their {outcome}
# placeholder (str.format applied downstream by 10_SQ2, untouched).
_FLAZ_OUTPUT_REDIRECTS: dict[str, str] = {
    "THRESHOLD_H2_FILENAME":                  f"threshold_h2_outcome_change_{_PAIR_SLUG}.csv",
    "THRESHOLD_ESTIMATES_FILENAME":           f"threshold_estimates_{_PAIR_SLUG}.csv",
    "THRESHOLD_HBS_FILENAME":                 f"threshold_hbs_{_PAIR_SLUG}.csv",
    "THRESHOLD_EXTERNAL_COMPARISON_FILENAME": f"threshold_external_comparison_{_PAIR_SLUG}.csv",
    "THRESHOLD_INCOME_TERCILE_FILENAME":      f"threshold_income_tercile_interaction_{_PAIR_SLUG}.csv",
    "THRESHOLD_REGIME_PANEL_FILENAME":        f"threshold_regime_panel_{_PAIR_SLUG}.parquet",
    "THRESHOLD_REGIME_PANEL_FS_FILENAME":     f"threshold_regime_panel_{_PAIR_SLUG}_fully_switching.parquet",
    "THRESHOLD_REGIME_PANEL_OUTCOME_TMPL":    f"threshold_regime_panel_{_PAIR_SLUG}_{{outcome}}.parquet",
    "THRESHOLD_REGIME_PANEL_OUTCOME_FS_TMPL": f"threshold_regime_panel_{_PAIR_SLUG}_{{outcome}}_fully_switching.parquet",
}

FLAZ_THRESHOLD_SCOPES: list[str] = list(COMPARISON_STATES)  # two separate single-state Hansen fits
FLAZ_THRESHOLD_PRIMARY: str = STATE_HIGH                    # case state drives the imposed-tau extras

# Pre-registered primary spec for the H3 slope verdict (mirrors
# 10_SQ2_threshold.H3_PRIMARY_SPEC); used to select the headline CER row when
# reading threshold_estimates_flaz.csv back for the section-4 summary.
THRESHOLD_PRIMARY_SPEC: str = "fully_switching"
# Estimate-file sample tags that are robustness specifications rather than the
# headline CER fit (reported only as a count + pointer in summary mode).
_ROBUSTNESS_SAMPLE_TAGS: frozenset[str] = frozenset({
    "excl_high_prefirm", "regeocode_safeguard", "income_low", "income_medium",
    "income_high", "own_tau",
})


def run_flaz_threshold() -> None:
    """
    Section 4 driver: re-run the SQ2 Hansen burden-threshold estimator on the FL and
    AZ subsamples (one full Hansen fit per state — own tau_hat, 95% CI, existence
    test, H3 slope verdict), so the states can be compared on the SAME machinery
    used nationally in 10_SQ2_threshold.py.

    Imports that module and flips its scope config to REPORT_SCOPES/ANALYSIS_STATES =
    the two compared states, with PRIMARY_SCOPE = the case state driving the imposed-
    tau extras. Its main() then runs the identical Steps A-G. Every output path is
    redirected onto a *_flaz name (see _FLAZ_OUTPUT_REDIRECTS) and figures into an
    output/figures/sq3_flaz/ subfolder. This function does NOT gate console output —
    the caller (compute_threshold_results) wraps it with _run_reused_quietly so the
    full SQ2 pipeline log lands in the detailed log file, not the SQ3 console.
    Reads the same inputs as SQ2 (fiar_tract, nfip_sfh_analysis, acs_analysis,
    and the SQ1 primary percentile table
    output/tables/sq1/primary/06_fiar_percentiles_by_year.csv) — so 09 and 10_SQ2 must have run.
    """
    # ------------------------------------------------------------------
    # DISABLED after the 2026-07-24 SQ2/H3 refactor. 10_SQ2_threshold.main()
    # was rewritten: it is NATIONAL-only (it no longer reads REPORT_SCOPES to
    # produce per-state rows), its signature changed to main(mode, n_boot), and
    # it no longer writes threshold_estimates.csv (it writes threshold_h3_
    # summary.csv). The old _FLAZ_OUTPUT_REDIRECTS constants no longer exist on
    # the module, so calling sq2.main() here would (a) do nothing FL/AZ-specific
    # and (b) OVERWRITE the canonical national threshold_h3_summary.csv with an
    # FL/AZ-filtered run. Neutralised to prevent that corruption.
    #
    # TODO (SQ3/H3 rebase, tracked separately): re-run the new own-threshold H3
    # pipeline PER STATE by looping COMPARISON_STATES, setting
    # sq2.ANALYSIS_STATES=[state], building the panel (build_base_panel +
    # assemble_outcomes + build_controls) and calling sq2.run_h3_analysis(...) /
    # sq2.build_h3_summary(...) into an isolated out_dir, then compare the
    # per-state H3 verdicts. FL (~4,600 tracts) and AZ (~540) are small, so
    # per-state bootstrap runs are fast to validate.
    print("  [SECTION 4] FL/AZ threshold re-run DISABLED pending the SQ3/H3 rebase "
          "(10_SQ2_threshold.main is national-only after the 2026-07-24 refactor). "
          "See the TODO in run_flaz_threshold().")
    return


def compute_threshold_results(proc_dir: str, log_path: Path) -> dict[str, pd.DataFrame]:
    """
    Section 4 computation: run the FL/AZ Hansen re-run (console output captured to the
    detailed log), then read the redirected *_flaz threshold CSVs back and slice them
    into the frames the section-4 report needs — primary CER results per state, the
    CDI/DII imposed-threshold secondaries, and the robustness-spec rows.
    """
    _run_reused_quietly(
        run_flaz_threshold,
        log_path,
        "SECTION 4 — FL/AZ Hansen burden-threshold re-run (10_SQ2_threshold.main)",
    )

    est_path = os.path.join(proc_dir, _FLAZ_OUTPUT_REDIRECTS["THRESHOLD_ESTIMATES_FILENAME"])
    if not os.path.exists(est_path):
        # Expected after the 2026-07-24 SQ2/H3 refactor: the FL/AZ re-run is
        # disabled (see run_flaz_threshold) pending the per-state H3 rebase, so
        # this legacy estimates file is not produced. Return empty frames so the
        # rest of the SQ3 report still runs; print_threshold_section() prints a
        # clear "pending rebase" notice instead of a table.
        empty = pd.DataFrame()
        return {"estimates": empty, "primary": empty, "secondary": empty, "robustness": empty}
    est = pd.read_csv(est_path)

    # Primary CER: the headline fully_switching fit, sample=full, one per state.
    primary = est[
        (est["outcome"] == "CER") & (est["sample"] == "full") &
        (est["spec"] == THRESHOLD_PRIMARY_SPEC) & (est["scope"].isin(COMPARISON_STATES))
    ].copy()

    # Secondary: CDI/DII (and sub-variants) imposed at the CER threshold, case state.
    secondary = est[
        (est["sample"] == "imposed_tau_CER") & (est["scope"] == FLAZ_THRESHOLD_PRIMARY)
    ].copy()

    # Robustness specifications (reported as a count + pointer in summary mode).
    robustness = est[est["sample"].isin(_ROBUSTNESS_SAMPLE_TAGS)].copy()

    return {"estimates": est, "primary": primary, "secondary": secondary, "robustness": robustness}


def print_threshold_section(results: dict[str, pd.DataFrame], manifest: OutputManifest) -> None:
    """Render section 4: sample -> primary CER -> existence/slope split -> secondary -> robustness."""
    print_section(4, "FIAR threshold analysis")
    if results.get("estimates", pd.DataFrame()).empty:
        print("  SECTION 4 DISABLED pending the SQ3/H3 rebase. The national threshold")
        print("  analysis (10_SQ2_threshold.py) was rewritten on 2026-07-24 to the own-")
        print("  threshold, two-sided H3 pipeline (writes threshold_h3_summary.csv). The")
        print("  FL/AZ per-state re-run has not yet been rebased on that pipeline; see the")
        print("  TODO in run_flaz_threshold(). No FL/AZ threshold table is produced here.")
        return
    print("  Hansen (2000) burden-threshold estimator (SQ2 machinery), one full fit per state.")
    print("  Thresholds shown as % of income; raw decimals are kept in the machine-readable CSVs.")

    primary = results["primary"]

    # -- 4.1 sample --
    print_subsection("4.1", "Analysis sample")
    has_excl = "n_excluded_controls" in primary.columns
    rows = []
    for st in COMPARISON_STATES:
        r = primary[primary["scope"] == st]
        if r.empty:
            continue
        r = r.iloc[0]
        cells = [st, f"{int(r['n_total']):,}", str(int(r["n_clusters"]))]
        if has_excl:
            excl = r["n_excluded_controls"]
            cells.append(f"{int(excl):,}" if np.isfinite(excl) else "n/a")
        rows.append(cells)
    headers = ["State", "Tracts (n)", "County clusters"]
    if has_excl:
        headers.append("Excluded (missing controls)")
    _print_table(rows, headers)
    print_note("Excluded = tracts in the state dropped for a missing/non-finite control or "
               "outcome before the Hansen fit; the full attrition table is in the detailed log.")

    # -- 4.2 primary CER results --
    print_subsection("4.2", "Primary CER threshold results")
    rows = []
    for st in COMPARISON_STATES:
        r = primary[primary["scope"] == st]
        if r.empty:
            continue
        r = r.iloc[0]
        rows.append([
            st, f"{int(r['n_total']):,}", str(int(r["n_clusters"])),
            fmt_ratio_pct(r["tau_hat"]),
            f"[{fmt_ratio_pct(r['ci_lo_robust'])}, {fmt_ratio_pct(r['ci_hi_robust'])}]",
            fmt_p(r["p_robust_cluster"]),
            fmt_signed(r["beta_diff"], 3),
            fmt_p(r["p_one_sided"]),
            fmt_p(protective_one_sided_p(r["p_one_sided"])),
        ])
    _print_table(rows, ["State", "n", "clusters", "tau_hat", "tau 95% CI",
                        "p(exist)", "slope diff", "p(adverse 1s)", "p(protect 1s)"])
    print_note("p(adverse 1s) = pre-registered H3: slope MORE adverse above the threshold; "
               "p(protect 1s) = the opposite one-sided test (slope LESS adverse / protective "
               "above), = 1 - p(adverse 1s). Read whichever matches the sign of 'slope diff'.")

    # -- 4.3 the two inferential questions, separated --
    print_subsection("4.3", "Threshold existence vs directional slope (kept separate)")
    print("  Existence: does a cluster-robust supLM test support a structural break?")
    print("  Direction: is the FIAR-CER slope MORE ADVERSE above the break (pre-registered")
    print("  one-sided H3 test)? Both tails are reported — the opposite one-sided test asks")
    print("  whether the slope is instead significantly LESS adverse (protective) above the")
    print("  break. A significant existence test is NOT itself support for either direction.")
    for st in COMPARISON_STATES:
        r = primary[primary["scope"] == st]
        if r.empty:
            continue
        r = r.iloc[0]
        exists = threshold_existence_conclusion(r["p_robust_cluster"])
        p_protect = protective_one_sided_p(r["p_one_sided"])
        adverse   = significant_yes_no(r["p_one_sided"]) if r["beta_diff"] > 0 else "No"
        protect   = significant_yes_no(p_protect)        if r["beta_diff"] < 0 else "No"
        lines = [
            f"Evidence of a threshold: {exists} (existence p={fmt_p(r['p_robust_cluster'])}).",
            f"Estimated threshold: {fmt_ratio_pct(r['tau_hat'])}"
            + (f" [{fmt_ratio_pct(r['ci_lo_robust'])}, {fmt_ratio_pct(r['ci_hi_robust'])}]." if exists == "Yes"
               else " — a candidate split only; NOT a confirmed structural threshold."),
            f"Evidence of a MORE adverse slope above the threshold: {adverse} "
            f"(one-sided p={fmt_p(r['p_one_sided'])}).",
            f"Evidence of a LESS adverse (protective) slope above the threshold: {protect} "
            f"(one-sided p={fmt_p(p_protect)}).",
        ]
        print_plain_block(f"{st} ({STATE_ROLE_LABEL[st]}):", lines)

    # -- 4.4 secondary outcomes (CDI/DII at the imposed CER threshold) --
    print_subsection("4.4", f"Secondary outcomes at the imposed {STATE_HIGH} CER threshold")
    secondary = results["secondary"]
    headline = (secondary[secondary["outcome"].isin(["CDI", "DII"])]
                if "outcome" in secondary.columns else secondary.iloc[0:0])
    rows = []
    for _, r in headline.iterrows():
        # Adverse direction: the pre-registered Holm-adjusted one-sided p (fallback raw).
        p_adverse = r["holm_p_one_sided"] if np.isfinite(r.get("holm_p_one_sided", np.nan)) else r["p_one_sided"]
        adverse_ok = "Yes" if (r["beta_diff"] > 0 and np.isfinite(p_adverse) and p_adverse < SIGNIFICANCE_ALPHA) else "No"
        # Protective direction: the opposite one-sided tail (raw = 1 - p_one_sided;
        # Holm was pre-registered for the adverse family only, so this is unadjusted).
        p_protect = protective_one_sided_p(r["p_one_sided"])
        protect_ok = "Yes" if (r["beta_diff"] < 0 and np.isfinite(p_protect) and p_protect < SIGNIFICANCE_ALPHA) else "No"
        rows.append([
            r["outcome"], fmt_ratio_pct(r["tau_hat"]), fmt_signed(r["beta_diff"], 3),
            fmt_p(p_adverse), adverse_ok, fmt_p(p_protect), protect_ok,
        ])
    if rows:
        _print_table(rows, ["Outcome", "Imposed tau", "Slope diff",
                            "p(adverse Holm 1s)", "Adverse?", "p(protect 1s)", "Protective?"])
    else:
        print_note("no CDI/DII imposed-threshold rows available.")
    print_note("Adverse = pre-registered Holm-adjusted one-sided test (slope MORE adverse above tau). "
               "Protective = the opposite one-sided tail (slope LESS adverse above); shown RAW "
               "(unadjusted), since the Holm correction was pre-registered for the adverse family only.")
    print_note("Own-threshold consistency checks for the secondary margins are in the detailed log / CSV.")

    # -- 4.5 robustness --
    print_subsection("4.5", "Robustness checks")
    robustness = results["robustness"]
    n_checks = int(robustness[["outcome", "sample", "scope"]].drop_duplicates().shape[0])
    print(f"  Robustness checks completed: {n_checks}")
    print("  These test whether the CER threshold survives alternative specifications")
    print("  (pre-FIRM exclusion, re-geocoding safeguard, income terciles, own-tau, etc.).")
    for label, path in manifest.rel_items():
        if "threshold" in path and ("robustness" in path or "hbs" in path
                                    or "tercile" in path or "external" in path):
            print(f"    detailed results: {path}")
    print_key_result(_threshold_key_result(primary))


def _threshold_key_result(primary: pd.DataFrame) -> str:
    """One sentence separating existence from the directional-slope verdict, reporting
    BOTH one-sided directions (more adverse vs less adverse/protective above the break)."""
    parts = []
    adverse_states, protect_states = [], []
    for st in COMPARISON_STATES:
        r = primary[primary["scope"] == st]
        if r.empty:
            continue
        r = r.iloc[0]
        exists = threshold_existence_conclusion(r["p_robust_cluster"])
        if exists == "Yes":
            parts.append(f"{st}: threshold supported at {fmt_ratio_pct(r['tau_hat'])}")
        else:
            parts.append(f"{st}: no confirmed threshold (candidate {fmt_ratio_pct(r['tau_hat'])})")
        bd, p_adv = r["beta_diff"], r["p_one_sided"]
        p_pro = protective_one_sided_p(p_adv)
        if bd > 0 and np.isfinite(p_adv) and p_adv < SIGNIFICANCE_ALPHA:
            adverse_states.append(st)
        if bd < 0 and np.isfinite(p_pro) and p_pro < SIGNIFICANCE_ALPHA:
            protect_states.append(st)
    adv_txt = (f"significantly MORE adverse above the threshold in {', '.join(adverse_states)}"
               if adverse_states else "not significantly more adverse above the threshold in any state")
    pro_txt = (f"significantly LESS adverse (protective) in {', '.join(protect_states)}"
               if protect_states else "not significantly protective in any state")
    tail = f"; the above-threshold slope is {adv_txt}, and {pro_txt}."
    return "; ".join(parts) + tail


# %%
# =============================================================
# FINAL SUMMARY + OUTPUT FILES
# =============================================================

def print_final_summary(flood: dict, fiar: dict, indicators: dict, threshold: dict) -> None:
    """One consolidated four-point summary, generated from the computed results."""
    print("\n" + "=" * REPORT_WIDTH)
    print("FINAL SUMMARY")
    print("=" * REPORT_WIDTH)

    by_state = {row["state_abbr"]: row for _, row in flood["profile"].iterrows()}
    print("\n1. Flood risk")
    print(f"   {_flood_risk_key_result(by_state)}")

    print("\n2. FIAR")
    print(f"   {_fiar_key_result(fiar['gap'], fiar['corr'])}")

    print("\n3. Coverage-response indicators")
    if indicators["dyn"].empty:
        print("   Dynamic-indicator contrast unavailable (10_SQ2_indicators.py not run).")
    else:
        print(f"   {_indicator_direct_key_result(indicators['dyn'])}")
        if not indicators["assoc"].empty:
            print(f"   {_dose_response_key_result(indicators['assoc'])}")

    print("\n4. Threshold")
    print(f"   {_threshold_key_result(threshold['primary'])}")


def print_output_manifest(manifest: OutputManifest) -> None:
    """The single OUTPUT FILES block, listing every artifact written this run."""
    print("\n" + "=" * REPORT_WIDTH)
    print("OUTPUT FILES")
    print("=" * REPORT_WIDTH)
    for label, path in manifest.rel_items():
        print(f"  {label:<34} {path}")


# %%
# =============================================================
# SHARED GEOGRAPHY HELPERS (used by section 1 here, and imported by
# 11_SQ3_coastal_inland.py for the coastal-vs-inland grouping)
# =============================================================

def _coastal_states_from_nri(nri_csv_path: str) -> set[str]:
    """
    Derive coastal states from FEMA NRI: a state is coastal if at least one
    of its census tracts has CFLD_EALT > 0. US territories are excluded.
    Classification is fully data-driven — no hardcoded state lists.
    """
    df = pd.read_csv(
        nri_csv_path,
        usecols=["STATEABBRV", "STATEFIPS", "CFLD_EALT"],
        low_memory=False,
    )
    df["STATEFIPS"] = df["STATEFIPS"].astype(str).str.zfill(2)
    df = df[~df["STATEFIPS"].isin(TERRITORY_STATE_FIPS)]
    return set(df.loc[df["CFLD_EALT"] > 0, "STATEABBRV"].unique())


def _coastal_state_fips_from_nri(nri_csv_path: str) -> frozenset[str]:
    """
    Coastal states as 2-digit FIPS: a state is coastal if >=1 census tract has
    CFLD_EALT > 0 in the FEMA NRI; territories excluded. FIPS-keyed companion to
    _coastal_states_from_nri (which returns abbreviations) -- the dynamic-indicator
    panel is keyed on state_fips, so the group membership test needs FIPS. Used by
    11_SQ3_coastal_inland.py.
    """
    df = pd.read_csv(nri_csv_path, usecols=["STATEFIPS", "CFLD_EALT"], low_memory=False)
    df["STATEFIPS"] = df["STATEFIPS"].astype(str).str.zfill(2)
    df = df[~df["STATEFIPS"].isin(TERRITORY_STATE_FIPS)]
    return frozenset(df.loc[df["CFLD_EALT"] > 0, "STATEFIPS"].unique())


# %%
# =============================================================
# SHARED INPUT LOADING (also imported by 11_SQ3_coastal_inland.py)
# =============================================================

def load_fiar_by_year(proc_dir: str, years: list[int]) -> dict[int, pd.DataFrame]:
    """
    Load the SHARED per-tract FIAR file written by 09_SQ1_national.py, one per
    year. The FIAR arms of both geographic cuts (section 2 here, the coastal cut in
    11_SQ3_coastal_inland.py) are a re-slicing of this file by geography; nothing
    here recomputes FIAR.
    """
    df_fiar_by_year: dict[int, pd.DataFrame] = {}
    for year in years:
        fiar_path = os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=year))
        if not os.path.exists(fiar_path):
            raise FileNotFoundError(
                f"{fiar_path} not found — run 09_SQ1_national.py first (it writes "
                f"the shared fiar_tract_{{year}}.parquet)."
            )
        df_fiar_by_year[year] = pd.read_parquet(fiar_path)
    return df_fiar_by_year


def _load_dyn_panel(proc_dir: str) -> "pd.DataFrame | None":
    """
    Load the harmonised dynamic coverage-erosion panel (dyn_panel_tract.parquet,
    written by 10_SQ2_indicators.py) once. Used by section 3.2 here and by the
    coastal cut in 11_SQ3_coastal_inland.py (both re-slice the same panel by
    geography). Returns None (with a logged note) if the panel is missing, so each
    contrast can be skipped gracefully when 10_SQ2_indicators.py has not been run.
    """
    panel_path = os.path.join(proc_dir, DYN_PANEL_FILENAME)
    if not os.path.exists(panel_path):
        log.warning("dynamic-indicator contrasts skipped: %s not found -- run 10_SQ2_indicators.py first.",
                    DYN_PANEL_FILENAME)
        return None
    return pd.read_parquet(panel_path)


# %%
# =============================================================
# RESULT-DIRECTORY WRITER (organised, human-oriented reporting layer)
# =============================================================

def _write_sq3_result_dir(
    sq3_dir: Path, proc_dir: str,
    flood: dict, fiar: dict, indicators: dict, threshold: dict,
    manifest: OutputManifest,
) -> None:
    """
    Write the organised, numbered SQ3 result files under output/sq3/<pair>/ (an
    ADDITIONAL layer alongside the canonical data/processed files that downstream
    scripts depend on). Copies of the threshold artifacts are not made; the numbered
    tables are the SQ3-computed slices. Every write is recorded in *manifest*.
    """
    sq3_dir.mkdir(parents=True, exist_ok=True)

    def _save(df: pd.DataFrame, name: str, label: str) -> None:
        if df is None or df.empty:
            return
        path = sq3_dir / name
        df.to_csv(path, index=False)
        manifest.add(label, path)

    _save(flood["profile"],       "01_flood_risk_profile.csv",         "flood-risk profile")
    _save(fiar["levels"],         "02_fiar_levels.csv",                "FIAR levels")
    _save(fiar["gap"],            "02_fiar_percentile_comparison.csv", "FIAR percentile comparison")
    _save(fiar["corr"],           "02_fiar_risk_correlation.csv",      "FIAR-risk correlation")
    _save(indicators["dyn"],      "03_indicator_comparison.csv",       "indicator comparison")
    _save(indicators["assoc"],    "03_fiar_indicator_association.csv", "FIAR-indicator association")
    _save(threshold["primary"],   "04_threshold_primary.csv",          "threshold primary (CER)")
    _save(threshold["secondary"], "04_threshold_secondary.csv",        "threshold secondary")
    _save(threshold["robustness"], "04_threshold_robustness.csv",      "threshold robustness")


# %%
# =============================================================
# MAIN
# =============================================================

def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """Every file this stage declares it reads, the script that produces it, and
    the files it is derived FROM (which the staleness guard compares against).

    Shared with 11_SQ3_coastal_inland.py and 11b_SQ3_robustness.py, which read
    the same three inputs through this module's own loaders. One list, so a
    second copy cannot drift away from what is actually opened.
    """
    proc = os.path.join(base_dir, PROCESSED_DATA_DIR)
    raw = os.path.join(base_dir, RAW_DATA_DIR)
    nfip = os.path.join(proc, "nfip_sfh_analysis.parquet")

    inputs = [core_io.StageInput(
        path=os.path.join(proc, DYN_PANEL_FILENAME),
        produced_by="10_SQ2_indicators.py",
        depends_on=(nfip,))]
    for year in YEARS:
        inputs.append(core_io.StageInput(
            path=os.path.join(proc, FIAR_TRACT_FILENAME_TMPL.format(year=year)),
            produced_by="09_SQ1_national.py --income-basis B19013",
            depends_on=(nfip,)))
    inputs.append(core_io.StageInput(
        path=os.path.join(raw, NRI_CSV_FILENAME),
        produced_by=("a manual FEMA download — NRI_Table_CensusTracts.csv; "
                     "see 08_NRI.py for the source URL")))
    return inputs


def main(allow_dirty: bool = False, force: bool = False) -> None:
    """
    SQ3 STATE comparison. Loads the shared FIAR tract files and the dynamic-indicator
    panel, computes all four sections (1 flood-risk profile, 2 FIAR, 3 coverage-
    response indicators, 4 FIAR threshold), then renders one consistent report in that
    order followed by a final summary and an output-file manifest. National FIAR
    (09_SQ1_national.py), the dynamic panel (10_SQ2_indicators.py) and the national
    threshold machinery (10_SQ2_threshold.py) must already exist. The COASTAL vs INLAND
    cut is a separate file — run 11_SQ3_coastal_inland.py.
    """
    _validate_report_mode()
    _force_utf8_stdout()
    _started = time.time()

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(base_dir, PROCESSED_DATA_DIR)
    raw_dir  = os.path.join(base_dir, RAW_DATA_DIR)
    os.makedirs(proc_dir, exist_ok=True)

    # Artefacts that correspond to no commit cannot support a reproducibility
    # claim; an input superseded by something it was derived from produces
    # numbers about a sample that no longer exists. Both checked before any work.
    _git = core_io.require_clean_working_tree(base_dir, allow_dirty,
                                              "11_SQ3_statecomparison.py")
    _inputs = stage_inputs(base_dir)
    _declared = core_io.validate_inputs(_inputs, base_dir)
    _stale = core_io.assert_inputs_not_stale(_inputs, base_dir, force,
                                             "11_SQ3_statecomparison.py")

    sq3_dir      = Path(base_dir) / SQ3_RESULT_SUBDIR
    log_path     = sq3_dir / SQ3_DETAILED_LOG_FILENAME
    summary_path = sq3_dir / SQ3_SUMMARY_FILENAME
    _configure_logging(log_path)
    manifest = OutputManifest(base_dir)

    log.info("SQ3 state comparison started (REPORT_MODE=%s; %s)",
             REPORT_MODE, _comparison_label())

    # ------------------------------------------------------------------
    # Load inputs (details -> log, not console).
    # ------------------------------------------------------------------
    df_fiar_by_year = load_fiar_by_year(proc_dir, YEARS)
    for year in YEARS:
        log.info("%s: loaded %d FIAR tracts", year, len(df_fiar_by_year[year]))
    nri_path = os.path.join(raw_dir, NRI_CSV_FILENAME)
    df_nri = load_fema_nri_state_eal(raw_dir)          # reused by section 1 profile + section 2 correlation
    coastal_states = _coastal_states_from_nri(nri_path)
    dyn_panel = _load_dyn_panel(proc_dir)

    # ------------------------------------------------------------------
    # COMPUTE all four sections (each returns structured results, prints nothing).
    # The reused SQ1 dose-response and SQ2 threshold pipelines run here; their
    # console output is captured to the detailed log, never the SQ3 console.
    # ------------------------------------------------------------------
    flood      = compute_flood_risk_results(df_nri, COMPARISON_STATES, coastal_states)
    manifest.add("flood-risk profile (canonical)",
                 _save_csv(flood["profile"], proc_dir, STATE_FLOOD_PROFILE_FILENAME))

    fiar = compute_fiar_results(df_fiar_by_year, YEARS, df_nri)
    manifest.add("FIAR state-rank summary (canonical)",
                 _save_csv(fiar["rank_summary"], proc_dir, FIAR_H2_STATE_RANK_FILENAME))
    manifest.add("FIAR rank-gap test (canonical)",
                 _save_csv(fiar["gap"], proc_dir, FIAR_H2_FLAZ_TEST_FILENAME))
    manifest.add("FIAR rank-EAL correlation (canonical)",
                 _save_csv(fiar["corr"], proc_dir, FIAR_H2_CORR_FILENAME))

    indicators = compute_indicator_results(dyn_panel, proc_dir, log_path)
    if not indicators["dyn"].empty:
        manifest.add("dynamic-indicator contrast (canonical)",
                     _save_csv(indicators["dyn"], proc_dir, DYN_FLAZ_FILENAME))
    manifest.add("dose-response gradient (canonical)",
                 os.path.join(proc_dir, _FLAZ_DOSE_REDIRECTS["GRADIENT_FILENAME"]))
    manifest.add("dose-response association (canonical)",
                 os.path.join(proc_dir, _FLAZ_DOSE_REDIRECTS["ASSOCIATION_FILENAME"]))

    threshold = compute_threshold_results(proc_dir, log_path)
    manifest.add("threshold estimates (canonical)",
                 os.path.join(proc_dir, _FLAZ_OUTPUT_REDIRECTS["THRESHOLD_ESTIMATES_FILENAME"]))
    manifest.add("threshold HBS (canonical)",
                 os.path.join(proc_dir, _FLAZ_OUTPUT_REDIRECTS["THRESHOLD_HBS_FILENAME"]))
    manifest.add("threshold income-tercile (canonical)",
                 os.path.join(proc_dir, _FLAZ_OUTPUT_REDIRECTS["THRESHOLD_INCOME_TERCILE_FILENAME"]))
    manifest.add("threshold external comparison (canonical)",
                 os.path.join(proc_dir, _FLAZ_OUTPUT_REDIRECTS["THRESHOLD_EXTERNAL_COMPARISON_FILENAME"]))

    # Organised SQ3 reporting layer.
    _write_sq3_result_dir(sq3_dir, proc_dir, flood, fiar, indicators, threshold, manifest)
    manifest.add("SQ3 summary", summary_path)
    manifest.add("SQ3 detailed log", log_path)

    # ------------------------------------------------------------------
    # REPORT (teed to the summary text file).
    # ------------------------------------------------------------------
    with _tee_stdout_to(summary_path):
        print_report_title(f"SQ3 — state comparison: {_comparison_label(full=True)}")
        print_flood_risk_section(flood)
        print_fiar_section(fiar)
        print_indicator_section(indicators)
        print_threshold_section(threshold, manifest)
        print_final_summary(flood, fiar, indicators, threshold)
        print_output_manifest(manifest)

    # The provenance record. OutputManifest above is a LIST of the files this run
    # wrote, printed for a human; it carries no digest, no git state and no
    # environment, so it cannot tie an artefact to a commit. This is the record
    # that can.
    _manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="11_SQ3_statecomparison.py",
        base_dir=base_dir,
        input_paths=[i.path for i in _inputs if os.path.exists(i.path)],
        outputs=[rel.replace(os.sep, "/") for _, rel in manifest.rel_items()],
        runtime_seconds=time.time() - _started,
        git=_git,
        seed=RANDOM_SEED,
        stale_inputs=_stale,
        extra={
            "role": "SQ3 state comparison",
            "declared_inputs": _declared,
            "config": {
                "comparison": _comparison_label(full=True),
                "state_high": STATE_HIGH,
                "states_low": list(COMPARISON_LOW_STATES),
                "report_mode": REPORT_MODE,
                "years": list(YEARS),
            },
        },
    )
    _manifest_rel = core_io.write_manifest(
        os.path.join(base_dir, OUT_MANIFEST), _manifest, base_dir)

    log.info("SQ3 state comparison complete.")
    print(f"\n  Manifest: {_manifest_rel}")
    print("\nDone. (Coastal vs inland is a separate file — run 11_SQ3_coastal_inland.py.)")


def _save_csv(df: pd.DataFrame, proc_dir: str, filename: str) -> str:
    """Write *df* to proc_dir/filename and return the path (for the manifest)."""
    path = os.path.join(proc_dir, filename)
    df.to_csv(path, index=False)
    return path


# Full state names for the report title (falls back to the abbreviation).
_STATE_FULL_NAME: dict[str, str] = {"FL": "Florida", "AZ": "Arizona", "IL": "Illinois"}


def _state_full_name(abbr: str) -> str:
    return _STATE_FULL_NAME.get(abbr, abbr)


def _comparison_label(full: bool = False) -> str:
    """Human label for the comparison, e.g. 'FL vs AZ, IL' (or full state names).
    Reused by 11b_SQ3_robustness.py for its title/headings so the two reports match."""
    namer = _state_full_name if full else (lambda s: s)
    lows = ", ".join(namer(s) for s in COMPARISON_LOW_STATES)
    return f"{namer(STATE_HIGH)} vs {lows}"


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(
        description="SQ3 state comparison (flood risk, FIAR, indicators, threshold).")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. Outputs from "
                              "such a run correspond to no commit and must not be cited as "
                              "reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than something it "
                              "was derived from. The manifest records which.")
    _args = _parser.parse_args()
    ALLOW_DIRTY = _args.allow_dirty
    FORCE_STALE = _args.force
    # No console tee here: this stage already routes its full detail to
    # SQ3_DETAILED_LOG_FILENAME through _configure_logging(), at a fixed path, in
    # write mode. A second tee would duplicate every line into a second file.
    main(allow_dirty=_args.allow_dirty, force=_args.force)
