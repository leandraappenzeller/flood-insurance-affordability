"""
09_FIAR_RESPONSE.PY — The FIAR x coverage-response link (dose-response, all margins)
====================================================================================
The behavioural link between the STATIC affordability burden (FIAR, 07_fiar.py)
and the DYNAMIC coverage-erosion responses (CER/CDI/DII, 08_CER_CDI_DII_
Indicators.py). Where 08 MEASURES the responses and 10_threshold_reg.py asks
whether they jump DISCONTINUOUSLY above a burden threshold tau* (SQ2/H3), this
script answers the prior, first-order question (SQ1): does each coverage response
rise MONOTONICALLY with affordability burden at all, and how steep is that gradient?

It is deliberately DESCRIPTIVE-BUT-RIGOROUS and BIVARIATE: for EACH outcome the
FIAR-response gradient, a rank correlation, and a burden semi-elasticity, each with
county-cluster-robust inference. Confounder-adjusted slopes and the threshold (kink)
test are the job of 10_threshold_reg.py; this script establishes the raw
affordability-response relationships those build on.

MARGINS COVERED (the OUTCOMES list; each is oriented so POSITIVE = adverse/erosion)
----------------------------------------------------------------------------------
  CER  extensive       (n_Y0 - n_Y1) / n_Y0                    + = policies eroded
  CDI  intensive/cov   (Cbar_Y0 - Cbar_Y1) / Cbar_Y0          + = mean coverage fell
  DII  intensive/ded   (Dbar_Y1 - Dbar_Y0) / Dbar_Y0          + = building deductible rose
  CTU  extensive/cont  share_contents_Y0 - share_contents_Y1  + = contents take-up fell

  The DEFAULT set is {CER, CDI, DII} — exactly the three margins 10_threshold_reg.py
  runs its kink test on, so this script is the one-to-one SQ1 premise for that SQ2
  test, outcome-for-outcome. CTU is wired in and available (add it to OUTCOMES), but
  is OFF by default: it lives only in 08's descriptive panel (10 does not test it) and
  is the noisiest margin, mechanically confounded with the combined deductible (a
  falling contents take-up itself lowers the combined deductible). Turning it on runs
  the identical machinery; it is simply not part of the SQ1<->SQ2 headline chain.

INPUT
-----
  data/processed/fiar_tract_{BASELINE_YEAR}.parquet   produced by 07_fiar.py (Step D)
      Supplies the burden variable FIAR_median (CBO analog) / FIAR_mean (Choi
      analog), the policy weight n_policies, propertyState, and the tract key
      fips11. This IS the analysis universe (07's min-policies + cross-year-rescue
      sample); no tract is added here.
  data/processed/nfip_sfh_analysis.parquet            produced by 03_nfip_filters_applied.py
      In-force policy counts, per-policy coverage, building deductible and contents
      take-up per census tract, for BOTH analysis years, to build every outcome.

OUTPUT
------
  data/processed/fiar_response_gradient.csv
      One row per (outcome x scope x fiar_definition x FIAR bin): bin edges, policy-
      weighted median FIAR, policy-weighted mean response + county-cluster bootstrap
      95% CI, equally-weighted mean/median response, n_tracts, n_policies. The
      per-outcome dose-response curves.

  data/processed/fiar_response_association.csv
      One row per (outcome x scope x fiar_definition x sample): Spearman rho (FIAR vs
      response) with county-cluster bootstrap 95% CI and a permutation p-value; the
      policy-weighted bivariate slope dResponse/dFIAR (per +1 percentage-point of
      burden) with CI; and the burden semi-elasticity (response change per DOUBLING of
      FIAR) with CI. sample in {"full","regeocode_safeguarded"} for CER; "survivors"
      for the intensive-margin outcomes (CDI/DII/CTU).

  output/figures/fiar_response_{outcome}_{fiar_definition}.png / .pdf
      One dose-response figure per outcome x FIAR definition: policy-weighted mean
      response per FIAR decile (with bootstrap CI whiskers) against the bin's median
      FIAR, one line per scope, with the fitted policy-weighted slope overlaid.

INDICATORS
----------
  FIAR  (burden)   FIAR_median = median_premium / median_hh_income  (CBO 2017 analog,
                   the headline) or FIAR_mean = mean_premium / median_hh_income
                   (Choi et al. 2024 analog). Selected via FIAR_DEFINITIONS.
  RESPONSES        Built IDENTICALLY to 10_threshold_reg.py::assemble_outcomes() on
                   07's RAW censusTract keys (NOT 08's 2010->2020 area allocation), so
                   the descriptive gradients here and the threshold test there share
                   ONE definition per outcome — same estimand, same tract basis, same
                   weight. CER retains full-exit tracts (n_Y1=0 -> CER=1.0); CDI/DII/CTU
                   are conditional on survival (n_Y1>0), the intensive-margin sample.

STEPS
-----
  A  build_link_panel()
     Load fiar_tract_{BASELINE_YEAR}, aggregate per-tract in-force counts, mean
     coverage, mean building deductible and contents take-up for both years from
     nfip_sfh_analysis.parquet (same in-force filter as 07's aggregate_year()), and
     form CER/CDI/DII/CTU on the SHARED raw-censusTract key. n_Y0 is 07's n_policies
     (== the regression weight, cross-checked against a fresh aggregate). Adds county5
     (fips11[:5]), the re-geocoding flag, and the intensive-margin (survivor) flag.

  B  compute_gradient()   [per outcome x scope x fiar_definition]
     Bin tracts into N_BINS policy-weighted FIAR quantiles (deciles by default) and
     report, per bin, the policy-weighted mean response with a county-cluster
     bootstrap 95% CI, plus equally-weighted mean/median response for context.

  C  compute_association()   [per outcome x scope x fiar_definition x sample]
     Spearman rho(FIAR, response) with a county-cluster bootstrap CI and a permutation
     p-value; the policy-weighted bivariate slope dResponse/dFIAR with a cluster-
     bootstrap CI; and the burden semi-elasticity (slope on ln FIAR, x ln 2 =
     per-doubling effect) with a cluster-bootstrap CI. CER is reported on the full
     sample AND the re-geocoding-safeguarded subsample (10's Section 3.5 flag removed);
     the intensive-margin outcomes on the survivor sample only.

  D  Figure(s) + outputs + "SQ1 SUMMARY" block.

HYPOTHESIS
----------
  H (SQ1). Coverage erosion (each outcome) is monotonically increasing in affordability
     burden (FIAR): tracts in higher FIAR deciles show systematically higher erosion,
     the FIAR-response rank correlation is positive, and the burden semi-elasticity is
     positive.
     -> A positive, roughly monotone gradient (Step B), a positive Spearman rho with
        permutation p < 0.05 (Step C), and a positive policy-weighted slope whose
        cluster-bootstrap CI excludes zero (Step C) jointly support it, per outcome.
     -> This is the associational premise 10_threshold_reg.py refines into the SQ2/H3
        question of whether the gradient is in fact a DISCONTINUITY at some tau*.

INTERPRETATION / ENDOGENEITY CAVEAT
-----------------------------------
  FIAR = premium / income, and income also affects the coverage-adjustment decision
  DIRECTLY (not only through the affordability ratio). The gradients and slopes here
  are therefore ASSOCIATIONAL, not causal: they document that burden and erosion
  co-move, not that burden alone drives erosion. Confounder-adjusted inference
  (homeownership, poverty, SFHA, pre-FIRM controls) and the threshold test live in
  10_threshold_reg.py; this script is intentionally the unadjusted, transparent
  first look. A true elasticity (d ln response / d ln FIAR) is undefined because every
  response can be zero or negative (tracts that GAINED coverage), so a SEMI-elasticity
  (response change per doubling of FIAR) is reported instead.

LIMITATION (inherited from 07_fiar.py / 08 — not fixable with this data)
------------------------------------------------------------------------
  The redacted NFIP data carry no stable property identifier: within-year renewals
  double-count and mid-year cancellations still count as in force. The responses net
  this only if renewal/cancellation timing is stable Y0->Y1. The re-geocoding safeguard
  sample additionally removes tracts whose near-total CER swing is offset within their
  county (a 2010-vs-2020 boundary artifact, not a genuine exit).
"""

# =============================================================
# IMPORTS
# =============================================================
import math
import sys
import os
from typing import Callable

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import (
    YEARS,
    PROCESSED_DATA_DIR,
    OUTPUT_FIGURES_DIR,
    MIN_POLICIES_PER_TRACT,
)

import numpy as np
import pandas as pd
import duckdb
import matplotlib.pyplot as plt

# =============================================================
# CONFIGURATION  (author-flagged decisions; change here, not in logic)
# =============================================================
BASELINE_YEAR: int = min(YEARS)                 # burden + weight year (= response denominator year)
OUTCOME_YEARS: tuple[int, int] = (min(YEARS), max(YEARS))  # (earlier, later) for the responses

# Which FIAR definition(s) to run the whole link on. "CBO" (FIAR_median) is the
# project headline; "Choi" (FIAR_mean) is the sensitivity. Each definition pairs the
# burden column with a human label; every output row is tagged by fiar_definition.
FIAR_DEFINITIONS: list[str] = ["CBO"]            # add "Choi" to also run the mean-premium analog
FIAR_DEFINITION_COL: dict[str, str] = {
    "CBO":  "FIAR_median",
    "Choi": "FIAR_mean",
}

# Which coverage-response outcomes to run the whole dose-response link on. The DEFAULT
# {CER, CDI, DII} mirrors 10_threshold_reg.py's threshold outcomes exactly, so this
# script is the SQ1 bivariate premise for 10's SQ2 kink test, outcome-for-outcome.
# Add "CTU" to also run contents take-up (available, but OFF by default: 10 does not
# test it and it is the noisiest, most combined-deductible-confounded margin).
OUTCOMES: list[str] = ["CER", "CDI", "DII"]      # add "CTU" for the contents-take-up margin

# Per-outcome metadata: (human label, what a POSITIVE value means, which sample the
# outcome is defined on). CER is the only EXTENSIVE-count outcome that retains full
# exits (n_Y1=0 -> value 1.0) and gets the re-geocoding safeguard; the others are
# intensive/contents margins defined only on survivors (n_Y1>0).
OUTCOME_META: dict[str, dict[str, str]] = {
    # NB: label/sample are printed to the console — ASCII only (Windows cp1252
    # consoles choke on em-dashes/box glyphs; same convention as 08).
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
# The one outcome that keeps full-exit tracts and carries the re-geocoding safeguard
# (its near-1 swing is exactly the boundary artifact the safeguard targets). Every
# other outcome is an intensive/contents margin defined only where the tract survives.
CER_OUTCOME: str = "CER"

# Reporting scopes: "NATIONAL" (all tracts) plus the two study states. Each gets its
# own gradient/association row; NATIONAL is the headline. Any 2-letter propertyState
# present in fiar_tract is valid here.
REPORT_SCOPES: list[str] = ["NATIONAL", "FL", "AZ"]

N_BINS: int = 10                                 # FIAR quantile bins for the gradient (deciles)
WEIGHTING: str = "policy"                         # policy-weighted (w = n_policies) is primary
MIN_POLICIES: int = MIN_POLICIES_PER_TRACT        # = 10; already imposed by 07 — used for a diagnostic check only
N_BOOT: int = 2_000                               # county-cluster bootstrap replicates
N_PERM: int = 999                                 # Spearman permutation replicates
RANDOM_SEED: int = 42                             # np.random.default_rng(seed) — reproducible draws only

# Re-geocoding safeguard (verbatim from 10_threshold_reg.py, Section 3.5): a near-1
# |CER| swing offset within its own county is a 2010-vs-2020 boundary artifact, not a
# genuine exit. Removed in the "regeocode_safeguarded" association sample (CER only).
REGEOCODE_CER_THRESHOLD: float = 0.80
REGEOCODE_OFFSET_RATIO: float = 0.50

# Deductible-code -> USD schedule for the building-deductible mean that drives DII.
# Verbatim from 10_threshold_reg.py::DEDUCTIBLE_USD (itself a copy of
# 02_nfip_quality_check.py's map); each numbered script is self-contained (no
# cross-script imports — digit-prefixed filenames are not importable module names).
# Code 'H' ($200, Group Flood) is excluded upstream by 03_ Filter 8 and never matched;
# NULL codes are ignored by AVG (never mapped to a fabricated value).
DEDUCTIBLE_USD: dict[str, float] = {
    "0": 500.0, "1": 1_000.0, "2": 2_000.0, "3": 3_000.0, "4": 4_000.0,
    "5": 5_000.0, "9": 750.0, "A": 10_000.0, "B": 15_000.0, "C": 20_000.0,
    "D": 25_000.0, "E": 50_000.0, "F": 1_250.0, "G": 1_500.0, "H": 200.0,
}

# Filenames (relative to PROCESSED_DATA_DIR / OUTPUT_FIGURES_DIR)
FIAR_TRACT_FILENAME_TMPL = "fiar_tract_{year}.parquet"
NFIP_ANALYSIS_FILENAME = "nfip_sfh_analysis.parquet"
GRADIENT_FILENAME = "fiar_response_gradient.csv"
ASSOCIATION_FILENAME = "fiar_response_association.csv"
FIGURE_BASENAME = "fiar_response"

# Type alias for the attrition log: (filter_id, description, n_removed, n_remaining)
AttritionLog = list[tuple[str, str, int, int]]


# =============================================================
# HELPERS  (pattern mirrors 03_/07_/08_/10_ — each numbered script is self-contained)
# =============================================================

def apply_filter(
    df: pd.DataFrame,
    mask: "pd.Series[bool]",
    filter_id: str,
    description: str,
    attrition_log: AttritionLog,
) -> pd.DataFrame:
    """Apply *mask* to *df*, log attrition, and print a summary line. Copy of
    07_fiar.py's apply_filter()."""
    n_before = len(df)
    df = df[mask]
    n_removed = n_before - len(df)
    attrition_log.append((filter_id, description, n_removed, len(df)))
    print(f"Filter {filter_id:<3} | {description:<52} "
          f"removed {n_removed:>8,} | remaining {len(df):,}")
    return df


def print_attrition_report(attrition_log: AttritionLog, n_start: "int | None" = None,
                           n_final: "int | None" = None) -> None:
    """Print the full attrition report table to stdout. Copy of 07_fiar.py's; when omitted,
    n_start/n_final default to the log's first pre-filter and last remaining count."""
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


def policy_weighted_quantiles(
    values: np.ndarray, weights: np.ndarray, quantiles: "list[float]",
) -> list[float]:
    """Policy-weighted quantiles of *values*. Copy of 07_fiar.py's
    policy_weighted_quantiles() — used here for the FIAR bin edges."""
    valid = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    v = values[valid]
    w = weights[valid]
    sorter = np.argsort(v)
    v = v[sorter]
    w = w[sorter]
    cum = np.cumsum(w)
    cum_mid = (cum - 0.5 * w) / cum[-1]
    return [float(np.interp(q / 100.0, cum_mid, v)) for q in quantiles]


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
    no weighted variance. Deliberately bivariate: controls are 10_threshold_reg.py's
    job (see the ENDOGENEITY CAVEAT in the module docstring).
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


def spearman_rho(x: np.ndarray, y: np.ndarray) -> float:
    """
    Spearman rank correlation = Pearson correlation of the ranks. Implemented via
    pandas rank() (average ties) to avoid a scipy dependency, consistent with the
    rest of this repo (see 07_fiar.py::test_state_rank_eal_correlation)."""
    valid = np.isfinite(x) & np.isfinite(y)
    if valid.sum() < 3:
        return float("nan")
    rx = pd.Series(x[valid]).rank().to_numpy()
    ry = pd.Series(y[valid]).rank().to_numpy()
    if rx.std() == 0 or ry.std() == 0:
        return float("nan")
    return float(np.corrcoef(rx, ry)[0, 1])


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
    as 08_CER_CDI_DII_Indicators.py::county_bootstrap and 10_threshold_reg.py's
    cluster-robust inference), recomputes *stat_fn* on each resample, and returns
    the 2.5/97.5 percentiles and the bootstrap SE.

    Parameters
    ----------
    df : pd.DataFrame
        Rows for one outcome/scope/sample; must contain *county_col*.
    county_col : str
        Cluster key (county5 = fips11[:5]).
    stat_fn : Callable[[pd.DataFrame], float]
        Maps a (resampled) DataFrame to the scalar of interest.
    n_boot : int
    seed : int

    Returns
    -------
    tuple[float, float, float]
        (ci_lo, ci_hi, boot_se); all NaN if the statistic never resolves.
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
    Re-geocoding safeguard, verbatim from 10_threshold_reg.py::flag_regeocoding_risk:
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


# =============================================================
# STEP A — build the FIAR x response link panel
# =============================================================

def _building_deductible_case_sql() -> str:
    """DuckDB CASE mapping buildingDeductibleCode -> USD via DEDUCTIBLE_USD; any code
    not in the map (and NULL) yields NULL, so it is ignored by AVG rather than
    fabricated. Mirrors 10_threshold_reg.py::aggregate_outcome_year's deductible SQL."""
    whens = " ".join(f"WHEN buildingDeductibleCode = '{code}' THEN {amt}"
                     for code, amt in DEDUCTIBLE_USD.items())
    return f"CASE {whens} ELSE NULL END"


def aggregate_year_outcomes(
    con: duckdb.DuckDBPyConnection, nfip_path: str, year: int,
) -> pd.DataFrame:
    """
    Per-census-tract in-force aggregate for *year*, using the SAME in-force filter as
    07_fiar.py::aggregate_year() (policyEffectiveDate <= 'Y-12-31' AND
    policyTerminationDate >= 'Y-01-01'). Emits the components every outcome needs,
    each defined identically to 10_threshold_reg.py::aggregate_outcome_year / 08:

      n_policies      COUNT(*)                                        -> CER
      mean_coverage   AVG(building + COALESCE(contents,0))            -> CDI (total, 08 headline)
      mean_deductible AVG(building deductible $, NULL codes ignored)  -> DII (building)
      share_contents  SUM(contents>0) / COUNT(*)                      -> CTU

    Returns fips11 (zero-padded, matching 10's aggregate_outcome_year) + those columns.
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
    WHERE policyEffectiveDate  <= '{year}-12-31'
      AND policyTerminationDate >= '{year}-01-01'
    GROUP BY censusTract
    """
    df = con.execute(query).df()
    df["fips11"] = df["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    print(f"  Year {year}: {len(df):,} tracts with >= 1 in-force policy")
    return df


def build_link_panel(proc_dir: str) -> tuple[pd.DataFrame, AttritionLog]:
    """
    Step A: load the baseline-year fiar_tract panel (07's analysis universe) and attach
    every outcome built on the SAME raw censusTract key (see the module docstring and
    10_threshold_reg.py::assemble_outcomes for why the raw-code basis — not 08's
    2010->2020 area allocation — keeps the response denominators equal to the FIAR
    weight). n_Y0 is 07's n_policies (cross-checked against a fresh aggregate); the
    later-year components are LEFT-JOINED so full exits get CER = 1.0 (and NaN CDI/DII/
    CTU, i.e. they fall out of the intensive-margin/survivor sample).

    Returns
    -------
    tuple[pd.DataFrame, AttritionLog]
        (panel, attrition_log). panel columns include: fips11, county5, propertyState,
        FIAR_median, FIAR_mean, n_policies, n_policies_y1, CER, CDI, DII, CTU,
        regeocode_flag, survivor.
    """
    y0, y1 = OUTCOME_YEARS
    if y0 != BASELINE_YEAR:
        raise ValueError("OUTCOME_YEARS[0] must equal BASELINE_YEAR for this response construction")

    fiar_path = os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=BASELINE_YEAR))
    nfip_path = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME)
    if not os.path.exists(fiar_path):
        raise FileNotFoundError(f"{fiar_path} not found — run 07_fiar.py first.")
    if not os.path.exists(nfip_path):
        raise FileNotFoundError(f"{nfip_path} not found — run 03_nfip_filters_applied.py first.")

    keep = ["fips11", "propertyState", "FIAR_median", "FIAR_mean", "n_policies"]
    panel = pd.read_parquet(fiar_path, columns=keep).copy()
    panel["fips11"] = panel["fips11"].astype(str).str.zfill(11)
    n_start = len(panel)
    print(f"  Loaded fiar_tract_{BASELINE_YEAR}: {n_start:,} tracts (07's analysis universe)")

    con = duckdb.connect()
    try:
        agg_base = aggregate_year_outcomes(con, nfip_path, y0)
        agg_later = aggregate_year_outcomes(con, nfip_path, y1)
    finally:
        con.close()

    # Baseline components: bring mean_coverage/mean_deductible/share_contents (as _y0)
    # plus a fresh n_policies for the cross-check against 07's weight.
    base = agg_base.rename(columns={
        "n_policies": "n_policies_fresh",
        "mean_coverage": "mean_coverage_y0",
        "mean_deductible": "mean_deductible_y0",
        "share_contents": "share_contents_y0",
    })
    panel = panel.merge(base, on="fips11", how="left")
    mismatch = (panel["n_policies"] - panel["n_policies_fresh"]).abs().fillna(0) > 0
    if mismatch.any():
        print(f"  WARNING: {int(mismatch.sum()):,} tracts have fiar_tract n_policies != a fresh "
              f"{y0} in-force aggregate — investigate before trusting the responses.")
    panel = panel.drop(columns=["n_policies_fresh"])

    # Later-year components (LEFT join; exits are absent -> NaN, count filled to 0).
    later = agg_later.rename(columns={
        "n_policies": "n_policies_y1",
        "mean_coverage": "mean_coverage_y1",
        "mean_deductible": "mean_deductible_y1",
        "share_contents": "share_contents_y1",
    })
    panel = panel.merge(later, on="fips11", how="left")
    panel["n_policies_y1"] = panel["n_policies_y1"].fillna(0.0)

    panel["county5"] = panel["fips11"].str[:5]
    panel["survivor"] = panel["n_policies_y1"] > 0

    # --- Outcomes (each oriented so positive = adverse; see OUTCOME_META) ---
    # CER on the full sample (exits retained at 1.0); the intensive/contents margins on
    # survivors only — their _y1 components are NaN for exits, so the ratios are NaN and
    # those tracts drop out naturally when the caller filters on a finite outcome.
    panel["CER"] = (panel["n_policies"] - panel["n_policies_y1"]) / panel["n_policies"]
    panel["CDI"] = (panel["mean_coverage_y0"] - panel["mean_coverage_y1"]) / panel["mean_coverage_y0"]
    panel["DII"] = (panel["mean_deductible_y1"] - panel["mean_deductible_y0"]) / panel["mean_deductible_y0"]
    panel["CTU"] = panel["share_contents_y0"] - panel["share_contents_y1"]

    panel["regeocode_flag"] = flag_regeocoding_risk(panel)

    attrition_log: AttritionLog = [("A", f"fiar_tract_{BASELINE_YEAR} x responses link built", 0, len(panel))]

    n_exit = int((panel["n_policies_y1"] == 0).sum())
    n_surv = int(panel["survivor"].sum())
    n_flag = int(panel["regeocode_flag"].sum())
    below_min = int((panel["n_policies"] < MIN_POLICIES).sum())
    if below_min:
        print(f"  NOTE: {below_min:,} tracts carry n_policies < {MIN_POLICIES} (07 cross-year rescue) -- kept, as in 07/10.")
    print(f"  Outcomes built: CER retains {n_exit:,} full-exit tracts (CER=1.0); "
          f"CDI/DII/CTU defined on {n_surv:,} survivor tracts (>=1 in-force policy in {y1}); "
          f"{n_flag:,} re-geocoding-flagged (Section 3.5, CER only).")
    return panel, attrition_log


# =============================================================
# STEP B — the FIAR -> response dose-response gradient
# =============================================================

def compute_gradient(
    df: pd.DataFrame, fiar_col: str, y_col: str, scope: str, fiar_definition: str,
) -> pd.DataFrame:
    """
    Step B: bin the scope's tracts into N_BINS policy-weighted FIAR quantiles and
    report, per bin, the policy-weighted mean response *y_col* (with a county-cluster
    bootstrap 95% CI) plus equally-weighted mean/median response and the bin's
    policy-weighted median FIAR. One row per bin; the whole set is the dose-response
    curve for (outcome=y_col, scope, fiar_definition).
    """
    fiar = df[fiar_col].to_numpy(dtype=float)
    weights = df["n_policies"].to_numpy(dtype=float)
    edges = policy_weighted_quantiles(fiar, weights, [100 * k / N_BINS for k in range(1, N_BINS)])
    # np.searchsorted maps each FIAR value to a 0..N_BINS-1 bin; unique edges guard
    # against degenerate (tied) quantiles collapsing bins in thin samples (e.g. AZ).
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


# =============================================================
# STEP C — rank correlation, slope, and burden semi-elasticity
# =============================================================

def compute_association(
    df: pd.DataFrame, fiar_col: str, y_col: str, scope: str,
    fiar_definition: str, sample: str,
) -> dict:
    """
    Step C: the FIAR x response link as three cluster-robust scalars on one sample.

      - Spearman rho(FIAR, response): rank association, sign-and-monotonicity summary.
        County-cluster bootstrap 95% CI + tract-level permutation p-value.
      - Policy-weighted slope dResponse/dFIAR: change in the response per +1 PERCENTAGE
        POINT of FIAR (FIAR is a ratio, so *100 makes the unit interpretable). Cluster CI.
      - Burden semi-elasticity: policy-weighted slope of response on ln(FIAR), times
        ln 2 = response change per DOUBLING of FIAR. Cluster CI. (A log-log elasticity
        is undefined: every response can be <= 0 — see module docstring.)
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


# =============================================================
# STEP D — figure
# =============================================================

def make_figure(gradients: dict[str, pd.DataFrame], outcome: str,
                fiar_definition: str, fig_dir: str) -> None:
    """
    Dose-response figure for one outcome x FIAR definition: policy-weighted mean
    response per FIAR bin (y, x100) against the bin's policy-weighted median FIAR
    (x, in %), one line+CI-whisker series per scope. Saved as PNG and PDF.
    """
    os.makedirs(fig_dir, exist_ok=True)
    label = OUTCOME_META.get(outcome, {}).get("label", outcome)
    fig, ax = plt.subplots(figsize=(8.5, 5.5))
    colors = {"NATIONAL": "#1f3b6f", "FL": "#c1440e", "AZ": "#2e7d32"}
    for scope, g in gradients.items():
        if g.empty:
            continue
        g = g.sort_values("fiar_pw_median")
        x = g["fiar_pw_median"].to_numpy() * 100.0
        y = g["y_pw_mean"].to_numpy() * 100.0
        lo = (g["y_pw_mean"] - g["y_pw_ci_lo"]).abs().to_numpy() * 100.0
        hi = (g["y_pw_ci_hi"] - g["y_pw_mean"]).abs().to_numpy() * 100.0
        c = colors.get(scope, None)
        ax.errorbar(x, y, yerr=[lo, hi], fmt="o-", capsize=3, color=c, label=scope,
                    markersize=5, linewidth=1.6, alpha=0.9)
    ax.axhline(0.0, color="grey", linewidth=0.8, linestyle="--", alpha=0.7)
    ax.set_xlabel("Affordability burden — FIAR bin median (%)")
    ax.set_ylabel(f"Policy-weighted mean {outcome} (x100)  — positive = adverse")
    ax.set_title(f"FIAR x {outcome} affordability-response gradient — {label}\n"
                 f"({fiar_definition}, {OUTCOME_YEARS[0]}->{OUTCOME_YEARS[1]})")
    ax.legend(title="Scope", frameon=False)
    ax.grid(True, alpha=0.25)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        out = os.path.join(fig_dir, f"{FIGURE_BASENAME}_{outcome}_{fiar_definition}.{ext}")
        fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Figure saved: {FIGURE_BASENAME}_{outcome}_{fiar_definition}.png / .pdf")


# =============================================================
# MAIN
# =============================================================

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


def main() -> None:
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(base_dir, PROCESSED_DATA_DIR)
    fig_dir = os.path.join(base_dir, OUTPUT_FIGURES_DIR)

    print("=" * 100)
    print("09_FIAR_RESPONSE -- the FIAR x coverage-response link (SQ1, dose-response, all margins)")
    print("=" * 100)
    print(f"  Outcomes: {', '.join(OUTCOMES)}  |  FIAR definitions: {', '.join(FIAR_DEFINITIONS)}  "
          f"|  scopes: {', '.join(REPORT_SCOPES)}")

    # ---- Step A ----
    print("\n--- STEP A: build the FIAR x responses link panel ---")
    panel, attrition_log = build_link_panel(proc_dir)
    print_attrition_report(attrition_log, len(panel), len(panel))

    all_gradient_rows: list[pd.DataFrame] = []
    all_assoc_rows: list[dict] = []

    for fiar_definition in FIAR_DEFINITIONS:
        fiar_col = FIAR_DEFINITION_COL[fiar_definition]
        print(f"\n{'#' * 100}\n# FIAR definition: {fiar_definition}  ({fiar_col})\n{'#' * 100}")

        for outcome in OUTCOMES:
            meta = OUTCOME_META.get(outcome, {"label": outcome, "sample": "?"})
            print(f"\n{'=' * 100}\n== OUTCOME: {outcome} - {meta['label']}  "
                  f"[sample: {meta['sample']}]\n{'=' * 100}")
            gradients_for_fig: dict[str, pd.DataFrame] = {}

            for scope in REPORT_SCOPES:
                df_scope = panel if scope == "NATIONAL" else panel[panel["propertyState"] == scope]
                df_scope = df_scope[np.isfinite(df_scope[fiar_col]) & np.isfinite(df_scope[outcome])].copy()
                if len(df_scope) < N_BINS:
                    print(f"\n  [{outcome} | {scope}] only {len(df_scope):,} tracts -- skipped "
                          f"(need >= N_BINS={N_BINS}).")
                    continue
                print(f"\n--- STEP B/C: outcome={outcome}  scope={scope}  ({len(df_scope):,} tracts, "
                      f"{df_scope['county5'].nunique():,} counties) ---")

                # Step B — gradient
                grad = compute_gradient(df_scope, fiar_col, outcome, scope, fiar_definition)
                gradients_for_fig[scope] = grad
                all_gradient_rows.append(grad)
                first, last = grad.iloc[0], grad.iloc[-1]
                print(f"  Gradient: bin 1 {outcome} (pw mean) = {first['y_pw_mean']:+.4f}  ->  "
                      f"bin {int(last['bin'])} {outcome} = {last['y_pw_mean']:+.4f}  "
                      f"(delta = {last['y_pw_mean'] - first['y_pw_mean']:+.4f})")

                # Step C — association, on the outcome's applicable sample(s)
                for sample, dfs in _samples_for_outcome(df_scope, outcome):
                    if len(dfs) < 3:
                        continue
                    assoc = compute_association(dfs, fiar_col, outcome, scope, fiar_definition, sample)
                    all_assoc_rows.append(assoc)
                    sig = "**" if (np.isfinite(assoc["rho_perm_p"]) and assoc["rho_perm_p"] < 0.05) else \
                          ("*" if (np.isfinite(assoc["rho_perm_p"]) and assoc["rho_perm_p"] < 0.10) else "")
                    print(f"    [{sample:<22}] rho={assoc['spearman_rho']:+.3f} "
                          f"[{assoc['rho_ci_lo']:+.3f},{assoc['rho_ci_hi']:+.3f}] p={assoc['rho_perm_p']:.3f}{sig}  "
                          f"slope/pp={assoc['slope_per_pp_fiar']:+.4f} "
                          f"[{assoc['slope_ci_lo']:+.4f},{assoc['slope_ci_hi']:+.4f}]  "
                          f"semi-elast/doubling={assoc['semi_elasticity_per_doubling']:+.4f} "
                          f"[{assoc['semi_elast_ci_lo']:+.4f},{assoc['semi_elast_ci_hi']:+.4f}]")

            # Step D — figure (one per outcome x FIAR definition)
            if gradients_for_fig:
                make_figure(gradients_for_fig, outcome, fiar_definition, fig_dir)

    # ---- Persist outputs ----
    df_gradient = pd.concat(all_gradient_rows, ignore_index=True) if all_gradient_rows else pd.DataFrame()
    df_assoc = pd.DataFrame(all_assoc_rows)
    df_gradient.to_csv(os.path.join(proc_dir, GRADIENT_FILENAME), index=False)
    df_assoc.to_csv(os.path.join(proc_dir, ASSOCIATION_FILENAME), index=False)
    print(f"\n  Wrote {GRADIENT_FILENAME} ({len(df_gradient)} rows) and "
          f"{ASSOCIATION_FILENAME} ({len(df_assoc)} rows).")

    # ---- SQ1 SUMMARY ----
    print(f"\n{'=' * 78}")
    print("SQ1 SUMMARY -- does each coverage response rise with affordability burden (FIAR)?")
    print(f"{'=' * 78}")
    # Headline sample per outcome: "full" for CER, "survivors" for the intensive margins.
    for fiar_definition in FIAR_DEFINITIONS:
        for outcome in OUTCOMES:
            head_sample = "full" if outcome == CER_OUTCOME else "survivors"
            sub = df_assoc[(df_assoc["sample"] == head_sample) &
                           (df_assoc["fiar_definition"] == fiar_definition) &
                           (df_assoc["outcome"] == outcome)]
            for scope in REPORT_SCOPES:
                r = sub[sub["scope"] == scope]
                if r.empty:
                    continue
                r = r.iloc[0]
                verdict = ("supported" if (np.isfinite(r["rho_perm_p"]) and r["rho_perm_p"] < 0.05
                                           and r["spearman_rho"] > 0 and r["slope_ci_lo"] > 0)
                           else "not clearly supported")
                print(f"  [{fiar_definition} | {outcome:<3} | {scope:<8}] "
                      f"rho={r['spearman_rho']:+.3f} (p={r['rho_perm_p']:.3f}), "
                      f"slope/pp={r['slope_per_pp_fiar']:+.4f} (CI excludes 0: "
                      f"{'yes' if r['slope_ci_lo'] > 0 or r['slope_ci_hi'] < 0 else 'no'}) "
                      f"-> monotone positive gradient {verdict}.")
    print(f"\n  Associational only (FIAR embeds income, which affects coverage decisions directly). "
          f"Confounder-adjusted slopes and the burden-THRESHOLD (kink) test: 10_threshold_reg.py.")
    print(f"{'=' * 78}")


if __name__ == "__main__":
    main()
