"""sq2_validate_hansen.py - replicate Hansen (2000) Section 5 with THIS estimator

PURPOSE   Runs Hansen's own Durlauf-Johnson data through 10_SQ2_threshold.py
          and compares against the results Hansen (2000) publishes in Section 5
          (pp. 587-588): validation against a KNOWN EXTERNAL TRUTH, not against
          a second implementation of the same idea. The production estimator is
          NOT adapted to pass: it is imported through core_io.load_sibling and
          nothing in it is copied, wrapped or overridden; every setting below is
          passed as an ARGUMENT to functions that already take it.
INPUTS    data/reference/dur_john_python.csv  <- reference
          hansen/dur_john.dat  <- Hansen's files
            dur_john_python.csv and its manifest come from sq2_build_durlauf_johnson.py;
            hansen/dur_john.dat is checked against that manifest
OUTPUTS   output/tables/sq2/diagnostics/hansen_replication/hansen_replication.csv
          output/tables/sq2/diagnostics/hansen_replication/hansen_replication.manifest.json
          output/tables/sq2/diagnostics/hansen_validation/hansen_validation.csv
          output/tables/sq2/diagnostics/hansen_validation/hansen_validation_manifest.json
            --emit legacy (the default, unchanged since 2026-07-29) writes hansen_replication/;
            --emit validation (2026-08-24) writes hansen_validation/: the SAME estimation reshaped
            into target / ours / diff / verdict with tolerances fixed before its first run. Neither
            emitter opens the other's file. hansen_replication.manifest.json is the legacy format
            (no /outputs; its table is listed from EXTRA_OUTPUTS)
RUN       python src/sq2_validate_hansen.py --mode smoke        (legacy, n_boot=200)
          python src/sq2_validate_hansen.py --mode final        (legacy, n_boot=1000)
          python src/sq2_validate_hansen.py --emit validation   (the validation artefact)
CONTENTS  (design, targets, constants)              REF_CSV
          THE VALIDATION ARTEFACT (2026-08-24)      VALIDATION_OUT_DIR
          THE VALIDATION EMITTER                    _vrow
CONTRACT  NO PIPELINE DIGIT in the filename, deliberately: no position in the
          data-dependency order (it reads data/reference/ and hansen/), and a
          digit prefix would force an importlib shim in the test that imports
          it. Citability follows docs/decisions_sq1.md D9: only runs from the
          author's own environment are citable; the manifest records who
          produced this table. What this can and cannot validate follows.
REGISTER  D9 (decisions_sq1); Rule 3 of the governing brief; 2026-07-29;
          2026-08-24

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
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Any

import numpy as np
import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import core_io  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
REF_CSV = os.path.join("data", "reference", core_io.DUR_JOHN_CSV_FILENAME)
REF_MANIFEST = os.path.join("data", "reference", core_io.DUR_JOHN_MANIFEST_FILENAME)
RAW_PATH = os.path.join("hansen", "dur_john.dat")
OUT_DIR = os.path.join("output", "tables", "sq2", "diagnostics", "hansen_replication")
OUT_CSV = "hansen_replication.csv"
OUT_MANIFEST = "hansen_replication.manifest.json"

# --- design, fixed in docs/decisions_sq2.md before this ran -------------------
HANSEN_N: int = 96
TEST_TRIM: float = 0.15        # growth.R's thr_het call
EST_TRIM: float = 0.0          # thr_est takes no trim argument
SEEDS: tuple[int, ...] = (42, 43, 44)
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

# =============================================================
# THE VALIDATION ARTEFACT (author decision, 2026-08-24)
# =============================================================
# A SECOND EMITTER, NOT A SECOND RUN. build_validation_table() below reads the
# same estimator through the same blocks main() uses and reshapes the result into
# the target/ours/diff/verdict form the validation brief asks for. main()'s own
# path and schema are UNTOUCHED, so
# output/tables/sq2/diagnostics/hansen_replication/hansen_replication.csv
# keeps its bytes and its readers.

VALIDATION_OUT_DIR = os.path.join("output", "tables", "sq2", "diagnostics",
                                  "hansen_validation")
VALIDATION_CSV = "hansen_validation.csv"
VALIDATION_MANIFEST = "hansen_validation_manifest.json"

#: Tolerances, fixed by the author on 2026-08-24 BEFORE any run of this emitter.
TOL_EXACT: str = "exact"
TOL_BAND: str = "+-0.02"
EXISTENCE_BAND: float = 0.02

#: Where each target comes from. ONE of them is in this repository; the rest are
#: not, and the artefact has to say so on every row rather than in a docstring.
PROV_IN_REPO: str = (
    "in-repo: hansen/growth.R prints 'Sub-Sample, Incomes over 863'")
PROV_AUTHOR: str = (
    "author-confirmed 2026-07-29, to be page-verified against Hansen (2000) "
    "Section 5 by the author before thesis citation")

VALIDATION_HEADER_COMMENT: str = (
    "# hansen_validation.csv - Hansen (2000) Section 5 replication of the SQ2\n"
    "# threshold estimator, one row per (target, eta-variant).\n"
    "#\n"
    "# WHAT THIS VALIDATES. The production estimator in 10_SQ2_threshold.py is run\n"
    "# on Hansen's own Durlauf-Johnson sample (n = 96) and compared with the\n"
    "# figures he publishes. Nothing in the estimator is adapted to pass: every\n"
    "# setting is passed as an argument to a function that already takes it.\n"
    "#\n"
    "# TARGET PROVENANCE. Exactly ONE target is verifiable inside this repository\n"
    "# -- gamma_hat = 863, which hansen/growth.R prints in its own console banner.\n"
    "# The other four (18/78, [594, 1794], 40 countries inside, existence\n"
    "# p = 0.088) are recorded as author-confirmed on 2026-07-29 and are TO BE\n"
    "# PAGE-VERIFIED against Hansen (2000) Section 5 by the author before any\n"
    "# thesis citation. The paper is deliberately not held in this repository.\n"
    "# The per-row target_provenance column says which is which.\n"
    "#\n"
    "# THE TWO ETA-VARIANT ROWS ARE THE POINT, NOT A REDUNDANCY. Hansen's\n"
    "# heteroskedastic LR interval needs a nuisance scale eta^2, and thr_est.R\n"
    "# publishes two ways to get one: nonpar=1 (quadratic regression) and nonpar=2\n"
    "# (Epanechnikov kernel with his plug-in bandwidth, the value his distributed\n"
    "# code ships as its default). Both are computed here from the SAME fit, so\n"
    "# the eta^2 route is the only thing that differs between the two blocks.\n"
    "# gamma_hat and the regime split do not depend on eta^2 at all and are\n"
    "# reported once, with eta_variant = '(none)'.\n"
    "#\n"
    "# RESIDUAL SOURCE. Hansen's kernel takes ej <- rbind(e1, e2), the two\n"
    "# per-regime residuals stacked, which lines up with x and q only because\n"
    "# thr_est.R sorts the whole dataset by q first. This implementation pairs each\n"
    "# observation with its own residual, which is that same object without\n"
    "# depending on the caller having sorted anything.\n"
    "#\n"
    "# TOLERANCES, fixed by the author 2026-08-24 before this emitter was run:\n"
    "#   gamma_hat, regime split, LR interval endpoints, countries inside  EXACT\n"
    "#   existence p                                                      +-0.02\n"
    "# The existence band was fixed for the split-1 target (0.088). The split-2\n"
    "# rows (0.152) are reported under the same band by analogy; that band was NOT\n"
    "# separately author-fixed, and the tolerance column says so.\n"
    "#\n"
    "# BLOCKED ROWS. Hansen's literacy thresholds keep x = [1, gdp60, iony, pgro,\n"
    "# sch] while thresholding on lit. This estimator's null design is [1, q, X],\n"
    "# so the threshold variable is always a regressor and q = lit would give a\n"
    "# six-column null model where Hansen has five -- a different model, not his.\n"
    "# Those targets are recorded as 'blocked' rather than approximated or omitted.\n"
    "#\n"
    "# VERDICTS. pass = within the tolerance; divergence (declared) = a difference\n"
    "# with a declared cause (the eta^2 route, class b); outside band (band not\n"
    "# author-fixed) = beyond the +-0.02 band applied to split 2 by analogy only;\n"
    "# FINDING = a difference without a declared cause; blocked = not computable\n"
    "# for the model reason under BLOCKED ROWS (its tolerance is left empty).\n")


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

    *df* is the reference data (load_reference). Returns {y, q_model, q_level,
    lit, X, w, clusters}: unit weights and one cluster per row.
    """
    return {
        "y": df["diff"].to_numpy(float),
        "q_model": df["gdp60"].to_numpy(float),
        "q_level": df["q"].to_numpy(float),
        "lit": df["lit"].to_numpy(float),
        "X": df[["iony", "pgro", "sch"]].to_numpy(float),
        "w": np.ones(len(df), dtype=float),
        # One cluster per row. With per-observation units v_g(gamma)*u_g'
        # collapses to v_g(gamma)*v_g(gamma)', which IS his thr_het.R L138
        # formula - see the Stage-1 note "WHY THE CLUSTER GENERALISATION IS
        # GONE" in 10_SQ2_threshold.py. Nothing approximate about the reduction.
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


# Hansen's kernel block lives in 10_SQ2_threshold.hansen_kernel_eta_hat_sq(),
# one copy: this module validates the SAME function the analysis runs, which is
# what a replication is for. See tr.hansen_kernel_eta_hat_sq for the
# line-by-line R correspondence.


def _row(target: str, target_value: Any, realised: Any, tol_class: str,
         attribution: str, verdict: str, note: str = "", **extra: Any) -> dict[str, Any]:
    return {"target": target, "target_value": target_value, "realised": realised,
            "tolerance_class": tol_class, "attribution": attribution,
            "verdict": verdict, "note": note, **extra}


def block_existence(tr, d: dict[str, np.ndarray], label: str, sub: np.ndarray,
                    n_boot: int, target_p: float) -> list[dict[str, Any]]:
    """Existence test on `sub`, under every declared seed. Hansen's thr_het trim.

    *tr* is the loaded 10_SQ2_threshold module, *d* hansen_design's arrays,
    *label* names the rows, *sub* indexes the sample, *n_boot* the draws and
    *target_p* Hansen's published p. Returns the result rows."""
    y, q, X = d["y"][sub], d["q_model"][sub], d["X"][sub]
    # HIS rule, named explicitly (D-B, 2026-08-20): this block reproduces
    # Hansen's PUBLISHED numbers, which came from his quantile trim. The
    # project's own grid rule no longer has one, and using it here would be
    # replicating something Hansen did not run.
    grid = tr.build_threshold_grid_hansen_trim(q, TEST_TRIM, tr.GRID_MAX_POINTS,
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
    """gamma-hat, regime counts, LR interval, countries inside. Deterministic.

    *tr* is the loaded 10_SQ2_threshold module, *d* hansen_design's arrays.
    Returns (rows, gamma-hat on the model scale)."""
    y, q, X = d["y"], d["q_model"], d["X"]
    n = len(y)
    # thr_est.R takes no trim argument; EST_TRIM = 0.0 expresses that through
    # the same named function, so both replication blocks read alike.
    grid = tr.build_threshold_grid_hansen_trim(q, EST_TRIM, tr.GRID_MAX_POINTS,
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
    # EXPLICIT nonpar=1: this row is the QUADRATIC contrast to Hansen's kernel.
    # Since 2026-08-10 the estimator's DEFAULT is nonpar=2, so omitting the
    # argument here would silently make both rows the same statistic and the
    # declared divergence would vanish for the wrong reason.
    _eta = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                  nonpar=tr.ETA_NONPAR_QUADRATIC)
    eta_project = _eta["eta_hat_sq"] if _eta["ok"] else float("nan")
    r1 = tr._regime_difference(q, X, fit["coef"]) ** 2
    _eta_k = tr.hansen_kernel_eta_hat_sq(q, r1, fit["resid"], tau)
    eta_kernel = _eta_k["eta_hat_sq"] if _eta_k["ok"] else float("nan")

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
    """The literacy targets, recorded in the artefact rather than omitted.

    *reason* is the note every row carries. Returns the five BLOCKED rows."""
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
    """The legacy replication: existence tests on both splits, the split-1
    estimation, the LR critical value and the blocked literacy rows.

    *mode* is "smoke" or "final" (SMOKE_N_BOOT / FINAL_N_BOOT draws). Returns
    (the comparison frame, the manifest dict); writes nothing."""
    t0 = time.perf_counter()
    n_boot = SMOKE_N_BOOT if mode == "smoke" else FINAL_N_BOOT
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_hansen_validation")
    df = load_reference(BASE_DIR)
    d = hansen_design(df)
    n = len(df)
    print(f"Hansen (2000) Section 5 replication (mode={mode}, n_boot={n_boot}, "
          f"spec={tr.MODEL_SPECIFICATION})")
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
        "config": {"mode": mode, "n_boot": n_boot, "spec": tr.MODEL_SPECIFICATION,
                   "seeds": list(SEEDS),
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


# =============================================================
# THE VALIDATION EMITTER
# =============================================================

def _vrow(target: str, target_value: Any, ours: Any, diff: Any, tolerance: str,
          verdict: str, eta_variant: str, provenance: str,
          note: str = "") -> dict[str, Any]:
    """One row of the validation artefact. Column order is fixed here."""
    return {"target": target, "target_value": target_value, "ours": ours,
            "diff": diff, "tolerance": tolerance, "verdict": verdict,
            "eta_variant": eta_variant, "target_provenance": provenance,
            "note": note}


def _verdict_exact(ours: Any, target: Any) -> str:
    return "pass" if ours == target else "FINDING"


def build_validation_table(tr, d: dict[str, np.ndarray], n_boot: int,
                           seeds: tuple[int, ...] = SEEDS) -> pd.DataFrame:
    """The Hansen Section-5 comparison, as target / ours / diff / verdict.

    ONE estimation, TWO eta-variants. The threshold, the grid and the fit are
    computed once and shared, so the two variant blocks differ in exactly one
    thing -- how the nuisance scale is smoothed at gamma_hat. That is what makes
    the divergence attributable rather than merely observed.

    Variant-independent targets (gamma_hat, the regime split, the LR critical
    value, the existence p-values) are emitted ONCE with eta_variant '(none)'.
    Emitting them twice would double-count them in any pass/fail tally.

    *tr* is the loaded 10_SQ2_threshold module, *d* hansen_design's arrays,
    *n_boot* the draws and *seeds* the seeds (default SEEDS).
    """
    y, q, X = d["y"], d["q_model"], d["X"]
    n = len(y)
    rows: list[dict[str, Any]] = []

    # --- estimation, exactly as block_estimation_split1 does it --------------
    grid = tr.build_threshold_grid_hansen_trim(
        q, EST_TRIM, tr.GRID_MAX_POINTS, _min_regime_frac(n, X.shape[1]))
    tau, sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
    tau_level = _level_of(q, d["q_level"], tau)
    below = q <= tau
    n_low, n_high = int(below.sum()), int((~below).sum())

    rows.append(_vrow(
        "gamma_hat, split 1 (GDP1960 level)", T_GAMMA_SPLIT1, tau_level,
        tau_level - T_GAMMA_SPLIT1, TOL_EXACT,
        _verdict_exact(tau_level, T_GAMMA_SPLIT1), "(none)", PROV_IN_REPO,
        note=("grid point in log space = %r, mapped back by looking the country "
              "up rather than exponentiating" % tau))
    )
    rows.append(_vrow(
        "regime count below gamma_hat", T_REGIME_LOW, n_low,
        n_low - T_REGIME_LOW, TOL_EXACT, _verdict_exact(n_low, T_REGIME_LOW),
        "(none)", PROV_AUTHOR))
    rows.append(_vrow(
        "regime count above gamma_hat", T_REGIME_HIGH, n_high,
        n_high - T_REGIME_HIGH, TOL_EXACT, _verdict_exact(n_high, T_REGIME_HIGH),
        "(none)", PROV_AUTHOR,
        note="also the split-2 subsample size (growth.R: indx <- q > qhat1)"))

    # --- the two eta-variants, from the SAME fit -----------------------------
    r1 = tr._regime_difference(q, X, fit["coef"]) ** 2
    _eq = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                 nonpar=tr.ETA_NONPAR_QUADRATIC)
    _ek = tr.hansen_kernel_eta_hat_sq(q, r1, fit["resid"], tau)
    variants = (
        ("quadratic (nonpar=1)", _eq["eta_hat_sq"] if _eq["ok"] else float("nan")),
        ("kernel (nonpar=2)", _ek["eta_hat_sq"] if _ek["ok"] else float("nan")),
    )

    for tag, eta in variants:
        if not np.isfinite(eta):
            for name, tgt in (("95% LR interval low, split 1", T_CI_LO),
                              ("95% LR interval high, split 1", T_CI_HI),
                              ("countries inside 95% LR interval", T_INSIDE_CI)):
                rows.append(_vrow(name, tgt, "not computed", pd.NA, TOL_EXACT,
                                  "FINDING", tag, PROV_AUTHOR,
                                  note="eta^2 non-finite"))
            continue
        lr = tr.lr_sequence_and_ci(sse_seq, grid, fit["sse"], n, eta)
        # REPLICATION ONLY: Hansen publishes an INTERVAL, so the comparable
        # object is the hull of the accepted set. The analysis pipeline does NOT
        # collapse the set this way -- it keeps the components.
        comps = lr["components_robust"]
        lo, hi = (comps[0][0], comps[-1][1]) if comps else (float("nan"), float("nan"))
        lo_l = _level_of(q, d["q_level"], lo)
        hi_l = _level_of(q, d["q_level"], hi)
        inside = int(((q >= lo) & (q <= hi)).sum())
        note = "eta^2 = %r; accepted-set hull over %d components" % (eta, len(comps))
        rows.append(_vrow("95% LR interval low, split 1", T_CI_LO, lo_l,
                          lo_l - T_CI_LO, TOL_EXACT, _verdict_exact(lo_l, T_CI_LO),
                          tag, PROV_AUTHOR, note=note))
        rows.append(_vrow("95% LR interval high, split 1", T_CI_HI, hi_l,
                          hi_l - T_CI_HI, TOL_EXACT, _verdict_exact(hi_l, T_CI_HI),
                          tag, PROV_AUTHOR, note=note))
        rows.append(_vrow("countries inside 95% LR interval", T_INSIDE_CI, inside,
                          inside - T_INSIDE_CI, TOL_EXACT,
                          _verdict_exact(inside, T_INSIDE_CI), tag, PROV_AUTHOR))

    # --- DECLARED DIVERGENCE, DECIDED BY THE DATA, NOT HARD-CODED ------------
    # The brief fixes the LR targets as "exact for whichever eta-variant
    # reproduces them, the other reported as the documented divergence". Which
    # variant that is must therefore be READ OFF the run, never assumed: if one
    # variant hits a target exactly, the other's miss is a declared divergence
    # (kernel vs quadratic smoothing of the nuisance scale at gamma_hat); if
    # NEITHER hits it, both stay FINDING and the stop condition has fired.
    variant_targets = ("95% LR interval low, split 1",
                       "95% LR interval high, split 1",
                       "countries inside 95% LR interval")
    for name in variant_targets:
        same = [r for r in rows if r["target"] == name]
        if any(r["verdict"] == "pass" for r in same):
            for r in same:
                if r["verdict"] == "FINDING":
                    r["verdict"] = "divergence (declared)"
                    r["note"] = (r["note"] + "; declared divergence -- the other "
                                 "eta-variant reproduces this target exactly, so "
                                 "the nuisance-scale route is the only moving part")

    rows.append(_vrow("LR critical value c(95%)", 7.35,
                      round(float(tr.LR_CRITICAL_VALUE), 6),
                      round(float(tr.LR_CRITICAL_VALUE) - 7.35, 6), "+-0.005",
                      "pass" if abs(tr.LR_CRITICAL_VALUE - 7.35) < 5e-3 else "FINDING",
                      "(none)", PROV_AUTHOR,
                      note="-2*ln(1-sqrt(0.95)); Hansen Table I"))

    # --- existence, both splits, every declared seed -------------------------
    grid_test = tr.build_threshold_grid_hansen_trim(
        q, TEST_TRIM, tr.GRID_MAX_POINTS, _min_regime_frac(n, X.shape[1]))
    sub2 = np.flatnonzero(q > tau)
    blocks = (
        ("split 1, output", np.arange(n), T_P_SPLIT1_OUTPUT, grid_test, True),
        ("split 2, output", sub2, T_P_SPLIT2_OUTPUT, None, False),
    )
    for label, sub, target_p, pre_grid, band_is_fixed in blocks:
        gsub = pre_grid if pre_grid is not None else tr.build_threshold_grid_hansen_trim(
            q[sub], TEST_TRIM, tr.GRID_MAX_POINTS,
            _min_regime_frac(len(sub), X.shape[1]))
        # +-2 Monte-Carlo standard errors of a proportion at the TARGET p. Carried
        # on every row so a near-miss can be read against the noise of the
        # bootstrap that produced it rather than against the band alone. This is
        # context, NOT a second tolerance: the pass/fail column uses +-0.02 only.
        mc = _mc_band(target_p, n_boot)
        tol = TOL_BAND if band_is_fixed else (
            TOL_BAND + " (by analogy; NOT author-fixed for this target)")
        for seed in seeds:
            p = float(tr.existence_test(y[sub], q[sub], X[sub], gsub,
                                        n_boot, seed)["existence_p"])
            within = abs(p - target_p) <= EXISTENCE_BAND
            if within:
                verdict = "pass"
            elif band_is_fixed:
                verdict = "FINDING"
            else:
                # The band was never fixed for this target, so a miss here is
                # REPORTED, not a failure against a declared tolerance.
                verdict = "outside band (band not author-fixed)"
            rows.append(_vrow(
                "existence p (%s), seed %d" % (label, seed), target_p, round(p, 6),
                round(p - target_p, 6), tol, verdict, "(none)", PROV_AUTHOR,
                note="B=%d, trim=%.2f, %d grid points; +-2 MC s.e. at the target "
                     "= +-%.4f" % (n_boot, TEST_TRIM, len(gsub), mc)))

    # --- the literacy blocks, recorded rather than omitted -------------------
    blocked = ("Hansen thresholds on literacy while keeping x = [1, gdp60, iony, "
               "pgro, sch]. This estimator's null design is [1, q, X], so q = lit "
               "would give a six-column null model where Hansen has five. Not "
               "reachable through existing parameters; not approximated.")
    for name, tgt in (("existence p (split 1, literacy)", T_P_SPLIT1_LITERACY),
                      ("existence p (split 2, literacy)", T_P_SPLIT2_LITERACY),
                      ("gamma_hat, split 2 (literacy)", T_GAMMA_SPLIT2_LIT),
                      ("95% LR interval, split 2 (literacy)", "[19, 57]"),
                      ("countries inside CI, split 2 (literacy)", 19)):
        rows.append(_vrow(name, tgt, "not run", pd.NA, "", "blocked",
                          "(none)", PROV_AUTHOR, note=blocked))

    frame = pd.DataFrame(rows)
    frame["n_boot"] = n_boot
    frame["seeds"] = ",".join(str(s) for s in seeds)
    frame["n_sample"] = n
    return frame


def run_validation_artefact(n_boot: int | None = None,
                            seeds: tuple[int, ...] = SEEDS) -> tuple[pd.DataFrame, str]:
    """Thin runner: build the table, write it and its core_io.stage_manifest.

    Writes ONLY under output/tables/sq2/diagnostics/hansen_validation/. main()'s
    legacy artefact is not opened, let alone rewritten.

    *n_boot* is the draws (None: FINAL_N_BOOT), *seeds* the seeds. Returns
    (the table, the CSV path).
    """
    t0 = time.perf_counter()
    n_boot = FINAL_N_BOOT if n_boot is None else int(n_boot)
    tr = core_io.load_sibling("10_SQ2_threshold.py",
                              "_sq2_threshold_for_hansen_validation_artefact")
    df = load_reference(BASE_DIR)
    d = hansen_design(df)
    frame = build_validation_table(tr, d, n_boot, seeds)

    out_dir = os.path.join(RUN_ROOT, VALIDATION_OUT_DIR)
    os.makedirs(out_dir, exist_ok=True)
    csv_path = os.path.join(out_dir, VALIDATION_CSV)
    with open(csv_path, "w", encoding="utf-8", newline="") as fh:
        fh.write(VALIDATION_HEADER_COMMENT)
        frame.to_csv(fh, index=False, lineterminator="\n")

    ref_csv = os.path.join(BASE_DIR, REF_CSV)
    raw = os.path.join(BASE_DIR, RAW_PATH)
    counts = frame["verdict"].value_counts().to_dict()
    manifest = core_io.stage_manifest(
        analysis=("Hansen (2000) Section 5 validation of the SQ2 threshold "
                  "estimator, per eta-variant, against fixed tolerances"),
        script="sq2_validate_hansen.py",
        base_dir=BASE_DIR,
        input_paths=[p for p in (ref_csv, raw) if os.path.exists(p)],
        outputs=[core_io.project_relative(csv_path, BASE_DIR)],
        runtime_seconds=time.perf_counter() - t0,
        git=core_io.git_state(BASE_DIR),
        seed=seeds[0],
        extra={
            "role": ("validates the production estimator against a KNOWN EXTERNAL "
                     "truth (Hansen's published Section-5 figures) rather than "
                     "against a second implementation; changes no analysis result"),
            "n_sample": int(len(df)),
            "n_boot": n_boot,
            "seeds": list(seeds),
            "test_trim": TEST_TRIM,
            "estimation_trim": EST_TRIM,
            "tolerances": {"exact_targets": TOL_EXACT,
                           "existence_p": TOL_BAND,
                           "fixed_by": "author, 2026-08-24, before this emitter ran"},
            "eta_variants": ["quadratic (nonpar=1)", "kernel (nonpar=2)"],
            "target_provenance": {
                "gamma_hat_863": PROV_IN_REPO,
                "all_other_targets": PROV_AUTHOR},
            "verdict_counts": {str(k): int(v) for k, v in counts.items()},
            "legacy_artefact_untouched":
                "output/tables/sq2/diagnostics/hansen_replication/hansen_replication.csv",
        },
    )
    core_io.write_manifest(os.path.join(out_dir, VALIDATION_MANIFEST), manifest,
                           BASE_DIR)
    return frame, csv_path


def main_validation(n_boot: int | None = None) -> None:
    """CLI entry for the validation artefact.

    *n_boot* is the draws (None: FINAL_N_BOOT). Prints the table and the
    verdict counts; returns nothing."""
    frame, csv_path = run_validation_artefact(n_boot)
    print("=" * 104)
    print("HANSEN (2000) SECTION 5 VALIDATION")
    print("=" * 104)
    print("  %-38s%-22s%12s%12s%10s  %s"
          % ("target", "eta variant", "target", "ours", "diff", "verdict"))
    print("  " + "-" * 100)
    for _, r in frame.iterrows():
        d = r["diff"]
        d_s = "-" if pd.isna(d) else ("%+.4g" % d if isinstance(d, (int, float)) else str(d))
        print("  %-38s%-22s%12s%12s%10s  %s"
              % (str(r["target"])[:37], str(r["eta_variant"])[:21],
                 str(r["target_value"])[:11], str(r["ours"])[:11], d_s,
                 r["verdict"]))
    print("  " + "-" * 100)
    counts = frame["verdict"].value_counts().to_dict()
    print("  " + ", ".join("%s: %d" % (k, v) for k, v in sorted(counts.items())))
    print("\nSaved %s (%d rows) and %s"
          % (VALIDATION_CSV, len(frame), VALIDATION_MANIFEST))
    print("Legacy artefact output/tables/sq2/diagnostics/hansen_replication/hansen_replication.csv "
          "NOT touched.")


def main(mode: str = "smoke") -> None:
    """Entry point: the legacy replication artefact.

    *mode* is "smoke" or "final". Runs run(), writes hansen_replication.csv and
    its manifest under output/tables/sq2/diagnostics/hansen_replication/ and
    prints the comparison. Returns nothing."""
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    frame, manifest = run(mode)
    out_dir = os.path.join(RUN_ROOT, OUT_DIR)
    os.makedirs(out_dir, exist_ok=True)
    csv_path = os.path.join(out_dir, OUT_CSV)
    frame.to_csv(csv_path, index=False, lineterminator="\n")
    man_path = os.path.join(out_dir, OUT_MANIFEST)
    with open(man_path, "w", encoding="utf-8", newline="\n") as fh:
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
    # TWO EMITTERS, ONE REPLICATION. --emit legacy keeps the 2026-07-29 artefact
    # and its schema exactly as they were; --emit validation writes the
    # target/ours/diff/verdict table under output/tables/sq2/diagnostics/. Neither
    # touches the other's file, and --emit is the ONLY switch between them.
    parser.add_argument("--emit", choices=["legacy", "validation"],
                        default="legacy",
                        help="legacy: "
                             "output/tables/sq2/diagnostics/hansen_replication/"
                             "hansen_replication.csv "
                             "(unchanged); validation: the tolerance-checked "
                             "validation artefact under output/tables/sq2/diagnostics/")
    parser.add_argument("--n-boot", type=int, default=None,
                        help="validation emitter only (default FINAL_N_BOOT)")
    args = parser.parse_args()
    if args.emit == "validation":
        main_validation(n_boot=args.n_boot)
    else:
        main(mode=args.mode)
