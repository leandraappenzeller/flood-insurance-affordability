"""
03b_COUNTING_UNIT_DIAGNOSTIC.PY — what does one row of nfip_sfh_analysis mean?
============================================================================
PURPOSE
-------
Measure, rather than assume, what `n_policies` counts.

07_ACSNFIPMatch.py aggregates with

    COUNT(*) WHERE policyEffectiveDate  <= 'Y-12-31'
               AND policyTerminationDate >= 'Y-01-01'

i.e. every record whose term OVERLAPS calendar year Y. With annual terms
(Filter 19: policyTermIndicator = 1) a continuously insured household
contributes TWO records to year Y: the term begun in Y-1 and the term begun
in Y. The boundary is inclusive, so even a 1 January anniversary produces two.

Three mechanisms can inflate the count, and they need different fixes:

  M1  renewal overlap            -> expected ratio window/snapshot ~ 2.0
  M2  cancel/rewrite records     -> codes 03, 22, 24, 25 and duplicate
                                    codes 04, 17, 26 create a second record
                                    for the SAME coverage period
  M3  cancelled term not closed  -> if policyTerminationDate keeps the
                                    scheduled end date, a policy cancelled
                                    after two months counts as in force for
                                    the whole year

This script decides which of the three are present and how large they are. It
answers three questions:

  A  How many records satisfy the annual window, versus a point-in-time
     snapshot on 30 June, 31 August (the CBO snapshot date) and 31 December?
  B  Do cancelled records keep their scheduled termination date, and how many
     records carry a cancel/rewrite or duplicate reason code?
  C  How much does the choice move the quantities SQ1 actually reports:
     the tract count surviving the minimum-policy floor, and the tract-level
     median premium?
  D  How many records the snapshot itself counts as in force although they
     were already cancelled on the snapshot date (M3 inside the snapshot).
     These "phantom" records are the reason a snapshot is not automatically
     clean: it inherits M3 whenever the termination date was never closed.

READ-ONLY. This script writes nothing into data/, produces no analysis
sample, and states no verdict on any hypothesis. It is a measurement of the
input data, and its numbers belong in the methods appendix.

INPUT
-----
  data/processed/nfip_sfh_analysis.parquet      (03_nfip_filters_applied.py)

OUTPUT
------
  output/tables/diagnostics/03b_counting_unit_A_window_vs_snapshot.csv
  output/tables/diagnostics/03b_counting_unit_B_cancellation.csv
  output/tables/diagnostics/03b_counting_unit_C_consequence.csv
  output/tables/diagnostics/03b_counting_unit_D_phantom_snapshot.csv
  output/tables/diagnostics/03b_counting_unit_schema.csv

RUN
---
  python src/03b_counting_unit_diagnostic.py
"""

import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config import YEARS, PROCESSED_DATA_DIR, MIN_POLICIES_PER_TRACT

import duckdb
import pandas as pd

# =============================================================
# CONSTANTS
# =============================================================
NFIP_FILENAME = "nfip_sfh_analysis.parquet"
OUT_DIR = os.path.join("output", "tables", "diagnostics")

# Point-in-time dates evaluated for every analysis year. 31 August is included
# because CBO (2017) measured its premium distribution on policies in effect on
# 31 August 2016; the other two bracket the year.
SNAPSHOT_MONTH_DAYS: tuple[str, ...] = ("06-30", "08-31", "12-31")

# Policy floors evaluated in part C. 10 is this project's current floor;
# 25 is CBO's own floor (CBO 2017, Box 3); 50 is 25 doubled, i.e. the floor
# that would be needed to reproduce CBO's tract set IF the window count is
# inflated by a factor of two.
FLOORS: tuple[int, ...] = (10, 25, 50)

# FEMA cancellationVoidanceReasonCode groups (02_nfip_quality_check.py).
# Cancel/rewrite codes describe a record that was replaced by another record
# covering the same period; duplicate codes describe an acknowledged double
# count. Non-payment is listed SEPARATELY because it is an affordability
# outcome, not a data defect, and must never be filtered away silently.
CODES_CANCEL_REWRITE: tuple[str, ...] = ("03", "22", "24", "25")
CODES_DUPLICATE: tuple[str, ...] = ("04", "17", "26")
CODE_NON_PAYMENT: str = "05"

WINDOW_SQL = ("policyEffectiveDate <= DATE '{y}-12-31' "
              "AND policyTerminationDate >= DATE '{y}-01-01'")
SNAPSHOT_SQL = ("policyEffectiveDate <= DATE '{d}' "
                "AND policyTerminationDate > DATE '{d}'")


# =============================================================
# HELPERS
# =============================================================

def connect() -> duckdb.DuckDBPyConnection:
    """Same DuckDB settings as the rest of the pipeline."""
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    return con


def describe_schema(con: duckdb.DuckDBPyConnection, path: str) -> pd.DataFrame:
    """Record the column names and types actually present.

    The cancellation columns are loaded by 00_nfip_data_load.py and carried
    through 03 by SELECT *, but that is an inference from source code, not a
    fact about this file. Part B is skipped rather than guessed if they are
    absent.
    """
    return con.execute(f"DESCRIBE SELECT * FROM read_parquet('{path}')").df()


def scalar(con: duckdb.DuckDBPyConnection, sql: str) -> float:
    return float(con.execute(sql).fetchone()[0])


# =============================================================
# A — WINDOW VERSUS SNAPSHOT
# =============================================================

def part_a_window_vs_snapshot(
    con: duckdb.DuckDBPyConnection,
    path: str,
) -> pd.DataFrame:
    """
    The decisive count. If window/snapshot is close to 2.0 the annual window
    counts policy TERMS, not policies, and `n_policies` is not a count of
    insured households.

    Also reports the term-length distribution, because the two-generation
    argument rests on terms being annual. If a large share of records carry
    short terms the inflation factor is not 2.0 and has to be measured rather
    than reasoned about.
    """
    rows: list[dict[str, object]] = []
    for year in YEARS:
        window = WINDOW_SQL.format(y=year)
        n_window = scalar(con, f"""
            SELECT COUNT(*) FROM read_parquet('{path}') WHERE {window}
        """)
        for md in SNAPSHOT_MONTH_DAYS:
            date = f"{year}-{md}"
            snap = SNAPSHOT_SQL.format(d=date)
            r = con.execute(f"""
                SELECT COUNT(*)                                  AS n_snapshot,
                       COUNT(DISTINCT censusTract)               AS n_tracts,
                       median(policyCost)                        AS median_premium,
                       avg(policyCost)                           AS mean_premium,
                       avg(CASE WHEN rateMethod = 'RatingEngine'
                                THEN 1.0 ELSE 0.0 END)           AS share_rr2,
                       median(datediff('day', policyEffectiveDate,
                                              policyTerminationDate))
                                                                 AS median_term_days,
                       avg(CASE WHEN datediff('day', policyEffectiveDate,
                                                     policyTerminationDate) < 300
                                THEN 1.0 ELSE 0.0 END)           AS share_term_lt_300d
                FROM read_parquet('{path}') WHERE {snap}
            """).df().iloc[0]
            rows.append({
                "year": year,
                "snapshot_date": date,
                "n_records_annual_window": int(n_window),
                "n_records_snapshot": int(r["n_snapshot"]),
                "ratio_window_over_snapshot": n_window / float(r["n_snapshot"]),
                "n_tracts_snapshot": int(r["n_tracts"]),
                "median_premium_snapshot": float(r["median_premium"]),
                "mean_premium_snapshot": float(r["mean_premium"]),
                "share_rr2_snapshot": float(r["share_rr2"]),
                "median_term_days_snapshot": float(r["median_term_days"]),
                "share_term_shorter_than_300d": float(r["share_term_lt_300d"]),
                "interpretation": (
                    "ratio near 2.0 => the annual window counts policy terms, "
                    "not policies; ratio well above 2.0 => additional "
                    "duplication beyond renewal overlap"),
            })
    return pd.DataFrame(rows)


# =============================================================
# B — CANCELLATION HANDLING
# =============================================================

def part_b_cancellation(
    con: duckdb.DuckDBPyConnection,
    path: str,
    columns: set[str],
) -> pd.DataFrame:
    """
    Two separate questions, deliberately not merged:

      (i)  Is the scheduled termination date left in place when a policy is
           cancelled? If yes, the annual window treats a policy cancelled in
           February as in force all year (M3).
      (ii) How many records carry a cancel/rewrite or an acknowledged
           duplicate reason code (M2)?

    Non-payment cancellations are counted and reported separately. They are an
    affordability outcome and a candidate SQ2 signal, so they must not be
    folded into a data-quality total.
    """
    needed = {"cancellationDateOfFloodPolicy", "cancellationVoidanceReasonCode"}
    missing = needed - columns
    if missing:
        return pd.DataFrame([{
            "status": "SKIPPED",
            "reason": f"column(s) absent from {NFIP_FILENAME}: {sorted(missing)}",
            "consequence": ("M2 and M3 cannot be quantified from this file; "
                            "re-export 03 carrying the cancellation columns"),
        }])

    def code_list(codes: tuple[str, ...]) -> str:
        return ", ".join(f"'{c}'" for c in codes)

    rows: list[dict[str, object]] = []
    for year in YEARS:
        window = WINDOW_SQL.format(y=year)
        r = con.execute(f"""
            SELECT
              COUNT(*)                                            AS n_records_window,
              COUNT(*) FILTER (
                  WHERE cancellationDateOfFloodPolicy IS NOT NULL) AS n_cancelled,
              COUNT(*) FILTER (
                  WHERE cancellationDateOfFloodPolicy IS NOT NULL
                    AND cancellationDateOfFloodPolicy
                        < policyTerminationDate)                   AS n_termination_not_updated,
              COUNT(*) FILTER (
                  WHERE cancellationVoidanceReasonCode
                        IN ({code_list(CODES_CANCEL_REWRITE)}))     AS n_cancel_rewrite,
              COUNT(*) FILTER (
                  WHERE cancellationVoidanceReasonCode
                        IN ({code_list(CODES_DUPLICATE)}))          AS n_explicit_duplicate,
              COUNT(*) FILTER (
                  WHERE cancellationVoidanceReasonCode
                        = '{CODE_NON_PAYMENT}')                     AS n_non_payment,
              median(policyCost) FILTER (
                  WHERE cancellationDateOfFloodPolicy IS NOT NULL) AS median_premium_cancelled,
              median(policyCost) FILTER (
                  WHERE cancellationDateOfFloodPolicy IS NULL)     AS median_premium_not_cancelled
            FROM read_parquet('{path}') WHERE {window}
        """).df().iloc[0]

        n = float(r["n_records_window"])
        rows.append({
            "year": year,
            "n_records_annual_window": int(n),
            "n_cancelled": int(r["n_cancelled"]),
            "share_cancelled": float(r["n_cancelled"]) / n,
            "n_termination_not_updated": int(r["n_termination_not_updated"]),
            "share_of_cancelled_not_closed": (
                float(r["n_termination_not_updated"]) / float(r["n_cancelled"])
                if float(r["n_cancelled"]) else float("nan")),
            "n_cancel_rewrite": int(r["n_cancel_rewrite"]),
            "n_explicit_duplicate": int(r["n_explicit_duplicate"]),
            "n_non_payment": int(r["n_non_payment"]),
            "median_premium_cancelled": float(r["median_premium_cancelled"]),
            "median_premium_not_cancelled": float(r["median_premium_not_cancelled"]),
            "note": ("non-payment cancellations are an affordability OUTCOME, "
                     "not a data defect; they are counted separately and must "
                     "not be filtered away"),
        })
    return pd.DataFrame(rows)


# =============================================================
# C — CONSEQUENCE FOR WHAT SQ1 REPORTS
# =============================================================

def part_c_consequence(
    con: duckdb.DuckDBPyConnection,
    path: str,
) -> pd.DataFrame:
    """
    Whether the counting unit MATTERS, expressed in the two quantities SQ1
    actually depends on: how many tracts survive the minimum-policy floor, and
    what the tract-level median premium is.

    The premium comparison is paired at tract level (tracts present under both
    definitions), so it isolates the definition and not the tract composition.
    Income is deliberately not joined here: this file measures the NFIP input
    only, and mixing in ACS would make it an analysis rather than a diagnostic.
    """
    rows: list[dict[str, object]] = []
    for year in YEARS:
        window = WINDOW_SQL.format(y=year)
        snap = SNAPSHOT_SQL.format(d=f"{year}-12-31")

        con.execute(f"""
            CREATE OR REPLACE TEMP VIEW tract_window AS
                SELECT censusTract AS tract, COUNT(*) AS n,
                       median(policyCost) AS med
                FROM read_parquet('{path}') WHERE {window} GROUP BY 1;
            CREATE OR REPLACE TEMP VIEW tract_snapshot AS
                SELECT censusTract AS tract, COUNT(*) AS n,
                       median(policyCost) AS med
                FROM read_parquet('{path}') WHERE {snap} GROUP BY 1;
        """)

        for floor in FLOORS:
            r = con.execute(f"""
                WITH w AS (SELECT * FROM tract_window   WHERE n >= {floor}),
                     s AS (SELECT * FROM tract_snapshot WHERE n >= {floor}),
                     paired AS (SELECT w.tract, w.med AS med_w, s.med AS med_s
                                FROM w JOIN s USING (tract))
                SELECT (SELECT COUNT(*) FROM w)                    AS n_tracts_window,
                       (SELECT COUNT(*) FROM s)                    AS n_tracts_snapshot,
                       (SELECT COUNT(*) FROM paired)               AS n_tracts_paired,
                       (SELECT median(med_w) FROM paired)          AS ew_median_premium_window,
                       (SELECT median(med_s) FROM paired)          AS ew_median_premium_snapshot,
                       (SELECT median(med_s - med_w) FROM paired)  AS median_paired_difference,
                       (SELECT avg(CASE WHEN med_s > med_w THEN 1.0 ELSE 0.0 END)
                        FROM paired)                               AS share_tracts_higher_snapshot
            """).df().iloc[0]

            ew_w = float(r["ew_median_premium_window"])
            ew_s = float(r["ew_median_premium_snapshot"])
            rows.append({
                "year": year,
                "policy_floor": floor,
                "is_project_floor": floor == MIN_POLICIES_PER_TRACT,
                "n_tracts_annual_window": int(r["n_tracts_window"]),
                "n_tracts_snapshot_1231": int(r["n_tracts_snapshot"]),
                "n_tracts_paired": int(r["n_tracts_paired"]),
                "ew_median_of_tract_medians_window": ew_w,
                "ew_median_of_tract_medians_snapshot": ew_s,
                "relative_difference_percent": (
                    100.0 * (ew_s - ew_w) / ew_w if ew_w else float("nan")),
                "median_paired_tract_difference_usd": float(r["median_paired_difference"]),
                "share_tracts_with_higher_snapshot_median": float(
                    r["share_tracts_higher_snapshot"]),
                "reading": ("the annual window mixes two rate generations, so a "
                            "positive difference means the snapshot reflects "
                            "current tariffs and the window is dragged down by "
                            "the older generation"),
            })
    return pd.DataFrame(rows)


# =============================================================
# D — PHANTOM IN-FORCE RECORDS INSIDE THE SNAPSHOT
# =============================================================

def part_d_phantom_snapshot(
    con: duckdb.DuckDBPyConnection,
    path: str,
    columns: set[str],
) -> pd.DataFrame:
    """
    Part A shows the snapshot is roughly half the window. This part asks
    whether the snapshot is itself clean.

    A record enters the snapshot on date d because its scheduled term brackets
    d (effective <= d < termination). If the policy was cancelled on or before
    d and the termination date was never closed (M3), that record is counted as
    in force on a date when no coverage existed. Those are the phantom records:

        n_snapshot_raw   = records the snapshot counts as written
        n_phantom        = of those, cancelled on or before the snapshot date
        n_snapshot_clean = raw minus phantom, i.e. the snapshot after also
                           requiring that no cancellation had taken effect

    Parametrised over YEARS x SNAPSHOT_MONTH_DAYS so the 31 December count is
    one row among several rather than a hard-coded date; the 31 August rows are
    the ones comparable to CBO (2017).
    """
    if "cancellationDateOfFloodPolicy" not in columns:
        return pd.DataFrame([{
            "status": "SKIPPED",
            "reason": ("column absent from "
                       f"{NFIP_FILENAME}: cancellationDateOfFloodPolicy"),
            "consequence": ("phantom in-force records cannot be quantified "
                            "from this file; re-export 03 carrying the "
                            "cancellation columns"),
        }])

    rows: list[dict[str, object]] = []
    for year in YEARS:
        for md in SNAPSHOT_MONTH_DAYS:
            date = f"{year}-{md}"
            snap = SNAPSHOT_SQL.format(d=date)
            r = con.execute(f"""
                SELECT
                  COUNT(*)                                        AS n_snapshot_raw,
                  COUNT(*) FILTER (
                      WHERE cancellationDateOfFloodPolicy IS NOT NULL
                        AND cancellationDateOfFloodPolicy
                            <= DATE '{date}')                     AS n_phantom,
                  COUNT(*) FILTER (
                      WHERE cancellationDateOfFloodPolicy IS NULL
                         OR cancellationDateOfFloodPolicy
                            > DATE '{date}')                      AS n_snapshot_clean,
                  median(policyCost) FILTER (
                      WHERE cancellationDateOfFloodPolicy IS NULL
                         OR cancellationDateOfFloodPolicy
                            > DATE '{date}')                      AS median_premium_clean,
                  median(policyCost)                              AS median_premium_raw
                FROM read_parquet('{path}') WHERE {snap}
            """).df().iloc[0]

            raw = float(r["n_snapshot_raw"])
            med_raw = float(r["median_premium_raw"])
            med_clean = float(r["median_premium_clean"])
            rows.append({
                "year": year,
                "snapshot_date": date,
                "n_snapshot_raw": int(r["n_snapshot_raw"]),
                "n_phantom": int(r["n_phantom"]),
                "share_phantom": float(r["n_phantom"]) / raw if raw else float("nan"),
                "n_snapshot_clean": int(r["n_snapshot_clean"]),
                "median_premium_snapshot_raw": med_raw,
                "median_premium_snapshot_clean": med_clean,
                "relative_difference_percent": (
                    100.0 * (med_clean - med_raw) / med_raw
                    if med_raw else float("nan")),
                "interpretation": (
                    "phantom = cancelled on or before the snapshot date yet "
                    "still spanning it, i.e. M3 surviving inside the snapshot; "
                    "a small share means the snapshot needs no cancellation "
                    "filter, a large share means it does"),
            })
    return pd.DataFrame(rows)


# =============================================================
# REPORTING
# =============================================================

def report(df_a: pd.DataFrame, df_b: pd.DataFrame, df_c: pd.DataFrame,
           df_d: pd.DataFrame) -> None:
    print("=" * 74)
    print("03b - COUNTING UNIT DIAGNOSTIC (read-only)")
    print("=" * 74)

    print("\nA. Annual window versus point-in-time snapshot")
    print(f"\n  {'Year':<6}{'Snapshot':<12}{'Window':>12}{'Snapshot':>12}"
          f"{'Ratio':>8}{'Tracts':>9}{'Med prem':>10}{'RR2.0':>8}")
    for _, r in df_a.iterrows():
        print(f"  {int(r['year']):<6}{str(r['snapshot_date']):<12}"
              f"{int(r['n_records_annual_window']):>12,}"
              f"{int(r['n_records_snapshot']):>12,}"
              f"{float(r['ratio_window_over_snapshot']):>8.2f}"
              f"{int(r['n_tracts_snapshot']):>9,}"
              f"{float(r['median_premium_snapshot']):>10,.0f}"
              f"{100 * float(r['share_rr2_snapshot']):>7.2f}%")
    print("\n  Ratio near 2.00 => the window counts policy TERMS, not policies.")
    print("  Ratio clearly above 2.00 => duplication beyond renewal overlap.")

    print("\nB. Cancellation handling")
    if "status" in df_b.columns:
        print(f"  SKIPPED: {df_b.iloc[0]['reason']}")
    else:
        print(f"\n  {'Year':<6}{'Cancelled':>11}{'Share':>8}{'Not closed':>12}"
              f"{'Cxl/rewrite':>13}{'Duplicate':>11}{'Non-payment':>13}")
        for _, r in df_b.iterrows():
            print(f"  {int(r['year']):<6}{int(r['n_cancelled']):>11,}"
                  f"{100 * float(r['share_cancelled']):>7.2f}%"
                  f"{int(r['n_termination_not_updated']):>12,}"
                  f"{int(r['n_cancel_rewrite']):>13,}"
                  f"{int(r['n_explicit_duplicate']):>11,}"
                  f"{int(r['n_non_payment']):>13,}")
        print("\n  'Not closed' = cancellation date earlier than the termination")
        print("  date, i.e. the record still spans its scheduled term.")

    print("\nC. Consequence for the quantities SQ1 reports")
    print(f"\n  {'Year':<6}{'Floor':>7}{'Tracts win':>12}{'Tracts snap':>13}"
          f"{'EW med win':>12}{'EW med snap':>13}{'Rel diff':>10}")
    for _, r in df_c.iterrows():
        mark = "*" if bool(r["is_project_floor"]) else " "
        print(f"  {int(r['year']):<6}{int(r['policy_floor']):>6}{mark}"
              f"{int(r['n_tracts_annual_window']):>12,}"
              f"{int(r['n_tracts_snapshot_1231']):>13,}"
              f"{float(r['ew_median_of_tract_medians_window']):>12,.0f}"
              f"{float(r['ew_median_of_tract_medians_snapshot']):>13,.0f}"
              f"{float(r['relative_difference_percent']):>9.1f}%")
    print("\n  * = the floor currently used by the project.")
    print("  Floor 25 is CBO's own floor; floor 50 is the floor that would")
    print("  reproduce CBO's tract set IF the window count is doubled.")

    print("\nD. Phantom in-force records inside the snapshot")
    if "status" in df_d.columns:
        print(f"  SKIPPED: {df_d.iloc[0]['reason']}")
    else:
        print(f"\n  {'Year':<6}{'Snapshot':<12}{'Raw':>12}{'Phantom':>11}"
              f"{'Share':>8}{'Clean':>12}{'Med raw':>10}{'Med clean':>11}")
        for _, r in df_d.iterrows():
            print(f"  {int(r['year']):<6}{str(r['snapshot_date']):<12}"
                  f"{int(r['n_snapshot_raw']):>12,}"
                  f"{int(r['n_phantom']):>11,}"
                  f"{100 * float(r['share_phantom']):>7.2f}%"
                  f"{int(r['n_snapshot_clean']):>12,}"
                  f"{float(r['median_premium_snapshot_raw']):>10,.0f}"
                  f"{float(r['median_premium_snapshot_clean']):>11,.0f}")
        print("\n  Phantom = cancelled on or before the snapshot date but still")
        print("  spanning it, i.e. M3 surviving inside the point-in-time count.")

    print("\nThis file states no hypothesis verdict and writes nothing into data/.")


# =============================================================
# MAIN
# =============================================================

def main() -> None:
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    nfip_path = os.path.join(base_dir, PROCESSED_DATA_DIR, NFIP_FILENAME)
    if not os.path.exists(nfip_path):
        raise FileNotFoundError(
            f"Missing {nfip_path}. Run 03_nfip_filters_applied.py first.")
    out_dir = os.path.join(base_dir, OUT_DIR)
    os.makedirs(out_dir, exist_ok=True)

    # DuckDB reads the path from an f-string, so a Windows backslash path has
    # to be forward-slashed before it reaches SQL.
    sql_path = nfip_path.replace("\\", "/")

    con = connect()
    try:
        df_schema = describe_schema(con, sql_path)
        columns = set(df_schema["column_name"])
        df_a = part_a_window_vs_snapshot(con, sql_path)
        df_b = part_b_cancellation(con, sql_path, columns)
        df_c = part_c_consequence(con, sql_path)
        df_d = part_d_phantom_snapshot(con, sql_path, columns)
    finally:
        con.close()

    outputs = {
        "03b_counting_unit_schema.csv": df_schema,
        "03b_counting_unit_A_window_vs_snapshot.csv": df_a,
        "03b_counting_unit_B_cancellation.csv": df_b,
        "03b_counting_unit_C_consequence.csv": df_c,
        "03b_counting_unit_D_phantom_snapshot.csv": df_d,
    }
    for name, df in outputs.items():
        df.to_csv(os.path.join(out_dir, name), index=False)

    report(df_a, df_b, df_c, df_d)
    print("\nWritten:")
    for name in outputs:
        print(f"  {OUT_DIR.replace(os.sep, '/')}/{name}")


if __name__ == "__main__":
    main()