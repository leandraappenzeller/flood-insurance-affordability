"""10d_SQ2_regime_coefficients.py - what differs across the regimes at tau_hat

PURPOSE   Hansen's sup-LM existence test is computed on the FULLY SWITCHING
          model, in which EVERY coefficient may differ across the two regimes,
          so it rejects the no-threshold null when ANY of them does - including
          a censoring-control coefficient that has nothing to do with the burden
          response. For the two thesis primaries introduced by D-E,
              CDI / FIAR / censoring_controls   existence p = 0.0005
              DII / FIAR / censoring_controls   existence p = 0.0005
          the p-value alone does NOT establish that the FIAR relationship
          changes at tau_hat. This stage decomposes the fitted model coefficient
          by coefficient, with a joint Wald test per block (the FIAR pair, the
          controls), so a reader can see which it is.
          IT IS NOT AN EXISTENCE TEST. Every quantity is computed AT the
          already-estimated tau_hat, which was selected on the same data by
          minimising SSE over a grid, so the Wald statistics are POST-SELECTION
          (their nominal chi-squared ignores the search; under the no-threshold
          null tau_hat is not identified - Hansen 1996, p. 415). The existence question
          is answered once, by Stage 1 of 10_SQ2_threshold.py. What these
          numbers support is a DESCRIPTIVE decomposition; the caveat
          (POST_SELECTION_CAVEAT) is written into every row of both outputs.
INPUTS    data/processed/nfip_sfh_analysis.parquet  <- 03
          data/processed/tract_units_<year>_<year>.parquet  <- 07b
          data/processed/unit_panel_<year>_<year>.parquet  <- 07b
          output/tables/sq2/primary/threshold_h3_summary.csv  <- 10_SQ2_threshold
            the summary gives the twelve cells and their tau_hat (READ, never re-estimated); the
            panel is rebuilt through 10's builders; the two unit files, read through 10's
            build_base_panel, are recorded from the D4.8 run on (D4.6-2)
OUTPUTS   output/tables/sq2/primary/sq2_regime_coefficients_manifest.json
          output/tables/sq2/primary/threshold_h3_control_means.csv
          output/tables/sq2/primary/threshold_h3_regime_coefficients.csv
            regime_coefficients: one row per (cell, coefficient) plus one Wald row per cell;
            control_means: per-control regime means (what a controlled regime-fit figure would
            need)
            log output/logs/sq2_regime_coefficients.log
RUN       python src/10d_SQ2_regime_coefficients.py [--allow-dirty]; after 10.
CONTENTS  1 IMPORTS AND CONFIGURATION    ANALYSIS_NAME
          2 ONE CELL                     _coefficient_rows
          3 REPORTING                    _print_report
          4 MAIN                         main
CONTRACT  NOTHING IS RE-IMPLEMENTED: the sample, design matrix, OLS fit and HC0
          covariance come from 10_SQ2_threshold.py's own functions
          (build_base_panel, assemble_outcomes, build_controls,
          prepare_cell_sample, controls_for, fit_regime_ols, hc0_vcov); a second
          copy would be a second definition of what was estimated. No bootstrap,
          no grid search, no re-estimation of tau. test_sq2_regime_coefficients
          parses this file's AST.
REGISTER  D-E
"""

# #####################################################################
# 1  IMPORTS AND CONFIGURATION
# #####################################################################

from __future__ import annotations

import argparse
import os
import sys
import time
from typing import Any

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(BASE_DIR, "src"))

import core_io  # noqa: E402

# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

ANALYSIS_NAME: str = "SQ2 H3 per-coefficient regime decomposition at tau_hat"

SUMMARY_FILENAME = core_io.THRESHOLD_H3_SUMMARY_TABLE
COEF_FILENAME = "threshold_h3_regime_coefficients.csv"
MEANS_FILENAME = "threshold_h3_control_means.csv"
MANIFEST_FILENAME = "sq2_regime_coefficients_manifest.json"
LOG_PATH: str = os.path.join("output", "logs", "sq2_regime_coefficients.log")

# The caveat, written once and carried on EVERY row of both outputs. A reader who
# opens the CSV without the docstring must still meet it.
POST_SELECTION_CAVEAT: str = (
    "conditional on estimated tau_hat; post-selection; NOT an existence test "
    "(Hansen 1996, p. 415, nuisance-parameter problem); descriptive decomposition "
    "only")

# #####################################################################
# 2  ONE CELL
# #####################################################################

def _coefficient_rows(tr, row: pd.Series, df: pd.DataFrame) -> tuple[list, list, dict]:
    """Decompose one summary cell. Returns (coef_rows, mean_rows, wald_row)."""
    outcome = str(row["outcome"])
    q_col = str(row["threshold_variable_column"])
    spec = str(row["specification"])
    tau = float(row["tau_hat"])
    controls: list[str] = tr.controls_for(outcome, spec)

    # THE SAMPLE AND THE DESIGN COME FROM 10, NOT FROM HERE.
    sub, _meta = tr.prepare_cell_sample(df, outcome, q_col, controls)
    y = sub[outcome].to_numpy(dtype=float)
    q = sub[q_col].to_numpy(dtype=float)
    X = (sub[controls].to_numpy(dtype=float) if controls
         else np.empty((len(sub), 0), dtype=float))
    x_names: list[str] | None = controls or None

    fit = tr.fit_regime_ols(y, q, X, tau, x_names)
    vcov = tr.hc0_vcov(fit["Z"], fit["resid"])
    names, coef = fit["names"], fit["coef"]
    below = q <= tau
    n_below, n_above = int(below.sum()), int((~below).sum())

    if len(sub) != int(row["n_tracts"]):
        raise AssertionError(
            f"{outcome}/{spec}/{q_col}: rebuilt sample has {len(sub):,} tracts, "
            f"the summary says {int(row['n_tracts']):,}. The decomposition would "
            f"describe a different fit from the one that was reported.")

    key = {
        "threshold_variable": row["threshold_variable"],
        "outcome": outcome,
        "specification": spec,
        "primary_specification": bool(row["primary_specification"]),
        "is_thesis_primary_cell": bool(row["is_thesis_primary_cell"]),
        "tau_hat": tau,
        "n_below": n_below,
        "n_above": n_above,
    }

    def _pair(name_lo: str, name_hi: str, label: str,
              mean_lo: float, mean_hi: float) -> dict[str, Any]:
        """One coefficient's below/above pair and the HC0 test of the difference.

        Var(a - b) = V[a,a] + V[b,b] - 2 V[a,b] -- the same two-coefficient
        contrast regime_relationship() uses for delta_beta, so the beta row here
        must reproduce that column exactly (tests/test_sq2_regime_coefficients.py
        asserts abs diff 0).
        """
        i, j = names.index(name_lo), names.index(name_hi)
        lo, hi = float(coef[i]), float(coef[j])
        var = float(vcov[j, j] + vcov[i, i] - 2 * vcov[i, j])
        se = float(np.sqrt(max(var, 0.0)))
        diff = hi - lo
        z = diff / se if se > 0 else np.nan
        # TWO-SIDED here, deliberately: this is a decomposition, not the
        # directional H3 test. Stage 4A's one-sided p stays where it is.
        p = float(2.0 * stats.norm.sf(abs(z))) if np.isfinite(z) else np.nan
        return {**key, "coefficient": label,
                "estimate_below": lo, "estimate_above": hi,
                "difference": diff, "difference_se_hc0": se,
                "difference_z": float(z) if np.isfinite(z) else np.nan,
                "difference_p_two_sided": p,
                "mean_below": mean_lo, "mean_above": mean_hi,
                "caveat": POST_SELECTION_CAVEAT}

    coef_rows: list[dict[str, Any]] = []
    # alpha: the regressor is the constant, so "mean" is the regime SIZE, which
    # is the only informative count for an intercept.
    coef_rows.append(_pair("alpha1", "alpha2", "alpha",
                           float(n_below), float(n_above)))
    coef_rows.append(_pair("beta1", "beta2", "beta",
                           float(np.mean(q[below])) if n_below else np.nan,
                           float(np.mean(q[~below])) if n_above else np.nan))

    mean_rows: list[dict[str, Any]] = []
    for k, c in enumerate(controls):
        xk = X[:, k]
        mb = float(np.mean(xk[below])) if n_below else np.nan
        ma = float(np.mean(xk[~below])) if n_above else np.nan
        coef_rows.append(_pair(f"{c}_1", f"{c}_2", c, mb, ma))
        mean_rows.append({**{kk: key[kk] for kk in
                             ("threshold_variable", "outcome", "specification",
                              "primary_specification", "tau_hat")},
                          "control": c,
                          "x_bar_below": mb, "x_bar_above": ma,
                          "x_bar_pooled": float(np.mean(xk)),
                          "n_below": n_below, "n_above": n_above,
                          "caveat": POST_SELECTION_CAVEAT})

    # --- the two joint Wald tests -----------------------------------------
    def _wald(pairs: list[tuple[str, str]]) -> tuple[float, int, float]:
        """Joint HC0 Wald test that every named pair is equal across regimes.

        R theta = 0 with one row per pair; W = (R b)' (R V R')^-1 (R b) ~ chi2(df)
        under the null AND under the caveat above -- the distribution ignores that
        tau_hat was chosen on this data.
        """
        if not pairs:
            return (np.nan, 0, np.nan)
        R = np.zeros((len(pairs), len(names)), dtype=float)
        for r, (lo, hi) in enumerate(pairs):
            R[r, names.index(lo)] = -1.0
            R[r, names.index(hi)] = 1.0
        Rb = R @ coef
        RVR = R @ vcov @ R.T
        try:
            w = float(Rb @ np.linalg.solve(RVR, Rb))
        except np.linalg.LinAlgError:
            return (np.nan, len(pairs), np.nan)
        return (w, len(pairs), float(stats.chi2.sf(w, len(pairs))))

    w_fiar, df_fiar, p_fiar = _wald([("alpha1", "alpha2"), ("beta1", "beta2")])
    w_ctl, df_ctl, p_ctl = _wald([(f"{c}_1", f"{c}_2") for c in controls])
    wald_row = {**key,
                "control_cols": "+".join(controls) if controls else "(none)",
                "n_controls": len(controls),
                "wald_fiar_pair_stat": w_fiar,
                "wald_fiar_pair_df": df_fiar,
                "wald_fiar_pair_p": p_fiar,
                "wald_controls_stat": w_ctl,
                "wald_controls_df": df_ctl,
                "wald_controls_p": p_ctl,
                "caveat": POST_SELECTION_CAVEAT}
    return coef_rows, mean_rows, wald_row


# #####################################################################
# 3  REPORTING
# #####################################################################

def _print_report(out: pd.DataFrame) -> None:
    """Console report. Reporting only -- reads what was just computed."""
    w = out[out["row_kind"] == "joint_wald"]
    print(f"\n{'=' * 96}")
    print("JOINT WALD TESTS AT tau_hat -- which block differs across the regimes?")
    print(f"{'=' * 96}")
    print(f"  {'cand':<8}{'outc':<5}{'specification':<19}{'FIAR W':>10}{'df':>3}"
          f"{'p':>10}   {'ctrl W':>10}{'df':>3}{'p':>10}  primary?")
    print("  " + "-" * 92)
    for _, r in w.iterrows():
        def f(v, fmt="{:.4f}"):
            return fmt.format(v) if np.isfinite(v) else "n/a"
        star = " *" if r["is_thesis_primary_cell"] else "  "
        print(f"{star}{r['threshold_variable']:<8}{r['outcome']:<5}"
              f"{r['specification']:<19}{f(r['wald_fiar_pair_stat'], '{:.2f}'):>10}"
              f"{int(r['wald_fiar_pair_df']):>3}{f(r['wald_fiar_pair_p'], '{:.2e}'):>10}   "
              f"{f(r['wald_controls_stat'], '{:.2f}'):>10}"
              f"{int(r['wald_controls_df']):>3}{f(r['wald_controls_p'], '{:.2e}'):>10}"
              f"  {'YES' if r['is_thesis_primary_cell'] else ''}")
    print("  " + "-" * 92)
    print(f"  {POST_SELECTION_CAVEAT}")


# #####################################################################
# 4  MAIN
# #####################################################################

def manifest_read_paths(tr: Any, summary_path: str, nfip_path: str) -> list[str]:
    """The files this stage reads, as its manifest records them (those that
    exist): 10's summary, the NFIP analysis file and - D4.8 (D4.6-2) - 07b's two
    unit files, which the panel rebuilt through 10's build_base_panel reads.

    *tr* is the loaded 10_SQ2_threshold module, *summary_path* 10's summary,
    *nfip_path* the NFIP analysis file. Returns the existing paths, in order."""
    return [p for p in (summary_path, nfip_path, *tr.unit_file_paths(RUN_ROOT))
            if os.path.exists(p)]


def main(allow_dirty: bool = False) -> None:
    """Entry point: the per-coefficient decomposition of 10's fitted switching
    models at their own tau_hat (descriptive; estimates nothing new).

    Checks a clean working tree (unless *allow_dirty*); raises RuntimeError when
    10's summary is missing. Rebuilds the panel through 10's builders, writes
    threshold_h3_regime_coefficients.csv and threshold_h3_control_means.csv
    beside 10's results, prints the report and writes the manifest. Returns
    nothing."""
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    t0 = time.perf_counter()
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                             "10d_SQ2_regime_coefficients.py")
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_10d")

    # The output location is 10's own, resolved by 10's own function: a second
    # spelling of "output/tables/sq2" here could drift away from the stage whose
    # fits this file describes.
    # PASS-1: results and intermediates under RUN_ROOT (the repository root on
    # the primary pass, pairs/<pair> under a pass).
    dirs = tr.resolve_out_dirs("final", RUN_ROOT)
    proc_dir, results_dir = dirs["proc_dir"], dirs["results_dir"]
    nfip_path = os.path.join(proc_dir, tr.NFIP_ANALYSIS_FILENAME)
    summary_path = os.path.join(results_dir, SUMMARY_FILENAME)
    if not os.path.exists(summary_path):
        raise RuntimeError(
            f"{SUMMARY_FILENAME} is missing. This stage DESCRIBES the fits that "
            f"file reports and cannot run without it; run 10_SQ2_threshold.py first.")

    summary = pd.read_csv(summary_path, float_precision="round_trip")
    print(f"Read {SUMMARY_FILENAME}: {len(summary)} cells.")

    print(f"\n{'=' * 70}\nRebuilding the panel (10's own builders)\n{'=' * 70}")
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

    coef_rows: list[dict[str, Any]] = []
    mean_rows: list[dict[str, Any]] = []
    wald_rows: list[dict[str, Any]] = []
    print(f"\n{'=' * 70}\nDecomposing {len(summary)} cells at their own tau_hat\n{'=' * 70}")
    for _, row in summary.iterrows():
        c, m, w = _coefficient_rows(tr, row, df)
        coef_rows += c
        mean_rows += m
        wald_rows.append(w)
        print(f"  {row['threshold_variable']:<8} {row['outcome']:<4} "
              f"{row['specification']:<19} tau={100 * float(row['tau_hat']):.3f}%  "
              f"{len(c)} coefficient(s)")

    coefs = pd.DataFrame(coef_rows)
    coefs["row_kind"] = "coefficient"
    walds = pd.DataFrame(wald_rows)
    walds["row_kind"] = "joint_wald"
    walds["coefficient"] = "(joint)"
    out = pd.concat([coefs, walds], ignore_index=True, sort=False)

    coef_path = os.path.join(results_dir, COEF_FILENAME)
    means_path = os.path.join(results_dir, MEANS_FILENAME)
    out.to_csv(coef_path, index=False, lineterminator="\n")
    pd.DataFrame(mean_rows).to_csv(means_path, index=False, lineterminator="\n")

    _print_report(out)

    runtime = time.perf_counter() - t0
    read_paths = manifest_read_paths(tr, summary_path, nfip_path)
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="10d_SQ2_regime_coefficients.py",
        base_dir=BASE_DIR,
        input_paths=read_paths,
        outputs=[core_io.project_relative(p, BASE_DIR) for p in (coef_path, means_path)],
        runtime_seconds=runtime,
        git=git,
        seed=None,
        extra={
            **core_io.primary_reads_extra(read_paths),   # PASS-1, ruling 2
            "role": ("descriptive per-coefficient decomposition of the fitted "
                     "switching model at tau_hat; estimates nothing new"),
            "caveat": POST_SELECTION_CAVEAT,
            "n_cells": int(len(summary)),
            "n_coefficient_rows": int(len(coefs)),
            "n_wald_rows": int(len(walds)),
        },
    )
    core_io.write_manifest(os.path.join(results_dir, MANIFEST_FILENAME), manifest, BASE_DIR)
    print(f"\nSaved {COEF_FILENAME} ({len(out)} rows), {MEANS_FILENAME} "
          f"({len(mean_rows)} rows) and {MANIFEST_FILENAME} ({runtime:.1f}s).")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description="Per-coefficient regime decomposition of the SQ2 threshold "
                    "fits at their estimated tau_hat. Estimates no threshold and "
                    "tests no existence hypothesis.")
    ap.add_argument("--allow-dirty", action="store_true",
                    help="run with an uncommitted working tree (the manifest "
                         "records that it was dirty)")
    args = ap.parse_args()

    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=args.allow_dirty)
    finally:
        sys.stdout = _orig
        _tee.close()
