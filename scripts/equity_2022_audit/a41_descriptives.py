"""
A41 — three-year descriptives, the relative-presence ratio, persistence, and
      the rating-regime context (brief sections 39-42, 45-48, 59, 60, 65).

The tract primitives come from the SQ2 panels the shadows built with production
code; the ACS denominators from the shadows' own acs_analysis_{year}.parquet.
Nothing is re-aggregated from the policy file except the rating-regime shares,
which no existing tract artefact carries.

TERMINOLOGY IS FIXED. The ratio is the observed NFIP policy-to-owner-occupied-
SFH-stock ratio, short "relative observed NFIP presence". It is NEVER called
take-up, penetration, an insurance rate or a coverage rate.

Outputs
  39_nri_join_2022.csv
  40_relative_nfip_presence_2022.csv
  41_three_year_national_descriptives.csv
  42_premium_context.csv
  47_nfip_presence_persistence.csv
  48_hotspot_persistence.csv
  regime_context_by_poverty_2022.csv
"""
from __future__ import annotations

import os
import sys

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A

sys.path.insert(0, os.path.join(A.REPO_ROOT, "src"))
sys.path.insert(0, A.REPO_ROOT)
import core_io

_M = core_io.load_sibling("07_acs_nfip_match.py", "_audit_match_a41")
SHADOW = r"C:\Users\LeandraAppenzeller\AppData\Local\Temp\eq22"
TERRITORY = ("60", "66", "69", "72", "78")
RATIO_LABEL = ("observed NFIP policy-to-owner-occupied-SFH-stock ratio "
               "(relative observed NFIP presence) — NOT a take-up, penetration "
               "or insurance rate")


def pth(run: str, name: str) -> str:
    return os.path.join(SHADOW, run, "data", "processed", name)


def panel(run: str) -> pd.DataFrame:
    return pd.read_parquet(pth(run, "dyn_panel_tract.parquet"))


def acs(run: str, year: int) -> pd.DataFrame:
    d = pd.read_parquet(pth(run, f"acs_analysis_{year}.parquet"))
    d["owner_occ_sfh"] = (d["owner_occ_sfh_detached"].astype(float)
                          + d["owner_occ_sfh_attached"].astype(float))
    d["poverty_pct"] = 100.0 * d["below_poverty"] / d["poverty_total"]
    return d[["fips11", "state_fips", "owner_occ_sfh", "poverty_pct",
              "median_hh_income", "owner_occ_sfh_detached_moe",
              "owner_occ_sfh_attached_moe"]]


def year_tract_table() -> dict[int, pd.DataFrame]:
    """One tract table per snapshot year, from the shadow SQ2 panels.

    2023 is taken from shadow B's y1 position. 31/32 established that the 2023
    snapshot is identical across pairs, so the choice is immaterial; taking it
    from B keeps 2022 and 2023 on one panel build.
    """
    b, a = panel("B"), panel("A")
    out = {}
    for year, d, side in ((2022, b, "y0"), (2023, b, "y1"), (2024, a, "y1")):
        cols = {f"{c}_{side}": c for c in
                ("n_policies", "n_contents", "n_ded_b", "n_ded_c", "cov_sum",
                 "ded_b_sum", "ded_c_sum", "ded_k_sum", "share_contents")}
        t = d[["fips11_2020"] + list(cols)].rename(columns=cols)
        t = t.rename(columns={"fips11_2020": "fips11"})
        out[year] = t
    return out


def main() -> None:
    A.ensure_dirs()
    con = duckdb.connect()
    con.execute("SET memory_limit='6GB'")
    con.execute("SET threads=4")

    tt = year_tract_table()
    acs_by_year = {2022: acs("B", 2022), 2023: acs("B", 2023), 2024: acs("A", 2024)}
    nri = pd.read_parquet(pth("A", "nri_flood_index_tract.parquet"))[
        ["fips11", "FLOOD_EALT", "POPULATION"]]

    # ================= 39  NRI join coverage ============================
    rows39 = []
    for y in (2022, 2023, 2024):
        t = tt[y]
        m = t.merge(nri, on="fips11", how="left")
        pos = m[m["n_policies"].fillna(0) > 0]
        rows39.append({
            "snapshot_year": y,
            "n_tracts_in_sq2_panel": len(t),
            "n_matched_to_nri": int(m["FLOOD_EALT"].notna().sum()),
            "n_unmatched": int(m["FLOOD_EALT"].isna().sum()),
            "pct_matched": round(100 * m["FLOOD_EALT"].notna().mean(), 4),
            "n_nfip_positive_tracts": len(pos),
            "n_nfip_positive_matched": int(pos["FLOOD_EALT"].notna().sum()),
            "policies_in_unmatched_tracts": int(
                m.loc[m["FLOOD_EALT"].isna(), "n_policies"].fillna(0).sum()),
            "measure": "FLOOD_EALT = CFLD_EALT + IFLD_EALT",
            "vintage_note": ("ONE FIXED modelled expected-loss quantity. It is "
                             "NOT re-vintaged per year and no EAL_2022 / "
                             "EAL_2023 variant is created; the same value is "
                             "joined to every snapshot."),
        })
    A.write_table(pd.DataFrame(rows39), "39_nri_join_2022.csv")

    # ================= 40  relative observed NFIP presence ==============
    rows40 = []
    ratio_by_year = {}
    for y in (2022, 2023, 2024):
        m = tt[y].merge(acs_by_year[y], on="fips11", how="inner")
        m = m[~m["state_fips"].isin(TERRITORY)]
        den = m["owner_occ_sfh"].astype(float)
        num = m["n_policies"].fillna(0).astype(float)
        r = np.where(den > 0, num / den, np.nan)
        m["ratio"] = r
        ratio_by_year[y] = m[["fips11", "ratio", "poverty_pct"]]
        moe = np.sqrt(m["owner_occ_sfh_detached_moe"].astype(float) ** 2
                      + m["owner_occ_sfh_attached_moe"].astype(float) ** 2)
        upper = den + 1.645 * moe / 1.645 * 1.0     # published 90% upper bound
        upper = den + moe
        rows40.append({
            "snapshot_year": y, "measure": RATIO_LABEL,
            "formula": f"n_policies_{y} / owner_occ_sfh_{y}",
            "n_tracts": len(m),
            "n_undefined_zero_denominator": int((den <= 0).sum()),
            "n_defined": int(np.isfinite(r).sum()),
            "n_ratio_gt_1": int(np.nansum(r > 1)),
            "pct_ratio_gt_1": round(100 * np.nansum(r > 1) / np.isfinite(r).sum(), 4),
            "n_ratio_gt_1_falling_below_1_at_90pct_upper_denominator": int(
                np.nansum((r > 1) & (num / np.where(upper > 0, upper, np.nan) <= 1))),
            "mean": float(np.nanmean(r)), "median": float(np.nanmedian(r)),
            "p10": float(np.nanquantile(r, .10)), "p25": float(np.nanquantile(r, .25)),
            "p75": float(np.nanquantile(r, .75)), "p90": float(np.nanquantile(r, .90)),
            "p99": float(np.nanquantile(r, .99)), "max": float(np.nanmax(r)),
            "not_a_rate": ("the denominator is BROADER than the population that "
                           "can appear in the numerator; the ratio can and does "
                           "exceed 1 and is never clipped"),
        })
    A.write_table(pd.DataFrame(rows40), "40_relative_nfip_presence_2022.csv")

    # ================= 41  three-year national descriptives =============
    rows41 = []
    for y in (2022, 2023, 2024):
        t = tt[y].copy()
        m = t.merge(acs_by_year[y], on="fips11", how="inner")
        m = m[~m["state_fips"].isin(TERRITORY)]
        pol = m["n_policies"].fillna(0).astype(float)
        pos = m[pol > 0]
        polp = pos["n_policies"].astype(float)

        def add(measure, national, tract_mean, tract_median, unit, note=""):
            rows41.append({"measure": measure, "snapshot_year": y,
                           "national_policy_weighted": national,
                           "tract_mean_unweighted": tract_mean,
                           "tract_median_unweighted": tract_median,
                           "unit": unit, "note": note})

        add("filtered policies in force", float(pol.sum()), np.nan, np.nan,
            "policies", "50 states + DC, ACS-matched tracts only")
        add("tracts with an observed NFIP policy", float((pol > 0).sum()), np.nan,
            np.nan, "tracts", f"of {len(m):,} ACS-matched tracts")
        add("coverage per policy",
            float(pos["cov_sum"].sum() / polp.sum()),
            float((pos["cov_sum"] / polp).mean()),
            float((pos["cov_sum"] / polp).median()), "$")
        add("contents coverage share",
            float(pos["n_contents"].sum() / polp.sum()),
            float(pos["share_contents"].mean()),
            float(pos["share_contents"].median()), "share of policies")
        add("building deductible per policy",
            float(pos["ded_b_sum"].sum() / pos["n_ded_b"].astype(float).sum()),
            float((pos["ded_b_sum"] / pos["n_ded_b"].replace(0, np.nan)).mean()),
            float((pos["ded_b_sum"] / pos["n_ded_b"].replace(0, np.nan)).median()), "$")
        rr = ratio_by_year[y]["ratio"]
        add("relative observed NFIP presence", np.nan,
            float(np.nanmean(rr)), float(np.nanmedian(rr)), "ratio", RATIO_LABEL)
    A.write_table(pd.DataFrame(rows41), "41_three_year_national_descriptives.csv")

    # ================= 42  premium context ==============================
    rows42 = []
    prem = {}
    for y in (2022, 2023, 2024):
        run = "B" if y in (2022, 2023) else "A"
        pred = _M.in_force_predicate(y)
        f = pth(run, "nfip_sfh_analysis.parquet").replace("\\", "/")
        r = con.execute(f"""
            SELECT COUNT(*) n, AVG(policyCost) mean, MEDIAN(policyCost) med,
                   QUANTILE_CONT(policyCost, 0.10) p10,
                   QUANTILE_CONT(policyCost, 0.90) p90,
                   SUM(policyCost) total
            FROM read_parquet('{f}') WHERE ({pred})
              AND substr(censusTract, 1, 2) NOT IN {TERRITORY}""").df().iloc[0]
        prem[y] = r
        rows42.append({"snapshot_year": y, "n_policies": int(r["n"]),
                       "mean_premium": float(r["mean"]),
                       "median_premium": float(r["med"]),
                       "p10_premium": float(r["p10"]), "p90_premium": float(r["p90"]),
                       "total_premium": float(r["total"]),
                       "basis": "NOMINAL dollars of the snapshot year; NOT CPI-adjusted",
                       "role": ("CONTEXT ONLY. Premium is not a fifth H6b margin "
                                "and is not added to any Holm family.")})
    for a, b in ((2022, 2023), (2023, 2024)):
        rows42.append({"snapshot_year": f"{a}->{b}",
                       "n_policies": "", "mean_premium": "",
                       "median_premium": "", "p10_premium": "", "p90_premium": "",
                       "total_premium": "",
                       "basis": f"mean premium change {100 * (prem[b]['mean'] / prem[a]['mean'] - 1):+.2f}%; "
                                f"median {100 * (prem[b]['med'] / prem[a]['med'] - 1):+.2f}% "
                                f"(NOMINAL, not deflated)",
                       "role": "CONTEXT ONLY"})
    A.write_table(pd.DataFrame(rows42), "42_premium_context.csv")

    # ================= 47  presence persistence =========================
    # THE UNIVERSE IS THE ACS-VALID TRACT SET, NOT THE SQ2 PANEL. The panel
    # holds only tracts with at least one observed policy in one of its two
    # years, so building the persistence table on it would make "no observed
    # NFIP in any snapshot" impossible by construction — the first version of
    # this script returned exactly zero such tracts, which is the signature of
    # a universe error rather than a finding.
    universe = set()
    for y in (2022, 2023, 2024):
        u = acs_by_year[y]
        universe |= set(u.loc[~u["state_fips"].isin(TERRITORY), "fips11"])
    pres = pd.DataFrame({"fips11": sorted(universe)})
    for y in (2022, 2023, 2024):
        t = tt[y][["fips11", "n_policies"]].rename(
            columns={"n_policies": f"n_{y}"})
        pres = pres.merge(t, on="fips11", how="left")
    for y in (2022, 2023, 2024):
        pres[f"any_{y}"] = pres[f"n_{y}"].fillna(0).astype(float) > 0

    def pattern(r) -> str:
        a, b, c = r["any_2022"], r["any_2023"], r["any_2024"]
        if not (a or b or c):
            return "no observed NFIP in any snapshot"
        if a and b and c:
            return "persistent observed presence in all three"
        if not a and c:
            return "0 -> positive"
        if a and not c:
            return "positive -> 0"
        return "other pattern"

    pres["pattern"] = pres.apply(pattern, axis=1)
    p47 = (pres.groupby("pattern")
           .agg(n_tracts=("fips11", "size"),
                policies_2022=("n_2022", lambda s: float(s.fillna(0).sum())),
                policies_2024=("n_2024", lambda s: float(s.fillna(0).sum())))
           .reset_index())
    p47["pct_of_tracts"] = (100 * p47["n_tracts"] / len(pres)).round(4)
    p47["universe"] = ("every ACS-valid tract in the 50 states + DC that appears "
                       "in any of the three ACS vintages; tracts with no observed "
                       "NFIP policy are RETAINED")
    p47["unit_note"] = ("TRACT-LEVEL PRESENCE across three policy snapshots. This "
                        "is NOT household entry or exit, and no policyholder "
                        "transition is observed or claimed.")
    A.write_table(p47, "47_nfip_presence_persistence.csv")

    # ================= 48  high-EAL / low-presence persistence ==========
    h = pres.merge(nri, on="fips11", how="left")
    for y in (2022, 2023, 2024):
        rr = ratio_by_year[y].rename(columns={"ratio": f"ratio_{y}"})
        h = h.merge(rr[["fips11", f"ratio_{y}"]], on="fips11", how="left")
    h = h[h["FLOOD_EALT"].notna()]
    h["eal_decile"] = pd.qcut(h["FLOOD_EALT"].rank(method="first"), 10,
                              labels=False, duplicates="drop") + 1
    top = h[h["eal_decile"] == 10]
    rows48 = []
    for label, d in (("all tracts with an NRI value", h),
                     ("top decile of modelled expected annual flood loss", top)):
        low = {}
        for y in (2022, 2023, 2024):
            q = h[f"ratio_{y}"].quantile(0.20)
            low[y] = d[f"ratio_{y}"] < q
        rows48.append({
            "group": label, "n_tracts": len(d),
            "n_no_observed_nfip_in_all_three": int((~d["any_2022"] & ~d["any_2023"]
                                                    & ~d["any_2024"]).sum()),
            "pct_no_observed_nfip_in_all_three": round(
                100 * float((~d["any_2022"] & ~d["any_2023"] & ~d["any_2024"]).mean()), 4),
            "n_in_lowest_presence_quintile_all_three": int(
                (low[2022] & low[2023] & low[2024]).fillna(False).sum()),
            "n_entering_lowest_quintile_2022_to_2024": int(
                (~low[2022].fillna(False) & low[2024].fillna(False)).sum()),
            "n_leaving_lowest_quintile_2022_to_2024": int(
                (low[2022].fillna(False) & ~low[2024].fillna(False)).sum()),
            "median_ratio_2022": float(d["ratio_2022"].median()),
            "median_ratio_2023": float(d["ratio_2023"].median()),
            "median_ratio_2024": float(d["ratio_2024"].median()),
            "caveat": ("A persistently low observed ratio in a high modelled-loss "
                       "tract is NOT proven underinsurance: private flood cover is "
                       "unobserved and the denominator is broader than the "
                       "eligible population."),
        })
    A.write_table(pd.DataFrame(rows48), "48_hotspot_persistence.csv")

    # ============ regime context by poverty (brief section 65) ==========
    pred22 = _M.in_force_predicate(2022)
    f = pth("B", "nfip_sfh_analysis.parquet").replace("\\", "/")
    reg = con.execute(f"""
        SELECT lpad(split_part(CAST(censusTract AS VARCHAR), '.', 1), 11, '0') AS fips11,
               COUNT(*) AS n_policies,
               AVG(CASE WHEN CAST(rateMethod AS VARCHAR) = 'RatingEngine'
                        THEN 1.0 ELSE 0.0 END) AS share_rating_engine,
               AVG(CASE WHEN occupancyType = 1 THEN 1.0 ELSE 0.0 END) AS share_legacy_occ
        FROM read_parquet('{f}') WHERE ({pred22}) GROUP BY 1""").df()
    a22 = acs_by_year[2022]
    rq = reg.merge(a22, on="fips11", how="inner")
    rq = rq[(rq["n_policies"] >= 10) & rq["poverty_pct"].notna()]
    rq["poverty_quintile"] = pd.qcut(rq["poverty_pct"], 5, labels=False,
                                     duplicates="drop") + 1
    g = (rq.groupby("poverty_quintile")
         .agg(n_tracts=("fips11", "size"), n_policies=("n_policies", "sum"),
              mean_poverty_pct=("poverty_pct", "mean"),
              mean_share_rating_engine=("share_rating_engine", "mean"),
              mean_share_legacy_occupancy=("share_legacy_occ", "mean"))
         .reset_index())
    g["mean_share_legacy_rating"] = 1.0 - g["mean_share_rating_engine"]
    corr = float(rq["poverty_pct"].corr(1.0 - rq["share_rating_engine"]))
    g["pearson_corr_poverty_vs_legacy_share"] = corr
    g["snapshot"] = "2022-12-31"
    g["interpretation"] = (
        "DESCRIPTIVE CONTEXT for the 2022->2023 interval. It shows how the "
        "legacy/RR2.0 composition of the 2022 policy book varies with tract "
        "poverty. It does NOT establish that any policy switched rating method "
        "— the data are two independent snapshots — and no FEMA rollout date is "
        "asserted (OFFICIAL TIMELINE NOT VERIFIED IN THIS AUDIT).")
    A.write_table(g, "regime_context_by_poverty_2022.csv")
    print("\n  2022 regime composition by poverty quintile:")
    print(g[["poverty_quintile", "n_tracts", "mean_poverty_pct",
             "mean_share_legacy_rating"]].round(4).to_string(index=False))
    print(f"  tract-level correlation poverty vs legacy share: {corr:+.4f}")

    print("\n  presence persistence:")
    print(p47[["pattern", "n_tracts", "pct_of_tracts"]].to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
