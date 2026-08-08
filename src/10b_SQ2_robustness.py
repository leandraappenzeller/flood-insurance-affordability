"""
10b_SQ2_robustness.PY — SQ2 / H3 robustness battery for the national threshold
==============================================================================
Robustness companion to 10_SQ2_threshold.py. It asks ONE question (Section 13 of
the refactor brief):

    Does the substantive H3 conclusion (per-outcome verdict for CER/CDI/DII)
    change under reasonable alternative specifications?

The primary analysis fixes ONE approved specification -- BIVARIATE (outcome on
FIAR alone) and fully switching, which is Hansen's own model,
equal-tract OLS, CBO FIAR, 15% trim, own threshold per outcome, a one-sided
Delta-beta test that re-searches tau in every county bootstrap draw, Holm across
the three outcomes. This script re-runs that exact three-step pipeline under each
alternative below and prints whether any outcome's verdict flips.

EVERY VARIANT BELOW IS EQUAL-TRACT OLS (D4). Weighting is not a dimension of
this battery: the "unweighted" variant was deleted with the policy-weighted
primary it used to contrast against, and no policy-weighted variant replaces it.

ALTERNATIVES STRESS-TESTED
--------------------------
  with_controls       the four controls back in the regression, every
                      coefficient switching. THE conditioning check: does the
                      threshold survive holding the confounders fixed? Runs on
                      fewer tracts -- see CONTROL_VARIANT_CAVEAT.
  risk_controls_only  SFHA share + pre-FIRM share only: flood exposure held
                      fixed without holding fixed part of what defines the
                      burden, which is the objection to the poverty rate.
  choi_fiar           Choi et al. (2024) FIAR = mean_premium / income (vs CBO
                      median_premium / income).
  trim_0.10 / 0.20    tighter / looser Hansen trimming of the threshold grid.
  imposed_cer_tau     CDI/DII evaluated at CER's estimated tau (the former
                      pre-registered headline) instead of their own break.
  building_only       CDI_building / DII_building (building-coverage/deductible
                      only) instead of the total-coverage / combined-deductible
                      headline outcomes.

The slope test here is the SAME confirmatory one as the primary
(10_SQ2_threshold.SLOPE_HYPOTHESIS: H0: delta_beta <= 0 vs H1: delta_beta > 0), on
HC0 standard errors at tau_hat. It is one-sided, so a variant can only fail to
support H3, never "support" a flattening; there is no downward mirror and no
second slope family. Stage 2b (the Hansen LR confidence set) is computed here too,
by the primary module's own functions -- except for the imposed-tau variant, which
did not estimate a threshold and therefore reports none.

Reuses the Hansen machinery + the H3 classifier/verdict from 10_SQ2_threshold.py
through core_io.load_sibling (its module name starts with a digit, so a plain
import is not possible). Run order: 09 -> 10_SQ2 -> 10b.  NOTE: this is robustness, not the
headline -- it defaults to a smaller bootstrap draw count than 10_SQ2 --mode final.

OUTPUT
------
  output/tables/sq2/threshold_h3_robustness.csv   one row per (variant, outcome):
      verdict, existence/slope p-values (raw + Holm, confirmatory AND exploratory
      mirror), tau_hat and its Hansen heteroskedastic LR 95% confidence set
      (outer bounds, component count and the disconnected / full-support flags),
      Delta-beta and its HC0 standard error, the descriptive fitted values at
      tau_hat and their difference, verdict_changed_vs_primary, the
      weak-identification flags behind a downgraded verdict, where an imposed-tau
      outcome inherited its threshold support from, and -- for no_controls only --
      the tau_hat location comparison against the primary.
  data/processed/robustness/threshold_h3_panel_*.parquet   (variant panels, scratch)
  output/tables/sq2/diagnostics/sq2_collinearity_by_regime.csv   read-only
      diagnostic: per outcome and PER REGIME at the primary tau_hat, the weighted
      FIAR-control correlations, FIAR's VIF, the regime's size, and the regime's
      FIAR-slope standard error with and without the controls. It quantifies the
      PRECISION cost of conditioning; it selects no model and drops no control.
  output/tables/sq2/threshold_h2_year_change.csv   the H2 test. NOT a robustness
      output: a PRIMARY hypothesis test, hosted here because H2 must run on
      exactly the estimation samples this file already builds. One row per
      outcome: the policy-weighted 2023->2024 mean change with a county-block
      95% CI in percentage points, the two-sided and one-sided-adverse p, the
      Holm-corrected p across CER/CDI/DII only, and a PER-OUTCOME verdict. CTU
      appears as a descriptive row with no Holm value and no verdict. The rule is
      docs/preregistration_sq2.md, Entry 5.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
import time
from typing import Any, List, Optional, Tuple

import numpy as np
import pandas as pd
import duckdb

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(BASE_DIR, "src"))

# The neutral provenance layer — files, hashes, git, console; nothing about SQ1.
# It also carries load_sibling(), the digit-prefixed-stage importer this file
# used to keep its own copy of (one of nine in the repo).
import core_io

ROBUSTNESS_FILENAME = "threshold_h3_robustness.csv"
ROB_N_BOOT_DEFAULT = 500   # robustness default (< 10_SQ2 --mode final's 2000)

ANALYSIS_NAME: str = "SQ2 H3 robustness battery — alternative specifications"

# One fixed path per artefact. Opened in WRITE mode: a re-run replaces its log.
LOG_PATH: str = os.path.join("output", "logs", "sq2_robustness.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "sq2",
                                 "sq2_robustness_manifest.json")

# Set from the CLI in __main__; read by main().
ALLOW_DIRTY: bool = False
FORCE_STALE: bool = False

# The boolean weak-identification flags 10_SQ2_threshold.compute_weak_id_flags()
# returns, in the order they are written to threshold_h3_robustness.csv. Listed
# here (rather than read off a returned dict) so a variant whose ESTIMATION
# FAILED still emits every column, and the CSV has one fixed schema.
# The five below are the WHOLE set compute_weak_id_flags() now returns. The five
# that used to follow them -- confidence_interval_wide,
# bootstrap_threshold_multimodal, too_few_counties_below/above and
# excessive_bootstrap_failures -- were produced ONLY by the retired pairs
# bootstrap and the retired county-count guards. Nothing has computed them since
# D4, so they were emitting a constant False column; they are removed rather than
# resurrected, and the bootstrap that produced them is not coming back.
WEAK_ID_BOOL_COLUMNS: tuple[str, ...] = (
    "weak_identification_flag",
    "weak_identification_hard",
    "threshold_at_grid_boundary",
    "objective_profile_flat",
    "insufficient_common_support",
)


# =============================================================
# THE with-controls VARIANTS
# =============================================================
# The primary model is BIVARIATE (10_SQ2_threshold's THEORY section), so the
# conditioning question lives here: what happens to the threshold, and to the
# verdict, once the controls are in the regression? These are the variants that
# ask it, and the ones the tau-comparison columns are computed for.
CONTROL_VARIANTS: Tuple[str, ...] = ("with_controls", "risk_controls_only")

# Printed beside those variants, and carried in their description column,
# because the comparison invites a reading it does not support in EITHER
# direction.
CONTROL_VARIANT_CAVEAT: str = (
    "CONDITIONING CHECK -- does tau_hat move, and does the verdict change, once "
    "the controls are in the regression? Neither model dominates the other. "
    "Conditioning removes omitted-variable bias in a KNOWN direction (FIAR is "
    "premium over income and the poverty rate is mechanically related to that "
    "denominator; the SFHA share raises premiums and therefore FIAR), so a "
    "threshold in the bivariate model may be a threshold in something correlated "
    "with FIAR. It also holds part of the variation that DEFINES the burden "
    "fixed, and it is estimated on fewer tracts, since a row now needs every "
    "control present. The two are different quantities on different samples; the "
    "row reports both movements and draws no conclusion.")


# Stage 2 exports no interval, so "is tau inside the CI" has nothing to read.
# Recorded as an explicit string rather than NaN or "undetermined", so a reader
# can tell "not computed" from "computed and inconclusive".
_SET_MEMBERSHIP_NOT_COMPUTED = "not computed (Stage 2 unresolved; no interval exported)"


def _add_control_variant_tau_comparison(all_rows: List[dict[str, Any]]) -> None:
    """
    The substantive output of the with-controls variants: how far each one's
    tau_hat sits from the bivariate primary's, and whether each threshold falls
    inside the other's county-block confidence interval.

    Computed for the CONTROL_VARIANTS rows ONLY; every other row carries
    NaN/empty, so the columns cannot be mistaken for a general variant-vs-primary
    table.

    The two containment checks are asymmetric on purpose and neither implies the
    other: a wide interval can swallow a distant point estimate while a narrow
    one rejects a near-identical one. Both are reported; no conclusion is drawn
    here or anywhere else in this file.
    """
    primary = {r["reported_outcome"]: r for r in all_rows if r["variant"] == "primary"}
    for row in all_rows:
        row["tau_hat_diff_vs_primary"] = float("nan")
        row["tau_hat_reldiff_vs_primary"] = float("nan")
        row["primary_tau_in_variant_ci"] = ""
        row["variant_tau_in_primary_ci"] = ""
        if row["variant"] not in CONTROL_VARIANTS:
            continue
        p = primary.get(row["reported_outcome"])
        if p is None:
            continue
        t_v, t_p = row.get("tau_hat", float("nan")), p.get("tau_hat", float("nan"))
        if not (np.isfinite(t_v) and np.isfinite(t_p)):
            continue
        row["tau_hat_diff_vs_primary"] = float(t_v - t_p)
        # Relative to the PRIMARY tau, which is the reference point the check is
        # against; NaN rather than a division by zero if that reference is 0.
        row["tau_hat_reldiff_vs_primary"] = float((t_v - t_p) / t_p) if t_p != 0 else float("nan")

        def _inside(x: float, lo: float, hi: float) -> str:
            if not (np.isfinite(x) and np.isfinite(lo) and np.isfinite(hi)):
                return "undetermined"
            return "yes" if lo <= x <= hi else "no"

        # SET MEMBERSHIP IS NOT COMPUTED HERE. The battery runs no LR profile,
        # and since Stage 2 stopped exporting a (lo, hi) hull there is no interval
        # to test membership against -- which is the point: an accepted set need
        # not be connected, so "inside [lo, hi]" was never the right question.
        # The tau LOCATION comparison above (absolute and relative difference) is
        # unaffected and remains the substantive check.
        row["primary_tau_in_variant_ci"] = _SET_MEMBERSHIP_NOT_COMPUTED
        row["variant_tau_in_primary_ci"] = _SET_MEMBERSHIP_NOT_COMPUTED


def _build_panel(tr, proc_dir: str, nfip_path: str) -> pd.DataFrame:
    """Steps A-C exactly as 10_SQ2_threshold.main() builds them, once."""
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
    return df


def _variant_sample(tr, df: pd.DataFrame, outcome_col: str, q_col: str,
                    controls: Optional[List[str]] = None) -> pd.DataFrame:
    """
    THE estimation sample for one outcome in this file: the battery's variants
    and the collinearity diagnostic both take it from here, so a diagnostic can
    never describe a different set of tracts from the estimate it is about.

    The rule itself is 10_SQ2_threshold's, not a second copy: CER keeps the
    full-exit tracts, every intensive-margin outcome (including the
    building-only variants) takes the >= MIN_POLICIES_BOTH_YEARS floor in BOTH
    years (preregistration entry 2, docs/preregistration_sq2.md §2). This
    file used to spell out `df[df["intensive_margin_sample"]]` itself, so the
    battery and the primary stopped describing the same sample the moment either
    rule changed.

    THE COMPLETENESS FILTER NAMES ONLY WHAT THE VARIANT USES, which is the same
    rule 10_SQ2_threshold.prepare_outcome_sample applies to the primary: a tract
    is dropped for a missing outcome, a missing FIAR, or a missing control THIS
    variant conditions on -- and for nothing else. A bivariate variant therefore
    runs on more tracts than a with-controls one (measured: 1,730 more for CER),
    and that is deliberate. Every specification is estimated on exactly the
    tracts it can use, so no row is thinned by a variable it does not contain.

    The price is that a with-controls row differs from the primary in TWO ways
    at once, regression and sample. CONTROL_VARIANT_CAVEAT says so, and the
    n_tracts column carries the size difference on every row.
    """
    log: List[Any] = []
    cols = [outcome_col, q_col] + list(controls or [])
    base = tr.apply_outcome_base_filters(df, outcome_col, log).copy()
    return tr.drop_incomplete(base, cols, "ROB", log)


def _variant_estimate(
    tr, df: pd.DataFrame, outcome_col: str, q_col: str,
    trim: float, n_boot: int, seed: int,
    fixed_tau: Optional[float] = None,
    control_cols: Optional[List[str]] = None,
) -> dict[str, Any]:
    """One outcome under one variant. Mirrors estimate_outcome_h3() but with the
    knobs (trim / q_col / fixed_tau / building-only outcome column / control set)
    the robustness battery varies. Returns the fields the verdict needs.
    fixed_tau imposes a threshold (no own grid search / existence test).

    THERE IS NO WEIGHTING KNOB. Every H3 specification -- primary and every
    variant -- is equal-tract OLS (D4). The knob existed to support an
    "unweighted" variant against a policy-weighted primary; that contrast no
    longer exists in either direction, and a dormant knob would let a variant
    silently answer a different question from the primary it is compared to.

    There is no spec knob: the model is Hansen's fully-switching one throughout,
    the only one 10_SQ2_threshold implements. What a variant CAN vary is which
    controls are in the design, and every coefficient in that design switches.

    control_cols=None means NO controls, matching the bivariate primary. A list
    names the controls this variant conditions on; the completeness filter then
    covers exactly those (see _variant_sample).
    """
    controls: List[str] = list(control_cols or [])
    sub = _variant_sample(tr, df, outcome_col, q_col, controls)
    y = sub[outcome_col].to_numpy(dtype=float)
    q = sub[q_col].to_numpy(dtype=float)
    X = sub[controls].to_numpy(dtype=float) if controls else np.empty((len(sub), 0))
    c = sub["cluster"].to_numpy()
    out: dict[str, Any] = {"outcome": outcome_col, "n_tracts": len(y),
                           "n_counties": int(len(np.unique(c))),
                           "n_controls": len(controls),
                           "control_set": "+".join(controls) if controls else "(none)"}
    try:
        grid = None
        sse_seq = None
        if fixed_tau is not None:
            # IMPOSED TAU: fit AT the given threshold and nowhere else. No grid is
            # built and no search is run, so nothing here can re-estimate the
            # threshold behind the label -- which is what the retired pairs
            # bootstrap used to do, since it re-searched tau in every draw.
            tau_hat = float(fixed_tau)
            fit = tr.fit_regime_ols(y, q, X, tau_hat)
            existence_p_raw = float("nan")   # imposed tau: no own existence test
        else:
            grid = tr.build_threshold_grid(q, trim, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
            if len(grid) == 0:
                raise tr.ThresholdSampleTooThin(f"empty grid for {outcome_col}")
            tau_hat, sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
            existence_p_raw = tr.existence_test(y, q, X, grid, n_boot, seed)["existence_p"]
        vcov = tr.hc0_vcov(fit["Z"], fit["resid"])
        rel = tr.regime_relationship(fit, vcov, tau_hat)

        # STAGE 2b, by the SAME primary-module functions. Cheap: the SSE profile
        # already exists, so this is one quadratic fit plus a comparison.
        #
        # An IMPOSED threshold gets NO location interval. It was not estimated
        # here, so it has no sampling distribution of its own to invert, and
        # reporting CER's interval beside CDI/DII's imposed tau would attribute
        # CER's uncertainty to a number that was handed to them.
        if fixed_tau is not None or sse_seq is None:
            stage2 = {"tau_ci_method": tr.TAU_CI_METHOD_NOT_APPLICABLE_IMPOSED
                                       if fixed_tau is not None else tr.TAU_CI_METHOD,
                      "tau_ci_ok": False,
                      "tau_ci_failure_reason": ("threshold imposed, not estimated"
                                                if fixed_tau is not None
                                                else "no SSE profile"),
                      "eta_hat_sq": float("nan"),
                      "tau_ci_low": float("nan"), "tau_ci_high": float("nan"),
                      "tau_ci_n_accepted": 0, "tau_ci_n_components": 0,
                      "tau_ci_disconnected": False,
                      "tau_ci_covers_full_support": False}
        else:
            _eta = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau_hat)
            if not _eta["ok"]:
                # A Stage-2b failure changes NO verdict -- see the H3 verdict call
                # below, which does not read any tau_ci_* field.
                stage2 = {"tau_ci_method": tr.TAU_CI_METHOD, "tau_ci_ok": False,
                          "tau_ci_failure_reason": _eta["failure_reason"],
                          "eta_hat_sq": float("nan"),
                          "tau_ci_low": float("nan"), "tau_ci_high": float("nan"),
                          "tau_ci_n_accepted": 0, "tau_ci_n_components": 0,
                          "tau_ci_disconnected": False,
                          "tau_ci_covers_full_support": False}
            else:
                _lr = tr.lr_sequence_and_ci(sse_seq, grid, fit["sse"], len(y),
                                            _eta["eta_hat_sq"])
                stage2 = {"tau_ci_method": tr.TAU_CI_METHOD, "tau_ci_ok": True,
                          "tau_ci_failure_reason": "",
                          "eta_hat_sq": _eta["eta_hat_sq"],
                          "tau_ci_low": _lr["tau_ci_low"], "tau_ci_high": _lr["tau_ci_high"],
                          "tau_ci_n_accepted": _lr["n_accepted_robust"],
                          "tau_ci_n_components": _lr["n_components_robust"],
                          "tau_ci_disconnected": _lr["disconnected_robust"],
                          "tau_ci_covers_full_support": _lr["covers_full_support_robust"]}

        # --- weak-identification diagnostics (Task 4) -------------------------
        # The battery hardcoded weak_identification_hard=False, so a variant
        # could report "H3 supported" on a threshold sitting at the grid
        # boundary or on a flat objective profile -- and the resulting
        # verdict_changed_vs_primary flag was then an artefact of the check the
        # primary runs and the battery did not. Same function, same inputs.
        # Costs one extra fit_null_model per (variant, outcome); no new
        # bootstrap and no new rng draw.
        below = q <= tau_hat
        weak = tr.compute_weak_id_flags(
            tau_hat, grid, sse_seq,
            tr.fit_null_model(y, q, X)["sse"] if sse_seq is not None else None,
            int(below.sum()), int((~below).sum()))

        out.update({
            "estimation_ok": True, "tau_hat": tau_hat,
            # The threshold's own county-block CI. Carried on the row because the
            # with-controls comparison needs to ask whether the primary tau_hat
            # falls inside it (and the reverse).
            "existence_p_raw": existence_p_raw,
            "alpha_below": rel["alpha_below"], "beta_below": rel["beta_below"],
            "alpha_above": rel["alpha_above"], "beta_above": rel["beta_above"],
            "delta_beta": rel["delta_beta"], "delta_beta_se": rel["delta_beta_se"],
            "slope_p_one_sided": rel["slope_p_one_sided"],
            # DESCRIPTIVE only, exactly as in the primary: no SE, no p, no Holm.
            "fitted_below_at_tau": rel["fitted_below_at_tau"],
            "fitted_above_at_tau": rel["fitted_above_at_tau"],
            "estimated_level_discontinuity": rel["estimated_level_discontinuity"],
            "imposed_tau": fixed_tau is not None,
            **stage2,
            **weak,
        })
    except (np.linalg.LinAlgError, tr.ThresholdSampleTooThin) as exc:
        out.update({"estimation_ok": False, "estimation_error": f"{type(exc).__name__}: {exc}",
                    "tau_hat": float("nan"), "existence_p_raw": float("nan"),
                    "alpha_below": float("nan"), "beta_below": float("nan"),
                    "alpha_above": float("nan"), "beta_above": float("nan"),
                    "delta_beta": float("nan"), "delta_beta_se": float("nan"),
                    "slope_p_one_sided": float("nan"),
                    "fitted_below_at_tau": float("nan"),
                    "fitted_above_at_tau": float("nan"),
                    "estimated_level_discontinuity": float("nan"),
                    # imposed_tau records what was ASKED for, not whether it
                    # worked: a failed imposed-tau outcome that claimed
                    # imposed_tau=False would be handed an existence p from the
                    # own-threshold family it never joined.
                    "imposed_tau": fixed_tau is not None,
                    "tau_ci_method": tr.TAU_CI_METHOD, "tau_ci_ok": False,
                    "tau_ci_failure_reason": "estimation failed before Stage 2b",
                    "eta_hat_sq": float("nan"),
                    "tau_ci_low": float("nan"), "tau_ci_high": float("nan"),
                    "tau_ci_n_accepted": 0, "tau_ci_n_components": 0,
                    "tau_ci_disconnected": False, "tau_ci_covers_full_support": False,
                    "bootstrap_draws_valid": 0,
                    **{k: (True if k in ("weak_identification_flag", "weak_identification_hard")
                           else False) for k in WEAK_ID_BOOL_COLUMNS},
                    "weak_identification_reason": f"estimation failed ({type(exc).__name__})"})
    return out


def _threshold_is_supported(r: dict[str, Any]) -> bool:
    """True only when the outcome's threshold support is a TESTED True.

    threshold_supported can also be float("nan") -- an imposed-tau outcome whose
    premise (CER's own existence test) is unavailable. `if nan:` is TRUE in
    Python, so every consumer of that field has to ask this question explicitly
    rather than test the value for truth.
    """
    return r.get("threshold_supported") is True


def _threshold_support_is_determined(r: dict[str, Any]) -> bool:
    """False when threshold support could not be established either way."""
    return isinstance(r.get("threshold_supported"), bool)


def _finalize_variant(tr, variant: str, per_outcome: dict[str, dict[str, Any]]) -> List[dict[str, Any]]:
    """Apply the two Holm families within a variant and assign each verdict,
    exactly as run_h3_analysis() does for the primary."""
    # --- Family 1: existence, over the outcomes that ran their OWN test -------
    exist_p = {o: r["existence_p_raw"] for o, r in per_outcome.items()
               if r["estimation_ok"] and np.isfinite(r["existence_p_raw"])
               and not r.get("imposed_tau")}
    exist_holm = tr.holm_correction(exist_p) if exist_p else {}
    for o, r in per_outcome.items():
        r["threshold_support_inherited_from"] = ""
        r["inherited_existence_p_holm"] = float("nan")
        if r.get("imposed_tau"):
            continue                       # settled below, from CER's own result
        r["existence_p_holm"] = exist_holm.get(o, float("nan"))
        r["threshold_supported"] = bool(r["estimation_ok"]
                                        and np.isfinite(r["existence_p_holm"])
                                        and r["existence_p_holm"] < tr.H3_ALPHA)

    # --- imposed-tau outcomes INHERIT CER's own tested result (Task 5) --------
    # This used to read `r.get("threshold_supported", True)`: if the key was
    # absent for any reason the threshold counted as supported with nothing
    # having been tested, and the whole slope family was then built on it. The
    # premise is now a real value read from CER's own row, or NaN -- never a
    # default. NaN drives the verdict to the "cannot be determined" branch
    # below, not to a substantive verdict.
    cer = per_outcome.get("CER")
    if cer is not None and not cer.get("imposed_tau") and _threshold_support_is_determined(cer):
        inherited: Any = bool(cer["threshold_supported"])
        inherited_p = cer.get("existence_p_holm", float("nan"))
    else:
        inherited, inherited_p = float("nan"), float("nan")
    for o, r in per_outcome.items():
        if not r.get("imposed_tau"):
            continue
        r["existence_p_holm"] = float("nan")     # it ran no existence test of its own
        r["threshold_supported"] = inherited
        r["threshold_support_inherited_from"] = "CER"
        r["inherited_existence_p_holm"] = inherited_p

    # --- Family 2: slope, over outcomes with a supported threshold -----------
    #     CONFIRMATORY and one-sided (tr.SLOPE_HYPOTHESIS). Family 2E is its
    #     EXPLORATORY downward mirror: same membership, SEPARATE Holm correction,
    #     and it can only produce the "contradicted" verdict.
    # FIXED families: both corrections span the outcomes that produced a
    # p-value, never a subset selected by looking at results. The slope family is
    # NOT conditioned on the existence test.
    estimable = {o for o, r in per_outcome.items() if r["estimation_ok"]}

    def _holm(key: str) -> dict[str, float]:
        p = {o: per_outcome[o][key] for o in estimable
             if np.isfinite(per_outcome[o].get(key, float("nan")))}
        return tr.holm_correction(p) if p else {}

    slope_holm = _holm("slope_p_one_sided")
    rows: List[dict[str, Any]] = []
    for o, r in per_outcome.items():
        r["slope_hypothesis"] = tr.SLOPE_HYPOTHESIS
        r["slope_p_one_sided_holm"] = slope_holm.get(o, float("nan"))
        r["slope_increase_supported"] = bool(r["estimation_ok"]
                                             and np.isfinite(r["slope_p_one_sided_holm"])
                                             and r["slope_p_one_sided_holm"] < tr.H3_ALPHA)
        r["pattern_label"] = (tr.describe_slope_pattern(r["beta_below"], r["beta_above"])
                              if r["estimation_ok"] else "n/a")
        # assign_h3_verdict is 10_SQ2_threshold's, unchanged, with the SAME six
        # branches the primary uses:
        #   arg 1 estimation_ok -- also False when threshold support could not be
        #         determined at all, so that case lands in the "cannot be
        #         determined" branch rather than in a substantive verdict;
        #   arg 4 level_jump_supported=False -- the battery does not run the
        #         level-jump family (Family 3), so no outcome here can reach the
        #         level-shift-only branch;
        #   arg 2 identification_ok -- computed per variant since Task 4; it used
        #         to be hardcoded True, which let a variant report H3 supported on
        #         a badly identified threshold.
        r["verdict"] = tr.assign_h3_verdict(
            estimation_ok=bool(r["estimation_ok"]) and _threshold_support_is_determined(r),
            identification_ok=not bool(r.get("weak_identification_hard", False)),
            existence_supported=_threshold_is_supported(r),
            slope_increase_supported=r["slope_increase_supported"])
        rows.append({"variant": variant, **r})
    return rows


def run_robustness(tr, df: pd.DataFrame, n_boot: int, seed: int, out_dir: str) -> pd.DataFrame:
    """Run every variant, compare each per-outcome verdict to the primary, and
    return the tidy robustness frame."""
    cbo, _ = tr.FIAR_DEFINITION_COLS["CBO"]
    choi, _ = tr.FIAR_DEFINITION_COLS["Choi"]

    # variant spec: (label, outcome_map, q_col, trim, use_imposed,
    #                control_cols, description)
    # THERE IS NO WEIGHTING COLUMN. Every variant is equal-tract OLS (D4), so a
    # weighting knob could only encode a difference that no longer exists.
    # outcome_map maps the reported outcome name -> the actual column to estimate.
    # control_cols=None means NO controls, i.e. the bivariate primary model; a list
    # names the controls that variant conditions on. There is no spec column:
    # every variant is Hansen's fully-switching model, the only one implemented.
    std = {"CER": "CER", "CDI": "CDI", "DII": "DII"}
    risk_controls = ["sfha_share", "prefirm_share"]
    variants = [
        ("primary",            std, cbo,  tr.TRIM_FRACTION, False, None,
         "the approved primary specification: bivariate, fully switching"),
        # CONDITIONING CHECKS, NOT BETTER ESTIMATES. See CONTROL_VARIANT_CAVEAT.
        ("with_controls",      std, cbo,  tr.TRIM_FRACTION, False, list(tr.CONTROL_COLS),
         "all four controls in the regression (homeownership, poverty, SFHA share, "
         "pre-FIRM share), every coefficient switching. Answers the conditioning "
         "question the bivariate primary does not: does the threshold survive "
         "holding the confounders fixed? Runs on fewer tracts, since a row now "
         "needs every control present."),
        ("risk_controls_only", std, cbo,  tr.TRIM_FRACTION, False, risk_controls,
         "the two PHYSICAL risk controls only (SFHA share, pre-FIRM share). They "
         "drive the premium in FIAR's numerator without being a function of the "
         "income in its denominator, so this conditions on flood exposure without "
         "holding fixed part of what defines the burden -- the objection that "
         "applies to the poverty rate."),
        ("choi_fiar",          std, choi, tr.TRIM_FRACTION, False, None,
         "Choi et al. (2024) FIAR = mean_premium / income"),
        ("trim_0.10",          std, cbo,  0.10, False, None,
         "looser Hansen trimming of the threshold grid"),
        ("trim_0.20",          std, cbo,  0.20, False, None,
         "tighter Hansen trimming of the threshold grid"),
        ("imposed_cer_tau",    std, cbo,  tr.TRIM_FRACTION, True, None,
         "CDI/DII evaluated at CER's estimated tau instead of their own break"),
        ("building_only",      {"CER": "CER", "CDI": "CDI_building", "DII": "DII_building"},
                               cbo, tr.TRIM_FRACTION, False, None,
         "building-coverage / building-deductible outcomes"),
    ]

    all_rows: List[dict[str, Any]] = []
    verdict_by_variant: dict[str, dict[str, str]] = {}
    for label, omap, q_col, trim, use_imposed, ctrl, description in variants:
        print(f"\n  [{label}] q={q_col} trim={trim}"
              f"{' imposed=CER tau' if use_imposed else ''}"
              f" controls={'+'.join(ctrl) if ctrl else 'NONE'} ...")
        if label in CONTROL_VARIANTS:
            print(f"      {CONTROL_VARIANT_CAVEAT}")
        # CER first (its own tau may be needed for the imposed variant)
        per_outcome: dict[str, dict[str, Any]] = {}
        r_cer = _variant_estimate(tr, df, omap["CER"], q_col, trim, n_boot, seed,
                                  control_cols=ctrl)
        r_cer["reported_outcome"] = "CER"
        per_outcome["CER"] = r_cer
        cer_tau = r_cer.get("tau_hat", float("nan"))
        for rep in ("CDI", "DII"):
            fixed = cer_tau if use_imposed and np.isfinite(cer_tau) else None
            r = _variant_estimate(tr, df, omap[rep], q_col, trim, n_boot, seed,
                                  fixed_tau=fixed, control_cols=ctrl)
            r["reported_outcome"] = rep
            # threshold_supported is NOT pre-set here any more. It is settled in
            # _finalize_variant from CER's own Holm-adjusted existence result,
            # after that result exists -- the imposition premise is a value, not
            # a default (Task 5).
            per_outcome[rep] = r
        rows = _finalize_variant(tr, label, {"CER": per_outcome["CER"],
                                             "CDI": per_outcome["CDI"], "DII": per_outcome["DII"]})
        # DECIDED by docs/preregistration_sq2.md section 4 ("The imposed-tau
        # variant inherits CER's existence result, and is never gated"): NO GATE
        # is added. Imposing CER's tau on CDI/DII when CER's own existence test
        # did not reject can arise -- nothing gates the imposition, and `fixed`
        # above is set from tau_hat whenever it is finite. What the code does,
        # and what section 4 fixes as the reading rule: CDI/DII inherit that
        # unsupported premise and land on "Threshold existence not supported",
        # so the row is reported rather than silently treated as a substantive
        # H3 result, and it counts as evidence for H3 in NEITHER direction.
        # Suppressing the cell would make the battery's composition depend on a
        # result, which is what that preregistration exists to prevent.
        if use_imposed and not _threshold_is_supported(per_outcome["CER"]):
            print(f"      NOTE [{label}]: CER's own threshold is NOT supported "
                  f"(existence p_Holm={per_outcome['CER'].get('existence_p_holm', float('nan')):.4f}), "
                  f"yet its tau is still imposed on CDI/DII. The two inherit the "
                  f"unsupported premise -- see preregistration_sq2.md section 4.")
        for row in rows:
            row["spec"] = tr.MODEL_SPECIFICATION
            row["variant_description"] = description
        all_rows.extend(rows)
        verdict_by_variant[label] = {row["reported_outcome"]: row["verdict"] for row in rows}

    # verdict_changed_vs_primary
    primary_v = verdict_by_variant["primary"]
    for row in all_rows:
        row["primary_verdict"] = primary_v.get(row["reported_outcome"], "")
        row["verdict_changed_vs_primary"] = (row["variant"] != "primary"
                                             and row["verdict"] != row["primary_verdict"])

    _add_control_variant_tau_comparison(all_rows)

    frame = pd.DataFrame([{
        "variant": r["variant"], "outcome": r["reported_outcome"],
        "spec": r.get("spec", ""), "variant_description": r.get("variant_description", ""),
        "estimated_column": r["outcome"], "n_tracts": r["n_tracts"], "n_counties": r["n_counties"],
        "n_controls": r.get("n_controls", 0), "control_set": r.get("control_set", ""),
        "tau_hat": r["tau_hat"], "tau_hat_pct": tr.fiar_ratio_to_pct(r["tau_hat"]),
        # STAGE 2b, computed here by the primary module's own functions.
        "tau_ci_method": r.get("tau_ci_method", tr.TAU_CI_METHOD),
        "tau_ci_confidence_level": tr.TAU_CI_CONFIDENCE_LEVEL,
        "tau_ci_ok": r.get("tau_ci_ok", False),
        "tau_ci_failure_reason": r.get("tau_ci_failure_reason", ""),
        "tau_ci_low": r.get("tau_ci_low", float("nan")),
        "tau_ci_high": r.get("tau_ci_high", float("nan")),
        "tau_ci_low_pct": tr.fiar_ratio_to_pct(r.get("tau_ci_low", float("nan"))),
        "tau_ci_high_pct": tr.fiar_ratio_to_pct(r.get("tau_ci_high", float("nan"))),
        "tau_ci_n_accepted": r.get("tau_ci_n_accepted", 0),
        "tau_ci_n_components": r.get("tau_ci_n_components", 0),
        "tau_ci_disconnected": r.get("tau_ci_disconnected", False),
        "tau_ci_covers_full_support": r.get("tau_ci_covers_full_support", False),
        "eta_hat_sq": r.get("eta_hat_sq", float("nan")),
        "lr_critical_value": tr.LR_CRITICAL_VALUE,
        # with-controls variants only -- the conditioning check on tau_hat.
        # NaN/empty elsewhere.
        "tau_hat_diff_vs_primary": r.get("tau_hat_diff_vs_primary", float("nan")),
        "tau_hat_reldiff_vs_primary": r.get("tau_hat_reldiff_vs_primary", float("nan")),
        "primary_tau_in_variant_ci": r.get("primary_tau_in_variant_ci", ""),
        "variant_tau_in_primary_ci": r.get("variant_tau_in_primary_ci", ""),
        "existence_p_raw": r["existence_p_raw"], "existence_p_holm": r.get("existence_p_holm", float("nan")),
        "threshold_supported": r.get("threshold_supported", False),
        # Where an outcome's threshold support came from, and the p-value behind
        # it. Blank for an outcome that ran its own existence test; "CER" for an
        # imposed-tau outcome, whose support is INHERITED -- so a reader can see
        # the premise instead of inferring it from a NaN existence_p_holm.
        "threshold_support_inherited_from": r.get("threshold_support_inherited_from", ""),
        "inherited_existence_p_holm": r.get("inherited_existence_p_holm", float("nan")),
        "beta_below": r["beta_below"], "beta_above": r["beta_above"],
        "alpha_below": r["alpha_below"], "alpha_above": r["alpha_above"],
        "slope_hypothesis": r.get("slope_hypothesis", tr.SLOPE_HYPOTHESIS),
        "delta_beta": r["delta_beta"],
        "delta_beta_se": r["delta_beta_se"],
        "slope_p_one_sided": r["slope_p_one_sided"],
        "slope_p_one_sided_holm": r.get("slope_p_one_sided_holm", float("nan")),
        "slope_increase_supported": r.get("slope_increase_supported", False),
        # DESCRIPTIVE, no inference attached -- as in the primary.
        "fitted_below_at_tau": r["fitted_below_at_tau"],
        "fitted_above_at_tau": r["fitted_above_at_tau"],
        "estimated_level_discontinuity": r["estimated_level_discontinuity"],
        "level_discontinuity_inference": "none - descriptive estimate only",
        "pattern_label": r.get("pattern_label", "n/a"), "verdict": r["verdict"],
        "primary_verdict": r["primary_verdict"],
        "verdict_changed_vs_primary": r["verdict_changed_vs_primary"],
        # Weak identification (Task 4): the reason a variant was downgraded to
        # "Threshold estimate weakly identified" has to be readable off the row,
        # not re-derived. weak_identification_reason names every flag that fired.
        "weak_identification_reason": r.get("weak_identification_reason", ""),
        "bootstrap_draws_valid": r.get("bootstrap_draws_valid", 0),
        **{k: bool(r.get(k, False)) for k in WEAK_ID_BOOL_COLUMNS},
    } for r in all_rows])
    return frame


# =============================================================
# COLLINEARITY DIAGNOSTIC — FIAR vs the controls, BY REGIME
# =============================================================
# READ-ONLY. It re-fits nothing the battery uses, changes no sample, selects no
# model and enters no verdict. It quantifies ONE cost and stops there.
#
# Collinearity makes the FIAR slope IMPRECISE, not biased. So the question is
# not "are the controls distorting the slope" -- they are not -- but how much
# precision they cost, and whether that cost differs between regimes. It can:
# the model estimates a SEPARATE FIAR slope on each side of tau, and a regime
# with few tracts and strong collinearity yields a slope that is barely
# identified while the pooled fit still looks healthy.
#
# WHAT IT IS FOR NOW. The primary model is bivariate, so this table no longer
# describes a cost the primary pays -- it describes the cost the with_controls
# and risk_controls_only variants pay, i.e. it is the measured counterpart to
# the conditioning question. It still selects nothing and drops no control.
COLLINEARITY_DIR: str = os.path.join("output", "tables", "sq2", "diagnostics")
COLLINEARITY_FILENAME: str = "sq2_collinearity_by_regime.csv"

# Conventional rule-of-thumb cut for "high" VIF. A flag for the report, never a
# rule the code acts on -- no control is dropped on any value of this.
VIF_ATTENTION: float = 10.0


def _weighted_mean(v: np.ndarray, w: np.ndarray) -> float:
    sw = float(w.sum())
    return float(np.sum(v * w) / sw) if sw > 0 else float("nan")


def _weighted_corr(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> float:
    """Weighted Pearson correlation, on the SAME weights the regression uses."""
    mx, my = _weighted_mean(x, w), _weighted_mean(y, w)
    dx, dy = x - mx, y - my
    vx, vy = float(np.sum(w * dx * dx)), float(np.sum(w * dy * dy))
    if not (vx > 0 and vy > 0):
        return float("nan")
    return float(np.sum(w * dx * dy) / math.sqrt(vx * vy))


def _vif(target: np.ndarray, X: np.ndarray) -> float:
    """
    Variance inflation factor of *target* in the design [1, X]: 1 / (1 - R2),
    with R2 from the ORDINARY regression of target on the controls -- the
    variance being inflated is the equal-tract OLS one (D4).

    Returns inf when the controls explain the target exactly, NaN when the
    target has no variance to explain.
    """
    if X.size == 0 or X.shape[1] == 0:
        return 1.0                      # nothing to be collinear with
    Z = np.column_stack([np.ones_like(target), X])
    try:
        coef = np.linalg.solve(Z.T @ Z, Z.T @ target)
    except np.linalg.LinAlgError:
        return float("nan")
    resid = target - Z @ coef
    sse = float(resid @ resid)
    sst = float(np.sum((target - float(np.mean(target))) ** 2))
    if not (sst > 0):
        return float("nan")
    r2 = 1.0 - sse / sst
    return float("inf") if r2 >= 1.0 else float(1.0 / (1.0 - r2))


def _regime_slope_se(tr, y: np.ndarray, q: np.ndarray, X: np.ndarray,
                     ) -> tuple[float, float]:
    """
    (slope, HC0 SE) of FIAR in a REGIME-LOCAL OLS of y on [1, q, X].

    Regime-local, and deliberately not read off the pooled two-regime fit: the
    point is to measure the SAME contrast twice within a regime, once with the
    controls and once without, so that the RATIO of the two standard errors is
    the precision cost of conditioning. These are therefore NOT the primary's
    beta_below/beta_above.

    The covariance is tr.hc0_vcov -- the estimator the rest of the analysis uses
    since D4 -- not a second one written here.
    """
    Z = np.column_stack([np.ones_like(q), q, X]) if X.size else np.column_stack([np.ones_like(q), q])
    try:
        coef = np.linalg.solve(Z.T @ Z, Z.T @ y)
        vcov = tr.hc0_vcov(Z, y - Z @ coef)
    except np.linalg.LinAlgError:
        return float("nan"), float("nan")
    return float(coef[1]), float(math.sqrt(max(vcov[1, 1], 0.0)))


def collinearity_by_regime(
    tr, df: pd.DataFrame, tau_by_outcome: dict[str, float], q_col: str, mode: str,
) -> pd.DataFrame:
    """
    Per outcome, at the PRIMARY tau_hat, split at the threshold, and for each
    regime separately: the correlation between FIAR and each control,
    FIAR's VIF in that regime's control design, the regime's size in tracts and
    counties, and the regime's FIAR-slope standard error with and without the
    controls -- whose ratio is the precision cost, measured rather than argued.

    Weighting is the primary's: equal per tract.
    The weighting is a column of the table, not a fact a reader has to look up.
    Since D4 that column reads "equal; one tract = one observation" for every
    row: the diagnostic describes the estimator that is actually run, and running
    it policy-weighted would quantify the precision cost of a regression this
    project no longer estimates.
    """
    rows: List[dict[str, Any]] = []
    for outcome, tau in tau_by_outcome.items():
        if not np.isfinite(tau):
            continue
        # The with_controls SAMPLE, not the primary's: this table conditions on
        # all four controls, so it must be computed where all four are present.
        sub = _variant_sample(tr, df, outcome, q_col, list(tr.CONTROL_COLS))
        y_all = sub[outcome].to_numpy(dtype=float)
        q_all = sub[q_col].to_numpy(dtype=float)
        X_all = sub[list(tr.CONTROL_COLS)].to_numpy(dtype=float)
        c_all = sub["cluster"].to_numpy()      # reported as sample structure only
        below = q_all <= tau
        for regime, m in (("below", below), ("above", ~below)):
            y, q, X, c = y_all[m], q_all[m], X_all[m], c_all[m]
            w = np.ones(len(y))                # equal per tract (D4)
            n_tracts, n_counties = int(m.sum()), int(len(np.unique(c)))
            b_with, se_with = _regime_slope_se(tr, y, q, X)
            b_without, se_without = _regime_slope_se(tr, y, q, np.empty((len(y), 0)))
            vif = _vif(q, X)
            corrs = {f"corr_fiar_{col}": _weighted_corr(q, X[:, i], w)
                     for i, col in enumerate(tr.CONTROL_COLS)}
            ratio = (se_with / se_without) if (np.isfinite(se_with) and np.isfinite(se_without)
                                               and se_without > 0) else float("nan")
            finite_corrs = [v for v in corrs.values() if np.isfinite(v)]
            rows.append({
                "outcome": outcome,
                "regime": regime,
                "tau_hat": tau,
                "tau_hat_pct": tr.fiar_ratio_to_pct(tau),
                "weighting": tr.REGRESSION_WEIGHTING,
                "n_tracts": n_tracts,
                "n_counties": n_counties,
                **corrs,
                "max_abs_corr_fiar_control": max((abs(v) for v in finite_corrs), default=float("nan")),
                "vif_fiar_in_control_design": vif,
                "beta_fiar_with_controls": b_with,
                "beta_fiar_no_controls": b_without,
                "se_beta_fiar_with_controls": se_with,
                "se_beta_fiar_no_controls": se_without,
                # > 1 means the controls COST precision in this regime; < 1 means
                # they bought some (they can, by absorbing residual variance).
                "se_ratio_with_over_without": ratio,
                "vif_above_attention_threshold": bool(np.isfinite(vif) and vif > VIF_ATTENTION),
                "regime_thin_tracts": n_tracts < tr.WEAK_ID_MIN_REGIME_TRACTS,
                "regime_thin_counties": n_counties < tr.WEAK_ID_MIN_REGIME_COUNTIES,
                "run_mode": mode,
                "valid_for_inference": (mode == "final"),
            })
    return pd.DataFrame(rows)


def _print_collinearity(frame: pd.DataFrame) -> None:
    """Console block for the collinearity diagnostic. Reporting only."""
    print(f"\n{'=' * 78}\nCOLLINEARITY DIAGNOSTIC -- FIAR vs the controls, BY REGIME\n{'=' * 78}")
    if frame.empty:
        print("  No outcome produced a finite primary tau_hat; nothing to split on.")
        return
    print("  Collinearity makes the FIAR slope IMPRECISE, not biased, so what is measured")
    print("  here is the PRECISION COST and whether it differs between regimes. The control")
    print("  set is fixed: nothing below selects a model or drops a control.")
    print(f"  Weighting: {frame['weighting'].iloc[0]}")
    print(f"\n  {'Outcome':<8} {'regime':<6} {'n':>7} {'counties':>9} {'VIF(FIAR)':>10} "
          f"{'max|corr|':>10} {'SE with':>11} {'SE without':>11} {'ratio':>7}")
    print("  " + "-" * 88)
    for _, r in frame.iterrows():
        print(f"  {r['outcome']:<8} {r['regime']:<6} {r['n_tracts']:>7,} {r['n_counties']:>9,} "
              f"{r['vif_fiar_in_control_design']:>10.3f} {r['max_abs_corr_fiar_control']:>10.3f} "
              f"{r['se_beta_fiar_with_controls']:>11.4f} {r['se_beta_fiar_no_controls']:>11.4f} "
              f"{r['se_ratio_with_over_without']:>7.3f}")
    ctrl_cols = [c for c in frame.columns if c.startswith("corr_fiar_")]
    print(f"\n  Weighted correlation of FIAR with each control:")
    print(f"  {'Outcome':<8} {'regime':<6} " + " ".join(f"{c[len('corr_fiar_'):]:>20}" for c in ctrl_cols))
    print("  " + "-" * (16 + 21 * len(ctrl_cols)))
    for _, r in frame.iterrows():
        print(f"  {r['outcome']:<8} {r['regime']:<6} " + " ".join(f"{r[c]:>20.4f}" for c in ctrl_cols))
    print("\n  SE ratio > 1 = the controls cost precision in that regime; < 1 = they bought some.")
    print("  The regime slopes above are REGIME-LOCAL fits, not the primary's beta_below/")
    print("  beta_above (which share one control coefficient across regimes) -- they exist so")
    print("  the with/without ratio is a like-for-like comparison inside one regime.")

    flagged = frame[frame["vif_above_attention_threshold"]
                    | frame["regime_thin_tracts"] | frame["regime_thin_counties"]]
    if len(flagged):
        print(f"\n  TODO(author decision): {len(flagged)} regime(s) flagged for attention --")
        for _, r in flagged.iterrows():
            why = []
            if r["vif_above_attention_threshold"]:
                why.append(f"VIF {r['vif_fiar_in_control_design']:.1f} > {VIF_ATTENTION:g}")
            if r["regime_thin_tracts"]:
                why.append(f"only {r['n_tracts']:,} tracts")
            if r["regime_thin_counties"]:
                why.append(f"only {r['n_counties']:,} counties")
            print(f"     - {r['outcome']}/{r['regime']}: {'; '.join(why)}")
        print("     Reported, not acted on: the control set is fixed and no branch here")
        print("     changes it. Whether these regimes' slopes carry enough precision to")
        print("     support the reading placed on them is an author judgement.")
    else:
        print(f"\n  No regime exceeds the VIF attention threshold ({VIF_ATTENTION:g}) or the")
        print("  project's own thin-regime floors (10_SQ2_threshold's")
        print("  WEAK_ID_MIN_REGIME_TRACTS / WEAK_ID_MIN_REGIME_COUNTIES).")


def _print_robustness(frame: pd.DataFrame) -> None:
    print(f"\n{'=' * 78}\nSQ2 / H3 ROBUSTNESS -- does the substantive verdict change?\n{'=' * 78}")
    print(f"\n  {'Variant':<18} {'Outcome':<6} {'tau%':>6} {'exist pHolm':>12} "
          f"{'slope pHolm':>12} {'weak?':>6} {'changed?':>9}  Verdict")
    print("  " + "-" * 103)
    for _, r in frame.iterrows():
        changed = "CHANGED" if r["verdict_changed_vs_primary"] else ""
        tau = f"{r['tau_hat_pct']:.2f}" if np.isfinite(r["tau_hat_pct"]) else " n/a"
        eph = f"{r['existence_p_holm']:.4f}" if np.isfinite(r["existence_p_holm"]) else "  n/a"
        sph = f"{r['slope_p_one_sided_holm']:.4f}" if np.isfinite(r["slope_p_one_sided_holm"]) else "  n/a"
        weak = "HARD" if r["weak_identification_hard"] else ("soft" if r["weak_identification_flag"] else "")
        inherit = "  (threshold support inherited from CER)" if r["threshold_support_inherited_from"] else ""
        print(f"  {r['variant']:<18} {r['outcome']:<6} {tau:>6} {eph:>12} {sph:>12} {weak:>6} {changed:>9}  "
              f"{r['verdict']}{inherit}")
    weak_rows = frame[frame["weak_identification_hard"]]
    if len(weak_rows):
        print(f"\n  {len(weak_rows)} (variant, outcome) cell(s) downgraded by a HARD "
              f"weak-identification flag (Task 4 -- the battery used to skip this check):")
        for _, r in weak_rows.iterrows():
            print(f"     - {r['variant']}/{r['outcome']}: {r['weak_identification_reason']}")
    nc = frame[frame["variant"].isin(CONTROL_VARIANTS)]
    if len(nc):
        print(f"\n  with-controls variants -- CONDITIONING CHECK on tau_hat")
        print(f"  {CONTROL_VARIANT_CAVEAT}")
        print(f"\n  {'Variant':<20} {'Outcome':<8} {'primary tau%':>13} {'variant tau%':>13} "
              f"{'abs diff':>10} {'rel diff':>9} {'n tracts':>9}  {'primary in variant CI':>21}  "
              f"{'variant in primary CI':>21}")
        print("  " + "-" * 136)
        for _, r in nc.iterrows():
            prim = frame[(frame["variant"] == "primary") & (frame["outcome"] == r["outcome"])]
            p_tau = float(prim["tau_hat_pct"].iloc[0]) if len(prim) else float("nan")
            d = r["tau_hat_diff_vs_primary"]
            rd = r["tau_hat_reldiff_vs_primary"]
            print(f"  {r['variant']:<20} {r['outcome']:<8} {p_tau:>12.4f}% {r['tau_hat_pct']:>12.4f}% "
                  f"{d:>+10.6f} {rd:>+8.2%} {r['n_tracts']:>9,}  {r['primary_tau_in_variant_ci']:>21}  "
                  f"{r['variant_tau_in_primary_ci']:>21}")
        print("  (abs diff is in FIAR ratio units, rel diff is relative to the primary tau_hat.")
        print("   n tracts differs from the primary by construction: a with-controls row needs")
        print("   every control present. The two containment checks are asymmetric and neither")
        print("   implies the other. Reported; no conclusion drawn.)")

    n_changed = int(frame["verdict_changed_vs_primary"].sum())
    print(f"\n  {n_changed} of {len(frame) - 3} non-primary (variant, outcome) cells change verdict vs the primary.")
    if n_changed == 0:
        print("  => The substantive H3 conclusion is ROBUST to every alternative tested.")
    else:
        chg = frame[frame["verdict_changed_vs_primary"]]
        for _, r in chg.iterrows():
            print(f"     - {r['variant']}/{r['outcome']}: primary '{r['primary_verdict']}' -> '{r['verdict']}'")
        print("  => H3 conclusion is SPECIFICATION-SENSITIVE for the cells listed above; interpret with care.")


# =============================================================
# H2 — DO THE COVERAGE OUTCOMES CHANGE 2023 -> 2024?
# =============================================================
# THIS IS A PRIMARY-HYPOTHESIS TEST, NOT A ROBUSTNESS CHECK. It is hosted in this
# file for one reason only: 10b already builds the Steps A-C panel and each
# outcome's estimation sample, and H2 must run on EXACTLY those samples. Building
# a second panel in a second file is how two tests of the same data stop
# describing the same tracts. Nothing about "robustness" attaches to the result --
# H2 verdicts are as confirmatory as H3's.
#
# The rule is preregistered in full: docs/preregistration_sq2.md, Entry 5, fixed
# 2026-07-29 BEFORE any test of this null had ever been computed. Nothing here
# decides anything; it implements that entry.
H2_DIR: str = os.path.join("output", "tables", "sq2")
H2_FILENAME: str = "threshold_h2_year_change.csv"

# Confirmatory family (Holm-corrected across these three two-sided p-values) and
# the descriptive companion, which takes NO Holm membership and NO verdict.
H2_FAMILY: List[str] = ["CER", "CDI", "DII"]
H2_DESCRIPTIVE: List[str] = ["CTU"]

H2_VERDICT_SUPPORTED: str = "supported"
H2_VERDICT_CONTRADICTED: str = "contradicted"
H2_VERDICT_NOT_SUPPORTED: str = "not supported"
H2_VERDICT_DESCRIPTIVE: str = "descriptive -- no verdict"

# Carried into every verdict row and into the CSV, unchanged from Entry 5. The
# wording is fixed by the author; the two count ranges were corrected once, in the
# commit that appended Entry 5, against the realised post-A1 samples. Do not edit
# this string here -- edit the preregistration first, or the two disagree and the
# test that compares them fails.
H2_CAVEAT: str = (
    "At this sample size (~22,900–24,600 tracts per outcome, ~1,900–2,000 county "
    "clusters), statistical significance is a weak filter: p-values shrink "
    "mechanically as samples grow (Lin, Lucas & Shmueli 2013), so the effect-size "
    "column, not the verdict, is the substantive quantity.")


def assign_h2_verdict(p_holm: float, mean_change: float, alpha: float) -> str:
    """
    Entry 5's per-outcome H2 verdict. THREE branches, no aggregate verdict.

    Each outcome is oriented positive = adverse, so the sign of *mean_change* is
    the direction:
      supported     -- p_holm < alpha AND the point estimate is adverse (> 0)
      contradicted  -- p_holm < alpha AND the point estimate is favourable (< 0)
      not supported -- otherwise

    A significant result in the FAVOURABLE direction is "contradicted", not "not
    supported": the data speak against the hypothesis rather than failing to speak.
    An exactly-zero or non-finite estimate is neither adverse nor favourable and
    falls to "not supported".

    Pure: no I/O, no state. Mirrors 10_SQ2_threshold.assign_h3_verdict's shape so
    the two verdict rules read alike.
    """
    if not np.isfinite(p_holm) or not np.isfinite(mean_change):
        return H2_VERDICT_NOT_SUPPORTED
    if p_holm >= alpha:
        return H2_VERDICT_NOT_SUPPORTED
    if mean_change > 0:
        return H2_VERDICT_SUPPORTED
    if mean_change < 0:
        return H2_VERDICT_CONTRADICTED
    return H2_VERDICT_NOT_SUPPORTED


def _h2_weighted_mean(v: np.ndarray, w: np.ndarray) -> float:
    """Policy-weighted mean of *v*. NaN when no weight remains."""
    sw = float(w.sum())
    return float(np.sum(v * w) / sw) if sw > 0 else float("nan")


def _h2_cluster_bootstrap(
    v: np.ndarray, w: np.ndarray, cluster_ids: np.ndarray, n_boot: int, seed: int,
) -> np.ndarray:
    """
    County-block bootstrap of the policy-weighted mean: resample whole counties
    with replacement, recompute the weighted mean per draw.

    The resampling is 10_SQ2_threshold.bootstrap_threshold_and_slope's pattern,
    not a second one -- one seeded generator, np.unique clusters, a row index per
    cluster built once, and rng.choice over the cluster labels inside the loop.
    No draw is taken anywhere else in this function.
    """
    rng = np.random.default_rng(seed)
    clusters = np.unique(cluster_ids)
    idx_by_cluster = {c: np.flatnonzero(cluster_ids == c) for c in clusters}
    out = np.empty(n_boot)
    for b in range(n_boot):
        drawn = rng.choice(clusters, size=len(clusters), replace=True)
        rows = np.concatenate([idx_by_cluster[c] for c in drawn])
        out[b] = _h2_weighted_mean(v[rows], w[rows])
    return out


def h2_year_change(
    tr, df: pd.DataFrame, q_col: str, n_boot: int, seed: int, mode: str,
) -> pd.DataFrame:
    """
    H2 per outcome: does the policy-weighted 2023->2024 change differ from zero?

    Implements docs/preregistration_sq2.md Entry 5 and decides nothing itself.

    Sample. Each outcome runs on tr.prepare_outcome_sample() -- THE H3 estimation
    sample for that outcome, not a copy of its rule: CER on the baseline sample
    with the full-exit tracts, CDI/DII on the both-year-floored sample of
    preregistration entry 2. CTU takes the same intensive-margin construction as
    CDI/DII, being an intensive-margin ratio itself. Weights (n_policies) and
    clusters (county5) come from the same panel, so H2 and H3 describe the same
    tracts by construction.

    Test. County-block bootstrap of the weighted mean; the TWO-SIDED plus-one p
    (tr._plus_one_bootstrap_p at its default side, the estimator used everywhere
    else in this project) is the headline; the one-sided adverse p is reported and
    is never decisive. Holm across the three CONFIRMATORY two-sided p-values only
    -- CTU is outside the family and carries no Holm value and no verdict.

    H2 is NOT affected by the H3 slope hypothesis becoming one-sided
    (docs/decisions_sq2.md, entry D3): that entry changed the confirmatory test of
    delta_beta and nothing else. H2 asks whether the mean year-on-year change is
    zero, in either direction, and stays two-sided.

    Returns one row per outcome. Writes nothing.
    """
    alpha = tr.H3_ALPHA
    rows: List[dict[str, Any]] = []
    raw_two: dict[str, float] = {}

    for outcome in H2_FAMILY + H2_DESCRIPTIVE:
        confirmatory = outcome in H2_FAMILY
        if outcome not in df.columns:
            print(f"  H2: column {outcome} absent from the panel -- skipped.")
            continue
        sub, _meta = tr.prepare_outcome_sample(df, outcome, q_col)
        v = sub[outcome].to_numpy(dtype=float)
        w = sub["weight"].to_numpy(dtype=float)
        clu = sub["cluster"].to_numpy()

        point = _h2_weighted_mean(v, w)
        boot = _h2_cluster_bootstrap(v, w, clu, n_boot, seed)
        finite = boot[np.isfinite(boot)]
        ci_lo = float(np.percentile(finite, 2.5)) if len(finite) else float("nan")
        ci_hi = float(np.percentile(finite, 97.5)) if len(finite) else float("nan")
        p_two = tr._plus_one_bootstrap_p(boot, 0.0)   # default side: two_sided
        # One-sided, adverse (H1: mean change > 0), same plus-one estimator.
        p_one = (float((1 + int(np.sum(finite <= 0.0))) / (1 + len(finite)))
                 if len(finite) else float("nan"))
        if confirmatory:
            raw_two[outcome] = p_two

        rows.append({
            "outcome": outcome,
            "role": "confirmatory" if confirmatory else "descriptive",
            "n_tracts": int(len(v)),
            "n_counties": int(len(np.unique(clu))),
            "total_weight": float(w.sum()),
            "mean_change": point,
            "mean_change_pp": tr.outcome_ratio_to_pp(point),
            "ci_low_pp": tr.outcome_ratio_to_pp(ci_lo),
            "ci_high_pp": tr.outcome_ratio_to_pp(ci_hi),
            "p_two_raw": p_two,
            "p_one_adverse": p_one,
            "p_holm": float("nan"),          # filled below, confirmatory rows only
            "verdict": H2_VERDICT_DESCRIPTIVE,
            "caveat": H2_CAVEAT,
            "holm_family_size": len(H2_FAMILY),
            "alpha": alpha,
            "bootstrap_draws": n_boot,
            "seed": seed,
            # H2 IS POLICY-WEIGHTED AND IS OUT OF SCOPE OF D4. It must never
            # inherit tr.WEIGHTING, which now reads "equal; one tract = one
            # observation" and would silently mislabel this table as equal-tract.
            "weighting": "policy (w = baseline in-force policies) -- H2's own, unchanged by D4",
            "weight_variable": "n_policies (baseline in-force policies)",
            "run_mode": mode,
            "valid_for_inference": (mode == "final"),
        })

    # Holm across the three two-sided p-values ONLY. CTU is not in raw_two, so it
    # cannot enter the family however the loop above is later edited.
    holm = tr.holm_correction(raw_two) if raw_two else {}
    for r in rows:
        if r["role"] != "confirmatory":
            continue
        r["p_holm"] = holm.get(r["outcome"], float("nan"))
        r["verdict"] = assign_h2_verdict(r["p_holm"], r["mean_change"], alpha)
    return pd.DataFrame(rows)


def _print_h2(frame: pd.DataFrame) -> None:
    """Console block for H2. Reporting only."""
    print(f"\n{'=' * 78}\nH2 -- do the coverage outcomes change 2023 -> 2024?\n{'=' * 78}")
    if frame.empty:
        print("  No outcome column present on the panel; nothing tested.")
        return
    print("  Preregistered rule: docs/preregistration_sq2.md, Entry 5. Positive = adverse.")
    print("  Verdicts are PER OUTCOME; there is no aggregate H2 verdict.")
    print(f"  Weighting: {frame['weighting'].iloc[0]} (w = {frame['weight_variable'].iloc[0]}); "
          f"{int(frame['bootstrap_draws'].iloc[0])} county-block draws, seed "
          f"{int(frame['seed'].iloc[0])}.")
    if not bool(frame["valid_for_inference"].iloc[0]):
        print(f"  *** run_mode={frame['run_mode'].iloc[0]} -- NOT valid for inference. ***")
    print(f"\n  {'outcome':<8} {'role':<13} {'n':>7} {'change (pp)':>12} "
          f"{'95% CI (pp)':>22} {'p 2-sided':>10} {'p Holm':>9}  verdict")
    print(f"  {'-' * 104}")
    for _, r in frame.iterrows():
        ci = f"[{r['ci_low_pp']:.4f}, {r['ci_high_pp']:.4f}]"
        holm = "     --  " if not np.isfinite(r["p_holm"]) else f"{r['p_holm']:>9.4f}"
        print(f"  {r['outcome']:<8} {r['role']:<13} {r['n_tracts']:>7,} "
              f"{r['mean_change_pp']:>12.4f} {ci:>22} {r['p_two_raw']:>10.4f} {holm}  {r['verdict']}")
    print(f"  {'-' * 104}")
    # RESOLUTION FLOOR. The plus-one estimator cannot return a two-sided p below
    # 2/(1+n_boot), so Holm across the family cannot return below
    # len(family)*that. When that floor is >= alpha, NO outcome can reach
    # "supported" however the data fall, and every "not supported" in the table
    # above is a statement about the draw count rather than about the data. This
    # is arithmetic, not a result, and it is printed so the table cannot be read
    # as one.
    n_boot = int(frame["bootstrap_draws"].iloc[0])
    alpha = float(frame["alpha"].iloc[0])
    p_floor = 2.0 / (1.0 + n_boot)
    holm_floor = len(H2_FAMILY) * p_floor
    if holm_floor >= alpha:
        print(f"\n  *** RESOLUTION FLOOR: with {n_boot} draws the smallest attainable two-sided p is")
        print(f"      {p_floor:.4f}, so the smallest attainable p_Holm is {holm_floor:.4f} >= alpha={alpha}.")
        print(f"      NO outcome can be 'supported' at this draw count. The verdict column above is")
        print(f"      uninformative about the data; the effect sizes and intervals are not.")
    print(f"\n  {H2_CAVEAT}")


def main(mode: str = "final", n_boot: Optional[int] = None,
         allow_dirty: bool = False, force: bool = False) -> None:
    started = time.time()
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_robustness")
    proc_dir = os.path.join(BASE_DIR, tr.PROCESSED_DATA_DIR)
    # D-RULE (2026-08-02): threshold_h3_robustness.csv is a canonical result
    # table and follows the other two into output/tables/sq2/; smoke mirrors
    # the layout under data/processed/smoke/, as everywhere else.
    out_dir = os.path.join(proc_dir, "smoke") if mode == "smoke" else proc_dir
    results_dir = tr.resolve_out_dirs(mode, BASE_DIR)["results_dir"]
    os.makedirs(results_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)
    nfip_path = os.path.join(proc_dir, tr.NFIP_ANALYSIS_FILENAME)
    tr._PROC_DIR = proc_dir  # so tr._income_tercile_masks() can reach the national panel if used
    n_boot = n_boot if n_boot is not None else (tr.SMOKE_N_BOOT if mode == "smoke" else ROB_N_BOOT_DEFAULT)

    # Artefacts that correspond to no commit cannot support a reproducibility
    # claim; an input superseded by something it was derived from produces
    # numbers about a sample that no longer exists. Both checked before any work.
    #
    # The declared inputs are 10_SQ2_threshold's OWN, read from that module
    # rather than restated: this battery rebuilds the identical Steps A-C panel
    # through tr, so a second list here could drift away from the panel it is
    # actually describing.
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                             "10b_SQ2_robustness.py")
    inputs = tr.stage_inputs(BASE_DIR)
    declared = core_io.validate_inputs(inputs, BASE_DIR)
    stale = core_io.assert_inputs_not_stale(inputs, BASE_DIR, force,
                                            "10b_SQ2_robustness.py")

    print(f"10b robustness started (mode={mode}, n_boot={n_boot}).")
    print(f"\n{'=' * 70}\nSteps A-C -- panel (national, baseline {tr.BASELINE_YEAR})\n{'=' * 70}")
    df = _build_panel(tr, proc_dir, nfip_path)

    frame = run_robustness(tr, df, n_boot, tr.RANDOM_SEED, out_dir)
    path = os.path.join(results_dir, ROBUSTNESS_FILENAME)
    frame.to_csv(path, index=False)
    print(f"\nSaved {ROBUSTNESS_FILENAME} ({len(frame)} rows) to {os.path.relpath(path, BASE_DIR)}")
    _print_robustness(frame)

    # Read-only collinearity diagnostic, at the PRIMARY tau_hat per outcome --
    # taken from the battery's own primary rows rather than read back from
    # threshold_h3_summary.csv, so the diagnostic cannot end up describing a
    # different run from the one it is printed beside.
    tau_by_outcome = {r["outcome"]: float(r["tau_hat"])
                      for _, r in frame[frame["variant"] == "primary"].iterrows()}
    collin = collinearity_by_regime(tr, df, tau_by_outcome,
                                    tr.FIAR_DEFINITION_COLS["CBO"][0], mode)
    collin_dir = os.path.join(BASE_DIR, COLLINEARITY_DIR)
    os.makedirs(collin_dir, exist_ok=True)
    collin_path = os.path.join(collin_dir, COLLINEARITY_FILENAME)
    collin.to_csv(collin_path, index=False)
    print(f"\nSaved {COLLINEARITY_FILENAME} ({len(collin)} rows) to "
          f"{os.path.relpath(collin_path, BASE_DIR)}")
    _print_collinearity(collin)

    # H2 -- a PRIMARY hypothesis test, hosted here for the panel (see the section
    # header above h2_year_change). It reuses the panel and each outcome's H3
    # estimation sample, and shares this stage's bootstrap size and seed rather
    # than declaring its own: one draw count per run, recorded in the CSV.
    h2 = h2_year_change(tr, df, tr.FIAR_DEFINITION_COLS["CBO"][0], n_boot,
                        tr.RANDOM_SEED, mode)
    h2_dir = os.path.join(BASE_DIR, H2_DIR)
    os.makedirs(h2_dir, exist_ok=True)
    h2_path = os.path.join(h2_dir, H2_FILENAME)
    h2.to_csv(h2_path, index=False)
    print(f"\nSaved {H2_FILENAME} ({len(h2)} rows) to {os.path.relpath(h2_path, BASE_DIR)}")
    _print_h2(h2)

    changed = frame[frame.get("verdict_changed_vs_primary", False) == True]  # noqa: E712
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="10b_SQ2_robustness.py",
        base_dir=BASE_DIR,
        input_paths=[i.path for i in inputs if os.path.exists(i.path)],
        outputs=[core_io.project_relative(path, BASE_DIR),
                 core_io.project_relative(collin_path, BASE_DIR),
                 core_io.project_relative(h2_path, BASE_DIR),
                 LOG_PATH.replace(os.sep, "/")],
        runtime_seconds=time.time() - started,
        git=git,
        seed=tr.RANDOM_SEED,
        warnings=[f"{r['variant']}/{r['outcome']}: verdict changed vs primary"
                  for _, r in changed.iterrows()],
        stale_inputs=stale,
        extra={
            # This stage stopped being robustness-only when the H2 test was added:
            # H2 verdicts are as confirmatory as H3's, so a manifest still saying
            # "states_hypothesis_verdict: False" would be a false claim of the
            # exact kind this project corrects elsewhere. The H3 battery within it
            # remains robustness and still states no H3 verdict; the flag below is
            # about the STAGE, and its scope is named beside it.
            "role": "SQ2 robustness battery + the primary H2 year-change test",
            "states_hypothesis_verdict": True,
            "hypothesis_verdicts_stated": ["H2 (per outcome; see Entry 5)"],
            "h3_verdict_stated": False,
            "declared_inputs": declared,
            "config": {"mode": mode, "n_boot": n_boot,
                       "primary_script": "10_SQ2_threshold.py",
                       "n_variants": int(frame["variant"].nunique())
                       if "variant" in frame else None},
        },
    )
    manifest_rel = core_io.write_manifest(
        os.path.join(BASE_DIR, OUT_MANIFEST), manifest, BASE_DIR)
    print(f"  Manifest: {manifest_rel}")
    print(f"  Log:      {LOG_PATH.replace(os.sep, '/')}")
    print("\n10b robustness finished.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SQ2/H3 robustness battery.")
    parser.add_argument("--mode", choices=["smoke", "final"], default="final")
    parser.add_argument("--n-boot", type=int, default=None,
                        help=f"bootstrap draws (default: 100 smoke / {ROB_N_BOOT_DEFAULT} final).")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="run even though the git working tree is dirty. Outputs from "
                             "such a run correspond to no commit and must not be cited as "
                             "reproducible from one.")
    parser.add_argument("--force", action="store_true",
                        help="run even though a declared input is older than something it "
                             "was derived from. The manifest records which.")
    args = parser.parse_args()
    ALLOW_DIRTY = args.allow_dirty
    FORCE_STALE = args.force

    _tee = core_io.Tee(sys.stdout, os.path.join(BASE_DIR, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(mode=args.mode, n_boot=args.n_boot,
             allow_dirty=args.allow_dirty, force=args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
