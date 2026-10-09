#!/usr/bin/env python
"""sq2_trim_diagnostic.py - does the 15 % trim set the threshold? Measured.

PURPOSE   STANDALONE DIAGNOSTIC, not a pipeline stage: no numeric prefix, never
          invoked by a stage, and NOTHING downstream reads what it writes (its
          siblings in kind are sq2_eta_diagnostics.py, sq2_validate_hansen.py
          and sq2_build_durlauf_johnson.py). It measures the shape of SSE(gamma)
          over almost the whole support and reports where its minima are. It
          reports; it does not repair (see WHY IT EXISTS below).
INPUTS    data/processed/threshold_h3_panel_CDI_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CER_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_DII_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          output/tables/sq2/robustness/threshold_h3_robustness.csv  <- 10b
            the frozen FIAR bivariate panels; from the robustness table the trim_0.15_legacy row
            (reference eta_hat_sq and tau_hat)
OUTPUTS   output/figures/diagnostics/sq2_trim_lr_profile.png
          output/tables/sq2/diagnostics/trim/sq2_trim_diagnostic_manifest.json
          output/tables/sq2/diagnostics/trim/sq2_trim_local_minima.csv
          output/tables/sq2/diagnostics/trim/sq2_trim_sensitivity.csv
          output/tables/sq2/diagnostics/trim/sq2_trim_sse_profile_CDI.parquet
          output/tables/sq2/diagnostics/trim/sq2_trim_sse_profile_CER.parquet
          output/tables/sq2/diagnostics/trim/sq2_trim_sse_profile_DII.parquet
            the manifest (D4.1, F-50) records inputs, outputs and the figure's sha256
RUN       python src/sq2_trim_diagnostic.py
          python src/sq2_trim_diagnostic.py --no-write     # compute and print only
          after 10_SQ2_threshold.py --mode final AND 10b_SQ2_robustness.py (D-B):
          before 10b it raises, naming the missing row, rather than falling back
          to the production summary.
CONTENTS  panels and the production constants   load_panel
          TASK 1 - SSE and LR profile           sse_profile
          TASK 2 - local minima                 local_minimum_indices
          TASK 3 - the trim ladder              trim_ladder_row
          TASK 4 - figure                       make_figure
CONTRACT  Calls build_threshold_grid_hansen_trim() by name (D-B); asserts the
          ladder's 0.15 rung reproduces the pre-D-B production grid;
          eta_hat_sq is READ, never re-estimated. The rationale follows.
REGISTER  D-B; D8; the SQ2 status report of 2026-08-20; D4.1 (F-50)

WHY IT EXISTS
-------------
The SQ2 status report of 2026-08-20 put three facts next to each other:

  * under 10b's `trim_0.10` variant tau_hat moves from 0.0101 to 0.0190 (CDI)
    and from 0.0083 to 0.0187 (DII);
  * the PRIMARY grid, at TRIM_FRACTION = 0.15, ends at 0.0167 -- so 0.019 is not
    a threshold the primary search was allowed to consider at all;
  * CDI's accepted LR set has its upper outer bound sitting exactly at that
    grid edge, and the eta-diagnostic of the same day shows CDI's two regime
    lines crossing near q ~ 0.019.

Those are consistent with ONE measurable hypothesis: SSE(gamma) has a second
minimum, possibly a DEEPER one, at a gamma the 15 % trim excludes. If it does,
then tau_hat ~ 0.010 is the argmin of a truncated objective -- a local minimum
induced by a convention -- and every downstream stage that conditions on
tau_hat (Stage 3 regimes, Stage 4A slope test, Stage 5 verdict) inherits that
conditioning.

This script measures the shape of SSE(gamma) over almost the whole support and
reports where its minima are. It reports. It does not repair:

    NO constant of 10_SQ2_threshold or 10b_SQ2_robustness is changed. NO grid
    rule is changed. NO artefact of either stage is rewritten. NO tau_hat is
    re-estimated INTO the pipeline, no regime coefficient is refitted into it,
    and nothing here is read by anything else.

If the deeper minimum is real, that is a FINDING about what TRIM_FRACTION is
doing on this data. The remedy is not in this file and this file does not
propose one.

THE DIAGNOSTIC SETTING, NAMED
-----------------------------
Every grid in this file is built by build_threshold_grid_hansen_trim(), which
admits a candidate under exactly two rules: Hansen's count trim,
floor(n*trim) <= cqq <= floor(n*(1-trim)), and the regime floor
min_regime_frac. `max_points` is a COMPUTATIONAL cap only and is None
throughout here, as it is for the production point estimator.

IT NAMES THE LEGACY FUNCTION DELIBERATELY (D-B, 2026-08-20). The PIPELINE grid
rule, build_threshold_grid(), no longer takes a trim at all -- production
admissibility is the regime floor alone. This diagnostic's whole subject is what
the trim did, so it must keep calling the trimmed rule explicitly; calling the
pipeline's would measure the thing that replaced the subject.

To see the objective almost everywhere, Task 1 sets BOTH rules to 1 %:

    build_threshold_grid_hansen_trim(q, trim_fraction=0.01, max_points=None,
                                     min_regime_frac=0.01)

The regime floor is relaxed identically to the trim because leaving it at the
pre-D-B production 0.10 would silently re-impose a 10 % trim and the 1 % support
would be a fiction. Both relaxations are DIAGNOSTIC settings, live only inside
this file, and are what make the excluded region visible.

The trim ladder in Task 3 uses min_regime_frac = min(trim, LEGACY_MIN_REGIME_FRAC)
for the same reason. At trim 0.20, 0.15 and 0.10 that is EXACTLY the PRE-D-B
production rule -- the trim binds first and the regime floor never does -- which
is asserted at run time (_assert_production_grid_reproduced), so the three rungs
that overlapped production are known to be its own grids. LEGACY_TRIM and
LEGACY_MIN_REGIME_FRAC are frozen literals here rather than reads of
10_SQ2_threshold, whose TRIM_FRACTION is now deleted and whose MIN_REGIME_FRAC
is now 0.05.

NOTHING IS REFITTED FROM RAW DATA
---------------------------------
Every number starts from the FROZEN panels data/processed/threshold_h3_panel_
{CER,CDI,DII}_FIAR_bivariate.parquet -- the exact (fiar, outcome_value) pairs the production
run used -- and eta_hat_sq is READ from the trim_0.15_legacy row of
threshold_h3_robustness.csv, never re-estimated. That row is the PRE-D-B
primary: since D-B (2026-08-20) production no longer uses a trim at all, so
the production summary is the wrong reference for a diagnostic about the trim
(see load_primary_summary). The primary model is bivariate, so X is (n, 0).
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from typing import Any

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")                       # no display; write PNG only
import matplotlib.pyplot as plt  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BASE_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import core_io  # noqa: E402
import labels as GL  # noqa: E402

# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

TABLES_DIR = os.path.join(RUN_ROOT, "output", "tables", "sq2", "diagnostics", "trim")
FIGURES_DIR = os.path.join(BASE_DIR, "output", "figures", "diagnostics")
# WHICH CELL (made explicit 2026-08-21). The legacy-trim comparison is against
# the FIAR BIVARIATE fit, which is the cell 10 used to write intermediates for
# and which this file therefore silently read. Pinned, not moved: the frozen
# numbers here are bivariate-cell numbers.
TRIM_CANDIDATE, TRIM_SPEC = "FIAR", "bivariate"
# ONE literal, not a concatenation: the cell has to be readable in the string
# that names the file, or a reader (and tests/test_sq2_intermediates.py's sweep)
# cannot tell which fit this template resolves to. {outcome} stays a runtime
# placeholder; the cell is baked in.
PANEL_TMPL = os.path.join(
    RUN_ROOT, "data", "processed",
    core_io.THRESHOLD_H3_PANEL_FILENAME_TMPL.format(
        stem=f"{{outcome}}_{TRIM_CANDIDATE}_{TRIM_SPEC}"))
ROBUSTNESS_CSV = os.path.join(RUN_ROOT, "output", "tables", "sq2", "robustness",
                              core_io.THRESHOLD_H3_ROBUSTNESS_TABLE)

# The 10b variant that carries the PRE-D-B primary. This diagnostic's subject
# is what the 15% trim did, so its reference point has to be the run that used
# the trim -- which since D-B (2026-08-20) is no longer the production summary.
LEGACY_VARIANT: str = "trim_0.15_legacy"

OUTCOMES = ("CER", "CDI", "DII")

# --- diagnostic settings (see the header) -----------------------------------
DIAG_TRIM: float = 0.01          # 1 % on each side: the widest support measured
DIAG_MIN_REGIME_FRAC: float = 0.01

# THE PRE-D-B PRODUCTION RULE, as literals (2026-08-20).
# This diagnostic exists to measure what the 15 % trim did, so it must keep
# naming that rule after the pipeline stopped using it. Before D-B these were
# 10_SQ2_threshold.TRIM_FRACTION and .MIN_REGIME_FRAC; TRIM_FRACTION is now
# deleted and MIN_REGIME_FRAC is 0.05, so reading them from the module would
# silently re-point this diagnostic at the NEW grid and destroy the comparison
# that is its entire subject. They are frozen here instead.
LEGACY_TRIM: float = 0.15
LEGACY_MIN_REGIME_FRAC: float = 0.10
TRIM_LADDER: tuple[float, ...] = (0.20, 0.15, 0.10, 0.075, 0.05, 0.025, 0.01)
FLAG_TRIMS: tuple[float, ...] = (0.15, 0.10, 0.20)   # the inside_trim_* columns
N_DEEPEST_MINIMA: int = 10

_THRESHOLD_ALIAS = "_sq2_threshold_for_trim_diagnostic"


def load_threshold_stage():
    """The production stage, imported for its rules -- never for a re-run.

    core_io.load_sibling executes the module, which is side-effect-free because
    10_SQ2_threshold guards its pipeline behind `if __name__ == "__main__":`.
    """
    return core_io.load_sibling("10_SQ2_threshold.py", _THRESHOLD_ALIAS)


# ---------------------------------------------------------------------------
# panels and the production constants
# ---------------------------------------------------------------------------
def load_panel(outcome: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(y, q, X) for *outcome* from the frozen panel. X is (n, 0): the primary
    model is bivariate (10:3081), so there are no controls to carry.

    *outcome* is CER, CDI or DII."""
    d = pd.read_parquet(PANEL_TMPL.format(outcome=outcome))
    q = d["fiar"].to_numpy(dtype=float)
    y = d["outcome_value"].to_numpy(dtype=float)
    X = np.empty((len(d), 0), dtype=float)
    return y, q, X


def load_primary_summary() -> pd.DataFrame:
    """The TRIM-0.15 reference run, read and never written.

    Source of eta_hat_sq and of the tau_hat this diagnostic compares against.

    WHY THIS IS NOT threshold_h3_summary.csv ANY MORE (D-B, 2026-08-20).
    Until D-B the production primary WAS the trim-0.15 run, so reading the
    summary gave the right reference by coincidence of the two being the same
    thing. D-B retired the trim: production now uses a 5% regime floor and its
    tau_hat/eta_hat_sq are the new rule's. Reading them here would silently
    repoint a diagnostic whose entire subject is the OLD rule -- and would put
    the new tau into a column called `tau_hat_trim_0.15`, which would then be
    false on its face.

    The reference is therefore 10b's `trim_0.15_legacy` row, which is the
    pre-D-B primary reproduced bit-identically under the explicitly-named
    legacy rule (asserted in tests/test_sq2_cleanup.py). Both files are read at
    round-trip precision, and the legacy row carries eta_hat_sq to full width,
    so this substitution changes no digit of any artefact.
    """
    rob = pd.read_csv(ROBUSTNESS_CSV, float_precision="round_trip")
    legacy = rob[rob["variant"] == LEGACY_VARIANT]
    if legacy.empty:
        raise RuntimeError(
            f"{os.path.relpath(ROBUSTNESS_CSV, BASE_DIR)} has no "
            f"{LEGACY_VARIANT!r} row. That row IS this diagnostic's reference "
            f"point since D-B; without it there is nothing to compare the trim "
            f"ladder against. Run src/10b_SQ2_robustness.py first.")
    return legacy.set_index("outcome")


def _diag_min_regime_frac(tr, trim: float) -> float:
    """The regime floor used on the ladder: min(trim, MIN_REGIME_FRAC).

    For trim >= LEGACY_MIN_REGIME_FRAC this returns LEGACY_MIN_REGIME_FRAC,
    which was the production value BEFORE D-B and never binds there because the
    trim binds first -- so rungs 0.20 / 0.15 / 0.10 are the pre-D-B production
    grids. Below it the floor follows the trim down, which is the whole point
    of the lower rungs.
    """
    return float(min(trim, LEGACY_MIN_REGIME_FRAC))


def _assert_production_grid_reproduced(tr, q: np.ndarray, outcome: str) -> None:
    """The ladder's 0.15 rung must BE the production grid, element for element."""
    # D-B (2026-08-20): the production grid no longer uses a trim at all, so
    # "the production grid" this rung must reproduce is the PRE-D-B one --
    # Hansen's 15% trim with the 10% floor that was in force then. Both sides
    # therefore name build_threshold_grid_hansen_trim explicitly; neither can
    # drift onto the new rule, and the constants are literals here because the
    # module-level ones they used to read are gone.
    ladder = tr.build_threshold_grid_hansen_trim(
        q, LEGACY_TRIM, None, _diag_min_regime_frac(tr, LEGACY_TRIM))
    production = tr.build_threshold_grid_hansen_trim(
        q, LEGACY_TRIM, tr.GRID_MAX_POINTS, LEGACY_MIN_REGIME_FRAC)
    if not (ladder.shape == production.shape and np.array_equal(ladder, production)):
        raise AssertionError(
            f"{outcome}: the trim-0.15 rung is not the production grid "
            f"({ladder.size} vs {production.size} candidates)")


# ---------------------------------------------------------------------------
# TASK 1 -- SSE and LR profile over the widest admissible support
# ---------------------------------------------------------------------------
def sse_profile(tr, y: np.ndarray, q: np.ndarray, X: np.ndarray,
                grid: np.ndarray) -> np.ndarray:
    """SSE(gamma) over *grid*, by the production concentration routine.

    This is the same pair of calls estimate_threshold() makes (10:869-870); it
    is spelled out here only because the sequence itself is the object of
    interest, not the argmin.

    *tr* is the loaded 10_SQ2_threshold module, *y*, *q* and *X* the panel,
    *grid* the candidates. Returns the SSE per candidate.
    """
    prep = tr._prepare_incremental_concentration(q, X, grid)
    sse_seq, _ = tr._incremental_sse_sequence(prep, y)
    return np.asarray(sse_seq, dtype=float)


def build_profile(tr, outcome: str) -> pd.DataFrame:
    """Task 1: the per-candidate profile over the 1 % support.

    *tr* is the loaded 10_SQ2_threshold module, *outcome* the outcome. Returns
    one row per candidate: gamma, sse, lr_homosk, n_low, n_high and an
    inside_trim_<t> flag per FLAG_TRIMS."""
    y, q, X = load_panel(outcome)
    n = len(q)
    _assert_production_grid_reproduced(tr, q, outcome)

    grid = tr.build_threshold_grid_hansen_trim(q, DIAG_TRIM, None, DIAG_MIN_REGIME_FRAC)
    sse = sse_profile(tr, y, q, X, grid)
    sse_min = float(sse.min())

    # Depth below the GLOBAL minimum of this profile, in Hansen's homoskedastic
    # LR units (10:1525). At the profile's own argmin this is 0 by construction.
    lr_homosk = n * (sse - sse_min) / sse_min

    n_low = tr.low_regime_counts(q, grid).astype(np.int64)
    out = pd.DataFrame({
        "gamma": grid,
        "sse": sse,
        "lr_homosk": lr_homosk,
        "n_low": n_low,
        "n_high": n - n_low,
    })
    for t in FLAG_TRIMS:
        sub = tr.build_threshold_grid_hansen_trim(q, t, None, _diag_min_regime_frac(tr, t))
        out[f"inside_trim_{t:.2f}"] = np.isin(grid, sub)
    return out


# ---------------------------------------------------------------------------
# TASK 2 -- local minima
# ---------------------------------------------------------------------------
def local_minimum_indices(sse) -> np.ndarray:
    """Indices of the local minima of *sse*, ties merged.

    A run of exactly equal values is one minimum, represented by its FIRST
    index -- without that, a flat stretch would report as many minima as it has
    candidates. On the merged sequence a position is a local minimum when it is
    <= both neighbours; an endpoint is judged against its single neighbour, so a
    minimum sitting at the edge of the support is found rather than dropped.

    On [5, 3, 4, 2, 6, 1, 7] this returns [1, 3, 5].
    """
    v = np.asarray(sse, dtype=float)
    if v.size == 0:
        return np.empty(0, dtype=np.int64)
    if v.size == 1:
        return np.zeros(1, dtype=np.int64)

    # first index of each run of equal values
    starts = np.concatenate(([0], np.flatnonzero(v[1:] != v[:-1]) + 1)).astype(np.int64)
    vals = v[starts]
    if vals.size == 1:
        return starts[:1]

    left_ok = np.empty(vals.size, dtype=bool)
    right_ok = np.empty(vals.size, dtype=bool)
    left_ok[0] = True                       # endpoint: one-sided
    left_ok[1:] = vals[1:] <= vals[:-1]
    right_ok[-1] = True                     # endpoint: one-sided
    right_ok[:-1] = vals[:-1] <= vals[1:]
    return starts[left_ok & right_ok]


def deepest_local_minima(profile: pd.DataFrame, outcome: str,
                         tau_hat_primary: float, k: int = N_DEEPEST_MINIMA) -> pd.DataFrame:
    """Task 2: the *k* deepest local minima, deepest first.

    "Deepest" is smallest SSE, i.e. smallest lr_homosk, because lr_homosk is
    measured from the profile's global minimum. rank 1 is therefore the global
    argmin over the 1 % support.

    The two trailing columns carry the comparison the brief asks for, repeated
    on every row of the outcome so the file is readable on its own: the primary
    trim-0.15 tau_hat, and the LR height of the profile AT that tau_hat -- which
    is the LR distance from the 1 % global minimum to the primary estimate.

    *profile* is build_profile's frame, *outcome* labels the rows,
    *tau_hat_primary* is the trim-0.15 estimate. Returns up to *k* rows.
    """
    idx = local_minimum_indices(profile["sse"].to_numpy())
    sub = profile.iloc[idx].copy()
    sub = sub.sort_values("lr_homosk", kind="mergesort").head(k)
    sub.insert(0, "outcome", outcome)
    sub["rank"] = np.arange(1, len(sub) + 1, dtype=np.int64)

    j = int(np.argmin(np.abs(profile["gamma"].to_numpy() - tau_hat_primary)))
    sub["tau_hat_trim_0.15"] = tau_hat_primary
    sub["lr_at_tau_hat_trim_0.15"] = float(profile["lr_homosk"].to_numpy()[j])
    keep = ["outcome", "rank", "gamma", "lr_homosk", "inside_trim_0.15",
            "n_low", "n_high", "tau_hat_trim_0.15", "lr_at_tau_hat_trim_0.15"]
    return sub[keep].reset_index(drop=True)


# ---------------------------------------------------------------------------
# TASK 3 -- grid-bound contact along the trim ladder
# ---------------------------------------------------------------------------
def trim_ladder_row(tr, outcome: str, trim: float, profile: pd.DataFrame,
                    q: np.ndarray, eta_hat_sq: float) -> dict[str, Any]:
    """One (outcome, trim) row.

    SSE is READ OFF the Task-1 profile rather than recomputed: every ladder grid
    is a subset of the 1 % grid (asserted below), and SSE(gamma) depends on the
    candidate, never on which grid the candidate was searched in. So restricting
    the profile gives the same numbers estimate_threshold() would, and the
    trim-0.15 rung is checked against the frozen summary by the test suite.

    *tr* is the loaded 10_SQ2_threshold module, *outcome* and *trim* select
    the rung, *profile* is build_profile's frame, *q* the threshold variable and
    *eta_hat_sq* the primary run's. Returns the row as a dict: the estimate,
    the bound contact, the LR set and whether it covers the full support.
    """
    n = len(q)
    grid_t = tr.build_threshold_grid_hansen_trim(q, trim, None, _diag_min_regime_frac(tr, trim))
    gamma = profile["gamma"].to_numpy()
    sse = profile["sse"].to_numpy()

    mask = np.isin(gamma, grid_t)
    if int(mask.sum()) != grid_t.size:
        raise AssertionError(
            f"{outcome} trim={trim}: ladder grid is not a subset of the 1 % grid "
            f"({int(mask.sum())} of {grid_t.size} candidates matched)")

    g, s = gamma[mask], sse[mask]
    i_star = int(np.argmin(s))
    tau_hat = float(g[i_star])
    sse_tau = float(s[i_star])
    grid_min, grid_max = float(g[0]), float(g[-1])

    # Hansen's heteroskedastic LR set at the PRIMARY eta_hat_sq, read from the
    # frozen summary and not re-estimated (10:1528).
    lr_robust = (s - sse_tau) / eta_hat_sq
    accepted = lr_robust <= tr.LR_CRITICAL_VALUE
    ci_low = float(g[accepted].min()) if accepted.any() else float("nan")
    ci_high = float(g[accepted].max()) if accepted.any() else float("nan")

    # The trim bounds expressed as q-quantiles: the share of tracts at or below
    # the bound, under the same `q <= gamma` count rule the grid is built with.
    counts = tr.low_regime_counts(q, np.array([grid_min, grid_max], dtype=float))
    return {
        "outcome": outcome,
        "trim": trim,
        "n_tracts": n,
        "n_candidates": int(grid_t.size),
        "tau_hat": tau_hat,
        "grid_min": grid_min,
        "grid_max": grid_max,
        "tau_at_lower_bound": bool(tau_hat == grid_min),
        "tau_at_upper_bound": bool(tau_hat == grid_max),
        "lower_bound_quantile": float(counts[0]) / n,
        "upper_bound_quantile": float(counts[1]) / n,
        "fiar_at_lower_bound": grid_min,
        "fiar_at_upper_bound": grid_max,
        "eta_hat_sq": eta_hat_sq,
        "tau_ci_low": ci_low,
        "tau_ci_high": ci_high,
        "tau_ci_low_at_grid_min": bool(accepted.any() and ci_low == grid_min),
        "tau_ci_high_at_grid_max": bool(accepted.any() and ci_high == grid_max),
        "n_accepted": int(accepted.sum()),
        "covers_full_support": bool(accepted.all()),
    }


# ---------------------------------------------------------------------------
# TASK 4 -- figure
# ---------------------------------------------------------------------------
def make_figure(tr, profiles: dict[str, pd.DataFrame], minima: pd.DataFrame,
                path: str) -> None:
    """One panel per outcome: LR_homosk(gamma) over the 1 % support.

    Every number plotted comes from the Task-1 profile and the Task-2 table. The
    only literals are layout and the critical value, which is read from the
    stage rather than typed.

    *tr* is the loaded 10_SQ2_threshold module, *profiles* maps each outcome
    to build_profile's frame, *minima* is deepest_local_minima's table, *path*
    the PNG written. Returns nothing.
    """
    crit = float(tr.LR_CRITICAL_VALUE)
    fig, axes = plt.subplots(len(OUTCOMES), 1, figsize=(11, 12), sharex=False)

    for ax, outcome in zip(np.atleast_1d(axes), OUTCOMES, strict=False):
        p = profiles[outcome]
        g = p["gamma"].to_numpy()
        lr = p["lr_homosk"].to_numpy()
        inside = p["inside_trim_0.15"].to_numpy(dtype=bool)

        # the 15 % trim window, as the band the production search was confined to
        if inside.any():
            ax.axvspan(float(g[inside].min()), float(g[inside].max()),
                       color="tab:blue", alpha=0.10, zorder=0,
                       label="15 % trim window (production support)")

        ax.plot(g, lr, lw=0.9, color="0.25", zorder=2, label="LR$_{homosk}(\\gamma)$")
        ax.axhline(crit, color="tab:red", ls="--", lw=1.1, zorder=3,
                   # 10:1530 / Hansen (2000) eq. 'LR* <= c', c = -2 ln(1 - sqrt(0.95))
                   label=f"LR critical value = {crit:.2f}")

        m = minima[minima["outcome"] == outcome]
        m_in = m[m["inside_trim_0.15"]]
        m_out = m[~m["inside_trim_0.15"]]
        ax.scatter(m_in["gamma"], m_in["lr_homosk"], s=46, marker="o",
                   facecolor="none", edgecolor="tab:blue", lw=1.4, zorder=4,
                   label="local minimum, inside 15 % trim")
        ax.scatter(m_out["gamma"], m_out["lr_homosk"], s=58, marker="X",
                   color="tab:orange", zorder=5,
                   label="local minimum, OUTSIDE 15 % trim")

        # The two thresholds the diagnostic compares, both from the Task-2 table.
        tau_primary = float(m["tau_hat_trim_0.15"].iloc[0])
        lr_primary = float(m["lr_at_tau_hat_trim_0.15"].iloc[0])
        tau_global = float(m[m["rank"] == 1]["gamma"].iloc[0])
        ax.axvline(tau_primary, color="tab:blue", lw=1.2, zorder=3,
                   label=f"primary {GL.TAU_HAT} (trim 0.15) = {tau_primary:.4f}")
        ax.axvline(tau_global, color="tab:orange", lw=1.2, ls=":", zorder=3,
                   label=f"global argmin, 1 % support = {tau_global:.4f}")
        ax.scatter([tau_primary], [lr_primary], s=54, marker="o",
                   color="tab:blue", zorder=6)

        # y-range is layout: enough to show the critical value, every marker AND
        # the profile height at the primary tau_hat -- without the last term the
        # CER panel clips its whole trim window off the top and shows nothing.
        top = max(crit * 3.0, lr_primary * 1.15,
                  float(m["lr_homosk"].max()) * 1.15 if len(m) else 0.0)
        ax.set_ylim(0, top)
        ax.set_xlim(float(g.min()), float(g.max()))
        ax.set_ylabel("LR$_{homosk}$ above global min")
        ax.set_title(f"{GL.title(outcome) if outcome in GL.LABEL else outcome} — SSE profile over "
                     f"the 1 % support "
                     f"(n = {int(p['n_low'].iloc[0] + p['n_high'].iloc[0]):,})",
                     loc="left", fontsize=11)
        ax.grid(alpha=0.25, lw=0.5)
        ax.legend(fontsize=7.5, loc="upper right", framealpha=0.9)

    np.atleast_1d(axes)[-1].set_xlabel(f"{GL.label('gamma')}, {GL.label('FIAR', False)} (ratio)")
    fig.suptitle("SSE(γ) over the 1 % support and the 15 % trim window",
                 fontsize=12.5)
    fig.tight_layout(rect=(0, 0, 1, 0.98))
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------------------
MANIFEST_NAME: str = "sq2_trim_diagnostic_manifest.json"


def main(write: bool = True) -> int:
    """Entry point: the trim diagnostic (diagnostic only).

    Per outcome: the SSE profile over the 1 % support, its deepest local minima
    and the trim-ladder rows, printed. With *write* (default) also the profile
    parquets, sq2_trim_local_minima.csv, sq2_trim_sensitivity.csv, the figure
    and the manifest. Returns 0."""
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    started = time.time()
    tr = load_threshold_stage()
    summary = load_primary_summary()

    profiles: dict[str, pd.DataFrame] = {}
    minima_parts: list[pd.DataFrame] = []
    ladder_rows: list[dict[str, Any]] = []

    for outcome in OUTCOMES:
        _, q, _ = load_panel(outcome)
        eta = float(summary.loc[outcome, "eta_hat_sq"])
        tau_primary = float(summary.loc[outcome, "tau_hat"])

        p = build_profile(tr, outcome)
        profiles[outcome] = p
        minima_parts.append(deepest_local_minima(p, outcome, tau_primary))
        for trim in TRIM_LADDER:
            ladder_rows.append(trim_ladder_row(tr, outcome, trim, p, q, eta))

    minima = pd.concat(minima_parts, ignore_index=True)
    ladder = pd.DataFrame(ladder_rows)

    print("=== TASK 2 — deepest local minima of SSE(gamma) over the 1 % support ===")
    print(minima.to_string(index=False))
    print()
    print("=== TASK 3 — trim ladder ===")
    print(ladder.to_string(index=False))
    print()
    for outcome in OUTCOMES:
        p = profiles[outcome]
        j = int(np.argmin(p["sse"].to_numpy()))
        inside = bool(p["inside_trim_0.15"].to_numpy()[j])
        lr_at_primary = float(minima[minima["outcome"]
                                     == outcome]["lr_at_tau_hat_trim_0.15"].iloc[0])
        print(f"{outcome}: global minimum over the 1 % support at gamma="
              f"{float(p['gamma'].to_numpy()[j]):.6g}; inside the 15 % window: "
              f"{'yes' if inside else 'no'}; LR distance to the trim-0.15 argmin = "
              f"{lr_at_primary:.4g}")

    if write:
        os.makedirs(TABLES_DIR, exist_ok=True)
        os.makedirs(FIGURES_DIR, exist_ok=True)
        written: list[str] = []
        for outcome, p in profiles.items():
            path = os.path.join(TABLES_DIR, f"sq2_trim_sse_profile_{outcome}.parquet")
            p.to_parquet(path, index=False)
            written.append(core_io.project_relative(path, BASE_DIR))
        core_io.write_table(minima, TABLES_DIR, "sq2_trim_local_minima.csv", written, BASE_DIR)
        core_io.write_table(ladder, TABLES_DIR, "sq2_trim_sensitivity.csv", written, BASE_DIR)
        fig_path = os.path.join(FIGURES_DIR, "sq2_trim_lr_profile.png")
        make_figure(tr, profiles, minima, fig_path)
        written.append(core_io.project_relative(fig_path, BASE_DIR))
        # F-50 (D4.1): the diagnostic had no manifest at all, so neither its
        # inputs nor its figure were recorded anywhere.
        manifest = core_io.stage_manifest(
            analysis="SQ2 trim diagnostic: SSE(gamma) over the 1 % support and the trim ladder",
            script=os.path.basename(__file__), base_dir=BASE_DIR,
            input_paths=[PANEL_TMPL.format(outcome=o) for o in OUTCOMES] + [ROBUSTNESS_CSV],
            outputs=written, runtime_seconds=time.time() - started,
            git=core_io.git_state(BASE_DIR), seed=None,
            extra={"diagnostic_only": True,
                   "legacy_rule": {"trim": LEGACY_TRIM,
                                   "min_regime_frac": LEGACY_MIN_REGIME_FRAC},
                   "trim_ladder": list(TRIM_LADDER),
                   "figure_sha256": core_io.figure_hashes([fig_path], BASE_DIR)})
        core_io.write_manifest(os.path.join(TABLES_DIR, MANIFEST_NAME), manifest, BASE_DIR)
        print(f"\n[written] {os.path.relpath(TABLES_DIR, BASE_DIR)}"
              f" and {os.path.relpath(FIGURES_DIR, BASE_DIR)}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-write", action="store_true",
                    help="compute and print only; write no table and no figure")
    a = ap.parse_args()
    sys.exit(main(write=not a.no_write))
