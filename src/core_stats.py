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
reachable — and therefore changeable — from four more places.

This module closed the exception it was created for: 11_SQ3_statecomparison.py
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
# ACS B19001 INCOME BRACKETS  (one copy, was three)
# =============================================================
# Midpoints in USD of the ACS table B19001 household-income brackets. The top
# bracket is open-ended ($200,000 or more); 250,000 is the conventional working
# midpoint for it and is a CHOICE, not a published figure.
#
# This dict was copied into 09_SQ1_national.py and 10_SQ2_threshold.py, the
# latter under a comment claiming that "each numbered script in this repo is
# self-contained (no cross-script imports; digit-prefixed filenames are not
# valid Python module names)". That premise stopped being true when core_io and
# core_stats were created — a digit-prefixed FILENAME cannot be imported, but
# these modules can be, and both scripts already import them. A comment that
# justifies a copy outlives the constraint it was written under and licenses
# the next copy, so the constant moved here and that comment went.
#
# It moved for ONE of the two, not both. 10_SQ2_threshold.py imports the dict
# from here and defines none of its own. 09_SQ1_national.py still defines its
# own copy and still uses it, despite importing this module — so the constant
# has two definitions in the repository, not one, and a sentence here saying
# otherwise would be the same failure this comment was written to describe.
#
# TODO(author decision): whether 09_SQ1_national.py's copy goes. The two dicts
# are NUMERICALLY IDENTICAL — 16 keys, no differing value — so no estimate
# depends on which one is read and this is redundancy, not a defect that moves a
# number. SQ1 is frozen and its baseline is captured, so removing the copy means
# re-running and re-capturing; that is the trade, and it is the author's to make.

B19001_MIDPOINTS: dict[str, float] = {
    "hh_lt10k":     5_000.0,
    "hh_10k_15k":   12_500.0,
    "hh_15k_20k":   17_500.0,
    "hh_20k_25k":   22_500.0,
    "hh_25k_30k":   27_500.0,
    "hh_30k_35k":   32_500.0,
    "hh_35k_40k":   37_500.0,
    "hh_40k_45k":   42_500.0,
    "hh_45k_50k":   47_500.0,
    "hh_50k_60k":   55_000.0,
    "hh_60k_75k":   67_500.0,
    "hh_75k_100k":  87_500.0,
    "hh_100k_125k": 112_500.0,
    "hh_125k_150k": 137_500.0,
    "hh_150k_200k": 175_000.0,
    "hh_200k_plus": 250_000.0,
}
B19001_COLS: list[str] = list(B19001_MIDPOINTS.keys())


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

    Consumers: 10_SQ2_threshold.py (tercile extensions), 10_SQ2_indicators.py
    (Step I3 assign_income_groups, whose dyn_income_group_national.csv carries
    the two figures onward to 12_SQ4_equity.py), 11_SQ3_statecomparison.py.

    Membership is settled by the CALLER, which must use the same rule
    everywhere: inc <= lo_cut is low, lo_cut < inc <= hi_cut is medium,
    inc > hi_cut is high; a missing income falls in NO group.

    Reads a file when called (never at import time), and is cached by path
    because the national distribution is fixed within a run.

    QUANTILE ALGORITHM (changed 2026-07-29). This used to call
    10_SQ2_threshold.policy_weighted_quantiles, whose np.argsort defaults to an
    UNSTABLE sort: the cut point therefore depended on the tie order numpy
    happened to produce among tracts sharing an income value, which is not a
    reproducible basis for a project-wide classification. It now uses
    weighted_quantiles above — same midpoint-interpolation definition, stable
    mergesort. On the 2023 panel the low cut moves from $75,326.00 to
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
