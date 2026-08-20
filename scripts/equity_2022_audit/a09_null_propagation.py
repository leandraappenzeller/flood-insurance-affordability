"""
A09 — the Stage-03 explore-filter NULL divergence.

WHAT WAS OBSERVED
-----------------
Shadow run B (YEARS = [2022, 2023]) printed an attrition report whose combined
"13-26 explore.py filters" row and whose per-filter 13..26 breakdown DISAGREE:

    13-26  explore.py filters (14 variables)   remaining 8,021,860
    26     stateOwnedIndicator = true          remaining 8,022,027      (+167)

Shadow run A (YEARS = [2023, 2024]) printed no such gap.

WHY THE TWO NUMBERS CAN DIVERGE (from the code, not from a guess)
-----------------------------------------------------------------
The filter that is APPLIED is a SQL conjunction:

    WHERE r.agricultureStructureIndicator = false AND ... AND r.stateOwnedIndicator = false

In SQL, `NULL = false` is NULL, not TRUE, so a record with a NULL in ANY of the
fourteen columns fails the WHERE and is DROPPED.

The per-filter BREAKDOWN printed underneath is computed separately in pandas:

    flags_working = flags_working[~flags_working[flag_col].fillna(False)]

`.fillna(False)` makes a NULL flag "not removed", so the breakdown KEEPS exactly
the records the applied filter drops. The breakdown is explicitly labelled
"reporting only; does not modify df", and it is the SQL that decides the sample
— so the analysis sample is correct in both runs. What differs is whether the
printed report ACCOUNTS for every dropped record.

The two agree whenever no NULL is present, which is why the frozen 2023/2024
pair never exposed it.

THIS SCRIPT
-----------
Measures the NULL structure directly on the raw extract, so the divergence is
attributed to named columns and named years rather than inferred.
"""
from __future__ import annotations

import os
import sys

import duckdb
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A

# The fourteen explore-filter columns, copied from 03_nfip_filters_applied.py's
# WHERE clause in the order it states them.
EXPLORE_COLS = [
    "agricultureStructureIndicator", "condominiumCoverageTypeCode",
    "construction", "houseOfWorshipIndicator", "nonProfitIndicator",
    "numberOfFloorsInInsuredBuilding", "policyTermIndicator",
    "primaryResidenceIndicator", "regularEmergencyProgramIndicator",
    "smallBusinessIndicatorBuilding", "buildingDescriptionCode",
    "rentalPropertyIndicator", "tenantIndicator", "stateOwnedIndicator",
]
# The two columns the WHERE clause explicitly tolerates a NULL in.
NULL_TOLERATED = {"numberOfFloorsInInsuredBuilding", "buildingDescriptionCode"}

PAIRS = {"A_2023_2024": (2023, 2024), "B_2022_2023": (2022, 2023)}


def main() -> None:
    A.ensure_dirs()
    con = duckdb.connect()
    con.execute("SET memory_limit='4GB'")
    con.execute("SET threads=4")
    raw = A.RAW_NFIP.replace("\\", "/")

    rows: list[dict] = []
    for pair, (y0, y1) in PAIRS.items():
        # Stage 00's structural pre-filter, restated here ONLY because this
        # script must reproduce the population stage 00 produced without
        # rebuilding its 9.7 M-row output.
        pre = f"""
            occupancyType IN (1, 11)
            AND NOT (occupancyType = 1 AND numberOfFloorsInInsuredBuilding = 5)
            AND (
                (policyEffectiveDate <= '{y0}-12-31' AND policyTerminationDate >= '{y0}-01-01')
                OR
                (policyEffectiveDate <= '{y1}-12-31' AND policyTerminationDate >= '{y1}-01-01')
            )
        """
        null_terms = ",\n            ".join(
            f"SUM(CASE WHEN {c} IS NULL THEN 1 ELSE 0 END) AS n_null_{c}"
            for c in EXPLORE_COLS)
        strict = [c for c in EXPLORE_COLS if c not in NULL_TOLERATED]
        any_strict_null = " OR ".join(f"{c} IS NULL" for c in strict)

        q = f"""
        SELECT COUNT(*) AS n_stage00,
            {null_terms},
            SUM(CASE WHEN ({any_strict_null}) THEN 1 ELSE 0 END)
                AS n_any_untolerated_null
        FROM read_parquet('{raw}')
        WHERE {pre}
        """
        rec = con.execute(q).df().iloc[0].to_dict()
        for c in EXPLORE_COLS:
            rows.append({
                "pair": pair, "column": c,
                "null_tolerated_by_where_clause": c in NULL_TOLERATED,
                "n_stage00_records": int(rec["n_stage00"]),
                "n_null": int(rec[f"n_null_{c}"]),
                "share_null_pct": round(100 * rec[f"n_null_{c}"] / rec["n_stage00"], 6),
            })
        rows.append({
            "pair": pair, "column": "(ANY untolerated-NULL column)",
            "null_tolerated_by_where_clause": False,
            "n_stage00_records": int(rec["n_stage00"]),
            "n_null": int(rec["n_any_untolerated_null"]),
            "share_null_pct": round(
                100 * rec["n_any_untolerated_null"] / rec["n_stage00"], 6),
        })

    out = pd.DataFrame(rows)
    A.write_table(out, "10b_stage03_explore_filter_null_divergence.csv")

    # --- attribute the NULLs to an effective YEAR, which is what decides
    #     whether this is a 2022 phenomenon or a general one ------------------
    strict = [c for c in EXPLORE_COLS if c not in NULL_TOLERATED]
    any_strict_null = " OR ".join(f"{c} IS NULL" for c in strict)
    q2 = f"""
    SELECT EXTRACT(year FROM policyEffectiveDate) AS effective_year,
           COUNT(*) AS n_records_with_untolerated_null
    FROM read_parquet('{raw}')
    WHERE occupancyType IN (1, 11)
      AND NOT (occupancyType = 1 AND numberOfFloorsInInsuredBuilding = 5)
      AND policyEffectiveDate >= DATE '2019-01-01'
      AND ({any_strict_null})
    GROUP BY 1 ORDER BY 1
    """
    by_year = con.execute(q2).df()
    A.write_table(by_year, "10c_explore_filter_nulls_by_effective_year.csv")
    print("\n  untolerated-NULL records by effective year:")
    print(by_year.to_string(index=False))

    # --- and to a column, for the records that actually carry one ------------
    per_col = []
    for c in strict:
        d = con.execute(f"""
            SELECT EXTRACT(year FROM policyEffectiveDate) AS effective_year,
                   COUNT(*) AS n_null
            FROM read_parquet('{raw}')
            WHERE occupancyType IN (1, 11)
              AND NOT (occupancyType = 1 AND numberOfFloorsInInsuredBuilding = 5)
              AND policyEffectiveDate >= DATE '2019-01-01'
              AND {c} IS NULL
            GROUP BY 1 ORDER BY 1
        """).df()
        if len(d):
            d["column"] = c
            per_col.append(d)
    if per_col:
        pc = pd.concat(per_col, ignore_index=True)[
            ["column", "effective_year", "n_null"]]
        A.write_table(pc, "10d_explore_filter_nulls_by_column_and_year.csv")
        print("\n  by column:")
        print(pc.to_string(index=False))
    else:
        A.not_applicable("10d_explore_filter_nulls_by_column_and_year.csv",
                         "no untolerated NULL found in any explore-filter column "
                         "for effective years 2019 onward")
    con.close()


if __name__ == "__main__":
    main()
