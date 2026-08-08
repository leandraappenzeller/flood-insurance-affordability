"""
SQ2_VALIDATE_HANSEN.PY — replicate Hansen (2000) Section 5 with THIS estimator
============================================================================
Runs Hansen's own Durlauf–Johnson data through `10_SQ2_threshold.py` and compares
against the results Hansen (2000) publishes in Section 5 (pp. 587–588). This
validates the estimator against a KNOWN EXTERNAL TRUTH, not against a second
implementation of the same idea.

The production estimator is NOT adapted to pass. It is imported through
`core_io.load_sibling` and nothing in it is copied, wrapped or overridden. Every
setting below is passed as an ARGUMENT to functions that already take it.

NO PIPELINE DIGIT in the filename, deliberately: this script has no position in
the data-dependency order (it reads only `data/reference/`), and a digit prefix
would force an importlib shim in the test that imports it. The `sq2_` prefix
marks the question family, as `sq1_core.py` does.

WHAT THIS CAN VALIDATE, AND WHAT IT STRUCTURALLY CANNOT
-------------------------------------------------------
The estimator's design is `_null_design(q, X) = [1, q, X]`: the threshold
variable is ALWAYS also a regressor, in all three specs. That is right for this
project — FIAR is both the running variable and the regressor whose slope H3 is
about — but it is not Hansen's design. His `thr_est`/`thr_het` take the threshold
variable as a separate argument and it need not appear in x.

  * Hansen's OUTPUT threshold IS reachable, exactly. His regressors are
    x = [1, gdp60, iony, pgro, sch] with gdp60 = log(GDP60), and his threshold
    variable is q = GDP60 (the LEVEL). Passing q = gdp60 and X = [iony, pgro, sch]
    gives the null design [1, gdp60, iony, pgro, sch] — HIS x exactly — and,
    because log is strictly monotone, splitting on log(GDP60) partitions the
    sample identically to splitting on GDP60. Same partitions => same SSE(gamma),
    same LR profile, same score statistic. Only the LABEL of the split point
    changes, and it maps back exactly by looking the observed country up rather
    than exponentiating.

  * Hansen's LITERACY threshold is NOT reachable. His literacy runs keep the same
    x = [1, gdp60, iony, pgro, sch] while thresholding on `lit`, which is neither
    in x nor a monotone transform of anything in it. Passing q = lit forces lit
    into the design, giving a six-column null model where Hansen has five — a
    different model, not his. No assignment of (q, X) reproduces it.

Per Rule 3 of the governing brief, the literacy blocks are therefore REPORTED AS
BLOCKED rather than approximated, and no parameter is added to the estimator to
reach them. They appear in the output table with attribution "blocked" so the
gap is visible in the artefact and not only in a report.

TRIMMING — PER BLOCK, FOLLOWING HANSEN
--------------------------------------
`growth.R` calls `thr_het(dat, 1, dum, 6, 0.15, rep)`: his EXISTENCE test trims at
0.15. It calls `thr_est(dat, na, 1, dum, 6, h)`, which takes no trim argument: his
ESTIMATION grid is untrimmed. This runner follows him per block rather than
applying one trim everywhere. The minimum-regime constraint is reduced to the
rank requirement of the fully switching design (k columns per regime), which is
the weakest constraint under which every candidate split is estimable.

OUTPUT
------
  output/tables/validation/hansen_replication.csv
  output/tables/validation/hansen_replication.manifest.json

Run: `python src/sq2_validate_hansen.py --mode smoke`   (n_boot = 200, fast)
     `python src/sq2_validate_hansen.py --mode final`   (n_boot = 1000, declared)

Citability follows docs/decisions_sq1.md D9: only runs from the author's own environment
are citable; the manifest records who produced this table.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Any, Optional

import numpy as np
import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import core_io  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF_CSV = os.path.join("data", "reference", "dur_john_python.csv")
REF_MANIFEST = os.path.join("data", "reference", "dur_john_python.manifest.json")
RAW_PATH = os.path.join("hansen", "dur_john.dat")
OUT_DIR = os.path.join("output", "tables", "validation")
OUT_CSV = "hansen_replication.csv"
OUT_MANIFEST = "hansen_replication.manifest.json"

# --- design, fixed in docs/decisions_sq2.md before this ran -------------------
HANSEN_N: int = 96
TEST_TRIM: float = 0.15        # growth.R's thr_het call
EST_TRIM: float = 0.0          # thr_est takes no trim argument
SEEDS: tuple[int, ...] = (42, 43, 44)
DETERMINISTIC_SEED: int = 42
FINAL_N_BOOT: int = 1000
SMOKE_N_BOOT: int = 200

# --- published targets: as reported (author-confirmed 2026-07-29) ------------
# The paper is not held in this repository. These are NOT repository-verified.
T_P_SPLIT1_OUTPUT: float = 0.088
T_P_SPLIT1_LITERACY: float = 0.214
T_GAMMA_SPLIT1: float = 863.0
T_REGIME_LOW: int = 18
T_REGIME_HIGH: int = 78
T_CI_LO: float = 594.0
T_CI_HI: float = 1794.0
T_INSIDE_CI: int = 40
T_P_SPLIT2_OUTPUT: float = 0.152
T_P_SPLIT2_LITERACY: float = 0.078
T_GAMMA_SPLIT2_LIT: float = 45.0
T_ALPHA: float = 0.10


def _mc_band(p: float, n_boot: int) -> float:
    """+-2 standard errors of a Monte-Carlo proportion. The ATTRIBUTION boundary
    declared in docs/decisions_sq2.md -- NOT a pass criterion."""
    return 2.0 * float(np.sqrt(max(p * (1.0 - p), 0.0) / n_boot))


def load_reference(base_dir: str) -> pd.DataFrame:
    """The rebuilt 96-country sample, with its manifest checked against the raw
    file it claims to come from."""
    csv_path = os.path.join(base_dir, REF_CSV)
    if not os.path.exists(csv_path):
        raise FileNotFoundError(
            f"Missing {REF_CSV}. Build it first: python src/sq2_build_durlauf_johnson.py")
    df = pd.read_csv(csv_path)
    if len(df) != HANSEN_N:
        raise ValueError(f"{REF_CSV} has {len(df)} rows, not Hansen's published {HANSEN_N}.")
    man_path = os.path.join(base_dir, REF_MANIFEST)
    if os.path.exists(man_path):
        with open(man_path, encoding="utf-8") as fh:
            man = json.load(fh)
        recorded = man.get("source", {}).get("sha256")
        actual = core_io.sha256_file(os.path.join(base_dir, RAW_PATH))
        if recorded and recorded != actual:
            raise ValueError(
                f"{REF_CSV} was built from a different {RAW_PATH} than the one on disk "
                f"(manifest {recorded[:12]}..., actual {actual[:12]}...). Rebuild it.")
    return df


def hansen_design(df: pd.DataFrame) -> dict[str, np.ndarray]:
    """
    Hansen's Section-5 variables, as `growth.R` L44-51 constructs them.

    `q_model` is log(GDP60) and is what the estimator receives as its threshold
    variable; `q_level` is GDP60 itself and is used ONLY to map results back to
    the units Hansen publishes. The two are order-isomorphic, so every partition,
    SSE, LR value and score statistic is identical under either.
    """
    return {
        "y": df["diff"].to_numpy(float),
        "q_model": df["gdp60"].to_numpy(float),
        "q_level": df["q"].to_numpy(float),
        "lit": df["lit"].to_numpy(float),
        "X": df[["iony", "pgro", "sch"]].to_numpy(float),
        "w": np.ones(len(df), dtype=float),
        # One cluster per row. The estimator's cluster machinery then degenerates
        # to Hansen's per-observation case exactly -- see _sup_lm_cluster's own
        # docstring, which states that with per-observation units
        # v_g(gamma)*u_g' collapses to v_g(gamma)*v_g(gamma)', which IS his
        # thr_het.R L138 formula. Nothing approximate about the reduction.
        "clusters": np.arange(len(df)),
    }


def _min_regime_frac(n: int, n_controls: int) -> float:
    """The rank requirement, expressed as a share: a fully switching regime needs
    at least k = 1 (intercept) + 1 (threshold variable) + n_controls rows to be
    estimable. This is the weakest constraint under which every candidate split
    can be fitted, which is what Hansen's untrimmed estimation grid assumes."""
    return (2 + n_controls) / n


def _level_of(q_model: np.ndarray, q_level: np.ndarray, value: float) -> float:
    """Map a grid point in log space back to the GDP1960 level it came from, by
    looking up the observation rather than exponentiating -- so the reported
    number is the country's actual published figure, not a float round-trip."""
    m = np.isclose(q_model, value, rtol=0.0, atol=1e-12)
    return float(q_level[m][0]) if m.any() else float("nan")


def hansen_kernel_eta2(
    q: np.ndarray, r1: np.ndarray, resid_regime: np.ndarray, gamma_hat: float,
) -> float:
    """
    Hansen's nonpar=2 eta^2 -- the Epanechnikov kernel with his plug-in bandwidth
    -- transcribed from `thr_est.R` L185-208.

    This lives HERE, in the validation runner, not in the estimator: it exists
    only to MEASURE the divergence the project's quadratic-polynomial eta^2
    produces, converting a declared attribution into a demonstrated one. The
    estimator is untouched.

        r1 = (x'(beta1-beta2))^2 ;  r2 = r1 * ej^2
        qx = [1, q, q^2] ; m1 = qx \\ r1 ; m2 = qx \\ r2
        sigq  = sd(q) ; hband = 2.344*sigq/n^0.2
        f     = mean((1-u^2)(|u|<=1)) * 0.75/hband      with u = (gamma-q)/hband
        df    = -mean(-u (|u|<=1)) * 1.5/hband^2
        sige  = eps'eps/(n-3)                            eps = r1 - qx m1
        hband = sige / (4 f (m1[3] + (m1[2]+2 m1[3] gamma) df/f)^2)
        kh    = (1-u^2) 0.75/hband (|u|<=1)              u recomputed at new hband
        eta2  = mean(kh*r2) / mean(kh*r1)
    """
    n = len(q)
    r2 = r1 * (resid_regime ** 2)
    qx = np.column_stack([np.ones_like(q), q, q ** 2])
    m1, *_ = np.linalg.lstsq(qx, r1, rcond=None)
    sigq = float(np.sqrt(np.mean((q - q.mean()) ** 2)))
    hband = 2.344 * sigq / (n ** 0.2)
    u = (gamma_hat - q) / hband
    u2 = u ** 2
    f = float(np.mean((1 - u2) * (u2 <= 1)) * (0.75 / hband))
    dfd = float(-np.mean(-u * (u2 <= 1)) * (1.5 / hband ** 2))
    eps = r1 - qx @ m1
    sige = float(eps @ eps / (n - 3))
    denom = 4.0 * f * ((m1[2] + (m1[1] + 2 * m1[2] * gamma_hat) * dfd / f) ** 2)
    if not np.isfinite(denom) or denom == 0.0:
        return float("nan")
    hband = sige / denom
    u2 = ((gamma_hat - q) / hband) ** 2
    kh = ((1 - u2) * 0.75 / hband) * (u2 <= 1)
    g1, g2 = float(np.mean(kh * r1)), float(np.mean(kh * r2))
    return g2 / g1 if g1 != 0 else float("nan")


def _row(target: str, target_value: Any, realised: Any, tol_class: str,
         attribution: str, verdict: str, note: str = "", **extra: Any) -> dict[str, Any]:
    return {"target": target, "target_value": target_value, "realised": realised,
            "tolerance_class": tol_class, "attribution": attribution,
            "verdict": verdict, "note": note, **extra}


def block_existence(tr, d: dict[str, np.ndarray], label: str, sub: np.ndarray,
                    n_boot: int, target_p: float) -> list[dict[str, Any]]:
    """Existence test on `sub`, under every declared seed. Hansen's thr_het trim."""
    y, q, X = d["y"][sub], d["q_model"][sub], d["X"][sub]
    grid = tr.build_threshold_grid(q, TEST_TRIM, tr.GRID_MAX_POINTS,
                                   _min_regime_frac(len(y), X.shape[1]))
    rows: list[dict[str, Any]] = []
    # ONE existence procedure since D4: Hansen's heteroskedastic sup-LM
    # (thr_het.R, quick=2) with a per-OBSERVATION Gaussian multiplier -- which is
    # his own bootstrap unit, so this validator now compares like with like. The
    # homoskedastic thr_test.R route it used to report alongside is gone with the
    # branch that computed it.
    p_het = {}
    for seed in SEEDS:
        p_het[seed] = float(tr.existence_test(y, q, X, grid, n_boot, seed)["existence_p"])
    band = _mc_band(target_p, n_boot)
    same_decision = all((p < T_ALPHA) == (target_p < T_ALPHA) for p in p_het.values())
    in_band = all(abs(p - target_p) <= band for p in p_het.values())
    rows.append(_row(
        f"existence p ({label}), heteroskedastic sup-LM", target_p,
        {str(s): round(v, 6) for s, v in p_het.items()},
        f"same decision at alpha={T_ALPHA}",
        "a" if in_band else "b",
        "pass" if same_decision else "FINDING",
        note=(f"MC band +-{band:.4f} (attribution boundary, not a pass criterion); "
              f"grid={len(grid)} points, trim={TEST_TRIM}"),
        n_boot=n_boot))
    return rows


def block_estimation_split1(tr, d: dict[str, np.ndarray]) -> tuple[list[dict[str, Any]], float]:
    """gamma-hat, regime counts, LR interval, countries inside. Deterministic."""
    y, q, X = d["y"], d["q_model"], d["X"]
    n = len(y)
    grid = tr.build_threshold_grid(q, EST_TRIM, tr.GRID_MAX_POINTS,
                                   _min_regime_frac(n, X.shape[1]))
    tau, sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
    tau_level = _level_of(q, d["q_level"], tau)
    below = q <= tau
    n_low, n_high = int(below.sum()), int((~below).sum())

    rows = [
        _row("gamma-hat, split 1 (GDP1960)", T_GAMMA_SPLIT1, tau_level, "EXACT", "-",
             "pass" if tau_level == T_GAMMA_SPLIT1 else "FINDING",
             note=f"grid point in log space = {tau!r}; mapped to the country's published level"),
        _row("regime counts, split 1", f"{T_REGIME_LOW} / {T_REGIME_HIGH}",
             f"{n_low} / {n_high}", "EXACT", "-",
             "pass" if (n_low, n_high) == (T_REGIME_LOW, T_REGIME_HIGH) else "FINDING"),
    ]

    # eta^2 two ways: the project's, and Hansen's own nonpar=2 kernel.
    #
    # r1 = (x_i'(theta1-theta2))^2 comes from the estimator's OWN
    # _regime_difference(), the same function estimate_eta_hat_sq() uses, rather
    # than from a second copy of the regime-coefficient bookkeeping here. The two
    # eta^2 routes then differ in exactly one thing -- how the ratio is smoothed
    # at gamma-hat -- which is what makes the attribution measurable.
    # estimate_eta_hat_sq now returns a status dict; Stage 2b can fail cleanly.
    _eta = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau)
    eta_project = _eta["eta_hat_sq"] if _eta["ok"] else float("nan")
    r1 = tr._regime_difference(q, X, fit["coef"]) ** 2
    eta_kernel = hansen_kernel_eta2(q, r1, fit["resid"], tau)

    for tag, eta in (("project quadratic eta^2", eta_project),
                     ("Hansen nonpar=2 kernel eta^2", eta_kernel)):
        if not np.isfinite(eta):
            rows.append(_row(f"95% LR interval, split 1 [{tag}]", f"[{T_CI_LO}, {T_CI_HI}]",
                             "not computed", "same grid points", "c", "FINDING",
                             note="eta^2 non-finite"))
            continue
        lr = tr.lr_sequence_and_ci(sse_seq, grid, fit["sse"], n, eta)
        # REPLICATION ONLY. Hansen publishes an INTERVAL, so the comparable
        # object is the hull of the accepted set -- taken here, deliberately and
        # locally, purely to compare like with like against his printed numbers.
        # The analysis pipeline does NOT collapse the set this way; it keeps the
        # components (10_SQ2_threshold.accepted_set_components).
        comps = lr["components_robust"]
        if not comps:
            lo = hi = float("nan")
        else:
            lo, hi = comps[0][0], comps[-1][1]
        lo_l, hi_l = _level_of(q, d["q_level"], lo), _level_of(q, d["q_level"], hi)
        inside = int(((q >= lo) & (q <= hi)).sum())
        ok = (lo_l == T_CI_LO and hi_l == T_CI_HI)
        rows.append(_row(f"95% LR interval, split 1 [{tag}]", f"[{T_CI_LO}, {T_CI_HI}]",
                         f"[{lo_l}, {hi_l}]", "same grid points",
                         "-" if ok else "b", "pass" if ok else "divergence (declared class b)",
                         note=f"eta^2 = {eta!r}"))
        rows.append(_row(f"countries inside CI, split 1 [{tag}]", T_INSIDE_CI, inside,
                         "EXACT", "-" if inside == T_INSIDE_CI else "b",
                         "pass" if inside == T_INSIDE_CI else "divergence (declared class b)"))

    # Hansen's h=0 branch, reported because it is the same LR machinery with the
    # only difference being the scale -- it isolates eta^2 as the sole divergence.
    lr0 = tr.lr_sequence_and_ci(sse_seq, grid, fit["sse"], n, 1.0)
    # Hull, for replication against his printed interval only -- see the note in
    # block_estimation_split1 on why the pipeline itself keeps the components.
    comps0 = lr0["components_homosk"]
    lo0, hi0 = (comps0[0][0], comps0[-1][1]) if comps0 else (float("nan"), float("nan"))
    rows.append(_row("95% LR interval, split 1 [homoskedastic, Hansen h=0 formula]",
                     f"[{T_CI_LO}, {T_CI_HI}] (his h=1 figure)",
                     f"[{_level_of(q, d['q_level'], lo0)}, {_level_of(q, d['q_level'], hi0)}]",
                     "reported", "b", "reported",
                     note="growth.R sets h=1, so this is NOT his published configuration; "
                          "reported because it isolates eta^2 as the only moving part"))
    return rows, tau


def block_blocked(reason: str) -> list[dict[str, Any]]:
    """The literacy targets, recorded in the artefact rather than omitted."""
    out = []
    for name, tgt in (("existence p (split 1, literacy)", T_P_SPLIT1_LITERACY),
                      ("existence p (split 2, literacy)", T_P_SPLIT2_LITERACY),
                      ("gamma-hat, split 2 (literacy)", T_GAMMA_SPLIT2_LIT),
                      ("95% LR interval, split 2 (literacy)", "[19, 57]"),
                      ("countries inside CI, split 2", 19)):
        out.append(_row(name, tgt, "not run", "EXACT / same grid points",
                        "blocked", "BLOCKED", note=reason))
    return out


def run(mode: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    t0 = time.perf_counter()
    n_boot = SMOKE_N_BOOT if mode == "smoke" else FINAL_N_BOOT
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_hansen_validation")
    df = load_reference(BASE_DIR)
    d = hansen_design(df)
    n = len(df)
    print(f"Hansen (2000) Section 5 replication (mode={mode}, n_boot={n_boot}, spec={tr.MODEL_SPECIFICATION})")
    print(f"  sample n = {n}; unique GDP1960 = {len(np.unique(d['q_level']))}; "
          f"grid cap = {tr.GRID_MAX_POINTS} (does not bind)")

    rows: list[dict[str, Any]] = []
    rows += block_existence(tr, d, "split 1, GDP1960", np.arange(n), n_boot, T_P_SPLIT1_OUTPUT)
    est_rows, tau = block_estimation_split1(tr, d)
    rows += est_rows

    # Split 2: growth.R's `indx <- (q > qhat1)` -- strictly above the first threshold.
    sub2 = np.flatnonzero(d["q_model"] > tau)
    print(f"  split-2 subsample: {len(sub2)} countries above gamma-hat "
          f"(Hansen: {T_REGIME_HIGH})")
    rows += block_existence(tr, d, "split 2, output", sub2, n_boot, T_P_SPLIT2_OUTPUT)

    rows.append(_row("LR critical value c(95%)", 7.35, round(tr.LR_CRITICAL_VALUE, 6),
                     "EXACT", "-",
                     "pass" if abs(tr.LR_CRITICAL_VALUE - 7.35) < 5e-3 else "FINDING",
                     note="-2*ln(1-sqrt(0.95)); pinned independently by TestLRCriticalValue"))

    rows += block_blocked(
        "Hansen thresholds on literacy while keeping x = [1, gdp60, iony, pgro, sch]. "
        "This estimator's _null_design is [1, q, X], so the threshold variable is always "
        "a regressor; passing q = lit yields a six-column null model where Hansen has five. "
        "Not reachable through existing parameters -- see the module docstring. "
        "TODO(author decision).")

    frame = pd.DataFrame(rows)
    frame["run_mode"] = mode
    frame["valid_for_inference"] = (mode == "final")
    frame["seeds"] = ",".join(str(s) for s in SEEDS)
    frame["target_provenance"] = "as reported (author-confirmed 2026-07-29); paper not in repo"
    runtime = time.perf_counter() - t0

    manifest = {
        "analysis": "Hansen (2000) Section 5 replication of the SQ2 threshold estimator",
        "script": "sq2_validate_hansen.py",
        "config": {"mode": mode, "n_boot": n_boot, "spec": tr.MODEL_SPECIFICATION, "seeds": list(SEEDS),
                   "test_trim": TEST_TRIM, "estimation_trim": EST_TRIM,
                   "min_regime_frac": _min_regime_frac(n, d["X"].shape[1])},
        # Both inputs are hashed, not just the raw file. The reference CSV
        # carries the published targets this replication is validated
        # against, so a silent edit to it would move the pass/fail line
        # while the manifest still claimed the same run.
        "inputs": {"reference_csv": REF_CSV.replace(os.sep, "/"),
                   "reference_csv_sha256": core_io.sha256_file(
                       os.path.join(BASE_DIR, REF_CSV)),
                   "raw": RAW_PATH.replace(os.sep, "/"),
                   "raw_sha256": core_io.sha256_file(os.path.join(BASE_DIR, RAW_PATH))},
        "git": core_io.git_state(BASE_DIR),
        "environment": core_io.environment_info(),
        "runtime_seconds": runtime,
        "note": ("Targets are as reported (author-confirmed); the paper is deliberately not "
                 "held in this repository. Citability is governed by docs/decisions_sq1.md "
                 "D9; the producing environment and git state are recorded in this manifest."),
    }
    return frame, manifest


def main(mode: str = "smoke") -> None:
    frame, manifest = run(mode)
    out_dir = os.path.join(BASE_DIR, OUT_DIR)
    os.makedirs(out_dir, exist_ok=True)
    csv_path = os.path.join(out_dir, OUT_CSV)
    frame.to_csv(csv_path, index=False)
    man_path = os.path.join(out_dir, OUT_MANIFEST)
    with open(man_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)

    print(f"\n{'=' * 100}\nCOMPARISON AGAINST HANSEN (2000) SECTION 5\n{'=' * 100}")
    for _, r in frame.iterrows():
        print(f"  [{r['verdict']:<28}] {r['target']}")
        print(f"      target {r['target_value']}   realised {r['realised']}"
              f"   class {r['attribution']}")
        if r["note"]:
            print(f"      {r['note']}")
    print(f"{'=' * 100}")
    print(f"Saved {OUT_CSV} ({len(frame)} rows) to {os.path.relpath(csv_path, BASE_DIR)}")
    print(f"Saved {OUT_MANIFEST}")
    print(f"Runtime {manifest['runtime_seconds']:.1f}s. "
          f"Environment and git state recorded in the manifest; citability per "
          f"docs/decisions_sq1.md D9 (mode={manifest['config']['mode']}).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Hansen (2000) Section 5 replication.")
    parser.add_argument("--mode", choices=["smoke", "final"], default="smoke")
    args = parser.parse_args()
    main(mode=args.mode)
