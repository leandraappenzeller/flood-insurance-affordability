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
    stages 00-13 may import core_io and core_stats.
    ONLY SQ1 stages (09, 09b, 09c, 09d, 09e) may import sq1_core.

An SQ2/SQ3/SQ4 stage that imports sq1_core is asserting that SQ2 knows about
SQ1's benchmarks and verdicts, which is false and would make the SQ1 constants
reachable — and therefore changeable — from four more places. With this module in
place there is no longer any exception to that rule.

WHAT LIVES HERE, AND WHAT DELIBERATELY DOES NOT
------------------------------------------------
Here:

  weighted_quantiles    the one weighted-quantile algorithm in the project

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

IMPORT CONTRACT
---------------
Importing this module MUST NOT print anything, read or write any file, run a
subprocess or mutate global state. Every function here is pure.
"""

from __future__ import annotations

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
