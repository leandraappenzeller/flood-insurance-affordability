"""
SQ4_D1_PART2_RISK_INCREMENTS.PY
===============================
**DIAGNOSTIC ONLY - NOT FINAL SQ4 RESULTS.**

Control-increment diagnostic for SQ4 D1 PART 2.

Isolates the specification change associated with adding each conceptually
distinct risk adjustment to the SAME baseline, and compares that with their
joint inclusion:

    B0  BASE                        poverty + owner_share + mortgage_share
                                    + size + State FE
    B1  BASE + EXTERNAL FLOOD RISK  B0 + flood_eal
    B2  BASE + NFIP ZONE COMPOSITION B0 + sfha_share
    B3  JOINT RISK ADJUSTMENT       B0 + flood_eal + sfha_share

Everything else is held fixed and identical across the four blocks:
  * the SAME Part-2 sample (NFIP-positive tracts with sfha_share observed, so
    that B0 and B1 are estimated on exactly the rows B2 and B3 can use);
  * LINEAR poverty;
  * State fixed effects;
  * county-clustered standard errors;
  * the SAME tract-size control.

TRACT-SIZE CONTROL
------------------
`log_pop` - the currently implemented default. The choice between `log_pop` and
`log_owner_occ` is OPEN (decision P2-b) and is NOT settled here. If it is later
changed, this whole grid must be re-estimated, because the size control is in
every block.

RETRANSFORMATION
----------------
Identical PROCEDURE in every block: Duan smearing, E[exp(eps)] estimated by
mean(exp(e_i)) on that block's own residuals. Each block therefore has its own
factor, which is reported, but no block gets a different method.

INTERPRETATION RULES OBSERVED HERE
----------------------------------
Coefficient movement between blocks is described as the conditional poverty
association ATTENUATING or STRENGTHENING AFTER ADJUSTMENT FOR the named block.
It is NOT mediation, and nothing is "explained by flood risk". No specification
is selected on coefficient magnitude or statistical significance. B3 remains the
author-intended full Part-2 adjustment set.

RUN
---
    python scripts/sq4_d1_part2_risk_increments.py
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


eq = _load("11_SQ3_equity.py", "_inc_equity")

FIG_DIR = os.path.join(_ROOT, "output", "figures", "sq4")
TAB_DIR = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics")
TAG = "DIAGNOSTIC - NOT A THESIS FIGURE"
GREY, ACCENT, ACCENT2, PURPLE, GREEN = "#6b7178", "#1f6f8b", "#c1666b", "#7a5195", "#2e7d5b"
MILLION, NBINS = 1e6, 20

SIZE = "log_pop"                      # decision P2-b OPEN; current default held fixed
HOUSING = ["owner_share", "mortgage_share"]
BASE = ["poverty_pct"] + HOUSING + [SIZE]

BLOCKS = {
    "B0": (BASE, "BASE"),
    "B1": (BASE + ["flood_eal"], "BASE + external flood risk"),
    "B2": (BASE + ["sfha_share"], "BASE + NFIP zone composition"),
    "B3": (BASE + ["flood_eal", "sfha_share"], "JOINT risk adjustment"),
}


def build():
    """The COMMON Part-2 sample: positive coverage AND sfha_share observed.

    sfha_share is required even for B0 and B1, which do not use it, so that all
    four blocks are estimated on identical rows and every difference below is a
    specification difference rather than a sample difference."""
    du, _ = eq.prepare_analysis_universe()
    risk = eq._h6_risk_controls()[["fips", "sfha_share"]]   # prefirm_share dropped
    d = du.merge(risk, on="fips", how="left")
    pos = d[d["cov_sum_y1"] > 0]
    need = ["poverty_pct"] + HOUSING + [SIZE, "flood_eal", "sfha_share"]
    frame = pos.dropna(subset=need + ["cov_sum_y1"]).reset_index(drop=True)
    return frame, {"positive_tracts": len(pos), "common_sample": len(frame),
                   "dropped_for_sfha": len(pos) - len(frame)}


def run_block(df, cols, y, yd, pov):
    sd = pd.get_dummies(df["state_fips"], prefix="state", drop_first=True)
    X, names = eq._design(df, cols, sd)
    cty = df["fips"].str[:5].to_numpy()
    t = eq.ols(y, X, names, cluster=cty)
    b = np.asarray(t.attrs["beta"], float)
    fitted = X @ b
    resid = y - fitted
    smear = float(np.mean(np.exp(resid)))          # identical Duan PROCEDURE
    pred = np.exp(fitted) * smear
    pi = names.index("poverty_pct")
    r = t.iloc[pi]
    tc = float(stats.t.ppf(0.975, t.attrs["df_t"]))
    cal = pd.DataFrame({"p": pov, "o": yd, "f": pred})
    cal["_b"] = pd.qcut(cal["p"].rank(method="first"), NBINS, labels=False)
    g = cal.groupby("_b").agg(poverty=("p", "mean"), n=("o", "size"),
                              observed=("o", "mean"),
                              predicted=("f", "mean")).reset_index(drop=True)
    g["error"] = g["predicted"] - g["observed"]
    g["abs_error"] = g["error"].abs()
    g["rel_error"] = g["error"] / g["observed"]
    n, k = int(t.attrs["n"]), int(t.attrs["k"])
    return {
        "beta": float(r["coef"]), "se": float(r["se"]),
        "ci_lo": float(r["coef"] - tc * r["se"]),
        "ci_hi": float(r["coef"] + tc * r["se"]),
        "p": float(r["p"]),
        "semi10": 100.0 * np.expm1(10 * float(r["coef"])),
        "n": n, "k": k, "clusters": int(pd.Series(cty).nunique()),
        "r2": float(t.attrs["r2"]),
        "adj_r2": 1 - (1 - float(t.attrs["r2"])) * (n - 1) / (n - k),
        "log_rmse": float(np.sqrt((resid ** 2).mean())),
        "log_mae": float(np.abs(resid).mean()),
        "dollar_rmse": float(np.sqrt(np.mean((yd - pred) ** 2))),
        "dollar_mae": float(np.mean(np.abs(yd - pred))),
        "max_abs_calib_gap": float(g["abs_error"].max()),
        "mean_abs_calib_gap": float(g["abs_error"].mean()),
        "top_decile_rel_error": float(g["rel_error"].iloc[-1]),
        "duan_factor": smear, "calib": g}


def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    os.makedirs(TAB_DIR, exist_ok=True)
    print("=" * 82)
    print("SQ4 D1 PART-2 CONTROL-INCREMENT DIAGNOSTIC  (B0 -> B3)")
    print(f"size control held fixed at '{SIZE}' (decision P2-b OPEN)")
    print("=" * 82)

    df, att = build()
    print(f"\nSAMPLE: {att}")
    y = np.log(df["cov_sum_y1"].to_numpy(float))
    yd = df["cov_sum_y1"].to_numpy(float)
    pov = df["poverty_pct"].to_numpy(float)

    res, cals = {}, {}
    for nm, (cols, label) in BLOCKS.items():
        r = run_block(df, cols, y, yd, pov)
        res[nm] = r
        cals[nm] = r["calib"].assign(block=nm)
        print(f"  {nm} fitted: n={r['n']:,} clusters={r['clusters']:,} k={r['k']}")

    b0 = res["B0"]["beta"]
    rows = []
    for nm, (cols, label) in BLOCKS.items():
        r = res[nm]
        rows.append({
            "block": nm, "description": label,
            "controls_added_to_base": " + ".join(c for c in cols if c not in BASE) or "(none)",
            "n": r["n"], "clusters": r["clusters"], "k_params": r["k"],
            "poverty_beta": r["beta"], "se_cluster": r["se"],
            "ci_lo": r["ci_lo"], "ci_hi": r["ci_hi"], "p_cluster": r["p"],
            "semi_elast_10pp_pct": r["semi10"],
            "abs_change_beta_vs_B0": r["beta"] - b0,
            "pct_change_beta_vs_B0": 100.0 * (r["beta"] - b0) / abs(b0),
            "r2": r["r2"], "adj_r2": r["adj_r2"],
            "log_rmse": r["log_rmse"], "log_mae": r["log_mae"],
            "dollar_rmse": r["dollar_rmse"], "dollar_mae": r["dollar_mae"],
            "max_abs_calib_gap_usd": r["max_abs_calib_gap"],
            "mean_abs_calib_gap_usd": r["mean_abs_calib_gap"],
            "top_decile_rel_error": r["top_decile_rel_error"],
            "duan_factor": r["duan_factor"],
        })
    tab = pd.DataFrame(rows)
    tab["note"] = ("DIAGNOSTIC ONLY - nested associational specifications; "
                   "coefficient movement is NOT mediation")

    pd.set_option("display.width", 250)
    print("\n" + "=" * 82)
    print("BLOCK RESULTS (common sample, linear poverty, State FE, county-clustered)")
    print("=" * 82)
    show = tab[["block", "controls_added_to_base", "poverty_beta", "se_cluster",
                "ci_lo", "ci_hi", "semi_elast_10pp_pct", "abs_change_beta_vs_B0",
                "pct_change_beta_vs_B0"]]
    print(show.to_string(index=False, float_format=lambda v: f"{v:12.6f}"))
    print()
    show2 = tab[["block", "r2", "adj_r2", "log_rmse", "log_mae", "dollar_rmse",
                 "dollar_mae", "max_abs_calib_gap_usd", "mean_abs_calib_gap_usd",
                 "top_decile_rel_error", "duan_factor"]]
    print(show2.to_string(index=False, float_format=lambda v: f"{v:14.5f}"))

    # ---- the two conditional increments ----------------------------
    print("\n" + "=" * 82)
    print("CONDITIONAL INCREMENTS")
    print("=" * 82)
    inc = []
    for nm, frm, added, desc in (
            ("flood_eal | sfha_share", "B2", "B3",
             "increment of flood_eal, conditional on sfha_share already present"),
            ("sfha_share | flood_eal", "B1", "B3",
             "increment of sfha_share, conditional on flood_eal already present")):
        a, b = res[frm], res[added]
        inc.append({
            "increment": nm, "from_block": frm, "to_block": added,
            "description": desc,
            "beta_from": a["beta"], "beta_to": b["beta"],
            "abs_change_beta": b["beta"] - a["beta"],
            "pct_change_beta": 100.0 * (b["beta"] - a["beta"]) / abs(a["beta"]),
            "semi10_from": a["semi10"], "semi10_to": b["semi10"],
            "semi10_change_pp": b["semi10"] - a["semi10"],
            "r2_from": a["r2"], "r2_to": b["r2"], "r2_gain": b["r2"] - a["r2"],
            "dollar_mae_from": a["dollar_mae"], "dollar_mae_to": b["dollar_mae"],
            "dollar_mae_change": b["dollar_mae"] - a["dollar_mae"],
            "max_gap_from": a["max_abs_calib_gap"], "max_gap_to": b["max_abs_calib_gap"],
            "max_gap_change": b["max_abs_calib_gap"] - a["max_abs_calib_gap"],
        })
        print(f"\n  {nm}   ({frm} -> {added})")
        print(f"    poverty beta {a['beta']:+.6f} -> {b['beta']:+.6f}   "
              f"change {b['beta'] - a['beta']:+.6f} "
              f"({100 * (b['beta'] - a['beta']) / abs(a['beta']):+.2f}%)")
        print(f"    +10pp        {a['semi10']:+.3f}% -> {b['semi10']:+.3f}%   "
              f"({b['semi10'] - a['semi10']:+.3f} pp)")
        print(f"    R2           {a['r2']:.5f} -> {b['r2']:.5f} "
              f"(+{b['r2'] - a['r2']:.5f})")
        print(f"    $MAE         {a['dollar_mae']:,.0f} -> {b['dollar_mae']:,.0f} "
              f"({b['dollar_mae'] - a['dollar_mae']:+,.0f})")
        print(f"    max gap      {a['max_abs_calib_gap'] / MILLION:.3f}$M -> "
              f"{b['max_abs_calib_gap'] / MILLION:.3f}$M "
              f"({(b['max_abs_calib_gap'] - a['max_abs_calib_gap']) / MILLION:+.3f}$M)")
    incdf = pd.DataFrame(inc)
    incdf["note"] = "DIAGNOSTIC ONLY - conditional specification increments, not mediation"

    # ---- non-additivity of the two increments ----------------------
    d_b1 = res["B1"]["beta"] - b0
    d_b2 = res["B2"]["beta"] - b0
    d_b3 = res["B3"]["beta"] - b0
    print("\n  NON-ADDITIVITY OF THE TWO ADJUSTMENTS")
    print(f"    change from adding flood_eal alone  (B0->B1): {d_b1:+.6f}")
    print(f"    change from adding sfha_share alone (B0->B2): {d_b2:+.6f}")
    print(f"    sum of the two separate changes            : {d_b1 + d_b2:+.6f}")
    print(f"    change from adding BOTH jointly     (B0->B3): {d_b3:+.6f}")
    print(f"    NON-ADDITIVITY (joint - sum of separate)    : "
          f"{d_b3 - (d_b1 + d_b2):+.6f}")

    _save(tab, "d1_part2_risk_increment_blocks.csv")
    _save(incdf, "d1_part2_risk_increment_conditional.csv")
    _save(pd.concat(list(cals.values()), ignore_index=True),
          "d1_part2_risk_increment_calibration.csv")

    _figure(tab, cals, os.path.join(FIG_DIR, "sq4_d1_part2_risk_increments.png"))

    print("\n" + "=" * 82)
    print("B3 REMAINS THE AUTHOR-INTENDED FULL PART-2 ADJUSTMENT SET.")
    print("NO SPECIFICATION SELECTED ON COEFFICIENT MAGNITUDE OR SIGNIFICANCE.")
    print("=" * 82)


def _save(df, name):
    p = os.path.join(TAB_DIR, name)
    df.to_csv(p, index=False)
    print(f"  Saved: {p}")


def _figure(tab, cals, path):
    fig, ax = plt.subplots(1, 2, figsize=(14.0, 5.6))
    fig.suptitle("Part 2 — risk-adjustment increments B0 → B3", fontsize=13.0, y=0.98)
    fig.text(0.5, 0.915, "common sample · linear poverty · State FE · "
             "county-clustered · size control held fixed",
             ha="center", fontsize=9.0, color=GREY)

    a = ax[0]
    xs = np.arange(len(tab))
    lo = 100 * np.expm1(10 * tab["ci_lo"])
    hi = 100 * np.expm1(10 * tab["ci_hi"])
    mid = tab["semi_elast_10pp_pct"]
    a.errorbar(xs, mid, yerr=[mid - lo, hi - mid], fmt="o", color=ACCENT,
               ecolor=GREY, capsize=5, ms=8, lw=1.5)
    a.axhline(mid.iloc[0], color=ACCENT2, lw=1.0, ls=":", label="B0 baseline")
    a.set_xticks(xs)
    a.set_xticklabels([f"{r['block']}\n{r['controls_added_to_base']}"
                       for _, r in tab.iterrows()], fontsize=8.0)
    a.set_ylabel("Poverty association per +10 pp\n(% change in total coverage)",
                 fontsize=10.0)
    a.set_title("A. Conditional poverty association", fontsize=10.0, loc="left")
    a.legend(fontsize=8.0, frameon=False)
    a.annotate("95% county-clustered CI · no significance stars",
               xy=(0.98, 0.05), xycoords="axes fraction", ha="right", va="bottom",
               fontsize=8.0, color=GREY)

    a = ax[1]
    for (nm, g), col in zip(cals.items(), (GREY, ACCENT, PURPLE, GREEN)):
        a.plot(g["poverty"], g["error"] / MILLION, "o-", color=col, lw=1.5, ms=4,
               label=nm)
    a.axhline(0, color="#333", lw=0.9)
    a.set_xlabel("Poverty rate (%), bin mean", fontsize=10.0)
    a.set_ylabel("predicted − observed ($ millions)", fontsize=10.0)
    a.set_title("B. Dollar calibration error by poverty bin", fontsize=10.0, loc="left")
    a.legend(fontsize=8.0, frameon=False)

    for x in ax:
        x.tick_params(labelsize=9.0)
        x.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=[0, 0.02, 1, 0.90])
    fig.text(0.995, 0.005, TAG, ha="right", va="bottom", fontsize=7.5,
             color=ACCENT2, style="italic")
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


if __name__ == "__main__":
    main()
