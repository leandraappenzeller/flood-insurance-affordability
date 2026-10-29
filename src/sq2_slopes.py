"""Refit the H3 regime slopes at every gamma of the HLS confidence set.

10_SQ2_threshold.py reports the two regime slopes at tau_hat, but tau_hat
is one member of a confidence set (Hidalgo, Lee & Seo 2019, Stage 2b)
that is wide and disconnected in several cells. The module rebuilds each
cell's accepted set, refits the cell's production model at every
accepted gamma, and summarises the envelope of the three slope
quantities and the share of accepted gamma at which both directional
conditions hold. 10e_SQ2_slopes.py drives it and writes the two
artefacts whose names and header comment are defined here.

Notes
-----
The sweep touches no verdict: 10_SQ2_threshold.assign_h3_verdict assigns
the H3 verdicts once, and no artefact here carries a verdict column.
`share_sign` and `share_sign_p05` are descriptive sensitivity, not
inference. The accepted gamma are neither independent nor equally
likely, and each per-gamma p-value treats its gamma as known (Hansen
2000, Lemma A.12). The artefact header carries this caveat.

The sample, design, fit, covariance and slope quantities come from
10_SQ2_threshold.py's own functions and the acceptance rule from
sq2_hls, so the module holds no second definition of what was estimated.

The accepted set is the acceptance on the full Stage-2 grid, which is
what threshold_h3_hls_set.csv describes; the 49-point bootstrap view in
threshold_h3_hls_grid.csv does not reproduce it. The module rebuilds the
full-grid acceptance by the route of 13_figures.py Part E and pins it
exactly against the set table. Every CSV is read with
float_precision="round_trip", because pandas' default parser can land
1 ulp off the written value and the exact pins then fail.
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

#: One row per accepted gamma per cell. Parquet, not CSV: the twelve cells
#: contribute about 158k rows and only code reads the file.
SLOPES_OVER_SET_FILENAME: str = "threshold_h3_slopes_over_set.parquet"
#: One row per cell.
SLOPES_SUMMARY_FILENAME: str = "threshold_h3_slopes_summary.csv"

#: The two per-cell intermediates the module reads, spelled as 10 spells
#: them. `{stem}` names the cell, so a file of one cell cannot be read for
#: another; tests/test_sq2_slopes.py pins both against 10's constants.
LR_PROFILE_TMPL: str = core_io.THRESHOLD_H3_LR_PROFILE_FILENAME_TMPL
PANEL_TMPL: str = core_io.THRESHOLD_H3_PANEL_FILENAME_TMPL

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


# =============================================================
# READING THE COMMITTED ARTEFACTS
# =============================================================

def read_exact(path: str, **kwargs: Any) -> pd.DataFrame:
    """Read a committed CSV so that its floats equal the written values.

    Every CSV read in the module goes through this function, so no call
    site can fall back on pandas' default parser, which is not round-trip
    exact and breaks the `==` pins (see 13_figures._read_exact).

    Parameters
    ----------
    path : str
        Path to the CSV file.
    **kwargs
        Further keyword arguments for `pandas.read_csv`.

    Returns
    -------
    pandas.DataFrame
        The table, read with float_precision="round_trip".
    """
    return pd.read_csv(path, float_precision="round_trip", **kwargs)


def cell_key(row: Any) -> tuple[str, str, str]:
    """Return the identity of one cell.

    Parameters
    ----------
    row : pandas.Series or dict
        A set, summary or grid row.

    Returns
    -------
    tuple of str
        (threshold_variable, outcome, specification).
    """
    return (str(row["threshold_variable"]), str(row["outcome"]),
            str(row["specification"]))


_THRESHOLD_MODULE: Any | None = None


def _threshold_module() -> Any:
    """Return 10_SQ2_threshold, loaded once.

    core_io.load_sibling executes the module on every call, so the loaded
    module is kept.

    Returns
    -------
    module
        The loaded 10_SQ2_threshold module.
    """
    global _THRESHOLD_MODULE  # noqa: PLW0603 - module state set once by main()
    if _THRESHOLD_MODULE is None:
        import core_io
        _THRESHOLD_MODULE = core_io.load_sibling(
            "10_SQ2_threshold.py", "_sq2_threshold_for_sq2_slopes")
    return _THRESHOLD_MODULE


def intermediates_stem(row: Any) -> str:
    """Return the cell's filename fragment, built by 10's own function.

    Parameters
    ----------
    row : pandas.Series or dict
        A row with threshold_variable, outcome and specification.

    Returns
    -------
    str
        The stem from 10_SQ2_threshold.intermediates_stem.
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
    """Rebuild one cell's full-grid HLS acceptance and pin it to the set table.

    Parameters
    ----------
    hls_mod : module
        The loaded sq2_hls module.
    set_row : pandas.Series
        The cell's row of threshold_h3_hls_set.csv.
    summary_row : pandas.Series
        The cell's row of threshold_h3_summary.csv.
    grid_sub : pandas.DataFrame
        The cell's 49 bootstrap grid rows of threshold_h3_hls_grid.csv.
    proc_dir : str
        Directory that holds the cell's LR-profile parquet.

    Returns
    -------
    dict
        Keys gamma, accepted, components, component_id, qlr_scaled,
        crit_on_grid, tau_hat, n_tracts, hull_low, hull_high, measure and
        curve_max_abs_diff.

    Raises
    ------
    AssertionError
        If the rebuilt curve or set disagrees with the grid or set table.

    Notes
    -----
    The route is that of 13_figures.py Part E: QLR_n(gamma)/xi_hat =
    n (SSE(gamma) - SSE(tau_hat)) / SSE(tau_hat) / xi_hat on the full
    Stage-2 grid, against the critical value interpolated linearly from
    the 49 bootstrap points. It uses `sse`, not lr_homosk, because
    lr_homosk is NaN in the cells where Hansen's eta_hat_sq failed.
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

    _cross_check_grid_view(g_sub, comps, cell_key(set_row))

    return {"gamma": gamma, "accepted": accepted, "components": comps,
            "component_id": comp_id, "qlr_scaled": qlr_scaled,
            "crit_on_grid": crit, "tau_hat": tau_hat, "n_tracts": n,
            "hull_low": hull_lo, "hull_high": hull_hi, "measure": measure,
            "curve_max_abs_diff": d_curve}


def component_ids(gamma: np.ndarray, accepted: np.ndarray,
                  comps: list[tuple[float, float, int]],
                  key: tuple[str, str, str]) -> np.ndarray:
    """Return the 1-based component number of each grid point.

    Parameters
    ----------
    gamma : numpy.ndarray
        The grid, ascending.
    accepted : numpy.ndarray
        Boolean acceptance per grid point.
    comps : list of tuple of (float, float, int)
        The (lo, hi, n) triples of sq2_hls.mask_components.
    key : tuple of str
        The cell, used in error messages.

    Returns
    -------
    numpy.ndarray
        Component number per grid point, 0 where the point is rejected;
        component 1 has the lowest gamma.

    Raises
    ------
    AssertionError
        If the ids disagree with `comps`, the single definition of a
        component.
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
    """Check that every accepted point of the 49-point view lies in the set.

    The view compares on the coarse grid, so a rejected coarse point may lie
    inside the set; an accepted one outside it would be a disagreement.

    Parameters
    ----------
    g_sub : pandas.DataFrame
        The cell's bootstrap grid rows with gamma_j and accepted.
    comps : list of tuple of (float, float, int)
        The (lo, hi, n) triples of the rebuilt full-grid set.
    key : tuple of str
        The cell, used in the error message.

    Raises
    ------
    AssertionError
        If an accepted gamma_j lies outside every component.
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
#: threshold_h3_summary.csv; the runner, the artefact and the test share
#: this list.
PIN_COLUMNS: tuple[str, ...] = (
    "beta_below", "beta_above", "delta_beta",
    "delta_beta_se", "delta_beta_z", "slope_p_one_sided",
    "beta_above_se", "beta_above_z", "beta_above_p_one_sided",
)
PIN_TOLERANCE: float = 1e-10


def cell_design(tr: Any, df: pd.DataFrame, summary_row: Any
                ) -> dict[str, Any]:
    """Build the cell's estimation sample and design with 10's own builders.

    controls_for and prepare_cell_sample give the (y, q, X) the production
    run fit; the function selects no row or column on its own.

    Parameters
    ----------
    tr : module
        The loaded 10_SQ2_threshold module.
    df : pandas.DataFrame
        The analysis frame.
    summary_row : pandas.Series
        The cell's row of threshold_h3_summary.csv.

    Returns
    -------
    dict
        Keys sub, y, q, X, x_names, controls, outcome and q_col.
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
    """Check that the rebuilt sample equals the committed panel.

    The panel parquet lacks the controls, which 10 computes in flight, so
    the sample is rebuilt and compared exactly, in row order.

    Parameters
    ----------
    design : dict
        The result of `cell_design`.
    summary_row : pandas.Series
        The cell's row of threshold_h3_summary.csv.
    proc_dir : str
        Directory that holds the cell's panel parquet.

    Returns
    -------
    dict
        Key n_tracts, the sample size.

    Raises
    ------
    AssertionError
        If length, unit_id, outcome value or q differs.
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
    """Refit the cell's production model at one gamma and read the slopes.

    Parameters
    ----------
    tr : module
        The loaded 10_SQ2_threshold module.
    design : dict
        The result of `cell_design`.
    gamma : float
        The threshold to fit at.

    Returns
    -------
    dict
        Keys gamma, n_below, n_above, the PIN_COLUMNS and beta_below_se.

    Notes
    -----
    The slopes of 10's regime_relationship do not depend on its third
    argument (only the fitted-value discontinuity does), so passing
    `gamma` is exact for every value read here.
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
    # regime_relationship does not return the below-slope's HC0 standard
    # error; the envelope of beta_below is reported, so its SE goes beside it.
    i_b1 = fit["names"].index("beta1")
    row["beta_below_se"] = float(np.sqrt(max(float(vcov[i_b1, i_b1]), 0.0)))
    return row


def slopes_over_set_for_cell(tr: Any, design: dict[str, Any],
                             accepted: dict[str, Any], summary_row: Any,
                             ) -> pd.DataFrame:
    """Refit one cell at every accepted gamma.

    Parameters
    ----------
    tr : module
        The loaded 10_SQ2_threshold module.
    design : dict
        The result of `cell_design`.
    accepted : dict
        The result of `accepted_set_for_cell`.
    summary_row : pandas.Series
        The cell's row of threshold_h3_summary.csv.

    Returns
    -------
    pandas.DataFrame
        One row per accepted gamma. `is_tau_hat` marks the row at the
        cell's own tau_hat, which the summary's *_at_tau columns and the
        tau_hat pin read. A singular fit gives a row with fit_ok False and
        its message in attrs["failures"]; it is not raised.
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
            # Recorded, not swallowed: the runner fails if any row is not ok.
            # The admissible grid already enforces the regime floor, so this
            # should not happen, but one singular fit must not lose the sweep.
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
    """Summarise one cell's sweep in one row.

    Parameters
    ----------
    over_set : pandas.DataFrame
        The result of `slopes_over_set_for_cell`.
    set_row : pandas.Series
        The cell's row of threshold_h3_hls_set.csv.
    summary_row : pandas.Series
        The cell's row of threshold_h3_summary.csv.
    accepted : dict
        The result of `accepted_set_for_cell`.

    Returns
    -------
    dict
        The values at tau_hat, the envelope over the accepted set and the
        two descriptive shares; no verdict.

    Raises
    ------
    AssertionError
        If not exactly one row is flagged is_tau_hat.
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
    """Check that the refit at tau_hat reproduces threshold_h3_summary.csv.

    The check shows that the sweep refits the production model rather than
    a lookalike.

    Parameters
    ----------
    over_set : pandas.DataFrame
        The result of `slopes_over_set_for_cell`.
    summary_row : pandas.Series
        The cell's row of threshold_h3_summary.csv.
    tol : float, default PIN_TOLERANCE
        Absolute tolerance for the nine PIN_COLUMNS.

    Returns
    -------
    dict
        Absolute difference per pinned column.

    Raises
    ------
    AssertionError
        If a pinned column differs by more than `tol`, or n_below or
        n_above differs at all.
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
