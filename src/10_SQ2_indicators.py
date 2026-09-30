"""
10_SQ2_INDICATORS.PY — Dynamic coverage-erosion indicators
==========================================================
Level-2 dynamic indicators (extensive + intensive margin), a companion to the
static FIAR (09_SQ1_national.py).

C20 - TREATMENT A (merged tract units, 2026-09-30)
--------------------------------------------------
Every CHANGE output of this stage (the six indicators, their distributions,
bootstrap, spatial check, income split, margin decomposition, zone contrast,
low-income deep-dive and robustness grid) is computed on 07b_tract_units.py's
UNITS: a retired 2010 tract code carrying policies is merged with its 2020
successors (connected components of the Census relationship file), because
FEMA's re-geocoding between the snapshots otherwise reads as exit at the old
code and gain at the new ones. The per-code sums are summed per unit through
data/processed/tract_units_{pair}.parquet (STEP B'); unit income, FIAR and
poverty come from unit_panel_{pair}.parquet. The unit panel is written as
dyn_panel_unit.parquet (and dyn_panel_unit_zone.parquet), keyed unit_id.
VINTAGE_MODE on units: "crosswalk" (headline) and "all" = all units, "stable" =
unmerged units only. LEVEL inputs are untouched: dyn_panel_tract.parquet and
dyn_income_levels_national.csv are still built on the area-allocated tract
panel (STEP B) exactly as before, for 11_SQ3_equity's H4b-d/H6b-d levels and
13's level figures. Where the text below says "tract" for a change output, read
"unit".

RESEARCH QUESTION (SQ2)
-----------------------
"Along which margins has NFIP protection eroded since the reform, and does
erosion depend on tract-level affordability continuously or with a threshold?"

HYPOTHESIS (H2)  — DIRECTIONAL, CONCLUDED PER MARGIN
----------------------------------------------------
"Under fully implemented risk-based pricing, the erosion of NFIP protection is
not confined to the decision to insure but extends to every margin along which
a household can adjust its position: between the Y0 baseline and the Y1
comparison year the policy-weighted mean change is adverse on each of the three
margins the sub-question names."

  H2a  EXTENSIVE margin — whether to insure at all              (CER)
       Tracts retain fewer in-force policies:  (P_Y0 - P_Y1) / P_Y0 > 0.
  H2b  INTENSIVE margin — how much protection is bought         (CDI)
       Retained policies carry less coverage:  (C_Y0 - C_Y1) / C_Y0 > 0.
  H2c  INTENSIVE margin — how much loss is retained rather than
       transferred                                              (DII)
       Retained policies self-insure a larger first slice of the loss they do
       cover, the deductible rising:           (D_Y1 - D_Y0) / D_Y0 > 0.

Each margin is a separate question about a separate behavioural response and is
concluded on its own evidence. THERE IS NO AGGREGATE H2 VERDICT: the conjunction
"all three eroded" is a narrative reading of three margin-level verdicts, never
a computed one (docs/preregistration_sq2.md, Entry 5). No result in this project
is a union claim across CER, CDI and DII, which is also why no multiplicity
correction is carried (docs/decisions_sq2.md, D-A).

CONTENTS TAKE-UP (CTU) is reported alongside as DESCRIPTIVE context and takes no
verdict. It is not a fourth margin of the hypothesis: a falling take-up lowers
the combined deductible Dk mechanically, so CTU CONDITIONS the reading of
DII_combined rather than testing it (see INDICATORS below).

WHAT THIS FILE CONTRIBUTES TO H2, AND WHAT IT DOES NOT
------------------------------------------------------
This stage MEASURES the margins; it does not conclude on them. It states no
hypothesis verdict, and its manifest says so ("states_hypothesis_verdict":
False). Concretely:

  * The H2 VERDICT is computed in 10b_SQ2_robustness.py (H2_FAMILY, county-block
    bootstrap of the policy-weighted mean change, per-outcome verdict on the raw
    two-sided p at H3_ALPHA). The decision rule was fixed in
    docs/preregistration_sq2.md, Entry 5, on 2026-07-29 — BEFORE the null was
    ever computed. Nothing in this file may amend it.
  * The SECOND CLAUSE of SQ2 — continuous dependence on affordability versus a
    threshold — is H3, and lives in 10_SQ2_threshold.py. It is neither tested
    nor previewed here.
  * PANEL DIFFERENCE, AND WHY THE TWO SETS OF NUMBERS MUST NOT BE MIXED. This
    stage harmonises every tract to 2020 tract geography and keys on
    fips11_2020 (Step B); the H2/H3 panel does not. The aggregates below are
    therefore NOT comparable with the ones Entry 5 governs, and no number
    produced here may be quoted as an H2 estimate. What this file supplies is
    the descriptive magnitude, decomposition and distribution BEHIND the margins
    H2 concludes on — including the extensive-vs-intensive dollar split (Step
    5.2), the income-tercile reading of it (Step I3) and the zone contrast
    (Step 5.3).

Y0/Y1 are min(YEARS)/max(YEARS); on the primary pass that is 2023 -> 2024. The
sign convention that makes "adverse" a testable direction — positive = erosion
on every indicator, DII_SIGN locked to +1 — is stated under INDICATORS below.

INPUT
-----
  data/processed/nfip_sfh_analysis.parquet   produced by 03_nfip_filters_applied.py
  data/raw/tab20_tract20_tract10_natl.txt    Census 2020<->2010 tract relationship
                                             file (area weights); required for the
                                             VINTAGE_MODE="crosswalk" headline. Same
                                             file 07_acs_nfip_match.py (crosswalk rescue)
                                             and 09b_SQ1_robustness.py (ROB4) use.
  data/processed/fiar_tract_B19013_2023.parquet     canonical income-tercile cut points for
                                             Step I3 (09_SQ1_national.py, read through
                                             core_stats.national_income_tercile_cuts
                                             — ONE national cut shared by SQ2, SQ3
                                             and SQ4); if absent, Step I3 falls back to
                                             a local cut with a loud warning.

OUTPUT  (national-only; {geo} = GEO_LEVEL, {scope} = "national")
------
All fifteen files the writer produces are listed. Each carries its READ STATUS —
who consumes it — because an artefact with no reader is a maintenance cost that
should be visible rather than discovered. "currently no reader in src/" is a
statement of fact, NOT a deletion proposal: these are analysis products the
author may cite directly, and nothing here is retired on that basis.

  dyn_indicators_{geo}_{scope}.csv       CER, CDI, DII_building, DII_contents,
                                         DII_combined, CTU + county-bootstrap CI
                                         [read by 11_SQ3_equity, 13_figures]
  dyn_distribution_{geo}_{scope}.csv     Step F indicator distributions + margin
                                         decomposition
                                         [read by 13_figures]
  dyn_deductible_dist_{geo}_{scope}.csv  Step F deductible levels, both years
                                         [currently no reader in src/]
  dyn_robustness_grid_{scope}.csv        Step G full parameter grid
                                         [read by 13_figures]
  dyn_spatial_{geo}_{scope}.csv          Moran's I, effective cluster count
                                         [currently no reader in src/]
  dyn_income_group_{scope}.csv           Step I3 low/medium/high income-tercile groups:
                                         per indicator x group pooled aggregate + county-
                                         cluster CI, county median, and low-vs-high MWU
                                         (only when the ACS income file is present)
                                         [read by 11_SQ3_equity, 13_figures, core_stats]
  dyn_lowinc_cdi_states_{scope}.csv      Step I4 low-income CDI concentration, per state
                                         [read by 13_figures]
  dyn_lowinc_cdi_summary_{scope}.csv     Step I4 the same concentration, summarised
                                         [read by 13_figures]
  dyn_lowinc_cdi_tracts_{scope}.csv      Step I4 the per-tract rows behind those two
                                         [currently no reader in src/]
  dyn_lowinc_cdi_bldgcont_{scope}.csv    Step I4 the building/contents split of it
                                         [currently no reader in src/]
  dyn_decomposition_tercile_{scope}.csv  Step 5.2 margin decomposition (extensive vs
                                         intensive $) per income tercile + ALL + unknown,
                                         with the W4 baseline-normalised rates beside
                                         them, plus THREE bootstrapped statistic rows on
                                         ONE set of county-block draws: the preregistered
                                         extensive_share(low) - extensive_share(high) and
                                         the two post-hoc rate gaps
                                         — the SQ4 H8a input (descriptive)
                                         [read by 11_SQ3_equity]
  dyn_income_levels_{scope}.csv          Step I3b absolute LEVELS per income tercile (+ ALL):
                                         policy count, cumulated total coverage $ and
                                         cumulated building/contents/combined deductible $,
                                         and contents take-up share in each year with the
                                         Y0->Y1 change (raw magnitudes behind the Step I3
                                         indicators; same ACS-file condition)
                                         [read by 13_figures]
  dyn_zone_contrast_{scope}.csv          Step 5.3 CER/CDI/DII/CTU per flood zone
                                         (SFHA vs non-SFHA on ratedFloodZone, D-zone)
                                         — the SQ4 H8c input (descriptive) — plus the
                                         Step 5.4 W5 extension rows beneath it
                                         (row_kind zone_tercile / composition /
                                         premium_drift; EXPLORATORY)
                                         [read by 11_SQ3_equity]
  dyn_panel_tract_zone.parquet           Step 5.3 tract x zone primitives: the same
                                         counts/sums as dyn_panel_tract, split by zone,
                                         PLUS premium_sum_y0/y1 (W5/E3), with
                                         cell-level in_cer/in_cdidii sample flags
                                         [read by 11_SQ3_equity]
  dyn_panel_tract.parquet                outer panel: counts/sums both years, margin
                                         class, vintage flag, in_cer/in_cdidii sample
                                         flags, income_group — feeds 13_figures.py, the
                                         FL/AZ contrast in 14_casestudies.py (PART 1C);
                                         the coastal contrast was retired 2026-08-14
                                         (PART 2C), and the later FIAR x CER work
                                         [read by 14_casestudies,
                                         11_SQ3_equity, 13_figures]

INDICATORS  (per unit; baseline Y0 = min(YEARS), comparison Y1 = max(YEARS))
----------
  CER          extensive (count)      (P_Y0 - P_Y1) / P_Y0          + = policies eroded
  CDI          intensive (coverage)   (C_Y0 - C_Y1) / C_Y0          + = mean coverage fell
  DII_building intensive (deductible) (Db_Y1 - Db_Y0) / Db_Y0       + = bldg ded rose
  DII_contents intensive (deductible) (Dc_Y1 - Dc_Y0) / Dc_Y0       + = contents ded rose
  DII_combined intensive (deductible) (Dk_Y1 - Dk_Y0) / Dk_Y0       + = total ded rose
  CTU          extensive (contents)   share_contents_Y0 - share_Y1  + = take-up fell

  DII_SIGN = +1 (LOCKED). All indicators share "positive = adverse / erosion".
  C   = total building+contents coverage per policy (P3).
  Db  = building deductible, over all policies (always present).
  Dc  = contents deductible, conditional on contents coverage > 0.
  Dk  = total deductible per policy = building$ + (contents$ if contents else 0),
        averaged over policies with a known building code (n_ded_b, consistent with Db/Dc).
        ASYMMETRY (deliberate): a contents holder whose CONTENTS code is NULL enters Dk
        via its (present) building code with the contents part taken as $0, whereas Dc
        excludes it. This affects only the ~283 null-contents-code holders (V9) — a
        negligible, conservative downward nudge to DII_combined — and keeps Dk defined
        for every building-coded policy.
  DII_combined is take-up-confounded: a falling contents take-up (CTU) mechanically
  lowers Dk even if both components rise. Read it next to DII_building, DII_contents
  and CTU — the three singles decompose the combined movement.

VERIFY-FLAGS (resolved against the codebase/data on 2026-07-03; see brief §9)
------------
  V2  CT county roll-up: Connecticut's 8 legacy counties were replaced by 9 planning
      regions in the 2020 boundary universe, so a 2010->2020 split does NOT nest
      within a stable county there. The FL/AZ analysis states are unaffected; for the
      national run, CT county/state roll-ups carry the same caveat as 07_acs_nfip_match.py.
  V3  config.YEARS == [2023, 2024]; config.MIN_POLICIES_PER_TRACT == 10. Confirmed.
  V5  contents cap: 03_nfip_filters_applied.py Filter 7 already caps
      totalContentsInsuranceCoverage <= $100,000. CONTENTS_CAP is therefore left None
      (no-op); the in-script guard remains available if that upstream filter changes.
  V6  crosswalk weight: only the Census relationship-file land-area weight
      (AREALAND_PART) is available in the repo, so XWALK_WEIGHT="area" is the headline.
      "hu" (NHGIS housing-unit weight, preferred for a housing variable) is not wired —
      selecting it raises NotImplementedError rather than silently using area.
  V8  contentsDeductibleCode is loaded by 00_nfip_data_load.py and survives into the
      analysis parquet. Confirmed present.
  V9  contents deductible codes are the SAME universe as building
      ({0,1,2,3,4,5,A,F,G}); no contents-specific codes, no 'H'. DEDUCTIBLE_MAP applies
      identically. 283 contents-holders and 10,524 policies overall carry a NULL
      deductible code — these are excluded from the deductible-mean denominators
      (matching AVG-ignores-NULL semantics), never mapped to a fabricated dollar value.

LIMITATION (inherited from 07_acs_nfip_match.py — not fixable with this data)
----------
  The redacted NFIP data carry no stable property identifier. Within-year renewals
  double-count; a mid-year cancellation still counts as in force. YoY differences net
  this only if renewal/cancellation timing is stable Y0->Y1 (a residual CER threat from
  RR2.0-transition timing shifts). Framed as policies-in-force at unit level.
"""

# =============================================================
# IMPORTS
# =============================================================
from __future__ import annotations   # all annotations deferred -> bare (unquoted) forms

import argparse
import sys
import os
import io
import functools
import contextlib
import time
from typing import Any, cast

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from config import (
    RAW_DATA_DIR,
    PROCESSED_DATA_DIR,
    MIN_POLICIES_PER_TRACT,
)

import numpy as np
import pandas as pd
import duckdb

# The neutral provenance layer. core_io knows about files, hashes, git and the
# console and nothing about SQ1, so importing it here does not make SQ2 depend on
# SQ1 (see the layering rule in core_io's docstring).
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
# The neutral numerical layer: THE canonical national income-tercile cut (Step I3).
import core_stats
# The project's single Census-geography harmonisation. 07_acs_nfip_match and this
# stage are the two paths that finalise a tract key, and they call the SAME
# mapping from here rather than each carrying a copy of the CT rule.
import core_geo
# 07b, the C20 unit stage: its tract_units map and unit panel carry every
# CHANGE output of this stage (treatment A; see STEP B'). Import-side-effect free.
_UNITS = core_io.load_sibling("07b_tract_units.py", "_tract_units_for_indicators")
# The SQ2 family core: the indicator vocabulary, the ratio-of-sums roll-up, the
# cluster bootstrap and the rank statistics. Every object below was a private
# symbol of THIS file until 2026-08-02, and 14_casestudies.py,
# 11_SQ3_coastal_inland.py (retired 2026-08-14) and 11b_SQ3_robustness.py reached in and took them
# anyway. They are imported back by name so this file's own call sites read
# exactly as they did; sq2_core is now the address every stage uses.
#
# The MODULE is imported as well as its symbols: the in-force wrapper is reached
# as sq2_core.in_force_sql rather than imported by name, so the module that owns
# the definition is visible at every SQL site that depends on it. An unqualified
# call would read like a local function again, which is how a shared definition
# quietly turns back into a private copy — and tests/test_in_force_single_
# definition.py requires the qualified spelling at every site.
import sq2_core
from sq2_core import (
    SUM_COLS,
    DII_SIGN,
    INDICATOR_META,
    INDICATORS,
    safe_ratio,
    indicators_from_component_sums,
    ratio_of_sums_indicators,
    rollup_geo,
    rollup_cache,
    rows_by_group,
    average_ranks,
    mwu_normal_approx,
    holm_pvalues,
    state_county_bootstrap,
    print_comparison,
)

# --- The in-force predicate comes from sq2_core.in_force_sql, which is the SQ2
#     family's ONE wrapper around 07_acs_nfip_match.in_force_predicate and does
#     the config check itself. This script aggregates raw NFIP records, and every
#     such query must ask the project's single definition of "in force in year Y"
#     rather than spell the condition out. It read tract files built under the
#     snapshot definition while filtering its own records under the superseded
#     annual window until 2026-07-28, which is what a second copy of a definition
#     costs.
#
#     Until 2026-08-06 this file kept a byte-identical private copy of that
#     wrapper and loaded 07 a second time to feed it, so importing this module
#     executed 07 twice. Borrowing sq2_core's wrapper removes the copy and the
#     second load; the config check that makes a drifted predicate raise instead
#     of silently counting a different unit is unchanged, because it is the same
#     function. ---

# =============================================================
# TOP-OF-FILE CONFIGURATION  (brief §2; all logged to the run header
# and embedded in output filenames)
# =============================================================

# ----- Reporting level -----
GEO_LEVEL = "tract"      # {"tract","county","state","national"} (tract = headline, P1)
# This script is NATIONAL-ONLY (all 50 states + DC). The FL/AZ and coastal/inland
# CONTRASTS that used to live here (Steps I/I2) are cross-geography comparisons and now
# live in 14_casestudies.py (FL/AZ, PART 1C); the coastal cut was retired
# (coastal/inland, PART 2C), both of which read dyn_panel_tract.parquet.

# ----- Estimands -----
WEIGHTING      = "policy"   # primary; "equal" also reported (P4)
ROBUST_STAT    = "mean"     # primary; "median" + "trim10" also reported (P5)
# DII_SIGN is NOT here: it is LOCKED (+1 = deductible increase reads positive) and
# is the sign convention of three published indicators, so it lives beside the
# formulas it signs, in sq2_core. It is imported at the top of this file, still
# checked by _validate_config() and still recorded in the run manifest.
COVERAGE_SCOPE = "total"    # "total" = building+contents (P3 headline); "building" = sensitivity
CONTENTS_CAP   = None       # in-script guard; None disables (V5: Filter 7 caps at $100k upstream)

# ----- Sample definition (split sample, P2) -----
MIN_POLICIES = MIN_POLICIES_PER_TRACT   # = 10 (V3)
PANEL_CER    = "baseline"   # >= MIN in Y0, Y1 allowed to be 0 (captures exits)
PANEL_CDIDII = "both"       # balanced: >= MIN in BOTH years (stable means)

# ----- Vintage (P1) -----
VINTAGE_MODE: str = "crosswalk"  # headline; {"stable","all"} are robustness modes
XWALK_WEIGHT = "area"       # "area" (relationship file) | "hu" (NHGIS, not wired — V6)

# ----- Inference -----
N_BOOT      = 2_000         # county-cluster bootstrap replicates
N_BOOT_GRID = 500           # cheaper bootstrap inside the robustness grid
N_PERM      = 999           # Moran's I permutations
RANDOM_SEED = 42            # np.random.default_rng(seed) — reproducible draws only

# =============================================================
# PROVENANCE
# =============================================================
ANALYSIS_NAME: str = ("SQ2 dynamic coverage-erosion indicators "
                      "(CER / CDI / DII / CTU), national")

# One fixed path per artefact. The log is opened in WRITE mode, so a re-run
# replaces it rather than adding a fifth naming convention to output/logs/.
LOG_PATH: str = os.path.join("output", "logs", "sq2_indicators.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "sq2", "primary",
                                 "sq2_indicators_manifest.json")

# Set from the CLI in __main__; read by main().
ALLOW_DIRTY: bool = False
FORCE_STALE: bool = False


def _shared_input(proc_dir: str, name: str) -> str:
    """A file this stage shares with the primary run (fiar_tract, acs_analysis):
    under *proc_dir* on the primary pass; in a pass (PASS-1, ruling 2) the
    PRIMARY tree's copy, read-only through core_io.primary_input."""
    if core_io.run_context().is_primary:
        return os.path.join(proc_dir, name)
    return core_io.primary_input(PROCESSED_DATA_DIR + name)


#: The canonical income-tercile cut file: the PRIMARY run's baseline year in
#: every run (a pass included), so every run cuts on the same dollar bands.
CUT_FILE: str = f"fiar_tract_B19013_{min(core_io.primary_years())}.parquet"


def stage_inputs(base_dir: str, run_root: "str | None" = None) -> list[core_io.StageInput]:
    """Every file this stage declares it reads, the script that produces it, and
    the files it is derived FROM.

    The third relationship is what the staleness guard needs. An acs_analysis or
    fiar_tract file older than the NFIP analysis parquet it was built from
    describes a sample that no longer exists, and this stage would compute every
    indicator on it without raising.

    PASS-1: the NFIP file and the unit files are the run's own (*run_root*,
    *base_dir* when omitted); fiar_tract and acs_analysis are the primary
    tree's in a pass (_shared_input), declared without depends_on, and only the
    reference year's ACS is declared (the pass has no ACS for its later year).
    """
    proc = os.path.join(run_root or base_dir, PROCESSED_DATA_DIR)
    raw = os.path.join(base_dir, RAW_DATA_DIR)
    primary = core_io.run_context().is_primary
    nfip = os.path.join(proc, NFIP_ANALYSIS_FILENAME)

    inputs = [
        core_io.StageInput(path=nfip, produced_by="03_nfip_filters_applied.py"),
        core_io.StageInput(
            path=os.path.join(raw, CROSSWALK_FILENAME),
            produced_by=("a manual Census download — tab20_tract20_tract10_natl.txt, "
                         "the 2020<->2010 tract relationship file"),
            optional=(VINTAGE_MODE != "crosswalk")),
        # NOT optional in any vintage mode: the CT rename is a separate question
        # from the 2010<->2020 vintage harmonisation and applies in all three.
        core_io.StageInput(
            path=os.path.join(raw, CT_RELATIONSHIP_FILENAME),
            produced_by=("a manual Census download — acs22_cousub22_tract22_st09.txt, "
                         "the 2022 Connecticut relationship file")),
    ]
    # The canonical income terciles come from the SQ1 tract file, through
    # core_stats.national_income_tercile_cuts. Optional: Step I3 falls
    # back to a local cut with a loud warning when it is absent, so a missing
    # file must not stop the run — but it must be recorded when it IS read.
    # In a pass the cut file (the primary baseline year) and the reference-year
    # fiar_tract differ; both are declared.
    for name in dict.fromkeys((CUT_FILE, f"fiar_tract_B19013_{Y0}.parquet")):
        inputs.append(core_io.StageInput(
            path=_shared_input(proc, name),
            produced_by="09_SQ1_national.py --income-basis B19013",
            depends_on=(nfip,) if primary else (),
            optional=True))
    for year in (YEARS if primary else [Y0]):
        inputs.append(core_io.StageInput(
            path=_shared_input(proc, f"acs_analysis_{year}.parquet"),
            produced_by="06_acs_filters_applied.py",
            optional=True))
    # C20: the unit map and unit panel 07b writes (treatment A). Not optional:
    # every change output of this stage is built on the units.
    pair = _UNITS.pair_label(YEARS)
    for tmpl in (_UNITS.TRACT_UNITS_TMPL, _UNITS.UNIT_PANEL_TMPL):
        inputs.append(core_io.StageInput(
            path=os.path.join(proc, tmpl.format(pair=pair)),
            produced_by="07b_tract_units.py", depends_on=(nfip,)))
    return inputs


# =============================================================
# CONSTANTS
# =============================================================
# Baseline / comparison years (P1). Y0 = baseline, Y1 = comparison.
Y0: int = min(YEARS)
Y1: int = max(YEARS)

# Deductible code -> dollar amount. Applies to BOTH buildingDeductibleCode and
# contentsDeductibleCode (V9: identical code universe). 'H' (Group Flood, $200) is
# already removed for building by 03_ Filter 8 and never appears for contents; kept
# in the map so an unexpected reappearance maps rather than silently becoming NULL.
DEDUCTIBLE_MAP: dict[str, float] = {
    "0": 500.0,   "1": 1_000.0, "2": 2_000.0, "3": 3_000.0, "4": 4_000.0,
    "5": 5_000.0, "9": 750.0,   "A": 10_000.0, "B": 15_000.0, "C": 20_000.0,
    "D": 25_000.0, "E": 50_000.0, "F": 1_250.0, "G": 1_500.0, "H": 200.0,
}
# "Buying down" signal (brief §3F): when RR2.0 raises premiums, a household can lower
# its own premium by accepting a HIGHER deductible (self-insuring more of any loss).
# deductible_distribution() reports the SHARE of policies at/above these two levels each
# year -- a threshold share isolates the upper-tail shift INTO high deductibles, which
# the mean deductible (DII) blurs together with contents take-up and the low end of the
# schedule. Applied PER VARIANT (building / contents / combined), so building and
# contents -- which each carry their own deductible but share one code menu -- are read
# separately. $5,000 = the first clearly "high" step; $10,000 (code 'A') = the highest
# deductible that ACTUALLY OCCURS in this SFH dataset -- verified against the data: the
# larger DEDUCTIBLE_MAP codes (B/C/D/E = $15k-$50k) never appear here (kept in the map
# only defensively). $10k is thus the EMPIRICAL ceiling for 2023/2024, NOT a claim that
# those codes are residential-ineligible -- the NFIP docs do not state that; why they are
# absent (occupancy filter, RR2.0 rule, or plain rarity) is simply not established here.
HIGH_DEDUCTIBLE_THRESHOLDS: list[float] = [5_000.0, 10_000.0]

# NFIP residential contents maximum (V5 guard reference; enforced upstream by Filter 7).
NFIP_MAX_CONTENTS_COVERAGE: float = 100_000.0

NFIP_ANALYSIS_FILENAME = "nfip_sfh_analysis.parquet"
CROSSWALK_FILENAME     = "tab20_tract20_tract10_natl.txt"
# Census 2022 Connecticut relationship file: the second input to the CT
# legacy-county -> planning-region tract rename. Lives beside the vintage
# crosswalk in data/raw; see core_geo for what the rename is and why it is a
# rename rather than a crosswalk.
CT_RELATIONSHIP_FILENAME = core_geo.CT_RELATIONSHIP_FILENAME
# ACS analysis file (06_acs_filters_applied.py) -> tract median_hh_income for the
# income-group split (Step I3). Keyed on the 11-digit fips11 (2020 tract geography for
# the 2020+ ACS 5-year vintages, so it joins directly onto the panel's fips11_2020).
ACS_ANALYSIS_FILENAME_TMPL = "acs_analysis_{year}.parquet"

# Income-group split (Step I3): low/medium/high tracts by POLICY-WEIGHTED national
# terciles of tract median household income (B19013). Policy-weighted so each group holds
# ~1/3 of BASELINE in-force policies -- comparable slices of the insured market, not of the
# raw tract count. Income is the FIAR denominator, so this is the descriptive cut that
# probes the endogeneity caveat in 09_SQ1_national.py (income drives retention both
# through the affordability ratio and directly).
INCOME_GROUPS: list[str] = ["low", "medium", "high"]

# US territory state FIPS — no ACS/analysis geography; dropped like 07_acs_nfip_match.py.
TERRITORY_STATE_FIPS: set[str] = {"60", "66", "69", "72", "78"}

# Type alias for the attrition log: (filter_id, description, n_removed, n_remaining)
AttritionLog = list[tuple[str, str, int, int]]

# SUM_COLS — the numeric columns that flow through crosswalk allocation and
# roll-up — is defined in sq2_core beside the formulas that consume it, and
# imported at the top of this file. ZONE_SUM_COLS below extends it.

# ONE extra sum column, carried on the ZONE path only (W5/E3, 2026-07-31): the
# premium dollars behind each (tract, zone) cell, so the zone extension can report
# a mean-premium drift without a second pass over the NFIP file. It is deliberately
# NOT in SUM_COLS: the tract panel, dyn_panel_tract.parquet and every indicator that
# reads them stay byte-for-byte what they were. policyCost is the project's premium
# variable throughout (07_acs_nfip_match's mean/median_premium, hence FIAR); measured
# 2026-07-31 on nfip_sfh_analysis.parquet: 0 NULL and 0 non-positive values in
# 7,696,049 rows, so a plain SUM neither drops nor fabricates a dollar.
PREMIUM_COL: str = "policyCost"
ZONE_EXTRA_SUM_COLS: list[str] = ["premium_sum"]
ZONE_SUM_COLS: list[str] = SUM_COLS + ZONE_EXTRA_SUM_COLS

# INDICATOR_META (the six indicators' order, full names and plain-English
# meaning) and INDICATORS (the canonical order, derived from it) are defined in
# sq2_core beside the formulas, and imported at the top of this file. Convention
# (LOCKED): for ALL six a POSITIVE value is adverse, i.e. coverage erosion.

# "Eroding" tolerance for the share_eroding tally. A tract whose indicator is a genuine
# zero (e.g. contents deductible unchanged Y0->Y1) can land at +-1e-16 rather than exactly
# 0: DuckDB's multi-threaded SUM is non-associative, and the fractional crosswalk
# allocation carries that float noise into the per-tract ratio. Counting such a tract as
# "eroding" is both wrong (no change occurred) and non-reproducible (the sign flips
# run-to-run). We therefore require the indicator to exceed EROSION_EPS to count. The
# tolerance is safe by a wide margin: empirically every indicator's nonzero |value| is
# either <= 1e-15 (this float noise) or >= 1e-6 (a real change) -- the band (1e-15, 1e-6)
# is essentially empty -- so 1e-9 snaps only the noise and never a meaningful movement.
# Only share_eroding (a sign tally) is sensitive to this; the means/percentiles/CIs move
# by <1e-15 and were already reproducible at CSV precision.
EROSION_EPS: float = 1e-9


# =============================================================
# HELPERS  (pattern mirrors 03_/07_)
# =============================================================

def apply_filter(
    df: pd.DataFrame,
    mask: pd.Series[bool],
    filter_id: str,
    description: str,
    attrition_log: AttritionLog,
) -> pd.DataFrame:
    """Apply boolean *mask* to *df*, log attrition, and print a summary line."""
    n_before = len(df)
    df = df[mask]
    n_removed = n_before - len(df)
    attrition_log.append((filter_id, description, n_removed, len(df)))
    print(f"Filter {filter_id:<10} | {description:<50} "
          f"removed {n_removed:>8,} | remaining {len(df):,}")
    return df


def print_attrition_report(
    attrition_log: AttritionLog,
    n_start: int | None = None,
    n_final: int | None = None,
    unit: str = "units",
) -> None:
    """
    Print the full attrition report table to stdout. When *n_start*/*n_final* are
    omitted they are derived from the log itself -- the first entry's pre-filter count
    (removed + remaining) and the last entry's remaining -- so the table is internally
    consistent by construction. Pass them explicitly only for a log whose true
    start/end lie outside it (e.g. one spanning different row bases).
    """
    if n_start is None:
        n_start = (attrition_log[0][2] + attrition_log[0][3]) if attrition_log else 0
    if n_final is None:
        n_final = attrition_log[-1][3] if attrition_log else n_start
    w = 104
    print(f"\n{'=' * w}")
    print(f"{'ATTRITION REPORT':^{w}}")
    print(f"{'=' * w}")
    print(f"  Starting sample: {n_start:,} {unit}")
    print(f"{'=' * w}")
    print(f"  {'Filter':<12} {'Description':<50} {'Removed':>10} "
          f"{'% Start':>9} {'Remaining':>11} {'% Start':>9}")
    print(f"  {'-' * (w - 2)}")
    for fid, desc, removed, remaining in attrition_log:
        pct_removed   = 100 * removed   / n_start if n_start else 0.0
        pct_remaining = 100 * remaining / n_start if n_start else 0.0
        removed_str = f"{removed:+,}" if removed < 0 else f"{removed:,}"
        print(f"  {fid:<12} {desc:<50} {removed_str:>10} "
              f"{pct_removed:>8.2f}% {remaining:>11,} {pct_remaining:>8.2f}%")
    print(f"  {'-' * (w - 2)}")
    total_removed = n_start - n_final
    print(f"  {'Total':<12} {'':<50} {total_removed:>10,} "
          f"{100 * total_removed / n_start if n_start else 0:>8.2f}% "
          f"{n_final:>11,} {100 * n_final / n_start if n_start else 0:>8.2f}%")
    print(f"{'=' * w}")


# =============================================================
# CONSOLE FORMATTING
# =============================================================
# One place for the look of everything printed to the terminal, so every step
# reads the same and the numbers are self-explanatory. ASCII only (Windows
# consoles default to cp1252 and choke on box-drawing / arrow glyphs).
CONSOLE_W = 92   # shared banner / rule width


@contextlib.contextmanager
def _quiet():
    """
    Swallow stdout for the duration of the block. Used to silence the identical
    per-year build log (Year.../Filter.../Crosswalk.../Outer panel...) on the REPEAT
    panel builds — the building-only panel (Step E2) and the stable/all robustness
    panels (Step G) — which re-run the exact Step A-C pipeline the header already showed.

    On an exception the captured output is REPLAYED to the real stdout before the error
    propagates, so a failure inside a hidden repeat build keeps its diagnostic context
    instead of being discarded with the routine log.
    """
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            yield
    except BaseException:
        print(buf.getvalue(), end="")   # stdout is restored here; surface the hidden log
        raise


def _banner(title: str, subtitle: str = "") -> None:
    """Top-level title block (used once, for the run header)."""
    print("=" * CONSOLE_W)
    print(f"  {title}")
    if subtitle:
        print(f"  {subtitle}")
    print("=" * CONSOLE_W)


def _step(label: str, title: str, *notes: str) -> None:
    """
    Consistent step header: blank line, rule, "STEP <label> - <title>", then any
    explanatory *notes* (indented). Replaces the ad-hoc '--- STEP X: ... ---' lines
    so the pipeline reads as a clean, numbered sequence.
    """
    print()
    print("-" * CONSOLE_W)
    print(f"  STEP {label} - {title}")
    print("-" * CONSOLE_W)
    for note in notes:
        print(f"    {note}")


def _skip(label: str, title: str, reason: str) -> None:
    """Uniform 'this optional step did not run' notice."""
    print()
    print("-" * CONSOLE_W)
    print(f"  STEP {label} - {title}   [SKIPPED]")
    print(f"    reason: {reason}")
    print("-" * CONSOLE_W)


def _indicator_table(values: dict[str, float],
                     ci: dict[str, tuple[float, float]] | None = None,
                     show_meaning: bool = True, indent: str = "    ") -> None:
    """
    Print the six indicators as one aligned, self-describing table.

    Columns: code, value, the same value as a percent, optionally a 95% CI and a
    significance flag (CI excludes 0), and — unless *show_meaning* is off — the
    full name and what a positive value means. The percent + meaning columns turn
    a bare "CER = +0.0123" into "CER  +0.0123  +1.23%  Coverage Erosion Rate ...".
    """
    show_ci = ci is not None
    header = f"{'indicator':<14}{'value':>10}{'pct':>9}"
    if show_ci:
        header += f"{'95% CI [2.5%, 97.5%]':>26}{'sig':>5}"
    if show_meaning:
        header += "   what it captures  (+ = adverse / erosion)"
    print(indent + header)
    print(indent + "-" * len(header))
    for code in INDICATORS:
        v = values[code]
        line = f"{code:<14}{v:>+10.4f}{v * 100:>+8.2f}%"
        if show_ci:
            lo, hi = ci[code]
            sig = "*" if (np.isfinite(lo) and np.isfinite(hi) and (lo > 0 or hi < 0)) else ""
            line += f"   [{lo:>+8.4f}, {hi:>+8.4f}]{sig:>5}"
        if show_meaning:
            name, meaning = INDICATOR_META[code]
            line += f"   {name} - {meaning}"
        print(indent + line)
    if show_ci:
        print(indent + "sig: '*' = 95% CI excludes 0 (indicator distinguishable from no change)")


def _print_df(df: pd.DataFrame, cols: list[str] | None = None,
              indent: str = "    ", floats: int = 4) -> None:
    """
    Tidy console dump of a results DataFrame: optional column subset, floats rounded
    to *floats* decimals, blanks for NaN, every line indented so it sits under its
    step header. Wraps pandas' to_string but keeps all columns on screen.
    """
    show = df[cols] if cols is not None else df
    def fmt(x: float) -> str:
        return f"{x:.{floats}f}"
    with pd.option_context("display.max_columns", None, "display.width", 1000):
        text = show.to_string(index=False, na_rep="", float_format=fmt)
    for ln in text.splitlines():
        print(indent + ln)


def _round_p_y0(df: pd.DataFrame) -> pd.DataFrame:
    """
    Return a display copy of *df* with P_y0 rounded to whole policies (nullable Int64, so
    _print_df shows no decimals and NaN stays blank). The stored value is fractional
    because 2010->2020 crosswalk harmonisation splits a tract's policies across target
    tracts by weight; the rounding is cosmetic, applied only to the printed table -- the
    returned CSV frames keep full precision.
    """
    if "P_y0" not in df.columns:
        return df
    out = df.copy()
    out["P_y0"] = out["P_y0"].round().astype("Int64")
    return out


def _deductible_case_sql(code_col: str) -> str:
    """
    Build a DuckDB CASE expression mapping a deductible code column to dollars
    via DEDUCTIBLE_MAP. Any code not in the map (and NULL) yields NULL, so it is
    ignored by SUM/AVG rather than fabricated — matching the V9 handling of the
    283 null-deductible contents holders and the 10,524 null building codes.
    """
    whens = " ".join(
        f"WHEN '{code}' THEN {amount}" for code, amount in DEDUCTIBLE_MAP.items()
    )
    return f"CASE CAST({code_col} AS VARCHAR) {whens} ELSE NULL END"


def _coverage_expr(cov_scope: str, contents_cap: float | None) -> str:
    """SQL expression for per-policy coverage under the requested scope (P3).

    'contents' is an internal-only scope (Step 6's building-vs-contents split); it is
    NOT a valid headline COVERAGE_SCOPE (see the config validator's {'total','building'}).
    It is capped identically to the contents leg of 'total' so the two decompose exactly.
    """
    contents = "COALESCE(totalContentsInsuranceCoverage, 0)"
    if contents_cap is not None:
        contents = f"LEAST({contents}, {contents_cap})"
    if cov_scope == "building":
        return "totalBuildingInsuranceCoverage"
    if cov_scope == "contents":
        return contents
    if cov_scope != "total":
        raise ValueError(f"cov_scope must be 'total', 'building' or 'contents', got {cov_scope!r}")
    return f"totalBuildingInsuranceCoverage + {contents}"


def _trimmed_mean(a: np.ndarray, prop: float = 0.10) -> float:
    """Symmetric proportion-trimmed mean (default 10% each tail)."""
    a = np.sort(a[np.isfinite(a)])
    n = len(a)
    k = int(np.floor(n * prop))
    core = a[k:n - k] if n - 2 * k > 0 else a
    return float(np.mean(core)) if len(core) else float("nan")


def _weighted_quantiles(values: np.ndarray, weights: np.ndarray,
                        qs: list[float]) -> np.ndarray:
    """
    Weighted quantiles of *values* (weight *weights*) at levels *qs* given as a
    FRACTION in [0, 1] (0.5 is the median, NOT 50), by cumulative-weight interpolation.

    The unit is stated first because the project's other implementation of this
    same algorithm — core_stats.weighted_quantiles, which every other caller
    reaches, directly or through an alias — takes PERCENT. Passing 50 here does
    not raise: np.interp clamps above its grid, so a caller who confuses the two
    conventions gets the MAXIMUM where they asked for the median, silently.
    (The contrast used to name 10_SQ2_threshold.policy_weighted_quantiles as a
    third implementation; that function was deleted on 2026-07-29 when its
    callers moved to core_stats.weighted_quantiles.)

    Used to cut tracts into policy-weighted income terciles (weight = baseline in-force
    policies), so each group carries an equal share of the insured market rather than an
    equal number of tracts. NaN/negative-weight entries are dropped; returns NaN levels
    if nothing valid remains.
    """
    values = np.asarray(values, dtype=float)
    weights = np.asarray(weights, dtype=float)
    ok = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    values, weights = values[ok], weights[ok]
    if len(values) == 0:
        return np.full(len(qs), np.nan)
    order = np.argsort(values, kind="stable")
    v, w = values[order], weights[order]
    cum = np.cumsum(w)
    # Midpoint cumulative weight per observation -> standard weighted-quantile positions.
    pos = (cum - 0.5 * w) / cum[-1]
    return np.interp(np.asarray(qs, dtype=float), pos, v)


def _summ_stat(a: np.ndarray, stat: str) -> float:
    """Central-tendency summary of a tract-level indicator distribution (P5)."""
    a = a[np.isfinite(a)]
    if len(a) == 0:
        return float("nan")
    if stat == "mean":
        return float(np.mean(a))
    if stat == "median":
        return float(np.median(a))
    if stat == "trim10":
        return _trimmed_mean(a, 0.10)
    raise ValueError(f"ROBUST_STAT must be mean/median/trim10, got {stat!r}")


def _ensure_nfip_view(con: duckdb.DuckDBPyConnection, nfip_path: str) -> None:
    """
    Register the analysis parquet ONCE per connection as the view `nfip`, so every
    query reads `FROM nfip` instead of interpolating the path into each statement.
    This removes the only fragile string interpolation (a path containing a single
    quote would otherwise break every query) and lets DuckDB reuse the parquet scan
    across the ~14 per-run queries. Idempotent (CREATE VIEW IF NOT EXISTS); the path
    is constant within a run. DDL cannot take a bound parameter in DuckDB, so the
    path is escaped to a safe SQL literal here.
    """
    esc = nfip_path.replace("'", "''")
    con.execute(f"CREATE VIEW IF NOT EXISTS nfip AS SELECT * FROM read_parquet('{esc}')")


# =============================================================
# FLOOD ZONE — the SFHA definition (D-zone, docs/decisions_sq4.md)
# =============================================================
# SFHA is defined on ratedFloodZone, the zone the policy was RATED in:
#   SFHA      zone code starting 'A' or 'V'
#   non_SFHA  every other non-NULL code (measured: only B, C, D, X occur)
#
# This is the SAME rule the project already applies in 02_nfip_quality_check.py and
# in 10_SQ2_threshold.py's sfha_share, so H8c's choice-set split and the threshold
# control are the same variable rather than two similar ones.
#
# WHY ratedFloodZone AND NOT floodZoneCurrent. ratedFloodZone carries NO NULLs at
# all in the analysis file (0 of 7,696,049), including 0 among the in-force
# policies of both analysis years. floodZoneCurrent is 19.62% NULL among in-force
# 2023 policies and 26.99% among in-force 2024 — a missingness that differs by
# year, which would put a spurious year-over-year movement straight into an
# indicator whose whole content is a year-over-year change. It may serve as a
# labelled sensitivity later, and only with explicit NULL handling; it is not
# built here.
#
# NULL IS NOT A SILENT THIRD CATEGORY. A NULL zone would fall into the ELSE branch
# and be silently counted as non-SFHA, so the CASE expression is never used without
# assert_no_null_zone() having run first for the same year.
ZONE_COL: str = "ratedFloodZone"
ZONE_SFHA: str = "SFHA"
ZONE_NON_SFHA: str = "non_SFHA"
ZONES: list[str] = [ZONE_SFHA, ZONE_NON_SFHA]
# Composite panel key: "<11-digit tract><SEP><zone>". The tract stays FIRST so that
# county_fips = key[:5] and state_fips = key[:2] keep working unchanged, which is
# what lets the zone panel reuse build_panel and sample_mask rather than owning a
# second copy of the outer-join and floor logic.
ZONE_KEY_SEP: str = "|"

# ----- W5 zone extensions (E1 + E3), 2026-07-31, EXPLORATORY -----------------
# Two cell floors are reported. The PIPELINE floor is primary, because only at it
# do the E1 tercile rows sum to the H8c row the chapter already quotes. The floor-1
# variant exists because the pipeline floor is severe at cell level: only 33% of
# SFHA cells (14,009 / 41,821) and 23% of non-SFHA cells (14,267 / 60,947) clear it,
# so the primary matrix describes a third of the zone's cells and the sensitivity
# says whether the pattern survives on all of them.
FLOOR_PIPELINE: str = "pipeline"
FLOOR_ONE: str = "floor1"
MIN_POLICIES_FLOOR_ONE: int = 1
ZONE_FLOORS: list[tuple[str, int]] = [(FLOOR_PIPELINE, MIN_POLICIES),
                                      (FLOOR_ONE, MIN_POLICIES_FLOOR_ONE)]

# Tercile cut bases. CANONICAL is primary — the same dollar bands, hence the same
# "low", as H8a and H9, so the E1 matrix can be read beside them. ZONE_INTERNAL
# recuts the terciles inside each zone and is a robustness check on cut PLACEMENT
# only: by construction each zone then holds a third of its own policies per
# tercile, which is exactly why it cannot answer the composition question.
TERCILE_BASIS_CANONICAL: str = "canonical"
TERCILE_BASIS_ZONE_INTERNAL: str = "zone_internal"

E3_CAVEAT: str = (
    "aggregate drift confounds price and composition; a continuing-policy drift "
    "would require policy-level factory work and is noted as a possible later "
    "extension.")


def zone_expr_sql(col: str = ZONE_COL) -> str:
    """The SFHA CASE expression — the single SQL definition of the zone split."""
    return (f"CASE WHEN {col} LIKE 'A%' OR {col} LIKE 'V%' "
            f"THEN '{ZONE_SFHA}' ELSE '{ZONE_NON_SFHA}' END")


def assert_no_null_zone(con: duckdb.DuckDBPyConnection, year: int,
                        in_force_sql: str) -> int:
    """
    HARD ASSERT: no in-force policy in *year* has a NULL zone. Returns the count (0).

    *in_force_sql* is the predicate the CALLER is about to aggregate under, passed in
    rather than re-derived. Two reasons, and the second is the load-bearing one:
    asserting under a different predicate than the aggregation uses would check a
    different universe than the one being split; and tests/test_in_force_single_
    definition.py counts this module's sq2_core.in_force_sql sites, so deriving it
    a second time here would add a site that says nothing new about routing.

    Raises rather than warning. The CASE expression maps NULL to non_SFHA, so a NULL
    that slipped through would not be visible in the output — it would quietly
    inflate the non-SFHA group and bias the contrast H8c reads. Measured 0/2,497,756
    (2023) and 0/2,463,139 (2024) on 2026-07-30; if that ever stops holding, the
    zone split needs an explicit third category and a decision about it, not a
    default branch.
    """
    n_null = int(con.execute(
        f"SELECT COUNT(*) AS n FROM nfip WHERE {in_force_sql} "
        f"AND {ZONE_COL} IS NULL"
    ).df()["n"].iloc[0])
    if n_null:
        raise ValueError(
            f"{ZONE_COL} is NULL for {n_null:,} in-force {year} policies. The zone "
            f"split maps NULL to '{ZONE_NON_SFHA}' via the CASE ELSE branch, so those "
            f"policies would be silently counted as non-SFHA. STOP: this needs an "
            f"explicit NULL category and an author decision (D-zone assumed 0 NULLs).")
    return int(n_null)


# =============================================================
# STEP A — per-year tract aggregates
# =============================================================

def aggregate_year(
    con: duckdb.DuckDBPyConnection,
    nfip_path: str,
    year: int,
    cov_scope: str,
    contents_cap: float | None,
    by_zone: bool = False,
) -> pd.DataFrame:
    """
    Step A: one DuckDB pass — filter to policies in force during *year* and
    aggregate to census-tract level, emitting the extensive counts and the
    coverage/deductible SUMS that the ratio-of-sums roll-up needs.

    "In force in year Y" is defined by 07_acs_nfip_match.in_force_predicate and by
    nothing here — a point-in-time snapshot under config.IN_FORCE_MODE =
    "snapshot", asked for through sq2_core.in_force_sql so a divergence from config
    raises instead of quietly counting a different unit. See that function in 07
    for the two modes and for why the superseded annual-window mode counts policy
    TERMS rather than policies.

    Deductible means use non-null-code counts as their denominators (n_ded_b,
    n_ded_c) so a NULL deductible code is ignored, never mapped to a value (V9).

    Returns one row per raw census tract with SUM_COLS + share_contents + year;
    fips11 normalisation and the state derivation happen in the caller.

    *by_zone* (default False, so every pre-existing caller is bit-identical) adds the
    SFHA/non-SFHA flood-zone dimension: one row per (tract, zone) instead of per
    tract, from the SAME primitives and the SAME in-force predicate. The zone split
    exists for SQ4 H8c; keeping it inside this function rather than in a parallel
    copy is what guarantees the two cannot drift apart in their definition of a
    policy count, a coverage sum or a deductible sum.

    by_zone ALSO emits ZONE_EXTRA_SUM_COLS (premium_sum, W5/E3). Only on that path:
    the tract aggregates keep exactly the columns they had, so nothing the tract
    panel or any indicator reads can move.
    """
    _ensure_nfip_view(con, nfip_path)
    cov_expr = _coverage_expr(cov_scope, contents_cap)
    ded_b = _deductible_case_sql("buildingDeductibleCode")
    ded_c = _deductible_case_sql("contentsDeductibleCode")
    has_c = "totalContentsInsuranceCoverage > 0"

    # Derived ONCE and reused, so the NULL-zone assert below checks exactly the
    # universe this query aggregates rather than an independently derived one.
    in_force = sq2_core.in_force_sql(year)

    zone_select = zone_group = premium_select = ""
    if by_zone:
        assert_no_null_zone(con, year, in_force)
        zone_select = f"{zone_expr_sql()} AS zone,"
        zone_group = ", zone"
        premium_select = f"SUM({PREMIUM_COL}) AS premium_sum,"

    query = f"""
    SELECT
        censusTract                                                      AS fips11_raw,
        {zone_select}
        {premium_select}
        COUNT(*)                                                         AS n_policies,
        SUM(CASE WHEN {has_c} THEN 1 ELSE 0 END)                        AS n_contents,
        -- non-null deductible-code counts = correct ratio-of-sums denominators
        SUM(CASE WHEN ({ded_b}) IS NOT NULL THEN 1 ELSE 0 END)          AS n_ded_b,
        SUM(CASE WHEN {has_c} AND ({ded_c}) IS NOT NULL THEN 1 ELSE 0 END) AS n_ded_c,
        SUM({cov_expr})                                                  AS cov_sum,
        SUM({ded_b})                                                     AS ded_b_sum,
        SUM(CASE WHEN {has_c} THEN {ded_c} END)                         AS ded_c_sum,
        SUM({ded_b} + CASE WHEN {has_c} THEN COALESCE({ded_c}, 0) ELSE 0 END) AS ded_k_sum,
        {year}                                                           AS year
    FROM nfip
    WHERE {in_force}
    GROUP BY censusTract{zone_group}
    -- Deterministic row order: DuckDB's parallel GROUP BY is order-nondeterministic, and
    -- that order feeds the fractional crosswalk allocation, whose float summation is
    -- non-associative -- so without this the merge-tract panel sums (hence the bootstrap
    -- CIs) wobble at ~1e-16 run-to-run. Ordering here makes the whole pipeline reproducible.
    ORDER BY censusTract{zone_group}
    """
    df = con.execute(query).df()

    # Normalise the tract key: strip any decimal suffix, zero-pad to 11 (brief §1).
    df["fips11"]     = df["fips11_raw"].astype(str).str.split(".").str[0].str.zfill(11)
    df["state_fips"] = df["fips11"].str[:2]
    df["share_contents"] = df["n_contents"] / df["n_policies"]
    unit = "tract x zone cells" if by_zone else "tracts"
    print(f"  Year {year} [{cov_scope}]: {len(df):,} {unit}, "
          f"{int(df['n_policies'].sum()):,} in-force policies, "
          f"{int(df['n_contents'].sum()):,} with contents")
    return df


# =============================================================
# STEP B — 2010->2020 crosswalk harmonisation (P1 headline)
# =============================================================

@functools.lru_cache(maxsize=None)
def _load_crosswalk(crosswalk_path: str) -> tuple[pd.DataFrame, frozenset[str], frozenset[str]]:
    """
    Parse the Census 2020<->2010 tract relationship file ONCE, cached by path. The
    ~18 MB file is otherwise re-read on every crosswalk_harmonize() call (headline /
    building / stable panels x 2 years = ~6 reads per run), so caching the parsed
    frame + the 2020/2010 GEOID sets removes that repeated I/O. The returned frame is
    SHARED -- treat it read-only (crosswalk_harmonize only .copy()s subsets of it).
    """
    rel = pd.read_csv(
        crosswalk_path, sep="|", dtype=str,
        usecols=["GEOID_TRACT_10", "GEOID_TRACT_20", "AREALAND_PART"],
    )
    rel["GEOID_TRACT_10"] = rel["GEOID_TRACT_10"].str.zfill(11)
    rel["GEOID_TRACT_20"] = rel["GEOID_TRACT_20"].str.zfill(11)
    rel["AREALAND_PART"]  = rel["AREALAND_PART"].astype(float)
    return rel, frozenset(rel["GEOID_TRACT_20"]), frozenset(rel["GEOID_TRACT_10"])


def crosswalk_harmonize(
    df_year: pd.DataFrame,
    crosswalk_path: str,
    xwalk_weight: str,
    vintage_mode: str,
    sum_cols: list[str] | None = None,
    ct_relationship_path: str | None = None,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """
    Step B: harmonise every tract's fips11 to 2020 tract geography.

    *sum_cols* defaults to SUM_COLS, so every pre-existing caller is unchanged. The
    zone path passes ZONE_SUM_COLS to carry premium_sum through the same allocation
    (W5/E3): the allocation is a per-successor multiplication, so an extra extensive
    column needs no new logic — only to be named, which is the point of the
    parameter rather than a second harmoniser.

    Classification of each raw fips11:
      direct  — already a valid 2020 tract (in GEOID_TRACT_20): kept, weight 1.
      split   — a retired 2010-only code (in GEOID_TRACT_10, not _20): its counts
                and sums are allocated across its 2020 successor(s) by the area
                weight w_j = AREALAND_PART / sum(AREALAND_PART), sum(w_j) = 1.
      merge   — emerges naturally when several 2010 codes allocate onto the same
                2020 GEOID; the roll-up sums them (labelled at aggregation time).
      unmatched — not found in either crosswalk column: dropped (reported).

    VINTAGE_MODE:
      "crosswalk" (headline) — allocate split tracts as above.
      "stable"               — keep direct tracts only (== the old conservative subset).
      "all"                  — keep raw GEOIDs unharmonised (upper bound on contamination).

    Splits/merges nest within counties (2010 and 2020 tracts share the county FIPS),
    so county/state roll-ups and the county-cluster bootstrap are unaffected by
    allocation.

    CONNECTICUT, on top of all of the above. Every fips11_2020 this function
    assigns is passed through core_geo.harmonize_ct_tracts, which renames a
    legacy CT county-based tract GEOID to its 2022 planning-region GEOID. That
    is a pure key substitution over a forced bijection — no allocation, no
    weight, no imputation, nothing summed — so it changes WHICH KEY a row
    carries and never how much the row holds. It is applied at each of the three
    points where fips11_2020 is assigned (raw / direct / split successors)
    rather than once at the end, so a future branch that assigns the key cannot
    forget it.

    It applies in ALL THREE vintage modes, including "all". The CT rename is a
    different question from the 2010<->2020 vintage harmonisation those modes
    exist to bound: leaving CT legacy-coded in "all" mode would mean that mode
    measured two geography problems at once and reported the sum as one.

    *ct_relationship_path* defaults to the CT relationship file sitting beside
    *crosswalk_path* in data/raw. It is a parameter so a test can point both at
    a fixture; it is not something a caller is expected to set.

    Returns (harmonised df keyed by fips11_2020 with an xwalk_type column, class counts).
    """
    if ct_relationship_path is None:
        ct_relationship_path = os.path.join(
            os.path.dirname(crosswalk_path), CT_RELATIONSHIP_FILENAME)

    ct_available = bool(ct_relationship_path) and os.path.exists(ct_relationship_path)

    def _ct(series):
        """Rename legacy CT tract GEOIDs; every non-CT value passes through.

        A MISSING relationship file returns the series untouched rather than
        raising. The guard against a silently skipped geography fix does not
        belong here: stage_inputs() declares the file NON-OPTIONAL, so
        core_io.validate_inputs stops a real run before any of this executes.
        What this tolerance buys is that the crosswalk unit tests can hand in a
        three-column synthetic relationship file with no CT half beside it."""
        if not ct_available:
            return series
        harmonised, _rep = core_geo.harmonize_ct_tracts(
            series, crosswalk_path, ct_relationship_path)
        return harmonised

    if xwalk_weight == "hu":
        raise NotImplementedError(
            "XWALK_WEIGHT='hu' (NHGIS housing-unit crosswalk) is not wired in; the "
            "repo ships only the Census relationship file's land-area weight. "
            "Use XWALK_WEIGHT='area' or add the NHGIS crosswalk (V6)."
        )
    if xwalk_weight != "area":
        raise ValueError(f"XWALK_WEIGHT must be 'area' or 'hu', got {xwalk_weight!r}")

    cols = list(SUM_COLS if sum_cols is None else sum_cols)
    year = int(df_year["year"].iloc[0])

    if vintage_mode == "all":
        out = df_year.copy()
        out["fips11_2020"] = _ct(out["fips11"])
        out["xwalk_type"]  = "raw"
        counts = {"direct": len(out), "split": 0, "merge": 0, "unmatched": 0, "dropped": 0}
        _print_xwalk_block(year, vintage_mode, counts)
        return out, counts

    rel, geoid_20, geoid_10 = _load_crosswalk(crosswalk_path)

    fips = df_year["fips11"]
    is_direct    = fips.isin(geoid_20)
    is_split     = (~is_direct) & fips.isin(geoid_10)
    is_unmatched = (~is_direct) & (~is_split)

    # --- direct tracts: keep as their own 2020 key ---
    direct = df_year[is_direct].copy()
    direct["fips11_2020"] = _ct(direct["fips11"])
    direct["xwalk_type"]  = "direct"

    counts = {
        "direct":    int(is_direct.sum()),
        "split":     int(is_split.sum()),
        "unmatched": int(is_unmatched.sum()),
    }

    if vintage_mode == "stable":
        _print_xwalk_block(year, vintage_mode, {**counts, "merge": 0,
                            "dropped": counts["split"] + counts["unmatched"]})
        return direct[["fips11_2020", "state_fips", "share_contents", "year",
                       "xwalk_type"] + cols].reset_index(drop=True), counts

    # --- split tracts: allocate across 2020 successors by area weight ---
    allocated_frames = [direct[["fips11_2020", "year", "xwalk_type"] + cols]]
    split = df_year[is_split].copy()
    if len(split):
        sub = rel[rel["GEOID_TRACT_10"].isin(set(split["fips11"]))].copy()
        sub["w"] = sub.groupby("GEOID_TRACT_10")["AREALAND_PART"].transform(
            lambda x: x / x.sum() if x.sum() > 0 else 1.0 / len(x)
        )
        # Drop zero-weight successors (AREALAND_PART == 0 while siblings have area): they
        # would receive count*0 = 0 for every column, i.e. all-zero phantom tracts
        # (margin=="empty") that only clutter the panel and contribute to nothing. Totals
        # are conserved (the remaining weights already sum to 1); the equal-weight
        # fallback above keeps w>0, so all-zero-area split sets are unaffected.
        sub = sub[sub["w"] > 0]
        merged = split.merge(
            sub[["GEOID_TRACT_10", "GEOID_TRACT_20", "w"]],
            left_on="fips11", right_on="GEOID_TRACT_10", how="inner",
        )
        for c in cols:
            merged[c] = merged[c] * merged["w"]
        # The relationship file predates the county-equivalent change, so its
        # 2020 successors are legacy-coded for Connecticut too — the 43 CT tracts
        # whose NFIP records still carry a 2010-vintage code arrive here.
        merged["fips11_2020"] = _ct(merged["GEOID_TRACT_20"])
        merged["xwalk_type"]  = "split"
        allocated_frames.append(merged[["fips11_2020", "year", "xwalk_type"] + cols])

    out = pd.concat(allocated_frames, ignore_index=True)
    # Re-derive state key and, for reporting, a merge flag: any 2020 key that
    # received rows from >1 distinct source (direct + split, or split + split).
    out["state_fips"] = out["fips11_2020"].str[:2]
    src_counts = out.groupby("fips11_2020")["fips11_2020"].transform("size")
    out.loc[(src_counts > 1) & (out["xwalk_type"] == "split"), "xwalk_type"] = "merge"
    counts["merge"]   = int((out["xwalk_type"] == "merge").sum())
    counts["dropped"] = counts["unmatched"]
    _print_xwalk_block(year, vintage_mode, counts)
    return out.reset_index(drop=True), counts


def _print_xwalk_block(year: int, mode: str, counts: dict[str, int]) -> None:
    """Report crosswalk classification as a labelled block (not a 'filter', brief §8)."""
    print(f"  Crosswalk [{mode}] {year}: "
          f"direct={counts.get('direct', 0):,}  split={counts.get('split', 0):,}  "
          f"merge(2020 keys)={counts.get('merge', 0):,}  "
          f"unmatched(dropped)={counts.get('unmatched', 0):,}")


def _collapse_to_2020_key(df_harm: pd.DataFrame,
                          sum_cols: list[str] | None = None) -> pd.DataFrame:
    """
    Sum allocated fractional rows to one row per harmonised 2020 tract.

    The per-tract xwalk_type from crosswalk_harmonize is intentionally NOT carried
    through: it exists only to derive the aggregate direct/split/merge class counts
    (reported in the build summary); nothing downstream consumes it per tract.

    *sum_cols* defaults to SUM_COLS; the zone path passes ZONE_SUM_COLS (W5/E3).
    """
    agg = {c: "sum" for c in (SUM_COLS if sum_cols is None else sum_cols)}
    g = df_harm.groupby("fips11_2020", as_index=False).agg(agg)
    g["state_fips"] = g["fips11_2020"].str[:2]
    g["share_contents"] = np.where(g["n_policies"] > 0, g["n_contents"] / g["n_policies"], np.nan)
    return g


# =============================================================
# STEP B' (C20 treatment A) — the unit path for every CHANGE output
# =============================================================
# The area allocation above (crosswalk_harmonize) is kept for ONE purpose: the
# LEVEL inputs dyn_panel_tract.parquet and dyn_income_levels_national.csv, which
# 11_SQ3_equity's H4b-d/H6b-d levels and 13's level figures read. Every change
# output of this stage is built on 07b's units instead: the per-code sums of
# aggregate_year are mapped to unit_id through tract_units.nfip_code (which
# carries Connecticut's legacy aliases, so the CT rename needs no step here) and
# summed. For additive sums that is the same number a join before GROUP BY gives.
# Codes in no unit (unmatched, as before) are dropped.
#
# VINTAGE MODES, redefined on units (author ruling C20 step 2):
#   "crosswalk"  the headline label, kept: all units
#   "all"        all units (identical to the headline by construction; kept so
#                the robustness grid keeps its rows)
#   "stable"     unmerged units only (tracts no retired code touches)
# Inside this stage the unit key travels in the column fips11_2020 so the shared
# roll-up (sq2_core.rollup_geo, tract level) and every join below run unchanged;
# every file written from the unit path names that column unit_id.

def unit_harmonize(df: pd.DataFrame, tu: pd.DataFrame, vintage_mode: str,
                   sum_cols: list[str] | None = None) -> pd.DataFrame:
    """Per-code sums of one year (aggregate_year, territories dropped) summed per
    07b unit; the key column is fips11_2020 = unit_id (see STEP B')."""
    cols = SUM_COLS if sum_cols is None else sum_cols
    code_unit = tu.drop_duplicates("nfip_code").set_index("nfip_code")["unit_id"]
    per_unit = tu.drop_duplicates("unit_id").set_index("unit_id")
    d = df.copy()
    d["unit_id"] = d["fips11"].astype(str).map(code_unit)
    d = d[d["unit_id"].notna()]
    if vintage_mode == "stable":
        d = d[~d["unit_id"].map(per_unit["is_merged"]).astype(bool)]
    g = d.groupby("unit_id", as_index=False)[cols].sum().rename(
        columns={"unit_id": "fips11_2020"})
    g["state_fips"] = g["fips11_2020"].map(per_unit["state_fips"])
    g["share_contents"] = np.where(g["n_policies"] > 0, g["n_contents"] / g["n_policies"],
                                   np.nan)
    return g


def _unit_panel_for(con: duckdb.DuckDBPyConnection, nfip_path: str, cov_scope: str,
                    tu: pd.DataFrame, vintage_mode: str,
                    by_zone: bool = False) -> pd.DataFrame:
    """The two-year outer panel on units (build_panel unchanged), with each unit's
    state_fips and county_fips taken from 07b (the 2020 member with the most
    baseline policies). *by_zone* gives the unit x zone panel."""
    sum_cols = ZONE_SUM_COLS if by_zone else SUM_COLS
    years = []
    for year in (Y0, Y1):
        with _quiet():
            df = aggregate_year(con, nfip_path, year, cov_scope, CONTENTS_CAP, by_zone=by_zone)
        df = df[~df["state_fips"].isin(TERRITORY_STATE_FIPS)]
        if not by_zone:
            years.append(unit_harmonize(df, tu, vintage_mode))
            continue
        frames = []
        for zone in ZONES:
            part = df[df["zone"] == zone].drop(columns=["zone"])
            if not len(part):
                continue
            u = unit_harmonize(part, tu, vintage_mode, sum_cols=ZONE_SUM_COLS)
            u["fips11_2020"] = u["fips11_2020"] + ZONE_KEY_SEP + zone
            frames.append(u)
        years.append(pd.concat(frames, ignore_index=True))
    with _quiet():
        panel = build_panel(years[0], years[1], sum_cols=sum_cols)
    if by_zone:
        key = panel["fips11_2020"].str.split(ZONE_KEY_SEP, n=1, expand=True)
        panel["fips11_2020"] = key[0]
        panel["zone"] = key[1]
    loc = tu.drop_duplicates("unit_id").set_index("unit_id")
    panel["state_fips"] = panel["fips11_2020"].map(loc["state_fips"])
    panel["county_fips"] = panel["fips11_2020"].map(loc["county"])
    return panel


def _unit_covariates(up: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """The unit-level frames the income split and the Step 8.2 deep-dive join,
    keyed fips11_2020 = unit_id: median_hh_income (07b's unit income),
    FIAR_median (07b's unit FIAR) and poverty_share (ACS {Y0} sums)."""
    u = up.rename(columns={"unit_id": "fips11_2020"})
    income = u[["fips11_2020", "median_hh_income"]].dropna(subset=["median_hh_income"])
    fiar = u[["fips11_2020", "FIAR_median"]]
    den = u[f"poverty_total_acs{Y0}"].where(u[f"poverty_total_acs{Y0}"] > 0)
    pov = pd.DataFrame({"fips11_2020": u["fips11_2020"],
                        "poverty_share": u[f"below_poverty_acs{Y0}"] / den})
    return {"income": income.reset_index(drop=True), "fiar": fiar, "poverty": pov}


# =============================================================
# STEP C — outer panel (zero-fill) + margin classification
# =============================================================

def build_panel(y0: pd.DataFrame, y1: pd.DataFrame,
                sum_cols: list[str] | None = None) -> pd.DataFrame:
    """
    Step C: OUTER join the two harmonised years on fips11_2020 and classify the
    extensive margin. An outer (not inner) join is essential: exits (Y0>0, Y1==0)
    are the sharpest erosion signal and exactly what an inner join would delete.

      stable : n_y0 > 0 AND n_y1 > 0
      exit   : n_y0 > 0 AND n_y1 == 0  -> CER = 1.0; CDI/DII undefined
      entry  : n_y0 == 0 AND n_y1 > 0  -> all rates undefined (no Y0 denom); count only

    *sum_cols* names the extensive columns that are zero-filled across the outer
    join; it defaults to SUM_COLS, and the zone path passes ZONE_SUM_COLS so
    premium_sum is zero-filled on the same rows as every other sum (W5/E3). A cell
    that exits therefore carries premium_sum_y1 = 0, not NaN — the same convention
    as its coverage.
    """
    y0 = y0.add_suffix("_y0").rename(columns={"fips11_2020_y0": "fips11_2020"})
    y1 = y1.add_suffix("_y1").rename(columns={"fips11_2020_y1": "fips11_2020"})
    panel = y0.merge(y1, on="fips11_2020", how="outer")

    for c in (SUM_COLS if sum_cols is None else sum_cols):
        panel[f"{c}_y0"] = panel[f"{c}_y0"].fillna(0.0)
        panel[f"{c}_y1"] = panel[f"{c}_y1"].fillna(0.0)

    panel["state_fips"] = panel["state_fips_y0"].fillna(panel["state_fips_y1"])
    panel["state_fips"] = panel["state_fips"].fillna(panel["fips11_2020"].str[:2])
    panel["county_fips"] = panel["fips11_2020"].str[:5]

    p0 = panel["n_policies_y0"].to_numpy()
    p1 = panel["n_policies_y1"].to_numpy()
    panel["margin"] = np.select(
        [(p0 > 0) & (p1 > 0), (p0 > 0) & (p1 == 0), (p0 == 0) & (p1 > 0)],
        ["stable", "exit", "entry"],
        default="empty",
    )
    print(f"\n  Outer panel: {len(panel):,} harmonised tracts | "
          f"stable={int((panel['margin'] == 'stable').sum()):,}  "
          f"exit={int((panel['margin'] == 'exit').sum()):,}  "
          f"entry={int((panel['margin'] == 'entry').sum()):,}")
    return panel


# =============================================================
# STEP D — split-sample masks (P2)
# =============================================================

def sample_mask(panel: pd.DataFrame, rule: str, min_policies: int) -> pd.Series:
    """
    Build a boolean sample mask from one panel under a given rule (brief §2/§D):
      "baseline" — n_y0 >= min (exits retained; the extensive margin is complete)
      "both"     — n_y0 >= min AND n_y1 >= min (balanced; stable means)
      "union"    — n_y0 >= min OR  n_y1 >= min (robustness only)
    """
    p0, p1 = panel["n_policies_y0"], panel["n_policies_y1"]
    if rule == "baseline":
        return p0 >= min_policies
    if rule == "both":
        return (p0 >= min_policies) & (p1 >= min_policies)
    if rule == "union":
        return (p0 >= min_policies) | (p1 >= min_policies)
    raise ValueError(f"PANEL rule must be baseline/both/union, got {rule!r}")


# =============================================================
# STEP E — roll-up to GEO_LEVEL and compute indicators (ratio-of-sums)
# =============================================================

# The six coverage-erosion indicators, the ratio-of-sums roll-up and the geo key
# moved to sq2_core on 2026-08-02 (safe_ratio, indicators_from_component_sums,
# ratio_of_sums_indicators, rollup_geo). They are defined ONCE there and reused by
# every computation site: this file's rollups and county_bootstrap, and the SQ3
# contrasts, which previously reached the same functions through this module's
# private names. To add or retire an indicator, edit sq2_core.


def tract_level_indicators(panel: pd.DataFrame, mask: pd.Series) -> pd.DataFrame:
    """Per-tract indicators (geo_key = tract) for equal-weight summaries / distributions."""
    sub = panel[mask].copy()
    sub["geo_key"] = sub["fips11_2020"]
    sub["n_tracts"] = 1
    return ratio_of_sums_indicators(sub)


def aggregate_indicators(panel: pd.DataFrame, mask_cer: pd.Series,
                         mask_cdidii: pd.Series) -> dict[str, float]:
    """
    National (whole-sample) ratio-of-sums point estimates: CER from the CER
    sample, CDI/DII/CTU from the balanced CDI/DII sample. Used for the headline
    aggregate row and as the statistic resampled by the county-cluster bootstrap.
    """
    cer_row = rollup_geo(panel, mask_cer, "national").iloc[0]
    cdi_row = rollup_geo(panel, mask_cdidii, "national").iloc[0]
    return {
        "CER": float(cer_row["CER"]),
        "CDI": float(cdi_row["CDI"]),
        "DII_building": float(cdi_row["DII_building"]),
        "DII_contents": float(cdi_row["DII_contents"]),
        "DII_combined": float(cdi_row["DII_combined"]),
        "CTU": float(cdi_row["CTU"]),
    }


# =============================================================
# STEP E (cont.) — margin decomposition (baseline/CER sample; includes exits)
# =============================================================

def margin_decomposition(panel: pd.DataFrame, mask_cer: pd.Series) -> dict[str, float]:
    """
    Decompose the total coverage CHANGE on the CER/baseline sample (the only sample
    whose extensive margin is complete, because it retains exits). "Change" is signed:
    positive = coverage fell, negative = coverage grew.

      extensive = (P_y0 - P_y1) * Cbar_y0        (fewer policies)
      intensive = P_y1 * (Cbar_y0 - Cbar_y1)     (thinner policies)

    Sum(extensive + intensive) = P_y0*Cbar_y0 - P_y1*Cbar_y1 = total coverage change.
    The headline CDI uses the BALANCED sample (clean intensive reading); this
    decomposition uses the baseline sample only to attribute the total coverage change.
    """
    sub = panel[mask_cer]
    P0 = sub["n_policies_y0"].to_numpy(dtype=float)
    P1 = sub["n_policies_y1"].to_numpy(dtype=float)
    S0 = sub["cov_sum_y0"].to_numpy(dtype=float)
    S1 = sub["cov_sum_y1"].to_numpy(dtype=float)
    Cbar0 = np.divide(S0, P0, out=np.zeros_like(S0), where=P0 > 0)
    Cbar1 = np.divide(S1, P1, out=np.zeros_like(S1), where=P1 > 0)
    extensive = float(np.sum((P0 - P1) * Cbar0))
    intensive = float(np.sum(P1 * (Cbar0 - Cbar1)))
    total = float(np.sum(S0) - np.sum(S1))
    return {
        "total_coverage_change": total,
        "extensive_component": extensive,
        "intensive_component": intensive,
        "extensive_share": extensive / total if total else float("nan"),
        "intensive_share": intensive / total if total else float("nan"),
    }


# =============================================================
# STEP E2 — margin decomposition PER INCOME TERCILE (SQ4 H8a input)
# =============================================================
# SELECTION LABELS. Every statistic row in the tercile artefact says, in its own
# cell, whether it was fixed before the data were seen or added afterwards. The
# strings are constants because they are quoted verbatim in 11_SQ3_equity.py's
# rendering and in the thesis; two hand-typed copies would drift.
PREREGISTERED_SELECTION: str = (
    "preregistered (decision register H8a; docs/preregistration_sq4.md §6)")
POST_HOC_SELECTION: str = (
    "post hoc, chosen after the preregistered share-gap CI proved uninformative")

# H8a asks whether the extensive margin's SHARE of the coverage decline falls with
# tract income: in low-income tracts a decline means losing protection entirely, in
# high-income tracts it means trimming it. That is the same decomposition Step 5
# already computes for the whole sample, evaluated inside each canonical income
# tercile. Nothing here re-derives the decomposition: every row calls
# margin_decomposition, so the ALL row is the SAME call Step 5 makes and is
# numerically identical to it by construction rather than by coincidence.

def _decomposition_from_rows(rows: np.ndarray, P0: np.ndarray, P1: np.ndarray,
                             S0: np.ndarray, S1: np.ndarray) -> dict[str, float]:
    """
    margin_decomposition's arithmetic on a ROW-INDEX SUBSET, plus the W4
    denominator — the one place the decomposition is evaluated per subset, so the
    point estimates and every bootstrap draw run through a single definition.

    Cbar0/Cbar1 use the divide-guarded convention (zero where the year's policy
    count is <= 0), so a tract with no baseline policies contributes nothing
    rather than a NaN that would poison the sums.

    baseline_coverage = sum(P_y0 * Cbar_y0) is the W4 denominator: a sum of
    NON-NEGATIVE terms, strictly positive as soon as one tract in the subset
    carries baseline coverage. That is the whole point of it — total_coverage_
    change, the preregistered share's denominator, is a NET change and can pass
    arbitrarily close to zero in a county resample, which is what made the
    share-gap CI uninformative.
    """
    p0, p1, s0, s1 = P0[rows], P1[rows], S0[rows], S1[rows]
    cbar0 = np.divide(s0, p0, out=np.zeros_like(s0), where=p0 > 0)
    cbar1 = np.divide(s1, p1, out=np.zeros_like(s1), where=p1 > 0)
    extensive = float(np.sum((p0 - p1) * cbar0))
    total = float(np.sum(s0) - np.sum(s1))
    intensive = float(np.sum(p1 * (cbar0 - cbar1)))
    baseline = float(np.sum(p0 * cbar0))
    return {
        "extensive_component": extensive,
        "intensive_component": intensive,
        "total_coverage_change": total,
        "baseline_coverage": baseline,
        # W4 (post hoc): both components normalised by the SAME positive
        # baseline. cushion_rate carries a minus sign so that a POSITIVE value
        # means coverage-per-policy GREW — the intensive margin cushioning the
        # extensive loss — matching the "cushion" the exploratory question asks about.
        "ext_rate": float(safe_ratio(extensive, baseline)),
        "cushion_rate": float(safe_ratio(-intensive, baseline)),
    }


def decomposition_by_income_group(panel: pd.DataFrame, group: pd.Series,
                                  mask_cer: pd.Series,
                                  groups: list[str] = INCOME_GROUPS) -> pd.DataFrame:
    """
    margin_decomposition evaluated on the CER/baseline sample within each income
    tercile, plus an "ALL" row and an "unknown" row.

    WHY "unknown" IS A ROW AND NOT DROPPED. assign_income_groups labels a tract
    "unknown" when it has no ACS income match. Those tracts are in the CER sample
    and carry real coverage, so they are part of the ALL decomposition. Reporting
    only low/medium/high would leave the components silently failing to add up —
    the group rows would sum to less than ALL by an unstated amount. With the
    unknown row present the three dollar components are EXACTLY additive:

        extensive_component:   low + medium + high + unknown == ALL
        intensive_component:   low + medium + high + unknown == ALL
        total_coverage_change: low + medium + high + unknown == ALL

    (exact in exact arithmetic; equal to floating-point summation order in
    practice — asserted with a relative tolerance in the unit tests).

    THE SHARES DO NOT ADD UP, and must never be summed: extensive_share is a
    RATIO of two group-local sums, so a weighted average with weights
    total_coverage_change(group)/total_coverage_change(ALL) recovers ALL's share,
    a plain sum does not. The H8a quantity is the DIFFERENCE of two of these
    shares (low minus high), whose interval is decomposition_gap_bootstrap's job.

    THE RATES DO ADD UP IN THE ONE SENSE THAT MATTERS (W4, post hoc). ext_rate
    and cushion_rate divide the SAME two dollar components by a group-local
    baseline that is itself additive, so a baseline-weighted average of the group
    rates recovers ALL's rate. They are still ratios and are still never summed
    plainly; what they buy is a denominator that cannot approach zero. See
    _decomposition_from_rows and decomposition_gap_bootstrap.

    Returns one row per group with n_tracts, the five margin_decomposition
    quantities and the three W4 columns (baseline_coverage, ext_rate,
    cushion_rate).
    """
    P0 = panel["n_policies_y0"].to_numpy(dtype=float)
    P1 = panel["n_policies_y1"].to_numpy(dtype=float)
    S0 = panel["cov_sum_y0"].to_numpy(dtype=float)
    S1 = panel["cov_sum_y1"].to_numpy(dtype=float)

    rows: list[dict[str, Any]] = []
    for grp in ["ALL"] + list(groups) + ["unknown"]:
        m = mask_cer if grp == "ALL" else (mask_cer & (group == grp))
        # The W4 rates come from _decomposition_from_rows — the SAME function the
        # bootstrap evaluates per draw — so a printed rate and its interval can
        # never be two different definitions of one name.
        rates = _decomposition_from_rows(np.flatnonzero(m.to_numpy()), P0, P1, S0, S1)
        rows.append({"row_kind": "group_decomposition", "group": grp,
                     "n_tracts": int(m.sum()), **margin_decomposition(panel, m),
                     "baseline_coverage": rates["baseline_coverage"],
                     "ext_rate": rates["ext_rate"],
                     "cushion_rate": rates["cushion_rate"]})
    return pd.DataFrame(rows)


def _extensive_share_from_rows(rows: np.ndarray, P0: np.ndarray, P1: np.ndarray,
                               S0: np.ndarray, S1: np.ndarray) -> float:
    """
    extensive_component / total_coverage_change over *rows* — the PREREGISTERED
    H8a share, delegated to _decomposition_from_rows so the point estimate, every
    bootstrap draw and the W4 rates all read one definition of the components.
    """
    d = _decomposition_from_rows(rows, P0, P1, S0, S1)
    total = d["total_coverage_change"]
    return d["extensive_component"] / total if total else float("nan")


def decomposition_gap_bootstrap(panel: pd.DataFrame, group: pd.Series,
                                mask_cer: pd.Series, n_boot: int,
                                seed: int) -> pd.DataFrame:
    """
    County-clustered bootstrap CI for the H8a headline

        extensive_share(low) - extensive_share(high)

    where extensive_share is the extensive component as a fraction of the group's
    total coverage change (Step E2). H8a predicts a POSITIVE gap: the extensive
    margin carries more of the decline where incomes are low.

    Resampling is COUNTY-clustered with replacement, exactly as county_bootstrap
    does and for the same reason — tract-level erosion is spatially correlated, so
    the effective sample size is the county count, not the tract count. Fractional
    crosswalk allocations stay within counties, so the cluster remains valid. B and
    the seed come from the module defaults; there is no --n-boot flag to override.

    Both groups are recomputed inside EVERY draw from the same resampled counties,
    so the difference is paired: a county that leaves the draw leaves it for both
    terciles, and the interval reflects the correlation between the two shares
    rather than treating them as independent samples.

    W4 (2026-07-31, POST HOC — see docs/decisions_sq4.md). Two companion
    statistics are evaluated ON THE SAME DRAWS:

        ext_rate(low)     - ext_rate(high)
        cushion_rate(low) - cushion_rate(high)

    where the rates divide the extensive / (negated) intensive component by the
    group's baseline coverage sum(P_y0 * Cbar_y0) instead of by its NET coverage
    change. SAME DRAWS is not a convenience: the reported claim is that on
    IDENTICAL resamples the preregistered share statistic is ill-conditioned
    while the rate gaps are stable, and that comparison is only valid if the two
    were evaluated on one set of resampled counties. It also removes any question
    of re-rolled draws. The single rng is therefore drawn from exactly once per
    replicate, in the same place and the same order as before, and each draw's
    resampled row set feeds all three statistics — so the preregistered gap's
    numbers are bit-identical to what this function returned before W4.

    Returns THREE rows, all shaped like county_bootstrap's (point / ci_lo /
    ci_hi / boot_se / n_boot / n_counties_total / eff_clusters), so the
    draws-diagnostics read the same way as every other interval this module
    reports. The preregistered share-gap row comes FIRST and is unchanged.
    """
    P0 = panel["n_policies_y0"].to_numpy(dtype=float)
    P1 = panel["n_policies_y1"].to_numpy(dtype=float)
    S0 = panel["cov_sum_y0"].to_numpy(dtype=float)
    S1 = panel["cov_sum_y1"].to_numpy(dtype=float)

    in_low  = (mask_cer & (group == "low")).to_numpy()
    in_high = (mask_cer & (group == "high")).to_numpy()

    def gap(rows_low: np.ndarray, rows_high: np.ndarray) -> float:
        return (_extensive_share_from_rows(rows_low, P0, P1, S0, S1)
                - _extensive_share_from_rows(rows_high, P0, P1, S0, S1))

    def rate_gaps(rows_low: np.ndarray, rows_high: np.ndarray) -> tuple[float, float]:
        lo = _decomposition_from_rows(rows_low, P0, P1, S0, S1)
        hi = _decomposition_from_rows(rows_high, P0, P1, S0, S1)
        return (lo["ext_rate"] - hi["ext_rate"],
                lo["cushion_rate"] - hi["cushion_rate"])

    rows_low0, rows_high0 = np.flatnonzero(in_low), np.flatnonzero(in_high)
    point = gap(rows_low0, rows_high0)
    point_ext_rate, point_cushion_rate = rate_gaps(rows_low0, rows_high0)

    uniq, county_to_rows = rows_by_group(panel["county_fips"].to_numpy())
    rng = np.random.default_rng(seed)
    n_clusters = len(uniq)
    draws = np.empty(n_boot)
    draws_ext_rate = np.empty(n_boot)
    draws_cushion_rate = np.empty(n_boot)
    for b in range(n_boot):
        drawn = uniq[rng.integers(n_clusters, size=n_clusters)]
        rows = np.concatenate([county_to_rows[c] for c in drawn])
        r_low, r_high = rows[in_low[rows]], rows[in_high[rows]]
        draws[b] = gap(r_low, r_high)
        draws_ext_rate[b], draws_cushion_rate[b] = rate_gaps(r_low, r_high)

    eff_clusters = int(len(pd.unique(panel.loc[in_low | in_high, "county_fips"])))

    def _row(row_kind: str, statistic: str, point_est: float,
             draw_set: np.ndarray, hypothesis: str, selection: str) -> dict[str, Any]:
        finite = draw_set[np.isfinite(draw_set)]
        return {
            "row_kind": row_kind,
            "group": "low_minus_high",
            "statistic": statistic,
            "point": point_est,
            "ci_lo": float(np.percentile(finite, 2.5)) if len(finite) else np.nan,
            "ci_hi": float(np.percentile(finite, 97.5)) if len(finite) else np.nan,
            "boot_se": float(finite.std()) if len(finite) else np.nan,
            "n_boot": int(len(finite)),
            "n_counties_total": n_clusters,
            "eff_clusters": eff_clusters,
            "hypothesis": hypothesis,
            "selection": selection,
        }

    return pd.DataFrame([
        _row("low_minus_high_gap",
             "extensive_share(low) - extensive_share(high)", point, draws,
             "H8a (descriptive, directional): positive gap expected",
             PREREGISTERED_SELECTION),
        _row("low_minus_high_rate_gap",
             "ext_rate(low) - ext_rate(high)", point_ext_rate, draws_ext_rate,
             "H8a companion (descriptive, exploratory): positive gap expected",
             POST_HOC_SELECTION),
        _row("low_minus_high_rate_gap",
             "cushion_rate(low) - cushion_rate(high)", point_cushion_rate,
             draws_cushion_rate,
             "H8a companion (descriptive, exploratory): no preregistered direction",
             POST_HOC_SELECTION),
    ])


# =============================================================
# STEP E3 — tract x zone panel and the SFHA contrast (SQ4 H8c input)
# =============================================================
# H8c asks whether the adjustment CHANNEL differs by choice set: where the mandatory
# purchase requirement can bind (SFHA) the decline should run through deductibles
# rather than exit; where cover is voluntary (non-SFHA) it should run through exit.
# Answering it needs the same primitives the tract pipeline already computes, split
# by zone — so everything below reuses the existing machinery rather than restating
# it: aggregate_year(by_zone=True) for the primitives, crosswalk_harmonize and
# _collapse_to_2020_key for the 2020 harmonisation, build_panel for the outer join
# and margin classification, sample_mask for the floors, and rollup_geo (hence
# indicators_from_component_sums) for the indicators.

def _harmonized_year_by_zone(con: duckdb.DuckDBPyConnection, nfip_path: str, year: int,
                             cov_scope: str, xwalk_path: str,
                             vintage_mode: str) -> pd.DataFrame:
    """
    Step A (zone-split) + territory drop + Step B crosswalk, per zone, collapsed to
    one row per (2020 tract, zone).

    The crosswalk is applied to each zone's frame SEPARATELY and the results are
    concatenated. That is exact, not an approximation: the split allocation
    multiplies every SUM_COL by a per-successor weight, which is linear, so
    allocating SFHA and non-SFHA separately and summing gives what allocating their
    total would have given. Doing it this way reuses crosswalk_harmonize unchanged
    instead of teaching it a second grouping key.

    ZONE_SUM_COLS (= SUM_COLS + premium_sum) is what travels here, so the W5/E3
    premium dollars are allocated by the identical area weights as the coverage
    dollars beside them.
    """
    df = aggregate_year(con, nfip_path, year, cov_scope, CONTENTS_CAP, by_zone=True)
    df = df[~df["state_fips"].isin(TERRITORY_STATE_FIPS)]
    frames = []
    for zone in ZONES:
        part = df[df["zone"] == zone].drop(columns=["zone"])
        if not len(part):
            continue
        harm, _ = crosswalk_harmonize(part, xwalk_path, XWALK_WEIGHT, vintage_mode,
                                      sum_cols=ZONE_SUM_COLS)
        collapsed = _collapse_to_2020_key(harm, sum_cols=ZONE_SUM_COLS)
        collapsed["zone"] = zone
        frames.append(collapsed)
    out = pd.concat(frames, ignore_index=True)
    # Composite key: tract first, so county_fips/state_fips slicing still works.
    out["fips11_2020"] = out["fips11_2020"] + ZONE_KEY_SEP + out["zone"]
    return out.drop(columns=["zone"])


def build_zone_panel(con: duckdb.DuckDBPyConnection, nfip_path: str, cov_scope: str,
                     xwalk_path: str, vintage_mode: str) -> pd.DataFrame:
    """
    The two-year outer panel at (tract, zone) level, with the zone recovered as its
    own column.

    build_panel is called UNCHANGED on the composite key, so the outer join, the
    zero-fill and the exit/entry/stable margin classification are the identical
    logic the tract panel uses — a zone cell that loses all its policies is an
    "exit" by exactly the same rule.

    SUMMING THIS PANEL BACK TO TRACT LEVEL REPRODUCES dyn_panel_tract TO WITHIN ONE
    ULP, NOT BIT-EXACTLY. Verified against the frozen tract panel on 2026-07-30
    (66,616 tracts, identical tract set): worst RELATIVE difference 2.525e-16 =
    1.14x float64 epsilon, every column identical once rounded to two decimals.
    The residual is confined to crosswalk-SPLIT tracts (~2-3% of rows; the rest are
    bit-identical) and its cause is the one aggregate_year's ORDER BY already
    documents — fractional allocation makes float summation order matter, and
    grouping by (tract, zone) sums in a different order than grouping by tract.
    It is arithmetic noise, not a difference in definition. No existing artefact is
    affected: the zone outputs are new files and dyn_panel_tract is untouched.
    """
    y0 = _harmonized_year_by_zone(con, nfip_path, Y0, cov_scope, xwalk_path, vintage_mode)
    y1 = _harmonized_year_by_zone(con, nfip_path, Y1, cov_scope, xwalk_path, vintage_mode)
    panel = build_panel(y0, y1, sum_cols=ZONE_SUM_COLS)
    key = panel["fips11_2020"].str.split(ZONE_KEY_SEP, n=1, expand=True)
    panel["fips11_2020"] = key[0]
    panel["zone"] = key[1]
    return panel


def _zone_rollup(zpanel: pd.DataFrame, mask_cer: pd.Series,
                 mask_cdidii: pd.Series, geo_level: str) -> pd.DataFrame:
    """
    The two-sample zone roll-up, keyed by *geo_level* ("zone" or "zone_tercile").

    Extracted so the national zone contrast and the W5/E1 zone x tercile matrix are
    the SAME arithmetic on a finer key, not two implementations of one idea: CER
    from the baseline-floor sample (exits retained), CDI/DII/CTU from the both-years
    sample, both through rollup_geo and therefore through
    indicators_from_component_sums. Returns the merged frame keyed by geo_key.
    """
    cer = rollup_geo(zpanel, mask_cer, geo_level)[["geo_key", "CER", "P_y0", "P_y1", "n_tracts"]]
    cer = cer.rename(columns={"n_tracts": "n_cells_cer",
                              "P_y0": "P_y0_cer", "P_y1": "P_y1_cer"})
    cdi = rollup_geo(zpanel, mask_cdidii, geo_level).drop(columns=["CER"])
    cdi = cdi.rename(columns={"n_tracts": "n_cells_cdidii"})
    return cdi.merge(cer, on="geo_key", how="outer")


def zone_contrast(zpanel: pd.DataFrame, mask_cer: pd.Series,
                  mask_cdidii: pd.Series, floor_label: str = FLOOR_PIPELINE,
                  min_policies: int = MIN_POLICIES) -> pd.DataFrame:
    """
    CER / CDI / DII / CTU per flood zone, on the tract x zone panel.

    SAMPLES ARE THE PIPELINE'S, UNCHANGED: CER from the baseline-year floor
    (PANEL_CER, exits retained), CDI/DII/CTU from the both-years floor
    (PANEL_CDIDII), both at MIN_POLICIES — applied by the same sample_mask call the
    tract pipeline makes. The unit is the (tract, zone) CELL, so the floor is a
    floor on the cell: a tract with 12 policies split 6/6 across zones clears the
    tract floor but neither of its cells does. That is the consequence of mirroring
    the rule onto the finer unit rather than inventing a second rule, and it is why
    the cell counts below are reported beside every indicator.

    *floor_label* / *min_policies* only LABEL and describe the masks the caller
    passes; they do not filter anything here. They exist because W5 reports the
    same contrast at a floor of 1 as a sensitivity (see zone_extensions), and a row
    that does not say which floor produced it is unreadable next to one that does.
    The defaults reproduce the pipeline row exactly.

    Returns one row per zone with both sample sizes and the six indicators.
    """
    out = _zone_rollup(zpanel, mask_cer, mask_cdidii, "zone").rename(
        columns={"geo_key": "zone"})
    out["row_kind"] = "zone"
    out["tercile"] = "ALL"
    out["tercile_basis"] = "n/a"
    out["floor"] = floor_label
    out["min_policies_floor"] = min_policies
    out["zone_column"] = ZONE_COL
    out["sfha_rule"] = "ratedFloodZone LIKE 'A%' OR LIKE 'V%'"
    out["cer_sample"] = f"{PANEL_CER} floor >= {min_policies} in {Y0} (cell-level)"
    out["cdidii_sample"] = f"{PANEL_CDIDII} floor >= {min_policies} in {Y0} & {Y1} (cell-level)"
    lead = ["row_kind", "zone", "tercile", "tercile_basis", "floor",
            "n_cells_cer", "n_cells_cdidii", "P_y0_cer", "P_y1_cer"] + INDICATORS
    return out[lead + [c for c in out.columns if c not in lead]]


# =============================================================
# STEP 5.4 — W5 ZONE EXTENSIONS: E1 matrix, composition, E3 drift
# =============================================================
# EXPLORATORY THROUGHOUT (docs/decisions_sq4.md, W5). H8c's zone contrast was the
# strongest descriptive result of the SQ4 Prüfschritt, and these extensions were
# chosen after reading it. They carry no confirmatory weight and no verdict
# language; every row says which floor and which tercile cut produced it.
#
#   E1  the zone contrast inside each income tercile — canonical cuts primary,
#       zone-internal cuts as a cut-placement robustness check, plus a composition
#       row answering "who is IN each zone" rather than "what happened inside it".
#   E3  aggregate mean-premium drift per zone, nationally and per tercile, and once
#       more on the both-zones tract subset as a partial composition control.
#
# WHAT E1 CANNOT DO. The tercile label is a property of the TRACT, and a tract can
# hold cells in both zones. So a low-income SFHA cell and a low-income non-SFHA cell
# may belong to one tract. The matrix is a partition of CELLS, never of tracts, and
# that is why the within-tract contrast (E2) is computed separately in
# 11_SQ3_equity.py rather than being read off this matrix.

def _zone_income_labels(zpanel: pd.DataFrame, income_df: pd.DataFrame,
                        mask_cer: pd.Series, basis: str,
                        cuts: "tuple[float, float] | None",
                        ) -> tuple[pd.Series, dict[str, tuple[float, float]]]:
    """
    Income-tercile label per (tract, zone) cell, under one cut *basis*.

    canonical      the national cuts every other SQ4 quantity uses, so "low" here
                   is the same dollar band as "low" in H8a and H9.
    zone_internal  the cuts recomputed INSIDE each zone (policy-weighted terciles
                   of the zone's own CER-sample cells), i.e. assign_income_groups'
                   local fallback applied per zone. A robustness check on where the
                   cuts fall, nothing more.

    Both go through assign_income_groups, so "unknown" (no ACS income match) means
    the same thing in both and the four labels always partition the cells.

    Returns (labels aligned to zpanel.index, {zone or "ALL": (lo_cut, hi_cut)}).
    """
    if basis == TERCILE_BASIS_CANONICAL:
        labels, info = assign_income_groups(zpanel, income_df, mask_cer, cuts=cuts)
        return labels, {"ALL": (info["income_cut_low_medium"],
                                info["income_cut_medium_high"])}
    if basis != TERCILE_BASIS_ZONE_INTERNAL:
        raise ValueError(f"tercile basis must be {TERCILE_BASIS_CANONICAL!r} or "
                         f"{TERCILE_BASIS_ZONE_INTERNAL!r}, got {basis!r}")

    labels = pd.Series("unknown", index=zpanel.index, dtype=object)
    cut_by_zone: dict[str, tuple[float, float]] = {}
    for zone in ZONES:
        sel = (zpanel["zone"] == zone).to_numpy()
        sub = zpanel[sel]
        if not len(sub):
            continue
        # cuts=None -> assign_income_groups computes policy-weighted terciles over
        # the reference mask, which here is the zone's own CER-sample cells.
        lbl, info = assign_income_groups(sub, income_df, mask_cer[sel], cuts=None)
        labels.loc[sel] = lbl.to_numpy()
        cut_by_zone[zone] = (info["income_cut_low_medium"],
                             info["income_cut_medium_high"])
    return labels, cut_by_zone


def zone_tercile_matrix(zpanel: pd.DataFrame, labels: pd.Series,
                        mask_cer: pd.Series, mask_cdidii: pd.Series,
                        basis: str, floor_label: str, min_policies: int,
                        cut_by_zone: dict[str, tuple[float, float]],
                        ) -> pd.DataFrame:
    """
    E1: the zone contrast evaluated inside each income tercile (one row per
    zone x tercile), through rollup_geo on the composite "zone|tercile" key.

    SUMMABILITY IS THE REASON THE PIPELINE FLOOR IS PRIMARY. The rows partition the
    same cells the zone row aggregates, and every indicator is a ratio of SUMS, so
    the tercile rows' component sums add back to the zone row's exactly.
    assert_zone_tercile_summability checks that rather than trusting it.
    """
    work = zpanel.copy()
    work["income_group"] = labels.to_numpy()
    out = _zone_rollup(work, mask_cer, mask_cdidii, "zone_tercile")
    key = out["geo_key"].str.split(ZONE_KEY_SEP, n=1, expand=True)
    out.insert(0, "zone", key[0])
    out.insert(1, "tercile", key[1])
    out = out.drop(columns=["geo_key"])
    out.insert(0, "row_kind", "zone_tercile")
    out["tercile_basis"] = basis
    out["floor"] = floor_label
    out["min_policies_floor"] = min_policies
    out["tercile_cut_lo"] = [cut_by_zone.get(z, cut_by_zone.get("ALL", (np.nan, np.nan)))[0]
                             for z in out["zone"]]
    out["tercile_cut_hi"] = [cut_by_zone.get(z, cut_by_zone.get("ALL", (np.nan, np.nan)))[1]
                             for z in out["zone"]]
    return out.sort_values(["zone", "tercile"]).reset_index(drop=True)


def assert_zone_tercile_summability(matrix: pd.DataFrame, zone_rows: pd.DataFrame,
                                    rtol: float = 1e-9) -> dict[str, float]:
    """
    HARD CHECK: the E1 tercile rows must add back to the zone rows they sit under.

    Checked on the SUMS (cell counts and both years' policy counts), because those
    are what is additive; the indicators are ratios of them and would only be
    additive by accident. A failure means the tercile labels are not a partition of
    the cells — a dropped or duplicated cell — which would make the whole matrix
    unreadable beside the national contrast. It raises rather than warns.

    Returns the worst relative deviation per checked column, for the run log.
    """
    checked = ["n_cells_cer", "n_cells_cdidii", "P_y0_cer", "P_y1_cer",
               "P_y0", "P_y1"]
    checked = [c for c in checked if c in matrix.columns and c in zone_rows.columns]
    summed = matrix.groupby("zone", as_index=True)[checked].sum()
    target = zone_rows.set_index("zone")[checked]
    worst: dict[str, float] = {}
    for col in checked:
        a = summed[col].reindex(target.index).to_numpy(dtype=float)
        b = target[col].to_numpy(dtype=float)
        denom = np.where(np.abs(b) > 0, np.abs(b), 1.0)
        dev = float(np.max(np.abs(a - b) / denom)) if len(b) else 0.0
        worst[col] = dev
        if dev > rtol:
            raise AssertionError(
                f"E1 summability FAILED on {col}: the zone x tercile rows sum to "
                f"{a.tolist()} against the zone rows' {b.tolist()} (worst relative "
                f"deviation {dev:.3e} > {rtol:.0e}). The tercile labels are not a "
                f"partition of the zone's cells; STOP rather than report a matrix "
                f"that does not reconstruct the H8c row.")
    return worst


def zone_composition(zpanel: pd.DataFrame, labels: pd.Series, mask_cer: pd.Series,
                     floor_label: str, min_policies: int) -> pd.DataFrame:
    """
    Composition: what share of each zone's policies and cells sits in each tercile.

    This answers a DIFFERENT question from the E1 matrix — "are low-income tracts
    over-represented in the SFHA?" rather than "what happened inside the SFHA's
    low-income tracts?" — and it is why the composition row uses CANONICAL cuts.
    Zone-INTERNAL cuts cannot answer it by construction: recutting inside a zone
    forces each tercile to hold a third of that zone's policy weight, so every
    composition share would come out at one third by definition.

    Computed over the CER-sample cells at the given floor (the same universe as the
    primary E1 rows). One row per zone x tercile; the shares sum to 1 within a zone.
    A "cell" is one (tract, zone) pair, so the cell share IS the share of the zone's
    tracts.
    """
    sub = zpanel[mask_cer].copy()
    sub["income_group"] = labels[mask_cer].to_numpy()
    rows: list[dict[str, Any]] = []
    for zone in ZONES:
        z = sub[sub["zone"] == zone]
        pol_total = float(z["n_policies_y0"].sum())
        cells_total = int(len(z))
        for terc in list(INCOME_GROUPS) + ["unknown"]:
            part = z[z["income_group"] == terc]
            rows.append({
                "row_kind": "composition", "zone": zone, "tercile": terc,
                "tercile_basis": TERCILE_BASIS_CANONICAL,
                "floor": floor_label, "min_policies_floor": min_policies,
                "n_cells_cer": int(len(part)),
                "P_y0_cer": float(part["n_policies_y0"].sum()),
                "share_policies_y0": float(safe_ratio(part["n_policies_y0"].sum(),
                                                       pol_total)),
                "share_cells": float(safe_ratio(len(part), cells_total)),
                "composition_note": ("share of the zone's baseline policies / cells "
                                     "in this CANONICAL tercile; zone-internal cuts "
                                     "cannot answer this by construction"),
            })
    return pd.DataFrame(rows)


def both_zone_tracts(zpanel: pd.DataFrame, mask_cer: pd.Series) -> set[str]:
    """
    The tracts whose SFHA *and* non-SFHA cell both clear the CER floor.

    The E2 sample definition (author decision W5.2), computed here so the factory's
    E3 both-zones variant and 12_SQ4_equity's E2 statistics describe the same
    tracts. Both derive it from the same flag (`in_cer_sample` in the written
    panel), by the same rule.
    """
    sub = zpanel[mask_cer]
    per_tract = sub.groupby("fips11_2020")["zone"].nunique()
    return set(per_tract.index[per_tract == len(ZONES)])


def _drift_row(cells: pd.DataFrame, **labels: Any) -> dict[str, Any]:
    """One aggregate premium-drift row from a set of (tract, zone) cells.

        drift = (sum premium_y1 / sum policies_y1) / (sum premium_y0 / sum policies_y0) - 1

    A ratio of sums, matching every other indicator in this module: the mean
    premium of the cells' policies in each year, then the relative change. Both
    means are guarded (-> NaN on an empty year) by safe_ratio, so a zone-year with
    no surviving policies reads as undefined rather than as a drift of -100%.
    """
    pol0 = float(cells["n_policies_y0"].sum())
    pol1 = float(cells["n_policies_y1"].sum())
    prem0 = float(cells["premium_sum_y0"].sum())
    prem1 = float(cells["premium_sum_y1"].sum())
    mean0 = float(safe_ratio(prem0, pol0))
    mean1 = float(safe_ratio(prem1, pol1))
    return {
        "row_kind": "premium_drift", **labels,
        "n_cells_cer": int(len(cells)),
        "P_y0_cer": pol0, "P_y1_cer": pol1,
        "premium_sum_y0": prem0, "premium_sum_y1": prem1,
        "mean_premium_y0": mean0, "mean_premium_y1": mean1,
        "premium_drift": float(safe_ratio(mean1 - mean0, mean0)),
        "premium_column": PREMIUM_COL,
        "caveat": E3_CAVEAT,
    }


def zone_premium_drift(zpanel: pd.DataFrame, labels: pd.Series, mask_cer: pd.Series,
                       floor_label: str, min_policies: int) -> pd.DataFrame:
    """
    E3 (author decision W5.3b): aggregate mean-premium drift per zone, in BOTH
    variants the decision asks for —

      subset "national"   every CER-sample cell of the zone, nationally and inside
                          each CANONICAL income tercile;
      subset "both_zones" the same zone aggregate restricted to tracts that hold a
                          qualifying cell in BOTH zones — a partial composition
                          control, since the two zone figures then describe one set
                          of tracts rather than two different ones.

    Universe: the CER sample (baseline floor, exits retained) — the same sample the
    E2 both-zones definition uses, so "both zones" means one thing in this stage.

    EVERY ROW CARRIES THE CAVEAT. Aggregate drift is a change in the mean premium of
    whoever is in force, so an exit of cheap policies raises it with no price
    change anywhere. A continuing-policy drift would need policy-level linkage the
    factory does not build; that is stated in the `caveat` cell, not left to a
    reader to reconstruct.
    """
    sub = zpanel[mask_cer].copy()
    sub["income_group"] = labels[mask_cer].to_numpy()
    both = both_zone_tracts(zpanel, mask_cer)

    rows: list[dict[str, Any]] = []
    for zone in ZONES:
        z = sub[sub["zone"] == zone]
        rows.append(_drift_row(z, zone=zone, tercile="ALL", tercile_basis="n/a",
                               floor=floor_label, min_policies_floor=min_policies,
                               subset="national"))
        for terc in list(INCOME_GROUPS) + ["unknown"]:
            rows.append(_drift_row(
                z[z["income_group"] == terc], zone=zone, tercile=terc,
                tercile_basis=TERCILE_BASIS_CANONICAL, floor=floor_label,
                min_policies_floor=min_policies, subset="national"))
        rows.append(_drift_row(
            z[z["fips11_2020"].isin(both)], zone=zone, tercile="ALL",
            tercile_basis="n/a", floor=floor_label, min_policies_floor=min_policies,
            subset="both_zones"))
    return pd.DataFrame(rows)


def zone_extensions(zpanel: pd.DataFrame, income_df: pd.DataFrame,
                    cuts: "tuple[float, float] | None") -> dict[str, Any]:
    """
    Build every W5 row: the two national zone rows per floor, the E1 matrix under
    both cut bases and both floors, the composition rows, and the E3 drift rows.

    Loop order is floor -> basis, so ONE pair of sample masks is built per floor and
    reused by everything at that floor; the pipeline floor comes first and its
    canonical/pipeline block is the primary. Returns the assembled frame plus the
    summability report and the both-zones counts the run log prints.
    """
    frames: list[pd.DataFrame] = []
    summability: dict[str, dict[str, float]] = {}
    both_zone_n: dict[str, int] = {}

    for floor_label, min_pol in ZONE_FLOORS:
        m_cer = sample_mask(zpanel, PANEL_CER, min_pol)
        m_cdi = sample_mask(zpanel, PANEL_CDIDII, min_pol)
        zone_rows = zone_contrast(zpanel, m_cer, m_cdi, floor_label, min_pol)
        both_zone_n[floor_label] = len(both_zone_tracts(zpanel, m_cer))
        if floor_label != FLOOR_PIPELINE:
            # The pipeline zone rows are already written by the caller (they ARE the
            # H8c row); only the sensitivity floor adds zone rows here.
            frames.append(zone_rows)
        for basis in (TERCILE_BASIS_CANONICAL, TERCILE_BASIS_ZONE_INTERNAL):
            with _quiet():   # assign_income_groups' own two-line cut report, x6
                labels, cut_by_zone = _zone_income_labels(zpanel, income_df, m_cer,
                                                          basis, cuts)
            matrix = zone_tercile_matrix(zpanel, labels, m_cer, m_cdi, basis,
                                         floor_label, min_pol, cut_by_zone)
            summability[f"{floor_label}/{basis}"] = assert_zone_tercile_summability(
                matrix, zone_rows)
            frames.append(matrix)
            if basis == TERCILE_BASIS_CANONICAL:
                # Composition and drift are defined on the canonical cuts only —
                # composition because zone-internal cuts cannot answer it, drift
                # because it is reported against the same "low" as H8a/H9.
                frames.append(zone_composition(zpanel, labels, m_cer,
                                               floor_label, min_pol))
                frames.append(zone_premium_drift(zpanel, labels, m_cer,
                                                 floor_label, min_pol))
    return {"rows": pd.concat(frames, ignore_index=True),
            "summability": summability, "both_zone_n": both_zone_n}


# =============================================================
# STEP F — indicator distributions + deductible levels
# =============================================================
# (INDICATORS / INDICATOR_META are defined once near the top, in CONSTANTS.)


def indicator_distribution(tract_ind_cer: pd.DataFrame,
                           tract_ind_cdidii: pd.DataFrame) -> pd.DataFrame:
    """
    Step F: distribution of each indicator across the reporting units (tract-
    level here). CER on the CER sample; CDI/DII/CTU on the CDI/DII sample.
    Reports N, mean, median, SD, P10/25/50/75/90, min/max, share_eroding.
    """
    rows = []
    for name in INDICATORS:
        src = tract_ind_cer if name == "CER" else tract_ind_cdidii
        a = src[name].to_numpy(dtype=float)
        a = a[np.isfinite(a)]
        if len(a) == 0:
            continue
        pct = np.percentile(a, [10, 25, 50, 75, 90])
        rows.append({
            "indicator": name, "N": len(a),
            "mean": float(np.mean(a)), "median": float(np.median(a)),
            "sd": float(np.std(a, ddof=1)) if len(a) > 1 else float("nan"),
            "P10": pct[0], "P25": pct[1], "P50": pct[2], "P75": pct[3], "P90": pct[4],
            "min": float(a.min()), "max": float(a.max()),
            "share_eroding": float(np.mean(a > EROSION_EPS)),   # > EPS, not > 0 (see EROSION_EPS)
            # "mean"/"median" above ARE the equal-weighted values; only the trimmed
            # mean adds information (P5's third central-tendency variant).
            "trim10": _summ_stat(a, "trim10"),
        })
    return pd.DataFrame(rows)


def deductible_distribution(con: duckdb.DuckDBPyConnection, nfip_path: str) -> pd.DataFrame:
    """
    Step F: deductible level distributions for the three DII variants, both years.
    For building (all policies), contents (contents holders only) and combined
    (per-policy total = building$ + contents$ where present -- the RAW sum, not snapped
    to the DEDUCTIBLE_MAP grid, so it can land off-grid, e.g. $7,000), report the share
    at each dollar level Y0 vs Y1, the modal deductible, and the high-deductible share
    at $5,000 and $10,000 — a cleaner "buying down" signal than a mean shift.
    n_contents / take-up is reported beside the contents pool.

    The frame carries two row kinds, tagged by a row_type column so the CSV is
    self-describing:
      row_type="level"   — one row per (variant, year, deductible dollar level):
                           its policy count (n) and share of the year's pool.
      row_type="summary" — one row per (variant, year, high-deductible threshold):
                           the share at/above that threshold (share), the modal
                           deductible, and the pool size (pool_n); n is not a count
                           here (left NaN), and metric names the threshold.
    """
    _ensure_nfip_view(con, nfip_path)
    state_clause = ""   # national-only; no state restriction
    ded_b = _deductible_case_sql("buildingDeductibleCode")
    ded_c = _deductible_case_sql("contentsDeductibleCode")

    rows = []
    for year in (Y0, Y1):
        # In-force from 07's single definition; the state clause is this query's
        # own restriction and is appended to it, never folded into it.
        base_where = f"{sq2_core.in_force_sql(year)} {state_clause}"
        # building: value distribution over all policies with a non-null code
        for variant, expr, extra in [
            ("building", ded_b, "AND (" + ded_b + ") IS NOT NULL"),
            ("contents", ded_c, "AND totalContentsInsuranceCoverage > 0 AND (" + ded_c + ") IS NOT NULL"),
            ("combined",
             f"({ded_b} + CASE WHEN totalContentsInsuranceCoverage > 0 THEN COALESCE({ded_c},0) ELSE 0 END)",
             "AND (" + ded_b + ") IS NOT NULL"),
        ]:
            dist = con.execute(f"""
                SELECT {expr} AS ded_amt, COUNT(*) AS n
                FROM nfip
                WHERE {base_where} {extra}
                GROUP BY 1 ORDER BY 1
            """).df()
            total = float(dist["n"].sum())
            if total == 0:
                continue
            for _, r in dist.iterrows():
                rows.append({
                    "row_type": "level",
                    "variant": variant, "year": year, "deductible": float(r["ded_amt"]),
                    "n": float(r["n"]), "share": float(r["n"]) / total,
                })
            # Deterministic modal deductible: break count ties toward the LOWER dollar
            # level, so the reported mode never depends on incidental row order.
            modal = float(dist.sort_values(["n", "ded_amt"], ascending=[False, True])["ded_amt"].iloc[0])
            for thr in HIGH_DEDUCTIBLE_THRESHOLDS:
                hi = float(dist.loc[dist["ded_amt"] >= thr, "n"].sum()) / total
                rows.append({
                    "row_type": "summary",
                    "variant": variant, "year": year,
                    "deductible": float(thr), "n": float("nan"),
                    "share": hi, "metric": f"high_ded_share_ge_{int(thr)}",
                    "modal_deductible": modal, "pool_n": int(total),
                })
    return pd.DataFrame(rows)


# =============================================================
# STEP H — county-cluster bootstrap (inference respecting spatial dependence)
# =============================================================

# rows_by_group (the O(n log n) cluster row index both bootstraps resample over)
# moved to sq2_core on 2026-08-02.

def county_bootstrap(panel: pd.DataFrame, mask_cer: pd.Series, mask_cdidii: pd.Series,
                     n_boot: int, seed: int) -> pd.DataFrame:
    """
    County-clustered nonparametric bootstrap of the aggregate ratio-of-sums
    indicators. The binding constraint on precision is the EFFECTIVE county-cluster
    count (reported live as eff_clusters_cdidii -- ~2,400 for the national CDI/DII
    sample; far fewer for a single-state scope, e.g. FL ~67, AZ ~15 counties), not
    the tract count, so we resample COUNTIES with replacement and recompute each
    indicator from the sums. Fractional crosswalk allocations stay within counties,
    so the bootstrap remains valid. B replicates, seed fixed. Reports the point
    estimate, 2.5/97.5 percentiles, and the effective cluster count.
    """
    point = aggregate_indicators(panel, mask_cer, mask_cdidii)

    # Pre-index tracts by county for fast resampling.
    uniq, county_to_rows = rows_by_group(panel["county_fips"].to_numpy())
    cer_arr = mask_cer.to_numpy()
    cdi_arr = mask_cdidii.to_numpy()

    sum_cols = [f"{c}_{y}" for c in SUM_COLS for y in ("y0", "y1")]
    M = panel[sum_cols].to_numpy(dtype=float)
    idx = {name: i for i, name in enumerate(sum_cols)}

    def indicators_from_rows(rows_cer: np.ndarray, rows_cdi: np.ndarray) -> dict[str, Any]:
        # CER comes from its own (exit-retaining) sample; CDI/DII/CTU from the
        # balanced sample. Shared indicator formulas keep this in lock-step with the
        # vectorized rollup -- see indicators_from_component_sums.
        def col(rows: np.ndarray, name: str) -> float: return float(M[rows, idx[name]].sum())
        cdi_sums = {name: col(rows_cdi, name) for name in sum_cols}
        return indicators_from_component_sums(
            col(rows_cer, "n_policies_y0"), col(rows_cer, "n_policies_y1"), cdi_sums)

    rng = np.random.default_rng(seed)
    keys = list(INDICATORS)
    boot = {k: np.empty(n_boot) for k in keys}
    n_clusters = len(uniq)
    for b in range(n_boot):
        draw = uniq[rng.integers(n_clusters, size=n_clusters)]
        rows = np.concatenate([county_to_rows[c] for c in draw])
        rows_cer = rows[cer_arr[rows]]
        rows_cdi = rows[cdi_arr[rows]]
        vals = indicators_from_rows(rows_cer, rows_cdi)
        for k in keys:
            boot[k][b] = vals[k]

    # Effective cluster count = counties actually contributing to the CDI/DII sample.
    eff_clusters = int(len(pd.unique(panel.loc[mask_cdidii, "county_fips"])))
    rows_out = []
    for k in keys:
        bk = boot[k][np.isfinite(boot[k])]
        rows_out.append({
            "indicator": k, "point": point[k],
            "ci_lo": float(np.percentile(bk, 2.5)) if len(bk) else np.nan,
            "ci_hi": float(np.percentile(bk, 97.5)) if len(bk) else np.nan,
            "boot_se": float(bk.std()) if len(bk) else np.nan,
            "n_boot": int(len(bk)),
            "n_counties_total": n_clusters,
            "eff_clusters_cdidii": eff_clusters,
        })
    return pd.DataFrame(rows_out)


# =============================================================
# STEP H (cont.) — Moran's I on tract-level CER
# =============================================================

def morans_i_county_block(tract_ind: pd.DataFrame, panel: pd.DataFrame,
                          mask: pd.Series, n_perm: int, seed: int) -> dict[str, float]:
    """
    County-block "Moran's I" of tract-level CER with a permutation p-value -- a
    DISCLOSURE that justifies the county cluster bootstrap. It is NOT a test on erosion,
    and (see below) NOT fine geographic autocorrelation.

    NOT core_stats.morans_i_block_residuals, and not a candidate for merging with
    it. That one takes a REGRESSION RESIDUAL vector and reports a normal-approximation
    z and p; this one takes an INDICATOR (tract-level CER, a quantity of interest, not
    an error term) and reports a PERMUTATION p from n_perm global shuffles. Different
    input, different null, different p-value machinery. It also stayed in this file
    rather than moving to sq2_core in the 2026-08-02 extraction, because nothing
    outside this module calls it -- see sq2_core's "WHAT DELIBERATELY DOES NOT LIVE
    HERE".

    The pipeline carries no tract geometry, so k-nearest-centroid / queen-contiguity
    weights are impossible (brief §5). The available proxy is a county-block weight:
    w_ij = 1 if tracts i,j share a county (i != j), row-standardised. Under it Moran's I
    reduces to
        I = sum_i z_i * lag_i / sum_i z_i^2 ,  lag_i = (S_county - z_i)/(n_county - 1),
    where z is mean-centred CER and S_county the within-county z-sum (computed without
    materialising the weight matrix).

    WHAT IT ACTUALLY MEASURES (important): this statistic depends on each county only
    through its z-sum and z-sum-of-squares, so it is EXACTLY invariant to permuting tracts
    WITHIN a county (verified numerically) -- it carries no information about within-county
    arrangement. It is therefore a BETWEEN-county heterogeneity / intraclass-style
    dependence measure (how much CER varies across counties; ~27% of CER variance is
    between counties nationally), NOT neighbour-level spatial autocorrelation. The
    permutation p-value uses a GLOBAL shuffle of z, so it tests "no structure at all";
    rejecting it (I=0.21, p=0.001 nationally) means counties differ in CER -- which is
    exactly the dependence the county-clustered bootstrap corrects for.
    """
    sub = panel[mask].copy()
    sub = sub.assign(CER=tract_ind.set_index("geo_key").reindex(sub["fips11_2020"])["CER"].to_numpy())
    sub = sub[np.isfinite(sub["CER"].to_numpy(dtype=float))]
    # Only counties with >= 2 tracts contribute a defined lag.
    sizes = sub.groupby("county_fips")["county_fips"].transform("size")
    sub = sub[sizes >= 2]
    if len(sub) < 3:
        return {"morans_I": float("nan"), "p_perm": float("nan"), "n": len(sub),
                "n_counties": int(sub["county_fips"].nunique())}

    z = sub["CER"].to_numpy(dtype=float)
    z = z - z.mean()
    county = sub["county_fips"].to_numpy()
    denom = float(np.sum(z * z))

    # Vectorised county-block Moran's I. County codes and the per-tract county SIZE are
    # fixed (independent of the values), so they are precomputed once; only the
    # within-county z-sum depends on the (permuted) values, via np.bincount. Identical
    # result to a per-call groupby, but the permutation loop no longer rebuilds a
    # DataFrame + two group-bys on every one of the n_perm iterations.
    codes = pd.factorize(county)[0]
    county_size = np.bincount(codes)[codes].astype(float)          # tracts per county (fixed)

    def morans(zv: np.ndarray) -> float:
        county_zsum = np.bincount(codes, weights=zv)[codes]        # within-county z-sum per tract
        lag = (county_zsum - zv) / (county_size - 1)
        return float(np.sum(zv * lag) / denom) if denom > 0 else float("nan")

    I_obs = morans(z)
    rng = np.random.default_rng(seed)
    perm = np.empty(n_perm)
    for b in range(n_perm):
        perm[b] = morans(rng.permutation(z))
    # Two-sided permutation p-value.
    p = (1 + np.sum(np.abs(perm) >= abs(I_obs))) / (n_perm + 1)
    return {"morans_I": I_obs, "p_perm": float(p), "n": int(len(sub)),
            "n_counties": int(pd.unique(county).size)}


# =============================================================
# STEP I — FL vs AZ (both tests, P6)
# =============================================================

# rollup_cache, average_ranks, mwu_normal_approx, cluster_bootstrap_ci,
# state_county_bootstrap and holm_pvalues moved to sq2_core on 2026-08-02. All six
# were private symbols of this file that 14_casestudies.py and
# 11_SQ3_coastal_inland.py (retired 2026-08-14) aliased to _ind_* names in order to run the same
# comparison machinery on their own panels.


# =============================================================
# STEP I3 — income-group split (low / medium / high, tract-level)
# =============================================================

@functools.lru_cache(maxsize=None)
def _load_tract_income(acs_path: str) -> pd.DataFrame:
    """
    Tract median household income (B19013), cached by path. Keyed on the 11-digit fips11
    (renamed fips11_2020 to join onto the harmonised panel). 06_acs_filters_applied.py
    already drops suppressed (NaN) median_hh_income tracts; the dropna here is defensive.
    """
    df = pd.read_parquet(acs_path, columns=["fips11", "median_hh_income"])
    df["fips11"] = df["fips11"].astype(str).str.zfill(11)
    df = df.dropna(subset=["median_hh_income"])
    return (df.rename(columns={"fips11": "fips11_2020"})
              .drop_duplicates("fips11_2020").reset_index(drop=True))


@functools.lru_cache(maxsize=None)
def _canonical_income_cuts(proc_dir: str) -> "tuple[float, float] | None":
    """
    CANONICAL income-tercile cut points: core_stats.national_income_tercile_cuts()
    — policy-weighted national terciles of baseline-{Y0} tract median household income
    (B19013) over the FULL baseline fiar_tract panel (09_SQ1_national.py). The SINGLE
    cut every analysis script shares: 10_SQ2_threshold (all tercile extensions),
    14_casestudies (INCOME_TERCILES_NATIONAL) and — through the labels/CSV
    this script writes — 12_SQ4_equity Section 1 and 13_figures.

    Until 2026-07-29 the definition lived in 10_SQ2_threshold.py and this function
    imported that ANALYSIS stage by file path to reach it. It now sits in the
    neutral numerical layer, so no analysis stage has to load another to learn
    what "low income" means.

    Returns (lo_cut, hi_cut), or None with a LOUD warning when the fiar_tract baseline
    parquet is absent (09 not run yet) — the caller then falls back to the local
    reference-sample cut, clearly labelled as NON-canonical.
    """
    # PASS-1: CUT_FILE is the primary baseline year's, the primary tree's in a pass.
    fiar_path = _shared_input(proc_dir, CUT_FILE)
    if not os.path.exists(fiar_path):
        print(f"    WARNING: {os.path.basename(fiar_path)} not found (run 09_SQ1_national.py "
              f"first) — falling back to the LOCAL reference-sample income cut. The groups "
              f"then DIVERGE from the canonical national terciles used by 10_SQ2_threshold/"
              f"11_SQ3; re-run this script after 09 for consistent groups.")
        return None
    lo_cut, hi_cut = core_stats.national_income_tercile_cuts(fiar_path)
    return float(lo_cut), float(hi_cut)


def assign_income_groups(panel: pd.DataFrame, income_df: pd.DataFrame,
                         ref_mask: pd.Series,
                         cuts: "tuple[float, float] | None" = None,
                         ) -> tuple[pd.Series, dict[str, Any]]:
    """
    Attach tract median household income to the panel and cut every tract into
    low/medium/high by POLICY-WEIGHTED national terciles of median_hh_income.

    The two cut points are the CANONICAL national cuts passed in *cuts*
    (_canonical_income_cuts: core_stats.national_income_tercile_cuts over the
    full baseline fiar_tract panel — the same dollar bands as every other analysis
    script). Only when *cuts* is None (fiar_tract absent, or synthetic/test use) are
    they computed locally over the reference sample *ref_mask* (the CER/baseline
    sample, weight = baseline in-force policies n_policies_y0) — a clearly-labelled
    NON-canonical fallback. Each indicator later intersects these fixed groups with
    its own sample mask, so "low income" means the same set of tracts for CER, CDI
    and DII. Tracts with no ACS income match are labelled "unknown" and excluded
    from the comparison.

    Returns (group label Series aligned to panel.index, info dict: the two dollar cut
    points + their source, per-group tract counts, and the count of income-unmatched
    analysis tracts).
    """
    inc = (panel[["fips11_2020"]]
           .merge(income_df, on="fips11_2020", how="left")["median_hh_income"].to_numpy())
    w = panel["n_policies_y0"].to_numpy(dtype=float)
    ref = ref_mask.to_numpy()
    if cuts is not None:
        lo_cut, hi_cut = cuts
        cut_source = "canonical national (core_stats.national_income_tercile_cuts)"
    else:
        lo_cut, hi_cut = _weighted_quantiles(inc[ref], w[ref], [1.0 / 3.0, 2.0 / 3.0])
        cut_source = "local reference-sample fallback (NON-canonical)"

    has_inc = np.isfinite(inc)
    group = np.full(len(panel), "unknown", dtype=object)
    group[has_inc & (inc <= lo_cut)]                      = "low"
    group[has_inc & (inc > lo_cut) & (inc <= hi_cut)]     = "medium"
    group[has_inc & (inc > hi_cut)]                       = "high"
    group_s = pd.Series(group, index=panel.index)

    info: dict[str, Any] = {
        "income_cut_low_medium": float(lo_cut),
        "income_cut_medium_high": float(hi_cut),
        "income_cut_source": cut_source,
        "n_unmatched_in_ref": int((ref & ~has_inc).sum()),
        **{f"n_tracts_{g}": int(((group_s == g) & ref_mask).sum()) for g in INCOME_GROUPS},
    }
    print(f"  Income terciles ({cut_source}): "
          f"low <= ${lo_cut:,.0f} < medium <= ${hi_cut:,.0f} < high")
    print(f"    reference tracts per group: " +
          "  ".join(f"{g}={info[f'n_tracts_{g}']:,}" for g in INCOME_GROUPS) +
          f"  (income-unmatched: {info['n_unmatched_in_ref']:,})")
    return group_s, info


def income_group_tests(panel: pd.DataFrame, mask_cer: pd.Series, mask_cdidii: pd.Series,
                       group: pd.Series, info: dict[str, Any],
                       n_boot: int, seed: int) -> pd.DataFrame:
    """
    Compare every indicator across the low/medium/high income groups (Step I3).

    UNIT OF ANALYSIS = COUNTY (mirroring the FL/AZ county-as-unit test, now in
    14_casestudies.py): within each income group, each
    county's ratio-of-sums indicator is one observation, which removes the within-county
    spatial correlation that a tract-as-unit test would ignore. Reported per indicator:
      - one row per group: n_tracts, income band, county_median, county_mean, the group's
        POOLED ratio-of-sums aggregate, and a county-cluster bootstrap 95% CI;
      - one "low_vs_high_MWU" row: Mann-Whitney U on the low vs high county distributions,
        with mwu_p_holm (Holm-corrected across the 6 indicators).
    CER uses the CER sample; CDI/DII/CTU the balanced CDI/DII sample. The income groups
    themselves are fixed (defined once in assign_income_groups); a group's tracts are
    intersected with each indicator's sample mask.

    CAVEAT (as in Step I/I2): counties within a group still share regional exposure, and
    the pooled aggregate is dominated by the largest tracts/counties -- read it beside the
    county median. Income here classifies TRACTS by their median household income, so
    "low-income group" = low-median-income tracts, not individual low-income households.
    """
    rng = np.random.default_rng(seed)
    roll = rollup_cache(panel)   # per (sample, income group) county / national rollups, shared across indicators
    bands = {
        "low":    (float("-inf"), info["income_cut_low_medium"]),
        "medium": (info["income_cut_low_medium"], info["income_cut_medium_high"]),
        "high":   (info["income_cut_medium_high"], float("inf")),
    }
    rows = []
    for name, stag, samp in ([("CER", "cer", mask_cer)] +
                             [(n, "cdidii", mask_cdidii) for n in INDICATORS if n != "CER"]):
        for grp in INCOME_GROUPS:
            gmask = samp & (group == grp)
            by_county = roll(f"{stag}:{grp}", gmask, "county")
            vals = by_county[name].to_numpy(dtype=float)
            vals = vals[np.isfinite(vals)]
            pooled = roll(f"{stag}:nat:{grp}", gmask, "national")
            point = float(pooled[name].iloc[0]) if len(pooled) else float("nan")
            lo, hi = state_county_bootstrap(panel, gmask, name, n_boot, rng)
            rows.append({
                "indicator": name, "group": grp,
                "n_tracts": int(gmask.sum()), "n_counties": int(len(vals)),
                "income_lo": bands[grp][0], "income_hi": bands[grp][1],
                "county_median": float(np.median(vals)) if len(vals) else np.nan,
                "county_mean": float(np.mean(vals)) if len(vals) else np.nan,
                "pooled_aggregate": point, "agg_ci_lo": lo, "agg_ci_hi": hi,
            })
        low_vals = roll(f"{stag}:low", samp & (group == "low"), "county")[name].to_numpy(dtype=float)
        high_vals = roll(f"{stag}:high", samp & (group == "high"), "county")[name].to_numpy(dtype=float)
        u, p = mwu_normal_approx(low_vals, high_vals)
        rows.append({"indicator": name, "group": "low_vs_high_MWU",
                     "n_counties": int(np.isfinite(low_vals).sum() + np.isfinite(high_vals).sum()),
                     "mwu_U": u, "mwu_p": p})
    # Holm step-down across the 6 low-vs-high MWU tests (one per indicator).
    p_holm = holm_pvalues({r["indicator"]: r["mwu_p"]
                            for r in rows if r["group"] == "low_vs_high_MWU"})
    for r in rows:
        if r["group"] == "low_vs_high_MWU":
            r["mwu_p_holm"] = p_holm[r["indicator"]]
    return pd.DataFrame(rows)


# =============================================================
# STEP I3a2 — low-income CDI deep-dive (who is deepening vs thinning?)
# =============================================================
# Zooms into the CDI *within* the low-income tercile (the group under the most
# affordability pressure). Everything is per-tract on the balanced CDI/DII sample,
# intersected with income_group == 'low'. Sign convention is the module standard:
# CDI > 0 = coverage-per-policy THINNED (adverse); CDI < 0 = coverage GREW. FIAR and the
# below-poverty share are loaded from the baseline-year (Y0) FIAR / ACS files and keyed on
# the same 11-digit fips11 the panel harmonises to (as _load_tract_income does).

def _spearman_rho(x: np.ndarray, y: np.ndarray) -> tuple[float, int]:
    """Spearman rank correlation as Pearson-of-average-ranks (reuses average_ranks; no
    scipy). Returns (rho, n) over the pairwise-finite subset; NaN if n < 3 or a side is
    constant."""
    x = np.asarray(x, dtype=float); y = np.asarray(y, dtype=float)
    m = np.isfinite(x) & np.isfinite(y)
    x, y = x[m], y[m]
    n = len(x)
    if n < 3:
        return float("nan"), n
    rx, ry = average_ranks(x), average_ranks(y)
    if np.std(rx) == 0 or np.std(ry) == 0:
        return float("nan"), n
    return float(np.corrcoef(rx, ry)[0, 1]), n


def _load_state_abbr(proc_dir: str) -> dict[str, str]:
    """state_fips (zero-padded 2-digit) -> USPS abbreviation, from the Y0 ACS file."""
    p = _shared_input(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=Y0))
    df = pd.read_parquet(p, columns=["state_fips", "state_abbr"]).dropna().drop_duplicates()
    df["state_fips"] = df["state_fips"].astype(str).str.zfill(2)
    return dict(zip(df["state_fips"], df["state_abbr"]))


def _load_tract_fiar(proc_dir: str) -> pd.DataFrame:
    """Tract FIAR (affordability burden) from the Y0 FIAR file, keyed fips11 -> fips11_2020."""
    p = _shared_input(proc_dir, f"fiar_tract_B19013_{Y0}.parquet")
    df = pd.read_parquet(p, columns=["fips11", "FIAR_median"])
    df["fips11_2020"] = df["fips11"].astype(str).str.zfill(11)
    return df[["fips11_2020", "FIAR_median"]].drop_duplicates("fips11_2020")


def _load_tract_poverty(proc_dir: str) -> pd.DataFrame:
    """Tract below-poverty SHARE (below_poverty / poverty_total) from the Y0 ACS file."""
    p = _shared_input(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=Y0))
    df = pd.read_parquet(p, columns=["fips11", "below_poverty", "poverty_total"])
    df["fips11_2020"] = df["fips11"].astype(str).str.zfill(11)
    denom = df["poverty_total"].where(df["poverty_total"] > 0)
    df["poverty_share"] = df["below_poverty"] / denom
    return df[["fips11_2020", "poverty_share"]].drop_duplicates("fips11_2020")


def low_income_cdi_focus(panel: pd.DataFrame, mask_cdidii: pd.Series,
                         income_groups: pd.Series, proc_dir: str,
                         panel_bldg: pd.DataFrame | None = None,
                         panel_cont: pd.DataFrame | None = None,
                         top_n: int = 10,
                         fiar_df: pd.DataFrame | None = None,
                         pov_df: pd.DataFrame | None = None,
                         ) -> dict[str, pd.DataFrame] | None:
    """
    Step 8.2 deep-dive on the CDI inside the LOW-income tercile. Per-tract on the balanced
    CDI/DII sample intersected with income_group == 'low'. Prints (and RETURNS, for the CSV
    writer): the count/share of low-income tracts whose coverage GREW (CDI < 0); the states,
    then the tracts, with the most-negative (fastest-growing) CDI; the cross-tract CDI
    distribution; and Spearman correlations of tract CDI with FIAR and the below-poverty
    share. Returns None if the low-income CDI/DII sample is empty.

    When the building-only and contents-only panels are supplied (panel_bldg / panel_cont,
    the same scope-split panels Step 6 builds), it also runs Step 6's building-vs-contents
    CDI split RESTRICTED to the low-income tercile: the pooled building-only and contents-
    only CDI, plus a plain 3x3 cross-tab counting how many low-income tracts saw building
    vs contents coverage-per-policy GROW / stay FLAT / THIN (with row & column margins) --
    a neutral joint distribution, no direction assumed.

    The returned dict has up to four frames -> CSVs in _write_outputs:
      "states"    full per-state pooled CDI ranking (all states, not just the printed top_n)
      "tracts"    every low-income tract's CDI + P_y0 + FIAR + poverty (not just top_n)
      "summary"   one row: the growth/thinning tally, distribution stats, both rhos, and the
                  building-vs-contents pooled CDI + the 3x3 grew/flat/thinned counts
      "bldg_cont" every low-income tract's building-only vs contents-only CDI (present only
                  when panel_bldg / panel_cont are supplied)
    """
    low_mask = mask_cdidii & (income_groups == "low")
    t = tract_level_indicators(panel, low_mask)[["geo_key", "CDI", "P_y0"]].copy()
    t = t[np.isfinite(t["CDI"].to_numpy(dtype=float))]
    n = len(t)
    if n == 0:
        print("    (no low-income tracts in the CDI/DII sample -- nothing to report)")
        return None
    abbr = _load_state_abbr(proc_dir)

    # 1) how many low-income tracts have GROWING coverage (negative CDI)?
    cdi = t["CDI"].to_numpy(dtype=float)
    grew = int((cdi < -EROSION_EPS).sum())
    flat = int((np.abs(cdi) <= EROSION_EPS).sum())
    thin = n - grew - flat
    print(f"    low-income tracts on the CDI/DII sample: {n:,}")
    print(f"      coverage GREW    (CDI < 0)   : {grew:>6,}  ({grew / n:5.1%})")
    print(f"      ~no change       (|CDI|<=eps): {flat:>6,}  ({flat / n:5.1%})")
    print(f"      coverage THINNED (CDI > 0)   : {thin:>6,}  ({thin / n:5.1%})")

    # 2) states with the most-negative CDI (pooled ratio-of-sums per state)
    st = rollup_geo(panel, low_mask, "state")[["geo_key", "CDI", "P_y0", "n_tracts"]].copy()
    st = st[np.isfinite(st["CDI"].to_numpy(dtype=float))].rename(columns={"geo_key": "state_fips"})
    st["state"] = st["state_fips"].map(abbr).fillna(st["state_fips"])
    st = st.sort_values("CDI").reset_index(drop=True)
    states_out = st[["state", "state_fips", "CDI", "P_y0", "n_tracts"]]
    print(f"\n    states with the most-NEGATIVE (fastest coverage GROWTH) low-income CDI, pooled:")
    # P_y0 is rounded to whole policies FOR DISPLAY ONLY (the CSV keeps full precision); the
    # raw value is fractional because 2010->2020 crosswalk harmonisation splits a tract's
    # policies across target tracts by area/population weight.
    _print_df(_round_p_y0(states_out.head(top_n)), ["state", "CDI", "P_y0", "n_tracts"])
    print("      (P_y0 = baseline in-force policies, rounded to whole policies for display)")

    # 3) tracts with the most-negative CDI (attach state, FIAR, poverty). Tiny tracts swing
    #    hardest, so P_y0 (baseline policy count) is shown beside every extreme.
    # C20: on the unit panel the caller hands in the unit FIAR and poverty.
    fiar = _load_tract_fiar(proc_dir) if fiar_df is None else fiar_df
    pov = _load_tract_poverty(proc_dir) if pov_df is None else pov_df
    tt = (t.rename(columns={"geo_key": "fips11_2020"})
            .merge(fiar, on="fips11_2020", how="left")
            .merge(pov, on="fips11_2020", how="left"))
    tt["state"] = tt["fips11_2020"].str[:2].map(abbr).fillna(tt["fips11_2020"].str[:2])
    tt = tt.sort_values("CDI").reset_index(drop=True)
    tracts_out = tt[["fips11_2020", "state", "CDI", "P_y0", "FIAR_median", "poverty_share"]]
    print(f"\n    tracts with the most-NEGATIVE low-income CDI (smallest tracts move most -> see P_y0):")
    _print_df(_round_p_y0(tracts_out.head(top_n)),
              ["fips11_2020", "state", "CDI", "P_y0", "FIAR_median", "poverty_share"])
    print("      (P_y0 = baseline in-force policies, rounded to whole policies for display)")

    # 4) distribution of the CDI changes across low-income tracts
    qs = np.percentile(cdi, [10, 25, 50, 75, 90])
    print(f"\n    low-income CDI distribution (per tract, + = thinned / - = grew):")
    print(f"      mean={cdi.mean():+.4f}  sd={cdi.std(ddof=1):.4f}   "
          f"P10={qs[0]:+.4f}  P25={qs[1]:+.4f}  median={qs[2]:+.4f}  P75={qs[3]:+.4f}  P90={qs[4]:+.4f}")
    print(f"      min={cdi.min():+.4f}  max={cdi.max():+.4f}")

    # 5) rank correlations with FIAR (affordability burden) and below-poverty share
    rho_f, n_f = _spearman_rho(tt["CDI"].to_numpy(dtype=float), tt["FIAR_median"].to_numpy(dtype=float))
    rho_p, n_p = _spearman_rho(tt["CDI"].to_numpy(dtype=float), tt["poverty_share"].to_numpy(dtype=float))
    print(f"\n    rank correlations (Spearman, per low-income tract; + = more burden goes with more THINNING):")
    print(f"      CDI vs FIAR_median    rho = {rho_f:+.3f}  (n={n_f:,})")
    print(f"      CDI vs poverty share  rho = {rho_p:+.3f}  (n={n_p:,})")

    # 6) building-only vs contents-only coverage change INSIDE the low-income tercile
    #    (Step 6, adapted). Two neutral, direction-agnostic pieces:
    #      - the pooled (policy-weighted) CDI on each scope, exactly as Step 6 reports it
    #        nationally, here restricted to the low-income group;
    #      - a plain 3x3 cross-tab: for how many low-income tracts did building vs contents
    #        coverage-per-policy GROW / stay FLAT / THIN, with row & column margins.
    #    Sign convention as everywhere: CDI < 0 = grew;  |CDI| <= eps = flat;  CDI > 0 = thinned.
    _DIRS = ["grew", "flat", "thinned"]
    def _dir3(a: np.ndarray) -> np.ndarray:
        return np.where(a < -EROSION_EPS, "grew", np.where(a > EROSION_EPS, "thinned", "flat"))
    bldg_cont_out = pd.DataFrame(columns=["fips11_2020", "P_y0", "CDI_building", "CDI_contents"])
    bc_stats: dict[str, Any] = {
        "bc_n_tracts": 0,
        "bc_cdi_building_pooled": float("nan"), "bc_cdi_contents_pooled": float("nan"),
        **{f"bc_bldg_{d}": 0 for d in _DIRS},
        **{f"bc_cont_{d}": 0 for d in _DIRS},
        **{f"bc_bldg_{b}_cont_{c}": 0 for b in _DIRS for c in _DIRS},
    }
    if panel_bldg is not None and panel_cont is not None:
        # low-income tract set (by 2020 fips), then that group's CDI/DII sample on each scope.
        # n_policies is identical across scopes, so these masks pick the same tracts as the
        # total-coverage low_mask -- we simply re-read building-only vs contents-only coverage.
        low_fips = set(panel.loc[low_mask, "fips11_2020"])
        mb = sample_mask(panel_bldg, PANEL_CDIDII, MIN_POLICIES) & panel_bldg["fips11_2020"].isin(low_fips)
        mc = sample_mask(panel_cont, PANEL_CDIDII, MIN_POLICIES) & panel_cont["fips11_2020"].isin(low_fips)
        agg_b = float(rollup_geo(panel_bldg, mb, "national")["CDI"].iloc[0]) if mb.any() else float("nan")
        agg_c = float(rollup_geo(panel_cont, mc, "national")["CDI"].iloc[0]) if mc.any() else float("nan")
        # per-tract building-only and contents-only CDI, merged so each tract carries both
        tb = (tract_level_indicators(panel_bldg, mb)[["geo_key", "CDI", "P_y0"]]
              .rename(columns={"CDI": "CDI_building"}))
        tc = (tract_level_indicators(panel_cont, mc)[["geo_key", "CDI"]]
              .rename(columns={"CDI": "CDI_contents"}))
        bc = tb.merge(tc, on="geo_key", how="inner")
        cb = bc["CDI_building"].to_numpy(dtype=float)
        cc = bc["CDI_contents"].to_numpy(dtype=float)
        keep = np.isfinite(cb) & np.isfinite(cc)
        bc = bc[keep].rename(columns={"geo_key": "fips11_2020"}).reset_index(drop=True)
        cb, cc = cb[keep], cc[keep]
        nbc = len(bc)
        bldg_cont_out = bc[["fips11_2020", "P_y0", "CDI_building", "CDI_contents"]]
        print(f"\n    building-only vs contents-only coverage change, low-income tracts (Step 6, adapted):")
        print(f"      pooled CDI on BUILDING only = {agg_b:>+9.4f}   (contents excluded)")
        print(f"      pooled CDI on CONTENTS only = {agg_c:>+9.4f}   (building excluded)")
        print(f"      sign: CDI < 0 = coverage per policy GREW;  CDI > 0 = THINNED")
        if nbc:
            bdir, cdir = _dir3(cb), _dir3(cc)
            cell = {(b, c): int(((bdir == b) & (cdir == c)).sum()) for b in _DIRS for c in _DIRS}
            bmarg = {b: int((bdir == b).sum()) for b in _DIRS}
            cmarg = {c: int((cdir == c).sum()) for c in _DIRS}
            # 3x3 count table: building on rows, contents on columns, with margins
            w = 11
            print(f"\n      how many of the {nbc:,} low-income tracts grew / stayed flat / thinned:")
            print(f"        {'':<20}" + "contents ->")
            print(f"        {'building v':<20}" + "".join(f"{c:>{w}}" for c in _DIRS) + f"{'row tot':>{w}}")
            for b in _DIRS:
                cells = "".join(f"{cell[(b, c)]:>{w},}" for c in _DIRS)
                print(f"        {b:<20}" + cells + f"{bmarg[b]:>{w},}")
            print(f"        {'col tot':<20}" + "".join(f"{cmarg[c]:>{w},}" for c in _DIRS) + f"{nbc:>{w},}")
            bc_stats.update({
                "bc_n_tracts": nbc, "bc_cdi_building_pooled": agg_b, "bc_cdi_contents_pooled": agg_c,
                **{f"bc_bldg_{b}": bmarg[b] for b in _DIRS},
                **{f"bc_cont_{c}": cmarg[c] for c in _DIRS},
                **{f"bc_bldg_{b}_cont_{c}": cell[(b, c)] for b in _DIRS for c in _DIRS},
            })
        else:
            print("      (no low-income tract has a finite building AND contents CDI -- cross-tab skipped)")

    summary_out = pd.DataFrame([{
        "n_tracts": n, "n_grew": grew, "share_grew": grew / n,
        "n_flat": flat, "share_flat": flat / n,
        "n_thinned": thin, "share_thinned": thin / n,
        "cdi_mean": float(cdi.mean()), "cdi_sd": float(cdi.std(ddof=1)),
        "cdi_p10": float(qs[0]), "cdi_p25": float(qs[1]), "cdi_median": float(qs[2]),
        "cdi_p75": float(qs[3]), "cdi_p90": float(qs[4]),
        "cdi_min": float(cdi.min()), "cdi_max": float(cdi.max()),
        "spearman_cdi_fiar": rho_f, "n_cdi_fiar": n_f,
        "spearman_cdi_poverty": rho_p, "n_cdi_poverty": n_p,
        **bc_stats,
    }])
    return {"states": states_out, "tracts": tracts_out, "summary": summary_out,
            "bldg_cont": bldg_cont_out}


# =============================================================
# STEP I3b — absolute income-group LEVELS (raw magnitudes, both years)
# =============================================================
# Companion to income_group_tests (Step I3), which reports the relative-change
# INDICATORS. Here we report the raw LEVELS behind them: for each income tercile,
# how many policies, the CUMULATED (summed, group-wide) coverage and deductible
# dollars, and the contents take-up share in each year -- plus the absolute Y0->Y1
# change. Answers "what does each tercile actually hold in total, and by how much did
# it move?", which the ratio indicators (a normalised percentage) deliberately hide.
#
# Each entry: (key, printed title, numerator sum-column, denominator sum-column,
# format kind). The four dollar metrics are CUMULATED GROUP TOTALS (denominator None ->
# a plain sum over the group, NOT a per-policy mean); the count and share are as before:
#   n_policies      pure count of in-force policies (no denominator)
#   total_coverage  SUM(cov_sum)    total insured $ in the group (building+contents = P3)
#   building_ded    SUM(ded_b_sum)  total building-deductible $   (non-null building codes)
#   contents_ded    SUM(ded_c_sum)  total contents-deductible $   (contents holders only)
#   combined_ded    SUM(ded_k_sum)  total deductible $ = building + contents where held
#   share_contents  n_contents / n_policies   contents take-up share (still a ratio)
INCOME_LEVEL_METRICS: list[tuple[str, str, str, str | None, str]] = [
    ("n_policies",     "policies (count)",              "n_policies", None,         "count"),
    ("total_coverage", "total coverage ($, cumulated)", "cov_sum",    None,         "dollar"),
    ("building_ded",   "building deductible ($, cum.)", "ded_b_sum",  None,         "dollar"),
    ("contents_ded",   "contents deductible ($, cum.)", "ded_c_sum",  None,         "dollar"),
    ("combined_ded",   "combined deductible ($, cum.)", "ded_k_sum",  None,         "dollar"),
    ("share_contents", "contents take-up (share)",      "n_contents", "n_policies", "share"),
]


def income_group_levels(panel: pd.DataFrame, group: pd.Series, mask: pd.Series,
                        groups: list[str] = INCOME_GROUPS) -> pd.DataFrame:
    """
    Absolute LEVELS per income tercile in both years (companion to income_group_tests,
    which reports the relative-change indicators). For each group in *groups* -- and an
    "ALL" row pooling them -- sum the panel components over the masked tracts in that
    group and read off the magnitudes in INCOME_LEVEL_METRICS per year (Y0, Y1), plus the
    absolute change (Y1 - Y0). The dollar metrics are CUMULATED group totals (denominator
    None -> a plain sum); the contents-share metric divides (n_contents / n_policies).

    One sample (*mask*) feeds every metric, so the two years are computed over the same
    tract universe. main() passes the CER/baseline sample -- the broadest universe, which
    RETAINS exit tracts -- so the year-over-year totals reflect true erosion. Exit tracts
    have n_policies_y1 == 0 and contribute 0 to every Y1 sum, so they simply leave the Y1
    total rather than distorting it.

    Returns a tidy frame: one row per group (plus "ALL") with n_tracts and, for each
    metric, {metric}_y0, {metric}_y1, {metric}_change columns.
    """
    sub = panel[mask]
    grp_of = group[mask]
    rows = []
    for grp in list(groups) + ["ALL"]:
        gsub = sub if grp == "ALL" else sub[grp_of == grp]
        row: dict[str, Any] = {"group": grp, "n_tracts": int(len(gsub))}
        for key, _title, num, den, _kind in INCOME_LEVEL_METRICS:
            for y in ("y0", "y1"):
                num_sum = float(gsub[f"{num}_{y}"].sum())
                row[f"{key}_{y}"] = (num_sum if den is None
                                     else float(safe_ratio(num_sum, gsub[f"{den}_{y}"].sum())))
            row[f"{key}_change"] = row[f"{key}_y1"] - row[f"{key}_y0"]
        rows.append(row)
    return pd.DataFrame(rows)


def _fmt_level(v: float, kind: str, signed: bool = False) -> str:
    """Format one income-level cell by metric kind; *signed* prefixes +/- (for changes)."""
    if not np.isfinite(v):
        return "--"
    sign = ("+" if v >= 0 else "-") if signed else ""
    a = abs(v) if signed else v
    if kind == "count":
        return f"{sign}{a:,.0f}"
    if kind == "dollar":
        return f"{sign}${a:,.0f}"
    if kind == "share":
        return f"{sign}{a:.2%}"
    return f"{sign}{a:.4f}"


def _print_income_levels(levels: pd.DataFrame, indent: str = "    ") -> None:
    """
    Print the absolute income-group levels as one small table per metric: a row per
    group (low/medium/high + ALL) with the Y0 level, the Y1 level and the Y0->Y1 change.
    """
    gw = 16
    for key, title, _num, _den, kind in INCOME_LEVEL_METRICS:
        head = f"{'group':<10}{str(Y0):>{gw}}{str(Y1):>{gw}}{'change':>{gw}}"
        print(indent + title)
        print(indent + "  " + head)
        print(indent + "  " + "-" * len(head))
        for _, r in levels.iterrows():
            cells = (f"{_fmt_level(r[f'{key}_y0'], kind):>{gw}}"
                     f"{_fmt_level(r[f'{key}_y1'], kind):>{gw}}"
                     f"{_fmt_level(r[f'{key}_change'], kind, signed=True):>{gw}}")
            print(indent + "  " + f"{r['group']:<10}" + cells)
        print()


# =============================================================
# STEP G — robustness grid
# =============================================================

def _dii_contents_stable_subset(panel: pd.DataFrame, mask: pd.Series) -> float:
    """
    DII_contents restricted to the contents-holder-STABLE subset: units with
    contents coverage present in BOTH years (n_contents_y0 > 0 AND n_contents_y1 > 0),
    ratio-of-sums. Isolates the take-up composition effect on the conditional
    contents deductible (brief §4, last robustness axis). No stable policy ID exists,
    so "stable contents holder" is defined at the unit level, not the policy level.
    """
    m = mask & (panel["n_contents_y0"] > 0) & (panel["n_contents_y1"] > 0)
    g = rollup_geo(panel, m, "national")
    return float(g["DII_contents"].iloc[0]) if len(g) else float("nan")


def robustness_grid(panel_by_scope: dict[tuple[str, str], pd.DataFrame],
                    seed: int) -> pd.DataFrame:
    """
    Step G: explicit parameter grid -> one tidy CSV. GEO_LEVEL is held at its
    headline value (national scope); every other axis from brief §4 is varied.

    Two row families keep the estimands honest rather than duplicating them:
      * weighting="policy" -> the ratio-of-sums aggregate (a single sum-based number;
        central_stat is "ratio_of_sums", reported at geo_level="national" with the
        county-cluster bootstrap CI). This is the P4 primary.
      * weighting="equal"  -> the DISTRIBUTIONAL reading: summarise the unit-level
        indicator distribution with central_stat in {mean, median, trim10} (P5) at
        each geo_level in {tract, county, state} — the cross-level axis, whose
        tract<->county divergence doubles as a vintage check.

    Axes covered: MIN_POLICIES x PANEL (sample), central tendency, vintage
    (crosswalk/stable/all via panel_by_scope keys), cross-level, weighting, coverage
    scope, plus a DII_contents contents-holder-stability column. crosswalk_weight is
    "area" throughout (NHGIS "hu" not wired — V6). Each ratio-of-sums row carries a
    (cheaper) county-bootstrap CI; distributional rows do not (the bootstrap targets
    the aggregate).
    """
    # COST: one county bootstrap (N_BOOT_GRID replicates) runs per
    # (vintage/scope x min_policies x panel_rule) cell -- the dominant runtime of this
    # step. Shrink these axes or N_BOOT_GRID to trade spec coverage / CI precision for
    # speed; the per-cell index build is already O(n log n) via rows_by_group.
    rows = []
    grid_min    = [0, 5, 10, 20]
    grid_panel  = ["baseline", "both", "union"]
    grid_stat   = ["mean", "median", "trim10"]
    grid_level  = ["tract", "county", "state"]

    for (vintage, scope), panel in panel_by_scope.items():
        for min_p in grid_min:
            m_cer = sample_mask(panel, "baseline", min_p)
            for panel_rule in grid_panel:
                m_cdi = sample_mask(panel, panel_rule, min_p)
                base = {
                    "vintage": vintage, "coverage_scope": scope, "crosswalk_weight": XWALK_WEIGHT,
                    "min_policies": min_p, "panel_rule": panel_rule,
                    "dii_contents_stable_subset": _dii_contents_stable_subset(panel, m_cdi),
                }

                # --- ratio-of-sums (policy-weighted) aggregate + bootstrap CI ---
                agg  = aggregate_indicators(panel, m_cer, m_cdi)
                boot = county_bootstrap(panel, m_cer, m_cdi, N_BOOT_GRID, seed).set_index("indicator")
                row = {**base, "weighting": "policy", "central_stat": "ratio_of_sums",
                       "geo_level": "national"}
                for name in INDICATORS:
                    row[name] = agg[name]
                    row[f"{name}_ci_lo"] = float(cast(float, boot.loc[name, "ci_lo"]))
                    row[f"{name}_ci_hi"] = float(cast(float, boot.loc[name, "ci_hi"]))
                rows.append(row)

                # --- equal-weighted distributional summaries across geo levels ---
                for level in grid_level:
                    u_cer = rollup_geo(panel, m_cer, level)
                    u_cdi = rollup_geo(panel, m_cdi, level)
                    for stat in grid_stat:
                        row = {**base, "weighting": "equal", "central_stat": stat,
                               "geo_level": level}
                        for name in INDICATORS:
                            src = u_cer if name == "CER" else u_cdi
                            row[name] = _summ_stat(src[name].to_numpy(dtype=float), stat)
                        rows.append(row)
    return pd.DataFrame(rows)


# =============================================================
# MAIN
# =============================================================

def _validate_config() -> None:
    """
    Fail fast on an invalid configuration BEFORE any expensive work (brief §2): every
    knob is checked here so a typo surfaces immediately, not minutes into a run.
    """
    for name, value, allowed in [
        ("GEO_LEVEL",      GEO_LEVEL,      {"tract", "county", "state", "national"}),
        ("WEIGHTING",      WEIGHTING,      {"policy", "equal"}),
        ("ROBUST_STAT",    ROBUST_STAT,    {"mean", "median", "trim10"}),
        ("COVERAGE_SCOPE", COVERAGE_SCOPE, {"total", "building"}),
        ("VINTAGE_MODE",   VINTAGE_MODE,   {"crosswalk", "stable", "all"}),
        ("XWALK_WEIGHT",   XWALK_WEIGHT,   {"area", "hu"}),
        ("PANEL_CER",      PANEL_CER,      {"baseline", "both", "union"}),
        ("PANEL_CDIDII",   PANEL_CDIDII,   {"baseline", "both", "union"}),
    ]:
        if value not in allowed:
            raise ValueError(f"{name}={value!r} is invalid; must be one of {sorted(allowed)}.")
    if DII_SIGN not in (+1, -1):
        raise ValueError(f"DII_SIGN must be +1 or -1, got {DII_SIGN!r}.")
    if MIN_POLICIES < 1:
        raise ValueError(f"MIN_POLICIES must be >= 1, got {MIN_POLICIES!r}.")


def _run_header() -> None:
    _banner("10_SQ2_INDICATORS  -  Dynamic coverage-erosion indicators",
            f"Y0={Y0} (baseline)  ->  Y1={Y1} (comparison)   |   "
            f"scope=national   geo={GEO_LEVEL}")
    print("  Run configuration")
    print(f"    weighting      : {WEIGHTING} (primary; equal also reported)")
    print(f"    robust stat    : {ROBUST_STAT} (primary; median/trim10 reported)")
    print(f"    coverage scope : {COVERAGE_SCOPE} (P3)      contents cap : {CONTENTS_CAP} (V5)")
    print(f"    DII sign       : {DII_SIGN:+d} (LOCKED: positive = deductible increase)")
    print(f"    min policies   : {MIN_POLICIES}   panel_cer : {PANEL_CER}   panel_cdidii : {PANEL_CDIDII}")
    print(f"    vintage mode   : {VINTAGE_MODE}   crosswalk weight : {XWALK_WEIGHT} (V6)")
    print(f"    inference      : n_boot={N_BOOT}   n_perm={N_PERM}   seed={RANDOM_SEED}")
    print()
    print("  Indicator key  (all six: POSITIVE = adverse / coverage erosion)")
    for code in INDICATORS:
        name, meaning = INDICATOR_META[code]
        print(f"    {code:<14} {name:<32} {meaning}")
    print("=" * CONSOLE_W)


def _harmonized_year(con: duckdb.DuckDBPyConnection, nfip_path: str, year: int,
                     cov_scope: str, xwalk_path: str, vintage_mode: str,
                     attrition_log: AttritionLog) -> pd.DataFrame:
    """Step A + territory drop + Step B crosswalk + collapse to one row per 2020 tract
    (national: all 50 states + DC, territories excluded)."""
    df = aggregate_year(con, nfip_path, year, cov_scope, CONTENTS_CAP)
    # Territory drop (no analysis geography) — mirrors 07_acs_nfip_match.py.
    df = apply_filter(df, ~df["state_fips"].isin(TERRITORY_STATE_FIPS),
                      f"terr-{year}", "US territory tracts", attrition_log)
    harm, _ = crosswalk_harmonize(df, xwalk_path, XWALK_WEIGHT, vintage_mode)
    return _collapse_to_2020_key(harm)


def _build_panel_for(con: duckdb.DuckDBPyConnection, nfip_path: str, cov_scope: str,
                     xwalk_path: str, vintage_mode: str,
                     attrition_log: AttritionLog | None = None) -> pd.DataFrame:
    log: AttritionLog = attrition_log if attrition_log is not None else []
    y0 = _harmonized_year(con, nfip_path, Y0, cov_scope, xwalk_path, vintage_mode, log)
    y1 = _harmonized_year(con, nfip_path, Y1, cov_scope, xwalk_path, vintage_mode, log)
    return build_panel(y0, y1)


def _build_headline_panel(con: duckdb.DuckDBPyConnection, nfip_path: str, cov_scope: str,
                          xwalk_path: str, vintage_mode: str,
                          ) -> tuple[pd.DataFrame, list[dict[str, int]]]:
    """
    Same Step A-C build as _build_panel_for, but it CAPTURES the per-year numbers and
    returns them instead of printing the raw internal log — so Step A-C can render one
    clean aligned table (via _print_build_summary) rather than the jumble of
    Year.../Filter.../Crosswalk... lines. Only used for the headline panel; the repeat
    builds (E2/G) still use the quiet _build_panel_for.
    """
    harmonized, summary = [], []
    for year in (Y0, Y1):
        with _quiet():
            df = aggregate_year(con, nfip_path, year, cov_scope, CONTENTS_CAP)
        raw_tracts = len(df)
        keep = ~df["state_fips"].isin(TERRITORY_STATE_FIPS)
        terr_removed = int((~keep).sum())
        df = df[keep]
        with _quiet():
            harm, counts = crosswalk_harmonize(df, xwalk_path, XWALK_WEIGHT, vintage_mode)
        harmonized.append(_collapse_to_2020_key(harm))
        summary.append({
            "year": year, "raw_tracts": raw_tracts, "terr_removed": terr_removed,
            "tracts": len(df), "policies": int(df["n_policies"].sum()),
            "contents": int(df["n_contents"].sum()),
            "direct": counts.get("direct", 0), "split": counts.get("split", 0),
            "merge": counts.get("merge", 0),
        })
    with _quiet():
        panel = build_panel(harmonized[0], harmonized[1])
    return panel, summary


def _print_build_summary(summary: list[dict[str, int]], indent: str = "    ") -> None:
    """Render the two-year build as an aligned label : Y0 : Y1 table."""
    s0, s1 = summary
    lw = 32
    def row(label: str, key: str) -> None:
        print(f"{indent}{label:<{lw}}{s0[key]:>13,}{s1[key]:>13,}")
    print(f"{indent}{'per-year build':<{lw}}{s0['year']:>13}{s1['year']:>13}")
    print(f"{indent}{'-' * (lw + 26)}")
    row("raw tracts",                    "raw_tracts")
    row("territory tracts dropped",      "terr_removed")
    row("analysis tracts",              "tracts")
    row("in-force policies",            "policies")
    row("policies w/ contents",         "contents")
    row("crosswalk: direct 2020 tract", "direct")
    row("crosswalk: split (2010-only)", "split")
    row("crosswalk: -> merged keys",    "merge")


def _resolve_paths() -> dict[str, str]:
    """
    Resolve input/output directories and validate the required inputs BEFORE any
    expensive work: a missing analysis parquet or (for the crosswalk headline) a
    missing relationship file fails here with an actionable message.
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)
    raw_dir  = os.path.join(base_dir, RAW_DATA_DIR)
    os.makedirs(proc_dir, exist_ok=True)
    nfip_path = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME)
    xwalk_path = os.path.join(raw_dir, CROSSWALK_FILENAME)
    if not os.path.exists(nfip_path):
        raise FileNotFoundError(f"{nfip_path} not found — run 03_nfip_filters_applied.py first.")
    if VINTAGE_MODE == "crosswalk" and not os.path.exists(xwalk_path):
        raise FileNotFoundError(
            f"{xwalk_path} not found — required for VINTAGE_MODE='crosswalk'. Download "
            f"tab20_tract20_tract10_natl.txt (Census 2020<->2010 relationship file) or "
            f"set VINTAGE_MODE='stable'.")
    return {"proc_dir": proc_dir, "raw_dir": raw_dir,
            "nfip_path": nfip_path, "xwalk_path": xwalk_path}


def _run_pipeline(con: duckdb.DuckDBPyConnection, paths: dict[str, str]) -> dict[str, Any]:
    """
    Run Steps 1–11 and return every frame/value the output writer needs. Order (brief
    letters in parentheses): 1 build (A-C) -> 2 samples (D) -> 3 assign income terciles
    (I3) -> 4 absolute income levels (I3b) -> 5 headline indicators + margin decomp (E)
    -> 6 building-vs-contents CDI (E2) -> 7 cross-tract distributions (F) -> 8 income
    split (I3) -> 9 county-cluster bootstrap + spatial (H) -> 10 robustness grid (G)
    -> 11 MIN_POLICIES sensitivity (G2). Console reporting stays inline beside each step;
    file I/O is deferred to _write_outputs, so this is the computational core (redirect
    stdout to run it quietly).
    """
    nfip_path  = paths["nfip_path"]
    xwalk_path = paths["xwalk_path"]
    proc_dir   = paths["proc_dir"]
    geo, scope = GEO_LEVEL, "national"   # national-only

    # ---- Step 1: build the two-year tract panel (brief A-C; COVERAGE_SCOPE, VINTAGE_MODE) ----
    _step("1", "Build the two-year tract panel",
          f"aggregate policies to tracts each year -> crosswalk to 2020 geography -> outer-join the years",
          f"scope='{scope}', vintage='{VINTAGE_MODE}', coverage='{COVERAGE_SCOPE}'")
    # The TRACT panel (area allocation) is kept for the LEVEL outputs only:
    # dyn_panel_tract.parquet and dyn_income_levels (Step 4). See STEP B'.
    panel_tract, build_summary = _build_headline_panel(con, nfip_path, COVERAGE_SCOPE,
                                                       xwalk_path, VINTAGE_MODE)
    print()
    _print_build_summary(build_summary)
    # C20 treatment A: every CHANGE output below runs on 07b's units.
    tu, up = _UNITS.read_unit_files(proc_dir, (Y0, Y1))
    panel = _unit_panel_for(con, nfip_path, COVERAGE_SCOPE, tu, VINTAGE_MODE)
    unit_cov = _unit_covariates(up)
    n_merged = int(panel["fips11_2020"].map(
        tu.drop_duplicates("unit_id").set_index("unit_id")["is_merged"]).fillna(False).sum())
    print(f"    C20 unit panel: {len(panel):,} units ({n_merged:,} merged tract units) "
          f"from {len(panel_tract):,} area-allocated tracts; the change outputs use the units.")
    print()
    print(f"    Outer panel: {len(panel):,} tracts   "
          f"stable={int((panel['margin'] == 'stable').sum()):,}   "
          f"exit={int((panel['margin'] == 'exit').sum()):,}   "
          f"entry={int((panel['margin'] == 'entry').sum()):,}   "
          f"(exit = lost all policies by {Y1}, entry = new in {Y1})")

    # ---- Step 2: split-sample masks (brief D, P2) ----
    _step("2", "Define the two analysis samples (which tracts count)")
    mask_cer    = sample_mask(panel, PANEL_CER,    MIN_POLICIES)
    mask_cdidii = sample_mask(panel, PANEL_CDIDII, MIN_POLICIES)
    mask_cer_t    = sample_mask(panel_tract, PANEL_CER,    MIN_POLICIES)   # level path
    mask_cdidii_t = sample_mask(panel_tract, PANEL_CDIDII, MIN_POLICIES)   # level path
    n_panel   = len(panel)
    n_cer     = int(mask_cer.sum())
    n_cdidii  = int(mask_cdidii.sum())
    cer_desc  = f">= {MIN_POLICIES} policies in {Y0} (exits kept)"
    cdi_desc  = f">= {MIN_POLICIES} policies in BOTH {Y0} & {Y1}"
    print(f"    from {n_panel:,} units, keep:")
    print(f"      {'CER sample':<16}{cer_desc:<42}{n_cer:>8,} tracts  ({n_cer / n_panel:5.1%})")
    print(f"      {'CDI/DII sample':<16}{cdi_desc:<42}{n_cdidii:>8,} tracts  ({n_cdidii / n_panel:5.1%})")
    print( "    why two: CER measures extensive erosion (exits retained); "
           "CDI/DII need stable both-year means.")

    # ---- Step 3: assign income terciles (feeds Steps 4 & 8; needs the ACS file) (brief I3) ----
    acs_path = _shared_input(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=Y0))
    income_groups = income_info = income_df = income_groups_t = None
    if not os.path.exists(acs_path):
        _skip("3", "assign income terciles", f"ACS analysis file not found: {acs_path}")
    else:
        _step("3", "Assign income terciles (policy-weighted national low / medium / high)",
              "tracts cut by the CANONICAL national terciles of tract median household income "
              "(core_stats.national_income_tercile_cuts — same cut as SQ2/SQ3)")
        income_df = _load_tract_income(acs_path)
        # Level path (Step 4, dyn_panel_tract): the tract incomes on the tract panel.
        income_groups_t, _info_t = assign_income_groups(
            panel_tract, income_df, mask_cer_t, cuts=_canonical_income_cuts(proc_dir))
        # Change path: the unit incomes (07b) on the unit panel, same canonical cuts.
        income_groups, income_info = assign_income_groups(
            panel, unit_cov["income"], mask_cer, cuts=_canonical_income_cuts(proc_dir))

    # ---- Step 4: absolute LEVELS per income tercile (raw magnitudes) (brief I3b) ----
    income_levels = None
    if income_groups is not None:
        _step("4", f"Absolute levels per income tercile, {Y0} & {Y1}  (CER/baseline sample)",
              "raw magnitudes + Y0->Y1 change (the normalised income-split indicators are Step 8)")
        income_levels = income_group_levels(panel_tract, income_groups_t, mask_cer_t)
        print()
        _print_income_levels(income_levels)
    else:
        _skip("4", "absolute income levels", "no income terciles (ACS file absent)")

    # ---- Step 5: roll-up + headline indicators + margin decomposition (brief E) ----
    _step("5", "Headline indicators + margin decomposition")
    cer_geo = rollup_geo(panel, mask_cer, geo)[["geo_key", "CER", "P_y0", "P_y1", "n_tracts"]]
    cdi_geo = rollup_geo(panel, mask_cdidii, geo).drop(columns=["CER"])
    ind_geo = cdi_geo.merge(cer_geo[["geo_key", "CER"]], on="geo_key", how="outer")

    agg = aggregate_indicators(panel, mask_cer, mask_cdidii)
    n_states_in = int(panel["state_fips"].nunique())
    print(f"    Headline = one number per indicator, whole scope='{scope}' ({n_states_in} states pooled). "
          f"The income split (Step 8) and 14_casestudies.py (FL/AZ) "
          f"break it down.")
    print()
    _indicator_table(agg)

    decomp = margin_decomposition(panel, mask_cer)
    b = 1e9  # report the coverage components in $ billions
    print()
    print("    What drove the total coverage change?  (baseline sample, includes exits)")
    print(f"      total change            = ${decomp['total_coverage_change'] / b:>+7.2f}B   (+ = coverage fell overall)")
    print(f"      - fewer policies  (ext) = ${decomp['extensive_component'] / b:>+7.2f}B   ({decomp['extensive_share']:>+6.1%} of the change)")
    print(f"      - thinner policies(int) = ${decomp['intensive_component'] / b:>+7.2f}B   ({decomp['intensive_share']:>+6.1%} of the change)")
    if decomp["intensive_share"] < 0:
        print("      note: intensive < 0 -> coverage-per-policy actually GREW, partly offsetting the lost policies")

    # ---- Step 5.2: the SAME decomposition inside each income tercile (SQ4 H8a) ----
    # Additive to Step 5, never a substitute for it: the ALL row below IS the decomp
    # printed above, produced by the same margin_decomposition call.
    decomp_tercile = decomp_gap = None
    if income_groups is None:
        _skip("5.2", "margin decomposition per income tercile",
              "no income terciles (ACS file absent)")
    else:
        _step("5.2", "Margin decomposition per income tercile  (SQ4 H8a input)",
              "does the EXTENSIVE margin carry more of the decline where incomes are low?",
              "descriptive; the confirmatory family in SQ4 is H7a alone")
        decomp_tercile = decomposition_by_income_group(panel, income_groups, mask_cer)
        print()
        print(f"      {'group':<10}{'n_tracts':>10}{'total $B':>12}{'extensive $B':>14}"
              f"{'ext share':>12}{'int share':>12}{'base $B':>12}"
              f"{'ext rate':>11}{'cushion':>11}")
        print(f"      {'-' * 104}")
        for _, r in decomp_tercile.iterrows():
            print(f"      {r['group']:<10}{int(r['n_tracts']):>10,}"
                  f"{r['total_coverage_change'] / b:>+12.2f}"
                  f"{r['extensive_component'] / b:>+14.2f}"
                  f"{r['extensive_share']:>+12.1%}{r['intensive_share']:>+12.1%}"
                  f"{r['baseline_coverage'] / b:>12.2f}"
                  f"{r['ext_rate']:>+11.4f}{r['cushion_rate']:>+11.4f}")
        print("      dollar components add up (low+medium+high+unknown = ALL); "
              "the SHARES are ratios and do not.")
        print("      ext rate / cushion = the same two components over the group's "
              "BASELINE coverage (W4, post hoc);")
        print("        base $B is that denominator — a sum of positive terms, so it "
              "cannot approach zero in a resample.")
        decomp_gap = decomposition_gap_bootstrap(panel, income_groups, mask_cer,
                                                 N_BOOT, RANDOM_SEED)
        g = decomp_gap.iloc[0]
        print()
        print(f"      H8a headline: extensive_share(low) - extensive_share(high) "
              f"= {g['point']:+.4f}")
        print(f"        county-cluster bootstrap 95% CI [{g['ci_lo']:+.4f}, {g['ci_hi']:+.4f}]  "
              f"(B={int(g['n_boot']):,}, clusters={int(g['eff_clusters']):,}, "
              f"boot SE {g['boot_se']:.4f})")
        print( "        positive = the extensive margin carries MORE of the decline in "
               "low-income tracts (the H8a direction)")
        print()
        print("      W4 companions on the SAME county-block draws  "
              "(post hoc; the preregistered line above stays the H8a statistic):")
        for _, r in decomp_gap.iloc[1:].iterrows():
            print(f"        {r['statistic']:<44} = {r['point']:+.4f}  "
                  f"95% CI [{r['ci_lo']:+.4f}, {r['ci_hi']:+.4f}]  "
                  f"boot SE {r['boot_se']:.4f}")
        print(f"        selection: {POST_HOC_SELECTION}")

    # ---- Step 5.3: tract x zone panel + SFHA contrast (SQ4 H8c) ----
    _step("5.3", "Adjustment channel by flood zone  (SQ4 H8c input)",
          f"same primitives split SFHA vs non-SFHA on {ZONE_COL} (D-zone); "
          f"cell-level floors mirror the tract pipeline",
          "descriptive; where the purchase requirement can bind, decline should run "
          "through deductibles rather than exit")
    with _quiet():   # same Step A-C log as Step 1, per zone and year — hidden
        zpanel = _unit_panel_for(con, nfip_path, COVERAGE_SCOPE, tu, VINTAGE_MODE,
                                 by_zone=True)
    zmask_cer    = sample_mask(zpanel, PANEL_CER,    MIN_POLICIES)
    zmask_cdidii = sample_mask(zpanel, PANEL_CDIDII, MIN_POLICIES)
    zcontrast = zone_contrast(zpanel, zmask_cer, zmask_cdidii)
    print(f"    zone panel: {len(zpanel):,} tract x zone cells   "
          f"CER sample {int(zmask_cer.sum()):,}   CDI/DII sample {int(zmask_cdidii.sum()):,}")
    print(f"    NULL {ZONE_COL} among in-force policies: 0 in {Y0} and {Y1} "
          f"(hard-asserted in aggregate_year; the run would have stopped otherwise)")
    print()
    print(f"      {'zone':<10}{'cells CER':>11}{'cells CDI':>11}" +
          "".join(f"{k:>14}" for k in INDICATORS))
    print(f"      {'-' * (32 + 14 * len(INDICATORS))}")
    for _, r in zcontrast.iterrows():
        print(f"      {r['zone']:<10}{int(r['n_cells_cer']):>11,}{int(r['n_cells_cdidii']):>11,}" +
              "".join(f"{r[k]:>+14.4f}" for k in INDICATORS))
    print("      cell-level floors: a tract split across both zones can clear the tract "
          "floor while neither cell does.")

    # ---- Step 5.4: W5 zone extensions — E1 matrix + composition + E3 drift ----
    # EXPLORATORY (docs/decisions_sq4.md, W5): chosen after the H8c contrast was read.
    zone_ext = None
    if income_df is None:
        _skip("5.4", "W5 zone extensions (E1 / E3)",
              "no tract income file (ACS analysis file absent)")
    else:
        _step("5.4", "W5 zone extensions: zone x income tercile, composition, "
                     "premium drift",
              "EXPLORATORY, motivated by the observed zone contrast — no "
              "confirmatory weight",
              f"cell floors: {FLOOR_PIPELINE} (>= {MIN_POLICIES}, primary) and "
              f"{FLOOR_ONE} (>= {MIN_POLICIES_FLOOR_ONE}, sensitivity); tercile cuts: "
              f"{TERCILE_BASIS_CANONICAL} (primary) and {TERCILE_BASIS_ZONE_INTERNAL}")
        zone_ext = zone_extensions(zpanel, unit_cov["income"],
                                   _canonical_income_cuts(proc_dir))
        rows_w5 = zone_ext["rows"]
        print(f"    {len(rows_w5):,} extension rows: " + ", ".join(
            f"{k} {int(v):,}" for k, v in rows_w5["row_kind"].value_counts().items()))
        worst = max((d for report in zone_ext["summability"].values()
                     for d in report.values() if np.isfinite(d)), default=0.0)
        print(f"    E1 summability: the zone x tercile rows sum back to the zone rows "
              f"in all {len(zone_ext['summability'])} floor x basis blocks "
              f"(worst relative deviation {worst:.3e}); a failure would have stopped the run.")
        for floor_label, n_both in zone_ext["both_zone_n"].items():
            print(f"    both-zones tracts ({floor_label} floor): {n_both:,} "
                  f"(tracts holding a qualifying cell in BOTH zones — the E2 sample)")
        comp = rows_w5[(rows_w5["row_kind"] == "composition")
                       & (rows_w5["floor"] == FLOOR_PIPELINE)]
        print()
        print(f"      {'zone':<10}{'tercile':<10}{'share policies':>16}{'share cells':>14}")
        print(f"      {'-' * 50}")
        for _, r in comp.iterrows():
            print(f"      {r['zone']:<10}{r['tercile']:<10}"
                  f"{r['share_policies_y0']:>16.4f}{r['share_cells']:>14.4f}")
        print("      composition uses the CANONICAL cuts: zone-internal terciles "
              "cannot answer who is IN a zone.")
        print(f"      E3 drift rows carry the caveat: {E3_CAVEAT}")

    # ---- Step 6: contents take-up + building-only CDI for the interpretive link (brief E2) ----
    _step("6", "Is the coverage decline (CDI) about building cover, or contents take-up?")
    with _quiet():   # rebuild the panel on building-only, then contents-only coverage (same log as Step 1, hidden)
        panel_bldg = _unit_panel_for(con, nfip_path, "building", tu, VINTAGE_MODE)
        panel_cont = _unit_panel_for(con, nfip_path, "contents", tu, VINTAGE_MODE)
    m_cdi_b = sample_mask(panel_bldg, PANEL_CDIDII, MIN_POLICIES)
    m_cdi_c = sample_mask(panel_cont, PANEL_CDIDII, MIN_POLICIES)
    cdi_building = aggregate_indicators(panel_bldg, sample_mask(panel_bldg, PANEL_CER, MIN_POLICIES), m_cdi_b)["CDI"]
    cdi_contents = aggregate_indicators(panel_cont, sample_mask(panel_cont, PANEL_CER, MIN_POLICIES), m_cdi_c)["CDI"]
    # Baseline-coverage weights: S_total = S_building + S_contents, and n_policies is the
    # SAME across scopes (count-based sample), so CDI_total == w_b*CDI_bldg + w_c*CDI_cont
    # EXACTLY with w = baseline coverage shares -- an exact identity, printed as a check.
    s_b0 = float(panel_bldg.loc[m_cdi_b, "cov_sum_y0"].sum())
    s_c0 = float(panel_cont.loc[m_cdi_c, "cov_sum_y0"].sum())
    w_b, w_c = (s_b0 / (s_b0 + s_c0), s_c0 / (s_b0 + s_c0)) if (s_b0 + s_c0) else (float("nan"), float("nan"))
    recon = w_b * cdi_building + w_c * cdi_contents
    _cdi_dir = lambda v: "thinned" if v > 0 else "grew"   # + = adverse (coverage fell); - = coverage grew
    print(f"      CTU  contents take-up fall  = {agg['CTU']:>+9.4f}   fewer policies buy contents cover, {Y0}->{Y1}")
    print(f"      CDI  on TOTAL coverage      = {agg['CDI']:>+9.4f}   coverage $ per policy {_cdi_dir(agg['CDI'])}")
    print(f"      CDI  on BUILDING only       = {cdi_building:>+9.4f}   building coverage $ per policy {_cdi_dir(cdi_building)} (contents excluded)")
    print(f"      CDI  on CONTENTS only       = {cdi_contents:>+9.4f}   contents coverage $ per policy {_cdi_dir(cdi_contents)} (building excluded)")
    print(f"      difference (total - bldg)   = {agg['CDI'] - cdi_building:>+9.4f}   "
          f"<- contents contribution: how much including contents shifts the CDI vs building-only (index pts, + = more adverse)")
    print(f"      identity check              = {recon:>+9.4f}   w_b*bldg + w_c*contents (w_b={w_b:.3f}, w_c={w_c:.3f}); "
          f"should equal CDI on TOTAL ({agg['CDI']:+.4f})")

    # ---- Step 7: cross-tract distributions + deductible levels (brief F) ----
    _step("7", "Cross-tract distribution of each indicator",
          "spread across tracts;  share_eroding = fraction of tracts with a positive (adverse) value")
    t_cer = tract_level_indicators(panel, mask_cer)
    t_cdi = tract_level_indicators(panel, mask_cdidii)
    dist = indicator_distribution(t_cer, t_cdi)
    print()
    _print_df(dist, ["indicator", "N", "mean", "median", "sd", "share_eroding"])
    ded_dist = deductible_distribution(con, nfip_path)

    # ---- Step 8: headline split low/medium/high income (county-as-unit test) (brief I3) ----
    income_tests = None
    lowinc_cdi = None
    if income_groups is None:
        _skip("8", "income split", "no income terciles (ACS file absent)")
    elif not all(income_info[f"n_tracts_{g}"] > 0 for g in INCOME_GROUPS):
        _skip("8", "income split", "an income group is empty")
    else:
        _step("8", "Headline split: low / medium / high income tracts  (county-as-unit test)",
              "the normalised income-split indicators (raw levels are Step 4)")
        income_tests = income_group_tests(panel, mask_cer, mask_cdidii,
                                          income_groups, income_info, N_BOOT_GRID, RANDOM_SEED)
        print()
        print_comparison(income_tests, "group", ["low", "medium", "high"], "pooled_aggregate",
                          "low_vs_high_MWU", "mwu_p_holm", "low vs high")

        # ---- Step 8.2: low-income CDI deep-dive (growth vs thinning, geography, FIAR/poverty) ----
        _step("8.2", "Low-income CDI deep-dive  (who is deepening vs thinning, and where?)",
              "per-tract CDI on the balanced CDI/DII sample, low-income tercile only",
              "sign: CDI > 0 = coverage-per-policy thinned (adverse);  CDI < 0 = coverage grew")
        lowinc_cdi = low_income_cdi_focus(panel, mask_cdidii, income_groups, proc_dir,
                                          panel_bldg=panel_bldg, panel_cont=panel_cont,
                                          fiar_df=unit_cov["fiar"],
                                          pov_df=unit_cov["poverty"])

    # ---- Step 9: county-cluster bootstrap + Moran's I (brief H) ----
    _step("9", "County-clustered bootstrap 95% CIs + spatial-dependence check",
          f"resamples counties with replacement (B={N_BOOT:,}) to get CIs that respect "
          f"spatial clustering")
    boot = county_bootstrap(panel, mask_cer, mask_cdidii, N_BOOT, RANDOM_SEED)
    eff = int(boot["eff_clusters_cdidii"].iloc[0])
    print(f"    effective county clusters (CDI/DII sample): {eff:,}")
    print()
    boot_ci_map = {r["indicator"]: (r["ci_lo"], r["ci_hi"]) for _, r in boot.iterrows()}
    point_map = {r["indicator"]: r["point"] for _, r in boot.iterrows()}
    _indicator_table(point_map, ci=boot_ci_map, show_meaning=False)
    moran = morans_i_county_block(t_cer, panel, mask_cer, N_PERM, RANDOM_SEED)
    print()
    print(f"    Moran's I (CER, county-block proxy) = {moran['morans_I']:+.4f}  "
          f"p_perm={moran['p_perm']:.4f}  (n={moran['n']:,}, counties={moran['n_counties']:,})")
    print( "      -> between-county heterogeneity in CER; justifies the county-clustered bootstrap")

    # ---- Step 10: robustness grid (three vintages: crosswalk headline, stable, all) (brief G) ----
    _step("10", "Robustness grid  (full parameter sweep -> dyn_robustness_grid_*.csv)",
          "varies min-policies floor, panel rule, central stat, geo level, vintage & coverage scope")
    panel_by_scope: dict[tuple[str, str], pd.DataFrame] = {
        (VINTAGE_MODE, "total"): panel,
        (VINTAGE_MODE, "building"): panel_bldg,
    }
    # Add the stable (direct-only) and unharmonised ("all") vintages as robustness row
    # sets. "all" keeps raw GEOIDs with NO 2010->2020 crosswalk, so a re-coded tract shows
    # up as a false exit + false entry -- the UPPER BOUND on how much harmonisation moves
    # the indicators. Both rebuild the panel with the same (hidden) Step 1 log as above.
    # C20: both extra vintages are unit panels (STEP B'): "stable" = unmerged
    # units only, "all" = all units.
    with _quiet():
        if VINTAGE_MODE != "stable":
            panel_by_scope[("stable", "total")] = _unit_panel_for(
                con, nfip_path, "total", tu, "stable")
        if VINTAGE_MODE != "all":
            panel_by_scope[("all", "total")] = _unit_panel_for(
                con, nfip_path, "total", tu, "all")
    grid = robustness_grid(panel_by_scope, RANDOM_SEED)
    print(f"    grid rows: {len(grid):,}")

    # ---- No-policy-filter robustness: headline (>=MIN_POLICIES) vs no filter (>=0) ----
    # Dropping the tract floor lets every tract in -- including the full-exit tracts
    # (CER=1) and all thin tracts otherwise screened out -- so this brackets how much the
    # MIN_POLICIES filter shapes the aggregate. Both rows are policy-weighted ratio-of-sums
    # on the headline vintage/scope; the full min-policies axis {0,5,10,20} x panel (with
    # bootstrap CIs) lives in dyn_robustness_grid_*.csv.
    _step("11", "Sensitivity to the MIN_POLICIES floor  (does the tract floor shape the headline?)",
          f"headline keeps tracts with >= {MIN_POLICIES} policies; 'no filter' keeps every tract")
    nof = grid[(grid["vintage"] == VINTAGE_MODE) & (grid["coverage_scope"] == "total") &
               (grid["weighting"] == "policy") & (grid["central_stat"] == "ratio_of_sums") &
               (grid["panel_rule"] == "baseline") & (grid["min_policies"] == 0)]
    print()
    print(f"      {'sample':<20} " + " ".join(f"{k:>13}" for k in INDICATORS))
    print(f"      {'-' * (20 + 14 * len(INDICATORS))}")
    print(f"      {('headline (>=' + str(MIN_POLICIES) + ')'):<20} " +
          " ".join(f"{agg[k]:>+13.4f}" for k in INDICATORS))
    if len(nof):
        r = nof.iloc[0]
        print(f"      {'no filter (>=0)':<20} " +
              " ".join(f"{r[k]:>+13.4f}" for k in INDICATORS))

    # ---- assemble results for the output writer ----
    return {
        "geo": geo, "scope": scope,
        "panel": panel, "mask_cer": mask_cer, "mask_cdidii": mask_cdidii,
        "panel_tract": panel_tract, "mask_cer_t": mask_cer_t,
        "mask_cdidii_t": mask_cdidii_t, "income_groups_t": income_groups_t,
        "ind_geo": ind_geo, "agg": agg, "decomp": decomp, "cdi_building": cdi_building,
        "dist": dist, "ded_dist": ded_dist, "grid": grid,
        "boot": boot, "eff": eff, "moran": moran,
        "income_tests": income_tests, "income_levels": income_levels,
        "income_groups": income_groups, "lowinc_cdi": lowinc_cdi,
        "decomp_tercile": decomp_tercile, "decomp_gap": decomp_gap,
        "zpanel": zpanel, "zmask_cer": zmask_cer, "zmask_cdidii": zmask_cdidii,
        "zcontrast": zcontrast, "zone_ext": zone_ext,
    }


def _write_outputs(res: dict[str, Any], paths: dict[str, str]) -> list[str]:
    """
    Write every CSV/parquet from the pipeline results — pure I/O plus the final
    'wrote ...' log. All computation happened in _run_pipeline.

    Returns the absolute paths written, so the manifest lists exactly the files
    this run produced rather than a restatement of what it was expected to.
    """
    _step("OUT", "Write output files")
    proc_dir = paths["proc_dir"]
    geo, scope = res["geo"], res["scope"]
    agg, boot, ind_geo = res["agg"], res["boot"], res["ind_geo"]
    decomp, cdi_building = res["decomp"], res["cdi_building"]
    dist, ded_dist, grid = res["dist"], res["ded_dist"], res["grid"]
    moran, eff = res["moran"], res["eff"]
    income_tests, income_levels = res["income_tests"], res["income_levels"]
    panel, mask_cer, mask_cdidii = res["panel"], res["mask_cer"], res["mask_cdidii"]
    income_groups = res["income_groups"]
    lowinc_cdi = res["lowinc_cdi"]
    decomp_tercile, decomp_gap = res["decomp_tercile"], res["decomp_gap"]

    ind_out   = os.path.join(proc_dir, f"dyn_indicators_{geo}_{scope}.csv")
    dist_out  = os.path.join(proc_dir, f"dyn_distribution_{geo}_{scope}.csv")
    ded_out   = os.path.join(proc_dir, f"dyn_deductible_dist_{geo}_{scope}.csv")
    grid_out  = os.path.join(proc_dir, f"dyn_robustness_grid_{scope}.csv")
    spat_out  = os.path.join(proc_dir, f"dyn_spatial_{geo}_{scope}.csv")
    inc_out   = os.path.join(proc_dir, f"dyn_income_group_{scope}.csv")
    inclvl_out = os.path.join(proc_dir, f"dyn_income_levels_{scope}.csv")
    lic_states_out  = os.path.join(proc_dir, f"dyn_lowinc_cdi_states_{scope}.csv")
    lic_tracts_out  = os.path.join(proc_dir, f"dyn_lowinc_cdi_tracts_{scope}.csv")
    lic_summary_out = os.path.join(proc_dir, f"dyn_lowinc_cdi_summary_{scope}.csv")
    lic_bldgcont_out = os.path.join(proc_dir, f"dyn_lowinc_cdi_bldgcont_{scope}.csv")
    decomp_terc_out = os.path.join(proc_dir, f"dyn_decomposition_tercile_{scope}.csv")
    zone_contrast_out = os.path.join(proc_dir, f"dyn_zone_contrast_{scope}.csv")
    zone_panel_out = os.path.join(proc_dir, "dyn_panel_unit_zone.parquet")
    panel_out = os.path.join(proc_dir, "dyn_panel_tract.parquet")
    unit_panel_out = os.path.join(proc_dir, "dyn_panel_unit.parquet")

    # dyn_indicators: per-geo indicators merged with the aggregate bootstrap CIs.
    boot_ci = boot.set_index("indicator")
    for name in INDICATORS:
        ind_geo[f"{name}_agg"]   = agg[name]
        ind_geo[f"{name}_ci_lo"] = float(cast(float, boot_ci.loc[name, "ci_lo"]))
        ind_geo[f"{name}_ci_hi"] = float(cast(float, boot_ci.loc[name, "ci_hi"]))
    ind_geo.to_csv(ind_out, index=False)

    # dyn_distribution: indicator distributions + margin decomposition (as extra rows).
    decomp_row = pd.DataFrame([{"indicator": "MARGIN_DECOMP", "N": int(mask_cer.sum()),
                                **decomp, "cdi_building": cdi_building,
                                "cdi_total_minus_building": agg["CDI"] - cdi_building}])
    pd.concat([dist, decomp_row], ignore_index=True).to_csv(dist_out, index=False)
    ded_dist.to_csv(ded_out, index=False)
    grid.to_csv(grid_out, index=False)
    pd.DataFrame([{**moran, "n_boot": N_BOOT, "eff_clusters": eff,
                   "weight": "county-block-proxy (no tract geometry)"}]).to_csv(spat_out, index=False)
    if income_tests is not None:
        income_tests.to_csv(inc_out, index=False)
    if income_levels is not None:
        income_levels.to_csv(inclvl_out, index=False)
    # dyn_decomposition_tercile: Step 5.2 per-tercile margin decomposition (SQ4 H8a),
    # with the bootstrapped low-minus-high gap appended as one further row. Two row
    # kinds in one file, distinguished by row_kind — the same shape dyn_distribution
    # already uses for its MARGIN_DECOMP row, rather than a second near-empty file.
    if decomp_tercile is not None:
        frames = [decomp_tercile] if decomp_gap is None else [decomp_tercile, decomp_gap]
        pd.concat(frames, ignore_index=True).to_csv(decomp_terc_out, index=False)

    # Step 5.3 zone dimension (H8c): the tract x zone primitives, and the national
    # SFHA contrast computed from them. The panel carries the sample flags so a
    # downstream reader applies the pipeline's floors rather than re-deriving them.
    zpanel_save = res["zpanel"].copy()
    zpanel_save["vintage_mode"] = VINTAGE_MODE
    zpanel_save["zone_column"] = ZONE_COL
    zpanel_save["in_cer_sample"] = res["zmask_cer"].to_numpy()
    zpanel_save["in_cdidii_sample"] = res["zmask_cdidii"].to_numpy()
    zpanel_save = zpanel_save.rename(columns={"fips11_2020": "unit_id"})
    zpanel_save.to_parquet(zone_panel_out, index=False)
    # The H8c zone rows FIRST and unchanged, then the W5 extension rows beneath
    # them (Step 5.4). One file, distinguished by row_kind — the same shape
    # dyn_decomposition_tercile already uses — so a reader who wants only the
    # preregistered contrast filters row_kind == "zone" & floor == "pipeline".
    zone_frames = [res["zcontrast"]]
    if res["zone_ext"] is not None:
        zone_frames.append(res["zone_ext"]["rows"])
    pd.concat(zone_frames, ignore_index=True).to_csv(zone_contrast_out, index=False)

    if lowinc_cdi is not None:   # Step 8.2 low-income CDI deep-dive (frames)
        lowinc_cdi["states"].to_csv(lic_states_out, index=False)
        lowinc_cdi["tracts"].rename(columns={"fips11_2020": "unit_id"}).to_csv(
            lic_tracts_out, index=False)
        lowinc_cdi["summary"].to_csv(lic_summary_out, index=False)
        lowinc_cdi["bldg_cont"].rename(columns={"fips11_2020": "unit_id"}).to_csv(
            lic_bldgcont_out, index=False)

    # dyn_panel_tract: the LEVEL input (C20: the area-allocated tract panel, built
    # exactly as before) with margin + vintage flag for downstream use.
    income_groups_t = res["income_groups_t"]
    panel_save = res["panel_tract"].copy()
    panel_save["vintage_mode"] = VINTAGE_MODE
    panel_save["in_cer_sample"] = res["mask_cer_t"].to_numpy()
    panel_save["in_cdidii_sample"] = res["mask_cdidii_t"].to_numpy()
    # income_group (low/medium/high tract terciles) travels with the panel so 13_figures.py
    # and downstream can stratify without recomputing the cut points; "unknown" if Step I3
    # was skipped or a tract had no ACS income match.
    panel_save["income_group"] = (income_groups_t.to_numpy() if income_groups_t is not None
                                  else "unknown")
    panel_save.to_parquet(panel_out, index=False)

    # dyn_panel_unit: the CHANGE input (C20 treatment A), one row per 07b unit,
    # with the same flags, keyed unit_id.
    unit_save = panel.copy()
    unit_save["vintage_mode"] = VINTAGE_MODE
    unit_save["in_cer_sample"] = mask_cer.to_numpy()
    unit_save["in_cdidii_sample"] = mask_cdidii.to_numpy()
    unit_save["income_group"] = (income_groups.to_numpy() if income_groups is not None
                                 else "unknown")
    unit_save = unit_save.rename(columns={"fips11_2020": "unit_id"})
    unit_save.to_parquet(unit_panel_out, index=False)

    written = [ind_out, dist_out, ded_out, grid_out, spat_out]
    if income_tests is not None:
        written.append(inc_out)
    if income_levels is not None:
        written.append(inclvl_out)
    if lowinc_cdi is not None:
        written += [lic_states_out, lic_tracts_out, lic_summary_out, lic_bldgcont_out]
    if decomp_tercile is not None:
        written.append(decomp_terc_out)
    written += [zone_contrast_out, zone_panel_out]
    written += [panel_out, unit_panel_out]
    for pth in written:
        print(f"    wrote {os.path.basename(pth)}")
    print()
    _banner("Script finished.",
            f"{len(written)} file(s) written to {PROCESSED_DATA_DIR.rstrip('/')}/")
    return written


def write_run_manifest(base_dir: str, inputs: list[core_io.StageInput],
                       outputs: list[str], runtime_s: float,
                       git: dict[str, object],
                       stale: list[dict[str, object]],
                       declared: list[dict[str, object]]) -> str:
    """This run's provenance record. The fixed part comes from
    core_io.stage_manifest, so it has the same shape as every other stage's."""
    # PASS-1 (F-30 class): under RUN_ROOT, the repository root on the primary pass.
    path = os.path.join(RUN_ROOT, OUT_MANIFEST)
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="10_SQ2_indicators.py",
        base_dir=base_dir,
        input_paths=[i.path for i in inputs if os.path.exists(i.path)],
        outputs=outputs,
        runtime_seconds=runtime_s,
        git=git,
        seed=RANDOM_SEED,
        stale_inputs=stale,
        extra={
            "role": "SQ2 descriptive indicators",
            "states_hypothesis_verdict": False,
            "declared_inputs": declared,
            **core_io.primary_reads_extra(
                [i.path for i in inputs if os.path.exists(i.path)]),   # PASS-1
            "config": {
                "geo_level": GEO_LEVEL,
                "weighting": WEIGHTING,
                "robust_stat": ROBUST_STAT,
                "coverage_scope": COVERAGE_SCOPE,
                "dii_sign": DII_SIGN,
                "vintage_mode": VINTAGE_MODE,
                "xwalk_weight": XWALK_WEIGHT,
                "baseline_year": Y0,
                "comparison_year": Y1,
                "bootstrap_draws": N_BOOT,
                "bootstrap_draws_grid": N_BOOT_GRID,
                "permutations": N_PERM,
                "min_policies_per_tract": MIN_POLICIES_PER_TRACT,
            },
        },
    )
    return core_io.write_manifest(path, manifest, base_dir)


def main(allow_dirty: bool = False, force: bool = False) -> None:
    """Validate config, resolve paths, run the pipeline, write outputs."""
    started = time.time()
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    # Artefacts that correspond to no commit cannot support a reproducibility
    # claim; an input superseded by something it was derived from produces
    # numbers about a sample that no longer exists. Both checked before any work.
    git = core_io.require_clean_working_tree(base_dir, allow_dirty,
                                             "10_SQ2_indicators.py")
    inputs = stage_inputs(base_dir, RUN_ROOT)
    declared = core_io.validate_inputs(inputs, base_dir)
    stale = core_io.assert_inputs_not_stale(inputs, base_dir, force,
                                            "10_SQ2_indicators.py")

    _validate_config()   # fail fast on a bad config before any expensive work
    paths = _resolve_paths()
    _run_header()
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    results = _run_pipeline(con, paths)
    written = _write_outputs(results, paths)

    outputs = [core_io.project_relative(p, base_dir) for p in written]
    outputs.append(LOG_PATH.replace(os.sep, "/"))
    manifest_rel = write_run_manifest(base_dir, inputs, outputs,
                                      time.time() - started, git, stale, declared)
    print(f"  Manifest: {manifest_rel}")
    print(f"  Log:      {LOG_PATH.replace(os.sep, '/')}")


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
