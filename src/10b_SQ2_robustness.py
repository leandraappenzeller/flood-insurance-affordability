"""10b_SQ2_robustness.py - SQ2 H3 robustness battery and the primary H2 test

PURPOSE   Asks ONE question of H3: does the substantive per-outcome verdict for
          CER / CDI / DII change under reasonable alternative specifications?
          The primary specification is BIVARIATE (outcome on FIAR alone), fully
          switching (Hansen's own model), equal-tract OLS, CBO FIAR, a 5 %
          regime-size floor on the threshold grid and no quantile trim (D-B),
          an own threshold per outcome, and the intersection-union slope test of
          10_SQ2_threshold.SLOPE_HYPOTHESIS (beta_above > 0 AND delta_beta > 0,
          each one-sided at alpha on HC0 standard errors at tau_hat, D-C), each
          outcome concluded on its own raw p with NO multiplicity correction
          (D-A). Each variant re-runs that pipeline with ONE thing changed:
            choi_fiar           Choi et al. (2024) FIAR = mean_premium / income
                                (vs CBO median_premium / income)
            regime_floor_0.025  looser / tighter regime-size floor (2.5 % and
            regime_floor_0.10   10 %; 10 % is the value in force before D-B)
            trim_0.15_legacy    the RETIRED rule: Hansen's 15 % quantile trim
                                with the pre-D-B 10 % floor; reproduces the
                                frozen pre-D-B primary bit-identically
            imposed_cer_tau     CDI/DII evaluated at CER's estimated tau (the
                                former pre-registered headline); reports no set
            building_only       CDI_building instead of the total-coverage
                                CDI; its DII row is the primary's, copied (the
                                headline DII is the building deductible since
                                SQ2-DED)
            combined_deductible DII only: DII_combined, the building + contents
                                deductible (the headline from C1 until SQ2-DED)
          Stage 2b (the Hansen LR confidence set) is computed by the primary
          module's own functions for every variant that estimates a threshold.
          Also here: the HLS B = 999 sensitivity on ONE cell (A.6), and H2 - a
          PRIMARY hypothesis test, hosted here because it must run on exactly
          the estimation samples this file builds (rule: preregistration_sq2.md
          Entry 5; per-outcome verdict on the raw two-sided p; CTU descriptive;
          DII_combined a robustness row with a verdict by the same rule, SQ2-DED).
INPUTS    data/processed/acs_analysis_<year>.parquet  <- 06
          data/processed/fiar_tract_B19013_<year>.parquet  <- 09
          data/processed/nfip_sfh_analysis.parquet  <- 03
          data/processed/tract_units_<year>_<year>.parquet  <- 07b
          data/processed/unit_panel_<year>_<year>.parquet  <- 07b
          data/raw/acs22_cousub22_tract22_st09.txt  <- raw download
          data/raw/tab20_tract20_tract10_natl.txt  <- raw download
          output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points.csv
              <- sq2_hls
            10_SQ2_threshold's declared inputs (tr.stage_inputs), the panel rebuilt through 10's
            builders; since D4.8 the declaration includes the unit files and the mandatory points
            (D4.6-2)
OUTPUTS   output/tables/sq2/robustness/sq2_robustness_manifest.json
          output/tables/sq2/robustness/threshold_h2_year_change.csv
          output/tables/sq2/robustness/threshold_h3_hls_set_b999.csv  -> 13
          output/tables/sq2/robustness/threshold_h3_robustness.csv  -> sq2_trim_diagnostic, 13
            output/tables/sq2/robustness/ (the smoke mirror under --mode smoke):
            threshold_h3_robustness: one row per (variant, outcome) - verdict, the existence and
            confirmatory slope p (raw), tau_hat and its LR 95 % set, Delta-beta with its HC0 SE,
            the fitted values at tau_hat, verdict_changed_vs_primary, the weak-identification
            flags, the inherited support of an imposed-tau outcome, and four tau-comparison columns
            no variant fills (always empty; a register finding). threshold_h3_hls_set_b999: one
            row, the HLS set of HLS_B_SENS_CELL at B = 999 in threshold_h3_hls_set.csv's schema.
            threshold_h2_year_change: one row per outcome, the policy-weighted 2023->2024 mean
            change with a county-block 95 % CI in pp, the two-sided and one-sided-adverse p, a
            per-outcome verdict; CTU descriptive; DII_combined role robustness (SQ2-DED)
            log output/logs/sq2_robustness.log
RUN       python src/10b_SQ2_robustness.py [--mode smoke|final] [--n-boot N]
            [--allow-dirty] [--force]; after 10. Robustness, not the headline:
            the default draw count (ROB_N_BOOT_DEFAULT) is below 10's final one.
CONTENTS  1 IMPORTS AND CONFIGURATION                 ROBUSTNESS_FILENAME
          2 ONE VARIANT: SAMPLE, ESTIMATE, SUPPORT    _build_panel
          3 HLS B SENSITIVITY (A.6)                   hls_b_sensitivity
          4 THE BATTERY AND ITS REPORT                run_robustness
          5 H2 - THE YEAR-CHANGE TEST                 H2_FILENAME
          6 MAIN                                      main
CONTRACT  FIAR candidate only (C2.4): nothing here reads THRESHOLD_CANDIDATES;
          every variant is equal-tract OLS (D4) with no controls; the slope test
          is one-sided, so a variant can only fail to support H3. The H3
          battery states no H3 verdict; H2 verdicts are as confirmatory as
          H3's, and the manifest says so. H2_CAVEAT is Entry 5's text and is
          compared with it by a test. Reuses 10's machinery through
          core_io.load_sibling and sets tr._PROC_DIR on its copy.
REGISTER  D-A; D-B; D-C; D4; C2.4; Entry 5; A.6/A.7; D-RULE; F-26; PASS-1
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

import duckdb
import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(BASE_DIR, "src"))

# The neutral provenance layer — files, hashes, git, console; nothing about SQ1.
# It also carries load_sibling(), the digit-prefixed-stage importer this file
# used to keep its own copy of (one of nine in the repo).
import core_io
import labels as GL  # noqa: E402

# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

ROBUSTNESS_FILENAME = core_io.THRESHOLD_H3_ROBUSTNESS_TABLE

#: A.6 / A.7: the primary grid bootstrap runs at B = HLS_B_PRIMARY = 399. ONE
#: cell is re-run at 999 as the declared sensitivity. Why this cell: CDI is the
#: outcome whose Stage-2 profile carries the tightest cluster of local minima
#: (Part B), so it is where the per-point quantile has the most to resolve.
#: Why only one: B sets the precision of the per-point quantile, not the
#: resolution of the set -- that is the grid's -- so a second cell would buy a
#: second draw of the same fact at 2.5x the cost of the primary run.
HLS_B_SENSITIVITY: int = 999
HLS_B_SENS_CELL: tuple[str, str, str] = ("FIAR", "CDI", "censoring_controls")
HLS_B_SENS_FILENAME = core_io.THRESHOLD_H3_HLS_SET_B999_TABLE
ROB_N_BOOT_DEFAULT = 500   # robustness default (< 10_SQ2 --mode final's 2000)

ANALYSIS_NAME: str = "SQ2 H3 robustness battery — alternative specifications"

# One fixed path per artefact. Opened in WRITE mode: a re-run replaces its log.
LOG_PATH: str = os.path.join("output", "logs", "sq2_robustness.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "sq2", "robustness",
                                 "sq2_robustness_manifest.json")

# The boolean weak-identification flags 10_SQ2_threshold.compute_weak_id_flags()
# returns, in the order they are written to threshold_h3_robustness.csv. Listed
# here (rather than read off a returned dict) so a variant whose ESTIMATION
# FAILED still emits every column, and the CSV has one fixed schema.
# The five below are the WHOLE set compute_weak_id_flags() returns.
WEAK_ID_BOOL_COLUMNS: tuple[str, ...] = (
    "weak_identification_flag",
    "weak_identification_hard",
    "threshold_at_grid_boundary",
    "objective_profile_flat",
    "insufficient_common_support",
)


# #####################################################################
# 2  ONE VARIANT: SAMPLE, ESTIMATE, SUPPORT
# #####################################################################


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
                    controls: list[str] | None = None) -> pd.DataFrame:
    """
    THE estimation sample for one outcome in this file: every variant in the
    battery takes it from here, so no two variants can silently describe
    different sets of tracts.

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

    The controlled variants this paragraph was written for were removed on
    2026-08-10 (controls change the estimand rather than checking the bivariate
    result), so the completeness filter now only ever sees the outcome and the
    threshold variable. The rule is kept as written because it is the reason a
    future controlled variant would still be estimated on its own tracts.
    """
    log: list[Any] = []
    cols = [outcome_col, q_col] + list(controls or [])
    base = tr.apply_outcome_base_filters(df, outcome_col, log).copy()
    return tr.drop_incomplete(base, cols, "ROB", log)


def _variant_estimate(
    tr, df: pd.DataFrame, outcome_col: str, q_col: str,
    min_regime_frac: float, n_boot: int, seed: int,
    fixed_tau: float | None = None,
    control_cols: list[str] | None = None,
    legacy_trim: float | None = None,
) -> dict[str, Any]:
    """One outcome under one variant. Mirrors estimate_outcome_h3() but with the
    knobs (regime floor / q_col / fixed_tau / building-only outcome column /
    control set / the explicitly-named legacy trim)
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
    controls: list[str] = list(control_cols or [])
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
            # THE ONE PLACE THE RETIRED TRIM IS REACHABLE, AND IT IS NAMED.
            # legacy_trim is None for every variant except trim_0.15_legacy, and
            # the two grid rules are SEPARATE FUNCTIONS -- there is no default
            # trim a variant could drift back onto (D-B, 2026-08-20).
            if legacy_trim is None:
                grid = tr.build_threshold_grid(q, tr.GRID_MAX_POINTS, min_regime_frac)
            else:
                grid = tr.build_threshold_grid_hansen_trim(
                    q, legacy_trim, tr.GRID_MAX_POINTS, min_regime_frac)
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
            # The IUT's SECOND component (D-C): the battery must apply the
            # SAME rule as the primary or a variant verdict would differ for a
            # reason unrelated to what the variant varies.
            "beta_above_se": rel["beta_above_se"],
            "beta_above_z": rel["beta_above_z"],
            "beta_above_p_one_sided": rel["beta_above_p_one_sided"],
            # DESCRIPTIVE only, exactly as in the primary: no SE, no p, no correction.
            "fitted_below_at_tau": rel["fitted_below_at_tau"],
            "fitted_above_at_tau": rel["fitted_above_at_tau"],
            "estimated_level_discontinuity": rel["estimated_level_discontinuity"],
            # The jump test (D-D). Every variant here is BIVARIATE, so it is
            # computed for all of them; it reaches no verdict in this file
            # either -- assign_h3_verdict does not take it.
            "level_jump_se_jumpspec": rel["level_jump_se_jumpspec"],
            "level_jump_z_jumpspec": rel["level_jump_z_jumpspec"],
            "level_jump_p_one_sided_jumpspec": rel["level_jump_p_one_sided_jumpspec"],
            "level_jump_note": tr.LEVEL_JUMP_NOTE,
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
                    **{k: k in ("weak_identification_flag", "weak_identification_hard")
                       for k in WEAK_ID_BOOL_COLUMNS},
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


def _finalize_variant(tr, variant: str, per_outcome: dict[str, dict[str, Any]]) -> list[dict[str,
                                                                                             Any]]:
    """Decide each outcome's support flags within a variant and assign each
    verdict, exactly as run_h3_analysis() does for the primary.

    NO MULTIPLICITY CORRECTION (D-A, 2026-08-20). Each outcome is decided on its
    own raw p at tr.H3_ALPHA. The battery must mirror the primary's rule exactly,
    or a variant's verdict would differ from the primary's for a reason that has
    nothing to do with what the variant varies."""
    # --- existence, over the outcomes that ran their OWN test -----------------
    for _o, r in per_outcome.items():
        r["threshold_support_inherited_from"] = ""
        r["inherited_existence_p_raw"] = float("nan")
        if r.get("imposed_tau"):
            continue                       # settled below, from CER's own result
        r["threshold_supported"] = bool(r["estimation_ok"]
                                        and np.isfinite(r["existence_p_raw"])
                                        and r["existence_p_raw"] < tr.H3_ALPHA)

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
        # The premise carried forward is CER's OWN RAW existence p -- the number
        # its support flag was actually decided on since D-A. Inheriting a
        # corrected p here would attribute to the imposed-tau row a quantity no
        # test in this file computes any more.
        inherited_p = cer.get("existence_p_raw", float("nan"))
    else:
        inherited, inherited_p = float("nan"), float("nan")
    for _o, r in per_outcome.items():
        if not r.get("imposed_tau"):
            continue
        r["threshold_supported"] = inherited
        r["threshold_support_inherited_from"] = "CER"
        r["inherited_existence_p_raw"] = inherited_p

    # --- slope: CONFIRMATORY and one-sided (tr.SLOPE_HYPOTHESIS) -------------
    # Each outcome on its own raw p at alpha, uncorrected (D-A). There is no
    # family and no exploratory downward mirror; failing to reject yields
    # NO_SLOPE_INCREASE, never a "contradicted" verdict.
    rows: list[dict[str, Any]] = []
    for _o, r in per_outcome.items():
        r["slope_hypothesis"] = tr.SLOPE_HYPOTHESIS
        r["multiplicity_correction"] = tr.MULTIPLICITY_CORRECTION
        r["slope_increase_supported"] = bool(r["estimation_ok"]
                                             and np.isfinite(r["slope_p_one_sided"])
                                             and r["slope_p_one_sided"] < tr.H3_ALPHA)
        # D-C second component, same rule as the primary.
        r["beta_above_supported"] = bool(
            r["estimation_ok"]
            and np.isfinite(r.get("beta_above_p_one_sided", float("nan")))
            and r["beta_above_p_one_sided"] < tr.H3_ALPHA)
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
            beta_above_supported=r.get("beta_above_supported", False),
            slope_increase_supported=r["slope_increase_supported"])
        rows.append({"variant": variant, **r})
    return rows


# #####################################################################
# 3  HLS B SENSITIVITY (A.6)
# #####################################################################

def hls_b_sensitivity(tr, df, seed: int):
    """Re-run ONE cell's HLS set at B = 999 and return it in the set schema.

    SAME SCHEMA AS threshold_h3_hls_set.csv, built by the SAME function
    (tr.build_hls_set_table), so the B = 399 and B = 999 rows are read with one
    set of definitions -- outer hull, measure, component count -- and the `B`
    column is what distinguishes them. Nothing here re-implements the set.
    """
    cand, outcome, specification = HLS_B_SENS_CELL
    q_col = tr.THRESHOLD_CANDIDATES[cand]
    controls = tr.controls_for(outcome, specification)
    sub, _meta = tr.prepare_cell_sample(df, outcome, q_col, controls)
    y = sub[outcome].to_numpy(dtype=float)
    q = sub[q_col].to_numpy(dtype=float)
    X = (sub[controls].to_numpy(dtype=float) if controls
         else np.empty((len(sub), 0), dtype=float))
    grid = tr.build_threshold_grid(q, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
    tau_hat, sse_seq, fit = tr.estimate_threshold(y, q, X, grid, controls or None)
    hls = tr._hls_set_for_cell(y, q, X, grid, sse_seq, tau_hat, cand, outcome,
                               specification, seed, b=HLS_B_SENSITIVITY)
    # The Hansen comparison columns come from the same cell, so the sensitivity
    # row is readable on its own rather than only against the primary table.
    eta = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau_hat,
                                 nonpar=tr.ETA_NONPAR_PRIMARY)
    lr = (tr.lr_sequence_and_ci(sse_seq, grid, fit["sse"], len(y),
                                eta["eta_hat_sq"]) if eta["ok"] else None)
    row = {
        "threshold_variable": cand, "outcome": outcome,
        "specification": specification, "tau_hat": float(tau_hat),
        "_hls": hls,
        "tau_ci_low": lr["tau_ci_low"] if lr else float("nan"),
        "tau_ci_high": lr["tau_ci_high"] if lr else float("nan"),
        "tau_ci_n_components": lr["n_components_robust"] if lr else 0,
        "tau_ci_failure_reason": eta["failure_reason"],
    }
    return tr.build_hls_set_table([row])


# #####################################################################
# 4  THE BATTERY AND ITS REPORT
# #####################################################################

def run_robustness(tr, df: pd.DataFrame, n_boot: int, seed: int) -> pd.DataFrame:
    """Run every variant, compare each per-outcome verdict to the primary, and
    return the tidy robustness frame.

    *tr* is the loaded 10_SQ2_threshold module, *df* the panel, *n_boot* and
    *seed* the bootstrap settings. Returns one row per variant and outcome, with
    the primary verdict beside it."""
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
    variants = [
        ("primary",            std, cbo,  tr.MIN_REGIME_FRAC, False, None, None,
         "the approved primary specification: bivariate, fully switching"),
        # with_controls and risk_controls_only were REMOVED on 2026-08-10 by
        # author decision: adding controls changes the ESTIMAND rather than
        # providing a robustness check of the tract-level burden-response
        # relationship, so a "does the verdict survive?" reading of them was
        # never available. The bivariate primary is the specification; the
        # variants below all vary something other than the conditioning set.
        ("choi_fiar",          std, choi, tr.MIN_REGIME_FRAC, False, None, None,
         f"Choi et al. (2024) {GL.label('FIAR', False)} = "
         f"{GL.label('premium_mean', False)} / {GL.label('income', False)}"),
        # D-B (2026-08-20): the trim variants are retired with the trim rule
        # itself. What varies now is the REGIME FLOOR, which is the admissibility
        # rule the pipeline actually applies -- so the sensitivity row and the
        # primary answer the same question at different settings.
        ("regime_floor_0.025", std, cbo,  0.025, False, None, None,
         "looser regime-size floor (2.5% of tracts per regime)"),
        ("regime_floor_0.10",  std, cbo,  0.10, False, None, None,
         "tighter regime-size floor (10%) -- the value in force before D-B"),
        # The retired convention, kept as ONE labelled row so the thesis can show
        # what it gave. It is also the 1b regression anchor: this row must
        # reproduce the pre-D-B primary bit-identically (tau_hat, both regime
        # lines, both raw p-values), which is what proves the grid change is the
        # ONLY thing that moved.
        ("trim_0.15_legacy",   std, cbo,  0.10, False, None, 0.15,
         "RETIRED RULE, for comparison: Hansen 15% quantile trim with the "
         "pre-D-B 10% regime floor -- the exact admissibility rule the frozen "
         "primary used"),
        ("imposed_cer_tau",    std, cbo,  tr.MIN_REGIME_FRAC, True, None, None,
         f"{GL.label('CDI', False)} and {GL.label('DII', False)} evaluated at the "
         f"{GL.TAU_HAT} of the {GL.label('CER', False)} instead of their own break"),
        # SQ2-DED (2026-10-17): the headline DII IS the building deductible, so
        # building_only re-estimates CDI only (CER as every variant does); its
        # DII row is the primary's, copied and marked (None), not a second
        # estimate of the same column.
        ("building_only",      {"CER": "CER", "CDI": "CDI_building", "DII": None},
                               cbo, tr.MIN_REGIME_FRAC, False, None, None,
         f"building outcomes: {GL.label('CDI_building', False)} and "
         f"{GL.label('DII_building', False)}"),
        # DII alone: the building + contents deductible, the headline from C1
        # (b9fa5f9) until SQ2-DED. No CER or CDI row: nothing else varies.
        ("combined_deductible", {"DII": "DII_combined"},
                               cbo, tr.MIN_REGIME_FRAC, False, None, None,
         f"combined deductible: {GL.label('DII_combined', False)} (building plus "
         f"contents deductible) instead of the building deductible"),
    ]
    primary_rows: dict[str, dict[str, Any]] = {}

    all_rows: list[dict[str, Any]] = []
    verdict_by_variant: dict[str, dict[str, str]] = {}
    for label, omap, q_col, mrf, use_imposed, ctrl, legacy_trim, description in variants:
        rule = (f"floor={mrf}" if legacy_trim is None
                else f"LEGACY trim={legacy_trim} floor={mrf}")
        print(f"\n  [{label}] q={q_col} {rule}"
              f"{' imposed=CER tau' if use_imposed else ''}"
              f" controls={'+'.join(ctrl) if ctrl else 'NONE'} ...")
        # CER first (its own tau may be needed for the imposed variant). An
        # outcome absent from omap is not part of the variant; None copies the
        # primary's row.
        per_outcome: dict[str, dict[str, Any]] = {}
        cer_tau = float("nan")
        if "CER" in omap:
            r_cer = _variant_estimate(tr, df, omap["CER"], q_col, mrf, n_boot, seed,
                                      control_cols=ctrl, legacy_trim=legacy_trim)
            r_cer["reported_outcome"] = "CER"
            per_outcome["CER"] = r_cer
            cer_tau = r_cer.get("tau_hat", float("nan"))
        copied = [rep for rep in ("CDI", "DII") if rep in omap and omap[rep] is None]
        for rep in ("CDI", "DII"):
            if rep not in omap or omap[rep] is None:
                continue
            fixed = cer_tau if use_imposed and np.isfinite(cer_tau) else None
            r = _variant_estimate(tr, df, omap[rep], q_col, mrf, n_boot, seed,
                                  fixed_tau=fixed, control_cols=ctrl,
                                  legacy_trim=legacy_trim)
            r["reported_outcome"] = rep
            # threshold_supported is NOT pre-set here any more. It is settled in
            # _finalize_variant from CER's own raw existence result,
            # after that result exists -- the imposition premise is a value, not
            # a default (Task 5).
            per_outcome[rep] = r
        rows = _finalize_variant(tr, label, per_outcome)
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
                  f"(existence p={per_outcome['CER'].get('existence_p_raw', float('nan')):.4f}), "
                  f"yet its tau is still imposed on CDI/DII. The two inherit the "
                  f"unsupported premise -- see preregistration_sq2.md section 4.")
        for row in rows:
            row["spec"] = tr.MODEL_SPECIFICATION
            row["variant_description"] = description
        for rep in copied:
            rows.append({**primary_rows[rep], "variant": label,
                         "variant_description": (
                             f"{description}; the {GL.abbr(rep)} row is identical to the "
                             f"primary (the headline {GL.abbr(rep)} is the building "
                             f"deductible since SQ2-DED) - copied, not re-estimated")})
        if label == "primary":
            primary_rows = {row["reported_outcome"]: row for row in rows}
        all_rows.extend(rows)
        verdict_by_variant[label] = {row["reported_outcome"]: row["verdict"] for row in rows}

    # verdict_changed_vs_primary
    primary_v = verdict_by_variant["primary"]
    for row in all_rows:
        row["primary_verdict"] = primary_v.get(row["reported_outcome"], "")
        row["verdict_changed_vs_primary"] = (row["variant"] != "primary"
                                             and row["verdict"] != row["primary_verdict"])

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
        "existence_p_raw": r["existence_p_raw"],
        "multiplicity_correction": r.get("multiplicity_correction", tr.MULTIPLICITY_CORRECTION),
        "threshold_supported": r.get("threshold_supported", False),
        # Where an outcome's threshold support came from, and the p-value behind
        # it. Blank for an outcome that ran its own existence test; "CER" for an
        # imposed-tau outcome, whose support is INHERITED -- so a reader can see
        # the premise instead of inferring it from a blank cell.
        "threshold_support_inherited_from": r.get("threshold_support_inherited_from", ""),
        "inherited_existence_p_raw": r.get("inherited_existence_p_raw", float("nan")),
        "beta_below": r["beta_below"], "beta_above": r["beta_above"],
        "alpha_below": r["alpha_below"], "alpha_above": r["alpha_above"],
        "slope_hypothesis": r.get("slope_hypothesis", tr.SLOPE_HYPOTHESIS),
        "delta_beta": r["delta_beta"],
        "delta_beta_se": r["delta_beta_se"],
        "slope_p_one_sided": r["slope_p_one_sided"],
        "slope_increase_supported": r.get("slope_increase_supported", False),
        "beta_above_se": r.get("beta_above_se", float("nan")),
        "beta_above_z": r.get("beta_above_z", float("nan")),
        "beta_above_p_one_sided": r.get("beta_above_p_one_sided", float("nan")),
        "beta_above_supported": r.get("beta_above_supported", False),
        "level_jump_se_jumpspec": r.get("level_jump_se_jumpspec", float("nan")),
        "level_jump_z_jumpspec": r.get("level_jump_z_jumpspec", float("nan")),
        "level_jump_p_one_sided_jumpspec": r.get(
            "level_jump_p_one_sided_jumpspec", float("nan")),
        "level_jump_note": r.get("level_jump_note", tr.LEVEL_JUMP_NOTE),
        "threshold_variable": "FIAR",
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


def _print_robustness(frame: pd.DataFrame) -> None:
    print(f"\n{'=' * 78}\nSQ2 / H3 ROBUSTNESS -- does the substantive verdict change?\n{'=' * 78}")
    print(f"\n  {'Variant':<18} {'Outcome':<6} {'tau%':>6} {'exist p':>12} "
          f"{'slope p':>12} {'weak?':>6} {'changed?':>9}  Verdict")
    print("  " + "-" * 103)
    for _, r in frame.iterrows():
        changed = "CHANGED" if r["verdict_changed_vs_primary"] else ""
        tau = f"{r['tau_hat_pct']:.2f}" if np.isfinite(r["tau_hat_pct"]) else " n/a"
        eph = f"{r['existence_p_raw']:.4f}" if np.isfinite(r["existence_p_raw"]) else "  n/a"
        sph = f"{r['slope_p_one_sided']:.4f}" if np.isfinite(r["slope_p_one_sided"]) else "  n/a"
        weak = "HARD" if r["weak_identification_hard"] else ("soft"
                                                             if r["weak_identification_flag"]
                                                             else "")
        inherit = ("  (threshold support inherited from CER)"
                   if r["threshold_support_inherited_from"] else "")
        print(f"  {r['variant']:<18} {r['outcome']:<6} {tau:>6} {eph:>12} {sph:>12} {weak:>6} "
              f"{changed:>9}  "
              f"{r['verdict']}{inherit}")
    weak_rows = frame[frame["weak_identification_hard"]]
    if len(weak_rows):
        print(f"\n  {len(weak_rows)} (variant, outcome) cell(s) downgraded by a HARD "
              f"weak-identification flag (Task 4 -- the battery used to skip this check):")
        for _, r in weak_rows.iterrows():
            print(f"     - {r['variant']}/{r['outcome']}: {r['weak_identification_reason']}")

    n_changed = int(frame["verdict_changed_vs_primary"].sum())
    print(f"\n  {n_changed} of {len(frame) - 3} non-primary (variant, outcome) cells change "
          f"verdict vs the primary.")
    if n_changed == 0:
        print("  => The substantive H3 conclusion is ROBUST to every alternative tested.")
    else:
        chg = frame[frame["verdict_changed_vs_primary"]]
        for _, r in chg.iterrows():
            print(f"     - {r['variant']}/{r['outcome']}: primary '{r['primary_verdict']}' -> "
                  f"'{r['verdict']}'")
        print("  => H3 conclusion is SPECIFICATION-SENSITIVE for the cells listed above; interpret "
              "with care.")


# #####################################################################
# 5  H2 - THE YEAR-CHANGE TEST
# #####################################################################

# --- H2 — DO THE COVERAGE OUTCOMES CHANGE 2023 -> 2024? ---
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
H2_FILENAME: str = "threshold_h2_year_change.csv"

# The three CONFIRMATORY outcomes, each concluded on its own raw two-sided p at
# alpha (no correction, D-A), and the descriptive companion, which takes NO verdict.
H2_FAMILY: list[str] = ["CER", "CDI", "DII"]
H2_DESCRIPTIVE: list[str] = ["CTU"]
# SQ2-DED (2026-10-17): DII is the building deductible; the combined (building +
# contents) deductible runs beside it as a ROBUSTNESS row, role "robustness",
# with a verdict by the same rule that confirms nothing.
H2_ROBUSTNESS: list[str] = ["DII_combined"]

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


def assign_h2_verdict(p_two_raw: float, mean_change: float, alpha: float) -> str:
    """
    Entry 5's per-outcome H2 verdict. THREE branches, no aggregate verdict.

    Takes the RAW two-sided p. No multiplicity correction is applied anywhere in
    SQ2 since 2026-08-20 (D-A): CER, CDI and DII are three separate questions
    about three separate margins, and H2 makes no union claim across them either.

    Each outcome is oriented positive = adverse, so the sign of *mean_change* is
    the direction:
      supported     -- p_two_raw < alpha AND the point estimate is adverse (> 0)
      contradicted  -- p_two_raw < alpha AND the point estimate is favourable (< 0)
      not supported -- otherwise

    A significant result in the FAVOURABLE direction is "contradicted", not "not
    supported": the data speak against the hypothesis rather than failing to speak.
    An exactly-zero or non-finite estimate is neither adverse nor favourable and
    falls to "not supported".

    Pure: no I/O, no state. Mirrors 10_SQ2_threshold.assign_h3_verdict's shape so
    the two verdict rules read alike.

    *p_two_raw* is the raw two-sided p, *mean_change* the oriented point
    estimate, *alpha* the level. Returns one of the three H2 verdict strings.
    """
    if not np.isfinite(p_two_raw) or not np.isfinite(mean_change):
        return H2_VERDICT_NOT_SUPPORTED
    if p_two_raw >= alpha:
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
    is never decisive. Each CONFIRMATORY outcome is judged on its own raw
    two-sided p at alpha -- no correction (D-A) -- and CTU carries no verdict.

    H2 is NOT affected by the H3 slope hypothesis becoming one-sided
    (docs/decisions_sq2.md, entry D3): that entry changed the confirmatory test of
    delta_beta and nothing else. H2 asks whether the mean year-on-year change is
    zero, in either direction, and stays two-sided.

    Returns one row per outcome. Writes nothing.
    """
    alpha = tr.H3_ALPHA
    rows: list[dict[str, Any]] = []
    raw_two: dict[str, float] = {}

    for outcome in H2_FAMILY + H2_DESCRIPTIVE + H2_ROBUSTNESS:
        confirmatory = outcome in H2_FAMILY
        role = ("confirmatory" if confirmatory
                else "robustness" if outcome in H2_ROBUSTNESS else "descriptive")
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
            "role": role,
            "n_tracts": int(len(v)),
            "n_counties": int(len(np.unique(clu))),
            "total_weight": float(w.sum()),
            "mean_change": point,
            "mean_change_pp": tr.outcome_ratio_to_pp(point),
            "ci_low_pp": tr.outcome_ratio_to_pp(ci_lo),
            "ci_high_pp": tr.outcome_ratio_to_pp(ci_hi),
            "p_two_raw": p_two,
            "p_one_adverse": p_one,
            "verdict": H2_VERDICT_DESCRIPTIVE,
            "caveat": H2_CAVEAT,
            "multiplicity_correction": tr.MULTIPLICITY_CORRECTION,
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

    # Each confirmatory outcome on its OWN raw two-sided p at alpha (D-A). CTU
    # stays descriptive and takes no verdict, as before -- that is about what the
    # margin means, not about multiplicity.
    for r in rows:
        if r["role"] not in ("confirmatory", "robustness"):
            continue
        r["verdict"] = assign_h2_verdict(r["p_two_raw"], r["mean_change"], alpha)
    return pd.DataFrame(rows)


def _print_h2(frame: pd.DataFrame) -> None:
    """Console block for H2. Reporting only."""
    y0, y1 = sorted(core_io.run_context().years)          # PASS-1: the run's pair
    print(f"\n{'=' * 78}\nH2 -- do the coverage outcomes change {y0} -> {y1}?\n{'=' * 78}")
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
          f"{'95% CI (pp)':>22} {'p 2-sided':>10}  verdict")
    print(f"  {'-' * 94}")
    for _, r in frame.iterrows():
        ci = f"[{r['ci_low_pp']:.4f}, {r['ci_high_pp']:.4f}]"
        print(f"  {r['outcome']:<8} {r['role']:<13} {r['n_tracts']:>7,} "
              f"{r['mean_change_pp']:>12.4f} {ci:>22} {r['p_two_raw']:>10.4f}  {r['verdict']}")
    print(f"  {'-' * 94}")
    # RESOLUTION FLOOR. The plus-one estimator cannot return a two-sided p below
    # 2/(1+n_boot). Since D-A (2026-08-20) there is no Holm multiplier on top of
    # it, so the attainable floor IS that number -- three times smaller than the
    # old len(family)*p_floor, which is why a draw count that used to be
    # uninformative may no longer be. When the floor is >= alpha, NO outcome can
    # reach "supported" however the data fall, and every "not supported" in the
    # table above is a statement about the draw count rather than about the data.
    # This is arithmetic, not a result, and it is printed so the table cannot be
    # read as one.
    n_boot = int(frame["bootstrap_draws"].iloc[0])
    alpha = float(frame["alpha"].iloc[0])
    p_floor = 2.0 / (1.0 + n_boot)
    if p_floor >= alpha:
        print(f"\n  *** RESOLUTION FLOOR: with {n_boot} draws the smallest attainable two-sided p "
              f"is")
        print(f"      {p_floor:.4f} >= alpha={alpha}.")
        print("      NO outcome can be 'supported' at this draw count. The verdict column above is")
        print("      uninformative about the data; the effect sizes and intervals are not.")
    print(f"\n  {H2_CAVEAT}")
    # CL-4.6: the caveat's ranges are Entry 5's preregistered wording and stay
    # verbatim (they are also the CSV's caveat column); the realised n per
    # outcome is printed beside it, from the table above.
    print("  Realised: " + "; ".join(
        f"{r['outcome']} {int(r['n_tracts']):,} units / {int(r['n_counties']):,} counties"
        for _, r in frame.iterrows()) + ".")


# #####################################################################
# 6  MAIN
# #####################################################################

def main(mode: str = "final", n_boot: int | None = None,
         allow_dirty: bool = False, force: bool = False) -> None:
    """Entry point: the SQ2 robustness battery and the primary H2 test.

    *mode* is "final" or "smoke" (smoke writes under the smoke mirror), *n_boot*
    the bootstrap draws (default SMOKE_N_BOOT in smoke, ROB_N_BOOT_DEFAULT
    otherwise). Checks a clean working tree (unless *allow_dirty*) and 10's
    declared inputs (stale ones refused unless *force*), rebuilds 10's panel,
    writes the H3 robustness table, the HLS B = 999 sensitivity and the H2
    year-change table under output/tables/sq2/robustness/, prints them and writes
    the manifest. Returns nothing."""
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    started = time.time()
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_robustness")
    # PASS-1: results and intermediates under RUN_ROOT (the repository root on
    # the primary pass, pairs/<pair> under a pass).
    proc_dir = os.path.join(RUN_ROOT, tr.PROCESSED_DATA_DIR)
    # D-RULE (2026-08-02): threshold_h3_robustness.csv is a canonical result
    # table and follows the other two into output/tables/sq2/robustness/.
    # 10b's tables are robustness results: the robustness folder beside 10's
    # primary results folder, smoke mirrored the same way (CL-3.6).
    results_dir = os.path.join(
        os.path.dirname(tr.resolve_out_dirs(mode, RUN_ROOT)["results_dir"]), "robustness")
    os.makedirs(results_dir, exist_ok=True)
    nfip_path = os.path.join(proc_dir, tr.NFIP_ANALYSIS_FILENAME)
    tr._PROC_DIR = proc_dir  # so tr._income_tercile_masks() can reach the national panel if used
    n_boot = n_boot if n_boot is not None else (tr.SMOKE_N_BOOT if mode == "smoke"
                                                else ROB_N_BOOT_DEFAULT)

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
    inputs = tr.stage_inputs(BASE_DIR, RUN_ROOT)
    declared = core_io.validate_inputs(inputs, BASE_DIR)
    stale = core_io.assert_inputs_not_stale(inputs, BASE_DIR, force,
                                            "10b_SQ2_robustness.py")

    print(f"10b robustness started (mode={mode}, n_boot={n_boot}).")
    print(f"\n{'=' * 70}\nSteps A-C -- panel (national, baseline {tr.BASELINE_YEAR})\n{'=' * 70}")
    df = _build_panel(tr, proc_dir, nfip_path)

    frame = run_robustness(tr, df, n_boot, tr.RANDOM_SEED)
    path = os.path.join(results_dir, ROBUSTNESS_FILENAME)
    frame.to_csv(path, index=False, lineterminator="\n")
    print(f"\nSaved {ROBUSTNESS_FILENAME} ({len(frame)} rows) to {os.path.relpath(path, BASE_DIR)}")
    _print_robustness(frame)

    # --- HLS B sensitivity (A.6): one cell at B = 999 beside the 399 primary ---
    b999 = hls_b_sensitivity(tr, df, tr.RANDOM_SEED)
    b999_path = os.path.join(results_dir, HLS_B_SENS_FILENAME)
    with open(b999_path, "w", encoding="utf-8", newline="") as fh:
        fh.write(tr.hls_set_header_comment(HLS_B_SENS_FILENAME))
        b999.to_csv(fh, index=False, lineterminator="\n")
    print(f"\nSaved {HLS_B_SENS_FILENAME} ({len(b999)} row) to "
          f"{os.path.relpath(b999_path, BASE_DIR)}")

    # H2 -- a PRIMARY hypothesis test, hosted here for the panel (see the section
    # header above h2_year_change). It reuses the panel and each outcome's H3
    # estimation sample, and shares this stage's bootstrap size and seed rather
    # than declaring its own: one draw count per run, recorded in the CSV.
    h2 = h2_year_change(tr, df, tr.FIAR_DEFINITION_COLS["CBO"][0], n_boot,
                        tr.RANDOM_SEED, mode)
    # F-26 (D1): results_dir, so --mode smoke writes to the smoke mirror; under
    # --mode final it is output/tables/sq2/robustness as before.
    h2_path = os.path.join(results_dir, H2_FILENAME)
    h2.to_csv(h2_path, index=False, lineterminator="\n")
    print(f"\nSaved {H2_FILENAME} ({len(h2)} rows) to {os.path.relpath(h2_path, BASE_DIR)}")
    _print_h2(h2)

    changed = frame[frame.get("verdict_changed_vs_primary", False) == True]  # noqa: E712
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="10b_SQ2_robustness.py",
        base_dir=BASE_DIR,
        input_paths=[i.path for i in inputs if os.path.exists(i.path)],
        # The B = 999 sensitivity table is DECLARED here, not just written: an
        # artefact a stage produces without naming it in its own manifest cannot
        # be traced back to the run that made it (same defect and same fix as
        # 510d3d49 in stage 10, 2026-08-23).
        outputs=[core_io.project_relative(path, BASE_DIR),
                 core_io.project_relative(h2_path, BASE_DIR),
                 core_io.project_relative(b999_path, BASE_DIR),
                 LOG_PATH.replace(os.sep, "/")],
        runtime_seconds=time.time() - started,
        git=git,
        seed=tr.RANDOM_SEED,
        warnings=[f"{r['variant']}/{r['outcome']}: verdict changed vs primary"
                  for _, r in changed.iterrows()],
        stale_inputs=stale,
        extra={
            **core_io.primary_reads_extra(
                [i.path for i in inputs if os.path.exists(i.path)]),   # PASS-1, ruling 2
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
        os.path.join(results_dir, os.path.basename(OUT_MANIFEST)), manifest, BASE_DIR)
    print(f"  Manifest: {manifest_rel}")
    print(f"  Log:      {LOG_PATH.replace(os.sep, '/')}")
    print("\n10b robustness finished.")


if __name__ == "__main__":
    # D2: the glossary's tau-hat and arrow reach the verdict and pattern lines this
    # stage prints; a redirected Windows console (cp1252) cannot encode them.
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

    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(mode=args.mode, n_boot=args.n_boot,
             allow_dirty=args.allow_dirty, force=args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
