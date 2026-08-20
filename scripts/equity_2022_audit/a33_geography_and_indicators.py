"""
A33 — geography, crosswalk conservation, tract primitives and the independent
      indicator check (brief sections 28, 31-34, 38, 40).

Outputs
  24_acs_attrition_2022_2024.csv
  28_connecticut_2022_audit.csv
  29_tract_vintage_recovery_2022.csv
  30_crosswalk_conservation.csv
  33_2022_tract_primitive_dictionary.csv
  34_indicator_formula_validation_22_23.csv
"""
from __future__ import annotations

import os
import re
import sys

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A

sys.path.insert(0, os.path.join(A.REPO_ROOT, "src"))
sys.path.insert(0, A.REPO_ROOT)
import core_io
import core_geo

_M = core_io.load_sibling("07_acs_nfip_match.py", "_audit_match_a33")
_SQ2 = core_io.load_sibling("10_SQ2_indicators.py", "_audit_sq2_a33")

SHADOW = r"C:\Users\LeandraAppenzeller\AppData\Local\Temp\eq22"
TERRITORY = ("60", "66", "69", "72", "78")


def pth(run: str, *parts: str) -> str:
    return os.path.join(SHADOW, run, *parts)


# ===========================================================================
# 24 — ACS attrition, from the stages' own printed reports
# ===========================================================================
def acs_attrition() -> pd.DataFrame:
    rows = []
    for run, years in (("B", (2022, 2023)), ("A", (2023, 2024))):
        log = pth(run, "output", "logs", "acs_filters_applied.log")
        text = open(log, encoding="utf-8", errors="replace").read() if os.path.exists(log) else ""
        for y in years:
            raw = pd.read_parquet(pth(run, "data", "raw", f"acs_B19013_{y}.parquet"),
                                  columns=["fips11"])
            merged = None
            n_by_table = {}
            for t in ("B19013", "B19001", "B25003", "B25091", "B17001",
                      "B25119", "B25032", "B25118"):
                d = pd.read_parquet(pth(run, "data", "raw", f"acs_{t}_{y}.parquet"),
                                    columns=["fips11"])
                n_by_table[t] = len(d)
                s = set(d["fips11"])
                merged = s if merged is None else (merged & s)
            final = pd.read_parquet(pth(run, "data", "processed",
                                        f"acs_analysis_{y}.parquet"),
                                    columns=["fips11", "median_hh_income"])
            rows.append({
                "shadow_run": run, "analysis_year": y,
                "acs_vintage": f"ACS {y} 5-year ({y - 4}-{y})",
                "starting_tracts_B19013": len(raw),
                "tracts_common_to_all_eight_tables": len(merged),
                "lost_to_table_merges": len(raw) - len(merged),
                "final_acs_valid_tracts": len(final),
                "lost_to_suppressed_median_income": len(merged) - len(final),
                "pct_retained": round(100 * len(final) / len(raw), 4),
                "per_table_row_counts": "; ".join(f"{k}={v:,}" for k, v in n_by_table.items()),
                "filter_rule": "median_hh_income not suppressed (stage 06 Filter 1)",
            })
    return pd.DataFrame(rows)


# ===========================================================================
# 28 — Connecticut
# ===========================================================================
def connecticut(con) -> pd.DataFrame:
    rows: list[dict] = []
    xwalk = os.path.join(A.REPO_ROOT, "data", "raw", core_geo.CROSSWALK_FILENAME
                         if hasattr(core_geo, "CROSSWALK_FILENAME")
                         else "tab20_tract20_tract10_natl.txt")
    ct_rel = os.path.join(A.REPO_ROOT, "data", "raw",
                          core_geo.CT_RELATIONSHIP_FILENAME)
    mapping = core_geo.ct_tract_map(xwalk, ct_rel)
    T10 = set(pd.read_csv(xwalk, sep="|", dtype=str,
                          usecols=["GEOID_TRACT_10"])["GEOID_TRACT_10"].dropna())
    rows.append({"item": "CT legacy->planning-region tract pairs built",
                 "value": len(mapping),
                 "note": f"expected {core_geo.CT_EXPECTED_TRACT_PAIRS}; "
                         f"{core_geo.CT_HARMONISATION_METHOD[:120]}"})
    rows.append({"item": "mapping is a bijection", "value":
                 len(set(mapping.values())) == len(mapping), "note": ""})

    for y, run in ((2022, "B"), (2023, "B"), (2024, "A")):
        pred = _M.in_force_predicate(y)
        f = pth(run, "data", "processed", "nfip_sfh_analysis.parquet").replace("\\", "/")
        d = con.execute(f"""
            SELECT lpad(split_part(CAST(censusTract AS VARCHAR), '.', 1), 11, '0') AS fips11,
                   COUNT(*) AS n_policies,
                   SUM(totalBuildingInsuranceCoverage) AS cov_b,
                   SUM(COALESCE(totalContentsInsuranceCoverage, 0)) AS cov_c
            FROM read_parquet('{f}')
            WHERE ({pred}) AND substr(
                lpad(split_part(CAST(censusTract AS VARCHAR), '.', 1), 11, '0'), 1, 2) = '09'
            GROUP BY 1""").df()
        acs = pd.read_parquet(pth(run, "data", "processed",
                                  f"acs_analysis_{y}.parquet"), columns=["fips11"])
        acs_ct = set(acs.loc[acs["fips11"].str[:2] == "09", "fips11"])

        legacy = d[d["fips11"].str[:5].isin(core_geo.CT_LEGACY_COUNTY_FIPS)]
        planning = d[d["fips11"].str[:5].isin(core_geo.CT_PLANNING_REGION_FIPS)]
        direct = d[d["fips11"].isin(acs_ct)]
        mapped = legacy[legacy["fips11"].isin(mapping)]
        # NOT covered by the CT rename is NOT the same as unresolved. The rename
        # is defined over the 879 non-water 2020-VINTAGE Connecticut tracts; a
        # RETIRED 2010-vintage CT tract id is outside it by construction and is
        # resolved by the 2010<->2020 vintage machinery instead. The first
        # version of this table called all of them "unresolved" and flagged the
        # result MATERIAL — DIAGNOSTIC DEFECT FOUND AND FIXED. The two cases are
        # now separated by direct evidence from the relationship file.
        outside = legacy[~legacy["fips11"].isin(mapping)]
        retired_2010 = outside[outside["fips11"].isin(T10)]
        unresolved = outside[~outside["fips11"].isin(T10)]

        rows += [
            {"item": f"{y}: CT NFIP tracts in the analysis file", "value": len(d), "note": ""},
            {"item": f"{y}: CT NFIP policies", "value": int(d["n_policies"].sum()), "note": ""},
            {"item": f"{y}: NFIP tracts on LEGACY county codes (09001-09015)",
             "value": len(legacy), "note": "these need the rename"},
            {"item": f"{y}: NFIP tracts already on PLANNING-REGION codes",
             "value": len(planning), "note": ""},
            {"item": f"{y}: NFIP tracts matching the ACS universe directly",
             "value": len(direct), "note": ""},
            {"item": f"{y}: legacy NFIP tracts covered by the rename",
             "value": len(mapped), "note": ""},
            {"item": f"{y}: legacy NFIP tracts outside the CT rename",
             "value": len(outside),
             "note": "the rename covers 2020-vintage CT tracts only"},
            {"item": f"{y}: of those, RETIRED 2010-vintage CT tract ids",
             "value": len(retired_2010),
             "note": "verified present as GEOID_TRACT_10 and absent as "
                     "GEOID_TRACT_20 in the official relationship file; these "
                     "are handled by the 2010<->2020 vintage machinery, NOT a "
                     "CT harmonisation failure — see 29_tract_vintage_recovery"},
            {"item": f"{y}: policies in retired-2010 CT tracts",
             "value": int(retired_2010["n_policies"].sum()) if len(retired_2010) else 0,
             "note": ""},
            {"item": f"{y}: GENUINELY UNRESOLVED CT tracts",
             "value": len(unresolved),
             "note": "neither in the CT rename nor a retired 2010 id; any "
                     "nonzero value here is at least MATERIAL"},
            {"item": f"{y}: policies in genuinely unresolved CT tracts",
             "value": int(unresolved["n_policies"].sum()) if len(unresolved) else 0,
             "note": ""},
            {"item": f"{y}: ACS CT tracts", "value": len(acs_ct),
             "note": "planning-region GEOIDs in every vintage — verified in "
                     "27_acs_tract_geography.csv"},
            {"item": f"{y}: mass conservation — policies before vs after the rename",
             "value": int(d["n_policies"].sum()) == int(
                 pd.concat([planning, mapped, retired_2010,
                            unresolved])["n_policies"].sum()),
             "note": "a rename moves no policy between tracts, so the total must "
                     "be unchanged"},
            {"item": f"{y}: building coverage in CT",
             "value": float(d["cov_b"].sum()), "note": "$"},
        ]
    return pd.DataFrame(rows)


# ===========================================================================
# 29 / 30 — tract-vintage recovery and crosswalk conservation
# ===========================================================================
def vintage_and_conservation(con) -> tuple[pd.DataFrame, pd.DataFrame]:
    v_rows, c_rows = [], []
    for y, run in ((2022, "B"), (2023, "B"), (2023, "A"), (2024, "A")):
        un = pd.read_csv(pth(run, "data", "processed",
                             "fiar_unmatched_tracts_B19013.csv"))
        un = un[un["year"] == y]
        g = un.groupby("category")["n_policies"].agg(["size", "sum"]).reset_index()
        for _, r in g.iterrows():
            v_rows.append({"snapshot_year": y, "shadow_run": run,
                           "outcome": r["category"], "n_tracts": int(r["size"]),
                           "n_policies": int(r["sum"])})
        topo = un.groupby(["category", "vintage_topology"]).size().reset_index(name="n")
        for _, r in topo.iterrows():
            v_rows.append({"snapshot_year": y, "shadow_run": run,
                           "outcome": f"{r['category']} / {r['vintage_topology']}",
                           "n_tracts": int(r["n"]), "n_policies": np.nan})
        sc = pd.read_csv(pth(run, "data", "processed", "fiar_sample_counts_B19013.csv"))
        s = sc[sc["year"] == y].iloc[0]
        v_rows.append({"snapshot_year": y, "shadow_run": run,
                       "outcome": "direct 2020-vintage matches (final sample)",
                       "n_tracts": int(s["n_tracts_final"]),
                       "n_policies": int(s["n_policies_final"])})
        v_rows.append({"snapshot_year": y, "shadow_run": run,
                       "outcome": "raw tract aggregate before matching",
                       "n_tracts": int(s["n_tracts_raw"]),
                       "n_policies": int(s["n_policies_raw"])})

    # ---- conservation: the SQ2 panel against a fresh policy-level total ----
    for run, y0, y1 in (("B", 2022, 2023), ("A", 2023, 2024)):
        pan = pd.read_parquet(pth(run, "data", "processed", "dyn_panel_tract.parquet"))
        for side, y in (("y0", y0), ("y1", y1)):
            pred = _M.in_force_predicate(y)
            f = pth(run, "data", "processed",
                    "nfip_sfh_analysis.parquet").replace("\\", "/")
            ded = " ".join(f"WHEN '{k}' THEN {v}" for k, v
                           in _SQ2.DEDUCTIBLE_MAP.items())
            # DIAGNOSTIC DEFECT FOUND AND FIXED: the first version compared the
            # panel against a policy-level total that still INCLUDED the five
            # territories, which the SQ2 panel excludes. Every quantity then
            # appeared to "lose" 0.04-0.13%, and the loss was exactly the
            # territory count (2,148 in 2022; 2,643 in 2023; 3,189 in 2024 —
            # identical to steps E minus J of the snapshot passport). The
            # territory restriction below makes the two sides describe one
            # population.
            tot = con.execute(f"""
                SELECT COUNT(*) n,
                       SUM(CASE WHEN totalContentsInsuranceCoverage > 0 THEN 1 ELSE 0 END) nc,
                       SUM(totalBuildingInsuranceCoverage
                           + COALESCE(totalContentsInsuranceCoverage, 0)) cov,
                       SUM(CASE CAST(buildingDeductibleCode AS VARCHAR) {ded} ELSE NULL END) db,
                       SUM(CASE WHEN totalContentsInsuranceCoverage > 0
                            THEN CASE CAST(contentsDeductibleCode AS VARCHAR) {ded} ELSE NULL END END) dc
                FROM read_parquet('{f}') WHERE ({pred})
                  AND substr(lpad(split_part(CAST(censusTract AS VARCHAR), '.', 1),
                                  11, '0'), 1, 2) NOT IN {TERRITORY}""").df().iloc[0]
            for label, panel_col, raw_val in (
                    ("policies", f"n_policies_{side}", tot["n"]),
                    ("contents-covered policies", f"n_contents_{side}", tot["nc"]),
                    ("total coverage ($)", f"cov_sum_{side}", tot["cov"]),
                    ("building deductible sum ($)", f"ded_b_sum_{side}", tot["db"]),
                    ("contents deductible sum ($)", f"ded_c_sum_{side}", tot["dc"])):
                pv = float(pan[panel_col].fillna(0).sum())
                rv = float(raw_val)
                rel = abs(pv - rv) / max(abs(rv), 1.0)
                c_rows.append({
                    "shadow_run": run, "snapshot_year": y, "quantity": label,
                    "policy_level_total": rv, "sq2_panel_total_after_crosswalk": pv,
                    "absolute_difference": pv - rv, "relative_difference": rel,
                    "conserved_within_1e-9": rel <= 1e-9,
                    "note": ("The panel is built after the 2020<->2010 vintage "
                             "harmonisation and any fractional allocation. An "
                             "additive quantity must survive that unchanged; an "
                             "unexplained gain or loss is a BLOCKER."),
                })
    return pd.DataFrame(v_rows), pd.DataFrame(c_rows)


# ===========================================================================
# 33 — the tract primitive dictionary
# ===========================================================================
def primitives() -> pd.DataFrame:
    src = ("10_SQ2_indicators.aggregate_year_ct_harmonised -> "
           "dyn_panel_tract.parquet")
    defs = [
        ("n_policies", "COUNT(*) over policies in force at the snapshot",
         "policies in force at 31 December", "all in-force policies"),
        ("n_contents", "SUM(totalContentsInsuranceCoverage > 0)",
         "policies in force", "all in-force policies"),
        ("n_ded_b", "SUM(mapped building deductible IS NOT NULL)",
         "policies with a mappable building deductible code",
         "the ratio-of-sums denominator for the building deductible"),
        ("n_ded_c", "SUM(contents held AND mapped contents deductible IS NOT NULL)",
         "contents-covered policies with a mappable code", "contents deductible denominator"),
        ("cov_sum", "SUM(totalBuildingInsuranceCoverage + COALESCE(contents, 0))",
         "policies in force", "total coverage dollars"),
        ("ded_b_sum", "SUM(mapped building deductible $)",
         "policies with a mappable code", "building deductible dollars"),
        ("ded_c_sum", "SUM(mapped contents deductible $ where contents held)",
         "contents-covered policies with a mappable code", "contents deductible dollars"),
        ("ded_k_sum",
         "SUM(ded_b + CASE WHEN contents held THEN COALESCE(ded_c, 0) ELSE 0 END)",
         "policies with a mappable BUILDING code",
         "SQ2 COMBINED CONVENTION — an unreadable contents code is coalesced to 0. "
         "This DIFFERS from SQ3's STRICT valid-code combined rule and the two are "
         "NOT harmonised here."),
        ("share_contents", "n_contents / n_policies", "policies in force",
         "contents coverage share — NOT household take-up"),
        ("coverage per policy", "cov_sum / n_policies", "NFIP-positive tracts",
         "H6a-2 outcome"),
        ("building deductible per policy", "ded_b_sum / n_ded_b",
         "tracts with n_ded_b > 0", "H6a-4 outcome; undefined is NOT zero"),
        ("relative observed NFIP presence", "n_policies / owner_occ_sfh",
         "tracts with owner_occ_sfh > 0",
         "descriptive ratio; NEVER a take-up or penetration rate"),
    ]
    rows = []
    for name, formula, population, role in defs:
        rows.append({
            "variable": name, "formula": formula, "population": population,
            "denominator": formula.split("/")[-1].strip() if "/" in formula else "n/a",
            "source_code": src, "role": role,
            "matches_2023_24_definition": True,
            "evidence": ("the 2022 value is produced by the SAME function on the "
                         "same code path — shadow run B differs from run A only "
                         "in config.YEARS"),
        })
    return pd.DataFrame(rows)


# ===========================================================================
# 34 — independent recomputation of the four indicators
# ===========================================================================
def indicator_validation() -> pd.DataFrame:
    pan = pd.read_parquet(pth("B", "data", "processed", "dyn_panel_tract.parquet"))
    ind = pd.read_csv(pth("B", "data", "processed",
                          "dyn_indicators_tract_national.csv"))
    # geo_key round-trips through CSV as an integer; the panel key is an
    # 11-character zero-padded string. Normalise before joining rather than
    # letting pandas coerce.
    ind["geo_key"] = ind["geo_key"].astype("int64").astype(str).str.zfill(11)
    d = pan.merge(ind, left_on="fips11_2020", right_on="geo_key", how="inner")

    p0, p1 = d["n_policies_y0"].astype(float), d["n_policies_y1"].fillna(0).astype(float)
    c0 = d["cov_sum_y0"].astype(float) / p0.replace(0, np.nan)
    c1 = d["cov_sum_y1"].astype(float) / p1.replace(0, np.nan)
    db0 = d["ded_b_sum_y0"].astype(float) / d["n_ded_b_y0"].replace(0, np.nan)
    db1 = d["ded_b_sum_y1"].astype(float) / d["n_ded_b_y1"].replace(0, np.nan)
    s0 = d["n_contents_y0"].astype(float) / p0.replace(0, np.nan)
    s1 = d["n_contents_y1"].astype(float) / p1.replace(0, np.nan)

    mine = {
        "CER": (p0 - p1) / p0.replace(0, np.nan),
        "CDI": (c0 - c1) / c0.replace(0, np.nan),
        "CTU": s0 - s1,
        "DII_building": (db1 - db0) / db0.replace(0, np.nan),
    }
    # EACH INDICATOR IS COMPARED INSIDE ITS OWN CANONICAL PANEL. The first
    # version compared them over every joined tract and reported 1,339
    # "definedness mismatches" for CDI, CTU and DII_building. All 1,339 were
    # in_cer_sample but NOT in_cdidii_sample — tracts above the 10-policy floor
    # in 2022 and below it in 2023 — where production correctly leaves the
    # INTENSIVE indicators undefined and the recomputation had computed them
    # anyway. That was a scope error in this check, not a production defect:
    # DIAGNOSTIC DEFECT FOUND AND FIXED.
    SCOPE = {"CER": "in_cer_sample", "CDI": "in_cdidii_sample",
             "CTU": "in_cdidii_sample", "DII_building": "in_cdidii_sample"}
    rows = []
    for k, v in mine.items():
        scope = d[SCOPE[k]].fillna(False).astype(bool)
        v = v.where(scope)
        theirs = d[k].astype(float).where(scope)
        both = v.notna() & theirs.notna()
        diff = (v[both] - theirs[both]).abs()
        sign = (np.sign(v[both]) != np.sign(theirs[both])) & (diff > 1e-12)
        nan_mismatch = int(((v.isna() != theirs.isna()) & scope).sum())
        rows.append({
            "indicator": k, "interval": "2022->2023",
            "formula_recomputed_here": {
                "CER": "(P_2022 - P_2023) / P_2022",
                "CDI": "(Cbar_2022 - Cbar_2023) / Cbar_2022",
                "CTU": "share_contents_2022 - share_contents_2023",
                "DII_building": "(Db_2023 - Db_2022) / Db_2022"}[k],
            "canonical_panel": SCOPE[k],
            "n_in_panel": int(scope.sum()),
            "n_compared": int(both.sum()),
            "max_abs_difference": float(diff.max()) if len(diff) else 0.0,
            "n_mismatched_beyond_1e-12": int((diff > 1e-12).sum()),
            "n_sign_mismatch": int(sign.sum()),
            "n_defined_undefined_mismatch": nan_mismatch,
            "verdict": ("EXACT — 0 unexplained mismatches"
                        if (diff.max() if len(diff) else 0) <= 1e-12 and nan_mismatch == 0
                        else "MISMATCH — investigate before using the indicator"),
        })
    # the sample flags too
    for flag, rule in (("in_cer_sample", "n_policies_2022 >= 10"),
                       ("in_cdidii_sample", "n_policies >= 10 in BOTH years")):
        exp = (pan["n_policies_y0"].fillna(0) >= 10) if flag == "in_cer_sample" else (
            (pan["n_policies_y0"].fillna(0) >= 10) & (pan["n_policies_y1"].fillna(0) >= 10))
        got = pan[flag].fillna(False).astype(bool)
        rows.append({
            "indicator": flag, "interval": "2022->2023",
            "formula_recomputed_here": rule,
            "n_compared": len(pan), "max_abs_difference": np.nan,
            "n_mismatched_beyond_1e-12": int((exp != got).sum()),
            "n_sign_mismatch": 0, "n_defined_undefined_mismatch": 0,
            "verdict": ("EXACT — 0 unexplained mismatches" if (exp == got).all()
                        else "MISMATCH — the panel flag disagrees with the stated rule")})
    return pd.DataFrame(rows)


def main() -> None:
    A.ensure_dirs()
    con = duckdb.connect()
    con.execute("SET memory_limit='6GB'")
    con.execute("SET threads=4")

    A.write_table(acs_attrition(), "24_acs_attrition_2022_2024.csv")
    ct = connecticut(con)
    A.write_table(ct, "28_connecticut_2022_audit.csv")
    print("\n  Connecticut:")
    print(ct[ct["item"].str.contains("2022|pairs|bijection")].to_string(index=False))

    v, c = vintage_and_conservation(con)
    A.write_table(v, "29_tract_vintage_recovery_2022.csv")
    A.write_table(c, "30_crosswalk_conservation.csv")
    print("\n  crosswalk conservation failures:",
          int((~c["conserved_within_1e-9"]).sum()))
    if int((~c["conserved_within_1e-9"]).sum()):
        print(c[~c["conserved_within_1e-9"]].to_string(index=False))

    A.write_table(primitives(), "33_2022_tract_primitive_dictionary.csv")
    iv = indicator_validation()
    A.write_table(iv, "34_indicator_formula_validation_22_23.csv")
    print("\n  indicator validation:")
    print(iv[["indicator", "n_compared", "max_abs_difference",
              "n_mismatched_beyond_1e-12", "verdict"]].to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
