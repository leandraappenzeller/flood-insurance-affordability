"""Estimate the H3 burden threshold in FIAR for CER, CDI and DII.

H3 asks whether the relationship between FIAR and coverage erosion gets
steeper above some level of insurance burden; this stage is the whole
primary analysis. The observation is one merged tract unit from 07b
(unit_id), which joins every 2010 tract code with policies to its 2020
successors so that FEMA's re-geocoding does not read as exit and gain;
every unit has equal weight. The outcomes CER, CDI and DII are estimated
independently, each with its own threshold and concluded on its own raw
p-value at H3_ALPHA without multiplicity correction (docs/decisions_sq2.md,
D-A).

Notes
-----
Run::

    python src/10_SQ2_threshold.py --mode {smoke,final} [--n-boot N]
        [--allow-dirty] [--force]

Run after 07b, 09 and sq2_hls (Part B); the stage also runs under a pass
(FIA_PAIR). It refuses a dirty working tree unless --allow-dirty and a
stale input unless --force. Twelve cells (threshold variable FIAR or
poverty_rate, three outcomes, bivariate or censoring controls) each run
five stages: (1) existence, a heteroskedasticity-robust sup-LM test with a
wild bootstrap on the full admissible grid; (2a) location, tau_hat =
argmin SSE(gamma); (2b) uncertainty, the HLS (2019) grid-bootstrap set
(docs/sq2_hls_grid_bootstrap_algorithm.md, the algorithm document), kept
as a set, with Hansen's heteroskedastic LR set (nonpar=1) in the tau_ci_*
columns for comparison; (3) fully switching OLS regimes with HC0
covariance, treating units as independent; (4A) an intersection-union
test of beta_above > 0 and delta_beta > 0 and (4B) a descriptive level
shift; (5) a verdict in five exclusive categories. The estimator follows
Hansen's R code under hansen/, and sq2_validate_hansen.py replicates his
Section 5. Siblings and tests load
this file by path (core_io.load_sibling) and patch module globals, so all
functions share one namespace.

Inputs:

data/processed/acs_analysis_<year>.parquet
    From 06.
data/processed/fiar_tract_B19013_<year>.parquet
    From 09.
data/processed/nfip_sfh_analysis.parquet
    From 03.
data/processed/tract_units_<year>_<year>.parquet
    From 07b.
data/processed/unit_panel_<year>_<year>.parquet
    From 07b.
data/raw/acs22_cousub22_tract22_st09.txt
    Raw download.
data/raw/tab20_tract20_tract10_natl.txt
    Raw download.
output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points.csv
    From sq2_hls.

The mandatory points are optional, since only --mode final reads them.
The manifest hashes every declared input.

Outputs:

data/processed/threshold_h3_lr_profile_CDI_FIAR_bivariate.parquet
    Read by 10e, sq2_segmented.
data/processed/threshold_h3_lr_profile_CDI_FIAR_censoring_controls.parquet
    Read by 10e, 13.
data/processed/threshold_h3_lr_profile_CDI_poverty_bivariate.parquet
    Read by 10e.
data/processed/threshold_h3_lr_profile_CDI_poverty_censoring_controls.parquet
    Read by 10e.
data/processed/threshold_h3_lr_profile_CER_FIAR_bivariate.parquet
    Read by 10e, sq2_segmented, 13.
data/processed/threshold_h3_lr_profile_CER_FIAR_censoring_controls.parquet
    Read by 10e.
data/processed/threshold_h3_lr_profile_CER_poverty_bivariate.parquet
    Read by 10e.
data/processed/threshold_h3_lr_profile_CER_poverty_censoring_controls.parquet
    Read by 10e.
data/processed/threshold_h3_lr_profile_DII_FIAR_bivariate.parquet
    Read by 10e, sq2_segmented.
data/processed/threshold_h3_lr_profile_DII_FIAR_censoring_controls.parquet
    Read by 10e, 13.
data/processed/threshold_h3_lr_profile_DII_poverty_bivariate.parquet
    Read by 10e.
data/processed/threshold_h3_lr_profile_DII_poverty_censoring_controls.parquet
    Read by 10e.
data/processed/threshold_h3_panel_CDI_FIAR_bivariate.parquet
    Read by 10e, sq2_segmented, 13.
data/processed/threshold_h3_panel_CDI_FIAR_censoring_controls.parquet
    Read by 10e, 13.
data/processed/threshold_h3_panel_CDI_poverty_bivariate.parquet
    Read by 10e, 13.
data/processed/threshold_h3_panel_CDI_poverty_censoring_controls.parquet
    Read by 10e.
data/processed/threshold_h3_panel_CER_FIAR_bivariate.parquet
    Read by 10e, sq2_segmented, 13, sq2_h2a_breadth.
data/processed/threshold_h3_panel_CER_FIAR_censoring_controls.parquet
    Read by 10e.
data/processed/threshold_h3_panel_CER_poverty_bivariate.parquet
    Read by 10e, 13.
data/processed/threshold_h3_panel_CER_poverty_censoring_controls.parquet
    Read by 10e.
data/processed/threshold_h3_panel_DII_FIAR_bivariate.parquet
    Read by 10e, sq2_segmented, 13.
data/processed/threshold_h3_panel_DII_FIAR_censoring_controls.parquet
    Read by 10e, 13.
data/processed/threshold_h3_panel_DII_poverty_bivariate.parquet
    Read by 10e, 13.
data/processed/threshold_h3_panel_DII_poverty_censoring_controls.parquet
    Read by 10e.
data/processed/threshold_h3_regime_vif_CDI_FIAR_bivariate.csv
    Read by no stage (inspection file).
data/processed/threshold_h3_regime_vif_CDI_FIAR_censoring_controls.csv
    Read by no stage (inspection file).
data/processed/threshold_h3_regime_vif_CDI_poverty_bivariate.csv
    Read by no stage (inspection file).
data/processed/threshold_h3_regime_vif_CDI_poverty_censoring_controls.csv
    Read by no stage (inspection file).
data/processed/threshold_h3_regime_vif_CER_FIAR_bivariate.csv
    Read by no stage (inspection file).
data/processed/threshold_h3_regime_vif_CER_FIAR_censoring_controls.csv
    Read by no stage (inspection file).
data/processed/threshold_h3_regime_vif_CER_poverty_bivariate.csv
    Read by no stage (inspection file).
data/processed/threshold_h3_regime_vif_CER_poverty_censoring_controls.csv
    Read by no stage (inspection file).
data/processed/threshold_h3_regime_vif_DII_FIAR_bivariate.csv
    Read by no stage (inspection file).
data/processed/threshold_h3_regime_vif_DII_FIAR_censoring_controls.csv
    Read by no stage (inspection file).
data/processed/threshold_h3_regime_vif_DII_poverty_bivariate.csv
    Read by no stage (inspection file).
data/processed/threshold_h3_regime_vif_DII_poverty_censoring_controls.csv
    Read by no stage (inspection file).
data/processed/threshold_h3_residual_diagnostics_CDI_FIAR_bivariate.parquet
    Read by no stage (inspection file).
data/processed/threshold_h3_residual_diagnostics_CDI_FIAR_censoring_controls.parquet
    Read by no stage (inspection file).
data/processed/threshold_h3_residual_diagnostics_CDI_poverty_bivariate.parquet
    Read by no stage (inspection file).
data/processed/threshold_h3_residual_diagnostics_CDI_poverty_censoring_controls.parquet
    Read by no stage (inspection file).
data/processed/threshold_h3_residual_diagnostics_CER_FIAR_bivariate.parquet
    Read by no stage (inspection file).
data/processed/threshold_h3_residual_diagnostics_CER_FIAR_censoring_controls.parquet
    Read by no stage (inspection file).
data/processed/threshold_h3_residual_diagnostics_CER_poverty_bivariate.parquet
    Read by no stage (inspection file).
data/processed/threshold_h3_residual_diagnostics_CER_poverty_censoring_controls.parquet
    Read by no stage (inspection file).
data/processed/threshold_h3_residual_diagnostics_DII_FIAR_bivariate.parquet
    Read by no stage (inspection file).
data/processed/threshold_h3_residual_diagnostics_DII_FIAR_censoring_controls.parquet
    Read by no stage (inspection file).
data/processed/threshold_h3_residual_diagnostics_DII_poverty_bivariate.parquet
    Read by no stage (inspection file).
data/processed/threshold_h3_residual_diagnostics_DII_poverty_censoring_controls.parquet
    Read by no stage (inspection file).
output/tables/sq2/primary/threshold_h3_hls_grid.csv
    Read by 10e, 13.
output/tables/sq2/primary/threshold_h3_hls_set.csv
    Read by 10e, 13.
output/tables/sq2/primary/threshold_h3_manifest.json
output/tables/sq2/primary/threshold_h3_summary.csv
    Read by 10d, 10e, sq2_segmented, 13.

Per-cell intermediates carry the stem
{outcome}_{threshold_variable}_{specification}; a consumer picks its cell
by name. Log output/logs/sq2_threshold.log.
"""


# #####################################################################
# 1  IMPORTS AND CONFIGURATION
# #####################################################################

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

# Data and output root. It equals the repository root unless FIA_PAIR is
# set; then data/processed, output/tables and output/logs move under the
# pass tree (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
import core_geo
import core_stats
import labels as GL  # noqa: E402
import nfip_universes
from sq2_core import aggregate_outcome_year_ct_harmonised

# 07b's unit panel is this stage's analysis universe. 07b reads this
# module's censoring constants only inside its own main(), so the two loads
# do not cycle.
_UNITS = core_io.load_sibling("07b_tract_units.py", "_tract_units_for_threshold")
# The HLS grid-bootstrap set, its generator and its bandwidth live in
# sq2_hls, so this stage and the Monte Carlo validation cannot drift apart.
import sq2_hls

ANALYSIS_NAME: str = ("SQ2 primary H3 — Hansen threshold in the FIAR burden "
                      "distribution, own thresholds for CER / CDI / DII")

LOG_PATH: str = os.path.join("output", "logs", "sq2_threshold.log")

ANALYSIS_STATES: str | list[str] = "ALL"   # "ALL", or a list of 2-letter state codes
# The change window comes from the run context: (2023, 2024) on the primary
# pass and (2024, 2025) on the replication pass, so H2 and H3 run the same
# test on each interval.
_CTX_YEARS: tuple[int, ...] = tuple(core_io.run_context().years)
BASELINE_YEAR: int = min(_CTX_YEARS)
OUTCOME_YEARS: tuple[int, int] = (min(_CTX_YEARS), max(_CTX_YEARS))  # (earlier, later)
# Admissibility is a regime-size floor and nothing else; there is no
# quantile trim (docs/decisions_sq2.md, D-B). Every candidate split must
# leave at least this share of tracts in each regime. At 0.05 the smaller
# regime still carries about 1,170 tracts on the CDI/DII samples and 1,275
# on CER's, while the floor rejects CER's 329-tract (1.29%) growth tail,
# where the global SSE minimum sits.
MIN_REGIME_FRAC: float = 0.05

# Written into every manifest, so the artefact states the rule.
ADMISSIBILITY_RULE: str = (
    "regime-size floor only: every candidate leaves >= MIN_REGIME_FRAC of the "
    "tracts on each side; NO quantile trim (D-B, 2026-08-20)")
# The point estimator searches every admissible observed value, as Hansen's
# `qs <- unique(q)` does; None means no cap. A 300-point cap moved tau_hat
# for all three outcomes to a strictly worse SSE, and the full search costs
# about 0.2 s per outcome.
GRID_MAX_POINTS: int | None = None

# The existence test's grid; not a runtime knob. The statistic is a
# supremum over the candidate set, so a reduced grid changes the test
# itself, in both the observed sup-LM and every bootstrap draw, and the
# direction of the effect on the p-value cannot be signed in advance. The
# confirmatory tests therefore run on the full admissible grid (None).
EXISTENCE_GRID_MAX_POINTS: int | None = None
# --- H3 unit of analysis and inference assumptions ---
# Written into every artefact. REGRESSION_WEIGHTING states that n_policies
# has no role in the objective; it still builds the indicators and enforces
# the sample floors. The last two state the assumptions of the primary
# inference.
ANALYSIS_UNIT: str = "census tract"
REGRESSION_WEIGHTING: str = "equal; one tract = one observation"
DEPENDENCE_ASSUMPTION: str = "independent tracts for primary inference"
HETEROSKEDASTICITY: str = "allowed"
WEIGHTING: str = REGRESSION_WEIGHTING         # older column name, same value
RANDOM_SEED: int = 42                         # the pipeline-wide seed
# Use the national income terciles shared with the other stages.
INCOME_TERCILES_NATIONAL: bool = True
# Hansen's specification, the only one implemented; recorded in every output.
MODEL_SPECIFICATION: str = "fully_switching"
LR_CONF_LEVEL: float = 0.95                   # Hansen (2000) confidence level for the LR region
# At conf=0.95 this is 7.3522767, i.e. his Table I value 7.35.
LR_CRITICAL_VALUE: float = -2.0 * math.log(1.0 - math.sqrt(LR_CONF_LEVEL))
# --- Stage 2b nuisance-scale method (Hansen thr_est.R `nonpar`) ---
# The project uses both options of Hansen's thr_est.R: 1, his quadratic
# regression, is primary; 2, his Epanechnikov kernel with the plug-in
# bandwidth and the default of his distributed file (`nonpar <- 2`, L67),
# is a diagnostic. In the bivariate model the regression of the squared
# residual on q is an exact quadratic in q, so the nonparametric residual
# is zero up to floating point and the plug-in bandwidth collapses (about
# 1e-37), leaving one observation with positive kernel weight. The kernel
# rule is kept literal rather than repaired, and nothing falls back between
# the two options. With controls in the design the kernel variance term is
# positive, so this is not a claim that nonpar=2 is invalid in general.
ETA_NONPAR_QUADRATIC: int = 1
ETA_NONPAR_KERNEL: int = 2
ETA_NONPAR_PRIMARY: int = ETA_NONPAR_QUADRATIC
ETA_NONPAR_DIAGNOSTIC: int = ETA_NONPAR_KERNEL
# ETA_NONPAR_KERNEL is in use: estimate_eta_hat_sq computes it beside the
# primary on every run, sq2_validate_hansen.py reproduces Hansen's
# Section-5 LR interval [594, 1794] with it, and tests/test_sq2_nonpar2.py
# pins its R correspondence.
# Below this many observations inside the plug-in bandwidth, g2/g1 is not a
# local average; 2 is forced, because one point cannot be averaged.
ETA_KERNEL_MIN_IN_BANDWIDTH: int = 2

ETA_METHOD_LABEL: dict[int, str] = {
    ETA_NONPAR_QUADRATIC: ("Hansen nonpar=1 quadratic-regression nuisance scale "
                           "(PRIMARY; thr_est.R's other published option)"),
    ETA_NONPAR_KERNEL: ("Hansen nonpar=2 Epanechnikov kernel with plug-in bandwidth "
                        "(DIAGNOSTIC/REPRODUCTION ONLY - degenerate on this data)"),
}

REGEOCODE_CER_THRESHOLD: float = 0.80         # |CER| at/above this is "near 1" (S3.5 safeguard)
# County net change below this fraction of the tract's own swing is flagged.
REGEOCODE_OFFSET_RATIO: float = 0.50

# CDI/DII intensive-margin floor: the in-force policies a tract must carry in
# both years to enter the CDI/DII sample. It is config.MIN_POLICIES_PER_TRACT,
# the floor 10_SQ2_indicators.py applies to its own CDI/DII panel; CER is
# exempt (docs/preregistration_sq2.md §2; applied in
# apply_outcome_base_filters).
MIN_POLICIES_BOTH_YEARS: int = MIN_POLICIES_PER_TRACT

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

# --- Connecticut identifier harmonisation (raw data) ---
# Raw NFIP carries Connecticut's legacy county-based GEOIDs, while the FIAR
# panel carries the 2022 planning-region GEOIDs. core_geo owns the mapping
# between them and needs both files to build it.
CROSSWALK_FILENAME = core_io.CROSSWALK_FILENAME
CT_RELATIONSHIP_FILENAME = core_geo.CT_RELATIONSHIP_FILENAME

AttritionLog = core_io.AttritionLog

# #####################################################################
# 2  SAMPLES, PANELS AND OUTCOMES
# #####################################################################


# --- HELPERS ---

#: Filter helper from core_io, shared with 03, 06 and 07.
apply_filter = core_io.apply_filter


# --- ANALYSIS-UNIVERSE PANEL ---

def build_base_panel(proc_dir: str) -> tuple[pd.DataFrame, AttritionLog]:
    """Build the analysis universe of the threshold regression.

    The universe is 07b's unit panel restricted to in_fiar_panel and then
    to ANALYSIS_STATES. It supplies q = FIAR_median, the baseline
    n_policies, the pooled outcome inputs of both snapshots, the baseline
    censoring shares, the B19001 brackets and the ACS counts behind the
    controls.

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.

    Returns
    -------
    df : pandas.DataFrame
        One row per unit, keyed unit_id. Baseline columns lose their _y0
        suffix (the censoring shares take the baseline year instead); the
        later snapshot keeps _y1.
    attrition_log : core_io.AttritionLog
        Every filter applied here.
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

    # county5 is the county of the unit's 2020 member with the most baseline
    # policies. It is a descriptive key, not an inference unit: the
    # re-geocoding safeguard, the per-regime county counts and 10b's
    # geography variants read it.
    df["county5"] = df["county5"].astype(str)
    return df.reset_index(drop=True), attrition_log


# Baseline columns of 07b's unit panel that drop their _y0 suffix, and the
# censoring shares that take the baseline year as their suffix.
_UNIT_Y0_COLUMNS: tuple[str, ...] = (
    "n_policies", "mean_premium", "median_premium", "mean_coverage",
    "mean_coverage_building", "mean_coverage_ratio", "mean_deductible_building",
    "mean_deductible_combined", "share_contents", "sfha_share", "prefirm_share")
_UNIT_CENSORING_COLUMNS: tuple[str, ...] = (
    "share_at_building_cap", "share_at_min_deductible", "share_at_max_deductible",
    "share_below_mode")


# --- OUTCOMES (CER, CDI, DII) from nfip_sfh_analysis.parquet ---


def flag_regeocoding_risk(
    df: pd.DataFrame, cer_threshold: float = REGEOCODE_CER_THRESHOLD,
    offset_ratio: float = REGEOCODE_OFFSET_RATIO,
) -> "pd.Series[bool]":
    """Flag tracts whose CER swing is plausibly a re-geocoding artefact.

    A tract is flagged when |CER| is near 1 and its county's net
    policy-count change is small relative to the tract's own swing, so the
    county absorbed the swing internally (policies moved between tracts,
    not out of the book). This is the Section 3.5 safeguard against the
    2010-vs-2020 tract re-geocoding (07_acs_nfip_match.py Step D).

    Parameters
    ----------
    df : pandas.DataFrame
        Must contain "CER", "n_policies", "n_policies_y1" and "county5".
    cer_threshold : float, default REGEOCODE_CER_THRESHOLD
        |CER| at or above this value counts as near 1.
    offset_ratio : float, default REGEOCODE_OFFSET_RATIO
        County net change below this fraction of the tract's absolute
        change counts as small.

    Returns
    -------
    pandas.Series of bool
        True where the tract is flagged.
    """
    # Signed change (later - base): the county sum relies on offsetting
    # tract swings cancelling.
    net_change = df["n_policies_y1"] - df["n_policies"]
    county_net = net_change.groupby(df["county5"]).transform("sum")
    near_one = df["CER"].abs() >= cer_threshold
    offset = (county_net.abs() < offset_ratio * net_change.abs()) & (net_change.abs() > 0)
    return (near_one & offset).fillna(False)


# Tolerance of the CER-denominator cross-check below; zero, deliberately.
# Both sides are integer counts of the same parquet rows under the same
# in-force predicate (07_acs_nfip_match.in_force_predicate, reached by
# aggregate_outcome_year through sq2_core), summed per unit through the same
# tract_units map. No legitimate difference of any size exists, so any
# difference means the two sides count different things.
CER_DENOMINATOR_TOLERANCE: int = 0


def _assert_cer_denominator_agrees(df: pd.DataFrame, year: int, predicate: str = "",
                                   column: str = "n_policies") -> None:
    """Check that the unit panel and the fresh aggregate give equal counts.

    Parameters
    ----------
    df : pandas.DataFrame
        Unit panel with `column` and n_policies_basecheck, this stage's
        per-code aggregate of the raw NFIP records summed per unit.
    year : int
        Snapshot year the counts belong to; used in the message.
    predicate : str, default ""
        In-force predicate the fresh aggregate was built under; used in
        the message.
    column : str, default "n_policies"
        Count column from 07b's unit panel.

    Raises
    ------
    RuntimeError
        If any unit differs by more than CER_DENOMINATOR_TOLERANCE or has
        no fresh sum.

    Notes
    -----
    The message names the count, one example unit with both numbers and
    07's counting unit, so the cause is visible without a second run.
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
        # *predicate* comes back on the aggregate's attrs. Fetching it from 07
        # again would bypass the wrapper's config check, which
        # tests/test_in_force_single_definition.py forbids.
        f"    07's counting unit for this run: config.IN_FORCE_MODE = {IN_FORCE_MODE!r}, "
        f"predicate = {predicate or 'not recorded'!r}\n"
        f"    Re-run 07b if unit_panel predates the current NFIP extract or in-force "
        f"definition.")


def _unit_basecheck(df: pd.DataFrame, agg: pd.DataFrame, tu: pd.DataFrame) -> pd.Series:
    """Sum this stage's per-code policy counts per unit.

    Parameters
    ----------
    df : pandas.DataFrame
        Unit panel with unit_id.
    agg : pandas.DataFrame
        Per-code aggregate with fips11 and n_policies.
    tu : pandas.DataFrame
        07b's tract_units map with code and unit_id.

    Returns
    -------
    pandas.Series
        Count per row of `df`, aligned to its unit_id; codes in no unit
        are left out.
    """
    code_unit = tu.drop_duplicates("code").set_index("code")["unit_id"]
    u = agg["fips11"].astype(str).map(code_unit)
    per_unit = agg.loc[u.notna(), "n_policies"].groupby(u[u.notna()]).sum()
    return df["unit_id"].map(per_unit)


def _geo_paths(crosswalk_path: str | None,
               ct_relationship_path: str | None) -> tuple[str, str]:
    """Resolve the two Census geography files, defaulting to data/raw/.

    The defaults let every caller of assemble_outcomes (here, 10b, 10d,
    10e and sq2_hls) use the Connecticut mapping without passing paths;
    unit tests pass a synthetic pair.

    Parameters
    ----------
    crosswalk_path : str or None
        Tract crosswalk file; CROSSWALK_FILENAME in data/raw when None.
    ct_relationship_path : str or None
        Connecticut relationship file; CT_RELATIONSHIP_FILENAME in data/raw
        when None.

    Returns
    -------
    tuple of str
        The crosswalk path and the Connecticut relationship path.
    """
    raw = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       RAW_DATA_DIR)
    return (crosswalk_path or os.path.join(raw, CROSSWALK_FILENAME),
            ct_relationship_path or os.path.join(raw, CT_RELATIONSHIP_FILENAME))


# --- CENSORING-CONTROL SHARES ---
# The statutory caps and the deductible scale are bounded, and a tract whose
# policies sit on a bound can only move one way. Conditioning on the
# baseline share at each bound stops the threshold picking up the
# composition of the book rather than a response to burden. 07b builds the
# shares per unit from these constants, under the in-force predicate of the
# outcome aggregates:
#
#   share_at_building_cap_2023      exact equality at $250,000 (caps are
#                                   component-wise per 42 U.S.C. 4013, never
#                                   evaluated on the $350,000 sum)
#   share_at_min_deductible_2023    building deductible == $1,250
#   share_at_max_deductible_2023    building deductible == $10,000
#
# The deductible floor is the EMPIRICAL MODE, NOT a statutory minimum: the
# NFIP Flood Insurance Manual is not in the repository, so the statutory
# minimum is not reconstructed. $1,250 is the modal building deductible in
# the 2023 in-force sample; about 2.0% of policies have $1,000, so
# share_below_mode_2023 is carried beside it. $10,000 is the highest
# deductible on an in-force single-family policy; nfip_universes defines
# $15k-$50k, but none occurs.
CENSORING_BUILDING_CAP_USD: int = nfip_universes.NFIP_MAX_BUILDING_COVERAGE_USD
CENSORING_DED_FLOOR_USD: float = 1_250.0      # empirical mode, NOT a statutory minimum
CENSORING_DED_CEILING_USD: float = 10_000.0   # highest observed, not a statutory maximum


def assign_deductible_outcomes(df: pd.DataFrame) -> None:
    """Add the two deductible outcomes to a frame in place.

    DII is the relative change of the building deductible (10_SQ2_indicators'
    DII_building), the outcome H2 and H3 conclude on. DII_combined is the
    building plus contents change (10_SQ2_indicators' Dk), the robustness
    outcome of 10b's combined_deductible variant. Positive means the
    deductible rose.

    Parameters
    ----------
    df : pandas.DataFrame
        Frame with mean_deductible_{building,combined} and their _y1
        columns; DII and DII_combined are added to it.
    """
    df["DII"] = (df["mean_deductible_building_y1"]
                 - df["mean_deductible_building"]) / df["mean_deductible_building"]
    df["DII_combined"] = (df["mean_deductible_combined_y1"]
                          - df["mean_deductible_combined"]) / df["mean_deductible_combined"]


def assemble_outcomes(
    df_base: pd.DataFrame, con: duckdb.DuckDBPyConnection, nfip_path: str,
    crosswalk_path: str | None = None, ct_relationship_path: str | None = None,
) -> tuple[pd.DataFrame, AttritionLog]:
    """Add the outcomes CER, CDI, DII and their variants to the unit panel.

    CER is the extensive margin and keeps full-exit units (CER = 1). CDI is
    the total building plus contents coverage decline, as in
    10_SQ2_indicators (COVERAGE_SCOPE="total"), with the variants
    CDI_building and CDI_ratio. DII, DII_combined, CDI and CTU are
    intensive-margin outcomes, defined only for units with policies in
    both years.

    Parameters
    ----------
    df_base : pandas.DataFrame
        Unit panel from `build_base_panel`.
    con : duckdb.DuckDBPyConnection
        Connection for the per-code NFIP aggregates.
    nfip_path : str
        Path of nfip_sfh_analysis.parquet; its directory also holds 07b's
        unit files.
    crosswalk_path : str or None, optional
        Passed to `_geo_paths`.
    ct_relationship_path : str or None, optional
        Passed to `_geo_paths`.

    Returns
    -------
    df : pandas.DataFrame
        `df_base` with the outcome columns, the boolean
        intensive_margin_sample and the boolean regeocode_flag.
    attrition_log : core_io.AttritionLog
        Records the intensive-margin selection.

    Raises
    ------
    ValueError
        If OUTCOME_YEARS[0] differs from BASELINE_YEAR.

    Notes
    -----
    The unit panel's own counts give the CER denominator and numerator.
    This stage's per-code aggregates, summed per unit, must reproduce them
    at both snapshots (`_assert_cer_denominator_agrees`); they add no
    column.
    """
    y0, y1 = OUTCOME_YEARS
    if y0 != BASELINE_YEAR:
        raise ValueError("OUTCOME_YEARS[0] must equal BASELINE_YEAR for this script's CER "
                         "construction")

    # The outcome inputs are already on the unit panel; the per-code
    # aggregates serve only the cross-check.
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

    # For all three CDI variants, positive means coverage fell.
    df["CDI"] = (df["mean_coverage"] - df["mean_coverage_y1"]) / df["mean_coverage"]
    df["CDI_building"] = (df["mean_coverage_building"]
                          - df["mean_coverage_building_y1"]) / df["mean_coverage_building"]
    df["CDI_ratio"] = (df["mean_coverage_ratio"]
                       - df["mean_coverage_ratio_y1"]) / df["mean_coverage_ratio"]
    assign_deductible_outcomes(df)
    # CTU: positive means contents take-up fell. share_contents_y1 is
    # undefined for full-exit tracts, so CTU is NaN there.
    df["CTU"] = df["share_contents"] - df["share_contents_y1"]
    df["intensive_margin_sample"] = df["n_policies_y1"] > 0
    df.loc[~df["intensive_margin_sample"],
           ["CDI", "CDI_building", "CDI_ratio", "DII", "DII_combined", "CTU"]] = np.nan

    # Censoring shares come with the unit panel, from the baseline year only:
    # a control measured in the outcome year would be measured after the
    # change it conditions on.
    _missing = int(df[f"share_at_building_cap_{y0}"].isna().sum())
    print(f"\n  Censoring shares ({y0}): merged for {len(df) - _missing:,} of "
          f"{len(df):,} panel tracts ({_missing} missing). Floor "
          f"${CENSORING_DED_FLOOR_USD:,.0f} is the EMPIRICAL MODE, not a "
          f"statutory minimum; ceiling ${CENSORING_DED_CEILING_USD:,.0f} is the "
          f"highest observed.")

    # Logging-only call; the filtered return value is discarded on purpose.
    # CER needs the full frame, and callers filter CDI/DII later through
    # intensive_margin_sample.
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

    # Reporting only: regeocode_flag filters nothing, and the CER sample keeps
    # every flagged tract.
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
    """Add the homeownership rate and the poverty rate to the frame.

    The rates come from the B25003 and B17001 counts that
    `build_base_panel` put on the panel; sfha_share and prefirm_share are
    already on it.

    Parameters
    ----------
    df : pandas.DataFrame
        Output of `assemble_outcomes`; changed in place.
    proc_dir : str
        The run's data/processed directory; not read by the function.

    Returns
    -------
    pandas.DataFrame
        `df` with homeownership_rate and poverty_rate.
    """
    # The ACS counts are the unit's sums over its 2020 members, so the rates
    # are computed from the sums, never averaged.
    df["homeownership_rate"] = df["owner_occupied"] / df["tenure_total"]
    df["poverty_rate"] = df["below_poverty"] / df["poverty_total"]

    _report_control_exclusions(df)
    return df


# ACS count columns behind the controls. A tract that never matched the ACS
# extract has all of them NaN (a join miss); a suppressed tract has a NaN
# value in a matched row.
_ACS_RAW_COLS: list[str] = ["tenure_total", "owner_occupied", "poverty_total", "below_poverty"]


def _report_control_exclusions(df: pd.DataFrame) -> dict[str, Any]:
    """Count and print the tracts that lack a control, by variable and cause.

    Parameters
    ----------
    df : pandas.DataFrame
        Frame with CONTROL_COLS and _ACS_RAW_COLS.

    Returns
    -------
    dict
        Counts n_tracts, n_missing_any_control, per_variable_missing,
        acs_control_missing, acs_join_miss and acs_present_but_missing.

    Notes
    -----
    The function filters nothing; the per-outcome `drop_incomplete`
    excludes the tracts later. It separates ACS join misses (no member
    tract in the baseline ACS extract) from suppressed or zero-denominator
    values.
    """
    n = len(df)
    finite = np.isfinite(df[CONTROL_COLS].to_numpy(dtype=float))
    missing_any = ~finite.all(axis=1)
    per_var = {c: int((~np.isfinite(df[c].to_numpy(dtype=float))).sum()) for c in CONTROL_COLS}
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
    """Drop rows with a missing or non-finite value in any given column.

    Parameters
    ----------
    df : pandas.DataFrame
        Frame to filter.
    cols : list of str
        Columns that must be finite.
    label : str
        Filter id in the attrition log.
    attrition_log : core_io.AttritionLog
        Log extended in place.

    Returns
    -------
    pandas.DataFrame
        The kept rows.
    """
    mask = df[cols].notna().all(axis=1) & np.isfinite(df[cols].to_numpy(dtype=float)).all(axis=1)
    return apply_filter(df, mask, label, f"missing/non-finite value in {cols}", attrition_log)


def write_pair_eligibility_delta(proc_dir: str, results_dir: str,
                                 primary_panel: "str | None" = None) -> str | None:
    """Write how this pass's eligible unit set differs from the primary's.

    Eligibility is pass-specific: a unit enters a pair's panel when it
    holds at least MIN_POLICIES_PER_TRACT policies in either year of that
    pair and has a finite unit FIAR (07b's in_fiar_panel). The table counts
    units in the primary panel, the pass panel, both and one only, compared
    on unit_id, nationally and per state. Policy columns count the year the
    two pairs share.

    Parameters
    ----------
    proc_dir : str
        The pass's data/processed directory, which holds its unit panel.
    results_dir : str
        Directory the table is written to.
    primary_panel : str or None, optional
        Path of the primary unit panel; the primary tree's file when None.

    Returns
    -------
    str or None
        Path written; None on the primary run, which has nothing to
        compare.

    Notes
    -----
    A missing panel file gives a NOT COMPARABLE row, never an absent
    table.
    """
    ctx = core_io.run_context()
    if ctx.is_primary:
        return None

    import pandas as pd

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
    """Apply the outcome-sample rule that precedes the control filter.

    CER, the extensive margin, keeps every row, including full-exit tracts
    with CER = 1. Every other outcome is an intensive-margin ratio of
    per-policy means and needs a later-year policy (S1), at least
    MIN_POLICIES_BOTH_YEARS of them (S2) and as many in the baseline year
    (S3, docs/preregistration_sq2.md §2), so neither mean rests on a thin
    sample.

    Parameters
    ----------
    df : pandas.DataFrame
        Analysis frame.
    outcome : str
        Outcome column; any name other than "CER" is treated as
        intensive-margin, which covers the variants 10b passes.
    attrition_log : core_io.AttritionLog
        Log extended in place, one entry per leg.

    Returns
    -------
    pandas.DataFrame
        Every row for CER; otherwise the rows passing S1 to S3.

    Notes
    -----
    This is the only place the floor is applied: prepare_outcome_sample and
    10b's _variant_sample both call it, so the primary and the robustness
    battery describe the same samples.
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
    """Print the baseline policies removed by each leg of the CDI/DII floor.

    The floor removes thin tracts, so a leg that is large in rows can be
    small in policies; this line reports the policy count (n_policies)
    beside apply_filter's tract counts.

    Parameters
    ----------
    outcome : str
        Outcome name, used in the leg labels.
    before : pandas.DataFrame
        Sample after S1.
    after_later : pandas.DataFrame
        Sample after S2.
    after_both : pandas.DataFrame
        Sample after S3.
    """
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
    """Build the outcome-specific sample of the bivariate model (Section 5).

    The function applies `apply_outcome_base_filters` and then drops rows
    with a missing outcome or threshold variable, and nothing else: a
    control filter belongs to the cells that use controls
    (`prepare_cell_sample`).

    Parameters
    ----------
    df : pandas.DataFrame
        Analysis frame.
    outcome : str
        Outcome column.
    q_col : str
        Threshold variable column.

    Returns
    -------
    sub : pandas.DataFrame
        The estimation sample.
    meta : dict of {str : int}
        Counts n_before_completeness_filter, the rows entering the
        completeness filter, and n_full_exit_retained, the full-exit rows
        in `sub` (0 for CDI and DII by construction).
    """
    log: AttritionLog = []
    base = apply_outcome_base_filters(df, outcome, log).copy()
    n_before = len(base)
    sub = drop_incomplete(base, [outcome, q_col], f"H3-{outcome}", log)
    n_full_exit_retained = int((~sub["intensive_margin_sample"].to_numpy(dtype=bool)).sum())
    meta = {"n_before_completeness_filter": int(n_before),
            "n_full_exit_retained": n_full_exit_retained}
    return sub, meta


def controls_for(outcome: str, specification: str) -> list[str]:
    """Return the control set of one outcome and specification.

    SPEC_BIVARIATE has no controls, so every outcome shares it as the
    comparison. SPEC_CENSORING takes the outcome's own censoring controls
    (CDI, DII) and otherwise its comparison controls (CER); without that
    fallback CER's two specifications would be the same estimation.

    Parameters
    ----------
    outcome : str
        Outcome name.
    specification : str
        SPEC_BIVARIATE or SPEC_CENSORING.

    Returns
    -------
    list of str
        Control columns; empty for the bivariate specification.

    Raises
    ------
    ValueError
        If `specification` is unknown.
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
    """Build a cell's sample, dropping rows that miss a control it uses.

    A bivariate cell is not thinned by a control it does not contain, and a
    controlled cell is estimated on its own tracts.

    Parameters
    ----------
    df : pandas.DataFrame
        Analysis frame.
    outcome : str
        Outcome column.
    q_col : str
        Threshold variable column.
    controls : list of str
        The cell's controls; empty for a bivariate cell.

    Returns
    -------
    sub : pandas.DataFrame
        The cell's estimation sample.
    meta : dict of {str : int}
        The counts from `prepare_outcome_sample`.
    """
    sub, meta = prepare_outcome_sample(df, outcome, q_col)
    if controls:
        log: AttritionLog = []
        sub = drop_incomplete(sub, list(controls), f"H3-{outcome}-CTRL", log)
    return sub, meta


def build_analysis_frame(proc_dir: str, nfip_path: str,
                         announce: bool = True) -> pd.DataFrame:
    """Build the national frame every H3 cell is sampled from.

    main() and 10e_SQ2_slopes.py share this one definition, because 10e
    refits against this stage's committed panels.

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.
    nfip_path : str
        Path of the NFIP analysis file.
    announce : bool, default True
        Print a banner before each of the three steps; 10e passes False.

    Returns
    -------
    pandas.DataFrame
        One row per unit: the base panel, the outcomes, the controls, and
        the columns weight (n_policies) and cluster (county5).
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
# 3  ESTIMATION CORE
# #####################################################################


# =============================================================
# HANSEN CORE: the (2000)/(1996) concentration estimator
# -------------------------------------------------------------
# Stage 1 (existence_test), stage 2a (estimate_threshold), stage 2b
# (estimate_eta_hat_sq, lr_sequence_and_ci) and the stage 3 covariance
# (hc0_vcov). regime_relationship() assembles stages 3, 4A and 4B further
# below. The only resampling in the primary H3 analysis is stage 1's wild
# bootstrap.
# =============================================================

class ThresholdSampleTooThin(ValueError):
    """Signal that a subsample cannot support the model on its grid.

    In practice the admissible grid comes out empty. This is a reportable
    data limitation; the per-scope loops catch only this type (and
    numpy.linalg.LinAlgError for a singular regime OLS), so a coding error
    that raises ValueError still propagates.
    """


def _null_design(q: np.ndarray, X: np.ndarray) -> np.ndarray:
    """Build the design matrix of the no-threshold model.

    The model is y = alpha + beta*q + X'g + e; the threshold variable q is
    itself a regressor, as in Hansen.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    X : numpy.ndarray
        Control block; may have zero columns.

    Returns
    -------
    numpy.ndarray
        Columns [1, q, X], or [1, q] without controls.
    """
    ones = np.ones_like(q)
    return np.column_stack([ones, q, X]) if X.size else np.column_stack([ones, q])


def _design_matrix(q: np.ndarray, X: np.ndarray, gamma: float,
                   x_names: list[str] | None = None) -> tuple[np.ndarray, list[str]]:
    """Build the fully switching design matrix at one threshold.

    Every coefficient differs across the regimes, as in Hansen's own
    specification and the only one implemented. The stacked design is
    algebraically his two independent per-regime fits.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable, finite.
    X : numpy.ndarray
        Control block; zero columns in the bivariate specification.
    gamma : float
        Threshold; q <= gamma is the low regime.
    x_names : list of str or None, optional
        Names of the columns of `X`; positional names x0, x1, ... when
        None.

    Returns
    -------
    Zmat : numpy.ndarray
        Columns [d1, d2, d1*q, d2*q, d1*X, d2*X].
    names : list of str
        Coefficient names: alpha1, alpha2, beta1, beta2, then each control
        name with suffix _1 and _2.

    Raises
    ------
    ValueError
        If `x_names` does not match the number of columns of `X`.
    """
    # Hansen thr_est.R L146-157, growth.R L72, generalised to any control
    # block X and unweighted. Both indicators are computed directly; q is
    # finite here, so <= and > partition every row.
    d1 = (q <= gamma).astype(float)
    d2 = (q > gamma).astype(float)
    # Control names are passed in, not guessed from the column count.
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
    """Return the gap between the two regime lines at each observation.

    The gap is x_i'(theta1 - theta2), Hansen's x %*% (beta1-beta2)
    (thr_est.R L185), which `estimate_eta_hat_sq` needs for his
    heteroskedasticity-robust LR scale.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    X : numpy.ndarray
        Control block; may have zero columns.
    coef : numpy.ndarray
        Coefficients of the stacked fully switching design.

    Returns
    -------
    numpy.ndarray
        Low-regime minus high-regime fitted value per observation.

    Notes
    -----
    The same `coef` is evaluated on the design at gamma = +inf (all
    observations low) and gamma = -inf (all high), and the fits are
    differenced; the model is linear, so this equals x'(theta1 - theta2)
    exactly. Going through `_design_matrix` keeps the column order in one
    place, so a wrong contrast cannot silently rescale eta_hat^2.
    """
    Z1, _ = _design_matrix(q, X, float("inf"))
    Z2, _ = _design_matrix(q, X, float("-inf"))
    return Z1 @ coef - Z2 @ coef


def fit_regime_ols(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, gamma: float,
    x_names: list[str] | None = None,
) -> dict[str, Any]:
    """Fit the two-regime model at one threshold by unweighted OLS.

    Regime 1 (q <= gamma) is y = alpha1 + beta1*q + X'g1 + e and regime 2
    (q > gamma) is y = alpha2 + beta2*q + X'g2 + e; the regimes share no
    coefficient. Equal weights are the estimand: each tract enters once,
    and n_policies never reaches the objective. This is Hansen's algebra
    (thr_est.R L146-176).

    Parameters
    ----------
    y : numpy.ndarray
        Outcome.
    q : numpy.ndarray
        Threshold variable.
    X : numpy.ndarray
        Control block; may have zero columns.
    gamma : float
        Threshold.
    x_names : list of str or None, optional
        Names of the columns of `X`, passed to `_design_matrix`.

    Returns
    -------
    dict
        Keys coef, names, Z (the design), fitted, resid, sse (sum of squared
        residuals) and d (low-regime indicator).

    Notes
    -----
    The normal equations are solved in closed form for speed, because the
    grid search and the bootstrap call this many times.
    """
    Z, names = _design_matrix(q, X, gamma, x_names)
    coef = np.linalg.solve(Z.T @ Z, Z.T @ y)
    fitted = Z @ coef
    resid = y - fitted
    sse = float(resid @ resid)
    d = (q <= gamma).astype(float)
    return {"coef": coef, "names": names, "Z": Z, "fitted": fitted,
            "resid": resid, "sse": sse, "d": d}


def fit_null_model(y: np.ndarray, q: np.ndarray, X: np.ndarray) -> dict[str, Any]:
    """Fit the no-threshold model by unweighted OLS.

    The model is y = alpha + beta*q + X'g + e (Hansen thr_est.R L102-106).

    Parameters
    ----------
    y : numpy.ndarray
        Outcome.
    q : numpy.ndarray
        Threshold variable.
    X : numpy.ndarray
        Control block; no columns for a bivariate fit.

    Returns
    -------
    dict
        Keys coef, Z (the null design), fitted, resid and sse.
    """
    Z = _null_design(q, X)
    coef = np.linalg.solve(Z.T @ Z, Z.T @ y)
    fitted = Z @ coef
    resid = y - fitted
    return {"coef": coef, "Z": Z, "fitted": fitted, "resid": resid,
            "sse": float(resid @ resid)}


def low_regime_counts(q: np.ndarray, candidates: np.ndarray) -> np.ndarray:
    """Count the observations with q <= gamma for each candidate.

    This is Hansen's `cqq` (thr_test.R L86-87, thr_het.R L108-109),
    computed by a right-side searchsorted. It uses the estimator's own split
    rule, so the trim, the regime floor and the regime sizes describe the
    same partition.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    candidates : numpy.ndarray
        Candidate thresholds.

    Returns
    -------
    numpy.ndarray
        Low-regime count per candidate.
    """
    return np.searchsorted(np.sort(q), candidates, side="right")


def build_threshold_grid(
    q: np.ndarray,
    max_points: int | None, min_regime_frac: float,
) -> np.ndarray:
    """Return the candidate thresholds of the pipeline rule.

    The candidates are the observed values of q that leave at least
    `min_regime_frac` of the tracts in each regime; there is no quantile
    trim.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    max_points : int or None
        Computational cap; None searches every admissible value.
    min_regime_frac : float
        Minimum share of tracts on each side of a candidate.

    Returns
    -------
    numpy.ndarray
        Sorted candidates, each an observed element of `q`.

    Notes
    -----
    The candidate set follows Hansen's thr_test.R (L83-91) and thr_het.R
    (L105-113): the unique observed values, counted under the split rule
    q <= gamma, so ties cannot be split. SSE(gamma) changes only at
    observed values, so an interpolated candidate would duplicate a split.
    His symmetric quantile trim is replaced by a regime-size floor
    (docs/decisions_sq2.md, D-B): under a 15% trim the global SSE minimum
    lay outside the grid for all three outcomes. The floor still excludes
    CER's 329-tract growth tail. A binding cap keeps an evenly spaced
    subset by rank. Hansen's trim remains in
    `build_threshold_grid_hansen_trim`.
    """
    n = len(q)
    qs = np.unique(q)                       # his `unique(q)`, already sorted
    cqq = low_regime_counts(q, qs)          # his `cqq`

    # At least min_regime_frac * n tracts below and above, in his counts.
    admissible = (cqq >= min_regime_frac * n) & ((n - cqq) >= min_regime_frac * n)
    candidates = qs[admissible]

    return _apply_max_points(candidates, max_points)


def build_threshold_grid_hansen_trim(
    q: np.ndarray,
    trim_fraction: float, max_points: int | None, min_regime_frac: float,
) -> np.ndarray:
    """Return candidate thresholds under Hansen's symmetric quantile trim.

    sq2_validate_hansen.py needs the trim to reproduce Hansen's published
    numbers, and 10b's `trim_0.15_legacy` variant shows what the retired
    rule gives. The pipeline calls `build_threshold_grid`, which takes no
    trim argument, so reaching this rule requires naming this function.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    trim_fraction : float
        Hansen's trim; 0.0 reproduces thr_est.R, which has no trim.
    max_points : int or None
        Computational cap; None for no cap.
    min_regime_frac : float
        Regime-size floor, applied as well.

    Returns
    -------
    numpy.ndarray
        Candidate thresholds, ascending.

    Notes
    -----
    The trim is floor(n * trim_fraction) <= cqq <= floor(n * (1 -
    trim_fraction)), with his flooring and inclusive bounds (thr_test.R
    L83-91, thr_het.R L105-113).
    """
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
    """Cap the candidate set at an evenly spaced subset by rank.

    Both grid rules share this cap, so they cannot diverge.

    Parameters
    ----------
    candidates : numpy.ndarray
        Admissible observed values, sorted.
    max_points : int or None
        Maximum number of candidates; None for no cap.

    Returns
    -------
    numpy.ndarray
        The capped candidates; np.unique guards against two ranks rounding
        to one index.
    """
    if max_points is not None and len(candidates) > max_points:
        idx = np.unique(np.round(np.linspace(0, len(candidates) - 1, max_points)).astype(int))
        candidates = candidates[idx]
    return candidates


def _prepare_incremental_concentration(
    q: np.ndarray, X: np.ndarray, grid: np.ndarray,
) -> dict[str, Any]:
    """Precompute the parts of the SSE sweep that do not depend on y.

    Only y changes across bootstrap replicates, so the sort order, the
    switching regressors, the null-design Gram inverse and the grid cutoffs
    are computed once (Hansen thr_est.R L122-139, thr_test.R L104-118).

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    X : numpy.ndarray
        Control block; may have zero columns.
    grid : numpy.ndarray
        Candidate thresholds.

    Returns
    -------
    dict
        Z_sorted, U_sorted, mi, order and cutoff_idx. Under full switching
        U is the whole null design; it is kept as its own key because the
        sweep's formula is written in U and Z.
    """
    Z_common = _null_design(q, X)
    U = Z_common
    # Stable sort, as in the existence sweep and sq2_hls: q carries ties, and
    # an unstable tie order changes the last bits of SSE(gamma).
    order = np.argsort(q, kind="mergesort")
    Z_sorted, U_sorted = Z_common[order], U[order]
    mi = np.linalg.inv(Z_sorted.T @ Z_sorted)
    return {
        "Z_sorted": Z_sorted, "U_sorted": U_sorted, "mi": mi, "order": order,
        "cutoff_idx": np.searchsorted(q[order], grid, side="right"),
    }


def _incremental_sse_sequence(prep: dict[str, Any], y: np.ndarray) -> tuple[np.ndarray, float]:
    """Compute SSE(gamma) for every grid point by Hansen's concentration.

    Parameters
    ----------
    prep : dict
        Output of `_prepare_incremental_concentration` for this q, X and
        grid.
    y : numpy.ndarray
        Outcome in the original row order; the function sorts it with
        prep["order"].

    Returns
    -------
    sse_seq : numpy.ndarray
        SSE per grid point.
    sse_null : float
        SSE of the no-threshold model for this y.

    Notes
    -----
    With d = 1{q <= gamma} and U the switching subset of Z = [1, q, X]
    (all of it under full switching), Frisch-Waugh-Lovell gives::

        SSE(gamma) = SSE_null - sume_U' mmi^-1 sume_U
        mmi(gamma) = mm_U - mm_ZU' mi mm_ZU

    with mi = (Z'Z)^-1 and sums over the low regime: sume_U = sum U_i e_i,
    mm_U = sum U_i U_i', mm_ZU = sum Z_i U_i' (thr_est.R L122-139,
    thr_test.R L104-118). One sweep through the q-sorted rows costs
    O(n + grid); test_threshold.py checks it against refitting at every
    grid point.
    """
    Z_sorted, U_sorted, mi = prep["Z_sorted"], prep["U_sorted"], prep["mi"]
    cutoff_idx, order = prep["cutoff_idx"], prep["order"]

    y_sorted = y[order]
    null_coef = mi @ (Z_sorted.T @ y_sorted)
    e_sorted = y_sorted - Z_sorted @ null_coef
    sse_null = float(e_sorted @ e_sorted)

    we = e_sorted            # equal weights, so the score is the residual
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
    """Estimate tau_hat as the grid point that minimises SSE(gamma).

    SSE(gamma) = sum_i e_i(gamma)^2 over the tracts (Hansen 2000, Section 2
    -- concentration), computed by `_incremental_sse_sequence`; one final
    `fit_regime_ols` at tau_hat gives the coefficients (thr_est.R
    L141-143). The minimisation is deterministic.

    Parameters
    ----------
    y : numpy.ndarray
        Outcome.
    q : numpy.ndarray
        Threshold variable.
    X : numpy.ndarray
        Control block; may have zero columns.
    grid : numpy.ndarray
        Candidate thresholds.
    x_names : list of str or None, optional
        Names of the columns of `X`.

    Returns
    -------
    tau_hat : float
        Estimated threshold.
    sse_seq : numpy.ndarray
        SSE per grid point.
    fit_at_tau : dict
        Output of `fit_regime_ols` at tau_hat.
    """
    prep = _prepare_incremental_concentration(q, X, grid)
    sse_seq, _ = _incremental_sse_sequence(prep, y)
    i_star = int(np.argmin(sse_seq))
    tau_hat = float(grid[i_star])
    fit_at_tau = fit_regime_ols(y, q, X, tau_hat, x_names)
    return tau_hat, sse_seq, fit_at_tau


# --- STAGE 3: regime estimation, heteroskedasticity-consistent covariance ---
def hc0_vcov(Z: np.ndarray, resid: np.ndarray) -> np.ndarray:
    """Return the White HC0 covariance of an OLS fit.

    V = (Z'Z)^-1 Z' diag(e_i^2) Z (Z'Z)^-1, Hansen's heteroskedastic branch
    of thr_est.R (h==1, L107-110), without small-sample correction.

    Parameters
    ----------
    Z : numpy.ndarray
        Design matrix.
    resid : numpy.ndarray
        OLS residuals.

    Returns
    -------
    numpy.ndarray
        Symmetrised covariance matrix.

    Notes
    -----
    The primary inference treats tracts as independent and allows
    heteroskedasticity. Residual spatial dependence is a diagnostic and
    never switches the estimator. The result is symmetrised so that
    V[i, j] and V[j, i] cannot differ by rounding.
    """
    ZtZ = Z.T @ Z
    Ze = Z * resid[:, None]
    meat = Ze.T @ Ze
    bread_meat = np.linalg.solve(ZtZ, meat)
    V = np.linalg.solve(ZtZ, bread_meat.T).T
    return 0.5 * (V + V.T)


# --- STAGES 3, 4A and 4B: regime lines, slope test, level shift ---
def regime_relationship(fit: dict[str, Any], vcov: np.ndarray, tau_hat: float) -> dict[str, Any]:
    """Report the fitted regime lines, the slope tests and the level shift.

    Stage 3 gives f_below(q) = alpha_below + beta_below * q for q <= tau_hat
    and f_above(q) = alpha_above + beta_above * q above it. Stage 4A is the
    confirmatory H3 test, an intersection-union of two one-sided HC0 tests:
    delta_beta = beta_above - beta_below > 0 and beta_above > 0. Stage 4B
    is the fitted-value discontinuity J(tau_hat) = f_above(tau_hat) -
    f_below(tau_hat), with a one-sided delta-method test that enters no
    verdict.

    Parameters
    ----------
    fit : dict
        Two-regime fit from `fit_regime_ols`.
    vcov : numpy.ndarray
        HC0 covariance of the fit.
    tau_hat : float
        Estimated threshold.

    Returns
    -------
    dict
        The four regime coefficients; delta_beta and beta_above with se,
        z and one-sided p; the fitted values at tau_hat, the estimated
        level discontinuity and its *_jumpspec test.

    Notes
    -----
    Var(delta_beta) = V[b2,b2] + V[b1,b1] - 2 V[b1,b2]. Treating tau_hat as
    known is justified by Hansen's Lemma A.12 (the slopes are
    asymptotically normal "as if gamma were known"); the threshold's own
    uncertainty is reported separately, by the LR confidence set of Stage
    2, rather than folded into this standard error.

    The intercept difference alpha_above - alpha_below is not the
    discontinuity: each intercept is its line's value at q = 0, so the
    difference equals J(tau_hat) only when tau_hat = 0.
    """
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

    # Stage 4A, second component: beta_above > 0. H3 says deterioration
    # strengthens above tau, which needs both a steeper slope and an adverse
    # slope above the threshold. A change from strongly negative to slightly
    # less negative passes the first and fails the second, as CER's fit does.
    se_beta_above = float(np.sqrt(max(vcov[i_b2, i_b2], 0.0)))
    z_beta_above = beta_above / se_beta_above if se_beta_above > 0 else np.nan
    p_beta_above = float(stats.norm.sf(z_beta_above)) if np.isfinite(z_beta_above) else np.nan

    fitted_below_at_tau = alpha_below + beta_below * tau_hat
    fitted_above_at_tau = alpha_above + beta_above * tau_hat
    discontinuity = fitted_above_at_tau - fitted_below_at_tau

    # Stage 4B level-jump test. J(tau_hat) is linear in the four switching
    # coefficients, so Var(J) = g' V g with g = (-1, +1, -tau_hat, +tau_hat)
    # over (alpha1, alpha2, beta1, beta2); one-sided, H1: J > 0.
    #
    # It is NOT a test for the PRESENCE of a discontinuity. The
    # unrestricted fit is discontinuous almost surely even when the true function
    # is continuous (Hidalgo, Lee & Seo 2019, p. 295). Under a KINK -- a
    # continuous function with a slope change -- the threshold estimate converges
    # at rate n^(-1/3) and is not asymptotically normal (ibid., Prop. 1 and
    # Remark 1). tau is also treated as KNOWN (Hansen 2000, Lemma A.12); its own
    # uncertainty is Stage 2b's, not folded in here.
    #
    # It therefore never reaches a verdict; tests/test_sq2_iut.py checks this.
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
# tract level, with one p-value.
#
# With x the null design [1, q, X], e the null residuals, xe = x*e,
# mi = (x'x)^-1 and vi = xe'xe, he sums over the low regime (q <= gamma):
#     mm(gamma)   = sum x_i x_i'          vv(gamma)  = sum xe_i xe_i'
#     sume(gamma) = sum x_i e_i
# and forms (thr_het.R L186-190, L216-220)
#     mmi(gamma) = vv - mm mi vv - vv mi mm + mm mi vi mi mm
#     sn(gamma)  = sume' mmi^-1 sume        [0 if mmi is rank-deficient]
#     supLM      = max_gamma sn(gamma)
# His mmi substitutes vv(gamma) for a cross term, which is exact when each
# unit lies on one side of gamma; a tract has one value of q, so it always
# does.
#
# His bootstrap (quick=2, L195-223): per replicate y* = rnorm(n)*e, refit
# the null model and recompute both vi and vv from the new residuals, "a
# better bootstrap procedure ... more time consuming" than quick=1. The
# multiplier is Gaussian and per tract. The project replaces his
# mean(fboot >= ftest), which can return exactly 0, by the plus-one p-value
# (1 + #{sup* >= sup}) / (1 + B).
#
# His loop over candidates is computed here with np.cumsum at his cqq
# cutoffs and einsum; tests/test_sq2_existence.py checks it against a
# literal transcription of his loop.


def _existence_prepare(q: np.ndarray, X: np.ndarray, grid: np.ndarray) -> dict[str, Any]:
    """Precompute the y-independent half of the sup-LM sweep.

    The parts are the same for every bootstrap replicate (Hansen thr_het.R
    L100-113, L176-185).

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    X : numpy.ndarray
        Control block; may have zero columns.
    grid : numpy.ndarray
        Candidate thresholds.

    Returns
    -------
    dict
        Zs (q-sorted null design), order, mi (its Gram inverse), cqq
        (Hansen's cutoffs), MM (cumulative x'x per candidate), k and n.
    """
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
    """Compute Hansen's sn(gamma) for every candidate.

    Parameters
    ----------
    prep : dict
        Output of `_existence_prepare`.
    resid_sorted : numpy.ndarray
        Null-model residuals in q-sorted order: the observed ones for the
        statistic, the refitted ones for a bootstrap replicate.

    Returns
    -------
    numpy.ndarray
        The value sn(gamma) per candidate (thr_het.R L186-190); the
        statistic is its maximum.
    """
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
    """Test the joint no-threshold null by the bootstrapped sup-LM (stage 1).

    H0 is alpha1 = alpha2 and beta1 = beta2. gamma is unidentified under H0,
    so the statistic has no standard null distribution and Hansen's quick=2
    wild bootstrap supplies one (thr_het.R L176-226; see the banner above).

    Parameters
    ----------
    y : numpy.ndarray
        Outcome.
    q : numpy.ndarray
        Threshold variable.
    X : numpy.ndarray
        Control block; may have zero columns.
    grid : numpy.ndarray
        Candidate thresholds.
    n_boot : int
        Bootstrap replicates.
    seed : int
        Seed of the Gaussian multipliers.

    Returns
    -------
    dict
        Keys supLM, tau_at_sup (where it is attained), existence_p (plus-one
        Monte Carlo p-value), n_boot and n_candidates.
    """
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
    p = (1 + count_ge) / (1 + n_boot)          # plus-one p-value, the project's choice

    return {"supLM": supLM, "tau_at_sup": tau_at_sup, "existence_p": float(p),
            "n_boot": int(n_boot), "n_candidates": int(len(grid))}


# --- STAGE 2b: Hansen's heteroskedastic LR confidence SET ---------
def hansen_kernel_eta_hat_sq(
    q: np.ndarray, r1: np.ndarray, resid: np.ndarray, gamma_hat: float,
) -> dict[str, Any]:
    """Estimate Hansen's nuisance scale by his kernel option, nonpar=2.

    The option is "an Epanechnikov kernel with automatic bandwidth", the
    default of his distributed thr_est.R (`nonpar <- 2`, thr_est.R L67).
    The function is a literal translation of thr_est.R L193-207.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable, in its raw scale.
    r1 : numpy.ndarray
        (x_i'(theta1-theta2))^2 from `_regime_difference`.
    resid : numpy.ndarray
        Two-regime residuals in the row order of `q` and `r1`; this is
        Hansen's `ej <- rbind(e1,e2)` without his prior sort by q
        (thr_est.R L93-96).
    gamma_hat : float
        Estimated threshold.

    Returns
    -------
    dict
        Keys eta_hat_sq (NaN on failure), g1, g2, ok, failure_reason, nonpar,
        and the intermediates the R-correspondence tests compare
        (hband_pilot, f, df, sige, hband, m1, n_in_band) where reached.

    Notes
    -----
    The R code, line for line::

        sigq  <- sqrt(mean((q-mean(q))^2))
        hband <- 2.344*sigq/(n^(.2))                pilot bandwidth
        u     <- (qhat-q)/hband ;  u2 <- u^2
        f     <- mean((1-u2)*(u2<=1))*(.75/hband)   density at qhat
        df    <- -mean(-u*(u2<=1))*(1.5/(hband^2))  its derivative
        eps   <- r1 - qx%*%m1
        sige  <- (t(eps)%*%eps)/(n-3)
        hband <- sige/(4*f*((m1[3]+(m1[2]+2*m1[3]*qhat)*df/f)^2))
        u2    <- ((qhat-q)/hband)^2
        kh    <- ((1-u2)*.75/hband)*(u2<=1)
        g1    <- mean(kh*r1) ;  g2 <- mean(kh*r2)
        eta2  <- g2/g1

    R indexes from 1, so R's m1[3] is m1[2] here. The second bandwidth has
    no fifth root, unlike the textbook plug-in; it is reproduced as
    distributed, with no floor, substitute rule or fallback. It is not
    dimensionless in q, so the result depends on the units of q
    (tests/test_sq2_nonpar2.py::TestScaleEquivariance). Validated against
    Hansen (2000) Section 5: his published 95% LR interval [594, 1794] and
    40 countries inside it, both reproduced.
    """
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

    # The literal [1, q, q^2] design. Unlike the nonpar=1 branch, q is not
    # standardised, because m1[1] and m1[2] enter the bandwidth in the raw q
    # scale.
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

    # Degeneracy check: it reports and never repairs. tau_hat is an observed
    # value of q, so it always sits inside its own bandwidth. With one
    # observation in the band, eta_hat^2 = g2/g1 = (r1_i * e_i^2)/r1_i = e_i^2
    # is one squared residual, not a local average. The result is marked
    # failed with every intermediate; the bandwidth is not changed.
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
    """Estimate Hansen's heteroskedastic nuisance scale eta_hat^2.

    nonpar=1, the default and the primary method, is his quadratic
    regression; nonpar=2, a diagnostic, delegates to
    `hansen_kernel_eta_hat_sq`. There is no fallback between them:
    estimate_outcome_h3 computes both, and the nonpar=2 values appear only
    under `*_diagnostic_nonpar2` columns.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    X : numpy.ndarray
        Control block; may have zero columns.
    coef : numpy.ndarray
        Two-regime coefficients.
    resid : numpy.ndarray
        Two-regime residuals.
    gamma_hat : float
        Estimated threshold.
    nonpar : int, default ETA_NONPAR_PRIMARY
        1 for the quadratic option, 2 for the kernel option.

    Returns
    -------
    dict
        Keys eta_hat_sq (NaN on failure), g1, g2, ok, failure_reason (empty
        when ok) and nonpar. A failure disables stage 2b only.

    Raises
    ------
    ValueError
        If `nonpar` is neither 1 nor 2.

    Notes
    -----
    The quadratic option (thr_est.R L185-192, L208)::

        r1_i = [x_i'(theta1 - theta2)]^2
        r2_i = r1_i * e_i^2
        r1 ~ 1 + q + q^2 ,  r2 ~ 1 + q + q^2      (separate OLS fits)
        eta_hat^2 = g2_hat(gamma_hat) / g1_hat(gamma_hat)

    where g1_hat and g2_hat are the fitted quadratics at gamma_hat.
    """
    diff = _regime_difference(q, X, coef)
    r1 = diff ** 2                      # thr_est.R L185
    if nonpar == ETA_NONPAR_KERNEL:
        return hansen_kernel_eta_hat_sq(q, r1, resid, gamma_hat)
    if nonpar != ETA_NONPAR_QUADRATIC:
        raise ValueError(
            f"nonpar must be {ETA_NONPAR_QUADRATIC} (quadratic) or "
            f"{ETA_NONPAR_KERNEL} (Epanechnikov kernel), got {nonpar!r}")
    r2 = r1 * (resid ** 2)              # thr_est.R L186

    # Centre and scale q before the quadratic: q is a FIAR ratio (~0.01), so a
    # raw [1, q, q^2] design is badly conditioned. The column space is the
    # same, so the fitted value at gamma_hat is unchanged in exact arithmetic
    # (checked against the literal form in tests/test_threshold.py).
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

    # No fallback. A parabola through non-negative points can still dip below
    # zero at gamma_hat. Then stage 2b fails for this outcome only; another
    # scale would answer a different question under the same column name.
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
    """Render the set components as a string for one CSV cell.

    The per-candidate flag in the LR profile parquet is the authoritative
    set; this string shows a summary reader that the set has structure.

    Parameters
    ----------
    comps : list of tuple
        Components (lo, hi, n_candidates).
    max_shown : int, default 8
        Components shown before the rest are counted as omitted.

    Returns
    -------
    str
        The components, "(empty)" for none, with any omission stated.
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
    """Return the accepted set as connected components over the grid.

    An LR accepted set need not be an interval, and (min, max) would claim
    coverage of rejected gammas in between. The number of components
    depends on the grid resolution, not on the data, so it is not a
    substantive quantity.

    Parameters
    ----------
    grid : numpy.ndarray
        Candidate thresholds, ascending.
    lr : numpy.ndarray
        LR statistic per candidate.
    crit : float, default LR_CRITICAL_VALUE
        Critical value; a candidate with LR <= crit is accepted.

    Returns
    -------
    list of tuple
        Components (lo, hi, n_candidates) in ascending order.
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
    """Compute the LR profiles and the accepted LR confidence set.

    Parameters
    ----------
    sse_seq : numpy.ndarray
        SSE(gamma) per candidate.
    grid : numpy.ndarray
        Candidate thresholds.
    sse_tau : float
        SSE at tau_hat.
    n : int
        Number of observations.
    eta_hat_sq : float
        Nuisance scale from `estimate_eta_hat_sq`.

    Returns
    -------
    dict
        Both LR profiles, the per-candidate acceptance flags, the
        connected components and their counts, n_candidates, the
        covers_full_support flags, the outer bounds tau_ci_low and
        tau_ci_high, and disconnected_robust.

    Notes
    -----
    As in Hansen's thr_est.R (L183, L209, L211-221)::

        LR_n(gamma)  = (SSE(gamma)-SSE(tau_hat)) / sighat,   sighat=SSE(tau_hat)/n
        LR*_n(gamma) = (SSE(gamma)-SSE(tau_hat)) / eta_hat_sq

    eta_hat_sq replaces sighat; it is not a factor on LR_n. The set is
    returned as a set, never collapsed to its hull. Full-support
    acceptance is flagged, because it means the criterion failed to locate
    the threshold. No field returned here reaches a verdict.
    """
    lr_homosk = n * (sse_seq - sse_tau) / sse_tau
    # Robust to heteroskedasticity only; c = 7.35 assumes independent
    # observations (DEPENDENCE_ASSUMPTION).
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
        # Hansen-style outer bounds of the accepted candidates. When the set
        # is disconnected, some gamma between them was rejected; the
        # per-candidate `accepted_robust` flag remains the set itself.
        "tau_ci_low": (float(grid[accepted_robust].min())
                       if accepted_robust.any() else float("nan")),
        "tau_ci_high": (float(grid[accepted_robust].max())
                        if accepted_robust.any() else float("nan")),
        "disconnected_robust": bool(len(comps_r) > 1),
    }

# #####################################################################
# 4  INCOME TERCILES
# #####################################################################


# Set once by main() so that _income_tercile_masks can find fiar_tract
# without every caller passing proc_dir. While it is None,
# _income_tercile_masks raises unless the caller passes local_ok=True.
_PROC_DIR: str | None = None


def _national_income_tercile_cuts(proc_dir: str) -> tuple[float, float]:
    """Return the project-wide income-tercile cut points.

    The definition lives in core_stats.national_income_tercile_cuts; this
    wrapper only resolves the file through `tercile_cut_source`, which
    keeps the cuts national-primary in every pass.

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.

    Returns
    -------
    lo_cut : float
        Lower cut point of tract median household income.
    hi_cut : float
        Upper cut point.
    """
    path, _ = tercile_cut_source(proc_dir)
    return core_stats.national_income_tercile_cuts(path)


def shared_input(proc_dir: str, name: str) -> str:
    """Return the path of a processed file a pass shares with the primary run.

    sq2_hls resolves its inputs through this function too.

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.
    name : str
        File name, e.g. the baseline fiar_tract or acs_analysis file.

    Returns
    -------
    str
        The file under `proc_dir` on the primary run; in a pass, the
        primary tree's copy through core_io.primary_input.
    """
    if core_io.run_context().is_primary:
        return os.path.join(proc_dir, name)
    return core_io.primary_input(PROCESSED_DATA_DIR + name)


def tercile_cut_source(proc_dir: str) -> tuple[str, dict]:
    """Return the file the income terciles are cut on, with a manifest block.

    The cuts are national-primary in every pass: the primary run reads
    proc_dir/fiar_tract_B19013_<BASELINE_YEAR>.parquet, and a pass reads the
    primary tree's file for the primary baseline year. Otherwise a tract
    could change band between the two side-by-side intervals only because
    the cut points moved (docs/decisions_sq4.md, D-J item 3).

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.

    Returns
    -------
    path : str
        The fiar_tract file the cuts come from.
    block : dict
        Manifest entries recording the source, its scope and the pass role.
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
    """Assign tracts to policy-weighted income terciles.

    The terciles of tract median household income (B19013) are weighted by
    baseline in-force policies, as in 10_SQ2_indicators'
    assign_income_groups. No stage output calls the function; 10b can reach
    it after setting _PROC_DIR.

    Parameters
    ----------
    inc : numpy.ndarray
        Tract median household income.
    w : numpy.ndarray
        Baseline in-force policies, aligned with `inc`.
    local_ok : bool, default False
        Allow a cut on `inc` and `w` themselves when _PROC_DIR is unset.

    Returns
    -------
    masks : dict of {str : numpy.ndarray}
        Boolean masks "low" (inc <= lo_cut), "medium" and "high" (inc >
        hi_cut); a NaN income falls in no group.
    lo_cut : float
        Lower cut point.
    hi_cut : float
        Upper cut point.

    Raises
    ------
    RuntimeError
        If INCOME_TERCILES_NATIONAL is set, _PROC_DIR is None and
        `local_ok` is False.

    Notes
    -----
    With INCOME_TERCILES_NATIONAL set and _PROC_DIR recorded, the cut points
    come from the national baseline panel, so a subsample reuses the
    national dollar cuts. Both branches use core_stats.weighted_quantiles
    and so share one tie order.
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


# #####################################################################
# 5  SPECIFICATIONS, VERDICTS AND LABELS
# #####################################################################


# =============================================================
# H3 ANALYTICAL CORE
# -------------------------------------------------------------
# The descriptive slope pattern, the weak-identification diagnostics and the
# H3 verdict logic. Each outcome is tested on its own raw p at alpha. Every
# function here is a pure calculation: it neither prints nor writes files.
# =============================================================

H3_ALPHA: float = 0.05                 # significance level for the primary H3 verdict

# The confirmatory slope null, carried into every artefact (the summary's
# slope_hypothesis column, the console report and 10b's rows). It is an
# inequality null: failing to reject yields H3_VERDICT_NO_SLOPE_INCREASE,
# never a "contradicted" verdict, because the test is not powered to
# establish the opposite sign.
SLOPE_HYPOTHESIS: str = (
    "H0: beta_above <= 0 OR delta_beta <= 0 vs H1: beta_above > 0 AND "
    "delta_beta > 0 (intersection-union test; two one-sided HC0 tests, each "
    "at alpha, no adjustment)")

# An intersection-union test needs no adjustment. H3 is a conjunction (the
# slope steepens and the relationship above tau is adverse); the test
# rejects only when both one-sided tests reject at alpha, so its size is at
# most alpha (docs/decisions_sq2.md, D-C).
SLOPE_HYPOTHESIS_COMPONENTS: str = (
    f"component 1: beta_above > 0 (deterioration rises with the threshold variable "
    f"above {GL.TAU_HAT}); component 2: delta_beta > 0 (the slope steepens at "
    f"{GL.TAU_HAT})")

# The two specifications, both estimated on every run and reported side by
# side; primary_specification records per row which one the thesis uses.
SPEC_BIVARIATE: str = "bivariate"
SPEC_CENSORING: str = "censoring_controls"

# Each outcome is controlled for the bound its own measure runs into
# (docs/decisions_sq2.md, D-E): CDI for the coverage cap, DII for the
# deductible floor and ceiling. CER is a policy count and runs into
# neither. CONTROL_COLS stay out of the estimation, because they would
# change the estimand rather than remove a mechanical bound. The suffix is
# the run's baseline year.
CENSORING_CONTROLS: dict[str, list[str]] = {
    "CER": [],
    "CDI": [f"share_at_building_cap_{BASELINE_YEAR}"],
    "DII": [f"share_at_min_deductible_{BASELINE_YEAR}",
            f"share_at_max_deductible_{BASELINE_YEAR}"],
}

# Comparison controls answer "does this control matter here?". CER, which
# has no censoring control of its own, takes the cap share so that its
# censoring specification still differs from the bivariate one.
COMPARISON_CONTROLS: dict[str, list[str]] = {
    "CER": [f"share_at_building_cap_{BASELINE_YEAR}"],
    "CDI": [],
    "DII": [f"share_at_building_cap_{BASELINE_YEAR}"],
}

# The two threshold candidates. Hansen (2000) Section 5
# compares candidate threshold variables by running the SAME test on each and
# reading the smaller p as the better-supported split. Both candidates get the
# identical specification here, so the comparison is of the variable alone.
# FIAR remains the thesis threshold variable by preregistration, and
# poverty_rate is run beside it (Appendix G.1); the two are not ranked.
THRESHOLD_CANDIDATES: dict[str, str] = {
    "FIAR": "FIAR_median",
    "poverty": "poverty_rate",
}

# The specification the thesis reports as primary, per outcome; recorded as
# data so a reader of the CSV can see it.
PRIMARY_SPECIFICATION: dict[str, str] = {
    "CER": SPEC_BIVARIATE,
    "CDI": SPEC_CENSORING,
    "DII": SPEC_CENSORING,
}

# No multiplicity correction (docs/decisions_sq2.md, D-A): CER, CDI and DII
# are separate questions, each concluded on its own, and no result is a
# union claim across them.
MULTIPLICITY_CORRECTION: str = GL.label("multiplicity_none")
# Stage 2b method string; it names only the method that ran.
# "Heteroskedastic" refers only to the eta_hat_sq scaling that replaces
# sighat in the LR statistic; the set is not cluster-robust, and its critical
# value assumes independent tracts (DEPENDENCE_ASSUMPTION).
TAU_CI_METHOD: str = ("Hansen heteroskedastic LR confidence set, "
                      "quadratic-regression nuisance-scale estimator (nonpar=1)")

TAU_CI_CONFIDENCE_LEVEL: float = LR_CONF_LEVEL
TAU_CI_METHOD_NOT_APPLICABLE_IMPOSED: str = (
    f"not applicable - threshold imposed from the {GL.label('CER', False)}")

WEAK_ID_MIN_REGIME_TRACTS: int = 30    # a regime with fewer tracts -> insufficient_common_support
WEAK_ID_FLAT_SSE_FRAC: float = 1e-4    # relative SSE drop below this -> objective_profile_flat

# --- Readable-unit conversions, for display and the readable summary columns ---
# FIAR and the outcomes are decimal ratios. A 0.1-percentage-point rise in
# FIAR is 0.001 in ratio units, so the outcome moves by beta*0.1 percentage
# points (tests/test_threshold_h3.py::TestUnitConversion).
FIAR_RATIO_TO_PCT: float = 100.0       # ratio -> % of income
OUTCOME_RATIO_TO_PP: float = 100.0     # ratio -> percentage points
FIAR_TENTH_PP_IN_RATIO: float = 0.001  # 0.1 percentage point of FIAR, in ratio units


def fiar_ratio_to_pct(x: float) -> float:
    """Convert a FIAR ratio to percent of household income.

    Parameters
    ----------
    x : float
        FIAR as a decimal ratio, e.g. 0.0100.

    Returns
    -------
    float
        Percent of income, e.g. 1.00.
    """
    return x * FIAR_RATIO_TO_PCT


def outcome_ratio_to_pp(x: float) -> float:
    """Convert an outcome ratio to percentage points.

    Parameters
    ----------
    x : float
        Outcome as a decimal ratio, e.g. 0.01.

    Returns
    -------
    float
        Percentage points, e.g. 1.00.
    """
    return x * OUTCOME_RATIO_TO_PP


def slope_per_tenth_pp(beta: float) -> float:
    """Express a slope as the outcome change per 0.1 pp of FIAR.

    Parameters
    ----------
    beta : float
        Slope d(outcome ratio) / d(FIAR ratio).

    Returns
    -------
    float
        Outcome change in percentage points for a 0.1-percentage-point
        rise in FIAR, beta * 0.1.
    """
    return beta * FIAR_TENTH_PP_IN_RATIO * OUTCOME_RATIO_TO_PP


PLUS_ONE_SIDES: tuple[str, str, str] = ("two_sided", "greater", "less")


def _plus_one_bootstrap_p(diffs: np.ndarray, null_value: float = 0.0,
                          side: str = "two_sided") -> float:
    """Return the plus-one bootstrap p-value against a null value.

    Every tail uses the plus-one estimator (1+count)/(1+n), so the p is never
    exactly 0 and never exceeds 1 (Phipson & Smyth 2010, Sections 5 and 6.2).
    The function generalises Hansen's thr_test.R L196 and thr_het.R L227.
    H3 does not use it; 10b does.

    Parameters
    ----------
    diffs : numpy.ndarray
        Bootstrap draws of the parameter; non-finite draws are ignored.
    null_value : float, default 0.0
        Value under the null.
    side : str, default "two_sided"
        "greater" tests H1: parameter > null_value, with p = (1 + #{draw <=
        null_value}) / (1 + n); "less" the mirror; "two_sided" returns
        min(1, 2*min(p_greater, p_less)).

    Returns
    -------
    float
        The p-value; NaN when no draw is finite.

    Raises
    ------
    ValueError
        If `side` is not in PLUS_ONE_SIDES.
    """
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


# --- The threshold pattern, component-wise ---
# H3's evidence has two components that are never combined: the slope
# (delta_beta > 0, stage 4A, inferential) and the level J = Yhat(tau+) -
# Yhat(tau-) (stage 4B, magnitude and sign only). There is no composite
# rule and no omnibus p-value. The four labels below describe the fitted
# shape and decide nothing. Each opens with the same marker, so a reader
# who meets one without context can tell it is not a verdict.
H3_PATTERN_PREFIX: str = "DESCRIPTIVE (not an H3 verdict): "

# Appended to every pattern that mentions a level shift.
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

# A fitted level shift at or below this value, in outcome ratio units, is
# not called adverse by the descriptive label; it gates no test.
H3_LEVEL_SHIFT_NEGLIGIBLE: float = 1e-4


def describe_level_shift(level_shift: float,
                        slope_increase_supported: bool) -> str:
    """Return the thesis sentence about the fitted level shift.

    This is the only place the fitted discontinuity becomes prose, so the
    caveat that it is descriptive always travels with it.

    Parameters
    ----------
    level_shift : float
        Fitted-value difference at tau_hat, in ratio units.
    slope_increase_supported : bool
        Stage 4A result.

    Returns
    -------
    str
        The sentence, with the magnitude in percentage points.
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
    """Return the descriptive label of the fitted threshold pattern.

    Parameters
    ----------
    level_shift : float
        Fitted-value difference at tau_hat; only its sign and size are
        used. Adverse means positive, because every outcome is oriented so
        that positive is erosion.
    slope_increase_supported : bool
        Stage 4A result.

    Returns
    -------
    str
        One of the four H3_PATTERN_* labels.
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
    """Describe the signs of the two fitted slopes in plain words.

    The description has no significance gate; the evidence lies only in
    the stage 4A p-values reported beside it.

    Parameters
    ----------
    beta_below : float
        Slope below tau_hat.
    beta_above : float
        Slope above tau_hat.

    Returns
    -------
    str
        The slope_pattern label, or "n/a" for a non-finite slope.
    """
    def sign(b: float) -> str:
        return "positive" if b > 0 else ("negative" if b < 0 else "zero")
    if not (np.isfinite(beta_below) and np.isfinite(beta_above)):
        return "n/a"
    # Near zero: the above slope is under half the below slope, or about 0.
    near_zero = (abs(beta_above) < 0.5 * abs(beta_below)) if beta_below != 0 else (abs(beta_above)
                                                                                   < 1e-9)
    above = f"near-zero/slightly {sign(beta_above)}" if near_zero and beta_above != 0 else (
        "near zero" if near_zero else sign(beta_above))
    return GL.label("slope_pattern").format(below=sign(beta_below), above=above)


# Carried in every summary row beside the fitted discontinuity.
LEVEL_SHIFT_INFERENTIAL_STATUS: str = (
    "DESCRIPTIVE ONLY - no formal continuity/jump test is conducted; the fitted "
    "level shift carries no p-value, no standard error, no confidence interval "
    "and no multiplicity correction, and it reaches no H3 verdict")

# The jump-test caveat, carried as a column on every row so that it travels
# with the number.
LEVEL_JUMP_NOTE: str = (
    "delta-method test conditional on the jump specification (Hansen 2000, "
    "Lemma A.12; tau treated as known); not a test for the presence of a "
    "discontinuity: the unrestricted fit is discontinuous almost surely even "
    "when the true function is continuous, and under a kink the threshold "
    "estimate converges at rate n^(-1/3) and is not asymptotically normal "
    "(Hidalgo, Lee & Seo 2019, Prop. 1, Remark 1 and p. 295)")
LEVEL_JUMP_NOTE_CONTROLLED: str = (
    "NOT COMPUTED for a controlled specification: with controls in the design "
    "the fitted value at tau depends on where the controls are evaluated, and "
    "this stage fixes no such convention. " + LEVEL_JUMP_NOTE)

H3_VERDICT_SUPPORTED = "H3 supported"
H3_VERDICT_NO_THRESHOLD = "H3 not supported - no threshold evidence"
H3_VERDICT_NO_SLOPE_INCREASE = "H3 not supported - no evidence of slope steepening"
# The slope steepens, but from a negative slope to a less negative one, so
# deterioration does not rise with the threshold variable above tau.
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
    """Compute identification diagnostics from the threshold objective.

    The flags are diagnostics, not tests. There is deliberately no flag on
    the width of the stage 2b set: the set reports its own outer bounds,
    components and full-support flag, and a pass/fail flag on it would
    have no basis in Hansen.

    Parameters
    ----------
    tau_hat : float
        Estimated threshold.
    grid : numpy.ndarray or None
        Candidates; the boundary flag stays False when None.
    sse_seq : numpy.ndarray or None
        SSE per candidate; the flatness flag stays False when None.
    sse_null : float or None
        SSE of the null model; the flatness flag stays False when None.
    n_low : int
        Tracts in the low regime.
    n_high : int
        Tracts in the high regime.

    Returns
    -------
    dict
        Flags threshold_at_grid_boundary (tau_hat at the first or last
        candidate), objective_profile_flat (relative SSE drop below
        WEAK_ID_FLAT_SSE_FRAC), insufficient_common_support (a regime below
        WEAK_ID_MIN_REGIME_TRACTS), weak_identification_flag,
        weak_identification_reason and weak_identification_hard.
    """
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
    """Assign one of the five exclusive H3 verdicts (stage 5).

    In order of precedence: estimation failed or hard identification issue
    gives INSUFFICIENT; no existence gives NO_THRESHOLD; a steeper slope
    with beta_above not positive gives SLOPE_UP_BUT_NOT_ADVERSE; no steeper
    slope gives NO_SLOPE_INCREASE; otherwise SUPPORTED. The level shift
    cannot enter, and a negative delta_beta claims nothing about the
    opposite direction.

    Parameters
    ----------
    estimation_ok : bool
        The cell was estimated.
    identification_ok : bool
        No hard weak-identification flag fired.
    existence_supported : bool
        Stage 1 rejects at H3_ALPHA.
    beta_above_supported : bool
        Stage 4A rejects beta_above <= 0.
    slope_increase_supported : bool
        Stage 4A rejects delta_beta <= 0.

    Returns
    -------
    str
        One of the H3_VERDICT_* strings.
    """
    if not estimation_ok or not identification_ok:
        return H3_VERDICT_INSUFFICIENT
    if not existence_supported:
        return H3_VERDICT_NO_THRESHOLD
    # Order matters: the slope-up-but-not-adverse case must be named before
    # the generic no-slope-increase verdict.
    if slope_increase_supported and not beta_above_supported:
        return H3_VERDICT_SLOPE_UP_BUT_NOT_ADVERSE
    if not slope_increase_supported:
        return H3_VERDICT_NO_SLOPE_INCREASE
    return H3_VERDICT_SUPPORTED


# =============================================================
# PRIMARY H3 ORCHESTRATION
# -------------------------------------------------------------
# CER, CDI and DII are estimated symmetrically, each with its own threshold,
# nationally and with the CBO FIAR. The robustness variants and the H2
# year-change test live in 10b_SQ2_robustness.py.
# =============================================================

H3_OUTCOMES: list[str] = ["CER", "CDI", "DII"]
# Glossary names; the margin is stated in sample_definition and
# realised_estimand, not in the label.
H3_OUTCOME_LABEL: dict[str, str] = {k: GL.label(k, False) for k in ("CER", "CDI", "DII")}
# Margin descriptions without counts; _sample_definition_string appends the
# realised counts, so no string asserts a property the run's data lacks.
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
    """Build the sample_definition string from the realised counts.

    Parameters
    ----------
    outcome : str
        Outcome name.
    n_tracts : int
        Tracts estimated.
    n_before_completeness_filter : int
        Tracts before rows with a missing outcome or threshold variable
        are dropped.
    n_full_exit_retained : int
        Full-exit tracts in the estimation sample; reported for CER.
    threshold_variable : str, default "FIAR"
        Threshold candidate key.

    Returns
    -------
    str
        The margin description followed by the counts.
    """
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
    """Describe the estimand the regression identifies in this run.

    When no full-exit tract survives into the CER sample, the CER
    regression captures proportional policy-count decline only and is no
    extensive-margin model.

    Parameters
    ----------
    outcome : str
        Outcome name.
    n_full_exit_retained : int
        Full-exit tracts in the estimation sample.

    Returns
    -------
    str
        The realised estimand.
    """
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
    """Return the name sample_definition uses for a threshold variable.

    Parameters
    ----------
    threshold_variable : str
        Threshold candidate key.

    Returns
    -------
    str
        The glossary's poverty label for "poverty", otherwise "FIAR".
    """
    return GL.label("poverty", False) if threshold_variable == "poverty" else "FIAR"


def _realised_outcome_label(outcome: str, n_full_exit_retained: int) -> str:
    """Return the glossary label of an outcome.

    The label asserts no margin; realised_estimand states whether CER keeps
    complete exits.

    Parameters
    ----------
    outcome : str
        Outcome name.
    n_full_exit_retained : int
        Not used.

    Returns
    -------
    str
        The glossary label.
    """
    return H3_OUTCOME_LABEL[outcome]

# #####################################################################
# 6  OUTPUT LAYOUT
# #####################################################################


# Result tables live under output/tables/ and intermediates under
# data/processed/. results_dir (output/tables/sq2/primary, version-tracked)
# holds the summary, the two HLS tables and the manifest; proc_dir holds the
# per-cell panels, LR profiles and residual diagnostics, which are large
# figure inputs. Smoke mirrors the layout under data/processed/smoke/, so a
# smoke run never lands on a citable path.
SQ2_RESULTS_SUBDIR: str = os.path.join("output", "tables", "sq2", "primary")
SMOKE_SUBDIR: str = os.path.join("data", "processed", "smoke")


def resolve_out_dirs(mode: str, base_dir: str) -> dict[str, str]:
    """Return the two directories this stage writes.

    Parameters
    ----------
    mode : str
        "final" or "smoke".
    base_dir : str
        Root the directories sit under (RUN_ROOT in main()).

    Returns
    -------
    dict
        Paths results_dir and proc_dir; under smoke both are mirrored below
        data/processed/smoke/.

    Raises
    ------
    ValueError
        If `mode` is neither "final" nor "smoke".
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
#: The two stage 2b HLS tables, written beside the summary.
THRESHOLD_H3_HLS_SET_FILENAME = core_io.THRESHOLD_H3_HLS_SET_TABLE
THRESHOLD_H3_HLS_GRID_FILENAME = core_io.THRESHOLD_H3_HLS_GRID_TABLE

#: Header comment of threshold_h3_hls_set.csv, with the definitions the
#: column names do not carry.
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


THRESHOLD_H3_MANIFEST_FILENAME = "threshold_h3_manifest.json"
THRESHOLD_H3_PANEL_TMPL = core_io.THRESHOLD_H3_PANEL_FILENAME_TMPL
# Residual diagnostics of the final two-regime fit and the per-regime VIF
# table; 13_figures reads them for the per-regime QQ and Tukey-Anscombe
# panels.
THRESHOLD_H3_RESID_DIAG_TMPL = "threshold_h3_residual_diagnostics_{stem}.parquet"
THRESHOLD_H3_REGIME_VIF_TMPL = "threshold_h3_regime_vif_{stem}.csv"
# Hansen (2000) concentrated objective over the grid the argmin was taken on:
# SSE(gamma), LR_n(gamma) and the heteroskedasticity-robust LR*_n(gamma).
# This file is the authoritative form of the LR set, one `accepted_robust`
# flag per candidate, and the input to 13_figures.py's LR-profile figure.
# LR_n is kept for comparison only.
THRESHOLD_H3_LR_PROFILE_TMPL = core_io.THRESHOLD_H3_LR_PROFILE_FILENAME_TMPL
def intermediates_stem(outcome: str, threshold_variable: str,
                       specification: str) -> str:
    """Return the file-name stem that identifies one estimated cell.

    Every cell writes its own intermediates, so a consumer cannot pick a
    cell without naming it; consumers build the stem with this function or
    read the summary's `intermediates_stem` column.

    Parameters
    ----------
    outcome : str
        Outcome name.
    threshold_variable : str
        Threshold candidate key.
    specification : str
        Specification name.

    Returns
    -------
    str
        "<outcome>_<threshold_variable>_<specification>".
    """
    return f"{outcome}_{threshold_variable}_{specification}"


SMOKE_N_BOOT: int = 100      # smoke mode: wiring check, not valid for inference
FINAL_N_BOOT: int = 2000     # final mode: thesis bootstrap draws

# #####################################################################
# 7  CELLS AND THE STAGE LOOP
# #####################################################################


# --- Residual diagnostics for the fitted two-regime model ---
# There is no RESET test: the threshold is the modelled nonlinearity, so a
# pooled-linear RESET would reject exactly where a threshold exists and
# could not tell a real break from a misplaced one. The sup-LM existence
# test carries the specification check. Below are per-observation
# influence, the regime split and block Moran's I of the residuals; the
# Moran statistic is a reported caveat, because the primary analysis
# assumes independent tracts. Normality is not tested, since neither the
# HC0 normal approximation nor the wild bootstrap assumes Gaussian errors;
# 13_figures draws per-regime QQ plots from the export as an outlier screen.

def vif(target: np.ndarray, X: np.ndarray) -> float:
    """Return the variance inflation factor of a column given the others.

    VIF = 1/(1 - R^2) from the OLS of `target` on [1, X], the definition
    of the sq2_collinearity_by_regime.csv table in the frozen baseline, so
    the two read side by side.

    Parameters
    ----------
    target : numpy.ndarray
        The predictor whose VIF is computed.
    X : numpy.ndarray
        The other predictors.

    Returns
    -------
    float
        The VIF; 1.0 when `X` has no columns, inf when `X` explains
        `target` exactly, NaN when `target` has no variance or the design
        is singular.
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
    """Compute leverage, studentised residuals and Cook's D of the fit.

    Parameters
    ----------
    fit : dict
        Two-regime fit with Z and resid.
    below : numpy.ndarray
        Boolean low-regime mask.

    Returns
    -------
    dict
        Keys leverage, std_resid, cooks_d, regime_below, k_params and sigma2.

    Notes
    -----
    The fit is unweighted OLS on the stacked design Z, so the leverage is
    h_i = z_i' (Z'Z)^-1 z_i, computed by einsum without forming the n x n
    hat matrix; sum_i h_i = k. With sigma^2 = sum_i r_i^2 / (n - k),
    r*_i = r_i / (sigma sqrt(1 - h_i)) and D_i = (r*_i^2 / k) * h_i /
    (1 - h_i).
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
    """Compute the per-regime VIF of the threshold variable and each control.

    The frozen sq2_collinearity_by_regime.csv reports only FIAR's VIF; the
    control rows show whether the controls are collinear with one another
    within a regime.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    X : numpy.ndarray
        Control block; may have zero columns.
    below : numpy.ndarray
        Boolean low-regime mask.
    outcome : str
        Outcome name, written on each row.
    tau_hat : float
        Estimated threshold, written on each row.
    x_names : list of str or None, optional
        Names of the columns of `X`; x0, x1, ... when None.
    q_name : str, default "fiar"
        Name of the threshold variable's rows.

    Returns
    -------
    pandas.DataFrame
        One row per regime and predictor.

    Raises
    ------
    ValueError
        If `x_names` does not match the number of columns of `X`.
    """
    rows: list[dict[str, Any]] = []
    for regime, m in (("below", below), ("above", ~below)):
        qq, XX = q[m], X[m]
        if len(qq) == 0:
            continue
        design = np.column_stack([qq, XX]) if XX.size else qq[:, None]
        # Control names are passed in, not assumed.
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
    """Run stages 1 to 4 for one cell and return its summary row.

    The function sequences the parts listed in _CELL_ESTIMATOR_PARTS. It
    neither writes nor prints. A stage 2b failure is not an estimation
    failure: tau_ci_ok goes False with a reason and the other stages run.

    Parameters
    ----------
    outcome : str
        Outcome column.
    sub : pandas.DataFrame
        The cell's estimation sample, with a cluster column.
    q_col : str
        Threshold variable column.
    n_boot : int
        Bootstrap replicates.
    seed : int
        Random seed.
    sample_meta : dict of {str : int} or None, optional
        Counts from `prepare_outcome_sample`; defaults that describe `sub`
        alone when None.
    control_cols : list of str or None, optional
        The cell's controls; None or empty for the bivariate model.
    specification : str, default SPEC_BIVARIATE
        Specification name.
    threshold_variable : str, default "FIAR"
        Threshold candidate key.

    Returns
    -------
    dict
        The cell's row; estimation_ok is False (verdict
        H3_VERDICT_INSUFFICIENT) when the sample is too thin or a regime
        fit is singular.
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
    """Read the arrays of one cell from its sample.

    Parameters
    ----------
    sub : pandas.DataFrame
        The cell's estimation sample.
    outcome : str
        Outcome column.
    q_col : str
        Threshold variable column.
    control_cols : list of str or None
        The cell's controls.

    Returns
    -------
    y : numpy.ndarray
        Outcome.
    q : numpy.ndarray
        Threshold variable.
    X : numpy.ndarray
        Control block, (n, 0) for the bivariate model.
    x_names : list of str or None
        Control names; None without controls.
    controls : list of str
        The controls as a list.
    """
    y = sub[outcome].to_numpy(dtype=float)
    q = sub[q_col].to_numpy(dtype=float)
    # Without controls X is a real (n, 0) array, because every estimator
    # takes one; tests/test_sq2_controls.py checks that this reproduces the
    # bivariate numbers exactly. Controls enter fully switching, so each
    # regime gets its own control slope.
    controls: list[str] = list(control_cols or [])
    X = (sub[controls].to_numpy(dtype=float) if controls
         else np.empty((len(sub), 0), dtype=float))
    x_names: list[str] | None = controls or None
    return y, q, X, x_names, controls


def _cell_row_header(outcome: str, q_col: str, n_boot: int, seed: int,
                     meta: dict[str, int], controls: list[str], c: np.ndarray,
                     n: int, specification: str,
                     threshold_variable: str) -> dict[str, Any]:
    """Return the keys every cell row carries, success or failure.

    Parameters
    ----------
    outcome : str
        Outcome name.
    q_col : str
        Threshold variable column.
    n_boot : int
        Bootstrap replicates requested.
    seed : int
        Random seed.
    meta : dict of {str : int}
        Sample counts from `prepare_outcome_sample`.
    controls : list of str
        The cell's controls.
    c : numpy.ndarray
        County key per tract.
    n : int
        Tracts in the cell.
    specification : str
        Specification name.
    threshold_variable : str
        Threshold candidate key.

    Returns
    -------
    dict
        The row header.
    """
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
        # What was estimated, on the row itself.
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
    """Compute stages 1 to 4 of one cell.

    The two random stages (the HLS set, then the existence bootstrap) each
    build their own seeded generator, so no draw depends on anything
    computed elsewhere.

    Parameters
    ----------
    outcome : str
        Outcome name.
    y : numpy.ndarray
        Outcome.
    q : numpy.ndarray
        Threshold variable.
    X : numpy.ndarray
        Control block; may have zero columns.
    x_names : list of str or None
        Control names.
    n : int
        Observations.
    n_boot : int
        Bootstrap replicates.
    seed : int
        Random seed.
    threshold_variable : str
        Threshold candidate key.
    specification : str
        Specification name.

    Returns
    -------
    dict
        The results of every stage, read by `_cell_success_keys`.

    Raises
    ------
    ThresholdSampleTooThin
        If the admissible grid is empty.
    """
    # Location and the LR profile use the full admissible grid, uncapped.
    grid = build_threshold_grid(q, GRID_MAX_POINTS, MIN_REGIME_FRAC)
    if len(grid) == 0:
        raise ThresholdSampleTooThin(f"empty grid for {outcome} (n={n})")
    # Stage 1 takes its supremum over the same admissible support.
    grid_existence = build_threshold_grid(
        q, EXISTENCE_GRID_MAX_POINTS, MIN_REGIME_FRAC)
    tau_hat, sse_seq, fit = estimate_threshold(y, q, X, grid, x_names)
    sse_null = fit_null_model(y, q, X)["sse"]
    # Stage 2b Hansen LR set on the same grid, from the SSE profile already in
    # hand. A failure here disables only the set. Both nuisance-scale methods
    # run every time, each under its own name, with no fallback.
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
    # Stage 2b primary: the HLS grid-bootstrap set on the same grid; the
    # Hansen LR set above is the comparison (algorithm document, A.9).
    hls = _hls_set_for_cell(y, q, X, grid, sse_seq, tau_hat,
                            threshold_variable, outcome, specification, seed)
    exist = existence_test(y, q, X, grid_existence, n_boot, seed)
    # Stages 3, 4A and 4B on the HC0 covariance of the final fit.
    vcov = hc0_vcov(fit["Z"], fit["resid"])
    rel = regime_relationship(fit, vcov, tau_hat)
    below = q <= tau_hat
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
    """Assemble the row of a successfully estimated cell.

    Parameters
    ----------
    stages : dict
        Output of `_estimate_cell_stages`.
    sub : pandas.DataFrame
        The cell's estimation sample.
    y : numpy.ndarray
        Outcome.
    q : numpy.ndarray
        Threshold variable.
    X : numpy.ndarray
        Control block.
    x_names : list of str or None
        Control names.
    c : numpy.ndarray
        County key per tract.
    n : int
        Observations.
    outcome : str
        Outcome name.
    q_col : str
        Threshold variable column.

    Returns
    -------
    dict
        The row keys, block by block.
    """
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
    """Return the stage 1 keys, tau_hat and the status of the HLS set.

    Parameters
    ----------
    stages : dict
        Output of `_estimate_cell_stages`.

    Returns
    -------
    dict
        Row keys.
    """
    exist, hls = stages["exist"], stages["hls"]
    return {
        # --- STAGE 1: threshold existence -----------------------------
        "existence_p_raw": exist["existence_p"],
        "existence_supLM": exist["supLM"],
        "existence_tau_at_sup": exist["tau_at_sup"],
        # --- STAGE 2: threshold location ------------------------------
        "tau_hat": float(stages["tau_hat"]),
        # --- Stage 2b primary: the HLS set, carried for the set table ---
        "_hls": hls,
        # Only the status of the HLS set reaches the summary, so a reader
        # sees when the primary set failed while the tau_ci_* comparison
        # columns still show bounds.
        "hls_ok": bool(hls.get("ok", False)),
        "hls_failure_reason": hls.get("failure_reason", ""),
    }


def _hansen_lr_keys(stages: dict[str, Any], y: np.ndarray, n: int) -> dict[str, Any]:
    """Return the keys of the Hansen LR set, the comparison layer.

    Parameters
    ----------
    stages : dict
        Output of `_estimate_cell_stages`.
    y : numpy.ndarray
        Outcome, for outcome_sd.
    n : int
        Observations.

    Returns
    -------
    dict
        Row keys.
    """
    eta, eta_sq, lr, grid = stages["eta"], stages["eta_sq"], stages["lr"], stages["grid"]
    return {
        "eta_hat_sq": eta_sq,
        "lr_critical_value": LR_CRITICAL_VALUE,
        "tau_ci_method": TAU_CI_METHOD,
        "tau_ci_confidence_level": TAU_CI_CONFIDENCE_LEVEL,
        "tau_ci_ok": bool(eta["ok"]),
        "tau_ci_failure_reason": eta["failure_reason"],
        # Hansen-style outer bounds and the structure they hide; the set
        # itself is accepted_robust in the LR-profile parquet. The project's
        # confidence set is the HLS set; these columns are the comparison
        # (algorithm document, A.9).
        "tau_ci_low": lr["tau_ci_low"] if lr else float("nan"),
        "tau_ci_high": lr["tau_ci_high"] if lr else float("nan"),
        "tau_ci_n_candidates": lr["n_candidates"] if lr else int(len(grid)),
        "tau_ci_n_accepted": lr["n_accepted_robust"] if lr else 0,
        "tau_ci_n_components": lr["n_components_robust"] if lr else 0,
        "tau_ci_components": _format_components(lr["components_robust"]) if lr else "",
        "tau_ci_disconnected": lr["disconnected_robust"] if lr else False,
        "tau_ci_covers_full_support": lr["covers_full_support_robust"] if lr else False,
        # The set reaches either end of the grid, so the grid rather than
        # the data may close it; computed on the outer bounds.
        "tau_ci_touches_grid_bound": bool(
            lr is not None
            and len(grid)
            and (np.isclose(lr["tau_ci_low"], float(grid[0]))
                 or np.isclose(lr["tau_ci_high"], float(grid[-1])))),
        # The outcome's dispersion, against which the jump can be read.
        "outcome_sd": float(np.std(y, ddof=1)) if n > 1 else float("nan"),
        # --- Stage 2b provenance: which method produced the Hansen set ---
        "tau_ci_nonpar": ETA_NONPAR_PRIMARY,
        "tau_ci_eta_method": ETA_METHOD_LABEL[ETA_NONPAR_PRIMARY],
        "eta_bandwidth": eta.get("hband", float("nan")),
        "eta_bandwidth_pilot": eta.get("hband_pilot", float("nan")),
        "eta_n_in_bandwidth": eta.get("n_in_band", -1),
    }


def _nonpar2_diagnostic_keys(stages: dict[str, Any]) -> dict[str, Any]:
    """Return the keys of Hansen's nonpar=2 kernel diagnostic.

    The keys let a reader see what his distributed default does on this
    data; they are never primary and never a fallback.

    Parameters
    ----------
    stages : dict
        Output of `_estimate_cell_stages`.

    Returns
    -------
    dict
        Row keys with the suffix _diagnostic_nonpar2.
    """
    eta_diag, lr_diag = stages["eta_diag"], stages["lr_diag"]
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
    """Return the keys of stages 3, 4A and 4B, regime counts and grid extent.

    Parameters
    ----------
    stages : dict
        Output of `_estimate_cell_stages`.

    Returns
    -------
    dict
        Row keys.
    """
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
        #     Second component of the intersection-union test.
        "beta_above_se": rel["beta_above_se"],
        "beta_above_z": rel["beta_above_z"],
        "beta_above_p_one_sided": rel["beta_above_p_one_sided"],
        # --- STAGE 4B: DESCRIPTIVE fitted-value discontinuity ---------
        #     The jump test beside it is conditional on the jump
        #     specification and reaches no verdict.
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
    """Return the four per-cell frames and the residual diagnostics.

    Parameters
    ----------
    stages : dict
        Output of `_estimate_cell_stages`.
    sub : pandas.DataFrame
        The cell's estimation sample.
    y : numpy.ndarray
        Outcome.
    q : numpy.ndarray
        Threshold variable.
    X : numpy.ndarray
        Control block.
    x_names : list of str or None
        Control names.
    c : numpy.ndarray
        County key per tract.
    outcome : str
        Outcome name.
    q_col : str
        Threshold variable column.

    Returns
    -------
    dict
        The frames _panel, _residual_diagnostics, _regime_vif and
        _lr_profile, the residual Moran's I, and summary scalars.
    """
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
        # Residual diagnostics in their own frame, so the panel keeps the
        # shape its consumers read.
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
        # Block Moran's I of the residuals, a reported caveat on the
        # independence assumption.
        **dict(zip(("resid_moran_I", "resid_moran_E", "resid_moran_z",
                    "resid_moran_p"),
                   core_stats.morans_i_block_residuals(fit["resid"], c), strict=True)),
        # sum_i r_i^2 / (n - k), the ordinary residual variance of the
        # unweighted fit; the "_weighted" suffix is an older column name.
        "resid_sigma2_weighted": resid_diag["sigma2"],
        "resid_leverage_max": float(resid_diag["leverage"].max()),
        "resid_cooks_d_max": float(resid_diag["cooks_d"].max()),
        "reset_note": ("not computed by design: the threshold IS the modelled "
                       "nonlinearity, so a pooled-linear RESET would reject "
                       "where the model is right. Specification is carried by "
                       "the sup-LM existence test and the switching-restriction "
                       "Wald test."),
        # The LR profile, one acceptance flag per candidate. When stage 2b
        # failed the LR columns are NaN or False and the SSE curve is still
        # exported.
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
    """Return the row keys of a cell whose estimation failed.

    Parameters
    ----------
    exc : Exception
        The exception that stopped the estimation.

    Returns
    -------
    dict
        Row keys with NaN or zero values and a hard weak-identification
        flag.
    """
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


#: The functions that together make up the cell estimator. Tests that check
#: properties of the estimator's source read all of them, so a guarded call
#: cannot move out of their sight.
_CELL_ESTIMATOR_PARTS: tuple = (
    estimate_outcome_h3, _cell_design, _cell_row_header, _estimate_cell_stages,
    _cell_success_keys, _stage1_and_location_keys, _hansen_lr_keys,
    _nonpar2_diagnostic_keys, _regime_and_slope_keys, _cell_diagnostic_frames,
    _cell_failure_keys,
)


def run_h3_analysis(
    df: pd.DataFrame, n_boot: int, seed: int, out_dir: str,
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Estimate all twelve cells and assign each its H3 verdict.

    Each test is decided on its own raw p at H3_ALPHA, so one outcome's
    result cannot move another's.

    Parameters
    ----------
    df : pandas.DataFrame
        Analysis frame with the THRESHOLD_CANDIDATES columns.
    n_boot : int
        Bootstrap replicates per cell.
    seed : int
        Random seed per cell.
    out_dir : str
        Directory of the per-cell intermediates.

    Returns
    -------
    results : dict
        Per outcome, the thesis-primary cell (FIAR at the outcome's
        PRIMARY_SPECIFICATION), which the console report reads.
    all_rows : list of dict
        All twelve cells, which build_h3_summary writes.

    Raises
    ------
    KeyError
        If `df` lacks a threshold candidate column.
    RuntimeError
        If an outcome has no primary cell.
    """
    # Twelve cells: 2 threshold candidates x 3 outcomes x 2 specifications.
    # Only the threshold variable and the control set vary.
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
                # Every cell writes its own intermediates; which cell a figure
                # shows is the figure's choice.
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

    # Three independent tests, no multiplicity correction (see
    # MULTIPLICITY_CORRECTION). A family-wise correction would defend a union
    # claim ("H3 holds if any outcome rejects") that the analysis never makes,
    # at the cost of the per-outcome error rate it does report.
    for r in all_rows:
        r["threshold_supported"] = bool(r["estimation_ok"]
                                        and np.isfinite(r["existence_p_raw"])
                                        and r["existence_p_raw"] < H3_ALPHA)
        r["slope_hypothesis"] = SLOPE_HYPOTHESIS
        r["slope_increase_supported"] = bool(r["estimation_ok"]
                                             and np.isfinite(r["slope_p_one_sided"])
                                             and r["slope_p_one_sided"] < H3_ALPHA)
        # Second component of the intersection-union test, at the same alpha.
        r["beta_above_supported"] = bool(
            r["estimation_ok"]
            and np.isfinite(r.get("beta_above_p_one_sided", float("nan")))
            and r["beta_above_p_one_sided"] < H3_ALPHA)
        r["multiplicity_correction"] = MULTIPLICITY_CORRECTION

    # --- descriptive pattern + the FIVE-branch verdict ---
    for r in all_rows:
        r["pattern_label"] = (describe_slope_pattern(r["beta_below"], r["beta_above"])
                              if r["estimation_ok"] else "n/a")
        # A description, never a verdict input; the column has no "h3_" prefix
        # so that it does not suggest the level shift is part of the decision.
        r["fitted_pattern_descriptive"] = (
            describe_threshold_pattern(r.get("estimated_level_discontinuity", float("nan")),
                                       bool(r["slope_increase_supported"]))
            if r["estimation_ok"] else "n/a")
        r["level_shift_descriptive_note"] = (
            describe_level_shift(r.get("estimated_level_discontinuity", float("nan")),
                                 bool(r["slope_increase_supported"]))
            if r["estimation_ok"] else "n/a")
        # No input of the verdict derives from level_jump_*
        # (tests/test_sq2_iut.py checks this).
        r["outcome_h3_verdict"] = assign_h3_verdict(
            estimation_ok=r["estimation_ok"],
            identification_ok=not r.get("weak_identification_hard", False),
            existence_supported=r["threshold_supported"],
            beta_above_supported=r["beta_above_supported"],
            slope_increase_supported=r["slope_increase_supported"])

        # The jump test is reported for bivariate rows only. With controls the
        # fitted value at tau_hat depends on where the controls are evaluated,
        # and no convention is fixed, so controlled rows carry NaN and a note.
        if r.get("n_controls", 0) > 0:
            for key in ("level_jump_se_jumpspec", "level_jump_z_jumpspec",
                        "level_jump_p_one_sided_jumpspec"):
                r[key] = float("nan")
            r["level_jump_note"] = LEVEL_JUMP_NOTE_CONTROLLED
        else:
            r["level_jump_note"] = LEVEL_JUMP_NOTE

    return results, all_rows


def _write_cell_intermediates(r: dict[str, Any], outcome: str, out_dir: str,
                              stem: str) -> None:
    """Pop the per-cell frames off a row and write them under the cell stem.

    The frames are popped even when nothing is written, because the rows
    survive into the summary and should carry scalars only. A cell that did
    not estimate writes nothing.

    Parameters
    ----------
    r : dict
        The cell's row; changed in place.
    outcome : str
        Outcome name.
    out_dir : str
        Directory of the intermediates.
    stem : str
        The cell's `intermediates_stem`.
    """
    panel = r.pop("_panel", None)
    lr_df = r.pop("_lr_profile", None)
    rd = r.pop("_residual_diagnostics", None)
    rv = r.pop("_regime_vif", None)
    if not r.get("estimation_ok"):
        return
    # The cell's identity also travels inside each frame, so a copied, renamed
    # or joined frame still says which cell it is.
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
        # The cell's scalars travel with the curve, so the figure need not join
        # it to the summary.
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


# --- Stage 2b primary: the HLS grid-bootstrap confidence set ---

def _hls_cell_seed(threshold_variable: str, outcome: str, specification: str,
                   seed: int) -> int:
    """Derive a per-cell seed from the cell and the run seed.

    The seed is recorded on the row, so one cell can be reproduced without
    the other eleven.

    Parameters
    ----------
    threshold_variable : str
        Threshold candidate key.
    outcome : str
        Outcome name.
    specification : str
        Specification name.
    seed : int
        Run seed.

    Returns
    -------
    int
        The first 32 bits of the SHA-256 of the four values.
    """
    key = f"{threshold_variable}|{outcome}|{specification}|{seed}"
    return int(hashlib.sha256(key.encode()).hexdigest()[:8], 16)


def _hls_set_for_cell(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, grid: np.ndarray,
    sse_seq: np.ndarray, tau_hat: float, threshold_variable: str, outcome: str,
    specification: str, seed: int, b: int = sq2_hls.HLS_B_PRIMARY,
) -> dict[str, Any]:
    """Compute one cell's HLS set, or a failure record that says why not.

    A failure disables the HLS set only. The mandatory points are read from
    the sq2_hls Part B artefact, so a missing artefact fails the set
    instead of rebuilding the grid silently.

    Parameters
    ----------
    y : numpy.ndarray
        Outcome.
    q : numpy.ndarray
        Threshold variable.
    X : numpy.ndarray
        Control block.
    grid : numpy.ndarray
        Stage 2 candidate grid.
    sse_seq : numpy.ndarray
        SSE per candidate.
    tau_hat : float
        Estimated threshold.
    threshold_variable : str
        Threshold candidate key.
    outcome : str
        Outcome name.
    specification : str
        Specification name.
    seed : int
        Run seed; the cell seed is derived from it.
    b : int, default sq2_hls.HLS_B_PRIMARY
        Bootstrap replicates per grid point.

    Returns
    -------
    dict
        Output of sq2_hls.hls_confidence_set or a failure record, with the
        cell seed and sse_ratio_tilde_over_hat.
    """
    cell_seed = _hls_cell_seed(threshold_variable, outcome, specification, seed)
    try:
        mandatory = sq2_hls.load_mandatory_points(
            RUN_ROOT, threshold_variable, outcome, specification)
        out = sq2_hls.hls_confidence_set(
            y, q, X, grid, sse_seq, tau_hat, mandatory, MIN_REGIME_FRAC,
            seed=cell_seed, b=b)
    # The failures sq2_hls raises on purpose (ValueError, a missing points
    # artefact) and numerical ones are recorded; a programming error raises.
    except (ValueError, OSError, np.linalg.LinAlgError, FloatingPointError,
            ZeroDivisionError) as exc:
        out = {"ok": False, "failure_reason": f"{type(exc).__name__}: {exc}",
               "bandwidth_a": float("nan"), "xi_hat": float("nan"),
               "gamma_tilde": float("nan"), "G": 0, "B": int(b),
               "grid_rows": [], **sq2_hls._empty_set_fields()}
    out["seed"] = cell_seed
    # SSE at gamma_tilde over SSE at tau_hat, both from the stage 2 profile,
    # because the CLSE minimises a different objective.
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
    """Return the fixed sentence that describes a cell's Hansen LR set.

    The wording is decided here once: a set covering the full support says
    the threshold is not localised; a disconnected set names its component
    count and calls the outer bounds an envelope; a connected set is still
    described as a set.

    Parameters
    ----------
    r : dict
        The cell's row.

    Returns
    -------
    str
        The sentence, or the reason the set is not available.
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
    """Print one line per cell: hull, measure, components and grid contact.

    The measure and the component count stand beside the hull, because a
    hull alone would read as an interval.

    Parameters
    ----------
    hls_set : pandas.DataFrame
        Output of `build_hls_set_table`.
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
    """Build the HLS set table, one row per cell, beside the Hansen set.

    Parameters
    ----------
    all_rows : list of dict
        The cells from `run_h3_analysis`.

    Returns
    -------
    pandas.DataFrame
        One row per cell.

    Notes
    -----
    hls_set_low and hls_set_high are the outer hull of the accepted gamma;
    with more than one component some gamma between them was rejected.
    hls_set_width_pp is the measure of the accepted region, the sum of the
    component widths. The components themselves are in
    threshold_h3_hls_grid.csv. The bandwidth is bandwidth_a alone
    (algorithm document, A.3).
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
            # Survivors the union counts once, so that
            # G = n_reference + n_survivors - mandatory_points_coincident exactly.
            "mandatory_points_coincident": h.get("mandatory_points_coincident", 0),
            # The Hansen comparison (algorithm document, A.9), nonpar=1 only;
            # NaN and a reason where it failed.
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
    """Build the HLS grid table, one row per cell and bootstrap grid point.

    The set's components can be derived from this table.

    Parameters
    ----------
    all_rows : list of dict
        The cells from `run_h3_analysis`.

    Returns
    -------
    pandas.DataFrame
        One row per cell and grid point.
    """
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
    """Format dropped mandatory points as a semicolon-separated list.

    The list should always be empty, because a point from the cell's own
    profile within the admissible support cannot be dropped (algorithm
    document, A.6); it is kept as a guard.

    Parameters
    ----------
    dropped : object
        Iterable of points, or None.

    Returns
    -------
    str
        The points; an empty string when there are none.
    """
    if dropped is None:
        return ""
    try:
        return ";".join(f"{float(g):.6g}" for g in dropped)
    except TypeError:
        return str(dropped)


def build_h3_summary(all_rows: list[dict[str, Any]], mode: str, n_boot: int,
                     seed: int) -> pd.DataFrame:
    """Build the summary table, one row per cell, in stage order.

    The fitted-value discontinuity gets no p-value, standard error,
    interval or significance flag; adding one would be a change of method.
    Full-precision values come with readable companions in percent,
    percentage points and per 0.1 pp of FIAR.

    Parameters
    ----------
    all_rows : list of dict
        The twelve cells from `run_h3_analysis`.
    mode : str
        "final" or "smoke"; valid_for_inference only in final mode.
    n_boot : int
        Bootstrap replicates, recorded on each row.
    seed : int
        Random seed, recorded on each row.

    Returns
    -------
    pandas.DataFrame
        One row per cell.
    """
    rows: list[dict[str, Any]] = []
    for r in all_rows:
        outcome = r["outcome"]
        nan = float("nan")
        row = {
            # The cell's identity first, because every other column depends
            # on it.
            "threshold_variable": r.get("threshold_variable", "FIAR"),
            "threshold_variable_column": r.get("threshold_variable_column", ""),
            "specification": r.get("specification", SPEC_BIVARIATE),
            "control_cols": r.get("control_cols", "(none)"),
            "n_controls": r.get("n_controls", 0),
            "primary_specification": r.get("primary_specification", False),
            "is_thesis_primary_cell": r.get("is_thesis_primary_cell", False),
            # Stem of this cell's panel, LR profile and residual diagnostics.
            "intermediates_stem": r.get("intermediates_stem", ""),
            "outcome": outcome,
            "outcome_label": r["outcome_label"],
            "sample_definition": r["sample_definition"],
            "realised_estimand": r.get("realised_estimand", ""),
            "n_tracts": r["n_tracts"],
            # Sample-audit counts: the rows entering drop_incomplete and the
            # full-exit tracts (CER = 1) in the estimation sample, the only
            # machine-readable record of what sample_definition states.
            "n_before_completeness_filter": r.get("n_before_completeness_filter", 0),
            "n_full_exit_retained": r.get("n_full_exit_retained", 0),
            # Descriptive only; counties define no H3 covariance.
            "n_counties": r.get("n_counties", 0),
            "analysis_unit": ANALYSIS_UNIT,
            "regression_weighting": REGRESSION_WEIGHTING,
            "dependence_assumption": DEPENDENCE_ASSUMPTION,
            "heteroskedasticity": HETEROSKEDASTICITY,
            # --- STAGE 1: threshold existence -----------------------------
            "existence_p_raw": r.get("existence_p_raw", nan),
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
            # Outer bounds; when tau_ci_disconnected is True some gamma between
            # them was rejected.
            "tau_ci_low": r.get("tau_ci_low", nan),
            "tau_ci_high": r.get("tau_ci_high", nan),
            "tau_ci_low_pct": fiar_ratio_to_pct(r.get("tau_ci_low", nan)),
            "tau_ci_high_pct": fiar_ratio_to_pct(r.get("tau_ci_high", nan)),
            "tau_ci_n_candidates": r.get("tau_ci_n_candidates", 0),
            "tau_ci_n_accepted": r.get("tau_ci_n_accepted", 0),
            "tau_ci_n_components": r.get("tau_ci_n_components", 0),
            "tau_ci_components": r.get("tau_ci_components", ""),
            "tau_ci_disconnected": r.get("tau_ci_disconnected", False),
            # True when every candidate was accepted, so the threshold is not
            # localised.
            "tau_ci_covers_full_support": r.get("tau_ci_covers_full_support", False),
            "eta_hat_sq": r.get("eta_hat_sq", nan),
            "lr_critical_value": r.get("lr_critical_value", LR_CRITICAL_VALUE),
            # Hansen's nonpar=2 kernel bandwidth: degenerate in the bivariate
            # cells, larger in the controlled cells.
            "eta_diagnostic_nonpar2_bandwidth": r.get(
                "eta_diagnostic_nonpar2_bandwidth", nan),
            # Whether the primary stage 2b set exists for this cell.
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
            # The Hansen set, described as a set.
            "tau_ci_is_set_not_interval": True,
            "tau_ci_readout": _describe_tau_ci(r),
            # --- support / identification diagnostics ---------------------
            "n_below": r.get("n_below", 0),
            "n_above": r.get("n_above", 0),
            "n_grid_candidates": r.get("n_grid_candidates", 0),
            "n_grid_candidates_existence": r.get("n_grid_candidates_existence", 0),
            # Separates an INSUFFICIENT verdict from a failed fit and one from
            # weak identification.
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
            # --- STAGE 4A: second component of the IUT -------------------
            "beta_above_se": r.get("beta_above_se", nan),
            "beta_above_z": r.get("beta_above_z", nan),
            "beta_above_p_one_sided": r.get("beta_above_p_one_sided", nan),
            "beta_above_supported": r.get("beta_above_supported", False),
            "slope_hypothesis_components": r.get("slope_hypothesis_components", ""),
            # --- STAGE 4B: the jump test and its caveat ------------------
            "level_jump_se_jumpspec": r.get("level_jump_se_jumpspec", nan),
            "level_jump_z_jumpspec": r.get("level_jump_z_jumpspec", nan),
            "level_jump_p_one_sided_jumpspec": r.get(
                "level_jump_p_one_sided_jumpspec", nan),
            "level_jump_pp": outcome_ratio_to_pp(
                r.get("estimated_level_discontinuity", nan)),
            "outcome_sd": r.get("outcome_sd", nan),
            "level_jump_note": r.get("level_jump_note", LEVEL_JUMP_NOTE),
            # --- weak-identification flags ---------------------------------
            #     They show why a cell's verdict was downgraded.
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
    """Return the overall H3 sentence, built from the verdicts only.

    Parameters
    ----------
    results : dict
        The thesis-primary cell per outcome.

    Returns
    -------
    str
        The sentence; the level shift is not mentioned.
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
    """Print the twelve-cell verdict table and the jump-test table.

    A star marks the thesis-primary cell of each outcome; the other lines
    are comparisons.

    Parameters
    ----------
    summary : pandas.DataFrame
        Output of `build_h3_summary`.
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


def print_h3_summary(results: dict[str, dict[str, Any]], q_col: str, mode: str,
                     n_boot: int) -> None:
    """Print the primary H3 console report in stage order.

    The report reads stored statistics and recomputes nothing. Stage 2
    prints the Hansen LR comparison (tau_ci_*); `_report_hls_sets` prints
    the HLS set. Stage 4A prints the delta_beta test only; the beta_above
    test reaches the reader through the summary table and the verdict.

    Parameters
    ----------
    results : dict
        The thesis-primary cell per outcome.
    q_col : str
        Threshold variable column, named in the design section.
    mode : str
        "final" or "smoke"; smoke output is marked invalid for inference.
    n_boot : int
        Not read.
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
    """Format a FIAR ratio as a percentage for the H3 report.

    Parameters
    ----------
    x : float
        FIAR ratio.

    Returns
    -------
    str
        The percentage, or "n/a" when `x` is not finite.
    """
    return f"{fiar_ratio_to_pct(x):.3f}%" if np.isfinite(x) else "   n/a"


def _report_pp(x: float) -> str:
    """Format an outcome ratio as signed percentage points for the report.

    Parameters
    ----------
    x : float
        Outcome ratio.

    Returns
    -------
    str
        The signed percentage points, or "n/a" when `x` is not finite.
    """
    return f"{outcome_ratio_to_pp(x):+.3f}" if np.isfinite(x) else "   n/a"


def _report_h3_design(q_col: str) -> None:
    """Print section 0 of the report, the design behind its numbers.

    Parameters
    ----------
    q_col : str
        Threshold variable column.
    """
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
    """Print section 1 of the report, threshold existence.

    Parameters
    ----------
    results : dict
        The thesis-primary cell per outcome.
    """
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
    """Print section 2 of the report, tau_hat and the Hansen LR set.

    Parameters
    ----------
    results : dict
        The thesis-primary cell per outcome.
    """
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
            # Only stage 2b failed; everything else about this outcome stands.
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
    """Print section 3 of the report, the two fitted regime equations.

    Parameters
    ----------
    results : dict
        The thesis-primary cell per outcome.
    """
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
    """Print section 4A of the report, the delta_beta test.

    Parameters
    ----------
    results : dict
        The thesis-primary cell per outcome.
    """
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
    """Print section 4B of the report, the fitted values at tau_hat.

    Parameters
    ----------
    results : dict
        The thesis-primary cell per outcome.
    """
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
    """Print section 5 of the report, the verdicts and the overall sentence.

    Parameters
    ----------
    results : dict
        The thesis-primary cell per outcome.
    """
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
    """Write the run's reproducibility manifest as JSON (Section 16).

    core_io.stage_manifest builds it, so every stage's manifest has the
    same shape.

    Parameters
    ----------
    manifest_path : str
        Path of the manifest.
    base_dir : str
        Repository root.
    inputs : dict of {str : str}
        Declared inputs, relative path to absolute path; existing files
        are hashed.
    config : dict
        Run configuration.
    outputs : list of str
        Files the run wrote.
    runtime_s : float
        Runtime in seconds.
    warnings : list of str
        Estimation failures to record.
    git : dict
        Git state from core_io.require_clean_working_tree.
    stale : list of dict
        Inputs whose staleness check was overridden.
    declared : list of dict
        Declared inputs from core_io.validate_inputs.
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
                [p for p in inputs.values() if os.path.exists(p)]),
            "config": config,
        },
    )
    core_io.write_manifest(manifest_path, manifest, base_dir)


def stage_inputs(base_dir: str, run_root: "str | None" = None) -> list[core_io.StageInput]:
    """Declare the files this stage reads, their producers and their sources.

    Parameters
    ----------
    base_dir : str
        Repository root.
    run_root : str or None, optional
        The run's data root; `base_dir` when None.

    Returns
    -------
    list of core_io.StageInput
        One entry per input; depends_on names the files the staleness
        guard compares against.

    Notes
    -----
    The NFIP file and 07b's unit files are the run's own. In a pass the
    baseline fiar_tract and acs_analysis files and the income-tercile cut
    file come from the primary tree, without depends_on, because the pass
    neither rebuilds them nor dates them against its own NFIP extract.
    """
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
        # The two Census files of the Connecticut mapping, required: without
        # them every Connecticut join fails.
        core_io.StageInput(
            path=os.path.join(raw, CROSSWALK_FILENAME),
            produced_by=("a manual Census download — tab20_tract20_tract10_natl.txt, "
                         "the 2020<->2010 tract relationship file")),
        core_io.StageInput(
            path=os.path.join(raw, CT_RELATIONSHIP_FILENAME),
            produced_by=("a manual Census download — acs22_cousub22_tract22_st09.txt, "
                         "the 2022 Connecticut relationship file")),
        # 07b's unit files and sq2_hls's mandatory points, from the run's own
        # tree. The points are optional, because only stage 2b in final mode
        # reads them and a missing file fails the HLS set with a reason.
        *(core_io.StageInput(path=p, produced_by="07b_tract_units.py", depends_on=(nfip,))
          for p in unit_file_paths(run_root or base_dir)),
        core_io.StageInput(
            path=os.path.join(run_root or base_dir, sq2_hls.MANDATORY_POINTS_RELPATH),
            produced_by="sq2_hls.py (Part B)", optional=True),
    ]


def unit_file_paths(run_root: str) -> tuple[str, str]:
    """Return the paths of 07b's two unit files for the outcome pair.

    build_base_panel reads these files; stage_inputs declares them, and
    10d, 10e and sq2_hls record them from here.

    Parameters
    ----------
    run_root : str
        The run's data root.

    Returns
    -------
    tuple of str
        The tract_units path and the unit_panel path.
    """
    return (_UNITS.tract_units_path(run_root, OUTCOME_YEARS),
            _UNITS.unit_panel_path(run_root, OUTCOME_YEARS))


def manifest_inputs(inputs: list[core_io.StageInput], base_dir: str) -> dict[str, str]:
    """Map every declared input to its path, for the manifest.

    The staleness guard and the manifest use one list, so the manifest
    cannot record less than the stage declares.

    Parameters
    ----------
    inputs : list of core_io.StageInput
        The declared inputs.
    base_dir : str
        Repository root.

    Returns
    -------
    dict
        Project-relative path to path, in declaration order.
    """
    return {core_io.project_relative(i.path, base_dir): i.path for i in inputs}

# #####################################################################
# 9  CLI
# #####################################################################


def main(mode: str = "final", n_boot: int | None = None,
         allow_dirty: bool = False, force: bool = False) -> None:
    """Run the primary H3 analysis and write its tables and manifest.

    The function builds the analysis frame once, estimates the twelve
    cells, writes the summary, the two HLS tables, the per-cell
    intermediates and the manifest, and prints the H3 report.

    Parameters
    ----------
    mode : str, default "final"
        "final" writes results under output/tables/sq2/primary and
        intermediates under data/processed; "smoke" writes everything under
        data/processed/smoke, flagged not valid for inference.
    n_boot : int or None, optional
        Bootstrap replicates; FINAL_N_BOOT or SMOKE_N_BOOT when None.
    allow_dirty : bool, default False
        Run even though the git working tree is dirty.
    force : bool, default False
        Run even though a declared input is stale.

    Raises
    ------
    ValueError
        If `mode` is neither "smoke" nor "final".
    """
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    global _PROC_DIR  # noqa: PLW0603 - module state set once by main()
    if mode not in ("smoke", "final"):
        raise ValueError(f"mode must be 'smoke' or 'final', got {mode!r}")
    t0 = time.perf_counter()
    n_boot = n_boot if n_boot is not None else (SMOKE_N_BOOT if mode == "smoke" else FINAL_N_BOOT)

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)
    # Results and intermediates go to different directories under RUN_ROOT;
    # out_dir receives the per-cell intermediates.
    _dirs = resolve_out_dirs(mode, RUN_ROOT)
    out_dir, results_dir = _dirs["proc_dir"], _dirs["results_dir"]
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(results_dir, exist_ok=True)
    nfip_path = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME)
    _PROC_DIR = proc_dir

    # Outputs that match no commit cannot be reproduced, and a stale input
    # describes a sample that no longer exists; both are checked first.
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
    # The citable tables and the manifest go to results_dir.
    summary_path = os.path.join(results_dir, THRESHOLD_H3_SUMMARY_FILENAME)
    summary.to_csv(summary_path, index=False, lineterminator="\n")
    print(f"\nSaved {THRESHOLD_H3_SUMMARY_FILENAME} ({len(summary)} rows) to "
          f"{os.path.relpath(summary_path, base_dir)}")

    # The two HLS tables, written beside the summary so that its columns
    # stay frozen.
    hls_set = build_hls_set_table(all_rows)
    hls_set_path = os.path.join(results_dir, THRESHOLD_H3_HLS_SET_FILENAME)
    # The header comment defines the hull, the measure and the component count.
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

    # Every estimated cell wrote its intermediates, so each is declared; a
    # file the manifest does not name cannot be tied to the commit that made
    # it.
    _written = [r["intermediates_stem"] for r in all_rows if r.get("estimation_ok")]
    outputs = ([summary_path, hls_set_path, hls_grid_path]
               + [os.path.join(out_dir, t.format(stem=st))
                  for t in (THRESHOLD_H3_PANEL_TMPL, THRESHOLD_H3_LR_PROFILE_TMPL,
                            THRESHOLD_H3_RESID_DIAG_TMPL, THRESHOLD_H3_REGIME_VIF_TMPL)
                  for st in _written])
    config = {
        "mode": mode, "n_boot": n_boot, "seed": RANDOM_SEED, "spec": MODEL_SPECIFICATION,
        "weighting": WEIGHTING, "fiar_definition": "CBO", "q_col": q_col,
        "baseline_year": BASELINE_YEAR, "outcome_years": list(OUTCOME_YEARS),
        "admissibility_rule": ADMISSIBILITY_RULE, "min_regime_frac": MIN_REGIME_FRAC,
        "grid_max_points": GRID_MAX_POINTS, "controls": [], "alpha": H3_ALPHA,
    }
    # The manifest hashes exactly what stage_inputs declares.
    inputs = manifest_inputs(_stage_inputs, base_dir)
    # In a pass, compare its eligible units with the primary's.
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
    # main() sets a UTF-8 console: the glossary's tau-hat and arrow reach the
    # printed lines, and a redirected Windows console (cp1252) cannot encode them.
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
