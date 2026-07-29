"""
10b_SQ2_robustness.PY — SQ2 / H3 robustness battery for the national threshold
==============================================================================
Robustness companion to 10_SQ2_threshold.py. It asks ONE question (Section 13 of
the refactor brief):

    Does the substantive H3 conclusion (per-outcome verdict for CER/CDI/DII)
    change under reasonable alternative specifications?

The primary analysis fixes ONE approved specification -- partial-switching
(spec="switching_intercept": intercept + FIAR slope switch, controls common),
policy-weighted, CBO FIAR, 15% trim, own threshold per outcome, a two-sided
Delta-beta test that re-searches tau in every county bootstrap draw, Holm across
the three outcomes. This script re-runs that exact three-step pipeline under each
alternative below and prints whether any outcome's verdict flips.

ALTERNATIVES STRESS-TESTED
--------------------------
  fully_switching     Hansen's own published spec (all coefficients switch) --
                      the PRE-REGISTERED spec (Leandra + Bresch, 2026-07-06),
                      demoted to robustness on 2026-07-24.
  common_intercept    single shared intercept; only the FIAR slope switches.
  unweighted          OLS (equal weight per tract) instead of policy-weighted WLS
                      -- the "average tract" estimand vs the "average policy".
  choi_fiar           Choi et al. (2024) FIAR = mean_premium / income (vs CBO
                      median_premium / income).
  trim_0.10 / 0.20    tighter / looser Hansen trimming of the threshold grid.
  imposed_cer_tau     CDI/DII evaluated at CER's estimated tau (the former
                      pre-registered headline) instead of their own break.
  building_only       CDI_building / DII_building (building-coverage/deductible
                      only) instead of the total-coverage / combined-deductible
                      headline outcomes.

Also reported per outcome: the one-sided (documented, pre-registration-trail)
slope p-value alongside the two-sided primary.

Reuses the Hansen machinery + the H3 classifier/verdict from 10_SQ2_threshold.py
through core_io.load_sibling (its module name starts with a digit, so a plain
import is not possible). Run order: 09 -> 10_SQ2 -> 10b.  NOTE: this is robustness, not the
headline -- it defaults to a smaller bootstrap draw count than 10_SQ2 --mode final.

OUTPUT
------
  data/processed/threshold_h3_robustness.csv   one row per (variant, outcome):
      verdict, existence/slope p-values (raw + Holm), tau_hat, Delta-beta and its
      two-sided CI, and verdict_changed_vs_primary.
  data/processed/robustness/threshold_h3_panel_*.parquet   (variant panels, scratch)
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from typing import Any, List, Optional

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


def _variant_estimate(
    tr, df: pd.DataFrame, outcome_col: str, q_col: str, spec: str,
    weighting: str, trim: float, n_boot: int, seed: int,
    fixed_tau: Optional[float] = None,
) -> dict[str, Any]:
    """One outcome under one variant. Mirrors estimate_outcome_h3() but with the
    knobs (spec / weighting / trim / q_col / fixed_tau / building-only outcome
    column) the robustness battery varies. Returns the fields the verdict needs.
    fixed_tau imposes a threshold (no own grid search / existence test)."""
    log: List[Any] = []
    # The sample rule is 10_SQ2_threshold's, not a second copy: CER keeps the
    # full-exit tracts, every intensive-margin outcome (including the
    # building-only variants) takes the >= MIN_POLICIES_LATER_YEAR floor. This
    # file used to spell out `df[df["intensive_margin_sample"]]` itself, so the
    # battery and the primary stopped describing the same sample the moment
    # either rule changed.
    base = tr.apply_outcome_base_filters(df, outcome_col, log).copy()
    sub = tr.drop_incomplete(base, [outcome_col, q_col] + tr.CONTROL_COLS, "ROB", log)
    y = sub[outcome_col].to_numpy(dtype=float)
    q = sub[q_col].to_numpy(dtype=float)
    X = sub[tr.CONTROL_COLS].to_numpy(dtype=float)
    w = sub["weight"].to_numpy(dtype=float) if weighting == "policy" else np.ones(len(y))
    c = sub["cluster"].to_numpy()
    out: dict[str, Any] = {"outcome": outcome_col, "n_tracts": len(y),
                           "n_counties": int(len(np.unique(c)))}
    try:
        if fixed_tau is not None:
            tau_hat = float(fixed_tau)
            fit = tr.fit_regime_wls(y, q, X, w, tau_hat, spec)
            existence_p_raw = float("nan")   # imposed tau: no own existence test
            boot = tr.bootstrap_threshold_and_slope(
                y, q, X, w, c, spec, trim, tr.MIN_REGIME_FRAC, tr.GRID_MAX_POINTS, n_boot, seed)
        else:
            grid = tr.build_threshold_grid(q, w, trim, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
            if len(grid) == 0:
                raise tr.ThresholdSampleTooThin(f"empty grid for {outcome_col}")
            tau_hat, _, fit = tr.estimate_threshold(y, q, X, w, grid, spec)
            existence_p_raw = tr.existence_test(y, q, X, w, grid, spec, c, n_boot, seed)["p_robust_cluster"]
            boot = tr.bootstrap_threshold_and_slope(
                y, q, X, w, c, spec, trim, tr.MIN_REGIME_FRAC, tr.GRID_MAX_POINTS, n_boot, seed)
        vcov, _ = tr.cluster_robust_vcov(fit["Z"], fit["resid"], w, c)
        cond = tr.slope_inference(fit, vcov, tau_hat, spec)
        out.update({
            "estimation_ok": True, "tau_hat": tau_hat,
            "existence_p_raw": existence_p_raw,
            "beta_below": cond["beta1"], "beta_above": cond["beta2"],
            "beta_difference": cond["beta_diff"],
            "beta_difference_ci_low": boot["beta_diff_ci_lo"],
            "beta_difference_ci_high": boot["beta_diff_ci_hi"],
            "slope_change_p_raw_two_sided": boot["beta_diff_p_two_sided"],
            "slope_change_p_one_sided_conditional": cond["p_one_sided"],
            "imposed_tau": fixed_tau is not None,
        })
    except (np.linalg.LinAlgError, tr.ThresholdSampleTooThin) as exc:
        out.update({"estimation_ok": False, "estimation_error": f"{type(exc).__name__}: {exc}",
                    "tau_hat": float("nan"), "existence_p_raw": float("nan"),
                    "beta_below": float("nan"), "beta_above": float("nan"),
                    "beta_difference": float("nan"), "beta_difference_ci_low": float("nan"),
                    "beta_difference_ci_high": float("nan"),
                    "slope_change_p_raw_two_sided": float("nan"),
                    "slope_change_p_one_sided_conditional": float("nan"), "imposed_tau": False})
    return out


def _finalize_variant(tr, variant: str, per_outcome: dict[str, dict[str, Any]]) -> List[dict[str, Any]]:
    """Apply the two Holm families within a variant and assign each verdict,
    exactly as run_h3_analysis() does for the primary."""
    # Family 1: existence (skip imposed-tau outcomes, which have no own existence test)
    exist_p = {o: r["existence_p_raw"] for o, r in per_outcome.items()
               if r["estimation_ok"] and np.isfinite(r["existence_p_raw"])}
    exist_holm = tr.holm_correction(exist_p) if exist_p else {}
    for o, r in per_outcome.items():
        # An imposed-tau outcome inherits "threshold supported" from whether CER's
        # own threshold was supported (the imposition premise); recorded upstream.
        if r.get("imposed_tau"):
            r["existence_p_holm"] = float("nan")
            r["threshold_supported"] = r.get("threshold_supported", True)
        else:
            r["existence_p_holm"] = exist_holm.get(o, float("nan"))
            r["threshold_supported"] = bool(r["estimation_ok"]
                                            and np.isfinite(r["existence_p_holm"])
                                            and r["existence_p_holm"] < tr.H3_ALPHA)
    # Family 2: slope, over outcomes with a supported threshold
    slope_p = {o: r["slope_change_p_raw_two_sided"] for o, r in per_outcome.items()
               if r["threshold_supported"]}
    slope_holm = tr.holm_correction(slope_p) if slope_p else {}
    rows: List[dict[str, Any]] = []
    for o, r in per_outcome.items():
        r["slope_change_p_holm_two_sided"] = slope_holm.get(o, float("nan"))
        r["slope_change_supported"] = bool(r["threshold_supported"]
                                           and np.isfinite(r["slope_change_p_holm_two_sided"])
                                           and r["slope_change_p_holm_two_sided"] < tr.H3_ALPHA)
        r["shape_label"] = (tr.classify_slope_shape(r["beta_below"], r["beta_above"],
                                                    r["slope_change_p_holm_two_sided"])
                            if r["estimation_ok"] else "estimation failed")
        # level_jump_supported=False: the robustness battery does not run the
        # level-jump family (Task 1); pass False so the verdict logic matches the
        # primary's slope-only branch. (assign_h3_verdict gained this 4th arg.)
        r["verdict"] = tr.assign_h3_verdict(
            r["estimation_ok"], r["threshold_supported"], r["slope_change_supported"],
            False, r["beta_difference"], False)
        rows.append({"variant": variant, **r})
    return rows


def run_robustness(tr, df: pd.DataFrame, n_boot: int, seed: int, out_dir: str) -> pd.DataFrame:
    """Run every variant, compare each per-outcome verdict to the primary, and
    return the tidy robustness frame."""
    cbo, _ = tr.FIAR_DEFINITION_COLS["CBO"]
    choi, _ = tr.FIAR_DEFINITION_COLS["Choi"]

    # variant spec: (label, outcome_map, q_col, spec, weighting, trim, use_imposed)
    # outcome_map maps the reported outcome name -> the actual column to estimate.
    std = {"CER": "CER", "CDI": "CDI", "DII": "DII"}
    variants = [
        ("primary",          std, cbo,  "switching_intercept", "policy",    tr.TRIM_FRACTION, False),
        ("fully_switching",  std, cbo,  "fully_switching",     "policy",    tr.TRIM_FRACTION, False),
        ("common_intercept", std, cbo,  "common_intercept",    "policy",    tr.TRIM_FRACTION, False),
        ("unweighted",       std, cbo,  "switching_intercept", "unweighted", tr.TRIM_FRACTION, False),
        ("choi_fiar",        std, choi, "switching_intercept", "policy",    tr.TRIM_FRACTION, False),
        ("trim_0.10",        std, cbo,  "switching_intercept", "policy",    0.10, False),
        ("trim_0.20",        std, cbo,  "switching_intercept", "policy",    0.20, False),
        ("imposed_cer_tau",  std, cbo,  "switching_intercept", "policy",    tr.TRIM_FRACTION, True),
        ("building_only",    {"CER": "CER", "CDI": "CDI_building", "DII": "DII_building"},
                             cbo, "switching_intercept", "policy", tr.TRIM_FRACTION, False),
    ]

    all_rows: List[dict[str, Any]] = []
    verdict_by_variant: dict[str, dict[str, str]] = {}
    for label, omap, q_col, spec, weighting, trim, use_imposed in variants:
        print(f"\n  [{label}] spec={spec} weighting={weighting} q={q_col} trim={trim}"
              f"{' imposed=CER tau' if use_imposed else ''} ...")
        # CER first (its own tau may be needed for the imposed variant)
        per_outcome: dict[str, dict[str, Any]] = {}
        r_cer = _variant_estimate(tr, df, omap["CER"], q_col, spec, weighting, trim, n_boot, seed)
        r_cer["reported_outcome"] = "CER"
        per_outcome["CER"] = r_cer
        cer_tau = r_cer.get("tau_hat", float("nan"))
        cer_supported = bool(r_cer.get("estimation_ok") and np.isfinite(r_cer.get("existence_p_raw", float("nan"))))
        for rep in ("CDI", "DII"):
            fixed = cer_tau if use_imposed and np.isfinite(cer_tau) else None
            r = _variant_estimate(tr, df, omap[rep], q_col, spec, weighting, trim, n_boot, seed,
                                  fixed_tau=fixed)
            r["reported_outcome"] = rep
            if use_imposed:
                r["threshold_supported"] = cer_supported  # imposition premise = CER's own threshold
            per_outcome[rep] = r
        rows = _finalize_variant(tr, label, {"CER": per_outcome["CER"],
                                             "CDI": per_outcome["CDI"], "DII": per_outcome["DII"]})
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
        "estimated_column": r["outcome"], "n_tracts": r["n_tracts"], "n_counties": r["n_counties"],
        "tau_hat": r["tau_hat"], "tau_hat_pct": tr.fiar_ratio_to_pct(r["tau_hat"]),
        "existence_p_raw": r["existence_p_raw"], "existence_p_holm": r.get("existence_p_holm", float("nan")),
        "threshold_supported": r.get("threshold_supported", False),
        "beta_below": r["beta_below"], "beta_above": r["beta_above"],
        "beta_difference": r["beta_difference"],
        "beta_difference_ci_low": r["beta_difference_ci_low"],
        "beta_difference_ci_high": r["beta_difference_ci_high"],
        "slope_change_p_raw_two_sided": r["slope_change_p_raw_two_sided"],
        "slope_change_p_holm_two_sided": r.get("slope_change_p_holm_two_sided", float("nan")),
        "slope_change_p_one_sided_conditional": r["slope_change_p_one_sided_conditional"],
        "slope_change_supported": r.get("slope_change_supported", False),
        "shape_label": r["shape_label"], "verdict": r["verdict"],
        "primary_verdict": r["primary_verdict"],
        "verdict_changed_vs_primary": r["verdict_changed_vs_primary"],
    } for r in all_rows])
    return frame


def _print_robustness(frame: pd.DataFrame) -> None:
    print(f"\n{'=' * 78}\nSQ2 / H3 ROBUSTNESS -- does the substantive verdict change?\n{'=' * 78}")
    print(f"\n  {'Variant':<18} {'Outcome':<6} {'tau%':>6} {'exist pHolm':>12} "
          f"{'slope pHolm':>12} {'changed?':>9}  Verdict")
    print("  " + "-" * 96)
    for _, r in frame.iterrows():
        changed = "CHANGED" if r["verdict_changed_vs_primary"] else ""
        tau = f"{r['tau_hat_pct']:.2f}" if np.isfinite(r["tau_hat_pct"]) else " n/a"
        eph = f"{r['existence_p_holm']:.4f}" if np.isfinite(r["existence_p_holm"]) else "  n/a"
        sph = f"{r['slope_change_p_holm_two_sided']:.4f}" if np.isfinite(r["slope_change_p_holm_two_sided"]) else "  n/a"
        print(f"  {r['variant']:<18} {r['outcome']:<6} {tau:>6} {eph:>12} {sph:>12} {changed:>9}  {r['verdict']}")
    n_changed = int(frame["verdict_changed_vs_primary"].sum())
    print(f"\n  {n_changed} of {len(frame) - 3} non-primary (variant, outcome) cells change verdict vs the primary.")
    if n_changed == 0:
        print("  => The substantive H3 conclusion is ROBUST to every alternative tested.")
    else:
        chg = frame[frame["verdict_changed_vs_primary"]]
        for _, r in chg.iterrows():
            print(f"     - {r['variant']}/{r['outcome']}: primary '{r['primary_verdict']}' -> '{r['verdict']}'")
        print("  => H3 conclusion is SPECIFICATION-SENSITIVE for the cells listed above; interpret with care.")


def main(mode: str = "final", n_boot: Optional[int] = None,
         allow_dirty: bool = False, force: bool = False) -> None:
    started = time.time()
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_robustness")
    proc_dir = os.path.join(BASE_DIR, tr.PROCESSED_DATA_DIR)
    out_dir = os.path.join(proc_dir, "smoke") if mode == "smoke" else proc_dir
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
    path = os.path.join(out_dir, ROBUSTNESS_FILENAME)
    frame.to_csv(path, index=False)
    print(f"\nSaved {ROBUSTNESS_FILENAME} ({len(frame)} rows) to {os.path.relpath(path, BASE_DIR)}")
    _print_robustness(frame)

    changed = frame[frame.get("verdict_changed_vs_primary", False) == True]  # noqa: E712
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="10b_SQ2_robustness.py",
        base_dir=BASE_DIR,
        input_paths=[i.path for i in inputs if os.path.exists(i.path)],
        outputs=[core_io.project_relative(path, BASE_DIR),
                 LOG_PATH.replace(os.sep, "/")],
        runtime_seconds=time.time() - started,
        git=git,
        seed=tr.RANDOM_SEED,
        warnings=[f"{r['variant']}/{r['outcome']}: verdict changed vs primary"
                  for _, r in changed.iterrows()],
        stale_inputs=stale,
        extra={
            "role": "SQ2 robustness",
            "states_hypothesis_verdict": False,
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
