"""
SQ4_D1_PART2_SFHA_FIVE_BIN.PY
=============================
**DIAGNOSTIC ONLY - NOT FINAL SQ4 RESULTS.**

Narrow diagnostic for SQ4 D1 Part 2: is the CURRENT LINEAR `sfha_share` control an
adequate representation of observed NFIP flood-zone composition, or does a
boundary-aware FIVE-CATEGORY representation describe the data better?

    S0_LINEAR_SFHA    ... + sfha_share            (current)
    S1_FIVE_BIN_SFHA  ... + 5-category SFHA factor

Everything else is byte-identical between the two: the same 63,432-tract common
sample, linear poverty, owner_share, mortgage_share, log_pop, flood_eal, State
FE, county-clustered SE, and the same Duan retransformation procedure. The two
specifications never appear together in one model.

THE FIVE CATEGORIES
-------------------
    NO_SFHA          sfha_share == 0
    LOW_INTERIOR     0 < sfha_share <= t1
    MEDIUM_INTERIOR  t1 < sfha_share <= t2        <-- reference category
    HIGH_INTERIOR    t2 < sfha_share < 1
    ALL_SFHA         sfha_share == 1

t1 and t2 are the 1/3 and 2/3 empirical quantiles computed on the INTERIOR
sample only (0 < sfha_share < 1), EQUAL TRACT WEIGHTED - never policy weighted,
and never terciles of the full sample.

TIE HANDLING
------------
`sfha_share` is discrete for small policy books, so quantile cut points land on
mass points. Identical `sfha_share` values are NEVER split across categories to
force equal n: each threshold is snapped DOWN to the largest distinct observed
value at or below the raw quantile, and all ties at that value fall in the lower
category. Unequal category sizes are accepted. If three distinct non-empty
interior groups cannot be formed, the script STOPS and reports.

MEDIUM_INTERIOR is the reference so that deviations at the 0 and 1 boundaries are
directly visible. Fit and predictions are invariant to that choice, and adjusted
predicted means are reported for all five groups so nothing depends on the coding.

WHAT THIS IS NOT
----------------
It does not reopen the D1 architecture, Part 1, the poverty functional form, the
size control, `flood_eal`, State FE, clustering or the sample. It does not add
`prefirm_share`. It NEVER puts the policy count into a model - policy count
appears only as a DESCRIPTIVE stratifier, to expose how far the boundary
categories are mechanically associated with small policy books.

The categories are EMPIRICAL COMPOSITION GROUPS. They do not represent natural or
regulatory SFHA thresholds.

RUN
---
    python scripts/sq4_d1_part2_sfha_five_bin.py
"""

from __future__ import annotations

import importlib.util
import os
import sys
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)


def _load(fname, alias):
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC, fname))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


eq = _load("11_SQ3_equity.py", "_fb_equity")
rb = _load("11b_SQ3_robustness.py", "_fb_robustness")

FIG_DIR = os.path.join(_ROOT, "output", "figures", "sq4")
TAB_DIR = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics")
TAG = "DIAGNOSTIC - NOT A THESIS FIGURE"
GREY, ACCENT, ACCENT2, PURPLE, GREEN = "#6b7178", "#1f6f8b", "#c1666b", "#7a5195", "#2e7d5b"
MILLION, NBINS = 1e6, 20

SIZE = "log_pop"                       # decision P2-b OPEN; held fixed
BASE = ["poverty_pct", "owner_share", "mortgage_share", SIZE, "flood_eal"]
CATS = ["NO_SFHA", "LOW_INTERIOR", "MEDIUM_INTERIOR", "HIGH_INTERIOR", "ALL_SFHA"]
REF = "MEDIUM_INTERIOR"
DUMMIES = [c for c in CATS if c != REF]


def build():
    du, _ = eq.prepare_analysis_universe()
    risk = eq._h6_risk_controls()[["fips", "sfha_share"]]     # prefirm_share dropped
    d = du.merge(risk, on="fips", how="left")
    pos = d[d["cov_sum_y1"] > 0]
    need = BASE + ["sfha_share"]
    return pos.dropna(subset=need + ["cov_sum_y1"]).reset_index(drop=True)


def cutpoints(s: pd.Series):
    """1/3 and 2/3 quantiles on the INTERIOR sample, snapped down to distinct
    observed values so identical sfha_share values are never split."""
    interior = s[(s > 0) & (s < 1)]
    raw1, raw2 = np.quantile(interior, [1 / 3, 2 / 3])
    vals = np.sort(interior.unique())
    t1 = float(vals[vals <= raw1].max())
    t2 = float(vals[vals <= raw2].max())
    info = {
        "n_interior": int(len(interior)), "n_distinct_interior": int(len(vals)),
        "raw_q33": float(raw1), "raw_q67": float(raw2),
        "operational_t1": t1, "operational_t2": t2,
        "t1_is_mass_point": int((interior == t1).sum()),
        "t2_is_mass_point": int((interior == t2).sum()),
        "t1_snapped": bool(abs(t1 - raw1) > 0), "t2_snapped": bool(abs(t2 - raw2) > 0),
    }
    return t1, t2, info


def assign(s: pd.Series, t1: float, t2: float) -> pd.Series:
    out = pd.Series(index=s.index, dtype=object)
    out[s == 0] = "NO_SFHA"
    out[(s > 0) & (s <= t1)] = "LOW_INTERIOR"
    out[(s > t1) & (s <= t2)] = "MEDIUM_INTERIOR"
    out[(s > t2) & (s < 1)] = "HIGH_INTERIOR"
    out[s == 1] = "ALL_SFHA"
    return pd.Categorical(out, categories=CATS, ordered=True)


def fit(df, cols, y):
    sd = pd.get_dummies(df["state_fips"], prefix="state", drop_first=True)
    X, names = eq._design(df, cols, sd)
    cty = df["fips"].str[:5].to_numpy()
    t = eq.ols(y, X, names, cluster=cty)
    b = np.asarray(t.attrs["beta"], float)
    fitted = X @ b
    resid = y - fitted
    smear = float(np.mean(np.exp(resid)))
    return {"X": X, "names": names, "cty": cty, "tidy": t, "beta": b, "cov":
            np.asarray(t.attrs["cov"], float), "fitted": fitted, "resid": resid,
            "smear": smear, "pred": np.exp(fitted) * smear,
            "r2": float(t.attrs["r2"]), "n": int(t.attrs["n"]),
            "k": int(t.attrs["k"]), "df_t": int(t.attrs["df_t"])}


def calib(pov, obs, pred, label):
    d = pd.DataFrame({"p": pov, "o": obs, "f": pred})
    d["_b"] = pd.qcut(d["p"].rank(method="first"), NBINS, labels=False)
    g = d.groupby("_b").agg(poverty=("p", "mean"), n=("o", "size"),
                            observed=("o", "mean"),
                            predicted=("f", "mean")).reset_index(drop=True)
    g["error"] = g["predicted"] - g["observed"]
    g["abs_error"] = g["error"].abs()
    g["rel_error"] = g["error"] / g["observed"]
    g["model"] = label
    return g


def diagnostics(f, df, label):
    r = f["resid"]
    bp = rb.breusch_pagan(r, f["X"])
    core = [c for c in BASE]
    M = df[core].to_numpy(float)
    mv = 0.0
    for i in range(M.shape[1]):
        yy = M[:, i]
        Z = np.column_stack([np.ones(len(M)), np.delete(M, i, axis=1)])
        bb = np.linalg.lstsq(Z, yy, rcond=None)[0]
        res = yy - Z @ bb
        mv = max(mv, 1 / max(1 - (1 - res.var() / yy.var()), 1e-12))
    return {"model": label, "resid_skew": float(pd.Series(r).skew()),
            "resid_excess_kurtosis": float(pd.Series(r).kurtosis()),
            "koenker_bp_lm": bp["bp_lm"], "koenker_bp_p": bp["bp_p"],
            "max_vif_continuous": mv,
            "condition_number": float(np.linalg.cond(f["X"]))}


def _save(d, n):
    p = os.path.join(TAB_DIR, n)
    d.to_csv(p, index=False)
    print(f"  Saved: {p}")


def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    os.makedirs(TAB_DIR, exist_ok=True)
    print("=" * 84)
    print("SQ4 D1 PART-2 — SFHA FIVE-BIN DIAGNOSTIC (diagnostic only)")
    print("=" * 84)

    df = build()
    y = np.log(df["cov_sum_y1"].to_numpy(float))
    yd = df["cov_sum_y1"].to_numpy(float)
    pov = df["poverty_pct"].to_numpy(float)
    npol = df["n_policies_y1"].to_numpy(float)
    print(f"\nCOMMON SAMPLE n={len(df):,}  clusters={df['fips'].str[:5].nunique():,}")

    s = df["sfha_share"]
    print("\n--- sfha_share (canonical project definition, 2024) ---")
    for q in (0, 10, 25, 50, 75, 90, 100):
        print(f"  p{q:<3d} {np.percentile(s, q):.6f}", end="")
    print()
    n0, n1 = int((s == 0).sum()), int((s == 1).sum())
    nint = len(s) - n0 - n1
    print(f"  ==0: {n0:,} ({n0/len(s):.4%})   ==1: {n1:,} ({n1/len(s):.4%})   "
          f"interior: {nint:,} ({nint/len(s):.4%})")

    t1, t2, cinfo = cutpoints(s)
    print("\n--- interior tercile construction (equal TRACT weighting) ---")
    print(f"  raw q1/3 {cinfo['raw_q33']:.10f}   raw q2/3 {cinfo['raw_q67']:.10f}")
    print(f"  operational t1 {t1:.10f} (snapped: {cinfo['t1_snapped']}, "
          f"mass at value: {cinfo['t1_is_mass_point']:,} tracts)")
    print(f"  operational t2 {t2:.10f} (snapped: {cinfo['t2_snapped']}, "
          f"mass at value: {cinfo['t2_is_mass_point']:,} tracts)")

    df["sfha_cat"] = assign(s, t1, t2)
    counts = df["sfha_cat"].value_counts().reindex(CATS)
    if counts.reindex(["LOW_INTERIOR", "MEDIUM_INTERIOR", "HIGH_INTERIOR"]).min() == 0:
        print("\nSTOP: the thresholds do not generate three distinct interior groups.")
        return
    print("\n  category sizes:")
    for c in CATS:
        print(f"    {c:16s} {counts[c]:>7,}  ({counts[c]/len(df):7.4%})")
    assert counts.sum() == len(df), "categories must partition the sample"
    cut_tab = pd.DataFrame([{**cinfo, **{f"n_{c}": int(counts[c]) for c in CATS},
                             "note": "DIAGNOSTIC ONLY; empirical composition groups, "
                                     "NOT regulatory SFHA thresholds"}])
    _save(cut_tab, "d1_part2_sfha_five_bin_cutpoints.csv")

    # ---------------- descriptives ---------------------------------
    df["_lc"] = y
    desc = df.groupby("sfha_cat", observed=True).apply(lambda g: pd.Series({
        "n_tracts": len(g),
        "median_sfha": g["sfha_share"].median(), "mean_sfha": g["sfha_share"].mean(),
        "median_policies": g["n_policies_y1"].median(),
        "mean_policies": g["n_policies_y1"].mean(),
        "p25_policies": g["n_policies_y1"].quantile(.25),
        "p75_policies": g["n_policies_y1"].quantile(.75),
        "share_lt5_policies": float((g["n_policies_y1"] < 5).mean()),
        "share_lt10_policies": float((g["n_policies_y1"] < 10).mean()),
        "mean_poverty": g["poverty_pct"].mean(),
        "median_poverty": g["poverty_pct"].median(),
        "median_log_coverage": g["_lc"].median(), "mean_log_coverage": g["_lc"].mean(),
        "median_coverage": g["cov_sum_y1"].median(), "mean_coverage": g["cov_sum_y1"].mean(),
        "median_flood_eal": g["flood_eal"].median(),
        "median_owner_share": g["owner_share"].median(),
        "median_mortgage_share": g["mortgage_share"].median(),
        "median_log_pop": g[SIZE].median(),
    }), include_groups=False).reindex(CATS)
    print("\n--- raw characteristics by category ---")
    print(desc[["n_tracts", "median_sfha", "median_policies", "share_lt5_policies",
                "mean_poverty", "median_log_coverage",
                "median_coverage"]].to_string(float_format=lambda v: f"{v:14,.4f}"))
    _save(desc.reset_index().assign(note="DIAGNOSTIC ONLY"),
          "d1_part2_sfha_five_bin_descriptives.csv")

    # ---------------- S0 and S1 ------------------------------------
    print("\n" + "=" * 84)
    print("S0 LINEAR SFHA  vs  S1 FIVE-BIN SFHA  (common sample, identical otherwise)")
    print("=" * 84)
    for c in DUMMIES:
        df[f"cat_{c}"] = (df["sfha_cat"] == c).astype(float)
    S0 = fit(df, BASE + ["sfha_share"], y)
    S1 = fit(df, BASE + [f"cat_{c}" for c in DUMMIES], y)

    p0 = S0["tidy"].iloc[S0["names"].index("poverty_pct")]
    p1 = S1["tidy"].iloc[S1["names"].index("poverty_pct")]
    se10_0 = 100 * np.expm1(10 * float(p0["coef"]))
    se10_1 = 100 * np.expm1(10 * float(p1["coef"]))
    print(f"  S0 poverty +10pp = {se10_0:+.3f}%   (reproduction check: expect ~ -19.38%)")
    if abs(se10_0 - (-19.38)) > 0.5:
        print("  STOP: S0 does not reproduce the previous linear result.")
        return
    print(f"  S1 poverty +10pp = {se10_1:+.3f}%")

    # SFHA category coefficients, reference = MEDIUM_INTERIOR
    tc1 = float(stats.t.ppf(0.975, S1["df_t"]))
    crows = []
    for c in DUMMIES:
        i = S1["names"].index(f"cat_{c}")
        r = S1["tidy"].iloc[i]
        crows.append({"category": c, "reference": REF, "coef_log": float(r["coef"]),
                      "se_cluster": float(r["se"]),
                      "ci_lo": float(r["coef"] - tc1 * r["se"]),
                      "ci_hi": float(r["coef"] + tc1 * r["se"]),
                      "pct_difference_vs_ref": 100 * np.expm1(float(r["coef"])),
                      "pct_ci_lo": 100 * np.expm1(float(r["coef"] - tc1 * r["se"])),
                      "pct_ci_hi": 100 * np.expm1(float(r["coef"] + tc1 * r["se"]))})
    coef = pd.DataFrame(crows)
    print(f"\n  SFHA category coefficients (reference = {REF}):")
    print(coef[["category", "coef_log", "se_cluster", "ci_lo", "ci_hi",
                "pct_difference_vs_ref"]].to_string(index=False,
                                                    float_format=lambda v: f"{v:12.5f}"))
    coef["note"] = "DIAGNOSTIC ONLY - p-values not used for model choice"
    _save(coef, "d1_part2_sfha_five_bin_coefficients.csv")

    # ---------------- adjusted (recycled) predictions ---------------
    print("\n--- adjusted predictions by category (recycled predictions) ---")
    arows = []
    for c in CATS:
        Xg = S1["X"].copy()
        for cc in DUMMIES:
            Xg[:, S1["names"].index(f"cat_{cc}")] = 1.0 if cc == c else 0.0
        L = Xg.mean(axis=0)
        adj_log = float(L @ S1["beta"])
        se = float(np.sqrt(max(L @ S1["cov"] @ L, 0.0)))
        adj_dollar = float(np.mean(np.exp(Xg @ S1["beta"]) * S1["smear"]))
        obs = float(df.loc[df["sfha_cat"] == c, "cov_sum_y1"].mean())
        arows.append({"category": c, "n": int(counts[c]),
                      "adj_pred_log": adj_log, "se_cluster": se,
                      "ci_lo": adj_log - tc1 * se, "ci_hi": adj_log + tc1 * se,
                      "adj_pred_dollar": adj_dollar,
                      "observed_mean_dollar": obs,
                      "calibration_error": adj_dollar - obs})
    adj = pd.DataFrame(arows)
    print(adj.to_string(index=False, float_format=lambda v: f"{v:16,.4f}"))

    # in-category predicted vs observed (calibration by category)
    catcal = []
    for c in CATS:
        m = (df["sfha_cat"] == c).to_numpy()
        catcal.append({"category": c, "n": int(m.sum()),
                       "observed_mean_dollar": float(yd[m].mean()),
                       "S0_pred_mean_dollar": float(S0["pred"][m].mean()),
                       "S1_pred_mean_dollar": float(S1["pred"][m].mean()),
                       "S0_error": float(S0["pred"][m].mean() - yd[m].mean()),
                       "S1_error": float(S1["pred"][m].mean() - yd[m].mean())})
    catcal = pd.DataFrame(catcal)
    print("\n--- in-category calibration (predicted vs observed, dollar scale) ---")
    print(catcal.to_string(index=False, float_format=lambda v: f"{v:16,.0f}"))
    _save(adj.merge(catcal[["category", "S0_pred_mean_dollar", "S0_error",
                            "S1_pred_mean_dollar", "S1_error"]], on="category")
          .assign(note="DIAGNOSTIC ONLY"),
          "d1_part2_sfha_five_bin_adjusted_predictions.csv")

    # ---------------- comparison table ------------------------------
    c0 = calib(pov, yd, S0["pred"], "S0_LINEAR_SFHA")
    c1 = calib(pov, yd, S1["pred"], "S1_FIVE_BIN_SFHA")
    d0, d1 = diagnostics(S0, df, "S0_LINEAR_SFHA"), diagnostics(S1, df, "S1_FIVE_BIN_SFHA")
    tc0 = float(stats.t.ppf(0.975, S0["df_t"]))

    def pack(f, p, cal, dg, tcx, label):
        n, k = f["n"], f["k"]
        return {
            "spec": label, "n": n, "clusters": int(pd.Series(f["cty"]).nunique()),
            "k_params": k,
            "poverty_beta": float(p["coef"]), "poverty_se_cluster": float(p["se"]),
            "poverty_ci_lo": float(p["coef"] - tcx * p["se"]),
            "poverty_ci_hi": float(p["coef"] + tcx * p["se"]),
            "poverty_semi_elast_10pp_pct": 100 * np.expm1(10 * float(p["coef"])),
            "r2": f["r2"], "adj_r2": 1 - (1 - f["r2"]) * (n - 1) / (n - k),
            "log_rmse": float(np.sqrt((f["resid"] ** 2).mean())),
            "log_mae": float(np.abs(f["resid"]).mean()),
            "dollar_rmse": float(np.sqrt(np.mean((yd - f["pred"]) ** 2))),
            "dollar_mae": float(np.mean(np.abs(yd - f["pred"]))),
            "max_poverty_bin_calib_gap": float(cal["abs_error"].max()),
            "mean_poverty_bin_calib_gap": float(cal["abs_error"].mean()),
            "top_poverty_decile_rel_error": float(cal["rel_error"].iloc[-1]),
            "resid_skew": dg["resid_skew"],
            "resid_excess_kurtosis": dg["resid_excess_kurtosis"],
            "koenker_bp_lm": dg["koenker_bp_lm"],
            "max_vif_continuous": dg["max_vif_continuous"],
            "condition_number": dg["condition_number"],
            "duan_factor": f["smear"]}

    cmp = pd.DataFrame([pack(S0, p0, c0, d0, tc0, "S0_LINEAR_SFHA"),
                        pack(S1, p1, c1, d1, tc1, "S1_FIVE_BIN_SFHA")])
    num = cmp.select_dtypes(include=[np.number]).columns
    chg = cmp.loc[1, num] - cmp.loc[0, num]
    cmp = pd.concat([cmp, pd.DataFrame([{"spec": "CHANGE (S1 - S0)", **chg.to_dict()}])],
                    ignore_index=True)
    cmp["note"] = "DIAGNOSTIC ONLY"
    print("\n--- S0 vs S1 comparison ---")
    print(cmp[["spec", "k_params", "poverty_beta", "poverty_semi_elast_10pp_pct",
               "r2", "adj_r2", "dollar_rmse", "dollar_mae",
               "max_poverty_bin_calib_gap", "top_poverty_decile_rel_error",
               "koenker_bp_lm", "duan_factor"]].to_string(
        index=False, float_format=lambda v: f"{v:14.5f}"))
    _save(cmp, "d1_part2_sfha_linear_vs_bins.csv")

    cal_both = c0.merge(c1[["poverty", "predicted", "error"]], on="poverty",
                        suffixes=("_S0", "_S1"))
    cal_both = cal_both.rename(columns={"predicted_S0": "S0_predicted",
                                        "error_S0": "S0_error",
                                        "predicted_S1": "S1_predicted",
                                        "error_S1": "S1_error"})
    cal_both["improvement_abs"] = cal_both["S0_error"].abs() - cal_both["S1_error"].abs()
    _save(cal_both.assign(note="DIAGNOSTIC ONLY"),
          "d1_part2_sfha_five_bin_calibration.csv")

    # ---------------- small-book diagnostic -------------------------
    print("\n" + "=" * 84)
    print("SMALL-BOOK DIAGNOSTIC (descriptive only - policy count NEVER a control)")
    print("=" * 84)
    df["_pcstrat"] = pd.cut(npol, [-np.inf, 5, 10, 25, np.inf],
                            right=False, labels=["<5", "5-9", "10-24", "25+"])
    ct = pd.crosstab(df["_pcstrat"], df["sfha_cat"], normalize="index")
    ctn = pd.crosstab(df["_pcstrat"], df["sfha_cat"])
    print("\n  share of each SFHA category WITHIN policy-count strata:")
    print((100 * ct).to_string(float_format=lambda v: f"{v:8.2f}"))
    print("\n  counts:")
    print(ctn.to_string())
    pcs = ctn.reset_index().melt(id_vars="_pcstrat", var_name="sfha_cat",
                                 value_name="n")
    pcs = pcs.merge((100 * ct).reset_index().melt(id_vars="_pcstrat",
                                                  var_name="sfha_cat",
                                                  value_name="pct_within_stratum"),
                    on=["_pcstrat", "sfha_cat"])
    pcs["note"] = "DESCRIPTIVE ONLY - policy count is not a regression control"
    _save(pcs, "d1_part2_sfha_bins_by_policy_count.csv")

    # ---------------- interior-only shape ---------------------------
    interior_cats = ["LOW_INTERIOR", "MEDIUM_INTERIOR", "HIGH_INTERIOR"]
    ish = adj[adj["category"].isin(interior_cats)][
        ["category", "n", "adj_pred_log", "ci_lo", "ci_hi", "adj_pred_dollar"]].copy()
    obs_int = df[df["sfha_cat"].isin(interior_cats)].groupby(
        "sfha_cat", observed=True)["_lc"].mean().reindex(interior_cats)
    ish["observed_mean_log"] = obs_int.to_numpy()
    mono = (ish["adj_pred_log"].is_monotonic_increasing or
            ish["adj_pred_log"].is_monotonic_decreasing)
    print("\n--- interior-only shape (are LOW -> MED -> HIGH ordered?) ---")
    print(ish.to_string(index=False, float_format=lambda v: f"{v:14.5f}"))
    print(f"  adjusted interior predictions monotone: {mono}")
    ish["monotone_adjusted"] = mono
    ish["note"] = "DIAGNOSTIC ONLY"
    _save(ish, "d1_part2_sfha_interior_shape.csv")

    # ---------------- optional S1a sensitivity ----------------------
    big = df[df["n_policies_y1"] >= 5].reset_index(drop=True)
    yb = np.log(big["cov_sum_y1"].to_numpy(float))
    S1a = fit(big, BASE + [f"cat_{c}" for c in DUMMIES], yb)
    tca = float(stats.t.ppf(0.975, S1a["df_t"]))
    arows2 = []
    for c in DUMMIES:
        i = S1a["names"].index(f"cat_{c}")
        r = S1a["tidy"].iloc[i]
        arows2.append({"category": c, "coef_log": float(r["coef"]),
                       "se_cluster": float(r["se"]),
                       "pct_difference_vs_ref": 100 * np.expm1(float(r["coef"]))})
    print(f"\n--- S1a sensitivity: tracts with >=5 observed policies "
          f"(n={len(big):,}) — DESCRIPTIVE ONLY ---")
    print(pd.DataFrame(arows2).to_string(index=False,
                                         float_format=lambda v: f"{v:12.5f}"))

    # ---------------- retransformation ------------------------------
    print("\n--- retransformation (identical procedure for S0 and S1) ---")
    for lbl, f in (("S0", S0), ("S1", S1)):
        t = pd.DataFrame({"p": pov, "r": f["resid"]})
        t["_b"] = pd.qcut(t["p"].rank(method="first"), NBINS, labels=False)
        gg = t.groupby("_b").agg(sd=("r", lambda x: x.std(ddof=1)),
                                 loc=("r", lambda x: float(np.mean(np.exp(x)))))
        print(f"  {lbl}: global Duan {f['smear']:.4f}   "
              f"local range {gg['loc'].min():.4f}-{gg['loc'].max():.4f}   "
              f"resid SD {gg['sd'].min():.4f}->{gg['sd'].max():.4f}")

    # ---------------- figure ----------------------------------------
    _figure(df, counts, desc, adj, c0, c1, ct,
            os.path.join(FIG_DIR, "sq4_d1_part2_sfha_five_bin_diagnostic.png"))

    print("\n" + "=" * 84)
    print("NO SFHA REPRESENTATION PROMOTED. PRIMARY SPECIFICATION UNCHANGED.")
    print("=" * 84)


def _figure(df, counts, desc, adj, c0, c1, ct, path):
    short = {"NO_SFHA": "No SFHA\n(=0)", "LOW_INTERIOR": "Low\ninterior",
             "MEDIUM_INTERIOR": "Medium\ninterior", "HIGH_INTERIOR": "High\ninterior",
             "ALL_SFHA": "All SFHA\n(=1)"}
    lab = [short[c] for c in CATS]
    fig, ax = plt.subplots(2, 2, figsize=(12.6, 9.4))
    fig.suptitle("Part 2 — SFHA five-category representation", fontsize=13.0, y=0.975)
    fig.text(0.5, 0.943, "empirical composition groups · NOT regulatory SFHA "
             "thresholds · common 63,432-tract sample", ha="center", fontsize=9.0,
             color=GREY)

    a = ax[0, 0]
    a.bar(lab, [counts[c] for c in CATS], color=[ACCENT2, ACCENT, ACCENT, ACCENT, ACCENT2])
    for i, c in enumerate(CATS):
        a.text(i, counts[c], f"{counts[c]:,}\n{counts[c]/len(df):.1%}", ha="center",
               va="bottom", fontsize=7.5, color=GREY)
    a.set_title("A. Tracts per category", fontsize=10.0, loc="left")
    a.set_ylabel("Tracts", fontsize=10.0)
    a.set_ylim(0, counts.max() * 1.22)

    a = ax[0, 1]
    a.plot(lab, desc["mean_log_coverage"], "o-", color=ACCENT, lw=1.8, ms=6,
           label="mean")
    a.plot(lab, desc["median_log_coverage"], "s--", color=ACCENT2, lw=1.5, ms=5,
           label="median")
    a.set_title("B. Observed log(total coverage)", fontsize=10.0, loc="left")
    a.set_ylabel("log(total coverage)", fontsize=10.0)
    a.legend(fontsize=8.0, frameon=False)

    a = ax[1, 0]
    a.bar(lab, desc["median_policies"], color=PURPLE, alpha=0.85)
    for i, c in enumerate(CATS):
        a.text(i, desc.loc[c, "median_policies"],
               f"{desc.loc[c,'median_policies']:.0f}\n<5: {desc.loc[c,'share_lt5_policies']:.0%}",
               ha="center", va="bottom", fontsize=7.5, color=GREY)
    a.set_title("C. Median observed policy count (small-book exposure)",
                fontsize=10.0, loc="left")
    a.set_ylabel("Policies (median)", fontsize=10.0)
    a.set_ylim(0, desc["median_policies"].max() * 1.30)

    a = ax[1, 1]
    xs = np.arange(len(CATS))
    mid = adj["adj_pred_log"].to_numpy()
    a.errorbar(xs, mid, yerr=[mid - adj["ci_lo"], adj["ci_hi"] - mid], fmt="o",
               color=GREEN, ecolor=GREY, capsize=5, ms=7, lw=1.5)
    a.axhline(mid[CATS.index(REF)], color=ACCENT2, lw=1.0, ls=":",
              label=f"reference: {REF}")
    a.set_xticks(xs)
    a.set_xticklabels(lab, fontsize=8.0)
    a.set_title("D. Adjusted predicted log coverage", fontsize=10.0, loc="left")
    a.set_ylabel("adjusted prediction (log)", fontsize=10.0)
    a.legend(fontsize=8.0, frameon=False)
    a.annotate("95% county-clustered CI · no significance stars",
               xy=(0.98, 0.05), xycoords="axes fraction", ha="right", va="bottom",
               fontsize=8.0, color=GREY)

    for x in ax.ravel():
        x.tick_params(labelsize=9.0)
        x.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.015, 1, 0.935])
    fig.text(0.995, 0.005, TAG, ha="right", va="bottom", fontsize=7.5,
             color=ACCENT2, style="italic")
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


if __name__ == "__main__":
    main()
