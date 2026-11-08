"""Compare a segmented-regression breakpoint with the SQ2 Hansen threshold.

The stage is a robustness check for SQ2: does a second, independent
breakpoint estimator put the FIAR breakpoint where Hansen's threshold
regression puts tau_hat? For each FIAR bivariate cell (CER, CDI and DII
against FIAR) it fits one segmented regression and sets the result beside
10_SQ2_threshold's tau_hat and LR set. It writes one table row per cell, a
figure and a manifest, and it enters no verdict.

Notes
-----
Run::

    python src/analysis/sq2_segmented.py [--allow-dirty]

Run after 10_SQ2_threshold.py --mode final. The table, manifest and
figure go under the run root. On a dirty working tree it warns, and the
manifest records the commit and the changed files.

The model is piecewise_regression.Fit (Pilgrim 2021, JOSS; Muggeo 2003,
iterative algorithm) with one breakpoint psi:
y = c + alpha1 * x + beta1 * max(x - psi, 0) + e with x = FIAR. This
continuous kink has no jump, unlike Hansen's fully switching model, so
the two answer related but different questions. The fit is univariate
and matches only the bivariate cell, which for CDI and DII is not the
thesis primary (is_thesis_primary_cell). Its classical OLS standard
errors (no HC0, no clustering) make the intervals descriptive only.

The fit can stop at a local optimum, so it starts at tau_hat and runs
N_BOOT restarts, seeded with 10_SQ2_threshold.RANDOM_SEED. The
breakpoint must lie strictly between the 2nd and 98th FIAR percentiles
(piecewise-regression 1.5.0 takes min_distance_to_edge as quantiles); a
tau_hat outside is rejected as a start value and the cell reports
converged False. The Davies test checks for a slope change anywhere.

Inputs:

data/processed/threshold_h3_lr_profile_CDI_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_lr_profile_CER_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_lr_profile_DII_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_CDI_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_CER_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_DII_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
output/tables/sq2/primary/threshold_h3_summary.csv
    From 10_SQ2_threshold.

The stage rebuilds no sample. It reads fiar and outcome_value from the
panel, gamma and accepted_robust from the profile, and tau_hat, the
tau_ci columns and the cell keys from the summary.

Outputs:

output/figures/sq2/sq2r_segmented_vs_hansen.png
output/tables/sq2/robustness/sq2_segmented_breakpoints.csv
output/tables/sq2/robustness/sq2_segmented_manifest.json

The figure is drawn here, not by 13_figures.py, whose registry draws
only its own figures; its sha256 is in this stage's manifest.
"""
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

import core_io  # noqa: E402
import labels as GL  # noqa: E402

BASE_DIR = os.fspath(REPO_ROOT)
# The data and output root: BASE_DIR unless FIA_PAIR is set, in which
# case data/processed and output/tables move under the pass tree
# (core_io.run_root).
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
    """Return the region in which the package lets the breakpoint lie.

    The bounds are computed as piecewise_regression 1.5.0 computes them in
    its range check.

    Parameters
    ----------
    x : numpy.ndarray
        The regressor (FIAR).

    Returns
    -------
    tuple of float
        The EDGE_QUANTILE and 1 - EDGE_QUANTILE quantiles of `x`.
    """
    x = np.asarray(x, dtype=float)
    return float(np.quantile(x, EDGE_QUANTILE)), float(np.quantile(x, 1.0 - EDGE_QUANTILE))


def fit_cell(x: np.ndarray, y: np.ndarray, start: float, seed: int) -> dict[str, Any]:
    """Fit a segmented regression with one breakpoint.

    Parameters
    ----------
    x : numpy.ndarray
        The regressor (FIAR).
    y : numpy.ndarray
        The outcome.
    start : float
        Start value of the breakpoint.
    seed : int
        Seed of numpy's global generator, which the bootstrap restarts use.

    Returns
    -------
    dict
        The keys converged, davies_p, the breakpoint and slope estimates with their
        confidence intervals, and the fitted object under "_fit" for the
        figure. A fit that does not converge has NaN for every estimate.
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
        # beta1 is the package's change in gradient at the breakpoint
        # (alpha2 - alpha1), with its own standard error.
        slope_change=float(b1["estimate"]),
        slope_change_ci_low=float(b1["confidence_interval"][0]),
        slope_change_ci_high=float(b1["confidence_interval"][1]))
    return out


# ===========================================================================
# HANSEN'S SET
# ===========================================================================
def lr_set_components(profile: pd.DataFrame) -> list[tuple[float, float]]:
    """Return the runs of consecutive accepted candidates of an LR profile.

    Parameters
    ----------
    profile : pandas.DataFrame
        LR profile with the columns gamma and accepted_robust.

    Returns
    -------
    list of tuple of float
        One (first, last) gamma pair per run, in ascending order.
    """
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
    """Check whether a value lies in a closed interval."""
    if any(pd.isna(v) for v in (value, low, high)):
        return None
    return bool(low <= value <= high)


# ===========================================================================
# ONE ROW PER CELL
# ===========================================================================
def analyse_cell(panel: pd.DataFrame, profile: pd.DataFrame, summary_row: pd.Series,
                 seed: int) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build the output row for one cell.

    Parameters
    ----------
    panel : pandas.DataFrame
        The cell's panel with the columns fiar and outcome_value.
    profile : pandas.DataFrame
        The cell's LR profile with the columns gamma and accepted_robust.
    summary_row : pandas.Series
        The cell's row of threshold_h3_summary.csv.
    seed : int
        Bootstrap seed.

    Returns
    -------
    row : dict
        The output row, keyed by the names in COLUMNS.
    fit : dict
        The result of `fit_cell`, for the figure.

    Raises
    ------
    ValueError
        If the panel holds a non-finite FIAR or outcome value.
    """
    x = panel["q"].to_numpy(dtype=float)
    y = panel["outcome_value"].to_numpy(dtype=float)
    if not (np.isfinite(x).all() and np.isfinite(y).all()):
        raise ValueError(f"{summary_row['intermediates_stem']}: the panel holds "
                         "non-finite FIAR or outcome values")
    tau = float(summary_row["tau_hat"])
    low, high = search_range(x)
    fit = fit_cell(x, y, tau, seed)

    lr_ok = bool(summary_row["hansen_lr_set_ok"])
    lr_low = float(summary_row["hansen_lr_set_low"]) if lr_ok else float("nan")
    lr_high = float(summary_row["hansen_lr_set_high"]) if lr_ok else float("nan")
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
        "hansen_lr_set_n_components": int(summary_row["hansen_lr_set_n_components"]),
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
    """Analyse every cell and collect the table, the figure data and inputs.

    Parameters
    ----------
    proc_dir : str
        Directory of the cells' panel and profile parquets.
    summary : pandas.DataFrame
        The table threshold_h3_summary.csv.
    seed : int
        Bootstrap seed.
    stem_of : callable
        10's intermediates_stem(outcome, threshold_variable, specification).

    Returns
    -------
    frame : pandas.DataFrame
        One row per cell, with the columns in COLUMNS.
    figure_data : dict
        Per outcome, the panel, the fit and the row, for the figure.
    inputs : list of str
        The parquet paths read.

    Raises
    ------
    ValueError
        If the summary does not hold exactly one row per cell, or a row's
        stem differs from `stem_of`.
    """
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
        panel = pd.read_parquet(panel_path, columns=["q", "outcome_value"])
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
    """Draw one panel per outcome: binned means, the fit and both thresholds.

    Each panel shows the means of N_BINS equal-count FIAR bins, the
    segmented fit with the breakpoint and its CI when it converged, and
    Hansen's tau_hat. FIAR and the outcome are fractions in the data; the
    figure draws both in percent.

    Parameters
    ----------
    figure_data : dict
        Per outcome, the panel, fit and row from `build_table`.
    path : str
        PNG file to write.
    """
    y0, y1 = (min(core_io.run_context().years), max(core_io.run_context().years))
    fig, axes = plt.subplots(1, len(OUTCOMES), figsize=(GL.PRINT_WIDTH_IN, 4.2))
    entries: dict[str, Any] = {}
    for ax, outcome in zip(axes, OUTCOMES, strict=False):
        d = figure_data[outcome]
        panel, fit, row = d["panel"], d["fit"], d["row"]
        bins = pd.qcut(panel["q"], N_BINS, duplicates="drop")
        means = panel.groupby(bins, observed=True)[["q", "outcome_value"]].mean()
        ax.axhline(0.0, color="0.6", lw=0.8, zorder=1)
        ax.scatter(100 * means["q"], 100 * means["outcome_value"], s=24, color="0.25",
                   label=f"mean of {N_BINS} equal-count {GL.abbr('FIAR')} bins", zorder=4)
        if row["converged"]:
            ax.axvspan(100 * row["breakpoint_ci_low"], 100 * row["breakpoint_ci_high"],
                       color="tab:blue", alpha=0.12, lw=0, zorder=0,
                       label="95 % CI of the breakpoint")
            xs = np.linspace(means["q"].min(), means["q"].max(), 200)
            ax.plot(100 * xs, 100 * np.asarray(fit["_fit"].predict(xs)), color="tab:blue",
                    lw=2.0, zorder=5, label="segmented regression (continuous breakpoint)")
            ax.axvline(100 * row["breakpoint"], color="tab:blue", ls=":", lw=1.4, zorder=3,
                       label="segmented breakpoint")
        ax.axvline(100 * row["hansen_tau_hat"], color="black", ls="--", lw=1.3, zorder=3,
                   label=f"{GL.TAU_HAT} of the threshold model")
        # The margin's name in one line, as in Figures 11 and 12, and
        # non-convergence in a second line, where it covers no data; the
        # longer wrapped title ran off the figure at the text width.
        ax.set_title(GL.title(outcome).rsplit(" (", 1)[0]
                     + ("" if row["converged"] else "\n(did not converge)"),
                     fontsize=GL.STYLE_PANEL)
        ax.set_xlabel(X_LABEL, fontsize=GL.STYLE_AXIS_LABEL)
        if ax is axes[0]:
            ax.set_ylabel(f"change {GL.period(y0, y1)} ({GL.UNIT[outcome]})",
                          fontsize=GL.STYLE_AXIS_LABEL)
        ax.tick_params(labelsize=GL.STYLE_TICK)
        ax.grid(True, alpha=0.22, zorder=0)
        for h, lab in zip(*ax.get_legend_handles_labels(), strict=True):
            entries.setdefault(lab, h)
    # One legend for the three panels; the caption carries the title and
    # the note.
    leg = fig.legend(list(entries.values()), list(entries.keys()), loc="lower center",
                     bbox_to_anchor=(0.5, 0.0), ncol=1, fontsize=GL.STYLE_LEGEND,
                     frameon=False)
    print("  caption note: specifications without controls; segmented regression "
          "(piecewise-regression, Muggeo's algorithm), continuous breakpoint, classical "
          "OLS; descriptive only. A panel marked \"did not converge\" shows no segmented "
          "fit: the iterative breakpoint estimate did not converge. "
          f"{GL.sign_note(OUTCOMES)}")
    fig.tight_layout(rect=(0, GL.bottom_legend_space(fig, leg), 1, 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=GL.PRINT_DPI)
    plt.close(fig)


# ===========================================================================
def main(argv: list[str] | None = None) -> int:
    """Run the stage.

    Parameters
    ----------
    argv : list of str or None, optional
        Command-line arguments; sys.argv when None.

    Returns
    -------
    int
        Exit status 0.
    """
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    parser = argparse.ArgumentParser(description="Segmented regression beside the "
                                     "SQ2 Hansen threshold, FIAR bivariate cells.")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="mark the run as deliberately dirty in the manifest; the "
                             "run is not refused. Results from such a run correspond to no "
                             "commit and must not be cited as reproducible from one.")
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
    # The figure goes under RUN_ROOT like the table: the repository root
    # on the primary pass, pairs/<pair> under a pass.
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
            **core_io.primary_reads_extra(inputs),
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
