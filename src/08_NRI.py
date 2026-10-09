"""08_NRI.py - the NRI Flood Risk Indicator, the single canonical flood index

PURPOSE   The ONE place the flood index is built: FLOOD_EALT = CFLD_EALT +
          IFLD_EALT (coastal + inland) per tract and per state, written once
          as a reusable artefact; every consumer reads it instead of
          re-deriving it from the raw CSV.
INPUTS    data/raw/NRI_Table_CensusTracts.csv  <- raw download
            FEMA NRI, Census Tract table; manual download (NRI_SOURCE_URL)
OUTPUTS   data/processed/nri_flood_index_state.parquet  -> 11b, 14, 14b
          data/processed/nri_flood_index_tract.parquet  -> 07b, 11, 11b, 11c, 14, 14b
          output/tables/pipeline/nri/nri_manifest.json
            log output/logs/nri_index.log
RUN       python src/08_NRI.py [--allow-dirty] [--force]
CONTENTS   1 SETUP                                   (imports)
           2 PROVENANCE                              ANALYSIS_NAME
           3 NaN DIAGNOSTICS                         print_nan_diagnostics
           4 TRACT-LEVEL INDEX                       build_tract_index
           5 STATE-LEVEL ROLLUP                      build_state_rollup
           6 VERIFY                                  verify
           7 MAIN                                    main
CONTRACT  Nothing downstream reads the raw NRI CSV (14 only names it in two
          console notes and declares it); the stored sums are bit-stable for
          every consumer (below). Tsunami enters only the robustness variant
          FLOOD_EALT_tsun_robust (14b).
REGISTER  B6 (closed: the index has readers); NRI v1.20.0

The ONE place the flood index is built. FEMA's National Risk Index (NRI)
estimates, for every US census tract, the Expected Annual Loss (EAL, $/yr) from
each of 18 natural hazards. This script defines the project's canonical
"NRI Flood Risk Indicator" as the sum of the two clean, nationally-comparable
flood hazards (coastal + inland) and writes it once as a reusable artifact;
every other script that needs a tract's flood risk reads that artifact instead
of re-deriving it from the raw CSV with its own hazard list.

CANONICAL DEFINITION
--------------------
    NRI Flood Risk Indicator  (column FLOOD_EALT)
        = CFLD_EALT + IFLD_EALT
        CFLD = "NRI Coastal Flood Risk" — ocean / storm surge
        IFLD = "NRI Inland Flood Risk"  — rivers, streams, heavy rain
               (older NRI releases called this RFLD "Riverine Flooding")
The two components are kept as columns, so a consumer that wants a single margin
can read it directly — but FLOOD_EALT (coastal + inland) is the canonical
indicator used across the project.

WHY HURRICANE (HRCN) IS EXCLUDED
--------------------------------
Hurricane is excluded because the National Risk Index models it as a WIND hazard,
with coastal and inland flooding accounted for separately (CFLD = storm surge,
IFLD = hurricane rainfall). FEMA notes that the underlying loss records may
nonetheless combine wind and water damage, so HRCN is not a clean flood figure.

WHY TSUNAMI (TSUN) IS EXCLUDED FROM THE PRIMARY DEFINITION
----------------------------------------------------------
Tsunami is excluded from the primary indicator because modelled loss estimates
exist only for ten Pacific states and territories, while the Great Lakes, East
Coast and Gulf Coast regions could not be estimated. Zero values for those
regions therefore reflect a COVERAGE GAP rather than absence of hazard, which
would bias a national rank comparison. Tsunami is retained ONLY as a robustness
variant (see below), never in the headline indicator.

METHODOLOGICAL NOTE (coastal vs inland are not measured the same way)
---------------------------------------------------------------------
CFLD is largely a function of mapped zones with definitional return periods,
whereas IFLD is largely a function of modelled loss rates and observed event
frequencies. A comparison of the coastal/inland SHARES between states therefore
also measures a methodological difference, not only a difference in risk — keep
this in mind when reading component shares.

TSUNAMI-ROBUSTNESS VARIANT
--------------------------
    NRI Flood Risk Indicator Tsunami Robustness  (column FLOOD_EALT_tsun_robust)
        = CFLD_EALT + IFLD_EALT + TSUN_EALT
This is the ONLY place tsunami enters the flood measure. It exists so the case-study
robustness report (14b_casestudies_robustness.py) can confirm that adding tsunami does
not move the headline national ranking — it is never the primary indicator.

EAL is additive, so a NULL hazard EAL means "no such exposure" and is COALESCEd
to 0 before summing (FEMA marks it "not applicable"). The RISKS 0-100 index is
NOT additive and is not part of this index.

UNIVERSE: the 51 standard analysis states (50 states + DC; STATEFIPS <= 56). US
territories (AS/GU/MP/PR/VI) are excluded — same universe as every consumer, and
what keeps the national percentile well-defined.

Reading the stored artefact rather than re-summing also makes these numbers
BIT-STABLE. DuckDB's parallel SUM over the ~72k raw tract rows is not associative
in floating point: repeated calls in a single process returned state totals
differing in the last ULP (measured on CA, GA, NY, PA, TX). The sum is computed
once, here, and every consumer reads that one value.
"""

# #####################################################################
# 1  SETUP
# #####################################################################
import argparse
import os
import sys
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import duckdb
import numpy as np
import pandas as pd

# The neutral provenance layer — files, hashes, git, console.
import core_io
from config import PROCESSED_DATA_DIR, RAW_DATA_DIR

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
RAW_DIR  = os.path.join(BASE_DIR, RAW_DATA_DIR)
PROC_DIR = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)
os.makedirs(PROC_DIR, exist_ok=True)

NRI_CSV_FILENAME = core_io.NRI_TABLE_FILENAME
NRI_CSV_PATH     = os.path.join(RAW_DIR, NRI_CSV_FILENAME)
NRI_SOURCE_URL   = (
    "https://hazards.fema.gov/nri/Content/StaticDocuments/DataDownload//"
    "NRI_Table_CensusTracts/NRI_Table_CensusTracts.zip"
)

# Every flood-related hazard prefix kept as a component column. IFLD is the current
# FEMA name for what older NRI versions called RFLD.
FLOOD_COMPONENT_PREFIXES: list[str] = ["CFLD", "IFLD", "TSUN"]
# The NRI Flood Risk Indicator (canonical / primary) = coastal + inland only.
FLOOD_INDICATOR_PREFIXES: list[str] = ["CFLD", "IFLD"]
# The tsunami-robustness variant = coastal + inland + tsunami (robustness only).
FLOOD_ROBUST_PREFIXES: list[str] = ["CFLD", "IFLD", "TSUN"]
FLOOD_HAZARD_LABELS: dict[str, str] = {
    "CFLD": "NRI Coastal Flood Risk (CFLD)",
    "IFLD": "NRI Inland Flood Risk (IFLD)",
    "TSUN": "Tsunami (TSUN)",
}

# Output artifact filenames (relative to PROCESSED_DATA_DIR).
NRI_TRACT_INDEX_FILENAME = core_io.NRI_TRACT_FILENAME
NRI_STATE_INDEX_FILENAME = core_io.NRI_STATE_FILENAME

# #####################################################################
# 2  PROVENANCE
# #####################################################################
ANALYSIS_NAME: str = ("FEMA NRI flood risk indicator (CFLD + IFLD), per tract "
                      "and per state, 50 states + DC")
LOG_PATH: str = os.path.join("output", "logs", "nri_index.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "pipeline", "nri", "nri_manifest.json")



def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """The single file this stage reads.

    depends_on is empty: the NRI table is a downloaded FEMA release, derived from
    nothing inside this repository, so there is no upstream artefact that could
    supersede it. The staleness guard therefore has nothing to check here — which
    is a fact worth recording rather than a reason to omit the guard.
    """
    raw = os.path.join(base_dir, RAW_DATA_DIR)
    return [core_io.StageInput(
        path=os.path.join(raw, NRI_CSV_FILENAME),
        produced_by="(downloaded from hazards.fema.gov — see NRI_SOURCE_URL)",
    )]

# Standard analysis universe: 50 states + DC. STATEFIPS 01..56 (territory codes
# 60/66/69/72/78 are all > 56), so a single numeric bound cleanly excludes them.
STATEFIPS_MAX = 56


# #####################################################################
# 3  NaN DIAGNOSTICS
# #####################################################################

def print_nan_diagnostics(con: duckdb.DuckDBPyConnection, nri_path_sql: str) -> None:
    """Report how many tracts carry a NULL ('not applicable') EAL per flood
    hazard BEFORE it is COALESCEd to $0. A NULL EAL is a real observation (the
    hazard does not apply to that tract), not missing data — this makes the
    treatment explicit and auditable rather than silent. Tsunami's very high NULL
    share is exactly the coverage gap that keeps it out of the primary indicator."""
    null_select = ",\n        ".join(
        f"SUM(CASE WHEN {p}_EALT IS NULL THEN 1 ELSE 0 END) AS {p}_EALT_null"
        for p in FLOOD_COMPONENT_PREFIXES
    )
    row = con.execute(f"""
        SELECT COUNT(*) AS n_tracts_total,
               {null_select}
        FROM read_csv('{nri_path_sql}')
        WHERE CAST(STATEFIPS AS INTEGER) <= {STATEFIPS_MAX}
    """).df().iloc[0]

    n_total = int(row["n_tracts_total"])
    print(f"\nTracts read (50 states + DC): {n_total:,}")
    print("NaN ('not applicable') counts in *_EALT, before treating as $0:")
    for p in FLOOD_COMPONENT_PREFIXES:
        n_null = int(row[f"{p}_EALT_null"])
        pct = 100 * n_null / n_total if n_total else 0.0
        note = "  [tsunami coverage gap — robustness only]" if p == "TSUN" else ""
        print(f"  {p}_EALT: {n_null:,} NaN ({pct:.1f}% of tracts) — "
              f"treated as $0 EAL for that hazard in that tract.{note}")


# #####################################################################
# 4  TRACT-LEVEL INDEX
# #####################################################################

def build_tract_index(con: duckdb.DuckDBPyConnection, nri_path_sql: str) -> pd.DataFrame:
    """Build the canonical per-tract NRI Flood Risk Indicator (50 states + DC).

    Returns one row per tract: fips11 (11-char), state_fips (2-char),
    STATEABBRV, STATE, the CFLD/IFLD/TSUN component EALs (NaN -> 0),
    FLOOD_EALT (coastal + inland = canonical indicator),
    FLOOD_EALT_tsun_robust (+ tsunami = robustness variant), the national
    percentile rank (0-100) of each across the whole 51-state universe, and
    POPULATION.

    WHY POPULATION IS HERE. It is not a flood quantity, and on its own it would
    not earn a place in a flood-index artefact. It is here because 11_SQ3_equity
    needs POPULATION and reading it from the raw CSV there would give the project
    TWO NRI readers with two different universes: this file's 51-state,
    valid-tract filter (84,093 tracts) and a raw read that bypasses it (85,154
    rows). Carrying POPULATION through the same filter is what makes 08's artefact
    the single NRI source in fact and not only in intent. It is passed through
    UNCHANGED — no COALESCE, no recoding — so a NULL population stays NULL and is
    visible rather than silently zeroed.
    """
    comp_select = ",\n        ".join(
        f"COALESCE({p}_EALT, 0) AS {p}_EALT" for p in FLOOD_COMPONENT_PREFIXES
    )
    indicator_sql = " + ".join(f"COALESCE({p}_EALT, 0)" for p in FLOOD_INDICATOR_PREFIXES)
    robust_sql    = " + ".join(f"COALESCE({p}_EALT, 0)" for p in FLOOD_ROBUST_PREFIXES)
    df = con.execute(f"""
        SELECT
            lpad(CAST(TRACTFIPS AS VARCHAR), 11, '0') AS fips11,
            lpad(CAST(STATEFIPS AS VARCHAR),  2, '0') AS state_fips,
            STATEABBRV,
            STATE,
            {comp_select},
            {indicator_sql} AS FLOOD_EALT,
            {robust_sql} AS FLOOD_EALT_tsun_robust,
            POPULATION
        FROM read_csv('{nri_path_sql}')
        WHERE CAST(STATEFIPS AS INTEGER) <= {STATEFIPS_MAX}
        ORDER BY fips11
    """).df()

    # National percentile of the canonical indicator (and its robustness variant).
    # Flood EAL has an exact-zero point mass (tracts with no modelled flood
    # exposure); rank(pct) assigns those tied ranks the average percentile, which
    # is the intended behaviour.
    df["flood_pctl_national"] = df["FLOOD_EALT"].rank(pct=True) * 100.0
    df["flood_pctl_national_tsun_robust"] = df["FLOOD_EALT_tsun_robust"].rank(pct=True) * 100.0
    return df


# #####################################################################
# 5  STATE-LEVEL ROLLUP
# #####################################################################

def build_state_rollup(df_tract: pd.DataFrame) -> pd.DataFrame:
    """Roll the per-tract indicator up to state level (51 states + DC).

    One row per state: the CFLD/IFLD/TSUN component EAL sums, FLOOD_EALT (canonical
    = coastal + inland), FLOOD_EALT_tsun_robust (+ tsunami), n_tracts,
    FLOOD_EALT_per_tract (size-normalised — the state TOTAL is partly just a
    function of how many tracts a state has), each state's share and rank in the
    US flood-EAL distribution, and the dominant flood hazard (among the indicator
    margins). Directly serves the state-level consumers (14_casestudies.py).
    """
    comp_cols = [f"{p}_EALT" for p in FLOOD_COMPONENT_PREFIXES]
    agg = {c: "sum" for c in comp_cols}
    grp = (
        df_tract.groupby(["STATEABBRV", "STATE", "state_fips"], as_index=False)
        .agg({**agg, "FLOOD_EALT": "sum", "FLOOD_EALT_tsun_robust": "sum",
              "fips11": "count"})
        .rename(columns={"fips11": "n_tracts"})
    )
    grp["FLOOD_EALT_per_tract"] = grp["FLOOD_EALT"] / grp["n_tracts"]
    grp["flood_us_share"] = grp["FLOOD_EALT"] / grp["FLOOD_EALT"].sum()
    grp["flood_us_rank"]  = grp["FLOOD_EALT"].rank(ascending=False, method="min").astype(int)
    # Dominant flood hazard = the INDICATOR component (coastal/inland) with the
    # largest state-level EAL. Tsunami is excluded here — it is robustness-only and
    # its coverage gap would make a "dominant tsunami" state meaningless.
    indicator_cols = [f"{p}_EALT" for p in FLOOD_INDICATOR_PREFIXES]
    grp["dominant_hazard"] = grp[indicator_cols].idxmax(axis=1).str.replace("_EALT", "",
                                                                            regex=False)
    grp["dominant_hazard_label"] = grp["dominant_hazard"].map(FLOOD_HAZARD_LABELS)
    return grp.sort_values("FLOOD_EALT", ascending=False).reset_index(drop=True)


# #####################################################################
# 6  VERIFY
# #####################################################################

def verify(con: duckdb.DuckDBPyConnection, nri_path_sql: str,
           df_tract: pd.DataFrame, df_state: pd.DataFrame) -> None:
    """Independent cross-checks against the raw CSV: the 51-state total vs. the
    all-tracts (incl. territories) total should differ only by the territory
    tracts, and Florida's coastal-flood EAL recomputed from raw must match the
    rollup exactly.

    *con* is an open DuckDB connection, *nri_path_sql* the raw CSV path as SQL
    text, *df_tract* and *df_state* the two indices built from it. Asserts (raises
    AssertionError on a mismatch), prints the checks and returns nothing."""
    assert len(df_state) == 51, f"Expected 51 states+DC, got {len(df_state)}."

    # Independent recompute of the coastal + inland indicator across ALL tracts
    # (incl. territories); the 51-state rollup should differ only by the territories.
    us_incl_terr = con.execute(f"""
        SELECT SUM(COALESCE(CFLD_EALT,0)) + SUM(COALESCE(IFLD_EALT,0)) AS flood_eal_all
        FROM read_csv('{nri_path_sql}')
    """).df().iloc[0]["flood_eal_all"]
    us_51 = df_state["FLOOD_EALT"].sum()
    gap_pct = 100 * (us_incl_terr - us_51) / us_incl_terr if us_incl_terr else 0.0
    print(f"\nUS flood EAL (coastal+inland), 51 states+DC:  ${us_51:>18,.0f}")
    print(f"US flood EAL (coastal+inland), incl. terr.:   ${us_incl_terr:>18,.0f}")
    print(f"Gap (territories AS/GU/MP/PR/VI):             {gap_pct:.2f}%")

    fl_check = con.execute(f"""
        SELECT SUM(COALESCE(CFLD_EALT, 0)) AS cfld_sum
        FROM read_csv('{nri_path_sql}')
        WHERE STATEABBRV = 'FL'
    """).df().iloc[0]["cfld_sum"]
    fl_table = df_state.loc[df_state["STATEABBRV"] == "FL", "CFLD_EALT"].iloc[0]
    assert np.isclose(fl_check, fl_table), "Florida CFLD spot-check failed — aggregation bug."
    print(f"Spot-check FL coastal flooding EAL: rollup=${fl_table:,.0f}  "
          f"independent recompute=${fl_check:,.0f}  MATCH")

    # Sanity: FLOOD_EALT must equal coastal + inland, and the robustness variant
    # must equal FLOOD_EALT + tsunami, per tract.
    ind_cols   = [f"{p}_EALT" for p in FLOOD_INDICATOR_PREFIXES]
    resid = (df_tract["FLOOD_EALT"] - df_tract[ind_cols].sum(axis=1)).abs().max()
    assert resid < 1e-6, f"FLOOD_EALT != CFLD+IFLD (max resid {resid})."
    resid_r = (df_tract["FLOOD_EALT_tsun_robust"]
               - (df_tract["FLOOD_EALT"] + df_tract["TSUN_EALT"])).abs().max()
    assert resid_r < 1e-6, f"FLOOD_EALT_tsun_robust != FLOOD_EALT+TSUN (max resid {resid_r})."


# #####################################################################
# 7  MAIN
# #####################################################################

def main(allow_dirty: bool = False, force: bool = False) -> None:
    """Entry point: the NRI flood risk indicator (CFLD + IFLD), by tract and by State.

    Reads FEMA's National Risk Index tract table (data/raw/NRI_Table_CensusTracts.csv,
    a manual download), builds FLOOD_EALT = coastal + inland flood expected annual
    loss, writes data/processed/nri_flood_index_tract.parquet and
    nri_flood_index_state.parquet, verifies them against the raw file (verify) and
    writes the manifest and log.
    *allow_dirty* runs although the git tree is dirty (recorded in the manifest);
    *force* runs although a declared input is older than what it was derived from
    (the overridden inputs are recorded).
    Returns nothing."""
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    _started = time.time()
    print("Script started.")

    # Artefacts that correspond to no commit cannot support a reproducibility
    # claim; an input superseded by something it was derived from produces
    # numbers about a sample that no longer exists. Both checked before any work.
    _git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty, "08_NRI.py")
    _inputs = stage_inputs(BASE_DIR)
    _declared = core_io.validate_inputs(_inputs, BASE_DIR)
    _stale = core_io.assert_inputs_not_stale(_inputs, BASE_DIR, force, "08_NRI.py")

    if not os.path.exists(NRI_CSV_PATH):
        raise FileNotFoundError(
            f"{NRI_CSV_PATH} not found. Download the FEMA NRI Census Tract table "
            f"(format: Table/CSV) from {NRI_SOURCE_URL} and place the extracted "
            f"CSV at this path — hazards.fema.gov is not reachable from this "
            f"environment, so the download cannot be automated here."
        )

    nri_path_sql = NRI_CSV_PATH.replace("\\", "/")
    con = duckdb.connect()

    print_nan_diagnostics(con, nri_path_sql)

    df_tract = build_tract_index(con, nri_path_sql)
    df_state = build_state_rollup(df_tract)
    verify(con, nri_path_sql, df_tract, df_state)
    con.close()

    # --- summary ---
    print(f"\nNRI Flood Risk Indicator (canonical) = "
          f"{' + '.join(f'{p}_EALT' for p in FLOOD_INDICATOR_PREFIXES)}")
    print(f"Tsunami-robustness variant           = "
          f"{' + '.join(f'{p}_EALT' for p in FLOOD_ROBUST_PREFIXES)}")
    print(f"Per-tract rows: {len(df_tract):,}  |  states: {len(df_state)}  |  "
          f"US flood EAL: ${df_state['FLOOD_EALT'].sum():,.0f}/yr")
    print("\nTop 5 states by FLOOD_EALT (NRI Flood Risk Indicator):")
    for _, r in df_state.head(5).iterrows():
        print(f"  {r['STATEABBRV']:<4} ${r['FLOOD_EALT']:>15,.0f}  "
              f"({100*r['flood_us_share']:.1f}% of US flood EAL)  "
              f"dominant: {r['dominant_hazard_label']}")

    # Top 5 states by each indicator component, side by side — shows how the
    # coastal / inland rankings differ from the combined indicator.
    print("\nTop 5 states by indicator component (EALT, $/yr):")
    comp_cols = [f"{p}_EALT" for p in FLOOD_INDICATOR_PREFIXES]
    comp_top = {
        c: df_state.nlargest(5, c)[["STATEABBRV", c]].reset_index(drop=True)
        for c in comp_cols
    }
    header = "  rank  " + "".join(
        f"{FLOOD_HAZARD_LABELS[p]:<32}" for p in FLOOD_INDICATOR_PREFIXES
    )
    print(header)
    print("  " + "-" * (len(header) - 2))
    for i in range(5):
        cells = "".join(
            f"{comp_top[c].at[i, 'STATEABBRV'] + f' ${comp_top[c].at[i, c]:,.0f}':<32}"
            for c in comp_cols
        )
        print(f"  {i + 1:>4}  {cells}")

    # --- write artifacts ---
    tract_path = os.path.join(PROC_DIR, NRI_TRACT_INDEX_FILENAME)
    state_path = os.path.join(PROC_DIR, NRI_STATE_INDEX_FILENAME)
    df_tract.to_parquet(tract_path, index=False)
    df_state.to_parquet(state_path, index=False)
    print(f"\nSaved {len(df_tract):,} tracts to {NRI_TRACT_INDEX_FILENAME}")
    print(f"Saved {len(df_state)} states to {NRI_STATE_INDEX_FILENAME}")

    # The provenance record. The printed lines above say what was written, for a
    # human; they carry no digest, no git state and no environment, so they cannot
    # tie an artefact to a commit. This is the record that can — and it is what
    # makes 08 the single NRI source in a checkable sense: every consumer's
    # numbers now trace back through one manifest to one input digest.
    _manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="08_NRI.py",
        base_dir=BASE_DIR,
        input_paths=[i.path for i in _inputs if os.path.exists(i.path)],
        outputs=[core_io.project_relative(p, BASE_DIR)
                 for p in (tract_path, state_path)],
        runtime_seconds=time.time() - _started,
        git=_git,
        seed=None,          # this stage draws no randomness
        stale_inputs=_stale,
        extra={
            "role": "canonical NRI flood risk indicator (single source)",
            "declared_inputs": _declared,
            "config": {
                "indicator_prefixes": FLOOD_INDICATOR_PREFIXES,
                "robust_prefixes": FLOOD_ROBUST_PREFIXES,
                "statefips_max": STATEFIPS_MAX,
                "n_tracts": int(len(df_tract)),
                "n_states": int(len(df_state)),
            },
        },
    )
    _manifest_rel = core_io.write_manifest(
        os.path.join(RUN_ROOT, OUT_MANIFEST), _manifest, BASE_DIR)
    print(f"  {'provenance manifest':<44} {_manifest_rel}")

    print("\nScript finished.")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(
        description="Build the canonical NRI flood risk indicator (tract + state).")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. Outputs from "
                              "such a run correspond to no commit and must not be cited as "
                              "reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than something it "
                              "was derived from. The manifest records which.")
    _args = _parser.parse_args()
    # Console tee to the stage's ONE fixed log path, opened in write mode — the
    # same convention as the SQ1 stages (core_io.Tee's docstring says why one
    # fixed path per stage rather than a new filename per run).
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
