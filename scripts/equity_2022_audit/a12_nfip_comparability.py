"""
A12 — NFIP codebook stability and policy-variable comparability, 2022/2023/2024.

Brief sections 15-20.

TWO POPULATIONS, kept apart, because they answer different questions:

  PRE-FILTER   raw structural sample (occupancyType IN (1,11), legacy mobile
               homes excluded) intersected with the canonical snapshot
               predicate. This is where a NEW OR UNKNOWN CODE would be visible;
               the substantive filters would otherwise hide it by removing the
               records that carry it.
  POST-FILTER  the shadow's nfip_sfh_analysis.parquet intersected with the same
               predicate — the thesis policy population itself.

The snapshot predicate is obtained from 07_acs_nfip_match.in_force_predicate and
never re-typed. The deductible schedule is read from the LIVE
10_SQ2_indicators.DEDUCTIBLE_MAP, never re-typed either.

Outputs
  12_nfip_codebook_stability.csv
  13_occupancy_type_transition.csv
  14_rating_regime_composition.csv
  15_policy_variable_comparability.csv
  16_deductible_2022_comparability.csv
  17_contents_2022_comparability.csv
"""
from __future__ import annotations

import os
import sys

import duckdb
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A

sys.path.insert(0, os.path.join(A.REPO_ROOT, "src"))
import core_io

_M = core_io.load_sibling("07_acs_nfip_match.py", "_audit_match_a12")
_SQ2 = core_io.load_sibling("10_SQ2_indicators.py", "_audit_sq2_a12")

RAW = A.RAW_NFIP.replace("\\", "/")
SHADOW = r"C:\Users\LeandraAppenzeller\AppData\Local\Temp\eq22"
STRUCTURAL = ("occupancyType IN (1, 11) "
              "AND NOT (occupancyType = 1 AND numberOfFloorsInInsuredBuilding = 5)")
SNAP = {2022: "B", 2023: "B", 2024: "A"}     # which shadow holds each snapshot
YEARS = (2022, 2023, 2024)

# Categoricals present in the RAW file. Those also carried into the 30-column
# analysis file are marked so the post-filter pass can cover them too.
CATEGORICALS: list[tuple[str, bool]] = [
    ("occupancyType", True),
    ("buildingDeductibleCode", True),
    ("contentsDeductibleCode", True),
    ("subsidizedRateType", True),
    ("rateMethod", True),
    ("disasterAssistanceCoverageRequiredCode", True),
    ("regularEmergencyProgramIndicator", False),
    ("buildingDescriptionCode", False),
    ("condominiumCoverageTypeCode", False),
    ("rolloverTransferCode", True),
    ("grandfatheringTypeCode", True),
    ("postFIRMConstructionIndicator", True),
    ("mandatoryPurchaseFlag", True),
    ("policyTermIndicator", False),
]

NUMERIC_VARS = [
    "policyCost", "totalBuildingInsuranceCoverage",
    "totalContentsInsuranceCoverage", "buildingReplacementCost", "crsClassCode",
]


def analysis_path(year: int) -> str:
    return (f"{SHADOW}/{SNAP[year]}/data/processed/nfip_sfh_analysis.parquet"
            ).replace("\\", "/")


def ded_case(col: str) -> str:
    """The deductible schedule, built from the LIVE production map."""
    whens = " ".join(f"WHEN '{k}' THEN {v}" for k, v in _SQ2.DEDUCTIBLE_MAP.items())
    return f"CASE CAST({col} AS VARCHAR) {whens} ELSE NULL END"


# ===========================================================================
def codebook(con) -> pd.DataFrame:
    rows: list[dict] = []
    for col, in_analysis in CATEGORICALS:
        pre: dict[int, pd.DataFrame] = {}
        for y in YEARS:
            pred = _M.in_force_predicate(y)
            pre[y] = con.execute(f"""
                SELECT COALESCE(CAST({col} AS VARCHAR), '<NULL>') AS code,
                       COUNT(*) AS n
                FROM read_parquet('{RAW}')
                WHERE {STRUCTURAL} AND ({pred})
                GROUP BY 1""").df()
        post: dict[int, pd.DataFrame] = {}
        if in_analysis:
            for y in YEARS:
                pred = _M.in_force_predicate(y)
                post[y] = con.execute(f"""
                    SELECT COALESCE(CAST({col} AS VARCHAR), '<NULL>') AS code,
                           COUNT(*) AS n
                    FROM read_parquet('{analysis_path(y)}') WHERE ({pred})
                    GROUP BY 1""").df()

        codes = sorted(set().union(*[set(d["code"]) for d in pre.values()]))
        tot_pre = {y: int(pre[y]["n"].sum()) for y in YEARS}
        tot_post = {y: int(post[y]["n"].sum()) for y in YEARS} if post else {}
        for code in codes:
            rec: dict[str, object] = {"variable": col, "code": code}
            for y in YEARS:
                n = int(pre[y].loc[pre[y]["code"] == code, "n"].sum())
                rec[f"pre_n_{y}"] = n
                rec[f"pre_share_pct_{y}"] = round(100 * n / tot_pre[y], 6) if tot_pre[y] else 0.0
            if post:
                for y in YEARS:
                    n = int(post[y].loc[post[y]["code"] == code, "n"].sum())
                    rec[f"post_n_{y}"] = n
                    rec[f"post_share_pct_{y}"] = (round(100 * n / tot_post[y], 6)
                                                  if tot_post[y] else 0.0)
            in22 = rec["pre_n_2022"] > 0
            in23 = rec["pre_n_2023"] > 0
            in24 = rec["pre_n_2024"] > 0
            if in22 and not (in23 or in24):
                status = "PRESENT IN 2022 ONLY"
            elif not in22 and (in23 or in24):
                status = "ABSENT IN 2022, present later"
            elif in22 and in23:
                s22, s23 = rec["pre_share_pct_2022"], rec["pre_share_pct_2023"]
                ratio = s22 / s23 if s23 else float("inf")
                status = ("PRESENT IN ALL — frequency shift > 3x"
                          if (ratio > 3 or ratio < 1 / 3) else "PRESENT IN ALL — stable")
            else:
                status = "PRESENT IN 2022 AND 2024 ONLY"
            rec["status_2022_vs_later"] = status
            rec["population"] = ("pre-filter structural snapshot; post-filter columns "
                                 "also shown" if post else
                                 "pre-filter structural snapshot ONLY (the column is "
                                 "not carried into nfip_sfh_analysis.parquet)")
            rows.append(rec)
    return pd.DataFrame(rows)


def occupancy(con) -> pd.DataFrame:
    rows: list[dict] = []
    for y in YEARS:
        pred = _M.in_force_predicate(y)
        for pop, path, extra in (("pre-filter", f"read_parquet('{RAW}')",
                                  f"{STRUCTURAL} AND "),
                                 ("post-filter",
                                  f"read_parquet('{analysis_path(y)}')", "")):
            d = con.execute(f"""
                SELECT occupancyType, COUNT(*) AS n,
                       AVG(policyCost) AS mean_premium,
                       MEDIAN(policyCost) AS median_premium,
                       AVG(totalBuildingInsuranceCoverage) AS mean_building_coverage,
                       AVG(COALESCE(totalContentsInsuranceCoverage, 0))
                           AS mean_contents_coverage,
                       AVG(CASE WHEN totalContentsInsuranceCoverage > 0 THEN 1.0 ELSE 0.0 END)
                           AS share_with_contents,
                       AVG({ded_case('buildingDeductibleCode')}) AS mean_building_deductible,
                       AVG(CASE WHEN totalContentsInsuranceCoverage > 0
                                THEN {ded_case('contentsDeductibleCode')} END)
                           AS mean_contents_deductible
                FROM {path} WHERE {extra}({pred})
                GROUP BY 1 ORDER BY 1""").df()
            tot = int(d["n"].sum())
            rm = con.execute(f"""
                SELECT occupancyType,
                       COALESCE(CAST(rateMethod AS VARCHAR), '<NULL>') AS rateMethod,
                       COUNT(*) AS n
                FROM {path} WHERE {extra}({pred}) GROUP BY 1, 2""").df()
            for _, r in d.iterrows():
                top = rm[rm.occupancyType == r["occupancyType"]].nlargest(3, "n")
                rows.append({
                    "snapshot_year": y, "population": pop,
                    "occupancyType": int(r["occupancyType"]), "n": int(r["n"]),
                    "share_pct": round(100 * r["n"] / tot, 4),
                    "mean_premium": round(float(r["mean_premium"]), 2),
                    "median_premium": round(float(r["median_premium"]), 2),
                    "mean_building_coverage": round(float(r["mean_building_coverage"]), 2),
                    "mean_contents_coverage": round(float(r["mean_contents_coverage"]), 2),
                    "share_with_contents": round(float(r["share_with_contents"]), 6),
                    "mean_building_deductible": round(float(r["mean_building_deductible"]), 2),
                    "mean_contents_deductible": (round(float(r["mean_contents_deductible"]), 2)
                                                 if pd.notna(r["mean_contents_deductible"])
                                                 else None),
                    "top_rate_methods": "; ".join(
                        f"{t.rateMethod}={t.n:,}" for t in top.itertuples()),
                })
    # survival of each occupancy code through the filters
    out = pd.DataFrame(rows)
    piv = out.pivot_table(index=["snapshot_year", "occupancyType"],
                          columns="population", values="n", aggfunc="first")
    piv["filter_survival_rate"] = (piv.get("post-filter", 0)
                                   / piv.get("pre-filter", 1)).round(6)
    piv = piv.reset_index().rename(columns={"pre-filter": "n_pre_filter",
                                            "post-filter": "n_post_filter"})
    piv["population"] = "survival"
    return pd.concat([out, piv], ignore_index=True)


def rating_regime(con) -> pd.DataFrame:
    rows: list[dict] = []
    fields = ["rateMethod", "rolloverTransferCode", "subsidizedRateType",
              "grandfatheringTypeCode", "postFIRMConstructionIndicator"]
    for y in YEARS:
        pred = _M.in_force_predicate(y)
        for f in fields:
            d = con.execute(f"""
                SELECT COALESCE(CAST({f} AS VARCHAR), '<NULL>') AS value,
                       COUNT(*) AS n,
                       COUNT(DISTINCT propertyState) AS n_states
                FROM read_parquet('{analysis_path(y)}') WHERE ({pred})
                GROUP BY 1 ORDER BY 2 DESC""").df()
            tot = int(d["n"].sum())
            for _, r in d.iterrows():
                rows.append({
                    "snapshot_year": y, "field": f, "value": r["value"],
                    "n": int(r["n"]), "share_pct": round(100 * r["n"] / tot, 6),
                    "n_states_present": int(r["n_states"]),
                    "is_missing": r["value"] == "<NULL>",
                })
    out = pd.DataFrame(rows)
    out["interpretation_caveat"] = (
        "These are the values the redacted NFIP extract carries. This audit does "
        "NOT map any of them to a FEMA rating regime or to a rollout date: "
        "OFFICIAL TIMELINE NOT VERIFIED IN THIS AUDIT. No record is described as "
        "having 'switched' rating method — the data are two independent snapshots, "
        "not a policy history.")
    return out


def variables(con) -> pd.DataFrame:
    rows: list[dict] = []
    dedb, dedc = ded_case("buildingDeductibleCode"), ded_case("contentsDeductibleCode")
    exprs = {v: v for v in NUMERIC_VARS}
    exprs["building_deductible_usd"] = dedb
    exprs["contents_deductible_usd_where_held"] = (
        f"CASE WHEN totalContentsInsuranceCoverage > 0 THEN {dedc} END")
    exprs["combined_deductible_usd_SQ2_convention"] = (
        f"{dedb} + CASE WHEN totalContentsInsuranceCoverage > 0 "
        f"THEN COALESCE({dedc}, 0) ELSE 0 END")
    exprs["combined_deductible_usd_STRICT_valid_code"] = (
        f"CASE WHEN {dedb} IS NOT NULL AND (totalContentsInsuranceCoverage IS NULL "
        f"OR totalContentsInsuranceCoverage <= 0 OR {dedc} IS NOT NULL) "
        f"THEN {dedb} + CASE WHEN totalContentsInsuranceCoverage > 0 "
        f"THEN {dedc} ELSE 0 END END")
    exprs["total_coverage"] = ("totalBuildingInsuranceCoverage "
                               "+ COALESCE(totalContentsInsuranceCoverage, 0)")

    for y in YEARS:
        pred = _M.in_force_predicate(y)
        n_all = con.execute(f"SELECT COUNT(*) FROM read_parquet('{analysis_path(y)}') "
                            f"WHERE ({pred})").fetchone()[0]
        for name, expr in exprs.items():
            r = con.execute(f"""
                SELECT COUNT({expr}) AS n_nonnull,
                       SUM(CASE WHEN ({expr}) = 0 THEN 1 ELSE 0 END) AS n_zero,
                       AVG(CAST({expr} AS DOUBLE)) AS mean,
                       MEDIAN(CAST({expr} AS DOUBLE)) AS median,
                       QUANTILE_CONT(CAST({expr} AS DOUBLE), 0.10) AS p10,
                       QUANTILE_CONT(CAST({expr} AS DOUBLE), 0.25) AS p25,
                       QUANTILE_CONT(CAST({expr} AS DOUBLE), 0.75) AS p75,
                       QUANTILE_CONT(CAST({expr} AS DOUBLE), 0.90) AS p90,
                       QUANTILE_CONT(CAST({expr} AS DOUBLE), 0.99) AS p99,
                       MAX(CAST({expr} AS DOUBLE)) AS max
                FROM read_parquet('{analysis_path(y)}') WHERE ({pred})""").df().iloc[0]
            rows.append({
                "snapshot_year": y, "variable": name, "n_records": n_all,
                "n_nonnull": int(r["n_nonnull"]),
                "n_missing": n_all - int(r["n_nonnull"]),
                "share_missing_pct": round(100 * (n_all - int(r["n_nonnull"])) / n_all, 6),
                "n_zero": int(r["n_zero"] or 0),
                **{k: (round(float(r[k]), 4) if pd.notna(r[k]) else None)
                   for k in ("mean", "median", "p10", "p25", "p75", "p90", "p99", "max")},
            })
    return pd.DataFrame(rows)


def deductibles(con) -> pd.DataFrame:
    rows: list[dict] = []
    dedb, dedc = ded_case("buildingDeductibleCode"), ded_case("contentsDeductibleCode")
    for y in YEARS:
        pred = _M.in_force_predicate(y)
        for label, col, usd in (("building", "buildingDeductibleCode", dedb),
                                ("contents", "contentsDeductibleCode", dedc)):
            d = con.execute(f"""
                SELECT COALESCE(CAST({col} AS VARCHAR), '<NULL>') AS code,
                       COUNT(*) AS n, MAX({usd}) AS mapped_usd
                FROM read_parquet('{analysis_path(y)}') WHERE ({pred})
                GROUP BY 1 ORDER BY 1""").df()
            tot = int(d["n"].sum())
            for _, r in d.iterrows():
                mapped = r["mapped_usd"]
                rows.append({
                    "snapshot_year": y, "margin": label, "code": r["code"],
                    "n": int(r["n"]), "share_pct": round(100 * r["n"] / tot, 6),
                    "mapped_usd": (float(mapped) if pd.notna(mapped) else None),
                    "in_canonical_map": (r["code"] in _SQ2.DEDUCTIBLE_MAP),
                    "unmapped_and_analytically_relevant":
                        (r["code"] not in _SQ2.DEDUCTIBLE_MAP and r["code"] != "<NULL>"),
                })
    out = pd.DataFrame(rows)
    out["note"] = (
        "An unmapped, non-NULL code is MATERIAL / REQUIRES AUTHOR REVIEW: it "
        "would silently become a NULL deductible and drop out of the "
        "ratio-of-sums denominator. No code is mapped by analogy anywhere here.")
    return out


def contents(con) -> pd.DataFrame:
    rows: list[dict] = []
    dedc = ded_case("contentsDeductibleCode")
    for y in YEARS:
        pred = _M.in_force_predicate(y)
        r = con.execute(f"""
            SELECT COUNT(*) AS n,
                   SUM(CASE WHEN totalContentsInsuranceCoverage IS NULL THEN 1 ELSE 0 END) AS n_null,
                   SUM(CASE WHEN totalContentsInsuranceCoverage = 0 THEN 1 ELSE 0 END) AS n_zero,
                   SUM(CASE WHEN totalContentsInsuranceCoverage > 0 THEN 1 ELSE 0 END) AS n_positive,
                   SUM(CASE WHEN totalContentsInsuranceCoverage >= 100000 THEN 1 ELSE 0 END) AS n_at_cap,
                   AVG(CASE WHEN totalContentsInsuranceCoverage > 0
                            THEN totalContentsInsuranceCoverage END) AS mean_cond,
                   MEDIAN(CASE WHEN totalContentsInsuranceCoverage > 0
                            THEN totalContentsInsuranceCoverage END) AS median_cond,
                   AVG(CAST(totalContentsInsuranceCoverage AS DOUBLE)
                       / NULLIF(totalBuildingInsuranceCoverage
                                + COALESCE(totalContentsInsuranceCoverage, 0), 0))
                       AS mean_contents_share,
                   SUM(CASE WHEN totalContentsInsuranceCoverage > 0
                            AND ({dedc}) IS NULL THEN 1 ELSE 0 END)
                       AS n_contents_held_but_deductible_unmapped
            FROM read_parquet('{analysis_path(y)}') WHERE ({pred})""").df().iloc[0]
        n = int(r["n"])
        rows.append({
            "snapshot_year": y, "n_policies": n,
            "n_contents_null": int(r["n_null"]), "n_contents_zero": int(r["n_zero"]),
            "n_contents_positive": int(r["n_positive"]),
            "share_with_contents_pct": round(100 * r["n_positive"] / n, 4),
            "n_at_or_above_100k_cap": int(r["n_at_cap"]),
            "mean_contents_coverage_given_held": round(float(r["mean_cond"]), 2),
            "median_contents_coverage_given_held": round(float(r["median_cond"]), 2),
            "mean_contents_share_of_total_coverage": round(float(r["mean_contents_share"]), 6),
            "n_contents_held_but_deductible_unmapped":
                int(r["n_contents_held_but_deductible_unmapped"]),
        })
        # dependence on occupancy and rating method
        for f in ("occupancyType", "rateMethod"):
            d = con.execute(f"""
                SELECT COALESCE(CAST({f} AS VARCHAR), '<NULL>') AS value,
                       COUNT(*) AS n,
                       AVG(CASE WHEN totalContentsInsuranceCoverage > 0 THEN 1.0 ELSE 0.0 END)
                           AS share_with_contents
                FROM read_parquet('{analysis_path(y)}') WHERE ({pred})
                GROUP BY 1 HAVING COUNT(*) > 0 ORDER BY 2 DESC""").df()
            for _, x in d.head(6).iterrows():
                rows.append({"snapshot_year": y, "n_policies": int(x["n"]),
                             "breakdown_field": f, "breakdown_value": x["value"],
                             "share_with_contents_pct": round(
                                 100 * float(x["share_with_contents"]), 4)})
    return pd.DataFrame(rows)


def main() -> None:
    A.ensure_dirs()
    con = duckdb.connect()
    con.execute("SET memory_limit='6GB'")
    con.execute("SET threads=4")

    print("codebook stability ...")
    cb = codebook(con)
    A.write_table(cb, "12_nfip_codebook_stability.csv")
    flagged = cb[~cb.status_2022_vs_later.str.endswith("stable")]
    print("\n  non-stable codes:")
    cols = ["variable", "code", "pre_n_2022", "pre_n_2023", "pre_n_2024",
            "status_2022_vs_later"]
    print(flagged[cols].to_string(index=False) if len(flagged) else "    none")

    print("\noccupancy transition ...")
    A.write_table(occupancy(con), "13_occupancy_type_transition.csv")
    print("rating regime ...")
    A.write_table(rating_regime(con), "14_rating_regime_composition.csv")
    print("policy variables ...")
    A.write_table(variables(con), "15_policy_variable_comparability.csv")
    print("deductibles ...")
    dd = deductibles(con)
    A.write_table(dd, "16_deductible_2022_comparability.csv")
    bad = dd[dd.unmapped_and_analytically_relevant]
    print("  unmapped non-NULL deductible codes:",
          "NONE" if not len(bad) else bad[["snapshot_year", "margin", "code", "n"]]
          .to_string(index=False))
    print("contents ...")
    A.write_table(contents(con), "17_contents_2022_comparability.csv")
    con.close()


if __name__ == "__main__":
    main()
