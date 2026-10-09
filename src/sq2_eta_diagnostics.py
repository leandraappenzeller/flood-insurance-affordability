#!/usr/bin/env python
"""sq2_eta_diagnostics.py - what Hansen's nonpar=2 bandwidth is doing, measured

PURPOSE   STANDALONE DIAGNOSTIC, not a pipeline stage: no numeric prefix, never
          invoked by a stage, and NOTHING downstream reads what it writes (its
          siblings in kind are sq2_validate_hansen.py and
          sq2_build_durlauf_johnson.py). It sweeps the bandwidth over a family
          that BRACKETS the sensible range and reports eta_hat^2 along it, at
          both q scales. It reports; it does not repair (see WHY IT EXISTS).
INPUTS    data/processed/threshold_h3_lr_profile_CDI_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_CER_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_DII_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CDI_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CER_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_DII_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_residual_diagnostics_CDI_FIAR_bivariate.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_residual_diagnostics_CER_FIAR_bivariate.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_residual_diagnostics_DII_FIAR_bivariate.parquet
              <- 10_SQ2_threshold
            the FIAR bivariate cell's frozen artefacts of 10_SQ2_threshold.py --mode final
            (PANEL_SRC, RESID_SRC, LRPROF_SRC)
OUTPUTS   output/figures/diagnostics/sq2_eta_diag_CDI.png
          output/figures/diagnostics/sq2_eta_diag_CER.png
          output/figures/diagnostics/sq2_eta_diag_DII.png
          output/tables/sq2/diagnostics/eta_bandwidth/sq2_eta_bandwidth_CDI.csv
          output/tables/sq2/diagnostics/eta_bandwidth/sq2_eta_bandwidth_CER.csv
          output/tables/sq2/diagnostics/eta_bandwidth/sq2_eta_bandwidth_DII.csv
          output/tables/sq2/diagnostics/eta_bandwidth/sq2_eta_diagnostics_manifest.json
            and nowhere else: nothing under data/processed or sq2/primary
RUN       python src/sq2_eta_diagnostics.py [--outcomes CER,CDI,DII]; after 10.
CONTENTS  THE ONE FORMULA THIS FILE OWNS   nadaraya_watson_eta
          READING THE FROZEN ARTEFACTS     load_outcome
          THE SWEEP                        sweep_outcome
          THE FIGURE                       _binned_means
CONTRACT  The rationale and the checks follow.
REGISTER  D8; D8.1

WHY IT EXISTS
-------------
Decision D8 (2026-08-10) demoted Hansen's distributed default `nonpar=2` from
primary to diagnostic, on the finding that his SECOND, plug-in bandwidth
collapses on this data -- 3.84e-37 for CER, leaving 1 of 25,505 observations
with positive kernel weight. D8 recorded the collapse as three numbers in a
table. It did not show the SHAPE around them: whether eta_hat^2 is violently
sensitive to the bandwidth or nearly flat in it, where the quadratic option
(`nonpar=1`, the primary since D8) sits relative to a kernel estimate at a
DEFENSIBLE bandwidth, and how much of the accepted LR set's width is a
bandwidth artefact.

This script measures that, by sweeping the bandwidth over a family that BRACKETS
the sensible range and reporting eta_hat^2 along it. It reports. It does not
repair:

    NO bandwidth floor. NO fifth root added to Hansen's plug-in expression. NO
    substitution of Silverman's rule for it. NO fallback between nonpar=1 and
    nonpar=2. NO re-estimation of tau_hat, of the regime coefficients, or of
    anything else the production stage decided.

If the sweep shows the plug-in bandwidth is indefensible, that is a FINDING
about the distributed method on this data, which is what D8 already says. The
remedy is not in this file and this file does not propose one.

NOTHING IS REFITTED HERE
------------------------
Every input is READ from a frozen artefact of `10_SQ2_threshold.py --mode final`
and pushed back through THAT MODULE'S OWN FUNCTIONS, loaded by
`core_io.load_sibling`. r1 and r2 are produced by the production
`_regime_difference` / `_design_matrix` pair, not by a local re-derivation, so a
change to the production contrast changes this diagnostic too instead of
silently diverging from it. The quadratic eta_hat^2 comes from the production
`estimate_eta_hat_sq(nonpar=1)` and Hansen's plug-in bandwidth from the
production `hansen_kernel_eta_hat_sq`. There is no second copy of any formula
in this file except the Nadaraya-Watson sweep itself, which production does not
have.

The regime coefficients are RECONSTRUCTED, not re-estimated: the panel artefact
stores alpha_below/alpha_above/beta_below/beta_above, and `_design_matrix`
orders its columns [alpha1, alpha2, beta1, beta2], so the stacked coefficient
vector is those four in that order. This is CHECKED, not assumed -- see
`load_outcome`, which reconstructs the stored `fitted` column from them and
refuses to continue if it does not match to floating-point equality.

THE SCALE CHECK (Hansen, private communication, 2026-08)
--------------------------------------------------------
Hansen's second bandwidth expression carries no n^(-1/5) factor and no fifth
root, and is therefore NOT dimensionless in q: re-expressing FIAR from a ratio
to percentage points changes the bandwidth, and can change eta_hat^2 and the
accepted set with it. A Nadaraya-Watson ratio at a bandwidth that scales WITH q
does not have that defect, and neither does the quadratic option, which
standardises q before fitting.

Both claims are ASSERTED here at 1e-10, on the real data, in both directions:
the sweep is recomputed with q re-expressed in percentage points (q * 100,
tau_hat * 100) and eta_hat^2 must be unchanged. The plug-in bandwidth is
recomputed the same way and its RATIO reported -- not asserted, because its
sensitivity is the thing being measured, not a bug to be caught.

Re-expressing q would ordinarily change r1, since the regime lines are fitted in
q's units. It is NOT allowed to here: the slope coefficients are divided by the
same factor, which leaves x_i'(theta1-theta2) pointwise IDENTICAL (an algebraic
identity, asserted in the tests). So the check isolates exactly one thing --
whether the SMOOTHER is scale-equivariant -- rather than confounding it with a
reparameterised regression.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core_io  # noqa: E402
import labels as GL  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# ---------------------------------------------------------------------------
# WHAT THIS READS. Every path is an artefact of 10_SQ2_threshold.py --mode final.
# Each *_SRC tuple names the file and the COLUMNS actually used.
# ---------------------------------------------------------------------------
# WHICH CELL THIS DIAGNOSTIC READS (made explicit 2026-08-21).
# eta-hat^2 is the nuisance scale of the Stage-2b confidence set, and the set
# these diagnostics interrogate is the one 10 reports for the FIAR BIVARIATE
# cell. Until 2026-08-21 10 wrote intermediates for that cell only, so this file got
# it by inheritance; the stem now names it. Every number this file has ever
# produced is a bivariate-cell number, so PINNING it here (rather than moving it
# to the thesis primary) is what keeps its frozen outputs meaning what they say.
ETA_CANDIDATE, ETA_SPEC = "FIAR", "bivariate"
_STEM = "{outcome}_" + f"{ETA_CANDIDATE}_{ETA_SPEC}"

PANEL_SRC = ("data/processed/" + core_io.THRESHOLD_H3_PANEL_FILENAME_TMPL.format(stem=_STEM),
             ("unit_id", "fiar", "outcome_value", "fitted", "tau_hat",
              "alpha_below", "alpha_above", "beta_below", "beta_above"))
RESID_SRC = (f"data/processed/threshold_h3_residual_diagnostics_{_STEM}.parquet",
             ("unit_id", "cooks_d"))
LRPROF_SRC = ("data/processed/"
              + core_io.THRESHOLD_H3_LR_PROFILE_FILENAME_TMPL.format(stem=_STEM),
              ("gamma", "sse", "lr_critical_value"))

# The figure (make_figure) reads all three:
# Panel A  g1(q): binned means of r1 (built from panel coefficients) + NW
#          curves + the production quadratic fit, vline at tau_hat.
# Panel B  g2(q): the same for r2 = r1 * e^2, with the ten highest-Cook's-D
#          tracts marked; Cook's D is READ, never recomputed.
# Panel C  eta^2(c) over the bandwidth family, n_in_band on a second axis,
#          hline at the production quadratic value.
# Panel D  width of the accepted LR set at each c, from the frozen SSE
#          profile and its own stored critical value.

OUTCOMES: tuple[str, ...] = ("CER", "CDI", "DII")
TABLE_DIR = os.path.join("output", "tables", "sq2", "diagnostics", "eta_bandwidth")
FIGURE_DIR = os.path.join("output", "figures", "diagnostics")
MANIFEST_NAME = "sq2_eta_diagnostics_manifest.json"

# THE BANDWIDTH FAMILY.  a(c) = c * 2.344 * sd(q) * n^(-1/5)
# 2.344 and n^(-1/5) are Hansen's own PILOT rule (thr_est.R L195), i.e. c = 1 is
# exactly the bandwidth his code uses for the pilot density -- a defensible
# anchor rather than an invented one. c sweeps a factor of 50 around it, which
# is wide enough that a flat eta^2 over the range means something.
EPANECHNIKOV_CONST: float = 2.344
BANDWIDTH_EXPONENT: float = -0.2
C_MIN, C_MAX, C_POINTS = 0.1, 5.0, 40
C_CURVES: tuple[float, ...] = (0.5, 1.0, 2.0)   # the three drawn in panels A/B

# The scale check. 100 turns a FIAR ratio into percentage points.
SCALE_FACTOR: float = 100.0
SCALE_TOL: float = 1e-10

# The exact algebraic image of each factor of Hansen's plug-in bandwidth
# (thr_est.R L194-202) under q -> SCALE_FACTOR * q. Derived, not tabulated, so
# they remain correct at any SCALE_FACTOR; the derivation is in sweep_outcome().
PLUGIN_SCALE_IMAGES: dict[str, float] = {
    "sigq_hband_pilot": SCALE_FACTOR,
    "f": 1.0 / SCALE_FACTOR,
    "df": 1.0 / SCALE_FACTOR ** 2,
    "sige": 1.0,                       # invariant: same column space
}
PLUGIN_BANDWIDTH_SCALE_IMAGE: float = SCALE_FACTOR ** 5

N_QUANTILE_BINS: int = 50
N_COOKS_MARKED: int = 10
ETA_NONPAR_QUADRATIC: int = 1


# ===========================================================================
# THE ONE FORMULA THIS FILE OWNS
# ===========================================================================
def nadaraya_watson_eta(
    q: np.ndarray, r1: np.ndarray, r2: np.ndarray, tau: float, bandwidth: float,
) -> dict[str, float]:
    """
    Epanechnikov-weighted g1, g2 and their ratio at *tau*, at a GIVEN bandwidth.

    The kernel is written exactly as Hansen writes it (thr_est.R L203-206) so
    that this function at his plug-in bandwidth reproduces his g1/g2 to the bit:

        u2 = ((tau - q)/a)^2 ;  kh = ((1-u2) * .75/a) * (u2 <= 1)
        g1 = mean(kh*r1) ;  g2 = mean(kh*r2) ;  eta^2 = g2/g1

    WHY THE RATIO IS SCALE-FREE and his plug-in is not. Both the 1/a factor and
    the 1/n of the two means cancel in g2/g1, leaving sum(w_i r2_i)/sum(w_i r1_i)
    -- the Nadaraya-Watson ratio proper, with w_i = (1-u2_i)*(u2_i<=1). Under
    q -> s*q, tau -> s*tau and a -> s*a the u2_i are individually unchanged, so
    every w_i is unchanged and the ratio is too. That holds for ANY bandwidth
    rule proportional to a scale measure of q, which is what a(c) is and what
    Hansen's plug-in expression is not.

    NO FLOOR AND NO GUARD. A bandwidth so small that nothing lies inside it
    gives g1 = g2 = 0 and eta^2 = nan, and that nan is REPORTED. Substituting a
    wider bandwidth at that point would erase the only thing worth measuring.

    *q* is the threshold variable, *r1* and *r2* the two contrasts, *tau* the
    evaluation point, *bandwidth* the kernel bandwidth. Returns {g1, g2,
    eta_hat_sq, n_in_band, bandwidth}.
    """
    q = np.asarray(q, dtype=float)
    u2 = ((tau - q) / bandwidth) ** 2
    inside = u2 <= 1
    kh = ((1.0 - u2) * 0.75 / bandwidth) * inside
    g1 = float(np.mean(kh * r1))
    g2 = float(np.mean(kh * r2))
    with np.errstate(divide="ignore", invalid="ignore"):
        eta = g2 / g1 if g1 != 0.0 else float("nan")
    return {"g1": g1, "g2": g2, "eta_hat_sq": float(eta),
            "n_in_band": int(np.sum(inside)), "bandwidth": float(bandwidth)}


def bandwidth_family(q: np.ndarray, c: float) -> float:
    """a(c) = c * 2.344 * sd(q) * n^(-1/5), with Hansen's POPULATION sd
    (thr_est.R L194 is sqrt(mean((q-mean(q))^2)), i.e. ddof=0)."""
    q = np.asarray(q, dtype=float)
    return float(c * EPANECHNIKOV_CONST * np.std(q) * len(q) ** BANDWIDTH_EXPONENT)


def c_grid() -> np.ndarray:
    """Log-spaced c, so the sweep resolves the small-bandwidth end where the
    plug-in actually lives rather than crowding every point near c = 5."""
    return np.geomspace(C_MIN, C_MAX, C_POINTS)


# ===========================================================================
# READING THE FROZEN ARTEFACTS
# ===========================================================================
def load_outcome(outcome: str, tr: Any, base_dir: str = BASE_DIR) -> dict[str, Any]:
    """
    Assemble q, r1, r2, resid and tau_hat for one outcome, ENTIRELY from frozen
    artefacts, with r1 built by the production contrast.

    The coefficient reconstruction is the one place a silent error could enter,
    so it is checked rather than trusted: `_design_matrix` names its columns
    [alpha1, alpha2, beta1, beta2] and the panel stores exactly those four under
    below/above names. If that mapping were wrong the fitted values would not
    reproduce, so they are reproduced and compared. A mismatch RAISES -- a
    diagnostic that quietly measured the wrong contrast would be worse than one
    that stopped.

    *outcome* is CER, CDI or DII, *tr* the loaded 10_SQ2_threshold module,
    *base_dir* the root the frozen artefacts are read under. Returns q, r1, r2,
    resid, coef, X, tau_hat and n, with Cook's D, the unit ids and the LR
    profile (gamma, sse, lr_critical_value).
    """
    panel = pd.read_parquet(os.path.join(base_dir, PANEL_SRC[0].format(outcome=outcome)))
    diag = pd.read_parquet(os.path.join(base_dir, RESID_SRC[0].format(outcome=outcome)))
    prof = pd.read_parquet(os.path.join(base_dir, LRPROF_SRC[0].format(outcome=outcome)))

    row = panel.iloc[0]
    tau_hat = float(row["tau_hat"])
    q = panel["fiar"].to_numpy(dtype=float)
    y = panel["outcome_value"].to_numpy(dtype=float)
    fitted = panel["fitted"].to_numpy(dtype=float)
    resid = y - fitted                       # the two-regime fit's residuals
    n = len(q)

    # [alpha1, alpha2, beta1, beta2] -- _design_matrix's column order, verbatim.
    coef = np.array([row["alpha_below"], row["alpha_above"],
                     row["beta_below"], row["beta_above"]], dtype=float)
    X = np.empty((n, 0), dtype=float)        # bivariate primary model

    Z, names = tr._design_matrix(q, X, tau_hat)
    if names != ["alpha1", "alpha2", "beta1", "beta2"]:
        raise RuntimeError(
            f"_design_matrix column order changed to {names!r}; the panel "
            f"artefact's four coefficient columns can no longer be mapped onto "
            f"it positionally. Fix the mapping in load_outcome() -- do not "
            f"assume the old order.")
    if not np.allclose(Z @ coef, fitted, rtol=0, atol=0):
        raise RuntimeError(
            f"{outcome}: coefficients reconstructed from the panel artefact do "
            f"not reproduce its own `fitted` column exactly (max abs diff "
            f"{np.abs(Z @ coef - fitted).max():.3e}). Refusing to compute r1 "
            f"from a contrast that does not match the stored fit.")

    # PRODUCTION contrast, not a local one: thr_est.R L185 via _regime_difference.
    r1 = tr._regime_difference(q, X, coef) ** 2
    r2 = r1 * (resid ** 2)

    if not (diag["unit_id"].to_numpy() == panel["unit_id"].to_numpy()).all():
        raise RuntimeError(f"{outcome}: residual-diagnostics and panel artefacts "
                           f"are not in the same unit_id row order (C20 key).")

    return {"outcome": outcome, "q": q, "r1": r1, "r2": r2, "resid": resid,
            "coef": coef, "X": X, "tau_hat": tau_hat, "n": n,
            "cooks_d": diag["cooks_d"].to_numpy(dtype=float),
            "unit_id": panel["unit_id"].to_numpy(),
            "gamma": prof["gamma"].to_numpy(dtype=float),
            "sse": prof["sse"].to_numpy(dtype=float),
            "lr_critical_value": float(prof["lr_critical_value"].iloc[0])}


def scaled_coefficients(coef: np.ndarray, factor: float) -> np.ndarray:
    """The coefficient vector that leaves x'(theta1-theta2) POINTWISE UNCHANGED
    when q is multiplied by *factor*: intercepts fixed, slopes divided.

    [alpha1, alpha2, beta1, beta2] -> [alpha1, alpha2, beta1/s, beta2/s], since
    alpha_j + (s*q)*(beta_j/s) = alpha_j + q*beta_j identically. This is what
    makes the scale check a test of the SMOOTHER rather than of a
    reparameterised regression."""
    out = coef.astype(float).copy()
    out[2:4] = out[2:4] / factor
    return out


# ===========================================================================
# THE SWEEP
# ===========================================================================
def sweep_outcome(data: dict[str, Any], tr: Any) -> pd.DataFrame:
    """One row per c: the NW sweep at both q scales, plus the two reference
    estimators and the accepted-set width, as repeated constants."""
    q, r1, r2 = data["q"], data["r1"], data["r2"]
    resid, tau, n = data["resid"], data["tau_hat"], data["n"]
    cs = c_grid()

    q_s, tau_s = q * SCALE_FACTOR, tau * SCALE_FACTOR
    coef_s = scaled_coefficients(data["coef"], SCALE_FACTOR)

    # --- reference 1: the PRIMARY quadratic option, from production ----------
    quad = tr.estimate_eta_hat_sq(q, data["X"], data["coef"], resid, tau,
                                  nonpar=ETA_NONPAR_QUADRATIC)
    quad_s = tr.estimate_eta_hat_sq(q_s, data["X"], coef_s, resid, tau_s,
                                    nonpar=ETA_NONPAR_QUADRATIC)

    # --- reference 2: Hansen's plug-in bandwidth, from production ------------
    # Taken as a NUMBER only. Nothing here alters it and nothing falls back to it.
    kern = tr.hansen_kernel_eta_hat_sq(q, r1, resid, tau)
    kern_s = tr.hansen_kernel_eta_hat_sq(q_s, r1, resid, tau_s)
    hb, hb_s = kern.get("hband", float("nan")), kern_s.get("hband", float("nan"))

    crit = data["lr_critical_value"]
    sse, gamma = data["sse"], data["gamma"]
    sse_tau = float(sse.min())               # verified to sit exactly at tau_hat

    rows = []
    for c in cs:
        a, a_s = bandwidth_family(q, float(c)), bandwidth_family(q_s, float(c))
        nw = nadaraya_watson_eta(q, r1, r2, tau, a)
        nw_s = nadaraya_watson_eta(q_s, r1, r2, tau_s, a_s)

        # Panel D: the accepted set this eta^2 would produce, on the FROZEN
        # profile. lr_robust = (SSE(gamma)-SSE(tau))/eta^2  (production formula).
        eta_c = nw["eta_hat_sq"]
        if np.isfinite(eta_c) and eta_c > 0:
            acc = ((sse - sse_tau) / eta_c) <= crit
            width = (float(gamma[acc].max() - gamma[acc].min()) if acc.any()
                     else float("nan"))
            n_acc = int(acc.sum())
        else:
            width, n_acc = float("nan"), 0

        rows.append({
            "outcome": data["outcome"], "c": float(c),
            "bandwidth": a, "g1_nw": nw["g1"], "g2_nw": nw["g2"],
            "eta_hat_sq_nw": nw["eta_hat_sq"], "n_in_band": nw["n_in_band"],
            "bandwidth_qx100": a_s, "g1_nw_qx100": nw_s["g1"],
            "g2_nw_qx100": nw_s["g2"], "eta_hat_sq_nw_qx100": nw_s["eta_hat_sq"],
            "n_in_band_qx100": nw_s["n_in_band"],
            "eta_hat_sq_nw_abs_diff": abs(nw["eta_hat_sq"] - nw_s["eta_hat_sq"]),
            "lr_accepted_width": width, "lr_accepted_count": n_acc,
        })

    frame = pd.DataFrame(rows)
    # Repeated constants: every row self-contained, nothing to join back.
    frame["n_tracts"] = n
    frame["tau_hat"] = tau
    frame["sd_q"] = float(np.std(q))
    frame["lr_critical_value"] = crit
    frame["lr_candidates"] = len(gamma)
    frame["eta_hat_sq_quadratic"] = quad["eta_hat_sq"]
    frame["g1_quadratic"] = quad["g1"]
    frame["g2_quadratic"] = quad["g2"]
    frame["eta_hat_sq_quadratic_qx100"] = quad_s["eta_hat_sq"]
    frame["eta_hat_sq_quadratic_abs_diff"] = abs(
        quad["eta_hat_sq"] - quad_s["eta_hat_sq"])
    frame["hansen_plugin_bandwidth"] = hb
    frame["hansen_plugin_bandwidth_qx100"] = hb_s
    frame["hansen_plugin_bandwidth_ratio"] = hb_s / hb if hb else float("nan")
    frame["hansen_plugin_n_in_band"] = kern.get("n_in_band", -1)
    frame["hansen_plugin_ok"] = kern.get("ok", False)
    frame["hansen_plugin_failure_reason"] = kern.get("failure_reason", "")

    # THE PLUG-IN RATIO, DECOMPOSED.
    #
    # A bare bandwidth ratio says the expression is scale-sensitive but not
    # WHERE. Under q -> s*q every factor of thr_est.R L194-202 has an exact
    # algebraic image, and they compose to s^5 (see PLUGIN_SCALE_IMAGES):
    #
    #   sigq, hband_pilot  x s        f  x 1/s        df  x 1/s^2
    #   m1[1] x 1/s        m1[2] x 1/s^2             sige  INVARIANT
    #
    # sige is invariant because [1, q, q^2] and [1, sq, s^2 q^2] span the SAME
    # column space, so the OLS residual r1 - qx@m1 is literally the same vector.
    # Then bracket x 1/s^2, its square x 1/s^4, denom = 4*f*bracket^2 x 1/s^5,
    # and hband = sige/denom x s^5.
    #
    # Each term is recorded at BOTH scales with its realised ratio beside its
    # exact image, so a reader can see WHICH factor departs instead of taking
    # the composite on trust. Nothing here is corrected: these columns are
    # measurements of the distributed formula's arithmetic, and the images are
    # derived from SCALE_FACTOR rather than written out for s = 100, so they
    # stay correct if the scale check is ever run at another factor.
    for key, exact in PLUGIN_SCALE_IMAGES.items():
        src = "hband_pilot" if key == "sigq_hband_pilot" else key
        base_v, scaled_v = kern.get(src, float("nan")), kern_s.get(src, float("nan"))
        frame[f"plugin_{key}"] = base_v
        frame[f"plugin_{key}_qx100"] = scaled_v
        frame[f"plugin_{key}_ratio"] = (scaled_v / base_v if base_v else float("nan"))
        frame[f"plugin_{key}_ratio_exact"] = exact
    m1, m1_s = kern.get("m1"), kern_s.get("m1")
    if m1 is not None and m1_s is not None:
        for j in (1, 2):
            frame[f"plugin_m1_{j}"] = float(m1[j])
            frame[f"plugin_m1_{j}_qx100"] = float(m1_s[j])
            frame[f"plugin_m1_{j}_ratio"] = float(m1_s[j] / m1[j]) if m1[j] else float("nan")
            frame[f"plugin_m1_{j}_ratio_exact"] = SCALE_FACTOR ** (-j)
    frame["hansen_plugin_bandwidth_ratio_exact"] = PLUGIN_BANDWIDTH_SCALE_IMAGE
    frame["scale_tolerance"] = SCALE_TOL
    return frame


def assert_scale_invariance(frame: pd.DataFrame, outcome: str) -> None:
    """The two estimators that MUST be scale-equivariant, asserted at 1e-10.

    Hansen's plug-in bandwidth is deliberately NOT asserted: its scale
    sensitivity is the measurement, not a defect to be caught."""
    nw = frame["eta_hat_sq_nw_abs_diff"].to_numpy(dtype=float)
    finite = nw[np.isfinite(nw)]
    if finite.size and finite.max() > SCALE_TOL:
        bad = frame.loc[np.isfinite(nw) & (nw > SCALE_TOL), "c"].tolist()
        raise AssertionError(
            f"{outcome}: Nadaraya-Watson eta^2 is not invariant to q -> q*100 "
            f"(max abs diff {finite.max():.3e} > {SCALE_TOL:g}) at c = {bad}.")
    qd = float(frame["eta_hat_sq_quadratic_abs_diff"].iloc[0])
    if np.isfinite(qd) and qd > SCALE_TOL:
        raise AssertionError(
            f"{outcome}: quadratic (nonpar=1) eta^2 is not invariant to "
            f"q -> q*100 (abs diff {qd:.3e} > {SCALE_TOL:g}).")


# ===========================================================================
# THE FIGURE
# ===========================================================================
def _binned_means(q: np.ndarray, v: np.ndarray, nbins: int) -> tuple[np.ndarray, np.ndarray]:
    """Quantile-binned means of v against q. Quantile bins, not equal-width:
    FIAR is right-skewed and equal-width bins would put almost every tract in
    the first one."""
    edges = np.unique(np.quantile(q, np.linspace(0, 1, nbins + 1)))
    idx = np.clip(np.digitize(q, edges[1:-1], right=True), 0, len(edges) - 2)
    frame = pd.DataFrame({"b": idx, "q": q, "v": v}).groupby("b").mean()
    return frame["q"].to_numpy(), frame["v"].to_numpy()


def _nw_curve(q: np.ndarray, v: np.ndarray, xs: np.ndarray, a: float) -> np.ndarray:
    """The NW smoother of v on q evaluated across xs -- the same weights as
    nadaraya_watson_eta, drawn as a curve instead of read at one point."""
    out = np.empty(len(xs), dtype=float)
    for j, x in enumerate(xs):
        u2 = ((x - q) / a) ** 2
        kh = ((1.0 - u2) * 0.75 / a) * (u2 <= 1)
        s = kh.sum()
        out[j] = (kh @ v) / s if s > 0 else np.nan
    return out


def _quadratic_curve(q: np.ndarray, v: np.ndarray, xs: np.ndarray) -> np.ndarray:
    """The nonpar=1 quadratic in q, standardised exactly as production
    standardises it, evaluated across xs."""
    qm, qs = float(np.mean(q)), float(np.std(q))
    qs = qs if qs > 0 else 1.0
    z = (q - qm) / qs
    design = np.column_stack([np.ones_like(z), z, z ** 2])
    beta = np.linalg.solve(design.T @ design, design.T @ v)
    zx = (xs - qm) / qs
    return np.column_stack([np.ones_like(zx), zx, zx ** 2]) @ beta


def make_figure(data: dict[str, Any], frame: pd.DataFrame, path: str) -> None:
    """Draw one outcome's four panels: g1 and g2 against q (bin means, the NW
    curves at three c, the quadratic), eta-hat^2 against the bandwidth, and the
    accepted LR set.

    *data* is load_outcome's dict, *frame* the outcome's bandwidth sweep, *path*
    the PNG written. Returns nothing."""
    q, r1, r2, tau = data["q"], data["r1"], data["r2"], data["tau_hat"]
    fig, ax = plt.subplots(2, 2, figsize=(15, 11))
    lo, hi = float(np.quantile(q, 0.01)), float(np.quantile(q, 0.99))
    xs = np.linspace(lo, hi, 300)
    colours = {0.5: "#4C72B0", 1.0: "#DD8452", 2.0: "#55A868"}

    for axis, v, name in ((ax[0, 0], r1, "g1"), (ax[0, 1], r2, "g2")):
        bx, by = _binned_means(q, v, N_QUANTILE_BINS)
        axis.scatter(bx, by, s=26, color="0.35", zorder=3,
                     label=f"{N_QUANTILE_BINS} quantile-bin means")
        for c in C_CURVES:
            axis.plot(xs, _nw_curve(q, v, xs, bandwidth_family(q, c)),
                      color=colours[c], lw=1.7, label=f"NW, c = {c:g}")
        axis.plot(xs, _quadratic_curve(q, v, xs), color="#C44E52", lw=1.7,
                  ls="--", label="quadratic (nonpar=1)")
        axis.axvline(tau, color="k", ls=":", lw=1.4, label=GL.TAU_HAT)
        axis.set_xlim(lo, hi)
        axis.set_xlabel(f"{GL.label('FIAR_axis')}, q")
        axis.set_ylabel(f"${name}$")
        axis.legend(fontsize=8, framealpha=0.9)

    ax[0, 0].set_title(r"A. $g_1(q)$:  $r_1=[x'(\theta_1-\theta_2)]^2$", loc="left")
    ax[0, 1].set_title(r"B. $g_2(q)$:  $r_2=r_1 e^2$, top-10 Cook's D marked",
                       loc="left")

    # Panel B on a SYMLOG y-axis. r2 = r1*e^2 spans orders of magnitude: the
    # handful of high-Cook's-D tracts sit three decades above the bulk, and on a
    # linear axis they set the y-range and press every binned mean and every
    # smoother onto the zero line -- the panel would show its outliers and
    # nothing else. symlog (not log) because r2 is exactly 0 wherever the
    # residual is, and those observations are part of the picture. linthresh is
    # the median POSITIVE r2, so the linear segment covers the bulk and the log
    # segment covers the tail.
    positive = r2[r2 > 0]
    if positive.size:
        ax[0, 1].set_yscale("symlog", linthresh=float(np.median(positive)))

    # Panel B: the ten highest-Cook's-D tracts, READ from the diagnostics
    # artefact. They are marked to show WHERE the influential observations sit
    # relative to tau_hat, not to justify excluding any of them -- nothing is
    # excluded anywhere in this file.
    top = np.argsort(data["cooks_d"])[-N_COOKS_MARKED:]
    ax[0, 1].scatter(q[top], r2[top], s=95, facecolors="none",
                     edgecolors="#8172B3", lw=1.8, zorder=4,
                     label=f"top-{N_COOKS_MARKED} Cook's D")
    ax[0, 1].legend(fontsize=8, framealpha=0.9)

    # Panel C
    c3 = ax[1, 0]
    c3.plot(frame["c"], frame["eta_hat_sq_nw"], "o-", ms=3.5, color="#4C72B0",
            label=r"NW $\hat{\eta}^2(c)$")
    c3.axhline(frame["eta_hat_sq_quadratic"].iloc[0], color="#C44E52", ls="--",
               lw=1.6, label=r"quadratic $\hat{\eta}^2$ (primary, D8)")
    c3.set_xscale("log")
    c3.set_xlabel("bandwidth multiplier c   " r"[$a(c)=c\cdot 2.344\,s_q\,n^{-1/5}$]")
    c3.set_ylabel(r"$\hat{\eta}^2$")
    c3.set_title(r"C. $\hat{\eta}^2$ against bandwidth", loc="left")
    c3b = c3.twinx()
    c3b.plot(frame["c"], frame["n_in_band"], "s-", ms=3, color="0.55", alpha=0.75,
             label="observations in band")
    c3b.set_yscale("log")
    c3b.set_ylabel("n inside bandwidth (log)")
    h1, l1 = c3.get_legend_handles_labels()
    h2, l2 = c3b.get_legend_handles_labels()
    c3.legend(h1 + h2, l1 + l2, fontsize=8, loc="best", framealpha=0.9)

    # Panel D
    d4 = ax[1, 1]
    d4.plot(frame["c"], frame["lr_accepted_width"], "o-", ms=3.5, color="#55A868")
    d4.set_xscale("log")
    d4.set_xlabel("bandwidth multiplier c")
    d4.set_ylabel(f"width of accepted set ({GL.abbr('FIAR')} units)")
    crit = frame["lr_critical_value"].iloc[0]
    d4.set_title(rf"D. accepted LR set $\{{\Delta SSE/\hat{{\eta}}^2 \leq "
                 rf"{crit:.4f}\}}$", loc="left")

    fig.suptitle(
        f"{GL.title(data['outcome']) if data['outcome'] in GL.LABEL else data['outcome']}: "
        f"Hansen nonpar=2 bandwidth sensitivity of "
        r"$\hat{\eta}^2$   " f"(n = {data['n']:,}, " r"$\hat{\tau}$ = "
        f"{tau:.6f})\nDIAGNOSTIC ONLY - primary inference uses nonpar=1 (D8); "
        f"Hansen's plug-in bandwidth = "
        f"{frame['hansen_plugin_bandwidth'].iloc[0]:.3e}",
        fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ===========================================================================
def main(argv: list[str] | None = None) -> int:
    """Entry point: the eta-hat^2 bandwidth diagnostic (diagnostic only).

    *argv* are the arguments (--outcomes, default all three). Per outcome:
    sweep the bandwidth, assert scale invariance, write
    sq2_eta_bandwidth_<outcome>.csv under
    output/tables/sq2/diagnostics/eta_bandwidth/ and the figure under
    output/figures/diagnostics/; then the manifest. Returns 0."""
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outcomes", default=",".join(OUTCOMES),
                        help="comma-separated subset of CER,CDI,DII")
    args = parser.parse_args(argv)
    outcomes = [o.strip() for o in args.outcomes.split(",") if o.strip()]

    started = time.time()
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_eta_diag")

    written: list[str] = []
    inputs: list[str] = []
    figures: list[str] = []         # F-50 (D4.1): hashed into the manifest
    table_dir = os.path.join(RUN_ROOT, TABLE_DIR)
    figure_dir = os.path.join(BASE_DIR, FIGURE_DIR)

    for outcome in outcomes:
        data = load_outcome(outcome, tr)
        for src, _ in (PANEL_SRC, RESID_SRC, LRPROF_SRC):
            inputs.append(os.path.join(BASE_DIR, src.format(outcome=outcome)))

        frame = sweep_outcome(data, tr)
        assert_scale_invariance(frame, outcome)

        core_io.write_table(frame, table_dir, f"sq2_eta_bandwidth_{outcome}.csv",
                            written, BASE_DIR)
        fig_path = os.path.join(figure_dir, f"sq2_eta_diag_{outcome}.png")
        make_figure(data, frame, fig_path)
        figures.append(fig_path)
        written.append(core_io.project_relative(fig_path, BASE_DIR))

        print(f"{outcome}: n={data['n']:,}  tau_hat={data['tau_hat']:.8f}  "
              f"quadratic eta^2={frame['eta_hat_sq_quadratic'].iloc[0]:.6g}  "
              f"plug-in bandwidth={frame['hansen_plugin_bandwidth'].iloc[0]:.3e} "
              f"(n_in_band={frame['hansen_plugin_n_in_band'].iloc[0]})  "
              f"scale ratio={frame['hansen_plugin_bandwidth_ratio'].iloc[0]:.4g}")

    manifest = core_io.stage_manifest(
        analysis="SQ2 eta-hat^2 bandwidth diagnostic (Hansen nonpar=2)",
        script=os.path.basename(__file__), base_dir=BASE_DIR,
        input_paths=inputs, outputs=written,
        runtime_seconds=time.time() - started,
        git=core_io.git_state(BASE_DIR), seed=None,
        extra={
            "diagnostic_only": True,
            "writes_no_canonical_artefact": True,
            "primary_method_unchanged": "nonpar=1 quadratic (decision D8)",
            "bandwidth_family": "a(c) = c * 2.344 * sd(q) * n^(-1/5)",
            "c_grid": {"min": C_MIN, "max": C_MAX, "points": C_POINTS,
                       "spacing": "log"},
            "scale_check": {"factor": SCALE_FACTOR, "tolerance": SCALE_TOL,
                            "asserted_for": ["nadaraya_watson", "quadratic"],
                            "measured_not_asserted": ["hansen_plugin_bandwidth"]},
            "no_repair": ("no bandwidth floor, no fifth root, no rule "
                          "substitution, no fallback between nonpar options, "
                          "no re-estimation of tau_hat or the regime fit"),
            "figure_sha256": core_io.figure_hashes(figures, BASE_DIR),
        })
    written.append(core_io.write_manifest(
        os.path.join(table_dir, MANIFEST_NAME), manifest, BASE_DIR))
    print(f"\nWrote {len(written)} outputs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
