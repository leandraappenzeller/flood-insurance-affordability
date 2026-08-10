"""
SQ2_RESIDUAL_DEPENDENCE_DIAGNOSTIC.PY
=====================================
**DIAGNOSTIC ONLY — DOES NOT ALTER H3 INFERENCE.**

This script answers exactly one question:

    After fitting the CURRENT bivariate two-regime threshold model separately for
    CER, CDI and DII at each outcome's own estimated tau_hat, is there evidence of
    residual WITHIN-COUNTY dependence?

It changes nothing. It does not touch `hc0_vcov`, the sup-LM bootstrap, the wild
bootstrap multipliers, the threshold grid, the slope test, the Hansen LR set, the
Holm corrections, the H3 verdict, `DEPENDENCE_ASSUMPTION`, or any primary or
robustness artefact. It is not an input to any canonical stage and no numbered
pipeline stage reads it.

WHY IT LIVES IN scripts/ AND NOT src/
-------------------------------------
`src/` is the numbered pipeline: a number there means a position in the data
dependency order. This has none. The README already defines `scripts/` as "tools
that read the pipeline but are not part of it", which is exactly what this is, so
it goes there rather than into a new top-level directory.

WHY IT RE-FITS RATHER THAN READING THE ARTEFACTS
------------------------------------------------
`data/processed/threshold_h3_residual_diagnostics_{outcome}.parquet` already
carries a `resid` column, and reading it would be far cheaper. It is NOT used,
because those artefacts were produced on 2026-08-07 under the SUPERSEDED design:
their manifest records `weighting = 'policy'` and `grid_max_points = 300`, and
the current source is equal-tract with an uncapped grid. Residuals from a
policy-weighted fit on a capped grid are not the residuals of the current model.

So the model is re-fitted here from the CURRENT source, by calling
`10_SQ2_threshold`'s own functions — never by re-implementing them:

    build_base_panel -> assemble_outcomes -> build_controls   (main()'s assembly)
    df["cluster"] = df["county5"]                             (main():3352)
    prepare_outcome_sample(df, outcome, q_col)                (:2448)
    build_threshold_grid(q, TRIM_FRACTION, GRID_MAX_POINTS, MIN_REGIME_FRAC)  (:606)
    estimate_threshold(y, q, X, grid)                         (:792)

`estimate_threshold` returns `(tau_hat, sse_seq, fit)` and `fit["resid"]` is the
residual vector of the final two-regime unweighted OLS fit at tau_hat — the same
object `estimate_outcome_h3` hands to `core_stats.morans_i_block_residuals` at
`10_SQ2_threshold.py:2775`.

Stage 1 (the existence wild bootstrap) is NOT run: it costs ~26 minutes for three
outcomes and contributes nothing to a residual diagnostic. tau_hat is the
deterministic argmin of SSE, so skipping Stage 1 cannot move it.

WHAT IS COMPUTED
----------------
Per outcome (CER, CDI, DII):

  1. the project's own statistic, `core_stats.morans_i_block_residuals`, with its
     analytic normal-approximation p (Cliff & Ord);
  2. the same statistic under a GLOBAL permutation null (999 permutations,
     seed 42, two-sided plus-one p) — the convention
     `10_SQ2_indicators.morans_i_county_block` already uses for raw CER;
  3. a singleton-sensitivity re-computation with single-tract counties dropped,
     because the repository's two Moran implementations differ on exactly that
     point (see the report, section B);
  4. Moran's I of the RAW outcome on the IDENTICAL sample, so I(Y) and I(e_hat)
     are directly comparable;
  5. if and only if `libpysal` and `esda` are importable, an independent PySAL
     validation of (1). If they are not, the script says so and computes nothing
     in their place.

OUTPUT
------
  output/tables/diagnostics/sq2_residual_dependence.csv   (the only file written)

RUN
---
  python scripts/sq2_residual_dependence_diagnostic.py
"""

from __future__ import annotations

import importlib.util
import os
import sys

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Repository wiring
# ---------------------------------------------------------------------------
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
sys.path.insert(0, REPO_ROOT)
sys.path.insert(0, SRC_DIR)

OUT_DIR = os.path.join(REPO_ROOT, "output", "tables", "diagnostics")
OUT_CSV = os.path.join(OUT_DIR, "sq2_residual_dependence.csv")

N_PERM = 999
SEED = 42
# Strict: the project statistic and a PySAL statistic built on the same weights
# are algebraically the SAME quantity, so any gap is float association order.
VALIDATION_TOL = 1e-10


def _load_stage(filename: str, alias: str):
    """Import a numbered pipeline stage by path (its name is not a Python
    identifier). Same mechanism tests/test_threshold_h3.py uses."""
    path = os.path.join(SRC_DIR, filename)
    spec = importlib.util.spec_from_file_location(alias, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Moran's I helpers — the project statistic under a permutation null
# ---------------------------------------------------------------------------
def _project_I(values: np.ndarray, blocks: np.ndarray, core_stats) -> float:
    """The project's own I, discarding its analytic z/p (the permutation loop
    only needs the statistic)."""
    return core_stats.morans_i_block_residuals(values, blocks)[0]


def _permutation_p(values: np.ndarray, blocks: np.ndarray, core_stats,
                   n_perm: int, seed: int) -> tuple[float, float, float, float]:
    """Two-sided plus-one permutation p for the project's block Moran's I.

    The null is a GLOBAL shuffle of the value vector with the county structure
    held fixed — "no structure at all" — matching the convention already used by
    10_SQ2_indicators.morans_i_county_block for raw CER. Returns
    (I_obs, p_perm, perm_mean, perm_sd).
    """
    I_obs = _project_I(values, blocks, core_stats)
    rng = np.random.default_rng(seed)
    v = np.asarray(values, dtype=float)
    draws = np.empty(n_perm, dtype=float)
    for b in range(n_perm):
        draws[b] = _project_I(rng.permutation(v), blocks, core_stats)
    finite = draws[np.isfinite(draws)]
    p = (1 + int(np.sum(np.abs(finite) >= abs(I_obs)))) / (len(finite) + 1)
    return I_obs, float(p), float(finite.mean()), float(finite.std(ddof=1))


def _pysal_validation(values: np.ndarray, blocks: np.ndarray):
    """Independent Global Moran's I via libpysal + esda, or a reason string.

    The weight object is built to represent the SAME neighbourhood concept the
    project uses: every pair of tracts sharing a county5 are neighbours, no
    self-neighbour, row-standardised. Nothing about PySAL's defaults is assumed —
    the transform is set explicitly and the island count is read back off the
    object rather than inferred.
    """
    try:
        import libpysal
        from esda.moran import Moran
    except ImportError as exc:
        return None, f"not installed ({exc.__class__.__name__}: {exc})"

    idx = np.arange(len(blocks))
    by_block: dict[object, list[int]] = {}
    for i, b in zip(idx, blocks):
        by_block.setdefault(b, []).append(int(i))
    neighbors = {int(i): [j for j in by_block[b] if j != i]
                 for i, b in zip(idx, blocks)}
    w = libpysal.weights.W(neighbors, silence_warnings=True)
    w.transform = "r"                      # explicit, not a default
    mi = Moran(np.asarray(values, dtype=float), w, permutations=N_PERM)
    return {
        "I": float(mi.I),
        "EI": float(mi.EI),
        "z_norm": float(mi.z_norm),
        "p_norm": float(mi.p_norm),
        "p_sim": float(getattr(mi, "p_sim", np.nan)),
        "n_islands": int(len(w.islands)),
        "libpysal_version": libpysal.__version__,
        "transform": w.transform,
    }, ""


# ---------------------------------------------------------------------------
def main() -> None:
    import duckdb

    core_stats = importlib.import_module("core_stats")
    tr = _load_stage("10_SQ2_threshold.py", "_sq2_threshold_diag")

    print("=" * 78)
    print("SQ2 RESIDUAL DEPENDENCE DIAGNOSTIC — DIAGNOSTIC ONLY, ALTERS NOTHING")
    print("=" * 78)
    print(f"  model spec        : {tr.MODEL_SPECIFICATION}")
    print(f"  regression weight : {tr.REGRESSION_WEIGHTING}")
    print(f"  dependence assump.: {tr.DEPENDENCE_ASSUMPTION}")
    print(f"  trim / min regime : {tr.TRIM_FRACTION} / {tr.MIN_REGIME_FRAC}")
    print(f"  grid cap          : {tr.GRID_MAX_POINTS}")
    print(f"  permutations/seed : {N_PERM} / {SEED}")

    proc_dir = os.path.join(REPO_ROOT, "data", "processed")
    tr._PROC_DIR = proc_dir
    nfip_path = os.path.join(proc_dir, tr.NFIP_ANALYSIS_FILENAME)
    q_col, _premium_col = tr.FIAR_DEFINITION_COLS["CBO"]

    # main()'s assembly, verbatim in order (10_SQ2_threshold.py:3340-3353).
    #
    # CONNECTICUT FALLBACK — retained as a guard, no longer expected to fire.
    #
    # HISTORY. Until 2026-08-10 assemble_outcomes() RAISED here: its guard
    # _assert_cer_denominator_agrees found 282 tracts whose n_policies in
    # fiar_tract_B19013_2023.parquet had no counterpart in a fresh aggregate of
    # nfip_sfh_analysis.parquet. All 282 were Connecticut planning-region GEOIDs
    # and all 282 were NaN on the fresh side, because 07 applies
    # core_geo.harmonize_ct_tracts to the tract key while
    # sq2_core.aggregate_outcome_year re-aggregated raw NFIP — still carrying
    # LEGACY CT GEOIDs — and never renamed.
    #
    # FIXED by sq2_core.aggregate_outcome_year_ct_harmonised, which
    # assemble_outcomes now calls for both outcome years. The first attempt
    # succeeds and this fallback does not run; ct_excluded stays 0 and the
    # diagnostic covers the full national sample including Connecticut.
    #
    # The branch is KEPT rather than deleted because it is the only thing that
    # would tell a future reader the difference between "Connecticut is in this
    # result" and "Connecticut was quietly dropped again". If the guard ever
    # fires once more, the exclusion is printed and carried into every output row
    # instead of the script simply dying or, worse, silently under-covering.
    ct_excluded = 0
    ct_pattern = r"^09(1[1-9]0|190)"
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='3GB'")
        con.execute("SET threads=2")
        df_base, _ = tr.build_base_panel(proc_dir)
        try:
            df, _ = tr.assemble_outcomes(df_base, con, nfip_path)
        except RuntimeError as exc:
            if "CER denominator divergence" not in str(exc):
                raise
            is_ct = df_base["fips11"].astype(str).str.match(ct_pattern)
            ct_excluded = int(is_ct.sum())
            print("\n" + "!" * 78)
            print("  UPSTREAM DEFECT — assemble_outcomes() raised its CER-denominator guard.")
            print(f"  Dropping {ct_excluded} Connecticut planning-region tracts and retrying.")
            print("  Cause: 07 renames CT tract keys; sq2_core.aggregate_outcome_year does not.")
            print("  Consequence: this diagnostic covers the national sample MINUS Connecticut.")
            print("!" * 78 + "\n")
            df, _ = tr.assemble_outcomes(df_base.loc[~is_ct].copy(), con, nfip_path)
        df = tr.build_controls(df, proc_dir)
    finally:
        con.close()
    df["weight"] = df["n_policies"].astype(float)
    df["cluster"] = df["county5"]

    rows: list[dict[str, object]] = []
    for outcome in tr.H3_OUTCOMES:
        print(f"\n--- {outcome} " + "-" * 60)
        sub, meta = tr.prepare_outcome_sample(df, outcome, q_col)
        y = sub[outcome].to_numpy(dtype=float)
        q = sub[q_col].to_numpy(dtype=float)
        X = np.empty((len(sub), 0), dtype=float)          # bivariate primary
        blocks = sub["cluster"].to_numpy()

        grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS,
                                       tr.MIN_REGIME_FRAC)
        tau_hat, _sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
        resid = np.asarray(fit["resid"], dtype=float)

        sizes = pd.Series(blocks).groupby(blocks).transform("size").to_numpy()
        n_singleton = int((sizes == 1).sum())
        n_counties = int(pd.unique(blocks).size)

        # (1) project statistic + its own analytic normal-approximation p
        I_p, E_p, z_p, p_norm = core_stats.morans_i_block_residuals(resid, blocks)
        # (2) permutation null
        I_obs, p_perm, perm_mean, perm_sd = _permutation_p(
            resid, blocks, core_stats, N_PERM, SEED)
        z_perm = (I_obs - perm_mean) / perm_sd if perm_sd > 0 else np.nan
        # (3) singleton sensitivity — the one point on which the repo's two
        #     implementations differ
        keep = sizes >= 2
        I_nosing = _project_I(resid[keep], blocks[keep], core_stats)
        # (4) raw outcome on the IDENTICAL sample
        I_raw, _, _, p_raw_norm = core_stats.morans_i_block_residuals(y, blocks)
        _, p_raw_perm, _, _ = _permutation_p(y, blocks, core_stats, N_PERM, SEED)
        # (5) PySAL
        ps, ps_note = _pysal_validation(resid, blocks)

        I_pysal = ps["I"] if ps else np.nan
        diff = abs(I_p - I_pysal) if ps else np.nan
        agree = bool(diff <= VALIDATION_TOL) if ps else None

        print(f"  n={len(sub):,}  counties={n_counties:,}  singletons={n_singleton:,}"
              f"  tau_hat={tau_hat:.8f}")
        print(f"  residual  I={I_p:+.6f}  E[I]={E_p:+.8f}  z_norm={z_p:+.3f}"
              f"  p_norm={p_norm:.3e}  p_perm={p_perm:.4f}")
        print(f"  singletons dropped -> I={I_nosing:+.6f}")
        print(f"  raw {outcome:<3s}   I={I_raw:+.6f}  p_perm={p_raw_perm:.4f}")
        print(f"  PySAL     : {('I=%+.10f  islands=%d  v%s' % (ps['I'], ps['n_islands'], ps['libpysal_version'])) if ps else ps_note}")

        rows.append({
            "outcome": outcome,
            "n_tracts": int(len(sub)),
            "n_counties": n_counties,
            "n_singleton_counties": n_singleton,
            "tau_hat": float(tau_hat),
            "moran_I_project": float(I_p),
            "moran_I_pysal": float(I_pysal) if ps else np.nan,
            "absolute_difference_I": float(diff) if ps else np.nan,
            "implementations_agree": agree,
            "validation_tolerance": VALIDATION_TOL,
            "expected_I": float(E_p),
            "z_analytic_normal": float(z_p),
            "p_analytic_normal": float(p_norm),
            "permutation_p_value": float(p_perm),
            "z_permutation": float(z_perm),
            "permutation_mean_I": perm_mean,
            "permutation_sd_I": perm_sd,
            "moran_I_project_singletons_dropped": float(I_nosing),
            "moran_I_raw_outcome_same_sample": float(I_raw),
            "permutation_p_raw_outcome": float(p_raw_perm),
            "weight_transformation": "row-standardised county-block co-membership",
            "self_neighbour": "excluded",
            "permutations": N_PERM,
            "seed": SEED,
            "model_specification": tr.MODEL_SPECIFICATION,
            "regression_weighting": tr.REGRESSION_WEIGHTING,
            "dependence_assumption": tr.DEPENDENCE_ASSUMPTION,
            "pysal_status": "ok" if ps else ps_note,
            "ct_planning_region_tracts_excluded": ct_excluded,
            "role": "DIAGNOSTIC ONLY — DOES NOT ALTER H3 INFERENCE",
        })

    os.makedirs(OUT_DIR, exist_ok=True)
    out = pd.DataFrame(rows)
    out.to_csv(OUT_CSV, index=False)
    print(f"\nSaved {os.path.relpath(OUT_CSV, REPO_ROOT)} ({len(out)} rows)")
    print("DIAGNOSTIC ONLY — no H3 artefact, estimator or verdict was touched.")


if __name__ == "__main__":
    main()
