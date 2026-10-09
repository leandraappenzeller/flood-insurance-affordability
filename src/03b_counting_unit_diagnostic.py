"""03b_counting_unit_diagnostic.py - what does one row of nfip_sfh_analysis mean?

PURPOSE   A DIAGNOSTIC: measures, rather than assumes, what `n_policies`
          counts (window vs snapshot, cancellations, phantom in-force records,
          the coverage caps). Its tables are methods-appendix evidence, re-run
          on the 2026-08 re-pull (2026-10-01).
INPUTS    data/processed/nfip_sfh_analysis.parquet  <- 03
          data/processed/nfip_sfh_primary.parquet  <- 00
          data/reference/cpi_u_reference.csv  <- reference
            Part E reads nfip_sfh_primary.parquet (the contents cap before Filter 7 removes the
            records in question) and deflates with cpi_u_reference.csv; both declared since D4.8
            (D4.6-2)
OUTPUTS   output/tables/pipeline/counting_unit/03b_counting_unit_A_window_vs_snapshot.csv
          output/tables/pipeline/counting_unit/03b_counting_unit_B_cancellation.csv
          output/tables/pipeline/counting_unit/03b_counting_unit_C_consequence.csv
          output/tables/pipeline/counting_unit/03b_counting_unit_D_phantom_snapshot.csv
          output/tables/pipeline/counting_unit/03b_counting_unit_E_coverage_caps.csv
          output/tables/pipeline/counting_unit/03b_counting_unit_schema.csv
          output/tables/provenance/counting_unit_diagnostic_manifest.json
            log output/logs/counting_unit_diagnostic.log
RUN       python src/03b_counting_unit_diagnostic.py [--allow-dirty] [--force]
CONTENTS   1 CONSTANTS                               NFIP_FILENAME
           2 PROVENANCE                              ANALYSIS_NAME
           3 HELPERS  _assert_contents_cap_matches_filter_03
           4 A — WINDOW VERSUS SNAPSHOT              part_a_window_vs_snapshot
           5 B — CANCELLATION HANDLING               part_b_cancellation
           6 C — CONSEQUENCE FOR WHAT SQ1 REPORTS    part_c_consequence
           7 D — PHANTOM IN-FORCE RECORDS INSID ..   part_d_phantom_snapshot
           8 PART E — THE COVERAGE CAPS              part_e_coverage_caps
           9 REPORTING                               report
          10 MAIN                                    main
CONTRACT  READ-ONLY: writes nothing into data/, produces no analysis sample,
          states no verdict on any hypothesis. Primary-only
          (core_io.PRIMARY_ONLY_STAGES). It states the window condition next to
          the snapshot one - its subject - licensed by
          tests/test_in_force_single_definition.py. 03c reuses its six
          snapshots.
REGISTER  package A (2026-07-28); D-CU; F-66

Measure, rather than assume, what `n_policies` counts.

Until package A (2026-07-28, docs/decisions_sq1.md) 07_acs_nfip_match.py
aggregated with the annual window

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
answers five questions (A-E):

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
  E  The coverage caps. E1: how many single-family policies carry contents
     coverage above $100,000 BEFORE Filter 7 removes them, which decides
     whether that cap is an external limit or an artefact of the filter.
     E2: what the never-indexed $250,000 statutory building limit is worth
     in real terms, from both ends.

Part C additionally reports what the minimum-policy floor costs in POLICIES,
not only in tracts, and sets the floor-25 row against the same quantity CBO
reports for its own floor of 25 (Box 3, p. 20). That is a structural
correspondence check, not a robustness check.

READ-ONLY. This script writes nothing into data/, produces no analysis
sample, and states no verdict on any hypothesis. It is a measurement of the
input data, and its numbers belong in the methods appendix.
"""

import argparse
import os
import sys
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config import MIN_POLICIES_PER_TRACT, PROCESSED_DATA_DIR

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# The neutral provenance layer - files, hashes, git, console.
import core_io
import labels as GL
import nfip_universes

# YEARS comes from the RUN CONTEXT, not from config, so a pass runs on its own
# pair. With FIA_PAIR unset this is exactly `config.YEARS` — same values, same
# list type — so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)

import duckdb
import pandas as pd

# The CBO Box 3 facts this diagnostic compares against. Imported rather than
# restated: a source fact has one home (sq1_core), and a second copy here would
# be a second thing to keep in step with the source.
#
# This is an SQ1 import from a stage numbered 03. It is deliberate and narrow:
# what is taken is a set of published CONSTANTS with their page references, not
# a benchmark comparison, a verdict or a FIAR definition — this file computes no
# ratio and states no conclusion. The alternative was to retype four numbers CBO
# printed, which is how the wrong page reference survived in this project for a
# month.
from core_io import CPI_U_REFERENCE_PATH, load_cpi_u  # noqa: E402

# The deflator arithmetic is neutral and lives in the numerical layer, not in
# sq1_core: it computes, and the SQ1 exception below is for published facts only.
from core_stats import deflate_to  # noqa: E402
from sq1_core import (  # noqa: E402
    CBO_FLOOR_MIN_POLICIES,
    CBO_FLOOR_POLICY_LOSS_PHRASE,
    CBO_FLOOR_POLICY_LOSS_SHARE,
    CBO_N_TRACTS,
    CBO_N_TRACTS_ANY_POLICY,
    CBO_SOURCE_BOX3,
)

# #####################################################################
# 1  CONSTANTS
# #####################################################################
NFIP_FILENAME = core_io.NFIP_ANALYSIS_FILENAME
OUT_DIR = os.path.join("output", "tables", "pipeline", "counting_unit")

# Point-in-time dates evaluated for every analysis year. 31 August is included
# because CBO (2017) measured its premium distribution on policies in effect on
# 31 August 2016; the other two bracket the year.
SNAPSHOT_MONTH_DAYS: tuple[str, ...] = ("06-30", "08-31", "12-31")

# Policy floors evaluated in part C. 10 is this project's current floor;
# 25 is CBO's own floor (CBO 2017, Box 3); 50 is 25 doubled, i.e. the floor
# that would be needed to reproduce CBO's tract set IF the window count is
# inflated by a factor of two.
FLOORS: tuple[int, ...] = (10, 25, 50)

# Part E inputs. nfip_sfh_primary.parquet is the PRE-FILTER-7 file, i.e. the
# input 03_nfip_filters_applied.py reads; measuring the contents cap on the
# post-filter file would be circular, since Filter 7 is what removes the records
# in question.
NFIP_PREFILTER_FILENAME = core_io.NFIP_PRIMARY_FILENAME

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 2  PROVENANCE
# #####################################################################
ANALYSIS_NAME: str = ("counting-unit diagnostic: window vs snapshot, cancellation, caps")
LOG_PATH: str = os.path.join("output", "logs", "counting_unit_diagnostic.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "provenance",
                                 "counting_unit_diagnostic_manifest.json")



def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """The analysis extract this diagnostic measures, the pre-filter file Part E
    reads (Filter 7's cap is measured BEFORE Filter 7) and the CPI-U reference
    Part E2 deflates with. D4.8 (D4.6-2): the last two were read but not
    declared, so neither guard nor manifest saw them."""
    proc = os.path.join(base_dir, PROCESSED_DATA_DIR)
    prefilter = os.path.join(proc, NFIP_PREFILTER_FILENAME)
    return [
        core_io.StageInput(
            path=os.path.join(proc, NFIP_FILENAME),
            produced_by="03_nfip_filters_applied.py",
            depends_on=(prefilter,)),
        core_io.StageInput(path=prefilter, produced_by="00_nfip_data_load.py"),
        core_io.StageInput(
            path=os.path.join(base_dir, CPI_U_REFERENCE_PATH),
            produced_by="(tracked; BLS CPI-U annual averages, scripts/cpi_u_fetch.py)"),
    ]
# Filter 7's cap and the statutory building limit. Asserted against
# 03_nfip_filters_applied.NFIP_MAX_CONTENTS_COVERAGE at run time (see main), so
# the two cannot drift silently.
NFIP_MAX_CONTENTS_COVERAGE: float = float(nfip_universes.NFIP_MAX_CONTENTS_COVERAGE_USD)
NFIP_BUILDING_COVERAGE_LIMIT: float = float(nfip_universes.NFIP_MAX_BUILDING_COVERAGE_USD)
# 42 U.S.C. 4013: the $250,000 single-family building limit was set in 1994 and
# has never been indexed.
NFIP_BUILDING_LIMIT_SET_YEAR: int = 1994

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


# #####################################################################
# 3  HELPERS
# #####################################################################

def _assert_contents_cap_matches_filter_03(base_dir: str) -> None:
    """Fail if this file's contents cap is not the one Filter 7 applies.

    Part E asks whether Filter 7 creates the observed coverage maximum. That
    question is only meaningful if the number measured here is the number 03
    filters on, so 03's EFFECTIVE value is compared, never assumed. A silent
    divergence would make the diagnostic answer a question nobody asked.

    D4.2d: the value is read from 03's loaded module (core_io.load_sibling on
    base_dir's src/), not parsed out of its source text. The text parse read a
    literal and broke the day 03 took the cap from nfip_universes (D4.2); the
    module attribute is the value whatever expression defines it.
    """
    src_dir = os.path.join(base_dir, "src")
    path = os.path.join(src_dir, "03_nfip_filters_applied.py")
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing {path}; part E cannot verify that its contents cap is the "
            f"one Filter 7 applies.")
    filters_03 = core_io.load_sibling("03_nfip_filters_applied.py",
                                      "_filters_03_for_03b_cap_check", src_dir=src_dir)
    if not hasattr(filters_03, "NFIP_MAX_CONTENTS_COVERAGE"):
        raise ValueError(
            "03_nfip_filters_applied.py declares no NFIP_MAX_CONTENTS_COVERAGE, so "
            "part E cannot verify which contents cap Filter 7 applies.")
    declared = float(filters_03.NFIP_MAX_CONTENTS_COVERAGE)
    if declared != NFIP_MAX_CONTENTS_COVERAGE:
        raise ValueError(
            f"03_nfip_filters_applied.NFIP_MAX_CONTENTS_COVERAGE is "
            f"{declared:,.0f} but this file measures "
            f"{NFIP_MAX_CONTENTS_COVERAGE:,.0f}. Part E would report on a "
            f"cap the pipeline does not apply.")


def connect() -> duckdb.DuckDBPyConnection:
    """A DuckDB connection with the pipeline's settings: memory_limit 3 GB and
    two threads, as the other stages use. No argument; returns the open
    connection, which the caller closes."""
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
    """Run *sql*, a query returning one value, on *con* and return that value as
    a float (the first column of the first row)."""
    return float(con.execute(sql).fetchone()[0])


# #####################################################################
# 4  A — WINDOW VERSUS SNAPSHOT
# #####################################################################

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


# #####################################################################
# 5  B — CANCELLATION HANDLING
# #####################################################################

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

    *con* is an open DuckDB connection, *path* the analysis parquet, *columns*
    its column names (a part whose fields are missing returns a one-row
    status frame instead). Returns the part B table, one row per year and
    quantity.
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


# #####################################################################
# 6  C — CONSEQUENCE FOR WHAT SQ1 REPORTS
# #####################################################################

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

    THE FLOOR'S POLICY-SHARE LOSS, against CBO's own figure. A minimum-policy
    floor drops tracts, and dropping tracts drops policies — but not in the same
    proportion, because the tracts it drops are the small ones. CBO reports both
    numbers for its own floor of 25 (Box 3, p. 20): the tract count falls from
    58,435 to 13,800, a loss of 76%, while only about 10% of the policies leave.
    This project had measured the tract counts and never the policy counts, so
    there was no way to tell whether its floor behaved like CBO's on its own
    data.

    Reported here per year and per floor: the policies retained, the policies
    lost relative to NO floor, and — on the floor-25 row — the same quantity set
    beside CBO's ~10%. This is a STRUCTURAL CORRESPONDENCE CHECK, not a
    robustness check: it asks whether the two floors do the same thing to their
    respective data, not whether an estimate survives a different floor. No
    conclusion is drawn in this file.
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

        # The denominators for the policy-share loss: every policy and every
        # tract under each definition BEFORE any floor is applied. Measured once
        # per year rather than per floor, because the floor cannot change them.
        base = con.execute("""
            SELECT (SELECT COALESCE(SUM(n), 0) FROM tract_window)   AS n_policies_window,
                   (SELECT COALESCE(SUM(n), 0) FROM tract_snapshot) AS n_policies_snapshot,
                   (SELECT COUNT(*) FROM tract_window)              AS n_tracts_window,
                   (SELECT COUNT(*) FROM tract_snapshot)            AS n_tracts_snapshot
        """).df().iloc[0]
        n_pol_w_all = int(base["n_policies_window"])
        n_pol_s_all = int(base["n_policies_snapshot"])
        n_tr_w_all  = int(base["n_tracts_window"])
        n_tr_s_all  = int(base["n_tracts_snapshot"])

        for floor in FLOORS:
            r = con.execute(f"""
                WITH w AS (SELECT * FROM tract_window   WHERE n >= {floor}),
                     s AS (SELECT * FROM tract_snapshot WHERE n >= {floor}),
                     paired AS (SELECT w.tract, w.med AS med_w, s.med AS med_s
                                FROM w JOIN s USING (tract))
                SELECT (SELECT COUNT(*) FROM w)                    AS n_tracts_window,
                       (SELECT COUNT(*) FROM s)                    AS n_tracts_snapshot,
                       (SELECT COUNT(*) FROM paired)               AS n_tracts_paired,
                       (SELECT COALESCE(SUM(n), 0) FROM w)         AS n_policies_window,
                       (SELECT COALESCE(SUM(n), 0) FROM s)         AS n_policies_snapshot,
                       (SELECT median(med_w) FROM paired)          AS ew_median_premium_window,
                       (SELECT median(med_s) FROM paired)          AS ew_median_premium_snapshot,
                       (SELECT median(med_s - med_w) FROM paired)  AS median_paired_difference,
                       (SELECT avg(CASE WHEN med_s > med_w THEN 1.0 ELSE 0.0 END)
                        FROM paired)                               AS share_tracts_higher_snapshot
            """).df().iloc[0]

            ew_w = float(r["ew_median_premium_window"])
            ew_s = float(r["ew_median_premium_snapshot"])

            # Policy-share loss, per definition. Denominator is the no-floor
            # count, so "lost" means lost TO THE FLOOR and not to the counting
            # unit — the two are separated deliberately, because the window and
            # the snapshot have different no-floor counts to begin with.
            n_pol_w = int(r["n_policies_window"])
            n_pol_s = int(r["n_policies_snapshot"])
            share_pol_lost_w = (1.0 - n_pol_w / n_pol_w_all) if n_pol_w_all else float("nan")
            share_pol_lost_s = (1.0 - n_pol_s / n_pol_s_all) if n_pol_s_all else float("nan")
            share_tr_lost_s  = (1.0 - int(r["n_tracts_snapshot"]) / n_tr_s_all
                                if n_tr_s_all else float("nan"))
            share_tr_lost_w  = (1.0 - int(r["n_tracts_window"]) / n_tr_w_all
                                if n_tr_w_all else float("nan"))

            # The CBO correspondence, on the floor-25 row only. CBO's floor is
            # 25 (Box 3, p. 20); comparing this project's floor-10 loss against
            # it would compare two different floors.
            is_cbo_floor = (floor == CBO_FLOOR_MIN_POLICIES)
            rows.append({
                "year": year,
                "policy_floor": floor,
                "is_project_floor": floor == MIN_POLICIES_PER_TRACT,
                "is_cbo_floor": is_cbo_floor,
                "n_tracts_annual_window": int(r["n_tracts_window"]),
                "n_tracts_snapshot_1231": int(r["n_tracts_snapshot"]),
                "n_tracts_paired": int(r["n_tracts_paired"]),
                # --- what the floor costs, in tracts and in policies ---
                "n_tracts_no_floor_window": n_tr_w_all,
                "n_tracts_no_floor_snapshot": n_tr_s_all,
                "n_policies_no_floor_window": n_pol_w_all,
                "n_policies_no_floor_snapshot": n_pol_s_all,
                "n_policies_retained_window": n_pol_w,
                "n_policies_retained_snapshot": n_pol_s,
                "share_tracts_lost_to_floor_window": share_tr_lost_w,
                "share_tracts_lost_to_floor_snapshot": share_tr_lost_s,
                "share_policies_lost_to_floor_window": share_pol_lost_w,
                "share_policies_lost_to_floor_snapshot": share_pol_lost_s,
                # --- the CBO correspondence, floor-25 row only ---
                "cbo_floor_policy_loss_share": (
                    CBO_FLOOR_POLICY_LOSS_SHARE if is_cbo_floor else pd.NA),
                "cbo_floor_tract_loss_share": (
                    1.0 - CBO_N_TRACTS / CBO_N_TRACTS_ANY_POLICY
                    if is_cbo_floor else pd.NA),
                "policy_loss_difference_vs_cbo_pp": (
                    100.0 * (share_pol_lost_s - CBO_FLOOR_POLICY_LOSS_SHARE)
                    if is_cbo_floor else pd.NA),
                "cbo_floor_source": CBO_SOURCE_BOX3 if is_cbo_floor else "",
                "cbo_floor_note": (
                    f"CBO applies a floor of {CBO_FLOOR_MIN_POLICIES} and reports "
                    f"{CBO_N_TRACTS_ANY_POLICY:,} tracts with at least one policy "
                    f"falling to {CBO_N_TRACTS:,}, while losing "
                    f"{CBO_FLOOR_POLICY_LOSS_PHRASE}. This row measures the same two "
                    f"quantities on this project's data at the same floor. It is a "
                    f"structural correspondence check, not a robustness check, and "
                    f"no conclusion is drawn here."
                    if is_cbo_floor else ""),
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


# #####################################################################
# 7  D — PHANTOM IN-FORCE RECORDS INSIDE THE SNAPSHOT
# #####################################################################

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

    *con*, *path* and *columns* as for part_b_cancellation. Returns the part D
    table, one row per year and snapshot date.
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



# #####################################################################
# 8  PART E — THE COVERAGE CAPS
# #####################################################################

def part_e_coverage_caps(
    con: duckdb.DuckDBPyConnection,
    prefiltered_path: str,
    cpi_u: dict[int, float],
) -> pd.DataFrame:
    """
    Two questions about the coverage caps, one of which has to be answered
    before the other can be reported.

    E1 — IS THE $100,000 CONTENTS CAP STATUTORY, OR DOES FILTER 7 CREATE IT?

    03_nfip_filters_applied.py Filter 7 drops records with
    totalContentsInsuranceCoverage above $100,000. The retained sample's median
    building+contents coverage is the sum of the two maxima, $250,000 + $100,000,
    which means at least half the sample sits exactly on the joint maximum. That
    is a strong statement about how censored the coverage distribution is — but
    only if the $100,000 is a real external limit. If the raw data contain many
    policies above it, the filter MANUFACTURES the maximum and the statement
    describes the filter rather than the NFIP.

    So it is measured, on the PRE-FILTER-7 input (nfip_sfh_primary.parquet):
    how many single-family policies carry contents coverage above $100,000, and
    what share of the file they are.

    THIS FUNCTION DRAWS NO CONCLUSION. It reports the count and the share. Which
    of the two readings holds — filter codifies an external limit, or filter
    creates the observed maximum — and how the coverage statements must then be
    qualified, is the author's to write.

    E2 — REAL EROSION OF THE STATUTORY BUILDING LIMIT

    The $250,000 single-family building limit dates from 1994 and has never been
    indexed. Restated with the CPI-U annual averages: what the 1994 limit is
    worth in analysis-year dollars, what the current limit is worth in 1994
    dollars, and the percentage change.

    CAVEAT, carried in the table: CPI-U is a CONSUMER price index, not a
    reconstruction-cost index. Rebuilding costs have generally outpaced consumer
    prices, so this is a conservative LOWER BOUND on the erosion measured in
    rebuilding terms.

    *con* is an open DuckDB connection, *prefiltered_path* the pre-Filter-7
    file (nfip_sfh_primary.parquet), *cpi_u* the CPI-U annual averages by year
    (core_io.load_cpi_u). Returns the part E table.
    """
    rows: list[dict[str, object]] = []

    # --- E1: contents coverage above the cap, BEFORE Filter 7 --------------
    r = con.execute(f"""
        SELECT COUNT(*) AS n_total,
               COUNT(*) FILTER (WHERE totalContentsInsuranceCoverage
                                     > {NFIP_MAX_CONTENTS_COVERAGE})    AS n_above,
               COUNT(*) FILTER (WHERE totalContentsInsuranceCoverage
                                     IS NOT NULL)                       AS n_not_null,
               max(totalContentsInsuranceCoverage)                      AS max_contents
        FROM read_parquet('{prefiltered_path}')
    """).df().iloc[0]
    n_total = int(r["n_total"])
    n_above = int(r["n_above"])
    rows.append({
        "question": "E1_contents_cap_statutory_or_filter_artefact",
        "measured_on": os.path.basename(prefiltered_path),
        "measured_before_filter": "Filter 7 (03_nfip_filters_applied.py)",
        "cap_usd": float(NFIP_MAX_CONTENTS_COVERAGE),
        "n_records_prefilter": n_total,
        "n_records_with_contents_value": int(r["n_not_null"]),
        "n_records_above_cap": n_above,
        "share_records_above_cap": (n_above / n_total) if n_total else float("nan"),
        "max_contents_coverage_prefilter_usd": float(r["max_contents"]),
        "reading": (
            "If essentially no records exceed the cap, Filter 7 codifies an "
            "external limit and the retained sample's maximum is the NFIP's, not "
            "the filter's. If many do, Filter 7 creates the observed maximum and "
            "any statement about the share of policies at the joint maximum must "
            "be qualified accordingly. This file reports the measurement and "
            "draws neither conclusion."),
        "caveat": "",
    })

    # --- E2: real erosion of the never-indexed building limit --------------
    limit = float(NFIP_BUILDING_COVERAGE_LIMIT)
    base_year = NFIP_BUILDING_LIMIT_SET_YEAR
    caveat = (
        "CPI-U is a CONSUMER price index, not a reconstruction-cost index. "
        "Rebuilding costs have generally risen faster than consumer prices, so "
        "this is a conservative LOWER BOUND on the erosion measured in "
        "rebuilding terms.")
    for year in YEARS:
        # deflate_to() is the project's one deflator arithmetic, and it takes the
        # validated table rather than reaching for a global.
        limit_in_year_dollars = deflate_to(limit, base_year, year, cpi_u)
        limit_in_base_dollars = deflate_to(limit, year, base_year, cpi_u)
        rows.append({
            "question": "E2_real_erosion_of_the_statutory_building_limit",
            "measured_on": "statutory constant; no data read",
            "cap_usd": limit,
            "year": year,
            "limit_set_year": base_year,
            "limit_indexed_since": False,
            "cpi_u_limit_set_year": cpi_u.get(base_year, float("nan")),
            "cpi_u_analysis_year": cpi_u.get(year, float("nan")),
            "limit_in_analysis_year_dollars": limit_in_year_dollars,
            "limit_in_limit_set_year_dollars": limit_in_base_dollars,
            "real_change_percent": (
                100.0 * (limit_in_base_dollars / limit - 1.0) if limit else float("nan")),
            "cpi_u_source": CPI_U_REFERENCE_PATH.replace(os.sep, "/"),
            "reading": (
                f"The {GL.USD} {limit:,.0f} single-family building limit was set in "
                f"{base_year} and has never been indexed. The two figures state the "
                f"same fact from both ends: what that limit would be worth in "
                f"{year} dollars, and what it is worth in {base_year} dollars."),
            "caveat": caveat,
        })
    return pd.DataFrame(rows)


# #####################################################################
# 9  REPORTING
# #####################################################################

def report(df_a: pd.DataFrame, df_b: pd.DataFrame, df_c: pd.DataFrame,
           df_d: pd.DataFrame, df_e: pd.DataFrame) -> None:
    """Print the counting-unit report: one section per part, A to E.

    *df_a* to *df_e* are the five part tables (a part that could not run carries
    a status column, printed as such). Writes nothing and returns nothing; the
    tables themselves are written by main()."""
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

    print("\n  What the floor costs, in tracts and in POLICIES (snapshot):")
    print(f"\n  {'Year':<6}{'Floor':>7}{'Tracts lost':>13}{'Policies lost':>15}"
          f"{'vs CBO ~10%':>13}")
    for _, r in df_c.iterrows():
        mark = "*" if bool(r["is_project_floor"]) else " "
        vs_cbo = ("" if pd.isna(r["policy_loss_difference_vs_cbo_pp"])
                  else f"{float(r['policy_loss_difference_vs_cbo_pp']):>+12.1f}")
        print(f"  {int(r['year']):<6}{int(r['policy_floor']):>6}{mark}"
              f"{100 * float(r['share_tracts_lost_to_floor_snapshot']):>12.1f}%"
              f"{100 * float(r['share_policies_lost_to_floor_snapshot']):>14.1f}%"
              f"{vs_cbo}")
    print(f"\n  CBO's own floor of {CBO_FLOOR_MIN_POLICIES} takes "
          f"{CBO_N_TRACTS_ANY_POLICY:,} tracts to {CBO_N_TRACTS:,} "
          f"({100 * (1 - CBO_N_TRACTS / CBO_N_TRACTS_ANY_POLICY):.0f}% of tracts)")
    print(f"  while losing {CBO_FLOOR_POLICY_LOSS_PHRASE} ({CBO_SOURCE_BOX3}).")
    print("  'vs CBO' is percentage points, floor-25 rows only: comparing this")
    print("  project's floor-10 loss against CBO's floor-25 figure would compare")
    print("  two different floors. Structural correspondence, not robustness;")
    print("  no conclusion is drawn here.")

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


# #####################################################################
# 10  MAIN
# #####################################################################

    print("\nE. The coverage caps")
    e1 = df_e[df_e["question"] == "E1_contents_cap_statutory_or_filter_artefact"]
    if len(e1):
        r = e1.iloc[0]
        print(f"\n  E1  contents coverage above ${float(r['cap_usd']):,.0f}, "
              f"BEFORE Filter 7 ({r['measured_on']}):")
        print(f"      {int(r['n_records_above_cap']):,} of "
              f"{int(r['n_records_prefilter']):,} records "
              f"({100 * float(r['share_records_above_cap']):.4f}%); "
              f"maximum observed ${float(r['max_contents_coverage_prefilter_usd']):,.0f}")
        print(f"      {r['reading']}")

    e2 = df_e[df_e["question"] == "E2_real_erosion_of_the_statutory_building_limit"]
    if len(e2):
        base = int(e2.iloc[0]["limit_set_year"])
        print(f"\n  E2  the ${float(e2.iloc[0]['cap_usd']):,.0f} building limit, set in "
              f"{base} and never indexed:")
        print(f"\n      {'Year':<6}{'Limit in year $':>18}"
              f"{'Limit in ' + str(base) + ' $':>18}{'Real change':>14}")
        for _, r in e2.iterrows():
            print(f"      {int(r['year']):<6}"
                  f"{float(r['limit_in_analysis_year_dollars']):>18,.0f}"
                  f"{float(r['limit_in_limit_set_year_dollars']):>18,.0f}"
                  f"{float(r['real_change_percent']):>13.1f}%")
        print(f"\n      {e2.iloc[0]['caveat']}")


def main(allow_dirty: bool = False, force: bool = False) -> None:
    """Entry point: the counting-unit diagnostic, parts A to E, on the primary run.

    Refuses to run in a pass (require_primary_run). Reads the analysis extract,
    the pre-Filter-7 file (part E) and the CPI-U reference, writes the six
    03b_counting_unit_*.csv tables under output/tables/pipeline/counting_unit/,
    prints the report and writes the manifest and log.
    *allow_dirty* runs although the git tree is dirty (recorded in the manifest);
    *force* runs although a declared input is older than what it was derived from
    (the overridden inputs are recorded).

    Returns nothing."""
    # Artefacts that correspond to no commit cannot support a
    # reproducibility claim; an input superseded by something it was
    # derived from produces numbers about a sample that no longer
    # exists. Both checked before any work.
    # This stage is defined for the primary pass on the primary universe
    # only. Its paths would resolve under a pass, which is exactly why the
    # refusal is explicit — a resolvable path is not a specified design.
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    core_io.require_primary_run("03b_counting_unit_diagnostic")
    _started = time.time()
    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _git = core_io.require_clean_working_tree(_base, allow_dirty, "03b_counting_unit_diagnostic.py")
    _inputs = stage_inputs(_base)
    _declared = core_io.validate_inputs(_inputs, _base)
    _stale = core_io.assert_inputs_not_stale(_inputs, _base, force,
                                             "03b_counting_unit_diagnostic.py")
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    nfip_path = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR, NFIP_FILENAME)
    if not os.path.exists(nfip_path):
        raise FileNotFoundError(
            f"Missing {nfip_path}. Run 03_nfip_filters_applied.py first.")
    out_dir = os.path.join(RUN_ROOT, OUT_DIR)
    os.makedirs(out_dir, exist_ok=True)

    # DuckDB reads the path from an f-string, so a Windows backslash path has
    # to be forward-slashed before it reaches SQL.
    sql_path = nfip_path.replace("\\", "/")

    # Part E reads the PRE-Filter-7 file, because Filter 7 is the thing being
    # measured. Absence is a hard failure rather than a skipped part: a coverage
    # statement that silently loses its check is worse than no statement.
    prefilter_path = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR, NFIP_PREFILTER_FILENAME)
    if not os.path.exists(prefilter_path):
        raise FileNotFoundError(
            f"Missing {prefilter_path}. Part E measures the contents cap BEFORE "
            f"Filter 7, so it needs 03's input and not its output.")
    sql_prefilter_path = prefilter_path.replace("\\", "/")

    # The CPI-U annual averages, from the version-controlled reference table.
    # 1994 is needed as well as the analysis years: part E restates the statutory
    # building limit in the dollars of the year it was set.
    cpi_u = load_cpi_u(base_dir, tuple(YEARS) + (NFIP_BUILDING_LIMIT_SET_YEAR,))

    # The cap this file measures must be the cap 03 applies. Read from 03 rather
    # than trusted, so the two cannot drift into measuring different things.
    _assert_contents_cap_matches_filter_03(base_dir)

    con = connect()
    try:
        df_schema = describe_schema(con, sql_path)
        columns = set(df_schema["column_name"])
        df_a = part_a_window_vs_snapshot(con, sql_path)
        df_b = part_b_cancellation(con, sql_path, columns)
        df_c = part_c_consequence(con, sql_path)
        df_d = part_d_phantom_snapshot(con, sql_path, columns)
        df_e = part_e_coverage_caps(con, sql_prefilter_path, cpi_u)
    finally:
        con.close()

    outputs = {
        "03b_counting_unit_schema.csv": df_schema,
        "03b_counting_unit_A_window_vs_snapshot.csv": df_a,
        "03b_counting_unit_B_cancellation.csv": df_b,
        "03b_counting_unit_C_consequence.csv": df_c,
        "03b_counting_unit_D_phantom_snapshot.csv": df_d,
        "03b_counting_unit_E_coverage_caps.csv": df_e,
    }
    for name, df in outputs.items():
        df.to_csv(os.path.join(out_dir, name), index=False, lineterminator="\n")

    report(df_a, df_b, df_c, df_d, df_e)
    print("\nWritten:")
    for name in outputs:
        print(f"  {OUT_DIR.replace(os.sep, '/')}/{name}")

    # The provenance record. The printed report above says what happened,
    # for a human; it carries no digest, no git state and no environment,
    # so it cannot tie an artefact to a commit. This is the record that can.
    _manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="03b_counting_unit_diagnostic.py",
        base_dir=_base,
        input_paths=[i.path for i in _inputs if os.path.exists(i.path)],
        outputs=[core_io.project_relative(os.path.join(out_dir, name), _base)
                 for name in outputs],
        runtime_seconds=time.time() - _started,
        git=_git,
        seed=None,          # this stage draws no randomness
        stale_inputs=_stale,
        extra={
            "role": "counting-unit diagnostic (stage 03b)",
            "declared_inputs": _declared,
            "config": {"years": list(YEARS), "min_policies_per_tract": MIN_POLICIES_PER_TRACT},
        },
    )
    _manifest_rel = core_io.write_manifest(
        os.path.join(RUN_ROOT, OUT_MANIFEST), _manifest, _base)
    print(f"  {'provenance manifest':<44} {_manifest_rel}")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(
        description="Counting-unit diagnostic: window vs snapshot (stage 03b).")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. Outputs "
                              "from such a run correspond to no commit and must not be "
                              "cited as reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than something "
                              "it was derived from. The manifest records which.")
    _args = _parser.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
