"""
08_CER_CDI_DII_INDICATORS.PY — Dynamic coverage-erosion indicators
==================================================================
Level-2 dynamic indicators (extensive + intensive margin), a companion to the
static FIAR (07_fiar.py). Descriptive only — the FIAR x CER affordability-
response link is a separate, later script.

INPUT
-----
  data/processed/nfip_sfh_analysis.parquet   produced by 03_nfip_filters_applied.py
  data/raw/tab20_tract20_tract10_natl.txt    Census 2020<->2010 tract relationship
                                             file (area weights); required for the
                                             VINTAGE_MODE="crosswalk" headline. Same
                                             file 07_ACSNFIPMatch.py (crosswalk rescue)
                                             and 09b_SQ1_robustness.py (ROB4) use.

OUTPUT  ({geo} = GEO_LEVEL, {scope} = "national" or the SCOPE tag, e.g. "fl", "fl+az")
------
  dyn_indicators_{geo}_{scope}.csv       CER, CDI, DII_building, DII_contents,
                                         DII_combined, CTU + county-bootstrap CI
  dyn_distribution_{geo}_{scope}.csv     Step F indicator distributions + margin
                                         decomposition
  dyn_deductible_dist_{geo}_{scope}.csv  Step F deductible levels, both years
  dyn_robustness_grid_{scope}.csv        Step G full parameter grid
  dyn_spatial_{geo}_{scope}.csv          Moran's I, effective cluster count
  dyn_fl_az.csv                          Step I FL vs AZ (both tests; only when the
                                         sample holds both states)
  dyn_coastal_inland_{scope}.csv         Step I2 coastal vs inland STATE groups (only
                                         when the FEMA NRI is present and both groups
                                         have >= 2 states)
  dyn_income_group_{scope}.csv           Step I3 low/medium/high income-tercile groups:
                                         per indicator x group pooled aggregate + county-
                                         cluster CI, county median, and low-vs-high MWU
                                         (only when the ACS income file is present)
  dyn_income_levels_{scope}.csv          Step I3b absolute LEVELS per income tercile (+ ALL):
                                         policy count, cumulated total coverage $ and
                                         cumulated building/contents/combined deductible $,
                                         and contents take-up share in each year with the
                                         Y0->Y1 change (raw magnitudes behind the Step I3
                                         indicators; same ACS-file condition)
  dyn_panel_tract.parquet                outer panel: counts/sums both years, margin
                                         class, vintage flag, in_cer/in_cdidii sample
                                         flags, income_group — feeds 14_figures.py and
                                         the later FIAR x CER work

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
  DII_combined is take-up-confounded: a falling contents take-up (CTU) mechanically
  lowers Dk even if both components rise. Read it next to DII_building, DII_contents
  and CTU — the three singles decompose the combined movement.

VERIFY-FLAGS (resolved against the codebase/data on 2026-07-03; see brief §9)
------------
  V2  CT county roll-up: Connecticut's 8 legacy counties were replaced by 9 planning
      regions in the 2020 boundary universe, so a 2010->2020 split does NOT nest
      within a stable county there. The FL/AZ analysis states are unaffected; for the
      national run, CT county/state roll-ups carry the same caveat as 07_fiar.py.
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

LIMITATION (inherited from 07_fiar.py — not fixable with this data)
----------
  The redacted NFIP data carry no stable property identifier. Within-year renewals
  double-count; a mid-year cancellation still counts as in force. YoY differences net
  this only if renewal/cancellation timing is stable Y0->Y1 (a residual CER threat from
  RR2.0-transition timing shifts). Framed as policies-in-force at unit level.
"""

# =============================================================
# IMPORTS
# =============================================================
import math
import sys
import os
import io
import functools
import contextlib
from typing import Any, cast

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import (
    YEARS,
    RAW_DATA_DIR,
    PROCESSED_DATA_DIR,
    MIN_POLICIES_PER_TRACT,
)

import numpy as np
import pandas as pd
import duckdb

# =============================================================
# TOP-OF-FILE CONFIGURATION  (brief §2; all logged to the run header
# and embedded in output filenames)
# =============================================================

# ----- Geographic scope & reporting level -----
GEO_LEVEL = "tract"      # {"tract","county","state","national"} (tract = headline, P1)
# States this run covers, by 2-letter USPS abbreviation (NOT numeric FIPS) or the
# literal "NATIONAL" (all 50 states + DC). A single entry or a list of several
# (combined into one sample) — abbreviations mirror 09_fiar_response.py /
# 10_threshold_reg.py:
#   "NATIONAL"      all states (default)
#   "FL"            Florida only
#   ["FL", "AZ"]    Florida and Arizona, combined into one sample
SCOPE: "str | list[str]" = "NATIONAL"

# ----- Estimands -----
WEIGHTING      = "policy"   # primary; "equal" also reported (P4)
ROBUST_STAT    = "mean"     # primary; "median" + "trim10" also reported (P5)
DII_SIGN       = +1         # LOCKED: positive = deductible increase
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
NRI_FILENAME           = "NRI_Table_CensusTracts.csv"   # FEMA NRI -> coastal/inland split (Step I2)
# ACS analysis file (06_acs_filters_applied.py) -> tract median_hh_income for the
# income-group split (Step I3). Keyed on the 11-digit fips11 (2020 tract geography for
# the 2020+ ACS 5-year vintages, so it joins directly onto the panel's fips11_2020).
ACS_ANALYSIS_FILENAME_TMPL = "acs_analysis_{year}.parquet"

# Income-group split (Step I3): low/medium/high tracts by POLICY-WEIGHTED national
# terciles of tract median household income (B19013). Policy-weighted so each group holds
# ~1/3 of BASELINE in-force policies -- comparable slices of the insured market, not of the
# raw tract count. Income is the FIAR denominator, so this is the descriptive cut that
# probes the endogeneity caveat in 09_fiar_response.py (income drives retention both
# through the affordability ratio and directly).
INCOME_GROUPS: list[str] = ["low", "medium", "high"]

# US territory state FIPS — no ACS/analysis geography; dropped like 07_fiar.py.
TERRITORY_STATE_FIPS: set[str] = {"60", "66", "69", "72", "78"}

# 2-digit Census state FIPS -> 2-letter postal abbreviation (mirrors 07_fiar.py).
FIPS_TO_STATE_ABBR: dict[str, str] = {
    "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO",
    "09": "CT", "10": "DE", "11": "DC", "12": "FL", "13": "GA", "15": "HI",
    "16": "ID", "17": "IL", "18": "IN", "19": "IA", "20": "KS", "21": "KY",
    "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI", "27": "MN",
    "28": "MS", "29": "MO", "30": "MT", "31": "NE", "32": "NV", "33": "NH",
    "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH",
    "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD",
    "47": "TN", "48": "TX", "49": "UT", "50": "VT", "51": "VA", "53": "WA",
    "54": "WV", "55": "WI", "56": "WY",
    "60": "AS", "66": "GU", "69": "MP", "72": "PR", "78": "VI",
}

# Inverse lookup (2-letter USPS abbreviation -> 2-digit state FIPS) for resolving SCOPE.
STATE_ABBR_TO_FIPS: dict[str, str] = {abbr: fips for fips, abbr in FIPS_TO_STATE_ABBR.items()}

# Type alias for the attrition log: (filter_id, description, n_removed, n_remaining)
AttritionLog = list[tuple[str, str, int, int]]

# The numeric columns that flow through crosswalk allocation and roll-up. All are
# extensive (counts or sums), so fractional area-weight allocation is valid and
# summing across many-to-one merges is correct. Means are recomputed from these.
SUM_COLS: list[str] = [
    "n_policies", "n_contents", "n_ded_b", "n_ded_c",
    "cov_sum", "ded_b_sum", "ded_c_sum", "ded_k_sum",
]

# The six coverage-erosion indicators — the SINGLE source for their order, full
# names and plain-English meaning. Every console table reads its labels from here,
# so the printed output explains itself. Convention (LOCKED): for ALL six a
# POSITIVE value is adverse, i.e. coverage erosion. (name, one-line meaning.)
INDICATOR_META: dict[str, tuple[str, str]] = {
    "CER":          ("Coverage Erosion Rate",          "share of policies lost Y0->Y1"),
    "CDI":          ("Coverage Decline Index",         "drop in mean $ coverage per policy"),
    "DII_building": ("Deductible Increase (building)", "rise in mean building deductible"),
    "DII_contents": ("Deductible Increase (contents)", "rise in mean contents deductible"),
    "DII_combined": ("Deductible Increase (combined)", "rise in mean total deductible"),
    "CTU":          ("Contents Take-Up fall",          "drop in share buying contents cover"),
}
# Canonical indicator order, derived from INDICATOR_META so the two never drift.
_INDICATORS: list[str] = list(INDICATOR_META)


# =============================================================
# HELPERS  (pattern mirrors 03_/07_)
# =============================================================

def apply_filter(
    df: pd.DataFrame,
    mask: "pd.Series[bool]",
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
    n_start: "int | None" = None,
    n_final: "int | None" = None,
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
    print(f"  {'-' * 100}")
    for fid, desc, removed, remaining in attrition_log:
        pct_removed   = 100 * removed   / n_start if n_start else 0.0
        pct_remaining = 100 * remaining / n_start if n_start else 0.0
        removed_str = f"{removed:+,}" if removed < 0 else f"{removed:,}"
        print(f"  {fid:<12} {desc:<50} {removed_str:>10} "
              f"{pct_removed:>8.2f}% {remaining:>11,} {pct_remaining:>8.2f}%")
    print(f"  {'-' * 100}")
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
    """
    with contextlib.redirect_stdout(io.StringIO()):
        yield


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


def _indicator_table(values: "dict[str, float]",
                     ci: "dict[str, tuple[float, float]] | None" = None,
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
    for code in _INDICATORS:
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


def _print_df(df: pd.DataFrame, cols: "list[str] | None" = None,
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


def _print_comparison(df: pd.DataFrame, key_col: str, groups: "list[str]",
                      agg_col: str, test_row: str, p_col: str,
                      test_title: str, indent: str = "    ") -> None:
    """
    Compact per-indicator group comparison — the readable replacement for the wide
    raw-DataFrame dump used by Steps I / I2 / I3. One row per indicator; one column
    per group holding that group's POOLED aggregate; then the group-vs-group test
    p-value and a '*' when p < 0.05. The full per-group detail (CIs, medians, counts)
    still goes to the CSV; here we show only the comparison the step is actually making.

      df       results frame from fl_az_tests / coastal_inland_tests / income_group_tests
      key_col  column naming the group ("state" or "group")
      groups   descriptive group labels to show as columns (e.g. ["low","medium","high"])
      agg_col  pooled-aggregate column ("state_aggregate" or "pooled_aggregate")
      test_row key_col value of the Mann-Whitney row (e.g. "low_vs_high_MWU")
      p_col    p-value column to show (Holm-adjusted where available)
    """
    gw = 11
    head = f"{'indicator':<14}" + "".join(f"{g:>{gw}}" for g in groups)
    head += f"{test_title + ' p':>16}"
    print(indent + head)
    print(indent + "-" * len(head))
    for name in _INDICATORS:
        sub = df[df["indicator"] == name]
        cells = ""
        for g in groups:
            row = sub[sub[key_col] == g]
            v = float(row[agg_col].iloc[0]) if len(row) and pd.notna(row[agg_col].iloc[0]) else float("nan")
            cells += f"{v:>+{gw}.4f}" if np.isfinite(v) else f"{'--':>{gw}}"
        trow = sub[sub[key_col] == test_row]
        p = float(trow[p_col].iloc[0]) if len(trow) and pd.notna(trow[p_col].iloc[0]) else float("nan")
        if np.isfinite(p):
            sig = " *" if p < 0.05 else "  "
            ptxt = f"{p:>14.3f}{sig}"
        else:
            ptxt = f"{'--':>16}"
        print(indent + f"{name:<14}" + cells + ptxt)
    print(indent + "values = pooled ratio-of-sums per group;  '*' = p < 0.05 (full detail in the CSV)")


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
    """SQL expression for per-policy coverage under the requested scope (P3)."""
    if cov_scope == "building":
        return "totalBuildingInsuranceCoverage"
    if cov_scope != "total":
        raise ValueError(f"COVERAGE_SCOPE must be 'total' or 'building', got {cov_scope!r}")
    contents = "COALESCE(totalContentsInsuranceCoverage, 0)"
    if contents_cap is not None:
        contents = f"LEAST({contents}, {contents_cap})"
    return f"totalBuildingInsuranceCoverage + {contents}"


def _trimmed_mean(a: np.ndarray, prop: float = 0.10) -> float:
    """Symmetric proportion-trimmed mean (default 10% each tail)."""
    a = np.sort(a[np.isfinite(a)])
    n = len(a)
    k = int(np.floor(n * prop))
    core = a[k:n - k] if n - 2 * k > 0 else a
    return float(np.mean(core)) if len(core) else float("nan")


def _weighted_quantiles(values: np.ndarray, weights: np.ndarray,
                        qs: "list[float]") -> np.ndarray:
    """
    Weighted quantiles of *values* (weight *weights*) at probability levels *qs*, by
    cumulative-weight interpolation. Used to cut tracts into policy-weighted income
    terciles (weight = baseline in-force policies), so each group carries an equal share
    of the insured market rather than an equal number of tracts. NaN/negative-weight
    entries are dropped; returns NaN levels if nothing valid remains.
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


# =============================================================
# STEP A — per-year tract aggregates
# =============================================================

def aggregate_year(
    con: duckdb.DuckDBPyConnection,
    nfip_path: str,
    year: int,
    cov_scope: str,
    contents_cap: float | None,
) -> pd.DataFrame:
    """
    Step A: one DuckDB pass — filter to policies in force during *year* and
    aggregate to census-tract level, emitting the extensive counts and the
    coverage/deductible SUMS that the ratio-of-sums roll-up needs.

    A policy is in force in year Y iff
        policyEffectiveDate <= 'Y-12-31' AND policyTerminationDate >= 'Y-01-01'
    (same condition as 00_nfip_data_load.py / 07_fiar.py).

    Deductible means use non-null-code counts as their denominators (n_ded_b,
    n_ded_c) so a NULL deductible code is ignored, never mapped to a value (V9).

    Returns one row per raw census tract with SUM_COLS + share_contents + year;
    fips11 normalisation and the state derivation happen in the caller.
    """
    cov_expr = _coverage_expr(cov_scope, contents_cap)
    ded_b = _deductible_case_sql("buildingDeductibleCode")
    ded_c = _deductible_case_sql("contentsDeductibleCode")
    has_c = "totalContentsInsuranceCoverage > 0"

    query = f"""
    SELECT
        censusTract                                                      AS fips11_raw,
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
    FROM read_parquet('{nfip_path}')
    WHERE policyEffectiveDate  <= '{year}-12-31'
      AND policyTerminationDate >= '{year}-01-01'
    GROUP BY censusTract
    """
    df = con.execute(query).df()

    # Normalise the tract key: strip any decimal suffix, zero-pad to 11 (brief §1).
    df["fips11"]     = df["fips11_raw"].astype(str).str.split(".").str[0].str.zfill(11)
    df["state_fips"] = df["fips11"].str[:2]
    df["share_contents"] = df["n_contents"] / df["n_policies"]
    print(f"  Year {year} [{cov_scope}]: {len(df):,} tracts, "
          f"{int(df['n_policies'].sum()):,} in-force policies, "
          f"{int(df['n_contents'].sum()):,} with contents")
    return df


# =============================================================
# STEP B — 2010->2020 crosswalk harmonisation (P1 headline)
# =============================================================

@functools.lru_cache(maxsize=None)
def _load_crosswalk(crosswalk_path: str) -> "tuple[pd.DataFrame, frozenset[str], frozenset[str]]":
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


@functools.lru_cache(maxsize=None)
def _load_coastal_state_fips(nri_csv_path: str) -> "frozenset[str]":
    """
    Coastal states, cached by path: a state is COASTAL if >=1 census tract has
    CFLD_EALT > 0 (coastal-flood expected annual loss) in the FEMA NRI -- the SAME
    data-derived classification as 11_SQ3_comparison.py's _coastal_states_from_nri
    (copied, not imported; numbered scripts are self-contained). Returns 2-digit
    state FIPS, territories excluded.
    """
    df = pd.read_csv(nri_csv_path, usecols=["STATEFIPS", "CFLD_EALT"], low_memory=False)
    df["STATEFIPS"] = df["STATEFIPS"].astype(str).str.zfill(2)
    df = df[~df["STATEFIPS"].isin(TERRITORY_STATE_FIPS)]
    return frozenset(df.loc[df["CFLD_EALT"] > 0, "STATEFIPS"].unique())


def crosswalk_harmonize(
    df_year: pd.DataFrame,
    crosswalk_path: str,
    xwalk_weight: str,
    vintage_mode: str,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """
    Step B: harmonise every tract's fips11 to 2020 tract geography.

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

    Splits/merges nest within counties (2010 and 2020 tracts share the county FIPS,
    except CT's planning-region reorg — V2), so county/state roll-ups and the
    county-cluster bootstrap are unaffected by allocation.

    Returns (harmonised df keyed by fips11_2020 with an xwalk_type column, class counts).
    """
    if xwalk_weight == "hu":
        raise NotImplementedError(
            "XWALK_WEIGHT='hu' (NHGIS housing-unit crosswalk) is not wired in; the "
            "repo ships only the Census relationship file's land-area weight. "
            "Use XWALK_WEIGHT='area' or add the NHGIS crosswalk (V6)."
        )
    if xwalk_weight != "area":
        raise ValueError(f"XWALK_WEIGHT must be 'area' or 'hu', got {xwalk_weight!r}")

    year = int(df_year["year"].iloc[0])

    if vintage_mode == "all":
        out = df_year.copy()
        out["fips11_2020"] = out["fips11"]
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
    direct["fips11_2020"] = direct["fips11"]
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
                       "xwalk_type"] + SUM_COLS].reset_index(drop=True), counts

    # --- split tracts: allocate across 2020 successors by area weight ---
    allocated_frames = [direct[["fips11_2020", "year", "xwalk_type"] + SUM_COLS]]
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
        for c in SUM_COLS:
            merged[c] = merged[c] * merged["w"]
        merged["fips11_2020"] = merged["GEOID_TRACT_20"]
        merged["xwalk_type"]  = "split"
        allocated_frames.append(merged[["fips11_2020", "year", "xwalk_type"] + SUM_COLS])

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


def _collapse_to_2020_key(df_harm: pd.DataFrame) -> pd.DataFrame:
    """Sum allocated fractional rows to one row per harmonised 2020 tract."""
    agg = {c: "sum" for c in SUM_COLS}
    g = df_harm.groupby("fips11_2020", as_index=False).agg(agg)
    g["state_fips"] = g["fips11_2020"].str[:2]
    g["share_contents"] = np.where(g["n_policies"] > 0, g["n_contents"] / g["n_policies"], np.nan)
    return g


# =============================================================
# STEP C — outer panel (zero-fill) + margin classification
# =============================================================

def build_panel(y0: pd.DataFrame, y1: pd.DataFrame) -> pd.DataFrame:
    """
    Step C: OUTER join the two harmonised years on fips11_2020 and classify the
    extensive margin. An outer (not inner) join is essential: exits (Y0>0, Y1==0)
    are the sharpest erosion signal and exactly what an inner join would delete.

      stable : n_y0 > 0 AND n_y1 > 0
      exit   : n_y0 > 0 AND n_y1 == 0  -> CER = 1.0; CDI/DII undefined
      entry  : n_y0 == 0 AND n_y1 > 0  -> all rates undefined (no Y0 denom); count only
    """
    y0 = y0.add_suffix("_y0").rename(columns={"fips11_2020_y0": "fips11_2020"})
    y1 = y1.add_suffix("_y1").rename(columns={"fips11_2020_y1": "fips11_2020"})
    panel = y0.merge(y1, on="fips11_2020", how="outer")

    for c in SUM_COLS:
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

def sample_mask(panel: pd.DataFrame, rule: str, min_policies: int) -> "pd.Series":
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

# =============================================================
# CANONICAL INDICATOR FORMULAS (single source of truth)
# =============================================================
# The six coverage-erosion indicators are defined ONCE, here, and reused by every
# computation site: the vectorized geo rollup (_ratio_of_sums_indicators) and both
# county-cluster bootstraps (county_bootstrap, _state_county_bootstrap). To add or
# retire an indicator, edit _indicators_from_component_sums and _INDICATORS -- the
# three sites can then never silently drift apart. The primitives are shape-agnostic:
# identical formulas and NaN semantics whether given numpy arrays (one value per geo
# unit, the rollup) or scalar sums (one bootstrap resample).

def _safe_ratio(numerator: Any, denominator: Any) -> Any:
    """
    numerator / denominator, NaN wherever denominator <= 0 -- a zero/empty
    denominator yields NaN, never a fabricated finite value. Shape-agnostic:
    array-like in -> ndarray out; scalar in -> numpy scalar out (so the vectorized
    rollup and the scalar bootstrap loops share one definition).
    """
    num = np.asarray(numerator, dtype=float)
    den = np.asarray(denominator, dtype=float)
    result = np.divide(num, den,
                       out=np.full(np.broadcast_shapes(num.shape, den.shape), np.nan),
                       where=den > 0)
    return result if result.ndim else result[()]


def _signed_rel_change(base: Any, later: Any, sign: float = 1.0) -> Any:
    """
    Signed relative change sign * (later - base) / base, NaN where base <= 0.
    sign = -1 makes a DECLINE read positive (CER/CDI: positive = erosion); sign = +1
    makes a RISE read positive (DII: positive = deductible increase).
    """
    base_arr = np.asarray(base, dtype=float)
    later_arr = np.asarray(later, dtype=float)
    return _safe_ratio(sign * (later_arr - base_arr), base_arr)


def _indicators_from_component_sums(cer_p0: Any, cer_p1: Any, sums: Any) -> dict[str, Any]:
    """
    The six indicators from summed components -- the one place their formulas live.

    CER is computed from the CER-sample policy counts (cer_p0, cer_p1); every
    intensive-margin indicator from *sums*, a mapping (dict OR DataFrame) of the
    CDI/DII/CTU-sample component sums keyed "{col}_{y0|y1}" for col in SUM_COLS.
    When one sample feeds every indicator (the geo rollup and the per-state
    bootstrap), pass the same policy counts as cer_p0/cer_p1 and inside *sums*.

    Means: coverage = cov_sum / n_policies; building deductible = ded_b_sum / n_ded_b;
    contents deductible = ded_c_sum / n_ded_c (holders only); combined deductible =
    ded_k_sum / n_ded_b -- NOT / n_policies: ded_k_sum is NULL exactly when the building
    code is (~0.14% of policies), so n_ded_b is the denominator-consistent count (matches
    Db/Dc, and the "combined" variant in deductible_distribution which also drops NULL
    building codes); contents take-up = n_contents / n_policies. Every division is
    guarded (-> NaN) by _safe_ratio.
    """
    p0, p1 = sums["n_policies_y0"], sums["n_policies_y1"]
    cov_mean0, cov_mean1 = _safe_ratio(sums["cov_sum_y0"], p0),   _safe_ratio(sums["cov_sum_y1"], p1)
    ded_bldg0, ded_bldg1 = _safe_ratio(sums["ded_b_sum_y0"], sums["n_ded_b_y0"]), _safe_ratio(sums["ded_b_sum_y1"], sums["n_ded_b_y1"])
    ded_cont0, ded_cont1 = _safe_ratio(sums["ded_c_sum_y0"], sums["n_ded_c_y0"]), _safe_ratio(sums["ded_c_sum_y1"], sums["n_ded_c_y1"])
    ded_comb0, ded_comb1 = _safe_ratio(sums["ded_k_sum_y0"], sums["n_ded_b_y0"]), _safe_ratio(sums["ded_k_sum_y1"], sums["n_ded_b_y1"])
    takeup0,   takeup1   = _safe_ratio(sums["n_contents_y0"], p0), _safe_ratio(sums["n_contents_y1"], p1)
    return {
        "CER":          _signed_rel_change(cer_p0, cer_p1, sign=-1.0),        # fewer policies = erosion
        "CDI":          _signed_rel_change(cov_mean0, cov_mean1, sign=-1.0),  # thinner coverage = positive
        "DII_building": DII_SIGN * _signed_rel_change(ded_bldg0, ded_bldg1, sign=1.0),
        "DII_contents": DII_SIGN * _signed_rel_change(ded_cont0, ded_cont1, sign=1.0),
        "DII_combined": DII_SIGN * _signed_rel_change(ded_comb0, ded_comb1, sign=1.0),
        "CTU":          takeup0 - takeup1,                                    # take-up fall positive
    }


def _ratio_of_sums_indicators(g: pd.DataFrame) -> pd.DataFrame:
    """
    Vectorized ratio-of-sums indicators from a frame of already-summed columns
    (one row per geo unit; columns SUM_COLS x {_y0,_y1}), plus the descriptive
    P_y0/P_y1 and contents-take-up columns the distribution and figure steps read.
    Indicator formulas are delegated to _indicators_from_component_sums (single
    source of truth); a single sample feeds all six here, so the CER-sample policy
    counts equal the intensive-margin ones.
    """
    p0, p1 = g["n_policies_y0"], g["n_policies_y1"]
    out = pd.DataFrame({"geo_key": g["geo_key"].to_numpy()})
    out["n_tracts"] = g["n_tracts"].to_numpy() if "n_tracts" in g else np.nan
    out["P_y0"], out["P_y1"] = p0.to_numpy(), p1.to_numpy()
    for name, values in _indicators_from_component_sums(p0, p1, g).items():
        out[name] = values
    out["share_contents_y0"] = _safe_ratio(g["n_contents_y0"], p0)
    out["share_contents_y1"] = _safe_ratio(g["n_contents_y1"], p1)
    return out


def _geo_key(panel: pd.DataFrame, geo_level: str) -> "pd.Series":
    """Map the panel to the reporting key for GEO_LEVEL."""
    if geo_level == "tract":
        return panel["fips11_2020"]
    if geo_level == "county":
        return panel["county_fips"]
    if geo_level == "state":
        return panel["state_fips"]
    if geo_level == "national":
        return pd.Series(["ALL"] * len(panel), index=panel.index)
    raise ValueError(f"GEO_LEVEL must be tract/county/state/national, got {geo_level!r}")


def rollup_geo(panel: pd.DataFrame, mask: "pd.Series", geo_level: str) -> pd.DataFrame:
    """Sum SUM_COLS to the geo key over the masked panel, then compute indicators."""
    sub = panel[mask].copy()
    sub["geo_key"] = _geo_key(sub, geo_level)
    cols = [f"{c}_{y}" for c in SUM_COLS for y in ("y0", "y1")]
    g = sub.groupby("geo_key", as_index=False)[cols].sum()
    # n_tracts via a keyed merge (NOT positional): join on geo_key so the count can never
    # misalign with the summed rows even if group ordering ever changed.
    sizes = sub.groupby("geo_key", as_index=False).size().rename(columns={"size": "n_tracts"})
    g = g.merge(sizes, on="geo_key", how="left")
    return _ratio_of_sums_indicators(g)


def tract_level_indicators(panel: pd.DataFrame, mask: "pd.Series") -> pd.DataFrame:
    """Per-tract indicators (geo_key = tract) for equal-weight summaries / distributions."""
    sub = panel[mask].copy()
    sub["geo_key"] = sub["fips11_2020"]
    sub["n_tracts"] = 1
    return _ratio_of_sums_indicators(sub)


def aggregate_indicators(panel: pd.DataFrame, mask_cer: "pd.Series",
                         mask_cdidii: "pd.Series") -> dict[str, float]:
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

def margin_decomposition(panel: pd.DataFrame, mask_cer: "pd.Series") -> dict[str, float]:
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
# STEP F — indicator distributions + deductible levels
# =============================================================
# (_INDICATORS / INDICATOR_META are defined once near the top, in CONSTANTS.)


def indicator_distribution(tract_ind_cer: pd.DataFrame,
                           tract_ind_cdidii: pd.DataFrame) -> pd.DataFrame:
    """
    Step F: distribution of each indicator across the reporting units (tract-
    level here). CER on the CER sample; CDI/DII/CTU on the CDI/DII sample.
    Reports N, mean, median, SD, P10/25/50/75/90, min/max, share_eroding.
    """
    rows = []
    for name in _INDICATORS:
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
            "share_eroding": float(np.mean(a > 0)),
            # "mean"/"median" above ARE the equal-weighted values; only the trimmed
            # mean adds information (P5's third central-tendency variant).
            "trim10": _summ_stat(a, "trim10"),
        })
    return pd.DataFrame(rows)


def deductible_distribution(con: duckdb.DuckDBPyConnection, nfip_path: str,
                            state_filter: "list[str] | None") -> pd.DataFrame:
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
    state_clause = ""
    if state_filter is not None:
        fips_in = ", ".join(f"'{f}'" for f in state_filter)
        state_clause = f"AND LEFT(LPAD(CAST(censusTract AS VARCHAR), 11, '0'), 2) IN ({fips_in})"
    ded_b = _deductible_case_sql("buildingDeductibleCode")
    ded_c = _deductible_case_sql("contentsDeductibleCode")

    rows = []
    for year in (Y0, Y1):
        base_where = (f"policyEffectiveDate <= '{year}-12-31' "
                      f"AND policyTerminationDate >= '{year}-01-01' {state_clause}")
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
                FROM read_parquet('{nfip_path}')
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
            modal = float(dist.sort_values("n", ascending=False)["ded_amt"].iloc[0])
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

def _rows_by_group(keys: np.ndarray) -> "tuple[np.ndarray, dict[Any, np.ndarray]]":
    """
    (uniq_keys, {key -> ascending row indices}) for cluster resampling, built in
    O(n log n) via one argsort + searchsorted -- far cheaper than a per-key np.where
    when there are thousands of groups (the county bootstrap runs once per grid cell).
    uniq is np.unique's sorted order and each key maps to exactly the row indices np.where
    would give, so the resampled draws and sums are byte-identical to the per-key version.
    """
    uniq = np.unique(keys)
    order = np.argsort(keys, kind="stable")
    sorted_keys = keys[order]
    lo = np.searchsorted(sorted_keys, uniq, side="left")
    hi = np.searchsorted(sorted_keys, uniq, side="right")
    return uniq, {uniq[i]: order[lo[i]:hi[i]] for i in range(len(uniq))}


def county_bootstrap(panel: pd.DataFrame, mask_cer: "pd.Series", mask_cdidii: "pd.Series",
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
    uniq, county_to_rows = _rows_by_group(panel["county_fips"].to_numpy())
    cer_arr = mask_cer.to_numpy()
    cdi_arr = mask_cdidii.to_numpy()

    sum_cols = [f"{c}_{y}" for c in SUM_COLS for y in ("y0", "y1")]
    M = panel[sum_cols].to_numpy(dtype=float)
    idx = {name: i for i, name in enumerate(sum_cols)}

    def indicators_from_rows(rows_cer: np.ndarray, rows_cdi: np.ndarray) -> dict[str, Any]:
        # CER comes from its own (exit-retaining) sample; CDI/DII/CTU from the
        # balanced sample. Shared indicator formulas keep this in lock-step with the
        # vectorized rollup -- see _indicators_from_component_sums.
        def col(rows: np.ndarray, name: str) -> float: return float(M[rows, idx[name]].sum())
        cdi_sums = {name: col(rows_cdi, name) for name in sum_cols}
        return _indicators_from_component_sums(
            col(rows_cer, "n_policies_y0"), col(rows_cer, "n_policies_y1"), cdi_sums)

    rng = np.random.default_rng(seed)
    keys = list(_INDICATORS)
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
                          mask: "pd.Series", n_perm: int, seed: int) -> dict[str, float]:
    """
    County-block "Moran's I" of tract-level CER with a permutation p-value -- a
    DISCLOSURE that justifies the county cluster bootstrap. It is NOT a test on erosion,
    and (see below) NOT fine geographic autocorrelation.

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

def _mwu_normal_approx(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Two-sided Mann-Whitney U with tie-corrected normal-approx p (mirrors 07_fiar.py)."""
    x = x[np.isfinite(x)]; y = y[np.isfinite(y)]
    nx, ny = len(x), len(y)
    if nx == 0 or ny == 0:
        return float("nan"), float("nan")
    combined = np.concatenate([x, y])
    ranks = combined.argsort().argsort() + 1.0
    u1 = ranks[:nx].sum() - nx * (nx + 1) / 2.0
    _, tc = np.unique(combined, return_counts=True)
    N = nx + ny
    var_u = (nx * ny / (N * (N - 1))) * ((N ** 3 - N) / 12.0 - (tc ** 3 - tc).sum() / 12.0)
    z = (u1 - nx * ny / 2.0) / math.sqrt(max(var_u, 1e-12))
    p = 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))
    return float(u1), float(p)


def fl_az_tests(panel: pd.DataFrame, mask_cer: "pd.Series", mask_cdidii: "pd.Series",
                n_boot: int, seed: int) -> pd.DataFrame:
    """
    Step I: FL (12) vs AZ (04), both tests (P6).

    (1) County-as-unit test — each county's own CER/CDI/DII is one observation;
        FL (67 counties) vs AZ (15) distributions via Mann-Whitney. Legitimate
        because the unit is the county, not the state. Caveats (stated in output):
        counties within a state are spatially correlated (effective n < nominal),
        and AZ's nominal 15 (fewer after MIN_POLICIES) is thin -> suggestive only.
    (2) Descriptive — each state's aggregate indicator with a within-state
        county-bootstrap CI, plus the county-level distributions.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for name, indicator_sample in [("CER", mask_cer)] + [(n, mask_cdidii) for n in _INDICATORS if n != "CER"]:
        for state_fips, state in [("12", "FL"), ("04", "AZ")]:
            m = indicator_sample & (panel["state_fips"] == state_fips)
            county_ind = rollup_geo(panel, m, "county")
            vals = county_ind[name].to_numpy(dtype=float)
            vals = vals[np.isfinite(vals)]
            # aggregate (state ratio-of-sums) + within-state county bootstrap CI
            agg = rollup_geo(panel, m, "state")
            point = float(agg[name].iloc[0]) if len(agg) else float("nan")
            ci_lo, ci_hi = _state_county_bootstrap(panel, m, name, n_boot, rng)
            rows.append({
                "indicator": name, "state": state,
                "n_counties_eff": int(len(vals)),
                "county_median": float(np.median(vals)) if len(vals) else np.nan,
                "county_mean": float(np.mean(vals)) if len(vals) else np.nan,
                "state_aggregate": point,
                "agg_ci_lo": ci_lo, "agg_ci_hi": ci_hi,
            })
        # Mann-Whitney on the two county distributions.
        fl_vals = rollup_geo(panel, indicator_sample & (panel["state_fips"] == "12"), "county")[name].to_numpy(dtype=float)
        az_vals = rollup_geo(panel, indicator_sample & (panel["state_fips"] == "04"), "county")[name].to_numpy(dtype=float)
        u, p = _mwu_normal_approx(fl_vals, az_vals)
        rows.append({
            "indicator": name, "state": "FL_vs_AZ_MWU",
            "n_counties_eff": int(np.isfinite(fl_vals).sum() + np.isfinite(az_vals).sum()),
            "mwu_U": u, "mwu_p": p,
        })
    return pd.DataFrame(rows)


def _state_county_bootstrap(panel: pd.DataFrame, mask: "pd.Series", indicator: str,
                            n_boot: int, rng: np.random.Generator) -> tuple[float, float]:
    """Within-state county-cluster bootstrap CI for one state aggregate indicator."""
    sub = panel[mask]
    if len(sub) == 0:
        return float("nan"), float("nan")
    uniq, c2r = _rows_by_group(sub["county_fips"].to_numpy())
    sum_cols = [f"{c}_{y}" for c in SUM_COLS for y in ("y0", "y1")]
    M = sub[sum_cols].to_numpy(dtype=float)
    idx = {name: i for i, name in enumerate(sum_cols)}

    def one(rows: np.ndarray) -> float:
        # One resample, one sample for every indicator -> shared formulas, then pick
        # the requested one (unknown name -> NaN, as before).
        sums = {name: float(M[rows, idx[name]].sum()) for name in sum_cols}
        indicators = _indicators_from_component_sums(sums["n_policies_y0"], sums["n_policies_y1"], sums)
        return indicators.get(indicator, np.nan)

    boot = np.empty(n_boot)
    nC = len(uniq)
    for b in range(n_boot):
        draw = uniq[rng.integers(nC, size=nC)]
        rows = np.concatenate([c2r[c] for c in draw])
        boot[b] = one(rows)
    boot = boot[np.isfinite(boot)]
    if len(boot) == 0:
        return float("nan"), float("nan")
    return float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))


# =============================================================
# STEP I2 — coastal vs inland STATE GROUPS (state-as-unit)
# =============================================================

def _group_state_bootstrap(panel: pd.DataFrame, samp: "pd.Series", group_fips: "frozenset[str]",
                           indicator: str, n_boot: int, rng: np.random.Generator) -> tuple[float, float]:
    """
    State-cluster bootstrap CI for a state GROUP's ratio-of-sums aggregate: resample the
    group's STATES with replacement (the group's unit of independence) and recompute the
    pooled indicator each replicate. All rows in *samp* already belong to the indicator's
    sample, so the pooled statistic is a plain ratio-of-sums over the resampled states.
    """
    sub = panel[samp & panel["state_fips"].isin(group_fips)]
    if len(sub) == 0:
        return float("nan"), float("nan")
    uniq, s2r = _rows_by_group(sub["state_fips"].to_numpy())
    sum_cols = [f"{c}_{y}" for c in SUM_COLS for y in ("y0", "y1")]
    M = sub[sum_cols].to_numpy(dtype=float)
    idx = {n: i for i, n in enumerate(sum_cols)}

    def one(rows: np.ndarray) -> float:
        s = {n: float(M[rows, idx[n]].sum()) for n in sum_cols}
        return _indicators_from_component_sums(s["n_policies_y0"], s["n_policies_y1"], s).get(indicator, np.nan)

    boot = np.empty(n_boot)
    nS = len(uniq)
    for b in range(n_boot):
        draw = uniq[rng.integers(nS, size=nS)]
        boot[b] = one(np.concatenate([s2r[s] for s in draw]))
    boot = boot[np.isfinite(boot)]
    if len(boot) == 0:
        return float("nan"), float("nan")
    return float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))


def _holm_pvalues(pvals: "dict[str, float]") -> "dict[str, float]":
    """
    Holm-Bonferroni step-down adjusted p-values across a small fixed family of tests
    (monotone non-decreasing in sorted order, capped at 1.0). Non-finite p-values are
    excluded from the family and returned as NaN. Mirrors 10_threshold_reg.py's holm.
    """
    finite = {k: v for k, v in pvals.items() if np.isfinite(v)}
    items = sorted(finite.items(), key=lambda kv: kv[1])
    m = len(items)
    adj = {k: float("nan") for k in pvals}
    running = 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min((m - i) * p, 1.0))
        adj[k] = running
    return adj


def coastal_inland_tests(panel: pd.DataFrame, mask_cer: "pd.Series", mask_cdidii: "pd.Series",
                         coastal_fips: "frozenset[str]", n_boot: int, seed: int) -> pd.DataFrame:
    """
    Coastal vs inland STATE GROUPS -- the group-level companion to fl_az_tests.

    Grouping: COASTAL = states with any positive coastal-flood EAL (CFLD) in the FEMA NRI
    (the data-derived set, same rule as 11_SQ3_comparison.py); INLAND = the rest.

    UNIT OF ANALYSIS = STATE (deliberately, NOT county). Each state's ratio-of-sums
    aggregate is ONE observation, and the two groups are compared by Mann-Whitney. Using
    the state as the unit REMOVES the within-state spatial correlation that makes a
    county-as-unit test anti-conservative (the Step I caveat); the trade is a smaller n
    (states, not counties). Each group's POOLED ratio-of-sums is also reported, with a
    state-cluster bootstrap CI.

    Remaining, non-removable caveats: states within a group still share regional
    climate/regulatory exposure (not fully independent), and the pooled aggregate is
    dominated by the largest coastal states (FL, TX) -- read it beside the state median.

    Output rows per indicator: one "coastal", one "inland" (n_states, state_median,
    state_mean, pooled_aggregate, agg_ci_lo/hi), and one "coastal_vs_inland_MWU"
    (mwu_U, mwu_p, and mwu_p_holm -- Holm-corrected across the 6 indicators).
    """
    rng = np.random.default_rng(seed)
    panel_states = set(panel["state_fips"].unique()) - TERRITORY_STATE_FIPS
    coastal = frozenset(coastal_fips & panel_states)
    inland = frozenset(panel_states - coastal_fips)
    rows = []
    for name, samp in [("CER", mask_cer)] + [(n, mask_cdidii) for n in _INDICATORS if n != "CER"]:
        by_state = rollup_geo(panel, samp, "state")
        by_state = by_state[np.isfinite(by_state[name].to_numpy(dtype=float))]
        for group, gfips in [("coastal", coastal), ("inland", inland)]:
            vals = by_state.loc[by_state["geo_key"].isin(gfips), name].to_numpy(dtype=float)
            pooled = rollup_geo(panel, samp & panel["state_fips"].isin(gfips), "national")
            point = float(pooled[name].iloc[0]) if len(pooled) else float("nan")
            lo, hi = _group_state_bootstrap(panel, samp, gfips, name, n_boot, rng)
            rows.append({
                "indicator": name, "group": group, "n_states": int(len(vals)),
                "state_median": float(np.median(vals)) if len(vals) else np.nan,
                "state_mean": float(np.mean(vals)) if len(vals) else np.nan,
                "pooled_aggregate": point, "agg_ci_lo": lo, "agg_ci_hi": hi,
            })
        cvals = by_state.loc[by_state["geo_key"].isin(coastal), name].to_numpy(dtype=float)
        ivals = by_state.loc[by_state["geo_key"].isin(inland), name].to_numpy(dtype=float)
        u, p = _mwu_normal_approx(cvals, ivals)
        rows.append({"indicator": name, "group": "coastal_vs_inland_MWU",
                     "n_states": int(len(cvals) + len(ivals)), "mwu_U": u, "mwu_p": p})
    # Holm step-down correction across the 6 MWU tests (one per indicator), so the
    # coastal/inland comparison is defensible against multiple testing.
    p_holm = _holm_pvalues({r["indicator"]: r["mwu_p"]
                            for r in rows if r["group"] == "coastal_vs_inland_MWU"})
    for r in rows:
        if r["group"] == "coastal_vs_inland_MWU":
            r["mwu_p_holm"] = p_holm[r["indicator"]]
    return pd.DataFrame(rows)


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


def assign_income_groups(panel: pd.DataFrame, income_df: pd.DataFrame,
                         ref_mask: "pd.Series") -> "tuple[pd.Series, dict[str, Any]]":
    """
    Attach tract median household income to the panel and cut every tract into
    low/medium/high by POLICY-WEIGHTED national terciles of median_hh_income.

    The two cut points are computed ONCE over the reference sample *ref_mask* (the CER/
    baseline sample -- the broadest analysis universe, weight = baseline in-force policies
    n_policies_y0), then applied to classify all tracts. Each indicator later intersects
    these fixed groups with its own sample mask, so "low income" means the same set of
    tracts for CER, CDI and DII. Tracts with no ACS income match are labelled "unknown"
    and excluded from the comparison.

    Returns (group label Series aligned to panel.index, info dict: the two dollar cut
    points, per-group tract counts, and the count of income-unmatched analysis tracts).
    """
    inc = (panel[["fips11_2020"]]
           .merge(income_df, on="fips11_2020", how="left")["median_hh_income"].to_numpy())
    w = panel["n_policies_y0"].to_numpy(dtype=float)
    ref = ref_mask.to_numpy()
    lo_cut, hi_cut = _weighted_quantiles(inc[ref], w[ref], [1.0 / 3.0, 2.0 / 3.0])

    has_inc = np.isfinite(inc)
    group = np.full(len(panel), "unknown", dtype=object)
    group[has_inc & (inc <= lo_cut)]                      = "low"
    group[has_inc & (inc > lo_cut) & (inc <= hi_cut)]     = "medium"
    group[has_inc & (inc > hi_cut)]                       = "high"
    group_s = pd.Series(group, index=panel.index)

    info: dict[str, Any] = {
        "income_cut_low_medium": float(lo_cut),
        "income_cut_medium_high": float(hi_cut),
        "n_unmatched_in_ref": int((ref & ~has_inc).sum()),
        **{f"n_tracts_{g}": int(((group_s == g) & ref_mask).sum()) for g in INCOME_GROUPS},
    }
    print(f"  Income terciles (policy-weighted, CER sample): "
          f"low <= ${lo_cut:,.0f} < medium <= ${hi_cut:,.0f} < high")
    print(f"    reference tracts per group: " +
          "  ".join(f"{g}={info[f'n_tracts_{g}']:,}" for g in INCOME_GROUPS) +
          f"  (income-unmatched: {info['n_unmatched_in_ref']:,})")
    return group_s, info


def income_group_tests(panel: pd.DataFrame, mask_cer: "pd.Series", mask_cdidii: "pd.Series",
                       group: "pd.Series", info: "dict[str, Any]",
                       n_boot: int, seed: int) -> pd.DataFrame:
    """
    Compare every indicator across the low/medium/high income groups (Step I3).

    UNIT OF ANALYSIS = COUNTY (mirroring fl_az_tests): within each income group, each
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
    bands = {
        "low":    (float("-inf"), info["income_cut_low_medium"]),
        "medium": (info["income_cut_low_medium"], info["income_cut_medium_high"]),
        "high":   (info["income_cut_medium_high"], float("inf")),
    }
    rows = []
    for name, samp in [("CER", mask_cer)] + [(n, mask_cdidii) for n in _INDICATORS if n != "CER"]:
        for grp in INCOME_GROUPS:
            gmask = samp & (group == grp)
            by_county = rollup_geo(panel, gmask, "county")
            vals = by_county[name].to_numpy(dtype=float)
            vals = vals[np.isfinite(vals)]
            pooled = rollup_geo(panel, gmask, "national")
            point = float(pooled[name].iloc[0]) if len(pooled) else float("nan")
            lo, hi = _state_county_bootstrap(panel, gmask, name, n_boot, rng)
            rows.append({
                "indicator": name, "group": grp,
                "n_tracts": int(gmask.sum()), "n_counties": int(len(vals)),
                "income_lo": bands[grp][0], "income_hi": bands[grp][1],
                "county_median": float(np.median(vals)) if len(vals) else np.nan,
                "county_mean": float(np.mean(vals)) if len(vals) else np.nan,
                "pooled_aggregate": point, "agg_ci_lo": lo, "agg_ci_hi": hi,
            })
        low_vals = rollup_geo(panel, samp & (group == "low"), "county")[name].to_numpy(dtype=float)
        high_vals = rollup_geo(panel, samp & (group == "high"), "county")[name].to_numpy(dtype=float)
        u, p = _mwu_normal_approx(low_vals, high_vals)
        rows.append({"indicator": name, "group": "low_vs_high_MWU",
                     "n_counties": int(np.isfinite(low_vals).sum() + np.isfinite(high_vals).sum()),
                     "mwu_U": u, "mwu_p": p})
    # Holm step-down across the 6 low-vs-high MWU tests (one per indicator).
    p_holm = _holm_pvalues({r["indicator"]: r["mwu_p"]
                            for r in rows if r["group"] == "low_vs_high_MWU"})
    for r in rows:
        if r["group"] == "low_vs_high_MWU":
            r["mwu_p_holm"] = p_holm[r["indicator"]]
    return pd.DataFrame(rows)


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
INCOME_LEVEL_METRICS: list[tuple[str, str, str, "str | None", str]] = [
    ("n_policies",     "policies (count)",              "n_policies", None,         "count"),
    ("total_coverage", "total coverage ($, cumulated)", "cov_sum",    None,         "dollar"),
    ("building_ded",   "building deductible ($, cum.)", "ded_b_sum",  None,         "dollar"),
    ("contents_ded",   "contents deductible ($, cum.)", "ded_c_sum",  None,         "dollar"),
    ("combined_ded",   "combined deductible ($, cum.)", "ded_k_sum",  None,         "dollar"),
    ("share_contents", "contents take-up (share)",      "n_contents", "n_policies", "share"),
]


def income_group_levels(panel: pd.DataFrame, group: "pd.Series", mask: "pd.Series",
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
                                     else float(_safe_ratio(num_sum, gsub[f"{den}_{y}"].sum())))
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

def _dii_contents_stable_subset(panel: pd.DataFrame, mask: "pd.Series") -> float:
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
    Step G: explicit parameter grid -> one tidy CSV. GEO_LEVEL and SCOPE are
    held at their headline values; every other axis from brief §4 is varied.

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
    # speed; the per-cell index build is already O(n log n) via _rows_by_group.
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
                for name in _INDICATORS:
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
                        for name in _INDICATORS:
                            src = u_cer if name == "CER" else u_cdi
                            row[name] = _summ_stat(src[name].to_numpy(dtype=float), stat)
                        rows.append(row)
    return pd.DataFrame(rows)


# =============================================================
# MAIN
# =============================================================

def _scope_states() -> list[str]:
    """SCOPE normalised to a list of 2-letter abbreviations; [] means NATIONAL."""
    if SCOPE == "NATIONAL":
        return []
    return [SCOPE] if isinstance(SCOPE, str) else list(SCOPE)


def _scope_fips() -> "list[str] | None":
    """State FIPS codes SCOPE restricts to, or None for the national (all-states) run."""
    states = _scope_states()
    return None if not states else [STATE_ABBR_TO_FIPS[s] for s in states]


def _scope_tag() -> str:
    """Filename/scope tag: 'national', or '+'-joined lowercase abbreviations (e.g. 'fl+az')."""
    states = _scope_states()
    return "national" if not states else "+".join(s.lower() for s in sorted(states))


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
    # SCOPE: "NATIONAL" or 2-letter abbreviation(s), single or a list.
    states = _scope_states()
    unknown = [s for s in states if s not in STATE_ABBR_TO_FIPS]
    if unknown:
        raise ValueError(
            f"SCOPE contains unknown entry(ies) {unknown}; use 'NATIONAL' or 2-letter USPS "
            f"codes (e.g. 'FL', 'AZ'), single or a list.")
    territories = sorted(s for s in states if STATE_ABBR_TO_FIPS[s] in TERRITORY_STATE_FIPS)
    if territories:
        raise ValueError(
            f"SCOPE names territory code(s) {territories} with no analysis geography; "
            f"choose a state or 'NATIONAL'.")


def _run_header() -> None:
    _banner("08_CER_CDI_DII_INDICATORS  -  Dynamic coverage-erosion indicators",
            f"Y0={Y0} (baseline)  ->  Y1={Y1} (comparison)   |   "
            f"scope={SCOPE} ({_scope_tag()})   geo={GEO_LEVEL}")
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
    for code in _INDICATORS:
        name, meaning = INDICATOR_META[code]
        print(f"    {code:<14} {name:<32} {meaning}")
    print("=" * CONSOLE_W)


def _harmonized_year(con: duckdb.DuckDBPyConnection, nfip_path: str, year: int,
                     cov_scope: str, xwalk_path: str, vintage_mode: str,
                     state_filter: "list[str] | None", attrition_log: AttritionLog) -> pd.DataFrame:
    """Step A + state filter + Step B crosswalk + collapse to one row per 2020 tract.
    state_filter is a list of 2-digit state FIPS to keep, or None for all states."""
    df = aggregate_year(con, nfip_path, year, cov_scope, CONTENTS_CAP)
    # Territory drop (no analysis geography) — mirrors 07_fiar.py.
    df = apply_filter(df, ~df["state_fips"].isin(TERRITORY_STATE_FIPS),
                      f"terr-{year}", "US territory tracts", attrition_log)
    if state_filter is not None:
        df = apply_filter(df, df["state_fips"].isin(state_filter),
                          f"state-{year}", f"state_fips in {state_filter}", attrition_log)
    harm, _ = crosswalk_harmonize(df, xwalk_path, XWALK_WEIGHT, vintage_mode)
    return _collapse_to_2020_key(harm)


def _build_panel_for(con: duckdb.DuckDBPyConnection, nfip_path: str, cov_scope: str,
                     xwalk_path: str, vintage_mode: str, state_filter: "list[str] | None",
                     attrition_log: "AttritionLog | None" = None) -> pd.DataFrame:
    log: AttritionLog = attrition_log if attrition_log is not None else []
    y0 = _harmonized_year(con, nfip_path, Y0, cov_scope, xwalk_path, vintage_mode, state_filter, log)
    y1 = _harmonized_year(con, nfip_path, Y1, cov_scope, xwalk_path, vintage_mode, state_filter, log)
    return build_panel(y0, y1)


def _build_headline_panel(con: duckdb.DuckDBPyConnection, nfip_path: str, cov_scope: str,
                          xwalk_path: str, vintage_mode: str, state_filter: "list[str] | None",
                          ) -> "tuple[pd.DataFrame, list[dict[str, int]]]":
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
        if state_filter is not None:
            df = df[df["state_fips"].isin(state_filter)]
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


def _print_build_summary(summary: "list[dict[str, int]]", indent: str = "    ") -> None:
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


def main() -> None:
    _validate_config()   # fail fast on a bad config before any expensive work
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(base_dir, PROCESSED_DATA_DIR)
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

    _run_header()
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")

    geo, scope = GEO_LEVEL, _scope_tag()
    scope_fips = _scope_fips()          # list of state FIPS to keep, or None (national)

    # ---- Steps A–C for the headline (COVERAGE_SCOPE, VINTAGE_MODE) ----
    _step("A-C", "Build the two-year tract panel",
          f"aggregate policies to tracts each year -> crosswalk to 2020 geography -> outer-join the years",
          f"scope='{scope}', vintage='{VINTAGE_MODE}', coverage='{COVERAGE_SCOPE}'")
    panel, build_summary = _build_headline_panel(con, nfip_path, COVERAGE_SCOPE, xwalk_path,
                                                 VINTAGE_MODE, scope_fips)
    print()
    _print_build_summary(build_summary)
    print()
    print(f"    Outer panel: {len(panel):,} tracts   "
          f"stable={int((panel['margin'] == 'stable').sum()):,}   "
          f"exit={int((panel['margin'] == 'exit').sum()):,}   "
          f"entry={int((panel['margin'] == 'entry').sum()):,}   "
          f"(exit = lost all policies by {Y1}, entry = new in {Y1})")

    # ---- Step D: split-sample masks (P2) ----
    _step("D", "Define the two analysis samples (which tracts count)")
    mask_cer    = sample_mask(panel, PANEL_CER,    MIN_POLICIES)
    mask_cdidii = sample_mask(panel, PANEL_CDIDII, MIN_POLICIES)
    n_panel   = len(panel)
    n_cer     = int(mask_cer.sum())
    n_cdidii  = int(mask_cdidii.sum())
    cer_desc  = f">= {MIN_POLICIES} policies in {Y0} (exits kept)"
    cdi_desc  = f">= {MIN_POLICIES} policies in BOTH {Y0} & {Y1}"
    print(f"    from {n_panel:,} harmonised tracts, keep:")
    print(f"      {'CER sample':<16}{cer_desc:<42}{n_cer:>8,} tracts  ({n_cer / n_panel:5.1%})")
    print(f"      {'CDI/DII sample':<16}{cdi_desc:<42}{n_cdidii:>8,} tracts  ({n_cdidii / n_panel:5.1%})")
    print( "    why two: CER measures extensive erosion (exits retained); "
           "CDI/DII need stable both-year means.")

    # ---- Step E: roll-up + indicators + margin decomposition ----
    _step("E", "Headline indicators + margin decomposition")
    cer_geo = rollup_geo(panel, mask_cer, geo)[["geo_key", "CER", "P_y0", "P_y1", "n_tracts"]]
    cdi_geo = rollup_geo(panel, mask_cdidii, geo).drop(columns=["CER"])
    ind_geo = cdi_geo.merge(cer_geo[["geo_key", "CER"]], on="geo_key", how="outer")

    agg = aggregate_indicators(panel, mask_cer, mask_cdidii)
    n_states_in = int(panel["state_fips"].nunique())
    print(f"    Headline = one number per indicator, whole scope='{scope}' ({n_states_in} states pooled). "
          f"Steps I/I2/I3 break it down.")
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

    # ---- Step E2: contents take-up + building-only CDI for the interpretive link ----
    _step("E2", "Is the coverage decline (CDI) about building cover, or contents take-up?")
    with _quiet():   # rebuild the panel on building-only coverage (same log as A-C, hidden)
        panel_bldg = _build_panel_for(con, nfip_path, "building", xwalk_path, VINTAGE_MODE,
                                      scope_fips)
    m_cdi_b = sample_mask(panel_bldg, PANEL_CDIDII, MIN_POLICIES)
    cdi_building = aggregate_indicators(panel_bldg, sample_mask(panel_bldg, PANEL_CER, MIN_POLICIES), m_cdi_b)["CDI"]
    print(f"      CTU  contents take-up fall  = {agg['CTU']:>+9.4f}   fewer policies buy contents cover, {Y0}->{Y1}")
    print(f"      CDI  on TOTAL coverage      = {agg['CDI']:>+9.4f}   coverage $ per policy thinned")
    print(f"      CDI  on BUILDING only       = {cdi_building:>+9.4f}   contents cover excluded")
    print(f"      difference (total - bldg)   = {agg['CDI'] - cdi_building:>+9.4f}   "
          f"<- share of the CDI move driven by contents take-up, not building cover")

    # ---- Step F: distributions + deductible levels ----
    _step("F", "Cross-tract distribution of each indicator",
          "spread across tracts;  share_eroding = fraction of tracts with a positive (adverse) value")
    t_cer = tract_level_indicators(panel, mask_cer)
    t_cdi = tract_level_indicators(panel, mask_cdidii)
    dist = indicator_distribution(t_cer, t_cdi)
    print()
    _print_df(dist, ["indicator", "N", "mean", "median", "sd", "share_eroding"])
    ded_dist = deductible_distribution(con, nfip_path, scope_fips)

    # ---- Step H: county-cluster bootstrap + Moran's I ----
    _step("H", "County-clustered bootstrap 95% CIs + spatial-dependence check",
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

    # ---- Step I: FL vs AZ (both tests; requires both states in the sample) ----
    scope_states = _scope_states()
    run_flaz = (not scope_states) or {"FL", "AZ"}.issubset(scope_states)
    flaz = None
    if run_flaz:
        _step("I", "Headline split: FL vs AZ  (each state's pooled indicator, county-as-unit test)")
        flaz = fl_az_tests(panel, mask_cer, mask_cdidii, N_BOOT_GRID, RANDOM_SEED)
        print()
        _print_comparison(flaz, "state", ["FL", "AZ"], "state_aggregate",
                          "FL_vs_AZ_MWU", "mwu_p", "FL vs AZ")
    else:
        _skip("I", "FL vs AZ", f"SCOPE={SCOPE!r} lacks both FL and AZ")

    # ---- Step I2: coastal vs inland STATE GROUPS (state-as-unit; needs the FEMA NRI + both groups) ----
    nri_path = os.path.join(raw_dir, NRI_FILENAME)
    ci_tests = None
    if not os.path.exists(nri_path):
        _skip("I2", "coastal vs inland state groups", f"FEMA NRI not found: {nri_path}")
    else:
        coastal_fips = _load_coastal_state_fips(nri_path)
        panel_states = set(panel["state_fips"].unique()) - TERRITORY_STATE_FIPS
        if len(coastal_fips & panel_states) >= 2 and len(panel_states - coastal_fips) >= 2:
            _step("I2", "Headline split: coastal vs inland states  (each group's pooled indicator, state-as-unit test)")
            ci_tests = coastal_inland_tests(panel, mask_cer, mask_cdidii, coastal_fips, N_BOOT_GRID, RANDOM_SEED)
            print()
            _print_comparison(ci_tests, "group", ["coastal", "inland"], "pooled_aggregate",
                              "coastal_vs_inland_MWU", "mwu_p_holm", "coast/inland")
        else:
            _skip("I2", "coastal vs inland state groups",
                  f"SCOPE={SCOPE!r} lacks >=2 states per group")

    # ---- Step I3: income-group split (low/medium/high tracts; needs the ACS analysis file) ----
    acs_path = os.path.join(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=Y0))
    income_groups = income_tests = income_levels = None
    if not os.path.exists(acs_path):
        _skip("I3", "income groups", f"ACS analysis file not found: {acs_path}")
    else:
        _step("I3", "Headline split: low / medium / high income tracts  (county-as-unit test)",
              "tracts cut into terciles by policy-weighted tract median household income")
        income_df = _load_tract_income(acs_path)
        income_groups, income_info = assign_income_groups(panel, income_df, mask_cer)
        if all(income_info[f"n_tracts_{g}"] > 0 for g in INCOME_GROUPS):
            income_tests = income_group_tests(panel, mask_cer, mask_cdidii,
                                              income_groups, income_info, N_BOOT_GRID, RANDOM_SEED)
            print()
            _print_comparison(income_tests, "group", ["low", "medium", "high"], "pooled_aggregate",
                              "low_vs_high_MWU", "mwu_p_holm", "low vs high")
        else:
            print(f"    comparison SKIPPED -- an income group is empty under SCOPE={SCOPE!r}.")
            income_tests = None

        # ---- Step I3b: absolute LEVELS per tercile (raw magnitudes behind the indicators) ----
        _step("I3b", f"Absolute levels per income tercile, {Y0} & {Y1}  (CER/baseline sample)",
              "raw magnitudes + Y0->Y1 change, not the normalised indicators above")
        income_levels = income_group_levels(panel, income_groups, mask_cer)
        print()
        _print_income_levels(income_levels)

    # ---- Step G: robustness grid (three vintages: crosswalk headline, stable, all) ----
    _step("G", "Robustness grid  (full parameter sweep -> dyn_robustness_grid_*.csv)",
          "varies min-policies floor, panel rule, central stat, geo level, vintage & coverage scope")
    panel_by_scope: dict[tuple[str, str], pd.DataFrame] = {
        (VINTAGE_MODE, "total"): panel,
        (VINTAGE_MODE, "building"): panel_bldg,
    }
    # Add the stable (direct-only) and unharmonised ("all") vintages as robustness row
    # sets. "all" keeps raw GEOIDs with NO 2010->2020 crosswalk, so a re-coded tract shows
    # up as a false exit + false entry -- the UPPER BOUND on how much harmonisation moves
    # the indicators. Both rebuild the panel with the same (hidden) A-C log as above.
    with _quiet():
        if VINTAGE_MODE != "stable":
            panel_by_scope[("stable", "total")] = _build_panel_for(
                con, nfip_path, "total", xwalk_path, "stable", scope_fips)
        if VINTAGE_MODE != "all":
            panel_by_scope[("all", "total")] = _build_panel_for(
                con, nfip_path, "total", xwalk_path, "all", scope_fips)
    grid = robustness_grid(panel_by_scope, RANDOM_SEED)
    print(f"    grid rows: {len(grid):,}")

    # ---- No-policy-filter robustness: headline (>=MIN_POLICIES) vs no filter (>=0) ----
    # Dropping the tract floor lets every tract in -- including the full-exit tracts
    # (CER=1) and all thin tracts otherwise screened out -- so this brackets how much the
    # MIN_POLICIES filter shapes the aggregate. Both rows are policy-weighted ratio-of-sums
    # on the headline vintage/scope; the full min-policies axis {0,5,10,20} x panel (with
    # bootstrap CIs) lives in dyn_robustness_grid_*.csv.
    _step("G2", "Sensitivity to the MIN_POLICIES floor  (does the tract floor shape the headline?)",
          f"headline keeps tracts with >= {MIN_POLICIES} policies; 'no filter' keeps every tract")
    nof = grid[(grid["vintage"] == VINTAGE_MODE) & (grid["coverage_scope"] == "total") &
               (grid["weighting"] == "policy") & (grid["central_stat"] == "ratio_of_sums") &
               (grid["panel_rule"] == "baseline") & (grid["min_policies"] == 0)]
    print()
    print(f"      {'sample':<20} " + " ".join(f"{k:>13}" for k in _INDICATORS))
    print(f"      {'-' * (20 + 14 * len(_INDICATORS))}")
    print(f"      {('headline (>=' + str(MIN_POLICIES) + ')'):<20} " +
          " ".join(f"{agg[k]:>+13.4f}" for k in _INDICATORS))
    if len(nof):
        r = nof.iloc[0]
        print(f"      {'no filter (>=0)':<20} " +
              " ".join(f"{r[k]:>+13.4f}" for k in _INDICATORS))

    # ---- Outputs ----
    _step("OUT", "Write output files")
    ind_out   = os.path.join(proc_dir, f"dyn_indicators_{geo}_{scope}.csv")
    dist_out  = os.path.join(proc_dir, f"dyn_distribution_{geo}_{scope}.csv")
    ded_out   = os.path.join(proc_dir, f"dyn_deductible_dist_{geo}_{scope}.csv")
    grid_out  = os.path.join(proc_dir, f"dyn_robustness_grid_{scope}.csv")
    spat_out  = os.path.join(proc_dir, f"dyn_spatial_{geo}_{scope}.csv")
    flaz_out  = os.path.join(proc_dir, "dyn_fl_az.csv")
    ci_out    = os.path.join(proc_dir, f"dyn_coastal_inland_{scope}.csv")
    inc_out   = os.path.join(proc_dir, f"dyn_income_group_{scope}.csv")
    inclvl_out = os.path.join(proc_dir, f"dyn_income_levels_{scope}.csv")
    panel_out = os.path.join(proc_dir, "dyn_panel_tract.parquet")

    # dyn_indicators: per-geo indicators merged with the aggregate bootstrap CIs.
    boot_ci = boot.set_index("indicator")
    for name in _INDICATORS:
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
    if flaz is not None:
        flaz.to_csv(flaz_out, index=False)
    if ci_tests is not None:
        ci_tests.to_csv(ci_out, index=False)
    if income_tests is not None:
        income_tests.to_csv(inc_out, index=False)
    if income_levels is not None:
        income_levels.to_csv(inclvl_out, index=False)

    # dyn_panel_tract: the outer panel with margin + vintage flag for downstream use.
    panel_save = panel.copy()
    panel_save["vintage_mode"] = VINTAGE_MODE
    panel_save["in_cer_sample"] = mask_cer.to_numpy()
    panel_save["in_cdidii_sample"] = mask_cdidii.to_numpy()
    # income_group (low/medium/high tract terciles) travels with the panel so 14_figures.py
    # and downstream can stratify without recomputing the cut points; "unknown" if Step I3
    # was skipped or a tract had no ACS income match.
    panel_save["income_group"] = income_groups.to_numpy() if income_groups is not None else "unknown"
    panel_save.to_parquet(panel_out, index=False)

    written = [ind_out, dist_out, ded_out, grid_out, spat_out]
    if flaz is not None:
        written.append(flaz_out)
    if ci_tests is not None:
        written.append(ci_out)
    if income_tests is not None:
        written.append(inc_out)
    if income_levels is not None:
        written.append(inclvl_out)
    written.append(panel_out)
    for pth in written:
        print(f"    wrote {os.path.basename(pth)}")
    print()
    _banner("Script finished.",
            f"{len(written)} file(s) written to {PROCESSED_DATA_DIR.rstrip('/')}/")


if __name__ == "__main__":
    main()
