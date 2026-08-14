"""
SQ4_D1_PART2_FORM_AND_CONTROLS.PY
=================================
**DIAGNOSTIC ONLY - NOT FINAL SQ4 RESULTS.**

SQ4 D1 **PART 2** functional-form and control diagnostic.

AUTHOR-LOCKED AND NOT REOPENED HERE
-----------------------------------
  * D1 architecture is TWO-PART.
  * PART 1 is a binomial logit on any observed NFIP coverage over all eligible
    tracts, State FE, county-clustered, APEs reported, LPM as robustness.
  * PART 2 population is NFIP-POSITIVE eligible tracts.
  * PART-2 RISK ADJUSTMENT: INCLUDE flood_eal, INCLUDE sfha_share,
    EXCLUDE prefirm_share.

`prefirm_share` is NOT in any specification below, and was NOT tested
opportunistically. `_h6_risk_controls()` returns it alongside `sfha_share`; only
`sfha_share` is taken, and the drop is explicit at the merge.

WHAT IS STILL OPEN, AND WHAT THIS SCRIPT IS FOR
-----------------------------------------------
The Part-2 model family and the poverty functional form. The leading candidate is
log(total coverage) OLS + State FE + county-clustered SE with a correct
retransformation for dollar-scale prediction. This script subjects that candidate
to a focused functional-form and control diagnostic. It selects nothing.

TWO MEASURES THAT MUST NOT BE CONFLATED
---------------------------------------
  sfha_share  OBSERVED NFIP POLICY-BOOK COMPOSITION. Share of a tract's in-force
              policies whose rated flood zone begins with A or V, from the
              project's single rated-zone rule in sq2_core.aggregate_outcome_year
              (CT-harmonised entry point). It is NOT an external physical-hazard
              measure, and it is undefined for a tract with no observed policies -
              which is exactly why it belongs to Part 2 and not to Part 1.

  flood_eal   EXTERNAL FLOOD-RISK / EXPECTED-LOSS ADJUSTMENT. FEMA NRI
              FLOOD_EALT = CFLD_EALT + IFLD_EALT, i.e. modelled coastal plus
              inland expected annual loss in dollars, entered as log1p by
              12_SQ4_equity.load_sample(). It is NOT observed loss and NOT a
              policy-book quantity.

NO IMPUTATION. `sfha_share` is never set to 0 for a zero-policy tract; those
tracts are simply not in the Part-2 population.

POLICY COUNT IS NOT A CONTROL. total coverage is approximately policy count times
coverage per policy, so conditioning on the count would mechanically remove most
of the community-level variation the estimand is about. It is a MECHANICAL
CHANNEL / DECOMPOSITION, not confounding adjustment, and is not included.

RUN
---
    python scripts/sq4_d1_part2_form_and_controls.py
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
from scipy import stats

warnings.filterwarnings("ignore")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)

import core_stats                                     # noqa: E402


def _load(fname, alias):
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC, fname))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


eq = _load("12_SQ4_equity.py", "_p2_equity")
rb = _load("12b_SQ4_robustness.py", "_p2_robustness")

FIG_DIR = os.path.join(_ROOT, "output", "figures", "sq4")
TAB_DIR = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics")
TAG = "DIAGNOSTIC - NOT A THESIS FIGURE"
GREY, ACCENT, ACCENT2, PURPLE, GREEN = "#6b7178", "#1f6f8b", "#c1666b", "#7a5195", "#2e7d5b"
ST, SP, SS, SA, STK, SAN = 13.0, 10.0, 9.0, 10.0, 9.0, 8.0
MILLION, NBINS = 1e6, 20

HOUSING = ["owner_share", "mortgage_share"]
SIZE_DEFAULT = "log_pop"
EXCLUDED = "prefirm_share"          # AUTHOR DECISION - never enters a specification


# ===========================================================================
# SAMPLE
# ===========================================================================
def build_part2():
    """Part-2 frame: NFIP-positive eligible tracts, with sfha_share merged in.

    Reuses prepare_analysis_universe() and _h6_risk_controls(); nothing is
    rebuilt. prefirm_share is dropped at the merge, explicitly."""
    du, _ = eq.prepare_analysis_universe()
    risk = eq._h6_risk_controls()                     # fips, sfha_share, prefirm_share
    assert EXCLUDED in risk.columns, "expected _h6_risk_controls to carry prefirm_share"
    risk = risk[["fips", "sfha_share"]]               # <-- prefirm_share DROPPED HERE
    n_uni = len(du)
    d = du.merge(risk, on="fips", how="left")
    pos = d[d["cov_sum_y1"] > 0].copy()
    n_pos = len(pos)
    miss = int(pos["sfha_share"].isna().sum())
    # extra size proxies already present in the ACS join - no new pull
    pos["log_owner_occ"] = np.log1p(pos["owner_occupied"].fillna(0).clip(lower=0))
    pos["log_occ_units"] = np.log1p(pos["tenure_total"].fillna(0).clip(lower=0))
    pos["log_owner_units"] = np.log1p(pos["owner_units_total"].fillna(0).clip(lower=0))
    need = ["poverty_pct"] + HOUSING + [SIZE_DEFAULT, "flood_eal", "sfha_share",
                                        "log_owner_occ", "log_occ_units",
                                        "log_owner_units"]
    frame = pos.dropna(subset=need + ["cov_sum_y1"]).reset_index(drop=True)
    att = {"universe_all_eligible": n_uni, "positive_tracts": n_pos,
           "sfha_missing_in_positive": miss,
           "final_part2_n": len(frame), "dropped": n_pos - len(frame)}
    return frame, att


def design(df, cols):
    sd = pd.get_dummies(df["state_fips"], prefix="state", drop_first=True)
    return eq._design(df, cols, sd)


def fit(df, cols, y):
    X, names = design(df, cols)
    cty = df["fips"].str[:5].to_numpy()
    t = eq.ols(y, X, names, cluster=cty)
    b = np.asarray(t.attrs["beta"], float)
    return {"X": X, "names": names, "cty": cty, "tidy": t, "beta": b,
            "fitted": X @ b, "resid": y - X @ b, "y": y,
            "r2": float(t.attrs["r2"]), "n": int(t.attrs["n"]),
            "k": int(t.attrs["k"]), "df_t": int(t.attrs["df_t"])}


def duan(resid):
    return float(np.mean(np.exp(resid)))


def dollar_pred(f):
    return np.exp(f["fitted"]) * duan(f["resid"])


def bin_calib(pov, obs, pred, nbins=NBINS, label=""):
    d = pd.DataFrame({"p": pov, "o": obs, "f": pred})
    d["_b"] = pd.qcut(d["p"].rank(method="first"), nbins, labels=False)
    g = d.groupby("_b").agg(poverty=("p", "mean"), n=("o", "size"),
                            observed=("o", "mean"),
                            predicted=("f", "mean")).reset_index(drop=True)
    g["error"] = g["predicted"] - g["observed"]
    g["abs_error"] = g["error"].abs()
    g["rel_error"] = g["error"] / g["observed"]
    g["model"] = label
    return g


def semi_elast(b, k):
    return 100.0 * np.expm1(k * b)


def rcs_basis(x, knots):
    """Restricted cubic spline basis (Harrell), k knots -> k-2 columns."""
    k = len(knots)
    t = np.asarray(knots, float)
    out = [x]
    denom = (t[-1] - t[0]) ** (2 / 3)
    for j in range(k - 2):
        def cu(v, kn):
            z = np.clip(v - kn, 0, None)
            return z ** 3
        term = (cu(x, t[j])
                - cu(x, t[-2]) * (t[-1] - t[j]) / (t[-1] - t[-2])
                + cu(x, t[-1]) * (t[-2] - t[j]) / (t[-1] - t[-2]))
        out.append(term / denom)
    return np.column_stack(out[1:])       # drop the linear term (added separately)


def arkes_block(f, label, poverty_col_index):
    n, k = f["X"].shape
    r, fitted = f["resid"], f["fitted"]
    bp = rb.breusch_pagan(r, f["X"])
    mI, mE, mz, mp = core_stats.morans_i_block_residuals(r, f["cty"])
    XtXi = np.linalg.pinv(f["X"].T @ f["X"])
    lev = np.einsum("ij,jk,ik->i", f["X"], XtXi, f["X"])
    s2 = float((r ** 2).sum() / (n - k))
    cook = (r ** 2 / (k * s2)) * (lev / np.clip(1 - lev, 1e-12, None) ** 2)
    dfb = (XtXi[poverty_col_index] @ f["X"].T) * r / np.clip(1 - lev, 1e-12, None)
    return {"model": label, "n": n, "k": k,
            "A1_residual_mean": float(r.mean()),
            "A2_morans_I": mI, "A2_morans_z": mz,
            "A3_skew": float(pd.Series(r).skew()),
            "A3_excess_kurtosis": float(pd.Series(r).kurtosis()),
            "A4_bp_lm": bp["bp_lm"], "A4_bp_df": bp["bp_df"], "A4_bp_p": bp["bp_p"],
            "max_leverage": float(lev.max()), "max_cooks_d": float(cook.max()),
            "n_cooks_gt_1": int((cook > 1).sum()),
            "max_abs_dfbeta_poverty": float(np.abs(dfb).max()),
            "condition_number": float(np.linalg.cond(f["X"])),
            "log_rmse": float(np.sqrt((r ** 2).mean())),
            "log_mae": float(np.abs(r).mean())}


def vifs(df, cols):
    M = df[cols].to_numpy(float)
    out = {}
    for i, nm in enumerate(cols):
        yv = M[:, i]
        Z = np.column_stack([np.ones(len(M)), np.delete(M, i, axis=1)])
        b = np.linalg.lstsq(Z, yv, rcond=None)[0]
        res = yv - Z @ b
        out[nm] = float(1 / max(1 - (1 - res.var() / yv.var()), 1e-12))
    return out


def _stamp(fig):
    fig.text(0.995, 0.005, TAG, ha="right", va="bottom", fontsize=SAN - 0.5,
             color=ACCENT2, style="italic")


def _save(df, name):
    p = os.path.join(TAB_DIR, name)
    df.to_csv(p, index=False)
    print(f"  Saved: {p}")


# ===========================================================================
def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    os.makedirs(TAB_DIR, exist_ok=True)
    t0 = time.time()
    print("=" * 78)
    print("SQ4 D1 PART-2 FUNCTIONAL FORM & CONTROL DIAGNOSTIC")
    print("risk set LOCKED: flood_eal + sfha_share   |   prefirm_share EXCLUDED")
    print("=" * 78)

    df, att = build_part2()
    print(f"\nSAMPLE: {att}")
    y = np.log(df["cov_sum_y1"].to_numpy(float))
    yd = df["cov_sum_y1"].to_numpy(float)
    pov = df["poverty_pct"].to_numpy(float)
    print(f"  positive-coverage tracts in the diagnostic frame: {len(df):,}")
    print(f"  county clusters: {pd.Series(df['fips'].str[:5]).nunique():,}")

    # ---- variable verification -------------------------------------
    print("\n--- sfha_share (OBSERVED POLICY-BOOK COMPOSITION) ---")
    s = df["sfha_share"]
    print(f"  min {s.min():.4f}  p10 {s.quantile(.10):.4f}  p25 {s.quantile(.25):.4f}"
          f"  med {s.median():.4f}  p75 {s.quantile(.75):.4f}  p90 {s.quantile(.90):.4f}"
          f"  max {s.max():.4f}")
    print(f"  fraction exactly 0: {float((s == 0).mean()):.4%}   "
          f"exactly 1: {float((s == 1).mean()):.4%}   missing: {int(s.isna().sum())}")
    print("\n--- flood_eal (EXTERNAL NRI EXPECTED LOSS, entered as log1p) ---")
    fe_raw = df["flood_eal_raw"]
    fe = df["flood_eal"]
    print(f"  RAW  FLOOD_EALT $: min {fe_raw.min():,.1f}  p25 {fe_raw.quantile(.25):,.1f}"
          f"  med {fe_raw.median():,.1f}  p75 {fe_raw.quantile(.75):,.1f}"
          f"  p95 {fe_raw.quantile(.95):,.1f}  max {fe_raw.max():,.1f}")
    print(f"       skew {fe_raw.skew():.3f}   zeros {float((fe_raw == 0).mean()):.3%}"
          f"   missing {int(fe_raw.isna().sum())}")
    print(f"  ENTERED as log1p: min {fe.min():.3f}  med {fe.median():.3f}  "
          f"max {fe.max():.3f}  skew {fe.skew():.3f}")

    # ---- collinearity ----------------------------------------------
    pe = float(np.corrcoef(df["sfha_share"], df["flood_eal"])[0, 1])
    spe = float(stats.spearmanr(df["sfha_share"], df["flood_eal"]).statistic)
    core = ["poverty_pct"] + HOUSING + [SIZE_DEFAULT, "flood_eal", "sfha_share"]
    v = vifs(df, core)
    print(f"\n--- sfha_share x flood_eal ---")
    print(f"  Pearson {pe:+.4f}   Spearman {spe:+.4f}")
    print("  VIF (C3 core): " + "  ".join(f"{a}={b:.2f}" for a, b in v.items()))

    # ---- nested control blocks C0-C3 -------------------------------
    print("\n" + "=" * 78)
    print("NESTED CONTROL BLOCKS C0 -> C3 (nested associational specifications)")
    print("=" * 78)
    blocks = {
        "C0": ["poverty_pct"],
        "C1": ["poverty_pct"] + HOUSING + [SIZE_DEFAULT],
        "C2": ["poverty_pct"] + HOUSING + [SIZE_DEFAULT, "flood_eal"],
        "C3": ["poverty_pct"] + HOUSING + [SIZE_DEFAULT, "flood_eal", "sfha_share"],
    }
    brows, fits = [], {}
    for nm, cols in blocks.items():
        f = fit(df, cols, y)
        fits[nm] = f
        pi = f["names"].index("poverty_pct")
        r = f["tidy"].iloc[pi]
        tc = float(stats.t.ppf(0.975, f["df_t"]))
        pred = np.exp(f["fitted"]) * duan(f["resid"])
        cal = bin_calib(pov, yd, pred, label=nm)
        ab = arkes_block(f, nm, pi)
        vv = vifs(df, cols)
        brows.append({
            "block": nm, "controls": " + ".join(cols[1:]) or "(none)",
            "n": f["n"], "clusters": int(pd.Series(f["cty"]).nunique()),
            "poverty_beta": float(r["coef"]), "se_cluster": float(r["se"]),
            "ci_lo": float(r["coef"] - tc * r["se"]),
            "ci_hi": float(r["coef"] + tc * r["se"]),
            "semi_elast_10pp_pct": semi_elast(float(r["coef"]), 10),
            "r2": f["r2"],
            "adj_r2": 1 - (1 - f["r2"]) * (f["n"] - 1) / (f["n"] - f["k"]),
            "log_rmse": ab["log_rmse"], "log_mae": ab["log_mae"],
            "dollar_rmse": float(np.sqrt(np.mean((yd - pred) ** 2))),
            "dollar_mae": float(np.mean(np.abs(yd - pred))),
            "max_bin_calib_gap_usd": float(cal["abs_error"].max()),
            "resid_skew": ab["A3_skew"], "resid_excess_kurtosis": ab["A3_excess_kurtosis"],
            "bp_lm": ab["A4_bp_lm"], "max_vif": max(vv.values()),
            "condition_number": ab["condition_number"],
            "duan_factor": duan(f["resid"])})
        print(f"  {nm}: beta {r['coef']:+.6f} (se {r['se']:.6f})  "
              f"+10pp {semi_elast(float(r['coef']), 10):+.3f}%  R2 {f['r2']:.4f}  "
              f"$MAE {np.mean(np.abs(yd - pred)):,.0f}  "
              f"maxgap {cal['abs_error'].max() / MILLION:.3f}$M")
    bl = pd.DataFrame(brows)
    bl["note"] = "DIAGNOSTIC ONLY - nested associational specifications, not causal"
    _save(bl, "d1_part2_control_block_comparison.csv")

    b0 = bl.loc[bl["block"] == "C0", "poverty_beta"].iloc[0]
    b3 = bl.loc[bl["block"] == "C3", "poverty_beta"].iloc[0]
    print(f"\n  poverty association attenuates from {semi_elast(b0, 10):+.3f}% (C0) "
          f"to {semi_elast(b3, 10):+.3f}% (C3) per +10pp, after adjustment")

    # ---- size-control audit ----------------------------------------
    print("\n" + "=" * 78)
    print("TRACT-SIZE CONTROL AUDIT (existing ACS variables only)")
    print("=" * 78)
    npol = df["n_policies_y1"].to_numpy(float)
    size_rows = []
    for nm, col, defn in (
            ("S1 log_pop", "log_pop", "log1p(NRI POPULATION)"),
            ("S2a log_owner_occ", "log_owner_occ", "log1p(ACS B25003_002E owner-occupied units)"),
            ("S2b log_occ_units", "log_occ_units", "log1p(ACS B25003_001E occupied housing units)"),
            ("S2c log_owner_units", "log_owner_units", "log1p(ACS B25091_001E owner units)")):
        cols = ["poverty_pct"] + HOUSING + [col, "flood_eal", "sfha_share"]
        f = fit(df, cols, y)
        pi = f["names"].index("poverty_pct")
        r = f["tidy"].iloc[pi]
        pred = np.exp(f["fitted"]) * duan(f["resid"])
        cal = bin_calib(pov, yd, pred, label=nm)
        size_rows.append({
            "spec": nm, "size_variable": col, "definition": defn,
            "missing": int(df[col].isna().sum()),
            "corr_with_policy_count": float(np.corrcoef(df[col], np.log1p(npol))[0, 1]),
            "corr_with_log_coverage": float(np.corrcoef(df[col], y)[0, 1]),
            "corr_with_poverty": float(np.corrcoef(df[col], pov)[0, 1]),
            "poverty_beta": float(r["coef"]),
            "semi_elast_10pp_pct": semi_elast(float(r["coef"]), 10),
            "r2": f["r2"], "dollar_mae": float(np.mean(np.abs(yd - pred))),
            "max_bin_calib_gap_usd": float(cal["abs_error"].max())})
        print(f"  {nm:20s} corr(policy count) {size_rows[-1]['corr_with_policy_count']:+.4f}"
              f"  R2 {f['r2']:.4f}  +10pp {semi_elast(float(r['coef']), 10):+.3f}%"
              f"  $MAE {size_rows[-1]['dollar_mae']:,.0f}")
    # S3: both, only if not collinear
    both = ["poverty_pct"] + HOUSING + ["log_pop", "log_owner_occ", "flood_eal",
                                        "sfha_share"]
    vb = vifs(df, both)
    f_both = fit(df, both, y)
    pi = f_both["names"].index("poverty_pct")
    rb_ = f_both["tidy"].iloc[pi]
    pred_b = np.exp(f_both["fitted"]) * duan(f_both["resid"])
    size_rows.append({
        "spec": "S3 both", "size_variable": "log_pop + log_owner_occ",
        "definition": "both size proxies", "missing": 0,
        "corr_with_policy_count": np.nan, "corr_with_log_coverage": np.nan,
        "corr_with_poverty": np.nan, "poverty_beta": float(rb_["coef"]),
        "semi_elast_10pp_pct": semi_elast(float(rb_["coef"]), 10),
        "r2": f_both["r2"], "dollar_mae": float(np.mean(np.abs(yd - pred_b))),
        "max_bin_calib_gap_usd": float(bin_calib(pov, yd, pred_b)["abs_error"].max())})
    print(f"  S3 both              max VIF {max(vb.values()):.2f}  R2 {f_both['r2']:.4f}"
          f"  +10pp {semi_elast(float(rb_['coef']), 10):+.3f}%")
    sz = pd.DataFrame(size_rows)
    sz["note"] = "DIAGNOSTIC ONLY - no new ACS pull; existing variables only"
    _save(sz, "d1_part2_size_control_comparison.csv")

    # ---- functional form on C3 -------------------------------------
    print("\n" + "=" * 78)
    print("POVERTY FUNCTIONAL FORM, ON THE C3 CONTROL SET")
    print("=" * 78)
    C3 = blocks["C3"]
    centre = float(np.median(pov))
    print(f"  centring poverty at the sample MEDIAN = {centre:.4f}% "
          f"(median chosen over mean: poverty is right-skewed, skew "
          f"{float(pd.Series(pov).skew()):.3f})")
    d2 = df.copy()
    d2["poverty_c"] = pov - centre
    d2["poverty_c2"] = d2["poverty_c"] ** 2

    F = {}
    F["F1 linear"] = fits["C3"]
    cols_q = ["poverty_c", "poverty_c2"] + HOUSING + [SIZE_DEFAULT, "flood_eal",
                                                      "sfha_share"]
    F["F2 quadratic"] = fit(d2, cols_q, y)
    knots = np.percentile(pov, [5, 35, 65, 95])
    print(f"  spline knots (conventional 5/35/65/95 quantiles): "
          f"{np.round(knots, 3)}")
    S = rcs_basis(pov, knots)
    d3 = df.copy()
    for j in range(S.shape[1]):
        d3[f"rcs{j + 1}"] = S[:, j]
    cols_s = ["poverty_pct"] + [f"rcs{j + 1}" for j in range(S.shape[1])] + \
        HOUSING + [SIZE_DEFAULT, "flood_eal", "sfha_share"]
    F["F3 spline(4 knots)"] = fit(d3, cols_s, y)

    frows, cals = [], {}
    for nm, f in F.items():
        pred = np.exp(f["fitted"]) * duan(f["resid"])
        cal = bin_calib(pov, yd, pred, label=nm)
        cals[nm] = cal
        hi = cal[cal["poverty"] > 10]
        hi20 = cal[cal["poverty"] > 20]
        top = cal.iloc[-1]
        ab = arkes_block(f, nm, 0)
        frows.append({
            "form": nm, "n": f["n"], "k": f["k"], "r2": f["r2"],
            "adj_r2": 1 - (1 - f["r2"]) * (f["n"] - 1) / (f["n"] - f["k"]),
            "log_rmse": ab["log_rmse"], "log_mae": ab["log_mae"],
            "dollar_rmse": float(np.sqrt(np.mean((yd - pred) ** 2))),
            "dollar_mae": float(np.mean(np.abs(yd - pred))),
            "max_bin_abs_error_usd": float(cal["abs_error"].max()),
            "mean_bin_abs_error_usd": float(cal["abs_error"].mean()),
            "rmse_of_binned_means_usd": float(np.sqrt((cal["error"] ** 2).mean())),
            "max_abs_error_above_10pct_pov": float(hi["abs_error"].max()),
            "max_abs_error_above_20pct_pov": float(hi20["abs_error"].max()),
            "top_decile_rel_error": float(top["rel_error"]),
            "resid_skew": ab["A3_skew"],
            "resid_excess_kurtosis": ab["A3_excess_kurtosis"],
            "bp_lm": ab["A4_bp_lm"], "duan_factor": duan(f["resid"])})
        print(f"  {nm:20s} R2 {f['r2']:.5f}  $MAE {frows[-1]['dollar_mae']:,.0f}  "
              f"maxgap {frows[-1]['max_bin_abs_error_usd'] / MILLION:.3f}$M  "
              f">20% pov gap {frows[-1]['max_abs_error_above_20pct_pov'] / MILLION:.3f}$M"
              f"  top-decile rel {frows[-1]['top_decile_rel_error']:+.3f}")
    ff = pd.DataFrame(frows)
    ff["note"] = "DIAGNOSTIC ONLY - form not chosen by p-value"
    _save(ff, "d1_part2_functional_form_comparison.csv")

    # quadratic term detail
    qi = F["F2 quadratic"]["names"].index("poverty_c2")
    qr = F["F2 quadratic"]["tidy"].iloc[qi]
    print(f"  quadratic term: {qr['coef']:+.3e} (se {qr['se']:.3e}, p {qr['p']:.2e}) "
          f"- NOT the deciding evidence")

    _save(pd.concat(list(cals.values()), ignore_index=True),
          "d1_part2_calibration_by_poverty_bin.csv")

    # ---- retransformation ------------------------------------------
    print("\n" + "=" * 78)
    print("RETRANSFORMATION (Duan smearing) UNDER C3")
    print("=" * 78)
    fC3 = fits["C3"]
    g_fac = duan(fC3["resid"])
    t = pd.DataFrame({"p": pov, "r": fC3["resid"], "yhat": np.exp(fC3["fitted"]),
                      "y": yd})
    t["_b"] = pd.qcut(t["p"].rank(method="first"), NBINS, labels=False)
    sm = t.groupby("_b").apply(lambda x: pd.Series({
        "poverty": x["p"].mean(), "resid_sd": x["r"].std(ddof=1),
        "local_smear": float(np.mean(np.exp(x["r"]))),
        "observed": x["y"].mean(),
        "pred_global": float(np.mean(x["yhat"]) * g_fac),
        "pred_local": float(np.mean(x["yhat"] * np.mean(np.exp(x["r"]))))}),
        include_groups=False).reset_index(drop=True)
    sm["gap_global"] = sm["pred_global"] - sm["observed"]
    sm["gap_local"] = sm["pred_local"] - sm["observed"]
    print(f"  global Duan factor {g_fac:.4f}   local range "
          f"{sm['local_smear'].min():.4f}-{sm['local_smear'].max():.4f}")
    print(f"  residual SD by poverty: {sm['resid_sd'].min():.4f} -> "
          f"{sm['resid_sd'].max():.4f}")
    print(f"  max |gap| global {sm['gap_global'].abs().max() / MILLION:.3f}$M   "
          f"local {sm['gap_local'].abs().max() / MILLION:.3f}$M")
    sm["note"] = "DIAGNOSTIC ONLY"
    _save(sm, "d1_part2_retransformation_diagnostic.csv")

    # ---- sfha / eal diagnostics ------------------------------------
    sq = pd.DataFrame([{
        "variable": "sfha_share",
        "definition": ("share of a tract's in-force policies with ratedFloodZone "
                       "LIKE 'A%' OR 'V%' (project D-zone rule)"),
        "source": "sq2_core.aggregate_outcome_year_ct_harmonised (CT-harmonised)",
        "year": int(eq.YEAR), "denominator": "all in-force policies in the tract",
        "kind": "OBSERVED NFIP POLICY-BOOK COMPOSITION (not external hazard)",
        "n": len(df), "missing_in_part2": int(df["sfha_share"].isna().sum()),
        "min": float(s.min()), "p10": float(s.quantile(.10)),
        "p25": float(s.quantile(.25)), "median": float(s.median()),
        "p75": float(s.quantile(.75)), "p90": float(s.quantile(.90)),
        "max": float(s.max()), "frac_zero": float((s == 0).mean()),
        "frac_one": float((s == 1).mean()),
        "corr_with_flood_eal": pe, "spearman_with_flood_eal": spe,
        "vif_in_C3": v["sfha_share"]}])
    _save(sq, "d1_part2_sfha_diagnostic.csv")

    fq = pd.DataFrame([{
        "variable": "flood_eal",
        "definition": "FEMA NRI FLOOD_EALT = CFLD_EALT + IFLD_EALT (modelled EAL, $)",
        "source": "08_NRI.py -> nri_flood_index_tract; entered by load_sample()",
        "transformation_as_entered": "log1p(FLOOD_EALT)",
        "kind": "EXTERNAL FLOOD-RISK / EXPECTED-LOSS ADJUSTMENT (not observed loss)",
        "raw_min": float(fe_raw.min()), "raw_p25": float(fe_raw.quantile(.25)),
        "raw_median": float(fe_raw.median()), "raw_p75": float(fe_raw.quantile(.75)),
        "raw_p95": float(fe_raw.quantile(.95)), "raw_max": float(fe_raw.max()),
        "raw_skew": float(fe_raw.skew()), "raw_frac_zero": float((fe_raw == 0).mean()),
        "raw_missing": int(fe_raw.isna().sum()),
        "entered_min": float(fe.min()), "entered_median": float(fe.median()),
        "entered_max": float(fe.max()), "entered_skew": float(fe.skew()),
        "corr_with_sfha": pe, "vif_in_C3": v["flood_eal"]}])
    _save(fq, "d1_part2_flood_eal_diagnostic.csv")

    _save(pd.DataFrame([{"pearson": pe, "spearman": spe,
                         **{f"vif_{a}": b for a, b in v.items()},
                         "condition_number_C3": float(np.linalg.cond(fits["C3"]["X"])),
                         "note": "correlation alone is not a reason to drop either"}]),
          "d1_part2_sfha_eal_collinearity.csv")

    roles = pd.DataFrame([
        {"control": "poverty_pct", "role": "key regressor",
         "source": "ACS below_poverty / poverty_total x100",
         "interpretation": "tract poverty rate, percentage points"},
        {"control": "owner_share", "role": "housing/tenure composition",
         "source": "ACS B25003_002E / B25003_001E",
         "interpretation": "owner-occupied share of occupied units"},
        {"control": "mortgage_share", "role": "housing/financing composition",
         "source": "ACS B25091_002E / B25091_001E",
         "interpretation": "mortgaged share of owner units; NOT mandatory-purchase status"},
        {"control": SIZE_DEFAULT, "role": "tract market-size / exposure adjustment",
         "source": "log1p(NRI POPULATION)",
         "interpretation": "scale of the tract; outcome is a tract TOTAL"},
        {"control": "flood_eal", "role": "external flood-risk adjustment",
         "source": "NRI FLOOD_EALT (CFLD+IFLD), entered log1p",
         "interpretation": "modelled expected annual loss; NOT observed loss"},
        {"control": "sfha_share", "role": "observed NFIP flood-zone composition",
         "source": "sq2_core rated-zone rule over the tract policy book",
         "interpretation": "policy-book composition; NOT an external hazard measure"},
        {"control": "State FE", "role": "State-level fixed differences",
         "source": "state_fips indicators",
         "interpretation": "identifies from within-State tract variation"},
        {"control": EXCLUDED, "role": "EXCLUDED BY AUTHOR DECISION",
         "source": "-", "interpretation": "not included and not tested here"},
        {"control": "n_policies (NOT USED)", "role": "MECHANICAL CHANNEL / DECOMPOSITION",
         "source": "-",
         "interpretation": "conditioning would mechanically remove the estimand's variation"},
    ])
    _save(roles, "d1_part2_control_roles.csv")

    # ---- leave-one-state-out on the leading candidate ---------------
    print("\n" + "=" * 78)
    print("LEAVE-ONE-STATE-OUT (leading candidate: C3, linear poverty)")
    print("=" * 78)
    st = df["state_fips"].to_numpy()
    base10 = semi_elast(b3, 10)
    lrows = []
    for sname in pd.unique(st):
        m = st != sname
        sub = df[m]
        fs = fit(sub, C3, np.log(sub["cov_sum_y1"].to_numpy(float)))
        bb = fs["tidy"].iloc[fs["names"].index("poverty_pct")]["coef"]
        lrows.append({"state": sname, "n_dropped": int((~m).sum()),
                      "poverty_beta": float(bb),
                      "semi_elast_10pp_pct": semi_elast(float(bb), 10),
                      "pct_change_vs_base": 100 * (semi_elast(float(bb), 10) - base10) / abs(base10)})
    loo = pd.DataFrame(lrows)
    print(f"  baseline +10pp {base10:+.4f}%")
    for sname in ("12", "22", "48", "06", "36"):
        r = loo[loo["state"] == sname]
        if len(r):
            r = r.iloc[0]
            print(f"    drop {sname}: {r['semi_elast_10pp_pct']:+.4f}%  "
                  f"({r['pct_change_vs_base']:+.2f}%)")
    w = loo.iloc[loo["pct_change_vs_base"].abs().argmax()]
    print(f"  largest swing {w['pct_change_vs_base']:+.2f}% (State {w['state']})")
    loo["note"] = "DIAGNOSTIC ONLY - model not selected on Florida sensitivity"
    _save(loo, "d1_part2_leave_one_state_out.csv")

    # ---- assumption table for the leading candidate ----------------
    ab3 = arkes_block(fC3, "C3 linear poverty (leading candidate)",
                      fC3["names"].index("poverty_pct"))
    calC3 = cals["F1 linear"]
    ab3.update({
        "A5_status": "NOT DIRECTLY TESTABLE",
        "A5_note": "conditional exogeneity not assessable from residuals; associational",
        "max_vif": max(v.values()), "duan_factor": g_fac,
        "dollar_rmse": float(np.sqrt(np.mean((yd - np.exp(fC3["fitted"]) * g_fac) ** 2))),
        "dollar_mae": float(np.mean(np.abs(yd - np.exp(fC3["fitted"]) * g_fac))),
        "max_bin_calib_gap_usd": float(calC3["abs_error"].max()),
        "loo_max_pct_change": float(w["pct_change_vs_base"]),
        "note": "DIAGNOSTIC ONLY - NOT FINAL SQ4 RESULTS"})
    _save(pd.DataFrame([ab3]), "d1_part2_final_candidate_assumptions.csv")

    # ===================== FIGURES ==================================
    print("\n--- FIGURES ---")
    _fig_form(df, pov, y, yd, F, cals, centre, os.path.join(
        FIG_DIR, "sq4_d1_part2_functional_form.png"))
    _fig_blocks(bl, os.path.join(FIG_DIR, "sq4_d1_part2_control_blocks.png"))
    _fig_risk(df, y, pe, calC3, os.path.join(
        FIG_DIR, "sq4_d1_part2_risk_controls.png"))
    _fig_final(fC3, pov, os.path.join(
        FIG_DIR, "sq4_d1_part2_final_candidate_diagnostics.png"))

    print(f"\nRuntime {time.time() - t0:.0f}s")
    print("=" * 78)
    print("PART-2 FORM/CONTROL DIAGNOSTIC COMPLETE - NO MODEL PROMOTED.")
    print("=" * 78)


def _fig_form(df, pov, y, yd, F, cals, centre, path):
    fig, ax = plt.subplots(2, 2, figsize=(12.4, 9.4))
    fig.suptitle("Part 2 — poverty functional form on the C3 control set",
                 fontsize=ST, y=0.975)
    fig.text(0.5, 0.943, "NFIP-positive tracts · log(total coverage) · "
             "risk set = flood_eal + sfha_share", ha="center", fontsize=SS, color=GREY)

    d = pd.DataFrame({"p": pov, "y": y})
    d["_b"] = pd.qcut(d["p"].rank(method="first"), NBINS, labels=False)
    g = d.groupby("_b").agg(p=("p", "mean"), m=("y", "mean"),
                            md=("y", "median")).reset_index(drop=True)
    a = ax[0, 0]
    a.plot(g["p"], g["m"], "o-", color=ACCENT, lw=1.7, ms=5, label="mean")
    a.plot(g["p"], g["md"], "s--", color=ACCENT2, lw=1.4, ms=4, label="median")
    a.set_title("A. Binned log coverage vs poverty", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%), bin mean", fontsize=SA)
    a.set_ylabel("log(total coverage)", fontsize=SA)
    a.legend(fontsize=SAN, frameon=False)

    a = ax[0, 1]
    grid = np.linspace(np.percentile(pov, 1), np.percentile(pov, 99), 120)
    lin = F["F1 linear"]
    bl_ = lin["beta"][lin["names"].index("poverty_pct")]
    a.plot(grid, bl_ * (grid - centre), "-", color=ACCENT, lw=2.0, label="linear")
    q = F["F2 quadratic"]
    b1 = q["beta"][q["names"].index("poverty_c")]
    b2 = q["beta"][q["names"].index("poverty_c2")]
    a.plot(grid, b1 * (grid - centre) + b2 * (grid - centre) ** 2, "--",
           color=GREEN, lw=2.0, label="quadratic")
    a.axvline(centre, color=GREY, lw=0.8, ls=":")
    a.set_title("B. Fitted poverty contribution (centred)", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%)", fontsize=SA)
    a.set_ylabel("contribution to log(coverage)", fontsize=SA)
    a.legend(fontsize=SAN, frameon=False)

    a = ax[1, 0]
    sp_ = F["F3 spline(4 knots)"]
    bsp = sp_["beta"]
    nsp = sp_["names"]
    lin_i = nsp.index("poverty_pct")
    rcs_idx = [nsp.index(n) for n in nsp if n.startswith("rcs")]
    knots = np.percentile(pov, [5, 35, 65, 95])
    Sg = rcs_basis(grid, knots)
    contrib = bsp[lin_i] * grid + Sg @ bsp[rcs_idx]
    a.plot(grid, contrib - contrib.mean(), "-", color=PURPLE, lw=2.0, label="spline")
    a.plot(grid, bl_ * grid - (bl_ * grid).mean(), "--", color=ACCENT, lw=1.5,
           label="linear")
    a.set_title("C. Restricted cubic spline vs linear", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%)", fontsize=SA)
    a.set_ylabel("contribution (centred)", fontsize=SA)
    a.legend(fontsize=SAN, frameon=False)

    a = ax[1, 1]
    for (nm, cal), col in zip(cals.items(), (ACCENT, GREEN, PURPLE)):
        a.plot(cal["poverty"], cal["error"] / MILLION, "o-", color=col, lw=1.5,
               ms=4, label=nm)
    a.axhline(0, color=GREY, lw=0.9)
    a.set_title("D. Dollar calibration error by poverty bin", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%), bin mean", fontsize=SA)
    a.set_ylabel("predicted − observed ($ millions)", fontsize=SA)
    a.legend(fontsize=SAN, frameon=False)

    for x in ax.ravel():
        x.tick_params(labelsize=STK)
        x.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.015, 1, 0.935])
    _stamp(fig)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


def _fig_blocks(bl, path):
    fig, ax = plt.subplots(figsize=(9.0, 5.4))
    xs = np.arange(len(bl))
    lo = 100 * np.expm1(10 * bl["ci_lo"])
    hi = 100 * np.expm1(10 * bl["ci_hi"])
    mid = bl["semi_elast_10pp_pct"]
    ax.errorbar(xs, mid, yerr=[mid - lo, hi - mid], fmt="o", color=ACCENT,
                ecolor=GREY, capsize=4, ms=7, lw=1.4)
    ax.axhline(0, color=GREY, lw=0.9)
    ax.set_xticks(xs)
    ax.set_xticklabels([f"{r['block']}\n{r['controls'][:34]}" for _, r in bl.iterrows()],
                       fontsize=SAN - 0.5)
    ax.set_ylabel("Poverty association per +10 pp\n(% change in total coverage)",
                  fontsize=SA)
    ax.set_title("Part 2 — nested associational specifications C0 → C3",
                 fontsize=ST, loc="left")
    ax.annotate("95% county-clustered CI · no significance stars\n"
                "later blocks are NOT 'better controlled'",
                xy=(0.98, 0.06), xycoords="axes fraction", ha="right", va="bottom",
                fontsize=SAN, color=GREY)
    ax.tick_params(labelsize=STK)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    _stamp(fig)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


def _fig_risk(df, y, pe, cal, path):
    fig, ax = plt.subplots(2, 2, figsize=(12.4, 9.4))
    fig.suptitle("Part 2 — risk controls: sfha_share and flood_eal",
                 fontsize=ST, y=0.975)
    fig.text(0.5, 0.943, "policy-book composition vs external expected loss — "
             "distinct measures, both retained", ha="center", fontsize=SS, color=GREY)

    a = ax[0, 0]
    a.hist(df["sfha_share"], bins=50, color=ACCENT, alpha=0.85)
    a.set_title("A. sfha_share distribution", fontsize=SP, loc="left")
    a.set_xlabel("share of policies in A/V zones", fontsize=SA)
    a.set_ylabel("Tracts", fontsize=SA)

    a = ax[0, 1]
    d = pd.DataFrame({"s": df["sfha_share"].to_numpy(float), "y": y})
    d["_b"] = pd.qcut(d["s"].rank(method="first"), NBINS, labels=False)
    g = d.groupby("_b").agg(s=("s", "mean"), m=("y", "mean")).reset_index(drop=True)
    a.plot(g["s"], g["m"], "o-", color=ACCENT, lw=1.7, ms=5)
    a.set_title("B. log coverage by sfha_share bin", fontsize=SP, loc="left")
    a.set_xlabel("sfha_share, bin mean", fontsize=SA)
    a.set_ylabel("log(total coverage)", fontsize=SA)

    a = ax[1, 0]
    a.scatter(df["flood_eal"], df["sfha_share"], s=2.0, alpha=0.08, linewidths=0,
              color=PURPLE, rasterized=True)
    a.set_title(f"C. flood_eal x sfha_share  (Pearson {pe:+.3f})",
                fontsize=SP, loc="left")
    a.set_xlabel("flood_eal = log1p(NRI FLOOD_EALT)", fontsize=SA)
    a.set_ylabel("sfha_share", fontsize=SA)

    a = ax[1, 1]
    a.plot(cal["poverty"], cal["error"] / MILLION, "o-", color=ACCENT2, lw=1.7, ms=5)
    a.axhline(0, color=GREY, lw=0.9)
    a.set_title("D. C3 residual calibration by poverty bin", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%), bin mean", fontsize=SA)
    a.set_ylabel("predicted − observed ($ millions)", fontsize=SA)

    for x in ax.ravel():
        x.tick_params(labelsize=STK)
        x.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.015, 1, 0.935])
    _stamp(fig)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


def _fig_final(f, pov, path):
    r, fit_ = f["resid"], f["fitted"]
    fig, ax = plt.subplots(2, 2, figsize=(12.4, 9.4))
    fig.suptitle("Part 2 leading candidate — C3, linear poverty, log outcome",
                 fontsize=ST, y=0.975)
    fig.text(0.5, 0.943, "DIAGNOSTIC CANDIDATE ONLY — Part-2 family not selected",
             ha="center", fontsize=SS, color=ACCENT2)

    a = ax[0, 0]
    a.scatter(fit_, r, s=2.0, alpha=0.08, linewidths=0, color=ACCENT, rasterized=True)
    a.axhline(0, color=ACCENT2, lw=1.0)
    a.set_title("A. Residual vs fitted (log scale)", fontsize=SP, loc="left")
    a.set_xlabel("Fitted log(coverage)", fontsize=SA)
    a.set_ylabel("Residual", fontsize=SA)

    a = ax[0, 1]
    a.scatter(fit_, np.sqrt(np.abs(r)), s=2.0, alpha=0.08, linewidths=0,
              color=ACCENT, rasterized=True)
    a.set_title("B. Scale-location", fontsize=SP, loc="left")
    a.set_xlabel("Fitted log(coverage)", fontsize=SA)
    a.set_ylabel(r"$\sqrt{|residual|}$", fontsize=SA)

    a = ax[1, 0]
    rng = np.random.default_rng(42)
    samp = np.sort(r if len(r) <= 40000 else rng.choice(r, 40000, replace=False))
    q = stats.norm.ppf((np.arange(1, len(samp) + 1) - 0.5) / len(samp))
    a.scatter(q, samp, s=3.0, alpha=0.35, linewidths=0, color=ACCENT)
    sd = r.std(ddof=1)
    a.plot([q.min(), q.max()], [q.min() * sd, q.max() * sd], color=ACCENT2, lw=1.2)
    a.set_title("C. Normal QQ (diagnostic, not a test)", fontsize=SP, loc="left")
    a.set_xlabel("Theoretical normal quantile", fontsize=SA)
    a.set_ylabel("Residual quantile", fontsize=SA)

    a = ax[1, 1]
    b = f["beta"][f["names"].index("poverty_pct")]
    cpr = r + b * pov
    d = pd.DataFrame({"p": pov, "c": cpr})
    d["_b"] = pd.qcut(d["p"].rank(method="first"), NBINS, labels=False)
    g = d.groupby("_b").agg(p=("p", "mean"), c=("c", "mean")).reset_index(drop=True)
    a.scatter(pov, cpr, s=1.5, alpha=0.05, linewidths=0, color="#b8c1c8",
              rasterized=True)
    a.plot(g["p"], g["c"], "o-", color=PURPLE, lw=1.8, ms=5, label="binned mean")
    a.plot(g["p"], b * g["p"], "-", color=ACCENT2, lw=1.4, label="fitted linear")
    span = np.concatenate([g["c"].to_numpy(), (b * g["p"]).to_numpy()])
    pad = 0.6 * np.ptp(span)
    a.set_ylim(span.min() - pad, span.max() + pad)
    a.set_title("D. Component-plus-residual, poverty", fontsize=SP, loc="left")
    a.set_xlabel("Poverty rate (%)", fontsize=SA)
    a.set_ylabel("Component + residual (log)", fontsize=SA)
    a.legend(fontsize=SAN, frameon=False)
    a.annotate("y-view clipped; no observation removed", xy=(0.03, 0.05),
               xycoords="axes fraction", ha="left", va="bottom", fontsize=SAN,
               color=GREY)

    for x in ax.ravel():
        x.tick_params(labelsize=STK)
        x.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.015, 1, 0.935])
    _stamp(fig)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


if __name__ == "__main__":
    main()
