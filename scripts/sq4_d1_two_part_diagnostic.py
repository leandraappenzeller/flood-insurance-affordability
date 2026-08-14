"""
SQ4_D1_TWO_PART_DIAGNOSTIC.PY
=============================
**TWO-PART D1 — AUTHOR-APPROVED ARCHITECTURE.**
**WITHIN-PART MODEL FAMILY STILL UNDER DIAGNOSTIC REVIEW.**

The author has decided that SQ4 decision D1 uses a TWO-PART architecture for
tract-total observed NFIP coverage:

    PART 1  extensive margin
            Does an eligible tract have ANY observed NFIP coverage?

    PART 2  positive / coverage-amount margin
            Conditional on positive observed coverage, how much total NFIP
            coverage is observed in the tract?

recombining as

    E[Y | X]  =  Pr(Y > 0 | X)  x  E[Y | Y > 0, X].

This script implements that architecture FOR REVIEW and runs the within-part
diagnostics. It does NOT select the final within-part estimators.

WHY TWO PARTS, AND WHY NOT TOBIT
--------------------------------
Motivated by Jeremy Arkes, Regression Analysis, in the discussion of zero/limited
outcomes: when a regressor may affect both (1) the probability an outcome is
positive and (2) the amount conditional on being positive, estimating those two
quantities separately is a common and more transparent approach.
    SOURCE DETAIL INCOMPLETE - exact edition/year to be completed by the author.

TOBIT IS DELIBERATELY NOT USED. A tract with total_coverage == 0 has no observed
NFIP policy. That is a substantively observed market state, not a latent negative
coverage amount censored at zero, and the Tobit latent-variable interpretation
does not apply here.

The architecture is also NOT described as "correcting zero inflation". It
decomposes the community-level coverage outcome into observed NFIP market
presence and the amount of coverage conditional on positive observed coverage.

WHAT IT CHANGES
---------------
Nothing in the pipeline. It writes DIAGNOSTIC figures and tables only, under
paths that name themselves as diagnostics. It does not modify
`12_SQ4_equity.py`, `12b_SQ4_robustness.py` or `13_figures.py`, does not touch
H6/H7/H8/H9, any canonical table, manifest, multiplicity family or the
robustness taxonomy, and reverses none of D-SQ4-M1/M2/M3.

WHY IT LIVES IN scripts/
------------------------
The within-part model families are not yet locked. Writing an unfinished
specification into the numbered pipeline would embed a design the author has not
approved. `scripts/` is defined by the README as tools that read the pipeline
without being part of it; `scripts/sq2_residual_dependence_diagnostic.py` and
`scripts/sq4_d1_specification_diagnostic.py` established the pattern.

TERMINOLOGY
-----------
Never "uninsured": private flood insurance is not observed. Part 1 estimates the
probability of ANY OBSERVED NFIP COVERAGE (equivalently, observed NFIP market
presence).

RUN
---
    python scripts/sq4_d1_two_part_diagnostic.py
"""

from __future__ import annotations

import importlib.util
import os
import sys
import time
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

warnings.filterwarnings("ignore")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)

import core_stats                                     # noqa: E402


def _load(fname: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC, fname))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


eq = _load("12_SQ4_equity.py", "_tp_equity")
rb = _load("12b_SQ4_robustness.py", "_tp_robustness")   # cited BP/Koenker

FIG_DIR = os.path.join(_ROOT, "output", "figures", "sq4")
TAB_DIR = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics")

DIAG_TAG = "DIAGNOSTIC - NOT A THESIS FIGURE"
GREY, ACCENT, ACCENT2, PURPLE = "#6b7178", "#1f6f8b", "#c1666b", "#7a5195"
GREEN = "#2e7d5b"
ST, SP, SS, SA, STK, SAN = 13.0, 10.0, 9.0, 10.0, 9.0, 8.0
MILLION = 1e6
NBINS = 20
SEED = 42
N_BOOT = 200          # county-cluster bootstrap draws for the combined AME
GAMMA_MAXITER = 500   # Gamma needs ~403 iterations on this outcome


# ===========================================================================
# SAMPLE
# ===========================================================================
def build() -> dict:
    """The locked D1 frames. Part 1 = all eligible; Part 2 = positive only."""
    du, _info = eq.prepare_analysis_universe()
    reg = ["poverty_pct"] + eq._CONTROL_COLS
    d = du.dropna(subset=reg + ["cov_sum_y1"]).reset_index(drop=True)

    cov = d["cov_sum_y1"].to_numpy(float)
    npol = d["n_policies_y1"].to_numpy(float)
    ident = {
        "cov_pos_but_no_policy": int(((cov > 0) & (npol <= 0)).sum()),
        "policy_but_no_cov": int(((cov <= 0) & (npol > 0)).sum()),
        "identity_holds": bool(((cov > 0) == (npol > 0)).all()),
    }

    d["any_nfip_coverage"] = (cov > 0).astype(float)
    pos = d[d["cov_sum_y1"] > 0].reset_index(drop=True)

    X1, names = _design(d)
    X2, _ = _design(pos)
    return {"all": d, "pos": pos, "X1": X1, "X2": X2, "names": names,
            "c1": d["fips"].str[:5].to_numpy(), "c2": pos["fips"].str[:5].to_numpy(),
            "identity": ident, "reg": reg}


def _design(df: pd.DataFrame) -> tuple[np.ndarray, list[str]]:
    reg = ["poverty_pct"] + eq._CONTROL_COLS
    sd = pd.get_dummies(df["state_fips"], prefix="state", drop_first=True)
    return eq._design(df, reg, sd)


def cluster_profile(c: np.ndarray) -> dict:
    vc = pd.Series(c).value_counts()
    return {"n": len(c), "clusters": int(vc.size),
            "singletons": int((vc == 1).sum()),
            "median_size": float(vc.median()), "p95_size": float(vc.quantile(.95)),
            "max_size": int(vc.max()), "top10_share": float(vc.head(10).sum() / len(c))}


# ===========================================================================
# ESTIMATORS
# ===========================================================================
def fit_lpm(y, X, names, cluster):
    t = eq.ols(y, X, names, cluster=cluster)
    b = np.asarray(t.attrs["beta"], float)
    return {"kind": "LPM", "beta": b, "fitted": X @ b, "tidy": t,
            "p_idx": names.index("poverty_pct"), "r2": float(t.attrs["r2"]),
            "n": int(t.attrs["n"]), "k": int(t.attrs["k"]),
            "df_t": int(t.attrs["df_t"])}


def fit_glm(y, X, family, cluster, maxiter=100):
    g = sm.GLM(y, X, family=family)
    r = g.fit(maxiter=maxiter, cov_type="cluster",
              cov_kwds={"groups": pd.factorize(cluster)[0]})
    return r


def logit_ape(res, X, p_idx):
    """Average partial effect of a continuous regressor in a logit, with a
    delta-method SE built on the CLUSTER covariance already in `res`.

        APE = (1/n) sum_i mu_i(1-mu_i) * beta_k
        d APE / d beta_j = (1/n) sum_i mu_i(1-mu_i)(1-2mu_i) x_ij beta_k
                           + 1{j=k} (1/n) sum_i mu_i(1-mu_i)
    """
    b = np.asarray(res.params, float)
    mu = np.asarray(res.fittedvalues, float)
    w = mu * (1 - mu)
    ape = float(w.mean() * b[p_idx])
    grad = (X * (w * (1 - 2 * mu))[:, None]).mean(axis=0) * b[p_idx]
    grad[p_idx] += w.mean()
    V = np.asarray(res.cov_params(), float)
    se = float(np.sqrt(max(grad @ V @ grad, 0.0)))
    return ape, se


def duan_smear(resid_log: np.ndarray) -> float:
    """Duan (1983) smearing factor: E[exp(eps)] estimated by mean(exp(e_i)).

    Needed because E[Y | Y>0, X] = exp(Xb) * E[exp(eps)] under a log-OLS model,
    so exp(Xb) alone UNDERSTATES the conditional mean. Assumes the log-scale
    errors are i.i.d. (in particular homoskedastic); a heteroskedastic smear
    would require a subgroup-specific factor. That assumption is checked, not
    assumed, in the report."""
    return float(np.mean(np.exp(resid_log)))


# ===========================================================================
# DIAGNOSTIC BLOCKS
# ===========================================================================
def ols_assumption_block(y, X, names, cluster, beta, label):
    """The Arkes A1-A5 block plus linearity/influence/support, for one OLS fit."""
    n, k = X.shape
    fitted = X @ beta
    resid = y - fitted
    p_idx = names.index("poverty_pct")
    bp = rb.breusch_pagan(resid, X)
    mI, mE, mz, mp = core_stats.morans_i_block_residuals(resid, cluster)
    XtXi = np.linalg.pinv(X.T @ X)
    lev = np.einsum("ij,jk,ik->i", X, XtXi, X)
    s2 = float((resid ** 2).sum() / (n - k))
    cook = (resid ** 2 / (k * s2)) * (lev / np.clip(1 - lev, 1e-12, None) ** 2)
    dfb = (XtXi[p_idx] @ X.T) * resid / np.clip(1 - lev, 1e-12, None)
    pov = X[:, p_idx]
    cpr = resid + beta[p_idx] * pov
    d = pd.DataFrame({"p": pov, "c": cpr})
    d["_b"] = pd.qcut(d["p"].rank(method="first"), 10, labels=False)
    g = d.groupby("_b").agg(pm=("p", "mean"), cm=("c", "mean")).reset_index(drop=True)
    gap = g["cm"] - beta[p_idx] * g["pm"]
    return {
        "model": label, "n": n, "k": k,
        "A1_residual_mean": float(resid.mean()),
        "A3_skew": float(pd.Series(resid).skew()),
        "A3_excess_kurtosis": float(pd.Series(resid).kurtosis()),
        "A4_bp_lm": bp["bp_lm"], "A4_bp_df": bp["bp_df"], "A4_bp_p": bp["bp_p"],
        "A2_morans_I": mI, "A2_morans_z": mz, "A2_morans_p": mp,
        "max_leverage": float(lev.max()), "max_cooks_d": float(cook.max()),
        "n_cooks_gt_1": int((cook > 1).sum()),
        "max_abs_dfbeta_poverty": float(np.abs(dfb).max()),
        "max_linearity_departure": float((gap - gap.mean()).abs().max()),
        "negative_fitted_n": int((fitted < 0).sum()),
        "negative_fitted_share": float((fitted < 0).mean()),
        "rmse": float(np.sqrt((resid ** 2).mean())),
        "mae": float(np.abs(resid).mean()),
        "condition_number": float(np.linalg.cond(X)),
    }


def calib_by_poverty(pov, observed, predicted, nbins=NBINS, label=""):
    d = pd.DataFrame({"p": pov, "o": observed, "f": predicted})
    d["_b"] = pd.qcut(d["p"].rank(method="first"), nbins, labels=False)
    g = d.groupby("_b").agg(poverty=("p", "mean"), observed=("o", "mean"),
                            predicted=("f", "mean"), n=("o", "size")).reset_index(drop=True)
    g["model"] = label
    g["gap"] = g["predicted"] - g["observed"]
    return g


# ===========================================================================
# FIGURES
# ===========================================================================
def _stamp(fig):
    fig.text(0.995, 0.005, DIAG_TAG, ha="right", va="bottom",
             fontsize=SAN - 0.5, color=ACCENT2, style="italic")


def fig_part1(S, lpm, logit, cal_lpm, cal_logit, path):
    d = S["all"]
    fig, ax = plt.subplots(2, 2, figsize=(12.4, 9.4))
    fig.suptitle("Part 1 — probability of any observed NFIP coverage",
                 fontsize=ST, y=0.975)
    fig.text(0.5, 0.943, "All eligible census tracts · extensive margin of the "
             "two-part D1 architecture", ha="center", fontsize=SS, color=GREY)

    a = ax[0, 0]
    a.plot(cal_logit["poverty"], 100 * cal_logit["observed"], "o-", color=PURPLE,
           lw=1.8, ms=5)
    a.set_title("A. Observed presence by poverty bin", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%), bin mean", fontsize=SA)
    a.set_ylabel("Tracts with any observed\nNFIP coverage (%)", fontsize=SA)

    a = ax[0, 1]
    a.plot(cal_lpm["poverty"], 100 * cal_lpm["observed"], "o-", color=PURPLE,
           lw=1.8, ms=5, label="observed")
    a.plot(cal_lpm["poverty"], 100 * cal_lpm["predicted"], "s--", color=ACCENT,
           lw=1.5, ms=4, label="LPM predicted")
    a.set_title("B. LPM calibration", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%), bin mean", fontsize=SA)
    a.set_ylabel("P(any observed coverage) (%)", fontsize=SA)
    a.legend(fontsize=SAN, frameon=False)

    a = ax[1, 0]
    a.plot(cal_logit["poverty"], 100 * cal_logit["observed"], "o-", color=PURPLE,
           lw=1.8, ms=5, label="observed")
    a.plot(cal_logit["poverty"], 100 * cal_logit["predicted"], "s--", color=GREEN,
           lw=1.5, ms=4, label="logit predicted")
    a.set_title("C. Logit calibration", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%), bin mean", fontsize=SA)
    a.set_ylabel("P(any observed coverage) (%)", fontsize=SA)
    a.legend(fontsize=SAN, frameon=False)

    a = ax[1, 1]
    st = d["state_fips"].to_numpy()
    pr = pd.Series(d["poverty_pct"].to_numpy(float))
    yr = pd.Series(d["any_nfip_coverage"].to_numpy(float))
    prd = (pr - pr.groupby(pd.Series(st)).transform("mean")).to_numpy()
    yrd = (yr - yr.groupby(pd.Series(st)).transform("mean")).to_numpy()
    t = pd.DataFrame({"p": prd, "y": yrd})
    t["_b"] = pd.qcut(t["p"].rank(method="first"), NBINS, labels=False)
    gg = t.groupby("_b").agg(p=("p", "mean"), y=("y", "mean")).reset_index(drop=True)
    a.plot(gg["p"], 100 * gg["y"], "o-", color=ACCENT2, lw=1.8, ms=5)
    a.axhline(0, color=GREY, lw=0.8)
    a.set_title("D. Within-State relationship", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%), within-State", fontsize=SA)
    a.set_ylabel("Presence (pp), within-State", fontsize=SA)

    for x in ax.ravel():
        x.tick_params(labelsize=STK)
        x.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.015, 1, 0.935])
    _stamp(fig)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


def fig_part2(S, cands, path):
    pos = S["pos"]
    fig, ax = plt.subplots(2, 2, figsize=(12.4, 9.4))
    fig.suptitle("Part 2 — total coverage conditional on positive observed coverage",
                 fontsize=ST, y=0.975)
    fig.text(0.5, 0.943, "NFIP-positive tracts only · coverage-amount margin",
             ha="center", fontsize=SS, color=GREY)

    a = ax[0, 0]
    a.scatter(pos["poverty_pct"], pos["cov_sum_y1"] / MILLION, s=2.0, alpha=0.10,
              linewidths=0, color=ACCENT, rasterized=True)
    a.set_title("A. Raw positive coverage", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%)", fontsize=SA)
    a.set_ylabel("Total coverage ($ millions)", fontsize=SA)

    d = pd.DataFrame({"p": pos["poverty_pct"].to_numpy(float),
                      "y": pos["cov_sum_y1"].to_numpy(float)})
    d["_b"] = pd.qcut(d["p"].rank(method="first"), NBINS, labels=False)
    g = d.groupby("_b").agg(p=("p", "mean"), m=("y", "mean"),
                            md=("y", "median")).reset_index(drop=True)
    a = ax[0, 1]
    a.plot(g["p"], g["m"] / MILLION, "o-", color=ACCENT, lw=1.7, ms=5, label="mean")
    a.plot(g["p"], g["md"] / MILLION, "s--", color=ACCENT2, lw=1.5, ms=4,
           label="median")
    a.set_title("B. Binned mean and median", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%), bin mean", fontsize=SA)
    a.set_ylabel("Total coverage ($ millions)", fontsize=SA)
    a.legend(fontsize=SAN, frameon=False)

    a = ax[1, 0]
    a.plot(g["p"], g["m"] / MILLION, "o-", color="#333", lw=2.0, ms=5,
           label="observed mean", zorder=5)
    for (nm, cal), col in zip(cands.items(), (ACCENT, GREEN, PURPLE)):
        a.plot(cal["poverty"], cal["predicted"] / MILLION, "--", color=col,
               lw=1.5, label=nm)
    a.set_title("C. Candidate predicted conditional means", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%), bin mean", fontsize=SA)
    a.set_ylabel("Total coverage ($ millions)", fontsize=SA)
    a.legend(fontsize=SAN, frameon=False)

    a = ax[1, 1]
    st = pos["state_fips"].to_numpy()
    pr = pd.Series(pos["poverty_pct"].to_numpy(float))
    yr = pd.Series(np.log(pos["cov_sum_y1"].to_numpy(float)))
    prd = (pr - pr.groupby(pd.Series(st)).transform("mean")).to_numpy()
    yrd = (yr - yr.groupby(pd.Series(st)).transform("mean")).to_numpy()
    t = pd.DataFrame({"p": prd, "y": yrd})
    t["_b"] = pd.qcut(t["p"].rank(method="first"), NBINS, labels=False)
    gg = t.groupby("_b").agg(p=("p", "mean"), y=("y", "mean")).reset_index(drop=True)
    a.plot(gg["p"], gg["y"], "o-", color=ACCENT2, lw=1.8, ms=5)
    a.axhline(0, color=GREY, lw=0.8)
    a.set_title("D. Within-State, log coverage", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%), within-State", fontsize=SA)
    a.set_ylabel("log(total coverage), within-State", fontsize=SA)

    for x in ax.ravel():
        x.tick_params(labelsize=STK)
        x.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.015, 1, 0.935])
    _stamp(fig)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


def fig_combined(comb, p1cal, p2cal, path):
    fig, ax = plt.subplots(2, 2, figsize=(12.4, 9.4))
    fig.suptitle("Two-part recombination — E[Y|X] = Pr(Y>0|X) x E[Y|Y>0,X]",
                 fontsize=ST, y=0.975)
    fig.text(0.5, 0.943, "All eligible tracts · calibration of the recombined "
             "unconditional mean", ha="center", fontsize=SS, color=GREY)

    a = ax[0, 0]
    a.plot(comb["poverty"], comb["observed"] / MILLION, "o-", color="#333",
           lw=2.0, ms=5, label="observed")
    a.plot(comb["poverty"], comb["predicted"] / MILLION, "s--", color=GREEN,
           lw=1.6, ms=4, label="two-part predicted")
    a.set_title("A. Observed vs recombined predicted", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%), bin mean", fontsize=SA)
    a.set_ylabel("Total coverage ($ millions)", fontsize=SA)
    a.legend(fontsize=SAN, frameon=False)

    a = ax[0, 1]
    a.plot(comb["poverty"], comb["gap"] / MILLION, "o-", color=ACCENT2, lw=1.7, ms=5)
    a.axhline(0, color=GREY, lw=0.9)
    a.set_title("B. Calibration gap (predicted − observed)", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%), bin mean", fontsize=SA)
    a.set_ylabel("Gap ($ millions)", fontsize=SA)

    a = ax[1, 0]
    a.plot(p1cal["poverty"], 100 * p1cal["observed"], "o-", color="#333", lw=2.0,
           ms=5, label="observed")
    a.plot(p1cal["poverty"], 100 * p1cal["predicted"], "s--", color=GREEN, lw=1.6,
           ms=4, label="predicted")
    a.set_title("C. Extensive-margin part", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%), bin mean", fontsize=SA)
    a.set_ylabel("P(any observed coverage) (%)", fontsize=SA)
    a.legend(fontsize=SAN, frameon=False)

    a = ax[1, 1]
    a.plot(p2cal["poverty"], p2cal["observed"] / MILLION, "o-", color="#333",
           lw=2.0, ms=5, label="observed")
    a.plot(p2cal["poverty"], p2cal["predicted"] / MILLION, "s--", color=GREEN,
           lw=1.6, ms=4, label="predicted")
    a.set_title("D. Positive-amount part", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%), bin mean", fontsize=SA)
    a.set_ylabel("Total coverage ($ millions)", fontsize=SA)
    a.legend(fontsize=SAN, frameon=False)

    for x in ax.ravel():
        x.tick_params(labelsize=STK)
        x.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.015, 1, 0.935])
    _stamp(fig)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


def fig_residuals(S, logit_res, lev_beta, log_res, path):
    fig, ax = plt.subplots(2, 2, figsize=(12.4, 9.4))
    fig.suptitle("Two-part residual diagnostics", fontsize=ST, y=0.975)
    fig.text(0.5, 0.943, "DIAGNOSTIC CANDIDATES ONLY — no within-part family selected",
             ha="center", fontsize=SS, color=ACCENT2)

    a = ax[0, 0]
    mu = np.asarray(logit_res.fittedvalues, float)
    a.hist(mu, bins=60, color=ACCENT, alpha=0.85)
    a.set_title("A. Logit fitted probabilities", fontsize=SP, loc="left")
    a.set_xlabel("Predicted P(any observed coverage)", fontsize=SA)
    a.set_ylabel("Tracts", fontsize=SA)
    a.annotate(f"range [{mu.min():.4f}, {mu.max():.4f}]\nall inside (0,1)",
               xy=(0.5, 0.95), xycoords="axes fraction", ha="center", va="top",
               fontsize=SAN, color=GREY)

    a = ax[0, 1]
    y2 = S["pos"]["cov_sum_y1"].to_numpy(float)
    fit_lev = S["X2"] @ lev_beta
    a.scatter(fit_lev / MILLION, (y2 - fit_lev) / MILLION, s=2.0, alpha=0.10,
              linewidths=0, color=ACCENT, rasterized=True)
    a.axhline(0, color=ACCENT2, lw=1.0)
    a.set_title("B. Part 2 levels-OLS residual vs fitted", fontsize=SP, loc="left")
    a.set_xlabel("Fitted ($ millions)", fontsize=SA)
    a.set_ylabel("Residual ($ millions)", fontsize=SA)

    a = ax[1, 0]
    rl = log_res["resid"]
    fl = log_res["fitted"]
    a.scatter(fl, rl, s=2.0, alpha=0.10, linewidths=0, color=GREEN, rasterized=True)
    a.axhline(0, color=ACCENT2, lw=1.0)
    a.set_title("C. Part 2 log-OLS residual vs fitted", fontsize=SP, loc="left")
    a.set_xlabel("Fitted log(coverage)", fontsize=SA)
    a.set_ylabel("Residual (log scale)", fontsize=SA)

    a = ax[1, 1]
    n = len(rl)
    rng = np.random.default_rng(SEED)
    samp = np.sort(rl if n <= 40000 else rng.choice(rl, 40000, replace=False))
    q = stats.norm.ppf((np.arange(1, len(samp) + 1) - 0.5) / len(samp))
    a.scatter(q, samp, s=3.0, alpha=0.35, linewidths=0, color=GREEN)
    sd = rl.std(ddof=1)
    a.plot([q.min(), q.max()], [q.min() * sd, q.max() * sd], color=ACCENT2, lw=1.2)
    a.set_title("D. Part 2 log-OLS normal QQ (diagnostic)", fontsize=SP, loc="left")
    a.set_xlabel("Theoretical normal quantile", fontsize=SA)
    a.set_ylabel("Residual quantile (log scale)", fontsize=SA)

    for x in ax.ravel():
        x.tick_params(labelsize=STK)
        x.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.015, 1, 0.935])
    _stamp(fig)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


# ===========================================================================
# MAIN
# ===========================================================================
def main() -> None:
    os.makedirs(FIG_DIR, exist_ok=True)
    os.makedirs(TAB_DIR, exist_ok=True)
    t0 = time.time()
    print("=" * 78)
    print("SQ4 D1 TWO-PART DIAGNOSTIC")
    print("TWO-PART ARCHITECTURE: AUTHOR-APPROVED. WITHIN-PART FAMILIES: UNDER REVIEW.")
    print("=" * 78)

    S = build()
    d, pos, names = S["all"], S["pos"], S["names"]
    p_idx = names.index("poverty_pct")
    print(f"\nIDENTITY  total_coverage>0 iff n_policies>0 : {S['identity']}")
    print(f"Part 1 population: {len(d):,} eligible tracts")
    print(f"Part 2 population: {len(pos):,} positive tracts "
          f"({len(d) - len(pos):,} with zero observed coverage)")
    print(f"minimum POSITIVE coverage: ${pos['cov_sum_y1'].min():,.4f}  "
          f"(crosswalk allocation produces sub-dollar values)")
    print(f"\ncluster profile Part 1: {cluster_profile(S['c1'])}")
    print(f"cluster profile Part 2: {cluster_profile(S['c2'])}")

    # ---------------- PART 1 ----------------
    print("\n" + "=" * 78)
    print("PART 1 — ANY OBSERVED NFIP COVERAGE")
    print("=" * 78)
    y1 = d["any_nfip_coverage"].to_numpy(float)
    lpm = fit_lpm(y1, S["X1"], names, S["c1"])
    lpm_row = lpm["tidy"].iloc[p_idx]
    tc1 = float(stats.t.ppf(0.975, lpm["df_t"]))
    lpm_fit = lpm["fitted"]
    print(f"  LPM   poverty {lpm_row['coef']:+.6f} per +1pp  "
          f"(se {lpm_row['se']:.6f}, p {lpm_row['p']:.3e})")
    print(f"        +10pp = {10 * lpm_row['coef']:+.4f} probability points")
    print(f"        fitted [{lpm_fit.min():.4f}, {lpm_fit.max():.4f}]  "
          f"<0: {(lpm_fit < 0).mean():.3%}  >1: {(lpm_fit > 1).mean():.3%}")
    brier_lpm = float(np.mean((np.clip(lpm_fit, 0, 1) - y1) ** 2))

    lg = fit_glm(y1, S["X1"], sm.families.Binomial(), S["c1"])
    mu1 = np.asarray(lg.fittedvalues, float)
    ape, ape_se = logit_ape(lg, S["X1"], p_idx)
    print(f"  LOGIT converged={lg.converged}  iters={lg.fit_history['iteration']}  "
          f"fitted [{mu1.min():.4f}, {mu1.max():.4f}]")
    print(f"        log-odds {lg.params[p_idx]:+.6f} (cluster se {lg.bse[p_idx]:.6f})")
    print(f"        APE  +1pp = {ape:+.6f}  (delta-method cluster se {ape_se:.6f})")
    print(f"        APE +10pp = {10 * ape:+.4f} probability points")
    brier_lg = float(np.mean((mu1 - y1) ** 2))
    ll = float(np.sum(y1 * np.log(np.clip(mu1, 1e-12, 1)) +
                      (1 - y1) * np.log(np.clip(1 - mu1, 1e-12, 1))))
    print(f"        Brier LPM {brier_lpm:.5f}  vs logit {brier_lg:.5f}   "
          f"log-loss {-ll / len(y1):.5f}   deviance {lg.deviance:,.1f}")

    pr = fit_glm(y1, S["X1"], sm.families.Binomial(sm.families.links.Probit()),
                 S["c1"])
    mu_pr = np.asarray(pr.fittedvalues, float)
    brier_pr = float(np.mean((mu_pr - y1) ** 2))
    print(f"  PROBIT (link sensitivity) converged={pr.converged}  "
          f"Brier {brier_pr:.5f}")

    cal_lpm = calib_by_poverty(d["poverty_pct"], y1, np.clip(lpm_fit, 0, 1),
                               label="LPM")
    cal_lg = calib_by_poverty(d["poverty_pct"], y1, mu1, label="logit")
    print(f"  calibration max |gap|: LPM {cal_lpm['gap'].abs().max():.5f}  "
          f"logit {cal_lg['gap'].abs().max():.5f}")
    sl_lpm = np.polyfit(cal_lpm["predicted"], cal_lpm["observed"], 1)
    sl_lg = np.polyfit(cal_lg["predicted"], cal_lg["observed"], 1)
    print(f"  calibration slope/intercept: LPM {sl_lpm[0]:.4f}/{sl_lpm[1]:+.4f}   "
          f"logit {sl_lg[0]:.4f}/{sl_lg[1]:+.4f}")

    # Part-1 functional form: poverty^2 in each link
    X1q = np.column_stack([S["X1"], d["poverty_pct"].to_numpy(float) ** 2])
    n1q = names + ["poverty_sq"]
    lpm_q = eq.ols(y1, X1q, n1q, cluster=S["c1"]).iloc[n1q.index("poverty_sq")]
    lg_q = fit_glm(y1, X1q, sm.families.Binomial(), S["c1"])
    print(f"  functional form: LPM poverty^2 {lpm_q['coef']:+.3e} (p {lpm_q['p']:.2e})"
          f" | logit poverty^2 {lg_q.params[-1]:+.5f} "
          f"(p {lg_q.pvalues[-1]:.2e})")

    # Part-1 spatial residual dependence (RESPONSE residuals, stated in report)
    r1_lpm = y1 - lpm_fit
    r1_lg = y1 - mu1
    m_lpm = core_stats.morans_i_block_residuals(r1_lpm, S["c1"])
    m_lg = core_stats.morans_i_block_residuals(r1_lg, S["c1"])
    print(f"  Moran's I (response residuals): LPM {m_lpm[0]:.4f} (z {m_lpm[2]:,.1f})"
          f"  logit {m_lg[0]:.4f} (z {m_lg[2]:,.1f})")

    # ---------------- PART 2 ----------------
    print("\n" + "=" * 78)
    print("PART 2 — TOTAL COVERAGE | POSITIVE OBSERVED COVERAGE")
    print("=" * 78)
    y2 = pos["cov_sum_y1"].to_numpy(float)
    X2 = S["X2"]
    lev = fit_lpm(y2, X2, names, S["c2"])
    lev_row = lev["tidy"].iloc[p_idx]
    tc2 = float(stats.t.ppf(0.975, lev["df_t"]))
    print(f"  LEVELS OLS poverty {lev_row['coef']:,.2f} $ per +1pp "
          f"(se {lev_row['se']:,.2f}, p {lev_row['p']:.3e})")
    print(f"    95% CI [{lev_row['coef'] - tc2 * lev_row['se']:,.2f}, "
          f"{lev_row['coef'] + tc2 * lev_row['se']:,.2f}]")
    lev_fit = lev["fitted"]
    adj2 = 1 - (1 - lev["r2"]) * (lev["n"] - 1) / (lev["n"] - lev["k"])
    print(f"    R2 {lev['r2']:.5f}  adjR2 {adj2:.5f}  "
          f"RMSE {np.sqrt(np.mean((y2 - lev_fit) ** 2)):,.0f}  "
          f"MAE {np.mean(np.abs(y2 - lev_fit)):,.0f}  "
          f"negative fitted {(lev_fit < 0).mean():.3%}")

    ly = np.log(y2)
    logm = fit_lpm(ly, X2, names, S["c2"])
    log_row = logm["tidy"].iloc[p_idx]
    log_fit = logm["fitted"]
    log_res = ly - log_fit
    smear = duan_smear(log_res)
    adj2l = 1 - (1 - logm["r2"]) * (logm["n"] - 1) / (logm["n"] - logm["k"])
    print(f"  LOG-OLS poverty {log_row['coef']:+.6f} per +1pp "
          f"(se {log_row['se']:.6f}, p {log_row['p']:.3e})")
    print(f"    exact semi-elasticity +1pp  = "
          f"{100 * np.expm1(log_row['coef']):+.4f}%")
    print(f"    exact semi-elasticity +10pp = "
          f"{100 * np.expm1(10 * log_row['coef']):+.4f}%")
    print(f"    R2 {logm['r2']:.5f}  adjR2 {adj2l:.5f}")
    print(f"    DUAN smearing factor = {smear:.6f}  "
          f"(naive exp(Xb) understates E[Y|Y>0] by {100 * (smear - 1):.2f}%)")

    t = time.time()
    gam = fit_glm(y2, X2, sm.families.Gamma(sm.families.links.Log()), S["c2"],
                  maxiter=GAMMA_MAXITER)
    gam_mu = np.asarray(gam.fittedvalues, float)
    print(f"  GAMMA(log) converged={gam.converged} in {time.time() - t:.1f}s "
          f"iters={gam.fit_history['iteration']}  deviance {gam.deviance:,.1f}")
    print(f"    poverty {gam.params[p_idx]:+.6f}  "
          f"+10pp = {100 * np.expm1(10 * gam.params[p_idx]):+.3f}%")

    # empirical variance function among positives
    dv = pd.DataFrame({"mu": np.exp(log_fit), "y": y2})
    dv["_b"] = pd.qcut(dv["mu"].rank(method="first"), NBINS, labels=False)
    gv = dv.groupby("_b").agg(mu=("mu", "mean"), var=("y", "var")).reset_index(drop=True)
    vpow = float(np.polyfit(np.log(gv["mu"]), np.log(gv["var"]), 1)[0])
    print(f"    empirical variance power d log Var / d log mu = {vpow:.3f}  "
          f"(Gamma assumes 2.0)")

    # Part 2 predictions on the dollar scale
    pred_lev = lev_fit
    pred_log = np.exp(log_fit) * smear
    pred_gam = gam_mu
    cal2 = {
        "levels OLS": calib_by_poverty(pos["poverty_pct"], y2, pred_lev, label="levels"),
        "log-OLS (Duan)": calib_by_poverty(pos["poverty_pct"], y2, pred_log, label="log"),
        "Gamma(log)": calib_by_poverty(pos["poverty_pct"], y2, pred_gam, label="gamma"),
    }
    print("\n  Part-2 dollar-scale fit on the positive sample:")
    p2rows = []
    for nm, pr_ in (("levels OLS", pred_lev), ("log-OLS (Duan)", pred_log),
                    ("Gamma(log)", pred_gam)):
        rmse = float(np.sqrt(np.mean((y2 - pr_) ** 2)))
        mae = float(np.mean(np.abs(y2 - pr_)))
        neg = float((pr_ < 0).mean())
        cg = cal2[[k for k in cal2 if k == nm][0]]["gap"].abs().max()
        print(f"    {nm:16s} RMSE {rmse:>13,.0f}  MAE {mae:>12,.0f}  "
              f"neg {neg:.3%}  max|calib gap| {cg / MILLION:>7.3f} $M")
        p2rows.append({"model": nm, "rmse": rmse, "mae": mae,
                       "negative_pred_share": neg,
                       "max_abs_calib_gap_usd": float(cg)})

    # Arkes blocks for the two OLS candidates on the positive sample
    blk_lev = ols_assumption_block(y2, X2, names, S["c2"], lev["beta"],
                                   "Part2 levels OLS")
    blk_log = ols_assumption_block(ly, X2, names, S["c2"], logm["beta"],
                                   "Part2 log-OLS")
    for b in (blk_lev, blk_log):
        print(f"\n  {b['model']}: skew {b['A3_skew']:.3f}  exkurt "
              f"{b['A3_excess_kurtosis']:.3f}  BP {b['A4_bp_lm']:,.0f}  "
              f"Moran I {b['A2_morans_I']:.4f}  maxCook {b['max_cooks_d']:.5f}  "
              f"negfit {b['negative_fitted_share']:.3%}  "
              f"maxLinDep {b['max_linearity_departure']:,.4g}")

    # ---------------- RECOMBINATION ----------------
    print("\n" + "=" * 78)
    print("RECOMBINATION  E[Y|X] = Pr(Y>0|X) x E[Y|Y>0,X]")
    print("=" * 78)
    X_all = S["X1"]
    P_all = np.asarray(lg.fittedvalues, float)                     # Part 1: logit
    M_all_log = np.exp(X_all @ logm["beta"]) * smear               # Part 2: log-OLS+Duan
    M_all_lev = X_all @ lev["beta"]                                # Part 2: levels
    y_all = d["cov_sum_y1"].to_numpy(float)

    combos = {
        "logit x log-OLS(Duan)": P_all * M_all_log,
        "logit x levels OLS": P_all * M_all_lev,
        "LPM x log-OLS(Duan)": np.clip(lpm_fit, 0, 1) * M_all_log,
    }
    comb_rows = []
    for nm, pred in combos.items():
        rmse = float(np.sqrt(np.mean((y_all - pred) ** 2)))
        mae = float(np.mean(np.abs(y_all - pred)))
        cal = calib_by_poverty(d["poverty_pct"], y_all, pred, label=nm)
        print(f"  {nm:24s} RMSE {rmse:>13,.0f}  MAE {mae:>12,.0f}  "
              f"mean pred {pred.mean():>12,.0f} vs observed {y_all.mean():,.0f}  "
              f"max|calib gap| {cal['gap'].abs().max() / MILLION:.3f} $M")
        comb_rows.append({"combination": nm, "rmse": rmse, "mae": mae,
                          "mean_pred": float(pred.mean()),
                          "mean_observed": float(y_all.mean()),
                          "max_abs_calib_gap_usd": float(cal["gap"].abs().max())})
    comb_cal = calib_by_poverty(d["poverty_pct"], y_all,
                                combos["logit x log-OLS(Duan)"],
                                label="logit x log-OLS")

    # single-equation comparators, for context only
    one_lev = eq.ols(y_all, X_all, names, cluster=S["c1"])
    one_pred = X_all @ np.asarray(one_lev.attrs["beta"], float)
    print(f"  {'[one-equation levels OLS]':24s} RMSE "
          f"{np.sqrt(np.mean((y_all - one_pred) ** 2)):>13,.0f}  "
          f"MAE {np.mean(np.abs(y_all - one_pred)):>12,.0f}  "
          f"negative fitted {(one_pred < 0).mean():.3%}")

    # ---------------- AME + DECOMPOSITION ----------------
    print("\n" + "=" * 78)
    print("POVERTY AVERAGE MARGINAL EFFECT AND ITS DECOMPOSITION")
    print("=" * 78)

    def predict_two_part(Xm):
        P = np.asarray(lg.predict(Xm), float)
        M = np.exp(Xm @ logm["beta"]) * smear
        return P, M

    dec_rows = []
    base_P, base_M = predict_two_part(X_all)
    base_total = base_P * base_M
    for delta in (1.0, 10.0):
        Xd = X_all.copy()
        Xd[:, p_idx] = Xd[:, p_idx] + delta
        newP, newM = predict_two_part(Xd)
        total_ame = float(np.mean(newP * newM - base_total))
        ext = float(np.mean((newP - base_P) * base_M))
        inten = float(np.mean(base_P * (newM - base_M)))
        inter = float(np.mean((newP - base_P) * (newM - base_M)))
        print(f"\n  +{delta:g} pp poverty:")
        print(f"    TOTAL AME              {total_ame:>14,.0f} $  "
              f"({100 * total_ame / base_total.mean():+.3f}% of baseline mean)")
        print(f"    extensive contribution {ext:>14,.0f} $  "
              f"({100 * ext / total_ame:.1f}% of total)")
        print(f"    positive-amount contr. {inten:>14,.0f} $  "
              f"({100 * inten / total_ame:.1f}% of total)")
        print(f"    interaction term       {inter:>14,.0f} $  "
              f"({100 * inter / total_ame:.1f}% of total)")
        print(f"    sum check              {ext + inten + inter:>14,.0f} $  "
              f"(exact: {abs(ext + inten + inter - total_ame) < 1e-6})")
        dec_rows.append({"delta_pp": delta, "total_ame_usd": total_ame,
                         "extensive_usd": ext, "positive_amount_usd": inten,
                         "interaction_usd": inter,
                         "baseline_mean_pred": float(base_total.mean())})

    # cluster bootstrap for the +10pp combined AME
    print(f"\n  county-cluster bootstrap for the +10pp AME "
          f"(B={N_BOOT}, seed {SEED})...")
    rng = np.random.default_rng(SEED)
    cl = pd.Series(S["c1"])
    groups = {g: idx.to_numpy() for g, idx in cl.groupby(cl).groups.items()}
    keys = np.array(list(groups.keys()))
    draws = []
    t = time.time()
    for b in range(N_BOOT):
        pick = rng.choice(keys, size=len(keys), replace=True)
        idx = np.concatenate([groups[k] for k in pick])
        Xb, yb = X_all[idx], y_all[idx]
        y1b = (yb > 0).astype(float)
        posm = yb > 0
        try:
            lgb = sm.GLM(y1b, Xb, family=sm.families.Binomial()).fit()
            bl = np.linalg.lstsq(Xb[posm], np.log(yb[posm]), rcond=None)[0]
            rs = np.log(yb[posm]) - Xb[posm] @ bl
            sm_b = float(np.mean(np.exp(rs)))
            Pb = np.asarray(lgb.predict(Xb), float)
            Mb = np.exp(Xb @ bl) * sm_b
            Xdb = Xb.copy(); Xdb[:, p_idx] += 10.0
            Pd = np.asarray(lgb.predict(Xdb), float)
            Md = np.exp(Xdb @ bl) * sm_b
            draws.append(float(np.mean(Pd * Md - Pb * Mb)))
        except Exception:
            continue
    draws = np.array(draws)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    print(f"    {len(draws)} valid draws in {time.time() - t:.0f}s")
    print(f"    +10pp AME point {dec_rows[-1]['total_ame_usd']:,.0f} $   "
          f"95% cluster-bootstrap percentile CI [{lo:,.0f}, {hi:,.0f}]")

    # ---------------- LEAVE-ONE-STATE-OUT ----------------
    print("\n" + "=" * 78)
    print("LEAVE-ONE-STATE-OUT")
    print("=" * 78)
    st_all = d["state_fips"].to_numpy()
    loo_rows = []
    for s in pd.unique(st_all):
        m = st_all != s
        dm = d[m]
        Xm, nm2 = _design(dm)
        ym = dm["cov_sum_y1"].to_numpy(float)
        y1m = (ym > 0).astype(float)
        pm = ym > 0
        try:
            lgm = sm.GLM(y1m, Xm, family=sm.families.Binomial()).fit()
            apem, _ = logit_ape(lgm, Xm, nm2.index("poverty_pct"))
            blm = np.linalg.lstsq(Xm[pm], np.log(ym[pm]), rcond=None)[0]
            rsm = np.log(ym[pm]) - Xm[pm] @ blm
            smm = float(np.mean(np.exp(rsm)))
            Pm = np.asarray(lgm.predict(Xm), float)
            Mm = np.exp(Xm @ blm) * smm
            Xdm = Xm.copy(); Xdm[:, nm2.index("poverty_pct")] += 10.0
            Pdm = np.asarray(lgm.predict(Xdm), float)
            Mdm = np.exp(Xdm @ blm) * smm
            loo_rows.append({
                "state": s, "n_dropped": int((~m).sum()),
                "part1_ape_10pp": 10 * apem,
                "part2_log_beta_10pp_pct": 100 * np.expm1(10 * blm[nm2.index("poverty_pct")]),
                "combined_ame_10pp": float(np.mean(Pdm * Mdm - Pm * Mm))})
        except Exception:
            continue
    loo = pd.DataFrame(loo_rows)
    base10 = dec_rows[-1]["total_ame_usd"]
    loo["combined_pct_change"] = 100 * (loo["combined_ame_10pp"] - base10) / abs(base10)
    print(f"  baseline: Part1 APE(+10pp) {10 * ape:+.4f}  "
          f"Part2 {100 * np.expm1(10 * log_row['coef']):+.3f}%  "
          f"combined AME {base10:,.0f} $")
    for s in ("12", "22", "48", "06", "36"):
        r = loo[loo["state"] == s]
        if len(r):
            r = r.iloc[0]
            print(f"    drop {s}: Part1 {r['part1_ape_10pp']:+.4f}  "
                  f"Part2 {r['part2_log_beta_10pp_pct']:+.3f}%  "
                  f"combined {r['combined_ame_10pp']:,.0f} $ "
                  f"({r['combined_pct_change']:+.2f}%)")
    w = loo.iloc[loo["combined_pct_change"].abs().argmax()]
    print(f"  largest combined swing: {w['combined_pct_change']:+.2f}% "
          f"(State {w['state']})")

    # ---------------- FIGURES ----------------
    print("\n--- FIGURES ---")
    fig_part1(S, lpm, lg, cal_lpm, cal_lg,
              os.path.join(FIG_DIR, "sq4_d1_two_part_part1_presence.png"))
    fig_part2(S, cal2,
              os.path.join(FIG_DIR, "sq4_d1_two_part_part2_positive_coverage.png"))
    fig_combined(comb_cal, cal_lg,
                 cal2["log-OLS (Duan)"],
                 os.path.join(FIG_DIR, "sq4_d1_two_part_combined_calibration.png"))
    fig_residuals(S, lg, lev["beta"], {"resid": log_res, "fitted": log_fit},
                  os.path.join(FIG_DIR, "sq4_d1_two_part_residual_diagnostics.png"))

    # ---------------- TABLES ----------------
    print("\n--- TABLES ---")
    p1cmp = pd.DataFrame([
        {"model": "LPM", "n": len(y1), "same_sample": True,
         "poverty_per_1pp": float(lpm_row["coef"]),
         "poverty_per_10pp": 10 * float(lpm_row["coef"]),
         "se_cluster": float(lpm_row["se"]), "p": float(lpm_row["p"]),
         "brier": brier_lpm, "rmse": float(np.sqrt(np.mean((y1 - lpm_fit) ** 2))),
         "mae": float(np.mean(np.abs(y1 - lpm_fit))),
         "fitted_min": float(lpm_fit.min()), "fitted_max": float(lpm_fit.max()),
         "share_out_of_support": float(((lpm_fit < 0) | (lpm_fit > 1)).mean()),
         "max_abs_calib_gap": float(cal_lpm["gap"].abs().max()),
         "calib_slope": float(sl_lpm[0]), "calib_intercept": float(sl_lpm[1])},
        {"model": "logit", "n": len(y1), "same_sample": True,
         "poverty_per_1pp": ape, "poverty_per_10pp": 10 * ape,
         "se_cluster": ape_se, "p": float(2 * stats.norm.sf(abs(ape / ape_se))),
         "brier": brier_lg, "rmse": float(np.sqrt(np.mean((y1 - mu1) ** 2))),
         "mae": float(np.mean(np.abs(y1 - mu1))),
         "fitted_min": float(mu1.min()), "fitted_max": float(mu1.max()),
         "share_out_of_support": 0.0,
         "max_abs_calib_gap": float(cal_lg["gap"].abs().max()),
         "calib_slope": float(sl_lg[0]), "calib_intercept": float(sl_lg[1])},
        {"model": "probit (link sensitivity)", "n": len(y1), "same_sample": True,
         "poverty_per_1pp": np.nan, "poverty_per_10pp": np.nan,
         "se_cluster": np.nan, "p": np.nan, "brier": brier_pr,
         "rmse": float(np.sqrt(np.mean((y1 - mu_pr) ** 2))),
         "mae": float(np.mean(np.abs(y1 - mu_pr))),
         "fitted_min": float(mu_pr.min()), "fitted_max": float(mu_pr.max()),
         "share_out_of_support": 0.0, "max_abs_calib_gap": np.nan,
         "calib_slope": np.nan, "calib_intercept": np.nan},
    ])
    p1cmp["note"] = "DIAGNOSTIC ONLY - within-part family not selected"
    _save(p1cmp, "d1_two_part_part1_model_comparison.csv")

    p1diag = pd.DataFrame([{
        **cluster_profile(S["c1"]),
        "lpm_morans_I": m_lpm[0], "lpm_morans_z": m_lpm[2],
        "logit_morans_I": m_lg[0], "logit_morans_z": m_lg[2],
        "residual_type": "response residual (y - phat) for both",
        "logit_converged": bool(lg.converged),
        "logit_iterations": int(lg.fit_history["iteration"]),
        "logit_min_fitted": float(mu1.min()), "logit_max_fitted": float(mu1.max()),
        "separation_detected": bool(mu1.min() <= 1e-8 or mu1.max() >= 1 - 1e-8),
        "lpm_poverty_sq_coef": float(lpm_q["coef"]), "lpm_poverty_sq_p": float(lpm_q["p"]),
        "logit_poverty_sq_coef": float(lg_q.params[-1]),
        "logit_poverty_sq_p": float(lg_q.pvalues[-1]),
        "note": "DIAGNOSTIC ONLY"}])
    _save(p1diag, "d1_two_part_part1_diagnostics.csv")

    p2cmp = pd.DataFrame(p2rows)
    p2cmp["poverty_effect"] = [f"{lev_row['coef']:,.2f} $/pp",
                               f"{100 * np.expm1(log_row['coef']):+.4f}%/pp",
                               f"{100 * np.expm1(gam.params[p_idx]):+.4f}%/pp"]
    p2cmp["r2_or_deviance"] = [lev["r2"], logm["r2"], gam.deviance]
    p2cmp["note"] = "DIAGNOSTIC ONLY - R2 across different dependent variables is NOT comparable"
    _save(p2cmp, "d1_two_part_part2_model_comparison.csv")

    p2diag = pd.DataFrame([blk_lev, blk_log])
    p2diag["duan_smearing_factor"] = [np.nan, smear]
    p2diag["empirical_variance_power"] = vpow
    p2diag["gamma_converged"] = bool(gam.converged)
    p2diag["gamma_iterations"] = int(gam.fit_history["iteration"])
    _save(p2diag, "d1_two_part_part2_diagnostics.csv")

    _save(pd.DataFrame(comb_rows), "d1_two_part_combined_fit.csv")
    _save(comb_cal, "d1_two_part_combined_calibration_by_poverty.csv")

    dec = pd.DataFrame(dec_rows)
    dec["boot_B"] = N_BOOT
    dec["boot_seed"] = SEED
    dec.loc[dec["delta_pp"] == 10, "ame_ci_lo"] = lo
    dec.loc[dec["delta_pp"] == 10, "ame_ci_hi"] = hi
    dec["note"] = "county-cluster percentile bootstrap; DIAGNOSTIC ONLY"
    _save(dec, "d1_two_part_poverty_effect_decomposition.csv")

    _save(loo, "d1_two_part_leave_one_state_out.csv")

    print(f"\nTotal runtime {time.time() - t0:.0f}s")
    print("=" * 78)
    print("TWO-PART ARCHITECTURE IMPLEMENTED FOR REVIEW.")
    print("WITHIN-PART MODEL FAMILIES NOT SELECTED - AUTHOR CONFIRMATION REQUIRED.")
    print("=" * 78)


def _save(df: pd.DataFrame, fname: str) -> None:
    p = os.path.join(TAB_DIR, fname)
    df.to_csv(p, index=False)
    print(f"  Saved: {p}")


if __name__ == "__main__":
    main()
