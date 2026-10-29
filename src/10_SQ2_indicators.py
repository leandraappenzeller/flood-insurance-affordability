"""Compute the SQ2 coverage-erosion indicators CER, CDI, DII and CTU.

The stage measures the margins H2 concludes on, from Y0 = min(YEARS) to
Y1 = max(YEARS) (2023 to 2024 on the primary pass), per merged tract unit.
Around the six indicators it computes their distributions, the
extensive-versus-intensive dollar decomposition (overall and per income
tercile, the H8a input), the flood-zone contrast (the H8c input) with its
exploratory extensions, a county-cluster bootstrap, Moran's I, the income
split and levels, and a robustness grid. The stage states no verdict: H2
is decided in 10b_SQ2_robustness.py under docs/preregistration_sq2.md
Entry 5 (fixed before the null was computed), and H3 in 10_SQ2_threshold.py,
so no number produced here may be quoted as an H2 estimate.

Notes
-----
Run::

    python src/10_SQ2_indicators.py [--allow-dirty] [--force]

Run after 07b and 09. The stage refuses a dirty working tree unless
--allow-dirty and a stale input unless --force. In a pass, fiar_tract and
acs_analysis are read from the primary tree.

All six indicators read positive = adverse (DII_SIGN = +1, in sq2_core)::

    CER           extensive (count)       (P_Y0 - P_Y1) / P_Y0       H2a
    CDI           intensive (coverage)    (C_Y0 - C_Y1) / C_Y0       H2b
    DII_building  intensive (deductible)  (Db_Y1 - Db_Y0) / Db_Y0    H2c
    DII_contents  intensive (deductible)  (Dc_Y1 - Dc_Y0) / Dc_Y0
    DII_combined  intensive (deductible)  (Dk_Y1 - Dk_Y0) / Dk_Y0
    CTU           extensive (contents)    share_contents_Y0 - share_Y1

C is building plus contents coverage per policy; Dc is taken over contents
holders, and Dk adds their contents deductible to the building one.
DII_combined is confounded by contents take-up, so read it next to
DII_building, DII_contents and CTU. CTU is descriptive context, not a
fourth margin of H2; there is no aggregate H2 verdict and no multiplicity
correction.

Every change output runs on 07b's merged tract units. The tract-level path
(aggregate_year to build_panel, driven by _build_headline_panel) is not
dead code: it builds dyn_panel_tract.parquet for 11's levels and
dyn_income_levels_national.csv. Connecticut county and state
roll-ups carry 07's planning-region caveat. As in 07, there is no stable
property identifier, so year-on-year differences net out renewal double
counts only if timing is stable.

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

The fiar_tract file gives the canonical income-tercile cut; acs_analysis
feeds the income split. The 2020<->2010 relationship file supplies the area
weights.

Outputs:

data/processed/dyn_decomposition_tercile_national.csv
    Read by no stage; pinned by the regression baseline.
data/processed/dyn_deductible_dist_tract_national.csv
    Read by no stage (inspection file).
data/processed/dyn_distribution_tract_national.csv
    Read by no stage (inspection file).
data/processed/dyn_income_group_national.csv
    Read by no stage; pinned by the regression baseline.
data/processed/dyn_income_levels_national.csv
    Read by no stage; pinned by the regression baseline.
data/processed/dyn_indicators_tract_national.csv
    Read by no stage (inspection file).
data/processed/dyn_lowinc_cdi_bldgcont_national.csv
    Read by no stage (inspection file).
data/processed/dyn_lowinc_cdi_states_national.csv
    Read by no stage (inspection file).
data/processed/dyn_lowinc_cdi_summary_national.csv
    Read by no stage (inspection file).
data/processed/dyn_lowinc_cdi_tracts_national.csv
    Read by no stage (inspection file).
data/processed/dyn_panel_tract.parquet
    Read by 11, 11c.
data/processed/dyn_panel_unit.parquet
    Read by 11, 11c.
data/processed/dyn_panel_unit_zone.parquet
    Read by no stage; pinned by the regression baseline.
data/processed/dyn_robustness_grid_national.csv
    Read by no stage (inspection file).
data/processed/dyn_spatial_tract_national.csv
    Read by no stage (inspection file).
data/processed/dyn_zone_contrast_national.csv
    Read by no stage; pinned by the regression baseline.
output/tables/sq2/primary/sq2_indicators_manifest.json

dyn_panel_tract is the level panel (H4b-d, H6b-d) and dyn_panel_unit the
change panel (H5); dyn_decomposition_tercile and dyn_zone_contrast are the
H8a and H8c inputs. A file read by no stage is kept for inspection.

Log output/logs/sq2_indicators.log.
"""

# #####################################################################
# 1  IMPORTS AND CONFIGURATION
# #####################################################################

# --- IMPORTS ---
from __future__ import annotations

import argparse
import contextlib
import functools
import io
import os
import sys
import time
from typing import Any, cast

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import duckdb
import numpy as np
import pandas as pd

# Provenance layer: files, hashes, git, console. It knows nothing about SQ1,
# so importing it does not make SQ2 depend on SQ1.
import core_io
from config import (
    MIN_POLICIES_PER_TRACT,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
)

# YEARS comes from the run context, not from config, so a pass runs on its
# own pair. With FIA_PAIR unset it equals config.YEARS, values and list type,
# so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)
# Data and output root. It equals BASE_DIR unless FIA_PAIR is set; then
# data/processed, output/tables and output/logs move under the pass tree
# (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
# core_stats gives the canonical national income-tercile cut (step I3).
# core_geo holds the single Census-geography harmonisation, so this stage and
# 07_acs_nfip_match apply the same Connecticut rule.
import core_geo
import core_stats

# The deductible code -> USD table.
import nfip_universes

# 07b's tract_units map and unit panel carry every change output of this
# stage (see step B'). Loading it has no side effects.
_UNITS = core_io.load_sibling("07b_tract_units.py", "_tract_units_for_indicators")
# The SQ2 family core: the indicator vocabulary, the ratio-of-sums roll-up,
# the cluster bootstrap and the rank statistics. The module is imported as
# well, so every SQL site calls the in-force wrapper qualified as
# sq2_core.in_force_sql; tests/test_in_force_single_definition.py requires
# that spelling.
import sq2_core
from sq2_core import (
    DII_SIGN,
    INDICATOR_META,
    INDICATORS,
    PANEL_TRACT_KEY,
    SUM_COLS,
    average_ranks,
    holm_pvalues,
    indicators_from_component_sums,
    mwu_normal_approx,
    print_comparison,
    ratio_of_sums_indicators,
    rollup_cache,
    rollup_geo,
    rows_by_group,
    safe_ratio,
    state_county_bootstrap,
)

# Every in-force query goes through sq2_core.in_force_sql, the SQ2 family's
# wrapper around 07_acs_nfip_match.in_force_predicate. The wrapper checks the
# predicate against config, so a drifted definition raises instead of
# counting a different unit.

# --- CONFIGURATION (logged in the run header and file names) ---

# ----- Reporting level -----
GEO_LEVEL = "tract"      # {"tract","county","state","national"}; tract is the headline
# The stage is national only (50 states and DC).

# ----- Estimands -----
WEIGHTING      = "policy"   # primary; "equal" also reported
ROBUST_STAT    = "mean"     # primary; "median" and "trim10" also reported
# DII_SIGN (+1: a deductible increase reads positive) lives in sq2_core beside
# the formulas it signs. _validate_config() checks it and the manifest
# records it.
COVERAGE_SCOPE = "total"    # "total" = building+contents (headline); "building" = sensitivity
CONTENTS_CAP   = None       # None: 03's Filter 7 already caps contents at $100k

# ----- Sample definition (split sample) -----
MIN_POLICIES = MIN_POLICIES_PER_TRACT
PANEL_CER    = "baseline"   # >= MIN in Y0, Y1 may be 0 (captures exits)
PANEL_CDIDII = "both"       # balanced: >= MIN in both years (stable means)

# ----- Vintage -----
VINTAGE_MODE: str = "crosswalk"  # headline; {"stable","all"} are robustness modes
XWALK_WEIGHT = "area"       # "area" (relationship file); "hu" (NHGIS) is not wired

# ----- Inference -----
N_BOOT      = 2_000         # county-cluster bootstrap replicates
N_BOOT_GRID = 500           # cheaper bootstrap inside the robustness grid
N_PERM      = 999           # Moran's I permutations
RANDOM_SEED = 42            # np.random.default_rng(seed)

# --- PROVENANCE ---
ANALYSIS_NAME: str = ("SQ2 dynamic coverage-erosion indicators "
                      "(CER / CDI / DII / CTU), national")

# The log is opened in write mode, so a re-run replaces it.
LOG_PATH: str = os.path.join("output", "logs", "sq2_indicators.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "sq2", "primary",
                                 "sq2_indicators_manifest.json")


def _shared_input(proc_dir: str, name: str) -> str:
    """Return the path of a file this stage shares with the primary run.

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.
    name : str
        File name, e.g. a fiar_tract or acs_analysis file.

    Returns
    -------
    str
        The file under `proc_dir` on the primary pass; in a pass, the
        primary tree's copy, read-only through core_io.primary_input.
    """
    if core_io.run_context().is_primary:
        return os.path.join(proc_dir, name)
    return core_io.primary_input(PROCESSED_DATA_DIR + name)


#: The canonical income-tercile cut file: the primary run's baseline year in
#: every run, a pass included, so every run cuts on the same dollar bands.
CUT_FILE: str = core_io.FIAR_TRACT_FILENAME_TMPL.format(
    basis="B19013", year=min(core_io.primary_years()))


def stage_inputs(base_dir: str, run_root: str | None = None) -> list[core_io.StageInput]:
    """Declare the files this stage reads, their producers and their sources.

    The sources (depends_on) feed the staleness guard: an acs_analysis or
    fiar_tract file older than the NFIP parquet it was built from describes
    a sample that no longer exists.

    Parameters
    ----------
    base_dir : str
        Repository root; data/raw is read under it.
    run_root : str or None, optional
        Root of the run's data/processed; `base_dir` when None.

    Returns
    -------
    list of core_io.StageInput
        The declared inputs.

    Notes
    -----
    The NFIP file and the unit files are the run's own. In a pass,
    fiar_tract and acs_analysis are the primary tree's (`_shared_input`),
    declared without depends_on, and only the reference year's ACS is
    declared, because the pass has no ACS for its later year.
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
        # Required in every vintage mode: the CT rename is separate from the
        # 2010<->2020 vintage harmonisation and applies in all three.
        core_io.StageInput(
            path=os.path.join(raw, CT_RELATIONSHIP_FILENAME),
            produced_by=("a manual Census download — acs22_cousub22_tract22_st09.txt, "
                         "the 2022 Connecticut relationship file")),
    ]
    # The canonical income terciles come from the SQ1 tract file, through
    # core_stats.national_income_tercile_cuts. Optional, because step I3 falls
    # back to a local cut with a warning when it is absent; declared so that it
    # is recorded when read. In a pass the cut file (the primary baseline
    # year) and the reference-year fiar_tract differ; both are declared.
    for name in dict.fromkeys(
            (CUT_FILE, core_io.FIAR_TRACT_FILENAME_TMPL.format(basis="B19013", year=Y0))):
        inputs.append(core_io.StageInput(
            path=_shared_input(proc, name),
            produced_by="09_SQ1_national.py --income-basis B19013",
            depends_on=(nfip,) if primary else (),
            optional=True))
    for year in (YEARS if primary else [Y0]):
        inputs.append(core_io.StageInput(
            path=_shared_input(proc, core_io.ACS_ANALYSIS_FILENAME_TMPL.format(year=year)),
            produced_by="06_acs_filters_applied.py",
            optional=True))
    # The unit map and unit panel 07b writes. Required: every change output
    # of this stage is built on the units.
    pair = _UNITS.pair_label(YEARS)
    for tmpl in (_UNITS.TRACT_UNITS_TMPL, _UNITS.UNIT_PANEL_TMPL):
        inputs.append(core_io.StageInput(
            path=os.path.join(proc, tmpl.format(pair=pair)),
            produced_by="07b_tract_units.py", depends_on=(nfip,)))
    return inputs


# --- CONSTANTS ---
# Baseline and comparison years.
Y0: int = min(YEARS)
Y1: int = max(YEARS)

# Deductible codes map to dollars through nfip_universes.DEDUCTIBLE_USD, for
# both buildingDeductibleCode and contentsDeductibleCode (one code universe).
# "Buying down": when RR 2.0 raises premiums, a household can lower its
# premium by accepting a higher deductible. deductible_distribution() reports
# the share of policies at or above these levels each year, per variant
# (building, contents, combined); a threshold share isolates the shift into
# high deductibles, which the mean (DII) blurs with contents take-up.
# $5,000 is the first clearly high step; $10,000 (code 'A') is the highest
# deductible that occurs in this SFH dataset in 2023/2024. The larger codes
# (B/C/D/E, $15k-$50k) never appear here; why is not established, and this
# is no claim that they are ineligible for residential policies.
HIGH_DEDUCTIBLE_THRESHOLDS: list[float] = [5_000.0, 10_000.0]

NFIP_ANALYSIS_FILENAME = core_io.NFIP_ANALYSIS_FILENAME
CROSSWALK_FILENAME     = core_io.CROSSWALK_FILENAME
# Census 2022 Connecticut relationship file, the second input to the CT
# legacy-county -> planning-region tract rename (see core_geo).
CT_RELATIONSHIP_FILENAME = core_geo.CT_RELATIONSHIP_FILENAME
# ACS analysis file from 06: tract median_hh_income for the income split
# (step I3), keyed on the 2020-geography fips11, so it joins directly onto
# the panel's fips11_2020.
ACS_ANALYSIS_FILENAME_TMPL = core_io.ACS_ANALYSIS_FILENAME_TMPL

# Income split (step I3): policy-weighted national terciles of tract median
# household income (B19013), so each group holds about a third of baseline
# in-force policies rather than of tracts. Income is the FIAR denominator,
# so this descriptive cut probes the endogeneity caveat in 09_SQ1_national.py
# (income drives retention both through the ratio and directly).
INCOME_GROUPS: list[str] = ["low", "medium", "high"]

# US territory state FIPS: no ACS geography; dropped as in 07_acs_nfip_match.py.
TERRITORY_STATE_FIPS: set[str] = {"60", "66", "69", "72", "78"}

# SUM_COLS, the numeric columns that flow through crosswalk allocation and
# roll-up, is defined in sq2_core. ZONE_SUM_COLS below extends it.

# One extra sum column on the zone path only: the premium dollars per
# (tract, zone) cell, for the zone extension's mean-premium drift. It is not
# in SUM_COLS, so the tract panel and every indicator stay unchanged.
# policyCost is the project's premium variable throughout (hence FIAR); it
# has 0 NULL and 0 non-positive values in the 7,696,049 rows of
# nfip_sfh_analysis.parquet, so a plain SUM neither drops nor invents a dollar.
PREMIUM_COL: str = "policyCost"
ZONE_EXTRA_SUM_COLS: list[str] = ["premium_sum"]
ZONE_SUM_COLS: list[str] = SUM_COLS + ZONE_EXTRA_SUM_COLS

# INDICATOR_META (order, full names, meaning) and INDICATORS (the canonical
# order) are defined in sq2_core. For all six a positive value is adverse.

# Tolerance for the share_eroding tally. A tract whose indicator is a true
# zero can land at +-1e-16: DuckDB's multi-threaded SUM is non-associative,
# and the fractional crosswalk allocation carries that noise into the ratio.
# Counting it as eroding would be wrong and would flip from run to run. In
# the data every nonzero |value| is either <= 1e-15 (noise) or >= 1e-6 (a
# real change), so 1e-9 removes only the noise. Only share_eroding depends
# on it; means, percentiles and CIs move by < 1e-15.
EROSION_EPS: float = 1e-9


# #####################################################################
# 2  CONSOLE AND SHARED HELPERS
# #####################################################################

# --- CONSOLE FORMATTING ---
# One look for everything printed to the terminal. ASCII only, because
# Windows consoles default to cp1252.
CONSOLE_W = 92   # shared banner / rule width


@contextlib.contextmanager
def _quiet():
    """Swallow stdout for the duration of the block.

    It silences the per-year build log of the repeat panel builds (the
    building-only panel and the stable/all robustness panels), which re-run
    steps A-C. On an exception the captured output is replayed to stdout
    before the error propagates, so the diagnostic context is kept.

    Yields
    ------
    None
        Control to the block.
    """
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            yield
    except BaseException:
        print(buf.getvalue(), end="")   # stdout is restored here; surface the hidden log
        raise


def _banner(title: str, subtitle: str = "") -> None:
    """Print the top-level title block of the run header.

    Parameters
    ----------
    title : str
        Title line.
    subtitle : str, default ""
        Optional second line.
    """
    print("=" * CONSOLE_W)
    print(f"  {title}")
    if subtitle:
        print(f"  {subtitle}")
    print("=" * CONSOLE_W)


def _step(label: str, title: str, *notes: str) -> None:
    """Print a step header: a rule, "STEP <label> - <title>", then notes.

    Parameters
    ----------
    label : str
        Step number or label.
    title : str
        Step title.
    *notes : str
        Explanatory lines, printed indented.
    """
    print()
    print("-" * CONSOLE_W)
    print(f"  STEP {label} - {title}")
    print("-" * CONSOLE_W)
    for note in notes:
        print(f"    {note}")


def _skip(label: str, title: str, reason: str) -> None:
    """Print a notice that an optional step did not run.

    Parameters
    ----------
    label : str
        Step number or label.
    title : str
        Step title.
    reason : str
        Why the step was skipped.
    """
    print()
    print("-" * CONSOLE_W)
    print(f"  STEP {label} - {title}   [SKIPPED]")
    print(f"    reason: {reason}")
    print("-" * CONSOLE_W)


def _indicator_table(values: dict[str, float],
                     ci: dict[str, tuple[float, float]] | None = None,
                     show_meaning: bool = True, indent: str = "    ") -> None:
    """Print the six indicators as one aligned table.

    Parameters
    ----------
    values : dict
        Indicator code -> value.
    ci : dict or None, optional
        Indicator code -> (low, high) 95% CI; when given, a CI column and a
        flag for a CI that excludes 0 are added.
    show_meaning : bool, default True
        Whether to add the full name and what a positive value means.
    indent : str, default "    "
        Prefix of every printed line.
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
    """Print a results DataFrame with all columns, indented under its step.

    Parameters
    ----------
    df : pandas.DataFrame
        Frame to print; NaN prints blank.
    cols : list of str or None, optional
        Column subset; all columns when None.
    indent : str, default "    "
        Prefix of every printed line.
    floats : int, default 4
        Decimals for float columns.
    """
    show = df[cols] if cols is not None else df
    def fmt(x: float) -> str:
        return f"{x:.{floats}f}"
    with pd.option_context("display.max_columns", None, "display.width", 1000):
        text = show.to_string(index=False, na_rep="", float_format=fmt)
    for ln in text.splitlines():
        print(indent + ln)


def _round_p_y0(df: pd.DataFrame) -> pd.DataFrame:
    """Return a display copy with P_y0 rounded to whole policies.

    P_y0 is fractional because the 2010->2020 crosswalk splits a tract's
    policies across target tracts by weight. The rounding applies to the
    printed table only; the CSV frames keep full precision.

    Parameters
    ----------
    df : pandas.DataFrame
        Results frame, possibly with a P_y0 column.

    Returns
    -------
    pandas.DataFrame
        A copy with P_y0 as nullable Int64, or `df` itself when it has no
        P_y0 column.
    """
    if "P_y0" not in df.columns:
        return df
    out = df.copy()
    out["P_y0"] = out["P_y0"].round().astype("Int64")
    return out


def _deductible_case_sql(code_col: str) -> str:
    """Build a DuckDB CASE expression that maps a deductible code to dollars.

    Parameters
    ----------
    code_col : str
        Deductible code column.

    Returns
    -------
    str
        CASE expression over nfip_universes.DEDUCTIBLE_USD. A code not in
        the map, and NULL, yields NULL, so SUM and AVG ignore it; this
        covers the 283 contents holders with a NULL contents code and the
        10,524 NULL building codes.
    """
    whens = " ".join(
        f"WHEN '{code}' THEN {amount}"
        for code, amount in nfip_universes.DEDUCTIBLE_USD.items()
    )
    return f"CASE CAST({code_col} AS VARCHAR) {whens} ELSE NULL END"


def _coverage_expr(cov_scope: str, contents_cap: float | None) -> str:
    """Return the SQL expression for per-policy coverage under a scope.

    Parameters
    ----------
    cov_scope : str
        "total" (building plus contents), "building", or "contents". The
        last is internal to the building-versus-contents split and is not
        a valid COVERAGE_SCOPE.
    contents_cap : float or None
        Cap on contents coverage; None for no cap. "contents" is capped
        like the contents leg of "total", so the two decompose exactly.

    Returns
    -------
    str
        The SQL expression.

    Raises
    ------
    ValueError
        If `cov_scope` is not one of the three scopes.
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
    """Return the symmetric proportion-trimmed mean of the finite values.

    Parameters
    ----------
    a : numpy.ndarray
        Values; non-finite entries are dropped.
    prop : float, default 0.10
        Share trimmed from each tail.

    Returns
    -------
    float
        Trimmed mean; NaN when no finite value remains.
    """
    a = np.sort(a[np.isfinite(a)])
    n = len(a)
    k = int(np.floor(n * prop))
    core = a[k:n - k] if n - 2 * k > 0 else a
    return float(np.mean(core)) if len(core) else float("nan")


def _weighted_quantiles(values: np.ndarray, weights: np.ndarray,
                        qs: list[float]) -> np.ndarray:
    """Return weighted quantiles by cumulative-weight interpolation.

    Parameters
    ----------
    values : numpy.ndarray
        Values, e.g. tract median household income.
    weights : numpy.ndarray
        Weights, e.g. baseline in-force policies.
    qs : list of float
        Quantile levels as fractions in [0, 1]: 0.5 is the median, not 50.

    Returns
    -------
    numpy.ndarray
        One value per level; all NaN when no valid entry remains.

    Notes
    -----
    core_stats.weighted_quantiles, which every other caller uses, takes
    percent. Passing 50 here does not raise: np.interp clamps above its
    grid and returns the maximum. Entries with a non-finite value or weight
    or a non-positive weight are dropped.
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
    # Midpoint cumulative weight per observation -> weighted-quantile positions.
    pos = (cum - 0.5 * w) / cum[-1]
    return np.interp(np.asarray(qs, dtype=float), pos, v)


def _summ_stat(a: np.ndarray, stat: str) -> float:
    """Return a central-tendency summary of a tract-level indicator.

    Parameters
    ----------
    a : numpy.ndarray
        Indicator values; non-finite entries are dropped.
    stat : str
        "mean", "median" or "trim10" (10% trimmed mean).

    Returns
    -------
    float
        The summary; NaN when no finite value remains.

    Raises
    ------
    ValueError
        If `stat` is not one of the three statistics.
    """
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
    """Register the analysis parquet once per connection as the view `nfip`.

    Every query then reads FROM nfip instead of interpolating the path, so
    a path with a single quote cannot break a query. DDL takes no bound
    parameter in DuckDB, so the path is escaped here. The call is
    idempotent (CREATE VIEW IF NOT EXISTS).

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open connection.
    nfip_path : str
        Path of the NFIP analysis parquet.
    """
    esc = nfip_path.replace("'", "''")
    con.execute(f"CREATE VIEW IF NOT EXISTS nfip AS SELECT * FROM read_parquet('{esc}')")


# #####################################################################
# 3  FLOOD ZONE DEFINITION
# #####################################################################

# --- FLOOD ZONE: the SFHA definition (docs/decisions_sq4.md) ---
# SFHA is defined on ratedFloodZone, the zone the policy was rated in:
#   SFHA      zone code starting 'A' or 'V'
#   non_SFHA  every other non-NULL code (only B, C, D, X occur)
#
# 02_nfip_quality_check.py and 10_SQ2_threshold.py's sfha_share apply the
# same rule, so H8c's split and the threshold control are one variable.
#
# ratedFloodZone has no NULL in the analysis file (0 of 7,696,049).
# floodZoneCurrent is 19.62% NULL among in-force 2023 policies and 26.99%
# among in-force 2024 policies; missingness that differs by year would put a
# spurious movement into a year-over-year indicator.
#
# A NULL zone would fall into the ELSE branch and count as non-SFHA, so the
# CASE expression is used only after assert_no_null_zone() for that year.
ZONE_COL: str = "ratedFloodZone"
ZONE_SFHA: str = "SFHA"
ZONE_NON_SFHA: str = "non_SFHA"
ZONES: list[str] = [ZONE_SFHA, ZONE_NON_SFHA]
# Composite panel key "<11-digit tract><SEP><zone>". The tract stays first,
# so county_fips = key[:5] and state_fips = key[:2] still work and the zone
# panel can reuse build_panel and sample_mask.
ZONE_KEY_SEP: str = "|"

# ----- Zone extensions (E1 and E3), exploratory -----
# Two cell floors are reported. The pipeline floor is primary, because only
# at it do the E1 tercile rows sum to the H8c row. The floor-1 variant
# exists because the pipeline floor is severe at cell level: only 33% of
# SFHA cells (14,009 / 41,821) and 23% of non-SFHA cells (14,267 / 60,947)
# clear it.
FLOOR_PIPELINE: str = "pipeline"
FLOOR_ONE: str = "floor1"
MIN_POLICIES_FLOOR_ONE: int = 1
ZONE_FLOORS: list[tuple[str, int]] = [(FLOOR_PIPELINE, MIN_POLICIES),
                                      (FLOOR_ONE, MIN_POLICIES_FLOOR_ONE)]

# Tercile cut bases. Canonical is primary: the same dollar bands as H8a and
# H9, so the E1 matrix reads beside them. Zone-internal recuts the terciles
# inside each zone and checks cut placement only: each zone then holds a
# third of its own policies per tercile, so it cannot answer the
# composition question.
TERCILE_BASIS_CANONICAL: str = "canonical"
TERCILE_BASIS_ZONE_INTERNAL: str = "zone_internal"

E3_CAVEAT: str = (
    "aggregate drift confounds price and composition; a continuing-policy drift "
    "would require policy-level factory work and is noted as a possible later "
    "extension.")


def zone_expr_sql(col: str = ZONE_COL) -> str:
    """Return the SFHA CASE expression, the one SQL definition of the split.

    Parameters
    ----------
    col : str, default ZONE_COL
        Flood-zone column.

    Returns
    -------
    str
        SQL CASE that maps an A or V zone to ZONE_SFHA and everything else
        to ZONE_NON_SFHA.
    """
    return (f"CASE WHEN {col} LIKE 'A%' OR {col} LIKE 'V%' "
            f"THEN '{ZONE_SFHA}' ELSE '{ZONE_NON_SFHA}' END")


def assert_no_null_zone(con: duckdb.DuckDBPyConnection, year: int,
                        in_force_sql: str) -> int:
    """Check that no in-force policy of a year has a NULL flood zone.

    The CASE expression maps NULL to non_SFHA, so a NULL would inflate the
    non-SFHA group unseen and bias the H8c contrast. The data have 0 of
    2,497,756 (2023) and 0 of 2,463,139 (2024); a NULL needs an explicit
    third category, not a default branch.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Connection with the `nfip` view.
    year : int
        Year named in the error message.
    in_force_sql : str
        The predicate the caller aggregates under, passed in so the check
        covers the same universe; tests/test_in_force_single_definition.py
        counts this module's in-force call sites.

    Returns
    -------
    int
        The NULL count, always 0.

    Raises
    ------
    ValueError
        If any in-force policy has a NULL zone.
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


# #####################################################################
# 4  THE TRACT AND UNIT PANELS (STEP A, B, B', C)
# #####################################################################

# --- STEP A: per-year tract aggregates ---

def aggregate_year(
    con: duckdb.DuckDBPyConnection,
    nfip_path: str,
    year: int,
    cov_scope: str,
    contents_cap: float | None,
    by_zone: bool = False,
) -> pd.DataFrame:
    """Aggregate the policies in force in one year to census tracts (step A).

    One DuckDB pass emits the extensive counts and the coverage and
    deductible sums that the ratio-of-sums roll-up needs.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open connection.
    nfip_path : str
        Path of the NFIP analysis parquet.
    year : int
        Year whose in-force policies are aggregated.
    cov_scope : str
        Coverage scope passed to `_coverage_expr`.
    contents_cap : float or None
        Contents coverage cap; None for no cap.
    by_zone : bool, default False
        Whether to add the SFHA/non-SFHA dimension: one row per (tract,
        zone), plus premium_sum (ZONE_EXTRA_SUM_COLS).

    Returns
    -------
    pandas.DataFrame
        One row per raw census tract (or tract and zone) with fips11,
        state_fips, SUM_COLS, share_contents and year.

    Notes
    -----
    "In force in year Y" is defined by 07_acs_nfip_match.in_force_predicate,
    reached through the checked sq2_core wrapper; see 07 for the modes.
    Deductible means use non-NULL code counts (n_ded_b, n_ded_c) as
    denominators, so a NULL code is ignored. A contents holder with a NULL
    contents code enters ded_k_sum with 0 for contents. The zone split uses
    the same primitives and predicate as the tract path, so the two cannot
    differ in what a policy count or a sum means.
    """
    _ensure_nfip_view(con, nfip_path)
    cov_expr = _coverage_expr(cov_scope, contents_cap)
    ded_b = _deductible_case_sql("buildingDeductibleCode")
    ded_c = _deductible_case_sql("contentsDeductibleCode")
    has_c = "totalContentsInsuranceCoverage > 0"

    # Derived once and reused, so the NULL-zone check covers exactly the
    # universe this query aggregates.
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

    # Normalise the tract key: strip any decimal suffix, zero-pad to 11.
    df["fips11"]     = df["fips11_raw"].astype(str).str.split(".").str[0].str.zfill(11)
    df["state_fips"] = df["fips11"].str[:2]
    df["share_contents"] = df["n_contents"] / df["n_policies"]
    unit = "tract x zone cells" if by_zone else "tracts"
    print(f"  Year {year} [{cov_scope}]: {len(df):,} {unit}, "
          f"{int(df['n_policies'].sum()):,} in-force policies, "
          f"{int(df['n_contents'].sum()):,} with contents")
    return df


# --- STEP B: 2010->2020 crosswalk harmonisation ---

@functools.cache
def _load_crosswalk(crosswalk_path: str) -> tuple[pd.DataFrame, frozenset[str], frozenset[str]]:
    """Parse the Census 2020<->2010 tract relationship file once per path.

    The cache spares the repeated reads of the 18 MB file by
    crosswalk_harmonize (several panels times two years per run).

    Parameters
    ----------
    crosswalk_path : str
        Path of the relationship file.

    Returns
    -------
    rel : pandas.DataFrame
        GEOID_TRACT_10, GEOID_TRACT_20 and AREALAND_PART. The frame is
        shared between calls, so treat it as read-only.
    geoid_20 : frozenset of str
        The 2020 tract GEOIDs.
    geoid_10 : frozenset of str
        The 2010 tract GEOIDs.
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
    """Harmonise every tract's fips11 to 2020 tract geography (step B).

    Parameters
    ----------
    df_year : pandas.DataFrame
        One year's per-tract sums from `aggregate_year`.
    crosswalk_path : str
        Path of the 2020<->2010 relationship file.
    xwalk_weight : str
        "area"; "hu" raises NotImplementedError.
    vintage_mode : str
        "crosswalk" allocates split tracts (headline), "stable" keeps direct
        tracts only, "all" keeps the raw GEOIDs unharmonised.
    sum_cols : list of str or None, optional
        Columns allocated; SUM_COLS when None. The zone path passes
        ZONE_SUM_COLS to carry premium_sum.
    ct_relationship_path : str or None, optional
        CT relationship file; when None, the file beside `crosswalk_path`.
        A parameter so that tests can point it at a fixture.

    Returns
    -------
    out : pandas.DataFrame
        Rows keyed by fips11_2020, with an xwalk_type column.
    counts : dict
        Class counts (direct, split, merge, unmatched, dropped).

    Raises
    ------
    NotImplementedError
        If `xwalk_weight` is "hu".
    ValueError
        If `xwalk_weight` is neither "area" nor "hu".

    Notes
    -----
    A direct code is already a 2020 tract and keeps weight 1. A split code
    is a retired 2010 code whose sums are allocated across its 2020
    successors by w_j = AREALAND_PART / sum(AREALAND_PART). A merge arises
    when several codes allocate onto one 2020 key. Unmatched codes are
    dropped. Splits and merges nest within counties, so county roll-ups and
    the county-cluster bootstrap are unaffected.

    Every assigned key also passes through core_geo.harmonize_ct_tracts,
    which renames a legacy CT GEOID to its planning-region GEOID: a pure key
    substitution that never changes what a row holds. It applies in all
    three vintage modes, because the CT rename is a separate question from
    the vintage harmonisation those modes bound.
    """
    if ct_relationship_path is None:
        ct_relationship_path = os.path.join(
            os.path.dirname(crosswalk_path), CT_RELATIONSHIP_FILENAME)

    ct_available = bool(ct_relationship_path) and os.path.exists(ct_relationship_path)

    def _ct(series):
        """Rename legacy CT tract GEOIDs; every non-CT value passes through.

        A missing relationship file returns the series untouched. A real
        run cannot get here without it, because stage_inputs() declares it
        required; the tolerance lets crosswalk unit tests run without it.
        """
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
        out[PANEL_TRACT_KEY] = _ct(out["fips11"])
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
    direct[PANEL_TRACT_KEY] = _ct(direct["fips11"])
    direct["xwalk_type"]  = "direct"

    counts = {
        "direct":    int(is_direct.sum()),
        "split":     int(is_split.sum()),
        "unmatched": int(is_unmatched.sum()),
    }

    if vintage_mode == "stable":
        _print_xwalk_block(year, vintage_mode, {**counts, "merge": 0,
                            "dropped": counts["split"] + counts["unmatched"]})
        return direct[[PANEL_TRACT_KEY, "state_fips", "share_contents", "year",
                       "xwalk_type"] + cols].reset_index(drop=True), counts

    # --- split tracts: allocate across 2020 successors by area weight ---
    allocated_frames = [direct[[PANEL_TRACT_KEY, "year", "xwalk_type"] + cols]]
    split = df_year[is_split].copy()
    if len(split):
        sub = rel[rel["GEOID_TRACT_10"].isin(set(split["fips11"]))].copy()
        sub["w"] = sub.groupby("GEOID_TRACT_10")["AREALAND_PART"].transform(
            lambda x: x / x.sum() if x.sum() > 0 else 1.0 / len(x)
        )
        # Drop zero-weight successors (no land area while siblings have some):
        # they would become all-zero phantom tracts. Totals are conserved, and
        # the equal-weight fallback above keeps w > 0 for all-zero-area sets.
        sub = sub[sub["w"] > 0]
        merged = split.merge(
            sub[["GEOID_TRACT_10", "GEOID_TRACT_20", "w"]],
            left_on="fips11", right_on="GEOID_TRACT_10", how="inner",
        )
        for c in cols:
            merged[c] = merged[c] * merged["w"]
        # The relationship file predates the county-equivalent change, so its
        # 2020 successors are legacy-coded for Connecticut too; the 43 CT tracts
        # whose NFIP records still carry a 2010-vintage code arrive here.
        merged[PANEL_TRACT_KEY] = _ct(merged["GEOID_TRACT_20"])
        merged["xwalk_type"]  = "split"
        allocated_frames.append(merged[[PANEL_TRACT_KEY, "year", "xwalk_type"] + cols])

    out = pd.concat(allocated_frames, ignore_index=True)
    # Re-derive state key and, for reporting, a merge flag: any 2020 key that
    # received rows from >1 distinct source (direct + split, or split + split).
    out["state_fips"] = out[PANEL_TRACT_KEY].str[:2]
    src_counts = out.groupby(PANEL_TRACT_KEY)[PANEL_TRACT_KEY].transform("size")
    out.loc[(src_counts > 1) & (out["xwalk_type"] == "split"), "xwalk_type"] = "merge"
    counts["merge"]   = int((out["xwalk_type"] == "merge").sum())
    counts["dropped"] = counts["unmatched"]
    _print_xwalk_block(year, vintage_mode, counts)
    return out.reset_index(drop=True), counts


def _print_xwalk_block(year: int, mode: str, counts: dict[str, int]) -> None:
    """Print the crosswalk class counts as one labelled line.

    Parameters
    ----------
    year : int
        Year of the counts.
    mode : str
        Vintage mode.
    counts : dict
        Class counts from `crosswalk_harmonize`.
    """
    print(f"  Crosswalk [{mode}] {year}: "
          f"direct={counts.get('direct', 0):,}  split={counts.get('split', 0):,}  "
          f"merge(2020 keys)={counts.get('merge', 0):,}  "
          f"unmatched(dropped)={counts.get('unmatched', 0):,}")


def _collapse_to_2020_key(df_harm: pd.DataFrame,
                          sum_cols: list[str] | None = None) -> pd.DataFrame:
    """Sum allocated fractional rows to one row per harmonised 2020 tract.

    xwalk_type is not carried through; only the class counts use it.

    Parameters
    ----------
    df_harm : pandas.DataFrame
        Output of `crosswalk_harmonize`.
    sum_cols : list of str or None, optional
        Columns summed; SUM_COLS when None.

    Returns
    -------
    pandas.DataFrame
        One row per fips11_2020 with the sums, state_fips and
        share_contents.
    """
    agg = {c: "sum" for c in (SUM_COLS if sum_cols is None else sum_cols)}
    g = df_harm.groupby(PANEL_TRACT_KEY, as_index=False).agg(agg)
    g["state_fips"] = g[PANEL_TRACT_KEY].str[:2]
    g["share_contents"] = np.where(g["n_policies"] > 0, g["n_contents"] / g["n_policies"], np.nan)
    return g


# --- STEP B': the unit path for every change output ---
# The area allocation above serves only the level outputs
# dyn_panel_tract.parquet and dyn_income_levels_national.csv. Every change
# output is built on 07b's units: the per-code sums of aggregate_year are
# mapped to unit_id through tract_units.nfip_code (which carries
# Connecticut's legacy aliases, so no CT rename is needed) and summed. For
# additive sums this equals a join before GROUP BY. Codes in no unit are
# dropped.
#
# Vintage modes on units:
#   "crosswalk"  the headline: all units
#   "all"        all units, identical to the headline; kept so the
#                robustness grid keeps its rows
#   "stable"     unmerged units only (tracts no retired code touches)
# Inside this stage the unit key travels in the column fips11_2020, so the
# shared roll-up and every join run unchanged; every file written from the
# unit path names that column unit_id.

def unit_harmonize(df: pd.DataFrame, tu: pd.DataFrame, vintage_mode: str,
                   sum_cols: list[str] | None = None) -> pd.DataFrame:
    """Sum one year's per-code sums per 07b unit (step B').

    Parameters
    ----------
    df : pandas.DataFrame
        One year's per-code sums from `aggregate_year`, territories dropped.
    tu : pandas.DataFrame
        07b's code-to-unit table.
    vintage_mode : str
        Vintage rule; "stable" drops merged units.
    sum_cols : list of str or None, optional
        Columns summed; SUM_COLS when None.

    Returns
    -------
    pandas.DataFrame
        One row per unit, keyed fips11_2020 = unit_id, with state_fips and
        share_contents.
    """
    cols = SUM_COLS if sum_cols is None else sum_cols
    code_unit = tu.drop_duplicates("nfip_code").set_index("nfip_code")["unit_id"]
    per_unit = tu.drop_duplicates("unit_id").set_index("unit_id")
    d = df.copy()
    d["unit_id"] = d["fips11"].astype(str).map(code_unit)
    d = d[d["unit_id"].notna()]
    if vintage_mode == "stable":
        d = d[~d["unit_id"].map(per_unit["is_merged"]).astype(bool)]
    g = d.groupby("unit_id", as_index=False)[cols].sum().rename(
        columns={"unit_id": PANEL_TRACT_KEY})
    g["state_fips"] = g[PANEL_TRACT_KEY].map(per_unit["state_fips"])
    g["share_contents"] = np.where(g["n_policies"] > 0, g["n_contents"] / g["n_policies"],
                                   np.nan)
    return g


def _unit_panel_for(con: duckdb.DuckDBPyConnection, nfip_path: str, cov_scope: str,
                    tu: pd.DataFrame, vintage_mode: str,
                    by_zone: bool = False) -> pd.DataFrame:
    """Build the two-year outer panel on units.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open connection.
    nfip_path : str
        Path of the NFIP analysis parquet.
    cov_scope : str
        Coverage scope passed to `aggregate_year`.
    tu : pandas.DataFrame
        07b's code-to-unit table.
    vintage_mode : str
        Vintage rule passed to `unit_harmonize`.
    by_zone : bool, default False
        Whether to build the unit x zone panel.

    Returns
    -------
    pandas.DataFrame
        The `build_panel` output, with each unit's state_fips and
        county_fips taken from 07b (its 2020 member with the most baseline
        policies) and, by zone, a zone column.
    """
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
            u[PANEL_TRACT_KEY] = u[PANEL_TRACT_KEY] + ZONE_KEY_SEP + zone
            frames.append(u)
        years.append(pd.concat(frames, ignore_index=True))
    with _quiet():
        panel = build_panel(years[0], years[1], sum_cols=sum_cols)
    if by_zone:
        key = panel[PANEL_TRACT_KEY].str.split(ZONE_KEY_SEP, n=1, expand=True)
        panel[PANEL_TRACT_KEY] = key[0]
        panel["zone"] = key[1]
    loc = tu.drop_duplicates("unit_id").set_index("unit_id")
    panel["state_fips"] = panel[PANEL_TRACT_KEY].map(loc["state_fips"])
    panel["county_fips"] = panel[PANEL_TRACT_KEY].map(loc["county"])
    return panel


def _unit_covariates(up: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Return the unit-level frames that the income split and step 8.2 join.

    Parameters
    ----------
    up : pandas.DataFrame
        07b's unit panel.

    Returns
    -------
    dict
        Frames keyed fips11_2020 = unit_id under "income"
        (median_hh_income, 07b's unit income), "fiar" (FIAR_median) and
        "poverty" (poverty_share from the ACS Y0 sums).
    """
    u = up.rename(columns={"unit_id": PANEL_TRACT_KEY})
    income = u[[PANEL_TRACT_KEY, "median_hh_income"]].dropna(subset=["median_hh_income"])
    fiar = u[[PANEL_TRACT_KEY, "FIAR_median"]]
    den = u[f"poverty_total_acs{Y0}"].where(u[f"poverty_total_acs{Y0}"] > 0)
    pov = pd.DataFrame({PANEL_TRACT_KEY: u[PANEL_TRACT_KEY],
                        "poverty_share": u[f"below_poverty_acs{Y0}"] / den})
    return {"income": income.reset_index(drop=True), "fiar": fiar, "poverty": pov}


# --- STEP C: outer panel (zero-fill) and margin classification ---

def build_panel(y0: pd.DataFrame, y1: pd.DataFrame,
                sum_cols: list[str] | None = None) -> pd.DataFrame:
    """Outer-join the two harmonised years and classify the margin (step C).

    The join is outer because exits (Y0 > 0, Y1 == 0) are the sharpest
    erosion signal, and an inner join would delete them.

    Parameters
    ----------
    y0 : pandas.DataFrame
        Baseline year, keyed fips11_2020.
    y1 : pandas.DataFrame
        Comparison year, keyed fips11_2020.
    sum_cols : list of str or None, optional
        Extensive columns zero-filled across the join; SUM_COLS when None.
        An exiting zone cell thus carries premium_sum_y1 = 0, not NaN.

    Returns
    -------
    pandas.DataFrame
        One row per key with the _y0/_y1 columns, state_fips, county_fips
        and margin: "stable" (both years > 0), "exit" (CER = 1, CDI and DII
        undefined), "entry" (no Y0 denominator, counted only) or "empty".
    """
    y0 = y0.add_suffix("_y0").rename(columns={f"{PANEL_TRACT_KEY}_y0": PANEL_TRACT_KEY})
    y1 = y1.add_suffix("_y1").rename(columns={f"{PANEL_TRACT_KEY}_y1": PANEL_TRACT_KEY})
    panel = y0.merge(y1, on=PANEL_TRACT_KEY, how="outer")

    for c in (SUM_COLS if sum_cols is None else sum_cols):
        panel[f"{c}_y0"] = panel[f"{c}_y0"].fillna(0.0)
        panel[f"{c}_y1"] = panel[f"{c}_y1"].fillna(0.0)

    panel["state_fips"] = panel["state_fips_y0"].fillna(panel["state_fips_y1"])
    panel["state_fips"] = panel["state_fips"].fillna(panel[PANEL_TRACT_KEY].str[:2])
    panel["county_fips"] = panel[PANEL_TRACT_KEY].str[:5]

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


# #####################################################################
# 5  SAMPLES, INDICATORS AND THE MARGIN DECOMPOSITION (STEP D, E)
# #####################################################################

# --- STEP D: split-sample masks ---

def sample_mask(panel: pd.DataFrame, rule: str, min_policies: int) -> pd.Series:
    """Build a boolean sample mask from a panel under a floor rule (step D).

    Parameters
    ----------
    panel : pandas.DataFrame
        Panel from `build_panel`.
    rule : str
        "baseline" (n_y0 >= floor; exits retained), "both" (both years
        >= floor; balanced) or "union" (either year; robustness only).
    min_policies : int
        The policy floor.

    Returns
    -------
    pandas.Series
        Boolean mask aligned to the panel's index.

    Raises
    ------
    ValueError
        If `rule` is not one of the three rules.
    """
    p0, p1 = panel["n_policies_y0"], panel["n_policies_y1"]
    if rule == "baseline":
        return p0 >= min_policies
    if rule == "both":
        return (p0 >= min_policies) & (p1 >= min_policies)
    if rule == "union":
        return (p0 >= min_policies) | (p1 >= min_policies)
    raise ValueError(f"PANEL rule must be baseline/both/union, got {rule!r}")


# --- STEP E: roll-up to GEO_LEVEL and the ratio-of-sums indicators ---

# The six indicators, the ratio-of-sums roll-up and the geo key are defined
# once in sq2_core; to add or retire an indicator, edit sq2_core.


def tract_level_indicators(panel: pd.DataFrame, mask: pd.Series) -> pd.DataFrame:
    """Compute per-tract indicators for equal-weight summaries.

    Parameters
    ----------
    panel : pandas.DataFrame
        Panel from `build_panel`.
    mask : pandas.Series
        Boolean sample mask.

    Returns
    -------
    pandas.DataFrame
        One row per tract of the sample (geo_key = tract), from
        ratio_of_sums_indicators.
    """
    sub = panel[mask].copy()
    sub["geo_key"] = sub[PANEL_TRACT_KEY]
    sub["n_tracts"] = 1
    return ratio_of_sums_indicators(sub)


def aggregate_indicators(panel: pd.DataFrame, mask_cer: pd.Series,
                         mask_cdidii: pd.Series) -> dict[str, float]:
    """Compute the national ratio-of-sums point estimates.

    They form the headline aggregate row and the statistic the
    county-cluster bootstrap resamples.

    Parameters
    ----------
    panel : pandas.DataFrame
        Panel from `build_panel`.
    mask_cer : pandas.Series
        CER sample (baseline floor).
    mask_cdidii : pandas.Series
        Balanced sample for CDI, DII and CTU.

    Returns
    -------
    dict
        CER, CDI, DII_building, DII_contents, DII_combined and CTU.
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


# --- STEP E (cont.): margin decomposition (CER sample; includes exits) ---

def margin_decomposition(panel: pd.DataFrame, mask_cer: pd.Series) -> dict[str, float]:
    """Decompose the total coverage change into extensive and intensive parts.

    Parameters
    ----------
    panel : pandas.DataFrame
        Panel from `build_panel`.
    mask_cer : pandas.Series
        CER sample, the only one whose extensive margin is complete
        because it retains exits.

    Returns
    -------
    dict
        Keys total_coverage_change, extensive_component,
        intensive_component, extensive_share and intensive_share; the
        shares are NaN when the total is zero.

    Notes
    -----
    The change is signed: positive means coverage fell. Per tract::

        extensive = (P_y0 - P_y1) * Cbar_y0        (fewer policies)
        intensive = P_y1 * (Cbar_y0 - Cbar_y1)     (thinner policies)

    and the two sum to P_y0*Cbar_y0 - P_y1*Cbar_y1. The headline CDI uses
    the balanced sample; this decomposition only attributes the total.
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


# #####################################################################
# 6  DECOMPOSITION PER INCOME TERCILE (STEP E2)
# #####################################################################

# --- STEP E2: margin decomposition per income tercile (H8a input) ---
# Every statistic row of the tercile artefact says whether it was fixed
# before the data were seen. The strings are constants because
# 11_SQ3_equity.py and the thesis quote them verbatim.
PREREGISTERED_SELECTION: str = (
    "preregistered (decision register H8a; docs/preregistration_sq4.md §6)")
POST_HOC_SELECTION: str = (
    "post hoc, chosen after the preregistered share-gap CI proved uninformative")

# H8a asks whether the extensive margin's share of the coverage decline
# falls with tract income: in lower-income tracts a decline means losing
# protection entirely, in higher-income tracts trimming it. Every row calls
# margin_decomposition inside a canonical income tercile, so the ALL row is
# the same call step 5 makes and equals it by construction.

def _decomposition_from_rows(rows: np.ndarray, P0: np.ndarray, P1: np.ndarray,
                             S0: np.ndarray, S1: np.ndarray) -> dict[str, float]:
    """Evaluate the margin decomposition on a subset of panel rows.

    The point estimates and every bootstrap draw run through this one
    definition.

    Parameters
    ----------
    rows : numpy.ndarray
        Row indices of the subset.
    P0 : numpy.ndarray
        Baseline policy counts, one per panel row.
    P1 : numpy.ndarray
        Comparison-year policy counts.
    S0 : numpy.ndarray
        Baseline coverage sums.
    S1 : numpy.ndarray
        Comparison-year coverage sums.

    Returns
    -------
    dict
        Keys extensive_component, intensive_component,
        total_coverage_change, baseline_coverage, ext_rate and
        cushion_rate.

    Notes
    -----
    Cbar is zero where a year's policy count is 0, so such a tract adds
    nothing rather than NaN. baseline_coverage = sum(P_y0 * Cbar_y0) is a
    sum of non-negative terms, positive once one tract has baseline
    coverage. It replaces total_coverage_change as the denominator of the
    post hoc rates, because that net change can pass close to zero in a
    county resample, which made the share-gap CI uninformative.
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
        # Post hoc: both components over the same positive baseline.
        # cushion_rate is negated, so a positive value means coverage per
        # policy grew: the intensive margin cushions the extensive loss.
        "ext_rate": float(safe_ratio(extensive, baseline)),
        "cushion_rate": float(safe_ratio(-intensive, baseline)),
    }


def decomposition_by_income_group(panel: pd.DataFrame, group: pd.Series,
                                  mask_cer: pd.Series,
                                  groups: list[str] = INCOME_GROUPS) -> pd.DataFrame:
    """Evaluate the margin decomposition within each income tercile (step E2).

    Parameters
    ----------
    panel : pandas.DataFrame
        Panel from `build_panel`.
    group : pandas.Series
        Income group per panel row, from `assign_income_groups`.
    mask_cer : pandas.Series
        CER sample.
    groups : list of str, default INCOME_GROUPS
        Groups reported between the ALL and unknown rows.

    Returns
    -------
    pandas.DataFrame
        One row per group (ALL, the groups, unknown) with n_tracts, the
        five `margin_decomposition` quantities, baseline_coverage, ext_rate
        and cushion_rate.

    Notes
    -----
    Tracts without an ACS income match are labelled unknown but carry real
    coverage, so the unknown row keeps the three dollar components additive:
    low + medium + high + unknown == ALL, up to summation order. The shares
    are ratios and must never be summed; a total-weighted average recovers
    ALL's share. The H8a quantity is the low minus high share gap, whose
    interval comes from `decomposition_gap_bootstrap`. A baseline-weighted
    average of the group rates recovers ALL's rate.
    """
    P0 = panel["n_policies_y0"].to_numpy(dtype=float)
    P1 = panel["n_policies_y1"].to_numpy(dtype=float)
    S0 = panel["cov_sum_y0"].to_numpy(dtype=float)
    S1 = panel["cov_sum_y1"].to_numpy(dtype=float)

    rows: list[dict[str, Any]] = []
    for grp in ["ALL"] + list(groups) + ["unknown"]:
        m = mask_cer if grp == "ALL" else (mask_cer & (group == grp))
        # The rates come from the function the bootstrap evaluates per draw,
        # so a printed rate and its interval share one definition.
        rates = _decomposition_from_rows(np.flatnonzero(m.to_numpy()), P0, P1, S0, S1)
        rows.append({"row_kind": "group_decomposition", "group": grp,
                     "n_tracts": int(m.sum()), **margin_decomposition(panel, m),
                     "baseline_coverage": rates["baseline_coverage"],
                     "ext_rate": rates["ext_rate"],
                     "cushion_rate": rates["cushion_rate"]})
    return pd.DataFrame(rows)


def _extensive_share_from_rows(rows: np.ndarray, P0: np.ndarray, P1: np.ndarray,
                               S0: np.ndarray, S1: np.ndarray) -> float:
    """Return the preregistered H8a extensive share over a row subset.

    Parameters
    ----------
    rows : numpy.ndarray
        Row indices of the subset.
    P0 : numpy.ndarray
        Baseline policy counts.
    P1 : numpy.ndarray
        Comparison-year policy counts.
    S0 : numpy.ndarray
        Baseline coverage sums.
    S1 : numpy.ndarray
        Comparison-year coverage sums.

    Returns
    -------
    float
        The ratio extensive_component / total_coverage_change from
        `_decomposition_from_rows`; NaN when the total is zero.
    """
    d = _decomposition_from_rows(rows, P0, P1, S0, S1)
    total = d["total_coverage_change"]
    return d["extensive_component"] / total if total else float("nan")


def decomposition_gap_bootstrap(panel: pd.DataFrame, group: pd.Series,
                                mask_cer: pd.Series, n_boot: int,
                                seed: int) -> pd.DataFrame:
    """Bootstrap county-clustered CIs for the H8a low-minus-high gaps.

    The headline statistic is extensive_share(low) - extensive_share(high).
    H8a predicts a positive gap: the extensive margin carries more of the
    decline where incomes are lower.

    Parameters
    ----------
    panel : pandas.DataFrame
        Panel from `build_panel`, with county_fips.
    group : pandas.Series
        Income group per panel row.
    mask_cer : pandas.Series
        CER sample.
    n_boot : int
        Number of bootstrap replicates.
    seed : int
        Seed of the random generator.

    Returns
    -------
    pandas.DataFrame
        Three rows shaped like `county_bootstrap`'s: the preregistered
        share gap first, then the post hoc ext_rate and cushion_rate gaps.

    Notes
    -----
    Counties are resampled with replacement, as in `county_bootstrap`,
    because tract-level erosion is spatially correlated; crosswalk
    allocations stay within counties. Both groups are recomputed in every
    draw from the same counties, so the gap is paired. The two post hoc
    rate gaps (docs/decisions_sq4.md) divide by baseline coverage instead
    of the net change and use the same draws, so the claim that the share
    gap is ill-conditioned while the rate gaps are stable compares them on
    identical resamples. The generator is drawn once per replicate.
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


# #####################################################################
# 7  FLOOD-ZONE CONTRAST AND ZONE EXTENSIONS (STEP E3, 5.4)
# #####################################################################

# --- STEP E3: tract x zone panel and the SFHA contrast (H8c input) ---
# H8c asks whether the adjustment channel differs by choice set: where the
# mandatory purchase requirement can bind (SFHA) the decline should run
# through deductibles; where cover is voluntary (non-SFHA), through exit.
# Everything below reuses the unit pipeline split by zone:
# _unit_panel_for(by_zone=True) builds the panel, sample_mask sets the
# floors, and rollup_geo gives the indicators.

def _zone_rollup(zpanel: pd.DataFrame, mask_cer: pd.Series,
                 mask_cdidii: pd.Series, geo_level: str) -> pd.DataFrame:
    """Roll up the zone panel on both samples.

    The national zone contrast and the zone x tercile matrix share this
    arithmetic on different keys.

    Parameters
    ----------
    zpanel : pandas.DataFrame
        Unit x zone panel.
    mask_cer : pandas.Series
        Baseline-floor sample (exits retained), for CER.
    mask_cdidii : pandas.Series
        Both-years sample, for CDI, DII and CTU.
    geo_level : str
        "zone" or "zone_tercile".

    Returns
    -------
    pandas.DataFrame
        The two roll-ups merged on geo_key, with n_cells_cer,
        n_cells_cdidii, P_y0_cer and P_y1_cer.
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
    """Compute CER, CDI, DII and CTU per flood zone on the tract x zone panel.

    Parameters
    ----------
    zpanel : pandas.DataFrame
        Unit x zone panel.
    mask_cer : pandas.Series
        CER sample (PANEL_CER floor).
    mask_cdidii : pandas.Series
        CDI/DII/CTU sample (PANEL_CDIDII floor).
    floor_label : str, default FLOOR_PIPELINE
        Label of the floor behind the masks; it filters nothing.
    min_policies : int, default MIN_POLICIES
        Floor value written into the row description; it filters nothing.

    Returns
    -------
    pandas.DataFrame
        One row per zone with both sample sizes and the six indicators.

    Notes
    -----
    The masks come from the same sample_mask call as the tract pipeline,
    applied to the (tract, zone) cell: a tract with 12 policies split 6/6
    clears the tract floor but neither of its cells does. The cell counts
    are therefore reported beside every indicator.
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


# --- STEP 5.4: zone extensions (E1 matrix, composition, E3 drift) ---
# Exploratory throughout (docs/decisions_sq4.md): the extensions were chosen
# after reading H8c's zone contrast, carry no confirmatory weight, and every
# row says which floor and which tercile cut produced it.
#
#   E1  the zone contrast inside each income tercile (canonical cuts primary,
#       zone-internal cuts as a check on cut placement), plus composition
#       rows on who is in each zone.
#   E3  aggregate mean-premium drift per zone, nationally and per tercile,
#       and on the both-zones tract subset as a partial composition control.
#
# The tercile label belongs to the tract, and a tract can hold cells in both
# zones, so the matrix partitions cells, not tracts. The within-tract
# contrast (E2) is therefore computed in 11_SQ3_equity.py.

def _zone_income_labels(zpanel: pd.DataFrame, income_df: pd.DataFrame,
                        mask_cer: pd.Series, basis: str,
                        cuts: tuple[float, float] | None,
                        ) -> tuple[pd.Series, dict[str, tuple[float, float]]]:
    """Label each (tract, zone) cell with its income tercile under one basis.

    Parameters
    ----------
    zpanel : pandas.DataFrame
        Unit x zone panel.
    income_df : pandas.DataFrame
        Unit income table.
    mask_cer : pandas.Series
        CER sample, the reference for zone-internal cuts.
    basis : str
        TERCILE_BASIS_CANONICAL (the national cuts, the same dollar bands as
        H8a and H9) or TERCILE_BASIS_ZONE_INTERNAL (policy-weighted terciles
        recomputed inside each zone).
    cuts : tuple of float or None
        Canonical (low/medium, medium/high) cuts, or None for the local
        fallback.

    Returns
    -------
    labels : pandas.Series
        Tercile label per cell, aligned to zpanel.index; "unknown" for no
        ACS income match.
    cut_by_zone : dict
        Zone (or "ALL" for canonical) -> (low cut, high cut).

    Raises
    ------
    ValueError
        If `basis` is neither basis.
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
    """Evaluate the zone contrast inside each income tercile (E1).

    The rows partition the cells the zone row aggregates, and every
    indicator is a ratio of sums, so the tercile rows' sums add back to the
    zone row's; `assert_zone_tercile_summability` checks this.

    Parameters
    ----------
    zpanel : pandas.DataFrame
        Unit x zone panel.
    labels : pandas.Series
        Tercile label per cell.
    mask_cer : pandas.Series
        CER sample.
    mask_cdidii : pandas.Series
        CDI/DII/CTU sample.
    basis : str
        Tercile basis, written into the rows.
    floor_label : str
        Floor label, written into the rows.
    min_policies : int
        Floor value, written into the rows.
    cut_by_zone : dict
        Zone (or "ALL") -> (low cut, high cut).

    Returns
    -------
    pandas.DataFrame
        One row per zone and tercile, sorted.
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
    """Check that the E1 tercile rows add back to their zone rows.

    The check runs on the sums (cell and policy counts), which are
    additive; the indicators are ratios. A failure means the labels do not
    partition the cells.

    Parameters
    ----------
    matrix : pandas.DataFrame
        Output of `zone_tercile_matrix`.
    zone_rows : pandas.DataFrame
        Output of `zone_contrast` at the same floor.
    rtol : float, default 1e-9
        Largest relative deviation accepted.

    Returns
    -------
    dict
        Worst relative deviation per checked column, for the run log.

    Raises
    ------
    AssertionError
        If any column deviates by more than `rtol`.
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
    """Compute the share of each zone's policies and cells in each tercile.

    This asks whether lower-income tracts are over-represented in a zone,
    not what happened inside them. It needs canonical cuts: zone-internal
    cuts give every tercile a third of the zone's policy weight by
    construction.

    Parameters
    ----------
    zpanel : pandas.DataFrame
        Unit x zone panel.
    labels : pandas.Series
        Canonical tercile label per cell.
    mask_cer : pandas.Series
        CER sample, the universe of the shares.
    floor_label : str
        Floor label, written into the rows.
    min_policies : int
        Floor value, written into the rows.

    Returns
    -------
    pandas.DataFrame
        One row per zone and tercile (unknown included); the shares sum to
        1 within a zone. A cell is one (tract, zone) pair, so the cell share
        is the share of the zone's tracts.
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
    """Return the tracts whose SFHA and non-SFHA cells both clear the CER floor.

    This is the E2 sample definition. The E3 both-zones variant here and
    the E2 statistics in 11_SQ3_equity.py derive it by the same rule from
    the same flag (in_cer_sample in the written panel).

    Parameters
    ----------
    zpanel : pandas.DataFrame
        Unit x zone panel.
    mask_cer : pandas.Series
        CER sample.

    Returns
    -------
    set of str
        Tract keys.
    """
    sub = zpanel[mask_cer]
    per_tract = sub.groupby(PANEL_TRACT_KEY)["zone"].nunique()
    return set(per_tract.index[per_tract == len(ZONES)])


def _drift_row(cells: pd.DataFrame, **labels: Any) -> dict[str, Any]:
    """Build one aggregate premium-drift row from a set of cells.

    Parameters
    ----------
    cells : pandas.DataFrame
        (tract, zone) cells with policy counts and premium sums.
    **labels : Any
        Label columns written into the row.

    Returns
    -------
    dict
        The row, with the year means, the drift and the caveat.

    Notes
    -----
    drift = (sum premium_y1 / sum policies_y1) /
    (sum premium_y0 / sum policies_y0) - 1, a ratio of sums like every
    other indicator here. safe_ratio gives NaN for a year without policies,
    so such a cell set reads as undefined, not as -100%.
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
    """Compute the aggregate mean-premium drift per zone (E3).

    Parameters
    ----------
    zpanel : pandas.DataFrame
        Unit x zone panel.
    labels : pandas.Series
        Canonical tercile label per cell.
    mask_cer : pandas.Series
        CER sample (baseline floor, exits retained), the universe.
    floor_label : str
        Floor label, written into the rows.
    min_policies : int
        Floor value, written into the rows.

    Returns
    -------
    pandas.DataFrame
        Per zone: one "national" row, one row per canonical tercile, and
        one "both_zones" row restricted to tracts with a qualifying cell in
        both zones (a partial composition control).

    Notes
    -----
    Aggregate drift is a change in the mean premium of whoever is in force,
    so an exit of cheap policies raises it with no price change. Every row
    states this in its caveat cell.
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
            z[z[PANEL_TRACT_KEY].isin(both)], zone=zone, tercile="ALL",
            tercile_basis="n/a", floor=floor_label, min_policies_floor=min_policies,
            subset="both_zones"))
    return pd.DataFrame(rows)


def zone_extensions(zpanel: pd.DataFrame, income_df: pd.DataFrame,
                    cuts: tuple[float, float] | None) -> dict[str, Any]:
    """Build every zone-extension row under both floors and both cut bases.

    The rows are the floor-1 zone rows, the E1 matrix, the composition rows
    and the E3 drift rows. One pair of sample masks is built per floor; the
    pipeline floor comes first, and its canonical block is primary.

    Parameters
    ----------
    zpanel : pandas.DataFrame
        Unit x zone panel.
    income_df : pandas.DataFrame
        Unit income table.
    cuts : tuple of float or None
        Canonical (low/medium, medium/high) cuts, or None for the local
        fallback.

    Returns
    -------
    dict
        "rows" (the assembled frame), "summability" (per floor and basis)
        and "both_zone_n" (both-zones tract count per floor).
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
            # The caller writes the pipeline zone rows (the H8c row); only the
            # sensitivity floor adds zone rows here.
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
                # Composition and drift use canonical cuts only: zone-internal
                # cuts cannot answer composition, and drift is reported against
                # the same "low" as H8a and H9.
                frames.append(zone_composition(zpanel, labels, m_cer,
                                               floor_label, min_pol))
                frames.append(zone_premium_drift(zpanel, labels, m_cer,
                                                 floor_label, min_pol))
    return {"rows": pd.concat(frames, ignore_index=True),
            "summability": summability, "both_zone_n": both_zone_n}


# #####################################################################
# 8  DISTRIBUTIONS (STEP F)
# #####################################################################

# --- STEP F: indicator distributions and deductible levels ---


def indicator_distribution(tract_ind_cer: pd.DataFrame,
                           tract_ind_cdidii: pd.DataFrame) -> pd.DataFrame:
    """Describe the distribution of each indicator across tracts (step F).

    Parameters
    ----------
    tract_ind_cer : pandas.DataFrame
        Per-tract indicators on the CER sample, used for CER.
    tract_ind_cdidii : pandas.DataFrame
        Per-tract indicators on the CDI/DII sample, used for the others.

    Returns
    -------
    pandas.DataFrame
        One row per indicator with N, mean, median, SD, P10-P90, min, max,
        share_eroding and trim10.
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
            # mean and median above are the equal-weighted values; the trimmed
            # mean is the third central-tendency variant.
            "trim10": _summ_stat(a, "trim10"),
        })
    return pd.DataFrame(rows)


def deductible_distribution(con: duckdb.DuckDBPyConnection, nfip_path: str) -> pd.DataFrame:
    """Tabulate the deductible levels of the three DII variants (step F).

    Variants: building (policies with a known code), contents (contents
    holders) and combined (building plus contents deductible, a raw sum
    that can fall off the code grid, e.g. $7,000). The high-deductible
    shares are a cleaner "buying down" signal than a mean shift.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open connection.
    nfip_path : str
        Path of the NFIP analysis parquet.

    Returns
    -------
    pandas.DataFrame
        Rows with row_type "level" (per variant, year and dollar level: the
        count n and its share of the year's pool) and "summary" (per
        variant, year and HIGH_DEDUCTIBLE_THRESHOLDS entry: the share at or
        above it, the modal deductible and pool_n; n is NaN).
    """
    _ensure_nfip_view(con, nfip_path)
    state_clause = ""   # national-only; no state restriction
    ded_b = _deductible_case_sql("buildingDeductibleCode")
    ded_c = _deductible_case_sql("contentsDeductibleCode")

    rows = []
    for year in (Y0, Y1):
        # In force by 07's definition; the state clause is appended to it,
        # never folded into it.
        base_where = f"{sq2_core.in_force_sql(year)} {state_clause}"
        # building: value distribution over all policies with a non-null code
        for variant, expr, extra in [
            ("building", ded_b, "AND (" + ded_b + ") IS NOT NULL"),
            ("contents", ded_c, "AND totalContentsInsuranceCoverage > 0 AND (" + ded_c + ") IS NOT "
                                                                                         "NULL"),
            ("combined",
             f"({ded_b} + CASE WHEN totalContentsInsuranceCoverage > 0 THEN COALESCE({ded_c},0) "
             f"ELSE 0 END)",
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
            # Deterministic mode: count ties go to the lower dollar level.
            modal = float(dist.sort_values(["n", "ded_amt"], ascending=[False,
                                                                        True])["ded_amt"].iloc[0])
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


# #####################################################################
# 9  INFERENCE: BOOTSTRAP AND MORAN'S I (STEP H)
# #####################################################################

# --- STEP H: county-cluster bootstrap (respects spatial dependence) ---

def county_bootstrap(panel: pd.DataFrame, mask_cer: pd.Series, mask_cdidii: pd.Series,
                     n_boot: int, seed: int) -> pd.DataFrame:
    """Bootstrap the aggregate ratio-of-sums indicators by county clusters.

    Precision is bound by the effective county count (about 2,400 for the
    national CDI/DII sample), not the tract count, so counties are
    resampled with replacement and each indicator is recomputed from the
    sums. Crosswalk allocations stay within counties.

    Parameters
    ----------
    panel : pandas.DataFrame
        Panel from `build_panel`, with county_fips.
    mask_cer : pandas.Series
        CER sample.
    mask_cdidii : pandas.Series
        CDI/DII/CTU sample.
    n_boot : int
        Number of replicates.
    seed : int
        Seed of the random generator.

    Returns
    -------
    pandas.DataFrame
        One row per indicator: point, ci_lo, ci_hi (2.5/97.5 percentiles),
        boot_se, n_boot (finite draws), n_counties_total and
        eff_clusters_cdidii.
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
        # CER comes from its own (exit-retaining) sample, CDI/DII/CTU from the
        # balanced sample; the formulas are the roll-up's
        # (indicators_from_component_sums).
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


# --- STEP H (cont.): Moran's I on tract-level CER ---

def morans_i_county_block(tract_ind: pd.DataFrame, panel: pd.DataFrame,
                          mask: pd.Series, n_perm: int, seed: int) -> dict[str, float]:
    """Compute a county-block Moran's I of tract CER with a permutation p-value.

    The statistic discloses the dependence that justifies the county-cluster
    bootstrap; it is not a test on erosion.

    Parameters
    ----------
    tract_ind : pandas.DataFrame
        Tract-level indicators with geo_key and CER.
    panel : pandas.DataFrame
        Panel that supplies county_fips.
    mask : pandas.Series
        Sample mask.
    n_perm : int
        Number of permutations.
    seed : int
        Seed of the random generator.

    Returns
    -------
    dict
        Keys morans_I, p_perm (two-sided), n and n_counties; I and p are
        NaN when fewer than three tracts remain.

    Notes
    -----
    The pipeline has no tract geometry, so the weight is a county block:
    w_ij = 1 if tracts i and j share a county (i != j), row-standardised.
    Then I = sum_i z_i * lag_i / sum_i z_i^2 with
    lag_i = (S_county - z_i) / (n_county - 1), z the centred CER; only
    counties with at least two tracts enter. I depends on a county only
    through its z sums, so it is invariant to permuting tracts within a
    county: it measures between-county heterogeneity, not neighbour-level
    autocorrelation. Unlike core_stats.morans_i_block_residuals it takes an
    indicator, not a regression residual, and uses a global-shuffle
    permutation p rather than a normal approximation.
    """
    sub = panel[mask].copy()
    sub = sub.assign(
        CER=tract_ind.set_index("geo_key").reindex(sub[PANEL_TRACT_KEY])["CER"].to_numpy())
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

    # County codes and sizes do not depend on the values, so they are computed
    # once; only the within-county z-sum is recomputed per permutation, with
    # np.bincount instead of a groupby.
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


# #####################################################################
# 10  INCOME SPLIT AND LEVELS (STEP I3, I3a2, I3b)
# #####################################################################

# --- STEP I3: income-group split (low / medium / high, tract-level) ---

@functools.cache
def _load_tract_income(acs_path: str) -> pd.DataFrame:
    """Load tract median household income (B19013), cached by path.

    Parameters
    ----------
    acs_path : str
        Path of an acs_analysis parquet.

    Returns
    -------
    pandas.DataFrame
        Columns fips11_2020 and median_hh_income, one row per tract. 06
        already drops suppressed incomes; the dropna here is defensive.
    """
    df = pd.read_parquet(acs_path, columns=["fips11", "median_hh_income"])
    df["fips11"] = df["fips11"].astype(str).str.zfill(11)
    df = df.dropna(subset=["median_hh_income"])
    return (df.rename(columns={"fips11": PANEL_TRACT_KEY})
              .drop_duplicates(PANEL_TRACT_KEY).reset_index(drop=True))


@functools.cache
def _canonical_income_cuts(proc_dir: str) -> tuple[float, float] | None:
    """Return the canonical income-tercile cut points.

    The cuts are core_stats.national_income_tercile_cuts over the full
    baseline fiar_tract panel from 09: policy-weighted national terciles of
    tract median household income (B19013). Every analysis script shares
    them, 10_SQ2_threshold included.

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.

    Returns
    -------
    tuple of float or None
        (low cut, high cut), or None with a warning when the fiar_tract
        file is absent; the caller then falls back to a local,
        non-canonical cut.
    """
    # CUT_FILE is the primary baseline year's; in a pass, the primary tree's.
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
                         cuts: tuple[float, float] | None = None,
                         ) -> tuple[pd.Series, dict[str, Any]]:
    """Cut every tract into low, medium and high income by fixed terciles.

    Each indicator later intersects these fixed groups with its own sample,
    so "low income" is the same set of tracts for CER, CDI and DII.

    Parameters
    ----------
    panel : pandas.DataFrame
        Panel from `build_panel`.
    income_df : pandas.DataFrame
        Tract or unit median_hh_income keyed fips11_2020.
    ref_mask : pandas.Series
        Reference sample (the CER sample) for the fallback cut and the
        printed counts.
    cuts : tuple of float or None, optional
        Canonical cuts from `_canonical_income_cuts`. When None (no
        fiar_tract file, or tests), policy-weighted terciles over
        `ref_mask` (weight n_policies_y0) serve as a labelled,
        non-canonical fallback.

    Returns
    -------
    group : pandas.Series
        Label per panel row; "unknown" for no ACS income match.
    info : dict
        The two dollar cuts and their source, tract counts per group in the
        reference sample, and the number of income-unmatched reference
        tracts.
    """
    inc = (panel[[PANEL_TRACT_KEY]]
           .merge(income_df, on=PANEL_TRACT_KEY, how="left")["median_hh_income"].to_numpy())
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
    print("    reference tracts per group: " +
          "  ".join(f"{g}={info[f'n_tracts_{g}']:,}" for g in INCOME_GROUPS) +
          f"  (income-unmatched: {info['n_unmatched_in_ref']:,})")
    return group_s, info


def income_group_tests(panel: pd.DataFrame, mask_cer: pd.Series, mask_cdidii: pd.Series,
                       group: pd.Series, info: dict[str, Any],
                       n_boot: int, seed: int) -> pd.DataFrame:
    """Compare every indicator across the income groups by county (step I3).

    Within each group, each county's ratio-of-sums indicator is one
    observation, which removes the within-county correlation a tract-level
    test would ignore.

    Parameters
    ----------
    panel : pandas.DataFrame
        Panel from `build_panel`.
    mask_cer : pandas.Series
        CER sample.
    mask_cdidii : pandas.Series
        CDI/DII/CTU sample.
    group : pandas.Series
        Income group per tract, from `assign_income_groups`.
    info : dict
        The record of `assign_income_groups`; its cuts give the bands.
    n_boot : int
        Number of bootstrap replicates.
    seed : int
        Seed of the random generator.

    Returns
    -------
    pandas.DataFrame
        Per indicator, one row per group (n_tracts, income band, county
        median and mean, pooled aggregate, county-cluster bootstrap 95% CI)
        and one low_vs_high_MWU row (Mann-Whitney U on the county
        distributions, Holm-corrected across the six indicators).

    Notes
    -----
    Counties within a group still share regional exposure, and the pooled
    aggregate is dominated by the largest counties, so read it beside the
    county median. The groups classify tracts by median household income,
    not households.
    """
    rng = np.random.default_rng(seed)
    # per (sample, income group) county / national rollups, shared across indicators
    roll = rollup_cache(panel)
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
        low_vals = roll(f"{stag}:low", samp & (group == "low"),
                        "county")[name].to_numpy(dtype=float)
        high_vals = roll(f"{stag}:high", samp & (group == "high"),
                         "county")[name].to_numpy(dtype=float)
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


# --- STEP I3a2: low-income CDI deep-dive (who is deepening vs thinning?) ---
# Looks at CDI within the low-income tercile, per tract on the balanced
# sample. CDI > 0 means coverage per policy thinned; CDI < 0, it grew. FIAR
# and the below-poverty share come from the Y0 FIAR and ACS files.

def _spearman_rho(x: np.ndarray, y: np.ndarray) -> tuple[float, int]:
    """Return the Spearman rank correlation as Pearson of average ranks.

    Parameters
    ----------
    x : numpy.ndarray
        First variable.
    y : numpy.ndarray
        Second variable.

    Returns
    -------
    rho : float
        Correlation over the pairwise-finite subset; NaN if n < 3 or one
        side is constant.
    n : int
        Size of that subset.
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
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
    """Map state FIPS to USPS abbreviations, from the Y0 ACS file.

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.

    Returns
    -------
    dict
        Two-digit state_fips -> state_abbr.
    """
    p = _shared_input(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=Y0))
    df = pd.read_parquet(p, columns=["state_fips", "state_abbr"]).dropna().drop_duplicates()
    df["state_fips"] = df["state_fips"].astype(str).str.zfill(2)
    return dict(zip(df["state_fips"], df["state_abbr"], strict=True))


def _load_tract_fiar(proc_dir: str) -> pd.DataFrame:
    """Load tract FIAR from the Y0 fiar_tract file.

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.

    Returns
    -------
    pandas.DataFrame
        Columns fips11_2020 and FIAR_median, one row per tract.
    """
    p = _shared_input(proc_dir,
                      core_io.FIAR_TRACT_FILENAME_TMPL.format(basis="B19013", year=Y0))
    df = pd.read_parquet(p, columns=["fips11", "FIAR_median"])
    df[PANEL_TRACT_KEY] = df["fips11"].astype(str).str.zfill(11)
    return df[[PANEL_TRACT_KEY, "FIAR_median"]].drop_duplicates(PANEL_TRACT_KEY)


def _load_tract_poverty(proc_dir: str) -> pd.DataFrame:
    """Load the tract below-poverty share from the Y0 ACS file.

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.

    Returns
    -------
    pandas.DataFrame
        Columns fips11_2020 and poverty_share (below_poverty /
        poverty_total, NaN for a zero total).
    """
    p = _shared_input(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=Y0))
    df = pd.read_parquet(p, columns=["fips11", "below_poverty", "poverty_total"])
    df[PANEL_TRACT_KEY] = df["fips11"].astype(str).str.zfill(11)
    denom = df["poverty_total"].where(df["poverty_total"] > 0)
    df["poverty_share"] = df["below_poverty"] / denom
    return df[[PANEL_TRACT_KEY, "poverty_share"]].drop_duplicates(PANEL_TRACT_KEY)


def low_income_cdi_focus(panel: pd.DataFrame, mask_cdidii: pd.Series,
                         income_groups: pd.Series, proc_dir: str,
                         panel_bldg: pd.DataFrame | None = None,
                         panel_cont: pd.DataFrame | None = None,
                         top_n: int = 10,
                         fiar_df: pd.DataFrame | None = None,
                         pov_df: pd.DataFrame | None = None,
                         ) -> dict[str, pd.DataFrame] | None:
    """Examine CDI inside the low-income tercile (step 8.2).

    The function prints and returns the tally of low-income tracts whose
    coverage grew (CDI < 0), the states and tracts with the most negative
    CDI, the CDI distribution, and Spearman correlations of tract CDI with
    FIAR and the below-poverty share.

    Parameters
    ----------
    panel : pandas.DataFrame
        Panel from `build_panel`.
    mask_cdidii : pandas.Series
        Balanced CDI/DII sample.
    income_groups : pandas.Series
        Income group per tract.
    proc_dir : str
        The run's data/processed directory, for the state abbreviations and
        the default FIAR and poverty files.
    panel_bldg : pandas.DataFrame or None, optional
        Building-only panel; with `panel_cont`, adds the building-versus-
        contents CDI split within the tercile.
    panel_cont : pandas.DataFrame or None, optional
        Contents-only panel.
    top_n : int, default 10
        Rows printed per ranking; the returned frames hold all rows.
    fiar_df : pandas.DataFrame or None, optional
        FIAR per key; loaded from the Y0 file when None.
    pov_df : pandas.DataFrame or None, optional
        Poverty share per key; loaded from the Y0 file when None.

    Returns
    -------
    dict or None
        "states" (per-state pooled CDI ranking), "tracts" (every low-income
        tract's CDI, P_y0, FIAR and poverty), "summary" (one row of tallies,
        distribution statistics, both rhos and the 3x3 grew/flat/thinned
        counts) and, with both scope panels, "bldg_cont". None when the
        low-income sample is empty.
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
    print("\n    states with the most-NEGATIVE (fastest coverage GROWTH) low-income CDI, pooled:")
    _print_df(_round_p_y0(states_out.head(top_n)), ["state", "CDI", "P_y0", "n_tracts"])
    print("      (P_y0 = baseline in-force policies, rounded to whole policies for display)")

    # 3) tracts with the most-negative CDI (attach state, FIAR, poverty). Small
    #    tracts swing hardest, so P_y0 is shown beside every extreme. On the
    #    unit panel the caller hands in the unit FIAR and poverty.
    fiar = _load_tract_fiar(proc_dir) if fiar_df is None else fiar_df
    pov = _load_tract_poverty(proc_dir) if pov_df is None else pov_df
    tt = (t.rename(columns={"geo_key": PANEL_TRACT_KEY})
            .merge(fiar, on=PANEL_TRACT_KEY, how="left")
            .merge(pov, on=PANEL_TRACT_KEY, how="left"))
    tt["state"] = tt[PANEL_TRACT_KEY].str[:2].map(abbr).fillna(tt[PANEL_TRACT_KEY].str[:2])
    tt = tt.sort_values("CDI").reset_index(drop=True)
    tracts_out = tt[[PANEL_TRACT_KEY, "state", "CDI", "P_y0", "FIAR_median", "poverty_share"]]
    print("\n    tracts with the most-NEGATIVE low-income CDI (smallest tracts move most -> see "
          "P_y0):")
    _print_df(_round_p_y0(tracts_out.head(top_n)),
              [PANEL_TRACT_KEY, "state", "CDI", "P_y0", "FIAR_median", "poverty_share"])
    print("      (P_y0 = baseline in-force policies, rounded to whole policies for display)")

    # 4) distribution of the CDI changes across low-income tracts
    qs = np.percentile(cdi, [10, 25, 50, 75, 90])
    print("\n    low-income CDI distribution (per tract, + = thinned / - = grew):")
    print(f"      mean={cdi.mean():+.4f}  sd={cdi.std(ddof=1):.4f}   "
          f"P10={qs[0]:+.4f}  P25={qs[1]:+.4f}  median={qs[2]:+.4f}  P75={qs[3]:+.4f}  "
          f"P90={qs[4]:+.4f}")
    print(f"      min={cdi.min():+.4f}  max={cdi.max():+.4f}")

    # 5) rank correlations with FIAR (affordability burden) and below-poverty share
    rho_f, n_f = _spearman_rho(tt["CDI"].to_numpy(dtype=float),
                               tt["FIAR_median"].to_numpy(dtype=float))
    rho_p, n_p = _spearman_rho(tt["CDI"].to_numpy(dtype=float),
                               tt["poverty_share"].to_numpy(dtype=float))
    print("\n    rank correlations (Spearman, per low-income tract; + = more burden goes with more "
          "THINNING):")
    print(f"      CDI vs FIAR_median    rho = {rho_f:+.3f}  (n={n_f:,})")
    print(f"      CDI vs poverty share  rho = {rho_p:+.3f}  (n={n_p:,})")

    # 6) building-only vs contents-only coverage change inside the low-income
    #    tercile (step 6, restricted): the pooled CDI on each scope, and a 3x3
    #    cross-tab of tracts whose building and contents coverage per policy
    #    grew (CDI < 0), stayed flat (|CDI| <= eps) or thinned (CDI > 0).
    _DIRS = ["grew", "flat", "thinned"]
    def _dir3(a: np.ndarray) -> np.ndarray:
        return np.where(a < -EROSION_EPS, "grew", np.where(a > EROSION_EPS, "thinned", "flat"))
    bldg_cont_out = pd.DataFrame(columns=[PANEL_TRACT_KEY, "P_y0", "CDI_building", "CDI_contents"])
    bc_stats: dict[str, Any] = {
        "bc_n_tracts": 0,
        "bc_cdi_building_pooled": float("nan"), "bc_cdi_contents_pooled": float("nan"),
        **{f"bc_bldg_{d}": 0 for d in _DIRS},
        **{f"bc_cont_{d}": 0 for d in _DIRS},
        **{f"bc_bldg_{b}_cont_{c}": 0 for b in _DIRS for c in _DIRS},
    }
    if panel_bldg is not None and panel_cont is not None:
        # The low-income tract set, then its CDI/DII sample on each scope.
        # n_policies is the same across scopes, so these masks pick the same
        # tracts as low_mask.
        low_fips = set(panel.loc[low_mask, PANEL_TRACT_KEY])
        mb = sample_mask(panel_bldg, PANEL_CDIDII,
                         MIN_POLICIES) & panel_bldg[PANEL_TRACT_KEY].isin(low_fips)
        mc = sample_mask(panel_cont, PANEL_CDIDII,
                         MIN_POLICIES) & panel_cont[PANEL_TRACT_KEY].isin(low_fips)
        agg_b = float(rollup_geo(panel_bldg, mb,
                                 "national")["CDI"].iloc[0]) if mb.any() else float("nan")
        agg_c = float(rollup_geo(panel_cont, mc,
                                 "national")["CDI"].iloc[0]) if mc.any() else float("nan")
        # per-tract building-only and contents-only CDI, merged so each tract carries both
        tb = (tract_level_indicators(panel_bldg, mb)[["geo_key", "CDI", "P_y0"]]
              .rename(columns={"CDI": "CDI_building"}))
        tc = (tract_level_indicators(panel_cont, mc)[["geo_key", "CDI"]]
              .rename(columns={"CDI": "CDI_contents"}))
        bc = tb.merge(tc, on="geo_key", how="inner")
        cb = bc["CDI_building"].to_numpy(dtype=float)
        cc = bc["CDI_contents"].to_numpy(dtype=float)
        keep = np.isfinite(cb) & np.isfinite(cc)
        bc = bc[keep].rename(columns={"geo_key": PANEL_TRACT_KEY}).reset_index(drop=True)
        cb, cc = cb[keep], cc[keep]
        nbc = len(bc)
        bldg_cont_out = bc[[PANEL_TRACT_KEY, "P_y0", "CDI_building", "CDI_contents"]]
        print("\n    building-only vs contents-only coverage change, low-income tracts (Step 6, "
              "adapted):")
        print(f"      pooled CDI on BUILDING only = {agg_b:>+9.4f}   (contents excluded)")
        print(f"      pooled CDI on CONTENTS only = {agg_c:>+9.4f}   (building excluded)")
        print("      sign: CDI < 0 = coverage per policy GREW;  CDI > 0 = THINNED")
        if nbc:
            bdir, cdir = _dir3(cb), _dir3(cc)
            cell = {(b, c): int(((bdir == b) & (cdir == c)).sum()) for b in _DIRS for c in _DIRS}
            bmarg = {b: int((bdir == b).sum()) for b in _DIRS}
            cmarg = {c: int((cdir == c).sum()) for c in _DIRS}
            # 3x3 count table: building on rows, contents on columns, with margins
            w = 11
            print(f"\n      how many of the {nbc:,} low-income tracts grew / stayed flat / "
          "thinned:")
            print(f"        {'':<20}" + "contents ->")
            print(f"        {'building v':<20}" + "".join(f"{c:>{w}}" for c in _DIRS)
                  + f"{'row tot':>{w}}")
            for b in _DIRS:
                cells = "".join(f"{cell[(b, c)]:>{w},}" for c in _DIRS)
                print(f"        {b:<20}" + cells + f"{bmarg[b]:>{w},}")
            print(f"        {'col tot':<20}" + "".join(f"{cmarg[c]:>{w},}" for c in _DIRS)
                  + f"{nbc:>{w},}")
            bc_stats.update({
                "bc_n_tracts": nbc, "bc_cdi_building_pooled": agg_b,
                "bc_cdi_contents_pooled": agg_c,
                **{f"bc_bldg_{b}": bmarg[b] for b in _DIRS},
                **{f"bc_cont_{c}": cmarg[c] for c in _DIRS},
                **{f"bc_bldg_{b}_cont_{c}": cell[(b, c)] for b in _DIRS for c in _DIRS},
            })
        else:
            print("      (no low-income tract has a finite building AND contents CDI -- cross-tab "
                  "skipped)")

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


# --- STEP I3b: absolute income-group levels (both years) ---
# The levels behind the relative-change indicators of step I3: per income
# tercile, the policy count, the summed coverage and deductible dollars and
# the contents take-up share in each year, plus the Y0->Y1 change.
#
# Each entry: (key, printed title, numerator sum column, denominator sum
# column, format kind). A None denominator gives a plain group total, not a
# per-policy mean; only share_contents is a ratio.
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
    """Compute the absolute levels of INCOME_LEVEL_METRICS per income group.

    Parameters
    ----------
    panel : pandas.DataFrame
        Panel from `build_panel`.
    group : pandas.Series
        Income group per tract.
    mask : pandas.Series
        One sample for every metric and both years. The pipeline passes
        the CER sample, which retains exit tracts; they add 0 to every Y1
        sum.
    groups : list of str, default INCOME_GROUPS
        Groups reported before the pooled ALL row.

    Returns
    -------
    pandas.DataFrame
        One row per group plus ALL, with n_tracts and, per metric,
        {metric}_y0, {metric}_y1 and {metric}_change.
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
    """Format one income-level cell by metric kind.

    Parameters
    ----------
    v : float
        Value; non-finite prints "--".
    kind : str
        "count", "dollar", "share", or anything else for four decimals.
    signed : bool, default False
        Whether to prefix + or -, for changes.

    Returns
    -------
    str
        The formatted cell.
    """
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
    """Print the income-group levels as one small table per metric.

    Parameters
    ----------
    levels : pandas.DataFrame
        Output of `income_group_levels`.
    indent : str, default "    "
        Prefix of every printed line.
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


# #####################################################################
# 11  ROBUSTNESS GRID (STEP G)
# #####################################################################

# --- STEP G: robustness grid ---

def _dii_contents_stable_subset(panel: pd.DataFrame, mask: pd.Series) -> float:
    """Compute DII_contents on units with contents holders in both years.

    The restriction isolates the take-up composition effect on the
    conditional contents deductible. With no stable policy ID, stability is
    defined at the unit level.

    Parameters
    ----------
    panel : pandas.DataFrame
        Panel from `build_panel`.
    mask : pandas.Series
        Sample mask, further restricted to n_contents > 0 in both years.

    Returns
    -------
    float
        National ratio-of-sums DII_contents; NaN for an empty roll-up.
    """
    m = mask & (panel["n_contents_y0"] > 0) & (panel["n_contents_y1"] > 0)
    g = rollup_geo(panel, m, "national")
    return float(g["DII_contents"].iloc[0]) if len(g) else float("nan")


def robustness_grid(panel_by_scope: dict[tuple[str, str], pd.DataFrame],
                    seed: int) -> pd.DataFrame:
    """Evaluate the indicators over an explicit robustness grid (step G).

    Parameters
    ----------
    panel_by_scope : dict
        (vintage, coverage scope) -> panel.
    seed : int
        Seed of each cell's county bootstrap.

    Returns
    -------
    pandas.DataFrame
        One row per grid cell and row family.

    Notes
    -----
    The axes are the policy floor, the panel rule, the central statistic,
    the vintage, the geo level, the weighting and the coverage scope, plus
    a contents-holder-stable DII_contents column. Policy-weighted rows hold
    the national ratio-of-sums aggregate with a county-bootstrap CI.
    Equal-weighted rows summarise the unit-level distribution by mean,
    median or trim10 at tract, county and state level; the tract-county
    divergence doubles as a vintage check. They carry no CI, because the
    bootstrap targets the aggregate.
    """
    # One county bootstrap (N_BOOT_GRID replicates) runs per (vintage/scope x
    # min_policies x panel_rule) cell; this dominates the step's runtime.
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
                boot = county_bootstrap(panel, m_cer, m_cdi, N_BOOT_GRID,
                                        seed).set_index("indicator")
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


# #####################################################################
# 12  MAIN
# #####################################################################

# --- MAIN ---

def _validate_config() -> None:
    """Check every configuration constant before any expensive work.

    Raises
    ------
    ValueError
        If a constant has a value outside its allowed set.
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
    """Print the run configuration and the indicator key."""
    _banner("10_SQ2_INDICATORS  -  Dynamic coverage-erosion indicators",
            f"Y0={Y0} (baseline)  ->  Y1={Y1} (comparison)   |   "
            f"scope=national   geo={GEO_LEVEL}")
    print("  Run configuration")
    print(f"    weighting      : {WEIGHTING} (primary; equal also reported)")
    print(f"    robust stat    : {ROBUST_STAT} (primary; median/trim10 reported)")
    print(f"    coverage scope : {COVERAGE_SCOPE} (P3)      contents cap : {CONTENTS_CAP} (V5)")
    print(f"    DII sign       : {DII_SIGN:+d} (LOCKED: positive = deductible increase)")
    print(f"    min policies   : {MIN_POLICIES}   panel_cer : {PANEL_CER}   panel_cdidii : "
          f"{PANEL_CDIDII}")
    print(f"    vintage mode   : {VINTAGE_MODE}   crosswalk weight : {XWALK_WEIGHT} (V6)")
    print(f"    inference      : n_boot={N_BOOT}   n_perm={N_PERM}   seed={RANDOM_SEED}")
    print()
    print("  Indicator key  (all six: POSITIVE = adverse / coverage erosion)")
    for code in INDICATORS:
        name, meaning = INDICATOR_META[code]
        print(f"    {code:<14} {name:<32} {meaning}")
    print("=" * CONSOLE_W)


def _build_headline_panel(con: duckdb.DuckDBPyConnection, nfip_path: str, cov_scope: str,
                          xwalk_path: str, vintage_mode: str,
                          ) -> tuple[pd.DataFrame, list[dict[str, int]]]:
    """Build the area-allocated tract panel for the level outputs (steps A-C).

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open connection.
    nfip_path : str
        Path of the NFIP analysis parquet.
    cov_scope : str
        Coverage scope.
    xwalk_path : str
        Path of the 2020<->2010 relationship file.
    vintage_mode : str
        Vintage mode passed to `crosswalk_harmonize`.

    Returns
    -------
    panel : pandas.DataFrame
        The tract panel.
    summary : list of dict
        Per-year build counts for `_print_build_summary`, returned instead
        of the raw build log.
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
    """Print the two-year build counts as one aligned table.

    Parameters
    ----------
    summary : list of dict
        The two per-year records from `_build_headline_panel`.
    indent : str, default "    "
        Prefix of every printed line.
    """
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
    """Resolve the directories and check the required inputs exist.

    Returns
    -------
    dict
        Keys proc_dir, raw_dir, nfip_path and xwalk_path.

    Raises
    ------
    FileNotFoundError
        If the NFIP analysis parquet is missing, or the relationship file
        is missing under VINTAGE_MODE "crosswalk".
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
    """Run steps 1-11 and return what the output writer needs.

    The steps are: 1 build (A-C), 2 samples (D), 3 income terciles (I3),
    4 income levels (I3b), 5 headline indicators and decomposition (E),
    6 building-versus-contents CDI (E2), 7 distributions (F), 8 income
    split (I3), 9 bootstrap and Moran's I (H), 10 robustness grid (G),
    11 floor sensitivity (G2). Each step prints its own report; file
    writing is left to `_write_outputs`.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open connection.
    paths : dict
        Output of `_resolve_paths`.

    Returns
    -------
    dict
        Every frame and value `_write_outputs` reads.
    """
    nfip_path  = paths["nfip_path"]
    xwalk_path = paths["xwalk_path"]
    proc_dir   = paths["proc_dir"]
    geo, scope = GEO_LEVEL, "national"   # national-only

    # ---- Step 1: build the two-year tract panel (A-C) ----
    _step("1", "Build the two-year tract panel",
          "aggregate policies to tracts each year -> crosswalk to 2020 geography -> outer-join the "
          "years",
          f"scope='{scope}', vintage='{VINTAGE_MODE}', coverage='{COVERAGE_SCOPE}'")
    # The tract panel serves the level outputs only (see STEP B').
    panel_tract, build_summary = _build_headline_panel(con, nfip_path, COVERAGE_SCOPE,
                                                       xwalk_path, VINTAGE_MODE)
    print()
    _print_build_summary(build_summary)
    # Every change output below runs on 07b's units.
    tu, up = _UNITS.read_unit_files(proc_dir, (Y0, Y1))
    panel = _unit_panel_for(con, nfip_path, COVERAGE_SCOPE, tu, VINTAGE_MODE)
    unit_cov = _unit_covariates(up)
    n_merged = int(panel[PANEL_TRACT_KEY].map(
        tu.drop_duplicates("unit_id").set_index("unit_id")["is_merged"]).fillna(False).sum())
    print(f"    C20 unit panel: {len(panel):,} units ({n_merged:,} merged tract units) "
          f"from {len(panel_tract):,} area-allocated tracts; the change outputs use the units.")
    print()
    print(f"    Outer panel: {len(panel):,} tracts   "
          f"stable={int((panel['margin'] == 'stable').sum()):,}   "
          f"exit={int((panel['margin'] == 'exit').sum()):,}   "
          f"entry={int((panel['margin'] == 'entry').sum()):,}   "
          f"(exit = lost all policies by {Y1}, entry = new in {Y1})")

    # ---- Step 2: split-sample masks (D) ----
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
    print(f"      {'CDI/DII sample':<16}{cdi_desc:<42}{n_cdidii:>8,} tracts  "
          f"({n_cdidii / n_panel:5.1%})")
    print( "    why two: CER measures extensive erosion (exits retained); "
           "CDI/DII need stable both-year means.")

    # ---- Step 3: assign income terciles (I3; feeds steps 4 and 8) ----
    acs_path = _shared_input(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=Y0))
    income_groups = income_info = income_df = income_groups_t = None
    if not os.path.exists(acs_path):
        _skip("3", "assign income terciles", f"ACS analysis file not found: {acs_path}")
    else:
        _step("3", "Assign income terciles (policy-weighted national low / medium / high)",
              "tracts cut by the CANONICAL national terciles of tract median household income "
              "(core_stats.national_income_tercile_cuts — same cut as SQ2/SQ3)")
        income_df = _load_tract_income(acs_path)
        # Level path (step 4): the tract incomes on the tract panel.
        income_groups_t, _info_t = assign_income_groups(
            panel_tract, income_df, mask_cer_t, cuts=_canonical_income_cuts(proc_dir))
        # Change path: the unit incomes (07b) on the unit panel, same canonical cuts.
        income_groups, income_info = assign_income_groups(
            panel, unit_cov["income"], mask_cer, cuts=_canonical_income_cuts(proc_dir))

    # ---- Step 4: absolute levels per income tercile (I3b) ----
    income_levels = None
    if income_groups is not None:
        _step("4", f"Absolute levels per income tercile, {Y0} & {Y1}  (CER/baseline sample)",
              "raw magnitudes + Y0->Y1 change (the normalised income-split indicators are Step 8)")
        income_levels = income_group_levels(panel_tract, income_groups_t, mask_cer_t)
        print()
        _print_income_levels(income_levels)
    else:
        _skip("4", "absolute income levels", "no income terciles (ACS file absent)")

    # ---- Step 5: roll-up, headline indicators, margin decomposition (E) ----
    _step("5", "Headline indicators + margin decomposition")
    cer_geo = rollup_geo(panel, mask_cer, geo)[["geo_key", "CER", "P_y0", "P_y1", "n_tracts"]]
    cdi_geo = rollup_geo(panel, mask_cdidii, geo).drop(columns=["CER"])
    ind_geo = cdi_geo.merge(cer_geo[["geo_key", "CER"]], on="geo_key", how="outer")

    agg = aggregate_indicators(panel, mask_cer, mask_cdidii)
    n_states_in = int(panel["state_fips"].nunique())
    print(f"    Headline = one number per indicator, whole scope='{scope}' ({n_states_in} states "
          f"pooled). "
          f"The income split (Step 8) breaks it down.")
    print()
    _indicator_table(agg)

    decomp = margin_decomposition(panel, mask_cer)
    b = 1e9  # report the coverage components in $ billions
    print()
    print("    What drove the total coverage change?  (baseline sample, includes exits)")
    print(f"      total change            = ${decomp['total_coverage_change'] / b:>+7.2f}B   (+ = "
          f"coverage fell overall)")
    print(f"      - fewer policies  (ext) = ${decomp['extensive_component'] / b:>+7.2f}B   "
          f"({decomp['extensive_share']:>+6.1%} of the change)")
    print(f"      - thinner policies(int) = ${decomp['intensive_component'] / b:>+7.2f}B   "
          f"({decomp['intensive_share']:>+6.1%} of the change)")
    if decomp["intensive_share"] < 0:
        print("      note: intensive < 0 -> coverage-per-policy actually GREW, partly offsetting "
              "the lost policies")

    # ---- Step 5.2: the same decomposition inside each income tercile (H8a) ----
    # The ALL row below is the decomposition printed above.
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

    # ---- Step 5.3: tract x zone panel and SFHA contrast (H8c) ----
    _step("5.3", "Adjustment channel by flood zone  (SQ4 H8c input)",
          f"same primitives split SFHA vs non-SFHA on {ZONE_COL} (D-zone); "
          f"cell-level floors mirror the tract pipeline",
          "descriptive; where the purchase requirement can bind, decline should run "
          "through deductibles rather than exit")
    with _quiet():   # hides the per-zone, per-year build log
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

    # ---- Step 5.4: zone extensions (E1 matrix, composition, E3 drift) ----
    # Exploratory (docs/decisions_sq4.md): chosen after the H8c contrast was read.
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

    # ---- Step 6: contents take-up and building-only CDI (E2) ----
    _step("6", "Is the coverage decline (CDI) about building cover, or contents take-up?")
    # Rebuild the panel on building-only, then contents-only coverage.
    with _quiet():
        panel_bldg = _unit_panel_for(con, nfip_path, "building", tu, VINTAGE_MODE)
        panel_cont = _unit_panel_for(con, nfip_path, "contents", tu, VINTAGE_MODE)
    m_cdi_b = sample_mask(panel_bldg, PANEL_CDIDII, MIN_POLICIES)
    m_cdi_c = sample_mask(panel_cont, PANEL_CDIDII, MIN_POLICIES)
    cdi_building = aggregate_indicators(panel_bldg, sample_mask(panel_bldg, PANEL_CER,
                                                                MIN_POLICIES), m_cdi_b)["CDI"]
    cdi_contents = aggregate_indicators(panel_cont, sample_mask(panel_cont, PANEL_CER,
                                                                MIN_POLICIES), m_cdi_c)["CDI"]
    # S_total = S_building + S_contents and n_policies is the same across
    # scopes, so CDI_total == w_b*CDI_bldg + w_c*CDI_cont exactly, with w the
    # baseline coverage shares; the identity is printed as a check.
    s_b0 = float(panel_bldg.loc[m_cdi_b, "cov_sum_y0"].sum())
    s_c0 = float(panel_cont.loc[m_cdi_c, "cov_sum_y0"].sum())
    w_b, w_c = (s_b0 / (s_b0 + s_c0), s_c0 / (s_b0 + s_c0)) if (s_b0 + s_c0) else (float("nan"),
                                                                                   float("nan"))
    recon = w_b * cdi_building + w_c * cdi_contents
    def _cdi_dir(v):   # + = adverse (coverage fell); - = coverage grew
        return "thinned" if v > 0 else "grew"
    print(f"      CTU  contents take-up fall  = {agg['CTU']:>+9.4f}   fewer policies buy contents "
          f"cover, {Y0}->{Y1}")
    print(f"      CDI  on TOTAL coverage      = {agg['CDI']:>+9.4f}   coverage $ per policy "
          f"{_cdi_dir(agg['CDI'])}")
    print(f"      CDI  on BUILDING only       = {cdi_building:>+9.4f}   building coverage $ per "
          f"policy {_cdi_dir(cdi_building)} (contents excluded)")
    print(f"      CDI  on CONTENTS only       = {cdi_contents:>+9.4f}   contents coverage $ per "
          f"policy {_cdi_dir(cdi_contents)} (building excluded)")
    print(f"      difference (total - bldg)   = {agg['CDI'] - cdi_building:>+9.4f}   "
          f"<- contents contribution: how much including contents shifts the CDI vs building-only "
          f"(index pts, + = more adverse)")
    print(f"      identity check              = {recon:>+9.4f}   w_b*bldg + w_c*contents "
          f"(w_b={w_b:.3f}, w_c={w_c:.3f}); "
          f"should equal CDI on TOTAL ({agg['CDI']:+.4f})")

    # ---- Step 7: cross-tract distributions and deductible levels (F) ----
    _step("7", "Cross-tract distribution of each indicator",
          "spread across tracts;  share_eroding = fraction of tracts with a positive (adverse) "
          "value")
    t_cer = tract_level_indicators(panel, mask_cer)
    t_cdi = tract_level_indicators(panel, mask_cdidii)
    dist = indicator_distribution(t_cer, t_cdi)
    print()
    _print_df(dist, ["indicator", "N", "mean", "median", "sd", "share_eroding"])
    ded_dist = deductible_distribution(con, nfip_path)

    # ---- Step 8: income split low/medium/high (county-as-unit test, I3) ----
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

    # ---- Step 9: county-cluster bootstrap and Moran's I (H) ----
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

    # ---- Step 10: robustness grid (vintages crosswalk, stable, all; G) ----
    _step("10", "Robustness grid  (full parameter sweep -> dyn_robustness_grid_*.csv)",
          "varies min-policies floor, panel rule, central stat, geo level, vintage & "
          "coverage scope")
    panel_by_scope: dict[tuple[str, str], pd.DataFrame] = {
        (VINTAGE_MODE, "total"): panel,
        (VINTAGE_MODE, "building"): panel_bldg,
    }
    # Add the other two vintages as robustness row sets. Both are unit panels
    # (STEP B'): "stable" keeps unmerged units only, "all" keeps all units.
    with _quiet():
        if VINTAGE_MODE != "stable":
            panel_by_scope[("stable", "total")] = _unit_panel_for(
                con, nfip_path, "total", tu, "stable")
        if VINTAGE_MODE != "all":
            panel_by_scope[("all", "total")] = _unit_panel_for(
                con, nfip_path, "total", tu, "all")
    grid = robustness_grid(panel_by_scope, RANDOM_SEED)
    print(f"    grid rows: {len(grid):,}")

    # ---- Step 11: headline floor (>= MIN_POLICIES) vs no filter (>= 0) ----
    # Without the floor every tract enters, full exits and thin tracts
    # included, so the comparison brackets how much the floor shapes the
    # aggregate. The full floor axis with CIs is in dyn_robustness_grid_*.csv.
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
    """Write every CSV and parquet from the pipeline results.

    Parameters
    ----------
    res : dict
        Output of `_run_pipeline`.
    paths : dict
        Output of `_resolve_paths`.

    Returns
    -------
    list of str
        Absolute paths written, so the manifest lists exactly the files
        this run produced.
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
    panel_out = os.path.join(proc_dir, core_io.DYN_PANEL_TRACT_FILENAME)
    unit_panel_out = os.path.join(proc_dir, core_io.DYN_PANEL_UNIT_FILENAME)

    # dyn_indicators: per-geo indicators merged with the aggregate bootstrap CIs.
    boot_ci = boot.set_index("indicator")
    for name in INDICATORS:
        ind_geo[f"{name}_agg"]   = agg[name]
        ind_geo[f"{name}_ci_lo"] = float(cast(float, boot_ci.loc[name, "ci_lo"]))
        ind_geo[f"{name}_ci_hi"] = float(cast(float, boot_ci.loc[name, "ci_hi"]))
    ind_geo.to_csv(ind_out, index=False, lineterminator="\n")

    # dyn_distribution: indicator distributions + margin decomposition (as extra rows).
    decomp_row = pd.DataFrame([{"indicator": "MARGIN_DECOMP", "N": int(mask_cer.sum()),
                                **decomp, "cdi_building": cdi_building,
                                "cdi_total_minus_building": agg["CDI"] - cdi_building}])
    pd.concat([dist, decomp_row], ignore_index=True).to_csv(dist_out, index=False,
                                                            lineterminator="\n")
    ded_dist.to_csv(ded_out, index=False, lineterminator="\n")
    grid.to_csv(grid_out, index=False, lineterminator="\n")
    pd.DataFrame([{**moran, "n_boot": N_BOOT, "eff_clusters": eff,
                   "weight": "county-block-proxy (no tract geometry)"}]).to_csv(spat_out,
                                                                                index=False,
                                                                                lineterminator="\n")
    if income_tests is not None:
        income_tests.to_csv(inc_out, index=False, lineterminator="\n")
    if income_levels is not None:
        income_levels.to_csv(inclvl_out, index=False, lineterminator="\n")
    # dyn_decomposition_tercile: the step 5.2 per-tercile decomposition (H8a)
    # with the bootstrapped gap rows appended, distinguished by row_kind.
    if decomp_tercile is not None:
        frames = [decomp_tercile] if decomp_gap is None else [decomp_tercile, decomp_gap]
        pd.concat(frames, ignore_index=True).to_csv(decomp_terc_out, index=False,
                                                    lineterminator="\n")

    # Step 5.3 zone dimension (H8c). The panel carries the sample flags, so a
    # downstream reader applies the pipeline's floors instead of re-deriving them.
    zpanel_save = res["zpanel"].copy()
    zpanel_save["vintage_mode"] = VINTAGE_MODE
    zpanel_save["zone_column"] = ZONE_COL
    zpanel_save["in_cer_sample"] = res["zmask_cer"].to_numpy()
    zpanel_save["in_cdidii_sample"] = res["zmask_cdidii"].to_numpy()
    zpanel_save = zpanel_save.rename(columns={PANEL_TRACT_KEY: "unit_id"})
    zpanel_save.to_parquet(zone_panel_out, index=False)
    # The H8c zone rows first, then the step 5.4 extension rows. A reader who
    # wants only the preregistered contrast filters row_kind == "zone" and
    # floor == "pipeline".
    zone_frames = [res["zcontrast"]]
    if res["zone_ext"] is not None:
        zone_frames.append(res["zone_ext"]["rows"])
    pd.concat(zone_frames, ignore_index=True).to_csv(zone_contrast_out, index=False,
                                                     lineterminator="\n")

    if lowinc_cdi is not None:   # Step 8.2 low-income CDI deep-dive (frames)
        lowinc_cdi["states"].to_csv(lic_states_out, index=False, lineterminator="\n")
        lowinc_cdi["tracts"].rename(columns={PANEL_TRACT_KEY: "unit_id"}).to_csv(
            lic_tracts_out, index=False, lineterminator="\n")
        lowinc_cdi["summary"].to_csv(lic_summary_out, index=False, lineterminator="\n")
        lowinc_cdi["bldg_cont"].rename(columns={PANEL_TRACT_KEY: "unit_id"}).to_csv(
            lic_bldgcont_out, index=False, lineterminator="\n")

    # dyn_panel_tract: the level input (the area-allocated tract panel) with the
    # margin, the vintage flag and the sample flags.
    income_groups_t = res["income_groups_t"]
    panel_save = res["panel_tract"].copy()
    panel_save["vintage_mode"] = VINTAGE_MODE
    panel_save["in_cer_sample"] = res["mask_cer_t"].to_numpy()
    panel_save["in_cdidii_sample"] = res["mask_cdidii_t"].to_numpy()
    # income_group travels with the panel so a reader can stratify without
    # recomputing the cuts; "unknown" if step I3 was skipped or a tract had no
    # ACS income match.
    panel_save["income_group"] = (income_groups_t.to_numpy() if income_groups_t is not None
                                  else "unknown")
    panel_save.to_parquet(panel_out, index=False)

    # dyn_panel_unit: the change input, one row per 07b unit, with the same
    # flags, keyed unit_id.
    unit_save = panel.copy()
    unit_save["vintage_mode"] = VINTAGE_MODE
    unit_save["in_cer_sample"] = mask_cer.to_numpy()
    unit_save["in_cdidii_sample"] = mask_cdidii.to_numpy()
    unit_save["income_group"] = (income_groups.to_numpy() if income_groups is not None
                                 else "unknown")
    unit_save = unit_save.rename(columns={PANEL_TRACT_KEY: "unit_id"})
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
    """Write this run's provenance manifest to OUT_MANIFEST under RUN_ROOT.

    The fixed part comes from core_io.stage_manifest, so the manifest has
    the same shape as every other stage's.

    Parameters
    ----------
    base_dir : str
        Repository root.
    inputs : list of core_io.StageInput
        The declared inputs; those that exist are recorded.
    outputs : list of str
        Project-relative paths written.
    runtime_s : float
        Runtime in seconds.
    git : dict
        Git state from require_clean_working_tree.
    stale : list of dict
        Stale inputs accepted under --force.
    declared : list of dict
        Declared-input records from validate_inputs.

    Returns
    -------
    str
        Project-relative path of the manifest.
    """
    # Under RUN_ROOT: the repository root on the primary pass.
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
                [i.path for i in inputs if os.path.exists(i.path)]),   # primary-tree reads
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
    """Run the stage: checks, pipeline, outputs and manifest.

    Parameters
    ----------
    allow_dirty : bool, default False
        Whether to run on a dirty git working tree.
    force : bool, default False
        Whether to run with a stale declared input.
    """
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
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

    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
