"""
10e_SQ2_slopes.PY — run the slope sweep over the HLS set, and the second-threshold
extension
=============================================================================
WHY THIS STAGE EXISTS
---------------------
10_SQ2_threshold.py reports the two regime slopes at tau_hat. tau_hat has a
confidence SET around it (Stage 2b, Hidalgo-Lee-Seo), and on several cells that
set is wide and disconnected. This stage refits the production model at EVERY
gamma the set accepts, so a reader can see whether the reported slope pattern is
a property of the set or of the point.

It also runs one labelled extension: conditional on q > tau_hat, does the
production Stage-1 existence test find a SECOND threshold inside the upper
regime? Three thesis-primary cells only.

WHAT THIS STAGE IS NOT
----------------------
IT ASSIGNS NO VERDICT AND RESTATES NONE. The H3 intersection-union verdicts are
decided once, by 10_SQ2_threshold.py, and no output here carries a verdict
column. Scope A's two shares are DESCRIPTIVE SENSITIVITY over a set of candidate
thresholds, not inference; Scope B is a labelled extension on the same footing as
the Stage-4B level-jump test. Both caveats are written into the artefact headers
rather than left in this docstring.

NOTHING IS RE-IMPLEMENTED
-------------------------
The sample, design, fit, covariance, slope quantities, grid rule and existence
test are 10_SQ2_threshold.py's own functions; the acceptance rule is sq2_hls's.
The logic lives in src/sq2_slopes.py and this file only drives it.

THE SAMPLE IS REBUILT AND THEN PROVED IDENTICAL
-----------------------------------------------
The per-cell panel parquets carry fips11, the outcome and q -- but NOT the
controls, which 10 computes in flight from the NFIP extract. Six of the twelve
cells are controlled, so the sample must be rebuilt through 10's builders to get
a design at all. Every cell is then STOP-asserted against its committed panel on
fips11, outcome_value and q, exactly and in row order, and the refit at tau_hat
is pinned to threshold_h3_summary.csv (< 1e-10 on nine slope columns, n_below and
n_above exact).

INPUT   output/tables/sq2/threshold_h3_summary.csv      (cells, tau_hat, the pin)
        output/tables/sq2/threshold_h3_hls_set.csv      (xi_hat, hull, measure)
        output/tables/sq2/threshold_h3_hls_grid.csv     (bootstrap q95 nodes)
        data/processed/threshold_h3_lr_profile_*.parquet (full-grid SSE)
        data/processed/threshold_h3_panel_*.parquet      (the panel pin)
        data/processed/fiar_tract_B19013_2023.parquet + nfip_sfh_analysis.parquet
        (through 10's own panel builders)

OUTPUT  output/tables/sq2/threshold_h3_slopes_over_set.parquet
            one row per accepted gamma per cell (~158k rows)
        output/tables/sq2/threshold_h3_slopes_summary.csv
            one row per cell: values at tau_hat, envelope, the two shares
        output/tables/sq2/threshold_h3_second_threshold.csv
            one row per thesis-primary cell
        output/tables/sq2/sq2_slopes_manifest.json

RUN
---
  conda run -n python_course python src/10e_SQ2_slopes.py
  conda run -n python_course python src/10e_SQ2_slopes.py --allow-dirty
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from typing import Any, Dict, List

import duckdb
import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(BASE_DIR, "src"))

import core_io  # noqa: E402
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR or
# FIA_UNIVERSE is set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass or universe tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
import sq2_slopes as slopes  # noqa: E402

ANALYSIS_NAME: str = ("SQ2 H3 regime slopes over the HLS confidence set, plus "
                      "the upper-regime second-threshold extension")

SUMMARY_FILENAME = "threshold_h3_summary.csv"
HLS_SET_FILENAME = "threshold_h3_hls_set.csv"
HLS_GRID_FILENAME = "threshold_h3_hls_grid.csv"
MANIFEST_FILENAME = "sq2_slopes_manifest.json"
LOG_PATH: str = os.path.join("output", "logs", "sq2_slopes.log")

#: Scope B runs on the thesis primaries only, named here rather than inferred, so
#: a change to the primary set is a visible edit and not a silent re-scoping.
SECOND_THRESHOLD_CELLS: List[tuple] = [
    ("FIAR", "CER", "bivariate"),
    ("FIAR", "CDI", "censoring_controls"),
    ("FIAR", "DII", "censoring_controls"),
]


def _write_csv_with_header(df: pd.DataFrame, path: str, header: str) -> None:
    """Write a self-documenting CSV: the '#' comment block, then the table.

    Readers must open these with comment='#'. 13_figures.py's _tabular_columns
    already does.
    """
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(header)
        df.to_csv(fh, index=False, lineterminator="\n")


def main(allow_dirty: bool = False, n_boot: int | None = None) -> None:
    t0 = time.perf_counter()
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                             "10e_SQ2_slopes.py")
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_10e")
    hls_mod = core_io.load_sibling("sq2_hls.py", "_sq2_hls_for_10e")

    dirs = tr.resolve_out_dirs("final", BASE_DIR)
    proc_dir, results_dir = dirs["proc_dir"], dirs["results_dir"]
    nfip_path = os.path.join(proc_dir, tr.NFIP_ANALYSIS_FILENAME)

    summary_path = os.path.join(results_dir, SUMMARY_FILENAME)
    set_path = os.path.join(results_dir, HLS_SET_FILENAME)
    grid_path = os.path.join(results_dir, HLS_GRID_FILENAME)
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
          % (SUMMARY_FILENAME, len(summary), HLS_SET_FILENAME, len(hls_set),
             HLS_GRID_FILENAME, len(hls_grid)))

    n_boot = int(n_boot) if n_boot is not None else int(tr.FINAL_N_BOOT)
    seed = int(tr.RANDOM_SEED)

    print("\n%s\nRebuilding the panel (10's own builders)\n%s" % ("=" * 70, "=" * 70))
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

    # =========================================================
    # SCOPE A
    # =========================================================
    print("\n%s\nSCOPE A: slopes over the HLS accepted set, %d cells\n%s"
          % ("=" * 70, len(hls_set), "=" * 70))
    over_set_frames: List[pd.DataFrame] = []
    summary_rows: List[Dict[str, Any]] = []
    designs: Dict[tuple, Dict[str, Any]] = {}
    pin_worst: Dict[str, float] = {}

    for _, set_row in hls_set.iterrows():
        key = slopes.cell_key(set_row)
        m = ((summary["threshold_variable"] == key[0])
             & (summary["outcome"] == key[1])
             & (summary["specification"] == key[2]))
        if int(m.sum()) != 1:
            raise AssertionError(
                "%s: matched %d rows of %s, expected exactly 1"
                % (key, int(m.sum()), SUMMARY_FILENAME))
        summary_row = summary[m].iloc[0]

        gm = ((hls_grid["threshold_variable"] == key[0])
              & (hls_grid["outcome"] == key[1])
              & (hls_grid["specification"] == key[2]))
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

    # =========================================================
    # SCOPE B
    # =========================================================
    print("\n%s\nSCOPE B: second threshold in the upper regime, %d cells "
          "(labelled extension)\n%s"
          % ("=" * 70, len(SECOND_THRESHOLD_CELLS), "=" * 70))
    second_rows: List[Dict[str, Any]] = []
    for key in SECOND_THRESHOLD_CELLS:
        m = ((summary["threshold_variable"] == key[0])
             & (summary["outcome"] == key[1])
             & (summary["specification"] == key[2]))
        if int(m.sum()) != 1:
            raise AssertionError(
                "%s: matched %d rows of %s, expected exactly 1"
                % (key, int(m.sum()), SUMMARY_FILENAME))
        summary_row = summary[m].iloc[0]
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

    _print_report(slopes_summary, second)

    # =========================================================
    # MANIFEST — every output declared (the Part C lesson)
    # =========================================================
    runtime = time.perf_counter() - t0
    input_paths = [summary_path, set_path, grid_path, nfip_path]
    for _, r in hls_set.iterrows():
        stem = slopes.intermediates_stem(r)
        input_paths.append(os.path.join(
            proc_dir, slopes.LR_PROFILE_TMPL.format(stem=stem)))
        input_paths.append(os.path.join(
            proc_dir, slopes.PANEL_TMPL.format(stem=stem)))

    digest = core_io.tracked_digest(BASE_DIR)
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="10e_SQ2_slopes.py",
        base_dir=BASE_DIR,
        input_paths=[p for p in input_paths if os.path.exists(p)],
        outputs=[core_io.project_relative(p, BASE_DIR)
                 for p in (over_path, ssum_path, second_path)],
        runtime_seconds=runtime,
        git=git,
        seed=seed,
        extra={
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
