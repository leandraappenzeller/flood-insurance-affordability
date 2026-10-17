"""10_SQ2_threshold.py - SQ2 / H3: the FIAR burden threshold, one unit, one observation

PURPOSE   Above some level of insurance burden, does the FIAR-to-erosion
          relationship get STEEPER? That is H3; this file is the whole primary
          analysis. The observation is one merged tract unit (unit_id; 07b merges
          every 2010 tract code carrying policies with its 2020 successors, so
          FEMA's re-geocoding does not read as exit and gain), with equal weight
          w_i = 1 - the estimand, not a simplification (D4). Where a comment says
          "tract", read "unit". The three outcomes CER, CDI, DII are equally
          ranked, estimated independently, each with its OWN threshold, each
          concluded on its own raw p at H3_ALPHA with NO multiplicity correction
          (D-A).
          THE FIVE STAGES, in the order main() runs them, on each of twelve cells
          (2 threshold candidates FIAR / poverty_rate x 3 outcomes x 2
          specifications bivariate / censoring controls; one cell per outcome is
          the thesis primary, C2, D-E, D-F):
            1   EXISTENCE   heteroskedasticity-robust sup-LM of the joint
                            no-threshold null; wild bootstrap, full admissible
                            grid (D-B).
            2a  LOCATION    tau_hat = argmin SSE(gamma) over admissible observed
                            values.
            2b  UNCERTAINTY PRIMARY: the HLS (2019) grid-bootstrap confidence SET
                            (docs/sq2_hls_grid_bootstrap_algorithm.md), kept as a
                            set, never a hull. COMPARISON LAYER: Hansen's
                            heteroskedastic LR set with the quadratic nuisance
                            scale (nonpar=1, D8.1) in the tau_ci_* columns.
                            Neither decides anything.
            3   REGIMES     fully switching OLS at tau_hat, HC0 covariance (D2,
                            D4).
            4A  SLOPE       intersection-union test of beta_above > 0 AND
                            delta_beta > 0, two one-sided HC0 tests at H3_ALPHA,
                            no adjustment (D3, D-C).
            4B  LEVEL       the fitted-value difference at tau_hat, DESCRIPTIVE
                            (D8.2, D9); on bivariate cells a labelled one-sided
                            delta-method jump test (*_jumpspec), entering no
                            verdict (D-D).
            5   VERDICT     five exclusive categories from Stage 1, the two
                            Stage-4A components and the estimation status (D-C).
INPUTS    data/processed/acs_analysis_<year>.parquet  <- 06
          data/processed/fiar_tract_B19013_<year>.parquet  <- 09
          data/processed/nfip_sfh_analysis.parquet  <- 03
          data/processed/tract_units_<year>_<year>.parquet  <- 07b
          data/processed/unit_panel_<year>_<year>.parquet  <- 07b
          data/raw/acs22_cousub22_tract22_st09.txt  <- raw download
          data/raw/tab20_tract20_tract10_natl.txt  <- raw download
          output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points.csv
              <- sq2_hls
            the unit files (build_base_panel) and the mandatory points (Stage 2b; optional, since
            only --mode final reads them) are declared since D4.8 (D4.6-2), and the manifest hashes
            every declared input (D4.6-4)
OUTPUTS   data/processed/threshold_h3_lr_profile_CDI_FIAR_bivariate.parquet
              -> 10e, sq2_segmented, sq2_eta_diagnostics, 13
          data/processed/threshold_h3_lr_profile_CDI_FIAR_censoring_controls.parquet  -> 10e, 13
          data/processed/threshold_h3_lr_profile_CDI_poverty_bivariate.parquet  -> 10e, 13
          data/processed/threshold_h3_lr_profile_CDI_poverty_censoring_controls.parquet  -> 10e, 13
          data/processed/threshold_h3_lr_profile_CER_FIAR_bivariate.parquet
              -> 10e, sq2_segmented, sq2_eta_diagnostics, 13
          data/processed/threshold_h3_lr_profile_CER_FIAR_censoring_controls.parquet  -> 10e, 13
          data/processed/threshold_h3_lr_profile_CER_poverty_bivariate.parquet  -> 10e, 13
          data/processed/threshold_h3_lr_profile_CER_poverty_censoring_controls.parquet  -> 10e, 13
          data/processed/threshold_h3_lr_profile_DII_FIAR_bivariate.parquet
              -> 10e, sq2_segmented, sq2_eta_diagnostics, 13
          data/processed/threshold_h3_lr_profile_DII_FIAR_censoring_controls.parquet  -> 10e, 13
          data/processed/threshold_h3_lr_profile_DII_poverty_bivariate.parquet  -> 10e, 13
          data/processed/threshold_h3_lr_profile_DII_poverty_censoring_controls.parquet  -> 10e, 13
          data/processed/threshold_h3_panel_CDI_FIAR_bivariate.parquet
              -> 10e, sq2_segmented, sq2_eta_diagnostics, sq2_trim_diagnostic, 13,
                 c20_rescue_code_diagnostic
          data/processed/threshold_h3_panel_CDI_FIAR_censoring_controls.parquet
              -> 10e, c20_rescue_code_diagnostic
          data/processed/threshold_h3_panel_CDI_poverty_bivariate.parquet
              -> 10e, 13, c20_rescue_code_diagnostic
          data/processed/threshold_h3_panel_CDI_poverty_censoring_controls.parquet
              -> 10e, c20_rescue_code_diagnostic
          data/processed/threshold_h3_panel_CER_FIAR_bivariate.parquet
              -> 10e, sq2_segmented, sq2_eta_diagnostics, sq2_trim_diagnostic, 13,
                 c20_rescue_code_diagnostic
          data/processed/threshold_h3_panel_CER_FIAR_censoring_controls.parquet
              -> 10e, c20_rescue_code_diagnostic
          data/processed/threshold_h3_panel_CER_poverty_bivariate.parquet
              -> 10e, 13, c20_rescue_code_diagnostic
          data/processed/threshold_h3_panel_CER_poverty_censoring_controls.parquet
              -> 10e, c20_rescue_code_diagnostic
          data/processed/threshold_h3_panel_DII_FIAR_bivariate.parquet
              -> 10e, sq2_segmented, sq2_eta_diagnostics, sq2_trim_diagnostic, 13,
                 c20_rescue_code_diagnostic
          data/processed/threshold_h3_panel_DII_FIAR_censoring_controls.parquet
              -> 10e, c20_rescue_code_diagnostic
          data/processed/threshold_h3_panel_DII_poverty_bivariate.parquet
              -> 10e, 13, c20_rescue_code_diagnostic
          data/processed/threshold_h3_panel_DII_poverty_censoring_controls.parquet
              -> 10e, c20_rescue_code_diagnostic
          data/processed/threshold_h3_regime_vif_CDI_FIAR_bivariate.csv
              -> no stage (inspection artefact)
          data/processed/threshold_h3_regime_vif_CDI_FIAR_censoring_controls.csv
              -> no stage (inspection artefact)
          data/processed/threshold_h3_regime_vif_CDI_poverty_bivariate.csv
              -> no stage (inspection artefact)
          data/processed/threshold_h3_regime_vif_CDI_poverty_censoring_controls.csv
              -> no stage (inspection artefact)
          data/processed/threshold_h3_regime_vif_CER_FIAR_bivariate.csv
              -> no stage (inspection artefact)
          data/processed/threshold_h3_regime_vif_CER_FIAR_censoring_controls.csv
              -> no stage (inspection artefact)
          data/processed/threshold_h3_regime_vif_CER_poverty_bivariate.csv
              -> no stage (inspection artefact)
          data/processed/threshold_h3_regime_vif_CER_poverty_censoring_controls.csv
              -> no stage (inspection artefact)
          data/processed/threshold_h3_regime_vif_DII_FIAR_bivariate.csv
              -> no stage (inspection artefact)
          data/processed/threshold_h3_regime_vif_DII_FIAR_censoring_controls.csv
              -> no stage (inspection artefact)
          data/processed/threshold_h3_regime_vif_DII_poverty_bivariate.csv
              -> no stage (inspection artefact)
          data/processed/threshold_h3_regime_vif_DII_poverty_censoring_controls.csv
              -> no stage (inspection artefact)
          data/processed/threshold_h3_residual_diagnostics_CDI_FIAR_bivariate.parquet
              -> sq2_eta_diagnostics
          data/processed/threshold_h3_residual_diagnostics_CDI_FIAR_censoring_controls.parquet
              -> no stage (inspection artefact)
          data/processed/threshold_h3_residual_diagnostics_CDI_poverty_bivariate.parquet
              -> no stage (inspection artefact)
          data/processed/threshold_h3_residual_diagnostics_CDI_poverty_censoring_controls.parquet
              -> no stage (inspection artefact)
          data/processed/threshold_h3_residual_diagnostics_CER_FIAR_bivariate.parquet
              -> sq2_eta_diagnostics
          data/processed/threshold_h3_residual_diagnostics_CER_FIAR_censoring_controls.parquet
              -> no stage (inspection artefact)
          data/processed/threshold_h3_residual_diagnostics_CER_poverty_bivariate.parquet
              -> no stage (inspection artefact)
          data/processed/threshold_h3_residual_diagnostics_CER_poverty_censoring_controls.parquet
              -> no stage (inspection artefact)
          data/processed/threshold_h3_residual_diagnostics_DII_FIAR_bivariate.parquet
              -> sq2_eta_diagnostics
          data/processed/threshold_h3_residual_diagnostics_DII_FIAR_censoring_controls.parquet
              -> sq2_dii_diagnostic
          data/processed/threshold_h3_residual_diagnostics_DII_poverty_bivariate.parquet
              -> no stage (inspection artefact)
          data/processed/threshold_h3_residual_diagnostics_DII_poverty_censoring_controls.parquet
              -> no stage (inspection artefact)
          output/tables/sq2/primary/threshold_h3_candidate_comparison.csv
          output/tables/sq2/primary/threshold_h3_hbs.csv  -> 13
          output/tables/sq2/primary/threshold_h3_hls_grid.csv  -> 10e, 13
          output/tables/sq2/primary/threshold_h3_hls_set.csv  -> 10e, 13
          output/tables/sq2/primary/threshold_h3_manifest.json
          output/tables/sq2/primary/threshold_h3_poverty_missing_profile.csv
          output/tables/sq2/primary/threshold_h3_summary.csv
              -> 10d, 10e, sq2_segmented, 13, sq2_cap_diagnostic, sq2_dii_diagnostic
            data/processed: the per-cell intermediates, stem
            {outcome}_{threshold_variable}_{specification}; a consumer picks its cell BY NAME. The
            manifest declares every input, output and intermediate; frozen copies under
            tests/baseline/sq2_current
            log output/logs/sq2_threshold.log
RUN       python src/10_SQ2_threshold.py --mode {smoke,final} [--allow-dirty]
            [--force]; after 07b, 09 and sq2_hls (Part B). Pass-capable.
CONTENTS  (top-down; each section opens with a "# <n>  <TITLE>" banner between
          "# ####" rules; the old banners are "# --- TITLE ---" subheadings)
          1 IMPORTS AND CONFIGURATION              ANALYSIS_STATES
          2 SAMPLES, PANELS AND OUTCOMES           apply_filter
          3 ESTIMATION CORE                        ThresholdSampleTooThin
          4 INCOME TERCILES AND HBS(tau*)          _national_income_tercile_cuts
          5 SPECIFICATIONS, VERDICTS AND LABELS    fiar_ratio_to_pct
          6 OUTPUT LAYOUT                          resolve_out_dirs
          7 CELLS AND THE STAGE LOOP               vif
          8 REPORT WRITERS AND MANIFEST            _describe_tau_ci
          9 CLI                                    main
CONTRACT  ONE FILE, ON PURPOSE. Siblings and tests load this file by path
          (core_io.load_sibling) under many aliases, each an independent copy;
          10b sets _PROC_DIR on its copy and tests monkeypatch
          build_threshold_grid, so every function must share this one namespace
          (docs/evidence/d3_split_assessment_20261002/). 13 reads
          H3_VERDICT_INSUFFICIENT, H3_ALPHA and intermediates_stem from it.
          Text pins: the RUN_ROOT declaration (test_pass_safety), "resolve_out_
          dirs(mode, RUN_ROOT)" and the load_mandatory_points call spelling
          (test_pass_safety), "EMPIRICAL MODE" / "NOT a statutory minimum"
          (test_sq2_controls). NOT DONE HERE: no county-clustered or
          pairs-bootstrap inference (D7, D8.4); no test for the PRESENCE of a
          discontinuity; no forced kink-versus-jump label. PROVENANCE: the
          estimator follows the R Hansen distributes under hansen/; the grid
          rule, sup-LM quick=2 and HC0 correspondences are asserted by
          test_sq2_threshold_grid.py, test_sq2_existence.py and test_threshold.py;
          the plus-one MC p-value and the regime-size floor are this project's
          own; his Section 5 is replicated in sq2_validate_hansen.py. The
          redacted NFIP data carry no stable property identifier (limitation
          inherited from 07_acs_nfip_match.py).
REGISTER  D-A..D-F; D2-D9; C2; C20; CL-1 B4; PASS-1; D4.4; docs/decisions_sq2.md
"""


# #####################################################################
# 1  IMPORTS AND CONFIGURATION (run context, constants, paths)
# #####################################################################

# --- IMPORTS ---
import argparse
import hashlib
import math
import os
import sys
import time
from typing import Any

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import duckdb
import numpy as np
import pandas as pd
from scipy import stats

import core_io
from config import IN_FORCE_MODE, MIN_POLICIES_PER_TRACT, PROCESSED_DATA_DIR, RAW_DATA_DIR

# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
import core_geo
import core_stats
import labels as GL  # noqa: E402
import nfip_universes
from core_stats import B19001_COLS, B19001_MIDPOINTS
from sq2_core import aggregate_outcome_year_ct_harmonised

# 07b, the C20 unit stage: its unit panel is this stage's analysis universe
# (treatment A). Import-side-effect free; 07b reads this module's censoring
# constants lazily, inside its own main(), so the two loads do not cycle.
_UNITS = core_io.load_sibling("07b_tract_units.py", "_tract_units_for_threshold")
# STAGE 2b (2026-08-22): the HLS grid-bootstrap set, its V1 STEP 2
# generator and its rule-of-thumb bandwidth all live in sq2_hls, so Part C
# and the Monte Carlo validation cannot drift apart.
import sq2_hls

ANALYSIS_NAME: str = ("SQ2 primary H3 — Hansen threshold in the FIAR burden "
                      "distribution, own thresholds for CER / CDI / DII")

LOG_PATH: str = os.path.join("output", "logs", "sq2_threshold.log")

# --- CONSTANTS ---
ANALYSIS_STATES: str | list[str] = "ALL"   # "ALL", or a list of 2-letter state codes
# The change window, derived from the RUN CONTEXT rather than written down.
# Under the primary pass this is exactly (2023, 2024) — the values these two
# constants held as literals until 2026-08-25 — and under the [2024, 2025] pass
# it is (2024, 2025), which is the whole point: H2 and H3 are the SAME test on a
# different interval, not a second test that happens to look similar. Pinning
# them as literals would have run the replication on the primary's years and
# labelled the result 2024→2025.
_CTX_YEARS: tuple[int, ...] = tuple(core_io.run_context().years)
BASELINE_YEAR: int = min(_CTX_YEARS)
OUTCOME_YEARS: tuple[int, int] = (min(_CTX_YEARS), max(_CTX_YEARS))  # (earlier, later)
# ADMISSIBILITY IS A REGIME-SIZE FLOOR, AND NOTHING ELSE (D-B, 2026-08-20).
# TRIM_FRACTION was deleted with the quantile-trim rule it parameterised; see
# build_threshold_grid() for the measurement that retired it and
# build_threshold_grid_hansen_trim() for where Hansen's own trim still lives.
#
# 0.05, halved from the 0.10 that was inert under the 15% trim: with the trim
# gone the floor is the ONLY admissibility rule, so it has to be set on its own
# merits rather than as a backstop that never bound. At 0.05 the smaller regime
# still carries ~1,170 tracts on the CDI/DII samples and ~1,275 on CER's --
# ample for a two-parameter line -- while still rejecting CER's 329-tract
# (1.29%) growth tail, where the global SSE minimum sits.
# every candidate split must leave >= this share of tracts per regime
MIN_REGIME_FRAC: float = 0.05

# What the threshold grid's admissibility rule IS, carried into every manifest so
# the artefact states it rather than leaving a reader to infer it from the
# absence of a trim_fraction key.
ADMISSIBILITY_RULE: str = (
    "regime-size floor only: every candidate leaves >= MIN_REGIME_FRAC of the "
    "tracts on each side; NO quantile trim (D-B, 2026-08-20)")
# THE POINT ESTIMATOR SEARCHES EVERY ADMISSIBLE OBSERVED VALUE -- Hansen's own
# `qs <- unique(q)`, uncapped. None means "no cap".
#
# MEASURED, not assumed (2026-08-07, real samples, Python 3.14.6). The full
# search costs 0.21-0.24 s per outcome against 0.005-0.007 s at the old 300-point
# cap, on 16,528-18,357 admissible candidates. The cap was a genuine
# approximation, not an equivalent: it moved tau_hat for ALL THREE outcomes and
# always to a strictly worse SSE (relative penalty 6e-7 to 1.3e-5). At a fifth of
# a second per outcome there is no reason to keep approximating.
GRID_MAX_POINTS: int | None = None

# The EXISTENCE test's grid. THIS IS NOT A RUNTIME KNOB. The statistic is a
# SUPREMUM over the candidate set, so reducing that set changes the statistic
# itself -- both the observed sup-LM and every bootstrap draw's -- and a reduced
# grid is therefore a computational APPROXIMATION TO THE TEST, not merely a
# faster way of computing it. It can only lower the observed supremum, and it
# lowers the null draws too, so the direction of the net effect on the p-value is
# not signable a priori.
#
# The PRIMARY confirmatory CER/CDI/DII existence tests therefore run on the FULL
# admissible grid (None = no cap), at a measured ~26 minutes for three outcomes
# at 2,000 draws (261 ms per replicate on ~18k candidates against 4.3 ms at 300).
# That is affordable for a result that is stated once in a thesis.
#
# NO REDUCED-GRID OPTION EXISTS. The vectorised sweep costs ~14 ms per replicate,
# so 2,000 draws for all three outcomes is 84 seconds and the nine-variant
# robustness battery is ~13 minutes. A dormant approximation with no live use case
# is an invitation to reach for it under time pressure, so there is none to reach
# for: any future reduction has to be added deliberately and justified then.
EXISTENCE_GRID_MAX_POINTS: int | None = None
# --- H3 unit of analysis and inference assumptions (D4) ------------------
# Written into every artefact so a reader never has to infer them from a column
# name. ANALYSIS_UNIT is the estimand; REGRESSION_WEIGHTING states that
# n_policies has no role in the objective (it still BUILDS the indicators and
# enforces the sample floors); the last two state the assumptions the primary
# inference is computed under.
ANALYSIS_UNIT: str = "census tract"
REGRESSION_WEIGHTING: str = "equal; one tract = one observation"
DEPENDENCE_ASSUMPTION: str = "independent tracts for primary inference"
HETEROSKEDASTICITY: str = "allowed"
WEIGHTING: str = REGRESSION_WEIGHTING         # legacy column name, equal-tract since D4
RANDOM_SEED: int = 42                         # reuse the pipeline-wide seed
# take the national income terciles used by the other files
INCOME_TERCILES_NATIONAL: bool = True
# Hansen's own spec, the only one implemented; recorded in every output
MODEL_SPECIFICATION: str = "fully_switching"
LR_CONF_LEVEL: float = 0.95                   # Hansen (2000) confidence level for the LR region
# At conf=0.95 this is 7.3522767, i.e. his Table I value 7.35.
LR_CRITICAL_VALUE: float = -2.0 * math.log(1.0 - math.sqrt(LR_CONF_LEVEL))
# --- STAGE 2b NUISANCE-SCALE METHOD (Hansen thr_est.R `nonpar`) -------------
# Hansen's thr_est.R offers BOTH, and this project uses both -- but not in the
# roles his file's own default suggests. AUTHOR DECISION, 2026-08-10 (D8):
#
#   1 = his QUADRATIC-REGRESSION option.   *** PRIMARY ***
#   2 = his Epanechnikov KERNEL with the plug-in bandwidth, the default his
#       distributed file ships with (`nonpar <- 2`, L67).  DIAGNOSTIC ONLY.
#
# WHY THE DISTRIBUTED DEFAULT IS NOT THE PRIMARY HERE. nonpar=2 was reproduced
# literally and is kept literal. On all three thesis outcomes its plug-in
# bandwidth degenerates -- 3.84e-37 (CER), 2.68e-39 (CDI), 1.73e-34 (DII) --
# leaving exactly ONE observation of 25,505 / 23,462 / 23,462 with positive
# kernel weight, so g2/g1 performs no local smoothing at all. The quadratic
# option, which Hansen's distributed code also explicitly provides, is therefore
# used for the primary nuisance scale and LR confidence set RATHER THAN
# MODIFYING HIS KERNEL BANDWIDTH RULE. No bandwidth was repaired, floored,
# rescaled or given a fifth root, and nothing falls back between the two.
#
# WHY THIS IS NOT A STATEMENT ABOUT THIS DATA (M1, corrected 2026-08-20).
# The wording here used to call the collapse a property of this particular
# sample at its own scale. That is wrong, and understates it. In the
# BIVARIATE model the
# regression of the residual square on q is an exact quadratic in q, so the
# nonparametric residual r1 is identically zero up to floating point -- the
# degeneracy is ALGEBRAIC, a property of the specification, and no sample at
# any scale would avoid it. The bandwidth is a plug-in function of that
# residual, which is why it collapses to ~1e-37 rather than to something
# merely small.
# It remains NOT a claim that nonpar=2 is generally invalid: with controls in
# the design the variance term is genuinely nonparametric and positive, and
# the rule is Hansen's own. What is missing there is the 1/5 power his
# published bandwidth carries, which is a separate open item.
ETA_NONPAR_QUADRATIC: int = 1
ETA_NONPAR_KERNEL: int = 2
ETA_NONPAR_PRIMARY: int = ETA_NONPAR_QUADRATIC
ETA_NONPAR_DIAGNOSTIC: int = ETA_NONPAR_KERNEL
# ETA_NONPAR_KERNEL IS NOT DEAD — ITS CONSUMERS, NAMED (2026-08-24). It is the
# non-primary option, so a cleanup pass could mistake it for an unused constant.
# It is read in four places: this file (estimate_eta_hat_sq via
# ETA_NONPAR_DIAGNOSTIC, computed beside the primary on every run);
# sq2_validate_hansen.py, where hansen_kernel_eta_hat_sq() is the variant that
# REPRODUCES Hansen's published Section-5 LR interval [594, 1794] exactly, so
# deleting it would delete the external validation; sq2_eta_diagnostics.py; and
# tests/test_sq2_nonpar2.py, which pins the R correspondence and the
# scale-equivariance finding.
# Below this many observations inside the plug-in bandwidth, g2/g1 is not a
# local average at all — see the degeneracy note in hansen_kernel_eta_hat_sq().
# 2 is the forced value (one point cannot be averaged), not a tuned one.
ETA_KERNEL_MIN_IN_BANDWIDTH: int = 2

ETA_METHOD_LABEL: dict[int, str] = {
    ETA_NONPAR_QUADRATIC: ("Hansen nonpar=1 quadratic-regression nuisance scale "
                           "(PRIMARY; thr_est.R's other published option)"),
    ETA_NONPAR_KERNEL: ("Hansen nonpar=2 Epanechnikov kernel with plug-in bandwidth "
                        "(DIAGNOSTIC/REPRODUCTION ONLY - degenerate on this data)"),
}

REGEOCODE_CER_THRESHOLD: float = 0.80         # |CER| at/above this is "near 1" (S3.5 safeguard)
# county net change below this fraction of the tract's own swing -> flagged
REGEOCODE_OFFSET_RATIO: float = 0.50

# CDI/DII intensive-margin floor: minimum in-force policies a tract must carry
# in BOTH years to enter the CDI/DII estimation sample. Not a new knob -- it is
# config.MIN_POLICIES_PER_TRACT, the same floor 10_SQ2_indicators.py applies to
# its own CDI/DII panel (PANEL_CDIDII = "both"). CER is EXEMPT and stays on the
# baseline year. Preregistration entry 2 (docs/preregistration_sq2.md §2);
# applied in apply_outcome_base_filters(), which carries the reasoning.
MIN_POLICIES_BOTH_YEARS: int = MIN_POLICIES_PER_TRACT


# B19001 income-bracket midpoints (USD) and their column order are imported from
# core_stats at the top of this file -- ONE copy for the repo.
HBS_LOW_COLS:  list[str] = [c for c, m in B19001_MIDPOINTS.items() if m < 35_000]
HBS_MID_COLS:  list[str] = [c for c, m in B19001_MIDPOINTS.items() if 35_000 <= m < 100_000]
HBS_HIGH_COLS: list[str] = [c for c, m in B19001_MIDPOINTS.items() if m >= 100_000]
CONTROL_COLS: list[str] = ["homeownership_rate", "poverty_rate", "sfha_share", "prefirm_share"]

#   "CBO"  -> FIAR_median = median_premium / median_hh_income (CBO 2017
#             analog; this project's main indicator, the default below).
#   "Choi" -> FIAR_mean   = mean_premium   / median_hh_income (Choi et al.
#             2024 analog).
FIAR_DEFINITION_COLS: dict[str, tuple[str, str]] = {
    "CBO":  ("FIAR_median", "median_premium"),
    "Choi": ("FIAR_mean",   "mean_premium"),
}

# Filenames (relative to PROCESSED_DATA_DIR unless noted)
FIAR_TRACT_FILENAME_TMPL = core_io.FIAR_TRACT_FILENAME_TMPL.format(basis="B19013",
                                                                   year="{year}")
NFIP_ANALYSIS_FILENAME = core_io.NFIP_ANALYSIS_FILENAME
ACS_ANALYSIS_FILENAME_TMPL = core_io.ACS_ANALYSIS_FILENAME_TMPL

# --- CONNECTICUT IDENTIFIER HARMONISATION (raw data, not produced by a stage) ---
# The outcome aggregates below are built from raw NFIP, which carries CT's LEGACY
# county-based GEOIDs, while the FIAR panel they join to carries the 2022
# PLANNING-REGION GEOIDs. core_geo owns the one mapping that closes that gap and
# needs both files to build it. Names taken FROM core_geo where it publishes one,
# so a renamed Census file is a one-line change in the module that owns the
# geography rather than a second literal here.
CROSSWALK_FILENAME = core_io.CROSSWALK_FILENAME
CT_RELATIONSHIP_FILENAME = core_geo.CT_RELATIONSHIP_FILENAME

AttritionLog = core_io.AttritionLog

# #####################################################################
# 2  SAMPLES, PANELS AND OUTCOMES (frame, censoring, controls, cell samples)
# #####################################################################


# --- HELPERS ---

#: core_io's (D4.4: one copy for 03, 06, 07 and 10_SQ2_threshold).
apply_filter = core_io.apply_filter


# --- ANALYSIS-UNIVERSE PANEL ---

def build_base_panel(proc_dir: str) -> tuple[pd.DataFrame, AttritionLog]:
    """
    The threshold-regression analysis universe: 07b's unit_panel_{pair}.parquet
    restricted to in_fiar_panel (C20 treatment A), then to ANALYSIS_STATES (or
    every state if "ALL"). One row per UNIT, keyed unit_id; an unmerged unit is
    the tract it always was. It supplies q = FIAR_median (the unit FIAR),
    w = n_policies (baseline), the pooled outcome inputs of both snapshots, the
    baseline censoring shares, the B19001 brackets for HBS and the ACS count
    sums the controls are built from.

    The unit panel's baseline-snapshot columns carry the suffix _y0; they are
    renamed here to the names assemble_outcomes() has always read (n_policies,
    mean_coverage, ..., share_at_building_cap_{BASELINE_YEAR}). The later
    snapshot keeps its _y1 suffix, as before.

    Returns
    -------
    tuple[pd.DataFrame, AttritionLog]

    *proc_dir* is the run's data/processed. The attrition log records every
    filter applied here.
    """
    y0, y1 = OUTCOME_YEARS
    _tu, up = _UNITS.read_unit_files(proc_dir, (y0, y1))
    up = up[up["in_fiar_panel"].astype(bool)].copy()
    rename = {f"{c}_y0": c for c in _UNIT_Y0_COLUMNS}
    rename.update({f"{c}_y0": f"{c}_{y0}" for c in _UNIT_CENSORING_COLUMNS})
    up = up.rename(columns=rename)
    for c in _ACS_RAW_COLS:
        up[c] = up[f"{c}_acs{BASELINE_YEAR}"]
    df = up
    attrition_log: AttritionLog = []
    n_start = len(df)
    state_mask = (
        pd.Series(True, index=df.index) if ANALYSIS_STATES == "ALL"
        else df["propertyState"].isin(ANALYSIS_STATES)
    )
    df = apply_filter(
        df, state_mask,
        "A", "national coverage (ALL)" if ANALYSIS_STATES == "ALL" else f"propertyState not in "
                                                                        f"{ANALYSIS_STATES}",
        attrition_log,
    )
    core_io.print_attrition_report(attrition_log, n_start, len(df))
    print(f"\n  C20 units: {len(df):,} panel units, {int(df['is_merged'].sum()):,} of them "
          f"merged tract units ({int(df.loc[df['is_merged'], 'n_tracts_2020'].sum()):,} "
          f"2020 tracts); diagnostic only: {int((df['n_policies_y1'] > 0).sum()):,} "
          f"hold a policy in both {y0} and {y1}.")

    # county5 is the unit's county (07b: the county of its 2020 member with the
    # most baseline policies). SINCE D4 THIS IS NOT AN INFERENCE UNIT: the
    # primary H3 analysis treats units as independent (DEPENDENCE_ASSUMPTION),
    # Stage 3 uses HC0 and Stage 1's wild bootstrap is per-observation. county5
    # survives as a DESCRIPTIVE key -- the re-geocoding safeguard, the
    # per-regime county counts reported beside the results, and 10b's
    # geography-based robustness variants all read it.
    df["county5"] = df["county5"].astype(str)
    return df.reset_index(drop=True), attrition_log


# C20: the baseline-snapshot columns of 07b's unit panel that keep this file's
# historical names (suffix _y0 dropped), and the censoring shares that take the
# baseline year as their suffix.
_UNIT_Y0_COLUMNS: tuple[str, ...] = (
    "n_policies", "mean_premium", "median_premium", "mean_coverage",
    "mean_coverage_building", "mean_coverage_ratio", "mean_deductible_building",
    "mean_deductible_combined", "share_contents", "sfha_share", "prefirm_share")
_UNIT_CENSORING_COLUMNS: tuple[str, ...] = (
    "share_at_building_cap", "share_at_min_deductible", "share_at_max_deductible",
    "share_below_mode")


# --- OUTCOMES (CER, CDI, DII) straight from nfip_sfh_analysis.parquet ---

# aggregate_outcome_year moved to sq2_core on 2026-08-02. 11_SQ3_equity.py
# already imported it from here (H6's two risk controls carry the project's
# single SFHA definition), which made an SQ4 stage depend on an SQ2 stage; both
# now call it at its shared address. It is imported back above, so this section's
# call sites in this file are unchanged.


def flag_regeocoding_risk(
    df: pd.DataFrame, cer_threshold: float = REGEOCODE_CER_THRESHOLD,
    offset_ratio: float = REGEOCODE_OFFSET_RATIO,
) -> "pd.Series[bool]":
    """
    Section 3.5 safeguard: flag tracts whose large CER swing is
    plausibly a 2010-vs-2020 census-tract re-geocoding artifact
    (07_acs_nfip_match.py Step D) rather than a genuine market exit -- i.e. |CER| is near 1 AND the
    county's NET policy-count change (summed across all panel tracts in that
    county) is small relative to THIS tract's own absolute swing, meaning
    the county absorbed the swing internally (policies moved tract-to-tract,
    not in/out of the book of business).

    Parameters
    ----------
    df : pd.DataFrame
        Must contain "CER", "n_policies", "n_policies_y1", "county5".

    Returns
    -------
    pd.Series[bool]
        True where the tract is flagged as a re-geocoding risk.
    """
    # net_change is the SIGNED year-over-year policy-count change (later - base),
    # not an absolute value -- the county-net comparison below relies on the sign
    # cancelling across offsetting tract swings, so the name must not read "abs".
    net_change = df["n_policies_y1"] - df["n_policies"]
    county_net = net_change.groupby(df["county5"]).transform("sum")
    near_one = df["CER"].abs() >= cer_threshold
    offset = (county_net.abs() < offset_ratio * net_change.abs()) & (net_change.abs() > 0)
    return (near_one & offset).fillna(False)


# Tolerance on the CER-denominator cross-check below. ZERO, deliberately, and a
# named constant so that stays a decision rather than a bare `> 0`.
#
# Both sides of the comparison are integer COUNTS of the same rows of the same
# parquet, selected by the same predicate: 07_acs_nfip_match.in_force_predicate
# built the n_policies column on df_base, and aggregate_outcome_year() reaches
# the SAME function through sq2_core.in_force_sql(). There is no rounding step, no
# weighting and no re-keying beyond the one both sides share -- the per-code
# counts are summed per unit through 07b's tract_units -- so no legitimate
# difference of any size exists. (Measured on the pre-C20 2023 tract panel,
# 2026-07-29: 0 of 26,309 tracts differed, and 0 failed to join.)
#
# A nonzero value here would mean the two sides are no longer counting the same
# thing, which is exactly the failure this check exists to catch.
CER_DENOMINATOR_TOLERANCE: int = 0


def _assert_cer_denominator_agrees(df: pd.DataFrame, year: int, predicate: str = "",
                                   column: str = "n_policies") -> None:
    """
    CER's counts must be the same number whichever side computes them.

    *column* arrives on the panel from 07b's unit panel (grouped by unit in
    07b's own query); n_policies_basecheck is this stage's fresh per-code
    aggregate of the raw NFIP records (sq2_core, CT-renamed) summed per unit
    through 07b's tract_units map. Same policies, same in-force definition, so
    any difference means the two sides count different units. A unit whose
    fresh sum is missing counts as a divergence.

    The message carries the count, an example unit with both numbers, and the
    counting unit 07 is currently using, so the cause is visible without a
    second run. It raises: a check that only prints is not a safeguard.
    """
    diff = (df[column] - df["n_policies_basecheck"]).abs()
    mismatch = (diff > CER_DENOMINATOR_TOLERANCE) | df["n_policies_basecheck"].isna()
    if not mismatch.any():
        return
    ex = df.loc[mismatch].iloc[0]
    raise RuntimeError(
        f"CER denominator divergence: {int(mismatch.sum()):,} of {len(df):,} units have "
        f"{column} (from the 07b unit panel) != n_policies_basecheck (per-code aggregate "
        f"of {NFIP_ANALYSIS_FILENAME} summed per unit) for {year}, tolerance "
        f"{CER_DENOMINATOR_TOLERANCE}.\n"
        f"    example: unit {ex['unit_id']}  unit panel={ex[column]}  "
        f"per-code sum={ex['n_policies_basecheck']}\n"
        # *predicate* is the one the fresh aggregate was built under, carried
        # back on its attrs. It is NOT re-fetched from 07 here: a second ask
        # would be a read the wrapper's config check has not seen, which
        # tests/test_in_force_single_definition.py forbids for exactly that
        # reason.
        f"    07's counting unit for this run: config.IN_FORCE_MODE = {IN_FORCE_MODE!r}, "
        f"predicate = {predicate or 'not recorded'!r}\n"
        f"    Re-run 07b if unit_panel predates the current NFIP extract or in-force "
        f"definition.")


def _unit_basecheck(df: pd.DataFrame, agg: pd.DataFrame, tu: pd.DataFrame) -> pd.Series:
    """This stage's per-code counts summed per unit through 07b's map, aligned
    to *df*'s unit_id; codes in no unit are left out."""
    code_unit = tu.drop_duplicates("code").set_index("code")["unit_id"]
    u = agg["fips11"].astype(str).map(code_unit)
    per_unit = agg.loc[u.notna(), "n_policies"].groupby(u[u.notna()]).sum()
    return df["unit_id"].map(per_unit)


def _geo_paths(crosswalk_path: str | None,
               ct_relationship_path: str | None) -> tuple[str, str]:
    """Resolve the two Census geography files, defaulting to data/raw/.

    Defaulted rather than required so that assemble_outcomes()'s callers -
    build_analysis_frame() here (main() and 10e_SQ2_slopes.py),
    10b_SQ2_robustness.py, 10d_SQ2_regime_coefficients.py and sq2_hls.py -
    inherit the Connecticut fix without a call-site edit: they all join the same
    panel and hit the same guard. Overridable so the unit tests can hand in a
    synthetic relationship pair."""
    raw = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       RAW_DATA_DIR)
    return (crosswalk_path or os.path.join(raw, CROSSWALK_FILENAME),
            ct_relationship_path or os.path.join(raw, CT_RELATIONSHIP_FILENAME))


# --- CENSORING-CONTROL SHARES (C2.3, 2026-08-20) ---
# The statutory caps and the deductible scale are both BOUNDED, and a tract whose
# policies already sit on a bound can only move one way. Conditioning on the
# baseline-year share that sits there is what stops the threshold picking up the
# composition of the book rather than a response to burden.
#
# Since C20 the three columns are built by 07b (censoring_caps() reads the three
# constants below), per unit from the policy-level source under the SAME in-force
# predicate the outcome aggregates use, so they cannot come from a different
# population than the outcome they control for. Their definitions are the two
# censoring diagnostics', not new ones:
#
#   share_at_building_cap_2023      exact equality at $250,000
#                                   (scripts/sq2_cap_diagnostic.py; caps are
#                                   COMPONENT-WISE per 42 U.S.C. 4013 and are
#                                   never evaluated on the $350,000 sum)
#   share_at_min_deductible_2023    building deductible == $1,250
#   share_at_max_deductible_2023    building deductible == $10,000
#
# THE DEDUCTIBLE FLOOR IS THE EMPIRICAL MODE, NOT A STATUTORY MINIMUM. The NFIP
# Flood Insurance Manual is not in this repository, so the minimum by coverage
# amount and pre-FIRM status cannot be quoted and is NOT reconstructed. $1,250 is
# simply the modal building deductible in the 2023 in-force sample; policies
# BELOW it exist (code 1 = $1,000, ~2.0% of policies), so it is a mode and not a
# bound, and share_below_mode_2023 is carried beside it so that is visible.
# $10,000 is the highest deductible that OCCURS: nfip_universes.DEDUCTIBLE_USD
# also defines
# $15k-$50k, none of which appears on an in-force single-family policy.
CENSORING_BUILDING_CAP_USD: int = nfip_universes.NFIP_MAX_BUILDING_COVERAGE_USD
CENSORING_DED_FLOOR_USD: float = 1_250.0      # empirical mode, NOT a statutory minimum
CENSORING_DED_CEILING_USD: float = 10_000.0   # highest observed, NOT a statutory maximum


def assign_deductible_outcomes(df: pd.DataFrame) -> None:
    """The two deductible outcomes, written onto *df* in place; positive = the
    deductible rose (adverse).

    DII is the BUILDING deductible change (SQ2-DED, 2026-10-17; ==
    10_SQ2_indicators's DII_building), the outcome H2 and H3 conclude on.
    DII_combined is the building + contents deductible change (10_SQ2_indicators's
    Dk), the headline from C1 (b9fa5f9) until SQ2-DED and now the robustness
    outcome of 10b's combined_deductible variant and of its H2 row. Reads the
    baseline and later-year means mean_deductible_{building,combined}[_y1]."""
    df["DII"] = (df["mean_deductible_building_y1"]
                 - df["mean_deductible_building"]) / df["mean_deductible_building"]
    df["DII_combined"] = (df["mean_deductible_combined_y1"]
                          - df["mean_deductible_combined"]) / df["mean_deductible_combined"]


def assemble_outcomes(
    df_base: pd.DataFrame, con: duckdb.DuckDBPyConnection, nfip_path: str,
    crosswalk_path: str | None = None, ct_relationship_path: str | None = None,
) -> tuple[pd.DataFrame, AttritionLog]:
    """
    Build CER (extensive margin, full-exit tracts retained), CDI
    (headline = total building+contents coverage decline, matching 10_SQ2_indicators's
    COVERAGE_SCOPE="total") with its building-only (CDI_building) and
    coverage/replacement-cost-ratio (CDI_ratio) robustness variants, and DII
    (intensive margins, conditional on survival in both years -- selection
    explicitly logged) on top of *df_base*.

    CER's denominator year (OUTCOME_YEARS[0]) is taken to be n_policies
    already on df_base (same definition/source as a fresh aggregate_outcome_year
    call for that year, since BASELINE_YEAR == OUTCOME_YEARS[0]) -- not
    recomputed, but cross-checked. The numerator year (OUTCOME_YEARS[1]) is
    LEFT-JOINED so a tract entirely absent from that year's aggregate (a full
    market exit) gets n_policies_y1=0, CER=1.0 -- not dropped.

    Returns
    -------
    tuple[pd.DataFrame, AttritionLog]
        (df, attrition_log) -- df is df_base with outcome columns added, plus
        a boolean "intensive_margin_sample" column (CDI/DII validity) and a
        boolean "regeocode_flag" column (Section 3.5).
    """
    y0, y1 = OUTCOME_YEARS
    if y0 != BASELINE_YEAR:
        raise ValueError("OUTCOME_YEARS[0] must equal BASELINE_YEAR for this script's CER "
                         "construction")

    # --- C20 treatment A: the unit is the geography --------------------------
    # df_base is 07b's unit panel: every outcome input below (the pooled means of
    # both snapshots) is already on it, built from the unit's pooled policies.
    # What stays here is the cross-check: this stage's own per-code aggregates
    # (sq2_core, Connecticut-renamed) summed per unit through 07b's tract_units
    # map must reproduce the unit panel's counts at BOTH snapshots. The per-code
    # aggregates contribute no column to the panel.
    _xw, _ctrel = _geo_paths(crosswalk_path, ct_relationship_path)
    agg_base, _ct_base = aggregate_outcome_year_ct_harmonised(
        con, nfip_path, y0, True, _xw, _ctrel)
    agg_later, _ct_later = aggregate_outcome_year_ct_harmonised(
        con, nfip_path, y1, False, _xw, _ctrel)
    print(core_geo.format_ct_report(_ct_base, f"NFIP outcome aggregate {y0}"))
    print(core_geo.format_ct_report(_ct_later, f"NFIP outcome aggregate {y1}"))
    tu, _up = _UNITS.read_unit_files(os.path.dirname(nfip_path), (y0, y1))

    df = df_base.copy()
    df["n_policies_basecheck"] = _unit_basecheck(df, agg_base, tu)
    _assert_cer_denominator_agrees(df, y0, agg_base.attrs.get("in_force_predicate", ""))
    df["n_policies_basecheck"] = _unit_basecheck(df, agg_later, tu).fillna(0.0)
    _assert_cer_denominator_agrees(df, y1, agg_later.attrs.get("in_force_predicate", ""),
                                   column="n_policies_y1")
    df = df.drop(columns=["n_policies_basecheck"])

    attrition_log: AttritionLog = []
    n_start = len(df)

    df["CER"] = (df["n_policies"] - df["n_policies_y1"]) / df["n_policies"]
    df["regeocode_flag"] = flag_regeocoding_risk(df)

    # CDI headline = TOTAL (building+contents) coverage decline
    # (10_SQ2_indicators-consistent);
    # CDI_building (building-only) and CDI_ratio (coverage/replacement-cost) are
    # sensitivity variants. All three: positive = coverage fell.
    df["CDI"] = (df["mean_coverage"] - df["mean_coverage_y1"]) / df["mean_coverage"]
    df["CDI_building"] = (df["mean_coverage_building"]
                          - df["mean_coverage_building_y1"]) / df["mean_coverage_building"]
    df["CDI_ratio"] = (df["mean_coverage_ratio"]
                       - df["mean_coverage_ratio_y1"]) / df["mean_coverage_ratio"]
    assign_deductible_outcomes(df)
    # CTU (contents take-up change) = share_contents_y0 - share_contents_y1; positive =
    # contents take-up fell. Intensive-margin only (share_contents_y1 is undefined for
    # full-exit tracts, so CTU is NaN there and excluded from the H2 CTU test).
    df["CTU"] = df["share_contents"] - df["share_contents_y1"]
    df["intensive_margin_sample"] = df["n_policies_y1"] > 0
    df.loc[~df["intensive_margin_sample"],
           ["CDI", "CDI_building", "CDI_ratio", "DII", "DII_combined", "CTU"]] = np.nan

    # --- CENSORING-CONTROL SHARES (C2.3) --------------------------------
    # BASELINE YEAR ONLY, and deliberately: a control measured in the outcome
    # year would be measured after the change it is meant to condition on.
    # Merged with an explicit collision guard because fiar_tract already
    # carries columns of its own and a silent _x/_y suffix on a control would
    # be read by nothing and noticed by no one.
    # C20: the censoring shares arrive with the unit panel (07b pools the same
    # indicators over the unit's baseline policies, with this file's constants).
    _missing = int(df[f"share_at_building_cap_{y0}"].isna().sum())
    print(f"\n  Censoring shares ({y0}): merged for {len(df) - _missing:,} of "
          f"{len(df):,} panel tracts ({_missing} missing). Floor "
          f"${CENSORING_DED_FLOOR_USD:,.0f} is the EMPIRICAL MODE, not a "
          f"statutory minimum; ceiling ${CENSORING_DED_CEILING_USD:,.0f} is the "
          f"highest observed.")

    # Logging-only call: CER needs the FULL (unfiltered) df returned below --
    # full-exit tracts must stay in the CER sample.
    # CDI/DII are filtered later by the caller via the "intensive_margin_
    # sample" boolean column instead; this call's only purpose is to put
    # that selection into the audit-trail attrition log, so its filtered
    # return value is intentionally discarded, not assigned back to df.
    apply_filter(
        df, df["intensive_margin_sample"],
        "C", "no in-force policies in the later year (CDI/DII intensive-margin selection)",
        attrition_log,
    )
    print(f"\n  Intensive-margin selection (Section 3.2 honesty note): "
          f"{int(df['intensive_margin_sample'].sum()):,} "
          f"of {n_start:,} CER-sample tracts have >= 1 in-force policy in {y1}; full-exit tracts "
          f"(n={int((~df['intensive_margin_sample']).sum()):,}) are retained in CER but "
          f"necessarily "
          f"absent from CDI/DII. CDI/DII additionally require >= {MIN_POLICIES_BOTH_YEARS} "
          f"policies in BOTH {OUTCOME_YEARS[0]} and {y1} (apply_outcome_base_filters, "
          f"logged per outcome as S2/S3).")

    # REPORTING ONLY. regeocode_flag is COMPUTED here and FILTERS NOTHING in this
    # script: no stage reads it to drop a tract, and the CER estimation sample
    # contains every flagged tract. The wording below used to claim the flagged
    # tracts had been dropped from a CER sub-sample that this file does not
    # build -- a reader checking n_tracts against that claim would find the
    # flagged tracts still present (corrected 2026-08-20).
    n_flagged = int(df["regeocode_flag"].sum())
    print(f"\n  Re-geocoding safeguard (Section 3.5): {n_flagged:,} of {n_start:,} tracts FLAGGED "
          f"(|CER|>={REGEOCODE_CER_THRESHOLD} with a county-level offsetting swing). "
          f"The flag is DESCRIPTIVE: it filters nothing here, and every flagged tract "
          f"stays in the CER estimation sample.")

    df["sfha_share"] = df["sfha_share"].astype(float)
    df["prefirm_share"] = df["prefirm_share"].astype(float)
    return df, attrition_log


# --- CONTROLS (homeownership, poverty; SFHA/pre-FIRM already merged above) ---

def build_controls(df: pd.DataFrame, proc_dir: str) -> pd.DataFrame:
    """
    Merge homeownership rate (B25003) and poverty share (B17001) from
    acs_analysis_{BASELINE_YEAR}.parquet -- these are NOT present in
    fiar_tract_{year}.parquet (verified against the schema: only B19013/
    B19001 columns are carried there), so they are loaded separately here.
    SFHA share and pre-FIRM share were already merged onto *df* in
    assemble_outcomes() (they come from the same NFIP aggregate query).

    Parameters
    ----------
    df : pd.DataFrame
        Output of assemble_outcomes().
    proc_dir : str

    Returns
    -------
    pd.DataFrame
        *df* with homeownership_rate and poverty_rate columns added.
    """
    # C20: the four ACS counts are the unit's sums over its 2020 members
    # (07b, ACS {BASELINE_YEAR}); build_base_panel put them on the panel under
    # their ACS names. Rates are recomputed from the sums, never averaged.
    df["homeownership_rate"] = df["owner_occupied"] / df["tenure_total"]
    df["poverty_rate"] = df["below_poverty"] / df["poverty_total"]

    _report_control_exclusions(df)
    return df


# ACS raw columns that a control filter's exclusions are diagnosed against. A
# left-merged tract that never matched the ACS extract has ALL of these NaN
# (a join miss); a matched-but-suppressed tract has the row but a NaN value.
_ACS_RAW_COLS: list[str] = ["tenure_total", "owner_occupied", "poverty_total", "below_poverty"]


def _report_control_exclusions(df: pd.DataFrame) -> dict[str, Any]:
    """
    Evidence-based decomposition of the tracts a later per-outcome
    drop_incomplete() will exclude for a missing control -- by MISSING VARIABLE
    and by MECHANISM (Item 1). In this run all missing controls are ACS JOIN
    MISSES (no member tract of the unit in the baseline ACS tenure/poverty extract), a
    tract-universe/vintage mismatch, NOT value suppression. Prints the
    breakdown and returns it (for tests / machine-readable reuse).
    """
    n = len(df)
    finite = np.isfinite(df[CONTROL_COLS].to_numpy(dtype=float))
    missing_any = ~finite.all(axis=1)
    per_var = {c: int((~np.isfinite(df[c].to_numpy(dtype=float))).sum()) for c in CONTROL_COLS}
    # ACS-derived controls (homeownership, poverty) vs NFIP-derived (sfha, prefirm)
    acs_absent = df[_ACS_RAW_COLS].isna().all(axis=1).to_numpy()   # never matched the ACS extract
    acs_ctrl_missing = (~np.isfinite(df["homeownership_rate"].to_numpy(dtype=float))
                        | ~np.isfinite(df["poverty_rate"].to_numpy(dtype=float)))
    join_miss = int((acs_ctrl_missing & acs_absent).sum())
    present_but_missing = int((acs_ctrl_missing & ~acs_absent).sum())
    out = {
        "n_tracts": n, "n_missing_any_control": int(missing_any.sum()),
        "per_variable_missing": per_var,
        "acs_control_missing": int(acs_ctrl_missing.sum()),
        "acs_join_miss": join_miss,
        "acs_present_but_missing": present_but_missing,
    }
    if out["n_missing_any_control"]:
        print(f"  Control completeness: {out['n_missing_any_control']:,} of {n:,} tracts miss >=1 "
              f"control (excluded by the per-outcome drop_incomplete, not here). By variable:")
        for c in CONTROL_COLS:
            src = ("ACS B25003/B17001" if c in ("homeownership_rate", "poverty_rate")
                   else "NFIP baseline aggregate")
            print(f"     {c:20s} missing: {per_var[c]:>6,}   ({src})")
        print(f"     ACS-control missing = {out['acs_control_missing']:,} tracts: "
              f"{join_miss:,} are ACS JOIN MISSES (no member tract in the {BASELINE_YEAR} ACS "
              f"tenure/poverty extract), {present_but_missing:,} are present-but-suppressed / "
              f"zero-denominator.")
        if join_miss and not present_but_missing:
            print("     -> ALL are join misses: tracts in the FIAR panel (income rescued by "
                  "07_acs_nfip_match's crosswalk) but absent from the ACS tract universe -- a "
                  "VINTAGE/"
                  "UNIVERSE mismatch, NOT value suppression.")
    return out


def drop_incomplete(df: pd.DataFrame, cols: list[str], label: str,
                    attrition_log: AttritionLog) -> pd.DataFrame:
    """Drop rows with any NaN among *cols*, logged under filter id *label*.

    *df* is the frame, *cols* the columns that must be finite, *label* the
    filter id, *attrition_log* is extended in place. Returns the kept rows."""
    mask = df[cols].notna().all(axis=1) & np.isfinite(df[cols].to_numpy(dtype=float)).all(axis=1)
    return apply_filter(df, mask, label, f"missing/non-finite value in {cols}", attrition_log)


def write_pair_eligibility_delta(proc_dir: str, results_dir: str,
                                 primary_panel: "str | None" = None) -> str | None:
    """How this pass's eligible UNIT set differs from the primary's (PASS-1, R2).

    RULED (author, 2026-09-30; was D-H). Eligibility is PASS-SPECIFIC: a unit
    is in a pair's panel when it holds >= MIN_POLICIES_PER_TRACT policies in y0
    or y1 of THAT pair and has a finite unit FIAR (07b's in_fiar_panel). So the
    [2024, 2025] pass's set need not equal the primary [2023, 2024] set even
    where both describe 2024. This table sizes the difference instead of
    arguing it: units in the primary panel, in the pass panel, in both, in one
    only, compared on unit_id (ruling 5), nationally and per state. The policy
    columns count the one year the two pairs share, from each panel's own
    column for that year, so a one-side-only count has a size.

    The two panels are 07b's unit_panel files: the primary one from the
    primary tree (read-only; *primary_panel* overrides the path, for tests),
    the pass's from *proc_dir*. A missing file is a
    NOT COMPARABLE row, never an absent table. Under the primary run there is
    nothing to compare and the function returns None.

    Returns the path written, or None.
    """
    ctx = core_io.run_context()
    if ctx.is_primary:
        return None

    import pandas as pd  # local: see 10's header

    primary_years = tuple(sorted(core_io.primary_years()))
    pass_years = tuple(sorted(OUTCOME_YEARS))
    shared = sorted(set(pass_years) & set(primary_years))
    here = os.path.join(proc_dir, _UNITS.UNIT_PANEL_TMPL.format(
        pair=_UNITS.pair_label(pass_years)))
    there = primary_panel or _UNITS.unit_panel_path(ctx.repo_root, primary_years)

    def _load(path: str, years: tuple) -> "pd.DataFrame":
        cols = ["unit_id", "state_fips", "is_merged", "in_fiar_panel"]
        pol = {y: f"n_policies_y{i}" for i, y in enumerate(years)}
        df = pd.read_parquet(path, columns=cols + [pol[y] for y in shared])
        df = df[df["in_fiar_panel"].astype(bool)].copy()
        df["unit_id"] = df["unit_id"].astype(str)
        df["state_fips"] = df["state_fips"].astype(str).str.zfill(2)
        df["is_merged"] = df["is_merged"].astype(bool)
        df["_pol"] = sum(df[pol[y]].fillna(0) for y in shared) if shared else 0
        return df.set_index("unit_id")

    def _row(scope: str, state: str, a: "pd.DataFrame | None",
             b: "pd.DataFrame | None", reason: str = "") -> dict[str, object]:
        row: dict[str, object] = {"scope": scope, "state_fips": state,
                                  "status": "NOT COMPARABLE" if reason else "COMPARED",
                                  "reason": reason}
        if a is None or b is None:
            return row
        sa, sb = set(a.index), set(b.index)
        both, p_only, q_only = sa & sb, sb - sa, sa - sb
        row.update({
            "n_primary": len(sb), "n_pass": len(sa), "n_both": len(both),
            "n_primary_only": len(p_only), "n_pass_only": len(q_only),
            "n_merged_primary": int(b["is_merged"].sum()),
            "n_merged_pass": int(a["is_merged"].sum()),
            "shared_year": ",".join(str(y) for y in shared),
            "policies_primary": int(b["_pol"].sum()),
            "policies_pass": int(a["_pol"].sum()),
            "policies_primary_only": int(b.loc[sorted(p_only), "_pol"].sum()),
            "policies_pass_only": int(a.loc[sorted(q_only), "_pol"].sum()),
        })
        return row

    missing = [(p, who) for p, who in ((here, "this pass"), (there, "the primary tree"))
               if not os.path.exists(p)]
    if missing:
        rows = [_row("national", "", None, None,
                     "; ".join(f"{who} has no such file: {os.path.basename(p)}"
                               for p, who in missing))]
    else:
        a, b = _load(here, pass_years), _load(there, primary_years)
        rows = [_row("national", "", a, b)]
        for st in sorted(set(a["state_fips"]) | set(b["state_fips"])):
            rows.append(_row("state", st, a[a["state_fips"] == st],
                             b[b["state_fips"] == st]))

    df = pd.DataFrame(rows)
    df.insert(0, "pass_role", ctx.pass_role)
    df.insert(1, "pair", ctx.pair)
    df["compared_on"] = "unit_id"
    df["eligibility_rule"] = "pass_specific"
    df["decision_status"] = (f"RULED (PASS-1 R2, 2026-09-30): pass-specific eligibility, "
                             f">=10 policies in {pass_years[0]} or {pass_years[-1]} and a "
                             f"finite unit {GL.label('FIAR', False)}")
    os.makedirs(results_dir, exist_ok=True)
    path = os.path.join(results_dir, PAIR_ELIGIBILITY_DELTA_FILENAME)
    core_io.assert_not_primary_tree(path, ctx)
    df.to_csv(path, index=False, lineterminator="\n")
    return path


def apply_outcome_base_filters(
    df: pd.DataFrame, outcome: str, attrition_log: AttritionLog,
) -> pd.DataFrame:
    """
    THE outcome-sample rule, applied BEFORE the control-variable filter.

    ONE definition for both consumers: the primary (prepare_outcome_sample) and
    the robustness battery (10b_SQ2_robustness._variant_estimate). The battery
    used to build its own sample with `df[df["intensive_margin_sample"]]`, so a
    change on one side silently stopped the two being comparable -- which is
    what the CDI/DII floor below would otherwise have done.

    CER (extensive margin) keeps EVERY row, including the full-exit tracts with
    n_policies_y1 == 0 that carry CER = 1.

    Every other outcome is an intensive-margin ratio of per-policy means and
    takes three conditions: a later-year policy at all (S1), at least
    MIN_POLICIES_BOTH_YEARS of them (S2), and at least that many in the BASELINE
    year too (S3) -- so NEITHER per-policy mean the ratio is built on rests on a
    sample the tract's baseline regression weight is misrepresenting. The branch
    is on the literal outcome name "CER" rather than on a margin flag because the
    battery passes variant columns (CDI_building, DII_combined), all of which are
    intensive-margin.

    The baseline leg (S3) is preregistration entry 2
    (docs/preregistration_sq2.md §2), added 2026-07-29. Its predicate is
    n_policies -- the SAME column main() assigns to df["weight"], so the floor and
    the regression weight cannot come to disagree about what the baseline count is.

    Every filter goes through apply_filter(), so each lands in *attrition_log*
    under its own id and the counts are auditable per outcome; the two floor legs
    additionally report the WEIGHT each removes, which the tract counts alone do
    not show (a thin tract and a heavy one cost the same one row).

    This is the ONE place either floor is applied. 10b_SQ2_robustness._variant_sample
    calls this function rather than restating the rule, so the battery and the
    primary cannot describe different samples.

    *df* is the analysis frame, *outcome* the outcome name, *attrition_log* is
    extended in place. Returns every row for CER, the rows passing S1-S3
    otherwise.
    """
    if outcome == "CER":
        return df
    base = apply_filter(
        df, df["intensive_margin_sample"], f"H3-{outcome}-S1",
        f"no in-force policy in {OUTCOME_YEARS[1]} (intensive-margin selection)",
        attrition_log)
    later = apply_filter(
        base, base["n_policies_y1"] >= MIN_POLICIES_BOTH_YEARS, f"H3-{outcome}-S2",
        f"fewer than {MIN_POLICIES_BOTH_YEARS} in-force policies in {OUTCOME_YEARS[1]}",
        attrition_log)
    both = apply_filter(
        later, later["n_policies"] >= MIN_POLICIES_BOTH_YEARS, f"H3-{outcome}-S3",
        f"fewer than {MIN_POLICIES_BOTH_YEARS} in-force policies in {OUTCOME_YEARS[0]}",
        attrition_log)
    _print_floor_weight(outcome, base, later, both)
    return both


def _print_floor_weight(
    outcome: str, before: pd.DataFrame, after_later: pd.DataFrame, after_both: pd.DataFrame,
) -> None:
    """Weight removed by each leg of the CDI/DII floor, printed beside
    apply_filter()'s tract counts.

    Reporting only -- it filters nothing and returns nothing. The weight is
    n_policies, the baseline count that IS the regression weight, so these lines
    say how much of the estimator's total weight each leg actually removed. Tract
    counts cannot answer that: the tracts a floor removes are by construction the
    thin ones, so a leg that looks large in rows can be small in weight."""
    w_before = float(before["n_policies"].sum())
    w_later = float(after_later["n_policies"].sum())
    w_both = float(after_both["n_policies"].sum())
    if w_before <= 0:
        return
    for leg, year, removed in ((f"H3-{outcome}-S2", OUTCOME_YEARS[1], w_before - w_later),
                               (f"H3-{outcome}-S3", OUTCOME_YEARS[0], w_later - w_both)):
        print(f"  weight {leg:<12} | floor on {year} "
              f"removed {removed:>12,.0f} of {w_before:>12,.0f} ({100 * removed / w_before:.4f}%)")


def prepare_outcome_sample(
    df: pd.DataFrame, outcome: str, q_col: str,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Outcome-specific analysis sample (Section 5). CER starts from the extensive
    margin (full-exit tracts included); CDI/DII start from survivors carrying at
    least MIN_POLICIES_BOTH_YEARS policies in BOTH years -- BEFORE dropping rows
    with a missing outcome or FIAR. Both rules come from
    apply_outcome_base_filters(), which 10b uses too. The two margins are DIFFERENT
    constructions; whether the full-exit tracts actually survive into the CER
    estimation sample is a data fact reported at runtime, not asserted here.

    THE FILTER NAMES ONLY WHAT THE MODEL USES. The primary model is bivariate,
    so a tract is dropped for a missing outcome or a missing FIAR and for nothing
    else -- in particular NOT for a missing control, which no longer enters the
    regression. Each with-controls variant in 10b_SQ2_robustness.py applies its
    own completeness filter over the controls it actually uses, so every
    specification is estimated on exactly the tracts it can use.

    Returns (sub, meta) where meta carries the realised counts:
      n_before_completeness_filter -- rows entering drop_incomplete()
      n_full_exit_retained    -- rows with intensive_margin_sample == False that
                                 SURVIVE into the final estimation sample (0 for
                                 CDI/DII by construction; the CER extensive-margin
                                 contribution otherwise)."""
    log: AttritionLog = []
    base = apply_outcome_base_filters(df, outcome, log).copy()
    n_before = len(base)
    sub = drop_incomplete(base, [outcome, q_col], f"H3-{outcome}", log)
    n_full_exit_retained = int((~sub["intensive_margin_sample"].to_numpy(dtype=bool)).sum())
    meta = {"n_before_completeness_filter": int(n_before),
            "n_full_exit_retained": n_full_exit_retained}
    return sub, meta


def controls_for(outcome: str, specification: str) -> list[str]:
    """The control set for one (outcome, specification) cell.

    SPEC_BIVARIATE is always the empty set -- that is what makes it the
    comparison every outcome shares.

    SPEC_CENSORING takes the outcome's OWN censoring control where it has one
    (CDI, DII) and the COMPARISON control where it does not (CER). Without the
    fallback CER's two specifications would be the same estimation reported
    twice, which reads as a robustness check and is not one.
    """
    if specification == SPEC_BIVARIATE:
        return []
    if specification != SPEC_CENSORING:
        raise ValueError(f"unknown specification {specification!r}")
    own = CENSORING_CONTROLS.get(outcome, [])
    return list(own) if own else list(COMPARISON_CONTROLS.get(outcome, []))


def prepare_cell_sample(
    df: pd.DataFrame, outcome: str, q_col: str, controls: list[str],
) -> tuple[pd.DataFrame, dict[str, int]]:
    """prepare_outcome_sample(), then drop rows missing a control THIS cell uses.

    THE FILTER NAMES ONLY WHAT THE MODEL USES -- the same rule the bivariate
    primary follows. A controlled cell is therefore estimated on its own
    tracts, and a bivariate cell is NOT thinned by a control it does not
    contain. Where the two differ, the row's n says so.

    *df* is the analysis frame, *outcome* the outcome, *q_col* the threshold
    variable's column and *controls* the cell's controls (empty for a bivariate
    cell). Returns (sample, prepare_outcome_sample's meta: the realised counts).
    """
    sub, meta = prepare_outcome_sample(df, outcome, q_col)
    if controls:
        log: AttritionLog = []
        sub = drop_incomplete(sub, list(controls), f"H3-{outcome}-CTRL", log)
    return sub, meta


def build_analysis_frame(proc_dir: str, nfip_path: str,
                         announce: bool = True) -> pd.DataFrame:
    """The national tract frame every H3 cell is sampled from: the base panel,
    the three outcomes and the censoring controls, plus the `weight` and
    `cluster` columns the estimators read.

    ONE definition (CL-1 B4, 2026-09-16) for main() and 10e_SQ2_slopes.py, which
    each carried their own copy of this block (10b and 10d still build the panel
    from build_base_panel/assemble_outcomes directly); 10e's Scope A pins its refits against
    10's committed panels, so the two copies had to stay identical by hand.
    *announce* prints the three section banners main() has always printed; 10e
    prints its own single banner and passes False.

    *proc_dir* is the run's data/processed, *nfip_path* the NFIP analysis file.
    Returns one row per unit.
    """
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='3GB'")
        con.execute("SET threads=2")
        if announce:
            print(f"\n{'=' * 70}\nBase panel (national, baseline {BASELINE_YEAR})\n{'=' * 70}")
        df_base, _ = build_base_panel(proc_dir)
        if announce:
            print(f"\n{'=' * 70}\nOutcomes (CER/CDI/DII)\n{'=' * 70}")
        df, _ = assemble_outcomes(df_base, con, nfip_path)
        if announce:
            print(f"\n{'=' * 70}\nControls\n{'=' * 70}")
        df = build_controls(df, proc_dir)
    finally:
        con.close()

    df["weight"] = df["n_policies"].astype(float)
    df["cluster"] = df["county5"]
    return df

# #####################################################################
# 3  ESTIMATION CORE (design, grid, concentration, existence test, eta^2, LR set)
# #####################################################################


# =============================================================
# HANSEN CORE — the (2000)/(1996) concentration estimator
# -------------------------------------------------------------
# The brief's "Step D" (its Sections 4.4-4.5); see the crosswalk in the module
# docstring. Deliberately not lettered here: the letter once collided with
# main()'s own stage D, which is run_h3_analysis().
#
# The estimation machinery of the five stages. What lives HERE:
#   STAGE 1   _existence_prepare, _sup_lm_het, existence_test    (Family 1)
#   STAGE 2a  estimate_threshold           tau_hat = argmin SSE(gamma)
#   STAGE 2b  estimate_eta_hat_sq          Hansen's quadratic nuisance scale
#             lr_sequence_and_ci           the LR confidence SET (no family:
#             accepted_set_components      it locates, it does not test)
#   STAGE 3   hc0_vcov                     White HC0 covariance at tau_hat
#
# Stages 3, 4A and 4B are ASSEMBLED by regime_relationship() under H3 ANALYTICAL
# CORE below, beside the verdict logic they feed. No bootstrap appears in Stage 2,
# 3, 4A or 4B: the only resampling in the primary H3 analysis is Stage 1's wild
# bootstrap for the sup-LM null distribution.
#
# Sub-banners below mark which functions serve which test.
# =============================================================

class ThresholdSampleTooThin(ValueError):
    """
    Raised when a subsample cannot support the model on the requested grid
    (in practice: the trimmed grid comes out empty). This is a REPORTABLE data
    limitation, distinct from a genuine coding error that also happens to raise
    ValueError -- the per-scope loops catch only this type, so a real bug
    propagates instead of masquerading as "scope too thin".
    A singular regime OLS surfaces as np.linalg.LinAlgError and is caught
    alongside it at those same call sites.
    """


def _null_design(q: np.ndarray, X: np.ndarray) -> np.ndarray:
    """
    Design matrix of the NO-THRESHOLD model y = alpha + beta*q + X'g + e:
    the columns [1, q, X], or [1, q] when no controls are passed. The
    threshold variable q is itself a regressor here -- Hansen's convention,
    and this project's throughout (see the header's deviation table).
    """
    ones = np.ones_like(q)
    return np.column_stack([ones, q, X]) if X.size else np.column_stack([ones, q])


def _design_matrix(q: np.ndarray, X: np.ndarray, gamma: float,
                   x_names: list[str] | None = None) -> tuple[np.ndarray, list[str]]:
    """
    Build the regime-switching design matrix at threshold *gamma*, plus the
    matching coefficient names.

    FULLY SWITCHING -- Hansen's own specification, and the only one this
    project implements: EVERY coefficient differs across the regimes. The
    columns are [d1, d2, d1*q, d2*q] followed by [d1*X, d2*X], which is
    algebraically his two independent per-regime fits written as one stacked
    design (see the header's THEORY section).

    X may have zero columns. In the BIVARIATE specification it does, and the
    design reduces to the four switching columns. Since C2 (2026-08-20) the
    CENSORING-CONTROLS specification passes its controls through this same
    function -- one column for CDI, two for DII -- and for CDI and DII that cell
    is the thesis primary (D-E). The Hansen replication passes his three growth
    regressors through it as well. (Until CL-1 B3 this paragraph said the
    thesis model was bivariate and that controls entered only in 10b; neither
    has been true since C2, and no 10b variant carries controls.)
    """
    # PROVENANCE: Hansen thr_est.R L146-157, growth.R L72 — generalised to an
    # arbitrary control block X (his growth.R hard-codes its three regressors).
    # NOT generalised to weights: since D4 every observation enters with w_i = 1.
    # Two complementary indicators computed directly (not d2=1-d1) -- q is
    # always finite here (validated upstream by drop_incomplete()), so
    # <=/> exactly partition every row; this also sidesteps a numpy-stub
    # typing gap pyright has for "float - ndarray" (vs. the well-typed
    # "ndarray <comparison>", used for both indicators here).
    d1 = (q <= gamma).astype(float)
    d2 = (q > gamma).astype(float)
    # NAMES ARE PASSED IN, NOT GUESSED (C2.3, 2026-08-20). This used to read
    #     CONTROL_COLS if X.shape[1] == len(CONTROL_COLS) else x0..xk
    # which labels ANY four-column control block with CONTROL_COLS' names.
    # Since C2.3 the censoring control sets have 1 (CDI) and 2 (DII) columns,
    # so the heuristic would have silently mislabelled a future four-control
    # design. A caller that has the names passes them; one that does not gets
    # positional labels, and neither can be mistaken for the other.
    if x_names is None:
        x_names = [f"x{i}" for i in range(X.shape[1])]
    elif len(x_names) != X.shape[1]:
        raise ValueError(
            f"x_names has {len(x_names)} entries for a design with "
            f"{X.shape[1]} control column(s): {x_names}")
    Zmat = np.column_stack([d1, d2, d1 * q, d2 * q])
    names = ["alpha1", "alpha2", "beta1", "beta2"]
    if X.size:
        Zmat = np.column_stack([Zmat, d1[:, None] * X, d2[:, None] * X])
        names = names + [f"{c}_1" for c in x_names] + [f"{c}_2" for c in x_names]
    return Zmat, names


def _regime_difference(q: np.ndarray, X: np.ndarray, coef: np.ndarray) -> np.ndarray:
    """
    How far apart the two regime lines sit AT each observation i: the fitted
    value i would receive in the low regime minus the one it would receive in
    the high regime, x_i'(theta1 - theta2). This is Hansen's
    x %*% (beta1-beta2) (thr_est.R L185).

    WHY IT IS NEEDED. estimate_eta_hat_sq() is the only caller. Hansen's
    heteroskedasticity-robust scale for the LR confidence region is a ratio of
    two quadratic forms in the coefficient-change vector (theta1 - theta2),
    which is why the formula needs x'(theta1-theta2) per observation rather
    than the coefficients themselves. It weighs noise against how hard the
    regime switch actually bites: where the two lines are far apart, tau is
    sharply identified and the LR interval comes out narrow. The sign does not
    matter downstream -- r1 squares this.

    HOW IT IS COMPUTED. He subtracts the coefficient vectors of his two
    per-regime fits directly. This file fits ONE stacked design instead, so
    the same *coef* is evaluated on _design_matrix twice:
        gamma=+inf  ->  d1=1 throughout: every observation in the low regime
        gamma=-inf  ->  d2=1 throughout: every observation in the high regime
    and the two fitted-value vectors are differenced. The model is linear in
    its parameters, so Z1 @ coef - Z2 @ coef IS (Z1 - Z2) @ coef, i.e.
    x'(theta1-theta2) exactly -- an identity, not an approximation, and
    numerically the same quantity his line computes.

    Routing through _design_matrix instead of indexing into *coef* by hand
    keeps the column order in ONE place, and keeps this correct whether X has
    zero columns (the primary bivariate model) or several (the robustness
    variants and the Hansen replication). A hand-built contrast would have to
    know that order a second time, and getting it wrong raises nothing: it
    would quietly rescale eta_hat^2, and with it the width of the LR interval.
    """
    # PROVENANCE: Hansen thr_est.R L185 — generalised; see the header's deviation table.
    Z1, _ = _design_matrix(q, X, float("inf"))
    Z2, _ = _design_matrix(q, X, float("-inf"))
    return Z1 @ coef - Z2 @ coef


def fit_regime_ols(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, gamma: float,
    x_names: list[str] | None = None,
) -> dict[str, Any]:
    """
    Fit the two-regime model at threshold *gamma* by ORDINARY least squares --
    one census tract, one observation, equal weight (closed-form normal
    equations, not lstsq/SVD, for speed: this is called inside the grid search
    and the existence-test bootstrap, so it runs O(grid_size x n_boot) times).

    Regime 1 (q <= gamma): y = alpha1 + beta1*q + X'g1 + e
    Regime 2 (q >  gamma): y = alpha2 + beta2*q + X'g2 + e
    Fully switching throughout, so the two regimes share no coefficient; with
    the primary model's empty X the g terms are simply absent.

    EQUAL WEIGHTS ARE THE ESTIMAND, not a simplification (D4). The unit of
    analysis is the tract: FIAR, CER, CDI and DII are each built FROM that
    tract's own policies and then enter here once. A policy-count weight would
    ask a different question -- how the average POLICY's neighbourhood behaves --
    and n_policies has no role in this regression. It is still used to BUILD
    CER, to enforce the minimum-policy sample rules and for descriptive
    reporting; it simply never reaches the objective. This function is now
    Hansen's own algebra (thr_est.R L102-106, L146-176), which is unweighted.

    Returns
    -------
    dict with keys: coef (np.ndarray), names (list[str]), Z (design matrix),
    fitted, resid, sse (= sum resid_i^2), d (regime-1 mask).

    """
    # PROVENANCE: Hansen thr_est.R L146-176 — implemented as published (unweighted OLS).
    Z, names = _design_matrix(q, X, gamma, x_names)
    coef = np.linalg.solve(Z.T @ Z, Z.T @ y)
    fitted = Z @ coef
    resid = y - fitted
    sse = float(resid @ resid)
    d = (q <= gamma).astype(float)
    return {"coef": coef, "names": names, "Z": Z, "fitted": fitted,
            "resid": resid, "sse": sse, "d": d}


def fit_null_model(y: np.ndarray, q: np.ndarray, X: np.ndarray) -> dict[str, Any]:
    """Fit the no-threshold null model y = alpha + beta*q + X'g + e by OLS.

    *y* is the outcome, *q* the threshold variable and *X* the controls (no
    columns for a bivariate fit). Returns {coef, Z, fitted, resid, sse}, Z being
    the null design."""
    # PROVENANCE: Hansen thr_est.R L102-106 — implemented as published (unweighted OLS).
    Z = _null_design(q, X)
    coef = np.linalg.solve(Z.T @ Z, Z.T @ y)
    fitted = Z @ coef
    resid = y - fitted
    return {"coef": coef, "Z": Z, "fitted": fitted, "resid": resid,
            "sse": float(resid @ resid)}


def low_regime_counts(q: np.ndarray, candidates: np.ndarray) -> np.ndarray:
    """#{i : q_i <= gamma} for each gamma in *candidates* -- Hansen's `cqq`.

    He builds it as cumsum over the tie multiplicities of the sorted unique
    values (thr_test.R L86-87, thr_het.R L108-109); a right-side searchsorted on
    the sorted q is the same number in one vectorised call. It counts under the
    EXACT split rule the estimator uses, `q <= gamma`, which is what makes the
    trim, the regime floor and the regime sizes all refer to the same partition.
    """
    return np.searchsorted(np.sort(q), candidates, side="right")


def build_threshold_grid(
    q: np.ndarray,
    max_points: int | None, min_regime_frac: float,
) -> np.ndarray:
    """
    Candidate thresholds: THE PIPELINE RULE. Observed values, admissible by a
    REGIME-SIZE FLOOR. No quantile trim.

    WHERE THE CANDIDATE SET COMES FROM. thr_test.R (L83-91) and thr_het.R
    (L105-113) are byte-identical on this point:

        qs  <- unique(q)                              # observed values only
        for (r in 1:qn) qq[r] <- colSums(q==qs[r])    # tie multiplicities
        cqq <- cumsum(qq)                             # COUNT of obs with q <= qs[r]
        sq  <- (cqq >= floor(n*trim_per)) * (cqq <= floor(n*(1-trim_per)))
        qs  <- qs[sq>0]

    and thr_est.R (L113, L136) searches the same `unique(q)` under a
    parameter-count guard instead of a percentage trim. Three properties of his
    CANDIDATE SET follow, and this function reproduces all three:

      1. EVERY CANDIDATE IS AN OBSERVED VALUE. SSE(gamma) is a STEP function --
         it changes only when the partition changes, and the partition changes
         only at observed values. An interpolated gamma between two observed
         values induces exactly the same split as the lower of the two, so it
         adds a duplicate column to the search while reporting a threshold no
         tract sits at. This is why the grid must not be built from quantile
         VALUES: an interpolating quantile rule (numpy's default, or the Hazen
         rule the project uses elsewhere for reporting) returns numbers that are
         generally not observed.
      2. ADMISSIBILITY IS A COUNT, under the exact `q <= gamma` split rule --
         his cqq, computed here by low_regime_counts().
      3. TIES CANNOT BE SPLIT. All observations sharing a value share one
         candidate and land on the same side of it, in his code and here,
         because the candidate set is the unique values and the rule is `<=`.

    WHAT THIS PROJECT REPLACES, AND WHY (D-B, 2026-08-20)
    ------------------------------------------------------
    His ADMISSIBILITY rule -- the symmetric quantile trim above -- is replaced
    by a regime-size floor: every candidate must leave at least
    *min_regime_frac* of the tracts on EACH side. The two rules answer different
    questions. A trim asks "is this candidate far enough from the ends of the q
    distribution?"; a floor asks "does each regime have enough observations to
    estimate a line?". Only the second is a statement about whether the model is
    estimable, and the second is what the estimator actually needs.

    THE MEASUREMENT THAT FORCED IT. Under the retired TRIM_FRACTION = 0.15 the
    primary grid ended at q = 0.0167, and the global minimum of SSE(gamma) lay
    OUTSIDE it for all three outcomes -- so tau_hat was the argmin of a
    TRUNCATED objective, and every stage conditioning on tau_hat (Stage 3
    regimes, Stage 4A slope test, Stage 5 verdict) inherited that truncation.
    Measured 2026-08-20 by src/sq2_trim_diagnostic.py
    (output/tables/sq2/diagnostics/trim/sq2_trim_local_minima.csv):

        CDI  a local minimum at gamma = 0.018955 with LR 0.093 against
             tau_hat's 4.155 -- deeper, and statistically indistinguishable
             from tau_hat, but excluded by the 15% window;
        CDI  the accepted LR set's upper outer bound sat exactly ON the grid
             edge, which is what a truncated set looks like;
        DII  its global minimum, gamma = 0.018654, likewise excluded.

    WHY THE FLOOR IS STILL A REAL RESTRICTION. It is not "no rule". At
    MIN_REGIME_FRAC = 0.05 it still excludes CER's growth tail: CER's global
    SSE minimum sits at gamma = 0.033509, which leaves 329 of 25,505 tracts
    (1.29%) in the upper regime -- far too few to fit a line, and exactly the
    kind of candidate an admissibility rule exists to reject.

    max_points is a COMPUTATIONAL CAP, and `None` means there is none. Hansen
    never caps: he searches every unique value, and so does the POINT ESTIMATOR
    here (GRID_MAX_POINTS is None). When it does bind, a deterministic
    evenly-spaced subset is taken BY RANK from the admissible OBSERVED values --
    never by generating interpolated quantile values -- so the retained set is a
    subset and every element of it is still an observed FIAR.

    Hansen's own trim rule is NOT gone from the repository: it lives in
    build_threshold_grid_hansen_trim() below, which the Hansen replication, the
    trim diagnostic's ladder and 10b's `trim_0.15_legacy` row call BY NAME.
    There is no hidden trim path -- reaching the retired rule requires naming it.

    Returns
    -------
    np.ndarray
        Sorted candidate gamma values, each an observed element of *q*.
    """
    # PROVENANCE: Hansen thr_test.R L83-91 / thr_het.R L105-113 for the CANDIDATE
    # SET (observed unique values, counted under `q <= gamma`). The ADMISSIBILITY
    # rule is this project's, not his -- see D-B above. max_points is this
    # project's computational cap.
    n = len(q)
    qs = np.unique(q)                       # his `unique(q)`, already sorted
    cqq = low_regime_counts(q, qs)          # his `cqq`

    # The regime-size floor, expressed in his counts so both sides describe the
    # same partition: at least min_regime_frac * n tracts BELOW and ABOVE.
    admissible = (cqq >= min_regime_frac * n) & ((n - cqq) >= min_regime_frac * n)
    candidates = qs[admissible]

    return _apply_max_points(candidates, max_points)


def build_threshold_grid_hansen_trim(
    q: np.ndarray,
    trim_fraction: float, max_points: int | None, min_regime_frac: float,
) -> np.ndarray:
    """
    Candidate thresholds under HANSEN'S OWN symmetric quantile trim, kept for the
    three places that legitimately need his published rule rather than this
    project's (D-B, 2026-08-20):

      * src/sq2_validate_hansen.py -- the replication. It compares this code
        against Hansen's PUBLISHED numbers, which were produced under his trim;
        reproducing them without it would be reproducing something else.
      * src/sq2_trim_diagnostic.py -- the trim ladder, whose entire subject is
        what the trim does. Its 0.15 rung must remain the retired production
        grid, element for element.
      * 10b_SQ2_robustness.py's `trim_0.15_legacy` variant -- the row that lets
        the thesis show what the retired convention gave.

    IT IS NOT REACHABLE BY ACCIDENT. The pipeline calls build_threshold_grid(),
    which takes no trim argument at all, so no stage can drift back onto this
    rule by defaulting a parameter. A caller that wants the trim has to name
    this function.

    The trim is applied ON TOP OF the regime floor, both in his counts:
        floor(n * trim_fraction) <= cqq <= floor(n * (1 - trim_fraction))
    with his flooring and his inclusive bounds. Passing trim_fraction = 0.0
    reproduces thr_est.R, which takes no trim argument.

    *q* is the threshold variable, *trim_fraction* Hansen's trim, *max_points*
    the cap passed to _apply_max_points (None: no cap) and *min_regime_frac* the
    regime floor. Returns the candidate thresholds, ascending.
    """
    # PROVENANCE: Hansen thr_test.R L83-91 / thr_het.R L105-113 — implemented as
    # published (observed unique values; count-based trim under `q <= gamma`).
    n = len(q)
    qs = np.unique(q)
    cqq = low_regime_counts(q, qs)

    # His trim, with his flooring and his inclusive bounds.
    admissible = (cqq >= math.floor(n * trim_fraction)) & (cqq <= math.floor(n * (1.0
                                                                                  - trim_fraction)))
    # The regime floor still applies underneath, so a rung below the floor
    # cannot silently produce a one-observation regime.
    admissible &= (cqq >= min_regime_frac * n) & ((n - cqq) >= min_regime_frac * n)
    candidates = qs[admissible]

    return _apply_max_points(candidates, max_points)


def _apply_max_points(candidates: np.ndarray, max_points: int | None) -> np.ndarray:
    """The computational cap, shared by both grid rules so they cannot diverge.

    An evenly spaced subset BY RANK of the admissible observed values. np.unique
    guards the degenerate case where rounding maps two ranks onto one index.
    max_points=None -> no cap, the full search.
    """
    if max_points is not None and len(candidates) > max_points:
        idx = np.unique(np.round(np.linspace(0, len(candidates) - 1, max_points)).astype(int))
        candidates = candidates[idx]
    return candidates


def _prepare_incremental_concentration(
    q: np.ndarray, X: np.ndarray, grid: np.ndarray,
) -> dict[str, Any]:
    """
    Precompute everything _incremental_sse_sequence() needs that does NOT
    depend on y -- sort order, the switching regressors U, the (weighted)
    null-design Gram inverse, and grid cutoff indices. None of this changes
    across bootstrap replicates (only y does), so it is computed once and
    reused for every replicate in existence_test(), rather than redone
    O(n_boot) times.

    Under fully switching EVERY coefficient switches, so the switching subset
    U is the whole null design [1, q, X]. It is kept as a separate key because
    _incremental_sse_sequence()'s formula is written in terms of U and Z
    separately -- which is Hansen's own case, where his one-term concentration
    formula applies exactly.
    """
    # PROVENANCE: Hansen thr_est.R L122-139, thr_test.R L104-118 — generalised; see the header's
    # deviation table.
    Z_common = _null_design(q, X)
    U = Z_common
    # STABLE, matching the existence sweep (L1098) and sq2_hls (L243, L985): q
    # carries ties, and the cumulative sums built on this order are read at the
    # `q <= gamma` cutoffs, so an unstable tie order changes the summation order
    # and with it the last bits of SSE(gamma).
    order = np.argsort(q, kind="mergesort")
    Z_sorted, U_sorted = Z_common[order], U[order]
    mi = np.linalg.inv(Z_sorted.T @ Z_sorted)
    return {
        "Z_sorted": Z_sorted, "U_sorted": U_sorted, "mi": mi, "order": order,
        "cutoff_idx": np.searchsorted(q[order], grid, side="right"),
    }


def _incremental_sse_sequence(prep: dict[str, Any], y: np.ndarray) -> tuple[np.ndarray, float]:
    """
    SSE(gamma) for every gamma in the grid *prep* was built for, via Hansen's
    concentration trick (thr_est.R/thr_test.R). Written through the
    Frisch-Waugh-Lovell theorem in terms of a switching subset U, which under
    fully switching is the full null design -- so this IS his one-term formula,
    just spelled out.

    The model y = Z_common'theta + d*U'delta + e (d=1{q<=gamma}, U the
    switching-coefficient subset of Z_common=[1,q,X], here all of it) has
        SSE(gamma) = SSE_null - sume_U(gamma)' @ mmi(gamma)^-1 @ sume_U(gamma)
        mmi(gamma) = mm_U(gamma) - mm_ZU(gamma)' @ mi @ mm_ZU(gamma)
    where mi = (Z_common'Z_common)^-1 (global) and, cumulatively over the
    LOW regime (q_i<=gamma):
        sume_U(gamma) = sum U_i*e_null_i
        mm_U(gamma)   = sum U_i*U_i'
        mm_ZU(gamma)  = sum Z_common_i*U_i'
    Swept ONCE through q-sorted data (each row's contribution added exactly
    once, as gamma increases through the grid) -- O(n + grid), not
    O(grid x n) like looping fit_regime_ols() over the grid. Verified to
    match that brute-force loop exactly (see test_threshold.py).

    Parameters
    ----------
    prep : dict
        Output of _prepare_incremental_concentration() for this q, X, grid
        (y-independent, reusable across replicates).
    y : np.ndarray
        Outcome vector, in the SAME row order prep was built from (i.e. not
        pre-sorted by the caller -- this function sorts it internally using
        prep["order"]).

    Returns
    -------
    tuple[np.ndarray, float]
        (sse_seq, sse_null) -- sse_seq has one entry per grid point (same
        order as prep["cutoff_idx"]); sse_null is the no-threshold model's
        SSE for this y (needed by existence_test()'s bootstrap loop, which
        would otherwise have to refit the null model separately).
    """
    # PROVENANCE: Hansen thr_est.R L122-139, thr_test.R L104-118 — generalised; see the header's
    # deviation table.
    Z_sorted, U_sorted, mi = prep["Z_sorted"], prep["U_sorted"], prep["mi"]
    cutoff_idx, order = prep["cutoff_idx"], prep["order"]

    y_sorted = y[order]
    null_coef = mi @ (Z_sorted.T @ y_sorted)
    e_sorted = y_sorted - Z_sorted @ null_coef
    sse_null = float(e_sorted @ e_sorted)

    we = e_sorted            # equal weights: the "weighted" score IS the residual
    wU = U_sorted
    k_U = U_sorted.shape[1]
    acc_sume = np.zeros(k_U)
    acc_mmU = np.zeros((k_U, k_U))
    acc_mmZU = np.zeros((Z_sorted.shape[1], k_U))
    sse_seq = np.empty(len(cutoff_idx))
    pos = 0
    for i, cutoff in enumerate(cutoff_idx):
        if cutoff > pos:
            chunk = slice(pos, cutoff)
            acc_sume = acc_sume + U_sorted[chunk].T @ we[chunk]
            acc_mmU = acc_mmU + wU[chunk].T @ U_sorted[chunk]
            acc_mmZU = acc_mmZU + Z_sorted[chunk].T @ wU[chunk]
            pos = cutoff
        mmi = acc_mmU - acc_mmZU.T @ mi @ acc_mmZU
        try:
            sse_seq[i] = sse_null - float(acc_sume @ np.linalg.solve(mmi, acc_sume))
        except np.linalg.LinAlgError:
            sse_seq[i] = sse_null  # degenerate split -- no detectable improvement
    return sse_seq, sse_null


# --- LOCATION (point estimate) -------------------------------
def estimate_threshold(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, grid: np.ndarray,
    x_names: list[str] | None = None,
) -> tuple[float, np.ndarray, dict[str, Any]]:
    """
    tau_hat = argmin SSE(gamma) over *grid*, with SSE(gamma) = sum_i e_i(gamma)^2
    over the TRACTS (Hansen 2000, Section 2 -- concentration), via the fast
    incremental formula (_incremental_sse_sequence()) -- then ONE final
    fit_regime_ols() call at tau_hat for the actual coefficients/residuals (the
    grid sweep itself never needs them). No bootstrap is involved: the point
    estimate is a deterministic minimisation.
    Returns (tau_hat, sse_sequence, fit_at_tau_hat).
    """
    # PROVENANCE: Hansen thr_est.R L141-143 — implemented as published (argmin SSE over the grid).
    prep = _prepare_incremental_concentration(q, X, grid)
    sse_seq, _ = _incremental_sse_sequence(prep, y)
    i_star = int(np.argmin(sse_seq))
    tau_hat = float(grid[i_star])
    fit_at_tau = fit_regime_ols(y, q, X, tau_hat, x_names)
    return tau_hat, sse_seq, fit_at_tau


# --- STAGE 3: regime estimation, heteroskedasticity-consistent covariance ---
def hc0_vcov(Z: np.ndarray, resid: np.ndarray) -> np.ndarray:
    """
    White heteroskedasticity-consistent (HC0) covariance for an OLS fit:

        V = (Z'Z)^-1 Z' diag(e_i^2) Z (Z'Z)^-1

    THIS IS HANSEN'S OWN FORMULA. thr_est.R computes, with h==1 (his
    heteroskedastic branch):

        mi <- solve(t(x)%*%x)
        xe <- x*(e%*%matrix(c(1),1,k))
        se <- sqrt(diag(mi%*%t(xe)%*%xe%*%mi))

    and `t(xe)%*%xe` is exactly Z' diag(e^2) Z. No small-sample correction is
    applied, because he applies none.

    WHY THIS AND NOT THE CLUSTER SANDWICH. The primary H3 inference treats
    census tracts as independent cross-sectional observations while allowing
    heteroskedasticity (DEPENDENCE_ASSUMPTION / HETEROSKEDASTICITY). Residual
    spatial dependence is reported as a DIAGNOSTIC and never switches the
    estimator: there is no data-dependent method selection anywhere in this file.

    Computed with a solve rather than an explicit inverse of the meat, and the
    result is symmetrised, so a caller reading V[i,j] and V[j,i] cannot see two
    different numbers from floating-point asymmetry.
    """
    # PROVENANCE: Hansen thr_est.R L107-110 (h==1 White sandwich) — implemented as published.
    ZtZ = Z.T @ Z
    Ze = Z * resid[:, None]
    meat = Ze.T @ Ze
    bread_meat = np.linalg.solve(ZtZ, meat)
    V = np.linalg.solve(ZtZ, bread_meat.T).T
    return 0.5 * (V + V.T)


# --- STAGES 3, 4A and 4B: the two fitted regime lines, the confirmatory ------
#     slope test, and the DESCRIPTIVE fitted-value discontinuity.
def regime_relationship(fit: dict[str, Any], vcov: np.ndarray, tau_hat: float) -> dict[str, Any]:
    """
    Everything Stages 3, 4A and 4B report about the fitted function at tau_hat.

    STAGE 3 -- the two fitted regime equations, which ARE the structural
    description of what happens around the threshold:
        f_below(q) = alpha_below + beta_below * q      for q <= tau_hat
        f_above(q) = alpha_above + beta_above * q      for q >  tau_hat

    STAGE 4A -- the CONFIRMATORY H3 test, and the only directional test in this
    file:
        Delta-beta = beta_above - beta_below
        H0: Delta-beta <= 0   vs   H1: Delta-beta > 0
    Var(Delta-beta) is read off the HC0 covariance as
    V[b2,b2] + V[b1,b1] - 2 V[b1,b2], and the p-value is the upper-tail normal
    probability. Treating tau_hat as known is justified by Hansen's Lemma A.12
    (the slopes are asymptotically normal "as if gamma were known"); the
    threshold's own uncertainty is reported separately, by the LR confidence set
    of Stage 2, rather than folded into this standard error.

    STAGE 4B -- the fitted-value discontinuity, DESCRIPTIVE ONLY:
        fitted_below_at_tau = f_below(tau_hat)
        fitted_above_at_tau = f_above(tau_hat)
        J(tau_hat)          = fitted_above_at_tau - fitted_below_at_tau
                            = (alpha_above - alpha_below) + Delta-beta * tau_hat
    NO STANDARD ERROR, NO P-VALUE, NO INTERVAL, NO SIGNIFICANCE LABEL AND NO
    MULTIPLICITY CORRECTION are attached to it, by explicit decision: inference for this
    quantity has not been approved, and an unapproved delta-method test would
    read as evidence. A non-zero value is an ESTIMATED fitted-value
    discontinuity and must be described as nothing more.

    The bare intercept difference alpha_above - alpha_below is NOT the
    fitted-value discontinuity and is not reported as one. Each intercept is the
    fitted value of its own regime line at q = 0; their difference therefore
    equals J(tau_hat) only in the special case tau_hat = 0. The discontinuity is
    defined at the threshold, so it is evaluated at tau_hat.

    *fit* is the two-regime fit, *vcov* its HC0 covariance and *tau_hat* the
    estimated threshold. Returns the Stage 3 coefficients, the Stage 4A pair
    (delta_beta with its se, z and one-sided p; beta_above with its se, z and
    one-sided p - the second leg of the intersection-union test, D-C), the
    Stage 4B values and the level-jump test conditional on the jump
    specification (the *_jumpspec keys).
    """
    # PROVENANCE: no Hansen analogue — own addition (see the header).
    names, coef = fit["names"], fit["coef"]
    i_a1, i_a2 = names.index("alpha1"), names.index("alpha2")
    i_b1, i_b2 = names.index("beta1"), names.index("beta2")
    alpha_below, alpha_above = float(coef[i_a1]), float(coef[i_a2])
    beta_below, beta_above = float(coef[i_b1]), float(coef[i_b2])

    delta_beta = beta_above - beta_below
    var_diff = vcov[i_b2, i_b2] + vcov[i_b1, i_b1] - 2 * vcov[i_b1, i_b2]
    se_delta_beta = float(np.sqrt(max(var_diff, 0.0)))
    z = delta_beta / se_delta_beta if se_delta_beta > 0 else np.nan
    p_one_sided = float(stats.norm.sf(z)) if np.isfinite(z) else np.nan

    # --- STAGE 4A, SECOND COMPONENT (D-C, 2026-08-20) ---------------------
    # beta_above > 0 on its own. H3 as the author states it is "deterioration
    # STRENGTHENS above tau", which is two claims: the slope steepens
    # (delta_beta > 0) AND the relationship above the threshold actually runs
    # the adverse way (beta_above > 0). A steepening from strongly negative to
    # slightly-less-negative satisfies the first and contradicts the second,
    # which is exactly CER's fitted shape, so the two are not interchangeable.
    se_beta_above = float(np.sqrt(max(vcov[i_b2, i_b2], 0.0)))
    z_beta_above = beta_above / se_beta_above if se_beta_above > 0 else np.nan
    p_beta_above = float(stats.norm.sf(z_beta_above)) if np.isfinite(z_beta_above) else np.nan

    fitted_below_at_tau = alpha_below + beta_below * tau_hat
    fitted_above_at_tau = alpha_above + beta_above * tau_hat
    discontinuity = fitted_above_at_tau - fitted_below_at_tau

    # --- STAGE 4B, THE LEVEL-JUMP TEST (D-D, 2026-08-20) ------------------
    # J(tau_hat) = f_above(tau_hat) - f_below(tau_hat) is a LINEAR function of
    # the four switching coefficients, so its variance is g' V g with
    #     g = (-1, +1, -tau_hat, +tau_hat)  over (alpha1, alpha2, beta1, beta2)
    # in `names` order. One-sided, H1: J > 0, by the delta method on HC0.
    #
    # WHAT IT IS NOT. It is NOT a test for the PRESENCE of a discontinuity. The
    # model imposes one by construction: two free intercepts guarantee J != 0
    # almost surely whether or not the true function jumps. Under a KINK -- a
    # continuous function with a slope change, which is what a threshold in a
    # behavioural response usually looks like -- the true J is zero and this
    # estimate is uninformative about the kink (Hidalgo, Lee & Seo 2019,
    # Prop. 1 and Remark 1). tau is also treated as KNOWN (Hansen 2000,
    # Lemma A.12); its own uncertainty is Stage 2b's, not folded in here.
    #
    # It therefore NEVER reaches a verdict. assign_h3_verdict does not take it,
    # and tests/test_sq2_iut.py mutates this p across its whole range and
    # asserts every verdict is unchanged.
    g = np.zeros(len(names), dtype=float)
    g[i_a1], g[i_a2] = -1.0, 1.0
    g[i_b1], g[i_b2] = -tau_hat, tau_hat
    var_jump = float(g @ vcov @ g)
    se_jump = float(np.sqrt(max(var_jump, 0.0)))
    z_jump = discontinuity / se_jump if se_jump > 0 else np.nan
    p_jump = float(stats.norm.sf(z_jump)) if np.isfinite(z_jump) else np.nan

    return {
        # Stage 3
        "alpha_below": alpha_below, "alpha_above": alpha_above,
        "beta_below": beta_below, "beta_above": beta_above,
        # Stage 4A (confirmatory) -- the INTERSECTION-UNION pair
        "delta_beta": delta_beta, "delta_beta_se": se_delta_beta,
        "delta_beta_z": float(z) if np.isfinite(z) else float("nan"),
        "slope_p_one_sided": p_one_sided,
        "beta_above_se": se_beta_above,
        "beta_above_z": float(z_beta_above) if np.isfinite(z_beta_above) else float("nan"),
        "beta_above_p_one_sided": p_beta_above,
        # Stage 4B (descriptive) + the jump test, conditional on the jump spec
        "fitted_below_at_tau": fitted_below_at_tau,
        "fitted_above_at_tau": fitted_above_at_tau,
        "estimated_level_discontinuity": discontinuity,
        "level_jump_se_jumpspec": se_jump,
        "level_jump_z_jumpspec": float(z_jump) if np.isfinite(z_jump) else float("nan"),
        "level_jump_p_one_sided_jumpspec": p_jump,
    }


# --- STAGE 1: threshold existence ----------------------------
# Hansen's heteroskedasticity-robust sup-LM test (thr_het.R), quick=2, at the
# TRACT level. ONE procedure and ONE p-value: the three parallel branches this
# file used to carry (homoskedastic sup-F, cluster sup-LM, iid sup-LM) are gone.
#
# HIS STATISTIC. With x the null design [1, q, X], e the null-model residuals,
# xe = x*e, mi = (x'x)^-1 and vi = xe'xe, at each candidate gamma he accumulates
# over the LOW regime (q <= gamma):
#     mm(gamma)   = sum x_i x_i'          vv(gamma)  = sum xe_i xe_i'
#     sume(gamma) = sum x_i e_i
# and forms (thr_het.R L186-190, L216-220)
#     mmi(gamma) = vv - mm mi vv - vv mi mm + mm mi vi mi mm
#     sn(gamma)  = sume' mmi^-1 sume        [0 if mmi is rank-deficient]
#     supLM      = max_gamma sn(gamma)
#
# WHY THE CLUSTER GENERALISATION IS GONE, AND WHY THAT IS NOW EXACT RATHER THAN
# A SIMPLIFICATION. His mmi substitutes vv(gamma) for the cross term
# sum_g v_g(gamma) u_g'. That substitution is EXACT when each unit lies entirely
# on one side of gamma. The unit is now the tract, and a tract is a single
# observation with a single value of q, so it always does. The previous code
# carried a cluster extension precisely because a COUNTY can straddle gamma;
# with county structure out of the primary inference (D4) the extension has
# nothing left to correct and Hansen's own formula applies without modification.
#
# HIS BOOTSTRAP (quick=2, L195-223). Per replicate: y* = rnorm(n)*e, REFIT the
# null model on x, take the new residuals, and recompute BOTH vi and vv from
# them -- that recomputation is what quick=2 means, and it is why he calls it
# "a better bootstrap procedure ... more time consuming" than quick=1, which
# freezes mmi at its observed value. The multiplier is Gaussian and per
# OBSERVATION, i.e. per tract.
#
# TWO DOCUMENTED PROJECT CHOICES, layered on top and not part of his code:
#   1. the PLUS-ONE Monte-Carlo p-value (1 + #{sup* >= sup}) / (1 + B) in place
#      of his mean(fboot >= ftest), which can return exactly 0 -- not a valid
#      probability, and it overstates significance at any finite B;
#
# VECTORISATION, and why it changes no number. His inner loop walks the
# candidates accumulating mm and vv row block by row block. The same quantities
# are cumulative sums over the q-sorted rows, so they are computed here with
# np.cumsum and indexed at his cqq cutoffs, and the per-candidate k-by-k algebra
# is batched with einsum. Identical arithmetic in a different order; asserted
# against a literal transcription of his loop in tests/test_sq2_existence.py.


def _existence_prepare(q: np.ndarray, X: np.ndarray, grid: np.ndarray) -> dict[str, Any]:
    """The y-independent half of the sup-LM sweep: the q-sorted null design, its
    Gram inverse, the cumulative x'x at each candidate, and Hansen's cqq cutoffs.

    Recomputed never -- it is the same for every bootstrap replicate, which is
    the whole reason the replicate loop is affordable."""
    # PROVENANCE: Hansen thr_het.R L100-113, L176-185 — implemented as published.
    Z = _null_design(q, X)
    order = np.argsort(q, kind="mergesort")
    Zs = Z[order]
    mi = np.linalg.inv(Zs.T @ Zs)
    cqq = low_regime_counts(q, grid)                       # his cqq, 1-based counts
    outer_Z = Zs[:, :, None] * Zs[:, None, :]              # (n, k, k)
    MM = np.cumsum(outer_Z, axis=0)[cqq - 1]               # his mm(gamma), stacked
    return {"Zs": Zs, "order": order, "mi": mi, "cqq": cqq, "MM": MM,
            "k": Zs.shape[1], "n": len(q)}


def _sup_lm_het(prep: dict[str, Any], resid_sorted: np.ndarray) -> np.ndarray:
    """sn(gamma) for every candidate, from Hansen's mmi. Returns the sequence;
    the statistic is its maximum.

    *resid_sorted* are the NULL-model residuals in q-sorted order -- the observed
    ones for the test statistic, the refitted bootstrap ones for a replicate."""
    # PROVENANCE: Hansen thr_het.R L186-190 (quick=2) — implemented as published.
    Zs, mi, cqq, MM, k = prep["Zs"], prep["mi"], prep["cqq"], prep["MM"], prep["k"]
    xe = Zs * resid_sorted[:, None]                        # his xe
    vi = xe.T @ xe                                         # his vi, FULL sample
    SUME = np.cumsum(xe, axis=0)[cqq - 1]                  # his sume(gamma)
    outer_xe = xe[:, :, None] * xe[:, None, :]
    VV = np.cumsum(outer_xe, axis=0)[cqq - 1]              # his vv(gamma)

    # mmi = vv - mm mi vv - vv mi mm + mm mi vi mi mm
    C = mi @ vi @ mi
    mmi = VV - MM @ (mi @ VV) - VV @ (mi @ MM) + MM @ C @ MM

    sn = np.zeros(len(cqq))
    ok = np.linalg.matrix_rank(mmi) == k                   # his qr(mmi)$rank test
    if np.any(ok):
        sol = np.linalg.solve(mmi[ok], SUME[ok][:, :, None])[:, :, 0]
        sn[ok] = np.einsum("ri,ri->r", SUME[ok], sol)
    return sn


def existence_test(
    y: np.ndarray, q: np.ndarray, X: np.ndarray,
    grid: np.ndarray, n_boot: int, seed: int,
) -> dict[str, Any]:
    """
    STAGE 1. H0: no threshold (alpha1=alpha2 AND beta1=beta2, jointly).

    gamma is unidentified under H0, so the statistic has no standard null
    distribution and the bootstrap has to supply one. Hansen's quick=2 scheme
    does exactly that; see the banner above for the formula and for the two
    project conventions layered on it.

    Returns
    -------
    dict with keys: supLM (the observed statistic), tau_at_sup (where it is
    attained), existence_p (plus-one Monte-Carlo p-value), n_boot, n_candidates.
    """
    # PROVENANCE: Hansen thr_het.R L176-226 (quick=2) — implemented as published,
    # with the plus-one p-value convention noted in the banner.
    prep = _existence_prepare(q, X, grid)
    Zs, mi, order = prep["Zs"], prep["mi"], prep["order"]
    y_sorted = y[order]

    # Observed statistic, from the null-model residuals.
    e = y_sorted - Zs @ (mi @ (Zs.T @ y_sorted))
    sn = _sup_lm_het(prep, e)
    i_star = int(np.argmax(sn))
    supLM = float(sn[i_star])
    tau_at_sup = float(grid[i_star])

    # His bootstrap: y* = rnorm(n)*e, refit on x, recompute from the new residual.
    rng = np.random.default_rng(seed)
    n = prep["n"]
    count_ge = 0
    for _ in range(n_boot):
        y_star = rng.standard_normal(n) * e
        e_star = y_star - Zs @ (mi @ (Zs.T @ y_star))
        if float(_sup_lm_het(prep, e_star).max()) >= supLM:
            count_ge += 1
    p = (1 + count_ge) / (1 + n_boot)          # plus-one convention (project choice)

    return {"supLM": supLM, "tau_at_sup": tau_at_sup, "existence_p": float(p),
            "n_boot": int(n_boot), "n_candidates": int(len(grid))}


# --- STAGE 2b: Hansen's heteroskedastic LR confidence SET ---------
def hansen_kernel_eta_hat_sq(
    q: np.ndarray, r1: np.ndarray, resid: np.ndarray, gamma_hat: float,
) -> dict[str, Any]:
    """
    Hansen's heteroskedastic nuisance scale by his KERNEL option, `nonpar=2` —
    "an Epanechnikov kernel with automatic bandwidth", and the DEFAULT his
    distributed thr_est.R ships with (`nonpar <- 2`, thr_est.R L67).

    LITERAL TRANSLATION OF thr_est.R L193-207. Line for line, R on the left:

        sigq  <- sqrt(mean((q-mean(q))^2))          sigq
        hband <- 2.344*sigq/(n^(.2))                pilot bandwidth
        u     <- (qhat-q)/hband ;  u2 <- u^2
        f     <- mean((1-u2)*(u2<=1))*(.75/hband)   density at qhat
        df    <- -mean(-u*(u2<=1))*(1.5/(hband^2))  its derivative
        eps   <- r1 - qx%*%m1
        sige  <- (t(eps)%*%eps)/(n-3)
        hband <- sige/(4*f*((m1[3]+(m1[2]+2*m1[3]*qhat)*df/f)^2))   <- SECOND bandwidth
        u2    <- ((qhat-q)/hband)^2
        kh    <- ((1-u2)*.75/hband)*(u2<=1)
        g1    <- mean(kh*r1) ;  g2 <- mean(kh*r2)
        eta2  <- g2/g1

    R's m1[3] is Python's m1[2] and R's m1[2] is Python's m1[1]: R indexes from 1.

    WHAT IS DELIBERATELY *NOT* DONE TO THIS FORMULA
    ------------------------------------------------
    The second `hband` is a plug-in expression carrying NO n^(-1/5) factor and NO
    fifth root, unlike the textbook MSE-optimal plug-in it resembles. That is
    what the distributed code computes, and it is reproduced as distributed. This
    function does not add a fifth root, does not substitute Silverman's rule,
    does not call a bandwidth selector, does not impose a floor on the bandwidth
    and has no adaptive fallback. If the expression behaves badly on a dataset,
    that is a FINDING about the distributed method and is reported as one — it is
    not repaired here and then still labelled Hansen.

    A CONSEQUENCE, MEASURED NOT ASSUMED: because that second bandwidth is not
    dimensionless in q, the procedure is NOT scale-equivariant. Re-expressing q
    from a ratio to percentage points changes eta_hat^2 and can change the
    accepted set. `tests/test_sq2_nonpar2.py::TestScaleEquivariance` measures it.
    This is a property of the published implementation, recorded so a reader
    knows the units the result is conditional on.

    PROVENANCE: transcribed 2026-07-29 into sq2_validate_hansen.hansen_kernel_eta2,
    where it was validated against Hansen (2000) Section 5 — his published 95% LR
    interval [594, 1794] and 40 countries inside it, both reproduced (rows 6-7 of
    output/tables/sq2/diagnostics/hansen_replication/hansen_replication.csv). Moved HERE on
    2026-08-10 so
    the estimator owns its own primary method and the validator imports it rather
    than keeping a second copy.

    Parameters
    ----------
    r1 : np.ndarray
        (x_i'(theta1-theta2))^2, from _regime_difference() — NOT recomputed here.
    resid : np.ndarray
        The two-regime fit's residuals, in the SAME row order as q and r1. In
        Hansen's code this is `ej <- rbind(e1,e2)`, which lines up with x and q
        only because he sorts the whole dataset by q first (thr_est.R L93-96).
        Pairing each observation with its own residual is that same object,
        without depending on the caller having sorted anything.

    Returns
    -------
    dict: eta_hat_sq, g1, g2, ok, failure_reason, plus every intermediate the
    R-correspondence tests compare (hband_pilot, f, df, sige, hband, m1).
    """
    # PROVENANCE: Hansen thr_est.R L193-207 — his nonpar=2 kernel option,
    # implemented as distributed. See the docstring on what is NOT "fixed".
    def _fail(reason: str, **extra: Any) -> dict[str, Any]:
        out = {"eta_hat_sq": float("nan"), "g1": float("nan"), "g2": float("nan"),
               "ok": False, "failure_reason": reason, "nonpar": 2}
        out.update(extra)
        return out

    q = np.asarray(q, dtype=float)
    n = len(q)
    if n < 4:
        return _fail("kernel nuisance-scale estimate invalid (n < 4, sige needs n-3)")
    r2 = r1 * (resid ** 2)                                   # thr_est.R L186

    # The LITERAL [1, q, q^2] design. estimate_eta_hat_sq()'s nonpar=1 branch
    # standardises q first for conditioning; this branch must NOT, because
    # m1[1] and m1[2] enter the bandwidth expression in the RAW q scale and a
    # reparameterised coefficient is a different number there.
    qx = np.column_stack([np.ones_like(q), q, q ** 2])       # thr_est.R L187
    try:
        m1, *_ = np.linalg.lstsq(qx, r1, rcond=None)         # R: qr.solve(qx,r1)
    except np.linalg.LinAlgError:
        return _fail("kernel nuisance-scale estimate invalid (singular [1,q,q^2] design)")

    sigq = float(np.sqrt(np.mean((q - q.mean()) ** 2)))       # thr_est.R L194
    if not np.isfinite(sigq) or sigq <= 0:
        return _fail("kernel nuisance-scale estimate invalid (q has zero variance)")
    hband_pilot = 2.344 * sigq / (n ** 0.2)                   # thr_est.R L195
    u = (gamma_hat - q) / hband_pilot                         # thr_est.R L196
    u2 = u ** 2                                               # thr_est.R L197
    f = float(np.mean((1 - u2) * (u2 <= 1)) * (0.75 / hband_pilot))    # L198
    dfd = float(-np.mean(-u * (u2 <= 1)) * (1.5 / hband_pilot ** 2))   # L199
    eps = r1 - qx @ m1                                        # thr_est.R L200
    sige = float(eps @ eps / (n - 3))                         # thr_est.R L201

    if not np.isfinite(f) or f == 0.0:
        return _fail("kernel nuisance-scale estimate invalid (pilot density f = 0 "
                     "at tau_hat: no observation inside the pilot bandwidth)",
                     hband_pilot=hband_pilot, f=f, df=dfd, sige=sige)
    denom = 4.0 * f * ((m1[2] + (m1[1] + 2 * m1[2] * gamma_hat) * dfd / f) ** 2)  # L202
    if not np.isfinite(denom) or denom == 0.0:
        return _fail("kernel nuisance-scale estimate invalid (plug-in bandwidth "
                     "denominator is zero or non-finite)",
                     hband_pilot=hband_pilot, f=f, df=dfd, sige=sige)
    hband = float(sige / denom)                               # thr_est.R L202
    if not np.isfinite(hband) or hband <= 0:
        return _fail(f"kernel nuisance-scale estimate invalid (plug-in bandwidth "
                     f"{hband!r} is not positive finite)",
                     hband_pilot=hband_pilot, f=f, df=dfd, sige=sige, hband=hband)

    u2 = ((gamma_hat - q) / hband) ** 2                       # thr_est.R L203
    kh = ((1 - u2) * 0.75 / hband) * (u2 <= 1)                # thr_est.R L204
    g1 = float(np.mean(kh * r1))                              # thr_est.R L205
    g2 = float(np.mean(kh * r2))                              # thr_est.R L206

    n_in_band = int(np.sum(u2 <= 1))
    common = {"hband_pilot": hband_pilot, "f": f, "df": dfd, "sige": sige,
              "hband": hband, "m1": m1, "n_in_band": n_in_band}

    # DEGENERACY CHECK — reports, never repairs.
    #
    # The formula above is Hansen's, untouched. What is checked here is whether
    # its OUTPUT can bear the meaning "a locally smoothed ratio at tau_hat".
    # tau_hat is itself an observed value of q, so the point tau_hat always sits
    # inside its own bandwidth; with n_in_band == 1 it is the ONLY one, every
    # other kernel weight is exactly zero, and
    #     eta_hat^2 = g2/g1 = (r1_i * e_i^2)/r1_i = e_i^2
    # collapses to ONE observation's squared residual. No averaging of any kind
    # has taken place. That is not a tolerance judgement or a tuning threshold:
    # below two observations there is arithmetically nothing to average, so the
    # quantity is not the estimator it is named after.
    #
    # This does NOT alter the bandwidth, add a floor, or fall back to nonpar=1.
    # It marks Stage 2b's PRIMARY status failed with the reason stated, and every
    # intermediate is returned so the failure can be read rather than guessed at.
    if n_in_band < ETA_KERNEL_MIN_IN_BANDWIDTH:
        return _fail(
            f"kernel nuisance-scale estimate degenerate: Hansen's plug-in "
            f"bandwidth is {hband:.3e}, which leaves {n_in_band} of {n:,} "
            f"observations inside the kernel, so g2/g1 reduces to a single "
            f"observation's squared residual rather than a local average. "
            f"Reported as a property of the distributed nonpar=2 formula on this "
            f"data, NOT repaired (no bandwidth floor, no rule substitution, no "
            f"fallback to nonpar=1).",
            g1=float(np.mean(kh * r1)), g2=float(np.mean(kh * r2)), **common)
    if not (np.isfinite(g1) and np.isfinite(g2)) or g1 <= 0 or g2 <= 0:
        which = []
        if not (np.isfinite(g1) and np.isfinite(g2)):
            which.append("non-finite g1/g2")
        if np.isfinite(g1) and g1 <= 0:
            which.append("g1 <= 0")
        if np.isfinite(g2) and g2 <= 0:
            which.append("g2 <= 0")
        return _fail("kernel nuisance-scale estimate invalid ("
                     + ", ".join(which) + ")", g1=g1, g2=g2, **common)
    eta_sq = g2 / g1                                          # thr_est.R L208
    if not np.isfinite(eta_sq) or eta_sq <= 0:
        return _fail("kernel nuisance-scale estimate invalid "
                     "(eta_hat_sq <= 0 or non-finite)", g1=g1, g2=g2, **common)
    return {"eta_hat_sq": float(eta_sq), "g1": g1, "g2": g2, "ok": True,
            "failure_reason": "", "nonpar": 2, **common}


def estimate_eta_hat_sq(
    q: np.ndarray, X: np.ndarray, coef: np.ndarray, resid: np.ndarray,
    gamma_hat: float, nonpar: int = ETA_NONPAR_PRIMARY,
) -> dict[str, Any]:
    """
    Hansen's heteroskedastic nuisance scale eta_hat^2, by either of the two
    options his thr_est.R offers. `nonpar` selects, and NOTHING ELSE DOES:

      nonpar=1  PRIMARY (author decision D8, 2026-08-10). His quadratic-
                regression option, implemented below. It is the DEFAULT of this
                function, so a caller that omits the argument gets the primary
                method.
      nonpar=2  DIAGNOSTIC / REPRODUCTION ONLY. Epanechnikov kernel with his
                plug-in bandwidth — the default his distributed code ships with.
                Delegates to hansen_kernel_eta_hat_sq(); read that docstring for
                the literal line-by-line correspondence and for what is
                deliberately not "corrected" in it. It is not primary here
                because its plug-in bandwidth degenerates on all three thesis
                outcomes, leaving one observation with positive kernel weight.

    THERE IS NO FALLBACK BETWEEN THEM, in either direction. A caller that asks
    for one and gets a failure gets the failure. estimate_outcome_h3() computes
    BOTH and reports both: the primary confidence set is built from nonpar=1
    alone, and the nonpar=2 quantities live only under `*_diagnostic_nonpar2`
    column names. Silently promoting either would publish a set under a method
    string that did not produce it.

    Below this line is the nonpar=1 QUADRATIC option (thr_est.R L187-192, L208).

        r1_i = [x_i'(theta1 - theta2)]^2
        r2_i = r1_i * e_i^2
        r1 ~ 1 + q + q^2 ,  r2 ~ 1 + q + q^2      (separate OLS fits)
        eta_hat^2 = g2_hat(gamma_hat) / g1_hat(gamma_hat)

    where g1_hat, g2_hat are the two fitted quadratics evaluated at gamma_hat.

    HIS nonpar=2 KERNEL OPTION IS NOT IMPLEMENTED, and no kernel bandwidth of any
    kind appears in this function. An earlier version carried a Silverman-rule
    Nadaraya-Watson fallback labelled as his nonpar=2; it was neither his
    automatic bandwidth algorithm nor an approved substitute, and it is gone.

    Returns
    -------
    dict with keys: eta_hat_sq (float, NaN on failure), g1, g2, ok (bool),
    failure_reason (str, empty when ok). A failure here disables STAGE 2b ONLY --
    see the note at the guard below.
    """
    # PROVENANCE: Hansen thr_est.R L185-192, L208 — his nonpar=1 quadratic option,
    # implemented as published. nonpar=2 is his kernel option, above.
    diff = _regime_difference(q, X, coef)
    r1 = diff ** 2                      # thr_est.R L185
    if nonpar == ETA_NONPAR_KERNEL:
        return hansen_kernel_eta_hat_sq(q, r1, resid, gamma_hat)
    if nonpar != ETA_NONPAR_QUADRATIC:
        raise ValueError(
            f"nonpar must be {ETA_NONPAR_QUADRATIC} (quadratic) or "
            f"{ETA_NONPAR_KERNEL} (Epanechnikov kernel), got {nonpar!r}")
    r2 = r1 * (resid ** 2)              # thr_est.R L186

    # Centre and scale q before the quadratic. q is a FIAR ratio (~0.01), so a raw
    # [1, q, q^2] design has q^4 Gram entries ~1e-8 and is badly conditioned.
    # This is a pure REPARAMETERISATION of the same quadratic column space: the
    # fitted value at gamma_hat is unchanged in exact arithmetic, only the
    # conditioning of the two solves improves. Asserted against the literal
    # [1, q, q^2] form in tests/test_threshold.py.
    q_mean, q_sd = float(np.mean(q)), float(np.std(q))
    q_sd = q_sd if q_sd > 0 else 1.0
    qs = (q - q_mean) / q_sd
    qc = np.column_stack([np.ones_like(qs), qs, qs ** 2])
    try:
        coef_r1 = np.linalg.solve(qc.T @ qc, qc.T @ r1)
        coef_r2 = np.linalg.solve(qc.T @ qc, qc.T @ r2)
    except np.linalg.LinAlgError:
        return {"eta_hat_sq": float("nan"), "g1": float("nan"), "g2": float("nan"),
                "ok": False,
                "failure_reason": "quadratic nuisance-scale estimate invalid "
                                  "(singular quadratic design)", "nonpar": ETA_NONPAR_QUADRATIC}

    gh = (gamma_hat - q_mean) / q_sd
    qh = np.array([1.0, gh, gh ** 2])
    g1 = float(qh @ coef_r1)            # thr_est.R L190
    g2 = float(qh @ coef_r2)            # thr_est.R L191

    # NO FALLBACK. A parabola fitted through non-negative points can still dip
    # below zero at gamma_hat -- near the edge of q's support, or bowed down by
    # far-away large r1 values. When it does, STAGE 2b FAILS FOR THIS OUTCOME AND
    # ONLY STAGE 2b. Substituting a kernel estimate, a homoskedastic sighat, or
    # any other scale would silently answer a different question under the same
    # column name; tau_hat, Stage 1, Stage 3, Stage 4 and the H3 verdict are all
    # unaffected and still computed.
    if not (np.isfinite(g1) and np.isfinite(g2)) or g1 <= 0 or g2 <= 0:
        which = []
        if not np.isfinite(g1) or not np.isfinite(g2):
            which.append("non-finite g1/g2")
        if np.isfinite(g1) and g1 <= 0:
            which.append("g1 <= 0")
        if np.isfinite(g2) and g2 <= 0:
            which.append("g2 <= 0")
        return {"eta_hat_sq": float("nan"), "g1": g1, "g2": g2, "ok": False,
                "failure_reason": "quadratic nuisance-scale estimate invalid ("
                                  + ", ".join(which) + ")", "nonpar": ETA_NONPAR_QUADRATIC}

    eta_sq = g2 / g1                    # thr_est.R L206
    if not np.isfinite(eta_sq) or eta_sq <= 0:
        return {"eta_hat_sq": float("nan"), "g1": g1, "g2": g2, "ok": False,
                "failure_reason": "quadratic nuisance-scale estimate invalid "
                                  "(eta_hat_sq <= 0 or non-finite)", "nonpar": ETA_NONPAR_QUADRATIC}
    return {"eta_hat_sq": float(eta_sq), "g1": g1, "g2": g2,
            "ok": True, "failure_reason": "", "nonpar": ETA_NONPAR_QUADRATIC}


def _format_components(comps: list[tuple[float, float, int]], max_shown: int = 8) -> str:
    """Compact, lossless-enough rendering of the components for one CSV cell.

    The AUTHORITATIVE representation is the per-candidate acceptance flag in
    threshold_h3_lr_profile_{outcome}.parquet; this string exists so a reader of
    the summary sees immediately that the set has structure, rather than a pair
    of numbers implying an interval. Truncated beyond *max_shown* components,
    with the omission stated -- never silently.
    """
    if not comps:
        return "(empty)"
    shown = "; ".join(f"[{lo:.6g},{hi:.6g}]" for lo, hi, _ in comps[:max_shown])
    if len(comps) > max_shown:
        shown += f"; ... +{len(comps) - max_shown} more component(s)"
    return shown


def accepted_set_components(
    grid: np.ndarray, lr: np.ndarray, crit: float = LR_CRITICAL_VALUE,
) -> list[tuple[float, float, int]]:
    """The accepted set {gamma : LR(gamma) <= crit}, as CONNECTED COMPONENTS over
    the candidate grid: a list of (lo, hi, n_candidates), in ascending order.

    WHY COMPONENTS AND NOT AN INTERVAL. The accepted set of an LR inversion has no
    reason to be an interval -- the profile can rise above the critical value and
    fall back -- and on a fine candidate grid it frequently is not. Reporting
    (min, max) would replace the set by its convex HULL, silently asserting
    coverage of every gamma in between, including gammas the criterion rejected.

    The component COUNT is not a substantive quantity. It depends on the grid
    resolution: on a grid of ~18,000 candidates, small ripples in the profile
    fragment the set, and the count changes with the grid rather than with the
    data. Read the components; do not interpret how many there are.

    *grid* is the candidate grid, *lr* the LR statistic at each candidate and
    *crit* the critical value (default LR_CRITICAL_VALUE).
    """
    ok = np.asarray(lr) <= crit
    comps: list[tuple[float, float, int]] = []
    start: int | None = None
    for i, flag in enumerate(ok):
        if flag and start is None:
            start = i
        elif not flag and start is not None:
            comps.append((float(grid[start]), float(grid[i - 1]), i - start))
            start = None
    if start is not None:
        comps.append((float(grid[start]), float(grid[len(ok) - 1]), len(ok) - start))
    return comps


def lr_sequence_and_ci(
    sse_seq: np.ndarray, grid: np.ndarray, sse_tau: float, n: int, eta_hat_sq: float,
) -> dict[str, Any]:
    """
    The homoskedastic LR_n(gamma) and heteroskedasticity-robust LR*_n(gamma)
    profiles, and the accepted set {gamma : LR*_n(gamma) <= LR_CRITICAL_VALUE}.

    Per Hansen's thr_est.R (verified directly against the source):
        LR_n(gamma)  = (SSE(gamma)-SSE(tau_hat)) / sighat,   sighat=SSE(tau_hat)/n
        LR*_n(gamma) = (SSE(gamma)-SSE(tau_hat)) / eta_hat_sq
    eta_hat_sq REPLACES sighat outright -- it is NOT a multiplicative correction
    applied on top of LR_n(gamma).

    THE SET IS RETURNED AS A SET, NOT AS AN INTERVAL. Callers get the boolean
    acceptance mask over the candidates, the connected components, and the LR
    value of EVERY candidate. There is deliberately no (lo, hi) pair: an LR
    accepted set need not be connected, and collapsing it to its hull would
    assert coverage the criterion did not grant. See accepted_set_components().

    FULL-SUPPORT ACCEPTANCE IS FLAGGED, NOT DISGUISED. When every admissible
    candidate is accepted, `covers_full_support` is True. That is a statement
    that the criterion FAILED TO LOCALISE the threshold -- it is emphatically not
    a narrow or informative confidence interval, and the hull of such a set (the
    whole trimmed support) must never be reported as one.

    NOTHING RETURNED HERE REACHES A VERDICT. Stage 2b says where
    the threshold is and how sharply the data locate it; Stages 1 and 4A decide
    H3, and neither reads any field this function produces.
    """
    # PROVENANCE: Hansen thr_est.R L183, L209, L211-221 — LR_n, LR*_n and the
    # critical value as published; the SET representation is this project's, and
    # is a refusal to collapse rather than a change of criterion.
    lr_homosk = n * (sse_seq - sse_tau) / sse_tau
    # NOTE: "robust" here = HETEROSKEDASTICITY-robust only (eta_hat_sq scaling).
    # c = 7.35 assumes independent observations, which is the primary model's
    # stated dependence assumption (DEPENDENCE_ASSUMPTION).
    lr_robust = (sse_seq - sse_tau) / eta_hat_sq

    accepted_robust = np.asarray(lr_robust) <= LR_CRITICAL_VALUE
    accepted_homosk = np.asarray(lr_homosk) <= LR_CRITICAL_VALUE
    comps_r = accepted_set_components(grid, lr_robust)
    comps_h = accepted_set_components(grid, lr_homosk)
    n_grid = int(len(grid))
    return {
        "lr_homosk": lr_homosk, "lr_robust": lr_robust,
        # the exact set, kept exactly
        "accepted_robust": accepted_robust, "accepted_homosk": accepted_homosk,
        "components_robust": comps_r, "components_homosk": comps_h,
        "n_accepted_robust": int(accepted_robust.sum()),
        "n_accepted_homosk": int(accepted_homosk.sum()),
        "n_components_robust": len(comps_r), "n_components_homosk": len(comps_h),
        "n_candidates": n_grid,
        # localisation failure, named as such
        "covers_full_support_robust": bool(accepted_robust.all()),
        "covers_full_support_homosk": bool(accepted_homosk.all()),
        # HANSEN-STYLE OUTER BOUNDS, min/max of the accepted candidates. He
        # reports an interval, so these reproduce his reporting convention and
        # make the set readable at a glance. They are OUTER BOUNDS, not the set:
        # when `disconnected` is True some gamma between them was REJECTED, and
        # any figure or sentence built on them must say so. The authoritative
        # object remains the per-candidate `accepted_robust` flag.
        "tau_ci_low": (float(grid[accepted_robust].min())
                       if accepted_robust.any() else float("nan")),
        "tau_ci_high": (float(grid[accepted_robust].max())
                        if accepted_robust.any() else float("nan")),
        "disconnected_robust": bool(len(comps_r) > 1),
    }

# #####################################################################
# 4  INCOME TERCILES AND HBS(tau*)
# #####################################################################


# =============================================================
# HBS(tau*) — household-level translation
# -------------------------------------------------------------
# The brief's "Step E" (its Section 3.3); see the crosswalk in the module
# docstring. Deliberately not lettered here: that letter once collided with
# main()'s own stage E, which writes threshold_h3_summary.csv.
# =============================================================

# Bracket (lower, upper) USD boundaries, in B19001_MIDPOINTS order -- used
# only by the linear-interpolation sensitivity variant of HBS.
B19001_BOUNDS: dict[str, tuple[float, float]] = {
    col: (lo, hi) for col, (lo, hi) in core_stats.B19001_BOUNDS.items()}
# This variant leaves the top class OPEN, unlike the closure core_stats names for
# the midpoint and the rescue: a class with no upper edge has nothing to interpolate
# towards, so it is counted whole or not at all (the isfinite test below).
B19001_BOUNDS[core_stats.B19001_OPEN_CLASS] = (
    core_stats.B19001_BOUNDS[core_stats.B19001_OPEN_CLASS][0], float("inf"))


# Set once by main() so the scope-free tercile helper can locate fiar_tract without
# threading proc_dir through every _income_tercile_masks() caller. None until main()
# runs; _income_tercile_masks() then RAISES unless its caller passes local_ok=True
# (D4.4: the local cut is asked for, never fallen into).
_PROC_DIR: str | None = None


def _national_income_tercile_cuts(proc_dir: str) -> tuple[float, float]:
    """
    THE canonical project-wide income-tercile cut, MOVED to
    core_stats.national_income_tercile_cuts on 2026-07-29 and kept here only as
    the thin path-resolving wrapper its callers already had.

    It lived in this file because SQ2 needed it first, and 10_SQ2_indicators.py
    then had to import a digit-prefixed ANALYSIS stage by file path to reach the
    one definition of "low / medium / high income" the whole thesis rests on.
    The definition now sits in the neutral numerical layer; this function only
    turns *proc_dir* into the baseline fiar_tract path — through
    `tercile_cut_source`, which keeps the cuts national-primary in every pass.
    """
    path, _ = tercile_cut_source(proc_dir)
    return core_stats.national_income_tercile_cuts(path)


def shared_input(proc_dir: str, name: str) -> str:
    """A processed file a pass shares with the primary run (fiar_tract and
    acs_analysis of the baseline year): under *proc_dir* on the primary pass;
    in a pass (PASS-1, ruling 2) the PRIMARY tree's copy, read-only through
    core_io.primary_input. sq2_hls resolves its inputs through this too."""
    if core_io.run_context().is_primary:
        return os.path.join(proc_dir, name)
    return core_io.primary_input(PROCESSED_DATA_DIR + name)


def tercile_cut_source(proc_dir: str) -> tuple[str, dict]:
    """The ONE file the income terciles are cut on, and the record of why.

    THE CUTS ARE NATIONAL-PRIMARY IN EVERY PASS.

    Under the primary pass this resolves exactly as it always did:
    `proc_dir/fiar_tract_B19013_<BASELINE_YEAR>.parquet`, with `proc_dir` the
    primary tree and the baseline 2023. Under a pass it resolves
    to the PRIMARY tree's file for the PRIMARY baseline year — not this run's.

    That is the point of the exercise. If each pass cut its own terciles, the
    same tract could be "low income" in the [2023, 2024] block and "medium" in
    the [2024, 2025] block purely because the cut points moved. The two
    intervals are reported side by side (docs/decisions_sq4.md, D-J item 3), and
    side-by-side bands that do not mean the same thing are worse than no bands.

    Returns the path and a manifest block, so a run RECORDS which file its bands
    came from instead of asserting that they were national.
    """
    ctx = core_io.run_context()
    if ctx.is_primary:
        path = os.path.join(
            proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=BASELINE_YEAR))
        note = "primary run: the cuts come from this run's own baseline file"
    else:
        primary_base = min(core_io.primary_years())
        path = os.path.join(
            ctx.repo_root, "data", "processed",
            FIAR_TRACT_FILENAME_TMPL.format(year=primary_base))
        note = (f"pass run ({ctx.pass_role}): the income-tercile cuts "
                f"are read from the PRIMARY tree's {primary_base} baseline, so "
                f"a tract's income band does not depend on which pass looked "
                f"at it")
    return path, {
        "income_tercile_cuts_source":
            core_io.project_relative(path, ctx.repo_root),
        "income_tercile_cuts_scope": "national-primary",
        "income_tercile_cuts_note": note,
        "pass_role": ctx.pass_role,
    }


def _income_tercile_masks(
    inc: np.ndarray, w: np.ndarray, *, local_ok: bool = False,
) -> tuple[dict[str, np.ndarray], float, float]:
    """
    Policy-weighted terciles of tract median household income (B19013), cut EXACTLY as
    10_SQ2_indicators.py's assign_income_groups() does (weight = baseline
    in-force policies). SINGLE source for EVERY tercile cut in this script -- which
    since 2026-08-07 means the HBS-by-tercile decomposition alone, the other
    consumers having moved to 10b_SQ2_robustness.py. It stays a shared helper
    because 10b reaches it directly (setting tr._PROC_DIR first), so a tract
    cannot land in a different low/medium/high band depending on which file asked.

    The cut POINTS come from the FULL national baseline panel (_national_income_tercile_
    cuts), NOT from the *inc*/*w* passed in, whenever INCOME_TERCILES_NATIONAL is set and
    main() has recorded proc_dir. That makes the bands scope-free: the FL/AZ/IL re-run
    (14_casestudies.py) reuses the SAME national dollar cuts instead of re-cutting
    on its FL/AZ/IL subsample. With the flag off the cut is the terciles of the *inc*/*w*
    actually passed (the active scope/sample). With the flag on but _PROC_DIR unset (main()
    not run, or a caller that forgot tr._PROC_DIR) the function RAISES, unless the caller
    passes local_ok=True and so asks for the local cut (D4.4): before, it silently became
    the subsample's own terciles - a second cut, against the one-cut rule.
    Either way membership uses inc <= lo_cut (low), lo_cut < inc <= hi_cut (medium), inc >
    hi_cut (high); NaN income falls in NO group.

    BOTH branches now cut with core_stats.weighted_quantiles (changed 2026-07-29,
    preregistration entry 3): the canonical branch reaches it through
    _national_income_tercile_cuts, and the fallback calls it directly, so both
    cuts share one tie order. The local branch STAYS, but only on request
    (local_ok=True): that is how tests reach this function on a plain import.

    Returns ({"low","medium","high"} -> boolean tract mask, lo_cut, hi_cut). Tracts with
    a missing (NaN) income fall in NO group (the caller reports the drop count).
    """
    has_inc = np.isfinite(inc)
    if INCOME_TERCILES_NATIONAL and _PROC_DIR is not None:
        lo_cut, hi_cut = _national_income_tercile_cuts(_PROC_DIR)
    elif INCOME_TERCILES_NATIONAL and not local_ok:
        raise RuntimeError(
            "_income_tercile_masks: INCOME_TERCILES_NATIONAL is set but _PROC_DIR is None, "
            "so the one national tercile cut cannot be read. Set tr._PROC_DIR (main() does), "
            "or pass local_ok=True to cut this sample on its own terciles deliberately.")
    else:
        lo_cut, hi_cut = core_stats.weighted_quantiles(
            inc[has_inc], w[has_inc], [100.0 / 3.0, 200.0 / 3.0])
    masks = {
        "low":    has_inc & (inc <= lo_cut),
        "medium": has_inc & (inc > lo_cut) & (inc <= hi_cut),
        "high":   has_inc & (inc > hi_cut),
    }
    return masks, float(lo_cut), float(hi_cut)


def compute_hbs(df: pd.DataFrame, tau_hat: float,
                premium_col: str = "median_premium") -> pd.DataFrame:
    """
    Translate tau_hat to the household level (proposal Section 3.3).
    Y* = premium / tau_hat, where *premium_col* MUST match the premium
    definition tau_hat was estimated on -- "median_premium" for the CBO
    definition (FIAR_median = median_premium/income) or "mean_premium" for
    the Choi definition (FIAR_mean = mean_premium/income), per
    FIAR_DEFINITION_COLS. Mixing premium definitions here (e.g. always using
    median_premium regardless of which FIAR_DEFINITION_COLS entry tau_hat came
    from) would silently bias Y* and therefore HBS.

    HBS(tau*) = share of households in B19001 classes whose midpoint < Y*,
    per tract (default: step function -- whole classes only). A linear-
    interpolation sensitivity variant (HBS_interp) is also reported: within
    the single bracket straddling Y* (by boundary, not midpoint), households
    are assumed uniformly distributed and only the sub-bracket share below Y*
    is counted.

    Returns
    -------
    pd.DataFrame
        One row per unit: unit_id, propertyState, Y_star, hh_total, HBS,
        HBS_low/mid/high (cut on B19001 bracket boundaries, so no class is
        split), and HBS_interp (sensitivity variant).
    """
    # PROVENANCE: no Hansen analogue — own addition (household-burden-share translation of tau_hat).
    Y_star = df[premium_col] / tau_hat

    below_step = pd.DataFrame(index=df.index)
    for col, mid in B19001_MIDPOINTS.items():
        below_step[col] = np.where(Y_star > mid, df[col], 0.0)

    below_interp = below_step.copy()
    for col, (lo, hi) in B19001_BOUNDS.items():
        straddles = (Y_star > lo) & (Y_star <= hi) & np.isfinite(hi)
        frac = ((Y_star - lo) / (hi - lo)).clip(0.0, 1.0)
        below_interp[col] = np.where(straddles, df[col] * frac, below_step[col])

    hh_total = df["hh_total"].replace(0, np.nan)
    out = pd.DataFrame({
        "unit_id": df["unit_id"], "propertyState": df["propertyState"],
        "Y_star": Y_star, "hh_total": df["hh_total"],
        "HBS": below_step[B19001_COLS].sum(axis=1) / hh_total,
        "HBS_low": below_step[HBS_LOW_COLS].sum(axis=1) / hh_total,
        "HBS_mid": below_step[HBS_MID_COLS].sum(axis=1) / hh_total,
        "HBS_high": below_step[HBS_HIGH_COLS].sum(axis=1) / hh_total,
        "HBS_interp": below_interp[B19001_COLS].sum(axis=1) / hh_total,
    })
    return out


def hbs_by_income_tercile(
    hbs: np.ndarray, inc: np.ndarray, w: np.ndarray,
) -> tuple[pd.DataFrame, np.ndarray, float, float]:
    """
    HBS on the SAME groups as 10_SQ2_indicators.py: policy-weighted national
    terciles of tract median household income. This is a DIFFERENT cut from compute_hbs()'s
    HBS_low/mid/high -- those partition the BURDENED HOUSEHOLDS by their own B19001 income
    band and so SUM to HBS. Here whole TRACTS are grouped by neighbourhood median income
    and the mean HBS WITHIN each tercile is reported: a CONDITIONAL mean, NOT an additive
    decomposition. The three group means do not sum to HBS; their POLICY-WEIGHTED average
    recovers the (policy-weighted) overall HBS. Per group we report n_tracts, the unweighted
    tract-mean HBS (same convention as the printed "Overall"), and the policy-weighted mean
    HBS (the 10_SQ2_indicators-consistent statistic).

    Returns (summary DataFrame low/medium/high; per-unit tercile-label array aligned to the
    inputs, "" for income-unmatched units; lo_cut, hi_cut).

    *hbs* is the HBS per unit, *inc* the unit's median household income and *w*
    its policy weight, all aligned.
    """
    # PROVENANCE: no Hansen analogue — own addition (HBS by income tercile).
    masks, lo_cut, hi_cut = _income_tercile_masks(inc, w)
    bands = {"low": (float("-inf"), lo_cut), "medium": (lo_cut, hi_cut), "high": (hi_cut,
                                                                                  float("inf"))}
    labels = np.full(len(hbs), "", dtype=object)
    rows = []
    for g in ("low", "medium", "high"):
        m = masks[g]
        labels[m] = g
        valid = m & np.isfinite(hbs)
        wv = w[valid]
        mean_uw = float(np.mean(hbs[valid])) if valid.any() else float("nan")
        mean_pw = float(np.sum(hbs[valid] * wv) / np.sum(wv)) if wv.sum() > 0 else float("nan")
        rows.append({
            "income_tercile": g, "income_lo": bands[g][0], "income_hi": bands[g][1],
            "n_tracts": int(m.sum()), "hbs_mean": mean_uw, "hbs_mean_pw": mean_pw,
        })
    return pd.DataFrame(rows), labels, lo_cut, hi_cut


def build_hbs_table(
    df: pd.DataFrame, results: dict[str, dict[str, Any]], q_col: str, premium_col: str,
) -> tuple[pd.DataFrame, pd.DataFrame] | None:
    """
    For the primary run: HBS(tau_hat) per tract, at CER's OWN estimated
    threshold, on CER's OWN estimation sample.

    CER is the threshold this translation is about. It is the extensive margin --
    whether a household keeps a policy at all -- so "how many households face a
    premium at or above tau_hat times their income" is the question its tau
    answers. CDI/DII condition on survival and have their own (different) breaks;
    translating one outcome's tau through another outcome's sample would describe
    neither.

    The sample comes from prepare_outcome_sample(), NOT from a second filter
    written here, so the households counted are exactly the ones the threshold was
    estimated on. *premium_col* is FIAR_DEFINITION_COLS's partner of *q_col* --
    compute_hbs()'s Y* = premium / tau_hat is only meaningful when the premium
    definition matches the FIAR definition tau_hat came from.

    This is a TRANSLATION of an estimate, not an estimate: it re-runs no
    regression, re-searches no threshold, and enters no verdict.

    Returns (per-unit frame, income-tercile summary), or None when CER did not
    estimate.
    """
    cer = results.get("CER")
    if cer is None or not cer.get("estimation_ok"):
        return None
    tau_hat = float(cer["tau_hat"])
    if not np.isfinite(tau_hat) or tau_hat <= 0:
        return None

    sub, _ = prepare_outcome_sample(df, "CER", q_col)
    sub = sub.reset_index(drop=True)
    needed = [premium_col, "hh_total", "median_hh_income", "unit_id",
              "propertyState"] + list(B19001_COLS)
    missing = [col for col in needed if col not in sub.columns]
    if missing:
        raise KeyError(
            f"build_hbs_table(): the assembled panel is missing {missing} -- HBS is a "
            f"B19001 household-bracket statistic and cannot be computed without them. "
            f"They come from fiar_tract_{BASELINE_YEAR}; check that Steps B/C did not "
            f"drop them.")

    hbs = compute_hbs(sub, tau_hat, premium_col).reset_index(drop=True)
    inc = sub["median_hh_income"].to_numpy(dtype=float)
    wt = sub["weight"].to_numpy(dtype=float)
    tercile_summary, labels, lo_cut, hi_cut = hbs_by_income_tercile(
        hbs["HBS"].to_numpy(dtype=float), inc, wt)

    hbs = hbs.assign(
        income_tercile=labels,
        median_hh_income=inc,
        weight=wt,
        fiar=sub[q_col].to_numpy(dtype=float),
        outcome="CER",
        tau_hat=tau_hat,
        premium_column=premium_col,
        fiar_definition="CBO",
        income_tercile_lo_cut=lo_cut,
        income_tercile_hi_cut=hi_cut,
    )
    tercile_summary = tercile_summary.assign(outcome="CER", tau_hat=tau_hat,
                                             fiar_definition="CBO")
    return hbs, tercile_summary


def print_hbs_report(hbs: pd.DataFrame, tercile_summary: pd.DataFrame) -> None:
    """HBS console block. Reporting only -- reads what build_hbs_table() computed.

    *hbs* is the HBS table, *tercile_summary* hbs_by_income_tercile's summary.
    Returns nothing."""
    tau = float(hbs["tau_hat"].iloc[0])
    overall_uw = float(hbs["HBS"].mean())
    wv = hbs["weight"].to_numpy(dtype=float)
    hv = hbs["HBS"].to_numpy(dtype=float)
    ok = np.isfinite(hv) & np.isfinite(wv)
    overall_pw = float(np.sum(hv[ok] * wv[ok])
                       / np.sum(wv[ok])) if ok.any() and wv[ok].sum() > 0 else float("nan")
    print(f"\nHousehold burden share at CER's threshold "
          f"(tau_hat = {fiar_ratio_to_pct(tau):.2f}% of income)")
    print(f"   Y* = {hbs['premium_column'].iloc[0]} / tau_hat: the income below which a "
          f"household's premium reaches tau_hat.")
    print(f"   HBS over {len(hbs):,} tracts: tract-mean {overall_uw:.3f}, "
          f"policy-weighted {overall_pw:.3f}")
    print(f"   {'tercile':<8} {'n_tracts':>9} {'HBS (tract-mean)':>18} {'HBS (policy-wt)':>17}")
    for _, r in tercile_summary.iterrows():
        print(f"   {r['income_tercile']:<8} {int(r['n_tracts']):>9,} "
              f"{r['hbs_mean']:>18.3f} {r['hbs_mean_pw']:>17.3f}")
    print("   (Conditional means by NEIGHBOURHOOD income tercile -- these do NOT sum to "
          "the overall HBS; the additive split is HBS_low/mid/high, which partitions the "
          "burdened households by their OWN B19001 bracket.)")

# #####################################################################
# 5  SPECIFICATIONS, VERDICTS AND LABELS
# #####################################################################


# =============================================================
# H3 ANALYTICAL CORE
# -------------------------------------------------------------
# The five stages the primary analysis runs for each of CER/CDI/DII. Each outcome
# is tested on its OWN raw p at alpha; there is no multiplicity correction and no
# family, because no claim here is a union across the three margins (D-A,
# 2026-08-20). Stages 1, 2a, 2b and the HC0 covariance are implemented
# in HANSEN CORE above; what lives HERE is marked (here):
#   STAGE 1   EXISTENCE -> existence_test()
#   STAGE 2   LOCATION  -> estimate_threshold() + the Hansen LR
#                          confidence set                          (no family:
#                          it locates the threshold, it tests nothing)
#   STAGE 3   REGIMES   -> the two fitted lines at tau_hat
#                          (here: regime_relationship)             (no family)
#   STAGE 4A  SLOPE     -> ONE-SIDED Delta-beta test (H0: Delta-beta <= 0) from
#                          the HC0 covariance AT tau_hat -- no bootstrap, no
#                          re-search of tau, no downward mirror
#                          (here: regime_relationship)              (Family 2)
#   STAGE 4B  LEVEL     -> the fitted-value discontinuity at tau_hat, PURELY
#                          DESCRIPTIVE: no p-value, no interval, no flag
#                          (here: regime_relationship)             (no family)
# plus the descriptive slope pattern, the weak-identification diagnostics, and
# the H3 verdict logic. Every function here is a pure calculation -- it never
# prints and never writes files (reporting/IO live in the orchestration + writer
# layer).
# =============================================================

H3_ALPHA: float = 0.05                 # significance level for the primary H3 verdict

# The CONFIRMATORY slope null, written out once and carried into every artefact
# (threshold_h3_summary.csv's slope_hypothesis column, the console report, and
# 10b's robustness rows) so that no reader has to infer the side from a column
# name. It is an INEQUALITY null: rejecting it licenses the H3 direction and
# nothing else. There is no downward mirror and no third family -- failing to
# reject yields H3_VERDICT_NO_SLOPE_INCREASE, never a "contradicted" verdict,
# because this test is not powered to establish the opposite sign.
SLOPE_HYPOTHESIS: str = (
    "H0: beta_above <= 0 OR delta_beta <= 0 vs H1: beta_above > 0 AND "
    "delta_beta > 0 (intersection-union test; two one-sided HC0 tests, each "
    "at alpha, no adjustment)")

# WHY AN INTERSECTION-UNION TEST NEEDS NO ADJUSTMENT (D-C, 2026-08-20).
# H3 is a CONJUNCTION: deterioration strengthens above tau means the slope
# steepens AND the above-threshold relationship is adverse. An IUT rejects the
# composite null only when BOTH one-sided tests reject at alpha, and its size
# is then at most alpha without any correction -- the conjunction is what
# makes rejection harder, not a multiplicity that needs paying for. This is a
# different fact from D-A (no Holm across outcomes); the two are unrelated and
# both hold.
SLOPE_HYPOTHESIS_COMPONENTS: str = (
    f"component 1: beta_above > 0 (deterioration rises with the threshold variable "
    f"above {GL.TAU_HAT}); component 2: delta_beta > 0 (the slope steepens at "
    f"{GL.TAU_HAT})")

# What multiplicity correction the confirmatory tests carry, written into every
# artefact so a reader never has to infer it from the absence of a column.
# AUTHOR DECISION 2026-08-20 (docs/decisions_sq2.md, D-A): none. CER, CDI and DII
# are three separate questions about three separate margins, each concluded on
# its own; no result in this project is a union claim across the three, so there
# is no family whose family-wise error rate a correction would protect.
# The two SPECIFICATIONS reported side by side per (candidate, outcome) since
# C2.3 (2026-08-20). Both are estimated on every run; which one is the thesis
# primary is recorded per row in primary_specification, not decided here.
SPEC_BIVARIATE: str = "bivariate"
SPEC_CENSORING: str = "censoring_controls"

# WHICH CENSORING CONTROL BELONGS TO WHICH OUTCOME (D-E, 2026-08-20).
# Each outcome is controlled for the bound ITS OWN measure runs into, and for
# nothing else. CDI is a coverage change, so the coverage cap; DII is a
# deductible change, so the deductible floor AND ceiling; CER is a policy
# COUNT and runs into neither, so its primary stays bivariate.
#
# CONTROL_COLS (homeownership, poverty, SFHA, pre-FIRM) stays OUT of the
# estimation, unchanged by this decision: those change the estimand rather
# than removing a mechanical bound (author decision 2026-08-10).
# PASS-1: the baseline year of the run (2023 primary, 2024 in the pass).
CENSORING_CONTROLS: dict[str, list[str]] = {
    "CER": [],
    "CDI": [f"share_at_building_cap_{BASELINE_YEAR}"],
    "DII": [f"share_at_min_deductible_{BASELINE_YEAR}",
            f"share_at_max_deductible_{BASELINE_YEAR}"],
}

# The COMPARISON control set: what each outcome gets when the question is
# "does this control matter here?" rather than "does this outcome need it?".
# CER takes the cap share so the one outcome with no censoring control of its
# own is still shown against one; DII takes it for the same reason CDI does.
COMPARISON_CONTROLS: dict[str, list[str]] = {
    "CER": [f"share_at_building_cap_{BASELINE_YEAR}"],
    "CDI": [],
    "DII": [f"share_at_building_cap_{BASELINE_YEAR}"],
}

# Which specification the THESIS reports as primary, per outcome. Recorded as
# data rather than decided in the writer, so a reader of the CSV can see it.
# THE TWO THRESHOLD CANDIDATES (D-F, 2026-08-20). Hansen (2000) Section 5
# compares candidate threshold variables by running the SAME test on each and
# reading the smaller p as the better-supported split. Both candidates get the
# identical specification here -- same model, same grid rule, same alpha, same
# five stages -- so the comparison is of the VARIABLE and of nothing else.
#
# Hansen's rule is reported DESCRIPTIVELY and decides nothing: FIAR remains
# the thesis threshold variable by preregistration, and poverty_rate is run
# beside it. Nothing downstream reads which p was smaller.
THRESHOLD_CANDIDATES: dict[str, str] = {
    "FIAR": "FIAR_median",
    "poverty": "poverty_rate",
}
HANSEN_CANDIDATE_RULE: str = (
    "Hansen (2000) Section 5: with two candidate threshold variables, the one "
    "with the smaller existence p is the better-supported split. DESCRIPTIVE "
    "here -- FIAR is the preregistered threshold variable and no result "
    "downstream reads this comparison.")

PRIMARY_SPECIFICATION: dict[str, str] = {
    "CER": SPEC_BIVARIATE,
    "CDI": SPEC_CENSORING,
    "DII": SPEC_CENSORING,
}

MULTIPLICITY_CORRECTION: str = GL.label("multiplicity_none")
# STAGE 2b: the reported threshold-location uncertainty measure.
#
# "Heteroskedastic" refers to ONE thing: the eta_hat_sq scaling that replaces the
# homoskedastic sighat in the LR statistic. It does NOT mean cluster-robust, and
# the set is not a bootstrap interval, a jump/kink-robust interval, or anything
# model-robust. The critical value assumes the primary analysis's independent-tract
# inference framework (DEPENDENCE_ASSUMPTION).
# The method string describes THE METHOD THAT RAN and nothing else: a method
# string that also narrates the option that did NOT run is a string a reader can
# misattribute. The kernel's diagnostic status is recorded in docs/decisions_sq2.md
# (D8); in the summary its only trace is the eta_diagnostic_nonpar2_bandwidth column.
TAU_CI_METHOD: str = ("Hansen heteroskedastic LR confidence set, "
                      "quadratic-regression nuisance-scale estimator (nonpar=1)")

TAU_CI_CONFIDENCE_LEVEL: float = LR_CONF_LEVEL
TAU_CI_METHOD_NOT_APPLICABLE_IMPOSED: str = (
    f"not applicable - threshold imposed from the {GL.label('CER', False)}")

WEAK_ID_MIN_REGIME_TRACTS: int = 30    # a regime with fewer tracts -> insufficient_common_support
WEAK_ID_FLAT_SSE_FRAC: float = 1e-4    # relative SSE drop below this -> objective_profile_flat

# --- readable-unit conversions (full precision kept in the data; these are for
#     display and for the human-readable columns of threshold_h3_summary.csv) ---
# FIAR is a decimal ratio (0.0100 = 1.00% of household income). CER/CDI/DII are
# decimal ratios too (0.01 = 1 percentage point). A slope beta = d(outcome ratio)
# / d(FIAR ratio); a 0.1-percentage-point rise in FIAR is a 0.001 rise in the FIAR
# ratio, so the outcome moves by beta*0.001 in ratio units = beta*0.1 in outcome
# percentage points. Hence slope_per_tenth_pp = 0.1 * beta. All three verified in
# tests/test_threshold_h3.py::TestUnitConversion.
FIAR_RATIO_TO_PCT: float = 100.0       # ratio -> % of income
OUTCOME_RATIO_TO_PP: float = 100.0     # ratio -> percentage points
FIAR_TENTH_PP_IN_RATIO: float = 0.001  # 0.1 percentage point of FIAR, in ratio units


def fiar_ratio_to_pct(x: float) -> float:
    """FIAR decimal ratio -> percent of household income (0.0100 -> 1.00).

    *x* is the ratio; returns x * FIAR_RATIO_TO_PCT."""
    return x * FIAR_RATIO_TO_PCT


def outcome_ratio_to_pp(x: float) -> float:
    """Outcome decimal ratio -> percentage points (0.01 -> 1.00).

    *x* is the ratio; returns x * OUTCOME_RATIO_TO_PP."""
    return x * OUTCOME_RATIO_TO_PP


def slope_per_tenth_pp(beta: float) -> float:
    """Regression slope (d outcome-ratio / d FIAR-ratio) expressed as the outcome
    change in PERCENTAGE POINTS associated with a 0.1-percentage-point rise in
    FIAR. = beta * FIAR_TENTH_PP_IN_RATIO * OUTCOME_RATIO_TO_PP = beta * 0.1."""
    return beta * FIAR_TENTH_PP_IN_RATIO * OUTCOME_RATIO_TO_PP


PLUS_ONE_SIDES: tuple[str, str, str] = ("two_sided", "greater", "less")


def _plus_one_bootstrap_p(diffs: np.ndarray, null_value: float = 0.0,
                          side: str = "two_sided") -> float:
    """Plus-one bootstrap p-value against *null_value*, from a bootstrap
    distribution *diffs* of the parameter. Every tail uses the plus-one estimator
    (1+count)/(1+n), so the p is never exactly 0 and never exceeds 1 (Davison &
    Hinkley 1997).

    side
      "two_sided"  H0: parameter = null_value. p = 2*min(F_le, F_ge), capped at 1.
                   Used by the H2 year-change test in 10b. H3 has no two-sided
                   family: Stage 4B is descriptive and Stage 4A is one-sided.
      "greater"    H0: parameter <= null_value  vs  H1: parameter > null_value.
                   p = (1 + #{draw <= null_value}) / (1 + n) -- the mass the
                   resampling distribution leaves on the null side of the
                   boundary. H3's confirmatory slope test (Family 2) is now
                   ANALYTIC (HC0, one-sided normal) and does not come through
                   here; this side remains for H2's one-sided readings.
      "less"       H0: parameter >= null_value  vs  H1: parameter < null_value.
                   p = (1 + #{draw >= null_value}) / (1 + n). NOT used by H3 --
                   the exploratory downward slope reading was deleted. Kept
                   because the estimator is general and H2 may take either side.

    The two-sided p is exactly min(1, 2*min(p_greater, p_less)), so storing the
    two one-sided values loses nothing: the two-sided value stays recoverable
    from the CSV without being reported as if it decided anything.

    """
    # PROVENANCE: Hansen thr_test.R L196, thr_het.R L227 — generalised; see the header's deviation
    # table.
    if side not in PLUS_ONE_SIDES:
        raise ValueError(f"side must be one of {PLUS_ONE_SIDES}, got {side!r}")
    d = diffs[np.isfinite(diffs)]
    n = len(d)
    if n == 0:
        return float("nan")
    p_greater = (1 + int(np.sum(d <= null_value))) / (1 + n)   # H1: parameter > null
    p_less = (1 + int(np.sum(d >= null_value))) / (1 + n)      # H1: parameter < null
    if side == "greater":
        return float(p_greater)
    if side == "less":
        return float(p_less)
    return float(min(2.0 * min(p_greater, p_less), 1.0))


# --- THE THRESHOLD PATTERN, COMPONENT-WISE (author decision D8, 2026-08-10) ---
# H3's evidence is reported as TWO SEPARATE COMPONENTS and never combined into a
# single test:
#
#   SLOPE  Delta-beta > 0, the one-sided HC0 test of Stage 4A. INFERENTIAL.
#   LEVEL  J = Yhat(tau+) - Yhat(tau-), the fitted level change at tau_hat.
#          DESCRIPTIVE: magnitude, sign and units only. No p-value, no SE-based
#          significance claim, no continuity test, no jump test.
#
# THERE IS NO COMPOSITE RULE. H3 is NOT "supported if slope OR level is
# significant", there is no omnibus p-value, and no combined significance rule
# exists anywhere in this file. The four labels below DESCRIBE the shape the
# fitted model took; they are not tests, they carry no p-value, and nothing reads
# them to decide a verdict.
# EVERY ONE OF THESE STRINGS OPENS WITH THE SAME MARKER. A reader who meets one
# of them in a table cell, a console line or a figure caption, with no
# surrounding context, must be able to tell immediately that it is not a verdict.
# The marker is a constant rather than four typed copies so it cannot drift.
H3_PATTERN_PREFIX: str = "DESCRIPTIVE (not an H3 verdict): "

# WHY THE LEVEL SHIFT IS DESCRIPTIVE, in the words that must travel with it.
# No separate formal continuity/jump test is conducted anywhere in this file, so
# the fitted discontinuity has no inferential status of any kind. This clause is
# appended to every pattern that mentions a level shift.
LEVEL_SHIFT_DESCRIPTIVE_CLAUSE: str = (
    "this level shift is descriptive because no separate formal continuity test "
    "is conducted")

H3_PATTERN_LEVEL_AND_SLOPE: str = (
    H3_PATTERN_PREFIX
    + "adverse level shift accompanied by post-threshold steepening; "
    + LEVEL_SHIFT_DESCRIPTIVE_CLAUSE
    + ", and only the slope steepening carries formal evidence")
H3_PATTERN_SLOPE_ONLY: str = (
    H3_PATTERN_PREFIX
    + "adverse intensification primarily through slope steepening")
H3_PATTERN_LEVEL_ONLY: str = (
    H3_PATTERN_PREFIX
    + "no formal evidence of post-threshold slope steepening is detected; the "
      "fitted model nevertheless displays a positive level shift at the "
      "estimated threshold; "
    + LEVEL_SHIFT_DESCRIPTIVE_CLAUSE)
H3_PATTERN_NEITHER: str = (
    H3_PATTERN_PREFIX
    + "threshold existence may be detected, but the estimated regime pattern "
      "does not show the adverse form anticipated by H3")

# What counts as "little/no fitted level shift" for the DESCRIPTIVE label only.
# It gates no test and enters no verdict; it exists so the label does not call a
# numerically negligible fitted difference an "adverse level shift". Expressed in
# the outcome's own ratio units.
H3_LEVEL_SHIFT_NEGLIGIBLE: float = 1e-4


def describe_level_shift(level_shift: float,
                        slope_increase_supported: bool) -> str:
    """The thesis-facing sentence about the fitted level shift, with magnitude.

    DESCRIPTIVE. This is the only place the fitted discontinuity is turned into
    prose, so the caveat cannot be lost by a caller writing its own sentence. The
    magnitude is stated in PERCENTAGE POINTS, the unit every outcome is reported
    in, and the reason the quantity is descriptive is stated in the same breath
    rather than in a footnote a reader may not reach.

    It states no p-value, no significance, and no support for H3 -- there is no
    formal continuity/jump test in this file for it to report.
    """
    if not np.isfinite(level_shift):
        return "Fitted level shift at the estimated threshold: not available."
    pp = outcome_ratio_to_pp(level_shift)
    direction = "positive" if level_shift > 0 else (
        "negative" if level_shift < 0 else "zero")
    slope_clause = ("Formal evidence of post-threshold slope steepening is "
                    "detected." if slope_increase_supported else
                    "No formal evidence of post-threshold slope steepening is "
                    "detected.")
    return (f"{slope_clause} The fitted model "
            f"{'nevertheless ' if not slope_increase_supported else ''}displays a "
            f"{direction} level shift of approximately {abs(pp):.2f} percentage "
            f"points at the estimated threshold; "
            f"{LEVEL_SHIFT_DESCRIPTIVE_CLAUSE}.")


def describe_threshold_pattern(level_shift: float,
                               slope_increase_supported: bool) -> str:
    """The component-wise description of the fitted threshold pattern.

    DESCRIPTIVE ONLY. *level_shift* is the fitted-value difference at tau_hat and
    contributes its SIGN and MAGNITUDE, never a significance claim -- Stage 4B
    attaches no inference to it and this function invents none.
    *slope_increase_supported* is Stage 4A's one-sided result,
    already computed; it is read, not recomputed.

    "Adverse" for the level component means a POSITIVE fitted shift, because
    every outcome is oriented so that positive = erosion (INDICATOR_META).
    """
    if not np.isfinite(level_shift):
        return H3_PATTERN_NEITHER if not slope_increase_supported else H3_PATTERN_SLOPE_ONLY
    adverse_level = level_shift > H3_LEVEL_SHIFT_NEGLIGIBLE
    if adverse_level and slope_increase_supported:
        return H3_PATTERN_LEVEL_AND_SLOPE
    if slope_increase_supported:
        return H3_PATTERN_SLOPE_ONLY
    if adverse_level:
        return H3_PATTERN_LEVEL_ONLY
    return H3_PATTERN_NEITHER


def describe_slope_pattern(beta_below: float, beta_above: float) -> str:
    """
    PURELY DESCRIPTIVE point-estimate pattern -- reports what the two fitted
    slopes LOOK like, with NO significance gate and NO inferential category. It
    is a plain-language reading of beta_below and beta_above and nothing more;
    the statistical evidence is carried solely by the Stage-4A p-values, which
    are reported beside it and never merged into it.

    The significance-gated shape classifier this used to sit beside was deleted:
    a label that encodes a test result reads as a finding, and the fitted
    equations plus Delta-beta already say what it said.

    """
    # PROVENANCE: no Hansen analogue — own addition (see the header).
    def sign(b: float) -> str:
        return "positive" if b > 0 else ("negative" if b < 0 else "zero")
    if not (np.isfinite(beta_below) and np.isfinite(beta_above)):
        return "n/a"
    # "near-zero" if the above slope is small relative to the below slope (or ~0).
    near_zero = (abs(beta_above) < 0.5 * abs(beta_below)) if beta_below != 0 else (abs(beta_above)
                                                                                   < 1e-9)
    above = f"near-zero/slightly {sign(beta_above)}" if near_zero and beta_above != 0 else (
        "near zero" if near_zero else sign(beta_above))
    return GL.label("slope_pattern").format(below=sign(beta_below), above=above)


# H3 VERDICT -- the four mutually exclusive categories, and the ONLY values
# outcome_h3_verdict takes. It depends on EXACTLY TWO inputs: the threshold-
# existence criterion and the one-sided positive slope-change criterion, each
# on its own raw p at alpha, uncorrected. Nothing else may
# enter it -- in particular the estimated fitted-value discontinuity never can,
# because it carries no inference at all.
# Carried in every summary row beside the fitted discontinuity, so the artefact
# states the quantity's status rather than relying on the reader knowing it.
LEVEL_SHIFT_INFERENTIAL_STATUS: str = (
    "DESCRIPTIVE ONLY - no formal continuity/jump test is conducted; the fitted "
    "level shift carries no p-value, no standard error, no confidence interval "
    "and no multiplicity correction, and it reaches no H3 verdict")

# THE JUMP-TEST NOTE, carried as a column on every row so the caveat travels
# with the number instead of living only in a docstring a CSV reader never
# opens (D-D, 2026-08-20).
LEVEL_JUMP_NOTE: str = (
    "delta-method test conditional on the jump specification (Hansen 2000, "
    "Lemma A.12; tau treated as known); not a test for the presence of a "
    "discontinuity; under a kink the estimate is uninformative (Hidalgo, Lee & "
    "Seo 2019, Prop. 1, Remark 1)")
LEVEL_JUMP_NOTE_CONTROLLED: str = (
    "NOT COMPUTED for a controlled specification: with controls in the design "
    "the fitted value at tau depends on where the controls are evaluated, and "
    "this stage fixes no such convention. " + LEVEL_JUMP_NOTE)

H3_VERDICT_SUPPORTED = "H3 supported"
H3_VERDICT_NO_THRESHOLD = "H3 not supported - no threshold evidence"
H3_VERDICT_NO_SLOPE_INCREASE = "H3 not supported - no evidence of slope steepening"
# D-C (2026-08-20): the case the four-verdict rule could not express -- the
# slope DOES steepen, but from one adverse-negative level to a less negative
# one, so deterioration is not rising with FIAR above tau. Calling that "H3
# supported" would report a direction the fit does not show.
H3_VERDICT_SLOPE_UP_BUT_NOT_ADVERSE = (
    f"H3 not supported - slope increases above {GL.TAU_HAT} but deterioration does "
    f"not rise with the threshold variable (beta_above <= 0)")
H3_VERDICT_INSUFFICIENT = "Threshold estimate not interpretable / estimation failed"

H3_VERDICTS: tuple[str, str, str, str, str] = (
    H3_VERDICT_SUPPORTED, H3_VERDICT_NO_THRESHOLD,
    H3_VERDICT_NO_SLOPE_INCREASE, H3_VERDICT_SLOPE_UP_BUT_NOT_ADVERSE,
    H3_VERDICT_INSUFFICIENT)


def compute_weak_id_flags(
    tau_hat: float, grid: np.ndarray | None, sse_seq: np.ndarray | None,
    sse_null: float | None, n_low: int, n_high: int,
) -> dict[str, Any]:
    """
    Identification diagnostics read off the THRESHOLD OBJECTIVE itself.

    These are DIAGNOSTICS, not hypothesis tests, and only the two "hard" ones
    reach the verdict (as the fourth category, "not interpretable"). Everything
    that depended on the retired pairs bootstrap is gone: the percentile-CI
    width, the bootstrap tau SD/IQR/modal share, the multimodality flag, the
    bootstrap-failure rate, and the counts of counties per regime -- the last
    because county structure no longer defines this file's inference at all.

    A CI-WIDTH FLAG IS DELIBERATELY ABSENT rather than recomputed on the Stage-2b
    LR set. The LR set already reports its own width honestly -- outer bounds,
    component count, and a full-support flag that says outright when the criterion
    failed to localise the threshold. Turning that into a pass/fail
    "identification" flag would add a threshold-on-a-threshold with no basis in
    Hansen, and would let a Stage-2b quantity leak into a diagnostic that sits
    beside the verdict.

    Flags:
      threshold_at_grid_boundary   -- tau_hat sits at the first/last candidate
      objective_profile_flat       -- SSE barely improves at tau_hat vs the null
      insufficient_common_support  -- a regime has < WEAK_ID_MIN_REGIME_TRACTS tracts

    *tau_hat* is the estimated threshold, *grid* the candidates, *sse_seq* the
    SSE at each candidate and *sse_null* the null model's SSE (any of these None:
    that flag stays False); *n_low* and *n_high* are the tracts per regime.
    Returns the three flags plus weak_identification_flag,
    weak_identification_reason and weak_identification_hard.
    """
    # PROVENANCE: no Hansen analogue — own addition (see the header).
    flags: dict[str, Any] = {
        "threshold_at_grid_boundary": False,
        "objective_profile_flat": False,
        "insufficient_common_support": min(n_low, n_high) < WEAK_ID_MIN_REGIME_TRACTS,
    }
    if grid is not None and len(grid) > 0:
        flags["threshold_at_grid_boundary"] = bool(tau_hat <= grid[0] or tau_hat >= grid[-1])
    if sse_seq is not None and sse_null is not None and sse_null > 0:
        rel_drop = (sse_null - float(np.min(sse_seq))) / sse_null
        flags["objective_profile_flat"] = bool(rel_drop < WEAK_ID_FLAT_SSE_FRAC)

    reasons = {
        "threshold_at_grid_boundary": "located at the candidate-support boundary",
        "objective_profile_flat": "objective profile is flat (threshold barely improves fit)",
        "insufficient_common_support": "a regime has few tracts (insufficient common support)",
    }
    fired = [reasons[k] for k in reasons if flags.get(k)]
    flags["weak_identification_flag"] = bool(fired)
    flags["weak_identification_reason"] = "; ".join(fired) if fired else ""
    # Problems that make the regime split itself untrustworthy -> verdict D.
    flags["weak_identification_hard"] = bool(
        flags["threshold_at_grid_boundary"] or flags["objective_profile_flat"]
        or flags["insufficient_common_support"])
    return flags


def assign_h3_verdict(
    estimation_ok: bool, identification_ok: bool,
    existence_supported: bool, beta_above_supported: bool,
    slope_increase_supported: bool,
) -> str:
    """The FIVE mutually exclusive H3 verdicts (Stage 5), in precedence order.

      D   estimation failed / hard identification issue  -> INSUFFICIENT
      B   existence test does not reject                 -> NO_THRESHOLD
      C1  slope rejects, beta_above does not             -> SLOPE_UP_BUT_NOT_ADVERSE
      C2  slope test does not reject                     -> NO_SLOPE_INCREASE
      A   all three supported                            -> SUPPORTED

    THREE TEST RESULTS DECIDE H3: the existence result and the intersection-union
    pair - the one-sided positive slope change and the one-sided positive
    beta_above (D-C, 2026-08-20) - each tested on its own raw p at alpha with no
    multiplicity correction (D-A, 2026-08-20). In particular:

      * the estimated fitted-value discontinuity CANNOT appear here. It carries
        no p-value by decision, so there is nothing for a verdict to read;
      * a NEGATIVE Delta-beta produces C2, not a category of its own. The
        confirmatory test is directional, so failing it means "not supported" --
        it licenses no claim about the opposite direction, and no verdict here
        makes one.

    *estimation_ok* and *identification_ok* gate D; *existence_supported*,
    *slope_increase_supported* and *beta_above_supported* are the three test
    results. Returns one of the H3_VERDICT_* strings."""
    # PROVENANCE: no Hansen analogue — own addition (see the header).
    if not estimation_ok or not identification_ok:
        return H3_VERDICT_INSUFFICIENT
    if not existence_supported:
        return H3_VERDICT_NO_THRESHOLD
    # ORDER MATTERS between the next two. C1 is reached only when the slope DOES
    # steepen, so it names the specific pattern -- steepening toward a
    # non-adverse slope -- rather than being absorbed into the generic C2.
    if slope_increase_supported and not beta_above_supported:
        return H3_VERDICT_SLOPE_UP_BUT_NOT_ADVERSE
    if not slope_increase_supported:
        return H3_VERDICT_NO_SLOPE_INCREASE
    return H3_VERDICT_SUPPORTED


# =============================================================
# PRIMARY H3 ORCHESTRATION
# -------------------------------------------------------------
# CER/CDI/DII are estimated symmetrically -- each gets its OWN threshold, the
# same bivariate fully-switching model (MODEL_SPECIFICATION), and the same
# three steps. National scope, CBO FIAR only. What lives in
# 10b_SQ2_robustness.py is its ACTUAL variant list -- choi_fiar,
# regime_floor_0.025, regime_floor_0.10, trim_0.15_legacy, imposed_cer_tau,
# building_only, combined_deductible (DII only, SQ2-DED) -- plus the H2
# year-change test; see its module docstring.
# =============================================================

H3_OUTCOMES: list[str] = ["CER", "CDI", "DII"]
# D2 (2026-10-01): the glossary names; the margin lives in sample_definition and
# realised_estimand, not in the label.
H3_OUTCOME_LABEL: dict[str, str] = {k: GL.label(k, False) for k in ("CER", "CDI", "DII")}
# Count-FREE margin descriptions only (Task 3): the realised sample counts and
# the actual full-exit contribution are appended at runtime by
# _sample_definition_string(), so no CSV string ever asserts a sample property
# (e.g. "full-exit tracts retained") that this run's data does not have.
H3_OUTCOME_SAMPLE: dict[str, str] = {
    "CER": "extensive margin: baseline tracts with >=1 baseline policy",
    "CDI": (f"intensive margin: survivor tracts with >= {MIN_POLICIES_BOTH_YEARS} "
            f"in-force policies in BOTH {OUTCOME_YEARS[0]} and {OUTCOME_YEARS[1]}"),
    "DII": (f"intensive margin: survivor tracts with >= {MIN_POLICIES_BOTH_YEARS} "
            f"in-force policies in BOTH {OUTCOME_YEARS[0]} and {OUTCOME_YEARS[1]}"),
}


def _sample_definition_string(
    outcome: str, n_tracts: int, n_before_completeness_filter: int, n_full_exit_retained: int,
    threshold_variable: str = "FIAR",
) -> str:
    """Assemble the sample_definition from the REALISED counts (Task 3.3), so the
    CSV describes the estimation sample as it actually is, not as constructed."""
    base = H3_OUTCOME_SAMPLE[outcome]
    counts = (f"{n_tracts:,} tracts estimated "
              f"(of {n_before_completeness_filter:,} before dropping rows with a "
              f"missing outcome or {_q_name(threshold_variable)})")
    if outcome == "CER":
        exit_note = (f"{n_full_exit_retained:,} full-market-exit tracts (CER=1) retained"
                     if n_full_exit_retained > 0
                     else "NO full-market-exit tracts survive into the estimation sample in "
                          "this run -- CER identified off partial exit only")
        return f"{base}; {counts}; {exit_note}"
    return f"{base}; {counts}"


def _realised_estimand(outcome: str, n_full_exit_retained: int) -> str:
    """The estimand the CER/CDI/DII regression ACTUALLY identifies in THIS run
    (Item 2). The CER FORMULA (n_0-n_1)/n_0 is unchanged, but when no full-exit
    tract survives the control filter the estimated relationship captures
    PROPORTIONAL policy-count decline only -- no complete tract-level exit is
    represented -- so it is not an extensive-margin (exit) model in this run."""
    if outcome == "CER":
        if n_full_exit_retained > 0:
            return (f"policy-count decline including {n_full_exit_retained:,} complete "
                    f"tract-level exit(s) (CER=1): extensive + intensive margin")
        return ("proportional policy-count decline ONLY; NO complete tract-level exits are "
                "represented (no full-exit tract survives the completeness filter)")
    if outcome == "CDI":
        return "per-policy coverage decline among survivor tracts (intensive margin)"
    return "per-policy building deductible increase among survivor tracts (intensive margin)"


def _q_name(threshold_variable: str) -> str:
    """The threshold variable as sample_definition names it: FIAR, or the
    glossary's poverty share."""
    return GL.label("poverty", False) if threshold_variable == "poverty" else "FIAR"


def _realised_outcome_label(outcome: str, n_full_exit_retained: int) -> str:
    """The glossary label of *outcome*. It asserts no margin: whether CER keeps
    complete exits in this run is stated by realised_estimand (D2, 2026-10-01;
    until then the CER label carried a qualifier when no exit survived)."""
    return H3_OUTCOME_LABEL[outcome]

# #####################################################################
# 6  OUTPUT LAYOUT (where this stage writes)
# #####################################################################


# --- WHERE THIS STAGE WRITES  (D-RULE, 2026-08-02) ---
# The boundary rule: canonical RESULT TABLES live under output/tables/, run logs
# under output/logs/, and data/processed/ holds INTERMEDIATE artefacts. This stage
# produces both kinds, so it has two output directories rather than one:
#
#   results_dir  threshold_h3_summary.csv, threshold_h3_hbs.csv and the manifest
#                — the thesis-ready tables and the record that ties them to a
#                commit. Under output/tables/sq2/primary/, and therefore version-tracked.
#   proc_dir     the per-outcome regime panels, bootstrap draws, LR profiles and
#                the W6 residual diagnostics — figure INPUTS, regenerated by any
#                re-run, and large. They stay in data/processed/.
#
# Before 2026-08-02 both went to data/processed/, which is why the citable
# threshold tables were the only SQ2 results not under output/tables/ and were
# invisible to git. Smoke mirrors the whole layout under data/processed/smoke/,
# the same convention 12_SQ4_equity.resolve_run_paths uses, so a smoke run can
# never land on a citable path.
SQ2_RESULTS_SUBDIR: str = os.path.join("output", "tables", "sq2", "primary")
SMOKE_SUBDIR: str = os.path.join("data", "processed", "smoke")


def resolve_out_dirs(mode: str, base_dir: str) -> dict[str, str]:
    """The two directories this stage writes, for *mode*.

    final -> output/tables/sq2/primary (results) and data/processed (intermediates)
    smoke -> both mirrored under data/processed/smoke/, so nothing a smoke run
             writes can collide with a citable artefact.

    *mode* is "final" or "smoke" (anything else raises ValueError), *base_dir*
    the root the directories sit under. Returns {results_dir, proc_dir}.
    """
    if mode not in ("smoke", "final"):
        raise ValueError(f"mode must be 'smoke' or 'final', got {mode!r}")
    final = {"results_dir": os.path.join(base_dir, SQ2_RESULTS_SUBDIR),
             "proc_dir": os.path.join(base_dir, PROCESSED_DATA_DIR)}
    if mode == "final":
        return final
    root = os.path.join(base_dir, SMOKE_SUBDIR)
    return {k: os.path.join(root, os.path.relpath(p, base_dir))
            for k, p in final.items()}


PAIR_ELIGIBILITY_DELTA_FILENAME = "pair_eligibility_delta.csv"


THRESHOLD_H3_SUMMARY_FILENAME = core_io.THRESHOLD_H3_SUMMARY_TABLE
#: STAGE 2b REPLACEMENT (2026-08-22). Two NEW tables; the summary above is
#: untouched -- no column added, none renamed -- so every existing reader
#: keeps working and the HLS set is additive.
THRESHOLD_H3_HLS_SET_FILENAME = core_io.THRESHOLD_H3_HLS_SET_TABLE
THRESHOLD_H3_HLS_GRID_FILENAME = core_io.THRESHOLD_H3_HLS_GRID_TABLE

#: The header comment written at the top of threshold_h3_hls_set.csv.
#: THREE DEFINITIONS THE COLUMN NAMES DO NOT CARRY (author, 2026-08-23).
HLS_SET_HEADER_COMMENT: str = (
    "# threshold_h3_hls_set.csv - Hidalgo, Lee & Seo (2019) grid-bootstrap "
    "95 % confidence set for the threshold, one row per cell.\n"
    "# Definitions (author decision 2026-08-23):\n"
    "#   hls_set_low / hls_set_high  OUTER HULL: min and max of the accepted "
    "gamma, the Hansen LR convention already used by tau_ci_low/high. When "
    "hls_n_components > 1 some gamma between them was REJECTED.\n"
    "#   hls_set_width_pp            MEASURE of the accepted region: the sum "
    "of the component widths, NOT hls_set_high - hls_set_low. The two differ "
    "on a disconnected set and the measure is the honest one.\n"
    "#   hls_n_components            number of connected components; the "
    "components themselves are derivable from threshold_h3_hls_grid.csv.\n"
    "#   mandatory_points_coincident survivors that coincide with a reference-grid "
    "point (or with each other) and are counted once in the union, so that "
    "G = n_reference + n_survivors - mandatory_points_coincident exactly (X-019).\n"
    "# Set = {gamma on the full Stage-2 grid : QLR_n(gamma)/xi_hat <= "
    "interpolated F*_n(0.95|gamma)}; xi_hat once at tau_hat (A.4 READING); "
    "STEP 2 = V1 (A.5 DEVIATION); bandwidth = 2.344 s_q n^(-1/5) (A.3).\n")


def hls_set_header_comment(filename: str) -> str:
    """HLS_SET_HEADER_COMMENT with its first line naming *filename* (parked
    2026-08-23, closed D4.1): 10b writes the same definitions above
    threshold_h3_hls_set_b999.csv, whose header used to name the B = 399 file.
    Returns the header text; for THRESHOLD_H3_HLS_SET_FILENAME it is the
    constant unchanged."""
    return HLS_SET_HEADER_COMMENT.replace(
        f"# {THRESHOLD_H3_HLS_SET_FILENAME} - ", f"# {filename} - ", 1)


THRESHOLD_H3_CANDIDATE_FILENAME = "threshold_h3_candidate_comparison.csv"
THRESHOLD_H3_POVERTY_MISSING_FILENAME = "threshold_h3_poverty_missing_profile.csv"
# NOTE (W6, 2026-07-31): this manifest is NOT part of the frozen SQ2 baseline —
# tests/baseline/sq2_current watches sq2_indicators_manifest.json and
# sq2_robustness_manifest.json, not this one. The W6 diagnostic files therefore
# extend its outputs list without needing a ledger licence. 10b_SQ2_robustness,
# whose manifest IS watched, calls neither run_h3_analysis nor
# estimate_outcome_h3 (it mirrors them), so it does not inherit these files and
# its outputs list is unchanged.
THRESHOLD_H3_MANIFEST_FILENAME = "threshold_h3_manifest.json"
THRESHOLD_H3_PANEL_TMPL = core_io.THRESHOLD_H3_PANEL_FILENAME_TMPL
# W6 (2026-07-31): residual diagnostics of the FINAL fitted two-regime model, and
# the per-regime VIF table that extends the watched sq2_collinearity_by_regime
# (10b's; 10b stopped writing it 2026-08-10, the frozen baseline copy stands).
# NEW files: nothing frozen in the SQ2 baseline is touched, and the later
# 13_figures step reads these for the per-regime QQ / Tukey-Anscombe panels.
THRESHOLD_H3_RESID_DIAG_TMPL = "threshold_h3_residual_diagnostics_{stem}.parquet"
THRESHOLD_H3_REGIME_VIF_TMPL = "threshold_h3_regime_vif_{stem}.csv"
# Hansen (2000) concentrated objective over the SAME trimmed grid the argmin was
# taken on: SSE(gamma), LR_n(gamma) and the heteroskedasticity-robust LR*_n(gamma).
# Nothing here selects tau_hat and nothing here enters a verdict. This file is
# the AUTHORITATIVE form of the Stage-2b confidence set: `accepted_robust` is one
# flag per candidate, so a disconnected set stays disconnected, whereas the
# summary row can only carry outer bounds plus the flags that qualify them. It is
# also the input to 13_figures.py's LR-profile figure. The homoskedastic LR_n
# column is kept beside LR*_n for comparison only; the reported set is the
# HETEROSKEDASTIC one, and its critical value assumes independent tracts.
THRESHOLD_H3_LR_PROFILE_TMPL = core_io.THRESHOLD_H3_LR_PROFILE_FILENAME_TMPL
def intermediates_stem(outcome: str, threshold_variable: str,
                       specification: str) -> str:
    """The identity of ONE estimated cell, as a filename fragment.

    Until 2026-08-21 the four intermediates above were stemmed on the OUTCOME
    alone and only one cell was allowed to write them -- FIAR/bivariate, chosen
    because the regime-fit figures draw a bare line and a controlled fit's panel
    would not lie on it. Every other consumer then inherited that choice by
    accident: the DII diagnostic's residual structure, the eta and trim
    diagnostics and the status report all opened `..._DII.parquet` and got the
    bivariate cell without ever saying so. For CDI and DII the thesis primary is
    the CONTROLLED cell, so the Moran's I in the limitation paragraph described a
    specification the thesis does not headline. (Commit 2b was this bug surfacing
    as a mystery drift.)

    Now every cell writes its own set and the stem carries the cell's identity,
    so no consumer can select a cell without naming it. `intermediates_stem` is
    exported for exactly that reason: a reader builds the stem from the same
    function the producer used, or it reads the value out of
    threshold_h3_summary.csv's `intermediates_stem` column.

    *outcome*, *threshold_variable* and *specification* name the cell. Returns
    "<outcome>_<threshold_variable>_<specification>".
    """
    return f"{outcome}_{threshold_variable}_{specification}"


# Household-level translation of the CER threshold (per-unit HBS(tau_hat)).
THRESHOLD_H3_HBS_FILENAME = core_io.THRESHOLD_H3_HBS_TABLE

SMOKE_N_BOOT: int = 100      # smoke mode: enough to wire/validate, NOT valid for inference
FINAL_N_BOOT: int = 2000     # final mode: thesis-grade bootstrap draws

# #####################################################################
# 7  CELLS AND THE STAGE LOOP (W6 diagnostics, cell estimator, HLS set)
# #####################################################################


# --- W6 — RESIDUAL DIAGNOSTICS FOR THE FITTED TWO-REGIME MODEL ---
# WHY THERE IS NO RESET HERE, AND WHY THAT IS NOT AN OMISSION.
#
# RESET asks whether a model that asserts LINEARITY has missed a nonlinearity. It
# is the right question for the SQ4 gradients and for 09c's bivariate slopes,
# because those models do assert a straight line. It is the wrong question here:
# the threshold IS the modelled nonlinearity. A pooled-linear RESET run on this
# sample would reject precisely WHERE a threshold exists, so a rejection would be
# evidence FOR the specification and could not distinguish "the break is real"
# from "the break is misplaced". Reporting it would invite exactly that
# misreading.
#
# Specification here is carried by the sup-LM existence test, which asks whether
# a threshold exists at all against the no-threshold null. There is no second restriction to test:
# the
# model is bivariate and fully switching, so it imposes none.
#
# What IS computed below is the part of the canon that transfers unchanged:
# per-observation influence, the regime split, and block Moran's I of the
# residuals. Since D4 the Moran statistic is a MEASURED CAVEAT rather than a
# justification: the primary H3 analysis assumes independent tracts
# (DEPENDENCE_ASSUMPTION), so residual spatial correlation is something this
# export lets a reader see and weigh, not something the estimator absorbs.
#
# Normality is not tested here. Stage 4A's one-sided p is a large-sample HC0
# normal approximation and Stage 1's p comes from a wild bootstrap, so neither
# assumes Gaussian errors; the per-observation export exists as an OUTLIER screen. The per-
# observation export exists so the later
# 13_figures step can draw a PER-REGIME QQ plot as an outlier screen.
#
# Diagnostics are REPORTED.

def vif(target: np.ndarray, X: np.ndarray) -> float:
    """VIF of *target* in the weighted design [1, X]: 1/(1 - R2_weighted).

    The SAME definition as the former 10b_SQ2_robustness._weighted_vif, which
    produced the watched sq2_collinearity_by_regime.csv (both went with 10b's
    collinearity diagnostic on 2026-08-10; the frozen baseline copy of the CSV
    stands) — deliberately so, because the W6
    per-regime table extends that one and the two must be readable side by side.
    It is re-stated here rather than imported because 10b imports THIS module, not
    the other way round, and because touching 10b risks moving a watched artefact
    for no analytical gain.

    Returns 1.0 when there is nothing to be collinear with, inf when the other
    columns explain the target exactly, NaN when the target has no weighted
    variance to explain.
    """
    if X.size == 0 or X.shape[1] == 0:
        return 1.0
    Z = np.column_stack([np.ones_like(target), X])
    try:
        coef = np.linalg.solve(Z.T @ Z, Z.T @ target)
    except np.linalg.LinAlgError:
        return float("nan")
    resid = target - Z @ coef
    sse = float(resid @ resid)
    tbar = float(np.mean(target))
    sst = float(np.sum((target - tbar) ** 2))
    if not (sst > 0):
        return float("nan")
    r2 = 1.0 - sse / sst
    return float("inf") if r2 >= 1.0 else float(1.0 / (1.0 - r2))


def regime_residual_diagnostics(fit: dict, below: np.ndarray,
                                ) -> dict[str, np.ndarray]:
    """Leverage, studentised residual and Cook's D for the fitted OLS model.

    The two-regime fit is UNWEIGHTED OLS on the stacked design Z (one tract, one
    observation, since D4), so the hat matrix is H = Z (Z'Z)^-1 Z' and its
    diagonal is

        h_i = z_i' (Z'Z)^-1 z_i

    computed by einsum without materialising H (n is ~25,000 per outcome, so the
    n x n matrix is ~5 GB and entirely unnecessary). sum_i h_i = k holds exactly
    and is asserted in the unit tests.

    Studentisation and Cook's D use the SAME definitions as the family-A battery
    in 12b and the family-B one in 09c -- those two still carry weights, and these
    formulas are their w_i = 1 case, so a Cook's D means one thing across all
    three families:

        sigma^2 = sum_i r_i^2 / (n - k)
        r*_i    = r_i / (sigma sqrt(1 - h_i))
        D_i     = (r*_i^2 / k) * h_i / (1 - h_i)

    *fit* is the two-regime fit (Z, resid), *below* the boolean regime mask.
    Returns {leverage, std_resid, cooks_d, regime_below, k_params, sigma2}.
    """
    Z, resid = fit["Z"], fit["resid"]
    n, k = Z.shape
    ZtZ = Z.T @ Z
    try:
        ZtZ_inv = np.linalg.inv(ZtZ)
    except np.linalg.LinAlgError:
        ZtZ_inv = np.linalg.pinv(ZtZ)
    h = np.einsum("ij,ij->i", Z @ ZtZ_inv, Z)
    one_minus_h = np.clip(1.0 - h, 1e-12, None)
    sigma2 = float(resid @ resid) / max(n - k, 1)
    std_resid = (resid / (np.sqrt(sigma2) * np.sqrt(one_minus_h))
                 if sigma2 > 0 else np.zeros_like(resid))
    cooks = (std_resid ** 2 / k) * (h / one_minus_h)
    return {"leverage": h, "std_resid": std_resid, "cooks_d": cooks,
            "regime_below": below.astype(int), "k_params": k, "sigma2": sigma2}


def regime_vif_table(q: np.ndarray, X: np.ndarray,
                     below: np.ndarray, outcome: str, tau_hat: float,
                     x_names: list[str] | None = None,
                     q_name: str = "fiar",
                     ) -> pd.DataFrame:
    """Per-regime VIF for FIAR **and for every control**, one row per predictor.

    WHAT THIS ADDS TO THE WATCHED TABLE, AND WHAT IT DOES NOT DUPLICATE.
    sq2_collinearity_by_regime.csv (written by 10b until 2026-08-10, and part of
    the frozen SQ2 baseline) already reports, per outcome x regime: the weighted correlation of
    FIAR with each control, and FIAR's OWN VIF in the control design. What it does
    not report is the VIF of each CONTROL — i.e. whether the controls are collinear
    with one another within a regime, which is what a reader checking the stability
    of the control block actually needs.

    That gap is what this table fills, in a NEW file. The watched CSV is never
    edited: its numbers stay exactly what the frozen baseline holds, and the
    FIAR rows here are computed with the identical unweighted vif() definition, so the
    two can be read against each other.

    *q* is the threshold variable, *X* the controls, *below* the regime mask;
    *outcome* and *tau_hat* label the rows; *x_names* names the control columns
    (default x0, x1, ...; a wrong length raises ValueError) and *q_name* the
    threshold variable. Returns one row per regime and predictor.
    """
    rows: list[dict[str, Any]] = []
    for regime, m in (("below", below), ("above", ~below)):
        qq, XX = q[m], X[m]
        if len(qq) == 0:
            continue
        design = np.column_stack([qq, XX]) if XX.size else qq[:, None]
        # NAMES ARE PASSED IN, NOT ASSUMED (C2.3, 2026-08-20). This used to
        # label the control columns with CONTROL_COLS unconditionally, which
        # is four names -- correct only while every controlled design had
        # exactly those four. The censoring control sets have one (CDI) and
        # two (DII), so the old line produced five names for a two-column
        # design and np.delete then indexed past the end.
        ctrl_names = list(x_names) if x_names is not None else [
            f"x{i}" for i in range(XX.shape[1] if XX.size else 0)]
        if XX.size and len(ctrl_names) != XX.shape[1]:
            raise ValueError(
                f"x_names has {len(ctrl_names)} entries for {XX.shape[1]} "
                f"control column(s)")
        names = [q_name] + (ctrl_names if XX.size else [])
        for j, name in enumerate(names):
            others = np.delete(design, j, axis=1)
            rows.append({
                "outcome": outcome, "regime": regime, "tau_hat": float(tau_hat),
                "predictor": name,
                "vif": vif(design[:, j], others),
                "n_tracts": int(m.sum()),
                "weighting": REGRESSION_WEIGHTING,
                "extends": ("sq2_collinearity_by_regime.csv, which carries FIAR's "
                            "VIF only; the control rows are the new part"),
            })
    return pd.DataFrame(rows)


def estimate_outcome_h3(
    outcome: str, sub: pd.DataFrame, q_col: str, n_boot: int, seed: int,
    sample_meta: dict[str, int] | None = None,
    control_cols: list[str] | None = None,
    specification: str = SPEC_BIVARIATE,
    threshold_variable: str = "FIAR",
) -> dict[str, Any]:
    """
    The full H3 pipeline for ONE cell (one outcome on one sample):
      STAGE 1   existence_test()      wild-bootstrap sup-LM p (plus-one)
      STAGE 2a  estimate_threshold()  tau_hat
      STAGE 2b  the HLS grid-bootstrap set (primary) and the Hansen
                heteroskedastic LR set (comparison layer)
      STAGE 3   the two fitted regime lines at tau_hat
      STAGE 4A  the two one-sided HC0 components of the intersection-union test
                -- no bootstrap, no re-search of tau
      STAGE 4B  the fitted-value discontinuity at tau_hat, DESCRIPTIVE, plus the
                D-D jump-specification test (computed for every cell;
                run_h3_analysis() blanks it on controlled rows)
    plus the weak-identification diagnostics and everything build_h3_summary()
    needs. Never writes and never prints. A STAGE-2b FAILURE IS NOT AN ESTIMATION
    FAILURE: tau_ci_ok goes False with a reason and every other stage proceeds.
    On a sample too thin for the model it returns a row with estimation_ok=False
    (verdict -> H3_VERDICT_INSUFFICIENT) rather than raising.

    STRUCTURE (CL-1 B4, 2026-09-16: a decomposition only -- no statement of the
    computation was changed or reordered). This function only sequences the
    parts, which are listed in _CELL_ESTIMATOR_PARTS below it:
      _cell_design()           y, q, the control block X and its names
      _cell_row_header()       the keys every row carries, success or failure
      _estimate_cell_stages()  Stages 1-4 computed, in the original order
      _cell_success_keys()     the success row, assembled from the blocks
      _cell_failure_keys()     the failure row
    The ROW KEYS keep their original insertion order, and the stages run in their
    original order, so the returned dict is identical to the pre-B4 one.
    """
    y, q, X, x_names, controls = _cell_design(sub, outcome, q_col, control_cols)
    c = sub["cluster"].to_numpy()
    n = len(y)
    meta = sample_meta or {"n_before_completeness_filter": n, "n_full_exit_retained": 0}
    res = _cell_row_header(outcome, q_col, n_boot, seed, meta, controls, c, n,
                           specification, threshold_variable)
    try:
        stages = _estimate_cell_stages(outcome, y, q, X, x_names, n, n_boot, seed,
                                       threshold_variable, specification)
        res.update(_cell_success_keys(stages, sub, y, q, X, x_names, c, n,
                                      outcome, q_col))
    except (np.linalg.LinAlgError, ThresholdSampleTooThin) as exc:
        res.update(_cell_failure_keys(exc))
    return res


def _cell_design(sub: pd.DataFrame, outcome: str, q_col: str,
                 control_cols: list[str] | None):
    """(y, q, X, x_names, controls) for one cell, read straight off *sub*."""
    y = sub[outcome].to_numpy(dtype=float)
    q = sub[q_col].to_numpy(dtype=float)
    # THE DESIGN. control_cols=None or [] gives the BIVARIATE model -- outcome
    # on the threshold variable alone -- and X is then a real (n, 0) array
    # rather than being dropped from the calls, because every estimator function
    # still takes one.
    #
    # A non-empty list gives the CENSORING-CONTROLS specification (C2.3,
    # 2026-08-20): the controls enter FULLY SWITCHING, like every other
    # coefficient, so each regime gets its own control slope. Their names are
    # passed explicitly into the design matrix rather than inferred from the
    # column count.
    #
    # control_cols=[] must reproduce the bivariate numbers BIT-IDENTICALLY --
    # np.empty((n, 0)) and sub[[]].to_numpy() are both (n, 0) float arrays and
    # every downstream column-stack treats them the same. tests/
    # test_sq2_controls.py pins that against the b52e8de freeze.
    controls: list[str] = list(control_cols or [])
    X = (sub[controls].to_numpy(dtype=float) if controls
         else np.empty((len(sub), 0), dtype=float))
    x_names: list[str] | None = controls or None
    return y, q, X, x_names, controls


def _cell_row_header(outcome: str, q_col: str, n_boot: int, seed: int,
                     meta: dict[str, int], controls: list[str], c: np.ndarray,
                     n: int, specification: str,
                     threshold_variable: str) -> dict[str, Any]:
    """The keys every cell row carries, whether or not estimation succeeds."""
    return {
        "outcome": outcome,
        "outcome_label": _realised_outcome_label(outcome, meta["n_full_exit_retained"]),
        "sample_definition": _sample_definition_string(
            outcome, n, meta["n_before_completeness_filter"], meta["n_full_exit_retained"],
            threshold_variable),
        "realised_estimand": _realised_estimand(outcome, meta["n_full_exit_retained"]),
        "n_before_completeness_filter": meta["n_before_completeness_filter"],
        "n_full_exit_retained": meta["n_full_exit_retained"],
        "n_tracts": n, "n_counties": int(len(np.unique(c))),
        "model_specification": MODEL_SPECIFICATION, "weighting": WEIGHTING,
        "fiar_definition": "CBO",
        "bootstrap_draws_requested": n_boot, "seed": seed,
        # WHAT WAS ESTIMATED, on the row itself (C2.3/C2.4, 2026-08-20).
        "specification": specification,
        "control_cols": "+".join(controls) if controls else "(none)",
        "n_controls": len(controls),
        "threshold_variable": threshold_variable,
        "threshold_variable_column": q_col,
        "slope_hypothesis_components": SLOPE_HYPOTHESIS_COMPONENTS,
    }


def _estimate_cell_stages(outcome: str, y: np.ndarray, q: np.ndarray,
                          X: np.ndarray, x_names: list[str] | None, n: int,
                          n_boot: int, seed: int, threshold_variable: str,
                          specification: str) -> dict[str, Any]:
    """Stages 1-4 for one cell, computed in the order they always ran.

    Raises ThresholdSampleTooThin or numpy.linalg.LinAlgError exactly where the
    pre-B4 body did; estimate_outcome_h3() turns both into a failure row. The two
    random stages each build their own seeded generator (the HLS set, then the
    existence bootstrap), so no draw depends on anything computed elsewhere.
    """
    # STAGE 2 (location) and the LR profile run on the FULL admissible
    # observed-value support -- Hansen's own uncapped search.
    grid = build_threshold_grid(q, GRID_MAX_POINTS, MIN_REGIME_FRAC)
    if len(grid) == 0:
        raise ThresholdSampleTooThin(f"empty grid for {outcome} (n={n})")
    # STAGE 1 (existence) takes its supremum over the SAME admissible
    # observed-value support. Reducing it would change the statistic, so the
    # confirmatory test does not reduce it.
    grid_existence = build_threshold_grid(
        q, EXISTENCE_GRID_MAX_POINTS, MIN_REGIME_FRAC)
    tau_hat, sse_seq, fit = estimate_threshold(y, q, X, grid, x_names)
    sse_null = fit_null_model(y, q, X)["sse"]
    # --- STAGE 2b over the SAME grid, with no re-fitting and no re-search:
    #     SSE(gamma) is already in hand, so the whole confidence set costs one
    #     eta_hat_sq estimate plus a comparison. A failure here disables the
    #     CONFIDENCE SET ONLY: tau_hat, Stage 1, Stage 3, Stage 4 and the verdict
    #     are all computed regardless, and estimation_ok stays True.
    #     BOTH nuisance-scale methods are computed, every run. The Hansen set
    #     uses his nonpar=1 QUADRATIC option (D8); his nonpar=2 kernel is carried
    #     beside it as a DIAGNOSTIC/REPRODUCTION, because its plug-in bandwidth
    #     degenerates on this data. There is no fallback in either direction:
    #     each reports its own status under its own name.
    eta = estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau_hat,
                              nonpar=ETA_NONPAR_PRIMARY)
    eta_sq = eta["eta_hat_sq"]
    lr = (lr_sequence_and_ci(sse_seq, grid, fit["sse"], n, eta_sq)
          if eta["ok"] else None)
    eta_diag = estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau_hat,
                                   nonpar=ETA_NONPAR_DIAGNOSTIC)
    lr_diag = (lr_sequence_and_ci(sse_seq, grid, fit["sse"], n,
                                  eta_diag["eta_hat_sq"])
               if eta_diag["ok"] else None)
    # --- STAGE 2b PRIMARY: the HLS grid-bootstrap set ------------------------
    #     The Hansen LR set above is KEPT as the comparison column (A.9,
    #     ETA_NONPAR_PRIMARY quadratic only). This is the primary set from
    #     2026-08-22. It reuses sse_seq and the same grid, so it adds no
    #     search; its cost is G x B concentrated sweeps.
    hls = _hls_set_for_cell(y, q, X, grid, sse_seq, tau_hat,
                            threshold_variable, outcome, specification, seed)
    exist = existence_test(y, q, X, grid_existence, n_boot, seed)
    # STAGES 3, 4A, 4B: HC0 (White) covariance on the final two-regime OLS
    # fit, then the two fitted regime lines, the confirmatory one-sided slope
    # tests, and the DESCRIPTIVE fitted-value discontinuity.
    vcov = hc0_vcov(fit["Z"], fit["resid"])
    rel = regime_relationship(fit, vcov, tau_hat)
    below = q <= tau_hat
    # W6: influence/leverage of the FINAL fitted model, computed once here and
    # consumed both by the exported frame and by the summary scalars.
    resid_diag = regime_residual_diagnostics(fit, below)
    n_low, n_high = int(below.sum()), int((~below).sum())
    weak = compute_weak_id_flags(tau_hat, grid, sse_seq, sse_null, n_low, n_high)
    return {"grid": grid, "grid_existence": grid_existence, "tau_hat": tau_hat,
            "sse_seq": sse_seq, "fit": fit, "eta": eta, "eta_sq": eta_sq,
            "lr": lr, "eta_diag": eta_diag, "lr_diag": lr_diag, "hls": hls,
            "exist": exist, "rel": rel, "below": below,
            "resid_diag": resid_diag, "n_low": n_low, "n_high": n_high,
            "weak": weak}


def _cell_success_keys(stages: dict[str, Any], sub: pd.DataFrame, y: np.ndarray,
                       q: np.ndarray, X: np.ndarray,
                       x_names: list[str] | None, c: np.ndarray, n: int,
                       outcome: str, q_col: str) -> dict[str, Any]:
    """The success row, block by block, in the original key order."""
    return {
        "estimation_ok": True,
        **_stage1_and_location_keys(stages),
        **_hansen_lr_keys(stages, y, n),
        **_nonpar2_diagnostic_keys(stages),
        **_regime_and_slope_keys(stages),
        **_cell_diagnostic_frames(stages, sub, y, q, X, x_names, c, outcome, q_col),
        **{k: stages["weak"][k] for k in stages["weak"]},
    }


def _stage1_and_location_keys(stages: dict[str, Any]) -> dict[str, Any]:
    """Stage 1 existence, tau_hat, and the status of the primary HLS set."""
    exist, hls = stages["exist"], stages["hls"]
    return {
        # --- STAGE 1: threshold existence -----------------------------
        "existence_p_raw": exist["existence_p"],
        "existence_supLM": exist["supLM"],
        "existence_tau_at_sup": exist["tau_at_sup"],
        # --- STAGE 2: threshold location ------------------------------
        "tau_hat": float(stages["tau_hat"]),
        # --- STAGE 2b PRIMARY since 2026-08-22: the HLS set ------------
        #     The SET itself goes to threshold_h3_hls_set.csv. Carried on the
        #     row so the writer can assemble the set table from all_rows.
        "_hls": hls,
        # T-012 (author decision 2026-09-14): the set's STATUS, promoted to
        # top-level row keys so the summary can report whether the PRIMARY
        # Stage-2b set exists without reaching into the private "_hls"
        # payload. tau_ci_* describes the Hansen COMPARISON layer only, so a
        # summary without these two can show LR bounds while the primary set
        # has silently failed. Status only: no bound, no width, no component
        # count reaches the summary, and the set is still exported as a set.
        "hls_ok": bool(hls.get("ok", False)),
        "hls_failure_reason": hls.get("failure_reason", ""),
    }


def _hansen_lr_keys(stages: dict[str, Any], y: np.ndarray, n: int) -> dict[str, Any]:
    """The Hansen heteroskedastic LR set (comparison layer) and its provenance."""
    eta, eta_sq, lr, grid = stages["eta"], stages["eta_sq"], stages["lr"], stages["grid"]
    return {
        "eta_hat_sq": eta_sq,
        "lr_critical_value": LR_CRITICAL_VALUE,
        "tau_ci_method": TAU_CI_METHOD,
        "tau_ci_confidence_level": TAU_CI_CONFIDENCE_LEVEL,
        "tau_ci_ok": bool(eta["ok"]),
        "tau_ci_failure_reason": eta["failure_reason"],
        # Hansen-style OUTER BOUNDS plus the structure they hide. The
        # authoritative object is accepted_robust in the LR-profile parquet.
        # SUPERSEDED BY THE HLS SET (2026-08-22). These columns stay, and
        # stay correct, but they are no longer the project's threshold
        # confidence set: threshold_h3_hls_set.csv is. They are retained as
        # the Hansen comparison of A.9 and as the replication record.
        "tau_ci_low": lr["tau_ci_low"] if lr else float("nan"),
        "tau_ci_high": lr["tau_ci_high"] if lr else float("nan"),
        "tau_ci_n_candidates": lr["n_candidates"] if lr else int(len(grid)),
        "tau_ci_n_accepted": lr["n_accepted_robust"] if lr else 0,
        "tau_ci_n_components": lr["n_components_robust"] if lr else 0,
        "tau_ci_components": _format_components(lr["components_robust"]) if lr else "",
        "tau_ci_disconnected": lr["disconnected_robust"] if lr else False,
        "tau_ci_covers_full_support": lr["covers_full_support_robust"] if lr else False,
        # C2.5: does the accepted set REACH an end of the admissible grid?
        # covers_full_support means it reached BOTH; this flags either,
        # which is the case where the set is truncated by the grid rather
        # than closed by the data -- exactly what the retired 15% trim did
        # to CDI (D-B). Computed on the OUTER bounds, so a disconnected set
        # touching an end still counts.
        "tau_ci_touches_grid_bound": bool(
            lr is not None
            and len(grid)
            and (np.isclose(lr["tau_ci_low"], float(grid[0]))
                 or np.isclose(lr["tau_ci_high"], float(grid[-1])))),
        # The outcome's own dispersion, so the jump can be read against
        # something (D-D asks for it beside level_jump_pp).
        "outcome_sd": float(np.std(y, ddof=1)) if n > 1 else float("nan"),
        # --- Stage 2b provenance: which method produced the Hansen set ---
        "tau_ci_nonpar": ETA_NONPAR_PRIMARY,
        "tau_ci_eta_method": ETA_METHOD_LABEL[ETA_NONPAR_PRIMARY],
        "eta_bandwidth": eta.get("hband", float("nan")),
        "eta_bandwidth_pilot": eta.get("hband_pilot", float("nan")),
        "eta_n_in_bandwidth": eta.get("n_in_band", -1),
    }


def _nonpar2_diagnostic_keys(stages: dict[str, Any]) -> dict[str, Any]:
    """Hansen's nonpar=2 kernel: DIAGNOSTIC/REPRODUCTION ONLY."""
    eta_diag, lr_diag = stages["eta_diag"], stages["lr_diag"]
    # Never the primary, never a fallback. Carried so a reader can see what his
    # distributed default does on this data rather than take the degeneracy on
    # trust.
    return {
        "eta_hat_sq_diagnostic_nonpar2": eta_diag["eta_hat_sq"],
        "eta_diagnostic_nonpar2_ok": bool(eta_diag["ok"]),
        "eta_diagnostic_nonpar2_failure_reason": eta_diag["failure_reason"],
        "eta_diagnostic_nonpar2_bandwidth": eta_diag.get("hband", float("nan")),
        "eta_diagnostic_nonpar2_bandwidth_pilot": eta_diag.get("hband_pilot", float("nan")),
        "eta_diagnostic_nonpar2_n_in_bandwidth": eta_diag.get("n_in_band", -1),
        "tau_ci_low_diagnostic_nonpar2": lr_diag["tau_ci_low"] if lr_diag else float("nan"),
        "tau_ci_high_diagnostic_nonpar2": lr_diag["tau_ci_high"] if lr_diag else float("nan"),
        "tau_ci_n_accepted_diagnostic_nonpar2": lr_diag["n_accepted_robust"] if lr_diag else 0,
        "tau_ci_n_components_diagnostic_nonpar2": lr_diag["n_components_robust"] if lr_diag else 0,
        "tau_ci_disconnected_diagnostic_nonpar2": lr_diag["disconnected_robust"] if lr_diag
        else False,
        "tau_ci_covers_full_support_diagnostic_nonpar2": (
            lr_diag["covers_full_support_robust"] if lr_diag else False),
    }


def _regime_and_slope_keys(stages: dict[str, Any]) -> dict[str, Any]:
    """Stages 3, 4A and 4B, plus the regime counts and the grid's extent."""
    rel, grid, grid_existence = stages["rel"], stages["grid"], stages["grid_existence"]
    return {
        # --- STAGE 3: the two fitted regime equations -----------------
        "alpha_below": rel["alpha_below"], "beta_below": rel["beta_below"],
        "alpha_above": rel["alpha_above"], "beta_above": rel["beta_above"],
        # --- STAGE 4A: CONFIRMATORY one-sided slope test --------------
        "slope_hypothesis": SLOPE_HYPOTHESIS,
        "delta_beta": rel["delta_beta"],
        "delta_beta_se": rel["delta_beta_se"],
        "delta_beta_z": rel["delta_beta_z"],
        "slope_p_one_sided": rel["slope_p_one_sided"],
        #     The IUT's SECOND component (D-C): beta_above > 0 on its own.
        "beta_above_se": rel["beta_above_se"],
        "beta_above_z": rel["beta_above_z"],
        "beta_above_p_one_sided": rel["beta_above_p_one_sided"],
        # --- STAGE 4B: DESCRIPTIVE fitted-value discontinuity ---------
        #     The DISCONTINUITY itself carries no inference. The jump TEST
        #     beside it (D-D) is delta-method and is conditional on the jump
        #     specification; it reaches no verdict.
        "fitted_below_at_tau": rel["fitted_below_at_tau"],
        "fitted_above_at_tau": rel["fitted_above_at_tau"],
        "estimated_level_discontinuity": rel["estimated_level_discontinuity"],
        "level_jump_se_jumpspec": rel["level_jump_se_jumpspec"],
        "level_jump_z_jumpspec": rel["level_jump_z_jumpspec"],
        "level_jump_p_one_sided_jumpspec": rel["level_jump_p_one_sided_jumpspec"],
        "n_below": stages["n_low"], "n_above": stages["n_high"],
        "n_grid_candidates": int(len(grid)),
        "n_grid_candidates_existence": int(len(grid_existence)),
        "grid_min": float(grid[0]), "grid_max": float(grid[-1]),
    }


def _cell_diagnostic_frames(stages: dict[str, Any], sub: pd.DataFrame,
                            y: np.ndarray, q: np.ndarray, X: np.ndarray,
                            x_names: list[str] | None, c: np.ndarray,
                            outcome: str, q_col: str) -> dict[str, Any]:
    """The four per-cell frames and the residual diagnostics, in original order."""
    fit, below, lr, grid = stages["fit"], stages["below"], stages["lr"], stages["grid"]
    sse_seq, resid_diag, tau_hat = stages["sse_seq"], stages["resid_diag"], stages["tau_hat"]
    return {
        # The panel carries the fitted value AND the regime line each tract
        # sits on, so 13_figures can draw the two fitted equations directly
        # rather than re-deriving them from coefficients.
        "_panel": pd.DataFrame({
            "unit_id": sub["unit_id"].to_numpy(), "fiar": q, "outcome_value": y,
            "fitted": fit["fitted"], "regime_below": below.astype(int),
        }),
        # --- W6 residual diagnostics. A NEW frame, not a widening of
        #     _panel above: threshold_h3_panel_{outcome}.parquet already has
        #     consumers, and this file's shape is the later 13_figures step's
        #     to depend on. Written by run_h3_analysis(), so every caller of
        #     the shared machinery inherits it without an edit of its own. ---
        "_residual_diagnostics": pd.DataFrame({
            "unit_id": sub["unit_id"].to_numpy(),
            "county5": c,
            "fiar": q, "outcome_value": y,
            "fitted": fit["fitted"], "resid": fit["resid"],
            **{k_: v_ for k_, v_ in resid_diag.items()
               if k_ in ("leverage", "std_resid", "cooks_d", "regime_below")},
        }),
        "_regime_vif": regime_vif_table(q, X, below, outcome, tau_hat,
                                        x_names, q_col),
        # Block Moran's I of the residuals. Since D4 this is a MEASURED
        # CAVEAT, not a justification: the primary analysis assumes
        # independent tracts (DEPENDENCE_ASSUMPTION), so a reader sees the
        # residual spatial correlation and weighs it rather than the
        # estimator absorbing it. Same statistic as family A and B.
        **dict(zip(("resid_moran_I", "resid_moran_E", "resid_moran_z",
                    "resid_moran_p"),
                   core_stats.morans_i_block_residuals(fit["resid"], c), strict=True)),
        # sum_i r_i^2 / (n - k). The "_weighted" suffix is a LEGACY NAME
        # kept so the diagnostics schema does not move mid-thesis; the fit
        # is unweighted OLS and this is its ordinary residual variance.
        "resid_sigma2_weighted": resid_diag["sigma2"],
        "resid_leverage_max": float(resid_diag["leverage"].max()),
        "resid_cooks_d_max": float(resid_diag["cooks_d"].max()),
        "reset_note": ("not computed by design: the threshold IS the modelled "
                       "nonlinearity, so a pooled-linear RESET would reject "
                       "where the model is right. Specification is carried by "
                       "the sup-LM existence test and the switching-restriction "
                       "Wald test."),
        # Stage 2b in full: written to
        # threshold_h3_lr_profile_{outcome}.parquet by run_h3_analysis().
        # THE AUTHORITATIVE FORM OF THE ACCEPTED SET: one flag per candidate.
        # Consumers that need the set read this, never a pair of bounds, so
        # the set cannot be silently convexified. When Stage 2b failed the
        # profile columns are NaN/False and the SSE curve is still exported.
        "_lr_profile": pd.DataFrame({
            "gamma": grid, "sse": sse_seq,
            "lr_homosk": (lr["lr_homosk"] if lr
                          else np.full(len(grid), float("nan"))),
            "lr_robust": (lr["lr_robust"] if lr
                          else np.full(len(grid), float("nan"))),
            "accepted_robust": (lr["accepted_robust"] if lr
                                else np.zeros(len(grid), dtype=bool)),
            "accepted_homosk": (lr["accepted_homosk"] if lr
                                else np.zeros(len(grid), dtype=bool)),
        }),
    }


def _cell_failure_keys(exc: Exception) -> dict[str, Any]:
    """The failure row, in the original key order."""
    keys: dict[str, Any] = {
        "estimation_ok": False,
        "estimation_error": f"{type(exc).__name__}: {exc}",
        "slope_hypothesis": SLOPE_HYPOTHESIS,
        "bootstrap_draws_valid": 0,
        "weak_identification_flag": True,
        "weak_identification_reason": f"estimation failed ({type(exc).__name__})",
        "weak_identification_hard": True,
    }
    for k in ("tau_hat", "existence_p_raw", "eta_hat_sq", "tau_ci_low", "tau_ci_high",
              "alpha_below", "beta_below", "alpha_above", "beta_above",
              "delta_beta", "delta_beta_se", "delta_beta_z", "slope_p_one_sided",
              "fitted_below_at_tau", "fitted_above_at_tau",
              "estimated_level_discontinuity"):
        keys[k] = float("nan")
    for k in ("n_below", "n_above", "n_grid_candidates", "n_grid_candidates_existence",
              "tau_ci_n_candidates", "tau_ci_n_accepted", "tau_ci_n_components"):
        keys[k] = 0
    keys["lr_critical_value"] = LR_CRITICAL_VALUE
    keys["tau_ci_method"] = TAU_CI_METHOD
    keys["tau_ci_confidence_level"] = TAU_CI_CONFIDENCE_LEVEL
    keys["tau_ci_ok"] = False
    keys["tau_ci_failure_reason"] = "estimation failed before Stage 2b"
    keys["tau_ci_components"] = ""
    keys["tau_ci_disconnected"] = False
    keys["tau_ci_covers_full_support"] = False
    return keys


#: Every function that together IS the cell estimator. Tests that lock properties
#: of the estimator's source (which nuisance-scale constants it asks for, that
#: HC0 and never a cluster sandwich reaches the primary path, that the set is
#: exported as per-candidate flags, that y and q are read straight off the sample)
#: read the source of ALL of these, so decomposing the estimator cannot silently
#: move a guarded call out of a lock's sight (CL-1 B4).
_CELL_ESTIMATOR_PARTS: tuple = (
    estimate_outcome_h3, _cell_design, _cell_row_header, _estimate_cell_stages,
    _cell_success_keys, _stage1_and_location_keys, _hansen_lr_keys,
    _nonpar2_diagnostic_keys, _regime_and_slope_keys, _cell_diagnostic_frames,
    _cell_failure_keys,
)


def run_h3_analysis(
    df: pd.DataFrame, n_boot: int, seed: int, out_dir: str,
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """
    Estimate all three outcomes and assign each H3 verdict. Each outcome's
    Stage-1 existence test and Stage-4A one-sided slope-change test
    (H0: Delta-beta <= 0) is decided on its OWN raw p at alpha -- no multiplicity
    correction, no family, because no claim here is a union across the three
    margins (D-A, 2026-08-20). One outcome's result therefore cannot move
    another's. Stage 2b reports a set rather than testing, and Stage 4B is
    descriptive.

    RETURNS A PAIR since C2.3/C2.4 (2026-08-20):
      results   {outcome: the THESIS-PRIMARY cell} -- the FIAR candidate at that
                outcome's PRIMARY_SPECIFICATION. Every console block and the
                overall conclusion read this, so they keep describing one
                specification per outcome rather than averaging twelve.
      all_rows  all 12 cells, which is what build_h3_summary writes.

    *df* is the analysis frame; *n_boot* and *seed* are passed to every cell,
    *out_dir* is where each cell's intermediates are written. The threshold
    columns come from THRESHOLD_CANDIDATES.
    """
    # === THE 12 CELLS =======================================================
    # 2 threshold candidates (D-F) x 3 outcomes x 2 specifications (D-E). Every
    # cell runs the SAME five stages through estimate_outcome_h3; what varies is
    # the threshold variable, the control set, and nothing else.
    all_rows: list[dict[str, Any]] = []
    results: dict[str, dict[str, Any]] = {}

    for cand_name, cand_col in THRESHOLD_CANDIDATES.items():
        if cand_col not in df.columns:
            raise KeyError(
                f"threshold candidate {cand_name!r} needs column {cand_col!r}, "
                f"which the panel does not carry")
        print(f"\n{'=' * 70}\nTHRESHOLD CANDIDATE: {cand_name}  ({cand_col})\n{'=' * 70}")
        for outcome in H3_OUTCOMES:
            for specification in (SPEC_BIVARIATE, SPEC_CENSORING):
                controls = controls_for(outcome, specification)
                is_primary_cell = (
                    cand_name == "FIAR"
                    and specification == PRIMARY_SPECIFICATION[outcome])
                # EVERY CELL WRITES ITS OWN INTERMEDIATES (2026-08-21).
                # There is no owner cell any more. Which cell a FIGURE depicts is
                # a decision for the figure -- 13_figures still draws the FIAR
                # BIVARIATE cell, because the regime-fit panels plot the bare
                # line alpha_r + beta_r*q and a controlled fit's fitted values
                # carry the control contribution, so they would not lie on it.
                # That choice now lives at the reader, named, instead of being
                # imposed here on every consumer that opens the file.
                stem = intermediates_stem(outcome, cand_name, specification)
                label = f"{cand_name}/{outcome}/{specification}"
                print(f"\n  [{label}] controls="
                      f"{'+'.join(controls) if controls else 'NONE'} "
                      f"(n_boot={n_boot}) ...")
                sub, sample_meta = prepare_cell_sample(df, outcome, cand_col, controls)
                r = estimate_outcome_h3(
                    outcome, sub, cand_col, n_boot, seed, sample_meta,
                    control_cols=controls, specification=specification,
                    threshold_variable=cand_name)
                r["primary_specification"] = bool(
                    specification == PRIMARY_SPECIFICATION[outcome])
                r["is_thesis_primary_cell"] = bool(is_primary_cell)
                r["intermediates_stem"] = stem

                if r["estimation_ok"]:
                    print(f"      n={r['n_tracts']:,} counties={r['n_counties']:,} "
                          f"tau={fiar_ratio_to_pct(r['tau_hat']):.2f}%  "
                          f"existence p={r['existence_p_raw']:.4f}  "
                          f"d.beta p={r['slope_p_one_sided']:.4f}  "
                          f"b_above p={r.get('beta_above_p_one_sided', float('nan')):.4f}")
                else:
                    print(f"      SKIPPED: {r['estimation_error']}")

                _write_cell_intermediates(r, outcome, out_dir, stem=stem)
                all_rows.append(r)
                if is_primary_cell:
                    results[outcome] = r

    missing = [o for o in H3_OUTCOMES if o not in results]
    if missing:
        raise RuntimeError(
            f"no primary cell produced for {missing}; PRIMARY_SPECIFICATION and "
            f"THRESHOLD_CANDIDATES disagree about which cell is the thesis primary")

    # === THREE INDEPENDENT TESTS, NO MULTIPLICITY CORRECTION ================
    # AUTHOR DECISION 2026-08-20 (docs/decisions_sq2.md, D-A). Each of CER, CDI
    # and DII is its own confirmatory question about its own margin, reported and
    # concluded separately. Three margins, three conclusions.
    #
    # WHY NO CORRECTION IS OWED. Holm controls the family-wise error rate of a
    # family -- the probability of at least one false rejection among tests that
    # a single claim is read across. This analysis makes no such claim: it never
    # asserts "H3 holds if ANY outcome rejects", and no result here is a union
    # over the three margins. A correction defends against a union claim that is
    # not made, at the cost of the per-margin error rate that IS the reported
    # quantity. Each outcome is therefore tested at H3_ALPHA on its own raw p.
    #
    # This is a DIFFERENT fact from the intersection-union test inside Stage 4A
    # (D-C), which also takes no adjustment, for the unrelated reason that an IUT
    # rejects only when both components reject. The two decisions do not interact.
    for r in all_rows:
        r["threshold_supported"] = bool(r["estimation_ok"]
                                        and np.isfinite(r["existence_p_raw"])
                                        and r["existence_p_raw"] < H3_ALPHA)
        r["slope_hypothesis"] = SLOPE_HYPOTHESIS
        r["slope_increase_supported"] = bool(r["estimation_ok"]
                                             and np.isfinite(r["slope_p_one_sided"])
                                             and r["slope_p_one_sided"] < H3_ALPHA)
        # The SECOND component of the intersection-union test (D-C). Same alpha,
        # no adjustment: an IUT rejects only when both reject, which is what
        # bounds its size.
        r["beta_above_supported"] = bool(
            r["estimation_ok"]
            and np.isfinite(r.get("beta_above_p_one_sided", float("nan")))
            and r["beta_above_p_one_sided"] < H3_ALPHA)
        r["multiplicity_correction"] = MULTIPLICITY_CORRECTION

    # --- descriptive pattern + the FIVE-branch verdict ---
    for r in all_rows:
        # Purely descriptive, no significance gate and no inferential category.
        r["pattern_label"] = (describe_slope_pattern(r["beta_below"], r["beta_above"])
                              if r["estimation_ok"] else "n/a")
        # D8: the component-wise threshold pattern. Reads the DESCRIPTIVE level
        # shift and the INFERENTIAL slope result and combines them into a
        # description -- never into a test, a p-value or a verdict input.
        # NAMED fitted_pattern_descriptive, NOT h3_*: an "h3_" prefix on a column
        # that reads the level shift would imply the level shift is part of the
        # H3 decision. It is not, and the name must not suggest it.
        r["fitted_pattern_descriptive"] = (
            describe_threshold_pattern(r.get("estimated_level_discontinuity", float("nan")),
                                       bool(r["slope_increase_supported"]))
            if r["estimation_ok"] else "n/a")
        r["level_shift_descriptive_note"] = (
            describe_level_shift(r.get("estimated_level_discontinuity", float("nan")),
                                 bool(r["slope_increase_supported"]))
            if r["estimation_ok"] else "n/a")
        # THE JUMP TEST NEVER REACHES THIS CALL. assign_h3_verdict takes five
        # booleans and none of them is derived from level_jump_*; a mutation test
        # in tests/test_sq2_iut.py drives the jump p across [0, 1] and asserts
        # every verdict is unchanged.
        r["outcome_h3_verdict"] = assign_h3_verdict(
            estimation_ok=r["estimation_ok"],
            identification_ok=not r.get("weak_identification_hard", False),
            existence_supported=r["threshold_supported"],
            beta_above_supported=r["beta_above_supported"],
            slope_increase_supported=r["slope_increase_supported"])

        # --- STAGE 4B: the jump test is reported for BIVARIATE ROWS ONLY -----
        # With controls in the design the two regime lines are functions of the
        # controls as well as of q, so "the fitted value at tau_hat" is not a
        # single number -- it depends on where the controls are evaluated, and
        # this function evaluates them nowhere. Rather than pick a convention and
        # report a jump conditional on it, the controlled rows carry NaN and the
        # note says why (author decision, C2.2 setting).
        if r.get("n_controls", 0) > 0:
            for key in ("level_jump_se_jumpspec", "level_jump_z_jumpspec",
                        "level_jump_p_one_sided_jumpspec"):
                r[key] = float("nan")
            r["level_jump_note"] = LEVEL_JUMP_NOTE_CONTROLLED
        else:
            r["level_jump_note"] = LEVEL_JUMP_NOTE

    return results, all_rows


def build_candidate_comparison(
    df: pd.DataFrame, n_boot: int, seed: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """C2.4: FIAR against poverty_rate, per outcome, ON THE COMMON SAMPLE.

    WHY THE COMMON SAMPLE, AND WHY ONLY HERE. poverty_rate is NaN for 644 of the
    25,505 panel tracts -- all ACS join misses, none suppressed -- so the two
    candidates do not otherwise describe the same tracts, and a difference in
    existence p between them would be partly a difference in sample. Hansen's
    Section-5 comparison is only meaningful when the two tests are run on one
    sample, so this table restricts to tracts complete on BOTH candidates and
    re-estimates.

    The PRIMARY rows in threshold_h3_summary.csv are NOT restricted: each
    candidate there uses every tract it can, which is the right sample for
    reporting that candidate, and its n is on the row. The two tables answer
    different questions and neither is a correction of the other.

    Both are BIVARIATE. Adding controls would make the comparison depend on the
    control set as well as on the candidate.

    Returns (comparison, dropped_profile) where dropped_profile characterises the
    tracts the common-sample restriction removes.

    *df* is the analysis frame, *n_boot* and *seed* are passed to each
    re-estimate.
    """
    fiar_col = THRESHOLD_CANDIDATES["FIAR"]
    pov_col = THRESHOLD_CANDIDATES["poverty"]
    rows: list[dict[str, Any]] = []

    for outcome in H3_OUTCOMES:
        base, _meta = prepare_outcome_sample(df, outcome, fiar_col)
        log: AttritionLog = []
        common = drop_incomplete(base, [pov_col], f"CAND-{outcome}", log)
        n_full_fiar, n_common = len(base), len(common)
        meta = {"n_before_completeness_filter": n_common, "n_full_exit_retained": 0}

        est: dict[str, dict[str, Any]] = {}
        for cand_name, cand_col in THRESHOLD_CANDIDATES.items():
            r = estimate_outcome_h3(outcome, common, cand_col, n_boot, seed, meta,
                                    control_cols=[], specification=SPEC_BIVARIATE,
                                    threshold_variable=cand_name)
            for key in ("_panel", "_lr_profile", "_residual_diagnostics", "_regime_vif"):
                r.pop(key, None)
            est[cand_name] = r

        rf, rp = est["FIAR"], est["poverty"]
        # OVERLAP of the two upper regimes: of the tracts each candidate puts
        # ABOVE its own tau, how many are the same tracts? A candidate can have a
        # smaller existence p while splitting a completely different set.
        above_f = (common[fiar_col].to_numpy(dtype=float) > rf.get("tau_hat", np.nan))
        above_p = (common[pov_col].to_numpy(dtype=float) > rp.get("tau_hat", np.nan))
        n_af, n_ap = int(above_f.sum()), int(above_p.sum())
        n_both = int((above_f & above_p).sum())
        n_either = int((above_f | above_p).sum())

        pf = rf.get("existence_p_raw", float("nan"))
        pp_ = rp.get("existence_p_raw", float("nan"))
        # TIES ARE REPORTED AS TIES. Both p-values come from the same plus-one
        # bootstrap and share its resolution floor 1/(1+B), so at small B they
        # collide often -- and "poverty wins" would then be an artefact of the
        # draw count rather than a comparison. The tie is named instead.
        if not (np.isfinite(pf) and np.isfinite(pp_)):
            smaller = "undetermined"
        elif pf == pp_:
            smaller = f"tie (both {pf:.4g})"
        else:
            smaller = "FIAR" if pf < pp_ else "poverty"
        rows.append({
            "outcome": outcome,
            "n_common_sample": n_common,
            "n_fiar_full_sample": n_full_fiar,
            "n_dropped_for_common": n_full_fiar - n_common,
            "tau_hat_FIAR": rf.get("tau_hat", float("nan")),
            "tau_hat_poverty": rp.get("tau_hat", float("nan")),
            "existence_p_FIAR": pf,
            "existence_p_poverty": pp_,
            "delta_beta_FIAR": rf.get("delta_beta", float("nan")),
            "delta_beta_poverty": rp.get("delta_beta", float("nan")),
            "n_above_tau_FIAR": n_af,
            "n_above_tau_poverty": n_ap,
            "n_above_both": n_both,
            "n_above_either": n_either,
            "jaccard_above": (n_both / n_either) if n_either else float("nan"),
            "share_of_FIAR_upper_also_poverty_upper": (n_both / n_af) if n_af else float("nan"),
            "share_of_poverty_upper_also_FIAR_upper": (n_both / n_ap) if n_ap else float("nan"),
            "hansen_smaller_p_candidate": smaller,
        })

    comparison = pd.DataFrame(rows)
    comparison["hansen_rule"] = HANSEN_CANDIDATE_RULE
    comparison["sample_note"] = (
        "COMMON SAMPLE: tracts complete on BOTH candidates. The primary rows in "
        "threshold_h3_summary.csv are on each candidate's own full sample and "
        "report their own n; these two tables are not corrections of each other.")
    comparison["specification"] = SPEC_BIVARIATE

    # --- who the 644 are ------------------------------------------------------
    pov = df[pov_col].to_numpy(dtype=float)
    missing = ~np.isfinite(pov)
    prof = pd.DataFrame({
        "state": df.loc[missing, "propertyState"].to_numpy()
        if "propertyState" in df.columns else df.loc[missing, "unit_id"].astype(str).str[:2],
        "n_policies": df.loc[missing, "n_policies"].to_numpy(dtype=float),
        "fiar": df.loc[missing, fiar_col].to_numpy(dtype=float),
    })
    dropped_profile = (prof.groupby("state", as_index=False)
                       .agg(n_tracts=("n_policies", "size"),
                            policies_total=("n_policies", "sum"),
                            policies_median=("n_policies", "median"),
                            fiar_median=("fiar", "median"))
                       .sort_values("n_tracts", ascending=False)
                       .reset_index(drop=True))
    dropped_profile["share_of_all_missing"] = (
        dropped_profile["n_tracts"] / max(int(missing.sum()), 1))
    dropped_profile["note"] = (
        f"{int(missing.sum())} of {len(df)} panel tracts have no "
        f"{GL.label('poverty', False)}. "
        "ALL are ACS join misses (no member tract in the B17001 extract), none is "
        "a suppressed or zero-denominator value -- see _report_control_exclusions. "
        "They are dropped from the poverty candidate and from the common sample, "
        f"and retained in every {GL.label('FIAR', False)} row.")
    return comparison, dropped_profile


def _write_cell_intermediates(r: dict[str, Any], outcome: str, out_dir: str,
                              stem: str) -> None:
    """Pop the per-cell frames off the result dict and write them under *stem*.

    THEY ARE POPPED EITHER WAY. The frames are large and the result dicts all
    survive into the summary; leaving twelve panels attached would carry the
    whole estimation sample twelve times into a function that wants scalars.

    EVERY CELL WRITES (2026-08-21). There is no owner and no `write` flag: a
    single owner meant every downstream consumer silently inherited whichever
    cell happened to own the name. See `intermediates_stem` for the full note.
    A cell that did not estimate still has nothing to write.
    """
    panel = r.pop("_panel", None)
    lr_df = r.pop("_lr_profile", None)
    rd = r.pop("_residual_diagnostics", None)
    rv = r.pop("_regime_vif", None)
    if not r.get("estimation_ok"):
        return
    # The cell's identity travels INSIDE each frame as well as in its name, so a
    # frame that has been copied, renamed or joined still says which cell it is.
    cell = {"outcome": outcome,
            "threshold_variable": r.get("threshold_variable"),
            "specification": r.get("specification"),
            "intermediates_stem": stem}
    if panel is not None:
        for col in ("tau_hat", "alpha_below", "alpha_above", "beta_below", "beta_above"):
            panel[col] = r[col]
        panel["spec"] = MODEL_SPECIFICATION
        for k, v in cell.items():
            panel[k] = v
        panel.to_parquet(
            os.path.join(out_dir, THRESHOLD_H3_PANEL_TMPL.format(stem=stem)),
            index=False)
    if lr_df is not None:
        # The Stage-2b profile over the admissible grid. The per-outcome scalars
        # travel WITH the curve so the figure never has to re-join it against the
        # summary to know where tau_hat sits, whether the confidence set was
        # computable, how many components it has, or which critical value it was
        # cut at.
        lr_df["spec"] = MODEL_SPECIFICATION
        for k, v in cell.items():
            lr_df[k] = v
        for col in ("tau_hat", "eta_hat_sq", "lr_critical_value", "tau_ci_ok",
                    "tau_ci_n_accepted", "tau_ci_n_components",
                    "tau_ci_covers_full_support"):
            lr_df[col] = r[col]
        lr_df["lr_critical_value"] = LR_CRITICAL_VALUE
        lr_df.to_parquet(
            os.path.join(out_dir, THRESHOLD_H3_LR_PROFILE_TMPL.format(stem=stem)),
            index=False)
    if rd is not None:
        rd["spec"], rd["tau_hat"] = MODEL_SPECIFICATION, r["tau_hat"]
        for k, v in cell.items():
            rd[k] = v
        rd.to_parquet(
            os.path.join(out_dir, THRESHOLD_H3_RESID_DIAG_TMPL.format(stem=stem)),
            index=False)
    if rv is not None:
        rv["spec"] = MODEL_SPECIFICATION
        for k, v in cell.items():
            rv[k] = v
        rv.to_csv(
            os.path.join(out_dir, THRESHOLD_H3_REGIME_VIF_TMPL.format(stem=stem)),
            index=False, lineterminator="\n")
    print(f"      residual diagnostics: Moran's I(resid) = "
          f"{r['resid_moran_I']:+.4f} (p={r['resid_moran_p']:.1e}), "
          f"max leverage {r['resid_leverage_max']:.4f}, "
          f"max Cook's D {r['resid_cooks_d_max']:.4f}; no RESET by design")


# --- STAGE 2b REPLACEMENT: the HLS grid-bootstrap confidence set ---

def _hls_cell_seed(threshold_variable: str, outcome: str, specification: str,
                   seed: int) -> int:
    """A per-cell seed, a pure function of the cell and the run seed.

    Recorded on the row, so ONE cell can be reproduced without rerunning the
    other eleven, and so two runs of the same cell are bit-identical.
    """
    key = f"{threshold_variable}|{outcome}|{specification}|{seed}"
    return int(hashlib.sha256(key.encode()).hexdigest()[:8], 16)


def _hls_set_for_cell(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, grid: np.ndarray,
    sse_seq: np.ndarray, tau_hat: float, threshold_variable: str, outcome: str,
    specification: str, seed: int, b: int = sq2_hls.HLS_B_PRIMARY,
) -> dict[str, Any]:
    """One cell's HLS set, or a failure record that says why there is none.

    A FAILURE HERE DISABLES THE HLS SET ONLY, exactly as a Stage-2b eta failure
    disables the Hansen set only: tau_hat, Stage 1, Stage 3, Stage 4 and the
    verdict are computed regardless and estimation_ok stays True. The mandatory
    points are READ from the Part B artefact, so a missing artefact is a loud
    failure here rather than a silently rebuilt grid.
    """
    # F-30 (PASS-1): the points are read where sq2_hls.main writes them.
    cell_seed = _hls_cell_seed(threshold_variable, outcome, specification, seed)
    try:
        mandatory = sq2_hls.load_mandatory_points(
            RUN_ROOT, threshold_variable, outcome, specification)
        out = sq2_hls.hls_confidence_set(
            y, q, X, grid, sse_seq, tau_hat, mandatory, MIN_REGIME_FRAC,
            seed=cell_seed, b=b)
    # D4.4: the failures sq2_hls raises on purpose (ValueError, a missing points
    # artefact) and numerical ones are recorded; a programming error raises.
    except (ValueError, OSError, np.linalg.LinAlgError, FloatingPointError,
            ZeroDivisionError) as exc:
        out = {"ok": False, "failure_reason": f"{type(exc).__name__}: {exc}",
               "bandwidth_a": float("nan"), "xi_hat": float("nan"),
               "gamma_tilde": float("nan"), "G": 0, "B": int(b),
               "grid_rows": [], **sq2_hls._empty_set_fields()}
    out["seed"] = cell_seed
    # SSE at gamma_tilde over SSE at tau_hat, off the SAME Stage-2 profile, so
    # the two numbers are commensurate (the CLSE minimises a different objective).
    gt = out.get("gamma_tilde", float("nan"))
    if np.isfinite(gt) and len(grid):
        sse_gt = float(sse_seq[int(np.argmin(np.abs(grid - gt)))])
        sse_th = float(sse_seq[int(np.argmin(np.abs(grid - float(tau_hat))))])
        out["sse_ratio_tilde_over_hat"] = (sse_gt / sse_th if sse_th > 0
                                           else float("nan"))
    else:
        out["sse_ratio_tilde_over_hat"] = float("nan")
    return out

# #####################################################################
# 8  REPORT WRITERS AND MANIFEST
# #####################################################################


def _describe_tau_ci(r: dict[str, Any]) -> str:
    """One thesis-safe sentence about the Stage-2b confidence SET (D8, section 3).

    Exists so the phrase a reader meets is decided HERE, once, rather than in
    whatever prose happens to be written around the table. Three cases, and the
    wording of each is fixed:

      * full admissible support accepted -> say so outright, and say that the
        location is therefore NOT localised. That is a result, not a failure.
      * disconnected -> "95% Hansen LR confidence set", component count given,
        and the outer bounds explicitly named a convenience envelope.
      * connected -> still a SET; the bounds happen to be contiguous.
    """
    if not r.get("estimation_ok", False) or not r.get("tau_ci_ok", True):
        return ("95% Hansen LR confidence set not available: "
                + str(r.get("tau_ci_failure_reason", "Stage 2b did not complete")))
    n_acc = int(r.get("tau_ci_n_accepted", 0) or 0)
    n_cand = int(r.get("tau_ci_n_candidates", 0) or 0)
    n_comp = int(r.get("tau_ci_n_components", 0) or 0)
    lo, hi = r.get("tau_ci_low", float("nan")), r.get("tau_ci_high", float("nan"))
    if r.get("tau_ci_covers_full_support", False):
        return ("The Hansen LR confidence set spans the full admissible threshold "
                f"support ({n_acc:,} of {n_cand:,} candidates accepted); the "
                "threshold location is therefore not localised by this "
                "confidence-set procedure.")
    if r.get("tau_ci_disconnected", False):
        return (f"95% Hansen LR confidence set: {n_acc:,} of {n_cand:,} candidates "
                f"accepted in {n_comp} DISCONNECTED components. "
                f"[{lo:.6f}, {hi:.6f}] is an outer envelope for convenience only "
                f"-- interior values were REJECTED and it is not an interval.")
    return (f"95% Hansen LR confidence set: {n_acc:,} of {n_cand:,} candidates "
            f"accepted, forming 1 connected component [{lo:.6f}, {hi:.6f}].")


def _report_hls_sets(hls_set: pd.DataFrame) -> None:
    """One line per cell: hull, measure, components, floor contact.

    Deliberately reports the MEASURE and the COMPONENT COUNT beside the hull,
    because a hull alone would read as an interval and a disconnected set is not
    one. A set touching a floor is named as truncated by the grid rather than
    closed by the data.
    """
    print(f"\n{'=' * 70}\nStage 2b -- HLS grid-bootstrap 95 % sets\n{'=' * 70}")
    for _, r in hls_set.iterrows():
        if not r["hls_ok"]:
            print(f"  {r['threshold_variable']:<8}{r['outcome']:<5}"
                  f"{r['specification']:<20} NO SET: {r['hls_failure_reason']}")
            continue
        touch = []
        if r["hls_touches_floor_low"]:
            touch.append("low")
        if r["hls_touches_floor_high"]:
            touch.append("high")
        print(f"  {r['threshold_variable']:<8}{r['outcome']:<5}"
              f"{r['specification']:<20}"
              f"hull [{r['hls_set_low']:.4g}, {r['hls_set_high']:.4g}]  "
              f"measure {r['hls_set_width_pp']:.4g} pp  "
              f"{int(r['hls_n_components'])} component(s)  "
              f"G={int(r['G'])}  "
              + ("touches grid bound: " + "+".join(touch)
                 if touch else "closed by the data")
              + ("  FULL SUPPORT (no localisation)" if r["hls_full_support"] else ""))


def build_hls_set_table(all_rows: list[dict[str, Any]]) -> pd.DataFrame:
    """One row per cell: the HLS set beside the Hansen set it supersedes.

    COLUMN DEFINITIONS THE NAMES DO NOT CARRY (author decision, 2026-08-23):
      hls_set_low / hls_set_high  OUTER HULL -- min and max of the accepted
          gamma, the same convention as tau_ci_low/high. When hls_n_components
          exceeds 1, some gamma between them was REJECTED, and no sentence built
          on the hull may claim coverage of the interval.
      hls_set_width_pp            MEASURE of the accepted region: the SUM of the
          component widths, not hls_set_high - hls_set_low. On a connected set
          they coincide; on a disconnected one the measure is smaller and is the
          honest number.
      hls_n_components            how many components; the components themselves
          are read off threshold_h3_hls_grid.csv and get no column here.

    The bandwidth block is `bandwidth_a` ALONE. There is no cv_c and no
    cv_at_edge: the leave-one-out CV rule was withdrawn on 2026-08-21 (A.3), so
    there is no c to search and no edge to sit on.
    """
    rows: list[dict[str, Any]] = []
    for r in all_rows:
        h = r.get("_hls") or {}
        rows.append({
            "threshold_variable": r.get("threshold_variable", ""),
            "outcome": r.get("outcome", ""),
            "specification": r.get("specification", ""),
            "primary_specification": PRIMARY_SPECIFICATION.get(
                r.get("outcome", ""), ""),
            "tau_hat": r.get("tau_hat", float("nan")),
            "gamma_tilde": h.get("gamma_tilde", float("nan")),
            "gamma_tilde_in_support": h.get("gamma_tilde_in_support", False),
            "sse_ratio_tilde_over_hat": h.get("sse_ratio_tilde_over_hat",
                                              float("nan")),
            "bandwidth_a": h.get("bandwidth_a", float("nan")),
            "xi_hat": h.get("xi_hat", float("nan")),
            "G": h.get("G", 0), "B": h.get("B", 0),
            "hls_set_low": h.get("set_low", float("nan")),
            "hls_set_high": h.get("set_high", float("nan")),
            "hls_set_width_pp": h.get("width_pp", float("nan")),
            "hls_n_components": h.get("n_components", 0),
            "hls_full_support": h.get("full_support", False),
            "hls_touches_floor_low": h.get("touches_floor_low", False),
            "hls_touches_floor_high": h.get("touches_floor_high", False),
            "mandatory_points_dropped": _format_dropped(
                h.get("mandatory_points_dropped", [])),
            "mandatory_points_merged": h.get("mandatory_points_merged", 0),
            # X-019 (CL-1 B5): survivors the unique union counts once, so that
            # G = n_reference + n_survivors - mandatory_points_coincident exactly.
            "mandatory_points_coincident": h.get("mandatory_points_coincident", 0),
            # The Hansen comparison (A.9): ETA_NONPAR_PRIMARY quadratic ONLY.
            # NaN plus a stated reason where it failed; never a kernel fallback.
            "hansen_set_low": r.get("tau_ci_low", float("nan")),
            "hansen_set_high": r.get("tau_ci_high", float("nan")),
            "hansen_set_n_components": r.get("tau_ci_n_components", 0),
            "hansen_set_failure_reason": r.get("tau_ci_failure_reason", ""),
            "hls_ok": bool(h.get("ok", False)),
            "hls_failure_reason": h.get("failure_reason", ""),
            "seed": h.get("seed", 0),
        })
    return pd.DataFrame(rows)


def build_hls_grid_table(all_rows: list[dict[str, Any]]) -> pd.DataFrame:
    """One row per (cell, bootstrap grid point). The components of the set are
    derivable from here, which is why the set table carries only their count."""
    rows: list[dict[str, Any]] = []
    for r in all_rows:
        h = r.get("_hls") or {}
        for g in h.get("grid_rows", []):
            rows.append({
                "threshold_variable": r.get("threshold_variable", ""),
                "outcome": r.get("outcome", ""),
                "specification": r.get("specification", ""),
                **g,
            })
    return pd.DataFrame(rows)


def _format_dropped(dropped: Any) -> str:
    """Dropped mandatory points as a readable list; empty string when none.

    Under the cell-own source of the dated A.6 paragraph this must ALWAYS be
    empty -- rule (i) cannot drop a point that came from the cell's own profile
    within the admissible support. It is kept, and asserted, as a guard.
    """
    if dropped is None:
        return ""
    try:
        return ";".join(f"{float(g):.6g}" for g in dropped)
    except TypeError:
        return str(dropped)


def build_h3_summary(all_rows: list[dict[str, Any]], mode: str, n_boot: int,
                     seed: int) -> pd.DataFrame:
    """
    One thesis-ready row per outcome, laid out in the FIVE-STAGE order the
    analysis actually runs in, so the sequence is visible in the artefact:

      Stage 1  existence_p_raw, threshold_supported
      Stage 2  tau_hat, then the Hansen heteroskedastic LR confidence set:
               tau_ci_low/high, tau_ci_n_components, tau_ci_disconnected,
               tau_ci_covers_full_support (tau_ci_method names the procedure)
      Stage 3  alpha_below, beta_below, alpha_above, beta_above
      Stage 4A delta_beta, delta_beta_se, slope_p_one_sided,
               slope_increase_supported
      Stage 4B fitted_below_at_tau, fitted_above_at_tau,
               estimated_level_discontinuity -- DESCRIPTIVE, no inference
      Stage 5  outcome_h3_verdict

    WHAT IS DELIBERATELY ABSENT. No p-value, standard error, interval or
    significance flag for the fitted-value discontinuity; no threshold_pattern
    categorical; no significance-gated shape label. Each was removed by explicit
    decision rather than omitted, and re-adding any of them is a methodological
    change, not a reporting one.

    Full-precision values are kept; human-readable companions (percent /
    percentage-point / per-0.1pp-FIAR) are appended so the reader never has to
    convert units.

    *all_rows* are run_h3_analysis' twelve cells; *mode*, *n_boot* and *seed*
    are recorded on each row (valid_for_inference only in final mode). Returns
    one row per cell.
    """
    rows: list[dict[str, Any]] = []
    for r in all_rows:
        outcome = r["outcome"]
        nan = float("nan")
        row = {
            # WHICH CELL THIS ROW IS -- first, because every other column is
            # conditional on it (C2.3/C2.4, 2026-08-20).
            "threshold_variable": r.get("threshold_variable", "FIAR"),
            "threshold_variable_column": r.get("threshold_variable_column", ""),
            "specification": r.get("specification", SPEC_BIVARIATE),
            "control_cols": r.get("control_cols", "(none)"),
            "n_controls": r.get("n_controls", 0),
            "primary_specification": r.get("primary_specification", False),
            "is_thesis_primary_cell": r.get("is_thesis_primary_cell", False),
            # Which cell wrote the per-outcome panel / LR profile / residual
            # diagnostics the figure stage reads. NOT the same as the thesis
            # primary for CDI/DII -- see run_h3_analysis.
            "intermediates_stem": r.get("intermediates_stem", ""),
            "outcome": outcome,
            "outcome_label": r["outcome_label"],
            "sample_definition": r["sample_definition"],
            "realised_estimand": r.get("realised_estimand", ""),
            "n_tracts": r["n_tracts"],
            # SAMPLE-AUDIT COUNTS, restored 2026-08-10. Both are computed by
            # estimate_outcome_h3() and were emitted here until bbf7c5a dropped
            # them from the summary; no decision approved that, and both were in
            # the frozen baseline. Restoring the two lines returns the file to
            # the baseline schema, so nothing about them needs a ledger licence.
            #
            # They are the only machine-readable record of two facts the prose
            # sample_definition states but a reader cannot compute from the other
            # columns: how many rows entered drop_incomplete(), and how many
            # full-market-exit tracts (CER = 1, no later-year policies) survived
            # into the estimation sample. NEITHER is recomputed here — both are
            # read straight off the result dict.
            "n_before_completeness_filter": r.get("n_before_completeness_filter", 0),
            "n_full_exit_retained": r.get("n_full_exit_retained", 0),
            # Sample STRUCTURE, reported descriptively. County structure no longer
            # defines any H3 covariance (D4); the count is kept because a reader
            # of the table should still be able to see how the sample is spread.
            "n_counties": r.get("n_counties", 0),
            "analysis_unit": ANALYSIS_UNIT,
            "regression_weighting": REGRESSION_WEIGHTING,
            "dependence_assumption": DEPENDENCE_ASSUMPTION,
            "heteroskedasticity": HETEROSKEDASTICITY,
            # --- STAGE 1: threshold existence -----------------------------
            "existence_p_raw": r.get("existence_p_raw", nan),
            # existence_p_holm / existence_family_size / slope_p_one_sided_holm /
            # slope_family_size were REMOVED 2026-08-20 (D-A). They are not kept
            # as NaN placeholders: a column named for a correction that is not
            # applied invites a reader to go looking for the adjusted number.
            "multiplicity_correction": r.get("multiplicity_correction",
                                             MULTIPLICITY_CORRECTION),
            "threshold_supported": r.get("threshold_supported", False),
            # --- STAGE 2: threshold location ------------------------------
            "tau_hat": r.get("tau_hat", nan),
            "tau_hat_pct": fiar_ratio_to_pct(r.get("tau_hat", nan)),
            "tau_ci_method": r.get("tau_ci_method", TAU_CI_METHOD),
            "tau_ci_confidence_level": r.get("tau_ci_confidence_level", TAU_CI_CONFIDENCE_LEVEL),
            "tau_ci_ok": r.get("tau_ci_ok", False),
            "tau_ci_failure_reason": r.get("tau_ci_failure_reason", ""),
            # Hansen-style OUTER BOUNDS. When tau_ci_disconnected is True some
            # gamma between them was REJECTED, so they are not "the interval".
            "tau_ci_low": r.get("tau_ci_low", nan),
            "tau_ci_high": r.get("tau_ci_high", nan),
            "tau_ci_low_pct": fiar_ratio_to_pct(r.get("tau_ci_low", nan)),
            "tau_ci_high_pct": fiar_ratio_to_pct(r.get("tau_ci_high", nan)),
            "tau_ci_n_candidates": r.get("tau_ci_n_candidates", 0),
            "tau_ci_n_accepted": r.get("tau_ci_n_accepted", 0),
            "tau_ci_n_components": r.get("tau_ci_n_components", 0),
            "tau_ci_components": r.get("tau_ci_components", ""),
            "tau_ci_disconnected": r.get("tau_ci_disconnected", False),
            # True == every admissible candidate was accepted: the LR criterion
            # did NOT localise the threshold. Never a precise interval.
            "tau_ci_covers_full_support": r.get("tau_ci_covers_full_support", False),
            "eta_hat_sq": r.get("eta_hat_sq", nan),
            "lr_critical_value": r.get("lr_critical_value", LR_CRITICAL_VALUE),
            # T-013 (2026-09-14): eta_diagnostic_nonpar2_bandwidth is Hansen's
            # nonpar=2 kernel plug-in: degenerate in the six bivariate cells
            # (5.1e-37 .. 3.9e-33 in run B) and larger in the controlled cells
            # (3.7e-12 .. 2.7e-3). The eta_bandwidth column that stood beside it
            # was STRUCTURALLY NULL (the primary nonpar=1 quadratic path has no
            # bandwidth) and left the summary in CL-1 B5 (X-020, 103 -> 102).
            "eta_diagnostic_nonpar2_bandwidth": r.get(
                "eta_diagnostic_nonpar2_bandwidth", nan),
            # T-012: whether the PRIMARY Stage-2b set exists for this cell.
            # Promoted to row keys in estimate_outcome_h3, so this builder never
            # reaches into the private payload and the set stays a set.
            "hls_ok": bool(r.get("hls_ok", False)),
            "hls_failure_reason": r.get("hls_failure_reason", ""),
            # --- STAGE 3: the two fitted regime equations -----------------
            "alpha_below": r.get("alpha_below", nan),
            "beta_below": r.get("beta_below", nan),
            "alpha_above": r.get("alpha_above", nan),
            "beta_above": r.get("beta_above", nan),
            # --- STAGE 4A: CONFIRMATORY one-sided slope test --------------
            "slope_hypothesis": r.get("slope_hypothesis", SLOPE_HYPOTHESIS),
            "delta_beta": r.get("delta_beta", nan),
            "delta_beta_se": r.get("delta_beta_se", nan),
            "delta_beta_z": r.get("delta_beta_z", nan),
            "slope_p_one_sided": r.get("slope_p_one_sided", nan),
            "slope_increase_supported": r.get("slope_increase_supported", False),
            # --- STAGE 4B: DESCRIPTIVE fitted-value discontinuity ---------
            #     No p-value, SE, interval or significance flag, by decision.
            "fitted_below_at_tau": r.get("fitted_below_at_tau", nan),
            "fitted_above_at_tau": r.get("fitted_above_at_tau", nan),
            "estimated_level_discontinuity": r.get("estimated_level_discontinuity", nan),
            "level_discontinuity_inference": "none - descriptive estimate only",
            # --- STAGE 5: verdict + descriptive pattern -------------------
            "outcome_h3_verdict": r["outcome_h3_verdict"],
            "pattern_label": r.get("pattern_label", "n/a"),
            "fitted_pattern_descriptive": r.get("fitted_pattern_descriptive", "n/a"),
            "level_shift_descriptive_note": r.get("level_shift_descriptive_note", "n/a"),
            "level_shift_inferential_status": LEVEL_SHIFT_INFERENTIAL_STATUS,
            # D8 / section 3: the Stage-2b set, described as a SET. Present so a
            # reader never has to infer structure from a pair of bounds.
            "tau_ci_is_set_not_interval": True,
            "tau_ci_readout": _describe_tau_ci(r),
            # --- support / identification diagnostics ---------------------
            "n_below": r.get("n_below", 0),
            "n_above": r.get("n_above", 0),
            "n_grid_candidates": r.get("n_grid_candidates", 0),
            "n_grid_candidates_existence": r.get("n_grid_candidates_existence", 0),
            # estimation_ok is the FIRST input to the verdict rule; without it a
            # reader of the CSV cannot tell an INSUFFICIENT verdict caused by a
            # failed fit from one caused by weak identification.
            "estimation_ok": r.get("estimation_ok", False),
            "estimation_error": r.get("estimation_error", ""),
            "weak_identification_flag": r.get("weak_identification_flag", False),
            "weak_identification_reason": r.get("weak_identification_reason", ""),
            # --- human-readable companions --------------------------------
            "beta_below_per_0p1pp_fiar": slope_per_tenth_pp(r.get("beta_below", nan)),
            "beta_above_per_0p1pp_fiar": slope_per_tenth_pp(r.get("beta_above", nan)),
            "delta_beta_per_0p1pp_fiar": slope_per_tenth_pp(r.get("delta_beta", nan)),
            "fitted_below_at_tau_pp": outcome_ratio_to_pp(r.get("fitted_below_at_tau", nan)),
            "fitted_above_at_tau_pp": outcome_ratio_to_pp(r.get("fitted_above_at_tau", nan)),
            "estimated_level_discontinuity_pp": outcome_ratio_to_pp(
                r.get("estimated_level_discontinuity", nan)),
            # --- provenance ------------------------------------------------
            # --- STAGE 4A: the IUT's SECOND component (D-C) --------------
            "beta_above_se": r.get("beta_above_se", nan),
            "beta_above_z": r.get("beta_above_z", nan),
            "beta_above_p_one_sided": r.get("beta_above_p_one_sided", nan),
            "beta_above_supported": r.get("beta_above_supported", False),
            "slope_hypothesis_components": r.get("slope_hypothesis_components", ""),
            # --- STAGE 4B: the jump test, and the caveat beside it (D-D) --
            "level_jump_se_jumpspec": r.get("level_jump_se_jumpspec", nan),
            "level_jump_z_jumpspec": r.get("level_jump_z_jumpspec", nan),
            "level_jump_p_one_sided_jumpspec": r.get(
                "level_jump_p_one_sided_jumpspec", nan),
            "level_jump_pp": outcome_ratio_to_pp(
                r.get("estimated_level_discontinuity", nan)),
            "outcome_sd": r.get("outcome_sd", nan),
            "level_jump_note": r.get("level_jump_note", LEVEL_JUMP_NOTE),
            # --- C2.5: the weak-identification flags, EXPORTED ------------
            #     They already decided the verdict (identification_ok); a
            #     reader could not see WHY a cell was downgraded without them.
            "weak_identification_hard": r.get("weak_identification_hard", False),
            "threshold_at_grid_boundary": r.get("threshold_at_grid_boundary", False),
            "objective_profile_flat": r.get("objective_profile_flat", False),
            "insufficient_common_support": r.get("insufficient_common_support", False),
            "tau_ci_touches_grid_bound": r.get("tau_ci_touches_grid_bound", False),
            # --- provenance ------------------------------------------------
            "model_specification": r["model_specification"],
            "fiar_definition": r["fiar_definition"],
            "admissibility_rule": ADMISSIBILITY_RULE,
            "existence_bootstrap_draws": n_boot,
            "seed": seed,
            "run_mode": mode,
            "valid_for_inference": (mode == "final"),
        }
        rows.append(row)
    return pd.DataFrame(rows)


def _overall_h3_conclusion(results: dict[str, dict[str, Any]]) -> str:
    """One sentence, generated from the four-branch verdicts only.

    It reports H3 and nothing else: the estimated fitted-value discontinuity
    carries no inference, so it can support no sentence of this kind and is not
    mentioned here.
    """
    supported = [o for o in H3_OUTCOMES
                 if results[o]["outcome_h3_verdict"] == H3_VERDICT_SUPPORTED]
    no_threshold = [o for o in H3_OUTCOMES
                    if results[o]["outcome_h3_verdict"] == H3_VERDICT_NO_THRESHOLD]
    no_slope = [o for o in H3_OUTCOMES
                if results[o]["outcome_h3_verdict"] == H3_VERDICT_NO_SLOPE_INCREASE]
    failed = [o for o in H3_OUTCOMES
              if results[o]["outcome_h3_verdict"] == H3_VERDICT_INSUFFICIENT]

    parts: list[str] = []
    if len(supported) == 3:
        parts.append("H3 supported for all three outcomes (CER, CDI, DII).")
    elif supported:
        parts.append(f"H3 supported for {', '.join(supported)}.")
    else:
        parts.append("H3 not supported for any outcome.")
    if no_slope:
        verb = "has" if len(no_slope) == 1 else "have"
        parts.append(f"{', '.join(no_slope)} {verb} a supported threshold but no "
                     f"evidence of slope steepening above it.")
    if no_threshold:
        verb = "does" if len(no_threshold) == 1 else "do"
        parts.append(f"{', '.join(no_threshold)} {verb} not support a threshold.")
    if failed:
        parts.append(f"{', '.join(failed)} could not be interpreted "
                     f"(estimation or identification failure).")
    return " ".join(parts)


def print_cell_matrix(summary: pd.DataFrame) -> None:
    """The 12-cell verdict table. Reporting only -- reads the summary frame.

    One line per (candidate, outcome, specification). The star marks the cell the
    thesis reports as primary for that outcome; every other line is a comparison
    and is labelled as one, so no reader has to work out which of twelve numbers
    is the result.
    """
    print(f"\n{'=' * 100}")
    print("ALL CELLS -- 2 threshold candidates x 3 outcomes x 2 specifications")
    print(f"{'=' * 100}")
    print(f"  {'cand':<8} {'outc':<5} {'specification':<19} {'n':>7} {'tau%':>8} "
          f"{'exist p':>9} {'b_abv p':>9} {'dbeta p':>9}  verdict")
    print("  " + "-" * 96)
    for _, r in summary.iterrows():
        star = " *" if r.get("is_thesis_primary_cell") else "  "
        tau = (f"{fiar_ratio_to_pct(r['tau_hat']):.3f}"
               if np.isfinite(r.get("tau_hat", float("nan"))) else "  n/a")
        def _p(col: str, r=r) -> str:
            v = r.get(col, float("nan"))
            return f"{v:.4f}" if np.isfinite(v) else "   n/a"
        print(f"{star}{r['threshold_variable']:<8} {r['outcome']:<5} "
              f"{r['specification']:<19} {int(r['n_tracts']):>7,} {tau:>8} "
              f"{_p('existence_p_raw'):>9} {_p('beta_above_p_one_sided'):>9} "
              f"{_p('slope_p_one_sided'):>9}  {r['outcome_h3_verdict']}")
    print("  " + "-" * 96)
    print("  * = the cell the thesis reports as primary for that outcome "
          "(FIAR candidate, PRIMARY_SPECIFICATION).")
    print(f"  Stage 4A is an INTERSECTION-UNION test: H3 is supported only when "
          f"BOTH b_abv p and dbeta p are < {H3_ALPHA}.")

    # The jump test, reported apart from the verdict table so it cannot be read
    # as one of its inputs.
    print("\n  Stage 4B -- level jump J(tau_hat), BIVARIATE ROWS ONLY, "
          "DESCRIPTIVE + one-sided delta-method p:")
    print(f"  {'cand':<8} {'outc':<5} {'specification':<19} {'J (pp)':>10} "
          f"{'SE':>10} {'z':>7} {'p':>9}")
    print("  " + "-" * 76)
    for _, r in summary.iterrows():
        jp = r.get("level_jump_p_one_sided_jumpspec", float("nan"))
        if not np.isfinite(jp):
            print(f"  {r['threshold_variable']:<8} {r['outcome']:<5} "
                  f"{r['specification']:<19} {'--':>10} {'--':>10} {'--':>7} "
                  f"{'not computed':>9}")
            continue
        print(f"  {r['threshold_variable']:<8} {r['outcome']:<5} "
              f"{r['specification']:<19} {r['level_jump_pp']:>10.4f} "
              f"{r['level_jump_se_jumpspec']:>10.5f} "
              f"{r['level_jump_z_jumpspec']:>7.2f} {jp:>9.4f}")
    print("  " + "-" * 76)
    print(f"  {LEVEL_JUMP_NOTE}")
    print("  It reaches NO verdict: assign_h3_verdict does not take it.")


def print_candidate_comparison(cand: pd.DataFrame, pov_missing: pd.DataFrame) -> None:
    """C2.4's console block. Reporting only.

    *cand* is the comparison table, *pov_missing* the profile of the tracts
    missing poverty_rate (build_candidate_comparison's pair). Returns nothing."""
    print(f"\n  {'outcome':<5} {'n common':>9} {'tau FIAR%':>10} {'tau pov%':>10} "
          f"{'p FIAR':>9} {'p pov':>9} {'above both':>11} {'Jaccard':>8}  smaller p")
    print("  " + "-" * 92)
    for _, r in cand.iterrows():
        print(f"  {r['outcome']:<5} {int(r['n_common_sample']):>9,} "
              f"{fiar_ratio_to_pct(r['tau_hat_FIAR']):>10.3f} "
              f"{100 * r['tau_hat_poverty']:>10.3f} "
              f"{r['existence_p_FIAR']:>9.4f} {r['existence_p_poverty']:>9.4f} "
              f"{int(r['n_above_both']):>11,} {r['jaccard_above']:>8.3f}  "
              f"{r['hansen_smaller_p_candidate']}")
    print("  " + "-" * 92)
    print(f"  {HANSEN_CANDIDATE_RULE}")
    print("  Common sample per outcome; the primary rows above are on each "
          "candidate's own full sample.")
    n_missing = int(pov_missing["n_tracts"].sum())
    print(f"\n  poverty_rate is missing for {n_missing:,} panel tracts (all ACS "
          f"join misses). Top states:")
    for _, r in pov_missing.head(8).iterrows():
        print(f"     {r['state']:<4} {int(r['n_tracts']):>4} tracts, "
              f"{int(r['policies_total']):>7,} policies "
              f"(median {r['policies_median']:.0f}/tract)")


def print_h3_summary(results: dict[str, dict[str, Any]], q_col: str, mode: str,
                     n_boot: int) -> None:
    """The primary H3 console report, in the five-stage order. Reporting only --
    reads the stored, already-computed statistics and never recalculates.

    WHAT IT PRINTS, STATED EXACTLY (CL-1 B3). *results* holds one row per outcome,
    the thesis-primary cell. Stage 2 prints the Hansen LR comparison layer
    (tau_ci_*), not the primary HLS set, which _report_hls_sets() prints from the
    set table. Stage 4A prints the delta-beta test only; the beta_above test
    (beta_above_p_one_sided) and the intersection-union rule reach the reader
    through the summary table and the verdict, not through this report (Stage 3
    prints the beta_above COEFFICIENT). *n_boot* is accepted and not read. The OVERALL
    sentence comes from _overall_h3_conclusion().

    One section per helper below (CL-1 B4); the output is unchanged.
    """
    print(f"\n{'=' * 78}\nH3 -- FIAR thresholds and changes in coverage responses"
          f"{'  [SMOKE -- NOT VALID FOR INFERENCE]' if mode == 'smoke' else ''}\n{'=' * 78}")
    _report_h3_design(q_col)
    _report_h3_stage1(results)
    _report_h3_stage2(results)
    _report_h3_stage3(results)
    _report_h3_stage4a(results)
    _report_h3_stage4b(results)
    _report_h3_stage5(results)

    if mode == "smoke":
        print("\n   *** SMOKE MODE -- these numbers are for wiring/tests only and are NOT valid "
              "for inference. ***")


def _report_pct(x: float) -> str:
    """A FIAR ratio as a percentage for the H3 report, or n/a."""
    return f"{fiar_ratio_to_pct(x):.3f}%" if np.isfinite(x) else "   n/a"


def _report_pp(x: float) -> str:
    """An outcome ratio as signed percentage points for the H3 report, or n/a."""
    return f"{outcome_ratio_to_pp(x):+.3f}" if np.isfinite(x) else "   n/a"


def _report_h3_design(q_col: str) -> None:
    """Section 0: the design the report's numbers come from."""
    print("\n0. Design")
    print(f"   Unit of analysis   : {ANALYSIS_UNIT}")
    print(f"   Regression weight  : {REGRESSION_WEIGHTING}")
    print(f"   Dependence         : {DEPENDENCE_ASSUMPTION}")
    print(f"   Heteroskedasticity : {HETEROSKEDASTICITY}")
    print(f"   Baseline FIAR year : {BASELINE_YEAR}   Outcome period: "
          f"{OUTCOME_YEARS[0]}->{OUTCOME_YEARS[1]}")
    print(f"   FIAR definition    : CBO ({q_col} = median_premium / median_hh_income)")
    print(f"   Model              : fully switching (spec={MODEL_SPECIFICATION})")
    print(f"   Slope hypothesis   : {SLOPE_HYPOTHESIS}")


def _report_h3_stage1(results: dict[str, dict[str, Any]]) -> None:
    """Section 1: threshold existence."""
    print(f"\n1. STAGE 1 -- Does a threshold exist?  "
          f"(three independent tests, each at alpha = {H3_ALPHA})")
    print(f"   {'Outcome':<8} {'n':>8} {'p raw':>9}  Conclusion")
    print("   " + "-" * 42)
    for o in H3_OUTCOMES:
        r = results[o]
        pr = f"{r.get('existence_p_raw', float('nan')):.4f}" if r["estimation_ok"] else "   n/a"
        concl = ("supported" if r.get("threshold_supported")
                 else ("not supported" if r["estimation_ok"] else "estimation failed"))
        print(f"   {o:<8} {r['n_tracts']:>8,} {pr:>9}  {concl}")


def _report_h3_stage2(results: dict[str, dict[str, Any]]) -> None:
    """Section 2: tau_hat and the Hansen LR comparison layer."""
    pct = _report_pct
    print("\n2. STAGE 2 -- Where is the threshold, and how well is it located?")
    print("   2a  point estimate: tau_hat = argmin SSE(gamma) over the admissible "
          "observed-value grid")
    print(f"   2b  uncertainty    : {TAU_CI_METHOD}")
    print(f"       confidence level {TAU_CI_CONFIDENCE_LEVEL:.2f}, "
          f"critical value c = {LR_CRITICAL_VALUE:.6f}")
    for o in H3_OUTCOMES:
        r = results[o]
        print(f"\n   {o}")
        if not r["estimation_ok"]:
            print("      estimation failed -- no threshold to locate")
            continue
        print(f"      tau_hat: {pct(r['tau_hat'])}   "
              f"({r.get('n_below', 0):,} tracts below / {r.get('n_above', 0):,} above)")
        if not r.get("tau_ci_ok", False):
            # STAGE 2b ALONE has failed. Everything else about this outcome stands.
            print(f"      95% LR confidence set: NOT AVAILABLE "
                  f"({r.get('tau_ci_failure_reason', 'unknown')})")
            print( "      tau_hat, the existence test and the slope test are unaffected.")
            continue
        n_acc = r.get("tau_ci_n_accepted", 0)
        n_cand = r.get("tau_ci_n_candidates", 0)
        n_comp = r.get("tau_ci_n_components", 0)
        if r.get("tau_ci_covers_full_support", False):
            print( "      95% LR confidence set covers the FULL admissible threshold "
                   "support;")
            print(f"      threshold location is NOT localised by the LR criterion "
                  f"({n_acc:,}/{n_cand:,} candidates accepted).")
            print(f"      outer bounds [{pct(r['tau_ci_low'])}, {pct(r['tau_ci_high'])}] "
                  f"are the support itself, NOT a precise interval.")
        elif r.get("tau_ci_disconnected", False):
            print(f"      95% LR accepted set has {n_comp} connected components "
                  f"({n_acc:,}/{n_cand:,} candidates accepted)")
            print(f"      outer bounds: [{pct(r['tau_ci_low'])}, {pct(r['tau_ci_high'])}]  "
                  f"-- values in between were REJECTED;")
            print( "      see the LR profile for the exact accepted regions.")
        else:
            print(f"      Hansen heteroskedastic LR 95% CI: "
                  f"[{pct(r['tau_ci_low'])}, {pct(r['tau_ci_high'])}]")
            print(f"      quadratic nuisance scale (nonpar=1), "
                  f"{n_acc:,}/{n_cand:,} candidates accepted, 1 component")
        if r.get("weak_identification_reason"):
            print(f"      identification flags: {r['weak_identification_reason']}")


def _report_h3_stage3(results: dict[str, dict[str, Any]]) -> None:
    """Section 3: the two fitted regime equations."""
    print("\n3. STAGE 3 -- The two fitted regime equations  (outcome ratio on FIAR ratio)")
    print(f"   {'Outcome':<8}  below tau                            above tau")
    print("   " + "-" * 74)
    for o in H3_OUTCOMES:
        r = results[o]
        if not r["estimation_ok"]:
            print(f"   {o:<8}  n/a")
            continue
        lo = f"y = {r['alpha_below']:+.5f} {r['beta_below']:+.5f}*q"
        hi = f"y = {r['alpha_above']:+.5f} {r['beta_above']:+.5f}*q"
        print(f"   {o:<8}  {lo:<36} {hi}")


def _report_h3_stage4a(results: dict[str, dict[str, Any]]) -> None:
    """Section 4A: the delta-beta component of the confirmatory test."""
    print(f"\n4A. STAGE 4A -- CONFIRMATORY: does the slope steepen?  "
          f"({SLOPE_HYPOTHESIS};")
    print(f"    HC0 standard errors; three independent tests, each at alpha = {H3_ALPHA})")
    print(f"   {'Outcome':<8} {'d.beta':>11} {'SE':>10} {'z':>7} {'p 1s':>8}  Conclusion")
    print("   " + "-" * 60)
    for o in H3_OUTCOMES:
        r = results[o]
        if not r["estimation_ok"]:
            print(f"   {o:<8} {'n/a':>11}")
            continue
        print(f"   {o:<8} {r['delta_beta']:>+11.5f} {r['delta_beta_se']:>10.5f} "
              f"{r['delta_beta_z']:>7.2f} {r['slope_p_one_sided']:>8.4f}  "
              f"{'supported' if r.get('slope_increase_supported') else 'not supported'}")


def _report_h3_stage4b(results: dict[str, dict[str, Any]]) -> None:
    """Section 4B: the descriptive fitted values at tau_hat."""
    pp = _report_pp
    print("\n4B. STAGE 4B -- DESCRIPTIVE: fitted values at tau_hat  (outcome pp)")
    print("    NO inference is attached to these numbers. The discontinuity below is an")
    print("    ESTIMATED fitted-value difference, NOT a tested or significant jump.")
    print(f"   {'Outcome':<8} {'fitted below':>14} {'fitted above':>14} {'discontinuity':>15}")
    print("   " + "-" * 56)
    for o in H3_OUTCOMES:
        r = results[o]
        if not r["estimation_ok"]:
            print(f"   {o:<8} {'n/a':>14}")
            continue
        print(f"   {o:<8} {pp(r['fitted_below_at_tau']):>14} {pp(r['fitted_above_at_tau']):>14} "
              f"{pp(r['estimated_level_discontinuity']):>15}")


def _report_h3_stage5(results: dict[str, dict[str, Any]]) -> None:
    """Section 5: the verdicts and the OVERALL sentence."""
    print("\n5. STAGE 5 -- H3 verdict  (threshold existence + one-sided slope increase ONLY)")
    for o in H3_OUTCOMES:
        print(f"   {o:<8}: {results[o]['outcome_h3_verdict']}")
        print(f"   {'':<8}  slope pattern (descriptive): "
              f"{results[o].get('pattern_label', 'n/a')}")
        print(f"   {'':<8}  {results[o].get('fitted_pattern_descriptive', 'n/a')}")
        print(f"   {'':<8}  {results[o].get('level_shift_descriptive_note', 'n/a')}")
    print(f"   OVERALL : {_overall_h3_conclusion(results)}")


def write_run_manifest(
    manifest_path: str, base_dir: str, inputs: dict[str, str], config: dict[str, Any],
    outputs: list[str], runtime_s: float, warnings: list[str],
    git: dict[str, Any], stale: list[dict[str, Any]],
    declared: list[dict[str, Any]],
) -> None:
    """Reproducibility manifest (Section 16): environment, git state, input SHA-256
    hashes, configuration, seeds, runtime and outputs -- written as JSON.

    Built by core_io.stage_manifest, so every stage's manifest has ONE shape:
    `script`, `executed_utc`, a nested `environment` block, and a `git` block of
    {commit, branch, working_tree_dirty}. Manifests that disagree about the shape
    of their own provenance cannot be compared by a reader or a test.
    """
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="10_SQ2_threshold.py",
        base_dir=base_dir,
        input_paths=[p for p in inputs.values() if os.path.exists(p)],
        outputs=[core_io.project_relative(p, base_dir) for p in outputs],
        runtime_seconds=runtime_s,
        git=git,
        seed=RANDOM_SEED,
        warnings=warnings,
        stale_inputs=stale,
        extra={
            "role": "SQ2 primary H3 threshold analysis",
            "declared_inputs": declared,
            **core_io.primary_reads_extra(
                [p for p in inputs.values() if os.path.exists(p)]),   # PASS-1
            "config": config,
        },
    )
    core_io.write_manifest(manifest_path, manifest, base_dir)


def stage_inputs(base_dir: str, run_root: "str | None" = None) -> list[core_io.StageInput]:
    """Every file this stage declares it reads, the script that produces it, and
    the files it is derived FROM (which the staleness guard compares against).

    PASS-1: the NFIP file is the run's own (*run_root*, *base_dir* when
    omitted). In a pass fiar_tract and acs_analysis of the baseline year and
    the income-tercile cut file are the primary tree's (shared_input), declared
    without depends_on: the pass neither rebuilds them nor dates them against
    its own NFIP extract."""
    proc = os.path.join(run_root or base_dir, PROCESSED_DATA_DIR)
    raw = os.path.join(base_dir, RAW_DATA_DIR)
    nfip = os.path.join(proc, NFIP_ANALYSIS_FILENAME)
    primary = core_io.run_context().is_primary
    cut = ([] if primary else [core_io.StageInput(
        path=tercile_cut_source(proc)[0],
        produced_by="09_SQ1_national.py --income-basis B19013 (primary tree)")])
    return [
        core_io.StageInput(path=nfip, produced_by="03_nfip_filters_applied.py"),
        core_io.StageInput(
            path=shared_input(proc, FIAR_TRACT_FILENAME_TMPL.format(year=BASELINE_YEAR)),
            produced_by="09_SQ1_national.py --income-basis B19013",
            depends_on=(nfip,) if primary else ()),
        *cut,
        core_io.StageInput(
            path=shared_input(proc, ACS_ANALYSIS_FILENAME_TMPL.format(year=BASELINE_YEAR)),
            produced_by="06_acs_filters_applied.py"),
        # The two Census files core_geo needs to build the Connecticut mapping the
        # outcome aggregates are harmonised through. Declared NON-OPTIONAL and for
        # the same reason 10_SQ2_indicators.py declares them: without the rename
        # every Connecticut join fails, and the staleness guard must see a file
        # this stage's sample depends on.
        core_io.StageInput(
            path=os.path.join(raw, CROSSWALK_FILENAME),
            produced_by=("a manual Census download — tab20_tract20_tract10_natl.txt, "
                         "the 2020<->2010 tract relationship file")),
        core_io.StageInput(
            path=os.path.join(raw, CT_RELATIONSHIP_FILENAME),
            produced_by=("a manual Census download — acs22_cousub22_tract22_st09.txt, "
                         "the 2022 Connecticut relationship file")),
        # D4.8 (D4.6-2): build_base_panel reads 07b's two unit files and
        # _hls_set_for_cell reads sq2_hls's mandatory points, both from the run's
        # own tree. The points are optional here because only Stage 2b of
        # --mode final reads them, and it raises naming sq2_hls when they are
        # absent; 10b and 10d see these through tr.stage_inputs or their own lists.
        *(core_io.StageInput(path=p, produced_by="07b_tract_units.py", depends_on=(nfip,))
          for p in unit_file_paths(run_root or base_dir)),
        core_io.StageInput(
            path=os.path.join(run_root or base_dir, sq2_hls.MANDATORY_POINTS_RELPATH),
            produced_by="sq2_hls.py (Part B)", optional=True),
    ]


def unit_file_paths(run_root: str) -> tuple[str, str]:
    """07b's (tract_units, unit_panel) of the outcome pair under *run_root*: the
    two files build_base_panel reads. stage_inputs declares them, and 10d, 10e
    and sq2_hls, which build the panel through it, record them from here.

    Returns the two paths, in that order."""
    return (_UNITS.tract_units_path(run_root, OUTCOME_YEARS),
            _UNITS.unit_panel_path(run_root, OUTCOME_YEARS))


def manifest_inputs(inputs: list[core_io.StageInput], base_dir: str) -> dict[str, str]:
    """{project-relative path: path} of every declared input, in declaration
    order: what write_run_manifest hashes (those that exist). One list for the
    guard and the manifest, so the manifest cannot record less than the stage
    declares (D4.6-4).

    *inputs* are the declared StageInputs, *base_dir* the repository root."""
    return {core_io.project_relative(i.path, base_dir): i.path for i in inputs}

# #####################################################################
# 9  CLI (main, argparse)
# #####################################################################


def main(mode: str = "final", n_boot: int | None = None,
         allow_dirty: bool = False, force: bool = False) -> None:
    """
    Primary H3 analysis entry point. Loads/builds the panel once (Steps A-C),
    then runs the three-step own-threshold pipeline for CER/CDI/DII (national,
    CBO FIAR), writes threshold_h3_summary.csv + a regime panel and an LR profile
    per cell (outcome x threshold variable x specification) + the household-burden
    translation + a reproducibility manifest, and prints the H3 report.

    mode="final"  -> FINAL_N_BOOT draws, results under output/tables/sq2/primary,
                     intermediates under data/processed.
    mode="smoke"  -> SMOKE_N_BOOT draws, outputs under data/processed/smoke,
                     flagged NOT valid for inference (cannot overwrite canonical).
    """
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    global _PROC_DIR  # noqa: PLW0603 - module state set once by main()
    if mode not in ("smoke", "final"):
        raise ValueError(f"mode must be 'smoke' or 'final', got {mode!r}")
    t0 = time.perf_counter()
    n_boot = n_boot if n_boot is not None else (SMOKE_N_BOOT if mode == "smoke" else FINAL_N_BOOT)

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)
    # D-RULE: results and intermediates go to different places (see
    # resolve_out_dirs). out_dir is the directory the per-outcome INTERMEDIATES
    # land in.
    # PASS-1: results and intermediates under RUN_ROOT (the repository root on
    # the primary pass, pairs/<pair> under a pass).
    _dirs = resolve_out_dirs(mode, RUN_ROOT)
    out_dir, results_dir = _dirs["proc_dir"], _dirs["results_dir"]
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(results_dir, exist_ok=True)
    nfip_path = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME)
    _PROC_DIR = proc_dir

    # Artefacts that correspond to no commit cannot support a reproducibility
    # claim; an input superseded by something it was derived from produces
    # numbers about a sample that no longer exists. Both checked before any work.
    git = core_io.require_clean_working_tree(base_dir, allow_dirty,
                                             "10_SQ2_threshold.py")
    _stage_inputs = stage_inputs(base_dir, RUN_ROOT)
    declared = core_io.validate_inputs(_stage_inputs, base_dir)
    stale = core_io.assert_inputs_not_stale(_stage_inputs, base_dir, force,
                                            "10_SQ2_threshold.py")

    q_col, premium_col = FIAR_DEFINITION_COLS["CBO"]
    print(f"Script started (mode={mode}, n_boot={n_boot}, spec={MODEL_SPECIFICATION}, "
          f"FIAR=CBO/{q_col}).")
    if mode == "smoke":
        print("  *** SMOKE MODE: reduced bootstrap, outputs -> data/processed/smoke, NOT valid for "
              "inference. ***")

    df = build_analysis_frame(proc_dir, nfip_path, announce=True)

    print(f"\n{'=' * 70}\nSteps 1-3 -- own-threshold H3 pipeline (CER/CDI/DII)\n{'=' * 70}")
    results, all_rows = run_h3_analysis(df, n_boot, RANDOM_SEED, out_dir)

    summary = build_h3_summary(all_rows, mode, n_boot, RANDOM_SEED)
    # D-RULE: the citable tables and the manifest go to results_dir.
    summary_path = os.path.join(results_dir, THRESHOLD_H3_SUMMARY_FILENAME)
    summary.to_csv(summary_path, index=False, lineterminator="\n")
    print(f"\nSaved {THRESHOLD_H3_SUMMARY_FILENAME} ({len(summary)} rows) to "
          f"{os.path.relpath(summary_path, base_dir)}")

    # --- STAGE 2b REPLACEMENT: the two HLS tables (2026-08-22) ------------
    #     Written beside the summary, never into it: the summary's columns are
    #     frozen, so the HLS set is purely additive and every existing reader of
    #     threshold_h3_summary.csv keeps working unchanged.
    hls_set = build_hls_set_table(all_rows)
    hls_set_path = os.path.join(results_dir, THRESHOLD_H3_HLS_SET_FILENAME)
    # The header comment carries the three definitions the column names do not:
    # outer hull, measure, component count (author decision 2026-08-23).
    with open(hls_set_path, "w", encoding="utf-8", newline="") as fh:
        fh.write(HLS_SET_HEADER_COMMENT)
        hls_set.to_csv(fh, index=False, lineterminator="\n")
    print(f"\nSaved {THRESHOLD_H3_HLS_SET_FILENAME} ({len(hls_set)} rows) to "
          f"{os.path.relpath(hls_set_path, base_dir)}")

    hls_grid = build_hls_grid_table(all_rows)
    hls_grid_path = os.path.join(results_dir, THRESHOLD_H3_HLS_GRID_FILENAME)
    hls_grid.to_csv(hls_grid_path, index=False, lineterminator="\n")
    print(f"Saved {THRESHOLD_H3_HLS_GRID_FILENAME} ({len(hls_grid)} rows) to "
          f"{os.path.relpath(hls_grid_path, base_dir)}")
    _report_hls_sets(hls_set)

    print_h3_summary(results, q_col, mode, n_boot)
    print_cell_matrix(summary)

    # --- C2.4: the two candidates, on the COMMON sample ------------------
    print(f"\n{'=' * 70}\nThreshold candidates: FIAR vs poverty_rate "
          f"(common sample)\n{'=' * 70}")
    cand, pov_missing = build_candidate_comparison(df, n_boot, RANDOM_SEED)
    cand_path = os.path.join(results_dir, THRESHOLD_H3_CANDIDATE_FILENAME)
    cand.to_csv(cand_path, index=False, lineterminator="\n")
    pov_path = os.path.join(results_dir, THRESHOLD_H3_POVERTY_MISSING_FILENAME)
    pov_missing.to_csv(pov_path, index=False, lineterminator="\n")
    print_candidate_comparison(cand, pov_missing)
    print(f"\nSaved {THRESHOLD_H3_CANDIDATE_FILENAME} ({len(cand)} rows) and "
          f"{THRESHOLD_H3_POVERTY_MISSING_FILENAME} ({len(pov_missing)} rows).")

    # --- Household translation: CER's tau_hat to the household level --------
    # The banner goes BEFORE the call because build_hbs_table() re-derives CER's
    # estimation sample through prepare_outcome_sample(), which logs its filters
    # the same way Steps 1-3 did. Under this header those lines read as what they
    # are -- the same sample being reconstructed -- instead of as fresh attrition.
    print(f"\n{'=' * 70}\nHousehold translation of CER's threshold "
          f"(re-deriving CER's estimation sample)\n{'=' * 70}")
    hbs_path: str | None = None
    hbs_built = build_hbs_table(df, results, q_col, premium_col)
    if hbs_built is not None:
        hbs_frame, hbs_terciles = hbs_built
        hbs_path = os.path.join(results_dir, THRESHOLD_H3_HBS_FILENAME)
        hbs_frame.to_csv(hbs_path, index=False, lineterminator="\n")
        print_hbs_report(hbs_frame, hbs_terciles)
        print(f"\nSaved {THRESHOLD_H3_HBS_FILENAME} ({len(hbs_frame):,} tracts) to "
              f"{os.path.relpath(hbs_path, base_dir)}")
    else:
        print("\nHousehold translation skipped: CER did not estimate, so there is no threshold to "
              "translate.")

    # Every ESTIMATED cell wrote a set, so every one is declared. Walking
    # all_rows rather than H3_OUTCOMES is the point: the manifest names the
    # twelve stems that exist, and a file the run wrote but the manifest does not
    # name cannot be tied to the commit that made it. (W6 residual diagnostics
    # and the per-regime VIF are declared on the same rule.)
    _written = [r["intermediates_stem"] for r in all_rows if r.get("estimation_ok")]
    # The two Stage-2b tables are DECLARED here, not just written: an artefact a
    # stage produces without naming it in its own manifest cannot be traced back
    # to the run that made it (defect follow-up to the C-code commit, 2026-08-23).
    outputs = ([summary_path, cand_path, pov_path,
                hls_set_path, hls_grid_path]
               + [os.path.join(out_dir, t.format(stem=st))
                  for t in (THRESHOLD_H3_PANEL_TMPL, THRESHOLD_H3_LR_PROFILE_TMPL,
                            THRESHOLD_H3_RESID_DIAG_TMPL, THRESHOLD_H3_REGIME_VIF_TMPL)
                  for st in _written]
               + ([hbs_path] if hbs_path else []))
    config = {
        "mode": mode, "n_boot": n_boot, "seed": RANDOM_SEED, "spec": MODEL_SPECIFICATION,
        "weighting": WEIGHTING, "fiar_definition": "CBO", "q_col": q_col,
        "baseline_year": BASELINE_YEAR, "outcome_years": list(OUTCOME_YEARS),
        "admissibility_rule": ADMISSIBILITY_RULE, "min_regime_frac": MIN_REGIME_FRAC,
        "grid_max_points": GRID_MAX_POINTS, "controls": [], "alpha": H3_ALPHA,
    }
    # D4.8 (D4.6-4): the manifest hashes exactly what stage_inputs declares (in a
    # pass the income-tercile cut file included), not a hand-typed subset of it.
    inputs = manifest_inputs(_stage_inputs, base_dir)
    # PASS-1 (R2): the pass's eligibility against the primary's, per unit_id.
    # None, and nothing written, on the primary run.
    if not core_io.run_context().is_primary:
        delta_path = write_pair_eligibility_delta(proc_dir, results_dir)
        if delta_path:
            outputs.append(delta_path)
            print(f"Saved {PAIR_ELIGIBILITY_DELTA_FILENAME} to "
                  f"{os.path.relpath(delta_path, base_dir)}")
    warnings = [f"{o}: {results[o].get('estimation_error', '')}"
                for o in H3_OUTCOMES if not results[o]["estimation_ok"]]
    manifest_path = os.path.join(results_dir, THRESHOLD_H3_MANIFEST_FILENAME)
    write_run_manifest(manifest_path, base_dir, inputs, config,
                       outputs + [os.path.join(RUN_ROOT, LOG_PATH)],
                       time.perf_counter() - t0, warnings, git, stale, declared)
    print(f"Saved {THRESHOLD_H3_MANIFEST_FILENAME} (runtime {time.perf_counter() - t0:.1f}s)")
    print(f"  Log: {LOG_PATH.replace(os.sep, '/')}")
    print("\nScript finished.")


if __name__ == "__main__":
    # D2: the glossary's tau-hat and arrow reach the verdict and pattern lines this
    # stage prints; a redirected Windows console (cp1252) cannot encode them.
    parser = argparse.ArgumentParser(description="SQ2/H3 FIAR threshold analysis (CER/CDI/DII own "
                                                 "thresholds).")
    parser.add_argument("--mode", choices=["smoke", "final"], default="final",
                        help="smoke = fast/invalid-for-inference (data/processed/smoke); final = "
                             "thesis outputs.")
    parser.add_argument("--n-boot", type=int, default=None,
                        help="override bootstrap draws (default: 100 smoke / 2000 final).")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="run even though the git working tree is dirty. Outputs from "
                             "such a run correspond to no commit and must not be cited as "
                             "reproducible from one.")
    parser.add_argument("--force", action="store_true",
                        help="run even though a declared input is older than something it "
                             "was derived from. The manifest records which.")
    args = parser.parse_args()

    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(mode=args.mode, n_boot=args.n_boot,
             allow_dirty=args.allow_dirty, force=args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
