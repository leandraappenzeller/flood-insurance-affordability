"""
A06 — Stage-00 prefilter audit, raw-vs-Stage-00 snapshot completeness,
      the 2021-effective recovery check, and the 2022 snapshot passport.

The snapshot rule is NEVER re-typed here: it is obtained by calling
07_acs_nfip_match.in_force_predicate(year), the project's single definition.
Stage 00's calendar-overlap window IS re-typed, because this script's whole
subject is the relationship between the two and it cannot compare a condition
it will not state.

Outputs
  05_stage00_2022_2023_prefilter_audit.csv
  06_snapshot_completeness_raw_vs_stage00.csv
  08_2021_effective_policy_recovery.csv
  18_snapshot_count_validation.csv
  19_nfip_2022_snapshot_passport.csv
"""
from __future__ import annotations

import os
import sys

import duckdb
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A

sys.path.insert(0, os.path.join(A.REPO_ROOT, "src"))
sys.path.insert(0, A.REPO_ROOT)
import core_io

_M = core_io.load_sibling("07_acs_nfip_match.py", "_audit_match_a06")

SHADOW = r"C:\Users\LeandraAppenzeller\AppData\Local\Temp\eq22"
RAW = A.RAW_NFIP.replace("\\", "/")
TERRITORY = ("60", "66", "69", "72", "78")

# Stage 00's STRUCTURAL sample definition, restated (see module docstring).
STRUCTURAL = ("occupancyType IN (1, 11) "
              "AND NOT (occupancyType = 1 AND numberOfFloorsInInsuredBuilding = 5)")


def window(y0: int, y1: int) -> str:
    """Stage 00's calendar-overlap pre-filter for the pair (y0, y1)."""
    return (f"((policyEffectiveDate <= '{y0}-12-31' AND policyTerminationDate >= '{y0}-01-01')"
            f" OR (policyEffectiveDate <= '{y1}-12-31' AND policyTerminationDate >= '{y1}-01-01'))")


def q1(con, sql: str):
    return con.execute(sql).fetchone()


def main() -> None:
    A.ensure_dirs()
    con = duckdb.connect()
    con.execute("SET memory_limit='6GB'")
    con.execute("SET threads=4")

    prim_B = f"{SHADOW}/B/data/processed/nfip_sfh_primary.parquet".replace("\\", "/")
    anal_B = f"{SHADOW}/B/data/processed/nfip_sfh_analysis.parquet".replace("\\", "/")
    anal_A = f"{SHADOW}/A/data/processed/nfip_sfh_analysis.parquet".replace("\\", "/")

    # ================= 05  Stage-00 prefilter audit =====================
    rows = []
    for pair, (y0, y1) in {"A_2023_2024": (2023, 2024), "B_2022_2023": (2022, 2023)}.items():
        n_raw = q1(con, f"SELECT COUNT(*) FROM read_parquet('{RAW}')")[0]
        n_occ = q1(con, f"SELECT COUNT(*) FROM read_parquet('{RAW}') "
                        f"WHERE occupancyType IN (1, 11)")[0]
        n_struct = q1(con, f"SELECT COUNT(*) FROM read_parquet('{RAW}') "
                           f"WHERE {STRUCTURAL}")[0]
        n_final = q1(con, f"SELECT COUNT(*) FROM read_parquet('{RAW}') "
                          f"WHERE {STRUCTURAL} AND {window(y0, y1)}")[0]
        rows += [
            {"pair": pair, "step": "0 raw records", "n": n_raw, "removed": 0,
             "note": "FimaNfipPoliciesV2.parquet, whole file"},
            {"pair": pair, "step": "1 occupancyType IN (1, 11)", "n": n_occ,
             "removed": n_raw - n_occ, "note": "structural pre-filter 1"},
            {"pair": pair, "step": "2 legacy mobile-home exclusion", "n": n_struct,
             "removed": n_occ - n_struct,
             "note": "NOT (occupancyType = 1 AND floors = 5)"},
            {"pair": pair, "step": f"3 calendar-overlap window {y0}/{y1}", "n": n_final,
             "removed": n_struct - n_final,
             "note": "built from min(YEARS) and max(YEARS) ONLY; this is a "
                     "LOAD-time window, NOT the counting unit"},
        ]
    stage00 = pd.DataFrame(rows)
    # the shadow's own outputs must equal the re-derived counts
    for pair, path in (("A_2023_2024", f"{SHADOW}/A/data/processed/nfip_sfh_primary.parquet"),
                       ("B_2022_2023", prim_B)):
        n = q1(con, f"SELECT COUNT(*) FROM read_parquet('{path}')".replace("\\", "/"))[0]
        derived = int(stage00[(stage00.pair == pair)
                              & stage00.step.str.startswith("3")]["n"].iloc[0])
        stage00 = pd.concat([stage00, pd.DataFrame([{
            "pair": pair, "step": "4 shadow stage-00 output row count", "n": n,
            "removed": 0,
            "note": ("MATCHES the re-derived count" if n == derived
                     else f"DISAGREES with the re-derived count {derived:,}")}])],
            ignore_index=True)
    A.write_table(stage00, "05_stage00_2022_2023_prefilter_audit.csv")

    # ================= 06  raw vs Stage-00 completeness =================
    comp = []
    for snap_year, pair, prim in ((2022, "B_2022_2023", prim_B),
                                  (2023, "B_2022_2023", prim_B),
                                  (2023, "A_2023_2024",
                                   f"{SHADOW}/A/data/processed/nfip_sfh_primary.parquet"),
                                  (2024, "A_2023_2024",
                                   f"{SHADOW}/A/data/processed/nfip_sfh_primary.parquet")):
        prim = prim.replace("\\", "/")
        pred = _M.in_force_predicate(snap_year)
        # PATH A: raw -> structural sample -> canonical snapshot predicate
        n_a = q1(con, f"SELECT COUNT(*) FROM read_parquet('{RAW}') "
                      f"WHERE {STRUCTURAL} AND ({pred})")[0]
        # PATH B: raw -> stage 00 output -> same canonical predicate
        n_b = q1(con, f"SELECT COUNT(*) FROM read_parquet('{prim}') WHERE ({pred})")[0]
        # the set difference, which is what actually settles completeness
        n_missing = q1(con, f"""
            SELECT COUNT(*) FROM (
                SELECT id FROM read_parquet('{RAW}')
                WHERE {STRUCTURAL} AND ({pred})
                EXCEPT
                SELECT id FROM read_parquet('{prim}') WHERE ({pred})
            )""")[0]
        comp.append({
            "snapshot_date": f"{snap_year}-12-31", "stage00_pair": pair,
            "path_A_raw_then_snapshot": n_a,
            "path_B_stage00_then_snapshot": n_b,
            "n_missing_from_stage00": n_missing,
            "complete": n_missing == 0,
            "verdict": ("COMPLETE — stage 00 is a superset of the snapshot candidates"
                        if n_missing == 0 else
                        "BLOCKER — stage 00 loses snapshot-eligible records"),
            "why_a_superset_is_expected": (
                "the snapshot requires termination > Y-12-31, which implies the "
                "window's termination >= Y-01-01; the window is therefore weaker "
                "by construction. This row TESTS that rather than asserting it."),
        })
    A.write_table(pd.DataFrame(comp), "06_snapshot_completeness_raw_vs_stage00.csv")

    # ================= 08  2021-effective recovery ======================
    rec = []
    for snap_year, anal, pair in ((2022, anal_B, "B_2022_2023"),
                                  (2023, anal_B, "B_2022_2023"),
                                  (2023, anal_A, "A_2023_2024"),
                                  (2024, anal_A, "A_2023_2024")):
        anal = anal.replace("\\", "/")
        pred = _M.in_force_predicate(snap_year)
        d = con.execute(f"""
            SELECT EXTRACT(year FROM policyEffectiveDate) AS effective_year,
                   COUNT(*) AS n_policies,
                   AVG(DATE_DIFF('day', policyEffectiveDate, policyTerminationDate))
                       AS mean_duration_days,
                   MIN(DATE_DIFF('day', policyEffectiveDate, policyTerminationDate))
                       AS min_duration_days,
                   MAX(DATE_DIFF('day', policyEffectiveDate, policyTerminationDate))
                       AS max_duration_days
            FROM read_parquet('{anal}') WHERE ({pred})
            GROUP BY 1 ORDER BY 1
        """).df()
        total = int(d["n_policies"].sum())
        d["snapshot_date"] = f"{snap_year}-12-31"
        d["stage00_pair"] = pair
        d["share_pct"] = (100 * d["n_policies"] / total).round(4)
        d["is_prior_calendar_year"] = d["effective_year"] == snap_year - 1
        rec.append(d)
    recdf = pd.concat(rec, ignore_index=True)[
        ["snapshot_date", "stage00_pair", "effective_year", "n_policies", "share_pct",
         "is_prior_calendar_year", "mean_duration_days", "min_duration_days",
         "max_duration_days"]]
    recdf["note"] = (
        "policyTermIndicator = 1 (annual terms) is filter 19, so a policy in "
        "force at 31 December must have started in that year or the one before. "
        "The prior-year rows are the ones filter 1's min(YEARS) - 1 bound has "
        "to admit.")
    A.write_table(recdf, "08_2021_effective_policy_recovery.csv")

    # ================= 18/19  counts and the passport ===================
    passport = []
    for snap_year, prim, anal, pair in (
            (2022, prim_B, anal_B, "B_2022_2023"),
            (2023, prim_B, anal_B, "B_2022_2023"),
            (2023, f"{SHADOW}/A/data/processed/nfip_sfh_primary.parquet", anal_A, "A_2023_2024"),
            (2024, f"{SHADOW}/A/data/processed/nfip_sfh_primary.parquet", anal_A, "A_2023_2024")):
        prim, anal = prim.replace("\\", "/"), anal.replace("\\", "/")
        pred = _M.in_force_predicate(snap_year)
        n_raw_cand = q1(con, f"SELECT COUNT(*) FROM read_parquet('{RAW}') "
                             f"WHERE {STRUCTURAL} AND ({pred})")[0]
        n_prim = q1(con, f"SELECT COUNT(*) FROM read_parquet('{prim}')")[0]
        n_prim_snap = q1(con, f"SELECT COUNT(*) FROM read_parquet('{prim}') WHERE ({pred})")[0]
        n_anal = q1(con, f"SELECT COUNT(*) FROM read_parquet('{anal}')")[0]
        r = q1(con, f"""
            SELECT COUNT(*), COUNT(DISTINCT id), COUNT(DISTINCT censusTract),
                   COUNT(DISTINCT substr(censusTract, 1, 5)),
                   COUNT(DISTINCT propertyState)
            FROM read_parquet('{anal}') WHERE ({pred})""")
        r51 = q1(con, f"""
            SELECT COUNT(*), COUNT(DISTINCT censusTract),
                   COUNT(DISTINCT substr(censusTract, 1, 5)),
                   COUNT(DISTINCT substr(censusTract, 1, 2))
            FROM read_parquet('{anal}')
            WHERE ({pred}) AND substr(censusTract, 1, 2) NOT IN {TERRITORY}""")
        passport += [
            {"snapshot_date": f"{snap_year}-12-31", "stage00_pair": pair,
             "step": "A raw structural snapshot candidates", "value": n_raw_cand,
             "unit": "records"},
            {"snapshot_date": f"{snap_year}-12-31", "stage00_pair": pair,
             "step": "B after stage 00 (all pair years)", "value": n_prim, "unit": "records"},
            {"snapshot_date": f"{snap_year}-12-31", "stage00_pair": pair,
             "step": "C stage 00 records in force at the snapshot", "value": n_prim_snap,
             "unit": "records"},
            {"snapshot_date": f"{snap_year}-12-31", "stage00_pair": pair,
             "step": "D after the 26 quality/structural filters (all pair years)",
             "value": n_anal, "unit": "records"},
            {"snapshot_date": f"{snap_year}-12-31", "stage00_pair": pair,
             "step": "E in force at the snapshot, post-filter", "value": r[0],
             "unit": "records"},
            {"snapshot_date": f"{snap_year}-12-31", "stage00_pair": pair,
             "step": "F unique record ids at E", "value": r[1], "unit": "ids"},
            {"snapshot_date": f"{snap_year}-12-31", "stage00_pair": pair,
             "step": "G distinct census tracts at E", "value": r[2], "unit": "tracts"},
            {"snapshot_date": f"{snap_year}-12-31", "stage00_pair": pair,
             "step": "H distinct counties at E", "value": r[3], "unit": "counties"},
            {"snapshot_date": f"{snap_year}-12-31", "stage00_pair": pair,
             "step": "I distinct property states at E", "value": r[4], "unit": "states"},
            {"snapshot_date": f"{snap_year}-12-31", "stage00_pair": pair,
             "step": "J FINAL thesis snapshot: 50 states + DC only",
             "value": r51[0], "unit": "policies in force"},
            {"snapshot_date": f"{snap_year}-12-31", "stage00_pair": pair,
             "step": "K tracts at J", "value": r51[1], "unit": "tracts"},
            {"snapshot_date": f"{snap_year}-12-31", "stage00_pair": pair,
             "step": "L counties at J", "value": r51[2], "unit": "counties"},
            {"snapshot_date": f"{snap_year}-12-31", "stage00_pair": pair,
             "step": "M state FIPS at J", "value": r51[3], "unit": "state FIPS"},
        ]
    pp = pd.DataFrame(passport)
    pp["counting_unit"] = "snapshot"
    A.write_table(pp, "19_nfip_2022_snapshot_passport.csv")

    # 18 — counting-unit sanity check against the frozen long-run series
    lr = os.path.join(A.REPO_ROOT, "output", "tables", "pipeline", "nfip_long_run")
    val_rows = []
    lr_file = None
    if os.path.isdir(lr):
        for f in sorted(os.listdir(lr)):
            if f.endswith(".csv") and "polic" in f.lower():
                lr_file = os.path.join(lr, f)
                break
    for snap_year in (2022, 2023, 2024):
        thesis = int(pp[(pp.snapshot_date == f"{snap_year}-12-31")
                        & pp.step.str.startswith("J")]["value"].iloc[0])
        val_rows.append({
            "snapshot_date": f"{snap_year}-12-31",
            "measure": "filtered thesis owner-occupied SFH policies in force",
            "value": thesis,
            "source": "shadow stage 03 + canonical snapshot predicate, 50 states + DC",
            "comparable_to_national_unrestricted": "NO — different population by design",
        })
    if lr_file:
        try:
            d = pd.read_csv(lr_file)
            val_rows.append({"snapshot_date": "(see file)",
                             "measure": "national unrestricted NFIP policies in force",
                             "value": "see " + os.path.relpath(lr_file, A.REPO_ROOT),
                             "source": "15_nfip_long_run_policy_count.py (frozen)",
                             "comparable_to_national_unrestricted":
                                 "this IS the unrestricted series; columns: "
                                 + ", ".join(map(str, d.columns[:8]))})
        except Exception as exc:  # noqa: BLE001
            val_rows.append({"snapshot_date": "", "measure": "long-run benchmark read",
                             "value": f"FAILED: {exc}", "source": lr_file,
                             "comparable_to_national_unrestricted": ""})
    else:
        val_rows.append({"snapshot_date": "", "measure":
                         "national unrestricted NFIP policies in force",
                         "value": "NOT ESTABLISHED — no frozen long-run policy-count "
                                  "table found under output/tables/pipeline/nfip_long_run",
                         "source": "", "comparable_to_national_unrestricted": ""})
    A.write_table(pd.DataFrame(val_rows), "18_snapshot_count_validation.csv")

    print("\n  final thesis snapshot counts (50 states + DC):")
    print(pp[pp.step.str.startswith("J")][
        ["snapshot_date", "stage00_pair", "value"]].to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
