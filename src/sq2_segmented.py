"""sq2_segmented.py - segmented regression as a robustness check on the SQ2 threshold

PURPOSE   Does a second, independent breakpoint estimator put the FIAR
          breakpoint where Hansen's threshold regression puts tau_hat? For each
          of the three FIAR bivariate cells (CER, CDI and DII against FIAR) it
          fits one segmented regression and sets the result beside
          10_SQ2_threshold's tau_hat and LR set. It concludes nothing and enters
          no verdict.
INPUTS    data/processed/threshold_h3_lr_profile_CDI_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_CER_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_DII_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CDI_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CER_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_DII_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          output/tables/sq2/primary/threshold_h3_summary.csv  <- 10_SQ2_threshold
            artefacts of 10_SQ2_threshold.py --mode final only, no sample rebuilt (stem =
            intermediates_stem(outcome, "FIAR", "bivariate")): from the panel fiar and
            outcome_value, from the profile gamma and accepted_robust, from the summary tau_hat,
            the tau_ci columns, is_thesis_primary_cell, outcome_label and intermediates_stem
OUTPUTS   output/figures/sq2/sq2r_segmented_vs_hansen.png
          output/tables/sq2/robustness/sq2_segmented_breakpoints.csv
          output/tables/sq2/robustness/sq2_segmented_manifest.json
            breakpoints: one row per cell. The figure is drawn here, not by 13_figures.py (13's
            registry draws only its own); its sha256 is in this stage's manifest
RUN       python src/sq2_segmented.py [--allow-dirty]; after
            10_SQ2_threshold.py --mode final. Refuses a dirty working tree
            unless --allow-dirty is given; the manifest records which. Tables
            and manifest go under the run root, the figure under the
            repository's output/figures/.
CONTENTS  THE FIT            search_range
          HANSEN'S SET       lr_set_components
          ONE ROW PER CELL   analyse_cell
          THE FIGURE         make_figure
CONTRACT  Text pin: "figure_path = os.path.join(RUN_ROOT, FIGURE_REL)"
          (test_pass_safety). The model and what its numbers are worth follow.
REGISTER  CL-3.10 (piecewise-regression 1.5.0)

THE MODEL. piecewise_regression.Fit (Pilgrim 2021, JOSS; Muggeo 2003, iterative
algorithm) with one breakpoint:

    y = c + alpha1 * x + beta1 * max(x - psi, 0) + e,   x = FIAR

It is a CONTINUOUS KINK: the two lines meet at psi, there is no jump. Hansen's
model in 10 is fully switching, with its own intercept and slope in each
regime. The two estimators therefore answer related but different questions.

WHAT THE NUMBERS ARE WORTH.
  * Standard errors are classical OLS, computed by the package. There is no HC0
    and no clustering. The confidence intervals are descriptive and are not
    comparable with the inference of the main analysis.
  * The fit is univariate (outcome on FIAR). It corresponds to the bivariate
    specification only. For CDI and DII the thesis primary is the controlled
    cell, so for those two outcomes this check is set beside a comparison
    cell, not the headline one (the row carries is_thesis_primary_cell).
  * The algorithm can converge to a local optimum. The fit therefore starts at
    Hansen's tau_hat (start_values) and runs n_boot = 100 bootstrap restarts.
    The restarts draw from numpy's global generator, which is seeded with
    10_SQ2_threshold.RANDOM_SEED before each fit; the seed column records it.
  * THE SEARCH RANGE. The breakpoint may lie anywhere strictly between the 2nd
    and the 98th percentile of FIAR in the cell. This is the package's
    parameter min_distance_to_edge = 0.02: in version 1.5.0 the allowed region
    is np.quantile(x, 0.02) to np.quantile(x, 0.98) (its docstring calls the
    parameter a proportion of the data range; the code takes quantiles). The
    two bounds are recorded as search_low and search_high. If Hansen's tau_hat
    lies outside them (tau_hat_in_search_range False), the start value is
    rejected by the package and the cell reports converged False.
  * The Davies test is the package's: a test of a change in slope anywhere in
    the data, independent of the start value.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import os
import sys
import time
from collections.abc import Callable
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import piecewise_regression  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core_io  # noqa: E402
import labels as GL  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed and
# output/tables move under the pass tree (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# The three cells this check reads: FIAR as threshold variable, bivariate.
CANDIDATE, SPECIFICATION = "FIAR", "bivariate"
OUTCOMES: tuple[str, ...] = ("CER", "CDI", "DII")

# The segmented fit.
N_BREAKPOINTS: int = 1
N_BOOT: int = 100
EDGE_QUANTILE: float = 0.02        # piecewise_regression's min_distance_to_edge
SE_TYPE: str = "classical OLS"

# The figure.
N_BINS: int = 20
FIGURE_REL = os.path.join("output", "figures", "sq2", "sq2r_segmented_vs_hansen.png")
X_LABEL = GL.label("FIAR_axis")

CSV_NAME = "sq2_segmented_breakpoints.csv"
MANIFEST_NAME = "sq2_segmented_manifest.json"

COLUMNS: tuple[str, ...] = (
    # the cell
    "outcome", "outcome_label", "threshold_variable", "specification",
    "intermediates_stem", "is_thesis_primary_cell", "n",
    # the segmented fit
    "converged", "breakpoint", "breakpoint_ci_low", "breakpoint_ci_high",
    "slope_below", "slope_above",
    "slope_change", "slope_change_ci_low", "slope_change_ci_high",
    "davies_p",
    # Hansen, from threshold_h3_summary.csv
    "hansen_tau_hat", "hansen_lr_set_ok", "hansen_lr_set_low",
    "hansen_lr_set_high", "hansen_lr_set_n_components",
    # the comparison
    "search_low", "search_high", "tau_hat_in_search_range",
    "tau_hat_in_breakpoint_ci", "breakpoint_in_lr_set_hull",
    "breakpoint_in_lr_set",
    # the settings
    "start_value", "n_boot", "seed", "se_type",
)


# ===========================================================================
# THE FIT
# ===========================================================================
def search_range(x: np.ndarray) -> tuple[float, float]:
    """The region the package lets the breakpoint take, computed the way the
    package computes it (piecewise_regression 1.5.0, Muggeo's range check).

    *x* is the regressor. Returns (low, high) at EDGE_QUANTILE from each end."""
    x = np.asarray(x, dtype=float)
    return float(np.quantile(x, EDGE_QUANTILE)), float(np.quantile(x, 1.0 - EDGE_QUANTILE))


def fit_cell(x: np.ndarray, y: np.ndarray, start: float, seed: int) -> dict[str, Any]:
    """One segmented fit with one breakpoint, started at *start*.

    Returns the estimates, the Davies p-value and the fitted object (under
    "_fit", for the figure). A fit that does not converge returns NaN for every
    estimate and converged False.
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    np.random.seed(seed)
    fit = piecewise_regression.Fit(
        xx=x, yy=y, start_values=[float(start)], n_breakpoints=N_BREAKPOINTS,
        n_boot=N_BOOT, min_distance_to_edge=EDGE_QUANTILE)
    res = fit.get_results()
    out: dict[str, Any] = {"converged": bool(res["converged"]),
                           "davies_p": float(res["davies"]), "_fit": fit}
    nan = float("nan")
    if not out["converged"]:
        out.update(breakpoint=nan, breakpoint_ci_low=nan, breakpoint_ci_high=nan,
                   slope_below=nan, slope_above=nan, slope_change=nan,
                   slope_change_ci_low=nan, slope_change_ci_high=nan)
        return out
    est = res["estimates"]
    bp, a1, a2, b1 = (est["breakpoint1"], est["alpha1"], est["alpha2"], est["beta1"])
    out.update(
        breakpoint=float(bp["estimate"]),
        breakpoint_ci_low=float(bp["confidence_interval"][0]),
        breakpoint_ci_high=float(bp["confidence_interval"][1]),
        slope_below=float(a1["estimate"]), slope_above=float(a2["estimate"]),
        # beta1 is the package's change in gradient at the breakpoint,
        # i.e. alpha2 - alpha1, with its own standard error.
        slope_change=float(b1["estimate"]),
        slope_change_ci_low=float(b1["confidence_interval"][0]),
        slope_change_ci_high=float(b1["confidence_interval"][1]))
    return out


# ===========================================================================
# HANSEN'S SET
# ===========================================================================
def lr_set_components(profile: pd.DataFrame) -> list[tuple[float, float]]:
    """Runs of consecutive accepted candidates, as (first, last) gamma.

    *profile* holds gamma and accepted_robust. Returns the runs in ascending
    order."""
    p = profile.sort_values("gamma")
    gamma = p["gamma"].to_numpy(dtype=float)
    acc = p["accepted_robust"].to_numpy(dtype=bool)
    comps: list[tuple[float, float]] = []
    start: float | None = None
    for g, a, prev in zip(gamma, acc, np.r_[np.nan, gamma[:-1]], strict=True):
        if a and start is None:
            start = g
        elif not a and start is not None:
            comps.append((start, float(prev)))
            start = None
    if start is not None:
        comps.append((start, float(gamma[-1])))
    return comps


def _within(value: float, low: float, high: float) -> Any:
    """low <= value <= high, or None when any of the three is missing."""
    if any(pd.isna(v) for v in (value, low, high)):
        return None
    return bool(low <= value <= high)


# ===========================================================================
# ONE ROW PER CELL
# ===========================================================================
def analyse_cell(panel: pd.DataFrame, profile: pd.DataFrame, summary_row: pd.Series,
                 seed: int) -> tuple[dict[str, Any], dict[str, Any]]:
    """The output row for one cell, and the fit (for the figure).

    *panel* holds the cell's fiar and outcome_value, *profile* its LR profile,
    *summary_row* its threshold_h3_summary.csv row, *seed* the bootstrap seed.
    Raises ValueError on a non-finite value. Returns (row, fit)."""
    x = panel["fiar"].to_numpy(dtype=float)
    y = panel["outcome_value"].to_numpy(dtype=float)
    if not (np.isfinite(x).all() and np.isfinite(y).all()):
        raise ValueError(f"{summary_row['intermediates_stem']}: the panel holds "
                         "non-finite FIAR or outcome values")
    tau = float(summary_row["tau_hat"])
    low, high = search_range(x)
    fit = fit_cell(x, y, tau, seed)

    lr_ok = bool(summary_row["tau_ci_ok"])
    lr_low = float(summary_row["tau_ci_low"]) if lr_ok else float("nan")
    lr_high = float(summary_row["tau_ci_high"]) if lr_ok else float("nan")
    bp = fit["breakpoint"]
    in_set: Any = None
    if lr_ok and fit["converged"]:
        in_set = any(lo <= bp <= hi for lo, hi in lr_set_components(profile))

    row = {
        "outcome": summary_row["outcome"],
        "outcome_label": GL.label(summary_row["outcome"], False),
        "threshold_variable": CANDIDATE, "specification": SPECIFICATION,
        "intermediates_stem": summary_row["intermediates_stem"],
        "is_thesis_primary_cell": bool(summary_row["is_thesis_primary_cell"]),
        "n": int(len(x)),
        **{k: v for k, v in fit.items() if not k.startswith("_")},
        "hansen_tau_hat": tau, "hansen_lr_set_ok": lr_ok,
        "hansen_lr_set_low": lr_low, "hansen_lr_set_high": lr_high,
        "hansen_lr_set_n_components": int(summary_row["tau_ci_n_components"]),
        "search_low": low, "search_high": high,
        "tau_hat_in_search_range": bool(low < tau < high),
        "tau_hat_in_breakpoint_ci": _within(tau, fit["breakpoint_ci_low"],
                                            fit["breakpoint_ci_high"]),
        "breakpoint_in_lr_set_hull": _within(bp, lr_low, lr_high),
        "breakpoint_in_lr_set": in_set,
        "start_value": tau, "n_boot": N_BOOT, "seed": int(seed), "se_type": SE_TYPE,
    }
    return row, fit


def build_table(proc_dir: str, summary: pd.DataFrame, seed: int,
                stem_of: Callable[[str, str, str], str],
                ) -> tuple[pd.DataFrame, dict[str, dict[str, Any]], list[str]]:
    """Every cell's row, the fits and panels (for the figure), and the paths read.

    *proc_dir* is where the cells' panels and profiles are read, *summary*
    threshold_h3_summary.csv, *seed* the bootstrap seed and *stem_of* 10's
    intermediates_stem. Raises ValueError unless the summary holds exactly one
    row per cell with the expected stem."""
    rows, figure_data, inputs = [], {}, []
    for outcome in OUTCOMES:
        stem = stem_of(outcome, CANDIDATE, SPECIFICATION)
        sel = summary[(summary["outcome"] == outcome)
                      & (summary["threshold_variable"] == CANDIDATE)
                      & (summary["specification"] == SPECIFICATION)]
        if len(sel) != 1:
            raise ValueError(f"threshold_h3_summary.csv holds {len(sel)} rows for "
                             f"{outcome}/{CANDIDATE}/{SPECIFICATION}, expected 1")
        summary_row = sel.iloc[0]
        if summary_row["intermediates_stem"] != stem:
            raise ValueError(f"summary stem {summary_row['intermediates_stem']!r} "
                             f"is not {stem!r}")
        panel_path = os.path.join(proc_dir,
                                  core_io.THRESHOLD_H3_PANEL_FILENAME_TMPL.format(stem=stem))
        profile_path = os.path.join(
            proc_dir, core_io.THRESHOLD_H3_LR_PROFILE_FILENAME_TMPL.format(stem=stem))
        panel = pd.read_parquet(panel_path, columns=["fiar", "outcome_value"])
        profile = pd.read_parquet(profile_path, columns=["gamma", "accepted_robust"])
        inputs += [panel_path, profile_path]
        row, fit = analyse_cell(panel, profile, summary_row, seed)
        rows.append(row)
        figure_data[outcome] = {"panel": panel, "fit": fit, "row": row}
    return pd.DataFrame(rows, columns=list(COLUMNS)), figure_data, inputs


# ===========================================================================
# THE FIGURE
# ===========================================================================
def make_figure(figure_data: dict[str, dict[str, Any]], path: str) -> None:
    """Three panels: 20 equal-count FIAR bins, the two-piece line, both marks.

    FIAR and the outcome are fractions in the panel and the table; the figure
    draws both in percent (x 100), as its axis labels say."""
    y0, y1 = (min(core_io.run_context().years), max(core_io.run_context().years))
    fig, axes = plt.subplots(1, len(OUTCOMES), figsize=(15, 4.6))
    entries: dict[str, Any] = {}
    for ax, outcome in zip(axes, OUTCOMES, strict=False):
        d = figure_data[outcome]
        panel, fit, row = d["panel"], d["fit"], d["row"]
        bins = pd.qcut(panel["fiar"], N_BINS, duplicates="drop")
        means = panel.groupby(bins, observed=True)[["fiar", "outcome_value"]].mean()
        ax.axhline(0.0, color="0.6", lw=0.8, zorder=1)
        ax.scatter(100 * means["fiar"], 100 * means["outcome_value"], s=24, color="0.25",
                   label=f"mean of {N_BINS} equal-count {GL.abbr('FIAR')} bins", zorder=4)
        if row["converged"]:
            ax.axvspan(100 * row["breakpoint_ci_low"], 100 * row["breakpoint_ci_high"],
                       color="tab:blue", alpha=0.12, lw=0, zorder=0,
                       label="95 % CI of the breakpoint")
            xs = np.linspace(means["fiar"].min(), means["fiar"].max(), 200)
            ax.plot(100 * xs, 100 * np.asarray(fit["_fit"].predict(xs)), color="tab:blue",
                    lw=2.0, zorder=5, label="segmented regression (continuous breakpoint)")
            ax.axvline(100 * row["breakpoint"], color="tab:blue", ls=":", lw=1.4, zorder=3,
                       label="segmented breakpoint")
        ax.axvline(100 * row["hansen_tau_hat"], color="black", ls="--", lw=1.3, zorder=3,
                   label=f"{GL.TAU_HAT} of the threshold model")
        # non-convergence is stated under the panel title, where it covers no data
        ax.set_title(GL.title(outcome) + ("" if row["converged"]
                                          else "\n(segmented regression did not converge)"))
        ax.set_xlabel(X_LABEL)
        ax.set_ylabel(f"change {GL.period(y0, y1)} ({GL.UNIT[outcome]})")
        ax.grid(True, alpha=0.22, zorder=0)
        for h, lab in zip(*ax.get_legend_handles_labels(), strict=True):
            entries.setdefault(lab, h)
    # One legend for the three panels; no title and no in-figure note (author
    # rulings 2026-10-20, 2026-10-26): the caption carries them.
    fig.legend(list(entries.values()), list(entries.keys()), loc="lower center",
               bbox_to_anchor=(0.5, 0.0), ncol=len(entries), fontsize=8.5, frameon=False)
    print("  caption note: specifications without controls; segmented regression "
          "(piecewise-regression, Muggeo's algorithm), continuous breakpoint, classical "
          f"OLS; descriptive only. {GL.sign_note(OUTCOMES)}")
    fig.tight_layout(rect=(0, 0.09, 1, 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ===========================================================================
def main(argv: list[str] | None = None) -> int:
    """Entry point: segmented regression beside the Hansen threshold, the FIAR
    bivariate cells (robustness; enters no verdict).

    *argv* are the arguments (--allow-dirty). Writes
    sq2_segmented_breakpoints.csv and the manifest beside 10's robustness
    tables and the figure sq2r_segmented_vs_hansen.png. Returns 0."""
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    parser = argparse.ArgumentParser(description="Segmented regression beside the "
                                     "SQ2 Hansen threshold, FIAR bivariate cells.")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="run on a dirty working tree; the manifest records it")
    args = parser.parse_args(argv)

    started = time.time()
    git = core_io.require_clean_working_tree(BASE_DIR, args.allow_dirty, "sq2_segmented.py")
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_segmented")
    seed = int(tr.RANDOM_SEED)

    dirs = tr.resolve_out_dirs("final", RUN_ROOT)
    proc_dir, results_dir = dirs["proc_dir"], dirs["results_dir"]
    robustness_dir = os.path.join(os.path.dirname(results_dir), "robustness")
    summary_path = os.path.join(results_dir, tr.THRESHOLD_H3_SUMMARY_FILENAME)
    summary = pd.read_csv(summary_path)

    frame, figure_data, inputs = build_table(proc_dir, summary, seed, tr.intermediates_stem)
    inputs.append(summary_path)

    written: list[str] = []
    core_io.write_table(frame, robustness_dir, CSV_NAME, written, BASE_DIR)
    # PASS-1: the figure under RUN_ROOT like the table beside it (the
    # repository root on the primary pass, pairs/<pair> under a pass).
    figure_path = os.path.join(RUN_ROOT, FIGURE_REL)
    make_figure(figure_data, figure_path)
    written.append(core_io.project_relative(figure_path, BASE_DIR))

    for _, r in frame.iterrows():
        print(f"{r['outcome']}: n={r['n']:,}  converged={r['converged']}  "
              f"breakpoint={r['breakpoint']:.6g}  tau_hat={r['hansen_tau_hat']:.6g}  "
              f"Davies p={r['davies_p']:.3g}")

    manifest = core_io.stage_manifest(
        analysis="SQ2 segmented regression beside the Hansen threshold (robustness)",
        script=os.path.basename(__file__), base_dir=BASE_DIR,
        input_paths=inputs, outputs=written,
        runtime_seconds=time.time() - started, git=git, seed=seed,
        extra={
            **core_io.primary_reads_extra(inputs),   # PASS-1, ruling 2
            "package": "piecewise-regression "
                       + importlib.metadata.version("piecewise-regression"),
            "model": "continuous kink, one breakpoint (no jump)",
            "standard_errors": SE_TYPE + " (no HC0, no clustering); descriptive",
            "cells": [f"{o}_{CANDIDATE}_{SPECIFICATION}" for o in OUTCOMES],
            "n_boot": N_BOOT,
            "min_distance_to_edge": EDGE_QUANTILE,
            "start_values": "Hansen tau_hat of the cell",
            "figure_sha256": core_io.sha256_file(figure_path),
            "enters_verdict": False,
        })
    written.append(core_io.write_manifest(
        os.path.join(robustness_dir, MANIFEST_NAME), manifest, BASE_DIR))
    print(f"\nWrote {len(written)} outputs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
