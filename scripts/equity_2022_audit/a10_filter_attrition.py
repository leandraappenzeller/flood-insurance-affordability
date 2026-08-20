"""
A10 — per-year filter attrition (brief sections 14).

Production's 03_nfip_filters_applied.py reports attrition over the WHOLE pair
population, so it cannot say what each filter removes from the 2022 snapshot as
against the 2023 or 2024 one. This script applies the SAME 26 rules — the exact
rules transcribed in 09_filter_definition_registry.csv — to each SNAPSHOT
population separately.

That makes it a re-implementation, which is the thing this audit generally
refuses to do. It is licensed here by a CLOSING CHECK: the final survivor count
of each per-year chain must equal the count of snapshot-in-force records in the
shadow's nfip_sfh_analysis.parquet, which production code produced. If the two
disagree the re-implementation is wrong and the table is not used.

Outputs
  10_filter_attrition_by_year.csv
  11_filter_attrition_comparison.csv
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

_M = core_io.load_sibling("07_acs_nfip_match.py", "_audit_match_a10")

RAW = A.RAW_NFIP.replace("\\", "/")
SHADOW = r"C:\Users\LeandraAppenzeller\AppData\Local\Temp\eq22"
STRUCTURAL = ("occupancyType IN (1, 11) "
              "AND NOT (occupancyType = 1 AND numberOfFloorsInInsuredBuilding = 5)")


def chain(year: int) -> list[tuple[str, str, str]]:
    """(filter_id, description, SQL predicate that RETAINS a record)."""
    lo = year - 1          # = min(YEARS) - 1 when *year* is the pair's baseline
    return [
        ("1", f"policyEffectiveDate < {lo}",
         f"EXTRACT(year FROM policyEffectiveDate) >= {lo}"),
        ("2", "policy duration > 366 days",
         "NOT (policyTerminationDate IS NOT NULL AND "
         "DATE_DIFF('day', policyEffectiveDate, policyTerminationDate) > 366)"),
        ("3", "censusTract missing", "censusTract IS NOT NULL"),
        ("4", "nfipRatedCommunityNumber missing", "nfipRatedCommunityNumber IS NOT NULL"),
        ("5", "policyCost <= 0", "policyCost > 0"),
        ("6", "totalBuildingInsuranceCoverage > $250,000",
         "totalBuildingInsuranceCoverage <= 250000"),
        ("7", "totalContentsInsuranceCoverage > $100,000",
         "totalContentsInsuranceCoverage <= 100000"),
        ("8", "buildingDeductibleCode = 'H'",
         "(buildingDeductibleCode <> 'H' OR buildingDeductibleCode IS NULL)"),
        ("9", "ratedFloodZone null (no fallback)",
         "NOT (ratedFloodZone IS NULL AND floodZoneCurrent IS NULL)"),
        ("10", "subsidizedRateType = 'E'",
         "(subsidizedRateType <> 'E' OR subsidizedRateType IS NULL)"),
        ("11", "rateMethod = 'I'", "(rateMethod <> 'I' OR rateMethod IS NULL)"),
        ("12", "disasterAssistanceCoverageRequiredCode = 3",
         "(disasterAssistanceCoverageRequiredCode <> 3 "
         "OR disasterAssistanceCoverageRequiredCode IS NULL)"),
        ("13", "agricultureStructureIndicator = true",
         "agricultureStructureIndicator = false"),
        ("14", "condominiumCoverageTypeCode != 'N'", "condominiumCoverageTypeCode = 'N'"),
        ("15", "construction = true", "construction = false"),
        ("16", "houseOfWorshipIndicator = true", "houseOfWorshipIndicator = false"),
        ("17", "nonProfitIndicator = true", "nonProfitIndicator = false"),
        ("18", "numberOfFloorsInInsuredBuilding = 5",
         "(numberOfFloorsInInsuredBuilding <> 5 "
         "OR numberOfFloorsInInsuredBuilding IS NULL)"),
        ("19", "policyTermIndicator != 1", "policyTermIndicator = 1"),
        ("20", "primaryResidenceIndicator = false", "primaryResidenceIndicator = true"),
        ("21", "regularEmergencyProgramIndicator != 'R'",
         "regularEmergencyProgramIndicator = 'R'"),
        ("22", "smallBusinessIndicatorBuilding = true",
         "smallBusinessIndicatorBuilding = false"),
        ("23", "buildingDescriptionCode not in (1, 20, 0)",
         "(buildingDescriptionCode IN (1, 20, 0) OR buildingDescriptionCode IS NULL)"),
        ("24", "rentalPropertyIndicator = true", "rentalPropertyIndicator = false"),
        ("25", "tenantIndicator = true", "tenantIndicator = false"),
        ("26", "stateOwnedIndicator = true", "stateOwnedIndicator = false"),
    ]


def main() -> None:
    A.ensure_dirs()
    con = duckdb.connect()
    con.execute("SET memory_limit='6GB'")
    con.execute("SET threads=4")

    rows: list[dict] = []
    finals: dict[int, int] = {}
    for year in (2022, 2023, 2024):
        pred = _M.in_force_predicate(year)
        where = [STRUCTURAL, f"({pred})"]
        n_prev = con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{RAW}') "
            f"WHERE {' AND '.join(where)}").fetchone()[0]
        rows.append({"snapshot_year": year, "filter_id": "0",
                     "description": "structural sample, in force at the snapshot",
                     "n_before": n_prev, "n_removed": 0, "share_removed_pct": 0.0,
                     "n_after": n_prev})
        for fid, desc, keep in chain(year):
            where.append(keep)
            n_after = con.execute(
                f"SELECT COUNT(*) FROM read_parquet('{RAW}') "
                f"WHERE {' AND '.join(where)}").fetchone()[0]
            rows.append({
                "snapshot_year": year, "filter_id": fid, "description": desc,
                "n_before": n_prev, "n_removed": n_prev - n_after,
                "share_removed_pct": round(100 * (n_prev - n_after) / n_prev, 6)
                if n_prev else 0.0,
                "n_after": n_after})
            n_prev = n_after
        finals[year] = n_prev

    att = pd.DataFrame(rows)

    # ---- THE CLOSING CHECK: does the re-implementation land where production did?
    checks = []
    for year, shadow_dir in ((2022, "B"), (2023, "B"), (2023, "A"), (2024, "A")):
        anal = f"{SHADOW}/{shadow_dir}/data/processed/nfip_sfh_analysis.parquet".replace("\\", "/")
        if not os.path.exists(anal):
            continue
        pred = _M.in_force_predicate(year)
        n_prod = con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{anal}') WHERE ({pred})").fetchone()[0]
        checks.append({
            "snapshot_year": year, "shadow_run": shadow_dir,
            "n_from_production_stage_03": n_prod,
            "n_from_this_reimplementation": finals[year],
            "agree": n_prod == finals[year],
            "verdict": "VALIDATED" if n_prod == finals[year] else
                       "DIAGNOSTIC RE-IMPLEMENTATION DISAGREES WITH PRODUCTION — "
                       "the per-year attrition table must not be used"})
    chk = pd.DataFrame(checks)
    att = pd.concat([att, pd.DataFrame([{
        "snapshot_year": r["snapshot_year"], "filter_id": "CHECK",
        "description": f"closing check against production stage 03 (run {r['shadow_run']})",
        "n_before": r["n_from_production_stage_03"], "n_removed": 0,
        "share_removed_pct": 0.0, "n_after": r["n_from_this_reimplementation"]}
        for _, r in chk.iterrows()])], ignore_index=True)
    A.write_table(att, "10_filter_attrition_by_year.csv")

    print("\n  closing check:")
    print(chk.to_string(index=False))

    # ---- 11: the year-on-year comparison ------------------------------
    core = att[att.filter_id.isin([str(i) for i in range(1, 27)])]
    wide = core.pivot_table(index=["filter_id", "description"],
                            columns="snapshot_year",
                            values="share_removed_pct", aggfunc="first")
    wide.columns = [f"share_removed_pct_{c}" for c in wide.columns]
    nrem = core.pivot_table(index=["filter_id", "description"],
                            columns="snapshot_year", values="n_removed", aggfunc="first")
    nrem.columns = [f"n_removed_{c}" for c in nrem.columns]
    comp = wide.join(nrem).reset_index()
    comp["filter_id_int"] = comp["filter_id"].astype(int)
    comp = comp.sort_values("filter_id_int").drop(columns="filter_id_int")

    def classify(r) -> str:
        s22 = r.get("share_removed_pct_2022", 0.0) or 0.0
        s23 = r.get("share_removed_pct_2023", 0.0) or 0.0
        s24 = r.get("share_removed_pct_2024", 0.0) or 0.0
        later = max(s23, s24)
        if s22 == 0 and later == 0:
            return "NO ATTRITION IN ANY YEAR"
        if s22 > 0 and later == 0:
            return ("POTENTIAL DATA ISSUE / ADMINISTRATIVE CODING CHANGE — the "
                    "rule removes records in 2022 and none later")
        if s22 == 0 and later > 0:
            return "EXPECTED TEMPORAL DIFFERENCE — removals appear only later"
        ratio = s22 / later if later else float("inf")
        if ratio > 3 or ratio < 1 / 3:
            return ("ADMINISTRATIVE CODING CHANGE OR DATA ISSUE — 2022 removal "
                    "share differs from the later years by more than 3x; "
                    "UNRESOLVED without a FEMA source")
        return "EXPECTED TEMPORAL DIFFERENCE — same order of magnitude"

    comp["classification"] = comp.apply(classify, axis=1)
    A.write_table(comp, "11_filter_attrition_comparison.csv")
    print("\n  filters flagged for review:")
    flagged = comp[comp.classification.str.startswith(("POTENTIAL", "ADMINISTRATIVE"))]
    cols = [c for c in comp.columns if c.startswith("share_removed_pct")]
    print(flagged[["filter_id", "description"] + cols + ["classification"]]
          .to_string(index=False) if len(flagged) else "    none")
    con.close()


if __name__ == "__main__":
    main()
