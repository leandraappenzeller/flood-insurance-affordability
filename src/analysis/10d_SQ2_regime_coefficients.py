"""Decompose the SQ2 threshold fits coefficient by coefficient at tau_hat.

Hansen's sup-LM existence test runs on the fully switching model, in which
every coefficient may differ across the two regimes, so it rejects the
no-threshold null when any of them does, including a censoring-control
coefficient unrelated to the burden response. For the two thesis primaries
(CDI and DII on FIAR with censoring controls), whose existence test rejects,
the p-value alone therefore does not show that the FIAR relationship changes
at tau_hat. The stage reports each coefficient's regime difference and a joint
Wald test per block (the threshold-variable pair alpha and beta, the
controls), so a reader can see which block differs. The threshold variable
is FIAR in some cells and the poverty rate in others.

Notes
-----
Run::

    python src/analysis/10d_SQ2_regime_coefficients.py [--allow-dirty]

Run after 10. On a dirty working tree it warns, and the manifest records
the commit and the changed files.

It is not an existence test. Every quantity is computed at the tau_hat that
10 selected on the same data by minimising SSE over a grid, so the Wald
statistics are post-selection: their nominal chi-squared ignores the search,
and under the no-threshold null tau_hat is not identified (Hansen 1996,
p. 415). Stage 1 of 10_SQ2_threshold.py answers the existence question.
POST_SELECTION_CAVEAT says so on every row of both outputs.

The sample, design matrix, OLS fit and HC0 covariance come from
10_SQ2_threshold.py's own functions, so the stage holds no second
definition of what was estimated. It runs no bootstrap, no grid search and
no re-estimation of tau.

Inputs:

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
output/tables/sq2/primary/threshold_h3_summary.csv
    From 10_SQ2_threshold.

The summary gives the twelve cells and their tau_hat, which the stage reads
and never re-estimates; the panel, including the two unit files and the
two Census geography files, is rebuilt through 10's builders.

Outputs:

output/tables/sq2/primary/sq2_regime_coefficients_manifest.json
output/tables/sq2/primary/threshold_h3_control_means.csv
output/tables/sq2/primary/threshold_h3_regime_coefficients.csv

The coefficient table has one row per (cell, coefficient) plus one Wald row
per cell; the control-means table gives each control's mean per regime.
Log output/logs/sq2_regime_coefficients.log.
"""

# #####################################################################
# 1  IMPORTS AND CONFIGURATION
# #####################################################################

from __future__ import annotations

import sys  # noqa: E402
from pathlib import Path  # noqa: E402

# The repository root holds config.py; src/lib holds the shared modules and
# the other src/ folders hold the stages that load each other.
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO_ROOT)] + [str(REPO_ROOT / "src" / folder) for folder in
                                   ("lib", "preprocessing", "analysis", "figures",
                                    "validation")]

import argparse
import os
import sys
import time
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

BASE_DIR = os.fspath(REPO_ROOT)

import core_io  # noqa: E402

# Data and output root. It equals BASE_DIR unless FIA_PAIR is set; then
# data/processed, output/tables and output/logs move under the pass tree,
# and BASE_DIR still names the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

ANALYSIS_NAME: str = "SQ2 H3 per-coefficient regime decomposition at tau_hat"

SUMMARY_FILENAME = core_io.THRESHOLD_H3_SUMMARY_TABLE
COEF_FILENAME = "threshold_h3_regime_coefficients.csv"
MEANS_FILENAME = "threshold_h3_control_means.csv"
MANIFEST_FILENAME = "sq2_regime_coefficients_manifest.json"
LOG_PATH: str = os.path.join("output", "logs", "sq2_regime_coefficients.log")

# Carried on every row of both outputs, so a reader of the CSV alone still
# meets it.
POST_SELECTION_CAVEAT: str = (
    "conditional on estimated tau_hat; post-selection; NOT an existence test "
    "(Hansen 1996, p. 415, nuisance-parameter problem); descriptive decomposition "
    "only")

# #####################################################################
# 2  ONE CELL
# #####################################################################

def _coefficient_rows(tr, row: pd.Series, df: pd.DataFrame) -> tuple[list, list, dict]:
    """Decompose one summary cell into coefficient, mean and Wald rows.

    Raises
    ------
    AssertionError
        If the rebuilt sample size differs from the summary's n_tracts.
    """
    outcome = str(row["outcome"])
    q_col = str(row["threshold_variable_column"])
    spec = str(row["specification"])
    tau = float(row["tau_hat"])
    controls: list[str] = tr.controls_for(outcome, spec)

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
        """Return one coefficient's regime pair and the HC0 test of the gap.

        Var(a - b) = V[a,a] + V[b,b] - 2 V[a,b] is the contrast that
        regime_relationship() uses for delta_beta, so the beta row
        reproduces that column exactly (tests/test_sq2_regime_coefficients.py).
        """
        i, j = names.index(name_lo), names.index(name_hi)
        lo, hi = float(coef[i]), float(coef[j])
        var = float(vcov[j, j] + vcov[i, i] - 2 * vcov[i, j])
        se = float(np.sqrt(max(var, 0.0)))
        diff = hi - lo
        z = diff / se if se > 0 else np.nan
        # Two-sided: this is a decomposition, not the directional H3 test.
        p = float(2.0 * stats.norm.sf(abs(z))) if np.isfinite(z) else np.nan
        return {**key, "coefficient": label,
                "estimate_below": lo, "estimate_above": hi,
                "difference": diff, "difference_se_hc0": se,
                "difference_z": float(z) if np.isfinite(z) else np.nan,
                "difference_p_two_sided": p,
                "mean_below": mean_lo, "mean_above": mean_hi,
                "caveat": POST_SELECTION_CAVEAT}

    coef_rows: list[dict[str, Any]] = []
    # The intercept has no regressor to average, so its mean columns are NaN;
    # the regime sizes are in n_below and n_above.
    coef_rows.append(_pair("alpha1", "alpha2", "alpha", np.nan, np.nan))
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

    def _wald(pairs: list[tuple[str, str]]) -> tuple[float, int, float]:
        """Return the joint HC0 Wald test that every pair is equal.

        W = (R b)' (R V R')^-1 (R b) with one row of R per pair, referred to
        chi2(df); the reference ignores that tau_hat was chosen on this data.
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

    w_thr, df_thr, p_thr = _wald([("alpha1", "alpha2"), ("beta1", "beta2")])
    w_ctl, df_ctl, p_ctl = _wald([(f"{c}_1", f"{c}_2") for c in controls])
    wald_row = {**key,
                "control_cols": "+".join(controls) if controls else "(none)",
                "n_controls": len(controls),
                "wald_threshold_pair_stat": w_thr,
                "wald_threshold_pair_df": df_thr,
                "wald_threshold_pair_p": p_thr,
                "wald_controls_stat": w_ctl,
                "wald_controls_df": df_ctl,
                "wald_controls_p": p_ctl,
                "caveat": POST_SELECTION_CAVEAT}
    return coef_rows, mean_rows, wald_row


# #####################################################################
# 3  REPORTING
# #####################################################################

def _print_report(out: pd.DataFrame) -> None:
    """Print the joint Wald tests per cell."""
    w = out[out["row_kind"] == "joint_wald"]
    print(f"\n{'=' * 96}")
    print("JOINT WALD TESTS AT tau_hat -- which block differs across the regimes?")
    print(f"{'=' * 96}")
    print(f"  {'cand':<8}{'outc':<5}{'specification':<19}{'pair W':>10}{'df':>3}"
          f"{'p':>10}   {'ctrl W':>10}{'df':>3}{'p':>10}  primary?")
    print("  " + "-" * 92)
    for _, r in w.iterrows():
        def f(v, fmt="{:.4f}"):
            return fmt.format(v) if np.isfinite(v) else "n/a"
        star = " *" if r["is_thesis_primary_cell"] else "  "
        print(f"{star}{r['threshold_variable']:<8}{r['outcome']:<5}"
              f"{r['specification']:<19}{f(r['wald_threshold_pair_stat'], '{:.2f}'):>10}"
              f"{int(r['wald_threshold_pair_df']):>3}"
              f"{f(r['wald_threshold_pair_p'], '{:.2e}'):>10}   "
              f"{f(r['wald_controls_stat'], '{:.2f}'):>10}"
              f"{int(r['wald_controls_df']):>3}{f(r['wald_controls_p'], '{:.2e}'):>10}"
              f"  {'YES' if r['is_thesis_primary_cell'] else ''}")
    print("  " + "-" * 92)
    print(f"  {POST_SELECTION_CAVEAT}")


# #####################################################################
# 4  MAIN
# #####################################################################

def manifest_read_paths(tr: Any, summary_path: str, nfip_path: str) -> list[str]:
    """Return the files the stage reads, as its manifest records them.

    Parameters
    ----------
    tr : module
        The loaded 10_SQ2_threshold module.
    summary_path : str
        Path to 10's summary table.
    nfip_path : str
        Path to the NFIP analysis file.

    Returns
    -------
    list of str
        The summary, the NFIP file, 07b's two unit files (read by 10's
        build_base_panel) and the two Census geography files (read by 10's
        assemble_outcomes), in that order, keeping those that exist.
    """
    return [p for p in (summary_path, nfip_path, *tr.unit_file_paths(RUN_ROOT),
                        *tr._geo_paths(None, None))
            if os.path.exists(p)]


def main(allow_dirty: bool = False) -> None:
    """Run the decomposition and write both tables and the manifest.

    The tables go beside 10's results.

    Parameters
    ----------
    allow_dirty : bool, default False
        Mark the run as deliberately dirty in the manifest; the run is not refused.

    Raises
    ------
    RuntimeError
        If 10's summary table is missing.
    """
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    t0 = time.perf_counter()
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                             "10d_SQ2_regime_coefficients.py")
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_10d")

    # 10's own function resolves the output location, so it cannot drift from
    # the stage whose fits this file describes; under a pass it is below
    # RUN_ROOT.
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
    df = tr.build_analysis_frame(proc_dir, nfip_path, announce=False)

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
            **core_io.primary_reads_extra(read_paths),   # a pass's primary-tree reads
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
                    help="mark the run as deliberately dirty in the manifest; the "
                         "run is not refused. Results from such a run correspond to no "
                         "commit and must not be cited as reproducible from one.")
    args = ap.parse_args()

    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=args.allow_dirty)
    finally:
        sys.stdout = _orig
        _tee.close()
