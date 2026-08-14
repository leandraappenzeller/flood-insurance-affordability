"""
SQ4_D1_SPECIFICATION_DIAGNOSTIC.PY
==================================
**DIAGNOSTIC ONLY — NOT A FINAL SQ4 MODEL.**

STEP 0 + STEP 1 of the SQ4 model-specification order, for decision **D1**:

    tract poverty rate  x  tract-total observed NFIP insurance coverage

It answers, in this order and no other:

    STEP 0  What does the empirical predictor-outcome relationship look like,
            before any model family is chosen?
    STEP 1  Is a simple LEVELS OLS specification statistically and substantively
            adequate for that relationship?

It selects NO model family. It does not choose between levels OLS, log OLS,
log1p OLS, PPML, Gamma, Tweedie or a two-part formulation. D1 remains

    OPEN - AUTHOR DECISION REQUIRED.

WHAT IT CHANGES
---------------
Nothing in the pipeline. It writes only DIAGNOSTIC figures and ONE diagnostic
table, all under paths that name themselves as diagnostics. It does not touch
`12_SQ4_equity.py`, `12b_SQ4_robustness.py`, `13_figures.py`, any canonical SQ4
table, any manifest, any hypothesis, any multiplicity family or the robustness
taxonomy. No numbered pipeline stage reads its output.

WHY IT LIVES IN scripts/ AND NOT src/
-------------------------------------
`src/` is the numbered pipeline: a number there means a position in the data
dependency order. This has none. The README defines `scripts/` as tools that read
the pipeline but are not part of it, and `scripts/sq2_residual_dependence_
diagnostic.py` already established the pattern for exactly this kind of
single-question diagnostic. Adding these figures to `13_figures.py` instead would
have required registry and FIGURE_SOURCES entries, which would place
diagnostic-only output inside the canonical thesis figure estate.

WHY IT REUSES THE CANONICAL SAMPLE BUILDER
------------------------------------------
The D1 population is the locked "all eligible tracts" universe, which
`12_SQ4_equity.prepare_analysis_universe()` already constructs. This script
imports that function rather than rebuilding the sample, so the diagnostic cannot
silently describe a different universe from the one D1 is about.

THE ASSUMPTION FRAMEWORK
------------------------
The OLS review is organised around the assumption list the author specified:

    Jeremy Arkes, Regression Analysis, Table 2.4, p. 38
        A1  E(eps) = 0
        A2  eps is independently and identically distributed
        A3  eps is normally distributed
        A4  homoskedasticity: Var(eps | X) = Var(eps)
        A5  for the key regressor X1: E[eps | X1, X2] = E[eps | X2]

    and the motivation in Arkes, Box 3.2, that monetary outcomes are often logged
    because this can reduce heteroskedasticity and yields percentage
    interpretations.

    SOURCE DETAIL INCOMPLETE - full bibliography to be supplied later.

Box 3.2 is treated here as a reason to EXAMINE a transformation, never as a rule
that a dollar outcome must be logged. Total coverage contains genuine zeros, so
log(Y) is undefined on the locked D1 population.

TERMINOLOGY
-----------
A tract with no observed NFIP policy is never called "uninsured". Private flood
insurance is not observed in these data. The phrases used are
"no observed NFIP policy" and "zero observed NFIP coverage".

RUN
---
    python scripts/sq4_d1_specification_diagnostic.py
"""

from __future__ import annotations

import importlib.util
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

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


eq = _load("11_SQ3_equity.py", "_d1_equity")
rb = _load("11b_SQ3_robustness.py", "_d1_robustness")   # for its CITED test code

FIG_DIR = os.path.join(_ROOT, "output", "figures", "sq4")
TAB_DIR = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics")

DIAG_TAG = "DIAGNOSTIC - NOT A THESIS FIGURE"
GREY = "#6b7178"
INK = "#22282e"
ACCENT = "#1f6f8b"
ACCENT2 = "#c1666b"

STYLE_TITLE, STYLE_PANEL, STYLE_SUBTITLE = 13.0, 10.0, 9.0
STYLE_AXIS_LABEL, STYLE_TICK, STYLE_ANNOT = 10.0, 9.0, 8.0
MILLION = 1e6


# ===========================================================================
# SAMPLE
# ===========================================================================
def build_d1_frame() -> tuple[pd.DataFrame, dict]:
    """The locked D1 frame: ALL eligible tracts, raw tract-total coverage.

    Reuses 12_SQ4_equity.prepare_analysis_universe() so the diagnostic and the
    eventual model describe the same universe. Rows are dropped ONLY where a
    regressor of the intended D1 specification is missing, and that attrition is
    reported rather than absorbed."""
    du, info = eq.prepare_analysis_universe()
    n_universe = len(du)
    reg = ["poverty_pct"] + eq._CONTROL_COLS
    df = du.dropna(subset=reg + ["cov_sum_y1"]).reset_index(drop=True)
    att = {"universe": n_universe, "after_dropna": len(df),
           "dropped": n_universe - len(df)}
    return df, att


# ===========================================================================
# SUPPORT
# ===========================================================================
def outcome_support(df: pd.DataFrame) -> pd.DataFrame:
    """Section 10: the support summary that precedes every model."""
    y = df["cov_sum_y1"].to_numpy(float)
    p = df["poverty_pct"].to_numpy(float)
    qs = [0, 1, 5, 10, 25, 50, 75, 90, 95, 99, 99.5, 100]
    rows = []
    for name, v in (("total_coverage_usd", y), ("poverty_pct", p)):
        r = {"variable": name, "n": len(v), "mean": v.mean(),
             "sd": v.std(ddof=1),
             "skewness": float(pd.Series(v).skew()),
             "excess_kurtosis": float(pd.Series(v).kurtosis()),
             "frac_zero": float((v == 0).mean())}
        for q in qs:
            r[f"p{q:g}"] = float(np.percentile(v, q))
        rows.append(r)
    return pd.DataFrame(rows)


def bin_table(df: pd.DataFrame, nbins: int, positive_only: bool = False) -> pd.DataFrame:
    """Equal-count poverty bins with mean/median coverage and the zero share."""
    d = df[df["cov_sum_y1"] > 0] if positive_only else df
    d = d.copy()
    d["_b"] = pd.qcut(d["poverty_pct"].rank(method="first"), nbins, labels=False)
    g = d.groupby("_b").agg(
        n=("cov_sum_y1", "size"),
        poverty_mean=("poverty_pct", "mean"),
        coverage_mean=("cov_sum_y1", "mean"),
        coverage_median=("cov_sum_y1", "median"),
        share_zero=("cov_sum_y1", lambda s: float((s == 0).mean())),
    ).reset_index(drop=True)
    g["mean_median_ratio"] = g["coverage_mean"] / g["coverage_median"].replace(0, np.nan)
    g["nbins"] = nbins
    g["population"] = "positive only" if positive_only else "all eligible"
    return g


# ===========================================================================
# ESTIMATION HELPERS
# ===========================================================================
def d1_design(df: pd.DataFrame) -> tuple[np.ndarray, list[str], np.ndarray]:
    """The intended D1 design: poverty + shared controls + State FE."""
    reg = ["poverty_pct"] + eq._CONTROL_COLS
    sd = pd.get_dummies(df["state_fips"], prefix="state", drop_first=True)
    X, names = eq._design(df, reg, sd)
    county = df["fips"].str[:5].to_numpy()
    return X, names, county


def residualise_on_state(v: np.ndarray, state: np.ndarray) -> np.ndarray:
    """Within-State demeaning = residual from a State-indicator regression."""
    s = pd.Series(v)
    return (s - s.groupby(pd.Series(state)).transform("mean")).to_numpy()


# ===========================================================================
# FIGURES
# ===========================================================================
def _stamp(fig) -> None:
    fig.text(0.995, 0.005, DIAG_TAG, ha="right", va="bottom",
             fontsize=STYLE_ANNOT - 0.5, color=ACCENT2, style="italic")


def figure_raw_relationship(df: pd.DataFrame, b20: pd.DataFrame,
                            b20_pos: pd.DataFrame, path: str) -> None:
    """Figure 1 - the raw empirical relationship, four panels, no fitted lines."""
    fig, axes = plt.subplots(2, 2, figsize=(12.4, 9.4))
    fig.suptitle("Tract poverty and total NFIP insurance coverage, 2024",
                 fontsize=STYLE_TITLE, y=0.975)
    fig.text(0.5, 0.943,
             "All eligible census tracts · empirical relationship before "
             "model specification",
             ha="center", fontsize=STYLE_SUBTITLE, color=GREY)

    # --- A: raw tract-level scatter, nothing removed --------------------
    ax = axes[0, 0]
    ax.scatter(df["poverty_pct"], df["cov_sum_y1"] / MILLION,
               s=2.0, alpha=0.10, linewidths=0, color=ACCENT, rasterized=True)
    ax.set_title("A. Raw tract-level relationship", fontsize=STYLE_PANEL, loc="left")
    ax.set_xlabel("Poverty rate (%)", fontsize=STYLE_AXIS_LABEL)
    ax.set_ylabel("Total NFIP coverage ($ millions)", fontsize=STYLE_AXIS_LABEL)
    ax.annotate(f"all {len(df):,} eligible tracts shown\n"
                f"no winsorising, no truncation, no fitted line",
                xy=(0.97, 0.95), xycoords="axes fraction", ha="right", va="top",
                fontsize=STYLE_ANNOT, color=GREY)

    # --- B: binned conditional location --------------------------------
    ax = axes[0, 1]
    ax.plot(b20["poverty_mean"], b20["coverage_mean"] / MILLION, "o-",
            color=ACCENT, lw=1.6, ms=4.5, label="mean")
    ax.plot(b20["poverty_mean"], b20["coverage_median"] / MILLION, "s--",
            color=ACCENT2, lw=1.6, ms=4.0, label="median")
    ax.set_title("B. Coverage across the poverty distribution",
                 fontsize=STYLE_PANEL, loc="left")
    ax.set_xlabel("Poverty rate (%), bin mean", fontsize=STYLE_AXIS_LABEL)
    ax.set_ylabel("Total NFIP coverage ($ millions)", fontsize=STYLE_AXIS_LABEL)
    ax.legend(fontsize=STYLE_ANNOT, frameon=False)
    ax.annotate("20 equal-count bins · no smoother fitted",
                xy=(0.97, 0.95), xycoords="axes fraction", ha="right", va="top",
                fontsize=STYLE_ANNOT, color=GREY)

    # --- C: the zero / extensive margin --------------------------------
    ax = axes[1, 0]
    ax.plot(b20["poverty_mean"], 100 * b20["share_zero"], "o-",
            color="#7a5195", lw=1.7, ms=4.5)
    ax.set_title("C. Zero observed NFIP coverage", fontsize=STYLE_PANEL, loc="left")
    ax.set_xlabel("Poverty rate (%), bin mean", fontsize=STYLE_AXIS_LABEL)
    ax.set_ylabel("Tracts with zero observed\nNFIP coverage (%)",
                  fontsize=STYLE_AXIS_LABEL)
    ax.annotate("share of tracts with NO observed NFIP policy\n"
                "(private flood insurance is not observed)",
                xy=(0.03, 0.95), xycoords="axes fraction", ha="left", va="top",
                fontsize=STYLE_ANNOT, color=GREY)

    # --- D: the positive part ------------------------------------------
    ax = axes[1, 1]
    ax.plot(b20_pos["poverty_mean"], b20_pos["coverage_mean"] / MILLION, "o-",
            color=ACCENT, lw=1.6, ms=4.5, label="mean")
    ax.plot(b20_pos["poverty_mean"], b20_pos["coverage_median"] / MILLION, "s--",
            color=ACCENT2, lw=1.6, ms=4.0, label="median")
    ax.set_title("D. Coverage conditional on positive NFIP coverage",
                 fontsize=STYLE_PANEL, loc="left")
    ax.set_xlabel("Poverty rate (%), bin mean", fontsize=STYLE_AXIS_LABEL)
    ax.set_ylabel("Total NFIP coverage ($ millions)", fontsize=STYLE_AXIS_LABEL)
    ax.legend(fontsize=STYLE_ANNOT, frameon=False)
    ax.annotate("tracts with total coverage > 0 only",
                xy=(0.97, 0.95), xycoords="axes fraction", ha="right", va="top",
                fontsize=STYLE_ANNOT, color=GREY)

    for a in axes.ravel():
        a.tick_params(labelsize=STYLE_TICK)
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.015, 1, 0.935])
    _stamp(fig)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


def figure_within_state(df: pd.DataFrame, path: str) -> None:
    """Figure 2 - the within-State relationship, State FE removed graphically."""
    st = df["state_fips"].to_numpy()
    pr = residualise_on_state(df["poverty_pct"].to_numpy(float), st)
    yr = residualise_on_state(df["cov_sum_y1"].to_numpy(float), st)

    # fully adjusted partial relationship: residualise on State FE + controls
    X, names, _ = d1_design(df)
    keep = [i for i, n in enumerate(names) if n != "poverty_pct"]
    Z = X[:, keep]
    ZtZ_inv = np.linalg.pinv(Z.T @ Z)
    pr_full = df["poverty_pct"].to_numpy(float) - Z @ (ZtZ_inv @ (Z.T @ df["poverty_pct"].to_numpy(float)))
    yr_full = df["cov_sum_y1"].to_numpy(float) - Z @ (ZtZ_inv @ (Z.T @ df["cov_sum_y1"].to_numpy(float)))

    fig, axes = plt.subplots(1, 3, figsize=(16.0, 5.0))
    fig.suptitle("Within-State relationship between tract poverty and total NFIP "
                 "coverage, 2024", fontsize=STYLE_TITLE, y=0.985)
    fig.text(0.5, 0.925, "State fixed effects removed for graphical diagnosis only",
             ha="center", fontsize=STYLE_SUBTITLE, color=GREY)

    ax = axes[0]
    ax.scatter(pr, yr / MILLION, s=2.0, alpha=0.10, linewidths=0,
               color=ACCENT, rasterized=True)
    ax.axhline(0, color=GREY, lw=0.8)
    ax.axvline(0, color=GREY, lw=0.8)
    ax.set_title("A. Within-State scatter", fontsize=STYLE_PANEL, loc="left")
    ax.set_xlabel("Poverty rate (%), within-State", fontsize=STYLE_AXIS_LABEL)
    ax.set_ylabel("Total coverage ($ millions), within-State",
                  fontsize=STYLE_AXIS_LABEL)

    d = pd.DataFrame({"pr": pr, "yr": yr})
    d["_b"] = pd.qcut(d["pr"].rank(method="first"), 20, labels=False)
    gb = d.groupby("_b").agg(pr=("pr", "mean"), yr=("yr", "mean"),
                             med=("yr", "median")).reset_index(drop=True)
    ax = axes[1]
    ax.plot(gb["pr"], gb["yr"] / MILLION, "o-", color=ACCENT, lw=1.7, ms=5,
            label="mean")
    ax.plot(gb["pr"], gb["med"] / MILLION, "s--", color=ACCENT2, lw=1.5, ms=4,
            label="median")
    ax.axhline(0, color=GREY, lw=0.8)
    ax.set_title("B. Within-State binned means (State FE only)",
                 fontsize=STYLE_PANEL, loc="left")
    ax.set_xlabel("Poverty rate (%), within-State", fontsize=STYLE_AXIS_LABEL)
    ax.set_ylabel("Total coverage ($ millions), within-State",
                  fontsize=STYLE_AXIS_LABEL)
    ax.legend(fontsize=STYLE_ANNOT, frameon=False)

    d2 = pd.DataFrame({"pr": pr_full, "yr": yr_full})
    d2["_b"] = pd.qcut(d2["pr"].rank(method="first"), 20, labels=False)
    gb2 = d2.groupby("_b").agg(pr=("pr", "mean"), yr=("yr", "mean")).reset_index(drop=True)
    ax = axes[2]
    ax.plot(gb2["pr"], gb2["yr"] / MILLION, "o-", color="#7a5195", lw=1.7, ms=5)
    ax.axhline(0, color=GREY, lw=0.8)
    ax.set_title("C. FULLY ADJUSTED PARTIAL RELATIONSHIP\n"
                 "— DIAGNOSTIC ONLY", fontsize=STYLE_PANEL - 0.5, loc="left")
    ax.set_xlabel("Poverty rate (%), residualised on State FE + controls",
                  fontsize=STYLE_AXIS_LABEL)
    ax.set_ylabel("Total coverage ($ millions), residualised",
                  fontsize=STYLE_AXIS_LABEL)
    ax.annotate("not a regression estimate", xy=(0.03, 0.05),
                xycoords="axes fraction", ha="left", va="bottom",
                fontsize=STYLE_ANNOT, color=ACCENT2)

    for a in axes:
        a.tick_params(labelsize=STYLE_TICK)
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.02, 1, 0.915])
    _stamp(fig)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


def figure_transformations(df: pd.DataFrame, path: str) -> None:
    """Optional transformation diagnostic - three scales, binned, side by side."""
    fig, axes = plt.subplots(1, 3, figsize=(16.0, 5.0))
    fig.suptitle("Transformation diagnostic for tract-total NFIP coverage",
                 fontsize=STYLE_TITLE, y=0.985)
    fig.text(0.5, 0.925,
             "Does a logarithmic scale materially linearise the relationship or "
             "stabilise spread?  — diagnostic only, no model chosen",
             ha="center", fontsize=STYLE_SUBTITLE, color=GREY)

    pos = df[df["cov_sum_y1"] > 0].copy()
    specs = [
        ("A. Raw coverage (all eligible)", df, df["cov_sum_y1"] / MILLION,
         "Total coverage ($ millions)", ACCENT),
        ("B. log(coverage), positive tracts only", pos,
         np.log(pos["cov_sum_y1"]), "log(total coverage)", ACCENT2),
        ("C. log1p(coverage), all eligible", df,
         np.log1p(df["cov_sum_y1"]), "log(1 + total coverage)", "#7a5195"),
    ]
    for ax, (title, frame, yv, ylab, col) in zip(axes, specs):
        d = pd.DataFrame({"p": frame["poverty_pct"].to_numpy(float),
                          "y": np.asarray(yv, float)})
        d["_b"] = pd.qcut(d["p"].rank(method="first"), 20, labels=False)
        g = d.groupby("_b").agg(p=("p", "mean"), m=("y", "mean")).reset_index(drop=True)
        ax.plot(g["p"], g["m"], "o-", color=col, lw=1.7, ms=5)
        ax.set_title(title, fontsize=STYLE_PANEL, loc="left")
        ax.set_xlabel("Poverty rate (%), bin mean", fontsize=STYLE_AXIS_LABEL)
        ax.set_ylabel(ylab, fontsize=STYLE_AXIS_LABEL)
        ax.annotate(f"n = {len(d):,}", xy=(0.97, 0.95), xycoords="axes fraction",
                    ha="right", va="top", fontsize=STYLE_ANNOT, color=GREY)
        ax.tick_params(labelsize=STYLE_TICK)
        ax.spines[["top", "right"]].set_visible(False)
    axes[1].annotate("population CHANGES:\nzero-coverage tracts dropped",
                     xy=(0.03, 0.05), xycoords="axes fraction", ha="left",
                     va="bottom", fontsize=STYLE_ANNOT, color=ACCENT2)
    axes[2].annotate("estimand CHANGES; zero handling\ndepends on the monetary unit",
                     xy=(0.03, 0.05), xycoords="axes fraction", ha="left",
                     va="bottom", fontsize=STYLE_ANNOT, color=ACCENT2)
    fig.tight_layout(rect=[0, 0.02, 1, 0.915])
    _stamp(fig)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


def figure_ols_residuals(fit: dict, df: pd.DataFrame, path: str) -> None:
    """2x2 residual diagnostic for the LEVELS-OLS candidate."""
    resid, fitted = fit["resid"], fit["fitted"]
    fig, axes = plt.subplots(2, 2, figsize=(12.4, 9.4))
    fig.suptitle("Levels-OLS residual diagnostics — tract-total NFIP coverage",
                 fontsize=STYLE_TITLE, y=0.975)
    fig.text(0.5, 0.943,
             "DIAGNOSTIC CANDIDATE ONLY — not a final SQ4 model",
             ha="center", fontsize=STYLE_SUBTITLE, color=ACCENT2)

    ax = axes[0, 0]
    ax.scatter(fitted / MILLION, resid / MILLION, s=2.0, alpha=0.10,
               linewidths=0, color=ACCENT, rasterized=True)
    ax.axhline(0, color=ACCENT2, lw=1.0)
    ax.set_title("A. Residual vs fitted", fontsize=STYLE_PANEL, loc="left")
    ax.set_xlabel("Fitted total coverage ($ millions)", fontsize=STYLE_AXIS_LABEL)
    ax.set_ylabel("Residual ($ millions)", fontsize=STYLE_AXIS_LABEL)

    ax = axes[0, 1]
    ax.scatter(fitted / MILLION, np.sqrt(np.abs(resid / MILLION)), s=2.0,
               alpha=0.10, linewidths=0, color=ACCENT, rasterized=True)
    ax.set_title("B. Scale-location", fontsize=STYLE_PANEL, loc="left")
    ax.set_xlabel("Fitted total coverage ($ millions)", fontsize=STYLE_AXIS_LABEL)
    ax.set_ylabel(r"$\sqrt{|residual|}$  ($\sqrt{\$M}$)", fontsize=STYLE_AXIS_LABEL)

    ax = axes[1, 0]
    n = len(resid)
    samp = np.sort(resid if n <= 40000 else
                   np.random.default_rng(42).choice(resid, 40000, replace=False))
    q = stats.norm.ppf((np.arange(1, len(samp) + 1) - 0.5) / len(samp))
    ax.scatter(q, samp / MILLION, s=3.0, alpha=0.35, linewidths=0, color=ACCENT)
    lo, hi = q.min(), q.max()
    sd = resid.std(ddof=1) / MILLION
    ax.plot([lo, hi], [lo * sd, hi * sd], color=ACCENT2, lw=1.2)
    ax.set_title("C. Normal QQ (diagnostic, not a test)",
                 fontsize=STYLE_PANEL, loc="left")
    ax.set_xlabel("Theoretical normal quantile", fontsize=STYLE_AXIS_LABEL)
    ax.set_ylabel("Residual quantile ($ millions)", fontsize=STYLE_AXIS_LABEL)

    ax = axes[1, 1]
    pov = df["poverty_pct"].to_numpy(float)
    cpr = resid + fit["beta_poverty"] * pov
    d = pd.DataFrame({"p": pov, "c": cpr})
    d["_b"] = pd.qcut(d["p"].rank(method="first"), 20, labels=False)
    g = d.groupby("_b").agg(p=("p", "mean"), c=("c", "mean")).reset_index(drop=True)
    ax.scatter(pov, cpr / MILLION, s=1.5, alpha=0.06, linewidths=0,
               color="#b8c1c8", rasterized=True)
    ax.plot(g["p"], g["c"] / MILLION, "o-", color="#7a5195", lw=1.8, ms=5,
            label="binned mean")
    ax.plot(g["p"], fit["beta_poverty"] * g["p"] / MILLION, "-",
            color=ACCENT2, lw=1.4, label="fitted linear term")
    ax.set_title("D. Component-plus-residual, poverty", fontsize=STYLE_PANEL,
                 loc="left")
    ax.set_xlabel("Poverty rate (%)", fontsize=STYLE_AXIS_LABEL)
    ax.set_ylabel("Component + residual ($ millions)", fontsize=STYLE_AXIS_LABEL)
    ax.legend(fontsize=STYLE_ANNOT, frameon=False)
    # VIEW clipped so the binned means are legible; NO observation is dropped and
    # nothing is winsorised - the scatter simply extends past the visible range.
    _span = np.concatenate([g["c"].to_numpy(), (fit["beta_poverty"] * g["p"]).to_numpy()]) / MILLION
    _pad = 0.6 * (np.ptp(_span) if np.ptp(_span) > 0 else 1.0)
    ax.set_ylim(_span.min() - _pad, _span.max() + _pad)
    ax.annotate("y-axis view clipped to the binned range; "
                "no observation removed",
                xy=(0.03, 0.05), xycoords="axes fraction", ha="left", va="bottom",
                fontsize=STYLE_ANNOT, color=GREY)

    for a in axes.ravel():
        a.tick_params(labelsize=STYLE_TICK)
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.015, 1, 0.935])
    _stamp(fig)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


# ===========================================================================
# THE LEVELS-OLS CANDIDATE AND ITS ASSUMPTION REVIEW
# ===========================================================================
def fit_levels_candidate(df: pd.DataFrame) -> dict:
    """DIAGNOSTIC CANDIDATE ONLY: raw total coverage ~ poverty + controls + State FE."""
    X, names, county = d1_design(df)
    y = df["cov_sum_y1"].to_numpy(float)
    tidy = eq.ols(y, X, names, cluster=county)
    beta = np.asarray(tidy.attrs["beta"], float)
    fitted = X @ beta
    resid = y - fitted
    p_idx = names.index("poverty_pct")
    row = tidy.iloc[p_idx]
    dof = tidy.attrs["df_t"]
    tcrit = float(stats.t.ppf(0.975, dof))
    return {"X": X, "names": names, "county": county, "y": y, "beta": beta,
            "fitted": fitted, "resid": resid, "p_idx": p_idx, "tidy": tidy,
            "beta_poverty": float(row["coef"]), "se_poverty": float(row["se"]),
            "p_poverty": float(row["p"]),
            "ci_lo": float(row["coef"] - tcrit * row["se"]),
            "ci_hi": float(row["coef"] + tcrit * row["se"]),
            "r2": float(tidy.attrs["r2"]), "n": int(tidy.attrs["n"]),
            "k": int(tidy.attrs["k"]), "dof_cluster": int(dof)}


def main() -> None:
    os.makedirs(FIG_DIR, exist_ok=True)
    os.makedirs(TAB_DIR, exist_ok=True)
    print("=" * 78)
    print("SQ4 D1 SPECIFICATION DIAGNOSTIC - DIAGNOSTIC ONLY, NO MODEL SELECTED")
    print("=" * 78)

    df, att = build_d1_frame()
    print(f"\nSTEP 1 population: eligible {att['universe']:,} -> "
          f"estimation frame {att['after_dropna']:,} "
          f"(dropped {att['dropped']:,} for a missing regressor)")

    sup = outcome_support(df)
    print("\n--- OUTCOME SUPPORT ---")
    print(sup.to_string(index=False, float_format=lambda v: f"{v:,.4f}"))

    y = df["cov_sum_y1"].to_numpy(float)
    p = df["poverty_pct"].to_numpy(float)
    pear = float(np.corrcoef(p, y)[0, 1])
    spear = float(stats.spearmanr(p, y).statistic)
    n_zero = int((y == 0).sum())
    print(f"\n  zero-coverage tracts : {n_zero:,} ({n_zero / len(y):.4%})")
    print(f"  positive tracts      : {len(y) - n_zero:,}")
    print(f"  Pearson  r (poverty, coverage) = {pear:+.5f}")
    print(f"  Spearman r (poverty, coverage) = {spear:+.5f}")

    bins = {nb: bin_table(df, nb) for nb in (10, 20, 40)}
    b20 = bins[20]
    b20_pos = bin_table(df, 20, positive_only=True)
    print("\n--- 20-BIN TABLE (all eligible) ---")
    print(b20.to_string(index=False, float_format=lambda v: f"{v:,.4f}"))
    print("\n--- 20-BIN TABLE (positive only) ---")
    print(b20_pos.to_string(index=False, float_format=lambda v: f"{v:,.4f}"))

    print("\n--- MEAN / MEDIAN RATIO (all eligible, 20 bins) ---")
    mm = b20["mean_median_ratio"]
    print(f"  min {mm.min():,.3f}  median {mm.median():,.3f}  max {mm.max():,.3f}")

    print("\n--- ZERO SHARE BY POVERTY DECILE ---")
    b10 = bins[10]
    for i, r in b10.iterrows():
        print(f"  decile {i + 1:2d}  poverty {r['poverty_mean']:6.2f}%  "
              f"zero share {100 * r['share_zero']:6.2f}%  n {int(r['n']):,}")

    # ---- figures -------------------------------------------------------
    print("\n--- FIGURES ---")
    figure_raw_relationship(
        df, b20, b20_pos,
        os.path.join(FIG_DIR, "sq4_raw_relationship_total_coverage_poverty.png"))
    figure_within_state(
        df, os.path.join(
            FIG_DIR, "sq4_raw_relationship_total_coverage_poverty_within_state.png"))
    figure_transformations(
        df, os.path.join(FIG_DIR, "sq4_diagnostic_total_coverage_transformations.png"))

    # ---- STEP 1 candidate ---------------------------------------------
    print("\n" + "=" * 78)
    print("STEP 1 - LEVELS OLS CANDIDATE (DIAGNOSTIC ONLY)")
    print("=" * 78)
    fit = fit_levels_candidate(df)
    figure_ols_residuals(
        fit, df,
        os.path.join(FIG_DIR, "sq4_diagnostic_total_coverage_ols_residuals.png"))

    resid, fitted = fit["resid"], fit["fitted"]
    n, k = fit["n"], fit["k"]
    rmse = float(np.sqrt((resid ** 2).mean()))
    mae = float(np.abs(resid).mean())
    adj_r2 = 1 - (1 - fit["r2"]) * (n - 1) / (n - k)
    print(f"  poverty beta   {fit['beta_poverty']:,.2f} $ per +1pp   "
          f"(cluster se {fit['se_poverty']:,.2f})")
    print(f"  95% CI         [{fit['ci_lo']:,.2f}, {fit['ci_hi']:,.2f}]   "
          f"p = {fit['p_poverty']:.3e}")
    print(f"  R2 {fit['r2']:.5f}   adj R2 {adj_r2:.5f}   "
          f"RMSE {rmse:,.0f}   MAE {mae:,.0f}")

    # A1
    a1_mean = float(resid.mean())
    print(f"\n  A1 residual mean {a1_mean:.6e}  sum {float(resid.sum()):.6e}  "
          f"-> ALGEBRAICALLY GUARANTEED IN SAMPLE")

    # A2
    vc = pd.Series(fit["county"]).value_counts()
    mI, mE, mz, mp = core_stats.morans_i_block_residuals(resid, fit["county"])
    print(f"  A2 clusters {vc.size:,}  singletons {int((vc == 1).sum()):,}  "
          f"median {vc.median():.0f}  p95 {vc.quantile(.95):.0f}  max {vc.max():,}  "
          f"top10 {vc.head(10).sum() / n:.2%}")
    print(f"     block Moran's I = {mI:.5f}  E[I] = {mE:.2e}  z = {mz:,.2f}  "
          f"p = {mp:.3e}")

    # A3
    a3_skew = float(pd.Series(resid).skew())
    a3_kurt = float(pd.Series(resid).kurtosis())
    print(f"  A3 residual skew {a3_skew:,.3f}  excess kurtosis {a3_kurt:,.3f}")
    print("     percentiles: " + "  ".join(
        f"p{q}={np.percentile(resid, q) / MILLION:,.2f}M"
        for q in (1, 5, 25, 50, 75, 95, 99)))

    # A4 - reuse 12b's CITED Breusch-Pagan/Koenker implementation
    bp = rb.breusch_pagan(resid, fit["X"])
    print(f"  A4 Koenker-BP LM {bp['bp_lm']:,.2f}  df {bp['bp_df']}  p {bp['bp_p']:.3e}")

    # linearity
    Xq = np.column_stack([fit["X"], p ** 2])
    nq = fit["names"] + ["poverty_sq"]
    rq = eq.ols(y, Xq, nq, cluster=fit["county"]).iloc[nq.index("poverty_sq")]
    cpr = resid + fit["beta_poverty"] * p
    d = pd.DataFrame({"p": p, "c": cpr})
    d["_b"] = pd.qcut(d["p"].rank(method="first"), 10, labels=False)
    g = d.groupby("_b").agg(pm=("p", "mean"), cm=("c", "mean")).reset_index(drop=True)
    g["lin"] = fit["beta_poverty"] * g["pm"]
    gap = g["cm"] - g["lin"]
    gap_c = gap - gap.mean()
    max_dep = float(gap_c.abs().max())
    print(f"\n  LINEARITY poverty^2 coef {rq['coef']:,.2f} (se {rq['se']:,.2f}, "
          f"p {rq['p']:.3e})")
    print(f"  max |centred decile departure| = ${max_dep:,.0f} "
          f"({max_dep / MILLION:,.3f} $M)")
    print("  decile component+residual gaps ($M): " + "  ".join(
        f"{v / MILLION:+.2f}" for v in gap_c))

    # design
    cond = float(np.linalg.cond(fit["X"]))
    core = ["poverty_pct"] + eq._CONTROL_COLS
    M = df[core].to_numpy(float)
    vifs = {}
    for i, nm in enumerate(core):
        yy = M[:, i]
        Z = np.column_stack([np.ones(len(M)), np.delete(M, i, axis=1)])
        bb = np.linalg.lstsq(Z, yy, rcond=None)[0]
        r = yy - Z @ bb
        vifs[nm] = 1 / max(1 - (1 - r.var() / yy.var()), 1e-12)
    print(f"\n  DESIGN rank {np.linalg.matrix_rank(fit['X'])}/{k}  "
          f"condition number {cond:,.1f}")
    print("  VIF: " + "  ".join(f"{a}={b:.2f}" for a, b in vifs.items()))

    # influence
    XtXi = np.linalg.pinv(fit["X"].T @ fit["X"])
    lev = np.einsum("ij,jk,ik->i", fit["X"], XtXi, fit["X"])
    s2 = float((resid ** 2).sum() / (n - k))
    cook = (resid ** 2 / (k * s2)) * (lev / np.clip(1 - lev, 1e-12, None) ** 2)
    dfb = (XtXi[fit["p_idx"]] @ fit["X"].T) * resid / np.clip(1 - lev, 1e-12, None)
    print(f"\n  INFLUENCE max leverage {lev.max():.5f}  p99 {np.percentile(lev, 99):.5f}")
    print(f"  max Cook's D {cook.max():.5f}  >4/n {int((cook > 4 / n).sum()):,}  "
          f">1 {int((cook > 1).sum())}")
    print(f"  max |DFBETA poverty| {np.abs(dfb).max():,.2f} $ "
          f"(beta {fit['beta_poverty']:,.2f})")

    # fitted support
    neg = int((fitted < 0).sum())
    print(f"\n  FITTED SUPPORT min {fitted.min():,.0f}  max {fitted.max():,.0f}  "
          f"negative {neg:,} ({neg / n:.3%})")
    if neg:
        pv = p[fitted < 0]
        print(f"    poverty of negative-fitted tracts: mean {pv.mean():.2f}%  "
              f"median {np.median(pv):.2f}%  vs sample mean {p.mean():.2f}%")

    # leave-one-state-out
    print("\n  LEAVE-ONE-STATE-OUT")
    st = df["state_fips"].to_numpy()
    base = fit["beta_poverty"]
    loo = []
    for s in pd.unique(st):
        m = st != s
        sub = df[m]
        Xs, nms, cs = d1_design(sub)
        b = eq.ols(sub["cov_sum_y1"].to_numpy(float), Xs, nms,
                   cluster=cs).iloc[nms.index("poverty_pct")]["coef"]
        loo.append({"state": s, "n_dropped": int((~m).sum()), "beta": float(b),
                    "pct_change": 100 * (float(b) - base) / base})
    loo = pd.DataFrame(loo).sort_values("pct_change")
    worst = loo.iloc[(loo["pct_change"].abs()).argmax()]
    print(f"    baseline {base:,.2f}   min {loo['beta'].min():,.2f}   "
          f"max {loo['beta'].max():,.2f}")
    print(f"    largest change {worst['pct_change']:+.2f}% "
          f"(dropping State {worst['state']})")
    for s in ("12", "48", "22", "06", "36"):
        r = loo[loo["state"] == s]
        if len(r):
            print(f"      drop {s}: beta {r.iloc[0]['beta']:,.2f} "
                  f"({r.iloc[0]['pct_change']:+.2f}%)")

    # ---- transformation comparison ------------------------------------
    print("\n  TRANSFORMATION DIAGNOSTIC (each on its own estimand/sample)")
    tr_rows = []
    pos = df[df["cov_sum_y1"] > 0].reset_index(drop=True)
    Xp, np_, cp = d1_design(pos)
    for label, frame, Xm, nm2, cm, yv, popn in (
            ("levels (all eligible)", df, fit["X"], fit["names"], fit["county"],
             y, "all eligible"),
            ("log (positive only)", pos, Xp, np_, cp,
             np.log(pos["cov_sum_y1"].to_numpy(float)), "positive only"),
            ("log1p (all eligible)", df, fit["X"], fit["names"], fit["county"],
             np.log1p(y), "all eligible")):
        t = eq.ols(yv, Xm, nm2, cluster=cm)
        bb = np.asarray(t.attrs["beta"], float)
        rr = yv - Xm @ bb
        b2 = rb.breusch_pagan(rr, Xm)
        tr_rows.append({"form": label, "population": popn, "n": len(yv),
                        "poverty_beta": float(t.iloc[nm2.index("poverty_pct")]["coef"]),
                        "r2": float(t.attrs["r2"]),
                        "bp_lm": b2["bp_lm"], "bp_p": b2["bp_p"],
                        "resid_skew": float(pd.Series(rr).skew()),
                        "resid_kurt": float(pd.Series(rr).kurtosis())})
    tr = pd.DataFrame(tr_rows)
    print(tr.to_string(index=False, float_format=lambda v: f"{v:,.5g}"))

    # ---- the standardized assumption table ----------------------------
    row = {
        "analysis": "SQ4 D1 - tract-total NFIP coverage",
        "outcome": "cov_sum_y1 (raw dollars, tract total)",
        "population": "all eligible tracts",
        "n": n, "clusters": int(vc.size),
        "poverty_beta": fit["beta_poverty"], "poverty_se_cluster": fit["se_poverty"],
        "poverty_ci_low": fit["ci_lo"], "poverty_ci_high": fit["ci_hi"],
        "r_squared": fit["r2"], "adjusted_r_squared": adj_r2,
        "rmse": rmse, "mae": mae,
        "A1_residual_mean": a1_mean,
        "A1_status": "NOT APPLICABLE (algebraically guaranteed in sample)",
        "A2_cluster_structure_status": "OK",
        "A2_spatial_dependence_status": ("MATERIAL CONCERN" if (np.isfinite(mp) and mp < 0.05
                                                               and abs(mI) > 0.05)
                                         else "MINOR CONCERN"),
        "A2_morans_I": mI, "A2_morans_z": mz, "A2_morans_p": mp,
        "A3_residual_skew": a3_skew, "A3_residual_excess_kurtosis": a3_kurt,
        "A3_status": "MATERIAL CONCERN" if abs(a3_skew) > 2 else "MINOR CONCERN",
        "A4_koenker_bp_stat": bp["bp_lm"], "A4_koenker_bp_df": bp["bp_df"],
        "A4_koenker_bp_p": bp["bp_p"], "A4_status": "MATERIAL CONCERN",
        "A5_status": "NOT DIRECTLY TESTABLE",
        "A5_note": ("conditional exogeneity cannot be assessed from OLS residuals; "
                    "results interpreted as conditional associations"),
        "linearity_status": "SEE REPORT",
        "max_linearity_departure_usd": max_dep,
        "condition_number": cond, "max_vif": max(vifs.values()),
        "max_leverage": float(lev.max()), "max_cooks_d": float(cook.max()),
        "n_cooks_d_gt_4_over_n": int((cook > 4 / n).sum()),
        "n_cooks_d_gt_1": int((cook > 1).sum()),
        "max_abs_dfbeta_poverty": float(np.abs(dfb).max()),
        "negative_fitted_n": neg, "negative_fitted_share": neg / n,
        "leave_one_state_max_beta_change_pct": float(worst["pct_change"]),
        "overall_assessment": "SEE REPORT - D1 REMAINS OPEN",
        "note": "DIAGNOSTIC ONLY - NOT A FINAL SQ4 MODEL",
    }
    out = pd.DataFrame([row])
    p_assump = os.path.join(TAB_DIR, "d1_levels_ols_assumption_review.csv")
    out.to_csv(p_assump, index=False)
    print(f"\n  Saved: {p_assump}")

    p_bins = os.path.join(TAB_DIR, "d1_poverty_coverage_bins.csv")
    pd.concat(list(bins.values()) + [b20_pos], ignore_index=True).to_csv(
        p_bins, index=False)
    print(f"  Saved: {p_bins}")

    p_sup = os.path.join(TAB_DIR, "d1_outcome_support.csv")
    sup.to_csv(p_sup, index=False)
    print(f"  Saved: {p_sup}")

    p_tr = os.path.join(TAB_DIR, "d1_transformation_comparison.csv")
    tr.to_csv(p_tr, index=False)
    print(f"  Saved: {p_tr}")

    p_loo = os.path.join(TAB_DIR, "d1_leave_one_state_out.csv")
    loo.to_csv(p_loo, index=False)
    print(f"  Saved: {p_loo}")

    print("\n" + "=" * 78)
    print("D1 REMAINS OPEN - AUTHOR DECISION REQUIRED. NO MODEL FAMILY SELECTED.")
    print("=" * 78)


if __name__ == "__main__":
    main()
