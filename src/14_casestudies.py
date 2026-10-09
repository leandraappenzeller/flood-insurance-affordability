"""14_casestudies.py - appendix case studies: FIAR across states, FL vs AZ and IL

PURPOSE   ILLUSTRATIVE CASE STUDIES (appendix; NOT a core subquestion). It
          supplies no primary hypothesis evidence; the thesis's SQ3 is the
          equity analysis (11_SQ3_equity.py). The question: does the
          flood-insurance affordability burden differ SYSTEMATICALLY across
          geographies - between a case state and one or more partner states (FL
          vs AZ and IL by default; CASE_STATE / PARTNER_STATES re-target the
          whole comparison) - rather than being uniform nationally?
INPUTS    data/processed/dyn_panel_unit.parquet  <- 10_SQ2_indicators
          data/processed/fiar_tract_B19013_<year>.parquet  <- 09
          data/processed/nfip_sfh_analysis.parquet  <- 03
          data/processed/nri_flood_index_state.parquet  <- 08
          data/processed/nri_flood_index_tract.parquet  <- 08
          data/processed/tract_units_<year>_<year>.parquet  <- 07b
          data/processed/unit_panel_<year>_<year>.parquet  <- 07b
          data/raw/acs22_cousub22_tract22_st09.txt  <- raw download
          data/raw/tab20_tract20_tract10_natl.txt  <- raw download
            fiar_tract: the shared per-tract FIAR file; dyn_panel_unit: the C20 change panel; the
            NRI files: the canonical flood risk indicator (never re-derived from FEMA's CSV here).
            Section 3.3 re-runs 09c's run_dose_response and so reads 09c's inputs, declared through
            09c's stage_inputs since D4.8 (D4.6-2)
OUTPUTS   output/tables/casestudies/fl_az_il/01_flood_risk_profile.csv
          output/tables/casestudies/fl_az_il/02_fiar_levels.csv
          output/tables/casestudies/fl_az_il/02_fiar_percentile_comparison.csv
          output/tables/casestudies/fl_az_il/02_fiar_risk_correlation.csv
          output/tables/casestudies/fl_az_il/03_fiar_indicator_association.csv
          output/tables/casestudies/fl_az_il/03_indicator_comparison.csv
          output/tables/casestudies/fl_az_il/casestudies_flazil_flood_risk_profile.csv
          output/tables/casestudies/fl_az_il/casestudies_manifest.json
          output/tables/casestudies/fl_az_il/dyn_fl_az_il.csv
          output/tables/casestudies/fl_az_il/fiar_h4_fl_az_il_rank_test.csv
          output/tables/casestudies/fl_az_il/fiar_h4_state_rank_eal_corr.csv
          output/tables/casestudies/fl_az_il/fiar_h4_state_rank_levels_ci.csv
          output/tables/casestudies/fl_az_il/fiar_h4_state_rank_summary.csv  -> 14b
          output/tables/sq1/primary/response/fiar_response_association_flazil.csv
          output/tables/sq1/primary/response/fiar_response_gradient_flazil.csv
          output/tables/sq1/primary/response/fiar_response_slope_diagnostics_flazil.csv
          output/tables/sq1/primary/response/fiar_response_slope_residuals_flazil.parquet
            file names carry the comparison slug (flazil / fl_az_il) and re-slug when the
            configured states change. Section 1: the flood-risk profile; 2: the fiar_h4 rank tables
            (the summary is read by 14b); 3: dyn_fl_az_il; 01-03: the reporting layer. The four
            *_flazil files under sq1/primary/response/ are written by 09c on this stage's behalf
            (CONTRACT; the parquet is untracked)
            logs output/logs/casestudies_fl_az_il_summary.txt, _detailed.log
RUN       python src/14_casestudies.py [--allow-dirty] [--force]; run order 07 ->
            08_NRI -> 09 -> 10_SQ2_indicators -> 14 -> 14b. 10_SQ2_threshold is
            NOT an input (D-E3). Primary-only (core_io.PRIMARY_ONLY_STAGES).
CONTENTS  1 SETUP                                  (imports)
          2 CONSTANTS                              RANDOM_SEED
          3 STATE-COMPARISON CONFIG                CASE_STATE
          4 REPORTING INFRASTRUCTURE               _validate_report_mode
          5 SECTION 1 - FLOOD-RISK PROFILE         load_fema_nri_state_eal
          6 SECTION 2 - FIAR                       policy_weighted_rank
          7 SECTION 3 - COVERAGE-RESPONSE INDICATORS  _FLAZ_DOSE_REDIRECTS
          8 FINAL SUMMARY AND OUTPUT FILES         print_final_summary
          9 SHARED GEOGRAPHY HELPERS               _load_nri_tract_index
          10 SHARED INPUT LOADING                  load_fiar_by_year
          11 RESULT-DIRECTORY WRITER               _write_sq3_result_dir
          12 MAIN                                  state_rank_summary_path
CONTRACT  SECTION 3.3 RE-RUNS 09c, IT DOES NOT COPY. run_flaz_dose_response
          sets RESPONSE_SCOPES and the four output-name attributes listed in
          _FLAZ_DOSE_REDIRECTS on its own load_sibling copy of
          09c_FIAR_response_link.py, then calls 09c's run_dose_response, so
          09c writes the *_flazil tables into its own RESPONSE_RESULTS_SUBDIR.
          A 09c output without a redirect would overwrite 09c's national table
          (F-25b: it happened once, for the slope diagnostics; CL-4.6 added the
          redirect). 14b_casestudies_robustness.py reuses this module through
          load_sibling (reporting infrastructure, config, NRI loaders,
          state_rank_summary_path, stage_inputs). There is NO per-state Hansen
          threshold arm (author decision D-E3, 2026-07-30): AZ carries ~540
          tracts across <=15 counties, so a county-cluster bootstrap on that
          few clusters is below any defensible floor; the burden threshold is
          reported nationally (10_SQ2_threshold.py) only.
REGISTER  D-E3; D-E4; D-RULE; F-25b; CL-4.6; C20; author decision 3
          (2026-08-25, primary-only)

SUBSTANTIVE ORDER (console, result files, and final summary all follow it)
--------------------------------------------------------------------------
  1. FLOOD-RISK PROFILE — the FEMA-NRI flood-RISK profile of the compared states
     (EAL total + national rank, per-tract EAL + rank, coastal flag) as the
     physical-hazard backdrop that motivates the pairing BEFORE any insurance
     ratio enters.
  2. FIAR (flood insurance affordability ratio) — state FIAR levels, the two
     states' positions in the national FIAR distribution, and the FIAR-vs-FEMA-
     flood-risk correlation (H4). Its denominator is COUNTED FROM THE DATA (the
     units with tracts in the analysis panel) rather than carried as a literal —
     see section 2.3. That count is now the FULL 51: Connecticut contributed no
     tracts until the Stage-07 geography repair of 2026-08-09, which restored its
     285 tracts by harmonising the 2022 legacy-county -> planning-region recoding,
     so the correlation that used to run on 50 units runs on 51. Because the
     denominator is read out of the data, no code changed when that happened;
     this paragraph is what was stale (D-E4, marked SUPERSEDED 2026-08-11).
  3. COVERAGE-RESPONSE INDICATORS — the change indicators
     (CER/CDI/DII/CTU) in two cuts: (3.2) the direct FL-vs-AZ contrast of the
     indicators themselves (county-as-unit test, reusing 10_SQ2_indicators.py's
     primitives), then (3.3) the FIAR dose-response gradient (09c_FIAR_response_link.py's
     FIAR x coverage-response link) run on the FL and AZ subsamples.

Section 2 reads the SHARED FIAR tract file written by 09_SQ1_national.py and is
purely a re-slicing of it by geography. Section 3 re-slices the dynamic-indicator
UNIT panel (dyn_panel_unit.parquet from 10_SQ2_indicators.py) and, for the
dose-response cut, reuses the SQ1 estimator.

C20 - TREATMENT A (merged tract units, 2026-09-30). Section 3 is CHANGE-based and
runs on 07b_tract_units.py's units: a retired 2010 tract code carrying policies
is merged with its 2020 successors, because FEMA's re-geocoding between the
snapshots otherwise reads as exit at the old code and gain at the new ones. 3.2
reads dyn_panel_unit.parquet (unit sums, flags, State and county of the unit's
largest 2020 member); 3.3 runs 09c's link panel, which is 07b's unit panel.
Sections 1 and 2 (flood profile, FIAR levels and ranks) are LEVEL outputs and
are untouched.

REPORTING ARCHITECTURE
----------------------
Computation is separated from reporting. The compute_*_results() functions return
structured results (dict[str, pd.DataFrame]) and print nothing; the print_*_section()
functions render them. Visible console verbosity is controlled by REPORT_MODE
("summary" | "full" | "debug"); full technical detail always goes to a detailed log
file and to the machine-readable CSVs. The reused SQ1/SQ2 modules never inject their
own standalone reports into the case-study console: the dose-response reuse is silenced via
09c_FIAR_response_link.run_dose_response(verbose=...). No SQ2 threshold pipeline runs
here (there is no per-state Hansen arm, author decision D-E3).
"""

# %%
# #####################################################################
# 1  SETUP
# #####################################################################
import argparse
import contextlib
import io
import logging
import os
import sys
import time
from pathlib import Path

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))   # for sibling modules
import numpy as np
import pandas as pd

# The neutral provenance layer — files, hashes, git, console; nothing about SQ1.
import core_io
from config import PROCESSED_DATA_DIR, RAW_DATA_DIR

# YEARS comes from the RUN CONTEXT, not from config, so a pass runs on its own
# pair. With FIA_PAIR unset this is exactly `config.YEARS` — same values, same
# list type — so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# --- reuse shared functions from the numbered sibling scripts (by file path,
#     since "09_SQ1_national" is not a valid import identifier) ---
# Section 3.3 reuses the SQ1 dose-response estimator of 09c_FIAR_response_link.py.
_SQ1 = core_io.load_sibling("09c_FIAR_response_link.py", "_sq1_response_link")

# The weighted-quantile implementation is the single canonical one in
# core_stats.py (a plain, side-effect-free module), shared by 09/09b/09c/09d/09e
# and here. Equal tract weighting is the same function called with unit weights.
#
# Giving the case studies their own copy was never an option: two implementations of a weighted
# quantile would differ in their interpolation rule, and the difference would be
# silently attributed to the state contrast rather than to the code. That drift
# is what the shared modules were created to end.
import core_stats

policy_weighted_quantiles = core_stats.weighted_quantiles

# 10_SQ2_indicators.py computes the national change indicators and writes
# the unit panel (dyn_panel_unit.parquet, C20). The FL-vs-AZ CONTRAST of those
# indicators (section 3.2) is a comparison, so it lives here (SQ2 is national-only).
# We reuse SQ2's own rollup /
# bootstrap primitives so the numbers match the national machinery exactly (same pattern as
# policy_weighted_quantiles above).
#
# The primitives are public in sq2_core, the SQ2 family core. The _ind_* names are
# the LOCAL spelling: they mark, at every call site in this file, that the
# machinery is shared with the national run rather than defined here.
import sq2_core

_ind_rollup_cache        = sq2_core.rollup_cache
_ind_state_county_boot   = sq2_core.state_county_bootstrap
# NaN-filtering variant the dynamic tests need
_ind_mwu_normal_approx   = sq2_core.mwu_normal_approx
_IND_INDICATORS          = sq2_core.INDICATORS
# (code -> (name, one-line meaning)); + = adverse / erosion
_IND_INDICATOR_META      = sq2_core.INDICATOR_META

# 10_SQ2_indicators is STILL loaded, for two public run-configuration constants —
# N_BOOT_GRID and RANDOM_SEED — so the FL/AZ contrast bootstraps with the same
# replicate count and seed as the national run it is compared against. Those are
# stage knobs, not shared vocabulary, so they stayed with the stage.
_IND = core_io.load_sibling("10_SQ2_indicators.py", "_sq2_indicators")

# #####################################################################
# 2  CONSTANTS
# #####################################################################
RANDOM_SEED: int = 42      # freely adjustable -- affects bootstrap draws, not point estimates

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

# Canonical Census 2-digit STATEFIPS for every analysis-state abbreviation (50
# states + DC). Used where a comparison is keyed on state_fips rather than the
# abbreviation (the dynamic-indicator panel in section 3.2). Census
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
# by 14b_casestudies_robustness.py, which calls load_fema_nri_state_eal with those margins.
NRI_FLOOD_HAZARD_PREFIXES: list[str] = ["CFLD", "IFLD"]
NRI_FLOOD_TSUN_ROBUST_PREFIXES: list[str] = ["CFLD", "IFLD", "TSUN"]

# THIS FILE NEVER READS THE RAW CSV. The name is kept because it is a PATH, used
# for two things and no third: the staleness chain — stage_inputs() declares 08's
# parquets as depends_on=(this file,), so a raw NRI download newer than the
# parquets is caught rather than silently mixed — and the provenance line printed
# with the flood-risk profile, which names the ultimate source of the numbers.
# A grep for this token in src/ therefore hits 08 (which does read it), this
# declaration, and 13_figures (whose reads move at the figures step). Deleting it
# here would not remove a read; it would remove the guard that notices a stale
# download.
NRI_CSV_FILENAME = core_io.NRI_TABLE_FILENAME

# 08_NRI.py is the SINGLE canonical source of the flood index. This stage reads its
# prepared artefacts rather than re-deriving the sums from the raw CSV, so there
# is exactly ONE definition of the NRI Flood Risk Indicator in the project.
#
# This is not only tidiness. The raw-CSV path summed ~72k tract rows in DuckDB,
# whose parallel aggregation is not associative in floating point: repeated calls
# in a SINGLE process returned state totals differing in the last ULP (measured
# 2026-07-30 on CA, GA, NY, PA, TX). An artefact that changes between identical
# runs cannot be cited. 08's parquet stores the sum once, so it is bit-stable.
NRI_TRACT_INDEX_FILENAME = core_io.NRI_TRACT_FILENAME
NRI_STATE_INDEX_FILENAME = core_io.NRI_STATE_FILENAME

# Hazard-prefix set -> the column 08_NRI.py already materialised for it. It never
# re-sums components; it selects the margin it wants. Keyed by frozenset so the
# caller can keep passing the prefix lists it always passed.
_NRI_MARGIN_COLUMN: dict[frozenset, str] = {
    frozenset(NRI_FLOOD_HAZARD_PREFIXES):      "FLOOD_EALT",
    frozenset(NRI_FLOOD_TSUN_ROBUST_PREFIXES): "FLOOD_EALT_tsun_robust",
}

# #####################################################################
# 3  STATE-COMPARISON CONFIG  (change these to compare a different set)
# #####################################################################
# The comparison contrasts ONE case state against ONE OR MORE partner states.
# Edit CASE_STATE / PARTNER_STATES and the whole analysis adapts automatically —
# the flood-risk profile opener (1), the section-2 rank-gap tests (one
# case-vs-each-partner test), and the section-3 dynamic-indicator + dose-response
# contrasts. Every state must be a distinct member of US_STATES_AND_DC, and
# CASE_STATE must not also appear in PARTNER_STATES.
#
# NAMING (renamed 2026-07-30). These constants were STATE_HIGH /
# COMPARISON_LOW_STATES / STATE_LOW, which named the states after a burden
# ordering that section 2 is supposed to MEASURE. "Case" and "partner" encode
# only the sampling design — which state motivated the pairing and which it is
# contrasted against — so nothing in the configuration presumes who carries the
# higher burden. That ordering is an OUTPUT of section 2, never an input.
#
# The FIRST partner (PARTNER_STATES[0], exposed as PRIMARY_PARTNER_STATE) is the
# PRIMARY partner: it defines the output-file slug (_PAIR_SLUG) and the legacy
# (unsuffixed) rank-gap columns that backward-compatible downstream readers
# (14b_casestudies_robustness.py, 13_figures.py) key on. Any additional partner is added
# as extra rows/columns within the SAME output files, so those file names never
# change.
#
# The physical output filenames carry the fixed comparison slug ("flazil" /
# "fl_az_il"; the OUTPUT list in the header names them), so run-order and
# figure wiring stay stable; only their CONTENTS follow the states configured here.
CASE_STATE: str = "FL"                              # the state that motivated the pairing
PARTNER_STATES: list[str] = ["AZ", "IL"]            # partner state(s); [0] is primary
PRIMARY_PARTNER_STATE: str = PARTNER_STATES[0]      # primary partner (defines the slug)
COMPARED_STATES: list[str] = [CASE_STATE, *PARTNER_STATES]   # case + every partner

# Neutral role label per state, for headings that must not prejudge the FIAR result.
STATE_ROLE_LABEL: dict[str, str] = {
    CASE_STATE: "case state",
    **{s: "partner state" for s in PARTNER_STATES},
}

# Comparison slug woven into every output filename so each artifact self-documents
# which states it covers. Built from the FULL comparison set (case + every comparison
# state), NOT just a pair, so adding a state re-slugs every output name to match.
# Two forms are kept: _PAIR_SLUG is compact ("flazil"; the figure subdir + the
# threshold/dose stems) and _PAIR_SLUG_US is underscored ("fl_az_il"; the loose
# rank/dyn CSVs and the output/sq3/<slug>/ report folder). At FL + AZ + IL these are
# "flazil" / "fl_az_il"; change CASE_STATE / PARTNER_STATES and every output
# name re-slugs (e.g. FL + TX -> "fltx" / "fl_tx").
_PAIR_SLUG:    str = "".join(COMPARED_STATES).lower()       # "flazil"
_PAIR_SLUG_US: str = "_".join(COMPARED_STATES).lower()      # "fl_az_il"

# Filenames (relative to PROCESSED_DATA_DIR)
FIAR_TRACT_FILENAME_TMPL = core_io.FIAR_TRACT_FILENAME_TMPL.format(basis="B19013",
                                                                   year="{year}")
# section 1 (NRI flood risk)
STATE_FLOOD_PROFILE_FILENAME = f"casestudies_{_PAIR_SLUG}_flood_risk_profile.csv"
# H4 is the LEGACY analytical label for this rank/correlation test. It is NOT a
# core current subquestion hypothesis since the 2026-08-14 restructure: the
# filenames keep it, and the prose reads it as an illustrative case-study test.
# Under the old numbering (SQ2 owns
# H2 — the 2023->2024 year-change test in 10b_SQ2_robustness.py). These stems were
# "fiar_h2_*" until 2026-07-30; the CONTENT and schemas are unchanged.
FIAR_H4_STATE_RANK_FILENAME = "fiar_h4_state_rank_summary.csv"
FIAR_H4_FLAZ_TEST_FILENAME = f"fiar_h4_{_PAIR_SLUG_US}_rank_test.csv"
FIAR_H4_CORR_FILENAME = "fiar_h4_state_rank_eal_corr.csv"
# Per-state median-rank LEVELS with bootstrap CIs (2026-08-03). The rank_test
# table above carries the case-minus-comparison GAP; this carries each state's own
# position. It exists because 13_figures.py was computing these CIs itself — an
# inferential quantity produced inside a figure script, in no table and under no
# baseline (legitimacy-audit finding A7).
FIAR_H4_RANK_LEVELS_CI_FILENAME = "fiar_h4_state_rank_levels_ci.csv"
# Change-indicator contrast (section 3.2). The harmonised panel is
# written by 10_SQ2_indicators.py; the contrast re-slices it by geography.
DYN_PANEL_FILENAME = core_io.DYN_PANEL_UNIT_FILENAME   # C20: the change panel on units
DYN_FLAZ_FILENAME  = f"dyn_{_PAIR_SLUG_US}.csv"   # pair-slugged (see _PAIR_SLUG_US)

# Organised, human-oriented case-study reporting layer (additional to the canonical
# data/processed files). Relative to the project base dir.
ANALYSIS_NAME: str = ("Appendix case studies — state comparison of flood risk, "
                      "FIAR, indicators and threshold")

# The provenance record. It sits beside this stage's own result directory rather
# than under output/tables/, because that is where every other case-study artefact
# already lives; moving the tree is out of scope for the pass that added this.
OUT_MANIFEST: str = os.path.join("output", "tables", "casestudies",
                                 _PAIR_SLUG_US, "casestudies_manifest.json")

# D-RULE + D-SQ3-A (2026-08-02): the separate output/sq3/ reporting layer was
# DISSOLVED, and these tables joined every other family's under output/tables/.
# RENAMED 2026-08-14: the tree moved from output/tables/sq3/ to
# output/tables/casestudies/, because `sq3/` now belongs to the Equity analysis.
# The boundary rule is unchanged; only the family name is.
CASESTUDY_RESULT_SUBDIR: str = os.path.join("output", "tables", "casestudies",
                                            _PAIR_SLUG_US)
# The CANONICAL case-study tables (flood profile, the three fiar_h4_* tables,
# the dynamic-indicator contrast) live in the same directory as the report
# layer, so one `output/tables/casestudies/<pair>/` holds the whole cut.
CASESTUDY_CANONICAL_SUBDIR: str = CASESTUDY_RESULT_SUBDIR
CASESTUDY_LOG_SUBDIR: str = os.path.join("output", "logs")
CASESTUDY_SUMMARY_FILENAME: str = f"casestudies_{_PAIR_SLUG_US}_summary.txt"
CASESTUDY_DETAILED_LOG_FILENAME: str = f"casestudies_{_PAIR_SLUG_US}_detailed.log"


def _validate_comparison_states() -> None:
    """Fail fast if the state-comparison config names an unknown or duplicated state."""
    if not PARTNER_STATES:
        raise ValueError(
            "State-comparison config: PARTNER_STATES must name at least one "
            "partner state."
        )
    unknown = [s for s in COMPARED_STATES if s not in US_STATES_AND_DC]
    if unknown:
        raise ValueError(
            f"State-comparison config: {unknown} not in US_STATES_AND_DC (50 states + DC). "
            f"Set CASE_STATE / PARTNER_STATES to valid analysis-state abbreviations."
        )
    if CASE_STATE in PARTNER_STATES:
        raise ValueError(
            f"State-comparison config: CASE_STATE ({CASE_STATE!r}) must not also be a "
            f"partner state (PARTNER_STATES={PARTNER_STATES!r})."
        )
    dups = sorted({s for s in PARTNER_STATES if PARTNER_STATES.count(s) > 1})
    if dups:
        raise ValueError(
            f"State-comparison config: duplicated partner state(s) {dups} in "
            f"PARTNER_STATES={PARTNER_STATES!r}."
        )


_validate_comparison_states()


# %%
# #####################################################################
# 4  REPORTING INFRASTRUCTURE (headings, formatting, logging, significance)
# #####################################################################
# One consistent hierarchy for the whole case-study console output:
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
log = logging.getLogger("casestudies")


def _validate_report_mode() -> None:
    """Fail clearly for an unsupported REPORT_MODE."""
    if REPORT_MODE not in _VALID_REPORT_MODES:
        raise ValueError(
            f"REPORT_MODE={REPORT_MODE!r} is not supported; "
            f"choose one of {sorted(_VALID_REPORT_MODES)}."
        )


def is_full_report() -> bool:
    """True when secondary results and robustness summaries should be shown.

    Reads REPORT_MODE ("full" or "debug"). No argument; returns the flag."""
    return REPORT_MODE in {"full", "debug"}


def is_debug_report() -> bool:
    """True when all diagnostics are shown and the reused modules print to console.

    Reads REPORT_MODE ("debug"). No argument; returns the flag."""
    return REPORT_MODE == "debug"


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
    """Level-0 banner at the very top of the case-study report.

    *title* is printed upper-case, centred between two REPORT_WIDTH rules.
    Returns nothing."""
    print("\n" + "=" * REPORT_WIDTH)
    print(title.upper().center(REPORT_WIDTH))
    print("=" * REPORT_WIDTH)


def print_section(number: int, title: str) -> None:
    """Level-1 heading: one of the four numbered top-level sections.

    *number* and *title* are printed as "<number>. <TITLE>" between two rules.
    Returns nothing."""
    print("\n" + "=" * REPORT_WIDTH)
    print(f"{number}. {title.upper()}")
    print("=" * REPORT_WIDTH)


def print_subsection(number: str, title: str) -> None:
    """Level-2 heading: a numbered subsection such as '2.1'.

    *number* and *title* are printed above a rule. Returns nothing."""
    print(f"\n{number}  {title}")
    print("-" * REPORT_WIDTH)


def print_key_result(text: str) -> None:
    """Level-3: the single headline takeaway that closes a section.

    *text* is printed after "Key result:". Returns nothing."""
    print(f"\n  Key result: {text}")


def print_note(text: str) -> None:
    """Level-3: a short clarifying note.

    *text* is printed after "Note:". Returns nothing."""
    print(f"  Note: {text}")


# ---- value formatting ------------------------------------------------------

def fmt_dollar(value: float) -> str:
    """Whole-dollar-per-year, thousands-separated (e.g. $2,982,705,060/yr).

    *value* is the amount; returns "n/a" when it is not finite."""
    if not np.isfinite(value):
        return "n/a"
    return f"${value:,.0f}/yr"


def fmt_rank(rank: "float | int", n_ref: "float | int") -> str:
    """A national rank as 'r/n' (e.g. 3/51).

    *rank* and *n_ref* are the rank and the reference count; returns "n/a"
    when either is not finite."""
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
    """Signed fixed-point (e.g. +0.038, -1.053); 'n/a' for non-finite.

    *value* is the number, *decimals* the places (default 3)."""
    if not np.isfinite(value):
        return "n/a"
    return f"{value:+.{decimals}f}"


def fmt_ci(lo: float, hi: float, decimals: int = 3) -> str:
    """A 95% CI as '[lo, hi]'.

    *lo* and *hi* are the bounds, signed to *decimals* places (default 3);
    returns "[n/a]" when either is not finite."""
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
    """'significant' / 'not significant' / 'n/a', at the given alpha.

    *p_value* is the p ("n/a" when not finite), *alpha* the level (default
    SIGNIFICANCE_ALPHA); significant means p < alpha."""
    if not np.isfinite(p_value):
        return "n/a"
    return "significant" if p_value < alpha else "not significant"


def significant_yes_no(p_value: float, alpha: float = SIGNIFICANCE_ALPHA) -> str:
    """'Yes' / 'No' / 'n/a' for a Significant? column.

    *p_value* is the p ("n/a" when not finite), *alpha* the level (default
    SIGNIFICANCE_ALPHA); Yes means p < alpha."""
    if not np.isfinite(p_value):
        return "n/a"
    return "Yes" if p_value < alpha else "No"


def ci_excludes_zero(ci_low: float, ci_high: float) -> bool:
    """True iff a 95% CI lies strictly on one side of zero.

    *ci_low* and *ci_high* are the bounds; False when either is not
    finite."""
    return bool(np.isfinite(ci_low) and np.isfinite(ci_high) and (ci_low > 0 or ci_high < 0))


def threshold_existence_conclusion(p_value: float, alpha: float = SIGNIFICANCE_ALPHA) -> str:
    """'Yes' / 'No' / 'not assessed' for the structural-threshold existence test.

    *p_value* is the existence test's p ("not assessed" when not finite),
    *alpha* the level (default SIGNIFICANCE_ALPHA); Yes means p < alpha."""
    if not np.isfinite(p_value):
        return "not assessed"
    return "Yes" if p_value < alpha else "No"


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
        """Record one saved file and log it at INFO.

        *label* names the artefact, *path* is where it was saved. Returns the path
        as a string."""
        p = str(path)
        self._items.append((label, p))
        log.info("saved %s -> %s", label, p)
        return p

    def rel_items(self) -> list[tuple[str, str]]:
        """Every recorded (label, path), the path relative to the base directory
        (kept as given when it cannot be made relative, e.g. on another drive).
        No argument; returns the list."""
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
    leaks a second analysis title / "PART"/"Step" headings into the case-study console. In
    debug mode the output is left on the console instead.

    The output is captured to an in-memory buffer and forwarded through the module
    logger (rather than opened as a second handle on the already-open log file), so
    the single logging FileHandler stays the sole writer to *log_path*.

    Its one remaining caller is the section 3.3 dose-response re-run, which is asked
    for its FULL standalone report (verbose=True) precisely so the detail lands in
    the log file rather than being discarded. (It previously also wrapped
    10_SQ2_threshold.main(); that caller went away with the per-state Hansen arm —
    author decision D-E3.)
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
# #####################################################################
# 5  SECTION 1 - FLOOD-RISK PROFILE
# #####################################################################

def load_fema_nri_state_eal(proc_dir: str,
                            prefixes: list[str] = NRI_FLOOD_HAZARD_PREFIXES) -> pd.DataFrame:
    """
    Section-1 support: state-level FEMA NRI flood EAL (Expected Annual Loss) for
    the given hazard *prefixes* — by default the canonical NRI Flood Risk
    Indicator margins CFLD + IFLD (coastal + inland).

    Read from 08_NRI.py's prepared state rollup (nri_flood_index_state.parquet),
    NOT re-derived from the raw CSV: 08 is the single canonical source of the
    flood index, and its stored sum is bit-stable where a re-run of the raw
    aggregation is not (see the note at _NRI_MARGIN_COLUMN). 08 applies the same
    STATEFIPS <= 56 universe, so the numbers are the ones this function always
    returned. Used by the flood-risk profile and the section-2 rank-EAL
    correlation; 14b_casestudies_robustness.py calls it with NRI_FLOOD_TSUN_ROBUST_PREFIXES
    (CFLD+IFLD+TSUN) for its tsunami-robustness check.

    Parameters
    ----------
    proc_dir : str
        Absolute path to PROCESSED_DATA_DIR; must contain
        nri_flood_index_state.parquet — run 08_NRI.py to produce it.
    prefixes : list[str]
        FEMA NRI hazard prefixes selecting the margin. Only the two sets 08
        materialises are supported (CFLD+IFLD, CFLD+IFLD+TSUN); anything else
        raises, rather than silently re-deriving a third definition.

    Returns
    -------
    pd.DataFrame
        One row per state (50 states + DC = 51 rows): state_abbr, FLOOD_EALT
        ($/yr, summed over all tracts in the state), n_tracts_nri,
        FLOOD_EALT_per_tract ($/yr per tract — a size-normalised companion
        figure, since the state TOTAL is partly just a function of how many
        tracts/how much area a state has, not flood risk per se).
    """
    column = _NRI_MARGIN_COLUMN.get(frozenset(prefixes))
    if column is None:
        raise ValueError(
            f"NRI hazard prefixes {sorted(prefixes)} are not one of the margins "
            f"08_NRI.py materialises ({sorted(NRI_FLOOD_HAZARD_PREFIXES)} or "
            f"{sorted(NRI_FLOOD_TSUN_ROBUST_PREFIXES)}). Add the margin to 08_NRI.py "
            f"rather than re-deriving a third flood definition here."
        )
    state_path = os.path.join(proc_dir, NRI_STATE_INDEX_FILENAME)
    if not os.path.exists(state_path):
        raise FileNotFoundError(
            f"{state_path} not found — run 08_NRI.py first (it builds the canonical "
            f"NRI Flood Risk Indicator from data/raw/{NRI_CSV_FILENAME})."
        )
    src = pd.read_parquet(state_path, columns=["STATEABBRV", column, "n_tracts"])
    df = pd.DataFrame({
        "state_abbr":   src["STATEABBRV"],
        "FLOOD_EALT":   src[column],
        "n_tracts_nri": src["n_tracts"],
    })
    # Recomputed from the SELECTED margin, not read from 08's column: 08 stores
    # per-tract for the primary margin only, and the tsunami-robust profile needs
    # its own. Same arithmetic the raw path used.
    df["FLOOD_EALT_per_tract"] = df["FLOOD_EALT"] / df["n_tracts_nri"]
    return df.reset_index(drop=True)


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

    *df_nri* is the state NRI frame (load_fema_nri_state_eal), *states* the
    compared states, *coastal_states* the coastal set. Returns one row per
    state in *states*.
    """
    ref = df_nri[df_nri["state_abbr"].isin(US_STATES_AND_DC)].copy()
    n_ref        = len(ref)
    national_eal = float(ref["FLOOD_EALT"].sum())
    # method="min": ties share the best (lowest) rank; 1 = highest flood risk.
    ref["eal_rank"]           = ref["FLOOD_EALT"].rank(ascending=False,
                                                       method="min").astype("Int64")
    ref["eal_per_tract_rank"] = ref["FLOOD_EALT_per_tract"].rank(ascending=False,
                                                                 method="min").astype("Int64")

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
    """Section 1 computation: bundle the flood-risk profile frame.

    *df_nri*, *states* and *coastal_states* as for
    describe_state_flood_risk_profile. Returns {profile}."""
    return {"profile": describe_state_flood_risk_profile(df_nri, states, coastal_states)}


def print_flood_risk_section(results: dict[str, pd.DataFrame]) -> None:
    """Render section 1: a compact case-vs-comparison flood-risk table + key result.

    *results* is compute_flood_risk_results' {profile}. Returns nothing."""
    print_section(1, "Flood-risk profile")
    print(f"  NRI Flood Risk Indicator = coastal + inland flood EAL (CFLD+IFLD); "
          f"ranked within {REFERENCE_UNIVERSE_LABEL}.")

    profile = results["profile"]
    by_state = {row["state_abbr"]: row for _, row in profile.iterrows()}

    metrics: list[tuple[str, callable]] = [
        ("Total flood EAL",        lambda r: fmt_dollar(r.get("FLOOD_EALT", np.nan))),
        ("  national rank",        lambda r: fmt_rank(r.get("eal_rank", np.nan),
                                                      r.get("n_states_ref", np.nan))),
        ("  share of national EAL",
         lambda r: ("n/a" if not np.isfinite(r.get("eal_share_pct", np.nan))
                    else f"{r['eal_share_pct']:.2f}%")),
        ("Flood EAL per tract",    lambda r: fmt_dollar(r.get("FLOOD_EALT_per_tract", np.nan))),
        ("  national rank",        lambda r: fmt_rank(r.get("eal_per_tract_rank", np.nan),
                                                      r.get("n_states_ref", np.nan))),
        ("NRI census tracts",
         lambda r: ("n/a" if not np.isfinite(r.get("n_tracts_nri", np.nan))
                    else f"{int(r['n_tracts_nri']):,}")),
        ("Classification",         lambda r: ("coastal" if bool(r.get("coastal")) else "inland")),
    ]
    headers = ["Metric"] + [f"{st} ({STATE_ROLE_LABEL[st]})" for st in COMPARED_STATES]
    table_rows = []
    for label, fn in metrics:
        cells = [label]
        for st in COMPARED_STATES:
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
    against each partner state's."""
    hi = by_state.get(CASE_STATE, {})
    if not len(hi) or "eal_rank" not in hi:
        return "flood-risk profile incomplete for the case state (see log)."
    hi_coast = "coastal" if bool(hi.get("coastal")) else "inland"
    cmp_parts = []
    for st in PARTNER_STATES:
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
        f"{CASE_STATE} carries the larger state-total flood EAL "
        f"(rank {fmt_rank(hi['eal_rank'], hi['n_states_ref'])}, {hi['eal_share_pct']:.2f}% of the "
        f"national total; {hi_coast}; "
        f"per-tract rank {fmt_rank(hi['eal_per_tract_rank'], hi['n_states_ref'])}), "
        f"while " + "; ".join(cmp_parts) + "."
    )


# %%
# #####################################################################
# 6  SECTION 2 - flood insurance affordability ratio (FIAR)
# #####################################################################

def policy_weighted_rank(fiar: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """
    For each tract, its own percentile rank (0-100) within the policy-
    weighted national distribution formed by ALL valid (fiar, weights) pairs
    — the inverse of policy_weighted_quantiles(): that function answers
    "what FIAR value sits at quantile q"; this answers "what quantile does
    THIS tract's own FIAR value sit at". Uses the same midpoint-of-weight-
    interval convention, so a tract exactly at the policy-weighted P90 gets
    rank ~90 from either function. Used by section 2 (H4) to rank every tract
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

    *df_fiar_by_year* maps each year to its tract FIAR frame, *years* are the
    years, *states* the compared states.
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
    Section 2.2: H4 point estimates. For each analysis year (independently — H4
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
        FLOOD_EALT_per_tract. Persisted to fiar_h4_state_rank_summary.csv.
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
        log.warning("no FEMA NRI flood EAL match for: %s — excluded from the H4 correlation.",
                    ", ".join(missing))

    return df_out


def test_fl_az_rank_gap(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: list[int],
    n_boot: int = 5_000,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    Section 2.2 significance test (H4, part 1): does each partner state differ
    systematically from the case state (CASE_STATE) in its median national
    FIAR_median percentile, separately in each year, beyond what tract-level
    sampling noise could produce? Two-sided; no directional assumption about which
    state ranks higher.

    For every partner state in PARTNER_STATES the two states' tracts are
    resampled with replacement INDEPENDENTLY (unpaired, two-sample bootstrap), the
    median percentile is recomputed per state per replicate, and the case-minus-
    comparison gap is recorded (positive means CASE_STATE sits higher nationally).
    Run once per (year, partner state) — H4 is tested independently per year, not
    pooled. Prints nothing; rendering is done by print_fiar_section.

    OUTPUT SCHEMA (one row per year; wide). The PRIMARY partner state
    (PRIMARY_PARTNER_STATE = PARTNER_STATES[0]) keeps the historical UNSUFFIXED column
    names — median_rank_<HIGH>/<LOW>, gap_<HIGH>_minus_<LOW>, se_gap, ci_lo/hi,
    p_value, and the pw_-prefixed variants — so downstream readers (13_figures.py)
    need no change. Every ADDITIONAL partner state C carries the same statistics
    under a "_<C>"-suffixed name (se_gap_<C>, ci_lo_<C>, p_value_<C>, ...);
    median_rank_<C> and gap_<HIGH>_minus_<C> already embed the abbreviation. The
    case-state columns (n_tracts_<HIGH>, median_rank_<HIGH>, pw_median_rank_<HIGH>)
    are written once — they do not depend on the comparison partner. Persisted to
    FIAR_H4_FLAZ_TEST_FILENAME (fiar_h4_fl_az_il_rank_test.csv at the default config).

    A per-comparison RNG offset (seed + 1000*i) keeps the PRIMARY comparison's
    bootstrap draws byte-identical to the original two-state version while making
    each additional comparison independent and reproducible.
    """
    # One accumulating wide row per year; comparison partners fill it in turn.
    per_year: dict[int, dict] = {year: {"year": year} for year in years}

    for cmp_i, cmp_state in enumerate(PARTNER_STATES):
        # Primary partner state (cmp_i == 0) keeps the legacy unsuffixed columns.
        sfx = "" if cmp_state == PRIMARY_PARTNER_STATE else f"_{cmp_state}"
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
            # in each state sit nationally?". hi_ = CASE_STATE, lo_ = cmp_state; the
            # signed gap is case-minus-comparison.
            hi_mask  = (df["propertyState"] == CASE_STATE).to_numpy() & np.isfinite(ranks)
            lo_mask  = (df["propertyState"] == cmp_state).to_numpy() & np.isfinite(ranks)
            hi_ranks = ranks[hi_mask]
            lo_ranks = ranks[lo_mask]
            hi_wts   = n_pol[hi_mask]
            lo_wts   = n_pol[lo_mask]

            # A configured state with no rankable tracts this year would make every
            # downstream median/bootstrap a silent NaN; fail loudly instead. (Checked
            # before any RNG draw, so the bootstrap stream is unchanged.)
            if hi_ranks.size == 0 or lo_ranks.size == 0:
                empty = CASE_STATE if hi_ranks.size == 0 else cmp_state
                raise ValueError(
                    f"[{year}] no valid FIAR-ranked tracts for {empty} — cannot compute "
                    f"the {CASE_STATE}-{cmp_state} percentile gap. Check the FIAR tract file "
                    f"and the CASE_STATE / PARTNER_STATES config."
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
            row.setdefault(f"n_tracts_{CASE_STATE}",       len(hi_ranks))
            row.setdefault(f"median_rank_{CASE_STATE}",    round(float(np.median(hi_ranks)), 2))
            row.setdefault(f"pw_median_rank_{CASE_STATE}", round(float(pw_hi_med), 2))
            # Comparison-side + gap stats (primary state unsuffixed; others "_<C>").
            row[f"n_tracts_{cmp_state}"]                  = len(lo_ranks)
            # equal-tract-weighted (CBO-comparable)
            row[f"median_rank_{cmp_state}"]               = round(float(np.median(lo_ranks)), 2)
            row[f"gap_{CASE_STATE}_minus_{cmp_state}"]    = round(gap_point, 2)
            row[f"se_gap{sfx}"]                           = round(float(np.std(boot_gap)), 2)
            row[f"ci_lo{sfx}"]                            = round(float(lo), 2)
            row[f"ci_hi{sfx}"]                            = round(float(hi), 2)
            row[f"p_value{sfx}"]                          = round(float(p_val), 4)
            # policy-weighted (consistent with national rank construction)
            row[f"pw_median_rank_{cmp_state}"]            = round(float(pw_lo_med), 2)
            row[f"pw_gap_{CASE_STATE}_minus_{cmp_state}"] = round(pw_gap_point, 2)
            row[f"pw_se_gap{sfx}"]                        = round(float(np.std(pw_boot_gap)), 2)
            row[f"pw_ci_lo{sfx}"]                         = round(float(pw_lo), 2)
            row[f"pw_ci_hi{sfx}"]                         = round(float(pw_hi), 2)
            row[f"pw_p_value{sfx}"]                       = round(float(pw_p_val), 4)

            log.debug("[%s] eq-tract percentile gap %s-%s = %+.2f [%+.2f,%+.2f] p=%.4f",
                      year, CASE_STATE, cmp_state, gap_point, lo, hi, p_val)

    return pd.DataFrame([per_year[year] for year in years])


def test_state_rank_eal_correlation(
    df_state_rank_summary: pd.DataFrame,
    years: list[int],
    eal_col: str = "FLOOD_EALT",
    n_perm: int = 5_000,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    Section 2.3 significance test (H4, part 2): across the 50 states + DC, does a
    state's median national FIAR_median percentile correlate positively with its
    FEMA NRI flood EAL — separately in each year, not pooled?

    Spearman's rho (Pearson correlation of across-state ranks) is used rather than
    Pearson's r on the raw values, since FLOOD_EALT is a heavily right-skewed dollar
    total; H4 only claims a monotonic association, which rho tests directly.
    Significance is from a permutation test (shuffle the EAL pairing, recompute rho,
    repeat n_perm times). Prints nothing; rendering is done by print_fiar_section.

    Returns
    -------
    pd.DataFrame
        One row per year: n_states, Spearman's rho, two-sided permutation p-value.
        Persisted (covering both eal_col choices) to fiar_h4_state_rank_eal_corr.csv.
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


def compute_state_rank_levels_ci(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: list[int],
    states: list[str],
    n_boot: int = 5_000,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    Per-state median national FIAR percentile with a bootstrap 95% CI, one row per
    (year, state). LEVELS, not gaps: test_fl_az_rank_gap above bootstraps the
    case-minus-comparison DIFFERENCE, which is the hypothesis test; this
    bootstraps each state's own median rank, which is what a reader needs to see
    the three states' positions with their uncertainty.

    The bootstrap design is fixed and reproduces 13_figures.py's historical
    numbers: ranks from policy_weighted_rank over the year's whole tract frame,
    RNG reset per year, draw order replicate-major/state-minor, point estimate =
    plain equal-tract median (matching median_rank in the gap test). Changing any
    of those would be a different estimator, not a tidier one. The
    US_STATES_AND_DC filter keeps the reference universe identical to
    compute_state_rank_summary and test_fl_az_rank_gap.

    *df_fiar_by_year*, *years* and *states* as for compute_state_fiar_levels
    (the order of *states* fixes the draw sequence); *n_boot* and *seed* drive
    the bootstrap. Returns one row per (year, state).
    """
    rows: list[dict] = []
    for year in years:
        df = df_fiar_by_year[year]
        df = df[df["propertyState"].isin(US_STATES_AND_DC)]
        ranks = policy_weighted_rank(
            df["FIAR_median"].to_numpy(dtype=float),
            df["n_policies"].to_numpy(dtype=float),
        )
        by_state = {
            st: ranks[(df["propertyState"] == st).to_numpy() & np.isfinite(ranks)]
            for st in states
        }
        for st, r in by_state.items():
            if r.size == 0:
                raise ValueError(
                    f"[{year}] no valid FIAR-ranked tracts for {st} — cannot "
                    f"bootstrap its median national rank. Check the FIAR tract "
                    f"file and the CASE_STATE / PARTNER_STATES config.")

        rng = np.random.default_rng(seed)
        boot = {st: np.empty(n_boot) for st in states}
        for b in range(n_boot):
            for st in states:
                r = by_state[st]
                boot[st][b] = np.median(rng.choice(r, size=len(r), replace=True))

        for st in states:
            lo, hi = np.percentile(boot[st], [2.5, 97.5])
            rows.append({
                "year":        year,
                "state":       st,
                "median_rank": float(np.median(by_state[st])),
                "ci_lo":       float(lo),
                "ci_hi":       float(hi),
                "n_tracts":    int(by_state[st].size),
                "n_boot":      int(n_boot),
                "seed":        int(seed),
            })
            log.debug("[%s] %s median national rank %.2f [%.2f, %.2f] (n=%d)",
                      year, st, rows[-1]["median_rank"], lo, hi, rows[-1]["n_tracts"])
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

    *df_fiar_by_year* maps each year to its tract FIAR frame, *years* are the
    years, *df_nri* the state NRI frame. Returns {levels, rank_summary, gap,
    rank_levels_ci, corr}.
    """
    levels       = compute_state_fiar_levels(df_fiar_by_year, years, COMPARED_STATES)
    rank_summary = compute_state_rank_summary(df_fiar_by_year, years, df_nri)
    gap          = test_fl_az_rank_gap(df_fiar_by_year, years)
    # COMPARED_STATES is (case, *partners) in config order — the same list, in the
    # same order, that the figure iterated. The order matters: it fixes the
    # bootstrap draw sequence (see compute_state_rank_levels_ci).
    rank_levels_ci = compute_state_rank_levels_ci(
        df_fiar_by_year, years, list(COMPARED_STATES))
    corr = pd.concat([
        test_state_rank_eal_correlation(rank_summary, years, eal_col="FLOOD_EALT"),
        test_state_rank_eal_correlation(rank_summary, years, eal_col="FLOOD_EALT_per_tract"),
    ], ignore_index=True)
    return {"levels": levels, "rank_summary": rank_summary, "gap": gap,
            "rank_levels_ci": rank_levels_ci, "corr": corr}


def print_fiar_section(results: dict[str, pd.DataFrame]) -> None:
    """Render section 2 in the fixed order: levels -> distribution position -> correlation.

    *results* is compute_fiar_results' dict. Returns nothing."""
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
    print("  Percentile position (0-100) of each state's median tract/policy within the")
    print("  national policy-weighted FIAR distribution — NOT a state rank of 1..51.")
    gap = results["gap"]
    rows = []
    for _, r in gap.iterrows():
        yr = str(int(r["year"]))
        for cmp_state in PARTNER_STATES:
            sfx = "" if cmp_state == PRIMARY_PARTNER_STATE else f"_{cmp_state}"
            rows.append([yr, "Equal-tract-weighted", cmp_state,
                         f"{r[f'median_rank_{CASE_STATE}']:.1f}",
                         f"{r[f'median_rank_{cmp_state}']:.1f}",
                         fmt_signed(r[f'gap_{CASE_STATE}_minus_{cmp_state}'], 2),
                         f"[{r[f'ci_lo{sfx}']:+.2f}, {r[f'ci_hi{sfx}']:+.2f}]",
                         fmt_p(r[f"p_value{sfx}"])])
            rows.append([yr, "Policy-weighted", cmp_state,
                         f"{r[f'pw_median_rank_{CASE_STATE}']:.1f}",
                         f"{r[f'pw_median_rank_{cmp_state}']:.1f}",
                         fmt_signed(r[f'pw_gap_{CASE_STATE}_minus_{cmp_state}'], 2),
                         f"[{r[f'pw_ci_lo{sfx}']:+.2f}, {r[f'pw_ci_hi{sfx}']:+.2f}]",
                         fmt_p(r[f"pw_p_value{sfx}"])])
    _print_table(rows, ["Year", "Weighting", "vs", f"{CASE_STATE} pctl", "cmp pctl",
                        "Diff", "95% CI", "p-value"])

    # -- 2.3 FIAR vs FEMA flood risk --
    # V1 (2026-08-02): this is a TRACT-BASED statistic, so its denominator is
    # not the 51-unit classification universe. Connecticut has no tracts in the
    # analysis panel — they drop at the ACS-NFIP match, vintage-orphan class
    # ct_reorg, because the 2022 replacement of CT's counties by planning
    # regions breaks the county join — so the correlation runs on 50 units.
    # The count is read from the data rather than written into the heading,
    # which is how it came to say 51 in the first place.
    corr = results["corr"]
    _n_units = (int(corr["n_states"].max()) if not corr.empty else 0)
    print_subsection("2.3", f"FIAR and FEMA flood risk "
                            f"({_n_units}-unit correlation)")
    print("  Spearman rho between a state's median FIAR percentile and its "
          "FEMA flood EAL,")
    print(f"  across the {_n_units} units with tracts in the analysis panel "
          f"(of the {REFERENCE_UNIVERSE_LABEL};")
    print("  Connecticut contributes no tracts — see docs/decisions_sq3.md, "
          "D-SQ3 vintage orphans).")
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
    """One sentence from the latest year's gaps (case vs each partner state), reporting
    BOTH weightings — equal-tract (median tract) and policy-weighted (median policy) — and
    flagging any comparison where the two disagree, plus the total-EAL correlation."""
    g = gap.sort_values("year").iloc[-1]
    yr = int(g["year"])
    fl_eq = g[f"median_rank_{CASE_STATE}"]
    fl_pw = g[f"pw_median_rank_{CASE_STATE}"]
    cmp_parts = []
    for cmp_state in PARTNER_STATES:
        sfx = "" if cmp_state == PRIMARY_PARTNER_STATE else f"_{cmp_state}"
        eq_gap, eq_p = g[f"gap_{CASE_STATE}_minus_{cmp_state}"], g[f"p_value{sfx}"]
        pw_gap, pw_p = g[f"pw_gap_{CASE_STATE}_minus_{cmp_state}"], g[f"pw_p_value{sfx}"]
        eq_signif = np.isfinite(eq_p) and eq_p < SIGNIFICANCE_ALPHA
        pw_signif = np.isfinite(pw_p) and pw_p < SIGNIFICANCE_ALPHA
        diverge = (eq_signif != pw_signif) or (pw_signif and np.sign(eq_gap) != np.sign(pw_gap))
        clause = (f"{cmp_state}: equal-tract gap {eq_gap:+.1f} ({significance_label(eq_p)}), "
                  f"policy-weighted gap {pw_gap:+.1f} ({significance_label(pw_p)})")
        if diverge:
            clause += " — the two weightings DIVERGE"
        cmp_parts.append(clause)
    # V1b (2026-08-02). The old sentence quoted ONE correlation — the TOTAL-EAL
    # one, which is not significant — and called its denominator 51. Both were
    # wrong to state alone: the denominator is the tract-based count (50, CT
    # absent), and the two EAL measures DISAGREE. Total EAL is largely a
    # function of how many tracts a state has; per-tract EAL is the
    # size-normalised measure, and it is the one that correlates. Reporting only
    # the non-significant measure read as "no relationship", which the data do
    # not say. Both are now reported, in that order, with their own n.
    corr_txt = ""
    parts = []
    for eal_col, lbl in (("FLOOD_EALT_per_tract", "flood EAL per tract"),
                         ("FLOOD_EALT", "total state flood EAL")):
        c = corr[(corr["eal_col"] == eal_col) & (corr["year"] == yr)]
        if c.empty:
            continue
        cr = c.iloc[0]
        direction = "rises with" if cr["spearman_rho"] > 0 else "falls with"
        parts.append(f"{direction} {lbl} (rho={cr['spearman_rho']:+.2f}, "
                     f"{significance_label(cr['p_value'])})")
    if parts:
        _n = int(corr[corr["year"] == yr]["n_states"].max())
        corr_txt = (f" Across the {_n} units with tracts in the panel, a state's "
                    f"median FIAR percentile " + "; and ".join(parts) + ".")
    return (
        f"in {yr}, {CASE_STATE}'s tracts sit at the {fl_eq:.1f} national FIAR percentile "
        f"equal-tract ({fl_pw:.1f} policy-weighted). Case-minus-comparison — "
        + "; ".join(cmp_parts) + "." + corr_txt
    )


# %%
# #####################################################################
# 7  SECTION 3 - COVERAGE-RESPONSE INDICATORS
# #####################################################################
# Section 3 groups the two change-indicator cuts of the comparison, in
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
    # CL-4.6 (F-25b / C19): 09c also writes the W6 slope diagnostics and the
    # residual export on every run_dose_response; without these two entries the
    # state-scope re-run overwrote 09c's NATIONAL files of the same name.
    "SLOPE_DIAGNOSTICS_FILENAME": f"fiar_response_slope_diagnostics_{_PAIR_SLUG}.csv",
    "SLOPE_RESIDUALS_FILENAME":   f"fiar_response_slope_residuals_{_PAIR_SLUG}.parquet",
}

# The primary dose-response statistic is the linear slope per FIAR percentage point
# (matches 09_SQ1_national.py's headline); Spearman rho is a secondary descriptive
# association. The primary FIAR definition is the first configured in SQ1.
PRIMARY_FIAR_DEFINITION: str = _SQ1.FIAR_DEFINITIONS[0]
DOSE_RESPONSE_OUTCOMES: list[str] = list(_SQ1.OUTCOMES)
DOSE_RESPONSE_CER_OUTCOME: str = _SQ1.CER_OUTCOME


def dyn_fl_az_tests(panel: pd.DataFrame, mask_cer: pd.Series, mask_cdidii: pd.Series,
                    n_boot: int, seed: int) -> pd.DataFrame:
    """
    Case state (CASE_STATE) vs each partner state (PARTNER_STATES; default
    FL vs AZ and IL) on the dynamic indicators, both tests.

    (1) County-as-unit test — each county's own CER/CDI/DII is one observation; the
        case state's distribution is contrasted against each partner state's via
        Mann-Whitney (one MWU row per partner state). Legitimate because the unit
        is the county, not the state. Caveats: counties within a state are spatially
        correlated (effective n < nominal), and a small state's county count is
        thin -> suggestive only.
    (2) Descriptive — each state's aggregate indicator with a within-state
        county-bootstrap CI, plus the county-level distributions.

    Emits one aggregate row per (indicator, state) for every state in
    COMPARED_STATES, and one Mann-Whitney row per (indicator, partner state)
    labelled "<HIGH>_vs_<comparison>_MWU". Prints nothing; rendering is done by
    print_indicator_section.

    *panel* is 10's dynamic panel, *mask_cer* and *mask_cdidii* its two
    samples; *n_boot* and *seed* drive the within-state bootstrap.
    """
    rng = np.random.default_rng(seed)
    # one groupby per (sample, state, level), shared across indicators
    roll = _ind_rollup_cache(panel)
    fips = {st: STATE_ABBR_TO_FIPS[st] for st in COMPARED_STATES}
    fips_high = fips[CASE_STATE]
    rows = []
    for name, stag, indicator_sample in ([("CER", "cer", mask_cer)] +
                                         [(n, "cdidii",
                                           mask_cdidii) for n in _IND_INDICATORS if n != "CER"]):
        # per-state aggregate rows: the case state and every partner state
        for state in COMPARED_STATES:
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
        for cmp_state in PARTNER_STATES:
            lo_vals = roll(f"{stag}:{fips[cmp_state]}",
                           indicator_sample & (panel["state_fips"] == fips[cmp_state]),
                           "county")[name].to_numpy(dtype=float)
            u, p = _ind_mwu_normal_approx(hi_vals, lo_vals)
            rows.append({
                "indicator": name, "state": f"{CASE_STATE}_vs_{cmp_state}_MWU",
                "n_counties_eff": int(np.isfinite(hi_vals).sum() + np.isfinite(lo_vals).sum()),
                "mwu_U": u, "mwu_p": p,
            })
    return pd.DataFrame(rows)


def _flaz_dose_response_dir(base_dir: str) -> str:
    """
    The directory 09c writes this stage's two dose-response tables into.

    ONE definition for both the section-3.3 READ and the provenance-manifest
    lines. When each site spelled the path out for itself, the D-RULE move of
    2026-08-02 was applied to the manifest lines only and the reader was left
    pointing at data/processed/ — the frame came back empty and 3.3 printed
    "dose-response association not available" over two tables that existed.
    _SQ1 IS 09c (see the load_sibling call in the imports), so its own
    directory constant decides the location; nothing is repeated here.
    """
    return os.path.join(base_dir, _SQ1.RESPONSE_RESULTS_SUBDIR)


def run_flaz_dose_response(proc_dir: str, verbose: bool = False) -> None:
    """
    Section 3.3 driver: re-run 09c_FIAR_response_link.py's dose-response link
    (build_link_panel -> gradient -> association) on the case + comparison subsamples,
    so the FIAR -> coverage-response gradient can be contrasted across the states on
    the SAME machinery used nationally in SQ1.

    Flips _SQ1.RESPONSE_SCOPES to the two compared states and redirects the two dose-
    response CSV names to *_flaz, then calls _SQ1.run_dose_response(verbose=verbose).
    With verbose=False (the case-study default) the reused estimator prints
    nothing — this stage
    renders its own compact 3.3 summary from the written association CSV. Reads the
    shared fiar_tract + nfip_sfh_analysis (so 09 must have run).

    Writes (names carry the comparison slug — see _FLAZ_DOSE_REDIRECTS):
      fiar_response_gradient_flazil.csv     dose-response curves per state
      fiar_response_association_flazil.csv  rank/slope/semi-elasticity per state
      fiar_response_slope_diagnostics_flazil.csv, fiar_response_slope_residuals_
      flazil.parquet  the W6 slope diagnostics of the same run (CL-4.6)
    """
    _SQ1.RESPONSE_SCOPES = list(COMPARED_STATES)           # the case state and every partner
    for attr, flaz_name in _FLAZ_DOSE_REDIRECTS.items():
        setattr(_SQ1, attr, flaz_name)
    log.info("section 3.3 dose-response re-run at scopes %s (verbose=%s)", COMPARED_STATES, verbose)
    _SQ1.run_dose_response(proc_dir, verbose=verbose)


def compute_indicator_results(dyn_panel: "pd.DataFrame | None", proc_dir: str,
                              log_path: Path,
                              base_dir: str) -> dict[str, pd.DataFrame]:
    """
    Section 3 computation. (3.2) The direct FL-vs-AZ dynamic-indicator contrast from
    the pre-loaded dyn panel (None -> skipped). (3.3) The FIAR dose-response re-run
    on the FL/AZ subsamples; its detailed console output is captured to the log, and
    the resulting association CSV is read back for the compact summary. Returns the
    frames; the canonical dyn_fl_az_il.csv is (re)written here as before.

    proc_dir stays the READ root of the shared inputs; base_dir is only what the
    association CSV is read back from — 09c writes it under output/tables/ (D-RULE),
    not beside the intermediates (see _flaz_dose_response_dir).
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
        "SECTION 3.3 — FIAR dose-response re-run (09c_FIAR_response_link.run_dose_response)",
    )
    assoc_path = os.path.join(_flaz_dose_response_dir(base_dir),
                              _FLAZ_DOSE_REDIRECTS["ASSOCIATION_FILENAME"])
    out["assoc"] = pd.read_csv(assoc_path) if os.path.exists(assoc_path) else pd.DataFrame()
    return out


def print_indicator_section(results: dict[str, pd.DataFrame]) -> None:
    """Render section 3: definitions -> direct contrast -> dose-response.

    *results* holds the dyn and assoc frames. Returns nothing."""
    print_section(3, "Coverage-response indicators")

    # -- 3.1 definitions + sign interpretation --
    print_subsection("3.1", "Indicator definitions and sign interpretation")
    print("  All coverage-response indicators share one locked sign convention:")
    print("  POSITIVE = adverse (coverage erosion);  NEGATIVE = improvement (coverage "
          "strengthened).")
    print()
    rows = []
    for code in _IND_INDICATORS:
        name, meaning = _IND_INDICATOR_META[code]
        rows.append([code, name, f"+ = {meaning}"])
    _print_table(rows, ["Code", "Indicator", "What a POSITIVE value means"])

    # -- 3.2 direct comparison --
    _cmp_label = " and ".join(PARTNER_STATES)
    print_subsection("3.2", f"Direct {CASE_STATE} vs {_cmp_label} indicator comparison")
    dyn = results["dyn"]
    if dyn.empty:
        print_note("dynamic-indicator panel not available — direct contrast skipped "
                   "(run 10_SQ2_indicators.py).")
    else:
        print("  County-as-unit test (each county's own indicator is one observation; "
              "Mann-Whitney, case state vs each partner state).")
        agg = {(r["indicator"], r["state"]): r for _, r in dyn.iterrows()}
        rows = []
        for code in _IND_INDICATORS:
            hi = agg.get((code, CASE_STATE), {})
            cells = [code, fmt_signed(hi.get("state_aggregate", np.nan), 4) if len(hi) else "n/a"]
            for cmp_state in PARTNER_STATES:
                lo  = agg.get((code, cmp_state), {})
                mwu = agg.get((code, f"{CASE_STATE}_vs_{cmp_state}_MWU"), {})
                p   = mwu.get("mwu_p", np.nan) if len(mwu) else np.nan
                cells.append(fmt_signed(lo.get("state_aggregate", np.nan), 4) if len(lo) else "n/a")
                cells.append(fmt_p(p))
                cells.append(significant_yes_no(p))
            rows.append(cells)
        headers = ["Indicator", f"{CASE_STATE} value"]
        for cmp_state in PARTNER_STATES:
            headers += [f"{cmp_state} value", f"p({CASE_STATE}-{cmp_state})", "sig"]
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
        for st in COMPARED_STATES:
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
    print_note("Primary inference = the slope CI. Confounder-adjusted burden thresholds are "
               "reported nationally (10_SQ2_threshold.py); there is no per-state "
               "threshold (D-E3).")
    print_note("Secondary descriptive association (Spearman rho) and semi-elasticities: "
               f"{_FLAZ_DOSE_REDIRECTS['ASSOCIATION_FILENAME']}.")
    print_key_result(_dose_response_key_result(assoc))


def _indicator_direct_key_result(dyn: pd.DataFrame) -> str:
    """Summarise, for each partner state, how many indicators differ significantly
    from the case state on the county-as-unit test."""
    parts = []
    for cmp_state in PARTNER_STATES:
        mwu = dyn[dyn["state"] == f"{CASE_STATE}_vs_{cmp_state}_MWU"]
        total = len(mwu)
        sig = mwu[mwu["mwu_p"] < SIGNIFICANCE_ALPHA]
        sig_names = ", ".join(sig["indicator"].tolist()) if not sig.empty else "none"
        parts.append(f"vs {cmp_state} on {len(sig)} of {total} ({sig_names})")
    return (
        f"on the county-as-unit test, {CASE_STATE} differs significantly "
        + "; ".join(parts) + "."
    )


def _dose_response_key_result(assoc: pd.DataFrame) -> str:
    """Summarise the primary CER dose-response slope in each state."""
    parts = []
    all_include_zero = True
    for st in COMPARED_STATES:
        sub = assoc[(assoc["outcome"] == DOSE_RESPONSE_CER_OUTCOME) & (assoc["scope"] == st) &
                    (assoc["sample"] == "full") &
                    (assoc["fiar_definition"] == PRIMARY_FIAR_DEFINITION)]
        if sub.empty:
            continue
        r = sub.iloc[0]
        all_include_zero = all_include_zero and not ci_excludes_zero(r["slope_ci_lo"],
                                                                     r["slope_ci_hi"])
        parts.append(f"{st} {r['slope_per_pp_fiar']:+.4f}/pp")
    if not parts:
        return "dose-response slope unavailable."
    verdict = ("has a 95% CI that includes zero in every state"
               if all_include_zero else "has a 95% CI that excludes zero in at least one state")
    return f"the primary (CER) FIAR dose-response slope {verdict} ({'; '.join(parts)})."


# %%
# #####################################################################
# 8  FINAL SUMMARY AND OUTPUT FILES
# #####################################################################

def print_final_summary(flood: dict, fiar: dict, indicators: dict) -> None:
    """One consolidated three-point summary, generated from the computed results.

    *flood*, *fiar* and *indicators* are the three sections' result dicts;
    the indicator point reads "unavailable" when 10's contrast is empty. Returns
    nothing."""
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


def print_output_manifest(manifest: OutputManifest) -> None:
    """The single OUTPUT FILES block, listing every artifact written this run.

    *manifest* is the run's OutputManifest. Returns nothing."""
    print("\n" + "=" * REPORT_WIDTH)
    print("OUTPUT FILES")
    print("=" * REPORT_WIDTH)
    for label, path in manifest.rel_items():
        print(f"  {label:<34} {path}")


# %%
# #####################################################################
# 9  SHARED GEOGRAPHY HELPERS (section 1; 14b reuses them)
# #####################################################################

def _load_nri_tract_index(proc_dir: str, columns: list[str]) -> pd.DataFrame:
    """
    Read the requested columns of 08_NRI.py's per-tract flood index. 08 already
    restricts to the 51 analysis states (STATEFIPS <= 56, which excludes every
    territory code) and COALESCEs a NULL hazard EAL to 0, so the coastal helpers
    below need no further filtering.
    """
    tract_path = os.path.join(proc_dir, NRI_TRACT_INDEX_FILENAME)
    if not os.path.exists(tract_path):
        raise FileNotFoundError(
            f"{tract_path} not found — run 08_NRI.py first (it builds the canonical "
            f"NRI Flood Risk Indicator from data/raw/{NRI_CSV_FILENAME})."
        )
    return pd.read_parquet(tract_path, columns=columns)


def _coastal_states_from_nri(proc_dir: str) -> set[str]:
    """
    Derive coastal states from FEMA NRI: a state is coastal if at least one
    of its census tracts has CFLD_EALT > 0. US territories are excluded (08's
    universe already does that). Classification is fully data-driven — no
    hardcoded state lists.
    """
    df = _load_nri_tract_index(proc_dir, ["STATEABBRV", "CFLD_EALT"])
    return set(df.loc[df["CFLD_EALT"] > 0, "STATEABBRV"].unique())


# %%
# #####################################################################
# 10  SHARED INPUT LOADING
# #####################################################################

def load_fiar_by_year(proc_dir: str, years: list[int]) -> dict[int, pd.DataFrame]:
    """
    Load the SHARED per-tract FIAR file written by 09_SQ1_national.py, one per
    year. Section 2 is a re-slicing of this file by geography; nothing here
    recomputes FIAR.

    *proc_dir* is the run's data/processed, *years* are the years. Returns
    {year: frame}; raises FileNotFoundError naming 09 when a year's file is
    missing.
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
    Load the change-indicator panel on C20 units (dyn_panel_unit.parquet,
    written by 10_SQ2_indicators.py) once, for section 3.2. The panel is a
    required input (stage_inputs), so the None return for a missing panel is a
    defensive fallback that validate_inputs() normally pre-empts.
    """
    panel_path = os.path.join(proc_dir, DYN_PANEL_FILENAME)
    if not os.path.exists(panel_path):
        log.warning("dynamic-indicator contrasts skipped: %s not found -- run 10_SQ2_indicators.py "
                    "first.",
                    DYN_PANEL_FILENAME)
        return None
    return pd.read_parquet(panel_path)


# %%
# #####################################################################
# 11  RESULT-DIRECTORY WRITER (organised, human-oriented reporting layer)
# #####################################################################

def _write_sq3_result_dir(
    sq3_dir: Path, proc_dir: str,
    flood: dict, fiar: dict, indicators: dict,
    manifest: OutputManifest,
) -> None:
    """
    Write the organised, numbered case-study result files under
    output/tables/casestudies/<pair>/ (an
    ADDITIONAL layer alongside the canonical data/processed files that downstream
    scripts depend on). The numbered tables are the case-study-computed slices.
    Every
    write is recorded in *manifest*.
    """
    sq3_dir.mkdir(parents=True, exist_ok=True)

    def _save(df: pd.DataFrame, name: str, label: str) -> None:
        if df is None or df.empty:
            return
        path = sq3_dir / name
        df.to_csv(path, index=False, lineterminator="\n")
        manifest.add(label, path)

    _save(flood["profile"],       "01_flood_risk_profile.csv",         "flood-risk profile")
    _save(fiar["levels"],         "02_fiar_levels.csv",                "FIAR levels")
    _save(fiar["gap"],            "02_fiar_percentile_comparison.csv", "FIAR percentile comparison")
    _save(fiar["corr"],           "02_fiar_risk_correlation.csv",      "FIAR-risk correlation")
    _save(indicators["dyn"],      "03_indicator_comparison.csv",       "indicator comparison")
    _save(indicators["assoc"],    "03_fiar_indicator_association.csv", "FIAR-indicator association")


# %%
# #####################################################################
# 12  MAIN
# #####################################################################

def state_rank_summary_path(base_dir: str) -> str:
    """Absolute path to the canonical H4 state-rank summary this stage writes.

    ONE definition, for the writer here and for every reader elsewhere. It exists
    because there were two: the D-RULE move of 2026-08-02 relocated this file from
    data/processed/ to output/tables/casestudies/<pair>/, the writer followed, and
    14b_casestudies_robustness.py's reader did not. 11b kept joining the filename onto
    proc_dir, found nothing, and silently dropped half its report — for nine days,
    without an error, because a missing optional input looked like "the case studies have not run
    yet". A path spelled in two places is a path that can rot in one of them.
    """
    return os.path.join(base_dir, CASESTUDY_CANONICAL_SUBDIR, FIAR_H4_STATE_RANK_FILENAME)


def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """Every file this stage declares it reads, the script that produces it, and
    the files it is derived FROM (which the staleness guard compares against).

    Shared with 14b_casestudies_robustness.py, which reads the tract and NRI
    inputs through this module's own loaders and takes the whole list as the
    upstream of 14's rank summary. One list, so a second copy cannot drift away
    from what is actually opened. Since D4.8 it ends with 09c's own inputs,
    which section 3.3 reads through 09c's run_dose_response.
    """
    proc = os.path.join(base_dir, PROCESSED_DATA_DIR)
    raw = os.path.join(base_dir, RAW_DATA_DIR)
    nfip = os.path.join(proc, core_io.NFIP_ANALYSIS_FILENAME)
    nri_raw = os.path.join(raw, NRI_CSV_FILENAME)

    inputs = [core_io.StageInput(
        path=os.path.join(proc, DYN_PANEL_FILENAME),
        produced_by="10_SQ2_indicators.py",
        depends_on=(nfip,))]
    for year in YEARS:
        inputs.append(core_io.StageInput(
            path=os.path.join(proc, FIAR_TRACT_FILENAME_TMPL.format(year=year)),
            produced_by="09_SQ1_national.py --income-basis B19013",
            depends_on=(nfip,)))
    # 08's prepared artefacts, not the raw CSV: this stage reads the flood index through
    # the single canonical source. Declaring depends_on=(raw NRI,) extends the
    # staleness chain over 08 — a raw download newer than the parquets is caught.
    for filename in (NRI_TRACT_INDEX_FILENAME, NRI_STATE_INDEX_FILENAME):
        inputs.append(core_io.StageInput(
            path=os.path.join(proc, filename),
            produced_by="08_NRI.py",
            depends_on=(nri_raw,)))
    # D4.8 (D4.6-2): section 3.3 re-runs 09c's run_dose_response, which reads
    # 09c's inputs (07b's unit files, the NFIP analysis file, the two Census
    # files); declared through 09c's own list, never retyped here.
    have = {i.path for i in inputs}
    inputs += [i for i in _SQ1.stage_inputs(base_dir) if i.path not in have]
    return inputs


def main(allow_dirty: bool = False, force: bool = False) -> None:
    """
    CASE-STUDY state comparison. Loads the shared FIAR tract files and the
    dynamic-indicator
    panel, computes all three sections (1 flood-risk profile, 2 FIAR, 3 coverage-
    response indicators), then renders one consistent report in that order followed
    by a final summary and an output-file manifest. National FIAR
    (09_SQ1_national.py) and the dynamic panel (10_SQ2_indicators.py) must already
    exist; 10_SQ2_threshold.py is NOT required (there is no per-state Hansen arm —
    author decision D-E3). The COASTAL vs INLAND cut was retired and deleted on
    2026-08-14.
    """
    # Author decision 3, 2026-08-25: this stage is defined for the primary
    # pass on the primary universe only. Its paths would resolve under a
    # pass, which is exactly why the refusal is explicit — a resolvable
    # path is not a specified design.
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    core_io.require_primary_run("14_casestudies")
    _validate_report_mode()
    _started = time.time()

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)
    os.makedirs(proc_dir, exist_ok=True)

    # Artefacts that correspond to no commit cannot support a reproducibility
    # claim; an input superseded by something it was derived from produces
    # numbers about a sample that no longer exists. Both checked before any work.
    _git = core_io.require_clean_working_tree(base_dir, allow_dirty,
                                              "14_casestudies.py")
    _inputs = stage_inputs(base_dir)
    _declared = core_io.validate_inputs(_inputs, base_dir)
    _stale = core_io.assert_inputs_not_stale(_inputs, base_dir, force,
                                             "14_casestudies.py")

    sq3_dir      = Path(base_dir) / CASESTUDY_RESULT_SUBDIR
    # P2: the transcript and the rendered summary are LOGS, not tables.
    log_dir      = Path(base_dir) / CASESTUDY_LOG_SUBDIR
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path     = log_dir / CASESTUDY_DETAILED_LOG_FILENAME
    summary_path = log_dir / CASESTUDY_SUMMARY_FILENAME
    _configure_logging(log_path)
    manifest = OutputManifest(base_dir)

    log.info("Case-study state comparison started (REPORT_MODE=%s; %s)",
             REPORT_MODE, _comparison_label())

    # ------------------------------------------------------------------
    # Load inputs (details -> log, not console).
    # ------------------------------------------------------------------
    df_fiar_by_year = load_fiar_by_year(proc_dir, YEARS)
    for year in YEARS:
        log.info("%s: loaded %d FIAR tracts", year, len(df_fiar_by_year[year]))
    # Both come off 08_NRI.py's prepared artefacts — one flood definition project-wide.
    # reused by section 1 profile + section 2 correlation
    df_nri = load_fema_nri_state_eal(proc_dir)
    coastal_states = _coastal_states_from_nri(proc_dir)
    dyn_panel = _load_dyn_panel(proc_dir)

    # ------------------------------------------------------------------
    # COMPUTE all four sections (each returns structured results, prints nothing).
    # The reused SQ1 dose-response pipeline runs here; its console output is
    # captured to the detailed log, never the case-study console.
    # ------------------------------------------------------------------
    flood      = compute_flood_risk_results(df_nri, COMPARED_STATES, coastal_states)
    res_dir = os.path.join(base_dir, CASESTUDY_CANONICAL_SUBDIR)
    os.makedirs(res_dir, exist_ok=True)
    manifest.add("flood-risk profile (canonical)",
                 _save_csv(flood["profile"], res_dir, STATE_FLOOD_PROFILE_FILENAME))

    fiar = compute_fiar_results(df_fiar_by_year, YEARS, df_nri)
    manifest.add("FIAR state-rank summary (canonical)",
                 _save_csv(fiar["rank_summary"], res_dir, FIAR_H4_STATE_RANK_FILENAME))
    manifest.add("FIAR rank-gap test (canonical)",
                 _save_csv(fiar["gap"], res_dir, FIAR_H4_FLAZ_TEST_FILENAME))
    manifest.add("FIAR state rank levels + bootstrap CI (canonical)",
                 _save_csv(fiar["rank_levels_ci"], res_dir,
                           FIAR_H4_RANK_LEVELS_CI_FILENAME))
    manifest.add("FIAR rank-EAL correlation (canonical)",
                 _save_csv(fiar["corr"], res_dir, FIAR_H4_CORR_FILENAME))

    indicators = compute_indicator_results(dyn_panel, proc_dir, log_path, base_dir)
    if not indicators["dyn"].empty:
        manifest.add("dynamic-indicator contrast (canonical)",
                     _save_csv(indicators["dyn"], res_dir, DYN_FLAZ_FILENAME))
    # The two dose-response tables are WRITTEN BY 09c, which moved them to
    # output/tables/sq1/primary/response/ under the D-RULE (2026-08-02). These two lines
    # went on recording them at data/processed/, so this stage's provenance
    # manifest has been naming two paths that hold no file since that move — the
    # same class of drift the 2026-08-03 legitimacy audit found in 13_figures'
    # header. Corrected to where 09c actually puts them; nothing about what is
    # computed or written changes.
    # The location now comes from _flaz_dose_response_dir(), which section 3.3's
    # read-back also calls: that read was missed by the correction above and went
    # on pointing at data/processed/, so 3.3 reported "not available" while these
    # manifest lines named the two files correctly. One definition, both sites.
    _resp_dir = _flaz_dose_response_dir(base_dir)
    manifest.add("dose-response gradient (canonical)",
                 os.path.join(_resp_dir, _FLAZ_DOSE_REDIRECTS["GRADIENT_FILENAME"]))
    manifest.add("dose-response association (canonical)",
                 os.path.join(_resp_dir, _FLAZ_DOSE_REDIRECTS["ASSOCIATION_FILENAME"]))
    manifest.add("dose-response slope diagnostics",
                 os.path.join(_resp_dir, _FLAZ_DOSE_REDIRECTS["SLOPE_DIAGNOSTICS_FILENAME"]))
    manifest.add("dose-response slope residuals (git-ignored)",
                 os.path.join(_resp_dir, _FLAZ_DOSE_REDIRECTS["SLOPE_RESIDUALS_FILENAME"]))

    # Organised case-study reporting layer.
    _write_sq3_result_dir(sq3_dir, proc_dir, flood, fiar, indicators, manifest)
    manifest.add("Case-study summary", summary_path)
    manifest.add("Case-study detailed log", log_path)

    # ------------------------------------------------------------------
    # REPORT (teed to the summary text file).
    # ------------------------------------------------------------------
    with _tee_stdout_to(summary_path):
        print_report_title(
            f"APPENDIX CASE STUDIES — state comparison: {_comparison_label(full=True)}")
        print_flood_risk_section(flood)
        print_fiar_section(fiar)
        print_indicator_section(indicators)
        print_final_summary(flood, fiar, indicators)
        print_output_manifest(manifest)

    # The provenance record. OutputManifest above is a LIST of the files this run
    # wrote, printed for a human; it carries no digest, no git state and no
    # environment, so it cannot tie an artefact to a commit. This is the record
    # that can.
    _manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="14_casestudies.py",
        base_dir=base_dir,
        input_paths=[i.path for i in _inputs if os.path.exists(i.path)],
        outputs=[rel.replace(os.sep, "/") for _, rel in manifest.rel_items()],
        runtime_seconds=time.time() - _started,
        git=_git,
        seed=RANDOM_SEED,
        stale_inputs=_stale,
        extra={
            "role": "appendix case studies — state comparison",
            "declared_inputs": _declared,
            "config": {
                "comparison": _comparison_label(full=True),
                "state_high": CASE_STATE,
                "states_low": list(PARTNER_STATES),
                "report_mode": REPORT_MODE,
                "years": list(YEARS),
            },
        },
    )
    _manifest_rel = core_io.write_manifest(
        os.path.join(RUN_ROOT, OUT_MANIFEST), _manifest, base_dir)

    log.info("Case-study state comparison complete.")
    print(f"\n  Manifest: {_manifest_rel}")
    print("\nDone.")


def _save_csv(df: pd.DataFrame, proc_dir: str, filename: str) -> str:
    """Write *df* to proc_dir/filename and return the path (for the manifest)."""
    path = os.path.join(proc_dir, filename)
    df.to_csv(path, index=False, lineterminator="\n")
    return path


# Full state names for the report title (falls back to the abbreviation).
_STATE_FULL_NAME: dict[str, str] = {"FL": "Florida", "AZ": "Arizona", "IL": "Illinois"}


def _state_full_name(abbr: str) -> str:
    return _STATE_FULL_NAME.get(abbr, abbr)


def _comparison_label(full: bool = False) -> str:
    """Human label for the comparison, e.g. 'FL vs AZ, IL' (or full state names).
    Reused by 14b_casestudies_robustness.py for its title/headings so the two reports match."""
    namer = _state_full_name if full else (lambda s: s)
    lows = ", ".join(namer(s) for s in PARTNER_STATES)
    return f"{namer(CASE_STATE)} vs {lows}"


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(
        description="Appendix case studies — state comparison "
                    "(flood risk, FIAR, indicators, threshold).")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. Outputs from "
                              "such a run correspond to no commit and must not be cited as "
                              "reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than something it "
                              "was derived from. The manifest records which.")
    _args = _parser.parse_args()
    # No console tee here: this stage already routes its full detail to
    # CASESTUDY_DETAILED_LOG_FILENAME through _configure_logging(), at a fixed path, in
    # write mode. A second tee would duplicate every line into a second file.
    main(allow_dirty=_args.allow_dirty, force=_args.force)
