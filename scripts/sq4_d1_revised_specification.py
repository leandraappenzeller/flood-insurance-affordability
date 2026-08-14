"""
SQ4_D1_REVISED_SPECIFICATION.PY
==============================
**DIAGNOSTIC ONLY - NOT FINAL SQ4 RESULTS. NOTHING PROMOTED OR FROZEN.**

Full re-specification and diagnostic rerun of SQ4 D1 after the AUTHOR-APPROVED
simplification:

    REPLACE  log_pop            -> log_owner_occ = log1p(owner_occupied)
    REMOVE   owner_share        from the D1 PRIMARY specification
    REMOVE   mortgage_share     from the D1 PRIMARY specification

Locked and not reopened: the two-part architecture; Part-1 binomial logit with
LPM as targeted robustness; the Part-2 positive-only population; State FE;
county-clustered inference; flood_eal INCLUDED; sfha_share INCLUDED in PART 2
ONLY; prefirm_share EXCLUDED everywhere.

REVISED PRIMARY SPECIFICATIONS
------------------------------
    PART 1   any_nfip ~ poverty_pct + log_owner_occ + flood_eal + State FE
             all eligible tracts, logit, county-clustered, APEs reported

    PART 2   log(total coverage) ~ poverty_pct + log_owner_occ [+ risk] + State FE
             positive-coverage tracts, OLS, county-clustered
             B0 base / B1 +flood_eal / B2 +sfha_share / B3 +both

owner_share, mortgage_share and prefirm_share appear in NO primary model here.
owner_share/mortgage_share appear only inside the explicitly labelled OLD-vs-NEW
Part-1 comparison, which exists to show what the simplification changed.

THE RECOMBINATION PROBLEM, STATED UP FRONT
------------------------------------------
E[Y|X] = Pr(Y>0|X) x E[Y|Y>0,X] requires the Part-2 conditional-mean model to be
evaluable for EVERY Part-1 tract. `sfha_share` is computed from the observed NFIP
policy book and does not exist for a tract with no observed policy. It is NEVER
imputed to zero here. Consequently a B3-based unconditional prediction cannot be
formed for all eligible tracts without an assumption the author has not made, and
this script reports that as a LIVE, UNRESOLVED estimand issue rather than
silently extrapolating.

RUN
---
    python scripts/sq4_d1_revised_specification.py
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

import core_stats                                      # noqa: E402


def _load(fname, alias):
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC, fname))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


eq = _load("12_SQ4_equity.py", "_rev_equity")
rb = _load("12b_SQ4_robustness.py", "_rev_robust")

FIG_DIR = os.path.join(_ROOT, "output", "figures", "sq4")
TAB_DIR = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics", "d1_revised")
TAG = "DIAGNOSTIC - NOT A THESIS FIGURE"
GREY, ACCENT, ACCENT2, PURPLE, GREEN = "#6b7178", "#1f6f8b", "#c1666b", "#7a5195", "#2e7d5b"
MILLION, NBINS, SEED = 1e6, 20, 42

SIZE = "log_owner_occ"
P1_COLS = ["poverty_pct", SIZE, "flood_eal"]
B0 = ["poverty_pct", SIZE]
BLOCKS = {"B0": B0, "B1": B0 + ["flood_eal"], "B2": B0 + ["sfha_share"],
          "B3": B0 + ["flood_eal", "sfha_share"]}
CATS = ["NO_SFHA", "LOW_INTERIOR", "MEDIUM_INTERIOR", "HIGH_INTERIOR", "ALL_SFHA"]
REF = "MEDIUM_INTERIOR"
DUM = [c for c in CATS if c != REF]


def _save(d, n):
    p = os.path.join(TAB_DIR, n)
    d.to_csv(p, index=False)
    print(f"  Saved: {n}")


# ===========================================================================
def build():
    """All eligible tracts + sfha_share (Part-2 only). Merge is validated."""
    du, _ = eq.prepare_analysis_universe()
    assert du["fips"].is_unique, "tract key not unique in the analysis universe"
    risk = eq._h6_risk_controls()[["fips", "sfha_share"]]      # prefirm dropped
    assert risk["fips"].is_unique, "risk frame key not unique"
    d = du.merge(risk, on="fips", how="left", validate="1:1")
    d[SIZE] = np.log1p(d["owner_occupied"].astype(float))
    return d


def design(df, cols):
    sd = pd.get_dummies(df["state_fips"], prefix="state", drop_first=True)
    return eq._design(df, cols, sd)


def ols_fit(df, cols, y):
    X, names = design(df, cols)
    cty = df["fips"].str[:5].to_numpy()
    t = eq.ols(y, X, names, cluster=cty)
    b = np.asarray(t.attrs["beta"], float)
    fitted = X @ b
    resid = y - fitted
    smear = float(np.mean(np.exp(resid)))
    return {"X": X, "names": names, "cty": cty, "tidy": t, "beta": b,
            "cov": np.asarray(t.attrs["cov"], float), "fitted": fitted,
            "resid": resid, "smear": smear, "pred": np.exp(fitted) * smear,
            "r2": float(t.attrs["r2"]), "n": int(t.attrs["n"]),
            "k": int(t.attrs["k"]), "df_t": int(t.attrs["df_t"])}


def logit_fit(df, cols, y):
    X, names = design(df, cols)
    cty = df["fips"].str[:5].to_numpy()
    r = sm.GLM(y, X, family=sm.families.Binomial()).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(cty)[0]})
    return {"res": r, "X": X, "names": names, "cty": cty,
            "mu": np.asarray(r.fittedvalues, float)}


def logit_ape(res, X, p_idx):
    b = np.asarray(res.params, float)
    mu = np.asarray(res.fittedvalues, float)
    w = mu * (1 - mu)
    ape = float(w.mean() * b[p_idx])
    grad = (X * (w * (1 - 2 * mu))[:, None]).mean(axis=0) * b[p_idx]
    grad[p_idx] += w.mean()
    V = np.asarray(res.cov_params(), float)
    return ape, float(np.sqrt(max(grad @ V @ grad, 0.0)))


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


def cluster_profile(c):
    vc = pd.Series(c).value_counts()
    return {"n": int(len(c)), "clusters": int(vc.size),
            "singletons": int((vc == 1).sum()), "median_size": float(vc.median()),
            "p95_size": float(vc.quantile(.95)), "max_size": int(vc.max()),
            "top10_share": float(vc.head(10).sum() / len(c))}


def se10(b):
    return 100.0 * np.expm1(10 * b)


def arkes(f, label, pidx, df):
    n, k = f["X"].shape
    r = f["resid"]
    bp = rb.breusch_pagan(r, f["X"])
    mI, _mE, mz, _mp = core_stats.morans_i_block_residuals(r, f["cty"])
    XtXi = np.linalg.pinv(f["X"].T @ f["X"])
    lev = np.einsum("ij,jk,ik->i", f["X"], XtXi, f["X"])
    s2 = float((r ** 2).sum() / (n - k))
    cook = (r ** 2 / (k * s2)) * (lev / np.clip(1 - lev, 1e-12, None) ** 2)
    dfb = (XtXi[pidx] @ f["X"].T) * r / np.clip(1 - lev, 1e-12, None)
    cont = [c for c in f["names"] if not c.startswith("state_") and c != "const"]
    M = df[cont].to_numpy(float)
    mv = 0.0
    for i in range(M.shape[1]):
        yy = M[:, i]
        Z = np.column_stack([np.ones(len(M)), np.delete(M, i, axis=1)])
        bb = np.linalg.lstsq(Z, yy, rcond=None)[0]
        res = yy - Z @ bb
        mv = max(mv, 1 / max(1 - (1 - res.var() / yy.var()), 1e-12))
    return {"model": label, "n": n, "k": k,
            "A1_residual_mean": float(r.mean()),
            "A2_morans_I": mI, "A2_morans_z": mz,
            "A3_skew": float(pd.Series(r).skew()),
            "A3_excess_kurtosis": float(pd.Series(r).kurtosis()),
            "A4_koenker_bp_lm": bp["bp_lm"], "A4_koenker_bp_p": bp["bp_p"],
            "A5_status": "NOT DIRECTLY TESTABLE - associational interpretation",
            "max_leverage": float(lev.max()), "max_cooks_d": float(cook.max()),
            "n_cooks_gt_1": int((cook > 1).sum()),
            "max_abs_dfbeta_poverty": float(np.abs(dfb).max()),
            "max_vif_continuous": mv, "design_rank": int(np.linalg.matrix_rank(f["X"])),
            "condition_number": float(np.linalg.cond(f["X"])),
            "negative_fitted_share_dollar": float((f["pred"] < 0).mean())}


def rcs(x, knots):
    t = np.asarray(knots, float)
    den = (t[-1] - t[0]) ** (2 / 3)
    out = []
    for j in range(len(t) - 2):
        cu = lambda v, kn: np.clip(v - kn, 0, None) ** 3
        out.append((cu(x, t[j])
                    - cu(x, t[-2]) * (t[-1] - t[j]) / (t[-1] - t[-2])
                    + cu(x, t[-1]) * (t[-2] - t[j]) / (t[-1] - t[-2])) / den)
    return np.column_stack(out)


# ===========================================================================
def main():
    os.makedirs(TAB_DIR, exist_ok=True)
    os.makedirs(FIG_DIR, exist_ok=True)
    t0 = time.time()
    print("=" * 84)
    print("SQ4 D1 REVISED SPECIFICATION - DIAGNOSTIC RERUN (nothing promoted)")
    print(f"  size control : {SIZE} = log1p(owner_occupied)")
    print("  removed from primary: owner_share, mortgage_share, log_pop")
    print("=" * 84)

    d = build()

    # ---------------- owner_occupied source check -------------------
    oo = d["owner_occupied"].astype(float)
    src = pd.DataFrame([{
        "project_column": "owner_occupied",
        "acs_table": "B25003", "acs_variable": "B25003_002E",
        "concept": "owner-occupied occupied housing units (ACS 5-year)",
        "traced_at": "04_acs_data_load.py:146-147 variables->labels mapping; "
                     "documented at 05_acs_quality_check.py:1024",
        "cross_table_identity": "05_acs_quality_check.py:71 asserts "
                                "owner_units_total (B25091_001E) == B25003_002E",
        "identity_holds_in_data": bool((d["owner_occupied"] == d["owner_units_total"]).all()),
        "n": int(len(oo)), "missing": int(oo.isna().sum()),
        "n_zero": int((oo == 0).sum()), "share_zero": float((oo == 0).mean()),
        "min": float(oo.min()), "p1": float(oo.quantile(.01)),
        "p25": float(oo.quantile(.25)), "median": float(oo.median()),
        "p75": float(oo.quantile(.75)), "p99": float(oo.quantile(.99)),
        "max": float(oo.max()),
        "transformation": "log1p(owner_occupied)",
        "limitation": "B25003_002E is ALL owner-occupied occupied housing units; "
                      "it is NOT owner-occupied detached single-family units and "
                      "is only an APPROXIMATE NFIP-relevant exposure stock",
    }])
    print(f"\n--- owner_occupied source check ---")
    print(f"  B25003_002E confirmed; identity with owner_units_total holds: "
          f"{bool((d['owner_occupied'] == d['owner_units_total']).all())}")
    print(f"  n={len(oo):,} missing={int(oo.isna().sum())} zeros={int((oo==0).sum()):,} "
          f"({float((oo==0).mean()):.4%})")
    print(f"  min {oo.min():,.0f}  p1 {oo.quantile(.01):,.0f}  med {oo.median():,.0f}  "
          f"p99 {oo.quantile(.99):,.0f}  max {oo.max():,.0f}")
    _save(src, "d1_revised_owner_occ_source_check.csv")

    # ---------------- sample accounting -----------------------------
    pos = d[d["cov_sum_y1"] > 0]
    acct = pd.DataFrame([{
        "n_eligible_tracts": len(d),
        "n_positive_coverage": len(pos),
        "n_zero_coverage": int((d["cov_sum_y1"] <= 0).sum()),
        "tract_key_unique": bool(d["fips"].is_unique),
        "n_with_owner_occupied": int(d["owner_occupied"].notna().sum()),
        "n_with_flood_eal": int(d["flood_eal"].notna().sum()),
        "n_with_sfha_share_all": int(d["sfha_share"].notna().sum()),
        "n_with_sfha_share_positive": int(pos["sfha_share"].notna().sum()),
        "n_positive_missing_sfha": int(pos["sfha_share"].isna().sum()),
        "n_zero_cov_missing_sfha": int(d[d["cov_sum_y1"] <= 0]["sfha_share"].isna().sum()),
        "part1_estimation_n": int(d.dropna(subset=P1_COLS).shape[0]),
        "part2_common_n": int(pos.dropna(subset=B0 + ["flood_eal", "sfha_share"]).shape[0]),
    }])
    print("\n--- sample accounting ---")
    for k, v in acct.iloc[0].items():
        print(f"  {k:34s} {v}")
    _save(acct, "d1_revised_sample_accounting.csv")

    # sfha loss audit
    miss = pos[pos["sfha_share"].isna()]
    matched = pos[pos["sfha_share"].notna()]
    loss = pd.DataFrame([{
        "n_positive_missing_sfha": len(miss),
        "share_of_positive": len(miss) / len(pos),
        "share_of_positive_coverage_dollars": float(
            miss["cov_sum_y1"].sum() / pos["cov_sum_y1"].sum()),
        "mean_poverty_missing": float(miss["poverty_pct"].mean()),
        "median_poverty_missing": float(miss["poverty_pct"].median()),
        "mean_poverty_matched": float(matched["poverty_pct"].mean()),
        "median_policies_missing": float(miss["n_policies_y1"].median()),
        "share_fractional_policy_count": float((miss["n_policies_y1"] % 1 != 0).mean()),
        "reason": "crosswalk-allocated fractional tracts with no raw NFIP censusTract "
                  "row, so aggregate_outcome_year produces no sfha_share",
    }])
    print(f"\n  sfha_share loss: {len(miss):,} positive tracts "
          f"({len(miss)/len(pos):.3%}), holding "
          f"{float(miss['cov_sum_y1'].sum()/pos['cov_sum_y1'].sum()):.4%} of coverage; "
          f"poverty {miss['poverty_pct'].mean():.2f}% vs {matched['poverty_pct'].mean():.2f}%")
    _save(loss, "d1_revised_sfha_sample_loss.csv")

    # ================= PART 1 =======================================
    print("\n" + "=" * 84)
    print("PART 1 - REVISED LOGIT")
    print("=" * 84)
    p1 = d.dropna(subset=P1_COLS).reset_index(drop=True)
    y1 = (p1["cov_sum_y1"] > 0).astype(float).to_numpy()
    pov1 = p1["poverty_pct"].to_numpy(float)
    L = logit_fit(p1, P1_COLS, y1)
    pi = L["names"].index("poverty_pct")
    ape, ape_se = logit_ape(L["res"], L["X"], pi)
    mu = L["mu"]
    brier = float(np.mean((mu - y1) ** 2))
    ll = float(np.mean(y1 * np.log(np.clip(mu, 1e-12, 1)) +
                       (1 - y1) * np.log(np.clip(1 - mu, 1e-12, 1))))
    cL = calib(pov1, y1, mu, "logit")
    sl = np.polyfit(cL["predicted"], cL["observed"], 1)
    print(f"  n={len(p1):,}  converged={L['res'].converged}  "
          f"iters={L['res'].fit_history['iteration']}")
    print(f"  fitted probability range [{mu.min():.6f}, {mu.max():.6f}]  "
          f"separation={bool(mu.min() <= 1e-8 or mu.max() >= 1 - 1e-8)}")
    print(f"  poverty log-odds {L['res'].params[pi]:+.6f} (cluster se {L['res'].bse[pi]:.6f})")
    print(f"  APE  +1pp = {ape:+.6f} (cluster delta-method se {ape_se:.6f})")
    print(f"  APE +10pp = {10*ape:+.4f} probability points")
    print(f"  Brier {brier:.5f}  log-loss {-ll:.5f}  deviance {L['res'].deviance:,.1f}")
    print(f"  calibration slope {sl[0]:.4f} intercept {sl[1]:+.4f}  "
          f"max gap {cL['abs_error'].max():.5f}")
    tcz = 1.959963985
    p1row = pd.DataFrame([{
        "spec": "REVISED_LOGIT", "controls": " + ".join(P1_COLS[1:]) + " + State FE",
        "n": len(p1), **cluster_profile(L["cty"]),
        "poverty_log_odds": float(L["res"].params[pi]),
        "poverty_log_odds_se": float(L["res"].bse[pi]),
        "poverty_log_odds_ci_lo": float(L["res"].params[pi] - tcz * L["res"].bse[pi]),
        "poverty_log_odds_ci_hi": float(L["res"].params[pi] + tcz * L["res"].bse[pi]),
        "APE_1pp": ape, "APE_1pp_se": ape_se,
        "APE_1pp_ci_lo": ape - tcz * ape_se, "APE_1pp_ci_hi": ape + tcz * ape_se,
        "APE_10pp": 10 * ape, "APE_10pp_ci_lo": 10 * (ape - tcz * ape_se),
        "APE_10pp_ci_hi": 10 * (ape + tcz * ape_se),
        "brier": brier, "log_loss": -ll, "deviance": float(L["res"].deviance),
        "converged": bool(L["res"].converged),
        "iterations": int(L["res"].fit_history["iteration"]),
        "fitted_min": float(mu.min()), "fitted_max": float(mu.max()),
        "separation_detected": bool(mu.min() <= 1e-8 or mu.max() >= 1 - 1e-8),
        "calibration_slope": float(sl[0]), "calibration_intercept": float(sl[1]),
        "max_calib_gap": float(cL["abs_error"].max()),
        "note": "DIAGNOSTIC ONLY"}])
    _save(p1row, "d1_revised_part1_logit.csv")

    r1 = y1 - mu
    mI1 = core_stats.morans_i_block_residuals(r1, L["cty"])
    _save(pd.DataFrame([{**cluster_profile(L["cty"]),
                         "morans_I_response_resid": mI1[0], "morans_z": mI1[2],
                         "residual_type": "response residual (y - phat)",
                         "note": "DIAGNOSTIC ONLY"}]),
          "d1_revised_part1_logit_diagnostics.csv")
    print(f"  Moran's I (response residuals) {mI1[0]:.4f} (z {mI1[2]:,.1f})")

    # LPM robustness
    Lp = ols_fit(p1, P1_COLS, y1)
    lp = Lp["tidy"].iloc[pi]
    fitl = Lp["fitted"]
    print(f"\n  LPM robustness: poverty {lp['coef']:+.6f}/pp  +10pp {10*lp['coef']:+.4f}"
          f"  fitted [{fitl.min():.4f},{fitl.max():.4f}]  "
          f"<0 {float((fitl<0).mean()):.3%}  >1 {float((fitl>1).mean()):.3%}")
    _save(pd.DataFrame([{
        "spec": "REVISED_LPM_ROBUSTNESS", "n": Lp["n"],
        "poverty_beta": float(lp["coef"]), "se_cluster": float(lp["se"]),
        "poverty_10pp": 10 * float(lp["coef"]),
        "r2": Lp["r2"], "adj_r2": 1 - (1 - Lp["r2"]) * (Lp["n"] - 1) / (Lp["n"] - Lp["k"]),
        "brier": float(np.mean((np.clip(fitl, 0, 1) - y1) ** 2)),
        "rmse": float(np.sqrt(np.mean((y1 - fitl) ** 2))),
        "mae": float(np.mean(np.abs(y1 - fitl))),
        "n_fitted_lt0": int((fitl < 0).sum()), "share_fitted_lt0": float((fitl < 0).mean()),
        "n_fitted_gt1": int((fitl > 1).sum()), "share_fitted_gt1": float((fitl > 1).mean()),
        "note": "TARGETED ROBUSTNESS ONLY - logit remains the locked Part-1 estimator"}]),
        "d1_revised_part1_lpm_robustness.csv")

    # OLD vs NEW controls, same sample
    OLD = ["poverty_pct", "owner_share", "mortgage_share", "log_pop", "flood_eal"]
    common = d.dropna(subset=list(set(OLD + P1_COLS))).reset_index(drop=True)
    yc = (common["cov_sum_y1"] > 0).astype(float).to_numpy()
    povc = common["poverty_pct"].to_numpy(float)
    ovn = []
    for lab, cols in (("OLD (owner+mortgage+log_pop)", OLD),
                      ("NEW (log_owner_occ)", P1_COLS)):
        Lx = logit_fit(common, cols, yc)
        ix = Lx["names"].index("poverty_pct")
        a, ase = logit_ape(Lx["res"], Lx["X"], ix)
        mux = Lx["mu"]
        cx = calib(povc, yc, mux, lab)
        slx = np.polyfit(cx["predicted"], cx["observed"], 1)
        ovn.append({"spec": lab, "n": len(common), "k_params": Lx["X"].shape[1],
                    "APE_10pp": 10 * a, "APE_10pp_se": 10 * ase,
                    "brier": float(np.mean((mux - yc) ** 2)),
                    "log_loss": float(-np.mean(yc * np.log(np.clip(mux, 1e-12, 1)) +
                                               (1 - yc) * np.log(np.clip(1 - mux, 1e-12, 1)))),
                    "deviance": float(Lx["res"].deviance),
                    "calibration_slope": float(slx[0]),
                    "calibration_intercept": float(slx[1]),
                    "max_calib_gap": float(cx["abs_error"].max())})
    ovndf = pd.DataFrame(ovn)
    ovndf["note"] = "diagnostic transparency comparison, NOT model shopping"
    print("\n--- Part 1: OLD vs NEW control logic (same sample) ---")
    print(ovndf.to_string(index=False, float_format=lambda v: f"{v:12.5f}"))
    _save(ovndf, "d1_revised_part1_old_vs_new_controls.csv")

    # ================= PART 2 =======================================
    print("\n" + "=" * 84)
    print("PART 2 - REVISED BASE + RISK-INCREMENT GRID")
    print("=" * 84)
    p2 = pos.dropna(subset=B0 + ["flood_eal", "sfha_share"]).reset_index(drop=True)
    y2 = np.log(p2["cov_sum_y1"].to_numpy(float))
    yd = p2["cov_sum_y1"].to_numpy(float)
    pov2 = p2["poverty_pct"].to_numpy(float)
    print(f"  common Part-2 sample n={len(p2):,}  clusters="
          f"{p2['fips'].str[:5].nunique():,}")

    fits, brows, cals = {}, {}, {}
    for nm, cols in BLOCKS.items():
        f = ols_fit(p2, cols, y2)
        fits[nm] = f
        ix = f["names"].index("poverty_pct")
        r = f["tidy"].iloc[ix]
        tc = float(stats.t.ppf(0.975, f["df_t"]))
        cg = calib(pov2, yd, f["pred"], nm)
        cals[nm] = cg
        brows[nm] = {
            "block": nm, "controls": " + ".join(cols[1:]) or "(size only)",
            "n": f["n"], "clusters": int(pd.Series(f["cty"]).nunique()),
            "poverty_beta": float(r["coef"]), "se_cluster": float(r["se"]),
            "ci_lo": float(r["coef"] - tc * r["se"]),
            "ci_hi": float(r["coef"] + tc * r["se"]),
            "semi_elast_1pp_pct": 100 * np.expm1(float(r["coef"])),
            "semi_elast_10pp_pct": se10(float(r["coef"])),
            "r2": f["r2"],
            "adj_r2": 1 - (1 - f["r2"]) * (f["n"] - 1) / (f["n"] - f["k"]),
            "log_rmse": float(np.sqrt((f["resid"] ** 2).mean())),
            "log_mae": float(np.abs(f["resid"]).mean()),
            "dollar_rmse": float(np.sqrt(np.mean((yd - f["pred"]) ** 2))),
            "dollar_mae": float(np.mean(np.abs(yd - f["pred"]))),
            "max_poverty_bin_gap": float(cg["abs_error"].max()),
            "mean_poverty_bin_gap": float(cg["abs_error"].mean()),
            "top_decile_rel_error": float(cg["rel_error"].iloc[-1]),
            "duan_factor": f["smear"]}
    b0b = brows["B0"]["poverty_beta"]
    for nm in BLOCKS:
        brows[nm]["abs_change_vs_B0"] = brows[nm]["poverty_beta"] - b0b
        brows[nm]["pct_change_vs_B0"] = 100 * (brows[nm]["poverty_beta"] - b0b) / abs(b0b)
    bl = pd.DataFrame([brows[n] for n in BLOCKS])
    bl["note"] = "nested associational specifications - NOT mediation"
    print(bl[["block", "controls", "poverty_beta", "se_cluster",
              "semi_elast_10pp_pct", "pct_change_vs_B0", "r2", "dollar_mae",
              "max_poverty_bin_gap"]].to_string(index=False,
                                                float_format=lambda v: f"{v:13.5f}"))
    _save(bl, "d1_revised_part2_risk_blocks.csv")

    inc = []
    for nm, a, b in (("flood_eal | sfha_share", "B2", "B3"),
                     ("sfha_share | flood_eal", "B1", "B3")):
        A, B = brows[a], brows[b]
        inc.append({"increment": nm, "from_block": a, "to_block": b,
                    "beta_from": A["poverty_beta"], "beta_to": B["poverty_beta"],
                    "abs_change": B["poverty_beta"] - A["poverty_beta"],
                    "pct_change": 100 * (B["poverty_beta"] - A["poverty_beta"]) / abs(A["poverty_beta"]),
                    "semi10_from": A["semi_elast_10pp_pct"],
                    "semi10_to": B["semi_elast_10pp_pct"],
                    "semi10_change_pp": B["semi_elast_10pp_pct"] - A["semi_elast_10pp_pct"],
                    "r2_gain": B["r2"] - A["r2"],
                    "dollar_mae_change": B["dollar_mae"] - A["dollar_mae"],
                    "max_gap_change": B["max_poverty_bin_gap"] - A["max_poverty_bin_gap"]})
    incdf = pd.DataFrame(inc)
    incdf["note"] = "conditional specification increments - attenuates/strengthens after adjustment"
    print("\n--- conditional increments ---")
    print(incdf[["increment", "beta_from", "beta_to", "pct_change",
                 "semi10_change_pp", "r2_gain"]].to_string(
        index=False, float_format=lambda v: f"{v:12.5f}"))
    d1_ = brows["B1"]["poverty_beta"] - b0b
    d2_ = brows["B2"]["poverty_beta"] - b0b
    d3_ = brows["B3"]["poverty_beta"] - b0b
    print(f"  non-additivity (joint - sum of separate): {d3_ - (d1_ + d2_):+.6f}")
    _save(incdf, "d1_revised_part2_risk_conditional_increments.csv")

    # ---------------- functional form under new B3 ------------------
    print("\n--- poverty functional form under the REVISED B3 ---")
    centre = float(np.median(pov2))
    p2q = p2.copy()
    p2q["poverty_c"] = pov2 - centre
    p2q["poverty_c2"] = p2q["poverty_c"] ** 2
    knots = np.percentile(pov2, [5, 35, 65, 95])
    S = rcs(pov2, knots)
    p2s = p2.copy()
    for j in range(S.shape[1]):
        p2s[f"rcs{j+1}"] = S[:, j]
    FF = {
        "F1 linear": (p2, BLOCKS["B3"]),
        "F2 quadratic": (p2q, ["poverty_c", "poverty_c2", SIZE, "flood_eal", "sfha_share"]),
        "F3 spline": (p2s, ["poverty_pct"] + [f"rcs{j+1}" for j in range(S.shape[1])]
                      + [SIZE, "flood_eal", "sfha_share"]),
    }
    frows, fcals = [], {}
    for nm, (frame, cols) in FF.items():
        f = ols_fit(frame, cols, y2)
        cg = calib(pov2, yd, f["pred"], nm)
        fcals[nm] = cg
        hi20 = cg[cg["poverty"] > 20]
        frows.append({"form": nm, "k": f["k"], "r2": f["r2"],
                      "adj_r2": 1 - (1 - f["r2"]) * (f["n"] - 1) / (f["n"] - f["k"]),
                      "log_rmse": float(np.sqrt((f["resid"] ** 2).mean())),
                      "log_mae": float(np.abs(f["resid"]).mean()),
                      "dollar_rmse": float(np.sqrt(np.mean((yd - f["pred"]) ** 2))),
                      "dollar_mae": float(np.mean(np.abs(yd - f["pred"]))),
                      "max_bin_gap": float(cg["abs_error"].max()),
                      "mean_bin_gap": float(cg["abs_error"].mean()),
                      "gap_above_20pct_pov": float(hi20["abs_error"].max()),
                      "top_decile_rel_error": float(cg["rel_error"].iloc[-1]),
                      "resid_skew": float(pd.Series(f["resid"]).skew()),
                      "resid_excess_kurtosis": float(pd.Series(f["resid"]).kurtosis())})
    ff = pd.DataFrame(frows)
    ff["note"] = "form NOT chosen by p-value"
    print(ff[["form", "k", "r2", "dollar_mae", "max_bin_gap", "gap_above_20pct_pov",
              "top_decile_rel_error"]].to_string(index=False,
                                                 float_format=lambda v: f"{v:14.5f}"))
    fq = ols_fit(p2q, FF["F2 quadratic"][1], y2)
    qi = fq["names"].index("poverty_c2")
    print(f"  quadratic term {fq['tidy'].iloc[qi]['coef']:+.3e} "
          f"(se {fq['tidy'].iloc[qi]['se']:.3e}) - not the deciding evidence")
    _save(ff, "d1_revised_part2_functional_form.csv")

    # ---------------- levels vs log reference ------------------------
    lev = ols_fit(p2, BLOCKS["B3"], yd)
    li = lev["names"].index("poverty_pct")
    lr = lev["tidy"].iloc[li]
    levneg = float((lev["fitted"] < 0).mean())
    bpl = rb.breusch_pagan(lev["resid"], lev["X"])
    logf = fits["B3"]
    lvl = pd.DataFrame([
        {"spec": "LEVELS OLS (reference)", "poverty_coef": float(lr["coef"]),
         "poverty_se": float(lr["se"]), "r2": lev["r2"],
         "negative_fitted_share": levneg,
         "resid_skew": float(pd.Series(lev["resid"]).skew()),
         "resid_excess_kurtosis": float(pd.Series(lev["resid"]).kurtosis()),
         "koenker_bp_lm": bpl["bp_lm"],
         "dollar_rmse": float(np.sqrt(np.mean((yd - lev["fitted"]) ** 2))),
         "dollar_mae": float(np.mean(np.abs(yd - lev["fitted"])))},
        {"spec": "LOG OLS + Duan (leading)", "poverty_coef": brows["B3"]["poverty_beta"],
         "poverty_se": brows["B3"]["se_cluster"], "r2": logf["r2"],
         "negative_fitted_share": float((logf["pred"] < 0).mean()),
         "resid_skew": float(pd.Series(logf["resid"]).skew()),
         "resid_excess_kurtosis": float(pd.Series(logf["resid"]).kurtosis()),
         "koenker_bp_lm": rb.breusch_pagan(logf["resid"], logf["X"])["bp_lm"],
         "dollar_rmse": brows["B3"]["dollar_rmse"],
         "dollar_mae": brows["B3"]["dollar_mae"]}])
    lvl["note"] = "R2 NOT comparable across different dependent variables"
    print("\n--- levels vs log reference (revised controls) ---")
    print(lvl.to_string(index=False, float_format=lambda v: f"{v:14.5f}"))
    _save(lvl, "d1_revised_part2_levels_vs_log.csv")

    # ---------------- SFHA five-bin rerun ---------------------------
    print("\n" + "=" * 84)
    print("SFHA FIVE-BIN RERUN UNDER THE REVISED B3")
    print("=" * 84)
    s = p2["sfha_share"]
    interior = s[(s > 0) & (s < 1)]
    raw1, raw2 = np.quantile(interior, [1 / 3, 2 / 3])
    vals = np.sort(interior.unique())
    t1 = float(vals[vals <= raw1].max())
    t2 = float(vals[vals <= raw2].max())
    cat = pd.Series(index=p2.index, dtype=object)
    cat[s == 0] = "NO_SFHA"
    cat[(s > 0) & (s <= t1)] = "LOW_INTERIOR"
    cat[(s > t1) & (s <= t2)] = "MEDIUM_INTERIOR"
    cat[(s > t2) & (s < 1)] = "HIGH_INTERIOR"
    cat[s == 1] = "ALL_SFHA"
    p2 = p2.assign(sfha_cat=pd.Categorical(cat, categories=CATS, ordered=True))
    cnt = p2["sfha_cat"].value_counts().reindex(CATS)
    print(f"  interior thresholds t1={t1:.10f} t2={t2:.10f}  "
          f"(mass at t1: {int((interior==t1).sum()):,})")
    print("  " + "  ".join(f"{c}={cnt[c]:,}" for c in CATS))
    _save(pd.DataFrame([{"raw_q33": float(raw1), "raw_q67": float(raw2),
                         "operational_t1": t1, "operational_t2": t2,
                         "mass_at_t1": int((interior == t1).sum()),
                         "mass_at_t2": int((interior == t2).sum()),
                         **{f"n_{c}": int(cnt[c]) for c in CATS},
                         "note": "empirical composition groups, NOT regulatory thresholds"}]),
          "d1_revised_sfha_five_bin_cutpoints.csv")

    p2["_lc"] = y2
    desc = p2.groupby("sfha_cat", observed=True).apply(lambda g: pd.Series({
        "n": len(g), "median_sfha": g["sfha_share"].median(),
        "median_policies": g["n_policies_y1"].median(),
        "share_lt5_policies": float((g["n_policies_y1"] < 5).mean()),
        "mean_poverty": g["poverty_pct"].mean(),
        "mean_log_coverage": g["_lc"].mean(),
        "median_coverage": g["cov_sum_y1"].median()}),
        include_groups=False).reindex(CATS)
    print(desc.to_string(float_format=lambda v: f"{v:14,.4f}"))
    _save(desc.reset_index().assign(note="DIAGNOSTIC ONLY"),
          "d1_revised_sfha_five_bin_descriptives.csv")

    for c in DUM:
        p2[f"cat_{c}"] = (p2["sfha_cat"] == c).astype(float)
    S0f = fits["B3"]
    S1f = ols_fit(p2, B0 + ["flood_eal"] + [f"cat_{c}" for c in DUM], y2)
    c0g = cals["B3"]
    c1g = calib(pov2, yd, S1f["pred"], "S1_FIVE_BIN")
    s0i = S0f["names"].index("poverty_pct")
    s1i = S1f["names"].index("poverty_pct")
    cmp = pd.DataFrame([
        {"spec": "S0_LINEAR_SFHA", "k": S0f["k"],
         "poverty_beta": float(S0f["tidy"].iloc[s0i]["coef"]),
         "poverty_10pp": se10(float(S0f["tidy"].iloc[s0i]["coef"])),
         "r2": S0f["r2"],
         "adj_r2": 1 - (1 - S0f["r2"]) * (S0f["n"] - 1) / (S0f["n"] - S0f["k"]),
         "dollar_rmse": brows["B3"]["dollar_rmse"], "dollar_mae": brows["B3"]["dollar_mae"],
         "max_bin_gap": float(c0g["abs_error"].max()),
         "top_decile_rel_error": float(c0g["rel_error"].iloc[-1]),
         "resid_skew": float(pd.Series(S0f["resid"]).skew()),
         "resid_excess_kurtosis": float(pd.Series(S0f["resid"]).kurtosis()),
         "duan": S0f["smear"]},
        {"spec": "S1_FIVE_BIN_SFHA", "k": S1f["k"],
         "poverty_beta": float(S1f["tidy"].iloc[s1i]["coef"]),
         "poverty_10pp": se10(float(S1f["tidy"].iloc[s1i]["coef"])),
         "r2": S1f["r2"],
         "adj_r2": 1 - (1 - S1f["r2"]) * (S1f["n"] - 1) / (S1f["n"] - S1f["k"]),
         "dollar_rmse": float(np.sqrt(np.mean((yd - S1f["pred"]) ** 2))),
         "dollar_mae": float(np.mean(np.abs(yd - S1f["pred"]))),
         "max_bin_gap": float(c1g["abs_error"].max()),
         "top_decile_rel_error": float(c1g["rel_error"].iloc[-1]),
         "resid_skew": float(pd.Series(S1f["resid"]).skew()),
         "resid_excess_kurtosis": float(pd.Series(S1f["resid"]).kurtosis()),
         "duan": S1f["smear"]}])
    cmp["note"] = "DIAGNOSTIC ONLY - five-bin not promoted"
    print("\n--- S0 linear vs S1 five-bin (revised controls) ---")
    print(cmp.to_string(index=False, float_format=lambda v: f"{v:14.5f}"))
    _save(cmp, "d1_revised_sfha_linear_vs_bins.csv")

    # adjusted predictions per category
    tcs = float(stats.t.ppf(0.975, S1f["df_t"]))
    adj = []
    for c in CATS:
        Xg = S1f["X"].copy()
        for cc in DUM:
            Xg[:, S1f["names"].index(f"cat_{cc}")] = 1.0 if cc == c else 0.0
        Lg = Xg.mean(axis=0)
        a_ = float(Lg @ S1f["beta"])
        se_ = float(np.sqrt(max(Lg @ S1f["cov"] @ Lg, 0.0)))
        adj.append({"category": c, "n": int(cnt[c]), "adj_pred_log": a_,
                    "ci_lo": a_ - tcs * se_, "ci_hi": a_ + tcs * se_})
    adjdf = pd.DataFrame(adj)
    print("\n  adjusted predicted log coverage by category:")
    print(adjdf.to_string(index=False, float_format=lambda v: f"{v:12.5f}"))

    # small-book crosstab
    p2["_pc"] = pd.cut(p2["n_policies_y1"], [-np.inf, 5, 10, 25, np.inf],
                       right=False, labels=["<5", "5-9", "10-24", "25+"])
    ct = pd.crosstab(p2["_pc"], p2["sfha_cat"], normalize="index") * 100
    print("\n  SFHA category share within policy-count strata (%):")
    print(ct.to_string(float_format=lambda v: f"{v:8.2f}"))
    sp = stats.spearmanr(desc["share_lt5_policies"], adjdf["adj_pred_log"]).statistic
    print(f"  Spearman(share<5 policies, adjusted prediction) = {sp:+.4f}")
    _save(ct.reset_index().assign(note="DESCRIPTIVE ONLY - policy count never a control"),
          "d1_revised_sfha_bins_by_policy_count.csv")

    # ---------------- retransformation ------------------------------
    f3 = fits["B3"]
    tt = pd.DataFrame({"p": pov2, "r": f3["resid"], "yhat": np.exp(f3["fitted"]),
                       "y": yd})
    tt["_b"] = pd.qcut(tt["p"].rank(method="first"), NBINS, labels=False)
    sm_ = tt.groupby("_b").apply(lambda x: pd.Series({
        "poverty": x["p"].mean(), "resid_sd": x["r"].std(ddof=1),
        "local_smear": float(np.mean(np.exp(x["r"]))),
        "observed": x["y"].mean(),
        "pred_global": float(np.mean(x["yhat"]) * f3["smear"]),
        "pred_local": float(np.mean(x["yhat"] * np.mean(np.exp(x["r"]))))}),
        include_groups=False).reset_index(drop=True)
    sm_["gap_global"] = sm_["pred_global"] - sm_["observed"]
    sm_["gap_local"] = sm_["pred_local"] - sm_["observed"]
    print(f"\n--- retransformation (B3) ---")
    print(f"  global Duan {f3['smear']:.4f}   local range "
          f"{sm_['local_smear'].min():.4f}-{sm_['local_smear'].max():.4f}")
    print(f"  residual SD {sm_['resid_sd'].min():.4f} -> {sm_['resid_sd'].max():.4f}")
    print(f"  max |gap| global {sm_['gap_global'].abs().max()/MILLION:.3f}$M   "
          f"local {sm_['gap_local'].abs().max()/MILLION:.3f}$M")
    sm_["note"] = "DIAGNOSTIC ONLY - local smearing NOT adopted"
    _save(sm_, "d1_revised_retransformation.csv")

    # ---------------- assumptions -----------------------------------
    ak = arkes(f3, "B3 log-OLS linear poverty", f3["names"].index("poverty_pct"), p2)
    ak["note"] = "DIAGNOSTIC ONLY"
    print(f"\n--- B3 assumptions: skew {ak['A3_skew']:.3f} exkurt "
          f"{ak['A3_excess_kurtosis']:.3f} BP {ak['A4_koenker_bp_lm']:,.0f} "
          f"MoranI {ak['A2_morans_I']:.4f} maxCook {ak['max_cooks_d']:.5f} "
          f"maxVIF {ak['max_vif_continuous']:.2f} cond {ak['condition_number']:,.0f}")
    _save(pd.DataFrame([ak]), "d1_revised_part2_assumptions.csv")

    # ---------------- leave-one-state-out ---------------------------
    print("\n--- leave-one-State-out ---")
    loo = []
    st1 = p1["state_fips"].to_numpy()
    st2 = p2["state_fips"].to_numpy()
    for sname in sorted(set(st1) | set(st2)):
        rec = {"state": sname}
        m1 = st1 != sname
        if m1.sum() > 100:
            sub = p1[m1]
            Lx = logit_fit(sub, P1_COLS, (sub["cov_sum_y1"] > 0).astype(float).to_numpy())
            a_, _ = logit_ape(Lx["res"], Lx["X"], Lx["names"].index("poverty_pct"))
            rec["part1_APE_10pp"] = 10 * a_
        m2 = st2 != sname
        if m2.sum() > 100:
            sub2 = p2[m2]
            fx = ols_fit(sub2, BLOCKS["B3"], np.log(sub2["cov_sum_y1"].to_numpy(float)))
            rec["part2_semi10_pct"] = se10(
                float(fx["tidy"].iloc[fx["names"].index("poverty_pct")]["coef"]))
        loo.append(rec)
    loodf = pd.DataFrame(loo)
    base1, base2 = 10 * ape, brows["B3"]["semi_elast_10pp_pct"]
    loodf["part1_pct_change"] = 100 * (loodf["part1_APE_10pp"] - base1) / abs(base1)
    loodf["part2_pct_change"] = 100 * (loodf["part2_semi10_pct"] - base2) / abs(base2)
    loodf["note"] = ("combined unconditional quantity NOT reported - see the "
                     "recombination feasibility issue")
    print(f"  baseline Part1 APE(+10pp) {base1:+.4f}   Part2 +10pp {base2:+.3f}%")
    for sname in ("12", "22", "48", "06", "36"):
        r = loodf[loodf["state"] == sname]
        if len(r):
            r = r.iloc[0]
            print(f"    drop {sname}: Part1 {r['part1_APE_10pp']:+.4f} "
                  f"({r['part1_pct_change']:+.2f}%)   Part2 {r['part2_semi10_pct']:+.3f}% "
                  f"({r['part2_pct_change']:+.2f}%)")
    w1 = loodf.iloc[loodf["part1_pct_change"].abs().argmax()]
    w2 = loodf.iloc[loodf["part2_pct_change"].abs().argmax()]
    print(f"  largest Part1 swing {w1['part1_pct_change']:+.2f}% (State {w1['state']})")
    print(f"  largest Part2 swing {w2['part2_pct_change']:+.2f}% (State {w2['state']})")
    _save(loodf, "d1_revised_leave_one_state_out.csv")

    # ---------------- recombination feasibility ---------------------
    print("\n" + "=" * 84)
    print("TWO-PART RECOMBINATION FEASIBILITY")
    print("=" * 84)
    n_all = len(p1)
    need_sfha = p1["sfha_share"].isna().sum()
    feas = pd.DataFrame([
        {"part2_model": "B0 (poverty + log_owner_occ)", "requires_sfha": False,
         "evaluable_on_all_eligible": True, "n_not_evaluable": 0,
         "share_not_evaluable": 0.0,
         "verdict": "unconditional recombination FEASIBLE"},
        {"part2_model": "B1 (+ flood_eal)", "requires_sfha": False,
         "evaluable_on_all_eligible": True, "n_not_evaluable": 0,
         "share_not_evaluable": 0.0,
         "verdict": "unconditional recombination FEASIBLE"},
        {"part2_model": "B2 (+ sfha_share)", "requires_sfha": True,
         "evaluable_on_all_eligible": False, "n_not_evaluable": int(need_sfha),
         "share_not_evaluable": float(need_sfha / n_all),
         "verdict": "NOT FEASIBLE without inventing sfha_share"},
        {"part2_model": "B3 (+ flood_eal + sfha_share)", "requires_sfha": True,
         "evaluable_on_all_eligible": False, "n_not_evaluable": int(need_sfha),
         "share_not_evaluable": float(need_sfha / n_all),
         "verdict": "NOT FEASIBLE without inventing sfha_share"}])
    feas["note"] = ("sfha_share is undefined for tracts with no observed policy; "
                    "it is NEVER imputed to 0")
    print(feas.to_string(index=False))
    print(f"\n  {need_sfha:,} of {n_all:,} eligible tracts ({need_sfha/n_all:.2%}) "
          f"have no sfha_share and therefore no B2/B3 conditional mean.")
    _save(feas, "d1_revised_recombination_feasibility.csv")

    # ---------------- figures ---------------------------------------
    print("\n--- FIGURES ---")
    _figs(p1, pov1, y1, mu, cL, ovndf, p2, pov2, y2, yd, bl, cals, fcals,
          desc, adjdf, cnt, f3, sm_, ct)

    print(f"\nRuntime {time.time()-t0:.0f}s")
    print("=" * 84)
    print("REVISED SPECIFICATION EVALUATED. NOTHING PROMOTED OR FROZEN.")
    print("=" * 84)


def _stamp(fig):
    fig.text(0.995, 0.005, TAG, ha="right", va="bottom", fontsize=7.5,
             color=ACCENT2, style="italic")


def _figs(p1, pov1, y1, mu, cL, ovn, p2, pov2, y2, yd, bl, cals, fcals,
          desc, adjdf, cnt, f3, sm_, ct):
    # Fig 1 Part-1 presence
    fig, ax = plt.subplots(1, 2, figsize=(13.5, 5.2))
    fig.suptitle("Revised Part 1 — observed NFIP presence", fontsize=13, y=0.99)
    fig.text(0.5, 0.925, "poverty + log_owner_occ + flood_eal + State FE · "
             "logit · county-clustered", ha="center", fontsize=9, color=GREY)
    for nb, st in ((10, ":"), (20, "-"), (40, "--")):
        g = calib(pov1, y1, mu, "", nb)
        ax[0].plot(g["poverty"], 100 * g["observed"], st, color=ACCENT,
                   lw=1.6, label=f"observed, {nb} bins")
    ax[0].set_title("A. Observed presence, bin sensitivity", fontsize=10, loc="left")
    ax[0].set_xlabel("Poverty rate (%)", fontsize=10)
    ax[0].set_ylabel("Tracts with any observed NFIP coverage (%)", fontsize=10)
    ax[0].legend(fontsize=8, frameon=False)
    ax[1].plot(cL["poverty"], 100 * cL["observed"], "o-", color="#333", lw=2, ms=5,
               label="observed")
    ax[1].plot(cL["poverty"], 100 * cL["predicted"], "s--", color=GREEN, lw=1.6,
               ms=4, label="logit predicted")
    ax[1].set_title("B. Calibration", fontsize=10, loc="left")
    ax[1].set_xlabel("Poverty rate (%), bin mean", fontsize=10)
    ax[1].set_ylabel("P(any observed coverage) (%)", fontsize=10)
    ax[1].legend(fontsize=8, frameon=False)
    for a in ax:
        a.tick_params(labelsize=9); a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.02, 1, 0.90]); _stamp(fig)
    fig.savefig(os.path.join(FIG_DIR, "sq4_d1_revised_part1_presence.png"),
                dpi=150, bbox_inches="tight"); plt.close(fig)
    print("  Saved: sq4_d1_revised_part1_presence.png")

    # Fig 2 Part-2 poverty shape
    fig, ax = plt.subplots(2, 2, figsize=(12.6, 9.2))
    fig.suptitle("Revised Part 2 — poverty and log(total coverage)", fontsize=13, y=0.975)
    fig.text(0.5, 0.94, "NFIP-positive tracts · revised base = poverty + log_owner_occ "
             "+ State FE", ha="center", fontsize=9, color=GREY)
    ax[0, 0].scatter(pov2, yd / MILLION, s=2, alpha=0.08, linewidths=0,
                     color=ACCENT, rasterized=True)
    ax[0, 0].set_title("A. Raw", fontsize=10, loc="left")
    ax[0, 0].set_xlabel("Poverty rate (%)", fontsize=10)
    ax[0, 0].set_ylabel("Total coverage ($M)", fontsize=10)
    for nb, st, col in ((10, ":", GREY), (20, "-", ACCENT), (40, "--", PURPLE)):
        dd = pd.DataFrame({"p": pov2, "y": y2})
        dd["_b"] = pd.qcut(dd["p"].rank(method="first"), nb, labels=False)
        g = dd.groupby("_b").agg(p=("p", "mean"), m=("y", "mean")).reset_index(drop=True)
        ax[0, 1].plot(g["p"], g["m"], st, color=col, lw=1.6, label=f"{nb} bins")
    ax[0, 1].set_title("B. Binned mean log coverage", fontsize=10, loc="left")
    ax[0, 1].set_xlabel("Poverty rate (%)", fontsize=10)
    ax[0, 1].set_ylabel("log(total coverage)", fontsize=10)
    ax[0, 1].legend(fontsize=8, frameon=False)
    stt = p2["state_fips"].to_numpy()
    pr = pd.Series(pov2); yr = pd.Series(y2)
    prd = (pr - pr.groupby(pd.Series(stt)).transform("mean")).to_numpy()
    yrd = (yr - yr.groupby(pd.Series(stt)).transform("mean")).to_numpy()
    dd = pd.DataFrame({"p": prd, "y": yrd})
    dd["_b"] = pd.qcut(dd["p"].rank(method="first"), NBINS, labels=False)
    g = dd.groupby("_b").agg(p=("p", "mean"), y=("y", "mean")).reset_index(drop=True)
    ax[1, 0].plot(g["p"], g["y"], "o-", color=ACCENT2, lw=1.7, ms=5)
    ax[1, 0].axhline(0, color=GREY, lw=0.8)
    ax[1, 0].set_title("C. Within-State", fontsize=10, loc="left")
    ax[1, 0].set_xlabel("Poverty (%), within-State", fontsize=10)
    ax[1, 0].set_ylabel("log coverage, within-State", fontsize=10)
    b = f3["beta"][f3["names"].index("poverty_pct")]
    cpr = f3["resid"] + b * pov2
    dd = pd.DataFrame({"p": pov2, "c": cpr})
    dd["_b"] = pd.qcut(dd["p"].rank(method="first"), NBINS, labels=False)
    g = dd.groupby("_b").agg(p=("p", "mean"), c=("c", "mean")).reset_index(drop=True)
    ax[1, 1].plot(g["p"], g["c"], "o-", color=PURPLE, lw=1.8, ms=5, label="binned")
    ax[1, 1].plot(g["p"], b * g["p"], "-", color=ACCENT2, lw=1.4, label="linear fit")
    ax[1, 1].set_title("D. Adjusted partial relationship (B3)", fontsize=10, loc="left")
    ax[1, 1].set_xlabel("Poverty rate (%)", fontsize=10)
    ax[1, 1].set_ylabel("component + residual", fontsize=10)
    ax[1, 1].legend(fontsize=8, frameon=False)
    for a in ax.ravel():
        a.tick_params(labelsize=9); a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.015, 1, 0.93]); _stamp(fig)
    fig.savefig(os.path.join(FIG_DIR, "sq4_d1_revised_part2_poverty_shape.png"),
                dpi=150, bbox_inches="tight"); plt.close(fig)
    print("  Saved: sq4_d1_revised_part2_poverty_shape.png")

    # Fig 3 risk increments
    fig, ax = plt.subplots(figsize=(8.4, 5.2))
    xs = np.arange(len(bl))
    lo = 100 * np.expm1(10 * bl["ci_lo"]); hi = 100 * np.expm1(10 * bl["ci_hi"])
    mid = bl["semi_elast_10pp_pct"]
    ax.errorbar(xs, mid, yerr=[mid - lo, hi - mid], fmt="o", color=ACCENT,
                ecolor=GREY, capsize=5, ms=8, lw=1.5)
    ax.axhline(mid.iloc[0], color=ACCENT2, lw=1, ls=":", label="B0 baseline")
    ax.set_xticks(xs)
    ax.set_xticklabels([f"{r['block']}\n{r['controls'][:28]}" for _, r in bl.iterrows()],
                       fontsize=8)
    ax.set_ylabel("Poverty association per +10 pp (%)", fontsize=10)
    ax.set_title("Revised Part 2 — risk increments B0 → B3", fontsize=13, loc="left")
    ax.legend(fontsize=8, frameon=False)
    ax.tick_params(labelsize=9); ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); _stamp(fig)
    fig.savefig(os.path.join(FIG_DIR, "sq4_d1_revised_risk_increment.png"),
                dpi=150, bbox_inches="tight"); plt.close(fig)
    print("  Saved: sq4_d1_revised_risk_increment.png")

    # Fig 4 SFHA bins
    short = {"NO_SFHA": "No SFHA", "LOW_INTERIOR": "Low", "MEDIUM_INTERIOR": "Medium",
             "HIGH_INTERIOR": "High", "ALL_SFHA": "All SFHA"}
    lab = [short[c] for c in CATS]
    fig, ax = plt.subplots(1, 3, figsize=(15.5, 4.9))
    fig.suptitle("Revised SFHA five-category diagnostic", fontsize=13, y=0.99)
    fig.text(0.5, 0.92, "empirical composition groups · NOT regulatory thresholds",
             ha="center", fontsize=9, color=GREY)
    ax[0].bar(lab, [cnt[c] for c in CATS], color=[ACCENT2, ACCENT, ACCENT, ACCENT, ACCENT2])
    ax[0].set_title("A. Tracts per category", fontsize=10, loc="left")
    ax[0].set_ylabel("Tracts", fontsize=10)
    ax[1].bar(lab, desc["median_policies"], color=PURPLE, alpha=0.85)
    for i, c in enumerate(CATS):
        ax[1].text(i, desc.loc[c, "median_policies"],
                   f"<5: {desc.loc[c,'share_lt5_policies']:.0%}", ha="center",
                   va="bottom", fontsize=7.5, color=GREY)
    ax[1].set_title("B. Median policy count (small-book exposure)", fontsize=10, loc="left")
    ax[1].set_ylabel("Policies (median)", fontsize=10)
    ax[1].set_ylim(0, desc["median_policies"].max() * 1.25)
    m = adjdf["adj_pred_log"].to_numpy()
    ax[2].errorbar(np.arange(5), m,
                   yerr=[m - adjdf["ci_lo"], adjdf["ci_hi"] - m], fmt="o",
                   color=GREEN, ecolor=GREY, capsize=5, ms=7, lw=1.5)
    ax[2].set_xticks(np.arange(5)); ax[2].set_xticklabels(lab, fontsize=8)
    ax[2].set_title("C. Adjusted predicted log coverage", fontsize=10, loc="left")
    ax[2].set_ylabel("adjusted prediction (log)", fontsize=10)
    for a in ax:
        a.tick_params(labelsize=9); a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.02, 1, 0.90]); _stamp(fig)
    fig.savefig(os.path.join(FIG_DIR, "sq4_d1_revised_sfha_bins.png"),
                dpi=150, bbox_inches="tight"); plt.close(fig)
    print("  Saved: sq4_d1_revised_sfha_bins.png")

    # Fig 5 residuals
    r, fi = f3["resid"], f3["fitted"]
    fig, ax = plt.subplots(2, 2, figsize=(12.6, 9.2))
    fig.suptitle("Revised Part 2 (B3) — residual diagnostics", fontsize=13, y=0.975)
    fig.text(0.5, 0.94, "DIAGNOSTIC CANDIDATE — nothing promoted", ha="center",
             fontsize=9, color=ACCENT2)
    ax[0, 0].scatter(fi, r, s=2, alpha=0.07, linewidths=0, color=ACCENT, rasterized=True)
    ax[0, 0].axhline(0, color=ACCENT2, lw=1)
    ax[0, 0].set_title("A. Residual vs fitted", fontsize=10, loc="left")
    ax[0, 1].scatter(fi, np.sqrt(np.abs(r)), s=2, alpha=0.07, linewidths=0,
                     color=ACCENT, rasterized=True)
    ax[0, 1].set_title("B. Scale-location", fontsize=10, loc="left")
    rng = np.random.default_rng(SEED)
    samp = np.sort(r if len(r) <= 40000 else rng.choice(r, 40000, replace=False))
    q = stats.norm.ppf((np.arange(1, len(samp) + 1) - 0.5) / len(samp))
    ax[1, 0].scatter(q, samp, s=3, alpha=0.3, linewidths=0, color=ACCENT)
    sd = r.std(ddof=1)
    ax[1, 0].plot([q.min(), q.max()], [q.min() * sd, q.max() * sd], color=ACCENT2, lw=1.2)
    ax[1, 0].set_title("C. Normal QQ (diagnostic)", fontsize=10, loc="left")
    b = f3["beta"][f3["names"].index("poverty_pct")]
    cpr = r + b * pov2
    dd = pd.DataFrame({"p": pov2, "c": cpr})
    dd["_b"] = pd.qcut(dd["p"].rank(method="first"), NBINS, labels=False)
    g = dd.groupby("_b").agg(p=("p", "mean"), c=("c", "mean")).reset_index(drop=True)
    ax[1, 1].plot(g["p"], g["c"], "o-", color=PURPLE, lw=1.8, ms=5, label="binned")
    ax[1, 1].plot(g["p"], b * g["p"], "-", color=ACCENT2, lw=1.4, label="linear")
    ax[1, 1].set_title("D. Component-plus-residual, poverty", fontsize=10, loc="left")
    ax[1, 1].legend(fontsize=8, frameon=False)
    for a in ax.ravel():
        a.tick_params(labelsize=9); a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.015, 1, 0.93]); _stamp(fig)
    fig.savefig(os.path.join(FIG_DIR, "sq4_d1_revised_part2_residuals.png"),
                dpi=150, bbox_inches="tight"); plt.close(fig)
    print("  Saved: sq4_d1_revised_part2_residuals.png")

    # Fig 6 calibration
    fig, ax = plt.subplots(1, 2, figsize=(13.5, 5.2))
    fig.suptitle("Revised Part 2 — calibration across poverty", fontsize=13, y=0.99)
    fig.text(0.5, 0.925, "dollar scale after Duan retransformation", ha="center",
             fontsize=9, color=GREY)
    g3 = cals["B3"]
    ax[0].plot(g3["poverty"], g3["observed"] / MILLION, "o-", color="#333", lw=2,
               ms=5, label="observed")
    ax[0].plot(g3["poverty"], g3["predicted"] / MILLION, "s--", color=GREEN, lw=1.6,
               ms=4, label="B3 predicted")
    ax[0].set_title("A. Observed vs predicted", fontsize=10, loc="left")
    ax[0].set_xlabel("Poverty rate (%), bin mean", fontsize=10)
    ax[0].set_ylabel("Total coverage ($M)", fontsize=10)
    ax[0].legend(fontsize=8, frameon=False)
    for nm, col in zip(["B0", "B1", "B2", "B3"], [GREY, ACCENT, PURPLE, GREEN]):
        ax[1].plot(cals[nm]["poverty"], cals[nm]["error"] / MILLION, "o-",
                   color=col, lw=1.4, ms=3.5, label=nm)
    ax[1].axhline(0, color="#333", lw=0.9)
    ax[1].set_title("B. Calibration error by block", fontsize=10, loc="left")
    ax[1].set_xlabel("Poverty rate (%), bin mean", fontsize=10)
    ax[1].set_ylabel("predicted − observed ($M)", fontsize=10)
    ax[1].legend(fontsize=8, frameon=False)
    for a in ax:
        a.tick_params(labelsize=9); a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.02, 1, 0.90]); _stamp(fig)
    fig.savefig(os.path.join(FIG_DIR, "sq4_d1_revised_calibration.png"),
                dpi=150, bbox_inches="tight"); plt.close(fig)
    print("  Saved: sq4_d1_revised_calibration.png")


if __name__ == "__main__":
    main()
