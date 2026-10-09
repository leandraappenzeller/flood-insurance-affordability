"""sq2_slopes.py - library: slopes across the HLS set, second-threshold check

PURPOSE   10_SQ2_threshold.py reports the two regime slopes AT tau_hat. tau_hat
          is a point estimate with a confidence SET around it (Hidalgo, Lee &
          Seo 2019, Stage 2b), and on several cells that set is wide and
          disconnected, so "beta_above > 0 and delta_beta > 0 at tau_hat" is a
          statement about ONE member of the set. SCOPE A refits the cell's
          production model at every gamma the HLS set accepts and reports the
          envelope of the three slope quantities plus the share of accepted
          gamma at which both directional conditions hold. SCOPE B asks, of the
          three thesis-primary cells only: conditional on q > tau_hat, does the
          production Stage-1 existence test find a SECOND threshold inside the
          upper regime? The library behind 10e_SQ2_slopes.py, which drives it.
INPUTS    (through 10e) 10's summary, HLS set and HLS grid tables; the per-cell
            lr_profile and panel parquets; 10's builders
OUTPUTS   (written by 10e) threshold_h3_slopes_over_set.parquet,
            threshold_h3_slopes_summary.csv, threshold_h3_second_threshold.csv;
            the file names and the CSV header comments are defined here
CONTENTS  ARTEFACT NAMES                        SLOPES_OVER_SET_FILENAME
          SCOPE B ADMISSIBILITY (D3)            SECOND_MIN_N_UPPER
          HEADER COMMENTS                       SLOPES_SUMMARY_HEADER_COMMENT
          READING THE COMMITTED ARTEFACTS       read_exact
          THE ACCEPTED SET, REBUILT AND PINNED  accepted_set_for_cell
          SCOPE A: THE SLOPE SWEEP              PIN_COLUMNS
          SCOPE B: A SECOND THRESHOLD           second_threshold_for_cell
CONTRACT  The rules below.
REGISTER  D1-D7 (2026-08-24); CL-1 B4

WHAT NEITHER SCOPE IS
---------------------
NEITHER TOUCHES A VERDICT. The H3 intersection-union verdicts are assigned once,
by 10_SQ2_threshold.assign_h3_verdict, and this module neither recomputes nor
restates them; no artefact here carries a verdict column.

Scope A's `share_sign` / `share_sign_p05` are DESCRIPTIVE SENSITIVITY, not
inference. They are shares over a set of candidate thresholds, not over repeated
samples: the accepted gamma are neither independent nor equally likely, and the
per-gamma p-values are computed as if that gamma were known (Hansen 2000,
Lemma A.12), which is exactly the assumption a sweep across the set puts under
strain. A share of 0.87 is "the pattern holds at 87 % of the accepted grid
points", and nothing more. That caveat is written into the artefact header, not
left here.

Scope B is a LABELLED EXTENSION, on the same footing as the Stage-4B level-jump
test: it conditions on an estimated tau_hat, so its sub-sample is selected on the
same data (post-selection), and its p-value ignores that selection. It never
enters any verdict.

NOTHING IS RE-IMPLEMENTED
-------------------------
The sample, the design, the fit, the covariance, the slope quantities, the grid
rule and the existence test all come from 10_SQ2_threshold.py's own functions
(build_base_panel, assemble_outcomes, build_controls, prepare_cell_sample,
controls_for, fit_regime_ols, hc0_vcov, regime_relationship,
build_threshold_grid, existence_test). The acceptance rule comes from sq2_hls.
A second copy of any of them would be a second definition of what was estimated.

THE ACCEPTED SET IS THE FULL-GRID SET (author decision D1, 2026-08-24)
----------------------------------------------------------------------
`threshold_h3_hls_grid.csv` holds ONE ROW PER BOOTSTRAP GRID POINT (G = 49) with
QLR interpolated onto that coarse grid. It is a REPORTING VIEW. The confidence
set itself is the acceptance on the FULL Stage-2 grid (~20,500-22,900 points per
cell) -- that is what threshold_h3_hls_set.csv's hull, measure and component
count describe, and reconstructing it from the 49-point view reproduces neither.
This module rebuilds the full-grid acceptance by the SAME route 13_figures.py
Part E uses, and pins it exactly (==) against the set table per cell.

FLOAT PRECISION IS NOT OPTIONAL HERE
------------------------------------
Every CSV this module reads is read with float_precision="round_trip". pandas'
default parser lands up to 1 ulp off the written value; the Part E asserts
against threshold_h3_hls_set.csv fail in ALL TWELVE cells on the default parser
and pass in all twelve on round-trip. See the note at 13_figures._read_exact.
"""
from __future__ import annotations

import os
from typing import Any

import numpy as np
import pandas as pd

import core_io

# =============================================================
# ARTEFACT NAMES
# =============================================================

#: Scope A, one row per accepted gamma per cell. PARQUET, not CSV: the twelve
#: cells contribute ~158k rows and the file is read only by code.
SLOPES_OVER_SET_FILENAME: str = "threshold_h3_slopes_over_set.parquet"
#: Scope A, one row per cell.
SLOPES_SUMMARY_FILENAME: str = "threshold_h3_slopes_summary.csv"
#: Scope B, one row per thesis-primary cell.
SECOND_THRESHOLD_FILENAME: str = "threshold_h3_second_threshold.csv"

#: The two per-cell intermediates this module READS, spelled the way 10 spells
#: them. `{stem}` is not decoration: until 2026-08-21 these files were stemmed on
#: the outcome alone and every consumer silently inherited whichever cell owned
#: the name, which is how the DII residual diagnostic came to describe the
#: bivariate fit. tests/test_sq2_intermediates.py sweeps src/ for any
#: intermediates path that does not name a cell, and
#: tests/test_sq2_slopes.py pins these two against 10's own constants so the
#: spelling cannot drift from the producer's.
LR_PROFILE_TMPL: str = core_io.THRESHOLD_H3_LR_PROFILE_FILENAME_TMPL
PANEL_TMPL: str = core_io.THRESHOLD_H3_PANEL_FILENAME_TMPL

# =============================================================
# SCOPE B ADMISSIBILITY (author decision D3, 2026-08-24)
# =============================================================

#: The regime floor INSIDE the sub-sample stays the production 5 % (decision 1b):
#: the sub-sample is a sample, and the rule that makes a split admissible does not
#: change because the sample is smaller. Taken from 10 at call time, not copied.
#: Testability is a SEPARATE gate, below.
SECOND_MIN_N_UPPER: int = 2000
SECOND_MIN_PER_SUBREGIME: int = 300
SECOND_NOT_TESTABLE: str = "not testable"

# =============================================================
# HEADER COMMENTS (written into the CSVs themselves)
# =============================================================

SLOPES_SUMMARY_HEADER_COMMENT: str = (
    "# threshold_h3_slopes_summary.csv - the regime slopes across the WHOLE HLS\n"
    "# confidence set, one row per cell. Companion to the per-gamma parquet\n"
    "# threshold_h3_slopes_over_set.parquet.\n"
    "#\n"
    "# The set is the acceptance on the FULL Stage-2 grid (not the 49-point\n"
    "# bootstrap grid of threshold_h3_hls_grid.csv), pinned exactly against\n"
    "# threshold_h3_hls_set.csv's hull, measure and component count.\n"
    "#\n"
    "# *_at_tau        the value at the cell's own tau_hat; reproduces\n"
    "#                 threshold_h3_summary.csv to < 1e-10.\n"
    "# *_min / *_max   the ENVELOPE over every accepted gamma. An envelope is a\n"
    "#                 range of point estimates across candidate thresholds. It is\n"
    "#                 NOT a confidence interval and has no coverage claim.\n"
    "#\n"
    "# share_sign      DESCRIPTIVE SENSITIVITY, NOT INFERENCE. The share of\n"
    "# share_sign_p05  accepted gamma at which (beta_above > 0 AND delta_beta > 0)\n"
    "#                 holds point-wise, and at which both additionally have\n"
    "#                 one-sided HC0 p < 0.05. The accepted gamma are neither\n"
    "#                 independent nor equally likely, and each p-value treats its\n"
    "#                 own gamma as KNOWN (Hansen 2000, Lemma A.12). Read as\n"
    "#                 'the pattern holds at this share of accepted grid points'\n"
    "#                 and as nothing more. NO H3 VERDICT IS RECOMPUTED OR\n"
    "#                 RESTATED HERE; the verdicts live in threshold_h3_summary.csv.\n"
    "#\n"
    "# hls_full_support  carried over from threshold_h3_hls_set.csv. TRUE means the\n"
    "#                 confidence set is the entire admissible support, so the\n"
    "#                 envelope below spans every candidate threshold the grid\n"
    "#                 allows and the set places no restriction at all. The five\n"
    "#                 such cells are computed and reported like the rest, and\n"
    "#                 flagged so no reader mistakes a full-support envelope for\n"
    "#                 an informative one.\n")

SECOND_THRESHOLD_HEADER_COMMENT: str = (
    "# threshold_h3_second_threshold.csv - is there a SECOND threshold inside the\n"
    "# upper regime? Production Stage-1 existence test (Hansen sup-LM, wild\n"
    "# heteroskedasticity-consistent bootstrap) run on the sub-sample q > tau_hat,\n"
    "# for the three thesis-primary cells only.\n"
    "#\n"
    "# LABELLED EXTENSION - IT NEVER ENTERS ANY VERDICT. Same standing as the\n"
    "# Stage-4B level-jump test: reported, labelled, and read by no verdict rule.\n"
    "#\n"
    "# CONDITIONING CAVEAT. The sub-sample is defined by q > tau_hat, and tau_hat\n"
    "# was itself chosen on this data by minimising SSE over a grid. Everything\n"
    "# below is therefore POST-SELECTION: the bootstrap null distribution is built\n"
    "# inside a sub-sample that the first threshold search already picked out, and\n"
    "# p_boot does not correct for that. It is evidence about the shape of the\n"
    "# upper regime, not a calibrated test of 'two thresholds'.\n"
    "#\n"
    "# ADMISSIBILITY (author decision D3, 2026-08-24). The regime floor stays 5 %\n"
    "# OF THE SUB-SAMPLE on both sides. A cell is testable iff n_upper >= 2000 AND\n"
    "# the 5 % floor leaves >= 300 tracts per sub-regime; otherwise the row reads\n"
    "# 'not testable' and NO test was run.\n"
    "#\n"
    "# tau2_hat is populated ONLY where p_boot < 0.05, and is a DESCRIPTIVE POINT:\n"
    "# no confidence interval and no set is computed for it.\n")


# =============================================================
# READING THE COMMITTED ARTEFACTS
# =============================================================

def read_exact(path: str, **kwargs: Any) -> pd.DataFrame:
    """Read a committed CSV so that its floats compare EXACTLY to what was
    written.

    pandas' default CSV float parser is fast but not round-trip exact. That is
    invisible in a plot and fatal in an `==` assert: the Part E checks against
    threshold_h3_hls_set.csv fail in all twelve cells under the default parser
    and pass in all twelve under round-trip (13_figures._read_exact). Every read in
    this module goes through here so no call site can forget.
    """
    return pd.read_csv(path, float_precision="round_trip", **kwargs)


def cell_key(row: Any) -> tuple[str, str, str]:
    """The (threshold_variable, outcome, specification) identity of one cell.

    *row* is a set, summary or grid row. Returns the triple of strings."""
    return (str(row["threshold_variable"]), str(row["outcome"]),
            str(row["specification"]))


_THRESHOLD_MODULE: Any | None = None


def _threshold_module() -> Any:
    """10_SQ2_threshold, loaded once. core_io.load_sibling executes the module on
    every call, so the loaded module is kept."""
    global _THRESHOLD_MODULE  # noqa: PLW0603 - module state set once by main()
    if _THRESHOLD_MODULE is None:
        import core_io
        _THRESHOLD_MODULE = core_io.load_sibling(
            "10_SQ2_threshold.py", "_sq2_threshold_for_sq2_slopes")
    return _THRESHOLD_MODULE


def intermediates_stem(row: Any) -> str:
    """The cell's filename fragment, built by 10's own intermediates_stem().

    Until CL-1 B4 (2026-09-16) this re-spelled 10's format string; it now asks
    the producer, so the two cannot drift.
    """
    return _threshold_module().intermediates_stem(
        str(row["outcome"]), str(row["threshold_variable"]),
        str(row["specification"]))


# =============================================================
# THE ACCEPTED SET, REBUILT AND PINNED
# =============================================================

def accepted_set_for_cell(
    hls_mod: Any, set_row: Any, summary_row: Any, grid_sub: pd.DataFrame,
    proc_dir: str,
) -> dict[str, Any]:
    """Rebuild ONE cell's full-grid HLS acceptance, and pin it to the set table.

    THE ROUTE IS PART E's, NOT A NEW ONE (13_figures.py, sq2t Figure 6):

        QLR_n(gamma)/xi_hat = n (SSE(gamma) - SSE(tau_hat)) / SSE(tau_hat) / xi_hat

    with SSE read off the cell's committed LR-profile parquet (which carries the
    full Stage-2 grid), n from threshold_h3_summary.csv, xi_hat and tau_hat from
    threshold_h3_hls_set.csv, and the critical value linearly interpolated from
    the 49 bootstrap grid points. `accepted` is the comparison of the two.

    WHY SSE AND NOT lr_homosk. The profile also carries lr_homosk, which IS
    QLR_n algebraically -- but it is NaN in the three cells where Hansen's
    eta_hat_sq estimate failed, and `sse` survives in all twelve. One route for
    every cell, no branch.

    Four EXACT (==) asserts follow: hull low, hull high, component count and
    measure, each against threshold_h3_hls_set.csv. A slope sweep over a set that
    disagreed with the table defining it would be worse than no sweep.

    *hls_mod* is the loaded sq2_hls module, *set_row* the cell's
    threshold_h3_hls_set.csv row, *summary_row* its threshold_h3_summary.csv
    row, *grid_sub* its 49 bootstrap grid rows and *proc_dir* where the LR
    profile is read. Returns {gamma, accepted, components, component_id,
    qlr_scaled, crit_on_grid, tau_hat, n_tracts, hull_low, hull_high, measure,
    curve_max_abs_diff}.
    """
    stem = intermediates_stem(set_row)
    prof_path = os.path.join(proc_dir, LR_PROFILE_TMPL.format(stem=stem))
    prof = pd.read_parquet(prof_path, columns=["gamma", "sse"])
    gamma = prof["gamma"].to_numpy(dtype=float)
    sse = prof["sse"].to_numpy(dtype=float)

    n = int(summary_row["n_tracts"])
    tau_hat = float(set_row["tau_hat"])
    xi = float(set_row["xi_hat"])
    sse_tau = float(sse[int(np.argmin(np.abs(gamma - tau_hat)))])
    qlr_scaled = n * (sse - sse_tau) / sse_tau / xi

    g_sub = grid_sub.sort_values("gamma_j")
    crit = np.interp(gamma, g_sub["gamma_j"].to_numpy(dtype=float),
                     g_sub["bootstrap_q95"].to_numpy(dtype=float))
    accepted = qlr_scaled <= crit

    # --- PIN 0: the derived curve reproduces the producer's own qlr_scaled ----
    at_nodes = np.interp(g_sub["gamma_j"].to_numpy(dtype=float), gamma, qlr_scaled)
    d_curve = float(np.max(np.abs(at_nodes - g_sub["qlr_scaled"].to_numpy(dtype=float))))
    if not d_curve <= 1e-8:
        raise AssertionError(
            "%s: the sse-derived QLR/xi disagrees with threshold_h3_hls_grid.csv "
            "by %.3e (tolerance 1e-08); n=%d, sse(tau_hat)=%r"
            % (cell_key(set_row), d_curve, n, sse_tau))

    if not accepted.any():
        raise AssertionError(
            "%s: rebuilt HLS set is EMPTY; the set table reports %d component(s)"
            % (cell_key(set_row), int(set_row["hls_n_components"])))

    comps = hls_mod.mask_components(gamma, accepted)
    hull_lo = float(gamma[accepted].min())
    hull_hi = float(gamma[accepted].max())
    measure = float(sum(hi - lo for lo, hi, _ in comps))

    # --- PINS 1-4: hull, components and measure, EXACTLY ---------------------
    for got, want, label in (
        (hull_lo, float(set_row["hls_set_low"]), "hull low"),
        (hull_hi, float(set_row["hls_set_high"]), "hull high"),
        (float(len(comps)), float(int(set_row["hls_n_components"])), "component count"),
        (measure, float(set_row["hls_set_width_pp"]), "measure"),
    ):
        if got != want:
            raise AssertionError(
                "%s: rebuilt %s %r != threshold_h3_hls_set.csv %r"
                % (cell_key(set_row), label, got, want))

    comp_id = component_ids(gamma, accepted, comps, cell_key(set_row))

    # --- D5 cross-check: the 49-point view must lie inside the full-grid set --
    _cross_check_grid_view(g_sub, comps, cell_key(set_row))

    return {"gamma": gamma, "accepted": accepted, "components": comps,
            "component_id": comp_id, "qlr_scaled": qlr_scaled,
            "crit_on_grid": crit, "tau_hat": tau_hat, "n_tracts": n,
            "hull_low": hull_lo, "hull_high": hull_hi, "measure": measure,
            "curve_max_abs_diff": d_curve}


def component_ids(gamma: np.ndarray, accepted: np.ndarray,
                  comps: list[tuple[float, float, int]],
                  key: tuple[str, str, str]) -> np.ndarray:
    """1-based component number per grid point, 0 where the point is rejected.

    Ordered by gamma, which is the order `mask_components` walks the mask in, so
    component 1 is the lowest-gamma component. The ids are computed vectorised
    and then PINNED against mask_components' own (lo, hi, n) triples, so the two
    cannot drift: mask_components stays the single definition of a component and
    this function only labels rows with it.

    *gamma* is the grid, *accepted* the acceptance per point, *comps*
    mask_components' (lo, hi, n) triples and *key* the cell (in an error).
    """
    acc = np.asarray(accepted, dtype=bool)
    starts = acc & ~np.concatenate(([False], acc[:-1]))
    ids = np.where(acc, np.cumsum(starts), 0).astype(int)

    if int(ids.max()) != len(comps):
        raise AssertionError(
            "%s: derived %d component id(s) but mask_components found %d"
            % (key, int(ids.max()), len(comps)))
    for c, (lo, hi, n_pts) in enumerate(comps, start=1):
        sel = ids == c
        if int(sel.sum()) != int(n_pts):
            raise AssertionError(
                "%s: component %d has %d point(s), mask_components says %d"
                % (key, c, int(sel.sum()), int(n_pts)))
        if float(gamma[sel].min()) != float(lo) or float(gamma[sel].max()) != float(hi):
            raise AssertionError(
                "%s: component %d spans [%r, %r], mask_components says [%r, %r]"
                % (key, c, float(gamma[sel].min()), float(gamma[sel].max()), lo, hi))
    return ids


def _cross_check_grid_view(g_sub: pd.DataFrame,
                           comps: list[tuple[float, float, int]],
                           key: tuple[str, str, str]) -> None:
    """Every accepted row of the 49-point bootstrap view must fall inside one of
    the full-grid components (author decision D5, 2026-08-24).

    The two objects are computed differently -- the view interpolates QLR onto
    the coarse grid and compares there, the set compares on the full grid -- so
    they are not required to agree point for point in the other direction. But a
    coarse point the producer accepted that lands OUTSIDE every component of the
    rebuilt set would mean the two disagree about where the set IS, which is the
    failure worth catching.
    """
    acc_view = g_sub[g_sub["accepted"].astype(bool)]["gamma_j"].to_numpy(dtype=float)
    outside = [float(g) for g in acc_view
               if not any(lo <= g <= hi for lo, hi, _ in comps)]
    if outside:
        raise AssertionError(
            "%s: %d accepted gamma_j of threshold_h3_hls_grid.csv fall outside "
            "every component of the rebuilt full-grid set: %r"
            % (key, len(outside), outside[:5]))


# =============================================================
# SCOPE A: THE SLOPE SWEEP
# =============================================================

#: The nine slope columns a refit at tau_hat must reproduce from
#: threshold_h3_summary.csv. Named here so the runner, the artefact and the test
#: compare the SAME list.
PIN_COLUMNS: tuple[str, ...] = (
    "beta_below", "beta_above", "delta_beta",
    "delta_beta_se", "delta_beta_z", "slope_p_one_sided",
    "beta_above_se", "beta_above_z", "beta_above_p_one_sided",
)
PIN_TOLERANCE: float = 1e-10


def cell_design(tr: Any, df: pd.DataFrame, summary_row: Any
                ) -> dict[str, Any]:
    """The cell's estimation sample and design, from 10's own builders.

    prepare_cell_sample -> controls_for -> the (y, q, X) the production run fit.
    Nothing here selects rows or columns on its own.

    *tr* is the loaded 10_SQ2_threshold module, *df* the analysis frame,
    *summary_row* the cell's summary row. Returns {sub, y, q, X, x_names,
    controls, outcome, q_col}.
    """
    outcome = str(summary_row["outcome"])
    q_col = str(summary_row["threshold_variable_column"])
    spec = str(summary_row["specification"])
    controls: list[str] = tr.controls_for(outcome, spec)
    sub, _meta = tr.prepare_cell_sample(df, outcome, q_col, controls)
    y = sub[outcome].to_numpy(dtype=float)
    q = sub[q_col].to_numpy(dtype=float)
    X = (sub[controls].to_numpy(dtype=float) if controls
         else np.empty((len(sub), 0), dtype=float))
    x_names: list[str] | None = controls or None
    return {"sub": sub, "y": y, "q": q, "X": X, "x_names": x_names,
            "controls": controls, "outcome": outcome, "q_col": q_col}


def assert_matches_committed_panel(design: dict[str, Any], summary_row: Any,
                                   proc_dir: str) -> dict[str, Any]:
    """STOP-assert (author decision D2, 2026-08-24): the rebuilt sample IS the
    committed one.

    The per-cell panel parquet carries unit_id (the C20 unit key), the outcome
    value and q for every unit the production run fit -- but NOT the controls, which 10 computes in
    flight. So the sample has to be rebuilt to get a design at all, and the
    rebuild has to be proved identical to what was committed. Compared exactly,
    in row order: same tracts, same order, same y, same q.

    *design* is cell_design's result, *summary_row* the cell's summary row and
    *proc_dir* where the panel parquet is read. Raises AssertionError on any
    difference; returns {n_tracts}.
    """
    stem = intermediates_stem(summary_row)
    panel = pd.read_parquet(
        os.path.join(proc_dir, PANEL_TMPL.format(stem=stem)),
        columns=["unit_id", "outcome_value", "fiar"])
    sub = design["sub"]
    key = cell_key(summary_row)

    if len(sub) != len(panel):
        raise AssertionError(
            "%s: rebuilt sample has %d tracts, the committed panel has %d"
            % (key, len(sub), len(panel)))
    if int(summary_row["n_tracts"]) != len(sub):
        raise AssertionError(
            "%s: rebuilt sample has %d tracts, threshold_h3_summary.csv says %d"
            % (key, len(sub), int(summary_row["n_tracts"])))

    got_fips = sub["unit_id"].to_numpy()
    want_fips = panel["unit_id"].to_numpy()
    if not np.array_equal(got_fips, want_fips):
        n_diff = int((got_fips != want_fips).sum())
        raise AssertionError(
            "%s: rebuilt sample disagrees with the committed panel on unit_id in "
            "%d row(s) (same length, so this is order or membership)"
            % (key, n_diff))
    for label, got, want in (
        ("outcome_value", design["y"], panel["outcome_value"].to_numpy(dtype=float)),
        ("q", design["q"], panel["fiar"].to_numpy(dtype=float)),
    ):
        if not np.array_equal(got, want):
            d = float(np.max(np.abs(got - want)))
            raise AssertionError(
                "%s: rebuilt %s differs from the committed panel (max abs diff "
                "%.3e); the sweep would describe a different sample"
                % (key, label, d))
    return {"n_tracts": len(sub)}


def slope_row_at(tr: Any, design: dict[str, Any], gamma: float) -> dict[str, Any]:
    """Refit the cell's production model at ONE gamma and read off the slopes.

    fit_regime_ols -> hc0_vcov -> regime_relationship, all 10's own. The slope
    quantities regime_relationship returns do not depend on its third argument
    (only the fitted-value discontinuity does), so passing *gamma* is exact for
    everything read here.
    """
    fit = tr.fit_regime_ols(design["y"], design["q"], design["X"], gamma,
                            design["x_names"])
    vcov = tr.hc0_vcov(fit["Z"], fit["resid"])
    rel = tr.regime_relationship(fit, vcov, gamma)
    below = design["q"] <= gamma
    row: dict[str, Any] = {
        "gamma": float(gamma),
        "n_below": int(below.sum()),
        "n_above": int((~below).sum()),
    }
    for c in PIN_COLUMNS:
        row[c] = float(rel[c])
    # The below-slope's own HC0 standard error is not a Stage-4A quantity, so
    # regime_relationship does not return it; the envelope of beta_below is
    # reported, so its SE belongs beside it.
    i_b1 = fit["names"].index("beta1")
    row["beta_below_se"] = float(np.sqrt(max(float(vcov[i_b1, i_b1]), 0.0)))
    return row


def slopes_over_set_for_cell(tr: Any, design: dict[str, Any],
                             accepted: dict[str, Any], summary_row: Any,
                             ) -> pd.DataFrame:
    """Scope A for ONE cell: refit at every accepted gamma.

    One row per accepted gamma. `is_tau_hat` marks the single row whose gamma is
    the cell's own tau_hat, which is what the summary's *_at_tau columns and the
    production-pin test read.

    *tr* is the loaded 10_SQ2_threshold module, *design* cell_design's result,
    *accepted* accepted_set_for_cell's, *summary_row* the cell's summary row. A
    singular fit is recorded (fit_ok False, the message in attrs["failures"]),
    not raised.
    """
    gamma = accepted["gamma"]
    mask = accepted["accepted"]
    comp_id = accepted["component_id"]
    tau_hat = accepted["tau_hat"]
    idx = np.flatnonzero(mask)
    i_tau = int(np.argmin(np.abs(gamma - tau_hat)))

    rows: list[dict[str, Any]] = []
    failures: list[str] = []
    for i in idx:
        g = float(gamma[i])
        ok = True
        try:
            row = slope_row_at(tr, design, g)
        except np.linalg.LinAlgError as exc:
            # Recorded, not swallowed: the runner hard-fails if any row is not
            # ok. Every accepted gamma comes off the admissible grid, which
            # already enforces the 5 % regime floor, so this is unreachable in
            # principle -- but one singular fit must not lose a whole sweep, and
            # it must not pass silently either.
            ok = False
            failures.append("gamma=%r: %s" % (g, exc))
            row = {"gamma": g, "n_below": int((design["q"] <= g).sum()),
                   "n_above": int((design["q"] > g).sum()),
                   "beta_below_se": float("nan")}
            for c in PIN_COLUMNS:
                row[c] = float("nan")
        row["component_id"] = int(comp_id[i])
        row["fit_ok"] = ok
        row["is_tau_hat"] = bool(i == i_tau)
        rows.append(row)

    out = pd.DataFrame(rows)
    out["threshold_variable"] = str(summary_row["threshold_variable"])
    out["outcome"] = str(summary_row["outcome"])
    out["specification"] = str(summary_row["specification"])
    out["intermediates_stem"] = intermediates_stem(summary_row)
    out["tau_hat"] = float(tau_hat)
    if failures:
        out.attrs["failures"] = failures
    return out


def summarise_cell(over_set: pd.DataFrame, set_row: Any, summary_row: Any,
                   accepted: dict[str, Any]) -> dict[str, Any]:
    """Scope A artefact 2: ONE row per cell.

    Values at tau_hat, the envelope over the accepted set, and the two
    descriptive shares. No verdict, and no restatement of one.

    *over_set* is slopes_over_set_for_cell's frame, *set_row* and
    *summary_row* the cell's rows, *accepted* accepted_set_for_cell's result.
    Returns the row as a dict.
    """
    at_tau = over_set[over_set["is_tau_hat"]]
    if len(at_tau) != 1:
        raise AssertionError(
            "%s: %d rows flagged is_tau_hat, expected exactly 1"
            % (cell_key(summary_row), len(at_tau)))
    tau_row = at_tau.iloc[0]

    sign_ok = (over_set["beta_above"] > 0) & (over_set["delta_beta"] > 0)
    p05_ok = (sign_ok
              & (over_set["beta_above_p_one_sided"] < 0.05)
              & (over_set["slope_p_one_sided"] < 0.05))
    n_acc = int(len(over_set))

    out: dict[str, Any] = {
        "threshold_variable": str(summary_row["threshold_variable"]),
        "outcome": str(summary_row["outcome"]),
        "specification": str(summary_row["specification"]),
        "primary_specification": bool(summary_row["primary_specification"]),
        "is_thesis_primary_cell": bool(summary_row["is_thesis_primary_cell"]),
        "intermediates_stem": intermediates_stem(summary_row),
        "n_tracts": int(summary_row["n_tracts"]),
        "tau_hat": float(accepted["tau_hat"]),
        "hls_set_low": float(set_row["hls_set_low"]),
        "hls_set_high": float(set_row["hls_set_high"]),
        "hls_set_width_pp": float(set_row["hls_set_width_pp"]),
        "hls_n_components": int(set_row["hls_n_components"]),
        "hls_full_support": bool(set_row["hls_full_support"]),
        "n_accepted_gamma": n_acc,
        "n_grid_candidates": int(accepted["gamma"].size),
    }
    for c in ("beta_below", "beta_above", "delta_beta"):
        out["%s_at_tau" % c] = float(tau_row[c])
        out["%s_min" % c] = float(over_set[c].min())
        out["%s_max" % c] = float(over_set[c].max())
    out["share_sign"] = float(sign_ok.mean())
    out["share_sign_p05"] = float(p05_ok.mean())
    out["n_sign"] = int(sign_ok.sum())
    out["n_sign_p05"] = int(p05_ok.sum())
    out["shares_are"] = ("descriptive sensitivity over the accepted set; NOT "
                         "inference and NOT an H3 verdict")
    return out


def assert_tau_hat_pin(over_set: pd.DataFrame, summary_row: Any,
                       tol: float = PIN_TOLERANCE) -> dict[str, float]:
    """The refit at tau_hat must reproduce threshold_h3_summary.csv.

    Nine slope columns to *tol* (default 1e-10), n_below and n_above exactly.
    This is what proves the sweep is the production model refitted at other
    thresholds rather than a lookalike.

    *over_set* is slopes_over_set_for_cell's frame, *summary_row* the cell's
    summary row. Raises AssertionError on a miss; returns {column: |diff|}.
    """
    row = over_set[over_set["is_tau_hat"]].iloc[0]
    key = cell_key(summary_row)
    worst: dict[str, float] = {}
    for c in PIN_COLUMNS:
        got, want = float(row[c]), float(summary_row[c])
        d = abs(got - want)
        worst[c] = d
        if not d <= tol:
            raise AssertionError(
                "%s: refit at tau_hat gives %s = %r, threshold_h3_summary.csv "
                "says %r (|diff| %.3e > %.0e)" % (key, c, got, want, d, tol))
    for c in ("n_below", "n_above"):
        if int(row[c]) != int(summary_row[c]):
            raise AssertionError(
                "%s: refit at tau_hat gives %s = %d, threshold_h3_summary.csv "
                "says %d" % (key, c, int(row[c]), int(summary_row[c])))
    return worst


# =============================================================
# SCOPE B: A SECOND THRESHOLD IN THE UPPER REGIME
# =============================================================

def second_threshold_for_cell(tr: Any, design: dict[str, Any], summary_row: Any,
                              n_boot: int, seed: int) -> dict[str, Any]:
    """Production Stage-1 existence test on the sub-sample q > tau_hat.

    Same statistic, same wild heteroskedasticity-consistent bootstrap and the
    same B as production Stage 1; the grid is rebuilt by 10's own
    build_threshold_grid on the SUB-SAMPLE, so the 5 % regime floor is 5 % of the
    sub-sample (decision D3, 2026-08-24).

    Testability is decided BEFORE any test runs, and a cell that fails the gate
    is reported as 'not testable' with every statistic left empty -- never
    tested and then withheld.

    *tr* is the loaded 10_SQ2_threshold module, *design* cell_design's result,
    *summary_row* the cell's summary row; *n_boot* and *seed* drive the
    bootstrap. Returns the row as a dict.
    """
    tau_hat = float(summary_row["tau_hat"])
    q_all, y_all, X_all = design["q"], design["y"], design["X"]
    upper = q_all > tau_hat
    n_upper = int(upper.sum())

    out: dict[str, Any] = {
        "threshold_variable": str(summary_row["threshold_variable"]),
        "outcome": str(summary_row["outcome"]),
        "specification": str(summary_row["specification"]),
        "intermediates_stem": intermediates_stem(summary_row),
        "control_cols": "+".join(design["controls"]) if design["controls"] else "(none)",
        "tau_hat": tau_hat,
        "n_tracts": int(q_all.size),
        "n_upper": n_upper,
        "regime_floor_frac": float(tr.MIN_REGIME_FRAC),
        "floor_n_per_subregime": int(np.floor(tr.MIN_REGIME_FRAC * n_upper)),
        "min_n_upper_required": SECOND_MIN_N_UPPER,
        "min_per_subregime_required": SECOND_MIN_PER_SUBREGIME,
        "extension_status": ("labelled extension; conditional on estimated "
                             "tau_hat; post-selection; enters no verdict"),
    }

    floor_n = int(np.floor(tr.MIN_REGIME_FRAC * n_upper))
    if n_upper < SECOND_MIN_N_UPPER or floor_n < SECOND_MIN_PER_SUBREGIME:
        out.update({
            "testable": False,
            "not_testable_reason": (
                "n_upper=%d (need >= %d) and 5%% floor leaves %d per sub-regime "
                "(need >= %d)" % (n_upper, SECOND_MIN_N_UPPER, floor_n,
                                  SECOND_MIN_PER_SUBREGIME)),
            "status": SECOND_NOT_TESTABLE,
            "n_candidates": pd.NA, "floor_gamma_low": pd.NA,
            "floor_gamma_high": pd.NA, "supF": pd.NA, "p_boot": pd.NA,
            "B": pd.NA, "seed": pd.NA, "tau2_hat": pd.NA,
        })
        return out

    qu, yu = q_all[upper], y_all[upper]
    Xu = X_all[upper] if X_all.size else np.empty((n_upper, 0), dtype=float)
    grid = tr.build_threshold_grid(qu, tr.EXISTENCE_GRID_MAX_POINTS,
                                   tr.MIN_REGIME_FRAC)
    if len(grid) == 0:
        raise AssertionError(
            "%s: empty admissible grid on the upper sub-sample (n_upper=%d) "
            "although the testability gate passed" % (cell_key(summary_row), n_upper))

    res = tr.existence_test(yu, qu, Xu, grid, n_boot, seed)
    p_boot = float(res["existence_p"])
    out.update({
        "testable": True,
        "not_testable_reason": "",
        "status": "tested",
        "n_candidates": int(len(grid)),
        "floor_gamma_low": float(grid[0]),
        "floor_gamma_high": float(grid[-1]),
        "supF": float(res["supLM"]),
        "p_boot": p_boot,
        "B": int(res["n_boot"]),
        "seed": int(seed),
        # DESCRIPTIVE POINT, populated only on rejection. No CI, no set: the
        # location of a second threshold has no approved interval here.
        "tau2_hat": float(res["tau_at_sup"]) if p_boot < 0.05 else pd.NA,
    })
    return out
