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
