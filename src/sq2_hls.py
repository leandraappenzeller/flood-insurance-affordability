"""Build the HLS (2019) grid-bootstrap confidence set for the SQ2 threshold.

Hidalgo, J., Lee, J. & Seo, M. H. (2019), "Robust inference for threshold
regression models", Journal of Econometrics 210(2), 291-309.

The module provides the Stage-2b confidence set of 10_SQ2_threshold.py in
three parts. Part A holds the primitives (A.3): the Epanechnikov kernel,
the rule-of-thumb bandwidth, the retained leave-one-out CV bandwidth and
the scale estimator xi_hat of eq. 16. Part B holds the CLSE gamma_tilde
(A.2), the strict local minima and the bootstrap grid (A.6), and writes the
mandatory points per cell. Stage 2b, `hls_confidence_set`, builds the set
for one cell (A.4, A.5, A.6) and is called by 10 and 10b.

Notes
-----
Run::

    python src/sq2_hls.py

Run before 10. Running the module computes Part B for all twelve cells, so
the rules and the artefact they produce live in one module.

Every equation is cited by its section of
docs/sq2_hls_grid_bootstrap_algorithm.md, the author's transcription
checked against the accepted version of the paper. Nothing is re-derived
from the paper, and nothing marked READING or DEVIATION there is reopened.
The module provides no higher-order kernel and no repair of a degenerate
or non-positive xi_hat; A.10 lists both as decisions for the author, so
xi_hat returns a status and a reason instead, as
10_SQ2_threshold.estimate_eta_hat_sq does for Hansen's eta^2.
tests/test_pass_safety.py reads this file's source text.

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

Part B builds the estimation frame through 10's own builders.

Outputs:

output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points.csv
    Read by 10_SQ2_threshold, 10b, 13.
output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points_manifest.json

10 and 10b read the mandatory points through load_mandatory_points;
output/logs/hls_partB_diag.csv is the per-cell Part B transcript.
"""

# #####################################################################
# 1  IMPORTS
# #####################################################################

from __future__ import annotations

import os
import sys
from typing import Any

import numpy as np

import core_io

# #####################################################################
# 2  PART A: KERNEL, BANDWIDTH, SCALE
# #####################################################################

# tests/test_sq2_hls.py asserts the kernel's moments (kappa_2 = 1/5, on which
# A.3 Remark 2 turns, and kappa_4 = 3/35) numerically; no constant holds them.

#: Silverman-type constant for the Epanechnikov kernel, used only to place the
#: CV search grid (A.3): a_c = c * 2.344 * s_q * n^(-1/5).
CV_CONSTANT: float = 2.344
CV_C_LOW: float = 0.1
CV_C_HIGH: float = 5.0
CV_N_POINTS: int = 40

#: A.3: the production bandwidth is the Epanechnikov rule of thumb at its
#: nominal constant, a = c * 2.344 * s_q * n^(-1/5) with c = 1 chosen a
#: priori; it replaces the CV deviation. K4 (n a^3 -> inf) then holds by
#: construction, since a ~ n^(-1/5) gives n a^3 ~ n^(2/5).
ROT_C: float = 1.0

#: `_nw_loo_fitted` recomputes windows with at most this many other points
#: from the kernel directly, because the prefix-sum expansion cancels
#: catastrophically on tiny windows. Any value that covers the
#: isolated-point case works; the exact and fast paths agree to 1e-15
#: wherever both are well conditioned.
SMALL_WINDOW: int = 8


def epanechnikov(u: np.ndarray | float) -> np.ndarray:
    """Evaluate the Epanechnikov kernel of A.3, Assumption K.

    Parameters
    ----------
    u : numpy.ndarray or float
        Scaled distances.

    Returns
    -------
    numpy.ndarray
        K(u) = 0.75 (1 - u^2) on |u| <= 1, zero outside.

    Notes
    -----
    The kernel is second-order (kappa_2 = 1/5). A.3 Remark 2 shows that a
    fourth-order kernel makes xi_hat inconsistent unless
    E(eps^2 | q = gamma_0) = E(eps^2), which is why A.10 forbids one.
    """
    u = np.asarray(u, dtype=float)
    out = np.zeros_like(u)
    inside = np.abs(u) <= 1.0
    out[inside] = 0.75 * (1.0 - u[inside] ** 2)
    return out


# --- Leave-one-out CV bandwidth (A.3 DEVIATION) ---
def cv_grid(q: np.ndarray, c_low: float = CV_C_LOW, c_high: float = CV_C_HIGH,
            n_points: int = CV_N_POINTS) -> np.ndarray:
    """Return the candidate CV bandwidths c * 2.344 * s_q * n^(-1/5).

    A.3 fixes the constant, the range of c and the number of points. s_q
    is the full-sample standard deviation of q, not the one inside the
    admissible support.

    Parameters
    ----------
    q : numpy.ndarray
        The threshold variable.
    c_low : float, default CV_C_LOW
        Smallest c.
    c_high : float, default CV_C_HIGH
        Largest c.
    n_points : int, default CV_N_POINTS
        Number of log-spaced values of c.

    Returns
    -------
    numpy.ndarray
        The bandwidths, ascending.

    Raises
    ------
    ValueError
        If q has fewer than two values or no finite positive dispersion.
    """
    q = np.asarray(q, dtype=float)
    n = q.size
    if n < 2:
        raise ValueError("cv_grid needs at least two observations")
    s_q = float(np.std(q, ddof=1))
    if not np.isfinite(s_q) or s_q <= 0:
        raise ValueError("cv_grid: the threshold variable has zero or "
                         "non-finite dispersion, so no bandwidth scale exists")
    base = CV_CONSTANT * s_q * n ** (-1.0 / 5.0)
    return base * np.geomspace(c_low, c_high, n_points)


def _nw_loo_fitted(q_sorted: np.ndarray, r_sorted: np.ndarray,
                   a: float) -> tuple[np.ndarray, np.ndarray]:
    """Compute leave-one-out Nadaraya-Watson fitted values on a sorted q.

    Parameters
    ----------
    q_sorted : numpy.ndarray
        The regressor, sorted ascending.
    r_sorted : numpy.ndarray
        The response, in the order of `q_sorted`.
    a : float
        The bandwidth.

    Returns
    -------
    fitted : numpy.ndarray
        Fitted values; NaN where not usable.
    usable : numpy.ndarray
        True where the leave-one-out denominator is strictly positive. A
        point with no neighbour in the bandwidth has no estimate; it is
        reported, never imputed.

    Notes
    -----
    The kernel has compact support, so only the window [q_t - a, q_t + a]
    contributes. Expanding K((q_s - q_t)/a) = 0.75 (1 - (q_s - q_t)^2 / a^2)
    turns every sum into windowed sums of 1, r, q, q r, q^2 and q^2 r, each
    a difference of two prefix sums: O(n log n) per bandwidth instead of
    O(n^2). tests/test_sq2_hls.py checks the result against an explicit
    double loop at n = 200 to 1e-10.
    """
    n = q_sorted.size
    # window [q_t - a, q_t + a] as half-open index bounds
    lo = np.searchsorted(q_sorted, q_sorted - a, side="left")
    hi = np.searchsorted(q_sorted, q_sorted + a, side="right")

    def pre(v: np.ndarray) -> np.ndarray:
        return np.concatenate(([0.0], np.cumsum(v)))

    one, qq, q2 = np.ones(n), q_sorted, q_sorted ** 2
    P1, Pq, Pq2 = pre(one), pre(qq), pre(q2)
    Pr, Pqr, Pq2r = pre(r_sorted), pre(qq * r_sorted), pre(q2 * r_sorted)

    def win(P: np.ndarray) -> np.ndarray:
        return P[hi] - P[lo]

    n_w, s_q1, s_q2 = win(P1), win(Pq), win(Pq2)
    s_r, s_qr, s_q2r = win(Pr), win(Pqr), win(Pq2r)

    inv_a2 = 1.0 / (a * a)
    # sum_s K_ts  and  sum_s K_ts r_s, expanding (q_s - q_t)^2
    S0 = 0.75 * (n_w - inv_a2 * (s_q2 - 2.0 * q_sorted * s_q1 + n_w * q_sorted ** 2))
    S1 = 0.75 * (s_r - inv_a2 * (s_q2r - 2.0 * q_sorted * s_qr + q_sorted ** 2 * s_r))

    # drop the own observation: K(0) = 0.75
    S0 -= 0.75
    S1 -= 0.75 * r_sorted

    # Exact recomputation where the expansion can cancel. For a point whose
    # window holds only itself, sum q_s^2 - 2 q_t sum q_s + n_w q_t^2 is zero
    # mathematically but leaves a floating-point residue of order eps q_t^2,
    # which 1/a^2 magnifies. At small bandwidths it survives `S0 -= 0.75` with
    # the wrong sign, and an isolated point gets an estimate it does not have
    # (at n = 200, a = 0.075 this moved the CV score by 3.6e-3). Small windows
    # are therefore recomputed from the kernel directly; this is O(window) on
    # a few points and leaves the whole CV O(n log n).
    n_others = n_w - 1.0
    suspect = (n_others <= SMALL_WINDOW) | (
        S0 <= 1e-8 * 0.75 * np.maximum(n_others, 1.0))
    for t in np.flatnonzero(suspect):
        lo_t, hi_t = int(lo[t]), int(hi[t])
        k = epanechnikov((q_sorted[lo_t:hi_t] - q_sorted[t]) / a)
        rr = r_sorted[lo_t:hi_t]
        own = t - lo_t                              # index of t inside its window
        k[own] = 0.0                                # leave one out, exactly
        S0[t] = float(k.sum())
        S1[t] = float((k * rr).sum())

    usable = S0 > 0
    fitted = np.full(n, np.nan)
    fitted[usable] = S1[usable] / S0[usable]
    return fitted, usable


def cv_bandwidth(q: np.ndarray, r2: np.ndarray,
                 c_grid: np.ndarray | None = None) -> dict[str, Any]:
    """Choose the leave-one-out CV bandwidth for the r2 regression (A.3).

    The rule is superseded: the production bandwidth is `rot_bandwidth`,
    and no production path calls this function. It is retained for
    tests/test_sq2_hls.py, which checks it against an independent O(n^2)
    reference and shows why the rule was withdrawn.

    Parameters
    ----------
    q : numpy.ndarray
        The threshold variable, one-dimensional.
    r2 : numpy.ndarray
        The response r_{2t} = (delta_hat' x_t)^2, aligned with `q`.
    c_grid : numpy.ndarray or None, optional
        Candidate bandwidths; `cv_grid(q)` when None.

    Returns
    -------
    dict
        The bandwidth `a`, its constant `c`, `ok`, `failure_reason`,
        `at_edge`, `i_min`, the grid, the CV scores, `n_usable`, `n` and a
        `warning`. A dict, because whether the minimum sits on a grid edge
        (A.3 says warn, A.10 says report) and how many points had no
        leave-one-out estimate must travel with the number.

    Raises
    ------
    ValueError
        If q and r2 differ in shape or q is not one-dimensional.

    Notes
    -----
    Where q_t is a regressor, the response is an exact function of q_t, so
    the criterion is minimised at the grid floor and n a^3 falls to about
    0.13, which fails K4 in practice (the dated A.3 paragraph). "The r2
    regression" is the Nadaraya-Watson regression of r_{2t} on q_t, the
    denominator kernel sum of eq. 16; its one bandwidth serves both sums of
    eq. 16 and every bootstrap draw. Criterion (Haerdle & Linton 1994,
    eq. 40 / Thm. 5), unweighted:

        CV(a) = (1/n) sum_t ( r_{2t} - mhat_{-t}(q_t; a) )^2
    """
    q = np.asarray(q, dtype=float)
    r2 = np.asarray(r2, dtype=float)
    if q.shape != r2.shape:
        raise ValueError("cv_bandwidth: q and r2 must have the same shape")
    if q.ndim != 1:
        raise ValueError("cv_bandwidth: q must be one-dimensional")

    grid = cv_grid(q) if c_grid is None else np.asarray(c_grid, dtype=float)
    order = np.argsort(q, kind="mergesort")
    qs, rs = q[order], r2[order]

    scores = np.full(grid.size, np.inf)
    n_usable = np.zeros(grid.size, dtype=int)
    for i, a in enumerate(grid):
        if not (a > 0):
            continue
        fitted, usable = _nw_loo_fitted(qs, rs, float(a))
        k = int(usable.sum())
        n_usable[i] = k
        if k == 0:
            continue
        scores[i] = float(np.mean((rs[usable] - fitted[usable]) ** 2))

    if not np.isfinite(scores).any():
        return {"a": float("nan"), "ok": False,
                "failure_reason": ("no bandwidth on the c-grid yielded a single "
                                   "leave-one-out estimate"),
                "cv_scores": scores, "grid": grid, "i_min": -1,
                "at_edge": False, "c": float("nan"), "n_usable": 0}

    i = int(np.nanargmin(scores))
    base = grid[0] / CV_C_LOW          # = 2.344 * s_q * n^(-1/5)
    at_edge = bool(i == 0 or i == grid.size - 1)
    return {
        "a": float(grid[i]),
        "c": float(grid[i] / base),
        "ok": True,
        "failure_reason": "",
        "at_edge": at_edge,
        "i_min": i,
        "grid": grid,
        "cv_scores": scores,
        "n_usable": int(n_usable[i]),
        "n": int(q.size),
        "warning": ("CV minimum at the c-grid edge (c = "
                    f"{grid[i] / base:.4g}); A.10 requires this to be reported "
                    "before the bandwidth is used in a production cell"
                    if at_edge else ""),
    }


# --- Scale estimator xi_hat (A.3, eq. 16) ---
def rot_bandwidth(q: np.ndarray, c: float = ROT_C) -> float:
    """Return the production bandwidth a = c * 2.344 * s_q * n^(-1/5) (A.3).

    The scale is the one `cv_grid` uses, at a constant fixed a priori
    instead of chosen by the data. Sharing CV_CONSTANT and the s_q
    convention keeps the two rules in the same c units, in which the A.10
    sensitivity is expressed.

    Parameters
    ----------
    q : numpy.ndarray
        The threshold variable.
    c : float, default ROT_C
        The constant.

    Returns
    -------
    float
        The bandwidth.

    Raises
    ------
    ValueError
        If q has fewer than two values or no finite positive dispersion,
        or c is not positive and finite.
    """
    q = np.asarray(q, dtype=float).ravel()
    n = q.size
    if n < 2:
        raise ValueError("rot_bandwidth needs at least two observations")
    s_q = float(np.std(q, ddof=1))
    if not np.isfinite(s_q) or s_q <= 0:
        raise ValueError("rot_bandwidth: the threshold variable has zero or "
                         "non-finite dispersion, so no bandwidth scale exists")
    if not (c > 0) or not np.isfinite(c):
        raise ValueError("rot_bandwidth: c must be a positive finite number")
    return float(c) * CV_CONSTANT * s_q * n ** (-1.0 / 5.0)


def threshold_design(q: np.ndarray, W: np.ndarray, gamma: float) -> np.ndarray:
    """Build the design [W, W * 1{q > gamma}] of A.1 at a fixed threshold.

    When q is a column of W, the switching block holds the raw
    q * 1{q > gamma}, not the centred (q - gamma) * 1{q > gamma} of
    `clse_gamma_tilde`; mixing them would impose continuity where A.5 says
    the resampling must not. Estimation and bootstrap share this function.

    Parameters
    ----------
    q : numpy.ndarray
        The threshold variable.
    W : numpy.ndarray
        The base design, (n, k).
    gamma : float
        The threshold.

    Returns
    -------
    numpy.ndarray
        The (n, 2k) design.

    Raises
    ------
    ValueError
        If W is not (n, k) with n = q.size.
    """
    q = np.asarray(q, dtype=float).ravel()
    W = np.asarray(W, dtype=float)
    if W.ndim != 2 or W.shape[0] != q.size:
        raise ValueError("threshold_design: W must be (n, k) with n = q.size")
    return np.column_stack([W, W * (q > float(gamma)).astype(float)[:, None]])


def v1_bootstrap_sample(q: np.ndarray, W: np.ndarray, y: np.ndarray,
                        gamma_j: float, resid_step1: np.ndarray,
                        eta: np.ndarray) -> dict[str, Any]:
    """Draw the bootstrap responses of A.5 STEP 2 under the V1 deviation.

    y* = alpha_hat(gamma_j)' x_t(gamma_j) + eps_hat(gamma_hat) * eta, with
    alpha_hat re-estimated at the null value gamma_j and the residuals of
    the STEP 1 fit at gamma_hat.

    Parameters
    ----------
    q : numpy.ndarray
        The threshold variable.
    W : numpy.ndarray
        The base design, (n, k).
    y : numpy.ndarray
        The response.
    gamma_j : float
        The null value of the threshold.
    resid_step1 : numpy.ndarray
        Residuals of the STEP 1 fit at gamma_hat, length n.
    eta : numpy.ndarray
        Multipliers, (n, B); the caller draws them, so the draw stays with
        the caller's generator and seed record.

    Returns
    -------
    dict
        Keys y_star (n, B), coef, delta (the jump delta_hat(gamma_j) that
        the diagnostics report) and fitted.

    Raises
    ------
    ValueError
        If `resid_step1` is not of length n.

    Notes
    -----
    HLS print alpha_hat from the gamma_hat fit; A.5 records the departure
    as a deviation. With alpha_hat(gamma_hat) the bootstrap imposes at
    gamma_j the jump fitted at gamma_hat. In setting B that jump has median
    +0.84 to +1.15 against a true +0.20, gamma_hat* lands on gamma_j in
    14-55 % of draws, and coverage runs about 0.30 below the published
    values. Re-estimating at gamma_j gives a median jump of +0.29 to +0.39.
    """
    y = np.asarray(y, dtype=float).ravel()
    resid_step1 = np.asarray(resid_step1, dtype=float).ravel()
    eta = np.atleast_2d(np.asarray(eta, dtype=float))
    if eta.shape[0] != y.size:
        eta = eta.T
    if resid_step1.size != y.size:
        raise ValueError("v1_bootstrap_sample: resid_step1 must be length n")
    Z = threshold_design(q, W, gamma_j)
    coef, *_ = np.linalg.lstsq(Z, y, rcond=None)
    k = np.asarray(W, dtype=float).shape[1]
    fitted = Z @ coef
    return {
        "y_star": fitted[:, None] + resid_step1[:, None] * eta,
        "coef": coef,
        "delta": coef[k:],
        "fitted": fitted,
    }


def xi_hat(q: np.ndarray, x: np.ndarray, delta_hat: np.ndarray,
           resid: np.ndarray, sse_at_gamma_hat: float, gamma_hat: float,
           a: float) -> dict[str, Any]:
    """Compute the scale estimator of HLS eq. 16 once, at gamma_hat.

    The estimator (A.3, and the A.4 READING) is

                (1/n) sum_t (delta_hat' x_t)^2 eps_t^2 K((q_t - gamma_hat)/a)
        xi_hat = ---------------------------------------------------------------
                 S_n(theta_hat) * (1/n) sum_t (delta_hat' x_t)^2 K((q_t - gamma_hat)/a)

    The 1/n factors cancel but are kept, so the code reads as eq. 16.

    Parameters
    ----------
    q : numpy.ndarray
        The threshold variable.
    x : numpy.ndarray
        The full regressor (1, x_t2', q_t)', not the switching design
        x_t(gamma); its column count is checked against `delta_hat`.
    delta_hat : numpy.ndarray
        The estimated regime difference.
    resid : numpy.ndarray
        The LSE residuals at gamma_hat.
    sse_at_gamma_hat : float
        S_n(theta_hat), the mean squared residual of eq. 6, not the sum;
        it is checked against `resid`.
    gamma_hat : float
        The threshold estimate.
    a : float
        The bandwidth, from `rot_bandwidth`.

    Returns
    -------
    dict
        Keys xi_hat, ok, failure_reason and the parts of the ratio. A
        non-positive or non-finite result comes back with ok False and a
        reason (A.10); it is never clipped, floored or replaced.

    Raises
    ------
    ValueError
        If the shapes disagree, `a` is not positive and finite, or
        `sse_at_gamma_hat` is not the mean squared residual.
    """
    q = np.asarray(q, dtype=float).ravel()
    x = np.asarray(x, dtype=float)
    delta_hat = np.asarray(delta_hat, dtype=float).ravel()
    resid = np.asarray(resid, dtype=float).ravel()
    if x.ndim != 2:
        raise ValueError("xi_hat: x must be a 2-D regressor matrix")
    n = q.size
    if not (x.shape[0] == resid.size == n):
        raise ValueError("xi_hat: q, x and resid must agree on n")
    if x.shape[1] != delta_hat.size:
        raise ValueError(
            f"xi_hat: delta_hat has {delta_hat.size} elements but x has "
            f"{x.shape[1]} columns. A.3 requires the FULL regressor "
            f"(1, x_t2', q_t)', not the switching design x_t(gamma).")
    if not (a > 0) or not np.isfinite(a):
        raise ValueError("xi_hat: bandwidth a must be finite and positive")

    mean_sq_resid = float(np.mean(resid ** 2))
    scale = max(1.0, abs(mean_sq_resid), abs(float(sse_at_gamma_hat)))
    if abs(float(sse_at_gamma_hat) - mean_sq_resid) > 1e-8 * scale:
        raise ValueError(
            f"xi_hat: sse_at_gamma_hat = {sse_at_gamma_hat!r} is not the MEAN "
            f"squared residual ({mean_sq_resid!r}). Eq. 6 defines S_n with a "
            f"1/n factor; passing the residual SUM here would scale xi_hat by "
            f"1/n without any other symptom.")

    w = epanechnikov((q - float(gamma_hat)) / float(a))
    g = (x @ delta_hat) ** 2                       # (delta_hat' x_t)^2
    n_in = int(np.count_nonzero(w > 0))

    num = float(np.mean(g * resid ** 2 * w))
    den_kernel = float(np.mean(g * w))
    den = float(sse_at_gamma_hat) * den_kernel

    common = {"a": float(a), "gamma_hat": float(gamma_hat),
              "n_in_bandwidth": n_in, "numerator": num,
              "denominator_kernel_sum": den_kernel, "denominator": den,
              "sse_at_gamma_hat": float(sse_at_gamma_hat), "n": n}
    if n_in == 0:
        return {"xi_hat": float("nan"), "ok": False, **common,
                "failure_reason": ("no observation lies inside the bandwidth "
                                   "around gamma_hat")}
    if not np.isfinite(den) or den <= 0:
        return {"xi_hat": float("nan"), "ok": False, **common,
                "failure_reason": ("eq. 16 denominator is non-positive or "
                                   "non-finite; NOT repaired (A.10)")}
    val = num / den
    if not np.isfinite(val) or val <= 0:
        return {"xi_hat": float(val), "ok": False, **common,
                "failure_reason": ("xi_hat is non-positive or non-finite; NOT "
                                   "repaired (A.10)")}
    return {"xi_hat": float(val), "ok": True, "failure_reason": "", **common}


def r2_from_fit(x: np.ndarray, delta_hat: np.ndarray) -> np.ndarray:
    """Return the response r_{2t} = (delta_hat' x_t)^2 of the CV regression.

    Only `cv_bandwidth` and the tests use it; `xi_hat` forms the same
    expression inline, and tests/test_sq2_hls.py pins the two together.

    Parameters
    ----------
    x : numpy.ndarray
        The full regressor, (n, k).
    delta_hat : numpy.ndarray
        The estimated regime difference, length k.

    Returns
    -------
    numpy.ndarray
        The value r_{2t} per observation.

    Raises
    ------
    ValueError
        If the columns of `x` do not match `delta_hat`.
    """
    x = np.asarray(x, dtype=float)
    delta_hat = np.asarray(delta_hat, dtype=float).ravel()
    if x.ndim != 2 or x.shape[1] != delta_hat.size:
        raise ValueError("r2_from_fit: x columns must match delta_hat")
    return (x @ delta_hat) ** 2


# #####################################################################
# 3  PART B: CLSE AND THE BOOTSTRAP GRID
# #####################################################################

# The governing text is the dated paragraph of A.6 ("grid vs admissible
# support") and the "Source of mandatory points" definition above its Rules.
# The earlier "**This project.**" sentence of A.6 describes a superseded rule
# that this code does not implement; the algorithm document keeps both.

def clse_gamma_tilde(y: np.ndarray, q: np.ndarray, X: np.ndarray,
                     grid: np.ndarray) -> dict[str, Any]:
    """Compute the continuous LSE gamma_tilde of A.2 (HLS eq. 9).

    Under Assumption C the model is

        y_t = x_t' beta_0 + delta_30 (q_t - gamma_0) 1{q_t > gamma_0} + eps_t

    so for each grid gamma y is regressed on [x_t, (q_t - gamma) 1_t(gamma)]
    and gamma_tilde is the argmin of the SSE. Only the slope on q switches.

    Parameters
    ----------
    y : numpy.ndarray
        The response.
    q : numpy.ndarray
        The threshold variable.
    X : numpy.ndarray
        The controls, (n, k), possibly (n, 0).
    grid : numpy.ndarray
        The candidate thresholds.

    Returns
    -------
    dict
        Keys gamma_tilde, sse_at_gamma_tilde, sse_sequence, sse_null,
        i_star and in_support. gamma_tilde is returned wherever the argmin
        falls (A.10); `in_support` says whether it lies in the grid range.

    Raises
    ------
    ValueError
        If X is not 2-D, the lengths disagree or the grid is empty.

    Notes
    -----
    Only z(gamma) = (q - gamma) 1{q > gamma} depends on gamma. Residualising
    y and z on W = [1, X, q] once (Frisch-Waugh) gives
    SSE(gamma) = ||y~||^2 - (y~' z~(gamma))^2 / ||z~(gamma)||^2, the exact
    SSE of the full regression, at O(n) per grid point after one QR.
    """
    y = np.asarray(y, dtype=float).ravel()
    q = np.asarray(q, dtype=float).ravel()
    X = np.asarray(X, dtype=float)
    grid = np.asarray(grid, dtype=float).ravel()
    if X.ndim != 2:
        raise ValueError("clse_gamma_tilde: X must be 2-D (n, k), possibly (n, 0)")
    n = y.size
    if not (q.size == n and X.shape[0] == n):
        raise ValueError("clse_gamma_tilde: y, q and X must agree on n")
    if grid.size == 0:
        raise ValueError("clse_gamma_tilde: empty grid")

    W = (np.column_stack([np.ones(n), X, q]) if X.size
         else np.column_stack([np.ones(n), q]))
    Qw, _ = np.linalg.qr(W)
    y_t = y - Qw @ (Qw.T @ y)
    sse_null = float(y_t @ y_t)

    sse = np.empty(grid.size, dtype=float)
    for i, g in enumerate(grid):
        z = np.where(q > g, q - g, 0.0)
        z_t = z - Qw @ (Qw.T @ z)
        zz = float(z_t @ z_t)
        # Scale-relative guard: an absolute epsilon would behave differently for
        # q in dollars and q in shares. A column that residualises to nothing
        # buys no improvement, which is what leaving SSE at the null says.
        if zz <= 1e-12 * max(float(z @ z), 1.0):
            sse[i] = sse_null
        else:
            sse[i] = sse_null - float(y_t @ z_t) ** 2 / zz
    i_star = int(np.argmin(sse))
    g_tilde = float(grid[i_star])
    return {
        "gamma_tilde": g_tilde,
        "sse_at_gamma_tilde": float(sse[i_star]),
        "sse_sequence": sse,
        "sse_null": sse_null,
        "in_support": bool(float(grid[0]) <= g_tilde <= float(grid[-1])),
        "i_star": i_star,
    }


def strict_local_minima(sse: np.ndarray) -> np.ndarray:
    """Return the indices where SSE is lower than at both neighbours (A.6).

    The function implements the dated A.6 wording literally, so an endpoint
    (one neighbour) and a flat valley (a run of equal SSE) are never
    returned.

    Parameters
    ----------
    sse : numpy.ndarray
        The SSE sequence over the grid.

    Returns
    -------
    numpy.ndarray
        The indices, as int64; empty for fewer than three points.
    """
    v = np.asarray(sse, dtype=float).ravel()
    if v.size < 3:
        return np.empty(0, dtype=np.int64)
    return (np.flatnonzero((v[1:-1] < v[:-2]) & (v[1:-1] < v[2:])) + 1).astype(np.int64)


def build_reference_grid(q_support: np.ndarray, g_ref: int = 38) -> np.ndarray:
    """Return the reference grid of A.6 (ii).

    Parameters
    ----------
    q_support : numpy.ndarray
        The values of q in the admissible support.
    g_ref : int, default 38
        Number of equally spaced probability levels, linspace(0, 1, g_ref).

    Returns
    -------
    numpy.ndarray
        The unique quantiles; levels 0 and 1 make the support's minimum and
        maximum part of the grid by construction.

    Raises
    ------
    ValueError
        If the support is empty or `g_ref` is below 2.
    """
    q_support = np.asarray(q_support, dtype=float).ravel()
    if q_support.size == 0:
        raise ValueError("build_reference_grid: empty support")
    if int(g_ref) < 2:
        raise ValueError("build_reference_grid: g_ref must be at least 2")
    return np.unique(np.quantile(q_support, np.linspace(0.0, 1.0, int(g_ref))))


def build_hls_grid(q: np.ndarray, gamma_hat: float, gamma_tilde: float,
                   mandatory_points: list[dict[str, Any]],
                   min_regime_frac: float, g_ref: int = 38,
                   admissible: np.ndarray | None = None) -> dict[str, Any]:
    """Build the bootstrap grid of A.6 (i)-(iii).

    (i) Points outside the admissible support are dropped and recorded.
    (ii) Points sharing a reference-grid cell are merged to the lowest SSE
    in that cell; gamma_hat and gamma_tilde are never removed. (iii) The
    grid is the unique union of the reference grid and the survivors.

    Parameters
    ----------
    q : numpy.ndarray
        The threshold variable.
    gamma_hat : float
        The threshold estimate.
    gamma_tilde : float
        The CLSE.
    mandatory_points : list of dict
        Points with at least gamma, sse and kind, as written to
        sq2_hls_mandatory_points.csv.
    min_regime_frac : float
        Regime floor; used only when `admissible` is None.
    g_ref : int, default 38
        Size of the reference grid.
    admissible : numpy.ndarray or None, optional
        The production candidate grid; when None, the support is the range
        of q that leaves `min_regime_frac` of the observations on each side.

    Returns
    -------
    dict
        The grid, the reference grid, G, n_reference, n_survivors, the
        dropped, merged and coincident points, the support bounds and
        whether gamma_tilde lies in the support. G = n_reference +
        n_survivors - mandatory_points_coincident exactly, the last term
        counting survivors that equal a reference point or each other.
    """
    q = np.asarray(q, dtype=float).ravel()
    if admissible is None:
        qs = np.sort(q)
        lo_i = int(np.floor(min_regime_frac * qs.size))
        hi_i = int(np.ceil((1.0 - min_regime_frac) * qs.size)) - 1
        support = qs[lo_i:hi_i + 1]
    else:
        support = np.asarray(admissible, dtype=float).ravel()
    lo, hi = float(np.min(support)), float(np.max(support))
    ref = build_reference_grid(support, g_ref)

    # (i) drop and record
    inside, dropped = [], []
    for p in mandatory_points:
        g = float(p["gamma"])
        (inside if lo <= g <= hi else dropped).append(p)
    dropped_gammas = sorted(float(p["gamma"]) for p in dropped)

    # (ii) merge per reference cell. A point exactly on a reference point
    # takes that point's cell.
    PROTECTED = ("gamma_hat", "gamma_tilde")
    cells: dict[int, list] = {}
    survivors: list = []
    for p in inside:
        if str(p.get("kind")) in PROTECTED:
            survivors.append(p)                       # never removed by (ii)
            continue
        cells.setdefault(int(np.searchsorted(ref, float(p["gamma"]), "right")),
                         []).append(p)
    n_merged = 0
    for _cell, pts in sorted(cells.items()):
        survivors.append(min(pts, key=lambda d: float(d["sse"])))
        n_merged += len(pts) - 1

    # (iii) union
    extra = np.array([float(p["gamma"]) for p in survivors], dtype=float)
    grid = np.unique(np.concatenate([ref, extra])) if extra.size else np.unique(ref)
    # Survivors that add no new point to the union.
    n_coincident = int(extra.size - np.setdiff1d(extra, ref).size)
    return {
        "grid": grid,
        "reference_grid": ref,
        "mandatory_points_dropped": dropped_gammas,
        "mandatory_points_merged": int(n_merged),
        "mandatory_points_coincident": n_coincident,
        "G": int(grid.size),
        "n_reference": int(ref.size),
        "n_survivors": int(len(survivors)),
        "support_low": lo,
        "support_high": hi,
        "gamma_tilde_in_support": bool(lo <= float(gamma_tilde) <= hi),
    }


# #####################################################################
# 4  THE MANDATORY-POINTS ARTEFACT (the Part B run)
# #####################################################################

#: The provenance record of the artefact below, written through
#: core_io.stage_manifest.
MANDATORY_POINTS_MANIFEST_RELPATH: str = os.path.join(
    "output", "tables", "sq2", "diagnostics", "hls_mandatory_points",
    "sq2_hls_mandatory_points_manifest.json")

#: Written by main() and read for the grid. The dated A.6 paragraph requires
#: the points to come from each cell's own Stage-2 SSE profile, which only a
#: run over the twelve cells can produce.
MANDATORY_POINTS_RELPATH: str = os.path.join(
    "output", "tables", "sq2", "diagnostics", "hls_mandatory_points",
    core_io.SQ2_HLS_MANDATORY_POINTS_TABLE)

#: A.6: "the ten lowest-SSE survivors are the mandatory local minima".
N_MANDATORY_LOCAL_MINIMA: int = 10


def cell_mandatory_points(tr, df, threshold_variable: str, q_col: str,
                          outcome: str, specification: str,
                          g_ref: int = 38) -> dict[str, Any]:
    """Compute the mandatory points of one cell on the production route.

    The sample, design, grid and SSE sequence come from 10's own functions,
    which already restrict the grid to the admissible support; the only new
    arithmetic is A.2's CLSE and A.6's local-minimum selection.

    Parameters
    ----------
    tr : module
        The loaded 10_SQ2_threshold module.
    df : pandas.DataFrame
        The analysis frame.
    threshold_variable : str
        The cell's threshold variable name.
    q_col : str
        The column of the threshold variable.
    outcome : str
        The cell's outcome.
    specification : str
        The cell's specification.
    g_ref : int, default 38
        Size of the reference grid.

    Returns
    -------
    dict
        The rows, the counts of minima before and after the collapse,
        tau_hat, gamma_tilde, the SSE at both and their ratio, and the grid,
        SSE sequence and q.

    Notes
    -----
    Every row's `sse` is the Stage-2 profile value at its gamma, the
    gamma_tilde row included. The CLSE minimises a different objective, and
    the merge of A.6 (ii) compares SSE across points, so one column must
    hold one quantity.
    """
    controls = tr.controls_for(outcome, specification)
    sub, _meta = tr.prepare_cell_sample(df, outcome, q_col, controls)
    y = sub[outcome].to_numpy(dtype=float)
    q = sub[q_col].to_numpy(dtype=float)
    X = (sub[controls].to_numpy(dtype=float) if controls
         else np.empty((len(sub), 0), dtype=float))
    x_names = controls or None

    grid = tr.build_threshold_grid(q, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
    tau_hat, sse_seq, _fit = tr.estimate_threshold(y, q, X, grid, x_names)
    clse = clse_gamma_tilde(y, q, X, grid)
    gamma_tilde = clse["gamma_tilde"]

    ref = build_reference_grid(grid, g_ref)
    idx = strict_local_minima(sse_seq)

    # Collapse to one point per reference-grid cell; the lowest SSE wins.
    groups: dict[int, list[int]] = {}
    for i in idx:
        groups.setdefault(int(np.searchsorted(ref, float(grid[i]), "right")),
                          []).append(int(i))
    collapsed = []
    for _cell, members in sorted(groups.items()):
        best = min(members, key=lambda j: float(sse_seq[j]))
        collapsed.append((best, len(members)))

    collapsed.sort(key=lambda t: float(sse_seq[t[0]]))
    chosen = collapsed[:N_MANDATORY_LOCAL_MINIMA]

    def sse_at(g: float) -> float:
        return float(sse_seq[int(np.argmin(np.abs(grid - g)))])

    base = {"threshold_variable": threshold_variable, "outcome": outcome,
            "specification": specification}
    rows = [{**base, "gamma": float(tau_hat), "sse": sse_at(tau_hat),
             "kind": "gamma_hat", "rank": 0, "n_collapsed": 1}]
    # gamma_hat is recorded once (A.6); a gamma_tilde equal to it gets no row.
    if not np.isclose(gamma_tilde, tau_hat, rtol=0, atol=0):
        rows.append({**base, "gamma": float(gamma_tilde),
                     "sse": sse_at(gamma_tilde), "kind": "gamma_tilde",
                     "rank": 0, "n_collapsed": 1})
    seen = {float(r["gamma"]) for r in rows}
    rank = 0
    for j, n_coll in chosen:
        g = float(grid[j])
        if g in seen:                 # already carried as gamma_hat/gamma_tilde
            continue
        rank += 1
        rows.append({**base, "gamma": g, "sse": float(sse_seq[j]),
                     "kind": "local_min", "rank": rank, "n_collapsed": int(n_coll)})
        seen.add(g)

    return {
        "rows": rows,
        "n_strict_local_minima": int(idx.size),
        "n_after_collapse": int(len(collapsed)),
        "n_local_min_rows": rank,
        "tau_hat": float(tau_hat),
        "gamma_tilde": gamma_tilde,
        "gamma_tilde_in_support": bool(float(grid[0]) <= gamma_tilde <= float(grid[-1])),
        "sse_at_tau_hat": sse_at(tau_hat),
        "sse_at_gamma_tilde": sse_at(gamma_tilde),
        "sse_ratio_tilde_over_hat": (sse_at(gamma_tilde) / sse_at(tau_hat)
                                     if sse_at(tau_hat) > 0 else float("nan")),
        "n_grid": int(grid.size), "n_tracts": int(len(sub)),
        "grid": grid, "sse_seq": sse_seq, "q": q,
    }


#: The per-cell Part B diagnostic, a run transcript.
HLS_PART_B_DIAG_RELPATH = os.path.join("output", "logs", "hls_partB_diag.csv")


def panel_input_paths(tr: Any, proc_dir: str, nfip_path: str, run_root: str) -> list[str]:
    """Return the files Part B's estimation frame is built from.

    The paths derive from 10's own constants, so a rename in 10 carries
    over.

    Parameters
    ----------
    tr : module
        The loaded 10_SQ2_threshold module.
    proc_dir : str
        The run's data/processed directory.
    nfip_path : str
        Path to the NFIP analysis file.
    run_root : str
        The run root.

    Returns
    -------
    list of str
        The two FIAR tract files, the NFIP analysis file, the baseline ACS
        file, the two Census geography files and 07b's two unit files. FIAR
        and ACS paths go through tr.shared_input, so a pass reads the
        primary tree's.
    """
    xw, ctrel = tr._geo_paths(None, None)
    paths = [tr.shared_input(proc_dir, tr.FIAR_TRACT_FILENAME_TMPL.format(year=y))
             for y in tr.OUTCOME_YEARS]
    paths += [nfip_path,
              tr.shared_input(proc_dir,
                              tr.ACS_ANALYSIS_FILENAME_TMPL.format(year=tr.BASELINE_YEAR)),
              xw, ctrel, *tr.unit_file_paths(run_root)]
    return paths


def main() -> None:
    """Write sq2_hls_mandatory_points.csv for all twelve cells.

    The diagnostic transcript and the manifest are written beside it.
    """
    import time

    import duckdb
    import pandas as pd

    _started = time.time()

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, os.path.join(base_dir, "src"))
    import core_io
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_hls")

    # Reads, writes and 10's read of the points all use core_io.run_root(),
    # the repository root on the primary pass.
    run_root = core_io.run_root()
    dirs = tr.resolve_out_dirs("final", run_root)
    proc_dir = dirs["proc_dir"]
    nfip_path = os.path.join(proc_dir, tr.NFIP_ANALYSIS_FILENAME)

    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='3GB'")
        con.execute("SET threads=2")
        df_base, _ = tr.build_base_panel(proc_dir)
        df, _ = tr.assemble_outcomes(df_base, con, nfip_path)
        df = tr.build_controls(df, proc_dir)
    finally:
        con.close()
    df["weight"] = df["n_policies"].astype(float)
    df["cluster"] = df["county5"]

    all_rows, diag = [], []
    for cand_name, cand_col in tr.THRESHOLD_CANDIDATES.items():
        for outcome in tr.H3_OUTCOMES:
            for spec in (tr.SPEC_BIVARIATE, tr.SPEC_CENSORING):
                r = cell_mandatory_points(tr, df, cand_name, cand_col, outcome, spec)
                all_rows.extend(r["rows"])
                g = build_hls_grid(r["q"], r["tau_hat"], r["gamma_tilde"],
                                   r["rows"], tr.MIN_REGIME_FRAC,
                                   admissible=r["grid"])
                diag.append({
                    "threshold_variable": cand_name, "outcome": outcome,
                    "specification": spec, "n_tracts": r["n_tracts"],
                    "n_grid": r["n_grid"],
                    "n_strict_local_minima": r["n_strict_local_minima"],
                    "n_after_collapse": r["n_after_collapse"],
                    "n_local_min_rows": r["n_local_min_rows"],
                    "k_survivors": g["n_survivors"],
                    "G": g["G"], "n_reference": g["n_reference"],
                    "mandatory_points_merged": g["mandatory_points_merged"],
                    "mandatory_points_coincident": g["mandatory_points_coincident"],
                    "mandatory_points_dropped": g["mandatory_points_dropped"],
                    "tau_hat": r["tau_hat"], "gamma_tilde": r["gamma_tilde"],
                    "gamma_tilde_in_support": r["gamma_tilde_in_support"],
                    "sse_ratio_tilde_over_hat": r["sse_ratio_tilde_over_hat"],
                })
                print(f"  {cand_name:<8}{outcome:<5}{spec:<20}"
                      f"minima {r['n_strict_local_minima']:>5} -> "
                      f"{r['n_after_collapse']:>3} -> {r['n_local_min_rows']:>2}   "
                      f"k={g['n_survivors']:>2}  G={g['G']:>3}  "
                      f"merged={g['mandatory_points_merged']:>3}  "
                      f"dropped={len(g['mandatory_points_dropped'])}")

    out = pd.DataFrame(all_rows)[
        ["threshold_variable", "outcome", "specification", "gamma", "sse",
         "kind", "rank", "n_collapsed"]]
    # Deterministic order, so two runs write byte-identical files.
    out = out.sort_values(["threshold_variable", "outcome", "specification",
                           "kind", "rank", "gamma"], kind="mergesort")
    path = os.path.join(run_root, MANDATORY_POINTS_RELPATH)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out.to_csv(path, index=False, lineterminator="\n")
    print(f"\nwrote {MANDATORY_POINTS_RELPATH}  ({len(out)} rows)")
    # A run transcript, so it goes to the run's log folder and the manifest.
    diag_path = os.path.join(run_root, HLS_PART_B_DIAG_RELPATH)
    os.makedirs(os.path.dirname(diag_path), exist_ok=True)
    pd.DataFrame(diag).to_csv(diag_path, index=False, lineterminator="\n")

    inputs = panel_input_paths(tr, proc_dir, nfip_path, run_root)
    manifest = core_io.stage_manifest(
        analysis=("HLS grid bootstrap, Part B: mandatory points per cell "
                  "(gamma_hat, gamma_tilde, local SSE minima) for the twelve H3 "
                  "cells, per the dated A.6 paragraph of 2026-08-21"),
        script="src/sq2_hls.py",
        base_dir=base_dir,
        input_paths=inputs,
        outputs=[core_io.project_relative(os.path.join(run_root, p), base_dir)
                 for p in (MANDATORY_POINTS_RELPATH, MANDATORY_POINTS_MANIFEST_RELPATH,
                           HLS_PART_B_DIAG_RELPATH)],
        runtime_seconds=time.time() - _started,
        git=core_io.git_state(base_dir),
        seed=None,                        # this stage draws no randomness
        extra={
            **core_io.primary_reads_extra(inputs),   # a pass's primary-tree reads
            "reference_file": f"docs/{core_io.HLS_ALGORITHM_DOC}",
            "governing_paragraph": ("A.6, dated paragraph of 2026-08-21 (grid vs "
                                    "admissible support), and the Source of "
                                    "mandatory points definition above its Rules"),
            "n_cells": len(diag),
            "n_rows": int(len(out)),
            "n_mandatory_local_minima_cap": N_MANDATORY_LOCAL_MINIMA,
            "g_ref": 38,
            "min_regime_frac": float(tr.MIN_REGIME_FRAC),
            "local_minimum_rule": (
                "strict: SSE lower than at BOTH neighbouring grid points; "
                "endpoints and flat valleys excluded. "
                "sq2_trim_diagnostic.local_minimum_indices is SUPERSEDED for grid "
                "purposes (it admits one-sided endpoint minima); the trim "
                "diagnostic itself is untouched."),
        },
    )
    core_io.write_manifest(
        os.path.join(run_root, MANDATORY_POINTS_MANIFEST_RELPATH), manifest, base_dir)
    print("wrote " + MANDATORY_POINTS_MANIFEST_RELPATH)


# #####################################################################
# 5  STAGE 2b: THE CONFIDENCE SET
# #####################################################################

#: A.6/HLS Section 6: B = 399. The set interpolates between grid points, so
#: the grid density sets its resolution and B only the precision of the
#: per-point quantile (399 draws place the 95 % quantile at the 380th order
#: statistic).
HLS_B_PRIMARY: int = 399
HLS_LEVEL: float = 0.95


def load_mandatory_points(base_dir: str, threshold_variable: str, outcome: str,
                          specification: str) -> list[dict[str, Any]]:
    """Read the cell's mandatory points from the Part B artefact.

    The points are read, never rebuilt, so the rule has one implementation.

    Parameters
    ----------
    base_dir : str
        The root that MANDATORY_POINTS_RELPATH is resolved against.
    threshold_variable : str
        The cell's threshold variable name.
    outcome : str
        The cell's outcome.
    specification : str
        The cell's specification.

    Returns
    -------
    list of dict
        One dict per point with gamma, sse and kind.

    Raises
    ------
    FileNotFoundError
        If the artefact is missing.
    ValueError
        If the artefact holds no row for the cell.
    """
    import csv
    path = os.path.join(base_dir, MANDATORY_POINTS_RELPATH)
    if not os.path.exists(path):
        raise FileNotFoundError(
            "mandatory-point artefact missing: %s. Run sq2_hls.main() (Part B) "
            "before Stage 2b." % MANDATORY_POINTS_RELPATH)
    rows = []
    with open(path, encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            if (r["threshold_variable"] == threshold_variable
                    and r["outcome"] == outcome
                    and r["specification"] == specification):
                rows.append({"gamma": float(r["gamma"]), "sse": float(r["sse"]),
                             "kind": r["kind"]})
    if not rows:
        raise ValueError(
            "no mandatory points for cell (%s, %s, %s) in %s"
            % (threshold_variable, outcome, specification,
               MANDATORY_POINTS_RELPATH))
    return rows


def mask_components(grid: np.ndarray, accepted: np.ndarray
                    ) -> list[tuple[float, float, int]]:
    """Return the connected components of a boolean acceptance mask.

    The convention is that of 10_SQ2_threshold.accepted_set_components,
    which takes a scalar critical value; the HLS critical value varies with
    gamma, so the mask is passed instead.

    Parameters
    ----------
    grid : numpy.ndarray
        The grid, ascending.
    accepted : numpy.ndarray
        Boolean acceptance per grid point.

    Returns
    -------
    list of tuple of (float, float, int)
        (lo, hi, n) per component, in grid order.
    """
    accepted = np.asarray(accepted, dtype=bool)
    comps: list[tuple[float, float, int]] = []
    start = None
    for i, flag in enumerate(accepted):
        if flag and start is None:
            start = i
        elif not flag and start is not None:
            comps.append((float(grid[start]), float(grid[i - 1]), i - start))
            start = None
    if start is not None:
        comps.append((float(grid[start]), float(grid[-1]),
                      int(accepted.size - start)))
    return comps


def _sse_sweep(q: np.ndarray, W: np.ndarray, Y: np.ndarray,
               grid: np.ndarray) -> np.ndarray:
    """Compute the concentrated SSE(gamma) of every column of Y over a grid.

    Parameters
    ----------
    q : numpy.ndarray
        The threshold variable.
    W : numpy.ndarray
        The base design, (n, k).
    Y : numpy.ndarray
        The responses, (n, B).
    grid : numpy.ndarray
        The thresholds, ascending.

    Returns
    -------
    numpy.ndarray
        SSE, (G, B). A gamma whose upper regime is rank deficient gets
        SSE_null, meaning the split buys nothing.

    Notes
    -----
    For y = W beta + W_above(gamma) delta + e with beta concentrated out,
    SSE(gamma) = SSE_null - u'V^-1 u, where u = Wa'y - Sa S^-1 W'y,
    V = Sa - Sa S^-1 Sa, Sa = Wa'Wa and Wa is W restricted to q > gamma.
    Only Sa and Wa'y depend on gamma, and both shrink as gamma rises, so
    the sweep removes each observation once: O(n k B) plus O(G k^2 B) for
    the solves.
    """
    q = np.asarray(q, float).ravel()
    W = np.asarray(W, float)
    Y = np.atleast_2d(np.asarray(Y, float))
    if Y.shape[0] != q.size:
        Y = Y.T
    order = np.argsort(q, kind="mergesort")
    qs, Ws, Ys = q[order], W[order], Y[order]
    S = Ws.T @ Ws
    Sinv = np.linalg.pinv(S)
    t = Ws.T @ Ys
    sse_null = np.einsum("ij,ij->j", Ys, Ys) - np.einsum("ij,ij->j", t, Sinv @ t)
    Sa, ta = S.copy(), t.copy()
    out = np.empty((grid.size, Ys.shape[1]), dtype=float)
    cut = 0
    for gi, g in enumerate(grid):
        new_cut = int(np.searchsorted(qs, g, side="right"))
        if new_cut > cut:
            blk = Ws[cut:new_cut]
            Sa -= blk.T @ blk
            ta -= blk.T @ Ys[cut:new_cut]
            cut = new_cut
        SaSinv = Sa @ Sinv
        V = Sa - SaSinv @ Sa
        u = ta - SaSinv @ t
        try:
            out[gi] = sse_null - np.einsum("ij,ij->j", u, np.linalg.solve(V, u))
        except np.linalg.LinAlgError:
            out[gi] = sse_null
    bad = ~np.isfinite(out)
    if bad.any():
        out[bad] = np.repeat(sse_null[None, :], grid.size, 0)[bad]
    return out


def _xi_star_by_group(q, W, Y, grid, i_star, a):
    """Compute xi_hat* (eq. 18) of every draw at the draw's own gamma_hat*.

    The denominator is S*_n(theta_hat*), the bootstrap objective (17) at
    its minimiser, not the printed S_n (A.5 READING). Draws at the same
    grid point share a design and so one least-squares solve.

    Parameters
    ----------
    q : numpy.ndarray
        The threshold variable.
    W : numpy.ndarray
        The base design, (n, k).
    Y : numpy.ndarray
        The bootstrap responses, (n, B).
    grid : numpy.ndarray
        The estimation grid.
    i_star : numpy.ndarray
        Grid index of each draw's gamma_hat*.
    a : float
        The bandwidth.

    Returns
    -------
    numpy.ndarray
        The value xi_hat* per draw; NaN where the denominator is not
        positive.
    """
    B = Y.shape[1]
    xi = np.full(B, np.nan)
    k = W.shape[1]
    for j in np.unique(i_star):
        m = i_star == j
        Z = threshold_design(q, W, float(grid[j]))
        coef, *_ = np.linalg.lstsq(Z, Y[:, m], rcond=None)
        resid = Y[:, m] - Z @ coef
        delta = coef[k:, :]
        w = epanechnikov((q - float(grid[j])) / a)[:, None]
        gmat = (W @ delta) ** 2
        num = np.mean(gmat * resid ** 2 * w, axis=0)
        den = np.mean(resid ** 2, axis=0) * np.mean(gmat * w, axis=0)
        with np.errstate(divide="ignore", invalid="ignore"):
            xi[m] = np.where(den > 0, num / den, np.nan)
    return xi


def hls_confidence_set(
    y: np.ndarray, q: np.ndarray, X: np.ndarray, grid: np.ndarray,
    sse_seq: np.ndarray, tau_hat: float, mandatory_points: list[dict[str, Any]],
    min_regime_frac: float, seed: int, b: int = HLS_B_PRIMARY,
    level: float = HLS_LEVEL, g_ref: int = 38, c: float = ROT_C,
) -> dict[str, Any]:
    """Build the Hidalgo-Lee-Seo (2019) grid-bootstrap set for one cell.

    A.4: the set is {gamma : xi_hat^-1 QLR_n(gamma) <= F*_n(s | gamma)},
    with F*_n estimated at the bootstrap grid points of A.6 and linearly
    interpolated between them, and QLR_n read off the full Stage-2 grid, so
    the set has the resolution of the estimation grid.

    Parameters
    ----------
    y : numpy.ndarray
        The response.
    q : numpy.ndarray
        The threshold variable.
    X : numpy.ndarray
        The controls, (n, k), possibly empty.
    grid : numpy.ndarray
        The Stage-2 estimation grid.
    sse_seq : numpy.ndarray
        The Stage-2 SSE sequence over `grid`.
    tau_hat : float
        The threshold estimate.
    mandatory_points : list of dict
        The cell's points from `load_mandatory_points`.
    min_regime_frac : float
        The regime floor, passed to `build_hls_grid`.
    seed : int
        Seed of the multiplier draws.
    b : int, default HLS_B_PRIMARY
        Draws per bootstrap grid point.
    level : float, default HLS_LEVEL
        Confidence level.
    g_ref : int, default 38
        Size of the reference grid.
    c : float, default ROT_C
        Bandwidth constant.

    Returns
    -------
    dict
        The set summary and `grid_rows`, one row per bootstrap grid point.
        set_low and set_high are the outer hull of the accepted gamma, as
        in Hansen's LR set in 10_SQ2_threshold; with n_components > 1 some
        gamma between them is rejected. width_pp is the measure, the sum
        of the component widths, not high minus low. When xi_hat fails,
        ok is False and the set fields are empty.

    Notes
    -----
    xi_hat is evaluated once, at gamma_hat (A.4 READING: pairing with
    eq. 18's xi_hat* at gamma_hat*). STEP 2 is the V1 generator (A.5
    DEVIATION) and the bandwidth the rule of thumb at c = 1 (A.3); both
    come from this module, so Part C and the Monte Carlo cannot diverge.
    """
    y = np.asarray(y, float).ravel()
    q = np.asarray(q, float).ravel()
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    grid = np.asarray(grid, float).ravel()
    sse_seq = np.asarray(sse_seq, float).ravel()
    n = y.size

    # [W, W*1{q>gamma}] with W = [1, q, X] spans the same space as 10's
    # _design_matrix [d1, d2, d1*q, d2*q, d1*X, d2*X], so SSE(gamma) and
    # tau_hat agree, and delta below is the regime difference 10 reports.
    W = np.column_stack([np.ones(n), q] + ([X] if X.size else []))

    gamma_tilde = float(clse_gamma_tilde(y, q, X, grid)["gamma_tilde"])
    built = build_hls_grid(q, float(tau_hat), gamma_tilde, mandatory_points,
                           min_regime_frac, g_ref=g_ref, admissible=grid)
    bgrid = np.asarray(built["grid"], float)

    i_hat = int(np.argmin(np.abs(grid - float(tau_hat))))
    sse_hat = float(sse_seq[i_hat])
    Z_hat = threshold_design(q, W, float(tau_hat))
    coef_hat, *_ = np.linalg.lstsq(Z_hat, y, rcond=None)
    resid = y - Z_hat @ coef_hat
    delta_hat = coef_hat[W.shape[1]:]

    a = rot_bandwidth(q, c)
    xi = xi_hat(q, W, delta_hat, resid, float(np.mean(resid ** 2)),
                float(tau_hat), a)
    if not xi["ok"]:
        return {"ok": False, "failure_reason": "xi_hat: " + xi["failure_reason"],
                "bandwidth_a": a, "xi_hat": float(xi["xi_hat"]),
                "gamma_tilde": gamma_tilde, "G": int(bgrid.size), "B": int(b),
                "grid_rows": [], **_empty_set_fields()}
    xi_v = float(xi["xi_hat"])

    # QLR_n over the FULL Stage-2 grid, scaled once.
    qlr_scaled = n * (sse_seq - sse_hat) / sse_hat / xi_v

    rng = np.random.default_rng(int(seed))
    fstar = np.empty(bgrid.size)
    n_valid = np.zeros(bgrid.size, dtype=int)
    for jb, gj in enumerate(bgrid):
        eta = rng.standard_normal((n, b))              # A.5: eta ~ N(0,1)
        Ys = v1_bootstrap_sample(q, W, y, float(gj), resid, eta)["y_star"]
        ss = _sse_sweep(q, W, Ys, grid)
        ist = np.argmin(ss, axis=0)
        smin = ss[ist, np.arange(b)]
        sj = _sse_sweep(q, W, Ys, np.array([float(gj)]))[0]
        qlr_star = n * (sj - smin) / smin
        xs = _xi_star_by_group(q, W, Ys, grid, ist, a)
        ok = np.isfinite(xs) & (xs > 0) & np.isfinite(qlr_star)
        n_valid[jb] = int(ok.sum())
        fstar[jb] = (float(np.quantile(qlr_star[ok] / xs[ok], level))
                     if ok.sum() > 1 else float("nan"))

    crit_on_grid = np.interp(grid, bgrid, fstar)
    accepted = qlr_scaled <= crit_on_grid
    comps = mask_components(grid, accepted)
    lo, hi = float(grid[0]), float(grid[-1])
    hull_lo = float(grid[accepted].min()) if accepted.any() else float("nan")
    hull_hi = float(grid[accepted].max()) if accepted.any() else float("nan")
    measure = float(sum(h - c_lo for c_lo, h, _ in comps))

    grid_rows = [{"gamma_j": float(bgrid[j]),
                  "bootstrap_q95": float(fstar[j]),
                  "qlr_scaled": float(np.interp(bgrid[j], grid, qlr_scaled)),
                  "accepted": bool(np.interp(bgrid[j], grid, qlr_scaled)
                                   <= fstar[j]) if np.isfinite(fstar[j]) else False,
                  "n_draws_valid": int(n_valid[j])}
                 for j in range(bgrid.size)]

    return {
        "ok": True, "failure_reason": "",
        "gamma_tilde": gamma_tilde,
        "gamma_tilde_in_support": bool(lo <= gamma_tilde <= hi),
        "bandwidth_a": a, "xi_hat": xi_v,
        "G": int(bgrid.size), "B": int(b), "seed": int(seed),
        "set_low": hull_lo, "set_high": hull_hi,
        "width_pp": measure,
        "n_components": len(comps),
        "full_support": bool(accepted.all()),
        "touches_floor_low": bool(accepted.any() and np.isclose(hull_lo, lo)),
        "touches_floor_high": bool(accepted.any() and np.isclose(hull_hi, hi)),
        "mandatory_points_dropped": built["mandatory_points_dropped"],
        "mandatory_points_merged": built["mandatory_points_merged"],
        "mandatory_points_coincident": built["mandatory_points_coincident"],
        "n_fstar_non_finite": int((~np.isfinite(fstar)).sum()),
        "components": comps,
        "accepted": accepted,
        "qlr_scaled": qlr_scaled,
        "crit_on_grid": crit_on_grid,
        "grid_rows": grid_rows,
    }


def _empty_set_fields() -> dict[str, Any]:
    """Return the set fields for a failed Stage 2b: NaN and False, no guess.

    Returns
    -------
    dict
        The set fields with NaN, False, zero or empty values.
    """
    return {
        "gamma_tilde_in_support": False,
        "set_low": float("nan"), "set_high": float("nan"),
        "width_pp": float("nan"), "n_components": 0,
        "full_support": False, "touches_floor_low": False,
        "touches_floor_high": False,
        "mandatory_points_dropped": [], "mandatory_points_merged": 0,
        "mandatory_points_coincident": 0,
        "n_fstar_non_finite": 0, "components": [],
        "accepted": np.zeros(0, dtype=bool), "qlr_scaled": np.zeros(0),
        "crit_on_grid": np.zeros(0),
    }


# #####################################################################
# 6  CLI
# #####################################################################

if __name__ == "__main__":
    main()
