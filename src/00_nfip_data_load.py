"""00_nfip_data_load.py - load the raw NFIP extract with two structural pre-filters

PURPOSE   Reads the raw OpenFEMA extract and keeps (1) the owner single-family
          universe of nfip_universes and (2) the policy terms touching the
          analysis years. Every further filter is 03's.
INPUTS    data/raw/FimaNfipPoliciesV2.parquet  <- raw download
            the OpenFEMA v2 extract (73,601,802 records, 2026-08 re-pull; provenance in
            docs/raw_inputs_provenance.md)
OUTPUTS   data/processed/nfip_sfh_primary.parquet  -> 02, 03, 03b
          output/tables/provenance/nfip_data_load_manifest.json
            nfip_sfh_primary.parquet: the owner-occupied SFH rows (~9.3M)
            log output/logs/nfip_data_load.log
RUN       python src/00_nfip_data_load.py [--allow-dirty] [--force]
CONTENTS   1 IMPORTS                                 (imports)
           2 CONSTANTS                               MOBILE_HOME_FLOOR_CODE
           3 PROVENANCE                              ANALYSIS_NAME
CONTRACT  THE LOAD WINDOW is deliberately WIDER than the analysis snapshot:
          every term overlapping min(YEARS) or max(YEARS) is loaded, because
          the snapshot rule (07.in_force_predicate) needs to see them all; the
          window condition is licensed here by
          tests/test_in_force_single_definition.py (MAY_STATE_THE_WINDOW).
          Pass-capable (F-46; runs in the pass with 03): the output goes under
          the run root, and the primary file holds no 2025 policies, because
          the window keeps terms touching 2023 or 2024 only.
          MOBILE_HOME_FLOOR_CODE is a copy of the value in 01/02/03 (F-66);
          the manifest's universe field is a registered finding.
REGISTER  F-46; F-66; CL-4.1 (one universe); PASS-1

Applies two structural pre-filters before the iterative quality checks
in 01_nfip_explore.py and 02_nfip_quality_check.py:
  (1) the owner single-family selector of nfip_universes: occupancyType IN
      (1, 11) without the occupancyType-1 floor-5 mobile-home proxy
  (2) Policies in force during 2023 and/or 2024

All further filters — motivated by findings in 01_nfip_explore.py and
02_nfip_quality_check.py — are applied in 03_nfip_filters_applied.py.
"""

# #####################################################################
# 1  IMPORTS
# #####################################################################
import argparse
import os
import sys
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import duckdb

# The neutral provenance layer - files, hashes, git, console.
import core_io

# The one definition of what each universe is; stage 03 reads the same
# module for filters 13-26.
import nfip_universes
from config import NFIP_PATH, OCCUPANCY_TYPE, PROCESSED_DATA_DIR

# The one universe (owner-occupied SFH); FIA_UNIVERSE was removed in CL-4.1.
UNIVERSE: str = nfip_universes.PRIMARY_UNIVERSE
# YEARS comes from the RUN CONTEXT, not from config, so a pass runs on its own
# pair. With FIA_PAIR unset this is exactly `config.YEARS` — same values, same
# list type — so the primary run is unchanged (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)

# #####################################################################
# 2  CONSTANTS
# #####################################################################
# Mobile-home floor code under pre-RR2.0 occupancyType = 1 coding
MOBILE_HOME_FLOOR_CODE = 5
# Analysis window boundaries (derived from config for single source of truth)
ANALYSIS_YEAR_MIN = min(YEARS)
ANALYSIS_YEAR_MAX = max(YEARS)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 3  PROVENANCE
# #####################################################################
ANALYSIS_NAME: str = ("NFIP structural pre-filter: single-family residences "
                      "in force in the analysis years")
LOG_PATH: str = os.path.join("output", "logs", "nfip_data_load.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "provenance",
                                 "nfip_data_load_manifest.json")



def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """The raw NFIP extract, the only file this stage reads.

    depends_on is empty: the extract is a downloaded OpenFEMA release, derived
    from nothing inside this repository, so no upstream artefact can supersede
    it. The staleness guard therefore has nothing to check here, which is a fact
    worth recording rather than a reason to omit the guard.
    """
    return [core_io.StageInput(
        path=NFIP_PATH,
        produced_by="(downloaded from OpenFEMA - FimaNfipPoliciesV2)",
    )]


#: The columns stage 00 keeps from the raw extract, in output order (D4.4: a
#: constant, so scripts/nfip_v2_provenance_pull.py's field list is tested
#: against the value, not a parse of the query text).
SELECT_COLUMNS: tuple[str, ...] = (
    # Sample Definition (pre-filter variables — loaded for verification only)
    "occupancyType",
    "policyEffectiveDate",
    "policyTerminationDate",
    # Identification & Geography
    "id",
    "censusTract",
    "countyCode",
    "propertyState",
    "reportedZipCode",
    "nfipRatedCommunityNumber",
    # Premium & Coverage
    "policyCost",
    "totalBuildingInsuranceCoverage",
    "totalContentsInsuranceCoverage",
    "buildingReplacementCost",
    "buildingDeductibleCode",
    "contentsDeductibleCode",
    # Temporal
    "cancellationDateOfFloodPolicy",
    # Risk & Zone
    "ratedFloodZone",
    "floodZoneCurrent",
    "crsClassCode",
    # Control Variables
    "postFIRMConstructionIndicator",
    "elevatedBuildingIndicator",
    "floodproofedIndicator",
    "mandatoryPurchaseFlag",
    "grandfatheringTypeCode",
    "subsidizedRateType",
    "rateMethod",
    "rolloverTransferCode",
    "disasterAssistanceCoverageRequiredCode",
    "cancellationVoidanceReasonCode",
    "communityProbationSurcharge",
)


def load_and_filter(nfip_path: str, output_path: str) -> int:
    """
    Apply structural pre-filters to the raw NFIP parquet file and write
    the result to *output_path*.

    Parameters
    ----------
    nfip_path : str
        Absolute path to the raw parquet file (FimaNfipPoliciesV2.parquet).
    output_path : str
        Destination path for the pre-filtered parquet output.

    Returns
    -------
    int
        Number of records in the pre-filtered output.
    """
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")

    print(f"Reading from: {nfip_path}")

    # The universe selector, from the single definition site.
    _occupancy_sql = nfip_universes.occupancy_predicate(UNIVERSE)

    select_sql = ",\n        ".join(SELECT_COLUMNS)
    query = f"""
    SELECT
        {select_sql}
    FROM read_parquet('{nfip_path}')

    -- PRE-FILTER 1: the universe's occupancy selector, from the ONE place that
    -- defines it (src/nfip_universes.py). Stage 03 reads the same module for
    -- filters 13-26, so the selector and filter 18 — which are opposite
    -- statements about numberOfFloorsInInsuredBuilding — cannot drift apart.
    --
    -- owner_sfh:
    --   occupancyType = 1  pre-RR2.0 SFH code (also covers mobile homes under
    --                      the old coding, which the proxy below removes)
    --   occupancyType = 11 post-RR2.0 explicit SFH code, mobile homes excluded
    --                      by FEMA's own definition
    WHERE {_occupancy_sql}

    -- PRE-FILTER 2: Policies in force during {ANALYSIS_YEAR_MIN} and/or {ANALYSIS_YEAR_MAX}.
    -- A policy is "in force" if it was active at any point during the calendar year,
    -- i.e. effective before year-end AND terminating after year-start.
    AND (
        (policyEffectiveDate <= '{ANALYSIS_YEAR_MIN}-12-31'
            AND policyTerminationDate >= '{ANALYSIS_YEAR_MIN}-01-01')
        OR
        (policyEffectiveDate <= '{ANALYSIS_YEAR_MAX}-12-31'
            AND policyTerminationDate >= '{ANALYSIS_YEAR_MAX}-01-01')
    )
    """

    df = con.execute(query).df()
    print(f"Loaded {len(df):,} records")
    print(df.head())

    df.to_parquet(output_path, index=False)
    print(f"Saved to: {output_path}")

    # --- Record count summary ---
    count_query = f"SELECT COUNT(*) FROM read_parquet('{nfip_path}')"
    row = con.execute(count_query).fetchone()
    if row is None:
        raise RuntimeError("COUNT(*) query returned no rows — check nfip_path.")
    total: int = row[0]
    filtered = len(df)
    print("\nRecord count summary:")
    print(f"  Total raw records:     {total:>15,}")
    print(f"  After pre-filters:     {filtered:>15,}")
    print(f"  Removed:               {total - filtered:>15,} "
          f"({100 * (total - filtered) / total:.1f}%)")

    return filtered


def main(allow_dirty: bool = False, force: bool = False) -> None:
    """Entry point: resolve paths and run the load-and-filter pipeline.

    Reads the raw OpenFEMA extract (data/raw/FimaNfipPoliciesV2.parquet), keeps
    the owner-occupied single-family universe (nfip_universes' occupancy
    predicate and SELECT_COLUMNS) and writes data/processed/nfip_sfh_primary.parquet
    under the run root, with its manifest and log.
    *allow_dirty* runs although the git tree is dirty (recorded in the manifest);
    *force* runs although a declared input is older than what it was derived from
    (the overridden inputs are recorded).

    Returns nothing."""
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    _started = time.time()
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.makedirs(os.path.join(RUN_ROOT, PROCESSED_DATA_DIR), exist_ok=True)
    output_path = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR, core_io.NFIP_PRIMARY_FILENAME)

    # Artefacts that correspond to no commit cannot support a reproducibility
    # claim; an input superseded by something it was derived from produces
    # numbers about a sample that no longer exists. Both checked before any work.
    _git = core_io.require_clean_working_tree(base_dir, allow_dirty,
                                              "00_nfip_data_load.py")
    _inputs = stage_inputs(base_dir)
    _declared = core_io.validate_inputs(_inputs, base_dir)
    _stale = core_io.assert_inputs_not_stale(_inputs, base_dir, force,
                                             "00_nfip_data_load.py")

    print("Script started.")
    try:
        n_kept = load_and_filter(NFIP_PATH, output_path)
    except Exception as e:
        print(f"ERROR: {e}")
        raise

    # The provenance record. The printed counts above say what happened, for a
    # human; they carry no digest, no git state and no environment, so they
    # cannot tie this parquet to a commit. This is the record that can.
    _manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="00_nfip_data_load.py",
        base_dir=base_dir,
        input_paths=[i.path for i in _inputs if os.path.exists(i.path)],
        outputs=[core_io.project_relative(output_path, base_dir)],
        runtime_seconds=time.time() - _started,
        git=_git,
        seed=None,          # this stage draws no randomness
        stale_inputs=_stale,
        extra={
            "role": "structural pre-filter (stage 00)",
            "declared_inputs": _declared,
            "config": {
                "occupancy_type": list(OCCUPANCY_TYPE),
                "years": list(YEARS),
                "mobile_home_floor_code": MOBILE_HOME_FLOOR_CODE,
                "n_records_kept": int(n_kept),
            },
        },
    )
    _manifest_rel = core_io.write_manifest(
        os.path.join(RUN_ROOT, OUT_MANIFEST), _manifest, base_dir)
    print(f"  {'provenance manifest':<44} {_manifest_rel}")
    print("Script finished.")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(
        description="Apply the NFIP structural pre-filters (stage 00).")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. Outputs from "
                              "such a run correspond to no commit and must not be cited as "
                              "reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than something it "
                              "was derived from. The manifest records which.")
    _args = _parser.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _orig
        _tee.close()

