"""
A44 — the 2022 H6a level diagnostic, and the common-sample H6b sensitivity.

THE 2022 LEVEL FRAME, AND WHY IT IS A DATA STEP AND NOT A MODEL CHANGE
----------------------------------------------------------------------
`sq3_levels_core` builds every level outcome from the SQ2 panel's `*_y1`
columns. In shadow B the panel's y1 is 2023 and its y0 is 2022, so a 2022 LEVEL
analysis needs 2022 in the y1 position.

That is achieved by writing a SWAPPED COPY of `dyn_panel_tract.parquet` — the y0
and y1 column names exchanged — and pointing `sq3_equity_core.SQ2_PANEL` at it.
`build_equity_frame()` then derives EVERY flag, ratio and outcome itself, from
its own unmodified code. Nothing downstream is recomputed, patched or
re-derived by this script: the alternative — swapping columns after the frame
was built — would have meant re-deriving `any_nfip_*`, `pop_nfip_positive`,
`pop_bd_defined`, `pop_contents_defined` and `relative_nfip_presence` by hand,
i.e. re-implementing the frame.

The swap is validated the same way everything else here is: the LEVELS adapter
is first run on shadow A at YEAR = 2024 with NO swap, and must reproduce the
frozen `01_h6a_primary_margins_2024.csv`.

Outputs
  37_pair_specific_vs_balanced.csv
  38_pair_sample_composition.csv
  44_h6b_common_sample_sensitivity.csv
  45_h6a_2022_diagnostic.csv
"""
from __future__ import annotations

import os
import pickle
import sys

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A

SHADOW = r"C:\Users\LeandraAppenzeller\AppData\Local\Temp\eq22"
MARGINS = ("CER", "CDI", "CTU", "DII_building")
FROZEN_H6A = os.path.join(A.REPO_ROOT, "output", "tables", "sq3", "h6a_levels",
                          "01_h6a_primary_margins_2024.csv")

SUMS = ("n_policies", "n_contents", "n_ded_b", "n_ded_c", "cov_sum",
        "ded_b_sum", "ded_c_sum", "ded_k_sum", "share_contents")


def swapped_panel(run: str) -> str:
    """A copy of the run's SQ2 panel with the y0 and y1 columns exchanged."""
    src = os.path.join(SHADOW, run, "data", "processed", "dyn_panel_tract.parquet")
    dst = os.path.join(A.CACHE_DIR, f"dyn_panel_tract_swapped_{run}.parquet")
    d = pd.read_parquet(src)
    ren = {}
    for c in SUMS:
        if f"{c}_y0" in d.columns and f"{c}_y1" in d.columns:
            ren[f"{c}_y0"] = f"{c}_y1"
            ren[f"{c}_y1"] = f"{c}_y0"
    d = d.rename(columns=ren)
    d.to_parquet(dst, index=False)
    return dst


def load_core(run: str, year: int, year_base: int, panel: "str | None" = None):
    for mod in ("sq3_equity_core", "sq3_levels_core", "sq3_changes_core",
                "sq2_core", "core_geo", "core_io", "core_stats", "config"):
        sys.modules.pop(mod, None)
    src = os.path.join(A.REPO_ROOT, "src")
    for p in (src, A.REPO_ROOT):
        while p in sys.path:
            sys.path.remove(p)
    sys.path.insert(0, A.REPO_ROOT)
    sys.path.insert(0, src)
    import sq3_equity_core as C
    proc = os.path.join(SHADOW, run, "data", "processed")
    C.PROC_DIR = proc
    C.SQ2_PANEL = panel or os.path.join(proc, "dyn_panel_tract.parquet")
    C.NRI_ARTEFACT = os.path.join(proc, "nri_flood_index_tract.parquet")
    C.YEAR, C.YEAR_BASE = year, year_base
    import sq3_levels_core as L
    return C, L


def levels(run: str, year: int, year_base: int, panel: "str | None",
           label: str) -> pd.DataFrame:
    C, L = load_core(run, year, year_base, panel)
    frame = C.build_equity_frame(include_change_panel=True)
    reg = C.MultiplicityRegistry()
    res = L.fit_all_margins(frame, reg)
    t = res["table"].copy()
    t["level_year"] = year
    t["shadow_run"] = run
    t["block"] = label
    return t


def main() -> None:
    A.ensure_dirs()

    # =============== 45  H6a levels ====================================
    print("levels positive control: shadow A, 2024, no swap ...")
    a24 = levels("A", 2024, 2023, None, "positive control (frozen 2024)")
    frozen = pd.read_csv(FROZEN_H6A).set_index("outcome")
    checks = []
    for _, r in a24.iterrows():
        f = frozen.loc[r["outcome"]]
        for fld in ("effect", "ci_low", "ci_high", "p_raw", "n_tracts", "n_counties"):
            if fld not in frozen.columns:
                continue
            x, y = float(f[fld]), float(r[fld])
            ok = abs(x - y) <= 1e-9 * max(abs(x), abs(y), 1.0)
            checks.append({"outcome": r["outcome"], "field": fld,
                           "frozen_production": x, "shadow_adapter": y,
                           "abs_diff": abs(x - y),
                           "verdict": "PASS" if ok else "FAIL"})
    chk = pd.DataFrame(checks)
    gate = bool((chk.verdict == "PASS").all())
    print(f"  levels adapter gate: {'PASS' if gate else 'FAIL'}")
    if not gate:
        print(chk[chk.verdict == "FAIL"].to_string(index=False))

    if gate:
        print("2022 levels: shadow B, swapped panel ...")
        panel_b = swapped_panel("B")
        b22 = levels("B", 2022, 2022, panel_b, "2022 diagnostic")
        out = pd.concat([b22, a24], ignore_index=True)
        out["status"] = ("DIAGNOSTIC / SUPPORTING. The thesis main cross-section "
                         "remains 2024; 2022 is not redefined as a primary year.")
        out["adapter_note"] = (
            "produced by sq3_levels_core.fit_all_margins, unmodified. The only "
            "adaptation is the INPUT: the SQ2 panel's y0/y1 columns are "
            "exchanged so that 2022 occupies the level position. Validated by "
            "reproducing the frozen 2024 block with no swap.")
        out["levels_adapter_gate"] = "PASS"
        A.write_table(out, "45_h6a_2022_diagnostic.csv")
        piv = out.pivot_table(index="outcome", columns="level_year",
                              values=["effect", "ci_low", "ci_high", "p_raw",
                                      "n_tracts"])
        print("\n  H6a poverty gradient, 2022 vs frozen 2024:")
        print(piv.round(4).to_string())
    else:
        A.not_applicable("45_h6a_2022_diagnostic.csv",
                         "the levels adapter did not reproduce the frozen 2024 "
                         "H6a block, so no 2022 level estimate is written")

    # =============== 44 / 37 / 38  samples ==============================
    fp = os.path.join(A.CACHE_DIR, "h6b_frames.pkl")
    dp = os.path.join(A.CACHE_DIR, "change_frames.pkl")
    if not (os.path.exists(fp) and os.path.exists(dp)):
        for n in ("37_pair_specific_vs_balanced.csv", "38_pair_sample_composition.csv",
                  "44_h6b_common_sample_sensitivity.csv"):
            A.not_applicable(n, "a40_equity_adapter.py has not cached its frames")
        return
    frames = pickle.load(open(fp, "rb"))
    dmap = pickle.load(open(dp, "rb"))

    # --- 37 pair-specific vs common vs balanced ------------------------
    rows37 = []
    for outcome in MARGINS:
        sa, sb = set(frames["A"][outcome]["fips"]), set(frames["B"][outcome]["fips"])
        common = sa & sb
        rows37.append({
            "margin": outcome,
            "N_2022_2023_pair_specific": len(sb),
            "N_2023_2024_pair_specific": len(sa),
            "N_common_to_both_intervals": len(common),
            "lost_from_2022_2023_by_restricting": len(sb) - len(common),
            "lost_from_2023_2024_by_restricting": len(sa) - len(common),
            "pct_retained_2022_2023": round(100 * len(common) / len(sb), 3),
            "pct_retained_2023_2024": round(100 * len(common) / len(sa), 3),
            "design_note": ("The pair-specific samples are the NATURAL primary "
                            "design; the common sample is a diagnostic that asks "
                            "whether an interval difference could be sample "
                            "turnover. It is not recommended as primary."),
        })
    # a fully balanced three-year set: eligible in both intervals on every margin
    bal = set.intersection(*[set(frames["A"][m]["fips"]) & set(frames["B"][m]["fips"])
                             for m in MARGINS])
    rows37.append({"margin": "(all four margins, both intervals)",
                   "N_2022_2023_pair_specific": "",
                   "N_2023_2024_pair_specific": "",
                   "N_common_to_both_intervals": len(bal),
                   "lost_from_2022_2023_by_restricting": "",
                   "lost_from_2023_2024_by_restricting": "",
                   "pct_retained_2022_2023": "", "pct_retained_2023_2024": "",
                   "design_note": "fully balanced three-year set — DIAGNOSTIC ONLY"})
    A.write_table(pd.DataFrame(rows37), "37_pair_specific_vs_balanced.csv")

    # --- 38 composition -------------------------------------------------
    comp_cols = [("poverty_pct_2023", "baseline poverty rate (pp)"),
                 ("median_hh_income_2023", "baseline median household income ($)"),
                 ("owner_occ_sfh_2023", "baseline owner-occupied SFH stock (units)"),
                 ("black_nh_share_2023", "baseline Black non-Hispanic share"),
                 ("hispanic_share_2023", "baseline Hispanic share"),
                 ("white_nh_share_2023", "baseline White non-Hispanic share"),
                 ("with_mortgage_2023", "baseline owner units with a mortgage"),
                 ("flood_eal_raw", "FEMA NRI modelled expected annual flood loss ($)")]
    rows38 = []
    for run, interval, by in (("B", "2022->2023", 2022), ("A", "2023->2024", 2023)):
        for outcome in MARGINS:
            sub = frames[run][outcome]
            for col, label in comp_cols:
                if col not in sub.columns:
                    continue
                s = pd.to_numeric(sub[col], errors="coerce")
                rows38.append({
                    "interval": interval, "margin": outcome,
                    "variable": col.replace("_2023", f"_{by}"),
                    "meaning": label.replace("baseline", f"{by} baseline"),
                    "n": int(s.notna().sum()), "mean": s.mean(),
                    "median": s.median(), "p10": s.quantile(.10),
                    "p90": s.quantile(.90)})
            st = sub["state_fips"].value_counts(normalize=True)
            rows38.append({"interval": interval, "margin": outcome,
                           "variable": "state concentration",
                           "meaning": "share of the sample in the top 3 states",
                           "n": int(sub["state_fips"].nunique()),
                           "mean": float(st.head(3).sum()), "median": np.nan,
                           "p10": np.nan, "p90": np.nan})
    d38 = pd.DataFrame(rows38)
    d38["interpretation"] = ("A difference between the two intervals' samples is "
                             "STATED, not interpreted as selection bias.")
    A.write_table(d38, "38_pair_sample_composition.csv")

    # --- 44 common-sample sensitivity ------------------------------------
    rows44 = []
    for outcome in MARGINS:
        common = set(frames["A"][outcome]["fips"]) & set(frames["B"][outcome]["fips"])
        for run, interval in (("B", "2022->2023"), ("A", "2023->2024")):
            C, L = load_core(run, 2024 if run == "A" else 2023,
                             2023 if run == "A" else 2022)
            import sq3_changes_core as CH
            full = frames[run][outcome]
            fit_full = CH.fit_change_margin(full, outcome, CH.PRIMARY_VINTAGE,
                                            family="diagnostic")["row"]
            sub = full[full["fips"].isin(common)].reset_index(drop=True)
            fit_com = CH.fit_change_margin(sub, outcome, CH.PRIMARY_VINTAGE,
                                           family="diagnostic")["row"]
            rows44.append({
                "margin": outcome, "interval": interval,
                "pair_specific_N": fit_full["n_tracts"],
                "pair_specific_effect": fit_full["effect"],
                "pair_specific_ci_low": fit_full["ci_low"],
                "pair_specific_ci_high": fit_full["ci_high"],
                "pair_specific_p_raw": fit_full["p_raw"],
                "common_sample_N": fit_com["n_tracts"],
                "common_sample_effect": fit_com["effect"],
                "common_sample_ci_low": fit_com["ci_low"],
                "common_sample_ci_high": fit_com["ci_high"],
                "common_sample_p_raw": fit_com["p_raw"],
                "difference_effect": fit_com["effect"] - fit_full["effect"],
                "sign_preserved": (np.sign(fit_com["effect"])
                                   == np.sign(fit_full["effect"])),
            })
    d44 = pd.DataFrame(rows44)
    d44["recommendation_note"] = (
        "The common-sample fit is a DIAGNOSTIC of sample turnover. It is not "
        "recommended as the primary design: restricting to tracts eligible in "
        "both intervals discards exactly the tracts whose policy book changed "
        "most, which is what the extensive margin exists to measure.")
    A.write_table(d44, "44_h6b_common_sample_sensitivity.csv")
    print("\n  common-sample sensitivity:")
    print(d44[["margin", "interval", "pair_specific_effect", "common_sample_effect",
               "difference_effect", "sign_preserved"]].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
