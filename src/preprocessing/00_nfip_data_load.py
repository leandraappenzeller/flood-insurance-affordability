"""Load the raw NFIP extract and apply two structural pre-filters.

The stage reads the raw OpenFEMA policy extract and keeps the occupancy
selector of nfip_universes' owner_sfh universe: occupancyType 1 or 11,
without the occupancyType 1 floor-5 mobile-home proxy. It also keeps only the
policy terms that overlap the first or last analysis year.
It writes the result as the NFIP primary file; 03_nfip_filters_applied.py
applies every further filter.

Notes
-----
Run::

    python src/preprocessing/00_nfip_data_load.py [--allow-dirty] [--force]

Run first. --force exists so that every stage takes the same options; it
has no effect here, because the one input declares no upstream file the
staleness guard could compare it with. On a dirty working tree it warns,
and the manifest records the commit and the changed files.

The load window is wider than the analysis snapshot: it keeps every term
overlapping min(YEARS) or max(YEARS), because the snapshot rule
(07's in_force_predicate) needs to see them all.
tests/test_in_force_single_definition.py (MAY_STATE_THE_WINDOW) allows
this file to state the window condition.

The stage can run in a pass (FIA_PAIR set): YEARS then comes from the run
context and the outputs go under the run root. The primary file holds no
2025 policies, because the window keeps terms touching 2023 or 2024 only.
The manifest records nfip_universes.OWNER_SFH_OCCUPANCY_TYPES and
MOBILE_HOME_FLOOR_CODE, the values the filter applies.

Inputs:

data/raw/FimaNfipPoliciesV2.parquet
    Raw download.

The OpenFEMA v2 extract (73,601,802 records, 2026-08 re-pull). Its
provenance record is written by scripts/nfip_v2_provenance_pull.py into
data/provenance.json.

Outputs:

data/processed/nfip_sfh_primary.parquet
    Read by 02, 03, 13.
output/tables/provenance/nfip_data_load_manifest.json

nfip_sfh_primary.parquet holds the single-family rows (about 9.3M); 03's
filters 20, 24 and 25 make them owner-occupied.
Log: output/logs/nfip_data_load.log.
"""

# #####################################################################
# 1  IMPORTS
# #####################################################################
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

# The repository root holds config.py; src/lib holds the shared modules and
# the other src/ folders hold the stages that load each other.
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO_ROOT)] + [str(REPO_ROOT / "src" / folder) for folder in
                                   ("lib", "preprocessing", "analysis", "figures",
                                    "validation")]

import argparse
import os
import sys
import time

import duckdb

import core_io

# The one definition of each universe; stage 03 reads the same module for
# filters 13-26.
import nfip_universes
from config import NFIP_PATH, PROCESSED_DATA_DIR

# The one universe (owner-occupied SFH).
UNIVERSE: str = nfip_universes.PRIMARY_UNIVERSE
# YEARS comes from the run context, so a pass runs on its own pair. With
# FIA_PAIR unset it equals `config.YEARS` (core_io.PAIR_YEARS).
YEARS = list(core_io.run_context().years)

# #####################################################################
# 2  CONSTANTS
# #####################################################################
ANALYSIS_YEAR_MIN = min(YEARS)
ANALYSIS_YEAR_MAX = max(YEARS)

# The data and output root. It equals the repository root unless FIA_PAIR
# is set; then data/processed, output/tables and output/logs move under the
# pass tree while main's base_dir still identifies the repository.
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 3  PROVENANCE
# #####################################################################
ANALYSIS_NAME: str = ("NFIP structural pre-filter: single-family residences "
                      "with a policy term overlapping an analysis year")
LOG_PATH: str = os.path.join("output", "logs", "nfip_data_load.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "provenance",
                                 "nfip_data_load_manifest.json")



def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """Declare the raw NFIP extract, the only file this stage reads.

    Parameters
    ----------
    base_dir : str
        Repository root; unused, because config.NFIP_PATH is absolute.

    Returns
    -------
    list of core_io.StageInput
        One entry, with no depends_on.

    Notes
    -----
    The extract is a downloaded OpenFEMA release derived from nothing in the
    repository, so no upstream artefact can supersede it and the staleness
    guard has nothing to check.
    """
    return [core_io.StageInput(
        path=NFIP_PATH,
        produced_by="(downloaded from OpenFEMA - FimaNfipPoliciesV2)",
    )]


#: The columns stage 00 keeps from the raw extract, in output order. A
#: constant, so that the field list of scripts/nfip_v2_provenance_pull.py is
#: tested against the value rather than a parse of the query text.
SELECT_COLUMNS: tuple[str, ...] = (
    # Sample Definition (pre-filter variables, loaded for verification only)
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
    """Apply the structural pre-filters to the raw extract and write them.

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

    Raises
    ------
    RuntimeError
        If the raw record count query returns no row.
    """
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")

    print(f"Reading from: {nfip_path}")

    _occupancy_sql = nfip_universes.occupancy_predicate(UNIVERSE)

    select_sql = ",\n        ".join(SELECT_COLUMNS)
    query = f"""
    SELECT
        {select_sql}
    FROM read_parquet('{nfip_path}')

    -- PRE-FILTER 1: the universe's occupancy selector, from the ONE place that
    -- defines it (src/lib/nfip_universes.py). Stage 03 reads the same module for
    -- filters 13-26, so the selector and filter 18 — which are opposite
    -- statements about numberOfFloorsInInsuredBuilding — cannot drift apart.
    --
    -- owner_sfh:
    --   occupancyType = 1  pre-RR2.0 SFH code (also covers mobile homes under
    --                      the old coding, which the proxy below removes)
    --   occupancyType = 11 post-RR2.0 explicit SFH code, mobile homes excluded
    --                      by FEMA's own definition
    WHERE {_occupancy_sql}

    -- PRE-FILTER 2 (load window): terms overlapping {ANALYSIS_YEAR_MIN} and/or
    -- {ANALYSIS_YEAR_MAX}, i.e. effective before year-end and terminating after
    -- year-start. "In force" is kept for the year-end snapshot of 07.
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
    """Run the stage: check the tree and inputs, load, filter and record.

    Parameters
    ----------
    allow_dirty : bool, default False
        Mark the run as deliberately dirty in the manifest; the run is not refused.
    force : bool, default False
        Accepted so that every stage takes the same options. It has no
        effect here, because the one input declares no depends_on.
    """
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    _started = time.time()
    base_dir = os.fspath(REPO_ROOT)
    os.makedirs(os.path.join(RUN_ROOT, PROCESSED_DATA_DIR), exist_ok=True)
    output_path = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR, core_io.NFIP_PRIMARY_FILENAME)

    # Outputs from no commit cannot be reproduced, and a superseded input
    # describes a sample that no longer exists; both are checked first.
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

    # The printed counts carry no digest, git state or environment; the
    # manifest ties the parquet to a commit.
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
                "occupancy_type": list(nfip_universes.OWNER_SFH_OCCUPANCY_TYPES),
                "years": list(YEARS),
                "mobile_home_floor_code": nfip_universes.MOBILE_HOME_FLOOR_CODE,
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
                         help="mark the run as deliberately dirty in the manifest; the "
                              "run is not refused. Results from such a run correspond to no "
                              "commit and must not be cited as reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="accepted so that every stage takes the same options; no "
                              "effect here, because the input declares no upstream file.")
    _args = _parser.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _orig
        _tee.close()

