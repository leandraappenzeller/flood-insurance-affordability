"""
SQ4_D1_FINAL_PARSIMONIOUS.PY
============================
**DIAGNOSTIC ONLY - NOTHING PROMOTED, NOTHING FROZEN, NO CANONICAL WRITES.**

FINAL model-specification audit for SQ4 D1 before canonical implementation.

THREE SPECIFICATIONS, BOTH PARTS
--------------------------------
    D0  poverty + State FE                              (diagnostic only)
    B0  poverty + log_owner_occ + State FE              (BASE MODEL)
    B1  poverty + log_owner_occ + flood_eal + State FE  (FINAL PRIMARY)

    PART 1  any_nfip (all eligible tracts)          binomial logit, APEs
    PART 2  log(total coverage) (positive tracts)   OLS + Duan retransformation

    Inference in both parts: county-clustered.

EXCLUDED FROM PRIMARY, AND NOT RE-MODELLED HERE
-----------------------------------------------
owner_share, mortgage_share, log_pop, sfha_share, prefirm_share, observed
policy count. `sfha_share` is CLOSED for this audit: no Base+sfha, no
Base+risk+sfha, no five-bin rerun. Two clearly labelled sensitivities only —
a log_pop size-proxy check and a legacy owner_share/mortgage_share check —
neither of which may select the final model.

WHY sfha_share IS NOT PRIMARY (documented, not re-litigated)
-----------------------------------------------------------
1. constructed from the observed NFIP policy book;
2. not an external tract-level physical-risk measure;
3. undefined for zero-policy tracts;
4. its 0/1 boundaries are strongly associated with small policy books;
5. flexible representations largely captured policy-book-size structure;
6. external flood risk is already adjusted explicitly via NRI flood EAL.

`flood_eal` and `sfha_share` do NOT measure the same thing. The primary model
adjusts for EXTERNAL MODELLED FLOOD RISK using flood expected annual loss, while
observed NFIP policy-book flood-zone composition is excluded from the primary
adjustment set.

CONSEQUENCE OF DROPPING sfha_share
----------------------------------
Every B1 covariate is observed for EVERY eligible tract, so the two-part
recombination E[Y|X] = Pr(Y>0|X) x E[Y|Y>0,X] becomes feasible on the full
population - which it was not while sfha_share was in the model. The 583
positive tracts previously lost to missing sfha_share are RESTORED to Part 2.

Zero coverage is an observed market state, NOT censoring. No Tobit terminology.

RUN
---
    python scripts/sq4_d1_final_parsimonious.py [n_boot]
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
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
import core_stats                                        # noqa: E402


def _load(f, a):
    s = importlib.util.spec_from_file_location(a, os.path.join(_SRC, f))
    m = importlib.util.module_from_spec(s)
    sys.modules[a] = m
    s.loader.exec_module(m)
    return m


eq = _load("11_SQ3_equity.py", "_fin_eq")
rb = _load("11b_SQ3_robustness.py", "_fin_rb")

FIG = os.path.join(_ROOT, "output", "figures", "sq4")
TAB = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics", "d1_final")
TAG = "DIAGNOSTIC - NOT A THESIS FIGURE"
GREY, ACC, ACC2, PUR, GRN = "#6b7178", "#1f6f8b", "#c1666b", "#7a5195", "#2e7d5b"
MILLION, NBINS, SEED = 1e6, 20, 42
SPECS = {"D0": ["poverty_pct"],
         "B0": ["poverty_pct", "log_owner_occ"],
         "B1": ["poverty_pct", "log_owner_occ", "flood_eal"]}
N_BOOT = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
FIGS_ONLY = os.environ.get("D1_FIGS_ONLY") == "1"


def _save(d, n):
    if FIGS_ONLY:
        return
    d.to_csv(os.path.join(TAB, n), index=False)
    print(f"  Saved: {n}")


def design(df, cols):
    sd = pd.get_dummies(df["state_fips"], prefix="state", drop_first=True)
    return eq._design(df, cols, sd)


def ols_fit(df, cols, y):
    X, nm = design(df, cols)
    cty = df["fips"].str[:5].to_numpy()
    t = eq.ols(y, X, nm, cluster=cty)
    b = np.asarray(t.attrs["beta"], float)
    fit = X @ b
    res = y - fit
    sme = float(np.mean(np.exp(res)))
    return {"X": X, "names": nm, "cty": cty, "tidy": t, "beta": b, "fitted": fit,
            "resid": res, "smear": sme, "pred": np.exp(fit) * sme,
            "r2": float(t.attrs["r2"]), "n": int(t.attrs["n"]),
            "k": int(t.attrs["k"]), "df_t": int(t.attrs["df_t"])}


def logit_fit(df, cols, y):
    X, nm = design(df, cols)
    cty = df["fips"].str[:5].to_numpy()
    r = sm.GLM(y, X, family=sm.families.Binomial()).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(cty)[0]})
    return {"res": r, "X": X, "names": nm, "cty": cty,
            "mu": np.asarray(r.fittedvalues, float)}


def ape(res, X, i):
    """Average partial effect + delta-method SE on the CLUSTER covariance."""
    b = np.asarray(res.params, float)
    mu = np.asarray(res.fittedvalues, float)
    w = mu * (1 - mu)
    a = float(w.mean() * b[i])
    g = (X * (w * (1 - 2 * mu))[:, None]).mean(axis=0) * b[i]
    g[i] += w.mean()
    V = np.asarray(res.cov_params(), float)
    return a, float(np.sqrt(max(g @ V @ g, 0.0)))


def irls_logit(X, y, tol=1e-9, maxit=40):
    """Lean IRLS used ONLY inside the bootstrap (coefficients only, no covariance)."""
    b = np.zeros(X.shape[1])
    for _ in range(maxit):
        eta = np.clip(X @ b, -35, 35)
        mu = 1 / (1 + np.exp(-eta))
        w = np.clip(mu * (1 - mu), 1e-10, None)
        z = eta + (y - mu) / w
        XtW = X.T * w
        try:
            nb = np.linalg.solve(XtW @ X, XtW @ z)
        except np.linalg.LinAlgError:
            nb = np.linalg.lstsq(XtW @ X, XtW @ z, rcond=None)[0]
        if np.max(np.abs(nb - b)) < tol:
            return nb
        b = nb
    return b


def calib(pov, obs, pred, label, nb=NBINS):
    d = pd.DataFrame({"p": pov, "o": obs, "f": pred})
    d["_b"] = pd.qcut(d["p"].rank(method="first"), nb, labels=False)
    g = d.groupby("_b").agg(poverty=("p", "mean"), n=("o", "size"),
                            observed=("o", "mean"),
                            predicted=("f", "mean")).reset_index(drop=True)
    g["error"] = g["predicted"] - g["observed"]
    g["abs_error"] = g["error"].abs()
    g["rel_error"] = g["error"] / g["observed"]
    g["model"] = label
    return g


def cprof(c):
    vc = pd.Series(c).value_counts()
    return {"n": int(len(c)), "clusters": int(vc.size),
            "singletons": int((vc == 1).sum()), "median_size": float(vc.median()),
            "p95_size": float(vc.quantile(.95)), "max_size": int(vc.max()),
            "top10_share": float(vc.head(10).sum() / len(c))}


def se10(b):
    return 100.0 * np.expm1(10 * b)


def vif_cond(f, df, cols):
    M = df[cols].to_numpy(float)
    mv = 0.0
    per = {}
    for i, nm in enumerate(cols):
        yy = M[:, i]
        Z = np.column_stack([np.ones(len(M)), np.delete(M, i, axis=1)]) \
            if M.shape[1] > 1 else np.ones((len(M), 1))
        bb = np.linalg.lstsq(Z, yy, rcond=None)[0]
        r = yy - Z @ bb
        v = 1 / max(1 - (1 - r.var() / yy.var()), 1e-12)
        per[nm] = float(v)
        mv = max(mv, v)
    return per, mv, float(np.linalg.cond(f["X"])), int(np.linalg.matrix_rank(f["X"]))


# ===========================================================================
def main():
    os.makedirs(TAB, exist_ok=True)
    os.makedirs(FIG, exist_ok=True)
    t0 = time.time()
    print("=" * 86)
    print("SQ4 D1 FINAL PARSIMONIOUS TWO-PART AUDIT")
    print("  D0 poverty+FE | B0 +log_owner_occ | B1 +flood_eal   (sfha_share EXCLUDED)")
    print("=" * 86)

    head = subprocess.run(["git", "log", "-1", "--format=%H|%s"], cwd=_ROOT,
                          capture_output=True, text=True).stdout.strip().split("|")
    _save(pd.DataFrame([{"branch": subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=_ROOT,
        capture_output=True, text=True).stdout.strip(),
        "head": head[0], "subject": head[1] if len(head) > 1 else "",
        "python": sys.version.split()[0], "executable": sys.executable,
        "n_boot": N_BOOT, "note": "DIAGNOSTIC ONLY"}]),
        "d1_final_repository_baseline.csv")

    # ---------------- sample -----------------------------------------
    du, _ = eq.prepare_analysis_universe()
    assert du["fips"].is_unique, "tract key not unique"
    d = du.copy()
    d["log_owner_occ"] = np.log1p(d["owner_occupied"].astype(float))
    p1 = d.dropna(subset=SPECS["B1"]).reset_index(drop=True)
    p2 = p1[p1["cov_sum_y1"] > 0].reset_index(drop=True)

    # confirm the 583 previously-lost tracts are restored
    risk = eq._h6_risk_controls()[["fips", "sfha_share"]]
    chk = p2.merge(risk, on="fips", how="left", validate="1:1")
    restored = chk[chk["sfha_share"].isna()]
    acct = pd.DataFrame([{
        "n_eligible": len(d), "part1_n": len(p1),
        "part2_positive_n": len(p2),
        "part1_clusters": int(p1["fips"].str[:5].nunique()),
        "part2_clusters": int(p2["fips"].str[:5].nunique()),
        "tract_key_unique": bool(d["fips"].is_unique),
        "n_missing_owner_occ": int(d["owner_occupied"].isna().sum()),
        "n_missing_flood_eal": int(d["flood_eal"].isna().sum()),
        "restored_tracts_previously_lost_to_sfha": int(len(restored)),
        "part2_n_under_old_sfha_constraint": int(len(p2) - len(restored)),
        "note": "sfha_share NOT required -> 583 tracts restored"}])
    print(f"\nSAMPLE: eligible {len(d):,} | Part1 {len(p1):,} "
          f"({p1['fips'].str[:5].nunique():,} clusters) | "
          f"Part2 {len(p2):,} ({p2['fips'].str[:5].nunique():,} clusters)")
    print(f"  restored tracts previously lost to missing sfha_share: {len(restored):,}")
    _save(acct, "d1_final_sample_accounting.csv")

    if len(restored):
        cmpr = pd.DataFrame([
            {"group": "restored (no sfha_share)", "n": len(restored),
             "mean_poverty": float(restored["poverty_pct"].mean()),
             "median_owner_occ": float(restored["owner_occupied"].median()),
             "median_flood_eal": float(restored["flood_eal"].median()),
             "median_coverage": float(restored["cov_sum_y1"].median()),
             "share_of_positive_coverage": float(
                 restored["cov_sum_y1"].sum() / p2["cov_sum_y1"].sum())},
            {"group": "previously retained", "n": len(p2) - len(restored),
             "mean_poverty": float(chk[chk["sfha_share"].notna()]["poverty_pct"].mean()),
             "median_owner_occ": float(chk[chk["sfha_share"].notna()]["owner_occupied"].median()),
             "median_flood_eal": float(chk[chk["sfha_share"].notna()]["flood_eal"].median()),
             "median_coverage": float(chk[chk["sfha_share"].notna()]["cov_sum_y1"].median()),
             "share_of_positive_coverage": float(
                 chk[chk["sfha_share"].notna()]["cov_sum_y1"].sum() / p2["cov_sum_y1"].sum())}])
        print(cmpr.to_string(index=False, float_format=lambda v: f"{v:14,.4f}"))
        _save(cmpr, "d1_final_restored_tracts.csv")

    # ---------------- owner_occ validation ---------------------------
    oo = p1["owner_occupied"].astype(float)
    _save(pd.DataFrame([{
        "project_column": "owner_occupied", "acs_table": "B25003",
        "acs_variable": "B25003_002E",
        "concept": "owner-occupied occupied housing units (ACS 5-year)",
        "traced": "04_acs_data_load.py:146-147 variables->labels; documented "
                  "05_acs_quality_check.py:1024; cross-table identity asserted at :71",
        "transformation": "log_owner_occ = log1p(owner_occupied)",
        "n": len(oo), "missing": int(oo.isna().sum()), "zeros": int((oo == 0).sum()),
        "min": float(oo.min()), "p1": float(oo.quantile(.01)),
        "p25": float(oo.quantile(.25)), "median": float(oo.median()),
        "p75": float(oo.quantile(.75)), "p99": float(oo.quantile(.99)),
        "max": float(oo.max()),
        "methods_wording": "approximate owner-occupied housing-stock exposure measure; "
                           "NOT the exact number of NFIP-eligible single-family homes"}]),
        "d1_final_owner_occ_validation.csv")
    print(f"\nowner_occupied: B25003_002E | n={len(oo):,} missing={int(oo.isna().sum())} "
          f"zeros={int((oo==0).sum())} min={oo.min():,.0f} med={oo.median():,.0f} "
          f"max={oo.max():,.0f}")

    # ---------------- within-State variation -------------------------
    g = p1.groupby("state_fips")["owner_occupied"]
    ws = g.agg(["size", "std", "min", "median", "max",
                lambda x: x.quantile(.75) - x.quantile(.25)])
    ws.columns = ["n", "sd", "min", "median", "max", "iqr"]
    ws = ws.reset_index()
    lo = p1["log_owner_occ"]
    within_var = float(((lo - lo.groupby(p1["state_fips"]).transform("mean")) ** 2).sum())
    total_var = float(((lo - lo.mean()) ** 2).sum())
    share_within = within_var / total_var
    print(f"\nWITHIN-STATE VARIATION in owner_occupied:")
    print(f"  median within-State SD  {ws['sd'].median():,.1f}   "
          f"IQR {ws['iqr'].median():,.1f}   range of SD "
          f"{ws['sd'].min():,.1f}-{ws['sd'].max():,.1f}")
    print(f"  share of log_owner_occ variance WITHIN States: {share_within:.4%}")
    ws["note"] = "DIAGNOSTIC ONLY"
    _save(ws, "d1_final_within_state_owner_occ.csv")

    # ---------------- flood_eal validation ---------------------------
    fr, fe = p1["flood_eal_raw"], p1["flood_eal"]
    _save(pd.DataFrame([{
        "variable": "flood_eal", "source": "FEMA NRI via 08_NRI.py -> nri_flood_index_tract",
        "construction": "FLOOD_EALT = CFLD_EALT + IFLD_EALT (coastal + inland)",
        "transformation_as_entered": "log1p(FLOOD_EALT) at 12_SQ4_equity.py:817",
        "terminology": "EXTERNAL MODELLED flood expected annual loss - NOT observed loss",
        "raw_missing": int(fr.isna().sum()), "raw_zeros": int((fr == 0).sum()),
        "raw_min": float(fr.min()), "raw_p25": float(fr.quantile(.25)),
        "raw_median": float(fr.median()), "raw_p75": float(fr.quantile(.75)),
        "raw_p95": float(fr.quantile(.95)), "raw_max": float(fr.max()),
        "raw_skew": float(fr.skew()), "entered_min": float(fe.min()),
        "entered_median": float(fe.median()), "entered_max": float(fe.max()),
        "entered_skew": float(fe.skew())}]),
        "d1_final_flood_eal_validation.csv")
    print(f"flood_eal: FLOOD_EALT=CFLD+IFLD, entered log1p | raw skew {fr.skew():.3f} "
          f"-> entered skew {fe.skew():.3f} | zeros {int((fr==0).sum())} "
          f"missing {int(fr.isna().sum())}")

    # ================= PART 1 =======================================
    print("\n" + "=" * 86)
    print("PART 1 - D0 -> B0 -> B1  (binomial logit, all eligible tracts)")
    print("=" * 86)
    y1 = (p1["cov_sum_y1"] > 0).astype(float).to_numpy()
    pov1 = p1["poverty_pct"].to_numpy(float)
    P1, rows1, cal1 = {}, [], {}
    for nm, cols in SPECS.items():
        L = logit_fit(p1, cols, y1)
        P1[nm] = L
        i = L["names"].index("poverty_pct")
        a, ase = ape(L["res"], L["X"], i)
        mu = L["mu"]
        c = calib(pov1, y1, mu, nm)
        cal1[nm] = c
        sl = np.polyfit(c["predicted"], c["observed"], 1)
        rows1.append({
            "spec": nm, "controls": " + ".join(cols[1:]) or "(none)",
            "n": len(p1), "clusters": int(pd.Series(L["cty"]).nunique()),
            "poverty_log_odds": float(L["res"].params[i]),
            "se_cluster": float(L["res"].bse[i]),
            "ci_lo": float(L["res"].params[i] - 1.959964 * L["res"].bse[i]),
            "ci_hi": float(L["res"].params[i] + 1.959964 * L["res"].bse[i]),
            "APE_1pp": a, "APE_1pp_se": ase,
            "APE_10pp": 10 * a, "APE_10pp_ci_lo": 10 * (a - 1.959964 * ase),
            "APE_10pp_ci_hi": 10 * (a + 1.959964 * ase),
            "brier": float(np.mean((mu - y1) ** 2)),
            "log_loss": float(-np.mean(y1 * np.log(np.clip(mu, 1e-12, 1)) +
                                       (1 - y1) * np.log(np.clip(1 - mu, 1e-12, 1)))),
            "deviance": float(L["res"].deviance),
            "calib_slope": float(sl[0]), "calib_intercept": float(sl[1]),
            "max_calib_gap": float(c["abs_error"].max()),
            "fitted_min": float(mu.min()), "fitted_max": float(mu.max()),
            "converged": bool(L["res"].converged),
            "iterations": int(L["res"].fit_history["iteration"]),
            "separation": bool(mu.min() <= 1e-8 or mu.max() >= 1 - 1e-8)})
    t1 = pd.DataFrame(rows1)
    a0 = t1.loc[t1["spec"] == "D0", "APE_10pp"].iloc[0]
    t1["APE10_change_vs_D0"] = t1["APE_10pp"] - a0
    t1["APE10_pct_change_vs_D0"] = 100 * (t1["APE_10pp"] - a0) / abs(a0)
    t1["note"] = "nested associational specifications - NOT mediation"
    print(t1[["spec", "controls", "APE_10pp", "APE_10pp_ci_lo", "APE_10pp_ci_hi",
              "APE10_pct_change_vs_D0", "brier", "log_loss", "calib_slope",
              "max_calib_gap"]].to_string(index=False,
                                          float_format=lambda v: f"{v:12.5f}"))
    _save(t1, "d1_final_part1_d0_b0_b1.csv")

    LB1 = P1["B1"]
    r1 = y1 - LB1["mu"]
    m1 = core_stats.morans_i_block_residuals(r1, LB1["cty"])
    vp, mv, cn, rk = vif_cond(LB1, p1, SPECS["B1"])
    _save(pd.DataFrame([{**cprof(LB1["cty"]),
                         "morans_I_response_resid": m1[0], "morans_z": m1[2],
                         "residual_type": "response residual (y - phat)",
                         **{f"vif_{k}": v for k, v in vp.items()},
                         "max_vif": mv, "condition_number": cn, "design_rank": rk,
                         "note": "DIAGNOSTIC ONLY"}]),
          "d1_final_part1_diagnostics.csv")
    print(f"  B1 Moran's I (response resid) {m1[0]:.4f} (z {m1[2]:,.1f}) | "
          f"max VIF {mv:.2f} | cond {cn:,.0f}")

    LP = ols_fit(p1, SPECS["B1"], y1)
    li = LP["names"].index("poverty_pct")
    lr = LP["tidy"].iloc[li]
    fl = LP["fitted"]
    _save(pd.DataFrame([{
        "spec": "B1 LPM ROBUSTNESS", "n": LP["n"],
        "poverty_beta": float(lr["coef"]), "se_cluster": float(lr["se"]),
        "poverty_10pp": 10 * float(lr["coef"]),
        "r2": LP["r2"], "adj_r2": 1 - (1 - LP["r2"]) * (LP["n"] - 1) / (LP["n"] - LP["k"]),
        "brier": float(np.mean((np.clip(fl, 0, 1) - y1) ** 2)),
        "rmse": float(np.sqrt(np.mean((y1 - fl) ** 2))),
        "mae": float(np.mean(np.abs(y1 - fl))),
        "n_fitted_lt0": int((fl < 0).sum()), "share_fitted_lt0": float((fl < 0).mean()),
        "n_fitted_gt1": int((fl > 1).sum()), "share_fitted_gt1": float((fl > 1).mean()),
        "share_outside_01": float(((fl < 0) | (fl > 1)).mean()),
        "note": "TARGETED ROBUSTNESS ONLY - logit remains author-locked"}]),
        "d1_final_part1_lpm.csv")
    print(f"  LPM robustness: +10pp {10*lr['coef']:+.5f} | outside [0,1] "
          f"{float(((fl<0)|(fl>1)).mean()):.3%}")

    # ================= PART 2 =======================================
    print("\n" + "=" * 86)
    print("PART 2 - D0 -> B0 -> B1  (log-OLS, positive-coverage tracts)")
    print("=" * 86)
    y2 = np.log(p2["cov_sum_y1"].to_numpy(float))
    yd = p2["cov_sum_y1"].to_numpy(float)
    pov2 = p2["poverty_pct"].to_numpy(float)
    P2, rows2, cal2 = {}, [], {}
    for nm, cols in SPECS.items():
        f = ols_fit(p2, cols, y2)
        P2[nm] = f
        i = f["names"].index("poverty_pct")
        r = f["tidy"].iloc[i]
        tc = float(stats.t.ppf(0.975, f["df_t"]))
        c = calib(pov2, yd, f["pred"], nm)
        cal2[nm] = c
        rows2.append({
            "spec": nm, "controls": " + ".join(cols[1:]) or "(none)",
            "n": f["n"], "clusters": int(pd.Series(f["cty"]).nunique()),
            "poverty_beta": float(r["coef"]), "se_cluster": float(r["se"]),
            "ci_lo": float(r["coef"] - tc * r["se"]),
            "ci_hi": float(r["coef"] + tc * r["se"]),
            "semi_1pp_pct": 100 * np.expm1(float(r["coef"])),
            "semi_10pp_pct": se10(float(r["coef"])),
            "r2": f["r2"], "adj_r2": 1 - (1 - f["r2"]) * (f["n"] - 1) / (f["n"] - f["k"]),
            "log_rmse": float(np.sqrt((f["resid"] ** 2).mean())),
            "log_mae": float(np.abs(f["resid"]).mean()),
            "dollar_rmse": float(np.sqrt(np.mean((yd - f["pred"]) ** 2))),
            "dollar_mae": float(np.mean(np.abs(yd - f["pred"]))),
            "max_calib_gap": float(c["abs_error"].max()),
            "mean_calib_gap": float(c["abs_error"].mean()),
            "top_decile_rel_error": float(c["rel_error"].iloc[-1]),
            "duan_factor": f["smear"]})
    t2 = pd.DataFrame(rows2)
    b0_ = t2.loc[t2["spec"] == "D0", "poverty_beta"].iloc[0]
    t2["beta_change_vs_D0"] = t2["poverty_beta"] - b0_
    t2["beta_pct_change_vs_D0"] = 100 * (t2["poverty_beta"] - b0_) / abs(b0_)
    t2["note"] = "nested associational specifications - NOT mediation"
    print(t2[["spec", "controls", "poverty_beta", "se_cluster", "semi_10pp_pct",
              "beta_pct_change_vs_D0", "r2", "dollar_mae", "max_calib_gap",
              "top_decile_rel_error"]].to_string(index=False,
                                                 float_format=lambda v: f"{v:13.5f}"))
    _save(t2, "d1_final_part2_d0_b0_b1.csv")
    for nm in ("B0", "B1"):
        f = P2[nm]
        i = f["names"].index("log_owner_occ")
        print(f"  {nm} log_owner_occ coefficient {f['tidy'].iloc[i]['coef']:+.5f} "
              f"(se {f['tidy'].iloc[i]['se']:.5f}) - NOT a thesis headline")

    # ---------------- functional form --------------------------------
    centre = float(np.median(pov2))
    q = p2.copy(); q["poverty_c"] = pov2 - centre; q["poverty_c2"] = q["poverty_c"] ** 2
    kn = np.percentile(pov2, [5, 35, 65, 95])
    t_ = np.asarray(kn, float); den = (t_[-1] - t_[0]) ** (2 / 3)
    S = np.column_stack([
        (np.clip(pov2 - t_[j], 0, None) ** 3
         - np.clip(pov2 - t_[-2], 0, None) ** 3 * (t_[-1] - t_[j]) / (t_[-1] - t_[-2])
         + np.clip(pov2 - t_[-1], 0, None) ** 3 * (t_[-2] - t_[j]) / (t_[-1] - t_[-2])) / den
        for j in range(len(t_) - 2)])
    sp = p2.copy()
    for j in range(S.shape[1]):
        sp[f"rcs{j+1}"] = S[:, j]
    FF = {"F1 linear": (p2, SPECS["B1"]),
          "F2 quadratic": (q, ["poverty_c", "poverty_c2", "log_owner_occ", "flood_eal"]),
          "F3 spline": (sp, ["poverty_pct"] + [f"rcs{j+1}" for j in range(S.shape[1])]
                        + ["log_owner_occ", "flood_eal"])}
    frows = []
    for nm, (fr_, cols) in FF.items():
        f = ols_fit(fr_, cols, y2)
        c = calib(pov2, yd, f["pred"], nm)
        hi = c[c["poverty"] > 20]
        frows.append({"form": nm, "k": f["k"], "r2": f["r2"],
                      "adj_r2": 1 - (1 - f["r2"]) * (f["n"] - 1) / (f["n"] - f["k"]),
                      "dollar_rmse": float(np.sqrt(np.mean((yd - f["pred"]) ** 2))),
                      "dollar_mae": float(np.mean(np.abs(yd - f["pred"]))),
                      "max_calib_gap": float(c["abs_error"].max()),
                      "mean_calib_gap": float(c["abs_error"].mean()),
                      "gap_above_20pct": float(hi["abs_error"].max()),
                      "top_decile_rel_error": float(c["rel_error"].iloc[-1]),
                      "resid_skew": float(pd.Series(f["resid"]).skew()),
                      "resid_excess_kurt": float(pd.Series(f["resid"]).kurtosis())})
    ff = pd.DataFrame(frows); ff["note"] = "form NOT selected by p-value"
    print("\n--- poverty functional form (B1 controls) ---")
    print(ff[["form", "k", "r2", "dollar_mae", "max_calib_gap", "gap_above_20pct",
              "top_decile_rel_error"]].to_string(index=False,
                                                 float_format=lambda v: f"{v:13.5f}"))
    _save(ff, "d1_final_part2_functional_form.csv")

    # ---------------- levels vs log ----------------------------------
    lev = ols_fit(p2, SPECS["B1"], yd)
    li2 = lev["names"].index("poverty_pct")
    lg = P2["B1"]
    lvl = pd.DataFrame([
        {"spec": "LEVELS OLS (diagnostic)",
         "poverty_coef": float(lev["tidy"].iloc[li2]["coef"]),
         "poverty_se": float(lev["tidy"].iloc[li2]["se"]), "r2": lev["r2"],
         "negative_fitted_share": float((lev["fitted"] < 0).mean()),
         "resid_skew": float(pd.Series(lev["resid"]).skew()),
         "resid_excess_kurt": float(pd.Series(lev["resid"]).kurtosis()),
         "koenker_bp_lm": rb.breusch_pagan(lev["resid"], lev["X"])["bp_lm"],
         "dollar_rmse": float(np.sqrt(np.mean((yd - lev["fitted"]) ** 2))),
         "dollar_mae": float(np.mean(np.abs(yd - lev["fitted"])))},
        {"spec": "LOG OLS + Duan (primary candidate)",
         "poverty_coef": float(lg["tidy"].iloc[lg["names"].index("poverty_pct")]["coef"]),
         "poverty_se": float(lg["tidy"].iloc[lg["names"].index("poverty_pct")]["se"]),
         "r2": lg["r2"], "negative_fitted_share": float((lg["pred"] < 0).mean()),
         "resid_skew": float(pd.Series(lg["resid"]).skew()),
         "resid_excess_kurt": float(pd.Series(lg["resid"]).kurtosis()),
         "koenker_bp_lm": rb.breusch_pagan(lg["resid"], lg["X"])["bp_lm"],
         "dollar_rmse": t2.loc[t2["spec"] == "B1", "dollar_rmse"].iloc[0],
         "dollar_mae": t2.loc[t2["spec"] == "B1", "dollar_mae"].iloc[0]}])
    lvl["note"] = "R2 NOT comparable across different dependent variables"
    print("\n--- levels vs log (B1 controls) ---")
    print(lvl.to_string(index=False, float_format=lambda v: f"{v:14.5f}"))
    _save(lvl, "d1_final_part2_levels_vs_log.csv")

    # ---------------- B1 diagnostics ---------------------------------
    f = P2["B1"]
    n, k = f["X"].shape
    XtXi = np.linalg.pinv(f["X"].T @ f["X"])
    lv = np.einsum("ij,jk,ik->i", f["X"], XtXi, f["X"])
    s2 = float((f["resid"] ** 2).sum() / (n - k))
    ck = (f["resid"] ** 2 / (k * s2)) * (lv / np.clip(1 - lv, 1e-12, None) ** 2)
    pidx = f["names"].index("poverty_pct")
    dfb = (XtXi[pidx] @ f["X"].T) * f["resid"] / np.clip(1 - lv, 1e-12, None)
    bp = rb.breusch_pagan(f["resid"], f["X"])
    m2 = core_stats.morans_i_block_residuals(f["resid"], f["cty"])
    vp2, mv2, cn2, rk2 = vif_cond(f, p2, SPECS["B1"])
    diag = {"model": "Part2 B1 log-OLS", "n": n, "k": k,
            "residual_mean": float(f["resid"].mean()),
            "residual_mean_note": "algebraic property of OLS, NOT a validity test",
            "resid_skew": float(pd.Series(f["resid"]).skew()),
            "resid_excess_kurt": float(pd.Series(f["resid"]).kurtosis()),
            "koenker_bp_lm": bp["bp_lm"], "koenker_bp_p": bp["bp_p"],
            "morans_I": m2[0], "morans_z": m2[2],
            "max_leverage": float(lv.max()), "max_cooks_d": float(ck.max()),
            "n_cooks_gt_1": int((ck > 1).sum()),
            "max_abs_dfbeta_poverty": float(np.abs(dfb).max()),
            **{f"vif_{a}": b for a, b in vp2.items()},
            "max_vif": mv2, "condition_number": cn2, "design_rank": rk2,
            "pred_log_min": float(f["fitted"].min()), "pred_log_max": float(f["fitted"].max()),
            "pred_dollar_min": float(f["pred"].min()),
            "pred_dollar_max": float(f["pred"].max()),
            "n_negative_dollar_pred": int((f["pred"] < 0).sum()),
            "A5_status": "NOT DIRECTLY TESTABLE - associational interpretation",
            "note": "DIAGNOSTIC ONLY"}
    print(f"\n--- Part2 B1 diagnostics: skew {diag['resid_skew']:.3f} exkurt "
          f"{diag['resid_excess_kurt']:.3f} BP {diag['koenker_bp_lm']:,.0f} "
          f"MoranI {diag['morans_I']:.4f} maxCook {diag['max_cooks_d']:.5f} "
          f"maxVIF {mv2:.2f} cond {cn2:,.0f} negDollar {diag['n_negative_dollar_pred']}")
    _save(pd.DataFrame([diag]), "d1_final_part2_diagnostics.csv")

    # ---------------- size-proxy + legacy sensitivities --------------
    alt = ols_fit(p2, ["poverty_pct", "log_pop", "flood_eal"], y2)
    ai = alt["names"].index("poverty_pct")
    ac = calib(pov2, yd, alt["pred"], "log_pop")
    leg = ols_fit(p2, SPECS["B1"] + ["owner_share", "mortgage_share"], y2)
    gi = leg["names"].index("poverty_pct")
    gc = calib(pov2, yd, leg["pred"], "legacy")
    b1r = t2[t2["spec"] == "B1"].iloc[0]
    sens = pd.DataFrame([
        {"spec": "B1 (log_owner_occ) PRIMARY", "poverty_beta": b1r["poverty_beta"],
         "semi_10pp_pct": b1r["semi_10pp_pct"], "r2": b1r["r2"],
         "adj_r2": b1r["adj_r2"], "dollar_rmse": b1r["dollar_rmse"],
         "dollar_mae": b1r["dollar_mae"], "max_calib_gap": b1r["max_calib_gap"]},
        {"spec": "SENSITIVITY: log_pop instead",
         "poverty_beta": float(alt["tidy"].iloc[ai]["coef"]),
         "semi_10pp_pct": se10(float(alt["tidy"].iloc[ai]["coef"])), "r2": alt["r2"],
         "adj_r2": 1 - (1 - alt["r2"]) * (alt["n"] - 1) / (alt["n"] - alt["k"]),
         "dollar_rmse": float(np.sqrt(np.mean((yd - alt["pred"]) ** 2))),
         "dollar_mae": float(np.mean(np.abs(yd - alt["pred"]))),
         "max_calib_gap": float(ac["abs_error"].max())},
        {"spec": "LEGACY-CONTROL SENSITIVITY: B1 + owner_share + mortgage_share",
         "poverty_beta": float(leg["tidy"].iloc[gi]["coef"]),
         "semi_10pp_pct": se10(float(leg["tidy"].iloc[gi]["coef"])), "r2": leg["r2"],
         "adj_r2": 1 - (1 - leg["r2"]) * (leg["n"] - 1) / (leg["n"] - leg["k"]),
         "dollar_rmse": float(np.sqrt(np.mean((yd - leg["pred"]) ** 2))),
         "dollar_mae": float(np.mean(np.abs(yd - leg["pred"]))),
         "max_calib_gap": float(gc["abs_error"].max())}])
    sens["note"] = "SENSITIVITY ONLY - must not select the final model"
    print("\n--- size-proxy and legacy-control sensitivities ---")
    print(sens.to_string(index=False, float_format=lambda v: f"{v:14.5f}"))
    _save(sens, "d1_final_size_proxy_sensitivity.csv")

    # ---------------- retransformation -------------------------------
    tt = pd.DataFrame({"p": pov2, "r": f["resid"], "yhat": np.exp(f["fitted"]), "y": yd})
    tt["_b"] = pd.qcut(tt["p"].rank(method="first"), NBINS, labels=False)
    sm_ = tt.groupby("_b").apply(lambda x: pd.Series({
        "poverty": x["p"].mean(), "resid_sd": x["r"].std(ddof=1),
        "local_smear": float(np.mean(np.exp(x["r"]))), "observed": x["y"].mean(),
        "pred_global": float(np.mean(x["yhat"]) * f["smear"]),
        "pred_local": float(np.mean(x["yhat"] * np.mean(np.exp(x["r"]))))}),
        include_groups=False).reset_index(drop=True)
    sm_["gap_global"] = sm_["pred_global"] - sm_["observed"]
    sm_["gap_local"] = sm_["pred_local"] - sm_["observed"]
    print(f"\n--- retransformation: global Duan {f['smear']:.4f} | local "
          f"{sm_['local_smear'].min():.4f}-{sm_['local_smear'].max():.4f} | "
          f"resid SD {sm_['resid_sd'].min():.4f}->{sm_['resid_sd'].max():.4f}")
    print(f"    max |gap| global {sm_['gap_global'].abs().max()/MILLION:.3f}$M  "
          f"local {sm_['gap_local'].abs().max()/MILLION:.3f}$M")
    sm_["note"] = "local smearing NOT promoted"
    _save(sm_, "d1_final_retransformation.csv")

    # ================= RECOMBINATION =================================
    print("\n" + "=" * 86)
    print("TWO-PART RECOMBINATION  E[Y|X] = Pr(Y>0|X) x E[Y|Y>0,X]")
    print("=" * 86)
    miss = p1[SPECS["B1"]].isna().sum().sum()
    if miss:
        print(f"STOP: {miss} missing covariate values in the eligible population.")
        return
    print(f"  all B1 covariates observed for all {len(p1):,} eligible tracts -> FEASIBLE")
    XA, nA = design(p1, SPECS["B1"])
    Pn = np.asarray(LB1["res"].predict(XA), float)
    Mn = np.exp(XA @ P2["B1"]["beta"]) * P2["B1"]["smear"]
    yhat = Pn * Mn
    yobs = p1["cov_sum_y1"].to_numpy(float)
    ident = float(np.max(np.abs(yhat - Pn * Mn)))
    cc = calib(p1["poverty_pct"].to_numpy(float), yobs, yhat, "two-part B1")
    comb = pd.DataFrame([{
        "n_eligible": len(p1),
        "identity_max_abs_error": ident,
        "observed_mean": float(yobs.mean()), "predicted_mean": float(yhat.mean()),
        "mean_ratio": float(yhat.mean() / yobs.mean()),
        "rmse": float(np.sqrt(np.mean((yobs - yhat) ** 2))),
        "mae": float(np.mean(np.abs(yobs - yhat))),
        "max_calib_gap": float(cc["abs_error"].max()),
        "mean_calib_gap": float(cc["abs_error"].mean()),
        "top_decile_rel_error": float(cc["rel_error"].iloc[-1]),
        "n_negative_pred": int((yhat < 0).sum()),
        "note": "DIAGNOSTIC ONLY"}])
    print(f"  identity check max|yhat - P*M| = {ident:.3e}")
    print(f"  observed mean ${yobs.mean():,.0f}  predicted mean ${yhat.mean():,.0f} "
          f"(ratio {yhat.mean()/yobs.mean():.4f})")
    print(f"  RMSE ${np.sqrt(np.mean((yobs-yhat)**2)):,.0f}   "
          f"MAE ${np.mean(np.abs(yobs-yhat)):,.0f}   "
          f"max gap {cc['abs_error'].max()/MILLION:.3f}$M   "
          f"top-decile rel {cc['rel_error'].iloc[-1]:+.4f}")
    _save(comb, "d1_final_combined_fit.csv")
    _save(cc, "d1_final_combined_calibration.csv")

    # ---------------- AME + decomposition ----------------------------
    pj = nA.index("poverty_pct")
    dec = []
    for dlt in (1.0, 10.0):
        Xd = XA.copy(); Xd[:, pj] += dlt
        Pd = np.asarray(LB1["res"].predict(Xd), float)
        Md = np.exp(Xd @ P2["B1"]["beta"]) * P2["B1"]["smear"]
        tot = float(np.mean(Pd * Md - Pn * Mn))
        ext = float(np.mean((Pd - Pn) * Mn))
        ints = float(np.mean(Pn * (Md - Mn)))
        inter = float(np.mean((Pd - Pn) * (Md - Mn)))
        dec.append({"delta_pp": dlt, "total_ame_usd": tot,
                    "extensive_usd": ext, "positive_amount_usd": ints,
                    "interaction_usd": inter,
                    "sum_check": ext + ints + inter,
                    "identity_ok": bool(abs(ext + ints + inter - tot) < 1e-6),
                    "baseline_mean_pred": float((Pn * Mn).mean()),
                    "pct_of_baseline": 100 * tot / float((Pn * Mn).mean()),
                    "extensive_share": 100 * ext / tot,
                    "positive_share": 100 * ints / tot,
                    "interaction_share": 100 * inter / tot})
        print(f"\n  +{dlt:g} pp poverty: TOTAL {tot:>14,.0f}$ "
              f"({100*tot/float((Pn*Mn).mean()):+.3f}% of baseline)")
        print(f"    extensive {ext:>14,.0f}$ ({100*ext/tot:5.1f}%)   "
              f"positive-amount {ints:>14,.0f}$ ({100*ints/tot:5.1f}%)   "
              f"interaction {inter:>12,.0f}$ ({100*inter/tot:5.1f}%)")
        print(f"    sum check {ext+ints+inter:>14,.0f}$  exact="
              f"{abs(ext+ints+inter-tot) < 1e-6}")

    # ---------------- county-block bootstrap -------------------------
    print(f"\n  county-block bootstrap, B={N_BOOT}, seed {SEED} "
          f"(both parts + smearing re-estimated per draw)...")
    if FIGS_ONLY:
        N = 0
    rng = np.random.default_rng(SEED)
    cl = pd.Series(p1["fips"].str[:5].to_numpy())
    grp = {g: idx.to_numpy() for g, idx in cl.groupby(cl).groups.items()}
    keys = np.array(list(grp.keys()))
    draws = {1.0: [], 10.0: []}
    dext, dint = [], []
    tb = time.time()
    for bnum in range(0 if FIGS_ONLY else N_BOOT):
        pick = rng.choice(keys, size=len(keys), replace=True)
        idx = np.concatenate([grp[k] for k in pick])
        Xb, yb = XA[idx], yobs[idx]
        y1b = (yb > 0).astype(float)
        m = yb > 0
        if m.sum() < 100 or y1b.sum() in (0, len(y1b)):
            continue
        try:
            bl = irls_logit(Xb, y1b)
            b2 = np.linalg.lstsq(Xb[m], np.log(yb[m]), rcond=None)[0]
            rs = np.log(yb[m]) - Xb[m] @ b2
            smb = float(np.mean(np.exp(rs)))
            Pb = 1 / (1 + np.exp(-np.clip(Xb @ bl, -35, 35)))
            Mb = np.exp(Xb @ b2) * smb
            for dlt in (1.0, 10.0):
                Xdb = Xb.copy(); Xdb[:, pj] += dlt
                Pdb = 1 / (1 + np.exp(-np.clip(Xdb @ bl, -35, 35)))
                Mdb = np.exp(Xdb @ b2) * smb
                draws[dlt].append(float(np.mean(Pdb * Mdb - Pb * Mb)))
                if dlt == 10.0:
                    dext.append(float(np.mean((Pdb - Pb) * Mb)))
                    dint.append(float(np.mean(Pb * (Mdb - Mb))))
        except Exception:
            continue
        if (bnum + 1) % 500 == 0:
            print(f"    {bnum+1}/{N_BOOT} draws, {time.time()-tb:.0f}s")
    for i, dlt in enumerate((1.0, 10.0)):
        a = np.array(draws[dlt]) if draws[dlt] else np.array([np.nan, np.nan])
        dec[i]["boot_B_valid"] = int(len(a))
        dec[i]["boot_seed"] = SEED
        dec[i]["ci_lo"] = float(np.percentile(a, 2.5))
        dec[i]["ci_hi"] = float(np.percentile(a, 97.5))
        dec[i]["boot_final"] = bool(len(a) >= 2000)
        print(f"  +{dlt:g}pp AME 95% county-block CI "
              f"[{np.percentile(a,2.5):,.0f}, {np.percentile(a,97.5):,.0f}] "
              f"({len(a)} valid draws)")
    de = np.array(dext) if dext else np.array([np.nan, np.nan])
    di = np.array(dint) if dint else np.array([np.nan, np.nan])
    print(f"  +10pp extensive CI [{np.percentile(de,2.5):,.0f}, "
          f"{np.percentile(de,97.5):,.0f}]   positive-amount CI "
          f"[{np.percentile(di,2.5):,.0f}, {np.percentile(di,97.5):,.0f}]")
    decdf = pd.DataFrame(dec)
    decdf["extensive_ci_lo"] = [np.nan, float(np.percentile(de, 2.5))]
    decdf["extensive_ci_hi"] = [np.nan, float(np.percentile(de, 97.5))]
    decdf["positive_ci_lo"] = [np.nan, float(np.percentile(di, 2.5))]
    decdf["positive_ci_hi"] = [np.nan, float(np.percentile(di, 97.5))]
    decdf["note"] = ("county-block bootstrap; both parts and the smearing factor "
                     "re-estimated per draw; model-implied conditional association, "
                     "NOT causal")
    _save(decdf[["delta_pp", "total_ame_usd", "ci_lo", "ci_hi", "boot_B_valid",
                 "boot_seed", "boot_final", "baseline_mean_pred", "pct_of_baseline"]],
          "d1_final_combined_poverty_effect.csv")
    _save(decdf, "d1_final_combined_decomposition.csv")

    # ---------------- leave-one-state-out ----------------------------
    print("\n--- leave-one-State-out (B1) ---")
    loo = []
    if FIGS_ONLY:
        _figs(p1, pov1, y1, cal1, P1, p2, pov2, y2, yd, cal2, P2, t1, t2, cc, f)
        return
    s1 = p1["state_fips"].to_numpy(); s2 = p2["state_fips"].to_numpy()
    for st in sorted(set(s1)):
        rec = {"state": st}
        m = s1 != st
        sub = p1[m]
        Lx = logit_fit(sub, SPECS["B1"], (sub["cov_sum_y1"] > 0).astype(float).to_numpy())
        a_, _ = ape(Lx["res"], Lx["X"], Lx["names"].index("poverty_pct"))
        rec["part1_APE_10pp"] = 10 * a_
        m2_ = s2 != st
        if m2_.sum() > 100:
            s_ = p2[m2_]
            fx = ols_fit(s_, SPECS["B1"], np.log(s_["cov_sum_y1"].to_numpy(float)))
            rec["part2_semi10_pct"] = se10(
                float(fx["tidy"].iloc[fx["names"].index("poverty_pct")]["coef"]))
        loo.append(rec)
    lo_ = pd.DataFrame(loo)
    ba1 = t1.loc[t1["spec"] == "B1", "APE_10pp"].iloc[0]
    ba2 = t2.loc[t2["spec"] == "B1", "semi_10pp_pct"].iloc[0]
    lo_["part1_abs_change"] = lo_["part1_APE_10pp"] - ba1
    lo_["part1_pct_change"] = 100 * lo_["part1_abs_change"] / abs(ba1)
    lo_["part2_abs_change"] = lo_["part2_semi10_pct"] - ba2
    lo_["part2_pct_change"] = 100 * lo_["part2_abs_change"] / abs(ba2)
    lo_["note"] = "DIAGNOSTIC ONLY"
    print(f"  baseline Part1 {ba1:+.5f}  Part2 {ba2:+.3f}%")
    for st in ("12", "22", "48", "06", "36"):
        r = lo_[lo_["state"] == st]
        if len(r):
            r = r.iloc[0]
            print(f"    drop {st}: Part1 {r['part1_APE_10pp']:+.5f} "
                  f"({r['part1_pct_change']:+.2f}%)  Part2 {r['part2_semi10_pct']:+.3f}% "
                  f"({r['part2_pct_change']:+.2f}%)")
    w1 = lo_.iloc[lo_["part1_pct_change"].abs().argmax()]
    w2 = lo_.iloc[lo_["part2_pct_change"].abs().argmax()]
    print(f"  largest: Part1 {w1['part1_pct_change']:+.2f}% (State {w1['state']}) | "
          f"Part2 {w2['part2_pct_change']:+.2f}% (State {w2['state']})")
    _save(lo_, "d1_final_state_sensitivity.csv")

    # ---------------- figures ----------------------------------------
    print("\n--- FIGURES ---")
    _figs(p1, pov1, y1, cal1, P1, p2, pov2, y2, yd, cal2, P2, t1, t2, cc, f)

    print(f"\nRuntime {time.time()-t0:.0f}s")
    print("=" * 86)
    print("FINAL AUDIT COMPLETE - NOTHING PROMOTED, NOTHING FROZEN.")
    print("=" * 86)


def _stamp(fig):
    fig.text(0.995, 0.005, TAG, ha="right", va="bottom", fontsize=7.5,
             color=ACC2, style="italic")


def _figs(p1, pov1, y1, cal1, P1, p2, pov2, y2, yd, cal2, P2, t1, t2, cc, fB1):
    # Fig 1 Part-1 model building
    fig, ax = plt.subplots(1, 2, figsize=(13.6, 5.2))
    fig.suptitle("Final Part 1 — model building D0 → B0 → B1", fontsize=13, y=0.99)
    fig.text(0.5, 0.925, "observed NFIP presence · logit · county-clustered",
             ha="center", fontsize=9, color=GREY)
    ax[0].plot(cal1["B1"]["poverty"], 100 * cal1["B1"]["observed"], "o-",
               color="#333", lw=2, ms=5, label="observed")
    for nm, col in zip(("D0", "B0", "B1"), (GREY, ACC, GRN)):
        ax[0].plot(cal1[nm]["poverty"], 100 * cal1[nm]["predicted"], "--",
                   color=col, lw=1.6, label=f"{nm} predicted")
    ax[0].set_title("A. Observed vs predicted presence", fontsize=10, loc="left")
    ax[0].set_xlabel("Poverty rate (%), bin mean", fontsize=10)
    ax[0].set_ylabel("P(any observed NFIP coverage) (%)", fontsize=10)
    _lo = min(100 * min(cal1[k]["predicted"].min() for k in cal1),
              100 * cal1["B1"]["observed"].min())
    _hi = max(100 * max(cal1[k]["predicted"].max() for k in cal1),
              100 * cal1["B1"]["observed"].max())
    ax[0].set_ylim(_lo - 0.05 * (_hi - _lo), _hi + 0.05 * (_hi - _lo))
    ax[0].legend(fontsize=8, frameon=False)
    xs = np.arange(3)
    mid = t1["APE_10pp"].to_numpy()
    ax[1].errorbar(xs, mid, yerr=[mid - t1["APE_10pp_ci_lo"],
                                  t1["APE_10pp_ci_hi"] - mid], fmt="o",
                   color=ACC, ecolor=GREY, capsize=5, ms=8, lw=1.5)
    ax[1].set_xticks(xs); ax[1].set_xticklabels(t1["spec"], fontsize=9)
    ax[1].set_title("B. Poverty APE per +10 pp", fontsize=10, loc="left")
    ax[1].set_ylabel("Δ P(presence), probability points", fontsize=10)
    ax[1].annotate("95% county-clustered CI · no stars", xy=(0.98, 0.05),
                   xycoords="axes fraction", ha="right", va="bottom",
                   fontsize=8, color=GREY)
    for a in ax:
        a.tick_params(labelsize=9); a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.02, 1, 0.90]); _stamp(fig)
    fig.savefig(os.path.join(FIG, "sq4_d1_final_part1_model_building.png"),
                dpi=150, bbox_inches="tight"); plt.close(fig)
    print("  Saved: sq4_d1_final_part1_model_building.png")

    # Fig 2 Part-2 model building
    fig, ax = plt.subplots(1, 2, figsize=(13.6, 5.2))
    fig.suptitle("Final Part 2 — model building D0 → B0 → B1", fontsize=13, y=0.99)
    fig.text(0.5, 0.925, "log(total coverage) · positive tracts · county-clustered",
             ha="center", fontsize=9, color=GREY)
    xs = np.arange(3)
    mid = t2["semi_10pp_pct"].to_numpy()
    lo = 100 * np.expm1(10 * t2["ci_lo"]); hi = 100 * np.expm1(10 * t2["ci_hi"])
    ax[0].errorbar(xs, mid, yerr=[mid - lo, hi - mid], fmt="o", color=ACC,
                   ecolor=GREY, capsize=5, ms=8, lw=1.5)
    ax[0].set_xticks(xs); ax[0].set_xticklabels(t2["spec"], fontsize=9)
    ax[0].set_title("A. Poverty association per +10 pp", fontsize=10, loc="left")
    ax[0].set_ylabel("% change in total coverage", fontsize=10)
    for nm, col in zip(("D0", "B0", "B1"), (GREY, ACC, GRN)):
        ax[1].plot(cal2[nm]["poverty"], cal2[nm]["error"] / MILLION, "o-",
                   color=col, lw=1.5, ms=4, label=nm)
    ax[1].axhline(0, color="#333", lw=0.9)
    ax[1].set_title("B. Dollar calibration error", fontsize=10, loc="left")
    ax[1].set_xlabel("Poverty rate (%), bin mean", fontsize=10)
    ax[1].set_ylabel("predicted − observed ($M)", fontsize=10)
    ax[1].legend(fontsize=8, frameon=False)
    for a in ax:
        a.tick_params(labelsize=9); a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.02, 1, 0.90]); _stamp(fig)
    fig.savefig(os.path.join(FIG, "sq4_d1_final_part2_model_building.png"),
                dpi=150, bbox_inches="tight"); plt.close(fig)
    print("  Saved: sq4_d1_final_part2_model_building.png")

    # Fig 3 shape
    fig, ax = plt.subplots(2, 2, figsize=(12.6, 9.2))
    fig.suptitle("Final Part 2 — poverty relationship", fontsize=13, y=0.975)
    fig.text(0.5, 0.94, "restored full positive sample", ha="center", fontsize=9,
             color=GREY)
    ax[0, 0].scatter(pov2, yd / MILLION, s=2, alpha=0.07, linewidths=0, color=ACC,
                     rasterized=True)
    ax[0, 0].set_title("A. Raw levels", fontsize=10, loc="left")
    ax[0, 0].set_xlabel("Poverty rate (%)", fontsize=10)
    ax[0, 0].set_ylabel("Total coverage ($M)", fontsize=10)
    for nb, st, col in ((10, ":", GREY), (20, "-", ACC), (40, "--", PUR)):
        dd = pd.DataFrame({"p": pov2, "y": y2})
        dd["_b"] = pd.qcut(dd["p"].rank(method="first"), nb, labels=False)
        gg = dd.groupby("_b").agg(p=("p", "mean"), m=("y", "mean")).reset_index(drop=True)
        ax[0, 1].plot(gg["p"], gg["m"], st, color=col, lw=1.6, label=f"{nb} bins")
    ax[0, 1].set_title("B. log coverage, bin sensitivity", fontsize=10, loc="left")
    ax[0, 1].set_xlabel("Poverty rate (%), bin mean", fontsize=10)
    ax[0, 1].set_ylabel("log(total coverage)", fontsize=10)
    ax[0, 1].legend(fontsize=8, frameon=False)
    stt = p2["state_fips"].to_numpy()
    pr = pd.Series(pov2); yr = pd.Series(y2)
    prd = (pr - pr.groupby(pd.Series(stt)).transform("mean")).to_numpy()
    yrd = (yr - yr.groupby(pd.Series(stt)).transform("mean")).to_numpy()
    dd = pd.DataFrame({"p": prd, "y": yrd})
    dd["_b"] = pd.qcut(dd["p"].rank(method="first"), NBINS, labels=False)
    gg = dd.groupby("_b").agg(p=("p", "mean"), y=("y", "mean")).reset_index(drop=True)
    ax[1, 0].plot(gg["p"], gg["y"], "o-", color=ACC2, lw=1.7, ms=5)
    ax[1, 0].axhline(0, color=GREY, lw=0.8)
    ax[1, 0].set_title("C. Within-State", fontsize=10, loc="left")
    ax[1, 0].set_xlabel("Poverty (%), within-State", fontsize=10)
    ax[1, 0].set_ylabel("log(total coverage), within-State", fontsize=10)
    b = fB1["beta"][fB1["names"].index("poverty_pct")]
    cpr = fB1["resid"] + b * pov2
    dd = pd.DataFrame({"p": pov2, "c": cpr})
    dd["_b"] = pd.qcut(dd["p"].rank(method="first"), NBINS, labels=False)
    gg = dd.groupby("_b").agg(p=("p", "mean"), c=("c", "mean")).reset_index(drop=True)
    ax[1, 1].plot(gg["p"], gg["c"], "o-", color=PUR, lw=1.8, ms=5, label="binned")
    ax[1, 1].plot(gg["p"], b * gg["p"], "-", color=ACC2, lw=1.4, label="linear fit")
    ax[1, 1].set_title("D. Adjusted partial relationship (B1)", fontsize=10, loc="left")
    ax[1, 1].set_xlabel("Poverty rate (%), bin mean", fontsize=10)
    ax[1, 1].set_ylabel("Component + residual, log points", fontsize=10)
    ax[1, 1].legend(fontsize=8, frameon=False)
    for a in ax.ravel():
        a.tick_params(labelsize=9); a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.015, 1, 0.93]); _stamp(fig)
    fig.savefig(os.path.join(FIG, "sq4_d1_final_part2_shape.png"),
                dpi=150, bbox_inches="tight"); plt.close(fig)
    print("  Saved: sq4_d1_final_part2_shape.png")

    # Fig 4 residuals
    r, fi = fB1["resid"], fB1["fitted"]
    fig, ax = plt.subplots(2, 2, figsize=(12.6, 9.2))
    fig.suptitle("Final Part 2 (B1) — residual diagnostics", fontsize=13, y=0.975)
    fig.text(0.5, 0.94, "DIAGNOSTIC CANDIDATE — nothing promoted", ha="center",
             fontsize=9, color=ACC2)
    ax[0, 0].scatter(fi, r, s=2, alpha=0.07, linewidths=0, color=ACC, rasterized=True)
    ax[0, 0].axhline(0, color=ACC2, lw=1)
    ax[0, 0].set_title("A. Residual vs fitted", fontsize=10, loc="left")
    ax[0, 0].set_xlabel("Fitted log(total coverage)", fontsize=10)
    ax[0, 0].set_ylabel("Residual, log points", fontsize=10)
    ax[0, 1].scatter(fi, np.sqrt(np.abs(r)), s=2, alpha=0.07, linewidths=0,
                     color=ACC, rasterized=True)
    ax[0, 1].set_title("B. Scale-location", fontsize=10, loc="left")
    ax[0, 1].set_xlabel("Fitted log(total coverage)", fontsize=10)
    ax[0, 1].set_ylabel(r"$\sqrt{|residual|}$", fontsize=10)
    rng = np.random.default_rng(SEED)
    sa = np.sort(r if len(r) <= 40000 else rng.choice(r, 40000, replace=False))
    q = stats.norm.ppf((np.arange(1, len(sa) + 1) - 0.5) / len(sa))
    ax[1, 0].scatter(q, sa, s=3, alpha=0.3, linewidths=0, color=ACC)
    sd = r.std(ddof=1)
    ax[1, 0].plot([q.min(), q.max()], [q.min() * sd, q.max() * sd], color=ACC2, lw=1.2)
    ax[1, 0].set_title("C. Normal QQ (diagnostic)", fontsize=10, loc="left")
    ax[1, 0].set_xlabel("Theoretical normal quantile", fontsize=10)
    ax[1, 0].set_ylabel("Sample residual quantile", fontsize=10)
    dd = pd.DataFrame({"p": pov2, "c": r + fB1["beta"][fB1["names"].index("poverty_pct")] * pov2})
    dd["_b"] = pd.qcut(dd["p"].rank(method="first"), NBINS, labels=False)
    gg = dd.groupby("_b").agg(p=("p", "mean"), c=("c", "mean")).reset_index(drop=True)
    bb = fB1["beta"][fB1["names"].index("poverty_pct")]
    ax[1, 1].plot(gg["p"], gg["c"], "o-", color=PUR, lw=1.8, ms=5, label="binned")
    ax[1, 1].plot(gg["p"], bb * gg["p"], "-", color=ACC2, lw=1.4, label="linear")
    ax[1, 1].set_title("D. Component-plus-residual, poverty", fontsize=10, loc="left")
    ax[1, 1].set_xlabel("Poverty rate (%), bin mean", fontsize=10)
    ax[1, 1].set_ylabel("Component + residual, log points", fontsize=10)
    ax[1, 1].legend(fontsize=8, frameon=False)
    for a in ax.ravel():
        a.tick_params(labelsize=9); a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.015, 1, 0.93]); _stamp(fig)
    fig.savefig(os.path.join(FIG, "sq4_d1_final_part2_residuals.png"),
                dpi=150, bbox_inches="tight"); plt.close(fig)
    print("  Saved: sq4_d1_final_part2_residuals.png")

    # Fig 5 combined calibration
    fig, ax = plt.subplots(1, 2, figsize=(13.6, 5.2))
    fig.suptitle("Final two-part recombination — full eligible population",
                 fontsize=13, y=0.99)
    fig.text(0.5, 0.925, "E[Y|X] = Pr(Y>0|X) × E[Y|Y>0,X] · all 82,386 tracts",
             ha="center", fontsize=9, color=GREY)
    ax[0].plot(cc["poverty"], cc["observed"] / MILLION, "o-", color="#333", lw=2,
               ms=5, label="observed")
    ax[0].plot(cc["poverty"], cc["predicted"] / MILLION, "s--", color=GRN, lw=1.6,
               ms=4, label="two-part predicted")
    ax[0].set_title("A. Observed vs recombined predicted", fontsize=10, loc="left")
    ax[0].set_xlabel("Poverty rate (%), bin mean", fontsize=10)
    ax[0].set_ylabel("Total coverage ($M)", fontsize=10)
    ax[0].legend(fontsize=8, frameon=False)
    ax[1].plot(cc["poverty"], cc["error"] / MILLION, "o-", color=ACC2, lw=1.7, ms=5)
    ax[1].axhline(0, color="#333", lw=0.9)
    ax[1].set_title("B. Calibration gap", fontsize=10, loc="left")
    ax[1].set_xlabel("Poverty rate (%), bin mean", fontsize=10)
    ax[1].set_ylabel("predicted − observed ($M)", fontsize=10)
    for a in ax:
        a.tick_params(labelsize=9); a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.02, 1, 0.90]); _stamp(fig)
    fig.savefig(os.path.join(FIG, "sq4_d1_final_combined_calibration.png"),
                dpi=150, bbox_inches="tight"); plt.close(fig)
    print("  Saved: sq4_d1_final_combined_calibration.png")


if __name__ == "__main__":
    main()
