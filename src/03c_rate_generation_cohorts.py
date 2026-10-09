"""03c_rate_generation_cohorts.py - what does a snapshot median premium measure?

PURPOSE   One line: the rate-generation cohort composition of each in-force
          snapshot, so the step model and the trend model of the within-year
          median-premium difference can be told apart by the data.
INPUTS    data/processed/nfip_sfh_analysis.parquet  <- 03
OUTPUTS   output/tables/pipeline/rate_generation_cohorts/03c_rate_generation_cohorts.csv
          output/tables/pipeline/rate_generation_cohorts/03c_snapshot_cohort_composition.csv
          output/tables/provenance/rate_generation_cohorts_manifest.json
            log output/logs/rate_generation_cohorts.log
RUN       python src/03c_rate_generation_cohorts.py [--allow-dirty] [--force]
CONTENTS   1 CONSTANTS                               NFIP_FILENAME
           2 PROVENANCE                              ANALYSIS_NAME
           3 HELPERS                                 connect
           4 A — THE COHORT SERIES                   cohort_series
           5 B — COHORT COMPOSITION OF EACH SNA ..   snapshot_composition
           6 REPORTING                               report
           7 MAIN                                    main
CONTRACT  READ-ONLY and verdict-free, as 03b. Primary-only
          (core_io.PRIMARY_ONLY_STAGES). Its six snapshots are 03b's
          (SNAPSHOT_SQL, the same cancellation treatment).
REGISTER  (methods appendix)

03b measured that the median policyCost differs between snapshot dates INSIDE
the same analysis year: 2024 shows $800 at 30 June and $906 at 31 December
(+13.3%), and 2023 shows $690 / $760 / $795 at 30 June / 31 August / 31 December
(03b_counting_unit_A_window_vs_snapshot.csv). Both dates are twelve-month
stocks of policies in force, so neither is "half a year" of the other.

The thesis needs a documented explanation of what a snapshot median measures.
Two candidate mechanisms produce the same sign and have to be told apart by the
data rather than asserted:

  STEP MODEL   FEMA revises its rate tables on an annual cycle, so the
               COMPOSITION of the in-force stock by rate generation differs
               between two snapshot dates even though both cover twelve months.
               Signature: a visible step in the cohort series at a recurring
               month, with flat stretches between steps.

  TREND MODEL  premiums grow smoothly over time, and the difference between two
               snapshots reflects nothing more than the mean renewal date of the
               stock each one holds.
               Signature: a roughly uniform month-over-month gradient with no
               recurring discontinuity.

Why the question is open rather than obvious: a smooth trend at the observed
magnitude is arithmetically hard to reconcile with the observed year-on-year
change. On the 31 December snapshots the median moves 795 -> 906 (+14.0%) across
a full year, while 30 June -> 31 December 2024 moves 800 -> 906 (+13.3%) across
six months (both computed from 03b_counting_unit_A_window_vs_snapshot.csv). A
uniform trend would put roughly half the annual change in half the year. That
tension is the reason this diagnostic exists.

This script MEASURES the cohort structure. It states no conclusion about which
model holds; the two signatures above are printed so the reader can apply them
to the output.

READ-ONLY. Writes nothing into data/, produces no analysis sample, states no
verdict on any hypothesis. Its numbers belong in the methods appendix.

DEFINITIONS
-----------
  cohort        = date_trunc('month', policyEffectiveDate), i.e. the month a
                  policy term was written or renewed. Every record belongs to
                  exactly one cohort. Cohorts from 2022-07 to the end of the
                  data are covered.
  snapshot      = policies in force on a date: policyEffectiveDate <= d AND
                  policyTerminationDate > d. Identical to 03b's SNAPSHOT_SQL,
                  including its treatment of cancellations (none), so the six
                  snapshots here are the same six snapshots 03b reports.
"""

import argparse
import os
import sys
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config import PROCESSED_DATA_DIR

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# The neutral provenance layer - files, hashes, git, console.
import core_io

# YEARS comes from the RUN CONTEXT, not from config, so a pass runs on its own
# pair. With FIA_PAIR unset this is exactly `config.YEARS` — same values, same
# list type — so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)

import duckdb
import pandas as pd

# #####################################################################
# 1  CONSTANTS
# #####################################################################
NFIP_FILENAME = core_io.NFIP_ANALYSIS_FILENAME
OUT_DIR = os.path.join("output", "tables", "pipeline", "rate_generation_cohorts")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 2  PROVENANCE
# #####################################################################
ANALYSIS_NAME: str = ("rate-generation cohorts: RR2.0 phase-in composition")
LOG_PATH: str = os.path.join("output", "logs", "rate_generation_cohorts.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "provenance",
                                 "rate_generation_cohorts_manifest.json")



def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """The analysis extract the cohort series is built from.

    *base_dir* is the repository root. Returns one StageInput:
    data/processed/nfip_sfh_analysis.parquet, produced by 03 and derived from
    nfip_sfh_primary.parquet, the file the staleness guard compares it against."""
    proc = os.path.join(base_dir, PROCESSED_DATA_DIR)
    # depends_on (C25): 03 writes the analysis extract from the prefilter
    # (03:461-483). The prefilter only, exactly as 03b declares the same file
    # (03b:170-173).
    return [core_io.StageInput(
        path=os.path.join(proc, NFIP_FILENAME),
        produced_by="03_nfip_filters_applied.py",
        depends_on=(os.path.join(proc, core_io.NFIP_PRIMARY_FILENAME),))]

# First cohort reported. RR 2.0 applied to renewals from 1 April 2022 and
# 03_nfip_filters_applied.py Filter 1 removes effective dates before 2022, so a
# series starting 2022-07 covers the whole post-transition book without carrying
# the partially populated opening months of the extract.
COHORT_START = "2022-07-01"

# The same six point-in-time dates 03b evaluates, so the composition table below
# describes exactly the snapshots whose medians raised the question. 31 August is
# CBO's own snapshot date; the other two bracket the year.
SNAPSHOT_MONTH_DAYS: tuple[str, ...] = ("06-30", "08-31", "12-31")

# Identical to 03b's SNAPSHOT_SQL. Repeated rather than imported because 03b is
# not an importable module name (it starts with a digit) and a diagnostic must
# not depend on another diagnostic's internals.
SNAPSHOT_SQL = ("policyEffectiveDate <= DATE '{d}' "
                "AND policyTerminationDate > DATE '{d}'")


# #####################################################################
# 3  HELPERS
# #####################################################################

def connect() -> duckdb.DuckDBPyConnection:
    """A DuckDB connection with the pipeline's settings: memory_limit 3 GB and
    two threads, as the other stages use. No argument; returns the open
    connection, which the caller closes."""
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")
    return con


# #####################################################################
# 4  A — THE COHORT SERIES
# #####################################################################

def cohort_series(con: duckdb.DuckDBPyConnection, path: str) -> pd.DataFrame:
    """
    One row per renewal cohort: the price of a policy term written in that
    month, and what it insures.

    median_total_building_coverage travels with the price columns on purpose. A
    premium series alone cannot distinguish "the same cover became dearer" from
    "policies started buying more cover"; carrying the coverage median in the
    same row makes that check available without a second query.

    share_rr2 is carried for the same reason at the level of the rating regime:
    a cohort whose records are not all RatingEngine-rated is a cohort in which
    two rating systems are mixed, and its median is not a price under one
    tariff.
    """
    df = con.execute(f"""
        SELECT
          strftime(date_trunc('month', policyEffectiveDate), '%Y-%m') AS cohort_month,
          COUNT(*)                                          AS n_records,
          median(policyCost)                                AS median_policy_cost,
          avg(policyCost)                                   AS mean_policy_cost,
          quantile_cont(policyCost, 0.25)                   AS p25_policy_cost,
          quantile_cont(policyCost, 0.75)                   AS p75_policy_cost,
          median(totalBuildingInsuranceCoverage)            AS median_total_building_coverage,
          avg(CASE WHEN rateMethod = 'RatingEngine'
                   THEN 1.0 ELSE 0.0 END)                   AS share_rr2
        FROM read_parquet('{path}')
        WHERE policyEffectiveDate >= DATE '{COHORT_START}'
        GROUP BY 1
        ORDER BY 1
    """).df()

    # Month-over-month change in the cohort median, in percent. Undefined for the
    # first cohort in the series (no predecessor), left as NaN rather than 0.
    df["month_over_month_median_change_percent"] = (
        100.0 * df["median_policy_cost"].pct_change())
    return df


# #####################################################################
# 5  B — COHORT COMPOSITION OF EACH SNAPSHOT
# #####################################################################

def snapshot_composition(con: duckdb.DuckDBPyConnection, path: str) -> pd.DataFrame:
    """
    For each of the six snapshots, the share of in-force records originating
    from each renewal cohort.

    This is the quantity the step model is about. Two snapshots six months apart
    hold different mixtures of rate generations; this table is that mixture,
    measured, so a difference between two snapshot medians can be read against
    the composition that produced it instead of being attributed by assumption.
    """
    rows: list[pd.DataFrame] = []
    for year in YEARS:
        for md in SNAPSHOT_MONTH_DAYS:
            date = f"{year}-{md}"
            snap = SNAPSHOT_SQL.format(d=date)
            df = con.execute(f"""
                SELECT
                  strftime(date_trunc('month', policyEffectiveDate), '%Y-%m') AS cohort_month,
                  COUNT(*)                       AS n_records,
                  median(policyCost)             AS median_policy_cost
                FROM read_parquet('{path}')
                WHERE {snap}
                GROUP BY 1
                ORDER BY 1
            """).df()
            total = int(df["n_records"].sum())
            df.insert(0, "snapshot_date", date)
            df.insert(0, "year", year)
            df["n_records_snapshot_total"] = total
            df["share_of_snapshot"] = df["n_records"] / total if total else float("nan")
            rows.append(df)
    return pd.concat(rows, ignore_index=True)


# #####################################################################
# 6  REPORTING
# #####################################################################

def report(df_cohorts: pd.DataFrame, df_comp: pd.DataFrame) -> None:
    """Print the cohort report: the monthly renewal cohorts, then the snapshot's
    cohort composition.

    *df_cohorts* has one row per cohort month (records, median / mean / quartile
    policy cost, the month-over-month change of the median, the median building
    coverage, the Risk Rating 2.0 share); *df_comp* the composition of the
    snapshot by cohort. Writes nothing and returns nothing."""
    print("=" * 78)
    print("03c - RATE-GENERATION COHORTS (read-only)")
    print("=" * 78)

    print(f"\nA. Renewal cohorts from {COHORT_START[:7]} to the end of the data")
    print("  cohort = month of policyEffectiveDate; one row per month.")
    print(f"\n  {'Cohort':<9}{'Records':>11}{'Median':>9}{'Mean':>9}{'P25':>8}"
          f"{'P75':>9}{'MoM %':>9}{'Med bldg cover':>16}{'RR2.0':>9}")
    for _, r in df_cohorts.iterrows():
        mom = float(r["month_over_month_median_change_percent"])
        mom_str = "     n/a" if pd.isna(mom) else f"{mom:>+8.2f}"
        print(f"  {str(r['cohort_month']):<9}"
              f"{int(r['n_records']):>11,}"
              f"{float(r['median_policy_cost']):>9,.0f}"
              f"{float(r['mean_policy_cost']):>9,.0f}"
              f"{float(r['p25_policy_cost']):>8,.0f}"
              f"{float(r['p75_policy_cost']):>9,.0f}"
              f"{mom_str}"
              f"{float(r['median_total_building_coverage']):>16,.0f}"
              f"{100 * float(r['share_rr2']):>8.2f}%")

    print("\n  HOW TO READ THIS TABLE")
    print("  A visible STEP in the median at a recurring month, with flatter")
    print("  stretches between steps, indicates the step model: the stock's")
    print("  composition by rate generation changes when a new rate table takes")
    print("  effect. A roughly UNIFORM month-over-month gradient with no")
    print("  recurring discontinuity indicates the trend model.")
    print("  Check the coverage column before reading either: a median premium")
    print("  that moves while median building coverage also moves is not a pure")
    print("  price change.")
    print("  THIS SCRIPT DRAWS NO CONCLUSION. It reports the cohort structure;")
    print("  which model holds is a reading, and belongs in the text.")

    print("\nB. Cohort composition of each snapshot (top cohorts by share)")
    print("  Same six snapshots as 03b. Shares are of the records in force on")
    print("  that date; every cohort present is written to the CSV, the console")
    print("  shows the largest five per snapshot.")
    for (_year, date), grp in df_comp.groupby(["year", "snapshot_date"], sort=True):
        total = int(grp["n_records_snapshot_total"].iloc[0])
        n_cohorts = int(len(grp))
        print(f"\n  {date}   {total:,} records in force, {n_cohorts} cohorts present")
        print(f"    {'Cohort':<9}{'Records':>11}{'Share':>9}{'Median':>9}")
        top = grp.sort_values("n_records", ascending=False).head(5)
        for _, r in top.iterrows():
            print(f"    {str(r['cohort_month']):<9}"
                  f"{int(r['n_records']):>11,}"
                  f"{100 * float(r['share_of_snapshot']):>8.2f}%"
                  f"{float(r['median_policy_cost']):>9,.0f}")

    print("\nThis file states no hypothesis verdict and writes nothing into data/.")


# #####################################################################
# 7  MAIN
# #####################################################################

def main(allow_dirty: bool = False, force: bool = False) -> None:
    """Entry point: the rate-generation cohorts, on the primary run.

    Refuses to run in a pass (require_primary_run). Reads the analysis extract
    and writes 03c_rate_generation_cohorts.csv and
    03c_snapshot_cohort_composition.csv under
    output/tables/pipeline/rate_generation_cohorts/, prints the report and writes
    the manifest and log.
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
    core_io.require_primary_run("03c_rate_generation_cohorts")
    _started = time.time()
    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _git = core_io.require_clean_working_tree(_base, allow_dirty, "03c_rate_generation_cohorts.py")
    _inputs = stage_inputs(_base)
    _declared = core_io.validate_inputs(_inputs, _base)
    _stale = core_io.assert_inputs_not_stale(_inputs, _base, force,
                                             "03c_rate_generation_cohorts.py")
    nfip_path = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR, NFIP_FILENAME)
    if not os.path.exists(nfip_path):
        raise FileNotFoundError(
            f"Missing {nfip_path}. Run 03_nfip_filters_applied.py first.")
    out_dir = os.path.join(RUN_ROOT, OUT_DIR)
    os.makedirs(out_dir, exist_ok=True)

    # DuckDB reads the path from an f-string, so a Windows backslash path has
    # to be forward-slashed before it reaches SQL.
    sql_path = nfip_path.replace("\\", "/")

    con = connect()
    try:
        df_cohorts = cohort_series(con, sql_path)
        df_comp    = snapshot_composition(con, sql_path)
    finally:
        con.close()

    outputs = {
        "03c_rate_generation_cohorts.csv": df_cohorts,
        "03c_snapshot_cohort_composition.csv": df_comp,
    }
    for name, df in outputs.items():
        df.to_csv(os.path.join(out_dir, name), index=False, lineterminator="\n")

    report(df_cohorts, df_comp)
    print("\nWritten:")
    for name in outputs:
        print(f"  {OUT_DIR.replace(os.sep, '/')}/{name}")

    # The provenance record. The printed report above says what happened,
    # for a human; it carries no digest, no git state and no environment,
    # so it cannot tie an artefact to a commit. This is the record that can.
    _manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="03c_rate_generation_cohorts.py",
        base_dir=_base,
        input_paths=[i.path for i in _inputs if os.path.exists(i.path)],
        outputs=[core_io.project_relative(os.path.join(out_dir, name), _base)
                 for name in outputs],
        runtime_seconds=time.time() - _started,
        git=_git,
        seed=None,          # this stage draws no randomness
        stale_inputs=_stale,
        extra={
            "role": "rate-generation cohort diagnostic (stage 03c)",
            "declared_inputs": _declared,
            "config": {"years": list(YEARS)},
        },
    )
    _manifest_rel = core_io.write_manifest(
        os.path.join(RUN_ROOT, OUT_MANIFEST), _manifest, _base)
    print(f"  {'provenance manifest':<44} {_manifest_rel}")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(
        description="Rate-generation cohort series (stage 03c).")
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
