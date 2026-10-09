"""10e_SQ2_slopes.py - runner: slopes over the HLS set, second-threshold extension

PURPOSE   10_SQ2_threshold.py reports the two regime slopes at tau_hat, and
          tau_hat has a confidence SET around it (Stage 2b, Hidalgo-Lee-Seo)
          that is wide and disconnected on several cells. SCOPE A refits the
          production model at EVERY gamma the set accepts, so a reader can see
          whether the reported slope pattern is a property of the set or of the
          point. SCOPE B is one labelled extension: conditional on q > tau_hat,
          does the production Stage-1 existence test find a SECOND threshold
          inside the upper regime? Three thesis-primary cells only
          (SECOND_THRESHOLD_CELLS).
          IT ASSIGNS NO VERDICT AND RESTATES NONE: the H3 verdicts are decided
          once, by 10, and no output here carries a verdict column. Scope A's
          two shares are DESCRIPTIVE SENSITIVITY over a set of candidate
          thresholds; Scope B is a labelled extension on the footing of the
          Stage-4B level-jump test. Both caveats are written into the artefact
          headers.
INPUTS    data/processed/nfip_sfh_analysis.parquet  <- 03
          data/processed/threshold_h3_lr_profile_CDI_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_CDI_FIAR_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_CDI_poverty_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_CDI_poverty_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_CER_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_CER_FIAR_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_CER_poverty_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_CER_poverty_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_DII_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_DII_FIAR_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_DII_poverty_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_DII_poverty_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CDI_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CDI_FIAR_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CDI_poverty_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CDI_poverty_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CER_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CER_FIAR_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CER_poverty_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CER_poverty_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_DII_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_DII_FIAR_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_DII_poverty_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_DII_poverty_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/tract_units_<year>_<year>.parquet  <- 07b
          data/processed/unit_panel_<year>_<year>.parquet  <- 07b
          output/tables/sq2/primary/threshold_h3_hls_grid.csv  <- 10_SQ2_threshold
          output/tables/sq2/primary/threshold_h3_hls_set.csv  <- 10_SQ2_threshold
          output/tables/sq2/primary/threshold_h3_summary.csv  <- 10_SQ2_threshold
            summary: cells, tau_hat and the pin; hls_set: xi_hat, hull, measure; hls_grid: the
            bootstrap q95 nodes; lr_profile: the full-grid SSE; panel: the panel pin. The frame is
            rebuilt through 10's build_analysis_frame; the two unit files, read through 10's
            build_base_panel, are recorded from the D4.8 run on (D4.6-2)
OUTPUTS   output/tables/sq2/primary/sq2_slopes_manifest.json
          output/tables/sq2/primary/threshold_h3_second_threshold.csv
          output/tables/sq2/primary/threshold_h3_slopes_over_set.parquet
          output/tables/sq2/primary/threshold_h3_slopes_summary.csv
            slopes_over_set: one row per accepted gamma per cell (~158k rows); slopes_summary: one
            row per cell (values at tau_hat, envelope, the two shares); second_threshold: one row
            per thesis-primary cell
            log output/logs/sq2_slopes.log
RUN       python src/10e_SQ2_slopes.py [--allow-dirty] [--n-boot N]; after 10.
CONTENTS  1 IMPORTS AND CONFIGURATION    ANALYSIS_NAME
          2 READING 10's TABLES          _read_inputs
          3 SCOPE A AND SCOPE B          _run_scope_a
          4 OUTPUT AND REPORTING         _write_csv_with_header
          5 MAIN                         main
CONTRACT  NOTHING IS RE-IMPLEMENTED: the sample, design, fit, covariance, slope
          quantities, grid rule and existence test are 10's own functions; the
          acceptance rule is sq2_hls's; the logic lives in sq2_slopes.py and
          this file only drives it. THE SAMPLE IS REBUILT AND THEN PROVED
          IDENTICAL: the per-cell panels carry unit_id, the outcome and q but not
          the controls, so the frame is rebuilt through 10's builders; every
          cell is STOP-asserted against its committed panel (unit_id,
          outcome_value, q, exactly and in row order), and the refit at tau_hat
          is pinned to threshold_h3_summary.csv (< 1e-10 on nine slope columns,
          n_below and n_above exact). CSV readers must use comment='#'.
REGISTER  D1-D7 (2026-08-24); CL-1 B4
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

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(BASE_DIR, "src"))

import core_io  # noqa: E402

# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
import sq2_slopes as slopes  # noqa: E402

ANALYSIS_NAME: str = ("SQ2 H3 regime slopes over the HLS confidence set, plus "
                      "the upper-regime second-threshold extension")

# The three artefacts this stage READS are named by 10's own constants
# (THRESHOLD_H3_SUMMARY_FILENAME, THRESHOLD_H3_HLS_SET_FILENAME,
# THRESHOLD_H3_HLS_GRID_FILENAME), taken off the loaded module in main(). Until
# CL-1 B4 this file spelled all three again.
MANIFEST_FILENAME = "sq2_slopes_manifest.json"
LOG_PATH: str = os.path.join("output", "logs", "sq2_slopes.log")

#: Scope B runs on the thesis primaries only, named here rather than inferred, so
#: a change to the primary set is a visible edit and not a silent re-scoping.
SECOND_THRESHOLD_CELLS: list[tuple] = [
    ("FIAR", "CER", "bivariate"),
    ("FIAR", "CDI", "censoring_controls"),
    ("FIAR", "DII", "censoring_controls"),
]


# #####################################################################
# 2  READING 10's TABLES
# #####################################################################

def _read_inputs(tr: Any, results_dir: str) -> dict[str, Any]:
    """10's summary, HLS set and HLS grid tables, read round-trip exact.

    STOPS if any of the three is missing: this stage sweeps the fits and sets
    those files report and has nothing to do without them.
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

    # ROUND-TRIP, NOT THE DEFAULT PARSER: the hull/measure asserts below are `==`.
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
    """Boolean mask of *frame*'s rows that belong to the cell *key*."""
    return ((frame["threshold_variable"] == key[0])
            & (frame["outcome"] == key[1])
            & (frame["specification"] == key[2]))


def _summary_row_for(summary: pd.DataFrame, key: tuple,
                     summary_filename: str) -> pd.Series:
    """The ONE summary row of the cell *key*; STOPS on zero or several."""
    m = _rows_of_cell(summary, key)
    if int(m.sum()) != 1:
        raise AssertionError(
            "%s: matched %d rows of %s, expected exactly 1"
            % (key, int(m.sum()), summary_filename))
    return summary[m].iloc[0]


# #####################################################################
# 3  SCOPE A AND SCOPE B
# #####################################################################

def _run_scope_a(tr: Any, hls_mod: Any, df: pd.DataFrame,
                 inputs: dict[str, Any], proc_dir: str,
                 results_dir: str) -> dict[str, Any]:
    """SCOPE A: refit every accepted gamma of every cell, write both artefacts.

    Returns what Scope B and the manifest need: the per-cell designs (Scope B
    reuses them), both frames, both output paths and the worst tau_hat pin.
    """
    summary, hls_set, hls_grid = inputs["summary"], inputs["hls_set"], inputs["hls_grid"]
    print("\n%s\nSCOPE A: slopes over the HLS accepted set, %d cells\n%s"
          % ("=" * 70, len(hls_set), "=" * 70))
    over_set_frames: list[pd.DataFrame] = []
    summary_rows: list[dict[str, Any]] = []
    designs: dict[tuple, dict[str, Any]] = {}
    pin_worst: dict[str, float] = {}

    for _, set_row in hls_set.iterrows():
        key = slopes.cell_key(set_row)
        summary_row = _summary_row_for(summary, key, inputs["summary_filename"])

        gm = _rows_of_cell(hls_grid, key)
        accepted = slopes.accepted_set_for_cell(
            hls_mod, set_row, summary_row, hls_grid[gm], proc_dir)

        design = slopes.cell_design(tr, df, summary_row)
        slopes.assert_matches_committed_panel(design, summary_row, proc_dir)
        designs[key] = design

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
    return {"designs": designs, "over_all": over_all,
            "slopes_summary": slopes_summary, "over_path": over_path,
            "ssum_path": ssum_path, "pin_worst": pin_worst}


def _run_scope_b(tr: Any, inputs: dict[str, Any],
                 designs: dict[tuple, dict[str, Any]], n_boot: int, seed: int,
                 results_dir: str) -> tuple:
    """SCOPE B: the second-threshold extension on SECOND_THRESHOLD_CELLS.

    Reuses Scope A's designs, so the sample is the one already pinned. Writes the
    table and returns (frame, path).
    """
    print("\n%s\nSCOPE B: second threshold in the upper regime, %d cells "
          "(labelled extension)\n%s"
          % ("=" * 70, len(SECOND_THRESHOLD_CELLS), "=" * 70))
    second_rows: list[dict[str, Any]] = []
    for key in SECOND_THRESHOLD_CELLS:
        summary_row = _summary_row_for(inputs["summary"], key,
                                       inputs["summary_filename"])
        design = designs[key]
        t_cell = time.perf_counter()
        row = slopes.second_threshold_for_cell(tr, design, summary_row,
                                               n_boot, seed)
        second_rows.append(row)
        if row["testable"]:
            print("  %-8s %-4s %-19s  n_upper %6d  supF %8.3f  p_boot %.4f  "
                  "B=%d  tau2=%s  [%.1fs]"
                  % (key[0], key[1], key[2], row["n_upper"], row["supF"],
                     row["p_boot"], row["B"],
                     ("%.6f" % row["tau2_hat"]) if row["tau2_hat"] is not pd.NA
                     else "(p >= 0.05)", time.perf_counter() - t_cell))
        else:
            print("  %-8s %-4s %-19s  NOT TESTABLE: %s"
                  % (key[0], key[1], key[2], row["not_testable_reason"]))

    second = pd.DataFrame(second_rows)
    second_path = os.path.join(results_dir, slopes.SECOND_THRESHOLD_FILENAME)
    _write_csv_with_header(second, second_path,
                           slopes.SECOND_THRESHOLD_HEADER_COMMENT)
    print("\n  wrote %s (%d rows)" % (slopes.SECOND_THRESHOLD_FILENAME, len(second)))
    return second, second_path


# #####################################################################
# 4  OUTPUT AND REPORTING
# #####################################################################

def _write_csv_with_header(df: pd.DataFrame, path: str, header: str) -> None:
    """Write a self-documenting CSV: the '#' comment block, then the table.

    Readers must open these with comment='#'. 13_figures.py's _tabular_columns
    already does.
    """
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(header)
        df.to_csv(fh, index=False, lineterminator="\n")


def manifest_input_paths(tr: Any, inputs: dict[str, Any], nfip_path: str,
                         proc_dir: str) -> list[str]:
    """Every file this stage reads, in the order its manifest records them: 10's
    summary, HLS set and grid, the NFIP analysis file, 07b's two unit files -
    D4.8 (D4.6-2): build_analysis_frame -> build_base_panel reads them - and
    each HLS cell's LR profile and panel.

    *tr* is the loaded 10_SQ2_threshold module, *inputs* the loaded inputs
    (summary_path, set_path, grid_path, hls_set), *nfip_path* the NFIP analysis
    file, *proc_dir* where the HLS intermediates live. Returns the paths."""
    paths = [inputs["summary_path"], inputs["set_path"], inputs["grid_path"],
             nfip_path, *tr.unit_file_paths(RUN_ROOT)]
    for _, r in inputs["hls_set"].iterrows():
        stem = slopes.intermediates_stem(r)
        paths.append(os.path.join(proc_dir, slopes.LR_PROFILE_TMPL.format(stem=stem)))
        paths.append(os.path.join(proc_dir, slopes.PANEL_TMPL.format(stem=stem)))
    return paths


def _write_manifest(inputs: dict[str, Any], nfip_path: str, proc_dir: str,
                    results_dir: str, scope_a: dict[str, Any], second_path: str,
                    n_boot: int, seed: int, git: dict[str, Any], tr: Any,
                    t0: float) -> None:
    """MANIFEST -- every output declared (the Part C lesson)."""
    slopes_summary, over_all = scope_a["slopes_summary"], scope_a["over_all"]
    pin_worst = scope_a["pin_worst"]
    runtime = time.perf_counter() - t0
    input_paths = manifest_input_paths(tr, inputs, nfip_path, proc_dir)

    digest = core_io.tracked_digest(BASE_DIR)
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="10e_SQ2_slopes.py",
        base_dir=BASE_DIR,
        input_paths=[p for p in input_paths if os.path.exists(p)],
        outputs=[core_io.project_relative(p, BASE_DIR)
                 for p in (scope_a["over_path"], scope_a["ssum_path"], second_path)],
        runtime_seconds=runtime,
        git=git,
        seed=seed,
        extra={
            **core_io.primary_reads_extra(
                [p for p in input_paths if os.path.exists(p)]),   # PASS-1, ruling 2
            "role": ("Scope A: the production slopes refitted at every gamma the "
                     "HLS confidence set accepts, with the envelope and two "
                     "DESCRIPTIVE shares. Scope B: a LABELLED EXTENSION testing "
                     "for a second threshold inside the upper regime. Neither "
                     "recomputes nor restates any H3 verdict."),
            "accepted_set_definition": (
                "acceptance on the FULL Stage-2 grid, rebuilt by the 13_figures "
                "Part E route and pinned exactly (==) against "
                "threshold_h3_hls_set.csv hull, measure and component count; the "
                "49-point threshold_h3_hls_grid.csv is a reporting view"),
            "tau_hat_pin": {
                "columns": list(slopes.PIN_COLUMNS),
                "tolerance": slopes.PIN_TOLERANCE,
                "worst_abs_diff": {k: float(v) for k, v in pin_worst.items()},
                "counts_compared_exactly": ["n_below", "n_above"],
            },
            "scope_a": {
                "n_cells": int(len(slopes_summary)),
                "n_rows": int(len(over_all)),
                "n_accepted_gamma_total": int(len(over_all)),
                "shares_are": ("descriptive sensitivity over the accepted set; "
                               "NOT inference"),
                "randomness": "none; Scope A is deterministic",
            },
            "scope_b": {
                "cells": ["/".join(k) for k in SECOND_THRESHOLD_CELLS],
                "n_boot": n_boot,
                "seed": seed,
                "regime_floor_frac": float(tr.MIN_REGIME_FRAC),
                "min_n_upper_required": slopes.SECOND_MIN_N_UPPER,
                "min_per_subregime_required": slopes.SECOND_MIN_PER_SUBREGIME,
                "status": "labelled extension; enters no verdict",
            },
            "tracked_digest": digest,
        },
    )
    core_io.write_manifest(os.path.join(results_dir, MANIFEST_FILENAME),
                           manifest, BASE_DIR)
    print("\nSaved %s, %s, %s and %s (%.1fs)."
          % (slopes.SLOPES_OVER_SET_FILENAME, slopes.SLOPES_SUMMARY_FILENAME,
             slopes.SECOND_THRESHOLD_FILENAME, MANIFEST_FILENAME, runtime))


def _print_report(ssum: pd.DataFrame, second: pd.DataFrame) -> None:
    """Console report. Reporting only -- reads what was just computed."""
    print("\n%s" % ("=" * 108))
    print("SCOPE A -- SLOPE ENVELOPE OVER THE HLS ACCEPTED SET (descriptive; no "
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

    print("\n%s" % ("=" * 108))
    print("SCOPE B -- SECOND THRESHOLD IN THE UPPER REGIME (labelled extension; "
          "enters no verdict)")
    print("=" * 108)
    for _, r in second.iterrows():
        if not r["testable"]:
            print("  %-8s%-5s%-19s  not testable: %s"
                  % (r["threshold_variable"], r["outcome"], r["specification"],
                     r["not_testable_reason"]))
            continue
        t2 = ("%.6f" % r["tau2_hat"]) if r["tau2_hat"] is not pd.NA else "-"
        print("  %-8s%-5s%-19s  n_upper %6d  supF %8.3f  p_boot %.4f  tau2_hat %s"
              % (r["threshold_variable"], r["outcome"], r["specification"],
                 r["n_upper"], r["supF"], r["p_boot"], t2))
    print("  " + "-" * 104)
    print("  Conditional on the estimated tau_hat; post-selection; p_boot does "
          "not correct for that selection.")


# #####################################################################
# 5  MAIN
# #####################################################################

def main(allow_dirty: bool = False, n_boot: int | None = None) -> None:
    """Drive both scopes: read 10's tables, rebuild the frame, Scope A, Scope B,
    the console report, the manifest. Each step is one helper above (CL-1 B4)."""
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    t0 = time.perf_counter()
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                             "10e_SQ2_slopes.py")
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_10e")
    hls_mod = core_io.load_sibling("sq2_hls.py", "_sq2_hls_for_10e")

    # PASS-1: results and intermediates under RUN_ROOT (the repository root on
    # the primary pass, pairs/<pair> under a pass).
    dirs = tr.resolve_out_dirs("final", RUN_ROOT)
    proc_dir, results_dir = dirs["proc_dir"], dirs["results_dir"]
    nfip_path = os.path.join(proc_dir, tr.NFIP_ANALYSIS_FILENAME)

    inputs = _read_inputs(tr, results_dir)

    n_boot = int(n_boot) if n_boot is not None else int(tr.FINAL_N_BOOT)
    seed = int(tr.RANDOM_SEED)

    print("\n%s\nRebuilding the panel (10's own builders)\n%s" % ("=" * 70, "=" * 70))
    df = tr.build_analysis_frame(proc_dir, nfip_path, announce=False)

    scope_a = _run_scope_a(tr, hls_mod, df, inputs, proc_dir, results_dir)
    second, second_path = _run_scope_b(tr, inputs, scope_a["designs"], n_boot,
                                       seed, results_dir)

    _print_report(scope_a["slopes_summary"], second)

    _write_manifest(inputs, nfip_path, proc_dir, results_dir, scope_a,
                    second_path, n_boot, seed, git, tr, t0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description="SQ2 H3 regime slopes across the HLS confidence set, plus the "
                    "upper-regime second-threshold extension. Assigns no verdict.")
    ap.add_argument("--allow-dirty", action="store_true",
                    help="run with an uncommitted working tree (the manifest "
                         "records that it was dirty)")
    ap.add_argument("--n-boot", type=int, default=None,
                    help="Scope B bootstrap draws (default: 10's FINAL_N_BOOT)")
    args = ap.parse_args()

    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=args.allow_dirty, n_boot=args.n_boot)
    finally:
        sys.stdout = _orig
        _tee.close()
