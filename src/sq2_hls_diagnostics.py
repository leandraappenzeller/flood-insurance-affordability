"""Reproduce the Monte Carlo evidence behind the HLS method decisions.

The script is a diagnostic, not a pipeline stage: only the tests import it
and nothing downstream reads its tables. The A.3, A.5, A.6, A.7 and A.10
paragraphs of the algorithm document cite E7, E8 and E9 as the evidence
for the author's method decisions, and cited evidence must be reproducible
by someone other than its author. MC-U compares the grid bootstrap with
and without the kernel scale and applies its decision rule in code.

Notes
-----
Run::

    python src/sq2_hls_diagnostics.py            # validate committed CSVs
    python src/sq2_hls_diagnostics.py --run e8   # re-materialise one
    python src/sq2_hls_diagnostics.py --run all  # re-materialise all three
    python src/sq2_hls_diagnostics.py --scale-comparison [--cells ID,ID]
        [--r N] [--out-dir DIR]                  # MC-U, cells of SC_PLAN

A full run takes about seven hours, so the default call only compares the
sha256 of each committed CSV with its manifest; that catches an edited
artefact but does not re-derive the numbers. --run regenerates the tables
from the same seeds. Nothing under data/ or elsewhere in output/ changes.

- E7 (A.6): grid resolution in setting C, n ~ 23,000, c = 1, R = 200, on
  the HLS 10-point grid, that grid plus gamma_hat, and the A.6 grid.
- E8 (A.7): bandwidth constant, R = 1,000, c in {1.5, 2} against c = 1.
- E9 (A.7): STEP 2 variant {V0, V1} and multiplier law, R = 1,000.
- MC-U: both scale arms on the same draws (SC_PLAN); decision rule in
  docs/decisions_sq1.md (MC-U).

Inputs:

docs/sq2_hls_grid_bootstrap_algorithm.md
    Document.

Imports sq2_hls and sq2_hls_mc (never modified); simulated data. The
manifests record the algorithm document.

Outputs:

output/tables/sq2/diagnostics/hls_mc/e7_grid_resolution.csv
output/tables/sq2/diagnostics/hls_mc/e7_grid_resolution_manifest.json
output/tables/sq2/diagnostics/hls_mc/e8_bandwidth_constant.csv
output/tables/sq2/diagnostics/hls_mc/e8_bandwidth_constant_manifest.json
output/tables/sq2/diagnostics/hls_mc/e9_step2_multiplier.csv
output/tables/sq2/diagnostics/hls_mc/e9_step2_multiplier_manifest.json
output/tables/sq2/diagnostics/hls_mc/sq2_hls_mc_unscaled_coverage.csv
output/tables/sq2/diagnostics/hls_mc/sq2_hls_mc_unscaled_coverage_manifest.json
output/tables/sq2/diagnostics/hls_mc/sq2_hls_mc_unscaled_verdict.csv

--run writes the E7-E9 tables, each manifest with its seeds and full
configuration; --scale-comparison writes the MC-U tables and manifest
(or under --out-dir). The default call writes nothing.
"""
from __future__ import annotations

import math
import os
import sys
import time
from typing import Any

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import core_io  # noqa: E402

# Data and output root. It equals BASE_DIR unless FIA_PAIR is set; then
# data/processed, output/tables and output/logs move under the pass tree
# (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
import sq2_hls as H  # noqa: E402
import sq2_hls_mc as M  # noqa: E402

OUT_DIR = os.path.join("output", "tables", "sq2", "diagnostics", "hls_mc")

#: Artefact names and the configuration the manifests carry, so a run can be
#: re-materialised without reading this file.
E7_CSV = "e7_grid_resolution.csv"
E8_CSV = "e8_bandwidth_constant.csv"
E9_CSV = "e9_step2_multiplier.csv"

E7_CELL: dict[str, Any] = {"design": "C", "phi": None, "gamma0": "3rd quartile",
                           "n": 23000}
E7_R = 200
E7_G_REF = 38
E8_C_VALUES = (1.5, 2.0)
E8_R = 1000
E9_R = 1000
E9_VARIANTS = ("V0", "V1")
E9_LAWS = ("normal", "rademacher")


# ---------------------------------------------------------------------------
# shared helpers
# ---------------------------------------------------------------------------
def draw_eta(rng: np.random.Generator, n: int, b: int, law: str) -> np.ndarray:
    """Draw bootstrap multipliers from a normal or Rademacher law.

    A.5 STEP 2 admits any mean-0, variance-1 law with finite fourth moment.
    Rademacher has fourth moment 1 against the normal's 3, so the pair
    isolates the kurtosis of the multiplier.

    Parameters
    ----------
    rng : numpy.random.Generator
        Multiplier generator.
    n : int
        Number of rows.
    b : int
        Number of bootstrap draws.
    law : str
        "normal" or "rademacher".

    Returns
    -------
    numpy.ndarray
        Draws of shape (n, b).

    Raises
    ------
    ValueError
        If `law` is unknown.
    """
    if law == "normal":
        return rng.standard_normal((n, b))
    if law == "rademacher":
        return rng.integers(0, 2, size=(n, b)).astype(float) * 2.0 - 1.0
    raise ValueError("unknown multiplier law %r" % (law,))


def _f_star(q, W, y, resid, grid, bgrid, a, n_boot, rng, variant, law,
            coef_hat, scale="kernel"):
    """Compute F*(s | gamma_j) at every bootstrap grid point and the pin share.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    W : numpy.ndarray
        Regressor matrix passed to the threshold design.
    y : numpy.ndarray
        Outcome.
    resid : numpy.ndarray
        Residuals of the fit at gamma_hat.
    grid : numpy.ndarray
        Estimation grid.
    bgrid : numpy.ndarray
        Bootstrap grid points gamma_j.
    a : float
        Kernel bandwidth.
    n_boot : int
        Bootstrap draws per grid point.
    rng : numpy.random.Generator
        Multiplier generator.
    variant : str
        STEP 2 rule: "V1", or "V0" (HLS as printed).
    law : str
        Multiplier law, as in `draw_eta`.
    coef_hat : numpy.ndarray
        Coefficients at gamma_hat, used by V0.
    scale : str, default "kernel"
        One of M.SCALES: "kernel" takes quantiles of xi_hat*^-1 QLR*,
        "none" of the raw QLR*, "both" returns both from the same draws.

    Returns
    -------
    F : numpy.ndarray or dict
        Quantiles at M.ZETAS, one row per point of `bgrid`; for "both" a
        dict {"kernel": F, "none": F_raw}.
    pin : float
        Mean share of draws whose argmin is the estimation grid point
        nearest gamma_j.

    Notes
    -----
    The multipliers drawn do not depend on `scale`.
    """
    M._check_scale(scale)
    n = q.size
    F = np.empty((bgrid.size, len(M.ZETAS)))
    Fr = np.empty((bgrid.size, len(M.ZETAS)))
    pins = []
    for jb, gj in enumerate(bgrid):
        eta = draw_eta(rng, n, n_boot, law)
        if variant == "V1":
            Ys = H.v1_bootstrap_sample(q, W, y, gj, resid, eta)["y_star"]
        else:                                   # V0: HLS as printed
            Ys = (H.threshold_design(q, W, gj) @ coef_hat)[:, None] \
                + resid[:, None] * eta
        ss = M.sse_sweep(q, W, Ys, grid)
        ist = np.argmin(ss, axis=0)
        smin = ss[ist, np.arange(n_boot)]
        sj = M.sse_sweep(q, W, Ys, np.array([gj]))[0]
        ql = n * (sj - smin) / smin
        if scale != "none":
            xs = M._xi_star_by_group(q, W, Ys, grid, ist, a)
            ok = np.isfinite(xs) & (xs > 0) & np.isfinite(ql)
            F[jb, :] = (np.quantile(ql[ok] / xs[ok], M.ZETAS) if ok.sum() > 1
                        else np.inf)
        if scale != "kernel":
            raw = ql[np.isfinite(ql)]
            Fr[jb, :] = np.quantile(raw, M.ZETAS) if raw.size > 1 else np.inf
        pins.append(float(np.mean(ist == int(np.argmin(np.abs(grid - gj))))))
    pin = float(np.mean(pins))
    if scale == "both":
        return {"kernel": F, "none": Fr}, pin
    return (Fr if scale == "none" else F), pin


def _step1(y, q, W, c, need_xi=True):
    """Compute the LSE, bandwidth and scale for one sample.

    Parameters
    ----------
    y : numpy.ndarray
        Outcome.
    q : numpy.ndarray
        Threshold variable.
    W : numpy.ndarray
        Regressor matrix.
    c : float
        Bandwidth constant.
    need_xi : bool, default True
        False (the "none" arm alone) skips xi_hat and records it as NaN.

    Returns
    -------
    dict or None
        Estimation grid, SSE profile, gamma_hat, its SSE, coefficients,
        residuals, bandwidth a and xi; None if xi_hat is degenerate, which
        cannot happen when `need_xi` is False.
    """
    grid = M.estimation_grid(q)
    sse = M.sse_sweep(q, W, y[:, None], grid)[:, 0]
    ih = int(np.argmin(sse))
    gh, sh = float(grid[ih]), float(sse[ih])
    coef_hat, dh, resid, _ = M._fit_full(q, W, y, gh)
    a = H.rot_bandwidth(q, c)
    if not need_xi:
        xi_val = float("nan")
    else:
        xi = H.xi_hat(q, W, dh, resid, float(np.mean(resid ** 2)), gh, a)
        if not xi["ok"]:
            return None
        xi_val = float(xi["xi_hat"])
    return {"grid": grid, "sse": sse, "gamma_hat": gh, "sse_hat": sh,
            "coef_hat": coef_hat, "resid": resid, "a": a,
            "xi": xi_val}


# ---------------------------------------------------------------------------
# E7
# ---------------------------------------------------------------------------
def e7_grids(q, grid, sse_seq, gamma_hat, y, W, g_ref=E7_G_REF):
    """Build E7's three bootstrap grids for one sample.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    grid : numpy.ndarray
        Stage-2 candidate thresholds.
    sse_seq : numpy.ndarray
        SSE at each point of `grid`.
    gamma_hat : float
        Threshold estimate.
    y : numpy.ndarray
        Outcome.
    W : numpy.ndarray
        Regressor matrix. The function body does not use it.
    g_ref : int, default E7_G_REF
        Number of reference quantiles.

    Returns
    -------
    dict
        G0 (HLS, 10 equidistant points), G1 (G0 plus gamma_hat) and G2
        (the A.6 grid: reference quantiles plus gamma_hat, gamma_tilde
        and the collapsed local minima inside the support).
    """
    g0 = M.bootstrap_grid(grid)
    g1 = np.unique(np.concatenate([g0, [gamma_hat]]))
    clse = H.clse_gamma_tilde(y, q, np.empty((q.size, 0)), grid)
    gamma_tilde = float(clse["gamma_tilde"])
    ref = H.build_reference_grid(grid, g_ref)
    groups: dict[int, list[int]] = {}
    for i in H.strict_local_minima(sse_seq):
        groups.setdefault(int(np.searchsorted(ref, float(grid[i]), "right")),
                          []).append(int(i))
    collapsed = [min(v, key=lambda j: float(sse_seq[j])) for v in groups.values()]
    collapsed.sort(key=lambda j: float(sse_seq[j]))
    minima = [float(grid[j]) for j in collapsed[:H.N_MANDATORY_LOCAL_MINIMA]]
    lo, hi = float(grid[0]), float(grid[-1])
    mandatory = [g for g in [gamma_hat, gamma_tilde] + minima if lo <= g <= hi]
    g2 = np.unique(np.concatenate([ref, np.asarray(mandatory, float)]))
    return {"G0": g0, "G1": g1, "G2": g2}


#: E7's grid order. The multipliers of all grids come from one stream in this
#: order, so the order is part of the seed.
E7_GRID_ORDER: tuple[str, ...] = ("G0", "G1", "G2")


def _e7_replications(cell, r, c, n_boot, scale="kernel",
                     grids=E7_GRID_ORDER, burn=(), progress=False, label="E7"):
    """Run E7's replication loop, one record per replication.

    Parameters
    ----------
    cell : dict
        Simulation cell with design, phi, gamma0 and n.
    r : int
        Number of replications.
    c : float
        Bandwidth constant.
    n_boot : int
        Bootstrap draws per grid point.
    scale : str, default "kernel"
        Arms to compute: "kernel", "none" or "both" (on the same draws).
    grids : tuple of str, default E7_GRID_ORDER
        Grids to evaluate.
    burn : tuple of str, default ()
        Grids whose multipliers are drawn and discarded, the same draw_eta
        calls `_f_star` would make. A run that leaves a grid out but burns
        it consumes the stream as E7 did, draw for draw.
    progress : bool, default False
        Print progress every ten replications.
    label : str, default "E7"
        Label of the progress lines.

    Yields
    ------
    dict or None
        None for a replication whose xi_hat is degenerate (dropped for
        every arm before any multiplier is drawn); else, per grid in
        `grids`, {"hits": {arm: [bool] * 3}, "width": {arm: float},
        "sp": float, "G": int}.
    """
    M._check_scale(scale)
    arms = ("kernel", "none") if scale == "both" else (scale,)
    rng = np.random.default_rng(M.cell_seed(cell))
    n = cell["n"]
    t0 = time.perf_counter()
    for i in range(r):
        y, q, W, g0 = M.simulate(cell["design"], cell["phi"],
                                 cell["gamma0"], n, rng)
        st = _step1(y, q, W, c, need_xi=scale != "none")
        if st is None:
            yield None
            continue
        grid, sse = st["grid"], st["sse"]
        raw_curve = n * (sse - st["sse_hat"]) / st["sse_hat"]
        s0 = float(M.sse_sweep(q, W, y[:, None], np.array([g0]))[0, 0])
        raw_T = n * (s0 - st["sse_hat"]) / st["sse_hat"]
        curve = {"kernel": raw_curve / st["xi"], "none": raw_curve}
        T = {"kernel": raw_T / st["xi"], "none": raw_T}
        step = float(np.mean(np.diff(grid)))
        built = e7_grids(q, grid, sse, st["gamma_hat"], y, W)
        rec = {}
        for name in E7_GRID_ORDER:
            bg = built[name]
            if name in burn:
                for _ in range(bg.size):
                    draw_eta(rng, n, n_boot, "normal")
                continue
            if name not in grids:
                continue
            F, _ = _f_star(q, W, y, st["resid"], grid, bg, st["a"],
                           n_boot, rng, "V1", "normal", st["coef_hat"],
                           scale=scale)
            F = F if scale == "both" else {scale: F}
            rec[name] = {
                "hits": {arm: [bool(T[arm] <= float(np.interp(g0, bg, F[arm][:, zi])))
                               for zi in range(3)] for arm in arms},
                "width": {arm: float((curve[arm] <= np.interp(grid, bg, F[arm][:, 1])).sum())
                          * step for arm in arms},
                "sp": float(np.mean(np.diff(bg))),
                "G": int(bg.size),
            }
        yield rec
        if progress and (i + 1) % 10 == 0:
            print("  %s %d/%d  %.1f min"
                  % (label, i + 1, r, (time.perf_counter() - t0) / 60), flush=True)


def run_e7(r: int = E7_R, c: float = H.ROT_C, progress: bool = True,
           cell: dict[str, Any] | None = None,
           n_boot: int | None = None, scale: str = "kernel"):
    """Run E7: coverage of the grid bootstrap on G0, G1 and G2 for one cell.

    Parameters
    ----------
    r : int, default E7_R
        Number of replications.
    c : float, default H.ROT_C
        Bandwidth constant.
    progress : bool, default True
        Print progress.
    cell : dict or None, optional
        Simulation cell; E7_CELL when None. With `n_boot` it lets the tests
        run the path in seconds; the committed artefact is E7_CELL at
        B_BOOTSTRAP.
    n_boot : int or None, optional
        Bootstrap draws; M.B_BOOTSTRAP when None.
    scale : str, default "kernel"
        "kernel" (the committed E7) or "none"; the two-arm form belongs to
        the --scale-comparison runner.

    Returns
    -------
    rows : list of dict
        One row per grid and zeta.
    extra : dict
        Manifest extras: cell, R, c, g_ref, seed and the grid definitions.

    Raises
    ------
    ValueError
        If `scale` is not "kernel" or "none".
    """
    if scale not in ("kernel", "none"):
        raise ValueError("run_e7 writes one arm; scale must be 'kernel' or 'none'")
    cell = cell or E7_CELL
    n_boot = n_boot or M.B_BOOTSTRAP
    n = cell["n"]
    acc = {k: {"hits": np.zeros(3, int), "w": [], "wu": [], "sp": [], "G": []}
           for k in E7_GRID_ORDER}
    valid = 0
    for rec in _e7_replications(cell, r, c, n_boot, scale=scale,
                                progress=progress):
        if rec is None:
            continue
        for name, g in rec.items():
            for zi in range(3):
                acc[name]["hits"][zi] += g["hits"][scale][zi]
            width, sp = g["width"][scale], g["sp"]
            acc[name]["w"].append(width)
            acc[name]["sp"].append(sp)
            acc[name]["wu"].append(width / sp if sp > 0 else np.nan)
            acc[name]["G"].append(g["G"])
        valid += 1
    rows = []
    for k in ("G0", "G1", "G2"):
        cov = acc[k]["hits"] / max(valid, 1)
        for zi, z in enumerate(M.ZETAS):
            rows.append({
                "grid": k, "G": int(np.median(acc[k]["G"])), "n": n, "c": c,
                "zeta": z, "coverage": round(float(cov[zi]), 4),
                "nominal": z, "signed": round(float(cov[zi] - z), 4),
                "median_width": round(float(np.median(acc[k]["w"])), 6),
                "median_grid_spacing": round(float(np.median(acc[k]["sp"])), 6),
                "width_over_spacing": round(float(np.median(acc[k]["wu"])), 4),
                "R": r, "R_valid": valid, "seed": M.cell_seed(cell),
            })
    return rows, {"cell": cell, "R": r, "c": c, "g_ref": E7_G_REF,
                  "seed": M.cell_seed(cell),
                  "grids": {"G0": "10 equidistant (HLS convention)",
                            "G1": "G0 plus gamma_hat",
                            "G2": "A.6 production grid: 38 reference quantiles "
                                  "plus gamma_hat, gamma_tilde and the "
                                  "collapsed local minima"}}


# ---------------------------------------------------------------------------
# E8
# ---------------------------------------------------------------------------
def e8_cells():
    """Select E8's cells from M.A7_CELLS.

    Returns
    -------
    list of dict
        Design A at phi 1/4 and design C at n 250 and 500, and one
        design-B control cell (n 250, median placement).
    """
    def pick(design, phi=None, ns=(250, 500), placements=None):
        return [c for c in M.A7_CELLS
                if c["design"] == design and c["n"] in ns
                and (phi is None or c["phi"] == phi)
                and (placements is None or c["gamma0"] in placements)]
    return (pick("A", "1/4") + pick("C")
            + pick("B", "1/4", ns=(250,), placements=("median",)))


def run_e8(r: int = E8_R, c_values=E8_C_VALUES, progress: bool = True,
           cells: list[dict[str, Any]] | None = None,
           n_boot: int | None = None):
    """Run E8: coverage per cell at every bandwidth constant.

    Design B runs only at c = 2, as a control.

    Parameters
    ----------
    r : int, default E8_R
        Number of replications.
    c_values : tuple of float, default E8_C_VALUES
        Bandwidth constants.
    progress : bool, default True
        Print a line per cell.
    cells : list of dict or None, optional
        Cells to run; `e8_cells()` when None.
    n_boot : int or None, optional
        Bootstrap draws; M.B_BOOTSTRAP when None.

    Returns
    -------
    rows : list of dict
        One row per c, cell and zeta.
    extra : dict
        Manifest extras: R, c_values and the seed of every cell.
    """
    rows, seeds = [], {}
    for c_val in c_values:
        for cell in (cells if cells is not None else e8_cells()):
            if cell["design"] == "B" and c_val != 2.0:   # B is the control only
                continue
            seed = M.cell_seed(cell)
            res = M.run_cell(cell, seed=seed, r=r, c=c_val,
                             n_boot=n_boot or M.B_BOOTSTRAP)
            seeds["%s|%s|%s|%d|c=%s" % (cell["design"], cell["phi"],
                                        cell["gamma0"], cell["n"], c_val)] = seed
            for zi, z in enumerate(M.ZETAS):
                rows.append({
                    "design": cell["design"], "phi": cell["phi"] or "",
                    "gamma_0_position": cell["gamma0"], "n": cell["n"],
                    "c": c_val, "zeta": z,
                    "coverage": round(float(res["coverage"][zi]), 4),
                    "published": cell["cov"][zi],
                    "signed": round(float(res["coverage"][zi] - cell["cov"][zi]), 4),
                    "median_n_a3": round(res["median_n_a3"], 3),
                    "median_bandwidth_a": round(res["median_a"], 6),
                    "R": r, "R_valid": res["n_valid"], "seed": seed,
                })
            if progress:
                print("  E8 %s c=%.1f n=%d done" % (cell["design"], c_val,
                                                    cell["n"]), flush=True)
    return rows, {"R": r, "c_values": list(c_values), "cell_seeds": seeds,
                  "note": "B is a single control cell at c = 2 only"}


# ---------------------------------------------------------------------------
# E9
# ---------------------------------------------------------------------------
def run_e9_cell(cell, r, variant, law, c=H.ROT_C, n_boot=None, scale="kernel"):
    """Run one E9 arm with separate sample and multiplier generators.

    With a single stream the Rademacher and normal arms would diverge after
    the first draw, and the comparison would carry sampling noise unrelated
    to the multiplier; split, every arm sees the same samples.

    Parameters
    ----------
    cell : dict
        A7 simulation cell.
    r : int
        Number of replications.
    variant : str
        STEP 2 rule, "V0" or "V1".
    law : str
        Multiplier law, as in `draw_eta`.
    c : float, default H.ROT_C
        Bandwidth constant.
    n_boot : int or None, optional
        Bootstrap draws; M.B_BOOTSTRAP when None.
    scale : str, default "kernel"
        "kernel" (the committed E9) or "none".

    Returns
    -------
    dict
        Keys cov (coverage at each zeta), pin (mean pin share), F (median
        F*(0.90) at the grid point nearest gamma_0) and valid (replications
        used).

    Raises
    ------
    ValueError
        If `scale` is not "kernel" or "none".
    """
    if scale not in ("kernel", "none"):
        raise ValueError("run_e9_cell writes one arm; scale must be 'kernel' or 'none'")
    n_boot = n_boot or M.B_BOOTSTRAP
    n = cell["n"]
    rng_data = np.random.default_rng(M.cell_seed(cell))
    rng_eta = np.random.default_rng(M.cell_seed(cell) ^ 0x5EED)
    hits, valid, pins, Fnear = np.zeros(3, int), 0, [], []
    for _ in range(r):
        y, q, W, g0 = M.simulate(cell["design"], cell["phi"], cell["gamma0"],
                                 n, rng_data)
        st = _step1(y, q, W, c, need_xi=scale == "kernel")
        if st is None:
            continue
        s0 = float(M.sse_sweep(q, W, y[:, None], np.array([g0]))[0, 0])
        T = n * (s0 - st["sse_hat"]) / st["sse_hat"]
        if scale == "kernel":
            T = T / st["xi"]
        bg = M.bootstrap_grid(st["grid"])
        F, pin = _f_star(q, W, y, st["resid"], st["grid"], bg, st["a"],
                         n_boot, rng_eta, variant, law, st["coef_hat"],
                         scale=scale)
        pins.append(pin)
        Fnear.append(float(F[int(np.argmin(np.abs(bg - g0))), 0]))
        valid += 1
        for zi in range(3):
            hits[zi] += T <= float(np.interp(g0, bg, F[:, zi]))
    return {"cov": hits / max(valid, 1), "pin": float(np.mean(pins)),
            "F": float(np.median(Fnear)), "valid": valid}


def run_e9(r: int = E9_R, progress: bool = True,
           plan: list | None = None, n_boot: int | None = None):
    """Run E9: coverage per STEP 2 rule and multiplier law.

    Parameters
    ----------
    r : int, default E9_R
        Number of replications.
    progress : bool, default True
        Print a line per arm.
    plan : list or None, optional
        (design, cell, variant, law) arms; the default plan when None.
    n_boot : int or None, optional
        Bootstrap draws; M.B_BOOTSTRAP when None.

    Returns
    -------
    rows : list of dict
        One row per arm and zeta.
    extra : dict
        Manifest extras: R, variants, multipliers, cell seeds and the
        generator split.
    """
    def pick(design, phi=None):
        return [c for c in M.A7_CELLS if c["design"] == design
                and c["n"] in (250, 500) and (phi is None or c["phi"] == phi)]
    rows, seeds = [], {}
    plan = plan or ([("A", cell, v, law) for v in E9_VARIANTS for law in E9_LAWS
             for cell in pick("A", "1/4")]
            + [(d, cell, "V1", "rademacher")
               for d, ph in (("B", "1/4"), ("C", None)) for cell in pick(d, ph)])
    for design, cell, variant, law in plan:
        res = run_e9_cell(cell, r, variant, law, n_boot=n_boot)
        seeds["%s|%s|%d|%s|%s" % (design, cell["gamma0"], cell["n"], variant,
                                  law)] = M.cell_seed(cell)
        for zi, z in enumerate(M.ZETAS):
            rows.append({
                "design": design, "phi": cell["phi"] or "",
                "gamma_0_position": cell["gamma0"], "n": cell["n"],
                "step2_variant": variant, "multiplier": law, "zeta": z,
                "coverage": round(float(res["cov"][zi]), 4),
                "published": cell["cov"][zi],
                "signed": round(float(res["cov"][zi] - cell["cov"][zi]), 4),
                "pin_share": round(res["pin"], 4),
                "F_star_90": round(res["F"], 4),
                "R": r, "R_valid": res["valid"],
                "seed_data": M.cell_seed(cell),
                "seed_eta": M.cell_seed(cell) ^ 0x5EED,
            })
        if progress:
            print("  E9 %s %s/%s n=%d done" % (design, variant, law,
                                               cell["n"]), flush=True)
    return rows, {"R": r, "variants": list(E9_VARIANTS),
                  "multipliers": list(E9_LAWS), "cell_seeds": seeds,
                  "generator_split": (
                      "sample from cell_seed(cell), multipliers from "
                      "cell_seed(cell) ^ 0x5EED, so every arm sees the same "
                      "samples and only the STEP 2 rule and the multiplier "
                      "law differ")}


# ---------------------------------------------------------------------------
# artefacts
# ---------------------------------------------------------------------------
DIAGS = {
    "e7": (E7_CSV, run_e7, "grid resolution at production scale"),
    "e8": (E8_CSV, run_e8, "bandwidth constant"),
    "e9": (E9_CSV, run_e9, "STEP 2 variant and multiplier law"),
}


def write_artefact(name: str, rows, extra, base_dir: str, seconds: float) -> str:
    """Write one E-series CSV with LF endings and its manifest.

    Parameters
    ----------
    name : str
        Diagnostic key in DIAGS.
    rows : list of dict
        Table rows.
    extra : dict
        Manifest extras.
    base_dir : str
        Repository root.
    seconds : float
        Runtime to record.

    Returns
    -------
    str
        The CSV's sha256, which the manifest records.
    """
    import pandas as pd
    csv_name = DIAGS[name][0]
    rel = os.path.join(OUT_DIR, csv_name).replace(os.sep, "/")
    path = os.path.join(base_dir, OUT_DIR, csv_name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pd.DataFrame(rows).to_csv(path, index=False, lineterminator="\n")
    digest = core_io.sha256_file(path)
    man_rel = rel.replace(".csv", "_manifest.json")
    manifest = core_io.stage_manifest(
        analysis="SQ2 HLS diagnostics, %s (%s)" % (name.upper(), DIAGS[name][2]),
        script="src/sq2_hls_diagnostics.py",
        base_dir=base_dir,
        input_paths=[os.path.join(base_dir, "docs", core_io.HLS_ALGORITHM_DOC)],
        outputs=[rel, man_rel],
        runtime_seconds=seconds,
        git=core_io.git_state(base_dir),
        seed=None,
        extra={
            "diagnostic": name.upper(),
            "csv_sha256": digest,
            "B_bootstrap": M.B_BOOTSTRAP,
            "zetas": list(M.ZETAS),
            "trim_per_side": M.TRIM_PER_SIDE,
            "bandwidth_rule": "a = c * 2.344 * s_q * n^(-1/5)",
            "step2_generator": "V1 unless the row says otherwise",
            "a7_cell_checksum": M.A7_CHECKSUM,
            "re_materialise": "python src/sq2_hls_diagnostics.py --run " + name,
            **extra,
        },
    )
    core_io.write_manifest(os.path.join(base_dir, man_rel), manifest, base_dir)
    return digest


def validate(base_dir: str) -> int:
    """Compare each committed CSV's sha256 with its manifest.

    The function prints one line per artefact.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    int
        Number of artefacts missing or mismatched.
    """
    import json
    bad = 0
    for name, (csv_name, _fn, _what) in sorted(DIAGS.items()):
        csv_path = os.path.join(base_dir, OUT_DIR, csv_name)
        man_path = csv_path.replace(".csv", "_manifest.json")
        if not os.path.exists(csv_path) or not os.path.exists(man_path):
            print("  %-4s MISSING  %s" % (name.upper(), csv_name))
            bad += 1
            continue
        with open(man_path, encoding="utf-8") as fh:
            recorded = json.load(fh).get("csv_sha256", "")
        actual = core_io.sha256_file(csv_path)
        ok = actual == recorded
        bad += not ok
        print("  %-4s %-8s %s  %s" % (name.upper(), "OK" if ok else "MISMATCH",
                                      csv_name, actual[:16]))
        if not ok:
            print("        manifest records %s" % (recorded[:16] or "(nothing)"))
    return bad


# ---------------------------------------------------------------------------
# MC-U: the scale comparison (kernel and none on the same draws)
# ---------------------------------------------------------------------------
# Not in DIAGS: validate() checks the E series only. Hypothesis and decision
# rule were fixed before the run (docs/decisions_sq1.md, MC-U).
SC_CSV = "sq2_hls_mc_unscaled_coverage.csv"
SC_VERDICT_CSV = "sq2_hls_mc_unscaled_verdict.csv"
SC_MANIFEST = "sq2_hls_mc_unscaled_coverage_manifest.json"
#: The decision rule's band: +-3 percentage points.
SC_TOLERANCE = 0.03
#: The first SC_FIRST_N replications of a run on E7's seed and stream are E7's
#: replications, so their kernel coverage reproduces the committed E7.
SC_FIRST_N = 200
SC_COLUMNS = (
    "design", "phi", "gamma0_pos", "n", "grid", "B", "R", "R_valid",
    "R_dropped_xi", "seed", "nominal", "coverage_scaled", "coverage_unscaled",
    "hls_published", "diff_scaled", "diff_unscaled", "se_mc",
    "median_width_scaled", "median_width_unscaled", "seconds",
    "coverage_scaled_first200",
)
SC_VERDICT_COLUMNS = ("limb", "design", "level", "value", "threshold", "pass")


def _sc_cell(cid, design, phi, gamma0, n, r, grids, burn=()):
    """Build one MC-U plan cell.

    Parameters
    ----------
    cid : str
        Cell id.
    design : str
        Simulation design.
    phi : str or None
        Design parameter phi.
    gamma0 : str
        Placement of the true threshold.
    n : int
        Sample size.
    r : int
        Number of replications.
    grids : tuple of str
        Grids to evaluate.
    burn : tuple of str, default ()
        Grids whose multipliers are drawn and discarded.

    Returns
    -------
    dict
        The cell specification.
    """
    return {"id": cid, "design": design, "phi": phi, "gamma0": gamma0, "n": n,
            "R": r, "grids": tuple(grids), "burn": tuple(burn)}


#: The run plan, in run order. n = 500 takes the A.7 path (M.run_cell, the
#: HLS 10-point grid, which is E7's G0); n = 23,000 the E7 path. The
#: hypothesis cell C at n = 23,000 takes about 72 s per replication with G0
#: and G2 together, 8.0 h at R = 400, above the 7 h limit, so it runs as two
#: passes, G2 first; each burns the grids it does not run, so both follow
#: E7's stream draw for draw (SC_FIRST_N).
SC_PLAN: tuple[dict[str, Any], ...] = (
    _sc_cell("A500m", "A", "1/4", "median", 500, 1000, ("G0",)),
    _sc_cell("A500q", "A", "1/4", "3rd quartile", 500, 1000, ("G0",)),
    _sc_cell("B500m", "B", "1/4", "median", 500, 1000, ("G0",)),
    _sc_cell("B500q", "B", "1/4", "3rd quartile", 500, 1000, ("G0",)),
    _sc_cell("C500m", "C", None, "median", 500, 1000, ("G0",)),
    _sc_cell("C500q", "C", None, "3rd quartile", 500, 1000, ("G0",)),
    _sc_cell("C23000q-G2", "C", None, "3rd quartile", 23000, 400, ("G2",),
             burn=("G0", "G1")),
    _sc_cell("C23000q-G0", "C", None, "3rd quartile", 23000, 400, ("G0",),
             burn=("G1", "G2")),
    _sc_cell("A23000m", "A", "1/4", "median", 23000, 200, ("G2",)),
)


def _sc_key(c) -> tuple[str, str, str, str]:
    """Return a cell's identity as CSV strings.

    Parameters
    ----------
    c : dict
        Plan cell, A7 cell or CSV row (gamma0 or gamma0_pos).

    Returns
    -------
    tuple of str
        (design, phi, gamma0 position, n).
    """
    phi = c.get("phi", "")
    return (str(c["design"]), "" if phi is None else str(phi),
            str(c.get("gamma0", c.get("gamma0_pos"))), str(int(c["n"])))


def _sc_published(spec) -> list[float] | None:
    """Return the published HLS coverage of a plan cell.

    Parameters
    ----------
    spec : dict
        Plan cell.

    Returns
    -------
    list of float or None
        Coverage of the matching M.A7_CELLS entry; None when none matches.
    """
    for c in M.A7_CELLS:
        if _sc_key(c) == _sc_key(spec):
            return list(c["cov"])
    return None


def _sc_is_e7_stream(spec, n_boot, c) -> bool:
    """Check whether a run draws E7's stream.

    Parameters
    ----------
    spec : dict
        Plan cell.
    n_boot : int
        Bootstrap draws of the run.
    c : float
        Bandwidth constant of the run.

    Returns
    -------
    bool
        True for E7's cell and seed, B and c, with every E7 grid either run
        or burned.
    """
    return (_sc_key(spec) == _sc_key(E7_CELL) and n_boot == M.B_BOOTSTRAP
            and c == H.ROT_C
            and set(spec["grids"]) | set(spec["burn"]) == set(E7_GRID_ORDER))


def _sc_run_cell(spec, r, n_boot=None, c=H.ROT_C, progress=True):
    """Run one plan cell with both scale arms.

    Parameters
    ----------
    spec : dict
        Plan cell.
    r : int
        Number of replications.
    n_boot : int or None, optional
        Bootstrap draws; M.B_BOOTSTRAP when None.
    c : float, default H.ROT_C
        Bandwidth constant.
    progress : bool, default True
        Print progress.

    Returns
    -------
    rows : list of dict
        One row per grid and zeta in SC_COLUMNS layout.
    record : dict
        Run record for the manifest.
    """
    n_boot = n_boot or M.B_BOOTSTRAP
    cell = {k: spec[k] for k in ("design", "phi", "gamma0", "n")}
    seed = M.cell_seed(cell)
    t0 = time.perf_counter()
    per_grid: dict[str, dict[str, Any]] = {}
    first = None
    if int(spec["n"]) <= 500:
        res = M.run_cell(cell, seed=seed, r=r, n_boot=n_boot, progress=progress,
                         c=c, scale="both")
        valid, dropped = int(res["n_valid"]), int(res["n_dropped_xi"])
        per_grid["G0"] = {"kernel": list(res["coverage"]),
                          "none": list(res["coverage_unscaled"]),
                          "w_kernel": float("nan"), "w_none": float("nan")}
    else:
        hits = {g: {"kernel": np.zeros(3, int), "none": np.zeros(3, int)}
                for g in spec["grids"]}
        widths = {g: {"kernel": [], "none": []} for g in spec["grids"]}
        # the reproduction check concerns E7's G2 row, so only the G2 pass
        e7 = _sc_is_e7_stream(spec, n_boot, c) and "G2" in spec["grids"]
        hits_first, valid_first = np.zeros(3, int), 0
        valid = dropped = 0
        for i, rec in enumerate(_e7_replications(
                cell, r, c, n_boot, scale="both", grids=spec["grids"],
                burn=spec["burn"], progress=progress, label=spec["id"])):
            if rec is None:
                dropped += 1
                continue
            valid += 1
            for g in spec["grids"]:
                for arm in ("kernel", "none"):
                    hits[g][arm] += np.array(rec[g]["hits"][arm], dtype=int)
                    widths[g][arm].append(rec[g]["width"][arm])
            if e7 and i < SC_FIRST_N:
                valid_first += 1
                hits_first += np.array(rec["G2"]["hits"]["kernel"], dtype=int)
        for g in spec["grids"]:
            per_grid[g] = {
                arm: list(hits[g][arm] / valid) if valid else [float("nan")] * 3
                for arm in ("kernel", "none")}
            # the set width is reported for the production grid only
            prod = g == "G2"
            per_grid[g]["w_kernel"] = (float(np.median(widths[g]["kernel"]))
                                       if prod and valid else float("nan"))
            per_grid[g]["w_none"] = (float(np.median(widths[g]["none"]))
                                     if prod and valid else float("nan"))
        if e7 and r >= SC_FIRST_N and valid_first:
            first = list(hits_first / valid_first)
    seconds = time.perf_counter() - t0
    published = _sc_published(spec)
    rows = []
    for g in spec["grids"]:
        for zi, z in enumerate(M.ZETAS):
            ref = z if published is None else published[zi]
            cs, cu = per_grid[g]["kernel"][zi], per_grid[g]["none"][zi]
            rows.append({
                "design": spec["design"], "phi": spec["phi"] or "",
                "gamma0_pos": spec["gamma0"], "n": int(spec["n"]), "grid": g,
                "B": int(n_boot), "R": int(r), "R_valid": valid,
                "R_dropped_xi": dropped, "seed": seed, "nominal": z,
                "coverage_scaled": round(cs, 4),
                "coverage_unscaled": round(cu, 4),
                "hls_published": "" if published is None else published[zi],
                "diff_scaled": round(cs - ref, 4),
                "diff_unscaled": round(cu - ref, 4),
                "se_mc": (round(math.sqrt(z * (1 - z) / valid), 4) if valid
                          else float("nan")),
                "median_width_scaled": round(per_grid[g]["w_kernel"], 6),
                "median_width_unscaled": round(per_grid[g]["w_none"], 6),
                "seconds": round(seconds, 1),
                "coverage_scaled_first200": ("" if first is None or g != "G2"
                                             else round(first[zi], 4)),
            })
    record = {"seed": seed, "R": int(r), "R_valid": valid,
              "R_dropped_xi": dropped, "B": int(n_boot), "c": float(c),
              "grids": list(spec["grids"]), "burned_grids": list(spec["burn"]),
              "e7_stream": bool(first is not None),
              "seconds": round(seconds, 1)}
    return rows, record


def _sc_fmt(v) -> str:
    """Format a value for the MC-U CSV.

    Parameters
    ----------
    v : object
        Value to write.

    Returns
    -------
    str
        "" for None, "NaN" for a float NaN, else str(v).
    """
    if v is None:
        return ""
    if isinstance(v, float) and math.isnan(v):
        return "NaN"
    return str(v)


def _sc_float(v) -> float:
    """Read a CSV value as float.

    Parameters
    ----------
    v : object
        Value read back from the CSV.

    Returns
    -------
    float
        NaN for "" or None, else float(v).
    """
    return float("nan") if v in ("", None) else float(v)


def sc_verdict(rows, plan=SC_PLAN) -> list[dict[str, Any]]:
    """Apply the MC-U decision rule in code.

    Parameters
    ----------
    rows : list of dict
        Coverage rows in SC_COLUMNS layout.
    plan : tuple of dict, default SC_PLAN
        Plan whose n = 500 cells form the first two limbs.

    Returns
    -------
    list of dict
        Verdict rows in SC_VERDICT_COLUMNS layout.

    Notes
    -----
    The limbs::

        n500_mean_dev_unscaled  per design and level, the mean of
                                coverage_unscaled - published over the
                                design's n = 500 cells; pass if within
                                +-3 pp.
        n500_pointwise_excess   per design and level, the largest
                                |unscaled - published| - |scaled -
                                published| over those cells; pass if at
                                most 3 pp.
        n23000_kink_G2          the hypothesis cell (C, 3rd quartile,
                                n = 23,000, G2): coverage_unscaled -
                                nominal, within +-3 pp.
        decision_rule           pass only if every row above passes.

    A limb whose cells are not all in `rows` is not evaluated and is
    reported with value and pass blank.
    """
    eps = 1e-12        # coverages are k / R written to 4 decimals
    out: list[dict[str, Any]] = []
    by = {}
    for r in rows:
        by[(_sc_key({"design": r["design"], "phi": r["phi"],
                     "gamma0": r["gamma0_pos"], "n": r["n"]}),
            str(r["grid"]), float(r["nominal"]))] = r
    for d in ("A", "B", "C"):
        planned = [s for s in plan if s["design"] == d and int(s["n"]) == 500]
        if not planned:
            continue
        for z in M.ZETAS:
            got = [by.get((_sc_key(s), "G0", z)) for s in planned]
            if all(g is not None for g in got):
                dev = [_sc_float(g["coverage_unscaled"]) - _sc_float(g["hls_published"])
                       for g in got]
                exc = [abs(_sc_float(g["coverage_unscaled"]) - _sc_float(g["hls_published"]))
                       - abs(_sc_float(g["coverage_scaled"]) - _sc_float(g["hls_published"]))
                       for g in got]
                mean_dev, max_exc = float(np.mean(dev)), float(max(exc))
                rows_out = [("n500_mean_dev_unscaled", round(mean_dev, 4),
                             abs(mean_dev) <= SC_TOLERANCE + eps),
                            ("n500_pointwise_excess", round(max_exc, 4),
                             max_exc <= SC_TOLERANCE + eps)]
            else:
                rows_out = [("n500_mean_dev_unscaled", "", ""),
                            ("n500_pointwise_excess", "", "")]
            for limb, val, ok in rows_out:
                out.append({"limb": limb, "design": d, "level": z, "value": val,
                            "threshold": SC_TOLERANCE, "pass": ok})
    kink = {"design": "C", "phi": None, "gamma0": "3rd quartile", "n": 23000}
    for z in M.ZETAS:
        g = by.get((_sc_key(kink), "G2", z))
        if g is None:
            out.append({"limb": "n23000_kink_G2", "design": "C", "level": z,
                        "value": "", "threshold": SC_TOLERANCE, "pass": ""})
        else:
            v = _sc_float(g["coverage_unscaled"]) - z
            out.append({"limb": "n23000_kink_G2", "design": "C", "level": z,
                        "value": round(v, 4), "threshold": SC_TOLERANCE,
                        "pass": abs(v) <= SC_TOLERANCE + eps})
    passes = [r["pass"] for r in out]
    out.append({"limb": "decision_rule", "design": "", "level": "", "value": "",
                "threshold": "",
                "pass": "" if any(p == "" for p in passes) else all(passes)})
    return out


def _sc_write_csv(path, columns, rows) -> None:
    """Write rows to a CSV with LF endings in a fixed column order.

    Parameters
    ----------
    path : str
        Output file.
    columns : tuple of str
        Column order.
    rows : list of dict
        Rows; missing keys are written blank.
    """
    import csv
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(columns), lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: _sc_fmt(r.get(k)) for k in columns})


def sc_write(out_dir, new_rows, records, base_dir, plan=SC_PLAN,
             runtime_seconds=0.0) -> dict[str, str]:
    """Merge a cell's rows, recompute the verdict and rewrite the files.

    The function runs after every cell, so a run stopped at any point
    keeps the cells it finished. The files have LF endings, so the
    recorded sha256 is of the bytes the repository holds.

    Parameters
    ----------
    out_dir : str
        Directory of the coverage CSV, verdict CSV and manifest.
    new_rows : list of dict
        The cell's rows; they replace earlier rows of the same cell and
        grid.
    records : dict
        {cell id: run record}, merged into the manifest's cells.
    base_dir : str
        Repository root.
    plan : tuple of dict, default SC_PLAN
        MC-U plan, which fixes the row order.
    runtime_seconds : float, default 0.0
        Runtime to record.

    Returns
    -------
    dict
        Keys csv_sha256 and verdict_sha256.
    """
    import csv
    import json
    os.makedirs(out_dir, exist_ok=True)
    csv_path = os.path.join(out_dir, SC_CSV)
    ver_path = os.path.join(out_dir, SC_VERDICT_CSV)
    man_path = os.path.join(out_dir, SC_MANIFEST)
    old = []
    if os.path.exists(csv_path):
        with open(csv_path, encoding="utf-8", newline="") as fh:
            old = list(csv.DictReader(fh))
    def key(r):
        # a cell's identity plus the grid: the two passes of one cell write
        # disjoint grids and must not replace each other's rows
        return _sc_key({"design": r["design"], "phi": r["phi"],
                        "gamma0": r["gamma0_pos"], "n": r["n"]}) + (str(r["grid"]),)
    fresh = {key(r) for r in new_rows}
    rows = [r for r in old if key(r) not in fresh] + list(new_rows)
    order = {_sc_key(s): i for i, s in enumerate(plan)}
    rows.sort(key=lambda r: (order.get(key(r)[:4], len(order)), str(r["grid"]),
                             float(r["nominal"])))
    _sc_write_csv(csv_path, SC_COLUMNS, rows)
    _sc_write_csv(ver_path, SC_VERDICT_COLUMNS, sc_verdict(rows, plan))

    cells: dict[str, Any] = {}
    if os.path.exists(man_path):
        with open(man_path, encoding="utf-8") as fh:
            cells = json.load(fh).get("cells", {})
    git = core_io.git_state(base_dir)
    for cid, rec in records.items():
        cells[cid] = {**rec, "commit": git.get("commit"),
                      "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    rel = lambda p: core_io.project_relative(p, base_dir)   # noqa: E731
    digests = {"csv_sha256": core_io.sha256_file(csv_path),
               "verdict_sha256": core_io.sha256_file(ver_path)}
    manifest = core_io.stage_manifest(
        analysis=("SQ2 HLS diagnostics, MC-U: grid bootstrap coverage with the "
                  "kernel scale (A.4) and without it, on the same draws"),
        script="src/sq2_hls_diagnostics.py",
        base_dir=base_dir,
        input_paths=[os.path.join(base_dir, "docs", core_io.HLS_ALGORITHM_DOC)],
        outputs=[rel(csv_path), rel(ver_path), rel(man_path)],
        runtime_seconds=runtime_seconds,
        git=git,
        seed=None,
        extra={
            "diagnostic": "MC-U",
            **digests,
            "zetas": list(M.ZETAS),
            "trim_per_side": M.TRIM_PER_SIDE,
            "bandwidth_rule": "a = c * 2.344 * s_q * n^(-1/5), c = %.1f" % H.ROT_C,
            "step2_generator": "V1, eta ~ N(0,1)",
            "a7_cell_checksum": M.A7_CHECKSUM,
            "arms": {"scaled": "xi_hat^-1 QLR_n vs quantiles of xi_hat*^-1 QLR* (A.4)",
                     "unscaled": "QLR_n vs quantiles of the raw QLR*"},
            "pairing": ("both arms on the same samples and the same multipliers; "
                        "a degenerate sample xi_hat drops the replication for "
                        "both (R_dropped_xi)"),
            "grids": {"G0": "10 equidistant (HLS convention)",
                      "G2": "A.6 production grid (E7's G2)",
                      "burned": ("a burned grid's multipliers are drawn and "
                                 "discarded, so the stream is E7's")},
            "first200_rule": (
                "coverage_scaled_first200 is the kernel arm over the first %d "
                "replications, filled only for a run on E7's cell, seed, B, c and "
                "full grid stream; it reproduces the committed E7 G2 row"
                % SC_FIRST_N),
            "tolerance": SC_TOLERANCE,
            "cells": cells,
            "re_materialise": "python src/sq2_hls_diagnostics.py --scale-comparison",
        },
    )
    core_io.write_manifest(man_path, manifest, base_dir)
    return digests


def scale_comparison_main(argv, base_dir, plan=SC_PLAN, n_boot=None) -> None:
    """Run the MC-U scaled-versus-unscaled comparison.

    Each selected plan cell runs with both arms and is written when it
    finishes (`sc_write`).

    Parameters
    ----------
    argv : list of str
        Flags: [--cells ID,ID] [--r N] [--out-dir DIR].
    base_dir : str
        Repository root.
    plan : tuple of dict, default SC_PLAN
        Plan cells.
    n_boot : int or None, optional
        Bootstrap draws; M.B_BOOTSTRAP when None.

    Raises
    ------
    SystemExit
        If a cell id is not in the plan.
    """
    ids = ([t.strip() for t in argv[argv.index("--cells") + 1].split(",") if t.strip()]
           if "--cells" in argv else [s["id"] for s in plan])
    known = [s["id"] for s in plan]
    bad = [i for i in ids if i not in known]
    if bad:
        raise SystemExit("unknown cell(s) %s; the plan's cells are %s"
                         % (", ".join(bad), ", ".join(known)))
    r_override = int(argv[argv.index("--r") + 1]) if "--r" in argv else None
    out_dir = (argv[argv.index("--out-dir") + 1] if "--out-dir" in argv
               else os.path.join(base_dir, OUT_DIR))
    for spec in [s for s in plan if s["id"] in ids]:
        r = r_override or spec["R"]
        print("MC-U %s: %s phi=%s %s n=%d  R=%d  grids %s%s"
              % (spec["id"], spec["design"], spec["phi"], spec["gamma0"],
                 spec["n"], r, "+".join(spec["grids"]),
                 ("  (burns %s)" % "+".join(spec["burn"])) if spec["burn"] else ""),
              flush=True)
        rows, record = _sc_run_cell(spec, r, n_boot=n_boot)
        sc_write(out_dir, rows, {spec["id"]: record}, base_dir, plan,
                 runtime_seconds=record["seconds"])
        for row in rows:
            print("  %s zeta=%.2f  scaled %.4f  unscaled %.4f  ref %s  first200 %s"
                  % (row["grid"], row["nominal"], row["coverage_scaled"],
                     row["coverage_unscaled"], row["hls_published"] or "nominal",
                     row["coverage_scaled_first200"] or "-"), flush=True)
        print("  R_valid %d  dropped(xi) %d  %.1f min  -> %s"
              % (record["R_valid"], record["R_dropped_xi"], record["seconds"] / 60,
                 os.path.join(out_dir, SC_CSV)), flush=True)


def main(argv: list[str] | None = None) -> None:
    """Validate, re-run or compare the diagnostics from the command line.

    Without --run the function validates the committed E-series artefacts
    and exits 1 on a failure; --run e7|e8|e9|all [--r N] recomputes and
    rewrites them; --scale-comparison runs MC-U.

    Parameters
    ----------
    argv : list of str or None, optional
        Arguments; sys.argv[1:] when None.

    Raises
    ------
    SystemExit
        If a diagnostic name is unknown.
    """
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    argv = list(sys.argv[1:] if argv is None else argv)
    base_dir = os.path.dirname(_HERE)
    if "--scale-comparison" in argv:
        scale_comparison_main(argv, base_dir)
        return
    which = (argv[argv.index("--run") + 1].lower()
             if "--run" in argv else None)
    r_override = int(argv[argv.index("--r") + 1]) if "--r" in argv else None

    if which is None:
        print("validating committed E-series artefacts (no computation)")
        bad = validate(base_dir)
        print("%d artefact(s) failed validation" % bad)
        sys.exit(1 if bad else 0)

    names = sorted(DIAGS) if which == "all" else [which]
    for name in names:
        if name not in DIAGS:
            raise SystemExit("unknown diagnostic %r; expected one of %s, or all"
                             % (name, ", ".join(sorted(DIAGS))))
    for name in names:
        print("running %s (%s)" % (name.upper(), DIAGS[name][2]))
        t0 = time.perf_counter()
        fn = DIAGS[name][1]
        rows, extra = fn(r_override) if r_override else fn()
        digest = write_artefact(name, rows, extra, base_dir,
                                time.perf_counter() - t0)
        print("  wrote %s  sha256 %s" % (DIAGS[name][0], digest[:16]))


if __name__ == "__main__":
    main()
