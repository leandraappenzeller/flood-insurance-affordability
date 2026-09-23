"""
CORE_STATS.PY — the neutral numerical layer
============================================================================
Statistical primitives that are true of any weighted sample. Nothing here
knows what a FIAR is, what CBO published, what a burden threshold is, or which
hypothesis is being tested.

WHY THIS MODULE EXISTS
----------------------
The weighted-quantile algorithm lived in sq1_core.py, and SQ3 needed it. That
left three options and no good one: SQ3 imports the SQ1 library and the layering
rule is broken; SQ3 keeps its own copy and the two drift, which is precisely what
sq1_core.py was created to end; or the function moves to a layer that is neither
SQ1's nor SQ3's. It moves.

A weighted quantile is not an SQ1 concept. It is the same algorithm whichever
question asks for it, and nothing about it changes if the SQ1 benchmarks change.
Its previous address was an accident of which stage happened to need it first.

LAYERING RULE
-------------
    core layer   (core_io, core_stats)   the bottom; may be imported by anything
    family cores (sq1_core, sq2_core)    sit above it
    stages       (00-13)                 sit above both

    stages 00-13 may import core_io and core_stats.
    ONLY SQ1 stages (09, 09b, 09c, 09d, 09e) may import sq1_core.
    ONLY SQ2/SQ3/SQ4 stages (10, 10b, 11, 11b, 12, 12b) may import sq2_core.
    Stages never import each other's private symbols.

An SQ2/SQ3/SQ4 stage that imports sq1_core is asserting that SQ2 knows about
SQ1's benchmarks and verdicts, which is false and would make the SQ1 constants
reachable — and therefore changeable — from four more places. The same holds
in the other direction for sq2_core.

The two family cores may import THIS layer. They may not import each other: a
family core reaching across would put one question family's vocabulary one
import away from every stage of the other, which is the coupling both were
split out to prevent. When SQ1 and SQ2 genuinely need the same algorithm — the
weighted quantile, block Moran's I, the income-tercile cut — it belongs here,
which is why this module exists at all.

sq2_core.py was added on 2026-08-02 for the second half of that problem. The
SQ2 indicator machinery lived as PRIVATE symbols inside 10_SQ2_indicators.py
and 10_SQ2_threshold.py, and the SQ3 and SQ4 stages reached in and used them —
a rule broken sideways rather than downwards, and one this layering rule did
not previously name. It does now, in the last line above.

This module closed the exception it was created for: 14_casestudies.py
importing sq1_core for weighted_quantiles. It did NOT leave the rule without
exceptions, and this file cannot see whether it did — core_io.py:28-46 documents
one that is still open: 03b_counting_unit_diagnostic.py may import the CBO
published-fact constants from sq1_core, and nothing else. That exception has its
own TODO(author decision), in core_io.py, on whether it stays; read it there.
Neither the exception nor its TODO is this file's to settle.

WHAT LIVES HERE, AND WHAT DELIBERATELY DOES NOT
------------------------------------------------
Here:

  weighted_quantiles    the one weighted-quantile algorithm in the project
  B19001_MIDPOINTS      the ACS B19001 income-bracket midpoints
  national_income_tercile_cuts
                        the one policy-weighted national income-tercile cut
  morans_i_block_residuals
                        block Moran's I of a residual vector (moved here
                        2026-07-31 by the W6 diagnostics brief; see below)

TWO NAMED EXCEPTIONS TO "no domain concept", added 2026-07-29:

    B19001_MIDPOINTS and national_income_tercile_cuts DO carry a domain
    concept — an ACS table number, and a tract panel weighted by in-force
    policies. They are here anyway, because the alternative is what the repo
    actually had: the midpoints copied into 09_SQ1_national.py and
    10_SQ2_threshold.py under a comment asserting that cross-script imports are
    impossible, and the tercile cut defined once inside a digit-prefixed SQ2
    module that 10_SQ2_indicators.py had to load by file path to reach.

    The cut is the project's single definition of "low / medium / high income".
    Every such statement in the thesis — SQ2's tercile extensions, SQ3's state
    comparison, and (through dyn_income_group_national.csv) SQ4's income strata
    — must rest on the same two dollar figures, and a definition reachable only
    by importing an analysis stage is a definition that will be copied.

    What these do NOT bring with them is any benchmark, verdict or FIAR
    definition, so the layering rule above is unchanged in substance.

NOT here, and each for a reason:

  equal_weights, weighted_share_above, weighted_share_within, central_interval
        pure enough to qualify, but nothing outside SQ1 calls them. Moving a
        function no second consumer needs is a guess about a future caller.
  county_block_bootstrap, percentile_ci, the Holm adjustment
        SQ2/SQ3/SQ4 have their own resampling and multiplicity machinery in
        10_SQ2_indicators.py; extracting these would create a second definition
        of a bootstrap rather than remove one.

The rule for adding to this file: a helper belongs here when it carries no
domain concept AND at least two stages in different question-families already
call it. One caller is not a shared layer.

WHY morans_i_block_residuals SATISFIES THAT RULE (added 2026-07-31, W6)
-----------------------------------------------------------------------
It lived as the private _morans_i_block in 11b_SQ3_robustness.py while SQ4 was
its only caller, which is exactly the "one caller is not a shared layer" case.
The W6 diagnostics brief gave the same statistic to 09c (SQ1) and to the
threshold family (SQ2) — three stages in three question-families — so the choice
became the familiar one between a shared layer and three copies of one formula.

It carries no domain concept: it is Moran's I of an arbitrary vector under block
co-membership weights, and knows nothing about counties, tracts, residuals or
hypotheses beyond the names in its docstring.

NOT to be confused with 10_SQ2_indicators.morans_i_county_block, which is a
different statistic on a different object: that one takes tract-level INDICATORS
and gets its p from a permutation test; this one takes a residual vector and uses
the normal approximation. Neither replaces the other, and neither was merged into
the other on the strength of a shared surname.

IMPORT CONTRACT
---------------
Importing this module MUST NOT print anything, read or write any file, run a
subprocess or mutate global state. Every function here is pure EXCEPT
national_income_tercile_cuts, which reads the one parquet it is given when
CALLED — never at import time — and says so in its own docstring.
"""

from __future__ import annotations

import functools
import os
from collections.abc import Sequence

import numpy as np


# =============================================================
# WEIGHTED QUANTILES  (one implementation, used for EVERY estimand)
# =============================================================

def weighted_quantiles(
    values: np.ndarray,
    weights: np.ndarray,
    quantiles: Sequence[float],
) -> list[float]:
    """
    THE canonical weighted-quantile implementation.

    Equal tract weighting and policy weighting are the SAME algorithm called
    with different weights — unit weights for equal weighting, n_policies for
    policy weighting. Keeping one implementation is what makes the two
    estimands genuinely comparable; two implementations would differ in their
    interpolation rule and the difference would be silently attributed to the
    weighting.

    Algorithm: sort by value, place each observation at the MIDPOINT of its own
    cumulative-weight interval, and linearly interpolate between those
    midpoints. With unit weights this is the Hazen (type-5) quantile
    definition; for an odd number of observations it returns exactly the middle
    order statistic, so the equal-weighted median equals the plain median.

    Observations with a non-finite value, a non-finite weight, or a
    non-positive weight are dropped. If nothing usable remains (which happens
    in degenerate bootstrap resamples of a thin stratum) the function returns
    NaN rather than indexing into an empty array.

    Parameters
    ----------
    values : np.ndarray
        Per-observation values (e.g. per-tract FIAR).
    weights : np.ndarray
        Per-observation weights (unit weights for equal tract weighting;
        n_policies for policy weighting).
    quantiles : Sequence[float]
        Quantile levels IN PERCENT, e.g. [10, 50, 90].

    Returns
    -------
    list[float]
        Quantile values, in the order requested.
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
# ACS B19001 INCOME BRACKETS  (the bounds and midpoints live here)
# =============================================================
# The sixteen household-income classes of ACS table B19001, in the published
# class order that B19001_COLS records: their USD bounds (B19001_BOUNDS), with
# the open top class closed at B19001_OPEN_TOP_CLOSE, a value this project
# chooses, and their midpoints (B19001_MIDPOINTS), derived from those bounds.
#
# 09_SQ1_national.py and 10_SQ2_threshold.py both import B19001_MIDPOINTS and
# B19001_COLS from here; B19001_COLS is the key order of B19001_BOUNDS, which
# B19001_MIDPOINTS shares, and that order is what fixes the FIAR_k column order
# of the shared fiar_tract file.
# 07_acs_nfip_match.py, sq3_h7_core.py and 10_SQ2_threshold.py spell no B19001
# table of their own: 07 takes its column list from B19001_COLS and its rescue
# interpolator's bounds from B19001_BOUNDS, sq3_h7_core its edge arrays and 10
# its bounds (top class reopened, as noted below) from B19001_BOUNDS.
# 04_acs_data_load.py, 05_acs_quality_check.py and 13_figures.py still spell
# the sixteen names for their own purposes (column labels, raw bin order and
# display labels); tests/test_b19001_definitions_agree.py holds the deriving
# places to an independent table of the values and every place, deriving or
# spelling, to these names in this order.

#: The open top class, the published edge it opens at, and the value this project
#: closes it at. The closure is an ASSUMPTION, not a Census figure: it is what the
#: top midpoint is the centre of and what the vintage rescue and the H7 grid
#: interpolate towards. 10_SQ2_threshold's interpolation variant deliberately
#: leaves the class open (its own B19001_BOUNDS sets the top upper bound to
#: infinity); that variant is the one place the closure does not reach.
B19001_OPEN_CLASS: str = "hh_200k_plus"
B19001_OPEN_TOP_OPENS_AT: float = 200_000.0
B19001_OPEN_TOP_CLOSE: float = 300_000.0

#: (lower, upper) USD bounds of the sixteen classes, in the published order. This is
#: THE definition: the midpoints below, 07's rescue interpolator, sq3_h7_core's edge
#: arrays and 10's bounds all derive from it.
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
#: Midpoints in USD: the centre of each class, the top one under the closure above.
B19001_MIDPOINTS: dict[str, float] = {
    col: (lo + hi) / 2 for col, (lo, hi) in B19001_BOUNDS.items()}
B19001_COLS: list[str] = list(B19001_BOUNDS.keys())


# =============================================================
# THE ONE INCOME-TERCILE CUT
# =============================================================

@functools.lru_cache(maxsize=None)
def national_income_tercile_cuts(fiar_tract_path: str) -> tuple[float, float]:
    """
    (lo_cut, hi_cut): THE canonical project-wide low/medium/high income bands.

    Policy-weighted NATIONAL terciles of tract median household income (B19013),
    weight = baseline in-force policies (n_policies), over the FULL baseline
    fiar_tract panel at *fiar_tract_path* — EVERY state, read straight from the
    parquet, so the cut is INDEPENDENT of whatever geographic scope the calling
    analysis happens to be running. That independence is the point: the FL/AZ
    re-run classifies its tracts by the SAME national dollar bands as the
    national run rather than re-cutting on the FL/AZ income distribution, and
    "low income" therefore denotes one pair of dollar figures everywhere in the
    thesis.

    THE SAME INDEPENDENCE HOLDS ACROSS TIME PASSES (2026-08-25). The bands are
    cut on the PRIMARY [2023, 2024] pass's 2023 panel in EVERY run: the
    [2022, 2023] and [2024, 2025] passes and the mobile_home and rental_sfh
    universes all read that one file instead of re-cutting on their own
    baseline. Otherwise a tract could be "low income" in one interval's tables
    and "medium" in another's purely because the cut points moved — and the
    three intervals are published side by side (docs/decisions_sq4.md, D-J item
    3), where bands that do not mean the same thing are worse than no bands.
    The path is resolved by `10_SQ2_threshold.tercile_cut_source()`, which also
    returns the manifest block recording WHICH file a run's bands came from.

    Consumers: 10_SQ2_threshold.py (tercile extensions), 10_SQ2_indicators.py
    (Step I3 assign_income_groups, whose dyn_income_group_national.csv carries
    the two figures onward to 11_SQ3_equity.py), 14_casestudies.py.

    Membership is settled by the CALLER, which must use the same rule
    everywhere: inc <= lo_cut is low, lo_cut < inc <= hi_cut is medium,
    inc > hi_cut is high; a missing income falls in NO group.

    Reads a file when called (never at import time), and is cached by path
    because the national distribution is fixed within a run.

    QUANTILE ALGORITHM (changed 2026-07-29). THE WORK IS DONE BY
    weighted_quantiles above — same midpoint-interpolation definition, stable
    mergesort. It used to be done by a since-deleted private helper in
    10_SQ2_threshold.py (policy_weighted_quantiles; the name resolves to nothing
    today, and it went in the same change), whose np.argsort defaulted to an
    UNSTABLE sort: the cut point therefore depended on the tie order numpy
    happened to produce among tracts sharing an income value, which is not a
    reproducible basis for a project-wide classification. That defect belonged to
    the deleted helper and NOT to weighted_quantiles, which is why the order here
    names the current implementation first. On the 2023 panel the low cut moves from $75,326.00 to
    $75,326.36 and the high cut is unchanged at $106,288.30; ACS median incomes
    are whole dollars, so NO tract falls in the gap and NO tract changes
    tercile.
    """
    import pandas as pd                                # local: see IMPORT CONTRACT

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
# BLOCK MORAN'S I  (moved from 11b_SQ3_robustness.py, 2026-07-31, W6)
# =============================================================

def morans_i_block_residuals(values, blocks):
    """Block Moran's I of *values* under co-membership weights within *blocks*.

    A geometry-free proxy for spatial autocorrelation, for a pipeline that carries
    no tract polygons: two observations are "neighbours" iff they sit in the same
    block (in this project, the same county), with row-standardised weights
    w_ij = 1/(m_c - 1) for i != j in block c of size m_c.

    Returns (I, E[I], z, p) with E[I] = -1/(n-1) and p from the normal
    approximation (Cliff & Ord 1972). z'Wz uses the closed form
    (sum_c z_c)^2 - sum_c z_c^2 per block, so the whole statistic stays O(n)
    rather than materialising an n x n weight matrix.

    Single-member blocks ("islands") have no neighbours. They still enter the
    denominator z'z but contribute nothing to z'Wz, which mildly deflates I toward
    zero — i.e. this proxy is CONSERVATIVE. The strict convention drops islands;
    they are kept here so the statistic uses the full vector it was handed.

    Moved verbatim from 12b_SQ4_robustness._morans_i_block on 2026-07-31 (W6),
    when 09c and 10_SQ2_threshold became callers; the arithmetic is unchanged and
    tests/test_sq4_robustness.py compares it against the pre-move implementation
    bit-for-bit on a fixture.
    """
    import pandas as pd                                # local: see IMPORT CONTRACT
    from scipy import stats                            # local: see IMPORT CONTRACT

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
    I = (n / S0) * (cross / z2_tot)
    E = -1.0 / (n - 1)
    S1 = 2.0 * float((mc / (mc - 1)).sum())          # symmetric block weights
    S2 = 4.0 * S0
    var = (n ** 2 * S1 - n * S2 + 3 * S0 ** 2) / ((n ** 2 - 1) * S0 ** 2) - E ** 2
    zsc = (I - E) / np.sqrt(var) if var > 0 else np.nan
    p = 2 * stats.norm.sf(abs(zsc)) if np.isfinite(zsc) else np.nan
    return I, E, zsc, p


# =============================================================
# CPI-U DEFLATOR ARITHMETIC  (moved from sq1_core.py, 2026-08-06)
# =============================================================
# Restating dollars is not an SQ1 concept. It moved here for the reason
# weighted_quantiles did on 2026-07-28: 03b_counting_unit_diagnostic.py needed
# it and reached across a layer boundary to get it, and the fix for that is to
# move the function, not to excuse the import. The SQ1 layering exception is
# for PUBLISHED SOURCE FACTS — numbers a citable publication printed — and this
# is arithmetic, which moves a number.
#
# It stays PURE here for the same reason it was pure there: it takes the CPI-U
# table as a PARAMETER rather than reaching for a global or a file, so this
# module still reads nothing when imported, and a caller cannot deflate with a
# table it never validated. The VALUES live in
# data/reference/cpi_u_reference.csv and are read by core_io.load_cpi_u().

def deflate_to(
    value: float,
    from_year: int,
    to_year: int,
    cpi_u: "dict[int, float]",
) -> float:
    """*value*, expressed in *from_year* dollars, restated in *to_year* dollars.

    Needed because ACS 5-year estimates are published in the dollars of their
    FINAL survey year: the 2019-2023 vintage is in 2023 dollars and the
    2020-2024 vintage in 2024 dollars. Comparing a premium-to-income ratio
    across vintages without restating the denominator would attribute pure price
    inflation to the change of vintage.

    *cpi_u* is {year: index value}, as returned by core_io.load_cpi_u(). It is a
    PARAMETER rather than a module global so that this function reads no file and
    so that a caller cannot deflate with a table it never validated.
    """
    if from_year not in cpi_u or to_year not in cpi_u:
        return float("nan")
    return float(value) * cpi_u[to_year] / cpi_u[from_year]
