"""
SQ2_HLS.PY — the HLS (2019) grid-bootstrap primitives.

Hidalgo, J., Lee, J. & Seo, M. H. (2019), "Robust inference for threshold
regression models", Journal of Econometrics 210(2), 291-309.

EVERY EQUATION HERE IS CITED BY ITS SECTION IN
`docs/sq2_hls_grid_bootstrap_algorithm.md`, which is the author's transcription
checked against the JoE accepted version on 2026-08-21. Nothing is re-derived
from the paper, and nothing marked READING or DEVIATION in that file is
re-opened here.

WHAT PART A PROVIDES
--------------------
    epanechnikov(u)     the kernel of Assumption K (A.3), kappa_2 = 1/5
    cv_bandwidth(...)   the DEVIATION bandwidth: leave-one-out CV on the r2
                        regression (A.3, author clarification 2026-08-21)
    xi_hat(...)         the scale estimator of eq. 16 (A.3), evaluated ONCE at
                        gamma_hat

WHAT IT DELIBERATELY DOES NOT PROVIDE
-------------------------------------
No higher-order kernel, and no repair of a degenerate or non-positive xi_hat.
A.10 lists both as items the agent must not resolve alone: `xi_hat` returns a
status and a reason instead of a number it cannot justify, exactly as
`10_SQ2_threshold.estimate_eta_hat_sq` does for Hansen's eta^2.

WHY THE CV IS NOT A DOUBLE LOOP
-------------------------------
The Epanechnikov kernel has compact support, so for a given bandwidth only the
q-window [q_t - a, q_t + a] contributes. Expanding

    K((q_s - q_t)/a) = 0.75 * (1 - (q_s - q_t)^2 / a^2)

inside that window turns every Nadaraya-Watson sum into a fixed combination of
windowed sums of 1, r, q, q*r, q^2 and q^2*r, each of which is a difference of
two prefix sums once q is sorted. The whole CV curve therefore costs
O(n log n) per bandwidth instead of O(n^2). At the production n (~23,000) the
naive form would need a 23,000 x 23,000 kernel matrix per bandwidth, 40 times.

`tests/test_sq2_hls.py` checks this against an explicit double loop at n = 200
to 1e-10, which is the only reason the fast form may be trusted.
"""

from __future__ import annotations

import os
import sys
from typing import Any

import numpy as np

# ---------------------------------------------------------------------------
# Kernel (A.3, Assumption K)
# ---------------------------------------------------------------------------
#: Exact moments of the Epanechnikov kernel below, as rationals. A.3 quotes
#: kappa_2 = 1/5 and Remark 2 turns on kappa_2 != 0; kappa_4 is carried so the
#: test suite can show the kernel is second-order, which is what forbids the
#: bias correction A.10 rules out.
KAPPA_2: float = 1.0 / 5.0
KAPPA_4: float = 3.0 / 35.0

#: Silverman-type constant for the Epanechnikov kernel, used only to place the
#: CV search grid (A.3): a_c = c * 2.344 * s_q * n^(-1/5).
CV_CONSTANT: float = 2.344
CV_C_LOW: float = 0.1
CV_C_HIGH: float = 5.0
CV_N_POINTS: int = 40

#: A.3 (author decision 2026-08-21, superseding the CV DEVIATION). The
#: PRODUCTION bandwidth is the Epanechnikov rule of thumb at its nominal
#: constant: a = c * 2.344 * s_q * n^(-1/5) with c = 1, chosen a priori. K4
#: (n a^3 -> inf) then holds by construction, since a ~ n^(-1/5) gives
#: n a^3 ~ n^(2/5). c in {0.5, 2} is the A.10 sensitivity, not a search.
ROT_C: float = 1.0
ROT_C_SENSITIVITY: tuple[float, ...] = (0.5, 2.0)

#: Windows with at most this many OTHER points are recomputed from the kernel
#: directly inside `_nw_loo_fitted`, because the prefix-sum expansion cancels
#: catastrophically on tiny windows. Not a tuning parameter: any value large
#: enough to cover the isolated-point case works, and the exact and fast paths
#: agree to 1e-15 wherever both are well conditioned.
SMALL_WINDOW: int = 8


def epanechnikov(u: np.ndarray | float) -> np.ndarray:
    """K(u) = 0.75 (1 - u^2) on |u| <= 1, zero outside (A.3, Assumption K).

    Symmetric, twice continuously differentiable on the interior, kappa_2 = 1/5
    and kappa_4 = 3/35 — a SECOND-order kernel. A.3 Remark 2 shows a
    fourth-order kernel (kappa_2 = 0) drives xi_hat to a limit that is not zeta
    unless the error variance is constant at gamma_0, which is why A.10 forbids
    one. Nothing here is tunable.
    """
    u = np.asarray(u, dtype=float)
    out = np.zeros_like(u)
    inside = np.abs(u) <= 1.0
    out[inside] = 0.75 * (1.0 - u[inside] ** 2)
    return out


# ---------------------------------------------------------------------------
# Leave-one-out CV bandwidth (A.3 DEVIATION + author clarification 2026-08-21)
# ---------------------------------------------------------------------------
def cv_grid(q: np.ndarray, c_low: float = CV_C_LOW, c_high: float = CV_C_HIGH,
            n_points: int = CV_N_POINTS) -> np.ndarray:
    """The candidate bandwidths: c * 2.344 * s_q * n^(-1/5), c log-spaced.

    A.3 fixes the constant, the range of c and the number of points. `s_q` is
    the FULL-SAMPLE standard deviation of q (author decision 2026-08-21), not
    the standard deviation inside the admissible support.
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
    """Leave-one-out Nadaraya-Watson fitted values on a SORTED q.

    Returns (fitted, usable) where `usable` marks the points whose leave-one-out
    denominator is strictly positive. A point with no neighbour inside the
    bandwidth has no leave-one-out estimate at all; it is reported, never
    imputed.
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

    # ---- exact recomputation where the expansion can cancel --------------
    # The expansion evaluates sum (q_s - q_t)^2 as
    # sum q_s^2 - 2 q_t sum q_s + n_w q_t^2. For a point whose window holds
    # only ITSELF those three terms are q_t^2, -2 q_t^2, +q_t^2: they cancel to
    # zero mathematically, but in floating point they leave a residue of order
    # eps * q_t^2, which the 1/a^2 factor then multiplies by up to ~1/a^2. At
    # small bandwidths that residue survives `S0 -= 0.75` with the WRONG SIGN,
    # and an isolated point acquires a leave-one-out estimate it does not have.
    # Measured at n = 200, a = 0.075: one point, fitted = 3.246 against a true
    # `undefined`, moving the CV score by 3.6e-3 — far above the 1e-10 gate.
    #
    # Small windows are therefore recomputed from the kernel directly. This is
    # exact, and it is O(window) on a handful of boundary points, so the
    # O(n log n) character of the whole CV is unaffected.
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
    """Leave-one-out CV bandwidth for the r2 regression (A.3).

    RETAINED, SUPERSEDED 2026-08-21. The production bandwidth is
    `rot_bandwidth` (c = 1); this function is kept for the record and for the
    tests that demonstrate WHY it was withdrawn, and is not called by the
    production path. See the dated A.3 paragraph: where q_t is a regressor the
    CV response is an exact function of q_t, so the criterion is minimised at
    the grid floor (68-78 % of replications at n = 250-500) and n a^3 falls to
    ~0.13, which fails K4 in practice and breaks the kernel-ratio consistency
    of xi_hat under a kink.

    Per the author clarification of 2026-08-21, "the r2 regression" is the
    Nadaraya-Watson regression of r_{2t} = (delta_hat' x_t)^2 on q_t — the
    DENOMINATOR kernel sum of eq. 16. The bandwidth is chosen on that
    regression only, and the single `a` it returns is then used in BOTH the
    numerator and the denominator of eq. 16, and reused unchanged in every
    bootstrap draw (STEP 4).

    Criterion (Haerdle & Linton 1994, eq. 40 / Thm. 5), unweighted:

        CV(a) = (1/n) sum_t ( r_{2t} - mhat_{-t}(q_t; a) )^2

    Returns a dict rather than a float because two facts travel with the
    number and must not be lost: whether the minimum sits on an edge of the
    c-grid (A.3 says warn; A.10 says report before use in a production cell),
    and how many points had no leave-one-out estimate at the chosen bandwidth.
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
        # A.3: "warn if the CV minimum sits on a c-grid edge"; A.10 escalates
        # this to "report before use" for a production cell.
        "warning": ("CV minimum at the c-grid edge (c = "
                    f"{grid[i] / base:.4g}); A.10 requires this to be reported "
                    "before the bandwidth is used in a production cell"
                    if at_edge else ""),
    }


# ---------------------------------------------------------------------------
# Scale estimator xi_hat (A.3, eq. 16)
# ---------------------------------------------------------------------------
def rot_bandwidth(q: np.ndarray, c: float = ROT_C) -> float:
    """a = c * 2.344 * s_q * n^(-1/5): the production bandwidth (A.3).

    THE SAME SCALE THE CV GRID WAS BUILT ON, at its nominal constant. `cv_grid`
    spreads c over [0.1, 5] and lets the data pick; this fixes c = 1 a priori,
    which is the decision of 2026-08-21. Sharing `CV_CONSTANT` and the s_q
    convention is deliberate: the two rules must not drift apart, because the
    A.10 sensitivity is expressed in the same c units.

    Why the CV rule was withdrawn, in one line: when q_t is an element of x_t,
    r_{2t} = (delta_hat' x_t)^2 is an EXACT function of q_t, so leave-one-out CV
    of a noiseless response is minimised at the smallest available bandwidth and
    drives n a^3 to O(0.1), failing K4 in practice.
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
    """[W, W * 1{q > gamma}] — the design of A.1 at a fixed threshold.

    RAW `q * 1{q > gamma}` in the switching block when q is a column of W, NOT
    the centred `(q - gamma) * 1{q > gamma}` column that `clse_gamma_tilde`
    builds for the CLSE. The two are distinct by exactly gamma on the upper
    regime, and mixing them would silently impose continuity where A.5 says the
    resampling must not. One function so the estimation design and the bootstrap
    design cannot diverge; a test asserts they are identical at gamma_j = gamma_hat.
    """
    q = np.asarray(q, dtype=float).ravel()
    W = np.asarray(W, dtype=float)
    if W.ndim != 2 or W.shape[0] != q.size:
        raise ValueError("threshold_design: W must be (n, k) with n = q.size")
    return np.column_stack([W, W * (q > float(gamma)).astype(float)[:, None]])


def v1_bootstrap_sample(q: np.ndarray, W: np.ndarray, y: np.ndarray,
                        gamma_j: float, resid_step1: np.ndarray,
                        eta: np.ndarray) -> dict[str, Any]:
    """A.5 STEP 2 under the V1 DEVIATION of 2026-08-21.

        y* = alpha_hat(gamma_j)' x_t(gamma_j) + eps_hat(gamma_hat) * eta

    alpha_hat is RE-ESTIMATED with gamma fixed at the null value gamma_j; the
    multiplied residuals stay those of the STEP 1 fit at gamma_hat. This departs
    from what HLS print (alpha_hat from the gamma_hat fit, no gamma_j index) and
    is recorded as a deviation in A.5, not as a reading.

    Why it matters, and why the departure was adopted: under alpha_hat(gamma_hat)
    the bootstrap DGP carries the jump fitted at gamma_hat but IMPOSED at
    gamma_j. In setting B that jump has median +0.84 to +1.15 against a true
    +0.20; gamma_hat* then lands exactly on gamma_j in 14-55 % of draws, F_n*
    collapses, and coverage runs ~0.30 below the published values. Re-estimating
    at gamma_j puts the imposed jump at median +0.29 to +0.39 and the pin share
    at 0.019-0.045.

    `eta` is (n, B) and is supplied by the caller so the multiplier draw stays
    with the caller's generator and the seed record stays honest.

    Returns the bootstrap responses, the null-imposed coefficients, and the jump
    vector delta_hat(gamma_j) that the diagnostics report.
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
    """HLS eq. 16, evaluated ONCE at gamma_hat (A.3, and the A.4 READING).

                (1/n) sum_t (delta_hat' x_t)^2 eps_t^2 K((q_t - gamma_hat)/a)
        xi_hat = ---------------------------------------------------------------
                 S_n(theta_hat) * (1/n) sum_t (delta_hat' x_t)^2 K((q_t - gamma_hat)/a)

    Parameters follow A.3's six clarifying elements exactly:
      * `resid` are the LSE residuals AT gamma_hat;
      * `delta_hat` is the estimated regime difference;
      * `x` is the FULL regressor (1, x_t2', q_t)', NOT x_t(gamma) — passing the
        doubled switching design here would be a silent error, so the column
        count is checked against delta_hat;
      * `a` is the one bandwidth, from `cv_bandwidth`;
      * `sse_at_gamma_hat` is S_n(theta_hat) = Shat_n(gamma_hat), the MEAN
        squared residual of eq. 6, not the residual SUM. The two differ by a
        factor n and the ratio would be silently wrong, so the value is checked
        against `resid` and a mismatch raises.

    The 1/n factors are kept although they cancel, so the code reads as eq. 16.

    NO REPAIR. A non-positive or non-finite result is returned with `ok=False`
    and a reason (A.10). It is not clipped, floored or replaced.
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
    """r_{2t} = (delta_hat' x_t)^2 — the response of the CV regression (A.3).

    One line, but it exists so that the CV bandwidth and the denominator of
    eq. 16 cannot drift apart: both read this definition.
    """
    x = np.asarray(x, dtype=float)
    delta_hat = np.asarray(delta_hat, dtype=float).ravel()
    if x.ndim != 2 or x.shape[1] != delta_hat.size:
        raise ValueError("r2_from_fit: x columns must match delta_hat")
    return (x @ delta_hat) ** 2


# ===========================================================================
# PART B — CLSE gamma_tilde, mandatory points, and the bootstrap grid
# ===========================================================================
# The governing text is the DATED paragraph appended to A.6 on 2026-08-21
# ("Author decision 2026-08-21 (grid vs admissible support)", and the "Source of
# mandatory points" definition that sits directly above its Rules). The earlier
# "**This project.**" sentence in A.6 describes the SUPERSEDED rule — every local
# SSE minimum read from sq2_trim_local_minima.csv, remaining points at quantiles
# — and is NOT what this code implements. The reference file keeps both by
# design; the dated paragraph governs.

def clse_gamma_tilde(y: np.ndarray, q: np.ndarray, X: np.ndarray,
                     grid: np.ndarray) -> dict[str, Any]:
    """The continuous LSE of A.2 (HLS eq. 9).

    Under Assumption C the model is

        y_t = x_t' beta_0 + delta_30 (q_t - gamma_0) 1{q_t > gamma_0} + eps_t

    so A.2's recipe is: for each grid gamma, OLS of y on [x_t, (q_t - gamma)
    1_t(gamma)]; gamma_tilde is the argmin of that SSE. Only the slope on q
    switches, the jump is constrained to zero, and the controls do not switch.

    HOW IT IS COMPUTED, AND WHY THAT IS THE SAME THING. The block
    W = [1, X, q] does not depend on gamma; only the single column
    z(gamma) = (q - gamma) 1{q > gamma} does. Residualising y and z on W once
    (Frisch-Waugh) gives

        SSE(gamma) = ||y~||^2 - (y~' z~(gamma))^2 / ||z~(gamma)||^2

    which is the SSE of the full regression at that gamma, exactly, for O(n)
    work per grid point after a single QR.

    NO CLIPPING (A.10). gamma_tilde is returned wherever the argmin falls;
    `in_support` says whether it lies inside the grid's range and the caller
    decides what to do about it.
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
    """Indices where SSE is LOWER THAN AT BOTH neighbouring grid points (A.6).

    A literal implementation of the dated A.6 wording. Two consequences follow
    and are deliberately not softened:

      * ENDPOINTS ARE NEVER RETURNED. An endpoint has one neighbour, so it
        cannot be lower than both.
      * A FLAT VALLEY IS NEVER RETURNED. On a run of exactly equal SSE no member
        is strictly lower than both its neighbours.

    WHY `sq2_trim_diagnostic.local_minimum_indices` IS NOT REUSED HERE. That
    routine merges tie-runs and then judges an endpoint against its single
    neighbour (`left_ok[0] = True`, `right_ok[-1] = True`), so an endpoint IS a
    local minimum under it. That is the right definition for the trim
    diagnostic, whose subject is precisely whether a minimum sits at the edge of
    the support. It is the wrong definition here, where A.6 asks for "lower than
    at both neighbouring grid points". SUPERSEDED FOR GRID PURPOSES ONLY; the
    trim diagnostic's own use of it is untouched.
    """
    v = np.asarray(sse, dtype=float).ravel()
    if v.size < 3:
        return np.empty(0, dtype=np.int64)
    return (np.flatnonzero((v[1:-1] < v[:-2]) & (v[1:-1] < v[2:])) + 1).astype(np.int64)


def build_reference_grid(q_support: np.ndarray, g_ref: int = 38) -> np.ndarray:
    """A.6 (ii): `g_ref` quantiles of q at equally spaced probability levels
    within the admissible support, BOTH BOUNDARIES INCLUDED.

    Probability levels are `linspace(0, 1, g_ref)`, so levels 0 and 1 return the
    minimum and the maximum of the admissible support: the boundaries are in by
    construction rather than appended afterwards.
    """
    q_support = np.asarray(q_support, dtype=float).ravel()
    if q_support.size == 0:
        raise ValueError("build_reference_grid: empty support")
    if int(g_ref) < 2:
        raise ValueError("build_reference_grid: g_ref must be at least 2")
    return np.unique(np.quantile(q_support, np.linspace(0.0, 1.0, int(g_ref))))


def build_hls_grid(q: np.ndarray, gamma_hat: float, gamma_tilde: float,
                   mandatory_points: "list[dict[str, Any]]",
                   min_regime_frac: float, g_ref: int = 38,
                   admissible: "np.ndarray | None" = None) -> dict[str, Any]:
    """The bootstrap grid of A.6 (i)-(iii), dated paragraph of 2026-08-21.

    `mandatory_points` is a list of dicts carrying at least `gamma`, `sse` and
    `kind`, exactly as written to sq2_hls_mandatory_points.csv. `admissible` is
    the production D-B candidate grid; when omitted the support is taken as the
    range of q leaving `min_regime_frac` of the observations on each side.

    (i)   points outside the admissible support are DROPPED and recorded;
    (ii)  points sharing a reference-grid cell are merged to the LOWEST SSE in
          that cell — except gamma_hat and gamma_tilde, never removed by (ii);
    (iii) the grid is the reference grid plus the survivors, so G = g_ref + k.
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

    # ---- (i) drop and record ---------------------------------------------
    inside, dropped = [], []
    for p in mandatory_points:
        g = float(p["gamma"])
        (inside if lo <= g <= hi else dropped).append(p)
    dropped_gammas = sorted(float(p["gamma"]) for p in dropped)

    # ---- (ii) merge per reference cell ------------------------------------
    # searchsorted names the cell a point falls in; a point sitting exactly on a
    # reference point takes that point's cell.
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

    # ---- (iii) union -------------------------------------------------------
    extra = np.array([float(p["gamma"]) for p in survivors], dtype=float)
    grid = np.unique(np.concatenate([ref, extra])) if extra.size else np.unique(ref)
    return {
        "grid": grid,
        "reference_grid": ref,
        "mandatory_points_dropped": dropped_gammas,
        "mandatory_points_merged": int(n_merged),
        "G": int(grid.size),
        "n_reference": int(ref.size),
        "n_survivors": int(len(survivors)),
        "support_low": lo,
        "support_high": hi,
        "gamma_tilde_in_support": bool(lo <= float(gamma_tilde) <= hi),
    }


# ---------------------------------------------------------------------------
# The mandatory-points artefact
# ---------------------------------------------------------------------------
#: The provenance record for the artefact below. Written through
#: core_io.stage_manifest, so it carries executed_utc, the environment, the git
#: state, per-input SHA-256 and the runtime - the block a bespoke dict omits.
MANDATORY_POINTS_MANIFEST_RELPATH: str = os.path.join(
    "output", "tables", "diagnostics", "sq2_hls_mandatory_points_manifest.json")

#: Written by main() below and read by the grid builder. Never hard-coded:
#: the dated A.6 paragraph requires the points to come from each cell's OWN
#: Stage-2 SSE profile, which only a run over the twelve cells can produce.
MANDATORY_POINTS_RELPATH: str = os.path.join(
    "output", "tables", "diagnostics", "sq2_hls_mandatory_points.csv")

#: A.6: "the ten lowest-SSE survivors are the mandatory local minima".
N_MANDATORY_LOCAL_MINIMA: int = 10


def cell_mandatory_points(tr, df, threshold_variable: str, q_col: str,
                          outcome: str, specification: str,
                          g_ref: int = 38) -> dict[str, Any]:
    """Mandatory points for ONE cell, on the production route.

    THE SAMPLE, THE DESIGN, THE GRID AND THE SSE SEQUENCE ALL COME FROM 10.
    `prepare_cell_sample` / `controls_for` build the cell (the 10d route);
    `build_threshold_grid` builds the D-B grid, which already restricts to the
    admissible support; `estimate_threshold` returns tau_hat AND the Stage-2
    SSE sequence. Nothing about the objective is re-implemented here — the only
    new arithmetic is A.2's CLSE and A.6's local-minimum selection.

    ONE `sse` COLUMN, ONE QUANTITY. Every row's `sse` is the Stage-2 profile
    value at that gamma, including the gamma_tilde row. The CLSE minimises a
    DIFFERENT objective (continuity imposed), so recording its SSE in the same
    column would put two incomparable numbers under one heading — and (ii)'s
    merge compares SSE across points, so they must be commensurate.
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

    # --- collapse to one per reference-grid cell, lowest SSE wins ----------
    groups: dict[int, list[int]] = {}
    for i in idx:
        groups.setdefault(int(np.searchsorted(ref, float(grid[i]), "right")),
                          []).append(int(i))
    collapsed = []
    for _cell, members in sorted(groups.items()):
        best = min(members, key=lambda j: float(sse_seq[j]))
        collapsed.append((best, len(members)))

    # --- the ten lowest-SSE survivors -------------------------------------
    collapsed.sort(key=lambda t: float(sse_seq[t[0]]))
    chosen = collapsed[:N_MANDATORY_LOCAL_MINIMA]

    def sse_at(g: float) -> float:
        return float(sse_seq[int(np.argmin(np.abs(grid - g)))])

    base = {"threshold_variable": threshold_variable, "outcome": outcome,
            "specification": specification}
    rows = [{**base, "gamma": float(tau_hat), "sse": sse_at(tau_hat),
             "kind": "gamma_hat", "rank": 0, "n_collapsed": 1}]
    # gamma_hat is recorded ONCE (A.6). If gamma_tilde coincides with it, the
    # gamma_hat row stands and no second row is written for the same gamma.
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


def main() -> None:
    """Write sq2_hls_mandatory_points.csv for all twelve cells.

    A LIBRARY THAT CAN ALSO BE RUN. `sq2_hls` is imported by the later HLS
    parts for its primitives; this entry point exists so that the one artefact
    Part B owns is produced by the same module that defines the rules, rather
    than by a second script that could drift from them.
    """
    import time

    import duckdb
    import pandas as pd

    _started = time.time()

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, os.path.join(base_dir, "src"))
    import core_io
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_hls")

    dirs = tr.resolve_out_dirs("final", base_dir)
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
    # Deterministic order: the file must be byte-identical between two runs.
    out = out.sort_values(["threshold_variable", "outcome", "specification",
                           "kind", "rank", "gamma"], kind="mergesort")
    path = os.path.join(base_dir, MANDATORY_POINTS_RELPATH)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out.to_csv(path, index=False)
    print(f"\nwrote {MANDATORY_POINTS_RELPATH}  ({len(out)} rows)")
    pd.DataFrame(diag).to_csv(
        os.path.join(os.environ.get("TEMP", "."), "hls_partB_diag.csv"), index=False)

    # --- provenance ------------------------------------------------------
    # The input list is DERIVED from 10's own constants, never retyped: the
    # panel builders read the two FIAR tract files, the NFIP analysis file, the
    # baseline ACS file and the two Census geography files. If 10 renames any of
    # them this list follows rather than going stale.
    xw, ctrel = tr._geo_paths(None, None)
    inputs = [os.path.join(proc_dir, tr.FIAR_TRACT_FILENAME_TMPL.format(year=y))
              for y in tr.OUTCOME_YEARS]
    inputs += [nfip_path,
               os.path.join(proc_dir,
                            tr.ACS_ANALYSIS_FILENAME_TMPL.format(year=tr.BASELINE_YEAR)),
               xw, ctrel]
    manifest = core_io.stage_manifest(
        analysis=("HLS grid bootstrap, Part B: mandatory points per cell "
                  "(gamma_hat, gamma_tilde, local SSE minima) for the twelve H3 "
                  "cells, per the dated A.6 paragraph of 2026-08-21"),
        script="src/sq2_hls.py",
        base_dir=base_dir,
        input_paths=inputs,
        outputs=[MANDATORY_POINTS_RELPATH.replace(os.sep, "/"),
                 MANDATORY_POINTS_MANIFEST_RELPATH.replace(os.sep, "/")],
        runtime_seconds=time.time() - _started,
        git=core_io.git_state(base_dir),
        seed=None,                        # this stage draws no randomness
        extra={
            "reference_file": "docs/sq2_hls_grid_bootstrap_algorithm.md",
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
        os.path.join(base_dir, MANDATORY_POINTS_MANIFEST_RELPATH), manifest, base_dir)
    print("wrote " + MANDATORY_POINTS_MANIFEST_RELPATH)


if __name__ == "__main__":
    main()
