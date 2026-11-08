"""Refit the H3 regime slopes at every gamma of the HLS confidence set.

10_SQ2_threshold.py reports the two regime slopes at tau_hat, and tau_hat
has a confidence set around it (Stage 2b, Hidalgo-Lee-Seo) that is wide
and disconnected on several cells. The sweep refits the production model
at every gamma the set accepts, so a reader can see whether the reported
slope pattern is a property of the set or of the point. The stage assigns
no verdict and restates none: 10 decides the H3 verdicts once, and the
sweep's two shares are descriptive sensitivity over candidate thresholds.
It writes the slopes per accepted gamma, a summary per cell and a
manifest.

Notes
-----
Run::

    python src/analysis/10e_SQ2_slopes.py [--allow-dirty]

Run after 10_SQ2_threshold. On a dirty working tree it warns, and the
manifest records the commit and the changed files.

Nothing is reimplemented: the sample, design, fit, covariance, slope
quantities and grid rule are 10's functions, the acceptance rule is
sq2_hls's, and the logic lives in sq2_slopes.py; this file only drives it.
The per-cell panels carry unit_id, the outcome and q but not the controls,
so the frame is rebuilt through 10's builders and then proved identical:
every cell is asserted against its committed panel (unit_id,
outcome_value, q, exactly and in row order), and the refit at tau_hat is
pinned to threshold_h3_summary.csv (< 1e-10 on nine slope columns, n_below
and n_above exact). CSV readers must use comment='#'.

Inputs:

data/processed/nfip_sfh_analysis.parquet
    From 03.
data/processed/threshold_h3_lr_profile_CDI_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_lr_profile_CDI_FIAR_censoring_controls.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_lr_profile_CDI_poverty_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_lr_profile_CDI_poverty_censoring_controls.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_lr_profile_CER_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_lr_profile_CER_FIAR_censoring_controls.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_lr_profile_CER_poverty_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_lr_profile_CER_poverty_censoring_controls.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_lr_profile_DII_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_lr_profile_DII_FIAR_censoring_controls.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_lr_profile_DII_poverty_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_lr_profile_DII_poverty_censoring_controls.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_CDI_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_CDI_FIAR_censoring_controls.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_CDI_poverty_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_CDI_poverty_censoring_controls.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_CER_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_CER_FIAR_censoring_controls.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_CER_poverty_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_CER_poverty_censoring_controls.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_DII_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_DII_FIAR_censoring_controls.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_DII_poverty_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_DII_poverty_censoring_controls.parquet
    From 10_SQ2_threshold.
data/processed/tract_units_<year>_<year>.parquet
    From 07b.
data/processed/unit_panel_<year>_<year>.parquet
    From 07b.
output/tables/sq2/primary/threshold_h3_hls_grid.csv
    From 10_SQ2_threshold.
output/tables/sq2/primary/threshold_h3_hls_set.csv
    From 10_SQ2_threshold.
output/tables/sq2/primary/threshold_h3_summary.csv
    From 10_SQ2_threshold.

Summary: cells, tau_hat and the pin; hls_set: xi_hat, hull, measure;
hls_grid: the bootstrap q95 nodes; lr_profile: the full-grid SSE; panel:
the panel pin. 10's build_base_panel reads the two unit files.

Outputs:

output/tables/sq2/primary/sq2_slopes_manifest.json
output/tables/sq2/primary/threshold_h3_slopes_over_set.parquet
output/tables/sq2/primary/threshold_h3_slopes_summary.csv

Slopes_over_set: one row per accepted gamma per cell (~142k rows);
slopes_summary: one row per cell (values at tau_hat, envelope, the two
shares).

Log output/logs/sq2_slopes.log.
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

import pandas as pd

BASE_DIR = os.fspath(REPO_ROOT)

import core_io  # noqa: E402

# Data and output root. It equals BASE_DIR unless FIA_PAIR is set; then
# data/processed, output/tables and output/logs move under the pass tree,
# and BASE_DIR still names the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
import sq2_slopes as slopes  # noqa: E402

ANALYSIS_NAME: str = "SQ2 H3 regime slopes over the HLS confidence set"

# The three tables this stage reads are named by 10's own constants
# (THRESHOLD_H3_SUMMARY_FILENAME, THRESHOLD_H3_HLS_SET_FILENAME,
# THRESHOLD_H3_HLS_GRID_FILENAME), taken off the module loaded in main().
MANIFEST_FILENAME = "sq2_slopes_manifest.json"
LOG_PATH: str = os.path.join("output", "logs", "sq2_slopes.log")

# #####################################################################
# 2  READING 10's TABLES
# #####################################################################

def _read_inputs(tr: Any, results_dir: str) -> dict[str, Any]:
    """Read 10's summary, HLS set and HLS grid tables, round-trip exact.

    Raises
    ------
    RuntimeError
        If any of the three files is missing.
    """
    summary_path = os.path.join(results_dir, tr.THRESHOLD_H3_SUMMARY_FILENAME)
    set_path = os.path.join(results_dir, tr.THRESHOLD_H3_HLS_SET_FILENAME)
    grid_path = os.path.join(results_dir, tr.THRESHOLD_H3_HLS_GRID_FILENAME)
    for p in (summary_path, set_path, grid_path):
        if not os.path.exists(p):
            raise RuntimeError(
                "%s is missing. This stage sweeps the fits and sets those files "
                "report and cannot run without them; run 10_SQ2_threshold.py "
                "first." % os.path.basename(p))

    # Round-trip, not the default parser: the hull and measure asserts use ==.
    summary = slopes.read_exact(summary_path, comment="#")
    hls_set = slopes.read_exact(set_path, comment="#")
    hls_grid = slopes.read_exact(grid_path, comment="#")
    print("Read %s (%d cells), %s (%d cells), %s (%d rows)."
          % (tr.THRESHOLD_H3_SUMMARY_FILENAME, len(summary),
             tr.THRESHOLD_H3_HLS_SET_FILENAME, len(hls_set),
             tr.THRESHOLD_H3_HLS_GRID_FILENAME, len(hls_grid)))
    return {"summary": summary, "hls_set": hls_set, "hls_grid": hls_grid,
            "summary_path": summary_path, "set_path": set_path,
            "grid_path": grid_path,
            "summary_filename": tr.THRESHOLD_H3_SUMMARY_FILENAME}


def _rows_of_cell(frame: pd.DataFrame, key: tuple) -> pd.Series:
    """Return the mask of the rows that belong to one cell."""
    return ((frame["threshold_variable"] == key[0])
            & (frame["outcome"] == key[1])
            & (frame["specification"] == key[2]))


def _summary_row_for(summary: pd.DataFrame, key: tuple,
                     summary_filename: str) -> pd.Series:
    """Return the single summary row of one cell.

    Raises
    ------
    AssertionError
        If the cell matches no row or several.
    """
    m = _rows_of_cell(summary, key)
    if int(m.sum()) != 1:
        raise AssertionError(
            "%s: matched %d rows of %s, expected exactly 1"
            % (key, int(m.sum()), summary_filename))
    return summary[m].iloc[0]


# #####################################################################
# 3  SWEEP OVER THE ACCEPTED SET
# #####################################################################

def _run_sweep(tr: Any, hls_mod: Any, df: pd.DataFrame,
               inputs: dict[str, Any], proc_dir: str,
               results_dir: str) -> dict[str, Any]:
    """Refit every accepted gamma of every cell and write both tables.

    Raises
    ------
    AssertionError
        If a refit over the accepted set fails.
    """
    summary, hls_set, hls_grid = inputs["summary"], inputs["hls_set"], inputs["hls_grid"]
    print("\n%s\nSLOPES OVER THE HLS ACCEPTED SET, %d cells\n%s"
          % ("=" * 70, len(hls_set), "=" * 70))
    over_set_frames: list[pd.DataFrame] = []
    summary_rows: list[dict[str, Any]] = []
    pin_worst: dict[str, float] = {}

    for _, set_row in hls_set.iterrows():
        key = slopes.cell_key(set_row)
        summary_row = _summary_row_for(summary, key, inputs["summary_filename"])

        gm = _rows_of_cell(hls_grid, key)
        accepted = slopes.accepted_set_for_cell(
            hls_mod, set_row, summary_row, hls_grid[gm], proc_dir)

        design = slopes.cell_design(tr, df, summary_row)
        slopes.assert_matches_committed_panel(design, summary_row, proc_dir)

        t_cell = time.perf_counter()
        over = slopes.slopes_over_set_for_cell(tr, design, accepted, summary_row)
        bad = over.attrs.get("failures") or []
        if bad or not bool(over["fit_ok"].all()):
            raise AssertionError(
                "%s: %d refit(s) over the accepted set failed: %r"
                % (key, len(bad), bad[:5]))

        worst = slopes.assert_tau_hat_pin(over, summary_row)
        pin_worst = {c: max(pin_worst.get(c, 0.0), worst[c]) for c in worst}

        over_set_frames.append(over)
        srow = slopes.summarise_cell(over, set_row, summary_row, accepted)
        summary_rows.append(srow)
        print("  %-8s %-4s %-19s  accepted %6d / %5d grid  comps %2d%s  "
              "share_sign %.3f  p05 %.3f  [%.1fs]"
              % (key[0], key[1], key[2], srow["n_accepted_gamma"],
                 srow["n_grid_candidates"], srow["hls_n_components"],
                 " FULL" if srow["hls_full_support"] else "     ",
                 srow["share_sign"], srow["share_sign_p05"],
                 time.perf_counter() - t_cell))

    over_all = pd.concat(over_set_frames, ignore_index=True)
    slopes_summary = pd.DataFrame(summary_rows)

    over_path = os.path.join(results_dir, slopes.SLOPES_OVER_SET_FILENAME)
    ssum_path = os.path.join(results_dir, slopes.SLOPES_SUMMARY_FILENAME)
    over_all.to_parquet(over_path, index=False)
    _write_csv_with_header(slopes_summary, ssum_path,
                           slopes.SLOPES_SUMMARY_HEADER_COMMENT)
    print("\n  wrote %s (%d rows) and %s (%d rows)"
          % (slopes.SLOPES_OVER_SET_FILENAME, len(over_all),
             slopes.SLOPES_SUMMARY_FILENAME, len(slopes_summary)))
    print("  tau_hat pin: worst |diff| over all twelve cells = %.3e (tolerance %.0e)"
          % (max(pin_worst.values()), slopes.PIN_TOLERANCE))
    return {"over_all": over_all,
            "slopes_summary": slopes_summary, "over_path": over_path,
            "ssum_path": ssum_path, "pin_worst": pin_worst}


# #####################################################################
# 4  OUTPUT AND REPORTING
# #####################################################################

def _write_csv_with_header(df: pd.DataFrame, path: str, header: str) -> None:
    """Write a CSV that starts with a '#' comment block.

    Readers must open it with comment='#', as 13_figures.py's
    _tabular_columns does.
    """
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(header)
        df.to_csv(fh, index=False, lineterminator="\n")


def manifest_input_paths(tr: Any, inputs: dict[str, Any], nfip_path: str,
                         proc_dir: str) -> list[str]:
    """Return every file this stage reads, in manifest order.

    Parameters
    ----------
    tr : module
        The loaded 10_SQ2_threshold module.
    inputs : dict
        The inputs from `_read_inputs` (summary_path, set_path, grid_path,
        hls_set).
    nfip_path : str
        Path of the NFIP analysis file.
    proc_dir : str
        Directory of the HLS intermediates.

    Returns
    -------
    list of str
        10's summary, HLS set and grid, the NFIP analysis file, 07b's two
        unit files (read through build_analysis_frame -> build_base_panel)
        and each HLS cell's LR profile and panel.
    """
    paths = [inputs["summary_path"], inputs["set_path"], inputs["grid_path"],
             nfip_path, *tr.unit_file_paths(RUN_ROOT)]
    for _, r in inputs["hls_set"].iterrows():
        stem = slopes.intermediates_stem(r)
        paths.append(os.path.join(proc_dir, slopes.LR_PROFILE_TMPL.format(stem=stem)))
        paths.append(os.path.join(proc_dir, slopes.PANEL_TMPL.format(stem=stem)))
    return paths


def _write_manifest(inputs: dict[str, Any], nfip_path: str, proc_dir: str,
                    results_dir: str, sweep: dict[str, Any],
                    git: dict[str, Any], tr: Any, t0: float) -> None:
    """Write the stage manifest, with every output declared."""
    slopes_summary, over_all = sweep["slopes_summary"], sweep["over_all"]
    pin_worst = sweep["pin_worst"]
    runtime = time.perf_counter() - t0
    input_paths = manifest_input_paths(tr, inputs, nfip_path, proc_dir)

    digest = core_io.tracked_digest(BASE_DIR)
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="10e_SQ2_slopes.py",
        base_dir=BASE_DIR,
        input_paths=input_paths,
        outputs=[core_io.project_relative(p, BASE_DIR)
                 for p in (sweep["over_path"], sweep["ssum_path"])],
        runtime_seconds=runtime,
        git=git,
        seed=None,
        extra={
            **core_io.primary_reads_extra(input_paths),
            "role": ("The production slopes refitted at every gamma the "
                     "HLS confidence set accepts, with the envelope and two "
                     "DESCRIPTIVE shares. It neither recomputes nor restates "
                     "any H3 verdict."),
            "accepted_set_definition": (
                "acceptance on the FULL Stage-2 grid, rebuilt by the route of "
                "13_figures._hls_curve and pinned exactly (==) against "
                "threshold_h3_hls_set.csv hull, measure and component count; the "
                "49-point threshold_h3_hls_grid.csv is a reporting view"),
            "tau_hat_pin": {
                "columns": list(slopes.PIN_COLUMNS),
                "tolerance": slopes.PIN_TOLERANCE,
                "worst_abs_diff": {k: float(v) for k, v in pin_worst.items()},
                "counts_compared_exactly": ["n_below", "n_above"],
            },
            "sweep": {
                "n_cells": int(len(slopes_summary)),
                "n_rows": int(len(over_all)),
                "n_accepted_gamma_total": int(len(over_all)),
                "shares_are": ("descriptive sensitivity over the accepted set; "
                               "NOT inference"),
                "randomness": "none; the sweep is deterministic",
            },
            "tracked_digest": digest,
        },
    )
    core_io.write_manifest(os.path.join(results_dir, MANIFEST_FILENAME),
                           manifest, BASE_DIR)
    print("\nSaved %s, %s and %s (%.1fs)."
          % (slopes.SLOPES_OVER_SET_FILENAME, slopes.SLOPES_SUMMARY_FILENAME,
             MANIFEST_FILENAME, runtime))


def _print_report(ssum: pd.DataFrame) -> None:
    """Print the slope envelope of each cell."""
    print("\n%s" % ("=" * 108))
    print("SLOPE ENVELOPE OVER THE HLS ACCEPTED SET (descriptive; no "
          "verdict is recomputed here)")
    print("=" * 108)
    print("  %-8s%-5s%-19s%8s%6s  %-22s%-22s%8s%8s"
          % ("cand", "outc", "specification", "n_acc", "comps",
             "beta_above [min, max]", "delta_beta [min, max]", "sign", "p<.05"))
    print("  " + "-" * 104)
    for _, r in ssum.iterrows():
        flag = "F" if r["hls_full_support"] else " "
        print("%s %-8s%-5s%-19s%8d%6d  [%+.4f, %+.4f]  [%+.4f, %+.4f]%8.3f%8.3f"
              % (flag, r["threshold_variable"], r["outcome"], r["specification"],
                 r["n_accepted_gamma"], r["hls_n_components"],
                 r["beta_above_min"], r["beta_above_max"],
                 r["delta_beta_min"], r["delta_beta_max"],
                 r["share_sign"], r["share_sign_p05"]))
    print("  " + "-" * 104)
    print("  F = hls_full_support: the set is the entire admissible support, so "
          "the envelope spans every candidate.")
    print("  sign / p<.05 are DESCRIPTIVE SENSITIVITY over the accepted set, not "
          "inference and not an H3 verdict.")


# #####################################################################
# 5  MAIN
# #####################################################################

def main(allow_dirty: bool = False) -> None:
    """Run the sweep from 10's tables to the manifest.

    The steps are: read 10's tables, rebuild the frame, refit the slopes over
    each accepted set, print the report and write the manifest.

    Parameters
    ----------
    allow_dirty : bool, default False
        Mark the run as deliberately dirty in the manifest; the run is not refused.
    """
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    t0 = time.perf_counter()
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                             "10e_SQ2_slopes.py")
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_10e")
    hls_mod = core_io.load_sibling("sq2_hls.py", "_sq2_hls_for_10e")

    # Results and intermediates live under RUN_ROOT: the repository root on
    # the primary pass, pairs/<pair> under a pass.
    dirs = tr.resolve_out_dirs("final", RUN_ROOT)
    proc_dir, results_dir = dirs["proc_dir"], dirs["results_dir"]
    nfip_path = os.path.join(proc_dir, tr.NFIP_ANALYSIS_FILENAME)

    inputs = _read_inputs(tr, results_dir)

    print("\n%s\nRebuilding the panel (10's own builders)\n%s" % ("=" * 70, "=" * 70))
    df = tr.build_analysis_frame(proc_dir, nfip_path, announce=False)

    sweep = _run_sweep(tr, hls_mod, df, inputs, proc_dir, results_dir)

    _print_report(sweep["slopes_summary"])

    _write_manifest(inputs, nfip_path, proc_dir, results_dir, sweep, git, tr, t0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description="SQ2 H3 regime slopes across the HLS confidence set. "
                    "Assigns no verdict.")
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
