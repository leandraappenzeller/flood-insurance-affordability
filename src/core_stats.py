"""Shared numerical rules: weighted quantiles, ACS brackets, terciles.

The module defines once each numerical rule that more than one question
family uses: the weighted quantile, the ACS B19001 income brackets, the
national income-tercile cut, block Moran's I and CPI-U restatement. It
holds no FIAR definition, benchmark or hypothesis. Stages 07, 07b, 09,
09b, 09d, 09e, 10_SQ2_indicators, 10_SQ2_threshold and 11 and the library
sq1_core use it.

Notes
-----
The module belongs to the core layer (see the layering rule in core_io).
Importing it prints nothing, reads or writes no file, runs no subprocess
and changes no global state; pandas and scipy are imported inside the
functions that need them. Every function is pure except
`national_income_tercile_cuts`, which reads its parquet when called and
caches the result by path. tests/test_b19001_definitions_agree.py reads
the B19001_* assignments by AST and compares them with 04, 05, 07, 10
and 13.
"""

from __future__ import annotations

import functools
import os
from collections.abc import Sequence

import numpy as np

# =============================================================
# 1  WEIGHTED QUANTILES
# =============================================================
# SQ1 (09-09e) and SQ2 (10_SQ2_indicators, 10_SQ2_threshold) both use a
# weighted quantile. It is not an SQ1 concept, so it lives in this layer: in
# sq1_core the other families would either break the layering rule by
# importing it or keep copies that drift.
#
# Kept out of this module: equal_weights, weighted_share_above,
# weighted_share_within and central_interval, because nothing outside SQ1
# calls them; county_block_bootstrap, percentile_ci (sq1_core) and 09b's
# holm_adjust, because SQ2 has its own resampling and multiplicity code in
# sq2_core and 10_SQ2_indicators, and moving them would add a second
# bootstrap definition.
#
# A helper belongs here when it carries no domain concept and stages in at
# least two question families already call it.

def weighted_quantiles(
    values: np.ndarray,
    weights: np.ndarray,
    quantiles: Sequence[float],
) -> list[float]:
    """Return weighted quantiles with midpoint interpolation.

    Equal tract weighting and policy weighting call this one function with
    different weights, so the two estimands cannot differ in their
    interpolation rule.

    Parameters
    ----------
    values : numpy.ndarray
        Per-observation values, e.g. tract FIAR.
    weights : numpy.ndarray
        Per-observation weights: unit weights for equal tract weighting,
        n_policies for policy weighting.
    quantiles : sequence of float
        Quantile levels in percent, e.g. [10, 50, 90].

    Returns
    -------
    list of float
        Quantile values in the requested order; all NaN when no
        observation is usable.

    Raises
    ------
    ValueError
        If `values` and `weights` differ in shape.

    Notes
    -----
    The function sorts by value, places each observation at the midpoint of
    its cumulative-weight interval and interpolates linearly between those
    midpoints. With unit weights this is the Hazen (type-5) quantile
    definition; for an odd number of observations it returns exactly the
    middle order statistic, so the equal-weighted median equals the plain median.

    Observations with a non-finite value, a non-finite weight or a
    non-positive weight are dropped. Degenerate bootstrap resamples of a
    thin stratum can leave none, and the function then returns NaN instead
    of indexing an empty array.
    """
    values  = np.asarray(values,  dtype=float)
    weights = np.asarray(weights, dtype=float)
    if values.shape != weights.shape:
        raise ValueError(
            f"weighted_quantiles: values {values.shape} and weights {weights.shape} "
            "must have the same shape")

    valid = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    v, w = values[valid], weights[valid]
    if v.size == 0:
        return [float("nan")] * len(quantiles)

    order = np.argsort(v, kind="mergesort")   # stable, so ties keep input order
    v, w  = v[order], w[order]

    cum     = np.cumsum(w)
    cum_mid = (cum - 0.5 * w) / cum[-1]

    return [float(np.interp(q / 100.0, cum_mid, v)) for q in quantiles]


# =============================================================
# 2  ACS B19001 INCOME BRACKETS
# =============================================================
# The sixteen household-income classes of ACS table B19001 in published
# order (B19001_COLS), their USD bounds (B19001_BOUNDS) and their midpoints
# (B19001_MIDPOINTS), derived from the bounds. The open top class is closed
# at B19001_OPEN_TOP_CLOSE, a value this project chooses.
#
# 09_SQ1_national.py and 10_SQ2_threshold.py import B19001_MIDPOINTS and
# B19001_COLS. B19001_COLS is the key order of B19001_BOUNDS and
# B19001_MIDPOINTS, and that order fixes the FIAR_k column order of the
# shared fiar_tract file. 07_acs_nfip_match.py takes its column list from
# B19001_COLS and its rescue interpolator's bounds from B19001_BOUNDS;
# 10_SQ2_threshold.py takes its bounds (top class reopened) from
# B19001_BOUNDS. 04_acs_data_load.py, 05_acs_quality_check.py and
# 13_figures.py spell the sixteen names for their own purposes (column
# labels, raw bin order, display labels).
# tests/test_b19001_definitions_agree.py checks the deriving places against
# an independent table of the values, and every place against these names
# in this order.

#: The open top class, the published edge it opens at, and the value this
#: project closes it at. The closure is a project assumption, not a Census
#: figure: the top midpoint is the centre of the closed class, and 07's
#: vintage rescue interpolates towards the closure. 10_SQ2_threshold's
#: interpolation variant leaves the class open (its own B19001_BOUNDS sets
#: the top upper bound to infinity); the closure does not reach it.
B19001_OPEN_CLASS: str = "hh_200k_plus"
B19001_OPEN_TOP_OPENS_AT: float = 200_000.0
B19001_OPEN_TOP_CLOSE: float = 300_000.0

#: (lower, upper) USD bounds of the sixteen classes in published order. The
#: midpoints below, 07's rescue interpolator and 10's bounds derive from it.
B19001_BOUNDS: dict[str, tuple[float, float]] = {
    "hh_lt10k":     (0.0,        10_000.0),
    "hh_10k_15k":   (10_000.0,   15_000.0),
    "hh_15k_20k":   (15_000.0,   20_000.0),
    "hh_20k_25k":   (20_000.0,   25_000.0),
    "hh_25k_30k":   (25_000.0,   30_000.0),
    "hh_30k_35k":   (30_000.0,   35_000.0),
    "hh_35k_40k":   (35_000.0,   40_000.0),
    "hh_40k_45k":   (40_000.0,   45_000.0),
    "hh_45k_50k":   (45_000.0,   50_000.0),
    "hh_50k_60k":   (50_000.0,   60_000.0),
    "hh_60k_75k":   (60_000.0,   75_000.0),
    "hh_75k_100k":  (75_000.0,  100_000.0),
    "hh_100k_125k": (100_000.0, 125_000.0),
    "hh_125k_150k": (125_000.0, 150_000.0),
    "hh_150k_200k": (150_000.0, 200_000.0),
    B19001_OPEN_CLASS: (B19001_OPEN_TOP_OPENS_AT, B19001_OPEN_TOP_CLOSE),
}
#: Midpoints in USD: the centre of each class, the top one under the closure.
B19001_MIDPOINTS: dict[str, float] = {
    col: (lo + hi) / 2 for col, (lo, hi) in B19001_BOUNDS.items()}
B19001_COLS: list[str] = list(B19001_BOUNDS.keys())


# =============================================================
# 3  INCOME-TERCILE CUT
# =============================================================
# B19001_MIDPOINTS and national_income_tercile_cuts are two exceptions to
# "no domain concept": they carry an ACS table number and a tract panel
# weighted by in-force policies. The midpoints sit here because 07, 07b, 09,
# 10_SQ2_threshold and 11 read them and would otherwise each keep a copy.
# For the tercile cut the case is open: only SQ2 calls it, and sq2_core
# could hold it as well.
#
# The cut is the project's single definition of low, medium and high
# income. 10_SQ2_threshold's tercile extensions, 10_SQ2_indicators' income
# groups and, through dyn_income_group_national.csv, 13_figures'
# income-tercile figure must rest on the same two dollar figures, and a
# definition reachable only by importing an analysis stage would be copied.
# Neither exception brings a benchmark, verdict or FIAR definition into
# this layer.

@functools.cache
def national_income_tercile_cuts(fiar_tract_path: str) -> tuple[float, float]:
    """Return the national policy-weighted income-tercile cut points.

    The two cut points are the project-wide bounds between low, medium and
    high income.

    Parameters
    ----------
    fiar_tract_path : str
        Path to the baseline fiar_tract parquet with the columns
        median_hh_income and n_policies.

    Returns
    -------
    lo_cut : float
        Lower cut point of tract median household income.
    hi_cut : float
        Upper cut point of tract median household income.

    Raises
    ------
    FileNotFoundError
        If `fiar_tract_path` does not exist.

    Notes
    -----
    The cut points are the terciles of tract median household income
    (B19013), weighted by baseline in-force policies (n_policies), over the
    full baseline fiar_tract panel with every state. The cut therefore does
    not depend on the geographic scope of the calling analysis: a run on a
    subsample classifies its tracts by the national dollar bands, so "low
    income" means one pair of dollar figures everywhere in the thesis.

    The same holds across time passes. Every run cuts the bands on the 2023
    panel of the primary [2023, 2024] pass, and the [2024, 2025] pass reads
    that file instead of cutting on its own baseline. Otherwise a tract could
    change band between the two intervals only because the cut points moved,
    and the two intervals are published side by side (docs/decisions_sq4.md,
    D-J item 3). `10_SQ2_threshold.tercile_cut_source()` resolves the path
    and returns the manifest block that records which file the bands came
    from. Callers are 10_SQ2_threshold.py (tercile extensions) and
    10_SQ2_indicators.py (assign_income_groups, whose
    dyn_income_group_national.csv carries the figures to 13_figures.py).

    Callers assign membership with one rule: income <= lo_cut is low,
    lo_cut < income <= hi_cut is medium, income > hi_cut is high, and a
    missing income is in no group. The function reads the file when called,
    never at import, and caches the result by path because the national
    distribution is fixed within a run. `weighted_quantiles` uses a stable
    sort, so the cut points do not depend on the tie order among tracts
    with the same income.
    """
    import pandas as pd  # local: keeps the module import free of pandas

    if not os.path.exists(fiar_tract_path):
        raise FileNotFoundError(
            f"Missing {fiar_tract_path}. The canonical income-tercile cut is taken "
            f"from the baseline fiar_tract panel; run `python src/09_SQ1_national.py` "
            f"first. There is deliberately no fallback — a tercile cut that silently "
            f"defaults is a cut nobody notices is scope-dependent.")

    nat = pd.read_parquet(fiar_tract_path, columns=["median_hh_income", "n_policies"])
    lo_cut, hi_cut = weighted_quantiles(
        nat["median_hh_income"].to_numpy(dtype=float),
        nat["n_policies"].to_numpy(dtype=float),
        [100.0 / 3.0, 200.0 / 3.0],
    )
    return float(lo_cut), float(hi_cut)


# =============================================================
# 4  BLOCK MORAN'S I
# =============================================================
# The function carries no domain concept: it computes Moran's I of an
# arbitrary vector under block co-membership weights. 10_SQ2_threshold calls
# it for its regression residuals.
#
# It differs from 10_SQ2_indicators.morans_i_county_block, which takes
# tract-level indicators and gets its p-value from a permutation test; this
# function takes a residual vector and uses the normal approximation.
# Neither replaces the other.

def morans_i_block_residuals(values, blocks):
    """Compute block Moran's I under within-block co-membership weights.

    Parameters
    ----------
    values : array_like
        Values to test, e.g. regression residuals.
    blocks : array_like
        Block label of each value, aligned with `values`; in this project
        the county.

    Returns
    -------
    I : float
        Moran's I; NaN when no block has two members or the values do not
        vary.
    E : float
        Expected value of I, -1/(n-1); NaN in the same cases as `I`.
    z : float
        The z-score of I; NaN when its variance is not positive.
    p : float
        Two-sided p-value from the normal approximation.

    Notes
    -----
    The statistic is a geometry-free proxy for spatial autocorrelation,
    because the pipeline carries no tract polygons. Two observations are
    neighbours if they sit in the same block, with row-standardised weights
    w_ij = 1/(m_c - 1) for i != j in block c of size m_c. The p-value uses
    the normal approximation (standard result for Moran's I). z'Wz uses the
    closed form (sum_c z_c)^2 - sum_c z_c^2 per block, so the statistic is
    O(n) and builds no n x n weight matrix.

    Single-member blocks (islands) have no neighbours. They enter the
    denominator z'z but add nothing to z'Wz, which pulls I mildly toward
    zero, so the proxy is conservative. The strict convention drops
    islands; the function keeps them so that it uses the whole vector it
    receives.
    """
    import pandas as pd  # local: keeps the module import free of pandas
    from scipy import stats  # local: keeps the module import free of scipy

    values = np.asarray(values, dtype=float)
    z = values - values.mean()
    g = pd.DataFrame({"c": blocks, "z": z, "z2": z ** 2}).groupby("c").agg(
        zsum=("z", "sum"), z2sum=("z2", "sum"), m=("z", "size"))
    mult = g["m"] >= 2
    mc = g.loc[mult, "m"].to_numpy(float)
    cross = float(((g.loc[mult, "zsum"] ** 2 - g.loc[mult, "z2sum"]) / (mc - 1)).sum())
    z2_tot = float((z ** 2).sum())
    n = len(z)
    S0 = float(mc.sum())
    if S0 == 0 or z2_tot == 0:
        return np.nan, np.nan, np.nan, np.nan
    I = (n / S0) * (cross / z2_tot)  # noqa: E741 - Moran's I
    E = -1.0 / (n - 1)
    S1 = 2.0 * float((mc / (mc - 1)).sum())          # symmetric block weights
    S2 = 4.0 * S0
    var = (n ** 2 * S1 - n * S2 + 3 * S0 ** 2) / ((n ** 2 - 1) * S0 ** 2) - E ** 2
    zsc = (I - E) / np.sqrt(var) if var > 0 else np.nan
    p = 2 * stats.norm.sf(abs(zsc)) if np.isfinite(zsc) else np.nan
    return I, E, zsc, p


# =============================================================
# 5  CPI-U DEFLATOR ARITHMETIC
# =============================================================
# Restating dollars is arithmetic, not an SQ1 concept, and 09 and 15 use
# it, so it lives in this layer and no stage reaches across a layer boundary
# for it. The SQ1 layering exception covers published source facts (numbers
# a citable publication printed), not arithmetic that moves a number.
# The CPI-U values live in data/reference/cpi_u_reference.csv, and
# core_io.load_cpi_u() reads them.

def deflate_to(
    value: float,
    from_year: int,
    to_year: int,
    cpi_u: dict[int, float],
) -> float:
    """Restate a dollar amount from one year's dollars in another's.

    ACS 5-year estimates are published in the dollars of their final survey
    year: the 2019-2023 vintage in 2023 dollars, the 2020-2024 vintage in
    2024 dollars. A premium-to-income ratio compared across vintages
    without restating the denominator would attribute price inflation to
    the change of vintage.

    Parameters
    ----------
    value : float
        Amount in `from_year` dollars.
    from_year : int
        Year whose dollars `value` is expressed in.
    to_year : int
        Year whose dollars to restate `value` in.
    cpi_u : dict of {int : float}
        CPI-U index value by year, as returned by `core_io.load_cpi_u()`.

    Returns
    -------
    float
        `value` times cpi_u[to_year] / cpi_u[from_year]; NaN when either
        year is missing from `cpi_u`.

    Notes
    -----
    The CPI-U table is a parameter, not a module global, so that the
    function reads no file and a caller cannot deflate with a table it
    never validated.
    """
    if from_year not in cpi_u or to_year not in cpi_u:
        return float("nan")
    return float(value) * cpi_u[to_year] / cpi_u[from_year]
