"""sq2_hls.py - the HLS (2019) grid-bootstrap: primitives, mandatory points, the set

Hidalgo, J., Lee, J. & Seo, M. H. (2019), "Robust inference for threshold
regression models", Journal of Econometrics 210(2), 291-309.

PURPOSE   The Stage-2b confidence set of 10_SQ2_threshold.py, in three parts:
            PART A   primitives (A.3): epanechnikov(u), the kernel of
                     Assumption K, kappa_2 = 1/5; rot_bandwidth(...), the
                     production bandwidth a = c * 2.344 * s_q * n^(-1/5) with
                     c = ROT_C = 1 (decision 2026-08-21); cv_bandwidth(...), the
                     leave-one-out CV DEVIATION bandwidth on the r2 regression,
                     RETAINED, SUPERSEDED 2026-08-21, test-only; xi_hat(...),
                     the scale estimator of eq. 16, evaluated ONCE at gamma_hat.
            PART B   the CLSE gamma_tilde (A.2), the strict local minima and
                     the bootstrap grid (A.6 (i)-(iii), the dated paragraph of
                     2026-08-21), and the one artefact Part B owns: the
                     mandatory points per cell, written by main().
            STAGE 2b hls_confidence_set(...), the grid-bootstrap set for one
                     cell (A.4, A.5, A.6 as amended), called by 10 and 10b.
          EVERY EQUATION IS CITED BY ITS SECTION in
          docs/sq2_hls_grid_bootstrap_algorithm.md, the author's transcription
          checked against the JoE accepted version on 2026-08-21. Nothing is
          re-derived from the paper, and nothing marked READING or DEVIATION
          there is re-opened here.
INPUTS    data/processed/acs_analysis_<year>.parquet  <- 06
          data/processed/fiar_tract_B19013_<year>.parquet  <- 09
          data/processed/nfip_sfh_analysis.parquet  <- 03
          data/processed/tract_units_<year>_<year>.parquet  <- 07b
          data/processed/unit_panel_<year>_<year>.parquet  <- 07b
          data/raw/acs22_cousub22_tract22_st09.txt  <- raw download
          data/raw/tab20_tract20_tract10_natl.txt  <- raw download
            Part B builds the estimation frame through 10's own builders; the two unit files, read
            through 10's build_base_panel, are recorded from the D4.8 run on (D4.6-2)
OUTPUTS   output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points.csv
              -> 10_SQ2_threshold, 10b, 13, sq2_cap_diagnostic, sq2_dii_diagnostic
          output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points_manifest.json
            the mandatory points are read by 10 and 10b (load_mandatory_points);
            output/logs/hls_partB_diag.csv is the per-cell Part B transcript (F-30)
RUN       python src/sq2_hls.py (Part B only, all twelve cells); before 10.
          A library that can also be run: the rules and the artefact they
          produce live in one module.
CONTENTS  1 IMPORTS                                        (imports)
          2 PART A: KERNEL, BANDWIDTH, SCALE               epanechnikov
          3 PART B: CLSE AND THE BOOTSTRAP GRID            clse_gamma_tilde
          4 THE MANDATORY-POINTS ARTEFACT (the Part B run) cell_mandatory_points
          5 STAGE 2b: THE CONFIDENCE SET                   load_mandatory_points
          6 CLI                                            (the __main__ guard)
CONTRACT  WHAT IT DELIBERATELY DOES NOT PROVIDE: no higher-order kernel, and no
          repair of a degenerate or non-positive xi_hat. A.10 lists both as
          items the agent must not resolve alone: xi_hat returns a status and a
          reason instead of a number it cannot justify, exactly as
          10_SQ2_threshold.estimate_eta_hat_sq does for Hansen's eta^2.
          WHY THE CV IS NOT A DOUBLE LOOP: the Epanechnikov kernel has compact
          support, so only the q-window [q_t - a, q_t + a] contributes, and
          expanding K((q_s - q_t)/a) = 0.75 * (1 - (q_s - q_t)^2 / a^2) inside
          it turns every Nadaraya-Watson sum into windowed sums of 1, r, q, q*r,
          q^2 and q^2*r, each a difference of two prefix sums once q is sorted:
          O(n log n) per bandwidth instead of O(n^2).
          tests/test_sq2_hls.py checks this against an explicit double loop at
          n = 200 to 1e-10, which is the only reason the fast form may be
          trusted. Text pins (test_pass_safety): 'resolve_out_dirs("final",
          run_root)', HLS_PART_B_DIAG_RELPATH, no %TEMP%.
REGISTER  A.2-A.7, A.10 of docs/sq2_hls_grid_bootstrap_algorithm.md; F-30;
          PASS-1; CL-1 B4b-2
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

# --- Kernel (A.3, Assumption K) ---
#: The kernel's exact moments (kappa_2 = 1/5, on which A.3 Remark 2 turns, and
#: kappa_4 = 3/35) are asserted numerically by tests/test_sq2_hls.py; no
#: constant carries them (CL-1 B4b-2, 2026-09-16).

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
#: The A.10 sensitivity grid was never executed here and its constant is
#: deleted (CL-1 B4b-2, 2026-09-16); the record, with the E8 diagnostic that
#: did run, is that entry in docs/decisions_sq2.md.
ROT_C: float = 1.0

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


# --- Leave-one-out CV bandwidth (A.3 DEVIATION + author clarification 2026-08-21) ---
def cv_grid(q: np.ndarray, c_low: float = CV_C_LOW, c_high: float = CV_C_HIGH,
            n_points: int = CV_N_POINTS) -> np.ndarray:
    """The candidate bandwidths: c * 2.344 * s_q * n^(-1/5), c log-spaced.

    A.3 fixes the constant, the range of c and the number of points. `s_q` is
    the FULL-SAMPLE standard deviation of q (author decision 2026-08-21), not
    the standard deviation inside the admissible support.

    *q* is the threshold variable, *c_low* and *c_high* the range of c,
    *n_points* the count. Returns the bandwidths, ascending.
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
    production path.

    ITS CONSUMER, NAMED so a later cleanup pass cannot mistake it for dead
    (2026-08-24): `tests/test_sq2_hls.py`, which calls it directly seven times —
    the windowed-prefix-sum implementation is checked against a deliberately
    independent O(n^2) reference, and the grid/edge behaviour is exercised.
    `tests/test_sq2_hls_mc.py::test_cv_bandwidth_is_retained_but_not_called_by_the_mc`
    asserts the other half: that no production or Monte-Carlo path calls it, and
    that this docstring still says SUPERSEDED. So the function is load-bearing
    for the record of why the CV rule was withdrawn, and for nothing else.
    It is NOT reachable from `sq2_hls_diagnostics.py`, whose `--run` takes only
    e7 / e8 / e9 and which never references this function.

    See the dated A.3 paragraph: where q_t is a regressor the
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


# --- Scale estimator xi_hat (A.3, eq. 16) ---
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

    *q* is the threshold variable, *W* the base design, *gamma* the threshold.
    Returns the n x 2k design.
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
      * `a` is the one bandwidth, from `rot_bandwidth` (c = 1; `cv_bandwidth`
        was superseded 2026-08-21);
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

    Read by `cv_bandwidth` (retained, superseded 2026-08-21) and by the tests
    only. `xi_hat`, the production eq. 16, forms (delta_hat' x_t)^2 inline;
    tests/test_sq2_hls.py pins this function to that same expression.
    """
    x = np.asarray(x, dtype=float)
    delta_hat = np.asarray(delta_hat, dtype=float).ravel()
    if x.ndim != 2 or x.shape[1] != delta_hat.size:
        raise ValueError("r2_from_fit: x columns must match delta_hat")
    return (x @ delta_hat) ** 2


# #####################################################################
# 3  PART B: CLSE AND THE BOOTSTRAP GRID
# #####################################################################

# --- PART B — CLSE gamma_tilde, mandatory points, and the bootstrap grid ---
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
                   mandatory_points: list[dict[str, Any]],
                   min_regime_frac: float, g_ref: int = 38,
                   admissible: np.ndarray | None = None) -> dict[str, Any]:
    """The bootstrap grid of A.6 (i)-(iii), dated paragraph of 2026-08-21.

    `mandatory_points` is a list of dicts carrying at least `gamma`, `sse` and
    `kind`, exactly as written to sq2_hls_mandatory_points.csv. `admissible` is
    the production D-B candidate grid; when omitted the support is taken as the
    range of q leaving `min_regime_frac` of the observations on each side.

    (i)   points outside the admissible support are DROPPED and recorded;
    (ii)  points sharing a reference-grid cell are merged to the LOWEST SSE in
          that cell — except gamma_hat and gamma_tilde, never removed by (ii);
    (iii) the grid is the UNIQUE union of the reference grid and the survivors,
          so G = n_reference + n_survivors - mandatory_points_coincident, the
          last term counting survivors that sit exactly on a reference point
          (or on each other) and are therefore counted once (X-019, CL-1 B5).

    *q* is the threshold variable, *gamma_hat* and *gamma_tilde* the two
    protected points, *min_regime_frac* the regime floor and *g_ref* the
    reference quantile count. Returns the grid with its bookkeeping: G,
    n_reference, n_survivors, the dropped, merged and coincident points, the
    support and whether gamma_tilde lies in it.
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
    # X-019 (CL-1 B5): survivors the union adds as NO new point -- a gamma equal
    # to a reference point, or equal to another survivor -- so that
    # G == n_reference + n_survivors - n_coincident holds EXACTLY, not as a bound.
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

# --- The mandatory-points artefact ---
#: The provenance record for the artefact below. Written through
#: core_io.stage_manifest, so it carries executed_utc, the environment, the git
#: state, per-input SHA-256 and the runtime - the block a bespoke dict omits.
MANDATORY_POINTS_MANIFEST_RELPATH: str = os.path.join(
    "output", "tables", "sq2", "diagnostics", "hls_mandatory_points",
    "sq2_hls_mandatory_points_manifest.json")

#: Written by main() below and read by the grid builder. Never hard-coded:
#: the dated A.6 paragraph requires the points to come from each cell's OWN
#: Stage-2 SSE profile, which only a run over the twelve cells can produce.
MANDATORY_POINTS_RELPATH: str = os.path.join(
    "output", "tables", "sq2", "diagnostics", "hls_mandatory_points",
    core_io.SQ2_HLS_MANDATORY_POINTS_TABLE)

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

    *tr* is the loaded 10_SQ2_threshold module, *df* the analysis frame;
    *threshold_variable*, *q_col*, *outcome* and *specification* name the cell
    and *g_ref* the reference quantile count. Returns the rows with the cell's
    counts, tau_hat, gamma_tilde, the SSE at both and their ratio, and the
    grid, SSE sequence and q.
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


#: F-30 (PASS-1): the per-cell Part B diagnostic, a run transcript (was %TEMP%).
HLS_PART_B_DIAG_RELPATH = os.path.join("output", "logs", "hls_partB_diag.csv")


def panel_input_paths(tr: Any, proc_dir: str, nfip_path: str, run_root: str) -> list[str]:
    """The files Part B's estimation frame is built from, DERIVED from 10's own
    constants, never retyped: the two FIAR tract files, the NFIP analysis file,
    the baseline ACS file, the two Census geography files and - D4.8 (D4.6-2) -
    07b's two unit files, which build_base_panel reads (tr.unit_file_paths). If
    10 renames any of them this list follows rather than going stale. PASS-1:
    fiar_tract and acs through tr.shared_input (the primary tree's in a pass); a
    pass has no fiar_tract of its later year, recorded as absent.

    *tr* is the loaded 10_SQ2_threshold module, *proc_dir* the run's
    data/processed, *nfip_path* the NFIP analysis file, *run_root* the run root.
    Returns the paths."""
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
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_hls")

    # F-30 (PASS-1): reads, writes and 10's read of the points all on
    # core_io.run_root() -- the repository root on the primary pass.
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
    # Deterministic order: the file must be byte-identical between two runs.
    out = out.sort_values(["threshold_variable", "outcome", "specification",
                           "kind", "rank", "gamma"], kind="mergesort")
    path = os.path.join(run_root, MANDATORY_POINTS_RELPATH)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out.to_csv(path, index=False, lineterminator="\n")
    print(f"\nwrote {MANDATORY_POINTS_RELPATH}  ({len(out)} rows)")
    # F-30: the per-cell diagnostic used to go to %TEMP%, undeclared. It is a
    # run transcript, so it goes to the run's log folder and into the manifest.
    diag_path = os.path.join(run_root, HLS_PART_B_DIAG_RELPATH)
    os.makedirs(os.path.dirname(diag_path), exist_ok=True)
    pd.DataFrame(diag).to_csv(diag_path, index=False, lineterminator="\n")

    # --- provenance ------------------------------------------------------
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
            **core_io.primary_reads_extra(inputs),   # PASS-1, ruling 2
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

# --- Stage 2b: the HLS grid-bootstrap confidence set (A.4, A.5, A.6 as amended) ---
#: A.6/HLS Section 6: B = 399. The set interpolates between grid points, so
#: GRID DENSITY sets the resolution of the set, not B; B only sets the precision
#: of the per-point quantile (399 draws place the 95 % quantile at the 380th
#: order statistic). 10b carries one cell at 999 as the sensitivity.
HLS_B_PRIMARY: int = 399
HLS_LEVEL: float = 0.95


def load_mandatory_points(base_dir: str, threshold_variable: str, outcome: str,
                          specification: str) -> list[dict[str, Any]]:
    """The cell's mandatory points, READ from the Part B artefact, never rebuilt.

    The dated A.6 paragraph requires the points to come from each cell's OWN
    Stage-2 SSE profile, and Part B computed them once and wrote them to
    MANDATORY_POINTS_RELPATH. Recomputing here would be a second implementation
    of the same rule, free to drift from the one the artefact records.

    *base_dir* is the repository root; *threshold_variable*, *outcome* and
    *specification* name the cell. Returns [{gamma, sse, kind}]; raises
    FileNotFoundError when the artefact is missing and ValueError when it holds
    no row for the cell.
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
    """Connected components of a boolean acceptance mask, as (lo, hi, n).

    Same convention as 10_SQ2_threshold.accepted_set_components, which takes a
    SCALAR critical value; the HLS critical value varies with gamma, so the
    mask is passed instead of the profile. One convention, two entry points.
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
    """Concentrated SSE(gamma) for every column of Y, swept over the grid.

    Model y = W beta + W_above(gamma) delta + e, concentrating beta out:
        SSE(gamma) = SSE_null - u'V^-1 u,  u = Wa'y - Sa S^-1 W'y,
        V = Sa - Sa S^-1 Sa,  Sa = Wa'Wa, Wa = W restricted to q > gamma.
    Only Sa and Wa'y depend on gamma and both shrink monotonically as gamma
    rises, so the sweep removes each observation exactly once: O(n k B) for the
    whole sweep plus O(G k^2 B) for the solves. A gamma whose above-regime is
    rank deficient returns SSE_null, which is what "this split buys nothing"
    means; it is not an error and is not special-cased away.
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
    """xi_hat* (eq. 18) for every draw, grouped by the draw's own gamma_hat*.

    Draws landing on the same grid point share a design, so they share one
    factorisation. Without the grouping this is B least-squares solves per
    bootstrap grid point, which is where a naive implementation spends its time.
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
    """The Hidalgo-Lee-Seo (2019) grid-bootstrap confidence set for one cell.

    A.4: the region is {gamma : xi_hat^-1 QLR_n(gamma) <= F*_n(s | gamma)}, with
    F*_n estimated at the bootstrap grid points of A.6 and LINEARLY INTERPOLATED
    between them, and QLR_n read off the FULL Stage-2 grid, so the set's
    resolution is the estimation grid's, not the bootstrap grid's.

    xi_hat is evaluated ONCE, at gamma_hat (A.4 READING: estimate-to-estimate
    pairing with eq. 18's xi_hat* at gamma_hat*). STEP 2 is the V1 generator
    (A.5 DEVIATION 2026-08-21) and the bandwidth is the rule of thumb at c = 1
    (A.3 as amended 2026-08-21); both come from this module so Part C and the
    Monte Carlo cannot diverge.

    THREE REPORTING DEFINITIONS (author decision, 2026-08-23):
      * `set_low` / `set_high` are the OUTER HULL -- min and max of the accepted
        gamma -- matching the Hansen LR convention already in 10_SQ2_threshold.
        When `n_components` > 1 some gamma between them was REJECTED.
      * `width_pp` is the MEASURE of the accepted region: the sum of the
        component widths, NOT high minus low. On a disconnected set the two
        differ, and the measure is the honest one.
      * `n_components` counts the components; the components themselves are
        derivable from the per-grid-point table and get no extra column.

    Returns the summary plus one row per bootstrap grid point.
    """
    y = np.asarray(y, float).ravel()
    q = np.asarray(q, float).ravel()
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    grid = np.asarray(grid, float).ravel()
    sse_seq = np.asarray(sse_seq, float).ravel()
    n = y.size

    # The regressor block, in the SAME span as 10's _design_matrix: that builds
    # [d1, d2, d1*q, d2*q, d1*X, d2*X], the two per-regime fits stacked; this
    # builds [W, W*1{q>gamma}] with W = [1, q, X]. Same column space, so the
    # same SSE(gamma) and the same tau_hat; only the parameterisation differs,
    # and delta below is exactly the regime difference 10 reports.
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
    """The set columns when Stage 2b fails: NaN and False, never a guess."""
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
