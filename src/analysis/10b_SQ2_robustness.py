"""Run the SQ2 H3 robustness battery.

The battery asks one question of H3: does the per-outcome verdict for CER,
CDI and DII change under reasonable alternative specifications? Each
variant reruns the primary pipeline of 10_SQ2_threshold.py with one thing
changed. It writes the H3 robustness table. The H2 test, which runs on
the same estimation samples, is in 10_SQ2_indicators.py.

Notes
-----
Run::

    python src/analysis/10b_SQ2_robustness.py [--mode smoke|final] [--n-boot N]
        [--allow-dirty] [--force]

Run after 10. The stage refuses a stale input unless --force. The default
draw count is below 10's final one, because this is robustness, not the
headline. On a dirty working tree it warns, and the manifest records the
commit and the changed files.

The primary is each outcome's thesis-primary cell of 10_SQ2_threshold
(PRIMARY_SPECIFICATION: CER bivariate, CDI and DII with their censoring
controls, docs/decisions_sq2.md, D-E): fully switching, equal-tract OLS on
CBO FIAR with a 5 % regime-size floor, an own threshold per outcome and the
intersection-union slope test of 10_SQ2_threshold.SLOPE_HYPOTHESIS, each
outcome decided on its raw p (docs/decisions_sq2.md, D-A). The variants
(see `run_robustness`) change one of these at a time; Stage 2b uses 10's
functions for every variant that estimates a threshold. The slope test is
one-sided, so a variant can only fail to support H3. The battery states
no overall H3 verdict; the per-variant verdicts are sensitivity rows.

Inputs:

data/processed/acs_analysis_<year>.parquet
    From 06.
data/processed/fiar_tract_B19013_<year>.parquet
    From 09.
data/processed/nfip_sfh_analysis.parquet
    From 03.
data/processed/tract_units_<year>_<year>.parquet
    From 07b.
data/processed/unit_panel_<year>_<year>.parquet
    From 07b.
data/raw/acs22_cousub22_tract22_st09.txt
    Raw download.
data/raw/tab20_tract20_tract10_natl.txt
    Raw download.
output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points.csv
    From sq2_hls.

The inputs are 10_SQ2_threshold's declared inputs (tr.stage_inputs),
because the stage rebuilds 10's panel through 10's builders. The mandatory
points are declared with them but not read: the battery computes no HLS
set.

Outputs:

output/tables/sq2/robustness/sq2_robustness_manifest.json
output/tables/sq2/robustness/threshold_h3_robustness.csv

--mode smoke writes to the smoke mirror. The robustness table has one row
per (variant, outcome). Log output/logs/sq2_robustness.log.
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

import numpy as np
import pandas as pd

BASE_DIR = os.fspath(REPO_ROOT)

# Provenance layer: files, hashes, git, console, and load_sibling().
import core_io
import labels as GL  # noqa: E402

# Data and output root. It equals BASE_DIR unless FIA_PAIR is set; then
# data/processed, output/tables and output/logs move under the pass tree,
# and BASE_DIR still names the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

ROBUSTNESS_FILENAME = core_io.THRESHOLD_H3_ROBUSTNESS_TABLE

ROB_N_BOOT_DEFAULT = 500   # robustness default (< 10_SQ2 --mode final's 2000)

ANALYSIS_NAME: str = "SQ2 H3 robustness battery — alternative specifications"

# Opened in write mode: a re-run replaces its log.
LOG_PATH: str = os.path.join("output", "logs", "sq2_robustness.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "sq2", "robustness",
                                 "sq2_robustness_manifest.json")

# All five boolean flags of 10_SQ2_threshold.compute_weak_id_flags(), in
# CSV order. Listed here rather than read off a returned dict, so a variant
# whose estimation failed still writes every column.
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


def _variant_sample(tr, df: pd.DataFrame, outcome_col: str, q_col: str,
                    controls: list[str] | None = None,
                    cer_floor: int | None = None) -> pd.DataFrame:
    """Return the estimation sample of one outcome for every variant.

    Every variant takes its sample from here, so no two variants describe
    different sets of tracts.

    Notes
    -----
    The rule is 10_SQ2_threshold's, not a copy: CER takes the baseline-year
    floor (cer_floor; None means tr.CER_BASELINE_FLOOR) and keeps the
    full-exit tracts, and every intensive-margin outcome takes the
    MIN_POLICIES_BOTH_YEARS floor in both years (docs/preregistration_sq2.md,
    entry 2). As in 10_SQ2_threshold.prepare_outcome_sample, a tract is
    dropped only for a missing value of a column the variant uses, so each
    specification is estimated on exactly the tracts it can use.
    """
    log: list[Any] = []
    cols = [outcome_col, q_col] + list(controls or [])
    floor = tr.CER_BASELINE_FLOOR if cer_floor is None else cer_floor
    base = tr.apply_outcome_base_filters(df, outcome_col, log, floor).copy()
    return tr.drop_incomplete(base, cols, "ROB", log)


def _primary_controls(tr, reported_outcome: str) -> list[str]:
    """Return the controls of an outcome's thesis-primary specification.

    Notes
    -----
    A variant that estimates a related column (CDI_building, DII_combined)
    keeps the controls of the outcome it reports: the building-cap share
    for CDI, the minimum and maximum deductible shares for DII.
    """
    return tr.controls_for(reported_outcome,
                           tr.PRIMARY_SPECIFICATION[reported_outcome])


def _variant_estimate(
    tr, df: pd.DataFrame, outcome_col: str, q_col: str,
    min_regime_frac: float, n_boot: int, seed: int,
    fixed_tau: float | None = None,
    control_cols: list[str] | None = None,
    legacy_trim: float | None = None,
    cer_floor: int | None = None,
) -> dict[str, Any]:
    """Estimate one outcome under one variant.

    The function mirrors 10_SQ2_threshold.estimate_outcome_h3() with the
    settings the battery varies. It has no weighting and no model setting:
    every H3 specification is equal-tract OLS (docs/decisions_sq2.md, D4)
    on Hansen's fully switching model, the only one 10 implements.
    """
    controls: list[str] = list(control_cols or [])
    sub = _variant_sample(tr, df, outcome_col, q_col, controls, cer_floor)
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
            # Imposed tau: fit at the given threshold only. No grid and no
            # search, so nothing re-estimates the threshold behind the label.
            tau_hat = float(fixed_tau)
            fit = tr.fit_regime_ols(y, q, X, tau_hat)
            existence_p_raw = float("nan")   # imposed tau: no own existence test
        else:
            # The only place in the analysis pipeline the retired trim is
            # reachable. The two grid rules are separate functions, so no
            # variant can fall back on a default trim (docs/decisions_sq2.md,
            # D-B).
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

        # Stage 2b, by the primary module's functions; the SSE profile already
        # exists, so this is cheap. An imposed threshold gets no interval: it
        # was not estimated here, and CER's interval beside CDI/DII's imposed
        # tau would attribute CER's uncertainty to a number handed to them.
        if fixed_tau is not None or sse_seq is None:
            stage2 = {"hansen_lr_set_method": tr.HANSEN_LR_SET_METHOD_NOT_APPLICABLE_IMPOSED
                                       if fixed_tau is not None else tr.HANSEN_LR_SET_METHOD,
                      "hansen_lr_set_ok": False,
                      "hansen_lr_set_failure_reason": ("threshold imposed, not estimated"
                                                if fixed_tau is not None
                                                else "no SSE profile"),
                      "eta_hat_sq": float("nan"),
                      "hansen_lr_set_low": float("nan"), "hansen_lr_set_high": float("nan"),
                      "hansen_lr_set_n_accepted": 0, "hansen_lr_set_n_components": 0,
                      "hansen_lr_set_disconnected": False,
                      "hansen_lr_set_covers_full_support": False}
        else:
            _eta = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau_hat)
            if not _eta["ok"]:
                # A Stage-2b failure changes no verdict: the H3 verdict reads no
                # hansen_lr_set_* field.
                stage2 = {"hansen_lr_set_method": tr.HANSEN_LR_SET_METHOD,
                          "hansen_lr_set_ok": False,
                          "hansen_lr_set_failure_reason": _eta["failure_reason"],
                          "eta_hat_sq": float("nan"),
                          "hansen_lr_set_low": float("nan"), "hansen_lr_set_high": float("nan"),
                          "hansen_lr_set_n_accepted": 0, "hansen_lr_set_n_components": 0,
                          "hansen_lr_set_disconnected": False,
                          "hansen_lr_set_covers_full_support": False}
            else:
                _lr = tr.lr_sequence_and_ci(sse_seq, grid, fit["sse"], len(y),
                                            _eta["eta_hat_sq"])
                stage2 = {"hansen_lr_set_method": tr.HANSEN_LR_SET_METHOD, "hansen_lr_set_ok": True,
                          "hansen_lr_set_failure_reason": "",
                          "eta_hat_sq": _eta["eta_hat_sq"],
                          "hansen_lr_set_low": _lr["hansen_lr_set_low"],
                          "hansen_lr_set_high": _lr["hansen_lr_set_high"],
                          "hansen_lr_set_n_accepted": _lr["n_accepted_robust"],
                          "hansen_lr_set_n_components": _lr["n_components_robust"],
                          "hansen_lr_set_disconnected": _lr["disconnected_robust"],
                          "hansen_lr_set_covers_full_support": _lr["covers_full_support_robust"]}

        # Weak identification, by the primary's function on the same inputs,
        # so a variant cannot report "H3 supported" on a threshold at the
        # grid boundary or on a flat profile that the primary would flag.
        # Costs one fit_null_model per (variant, outcome) and no rng draw.
        below = q <= tau_hat
        weak = tr.compute_weak_id_flags(
            tau_hat, grid, sse_seq,
            tr.fit_null_model(y, q, X)["sse"] if sse_seq is not None else None,
            int(below.sum()), int((~below).sum()))

        out.update({
            "estimation_ok": True, "tau_hat": tau_hat,
            "existence_p_raw": existence_p_raw,
            "alpha_below": rel["alpha_below"], "beta_below": rel["beta_below"],
            "alpha_above": rel["alpha_above"], "beta_above": rel["beta_above"],
            "delta_beta": rel["delta_beta"], "delta_beta_se": rel["delta_beta_se"],
            "delta_beta_p_one_sided": rel["delta_beta_p_one_sided"],
            # The second component of the intersection-union test, as in the
            # primary, so a verdict differs only through what the variant varies.
            "beta_above_se": rel["beta_above_se"],
            "beta_above_z": rel["beta_above_z"],
            "beta_above_p_one_sided": rel["beta_above_p_one_sided"],
            # Descriptive only, as in the primary: no SE and no p.
            "fitted_below_at_tau": rel["fitted_below_at_tau"],
            "fitted_above_at_tau": rel["fitted_above_at_tau"],
            "estimated_level_discontinuity": rel["estimated_level_discontinuity"],
            # The level-jump test, computed for every (bivariate) variant; it
            # reaches no verdict, since assign_h3_verdict does not take it.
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
                    "delta_beta_p_one_sided": float("nan"),
                    "fitted_below_at_tau": float("nan"),
                    "fitted_above_at_tau": float("nan"),
                    "estimated_level_discontinuity": float("nan"),
                    # imposed_tau records what was asked for, not whether it
                    # worked; otherwise a failed imposed-tau outcome would be
                    # treated as one that ran its own existence test.
                    "imposed_tau": fixed_tau is not None,
                    "hansen_lr_set_method": tr.HANSEN_LR_SET_METHOD, "hansen_lr_set_ok": False,
                    "hansen_lr_set_failure_reason": "estimation failed before Stage 2b",
                    "eta_hat_sq": float("nan"),
                    "hansen_lr_set_low": float("nan"), "hansen_lr_set_high": float("nan"),
                    "hansen_lr_set_n_accepted": 0, "hansen_lr_set_n_components": 0,
                    "hansen_lr_set_disconnected": False, "hansen_lr_set_covers_full_support": False,
                    **{k: k in ("weak_identification_flag", "weak_identification_hard")
                       for k in WEAK_ID_BOOL_COLUMNS},
                    "weak_identification_reason": f"estimation failed ({type(exc).__name__})"})
    return out


def _threshold_is_supported(r: dict[str, Any]) -> bool:
    """Check whether the outcome's threshold support is a tested True.

    threshold_supported is NaN for an imposed-tau outcome whose premise
    (CER's own existence test) is unavailable, and NaN is truthy in
    Python, so callers ask this function instead of testing the value.
    """
    return r.get("threshold_supported") is True


def _threshold_support_is_determined(r: dict[str, Any]) -> bool:
    """Check whether threshold support was established either way."""
    return isinstance(r.get("threshold_supported"), bool)


def _imposed_tau_unavailable(tr, df: pd.DataFrame, outcome_col: str, q_col: str,
                             controls: list[str] | None = None) -> dict[str, Any]:
    """Return the failed row of an imposed-tau outcome when CER has no tau.

    Notes
    -----
    When CER's own estimation fails, there is no tau to impose. The outcome
    is then reported as failed, with imposed_tau True, rather than given a
    threshold of its own under the imposed-tau label. The sample counts
    come from `_variant_sample`, as for every other row.
    """
    ctrl = list(controls or [])
    sub = _variant_sample(tr, df, outcome_col, q_col, ctrl)
    nan = float("nan")
    return {"outcome": outcome_col, "n_tracts": len(sub),
            "n_counties": int(sub["cluster"].nunique()),
            "n_controls": len(ctrl),
            "control_set": "+".join(ctrl) if ctrl else "(none)",
            "estimation_ok": False,
            "estimation_error": "CER's threshold estimate is unavailable, so none is imposed",
            "tau_hat": nan, "existence_p_raw": nan,
            "alpha_below": nan, "beta_below": nan,
            "alpha_above": nan, "beta_above": nan,
            "delta_beta": nan, "delta_beta_se": nan,
            "delta_beta_p_one_sided": nan,
            "fitted_below_at_tau": nan, "fitted_above_at_tau": nan,
            "estimated_level_discontinuity": nan,
            "imposed_tau": True,
            "hansen_lr_set_method": tr.HANSEN_LR_SET_METHOD_NOT_APPLICABLE_IMPOSED,
            "hansen_lr_set_ok": False,
            "hansen_lr_set_failure_reason": "no CER threshold to impose",
            "eta_hat_sq": nan, "hansen_lr_set_low": nan, "hansen_lr_set_high": nan,
            "hansen_lr_set_n_accepted": 0, "hansen_lr_set_n_components": 0,
            "hansen_lr_set_disconnected": False, "hansen_lr_set_covers_full_support": False,
            **{k: k in ("weak_identification_flag", "weak_identification_hard")
               for k in WEAK_ID_BOOL_COLUMNS},
            "weak_identification_reason": "estimation failed (no CER threshold to impose)"}


def _finalize_variant(tr, variant: str, per_outcome: dict[str, dict[str, Any]]) -> list[dict[str,
                                                                                             Any]]:
    """Set each outcome's support flags and verdict within one variant.

    The rule is that of run_h3_analysis() for the primary: each outcome is
    decided on its own raw p at tr.H3_ALPHA, without multiplicity
    correction, so a variant's verdict differs only through what it varies.
    """
    # Existence, over the outcomes that ran their own test.
    for _o, r in per_outcome.items():
        r["threshold_support_inherited_from"] = ""
        r["inherited_existence_p_raw"] = float("nan")
        if r.get("imposed_tau"):
            continue                       # settled below, from CER's own result
        r["threshold_supported"] = bool(r["estimation_ok"]
                                        and np.isfinite(r["existence_p_raw"])
                                        and r["existence_p_raw"] < tr.H3_ALPHA)

    # Imposed-tau outcomes inherit CER's own tested result, or NaN, never a
    # default. NaN leads to the "cannot be determined" verdict, not to a
    # substantive one. The p carried forward is CER's raw existence p, the
    # number its support flag was decided on.
    cer = per_outcome.get("CER")
    if cer is not None and not cer.get("imposed_tau") and _threshold_support_is_determined(cer):
        inherited: Any = bool(cer["threshold_supported"])
        inherited_p = cer.get("existence_p_raw", float("nan"))
    else:
        inherited, inherited_p = float("nan"), float("nan")
    for _o, r in per_outcome.items():
        if not r.get("imposed_tau"):
            continue
        r["threshold_supported"] = inherited
        r["threshold_support_inherited_from"] = "CER"
        r["inherited_existence_p_raw"] = inherited_p

    # Slope: confirmatory and one-sided (tr.SLOPE_HYPOTHESIS), each outcome on
    # its own raw p. Failing to reject yields NO_SLOPE_INCREASE, never a
    # "contradicted" verdict.
    rows: list[dict[str, Any]] = []
    for _o, r in per_outcome.items():
        r["slope_hypothesis"] = tr.SLOPE_HYPOTHESIS
        r["multiplicity_correction"] = tr.MULTIPLICITY_CORRECTION
        r["delta_beta_supported"] = bool(r["estimation_ok"]
                                             and np.isfinite(r["delta_beta_p_one_sided"])
                                             and r["delta_beta_p_one_sided"] < tr.H3_ALPHA)
        # Second component of the intersection-union test, as in the primary.
        r["beta_above_supported"] = bool(
            r["estimation_ok"]
            and np.isfinite(r.get("beta_above_p_one_sided", float("nan")))
            and r["beta_above_p_one_sided"] < tr.H3_ALPHA)
        r["pattern_label"] = (tr.describe_slope_pattern(r["beta_below"], r["beta_above"])
                              if r["estimation_ok"] else "n/a")
        # 10's assign_h3_verdict, unchanged. estimation_ok is also False when
        # threshold support could not be determined, so that case lands in
        # the "cannot be determined" branch; identification_ok comes from this
        # variant's own weak-identification flags.
        r["verdict"] = tr.assign_h3_verdict(
            estimation_ok=bool(r["estimation_ok"]) and _threshold_support_is_determined(r),
            identification_ok=not bool(r.get("weak_identification_hard", False)),
            existence_supported=_threshold_is_supported(r),
            beta_above_supported=r.get("beta_above_supported", False),
            delta_beta_supported=r["delta_beta_supported"])
        rows.append({"variant": variant, **r})
    return rows


# #####################################################################
# 3  THE BATTERY AND ITS REPORT
# #####################################################################

#: The CER sensitivity without a baseline floor (decision 2026-11-03).
CER_NO_FLOOR_VARIANT: str = "cer_no_baseline_floor"


def run_robustness(tr, df: pd.DataFrame, n_boot: int, seed: int,
                   df_no_floor: pd.DataFrame | None = None) -> pd.DataFrame:
    """Run every variant and compare each verdict with the primary's.

    Parameters
    ----------
    tr : module
        The loaded 10_SQ2_threshold module.
    df : pandas.DataFrame
        The panel from 10_SQ2_threshold.build_analysis_frame.
    n_boot : int
        Bootstrap draws of each existence test.
    seed : int
        Seed of each existence test.
    df_no_floor : pandas.DataFrame or None, optional
        The frame of build_analysis_frame(universe=tr.PANEL_ANY_BASELINE);
        when given, CER is also estimated without a baseline floor.

    Returns
    -------
    pandas.DataFrame
        One row per variant and outcome, with the primary verdict beside
        it and verdict_changed_vs_primary.

    Notes
    -----
    The variants, each changing one thing against the primary:

    - choi_fiar: Choi et al. (2024) FIAR = mean_premium / income instead
      of CBO median_premium / income.
    - regime_floor_0.025 and regime_floor_0.10: a regime-size floor of
      2.5 % or 10 %.
    - trim_0.15_legacy: the retired rule, Hansen's 15 % quantile trim
      with a 10 % floor.
    - imposed_cer_tau: CDI and DII at CER's estimated tau, with no set.
    - building_only: CDI_building instead of total-coverage CDI; the DII
      row is the primary's, copied.
    - combined_deductible: DII only, DII_combined (building plus contents
      deductible).
    - cer_no_baseline_floor: CER only, on every unit with at least one
      baseline policy instead of at least CER_BASELINE_FLOOR (needs
      `df_no_floor`).
    """
    cbo = tr.FIAR_DEFINITION_COLS["CBO"]
    choi = tr.FIAR_DEFINITION_COLS["Choi"]

    # Variant spec: (label, outcome_map, q_col, regime floor, use_imposed,
    # legacy_trim, description). outcome_map maps the reported outcome to the
    # column estimated; None copies the primary's row. Every variant keeps
    # each outcome's primary controls (`_primary_controls`), so it changes
    # one thing against the thesis-primary cell.
    std = {"CER": "CER", "CDI": "CDI", "DII": "DII"}
    variants = [
        ("primary",            std, cbo,  tr.MIN_REGIME_FRAC, False, None,
         "the thesis-primary specification of each outcome (CER bivariate, CDI and "
         "DII with their censoring controls), fully switching"),
        ("choi_fiar",          std, choi, tr.MIN_REGIME_FRAC, False, None,
         f"Choi et al. (2024) {GL.label('FIAR', False)} = "
         f"{GL.label('premium_mean', False)} / {GL.label('income', False)}"),
        # The regime floor is the admissibility rule the pipeline applies, so
        # these rows answer the primary's question at other settings.
        ("regime_floor_0.025", std, cbo,  0.025, False, None,
         "looser regime-size floor (2.5% of tracts per regime)"),
        ("regime_floor_0.10",  std, cbo,  0.10, False, None,
         "tighter regime-size floor (10%)"),
        # Kept as one labelled row to show what the retired rule gives.
        ("trim_0.15_legacy",   std, cbo,  0.10, False, 0.15,
         "retired rule, for comparison: Hansen 15% quantile trim with a 10% "
         "regime floor"),
        ("imposed_cer_tau",    std, cbo,  tr.MIN_REGIME_FRAC, True, None,
         f"{GL.label('CDI', False)} and {GL.label('DII', False)} evaluated at the "
         f"{GL.TAU_HAT} of the {GL.label('CER', False)} instead of their own break"),
        # The headline DII is the building deductible, so building_only
        # re-estimates CER and CDI only and copies the primary's DII row.
        ("building_only",      {"CER": "CER", "CDI": "CDI_building", "DII": None},
                               cbo, tr.MIN_REGIME_FRAC, False, None,
         f"building outcomes: {GL.label('CDI_building', False)} and "
         f"{GL.label('DII_building', False)}"),
        # DII alone; no CER or CDI row, since nothing else varies.
        ("combined_deductible", {"DII": "DII_combined"},
                               cbo, tr.MIN_REGIME_FRAC, False, None,
         f"combined deductible: {GL.label('DII_combined', False)} (building plus "
         f"contents deductible) instead of the building deductible"),
    ]
    primary_rows: dict[str, dict[str, Any]] = {}

    all_rows: list[dict[str, Any]] = []
    verdict_by_variant: dict[str, dict[str, str]] = {}
    for label, omap, q_col, mrf, use_imposed, legacy_trim, description in variants:
        rule = (f"floor={mrf}" if legacy_trim is None
                else f"legacy trim={legacy_trim} floor={mrf}")
        print(f"\n  [{label}] q={q_col} {rule}"
              f"{' imposed=CER tau' if use_imposed else ''}"
              f" controls=each outcome's primary ...")
        # CER first, since the imposed variant needs its tau. An outcome absent
        # from omap is not part of the variant.
        per_outcome: dict[str, dict[str, Any]] = {}
        cer_tau = float("nan")
        if "CER" in omap:
            r_cer = _variant_estimate(tr, df, omap["CER"], q_col, mrf, n_boot, seed,
                                      control_cols=_primary_controls(tr, "CER"),
                                      legacy_trim=legacy_trim)
            r_cer["reported_outcome"] = "CER"
            per_outcome["CER"] = r_cer
            cer_tau = r_cer.get("tau_hat", float("nan"))
        copied = [rep for rep in ("CDI", "DII") if rep in omap and omap[rep] is None]
        for rep in ("CDI", "DII"):
            if rep not in omap or omap[rep] is None:
                continue
            if use_imposed and not np.isfinite(cer_tau):
                # No CER tau: a failed row, never a free estimate under this label.
                r = _imposed_tau_unavailable(tr, df, omap[rep], q_col,
                                             _primary_controls(tr, rep))
            else:
                r = _variant_estimate(tr, df, omap[rep], q_col, mrf, n_boot, seed,
                                      fixed_tau=cer_tau if use_imposed else None,
                                      control_cols=_primary_controls(tr, rep),
                                      legacy_trim=legacy_trim)
            r["reported_outcome"] = rep
            # threshold_supported is settled in _finalize_variant, from CER's
            # own raw existence result.
            per_outcome[rep] = r
        rows = _finalize_variant(tr, label, per_outcome)
        # No gate (docs/preregistration_sq2.md, section 4: "The imposed-tau
        # variant inherits CER's existence result, and is never gated"). When
        # CER's own existence test did not reject, CDI/DII inherit that premise
        # and land on "Threshold existence not supported": the row is reported
        # and counts as evidence for H3 in neither direction. Suppressing it
        # would make the battery's composition depend on a result.
        if use_imposed and not np.isfinite(cer_tau):
            print(f"      NOTE [{label}]: CER's estimation failed, so no tau is imposed; "
                  f"CDI/DII are reported as failed rows.")
        elif use_imposed and not _threshold_is_supported(per_outcome["CER"]):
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
                             f"deductible); copied, not re-estimated")})
        if label == "primary":
            primary_rows = {row["reported_outcome"]: row for row in rows}
        all_rows.extend(rows)
        verdict_by_variant[label] = {row["reported_outcome"]: row["verdict"] for row in rows}

    if df_no_floor is not None:
        label = CER_NO_FLOOR_VARIANT
        print(f"\n  [{label}] CER on every unit with >= {tr.CER_NO_FLOOR} baseline policy")
        r_nf = _variant_estimate(tr, df_no_floor, "CER", cbo, tr.MIN_REGIME_FRAC, n_boot, seed,
                                 control_cols=_primary_controls(tr, "CER"),
                                 cer_floor=tr.CER_NO_FLOOR)
        r_nf["reported_outcome"] = "CER"
        rows = _finalize_variant(tr, label, {"CER": r_nf})
        for row in rows:
            row["spec"] = tr.MODEL_SPECIFICATION
            row["variant_description"] = (
                f"{GL.label('CER', False)} without a baseline floor: every unit with at "
                f"least {tr.CER_NO_FLOOR} policy in the baseline year instead of "
                f"{tr.CER_BASELINE_FLOOR}")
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
        "hansen_lr_set_method": r.get("hansen_lr_set_method", tr.HANSEN_LR_SET_METHOD),
        "hansen_lr_set_confidence_level": tr.HANSEN_LR_SET_CONFIDENCE_LEVEL,
        "hansen_lr_set_ok": r.get("hansen_lr_set_ok", False),
        "hansen_lr_set_failure_reason": r.get("hansen_lr_set_failure_reason", ""),
        "hansen_lr_set_low": r.get("hansen_lr_set_low", float("nan")),
        "hansen_lr_set_high": r.get("hansen_lr_set_high", float("nan")),
        "hansen_lr_set_low_pct": tr.fiar_ratio_to_pct(r.get("hansen_lr_set_low", float("nan"))),
        "hansen_lr_set_high_pct": tr.fiar_ratio_to_pct(r.get("hansen_lr_set_high", float("nan"))),
        "hansen_lr_set_n_accepted": r.get("hansen_lr_set_n_accepted", 0),
        "hansen_lr_set_n_components": r.get("hansen_lr_set_n_components", 0),
        "hansen_lr_set_disconnected": r.get("hansen_lr_set_disconnected", False),
        "hansen_lr_set_covers_full_support": r.get("hansen_lr_set_covers_full_support", False),
        "eta_hat_sq": r.get("eta_hat_sq", float("nan")),
        "lr_critical_value": tr.LR_CRITICAL_VALUE,
        "existence_p_raw": r["existence_p_raw"],
        "multiplicity_correction": r.get("multiplicity_correction", tr.MULTIPLICITY_CORRECTION),
        "threshold_supported": r.get("threshold_supported", False),
        # Blank for an outcome that ran its own existence test; "CER" for an
        # imposed-tau outcome, whose support is inherited.
        "threshold_support_inherited_from": r.get("threshold_support_inherited_from", ""),
        "inherited_existence_p_raw": r.get("inherited_existence_p_raw", float("nan")),
        "beta_below": r["beta_below"], "beta_above": r["beta_above"],
        "alpha_below": r["alpha_below"], "alpha_above": r["alpha_above"],
        "slope_hypothesis": r.get("slope_hypothesis", tr.SLOPE_HYPOTHESIS),
        "delta_beta": r["delta_beta"],
        "delta_beta_se": r["delta_beta_se"],
        "delta_beta_p_one_sided": r["delta_beta_p_one_sided"],
        "delta_beta_supported": r.get("delta_beta_supported", False),
        "beta_above_se": r.get("beta_above_se", float("nan")),
        "beta_above_z": r.get("beta_above_z", float("nan")),
        "beta_above_p_one_sided": r.get("beta_above_p_one_sided", float("nan")),
        "beta_above_supported": r.get("beta_above_supported", False),
        "iut_p_one_sided": tr.iut_p_one_sided(
            r.get("beta_above_p_one_sided", float("nan")), r["delta_beta_p_one_sided"]),
        "level_jump_se_jumpspec": r.get("level_jump_se_jumpspec", float("nan")),
        "level_jump_z_jumpspec": r.get("level_jump_z_jumpspec", float("nan")),
        "level_jump_p_one_sided_jumpspec": r.get(
            "level_jump_p_one_sided_jumpspec", float("nan")),
        "level_jump_note": r.get("level_jump_note", tr.LEVEL_JUMP_NOTE),
        "threshold_variable": "FIAR",
        # Descriptive, no inference, as in the primary.
        "fitted_below_at_tau": r["fitted_below_at_tau"],
        "fitted_above_at_tau": r["fitted_above_at_tau"],
        "estimated_level_discontinuity": r["estimated_level_discontinuity"],
        "level_discontinuity_inference": tr.LEVEL_DISCONTINUITY_INFERENCE,
        "pattern_label": r.get("pattern_label", "n/a"), "verdict": r["verdict"],
        "primary_verdict": r["primary_verdict"],
        "verdict_changed_vs_primary": r["verdict_changed_vs_primary"],
        # Names every flag that fired, so a downgrade is readable off the row.
        "weak_identification_reason": r.get("weak_identification_reason", ""),
        **{k: bool(r.get(k, False)) for k in WEAK_ID_BOOL_COLUMNS},
    } for r in all_rows])
    return frame


def _print_robustness(frame: pd.DataFrame) -> None:
    """Print the robustness table and the verdict changes."""
    print(f"\n{'=' * 78}\nSQ2 / H3 ROBUSTNESS -- does the substantive verdict change?\n{'=' * 78}")
    print(f"\n  {'Variant':<18} {'Outcome':<6} {'tau%':>6} {'exist p':>12} "
          f"{'dbeta p':>12} {'weak?':>6} {'changed?':>9}  Verdict")
    print("  " + "-" * 103)
    for _, r in frame.iterrows():
        changed = "CHANGED" if r["verdict_changed_vs_primary"] else ""
        tau = f"{r['tau_hat_pct']:.2f}" if np.isfinite(r["tau_hat_pct"]) else " n/a"
        eph = f"{r['existence_p_raw']:.4f}" if np.isfinite(r["existence_p_raw"]) else "  n/a"
        sph = (f"{r['delta_beta_p_one_sided']:.4f}"
               if np.isfinite(r["delta_beta_p_one_sided"]) else "  n/a")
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
              f"weak-identification flag:")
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
# 4  MAIN
# #####################################################################

def main(mode: str = "final", n_boot: int | None = None,
         allow_dirty: bool = False, force: bool = False) -> None:
    """Run the robustness battery and write its table.

    Parameters
    ----------
    mode : str, default "final"
        "final" or "smoke"; smoke writes under the smoke mirror.
    n_boot : int or None, optional
        Bootstrap draws; None means tr.SMOKE_N_BOOT in smoke and
        ROB_N_BOOT_DEFAULT otherwise.
    allow_dirty : bool, default False
        Mark the run as deliberately dirty in the manifest; the run is not refused.
    force : bool, default False
        Run although a declared input is stale.
    """
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    started = time.time()
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_robustness")
    proc_dir = os.path.join(RUN_ROOT, tr.PROCESSED_DATA_DIR)
    # The robustness folder sits beside 10's primary results folder, and the
    # smoke run mirrors it the same way.
    results_dir = os.path.join(
        os.path.dirname(tr.resolve_out_dirs(mode, RUN_ROOT)["results_dir"]), "robustness")
    os.makedirs(results_dir, exist_ok=True)
    nfip_path = os.path.join(proc_dir, tr.NFIP_ANALYSIS_FILENAME)
    n_boot = n_boot if n_boot is not None else (tr.SMOKE_N_BOOT if mode == "smoke"
                                                else ROB_N_BOOT_DEFAULT)

    # Both checks run before any work. The declared inputs are 10's own, read
    # from that module, because the battery rebuilds 10's panel through tr.
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                             "10b_SQ2_robustness.py")
    inputs = tr.stage_inputs(BASE_DIR, RUN_ROOT)
    declared = core_io.validate_inputs(inputs, BASE_DIR)
    stale = core_io.assert_inputs_not_stale(inputs, BASE_DIR, force,
                                            "10b_SQ2_robustness.py")

    print(f"10b robustness started (mode={mode}, n_boot={n_boot}).")
    print(f"\n{'=' * 70}\nSteps A-C -- panel (national, baseline {tr.BASELINE_YEAR})\n{'=' * 70}")
    df = tr.build_analysis_frame(proc_dir, nfip_path, announce=False)
    print(f"\n  CER sensitivity frame: every unit with >= {tr.CER_NO_FLOOR} baseline policy")
    df_no_floor = tr.build_analysis_frame(proc_dir, nfip_path, announce=False,
                                          universe=tr.PANEL_ANY_BASELINE)

    frame = run_robustness(tr, df, n_boot, tr.RANDOM_SEED, df_no_floor)
    path = os.path.join(results_dir, ROBUSTNESS_FILENAME)
    frame.to_csv(path, index=False, lineterminator="\n")
    print(f"\nSaved {ROBUSTNESS_FILENAME} ({len(frame)} rows) to {os.path.relpath(path, BASE_DIR)}")
    _print_robustness(frame)

    changed = frame[frame.get("verdict_changed_vs_primary", False) == True]  # noqa: E712
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="10b_SQ2_robustness.py",
        base_dir=BASE_DIR,
        input_paths=[i.path for i in inputs if os.path.exists(i.path)],
        outputs=[core_io.project_relative(path, BASE_DIR),
                 core_io.project_relative(os.path.join(RUN_ROOT, LOG_PATH), BASE_DIR)],
        runtime_seconds=time.time() - started,
        git=git,
        seed=tr.RANDOM_SEED,
        warnings=[f"{r['variant']}/{r['outcome']}: verdict changed vs primary"
                  for _, r in changed.iterrows()],
        stale_inputs=stale,
        extra={
            **core_io.primary_reads_extra(
                [i.path for i in inputs if os.path.exists(i.path)]),   # a pass's primary-tree reads
            # The battery's per-variant verdicts are sensitivity rows; the
            # stage states no hypothesis verdict.
            "role": "SQ2 H3 robustness battery",
            "states_hypothesis_verdict": False,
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
    print(f"  Log:      "
          f"{core_io.project_relative(os.path.join(RUN_ROOT, LOG_PATH), BASE_DIR)}")
    print("\n10b robustness finished.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SQ2/H3 robustness battery.")
    parser.add_argument("--mode", choices=["smoke", "final"], default="final")
    parser.add_argument("--n-boot", type=int, default=None,
                        help=f"bootstrap draws (default: 100 smoke / {ROB_N_BOOT_DEFAULT} final).")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="mark the run as deliberately dirty in the manifest; the "
                             "run is not refused. Results from such a run correspond to no "
                             "commit and must not be cited as reproducible from one.")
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
