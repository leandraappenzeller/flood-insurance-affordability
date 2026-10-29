"""Validate the HLS grid bootstrap by Monte Carlo on the A.7 designs.

The module runs the SQ2 threshold confidence set (HLS grid bootstrap) on
the simulated designs of A.7 and compares its coverage with the thirty
published cells of HLS Tables 1-3, plus ungated checks at production
sample size. It is archived method evidence, not a pipeline stage:
nothing in the pipeline reads its results, and its committed coverage
table is the validation record that A.7 cites. sq2_hls_diagnostics
imports it.

Notes
-----
Run::

    python src/sq2_hls_mc.py [--trim T] [--r R]

docs/decisions_sq2.md records that the table is not re-run. Designs,
jump sizes, grids, replication count and coverage targets are A.7's; the
statistic and bootstrap follow A.3-A.5 (algorithm document), with the
scale estimator from sq2_hls.

HLS (Section 5) use the minimum-MSE bandwidth of Haerdle & Linton (1994);
this project uses the rule of thumb a = c * 2.344 * s_q * n^(-1/5) with
c = 1 (sq2_hls.ROT_C; A.3). The Monte Carlo thus compares two bandwidth
rules against one published table; if the gate fails, the bandwidth rule
is the first suspect (A.7), and it is never tuned here.

For a fixed null gamma_j the B draws differ only in y*, so `sse_sweep`
shares every cross-product without y and runs in O(n k B + G k^2 B)
instead of O(B G n k^2); tests/test_sq2_hls_mc.py checks it against a
per-draw computation. The `scale` option ("kernel", "none", "both") is
described at SCALES.

Inputs:

docs/sq2_hls_grid_bootstrap_algorithm.md
    Document.

The 30 cells are checked against A7_CHECKSUM. Simulated data only.

Outputs:

output/tables/sq2/diagnostics/hls_mc/sq2_hls_mc_coverage.csv
output/tables/sq2/diagnostics/hls_mc/sq2_hls_mc_manifest.json

The coverage table is the validation record that A.7 cites.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core_io
import sq2_hls as H

# ---------------------------------------------------------------------------
# A.7 — the designs
# ---------------------------------------------------------------------------
#: A.7: "1,000 iterations". Fixed in code, not a parameter.
R_REPLICATIONS: int = 1000
#: A.7 / A.6: B = 399.
B_BOOTSTRAP: int = 399
#: A.7: "10 bootstrap grid points".
N_BOOTSTRAP_GRID: int = 10
#: A.7 coverage protocol: the three nominal levels of Tables 1-3.
ZETAS: tuple[float, ...] = (0.90, 0.95, 0.99)
#: A.7 (author decision): +-0.02 around the published bootstrap coverage.
TOLERANCE: float = 0.02

#: Which statistic the region compares. "kernel" (the default) is A.4 as
#: validated: xi_hat^-1 QLR_n against the quantiles of xi_hat*^-1 QLR*.
#: "none" drops the scale on both sides: QLR_n against the quantiles of the
#: raw QLR*. "both" evaluates the two on the same draws; its kernel arm equals
#: a kernel-only run, draw for draw.
SCALES: tuple[str, ...] = ("kernel", "none", "both")


def _check_scale(scale: str) -> None:
    """Check that a scale option is one of SCALES.

    Parameters
    ----------
    scale : str
        The option to check.

    Raises
    ------
    ValueError
        If `scale` is not in SCALES.
    """
    if scale not in SCALES:
        raise ValueError("scale must be one of %s, not %r" % (", ".join(SCALES), scale))

#: A.7: "10 % extreme q discarded". This is a reading, reported with the
#: results: the same section says "after 10 % trimming", and both Hansen's
#: `trim_per` and HLS's "7.5 % at each end" are per-side fractions, so 10 % is
#: read per side (the middle 80 % is kept). `main --trim` runs the other
#: reading.
TRIM_PER_SIDE: float = 0.10

#: A.7: delta = n^(-phi) sqrt(10)/4 for designs A and B, as six literals that
#: the code asserts against the formula, as A.7 requires.
DELTA_LITERALS: dict[tuple[str, int], float] = {
    ("1/4", 100): 0.25, ("1/4", 250): 0.1988, ("1/4", 500): 0.1672,
    ("1/8", 100): 0.4446, ("1/8", 250): 0.3965, ("1/8", 500): 0.3636,
}
#: A.7: "C: delta = 2".
DELTA_C: float = 2.0
PHI_VALUE: dict[str, float] = {"1/4": 0.25, "1/8": 0.125}


def assert_delta_literals(atol: float = 5e-5) -> None:
    """Check the six delta literals of A.7 against n^(-phi) sqrt(10)/4.

    Parameters
    ----------
    atol : float, default 5e-5
        Absolute tolerance.

    Raises
    ------
    AssertionError
        If a literal differs from the formula by more than `atol`.
    """
    for (phi, n), lit in sorted(DELTA_LITERALS.items()):
        formula = n ** (-PHI_VALUE[phi]) * math.sqrt(10.0) / 4.0
        if abs(formula - lit) > atol:
            raise AssertionError(
                f"A.7 delta literal {lit} for phi={phi}, n={n} disagrees with "
                f"n^(-phi)*sqrt(10)/4 = {formula:.6f}")


# ---------------------------------------------------------------------------
# A.7 — the 30 validation cells, as literals
# ---------------------------------------------------------------------------
# HLS Tables 1 and 2 (p. 300) and 3 (p. 301) of the JoE version, coverage
# columns of the bootstrap rows (B/rap), each cell zeta = 0.90 / 0.95 / 0.99.
# Transcribed from the reference file and checked against a checksum computed
# from that file, so an edit on either side fails.
A7_CELLS: list[dict[str, Any]] = [
    # --- Table 1: design A, q_t != x_t ------------------------------------
    {"design": "A", "phi": "1/4", "gamma0": "median", "n": 100, "cov": [0.756, 0.833, 0.928]},
    {"design": "A", "phi": "1/4", "gamma0": "median", "n": 250, "cov": [0.810, 0.880, 0.959]},
    {"design": "A", "phi": "1/4", "gamma0": "median", "n": 500, "cov": [0.840, 0.910, 0.969]},
    {"design": "A", "phi": "1/4", "gamma0": "3rd quartile", "n": 100, "cov": [0.783, 0.859, 0.935]},
    {"design": "A", "phi": "1/4", "gamma0": "3rd quartile", "n": 250, "cov": [0.826, 0.892, 0.965]},
    {"design": "A", "phi": "1/4", "gamma0": "3rd quartile", "n": 500, "cov": [0.852, 0.915, 0.980]},
    {"design": "A", "phi": "1/8", "gamma0": "median", "n": 100, "cov": [0.791, 0.858, 0.936]},
    {"design": "A", "phi": "1/8", "gamma0": "median", "n": 250, "cov": [0.846, 0.907, 0.968]},
    {"design": "A", "phi": "1/8", "gamma0": "median", "n": 500, "cov": [0.881, 0.930, 0.980]},
    {"design": "A", "phi": "1/8", "gamma0": "3rd quartile", "n": 100, "cov": [0.792, 0.859, 0.938]},
    {"design": "A", "phi": "1/8", "gamma0": "3rd quartile", "n": 250, "cov": [0.827, 0.900, 0.963]},
    {"design": "A", "phi": "1/8", "gamma0": "3rd quartile", "n": 500, "cov": [0.871, 0.917, 0.972]},
    # --- Table 2: design B, q_t = x_t --------------------------------------
    {"design": "B", "phi": "1/4", "gamma0": "median", "n": 100, "cov": [0.770, 0.853, 0.946]},
    {"design": "B", "phi": "1/4", "gamma0": "median", "n": 250, "cov": [0.836, 0.894, 0.972]},
    {"design": "B", "phi": "1/4", "gamma0": "median", "n": 500, "cov": [0.866, 0.924, 0.982]},
    {"design": "B", "phi": "1/4", "gamma0": "3rd quartile", "n": 100, "cov": [0.868, 0.932, 0.975]},
    {"design": "B", "phi": "1/4", "gamma0": "3rd quartile", "n": 250, "cov": [0.882, 0.943, 0.984]},
    {"design": "B", "phi": "1/4", "gamma0": "3rd quartile", "n": 500, "cov": [0.878, 0.943, 0.980]},
    {"design": "B", "phi": "1/8", "gamma0": "median", "n": 100, "cov": [0.797, 0.878, 0.950]},
    {"design": "B", "phi": "1/8", "gamma0": "median", "n": 250, "cov": [0.871, 0.917, 0.981]},
    {"design": "B", "phi": "1/8", "gamma0": "median", "n": 500, "cov": [0.904, 0.945, 0.990]},
    {"design": "B", "phi": "1/8", "gamma0": "3rd quartile", "n": 100, "cov": [0.886, 0.936, 0.984]},
    {"design": "B", "phi": "1/8", "gamma0": "3rd quartile", "n": 250, "cov": [0.891, 0.946, 0.984]},
    {"design": "B", "phi": "1/8", "gamma0": "3rd quartile", "n": 500, "cov": [0.888, 0.943, 0.980]},
    # --- Table 3: design C, kink, delta = 2 --------------------------------
    {"design": "C", "phi": None, "gamma0": "median", "n": 100, "cov": [0.768, 0.817, 0.905]},
    {"design": "C", "phi": None, "gamma0": "median", "n": 250, "cov": [0.854, 0.918, 0.979]},
    {"design": "C", "phi": None, "gamma0": "median", "n": 500, "cov": [0.805, 0.889, 0.975]},
    {"design": "C", "phi": None, "gamma0": "3rd quartile", "n": 100, "cov": [0.828, 0.880, 0.954]},
    {"design": "C", "phi": None, "gamma0": "3rd quartile", "n": 250, "cov": [0.894, 0.949, 0.981]},
    {"design": "C", "phi": None, "gamma0": "3rd quartile", "n": 500, "cov": [0.877, 0.943, 0.984]},
]

#: sha256 of the cells parsed from the reference file's three tables.
#: `assert_cells_match_reference` recomputes it from the file, so neither the
#: literals above nor the file can drift without failing.
A7_CHECKSUM: str = "c6aa379c57567ea164cf10d84653ece70f1731ccbf6c3ab89f1da83e3bcef5f1"
REFERENCE_RELPATH: str = os.path.join("docs", core_io.HLS_ALGORITHM_DOC)


def _parse_reference_cells(text: str) -> list[dict[str, Any]]:
    """Parse the three coverage tables of A.7 from the reference file.

    Parameters
    ----------
    text : str
        Text of the algorithm document.

    Returns
    -------
    list of dict
        One cell per design, phi, gamma0 position and n, with the keys of
        A7_CELLS.
    """
    lines = text.split("\n")

    def rows(a: str, z: str) -> list[str]:
        i = next(k for k, txt in enumerate(lines) if a in txt)
        j = next(k for k, txt in enumerate(lines[i:], i) if z in txt)
        return [txt for txt in lines[i:j] if txt.startswith("|") and "---" not in txt]

    def parse(rs: list[str], design: str, has_phi: bool) -> list[dict[str, Any]]:
        out = []
        for r in rs[1:]:
            c = [x.strip() for x in r.strip("|").split("|")]
            phi, g0, cells = (c[0], c[1], c[2:]) if has_phi else (None, c[0], c[1:])
            for n, cell in zip((100, 250, 500), cells, strict=True):
                out.append({"design": design, "phi": phi, "gamma0": g0, "n": n,
                            "cov": [float(v.strip()) for v in cell.split("/")]})
        return out

    return (parse(rows("Table 1 (A,", "Table 2 (B,"), "A", True)
            + parse(rows("Table 2 (B,", "Table 3 (C,"), "B", True)
            + parse(rows("Table 3 (C,", "Note: C/median"), "C", False))


def assert_cells_match_reference(base_dir: str) -> str:
    """Check the 30 cell literals against the reference file.

    The check catches both a literal mistyped here and a table edited in
    the file. The checksum covers the parsed cells, so reformatting the
    markdown does not trip it but changing a number does.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    str
        The checksum of the parsed cells.

    Raises
    ------
    AssertionError
        If the checksum, the cell count or any cell differs.
    """
    path = os.path.join(base_dir, REFERENCE_RELPATH)
    parsed = _parse_reference_cells(Path(path).read_text(encoding="utf-8"))
    chk = hashlib.sha256(json.dumps(parsed, sort_keys=True,
                                    separators=(",", ":")).encode()).hexdigest()
    if chk != A7_CHECKSUM:
        raise AssertionError(
            f"A.7 checksum moved: reference file now hashes to {chk}, expected "
            f"{A7_CHECKSUM}. Either the tables were edited or the parser is stale.")
    if len(parsed) != len(A7_CELLS):
        raise AssertionError(f"{len(parsed)} cells in the file, "
                             f"{len(A7_CELLS)} literals here")
    for a, b in zip(sorted(parsed, key=lambda d: (d["design"], str(d["phi"]),
                                                  d["gamma0"], d["n"])),
                    sorted(A7_CELLS, key=lambda d: (d["design"], str(d["phi"]),
                                                    d["gamma0"], d["n"])), strict=True):
        if (a["design"], a["phi"], a["gamma0"], a["n"]) != \
           (b["design"], b["phi"], b["gamma0"], b["n"]) or \
           [round(x, 6) for x in a["cov"]] != [round(x, 6) for x in b["cov"]]:
            raise AssertionError(f"cell mismatch: file {a} vs literal {b}")
    return chk


# ---------------------------------------------------------------------------
# A.7 — data generation
# ---------------------------------------------------------------------------
def simulate(design: str, phi: str | None, gamma0_pos: str, n: int,
             rng: np.random.Generator, production_structure: bool = False
             ) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """Draw one A.7 sample.

    Parameters
    ----------
    design : str
        "A", "B" or "C".
    phi : str or None
        "1/4" or "1/8" for designs A and B; None for C.
    gamma0_pos : str
        "median" or "3rd quartile".
    n : int
        Sample size.
    rng : numpy.random.Generator
        Random generator.
    production_structure : bool, default False
        For design A only, add q_t as a regressor (see Notes).

    Returns
    -------
    y : numpy.ndarray
        Outcome.
    q : numpy.ndarray
        Threshold variable.
    W : numpy.ndarray
        The full regressor matrix.
    gamma0 : float
        True threshold.

    Raises
    ------
    ValueError
        If `design` is unknown.

    Notes
    -----
    The estimated design differs by setting (A.7; HLS Section 5 does not
    state it), and all coefficients switch. B and C: x_t = (1, q_t)'.
    A: x_t = (1, x_t)' with q_t not a regressor, following Hansen (2000,
    Section 4.2), although HLS eq. 2 assumes q_t is an element of x_t;
    Table 1's header "q_t != x_t" makes q_t a separate variable there.
    `production_structure` gives A the regressors (1, x_t, q_t), the
    structure of the SQ2 cells; that design has no published counterpart
    and is reported against nominal coverage (A.7, A.10).

    Errors are eps_t = |q_t| e_t with e_t standard normal, so
    E(eps^2 | q) = q^2, the heteroskedasticity the scale estimator targets.
    A/B: q_t ~ N(2, 1) and gamma_0 = 2 (median) or 2.674 (third quartile).
    C: gamma_0 = 0 is fixed and E q_t = 0 or -0.674 places it at the median
    or the third quartile.
    """
    if design in ("A", "B"):
        q = rng.normal(2.0, 1.0, n)
        gamma0 = 2.0 if gamma0_pos == "median" else 2.674
        delta = DELTA_LITERALS.get((str(phi), n))
        if delta is None:
            # A.7 tabulates delta only for n = 100/250/500, so the ungated
            # large-n block uses the formula, against which
            # assert_delta_literals() checks the six literals.
            delta = float(n ** -PHI_VALUE[str(phi)] * math.sqrt(10.0) / 4.0)
    elif design == "C":
        mean_q = 0.0 if gamma0_pos == "median" else -0.674
        q = rng.normal(mean_q, 1.0, n)
        gamma0 = 0.0
        delta = DELTA_C
    else:
        raise ValueError(f"unknown design {design!r}")

    e = rng.normal(0.0, 1.0, n)
    eps = np.abs(q) * e
    above = q > gamma0

    if design == "A":
        x = rng.normal(2.0, 1.0, n)
        y = 2.0 + 3.0 * x + delta * x * above + eps
        W = (np.column_stack([np.ones(n), x, q]) if production_structure
             else np.column_stack([np.ones(n), x]))
    elif design == "B":
        y = 2.0 + 3.0 * q + delta * q * above + eps
        W = np.column_stack([np.ones(n), q])
    else:
        y = 2.0 + 3.0 * q + delta * (q - gamma0) * above + eps
        W = np.column_stack([np.ones(n), q])
    return y, q, W, gamma0


def estimation_grid(q: np.ndarray, n_points: int | None = None,
                    trim: float = TRIM_PER_SIDE) -> np.ndarray:
    """Return A.7's estimation grid of equidistant points on the trimmed q.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    n_points : int or None, optional
        Number of points; n // 2 when None.
    trim : float, default TRIM_PER_SIDE
        Share of q cut from each tail.

    Returns
    -------
    numpy.ndarray
        The grid.
    """
    lo, hi = np.quantile(q, trim), np.quantile(q, 1.0 - trim)
    m = int(q.size // 2) if n_points is None else int(n_points)
    return np.linspace(float(lo), float(hi), m)


def bootstrap_grid(grid: np.ndarray, m: int = N_BOOTSTRAP_GRID) -> np.ndarray:
    """Return the A.6/A.7 bootstrap grid of equidistant support points.

    Parameters
    ----------
    grid : numpy.ndarray
        Estimation grid; its first and last points bound the support.
    m : int, default N_BOOTSTRAP_GRID
        Number of points.

    Returns
    -------
    numpy.ndarray
        The `m` points.
    """
    return np.linspace(float(grid[0]), float(grid[-1]), int(m))


# ---------------------------------------------------------------------------
# The concentrated SSE sweep, vectorised over draws
# ---------------------------------------------------------------------------
def sse_sweep(q: np.ndarray, W: np.ndarray, Y: np.ndarray,
              grid: np.ndarray) -> np.ndarray:
    """Compute the concentrated SSE over the grid for every column of Y.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    W : numpy.ndarray
        Regressor matrix, shape (n, k).
    Y : numpy.ndarray
        Outcomes, one column per draw (a transposed array is accepted).
    grid : numpy.ndarray
        Candidate thresholds.

    Returns
    -------
    numpy.ndarray
        SSE of shape (n_grid, n_draws). A gamma whose above regime is rank
        deficient gets SSE_null: the split buys nothing.

    Notes
    -----
    For y = W beta + W_above(gamma) delta + e, concentrating out beta gives
    SSE(gamma) = SSE_null - u' V^-1 u with u = Wa'y - Sa S^-1 W'y,
    V = Sa - Sa S^-1 Sa, Sa = Wa'Wa, S = W'W and Wa = W restricted to
    q > gamma. Only Sa and Wa'y depend on gamma, and both shrink as gamma
    rises, so the sweep removes each observation once: O(n k B) plus
    O(G k^2 B) for the solves.
    """
    q = np.asarray(q, float).ravel()
    W = np.asarray(W, float)
    Y = np.atleast_2d(np.asarray(Y, float))
    if Y.shape[0] != q.size:
        Y = Y.T
    n, k = W.shape
    order = np.argsort(q, kind="mergesort")
    qs, Ws, Ys = q[order], W[order], Y[order]

    S = Ws.T @ Ws
    Sinv = np.linalg.pinv(S)
    t = Ws.T @ Ys                                   # (k, B)
    sse_null = np.einsum("ij,ij->j", Ys, Ys) - np.einsum("ij,ij->j", t, Sinv @ t)

    Sa = S.copy()
    ta = t.copy()
    out = np.empty((grid.size, Ys.shape[1]), dtype=float)
    cut = 0                                          # observations already removed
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


# ---------------------------------------------------------------------------
# One replication: STEP 1-5 of A.5, then the region of A.4
# ---------------------------------------------------------------------------
def _fit_full(q: np.ndarray, W: np.ndarray, y: np.ndarray, gamma: float):
    """Fit the fully switching model by OLS at a fixed threshold.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    W : numpy.ndarray
        Regressor matrix.
    y : numpy.ndarray
        Outcome.
    gamma : float
        Threshold.

    Returns
    -------
    coef : numpy.ndarray
        All coefficients, W first, then the above-regime shifts.
    delta_hat : numpy.ndarray
        The above-regime shifts.
    resid : numpy.ndarray
        Residuals.
    sse : float
        Sum of squared residuals.
    """
    Z = np.column_stack([W, W * (q > gamma).astype(float)[:, None]])
    coef, *_ = np.linalg.lstsq(Z, y, rcond=None)
    resid = y - Z @ coef
    return coef, coef[W.shape[1]:], resid, float(resid @ resid)


def _xi_star_by_group(q, W, Y, grid, i_star, a):
    """Compute xi_hat* (eq. 18) for every draw, grouped by gamma_hat*.

    Draws with the same gamma_hat* share a design and hence one
    least-squares solve; without the grouping each bootstrap grid point
    would need 399 solves per replication.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    W : numpy.ndarray
        Regressor matrix.
    Y : numpy.ndarray
        Bootstrap outcomes, shape (n, B).
    grid : numpy.ndarray
        Estimation grid.
    i_star : numpy.ndarray
        Grid index of each draw's gamma_hat*.
    a : float
        Bandwidth.

    Returns
    -------
    numpy.ndarray
        The value of xi_hat* per draw; NaN where the denominator is not
        positive.
    """
    n, B = Y.shape
    xi = np.full(B, np.nan)
    for j in np.unique(i_star):
        m = i_star == j
        g = float(grid[j])
        Z = np.column_stack([W, W * (q > g).astype(float)[:, None]])
        coef, *_ = np.linalg.lstsq(Z, Y[:, m], rcond=None)
        resid = Y[:, m] - Z @ coef                       # (n, n_group)
        delta = coef[W.shape[1]:, :]                     # (k, n_group)
        w = H.epanechnikov((q - g) / a)[:, None]         # (n, 1)
        gmat = (W @ delta) ** 2                          # (n, n_group)
        num = np.mean(gmat * resid ** 2 * w, axis=0)
        sse_mean = np.mean(resid ** 2, axis=0)           # S_n*(theta_hat*) (A.5 READING)
        den = sse_mean * np.mean(gmat * w, axis=0)
        with np.errstate(divide="ignore", invalid="ignore"):
            val = np.where(den > 0, num / den, np.nan)
        xi[m] = val
    return xi


def one_replication(design: str, phi: str | None, gamma0_pos: str, n: int,
                    rng: np.random.Generator, trim: float = TRIM_PER_SIDE,
                    n_boot: int = B_BOOTSTRAP, c: float = H.ROT_C,
                    production_structure: bool = False,
                    scale: str = "kernel") -> dict[str, Any]:
    """Run A.5 STEP 1-5 and the A.4 region on one simulated sample.

    Parameters
    ----------
    design : str
        "A", "B" or "C".
    phi : str or None
        "1/4" or "1/8" for designs A and B; None for C.
    gamma0_pos : str
        "median" or "3rd quartile".
    n : int
        Sample size.
    rng : numpy.random.Generator
        Random generator for the sample and the multipliers.
    trim : float, default TRIM_PER_SIDE
        Share of q cut from each tail of the estimation grid.
    n_boot : int, default B_BOOTSTRAP
        Bootstrap draws per bootstrap grid point.
    c : float, default sq2_hls.ROT_C
        Bandwidth constant.
    production_structure : bool, default False
        Passed to `simulate`.
    scale : str, default "kernel"
        One of SCALES.

    Returns
    -------
    dict
        The flag "ok" and, when ok, "hits" (per zeta, whether gamma_0 lies
        in the region), the bandwidth a, n_a3, xi_hat and gamma_hat; a
        failed xi_hat gives ok False and a reason. "none" returns the raw arm under
        "hits" and never computes xi_hat, so a degenerate scale cannot drop
        the replication. "both" adds "hits_unscaled"; there a failed xi_hat
        drops the replication for both arms. "none" and "both" also return
        "qlr_g0", the raw QLR_n at gamma_0.
    """
    _check_scale(scale)
    y, q, W, gamma0 = simulate(design, phi, gamma0_pos, n, rng,
                               production_structure=production_structure)
    grid = estimation_grid(q, trim=trim)

    # STEP 1 -------------------------------------------------------------
    sse_seq = sse_sweep(q, W, y[:, None], grid)[:, 0]
    i_hat = int(np.argmin(sse_seq))
    gamma_hat, sse_hat = float(grid[i_hat]), float(sse_seq[i_hat])
    coef_hat, delta_hat, resid, _ = _fit_full(q, W, y, gamma_hat)

    # One bandwidth (A.3): the rule of thumb, computed once on the original
    # sample and reused unchanged in every draw. sq2_hls.cv_bandwidth is not
    # called here.
    a = H.rot_bandwidth(q, c)
    if scale == "none":
        xi_hat_val = float("nan")
    else:
        xi = H.xi_hat(q, W, delta_hat, resid, float(np.mean(resid ** 2)), gamma_hat, a)
        if not xi["ok"]:
            return {"ok": False, "reason": f"xi_hat: {xi['failure_reason']}",
                    "a": a, "at_edge": False}
        xi_hat_val = float(xi["xi_hat"])

    # QLR_n exactly at gamma_0, not read off the grid: coverage asks whether
    # gamma_0 is in the region.
    sse_at_g0 = float(sse_sweep(q, W, y[:, None], np.array([gamma0]))[0, 0])
    qlr_g0 = n * (sse_at_g0 - sse_hat) / sse_hat

    # STEP 2-5 -------------------------------------------------------------
    bgrid = bootstrap_grid(grid)
    fstar = np.empty((bgrid.size, len(ZETAS)))
    fraw = np.empty((bgrid.size, len(ZETAS)))      # the "none" arm's F*
    for jb, gj in enumerate(bgrid):
        # STEP 2 under the V1 DEVIATION (algorithm document, A.5): alpha_hat
        # is re-estimated at the null gamma_j; the residuals stay those of the
        # STEP 1 fit at gamma_hat. sq2_hls holds the one implementation.
        eta = rng.standard_normal((n, n_boot))            # A.5: eta ~ N(0,1)
        Ystar = H.v1_bootstrap_sample(q, W, y, gj, resid, eta)["y_star"]
        sse_star = sse_sweep(q, W, Ystar, grid)            # (G, B)
        i_star = np.argmin(sse_star, axis=0)
        sse_min = sse_star[i_star, np.arange(n_boot)]
        sse_j = sse_sweep(q, W, Ystar, np.array([gj]))[0]   # (B,)
        qlr_star = n * (sse_j - sse_min) / sse_min
        if scale != "none":
            xi_star = _xi_star_by_group(q, W, Ystar, grid, i_star, a)
            ok = np.isfinite(xi_star) & (xi_star > 0) & np.isfinite(qlr_star)
            scaled = qlr_star[ok] / xi_star[ok]
            if scaled.size < 2:
                fstar[jb, :] = np.inf
            else:
                fstar[jb, :] = np.quantile(scaled, ZETAS)
        if scale != "kernel":
            raw = qlr_star[np.isfinite(qlr_star)]
            fraw[jb, :] = np.inf if raw.size < 2 else np.quantile(raw, ZETAS)

    # A.4: linear interpolation of F* between bootstrap grid points
    hits_raw = [bool(qlr_g0 <= float(np.interp(gamma0, bgrid, fraw[:, zi])))
                for zi in range(len(ZETAS))] if scale != "kernel" else []
    if scale == "none":
        return {"ok": True, "hits": hits_raw, "a": a, "at_edge": False,
                "n_a3": n * a ** 3, "xi_hat": xi_hat_val, "gamma_hat": gamma_hat,
                "qlr_g0": qlr_g0}
    hits = []
    for zi in range(len(ZETAS)):
        crit = float(np.interp(gamma0, bgrid, fstar[:, zi]))
        hits.append(bool(qlr_g0 / xi_hat_val <= crit))
    out = {"ok": True, "hits": hits, "a": a, "at_edge": False,
           "n_a3": n * a ** 3, "xi_hat": xi_hat_val, "gamma_hat": gamma_hat}
    if scale == "both":
        out.update(hits_unscaled=hits_raw, qlr_g0=qlr_g0)
    return out


def run_cell(cell: dict[str, Any], seed: int, r: int = R_REPLICATIONS,
             trim: float = TRIM_PER_SIDE, n_boot: int = B_BOOTSTRAP,
             progress: bool = False, c: float = H.ROT_C,
             scale: str = "kernel") -> dict[str, Any]:
    """Run the replications of one cell and compute coverage at each zeta.

    Parameters
    ----------
    cell : dict
        The cell (design, phi, gamma0, n, optionally production_structure).
    seed : int
        Seed of the cell's generator.
    r : int, default R_REPLICATIONS
        Number of replications.
    trim : float, default TRIM_PER_SIDE
        Share of q cut from each tail of the estimation grid.
    n_boot : int, default B_BOOTSTRAP
        Bootstrap draws per bootstrap grid point.
    progress : bool, default False
        Print progress every 100 replications.
    c : float, default sq2_hls.ROT_C
        Bandwidth constant.
    scale : str, default "kernel"
        One of SCALES, passed to `one_replication`.

    Returns
    -------
    dict
        The keys coverage, n_valid, R, the medians of a and n*a^3, c,
        production_structure, share_at_c_grid_edge, failures, seconds and
        seed. Unless `scale` is "kernel", also "scale" and "n_dropped_xi";
        with "both", "coverage" is the kernel arm and "coverage_unscaled"
        the raw arm over the same valid replications.
    """
    _check_scale(scale)
    rng = np.random.default_rng(seed)
    hits = np.zeros(len(ZETAS), dtype=int)
    hits_u = np.zeros(len(ZETAS), dtype=int)
    n_valid, n_edge, avals, reasons = 0, 0, [], {}
    na3 = []
    prod = bool(cell.get("production_structure", False))
    t0 = time.perf_counter()
    for i in range(r):
        res = one_replication(cell["design"], cell["phi"], cell["gamma0"],
                              cell["n"], rng, trim=trim, n_boot=n_boot, c=c,
                              production_structure=prod, scale=scale)
        if np.isfinite(res.get("a", np.nan)):
            avals.append(res["a"])
            na3.append(res.get("n_a3", np.nan))
            n_edge += int(res["at_edge"])
        if not res["ok"]:
            reasons[res["reason"]] = reasons.get(res["reason"], 0) + 1
            continue
        n_valid += 1
        hits += np.array(res["hits"], dtype=int)
        if scale == "both":
            hits_u += np.array(res["hits_unscaled"], dtype=int)
        if progress and (i + 1) % 100 == 0:
            print(f"      {i + 1}/{r}  {time.perf_counter() - t0:.1f}s", flush=True)
    cov = hits / n_valid if n_valid else np.full(len(ZETAS), np.nan)
    extra: dict[str, Any] = {}
    if scale != "kernel":
        extra = {"scale": scale,
                 "n_dropped_xi": sum(k for why, k in reasons.items()
                                     if why.startswith("xi_hat"))}
    if scale == "both":
        extra["coverage_unscaled"] = (hits_u / n_valid if n_valid
                                      else np.full(len(ZETAS), np.nan))
    return {**extra,
        "coverage": cov, "n_valid": n_valid, "R": r,
        "median_a": float(np.median(avals)) if avals else float("nan"),
        "median_n_a3": float(np.nanmedian(na3)) if na3 else float("nan"),
        "c": float(c),
        "production_structure": prod,
        "share_at_c_grid_edge": (float(n_edge) / len(avals)) if avals else float("nan"),
        "failures": reasons, "seconds": time.perf_counter() - t0, "seed": seed,
    }


#: Seeds are a deterministic function of the cell, recorded in the manifest, so
#: a rerun of one cell reproduces it without rerunning the other twenty-nine.
def cell_seed(cell: dict[str, Any]) -> int:
    """Return the cell's seed.

    Parameters
    ----------
    cell : dict
        The cell, with design, phi, gamma0 and n.

    Returns
    -------
    int
        The first 8 hex digits of sha256("design|phi|gamma0|n").
    """
    key = f"{cell['design']}|{cell['phi']}|{cell['gamma0']}|{cell['n']}"
    return int(hashlib.sha256(key.encode()).hexdigest()[:8], 16)

# ---------------------------------------------------------------------------
# The large-n behaviour check
# ---------------------------------------------------------------------------
#: Not an A.7 cell and not gated. A.7 stops at n = 500, while the production
#: cells run at n ~ 23,000, so this one design is run at production scale.
#: Nothing is published for it, so `published` and `within_tolerance` stay
#: blank. Design C has a fixed jump (delta = 2) that does not shrink with n, so
#: coverage should sit at nominal.
LARGE_N_CELL: dict[str, Any] = {
    "design": "C", "phi": None, "gamma0": "3rd quartile", "n": 23000,
}
#: Ungated (A.7). Setting A estimated with (1, x, q), all switching: the
#: threshold variable as a regressor plus a further regressor, the structure
#: of the SQ2 production cells. HLS publish nothing for it, so it is reported
#: against nominal coverage and as a limitation (A.10). At n = 250-500 it
#: covers below nominal by 0.034 on average; these rows ask whether that gap
#: closes at production scale.
UNGATED_CELLS: list[dict[str, Any]] = [
    {"design": "A", "phi": "1/8", "gamma0": "3rd quartile", "n": 2000,
     "production_structure": True, "R": 300},
    {"design": "A", "phi": "1/8", "gamma0": "3rd quartile", "n": 5000,
     "production_structure": True, "R": 300},
    {"design": "A", "phi": "1/8", "gamma0": "3rd quartile", "n": 23000,
     "production_structure": True, "R": 200},
]

#: Fewer replications than A.7's 1,000: at n = 23,000 a replication costs ~9 s,
#: so 1,000 would take 2.6 h for a descriptive check. The Monte Carlo standard
#: error at 200 replications and coverage 0.95 is 0.015.
LARGE_N_REPLICATIONS: int = 200


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
#: The coverage table and its manifest.
COVERAGE_RELPATH: str = os.path.join(
    "output", "tables", "sq2", "diagnostics", "hls_mc", "sq2_hls_mc_coverage.csv")
COVERAGE_MANIFEST_RELPATH: str = os.path.join(
    "output", "tables", "sq2", "diagnostics", "hls_mc", "sq2_hls_mc_manifest.json")


def _rows_for(cell: dict[str, Any], res: dict[str, Any],
              published: list[float] | None,
              block: str = "gated") -> list[dict[str, Any]]:
    """Build the coverage-table rows of one cell, one per nominal level.

    Parameters
    ----------
    cell : dict
        The cell.
    res : dict
        The result of `run_cell`.
    published : list of float or None
        Published coverage per zeta; None for an ungated row, which leaves
        published, abs_diff and within_tolerance empty and gated False.
        Filling them with the nominal level would turn a descriptive row
        into a gated one.
    block : str, default "gated"
        Label of the row block.

    Returns
    -------
    list of dict
        One row per zeta, in ZETAS order.
    """
    rows = []
    for zi, z in enumerate(ZETAS):
        ours = float(res["coverage"][zi])
        pub = None if published is None else float(published[zi])
        rows.append({
            "design": cell["design"],
            "phi": cell["phi"] if cell["phi"] is not None else "",
            "gamma_0_position": cell["gamma0"],
            "n": int(cell["n"]),
            "zeta": z,
            "published": "" if pub is None else pub,
            "ours": round(ours, 4),
            "R": int(res["R"]),
            "R_valid": int(res["n_valid"]),
            "abs_diff": "" if pub is None else round(abs(ours - pub), 4),
            "within_tolerance": ("" if pub is None
                                 else bool(abs(ours - pub) <= TOLERANCE)),
            "median_bandwidth_a": round(res["median_a"], 6),
            "median_n_a3": round(res.get("median_n_a3", float("nan")), 3),
            "c": res.get("c", ""),
            "production_structure": bool(res.get("production_structure", False)),
            "gated": pub is not None,
            "block": block,
            "seed": int(res["seed"]),
            "seconds": round(res["seconds"], 1),
        })
    return rows


def main(argv: list[str] | None = None) -> None:
    """Run the A.7 cells and the large-n checks and write the coverage table.

    `--trim` exists because 10 % per side is a reading of A.7 (see
    TRIM_PER_SIDE); `--r` sets the replications. `--cells` and
    `--no-large-n` are refused: the table is written whole, so a partial run
    would replace the committed CSV with a subset.

    Parameters
    ----------
    argv : list of str or None, optional
        Command-line arguments; sys.argv[1:] when None.
    """
    import pandas as pd

    argv = list(sys.argv[1:] if argv is None else argv)

    def _opt(flag, cast, default):
        """Return the cast value after `flag` in argv, or the default."""
        return cast(argv[argv.index(flag) + 1]) if flag in argv else default

    trim = _opt("--trim", float, TRIM_PER_SIDE)
    r_req = _opt("--r", int, R_REPLICATIONS)
    only = _opt("--cells", str, "")
    skip_large = "--no-large-n" in argv
    if only or skip_large:
        raise SystemExit("sq2_hls_mc: --cells / --no-large-n are refused: the "
                         "coverage table is written whole, and a partial run "
                         "would replace the committed CSV with a subset (F-31).")

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, os.path.join(base_dir, "src"))
    import core_io
    core_io.utf8_console()      # UTF-8 console, whatever the caller set

    # --- the two assertions that precede any arithmetic -------------------
    assert_delta_literals()
    checksum = assert_cells_match_reference(base_dir)
    print("A.7 cells match the reference file (checksum %s...)" % checksum[:16])
    print("trim per side %.3f   R %d   B %d   bootstrap grid %d\n"
          % (trim, r_req, B_BOOTSTRAP, N_BOOTSTRAP_GRID))

    started = time.time()
    cells = A7_CELLS if not only else [
        c for c in A7_CELLS
        if "%s%d" % (c["design"], c["n"]) in {t.strip() for t in only.split(",")}]

    rows, seeds = [], {}
    for k, cell in enumerate(cells, 1):
        seed = cell_seed(cell)
        res = run_cell(cell, seed=seed, r=r_req, trim=trim)
        key = "%s|%s|%s|%d" % (cell["design"], cell["phi"], cell["gamma0"],
                               cell["n"])
        seeds[key] = seed
        rows.extend(_rows_for(cell, res, cell["cov"], block="gated"))
        worst = max(abs(res["coverage"][i] - cell["cov"][i])
                    for i in range(len(ZETAS)))
        print("[%2d/%d] %s phi=%-4s %-13s n=%-6d cov %s   pub %s   "
              "worst |d| %.3f  %s   a~%.4f edge %.2f  %.1f min"
              % (k, len(cells), cell["design"], str(cell["phi"]),
                 cell["gamma0"], cell["n"],
                 "/".join("%.3f" % v for v in res["coverage"]),
                 "/".join("%.3f" % v for v in cell["cov"]),
                 worst, "PASS" if worst <= TOLERANCE else "FAIL",
                 res["median_a"], res["share_at_c_grid_edge"],
                 res["seconds"] / 60.0), flush=True)
        if res["failures"]:
            print("        replication failures: %r" % (res["failures"],),
                  flush=True)

    if not skip_large and not only:
        for cell in UNGATED_CELLS:
            seed = cell_seed(cell)
            res = run_cell(cell, seed=seed, r=int(cell["R"]), trim=trim)
            seeds["UNGATED|%s|%s|%d" % (cell["design"], cell["gamma0"],
                                        cell["n"])] = seed
            rows.extend(_rows_for(cell, res, None, block="ungated_production"))
            dev = [res["coverage"][i] - ZETAS[i] for i in range(len(ZETAS))]
            print("[ungated] A (1,x,q) phi=1/8 3rd quartile n=%-6d "
                  "cov %s   vs nominal %s   signed %s   a~%.4f n*a^3 %.1f  "
                  "%.1f min"
                  % (cell["n"],
                     "/".join("%.3f" % v for v in res["coverage"]),
                     "/".join("%.3f" % v for v in ZETAS),
                     "/".join("%+.3f" % v for v in dev),
                     res["median_a"], res["median_n_a3"],
                     res["seconds"] / 60.0), flush=True)
            if res["failures"]:
                print("        replication failures: %r" % (res["failures"],),
                      flush=True)

        seed = cell_seed(LARGE_N_CELL)
        res = run_cell(LARGE_N_CELL, seed=seed, r=LARGE_N_REPLICATIONS,
                       trim=trim)
        seeds["LARGE_N"] = seed
        rows.extend(_rows_for(LARGE_N_CELL, res, None, block="large_n_setting_c"))
        print("[large-n] C 3rd quartile n=%d  cov %s   (not gated)   "
              "a~%.4f edge %.2f  %.1f min"
              % (LARGE_N_CELL["n"],
                 "/".join("%.3f" % v for v in res["coverage"]),
                 res["median_a"], res["share_at_c_grid_edge"],
                 res["seconds"] / 60.0), flush=True)
        if res["failures"]:
            print("        replication failures: %r" % (res["failures"],),
                  flush=True)

    out = pd.DataFrame(rows)
    path = os.path.join(core_io.run_root(), COVERAGE_RELPATH)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out.to_csv(path, index=False, lineterminator="\n")
    print("\nwrote %s  (%d rows)" % (COVERAGE_RELPATH, len(out)))

    gated = out[out["published"] != ""]
    n_pass = int((gated["within_tolerance"] == True).sum())  # noqa: E712
    print("gate: %d/%d gated rows within +-%.2f" % (n_pass, len(gated),
                                                    TOLERANCE))

    manifest = core_io.stage_manifest(
        analysis=("HLS grid bootstrap, Part D: Monte Carlo validation of the "
                  "grid bootstrap against the thirty published coverage cells "
                  "of A.7 (Tables 1-3), plus one un-gated behaviour check at "
                  "the production sample size"),
        script="src/sq2_hls_mc.py",
        base_dir=base_dir,
        input_paths=[os.path.join(base_dir, "docs", core_io.HLS_ALGORITHM_DOC)],
        outputs=[COVERAGE_RELPATH.replace(os.sep, "/"),
                 COVERAGE_MANIFEST_RELPATH.replace(os.sep, "/")],
        runtime_seconds=time.time() - started,
        git=core_io.git_state(base_dir),
        seed=None,                       # per cell; see cell_seeds below
        extra={
            "reference_file": f"docs/{core_io.HLS_ALGORITHM_DOC}",
            "a7_cell_checksum": checksum,
            "a7_cell_checksum_expected": A7_CHECKSUM,
            "R_replications": r_req,
            "B_bootstrap": B_BOOTSTRAP,
            "n_bootstrap_grid": N_BOOTSTRAP_GRID,
            "zetas": list(ZETAS),
            "tolerance": TOLERANCE,
            "trim_per_side": trim,
            "trim_reading": (
                "A.7's '10 % extreme q discarded' is read as 10 % PER SIDE (the "
                "middle 80 % is kept), consistent with Hansen's trim_per and "
                "A.9's '7.5 % at each end'. Runnable the other way via --trim."),
            "step2_generator": (
                "V1 (A.5 DEVIATION, 2026-08-21): alpha_hat re-estimated at the "
                "null gamma_j, residuals from the STEP 1 fit at gamma_hat. "
                "Implemented once, in sq2_hls.v1_bootstrap_sample."),
            "bandwidth_rule": (
                "a = c * 2.344 * s_q * n^(-1/5) with c = %.1f (A.3, 2026-08-21). "
                "The leave-one-out CV rule is withdrawn; cv_bandwidth is "
                "retained in sq2_hls but not called." % H.ROT_C),
            "estimated_design_per_setting": (
                "B, C: x_t = (1, q_t)'. A: x_t = (1, x_t)', q_t NOT a regressor "
                "(Hansen 2000 Sec. 4.2). All coefficients switch. The ungated "
                "block estimates A with (1, x_t, q_t), the production structure."),
            "gate_rule": (
                "limb (i) GLOBAL: no gated cell with |d| > 0.04; limb (ii) PER "
                "DESIGN: mean signed deviation within +-0.01; the +-0.02 band is "
                "a per-cell flag, not a gate."),
            "ungated_cells": UNGATED_CELLS,
            "cell_seeds": seeds,
            "large_n_cell": None if (skip_large or only) else LARGE_N_CELL,
            "large_n_replications": (None if (skip_large or only)
                                     else LARGE_N_REPLICATIONS),
            "large_n_gated": False,
            "n_gated_rows": int(len(gated)),
            "n_gated_rows_within_tolerance": n_pass,
        },
    )
    core_io.write_manifest(
        os.path.join(core_io.run_root(), COVERAGE_MANIFEST_RELPATH), manifest, base_dir)
    print("wrote %s" % COVERAGE_MANIFEST_RELPATH)


if __name__ == "__main__":
    main()
