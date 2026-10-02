"""sq2_hls_diagnostics.py - E7 / E8 / E9: the evidence behind the HLS method decisions

PURPOSE   A ONE-OFF DIAGNOSTIC, NOT A PIPELINE STAGE: no stage number, no
          pipeline module imports it (tests/test_sq2_hls_diagnostics.py does),
          and nothing downstream reads what it writes. ARCHIVED METHOD EVIDENCE
          (CL-1 B3, 2026-09-16): the dated A.3, A.5, A.6, A.7 and A.10
          paragraphs of docs/sq2_hls_grid_bootstrap_algorithm.md cite E7, E8 and
          E9 by name as the evidence for the author decisions of 2026-08-21 and
          2026-08-22, and evidence a thesis cites must be reproducible by
          someone other than its author.
            E7  grid resolution at production scale. Setting C, n ~ 23,000,
                c = 1, R = 200: the HLS 10-point equidistant bootstrap grid,
                that grid plus gamma_hat, and the A.6 production grid, all on
                the SAME replications. Coverage against nominal and the median
                width of the 95 % set in bootstrap-grid spacings. -> author
                decision 2 of 2026-08-22 (A.6).
            E8  bandwidth constant. R = 1,000, gated sizes, c in {1.5, 2}
                against the c = 1 column of the D-run. -> the bandwidth
                clearance in A.7.
            E9  STEP 2 variant and multiplier law. R = 1,000: setting A over
                {V0, V1} x {N(0,1), Rademacher}, settings B and C under V1 with
                Rademacher. -> the STEP 2 / multiplier clearance in A.7.
INPUTS    sq2_hls and sq2_hls_mc (imported, never modified); simulated data
OUTPUTS   output/tables/sq2/diagnostics/hls_mc/e7_grid_resolution.csv,
            e8_bandwidth_constant.csv, e9_step2_multiplier.csv, each with a
            manifest recording its seeds and complete configuration
RUN       python src/sq2_hls_diagnostics.py            # validate committed CSVs
          python src/sq2_hls_diagnostics.py --run e8   # re-materialise one
          python src/sq2_hls_diagnostics.py --run all  # re-materialise all three
          DEFAULT INVOCATION VALIDATES, IT DOES NOT COMPUTE: re-running costs
          about seven hours. Validation recomputes the sha256 of each committed
          CSV against its manifest, so a silently edited artefact is caught; it
          does NOT re-derive the numbers - only --run does.
CONTENTS  shared helpers   sha256_of
          E7               e7_grids
          E8               e8_cells
          E9               run_e9_cell
          artefacts        DIAGS
CONTRACT  READ-ONLY with respect to the pipeline: nothing under data/ or the
          rest of output/ is touched. The committed CSVs are transcriptions of
          the runs of 2026-08-22 whose console output is quoted in the Part D
          report; --run regenerates them from the same seeds, so the author can
          re-materialise on Euler before submission (parked item D9).
REGISTER  A.3, A.5, A.6, A.7, A.10; CL-1 B3; D9 (parked)
"""
from __future__ import annotations

import hashlib
import os
import sys
import time
from typing import Any

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import core_io                     # noqa: E402
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
import sq2_hls as H                # noqa: E402
import sq2_hls_mc as M             # noqa: E402

OUT_DIR = os.path.join("output", "tables", "sq2", "diagnostics", "hls_mc")

#: One entry per diagnostic: the artefact, and the configuration the manifest
#: must carry so the run can be re-materialised without reading this file.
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
def sha256_of(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def draw_eta(rng: np.random.Generator, n: int, b: int, law: str) -> np.ndarray:
    """A.5 STEP 2 admits any mean-0, variance-1, finite-4th-moment law.

    Rademacher has fourth moment 1 against the normal's 3, so the pair isolates
    the kurtosis of the multiplier and nothing else.
    """
    if law == "normal":
        return rng.standard_normal((n, b))
    if law == "rademacher":
        return rng.integers(0, 2, size=(n, b)).astype(float) * 2.0 - 1.0
    raise ValueError("unknown multiplier law %r" % (law,))


def _f_star(q, W, y, resid, grid, bgrid, a, n_boot, rng, variant, law,
            coef_hat):
    """F*(s | gamma_j) at every bootstrap grid point, plus the pin share."""
    n = q.size
    F = np.empty((bgrid.size, len(M.ZETAS)))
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
        xs = M._xi_star_by_group(q, W, Ys, grid, ist, a)
        ok = np.isfinite(xs) & (xs > 0) & np.isfinite(ql)
        F[jb, :] = (np.quantile(ql[ok] / xs[ok], M.ZETAS) if ok.sum() > 1
                    else np.inf)
        pins.append(float(np.mean(ist == int(np.argmin(np.abs(grid - gj))))))
    return F, float(np.mean(pins))


def _step1(y, q, W, c):
    """LSE, bandwidth and scale for one sample; None if xi_hat is degenerate."""
    grid = M.estimation_grid(q)
    sse = M.sse_sweep(q, W, y[:, None], grid)[:, 0]
    ih = int(np.argmin(sse))
    gh, sh = float(grid[ih]), float(sse[ih])
    coef_hat, dh, resid, _ = M._fit_full(q, W, y, gh)
    a = H.rot_bandwidth(q, c)
    xi = H.xi_hat(q, W, dh, resid, float(np.mean(resid ** 2)), gh, a)
    if not xi["ok"]:
        return None
    return {"grid": grid, "sse": sse, "gamma_hat": gh, "sse_hat": sh,
            "coef_hat": coef_hat, "resid": resid, "a": a,
            "xi": float(xi["xi_hat"])}


# ---------------------------------------------------------------------------
# E7
# ---------------------------------------------------------------------------
def e7_grids(q, grid, sse_seq, gamma_hat, y, W, g_ref=E7_G_REF):
    """G0 (HLS 10 equidistant), G1 (G0 + gamma_hat), G2 (the A.6 grid)."""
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


def run_e7(r: int = E7_R, c: float = H.ROT_C, progress: bool = True,
           cell: "dict[str, Any] | None" = None,
           n_boot: "int | None" = None):
    # `cell` and `n_boot` exist so the suite can exercise this path in
    # seconds. The committed artefact is always E7_CELL at B_BOOTSTRAP.
    cell = cell or E7_CELL
    n_boot = n_boot or M.B_BOOTSTRAP
    rng = np.random.default_rng(M.cell_seed(cell))
    n = cell["n"]
    acc = {k: {"hits": np.zeros(3, int), "w": [], "wu": [], "sp": [], "G": []}
           for k in ("G0", "G1", "G2")}
    valid, t0 = 0, time.perf_counter()
    for i in range(r):
        y, q, W, g0 = M.simulate(cell["design"], cell["phi"],
                                 cell["gamma0"], n, rng)
        st = _step1(y, q, W, c)
        if st is None:
            continue
        grid, sse = st["grid"], st["sse"]
        qlr_curve = n * (sse - st["sse_hat"]) / st["sse_hat"] / st["xi"]
        s0 = float(M.sse_sweep(q, W, y[:, None], np.array([g0]))[0, 0])
        T = n * (s0 - st["sse_hat"]) / st["sse_hat"] / st["xi"]
        step = float(np.mean(np.diff(grid)))
        for name, bg in e7_grids(q, grid, sse, st["gamma_hat"], y, W).items():
            F, _ = _f_star(q, W, y, st["resid"], grid, bg, st["a"],
                           n_boot, rng, "V1", "normal", st["coef_hat"])
            for zi in range(3):
                acc[name]["hits"][zi] += T <= float(np.interp(g0, bg, F[:, zi]))
            width = float((qlr_curve <= np.interp(grid, bg, F[:, 1])).sum()) * step
            sp = float(np.mean(np.diff(bg)))
            acc[name]["w"].append(width)
            acc[name]["sp"].append(sp)
            acc[name]["wu"].append(width / sp if sp > 0 else np.nan)
            acc[name]["G"].append(int(bg.size))
        valid += 1
        if progress and (i + 1) % 10 == 0:
            print("  E7 %d/%d  %.1f min"
                  % (i + 1, r, (time.perf_counter() - t0) / 60), flush=True)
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
    def pick(design, phi=None, ns=(250, 500), placements=None):
        return [c for c in M.A7_CELLS
                if c["design"] == design and c["n"] in ns
                and (phi is None or c["phi"] == phi)
                and (placements is None or c["gamma0"] in placements)]
    return (pick("A", "1/4") + pick("C")
            + pick("B", "1/4", ns=(250,), placements=("median",)))


def run_e8(r: int = E8_R, c_values=E8_C_VALUES, progress: bool = True,
           cells: "list[dict[str, Any]] | None" = None,
           n_boot: "int | None" = None):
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
def run_e9_cell(cell, r, variant, law, c=H.ROT_C, n_boot=None):
    """TWO GENERATORS: the sample from one, the multipliers from the other.

    With a single stream the Rademacher and normal arms diverge after the first
    draw and the comparison carries sampling noise unrelated to the multiplier.
    Split, every arm sees the identical sequence of samples.
    """
    n_boot = n_boot or M.B_BOOTSTRAP
    n = cell["n"]
    rng_data = np.random.default_rng(M.cell_seed(cell))
    rng_eta = np.random.default_rng(M.cell_seed(cell) ^ 0x5EED)
    hits, valid, pins, Fnear = np.zeros(3, int), 0, [], []
    for _ in range(r):
        y, q, W, g0 = M.simulate(cell["design"], cell["phi"], cell["gamma0"],
                                 n, rng_data)
        st = _step1(y, q, W, c)
        if st is None:
            continue
        s0 = float(M.sse_sweep(q, W, y[:, None], np.array([g0]))[0, 0])
        T = n * (s0 - st["sse_hat"]) / st["sse_hat"] / st["xi"]
        bg = M.bootstrap_grid(st["grid"])
        F, pin = _f_star(q, W, y, st["resid"], st["grid"], bg, st["a"],
                         n_boot, rng_eta, variant, law, st["coef_hat"])
        pins.append(pin)
        Fnear.append(float(F[int(np.argmin(np.abs(bg - g0))), 0]))
        valid += 1
        for zi in range(3):
            hits[zi] += T <= float(np.interp(g0, bg, F[:, zi]))
    return {"cov": hits / max(valid, 1), "pin": float(np.mean(pins)),
            "F": float(np.median(Fnear)), "valid": valid}


def run_e9(r: int = E9_R, progress: bool = True,
           plan: "list | None" = None, n_boot: "int | None" = None):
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
    import pandas as pd
    csv_name = DIAGS[name][0]
    rel = os.path.join(OUT_DIR, csv_name).replace(os.sep, "/")
    path = os.path.join(base_dir, OUT_DIR, csv_name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pd.DataFrame(rows).to_csv(path, index=False)
    digest = sha256_of(path)
    man_rel = rel.replace(".csv", "_manifest.json")
    manifest = core_io.stage_manifest(
        analysis="SQ2 HLS diagnostics, %s (%s)" % (name.upper(), DIAGS[name][2]),
        script="src/sq2_hls_diagnostics.py",
        base_dir=base_dir,
        input_paths=[os.path.join(base_dir, "docs",
                                  "sq2_hls_grid_bootstrap_algorithm.md")],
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
    """Recompute each committed CSV's sha256 and compare with its manifest."""
    import json
    bad = 0
    for name, (csv_name, _fn, what) in sorted(DIAGS.items()):
        csv_path = os.path.join(base_dir, OUT_DIR, csv_name)
        man_path = csv_path.replace(".csv", "_manifest.json")
        if not os.path.exists(csv_path) or not os.path.exists(man_path):
            print("  %-4s MISSING  %s" % (name.upper(), csv_name))
            bad += 1
            continue
        with open(man_path, encoding="utf-8") as fh:
            recorded = json.load(fh).get("csv_sha256", "")
        actual = sha256_of(csv_path)
        ok = actual == recorded
        bad += not ok
        print("  %-4s %-8s %s  %s" % (name.upper(), "OK" if ok else "MISMATCH",
                                      csv_name, actual[:16]))
        if not ok:
            print("        manifest records %s" % (recorded[:16] or "(nothing)"))
    return bad


def main(argv: "list[str] | None" = None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    base_dir = os.path.dirname(_HERE)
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
