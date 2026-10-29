"""Replicate Hansen (2000) Section 5 with the SQ2 threshold estimator.

The script runs Hansen's own Durlauf-Johnson data through
10_SQ2_threshold.py and compares the result with the figures Hansen (2000)
publishes in Section 5 (pp. 587-588). This validates the estimator against
a known external truth, not against a second implementation. The
estimator is not adapted to pass: it is imported through
core_io.load_sibling, and every setting is passed as an argument to a
function that already takes it.

Notes
-----
Run::

    python src/sq2_validate_hansen.py --mode smoke|final
    python src/sq2_validate_hansen.py --emit validation [--n-boot N]

Run after sq2_build_durlauf_johnson.py. The file name has no pipeline digit,
because the script has no place in the data-dependency order and a test
imports it. Only runs from the author's own environment are citable
(docs/decisions_sq1.md, D9); the manifest records who produced the table.

The estimator's null design is [1, q, X], so the threshold variable is
always a regressor; FIAR is both the running variable and the regressor
whose slope H3 is about. Hansen's output threshold is still reachable
exactly: his x = [1, gdp60, iony, pgro, sch] with gdp60 = log(GDP60) and
q = GDP60, so passing q = gdp60 and X = [iony, pgro, sch] gives his x, and
log is monotone, so the partitions, SSE(gamma), LR profile and score
statistic are the same. Only the split label changes, and it maps back by
looking up the observed country. His literacy threshold is not reachable:
he keeps the same x while thresholding on lit, and q = lit would give a
six-column null model where he has five. The literacy targets are
reported as blocked, not approximated.

Trimming follows Hansen per block: growth.R's thr_het call trims the
existence test at 0.15, and thr_est takes no trim, so the estimation grid
is untrimmed. The regime floor is reduced to the rank requirement of the
fully switching design, the weakest constraint under which every split
is estimable.

Inputs:

data/reference/dur_john_python.csv
    Reference file.
hansen/dur_john.dat
    Hansen's replication files.

The reference CSV and its manifest come from sq2_build_durlauf_johnson.py;
hansen/dur_john.dat is checked against that manifest.

Outputs:

output/tables/sq2/diagnostics/hansen_replication/hansen_replication.csv
output/tables/sq2/diagnostics/hansen_replication/hansen_replication.manifest.json
output/tables/sq2/diagnostics/hansen_validation/hansen_validation.csv
output/tables/sq2/diagnostics/hansen_validation/hansen_validation_manifest.json

--emit legacy (the default) writes hansen_replication/; --emit validation
writes hansen_validation/, the same estimation as target / ours / diff /
verdict with tolerances fixed before its first run. Neither opens the
other's file.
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
# Data and output root. It equals BASE_DIR unless FIA_PAIR is set; then
# data/processed, output/tables and output/logs move under the pass tree,
# and BASE_DIR still names the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
REF_CSV = os.path.join("data", "reference", core_io.DUR_JOHN_CSV_FILENAME)
REF_MANIFEST = os.path.join("data", "reference", core_io.DUR_JOHN_MANIFEST_FILENAME)
RAW_PATH = os.path.join("hansen", "dur_john.dat")
OUT_DIR = os.path.join("output", "tables", "sq2", "diagnostics", "hansen_replication")
OUT_CSV = "hansen_replication.csv"
OUT_MANIFEST = "hansen_replication.manifest.json"

# Design, fixed in docs/decisions_sq2.md before the first run.
HANSEN_N: int = 96
TEST_TRIM: float = 0.15        # growth.R's thr_het call
EST_TRIM: float = 0.0          # thr_est takes no trim argument
SEEDS: tuple[int, ...] = (42, 43, 44)
FINAL_N_BOOT: int = 1000
SMOKE_N_BOOT: int = 200

# Published targets as reported and confirmed by the author. The paper is not
# held in this repository, so they are not verified against it here.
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
# THE VALIDATION ARTEFACT
# =============================================================
# A second emitter, not a second estimator: build_validation_table() runs the
# same estimation as main() and reshapes it into target/ours/diff/verdict.
# main()'s path and schema stay as they are.

VALIDATION_OUT_DIR = os.path.join("output", "tables", "sq2", "diagnostics",
                                  "hansen_validation")
VALIDATION_CSV = "hansen_validation.csv"
VALIDATION_MANIFEST = "hansen_validation_manifest.json"

#: Tolerances, fixed by the author before the first run of this emitter.
TOL_EXACT: str = "exact"
TOL_BAND: str = "+-0.02"
EXISTENCE_BAND: float = 0.02

#: Where each target comes from. Only one is in this repository, and every
#: row of the artefact says which.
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
    """Return two standard errors of a Monte-Carlo proportion.

    The band is the attribution boundary declared in docs/decisions_sq2.md,
    not a pass criterion.

    Parameters
    ----------
    p : float
        The proportion.
    n_boot : int
        Number of draws.

    Returns
    -------
    float
        2 sqrt(p (1 - p) / n_boot).
    """
    return 2.0 * float(np.sqrt(max(p * (1.0 - p), 0.0) / n_boot))


def load_reference(base_dir: str) -> pd.DataFrame:
    """Load the rebuilt 96-country sample and check it against the raw file.

    Parameters
    ----------
    base_dir : str
        The repository root.

    Returns
    -------
    pandas.DataFrame
        The reference sample.

    Raises
    ------
    FileNotFoundError
        If the reference CSV is missing.
    ValueError
        If it does not have HANSEN_N rows, or its manifest records a
        different hash of hansen/dur_john.dat than the file on disk.
    """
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
    """Build Hansen's Section-5 variables as growth.R L44-51 constructs them.

    Parameters
    ----------
    df : pandas.DataFrame
        The reference sample from `load_reference`.

    Returns
    -------
    dict
        Keys y, q_model, q_level, lit, X, w (unit weights) and clusters
        (one per row). q_model is log(GDP60), the threshold variable the
        estimator receives; q_level is GDP60 and serves only to map results
        back to Hansen's units.
    """
    return {
        "y": df["diff"].to_numpy(float),
        "q_model": df["gdp60"].to_numpy(float),
        "q_level": df["q"].to_numpy(float),
        "lit": df["lit"].to_numpy(float),
        "X": df[["iony", "pgro", "sch"]].to_numpy(float),
        "w": np.ones(len(df), dtype=float),
        # With one cluster per row, v_g(gamma)*u_g' collapses exactly to
        # v_g(gamma)*v_g(gamma)', his thr_het.R L138 formula.
        "clusters": np.arange(len(df)),
    }


def _min_regime_frac(n: int, n_controls: int) -> float:
    """Return the rank requirement of a fully switching regime as a share.

    Parameters
    ----------
    n : int
        Sample size.
    n_controls : int
        Number of controls.

    Returns
    -------
    float
        (2 + n_controls) / n: one row each for the intercept, the threshold
        variable and every control.
    """
    return (2 + n_controls) / n


def _level_of(q_model: np.ndarray, q_level: np.ndarray, value: float) -> float:
    """Map a grid point in log space back to its GDP1960 level.

    The function looks the observation up rather than exponentiating, so
    the result is the country's published figure, not a float round trip.

    Parameters
    ----------
    q_model : numpy.ndarray
        The threshold variable in log space.
    q_level : numpy.ndarray
        GDP1960 levels, aligned with `q_model`.
    value : float
        The grid point in log space.

    Returns
    -------
    float
        The level; NaN when no observation matches.
    """
    m = np.isclose(q_model, value, rtol=0.0, atol=1e-12)
    return float(q_level[m][0]) if m.any() else float("nan")


# Hansen's kernel block lives only in 10_SQ2_threshold.hansen_kernel_eta_hat_sq(),
# so the module validates the function the analysis runs.


def _row(target: str, target_value: Any, realised: Any, tol_class: str,
         attribution: str, verdict: str, note: str = "", **extra: Any) -> dict[str, Any]:
    """Return one row of the legacy replication table.

    Parameters
    ----------
    target : str
        Name of the target.
    target_value : object
        Hansen's published value.
    realised : object
        The value this run produced.
    tol_class : str
        The tolerance class.
    attribution : str
        Attribution class of a difference ("a", "b", "c", "-", "blocked").
    verdict : str
        The verdict.
    note : str, default ""
        Free-text note.
    **extra
        Further columns.

    Returns
    -------
    dict
        The row.
    """
    return {"target": target, "target_value": target_value, "realised": realised,
            "tolerance_class": tol_class, "attribution": attribution,
            "verdict": verdict, "note": note, **extra}


def block_existence(tr, d: dict[str, np.ndarray], label: str, sub: np.ndarray,
                    n_boot: int, target_p: float) -> list[dict[str, Any]]:
    """Run the existence test on a subsample under every declared seed.

    Parameters
    ----------
    tr : module
        The loaded 10_SQ2_threshold module.
    d : dict
        The arrays of `hansen_design`.
    label : str
        Names the rows.
    sub : numpy.ndarray
        Indices of the subsample.
    n_boot : int
        Bootstrap draws.
    target_p : float
        Hansen's published p.

    Returns
    -------
    list of dict
        The result rows.
    """
    y, q, X = d["y"][sub], d["q_model"][sub], d["X"][sub]
    # Hansen's quantile trim, which produced his published numbers; the
    # project's own grid rule has none (docs/decisions_sq2.md, D-B).
    grid = tr.build_threshold_grid_hansen_trim(q, TEST_TRIM, tr.GRID_MAX_POINTS,
                                              _min_regime_frac(len(y), X.shape[1]))
    rows: list[dict[str, Any]] = []
    # Hansen's heteroskedastic sup-LM (thr_het.R, quick=2) with a
    # per-observation Gaussian multiplier, his own bootstrap unit.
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
    """Compare the deterministic split-1 estimation with Hansen's figures.

    The rows cover gamma-hat, the regime counts, the LR interval and the
    countries inside it.

    Parameters
    ----------
    tr : module
        The loaded 10_SQ2_threshold module.
    d : dict
        The arrays of `hansen_design`.

    Returns
    -------
    rows : list of dict
        The result rows.
    tau : float
        The estimate gamma-hat on the model (log) scale.
    """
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

    # eta^2 two ways: the quadratic route and Hansen's nonpar=2 kernel. r1
    # comes from the estimator's own _regime_difference(), so the two routes
    # differ only in how the ratio is smoothed at gamma-hat. nonpar=1 is
    # passed explicitly because the estimator's default is nonpar=2, which
    # would make both rows the same statistic.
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
        # Replication only: Hansen publishes an interval, so the comparable
        # object is the hull of the accepted set. The analysis keeps the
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

    # Hansen's h=0 branch: the same LR machinery with only the scale changed,
    # which isolates eta^2 as the sole divergence. The hull is again for
    # replication only.
    lr0 = tr.lr_sequence_and_ci(sse_seq, grid, fit["sse"], n, 1.0)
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
    """Return the literacy targets as blocked rows rather than omit them.

    Parameters
    ----------
    reason : str
        The note every row carries.

    Returns
    -------
    list of dict
        The five blocked rows.
    """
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
    """Run the legacy replication without writing anything.

    It covers the existence tests on both splits, the split-1 estimation,
    the LR critical value and the blocked literacy rows.

    Parameters
    ----------
    mode : str
        "smoke" (SMOKE_N_BOOT draws) or "final" (FINAL_N_BOOT draws).

    Returns
    -------
    frame : pandas.DataFrame
        The comparison table.
    manifest : dict
        The manifest.
    """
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
        "Not reachable through existing parameters -- see the module docstring; "
        "not approximated.")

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
        # Both inputs are hashed: an edit to the reference CSV would otherwise
        # change the results while the manifest claimed the same run.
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
    """Return one row of the validation artefact, in fixed column order.

    Parameters
    ----------
    target : str
        Name of the target.
    target_value : object
        Hansen's published value.
    ours : object
        The value this run produced.
    diff : object
        The difference ours minus target, or NA.
    tolerance : str
        The tolerance applied.
    verdict : str
        The verdict.
    eta_variant : str
        The eta^2 route, or "(none)".
    provenance : str
        Where the target comes from.
    note : str, default ""
        Free-text note.

    Returns
    -------
    dict
        The row.
    """
    return {"target": target, "target_value": target_value, "ours": ours,
            "diff": diff, "tolerance": tolerance, "verdict": verdict,
            "eta_variant": eta_variant, "target_provenance": provenance,
            "note": note}


def _verdict_exact(ours: Any, target: Any) -> str:
    """Return "pass" if the values are equal, else "FINDING".

    Parameters
    ----------
    ours : object
        The value this run produced.
    target : object
        Hansen's published value.

    Returns
    -------
    str
        The verdict.
    """
    return "pass" if ours == target else "FINDING"


def build_validation_table(tr, d: dict[str, np.ndarray], n_boot: int,
                           seeds: tuple[int, ...] = SEEDS) -> pd.DataFrame:
    """Build the Section-5 comparison as target / ours / diff / verdict.

    The threshold, grid and fit are computed once, so the two eta-variant
    blocks differ only in how the nuisance scale is smoothed at gamma_hat,
    which makes a divergence attributable. Targets that do not depend on
    the variant appear once, with eta_variant "(none)", so no tally counts
    them twice.

    Parameters
    ----------
    tr : module
        The loaded 10_SQ2_threshold module.
    d : dict
        The arrays of `hansen_design`.
    n_boot : int
        Bootstrap draws of each existence test.
    seeds : tuple of int, default SEEDS
        Seeds of the existence tests.

    Returns
    -------
    pandas.DataFrame
        One row per (target, eta-variant), with n_boot, seeds and n_sample.
    """
    y, q, X = d["y"], d["q_model"], d["X"]
    n = len(y)
    rows: list[dict[str, Any]] = []

    # Estimation, as in block_estimation_split1.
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

    # The two eta-variants, from the same fit.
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
        # Replication only: the hull of the accepted set, as in
        # block_estimation_split1.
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

    # The declared divergence is read off the run, not assumed. If one variant
    # hits an LR target exactly, the other's miss is a declared divergence
    # (the smoothing of the nuisance scale); if neither does, both stay
    # FINDING.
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

    # Existence, both splits, every declared seed.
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
        # Two Monte-Carlo standard errors at the target p, on every row so a
        # near-miss can be read against the bootstrap noise. Context only: the
        # verdict uses the +-0.02 band.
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
                # No band was fixed for this target, so a miss is reported,
                # not failed.
                verdict = "outside band (band not author-fixed)"
            rows.append(_vrow(
                "existence p (%s), seed %d" % (label, seed), target_p, round(p, 6),
                round(p - target_p, 6), tol, verdict, "(none)", PROV_AUTHOR,
                note="B=%d, trim=%.2f, %d grid points; +-2 MC s.e. at the target "
                     "= +-%.4f" % (n_boot, TEST_TRIM, len(gsub), mc)))

    # The literacy blocks, recorded rather than omitted.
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
    """Build the validation table and write it with its manifest.

    The function writes only under VALIDATION_OUT_DIR and does not open
    the legacy artefact.

    Parameters
    ----------
    n_boot : int or None, optional
        Bootstrap draws; FINAL_N_BOOT when None.
    seeds : tuple of int, default SEEDS
        Seeds of the existence tests.

    Returns
    -------
    frame : pandas.DataFrame
        The validation table.
    csv_path : str
        Path of the written CSV.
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
    """Write the validation artefact and print the table and verdict counts.

    Parameters
    ----------
    n_boot : int or None, optional
        Bootstrap draws; FINAL_N_BOOT when None.
    """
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
    """Write the legacy replication table and manifest and print them.

    Parameters
    ----------
    mode : str, default "smoke"
        "smoke" or "final".
    """
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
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
    # --emit is the only switch between the two emitters.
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
