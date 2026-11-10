"""Build the NRI Flood Risk Indicator per tract and per state.

FEMA's National Risk Index (NRI) estimates, for every US census tract, the
Expected Annual Loss (EAL, $/yr) from each of 18 natural hazards. The
stage defines the project's flood index as FLOOD_EALT = CFLD_EALT +
IFLD_EALT (coastal plus inland flood; older NRI releases called IFLD
"RFLD", Riverine Flooding) and keeps both components as columns. It writes
a tract file and a state rollup, which every other stage reads instead of
re-deriving the index from the raw CSV.

Notes
-----
Run::

    python src/preprocessing/08_NRI.py [--allow-dirty] [--force]

--force exists so that every stage takes the same options; it has no
effect here, because the one input declares no upstream file the
staleness guard could compare it with. On a dirty working tree it warns,
and the manifest records the commit and the changed files.

Hurricane (HRCN) is excluded: the NRI models it as a wind hazard, with
storm surge in CFLD and hurricane rainfall in IFLD, and FEMA notes that
its loss records may still mix wind and water damage. Tsunami (TSUN) is
excluded because modelled losses exist only for ten Pacific states and
territories; its zeros elsewhere are a coverage gap that would bias a
national rank. It enters only the robustness column FLOOD_EALT_tsun_robust
(CFLD + IFLD + TSUN), which no stage reads.

CFLD rests largely on mapped zones with definitional return periods, IFLD
on modelled loss rates and observed event frequencies, so coastal and
inland shares between states also measure a method difference. EAL is
additive, so a NULL hazard EAL (FEMA: "not applicable") counts as 0; the
non-additive RISKS 0-100 index is not used. The universe is the 50 states
and DC (STATEFIPS <= 56), as for every consumer. DuckDB's parallel SUM is
not associative in floating point, so the sums are computed once here.

Inputs:

data/raw/NRI_Table_CensusTracts.csv
    Raw download.

FEMA NRI, Census Tract table; manual download (NRI_SOURCE_URL).

Outputs:

data/processed/nri_flood_index_state.parquet
    Read by 11b.
data/processed/nri_flood_index_tract.parquet
    Read by 07b, 11, 11b, 11c.
output/tables/pipeline/nri/nri_manifest.json

Log: output/logs/nri_index.log.
"""

# #####################################################################
# 1  SETUP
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
import numpy as np
import pandas as pd

import core_io
from config import PROCESSED_DATA_DIR, RAW_DATA_DIR

BASE_DIR = os.fspath(REPO_ROOT)
# The data and output root. It equals BASE_DIR unless FIA_PAIR is set; then
# data/processed, output/tables and output/logs move under the pass tree
# while BASE_DIR still identifies the repository.
RUN_ROOT: str = core_io.run_root()
RAW_DIR  = os.path.join(BASE_DIR, RAW_DATA_DIR)
PROC_DIR = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)
os.makedirs(PROC_DIR, exist_ok=True)

NRI_CSV_FILENAME = core_io.NRI_TABLE_FILENAME
NRI_CSV_PATH     = os.path.join(RAW_DIR, NRI_CSV_FILENAME)
# FEMA moved the v1.20.0 table; hazards.fema.gov now refuses connections.
NRI_SOURCE_URL   = (
    "https://www.fema.gov/about/reports-and-data/openfema/nri/v120/"
    "NRI_Table_CensusTracts.zip"
)

# Every flood-related hazard prefix kept as a component column.
FLOOD_COMPONENT_PREFIXES: list[str] = ["CFLD", "IFLD", "TSUN"]
# The NRI Flood Risk Indicator: coastal + inland only.
FLOOD_INDICATOR_PREFIXES: list[str] = ["CFLD", "IFLD"]
# The tsunami-robustness variant: coastal + inland + tsunami.
FLOOD_ROBUST_PREFIXES: list[str] = ["CFLD", "IFLD", "TSUN"]
FLOOD_HAZARD_LABELS: dict[str, str] = {
    "CFLD": "NRI Coastal Flood Risk (CFLD)",
    "IFLD": "NRI Inland Flood Risk (IFLD)",
    "TSUN": "Tsunami (TSUN)",
}

# Output file names, relative to PROCESSED_DATA_DIR.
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
    """Declare the raw NRI tract table, the only file this stage reads.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    list of core_io.StageInput
        One entry, with no depends_on.

    Notes
    -----
    The table is a downloaded FEMA release derived from nothing in the
    repository, so the staleness guard has nothing to check.
    """
    raw = os.path.join(base_dir, RAW_DATA_DIR)
    return [core_io.StageInput(
        path=os.path.join(raw, NRI_CSV_FILENAME),
        produced_by="(downloaded from FEMA NRI v1.20.0 — see NRI_SOURCE_URL)",
    )]

# 50 states + DC are STATEFIPS 01..56; territory codes 60/66/69/72/78 are all
# above 56, so one bound excludes them.
STATEFIPS_MAX = 56


# #####################################################################
# 3  NaN DIAGNOSTICS
# #####################################################################

def print_nan_diagnostics(con: duckdb.DuckDBPyConnection, nri_path_sql: str) -> None:
    """Print the count of NULL EALs per flood hazard before they become 0.

    A NULL EAL means the hazard does not apply to the tract, not missing
    data; printing the counts makes that treatment visible. Tsunami's high
    NULL share is its coverage gap.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    nri_path_sql : str
        Path of the raw NRI CSV, with forward slashes for SQL.
    """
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
    """Build the per-tract NRI Flood Risk Indicator for 50 states and DC.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    nri_path_sql : str
        Path of the raw NRI CSV, with forward slashes for SQL.

    Returns
    -------
    pandas.DataFrame
        One row per tract, sorted by fips11: fips11 (11 characters),
        state_fips (2 characters), STATEABBRV, STATE, the CFLD, IFLD and
        TSUN EALs (NULL as 0), FLOOD_EALT, FLOOD_EALT_tsun_robust,
        POPULATION and the national percentile ranks (0-100) of the two
        flood sums.

    Notes
    -----
    POPULATION is not a flood quantity, and no stage reads it: every
    consumer of the tract file reads only fips11 and FLOOD_EALT. It passes
    through unchanged, so a NULL stays NULL.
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

    # Flood EAL has a point mass at exactly zero (no modelled flood exposure);
    # rank(pct) gives those ties their average percentile, as intended.
    df["flood_pctl_national"] = df["FLOOD_EALT"].rank(pct=True) * 100.0
    df["flood_pctl_national_tsun_robust"] = df["FLOOD_EALT_tsun_robust"].rank(pct=True) * 100.0
    return df


# #####################################################################
# 5  STATE-LEVEL ROLLUP
# #####################################################################

def build_state_rollup(df_tract: pd.DataFrame) -> pd.DataFrame:
    """Roll the per-tract indicator up to the 50 states and DC.

    Parameters
    ----------
    df_tract : pandas.DataFrame
        Output of `build_tract_index`.

    Returns
    -------
    pandas.DataFrame
        One row per state, sorted by FLOOD_EALT descending: the component
        EAL sums, FLOOD_EALT, FLOOD_EALT_tsun_robust, n_tracts,
        FLOOD_EALT_per_tract, the US share and rank, and the dominant
        indicator hazard with its label.

    Notes
    -----
    FLOOD_EALT_per_tract normalises for size, because a state total partly
    reflects its tract count. 11b reads the rollup for the state comparison
    of Appendix G.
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
    # The dominant hazard is the indicator component with the largest state
    # EAL. Tsunami's coverage gap would make a "dominant tsunami" state
    # meaningless.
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
    """Cross-check the two indices against the raw CSV and print the checks.

    The check prints the gap between the 51-unit total and the total over
    all tracts including territories, recomputes Florida's CFLD EAL from
    the raw file, and checks that FLOOD_EALT and FLOOD_EALT_tsun_robust
    equal their component sums per tract.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    nri_path_sql : str
        Path of the raw NRI CSV, with forward slashes for SQL.
    df_tract : pandas.DataFrame
        Output of `build_tract_index`.
    df_state : pandas.DataFrame
        Output of `build_state_rollup`.

    Raises
    ------
    AssertionError
        If the state count is not 51 or a check fails.
    """
    assert len(df_state) == 51, f"Expected 51 states+DC, got {len(df_state)}."

    # Recompute coastal + inland over all tracts, territories included; the
    # gap to the 51-unit rollup is the territories.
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
    """Run the stage: build, verify and write both indices and the manifest.

    Parameters
    ----------
    allow_dirty : bool, default False
        Mark the run as deliberately dirty in the manifest; the run is not refused.
    force : bool, default False
        Accepted so that every stage takes the same options. It has no
        effect here, because the one input declares no depends_on.

    Raises
    ------
    FileNotFoundError
        If the raw NRI CSV is absent; it must be downloaded by hand.
    """
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    _started = time.time()
    print("Script started.")

    # Checked before validate_inputs, so that a missing CSV gets the
    # download instructions rather than the generic missing-input message.
    if not os.path.exists(NRI_CSV_PATH):
        raise FileNotFoundError(
            f"{NRI_CSV_PATH} not found. Download the FEMA NRI Census Tract table "
            f"(format: Table/CSV) from {NRI_SOURCE_URL} and place the extracted "
            f"CSV at this path. FEMA's download hosts often refuse scripted clients "
            f"(HTTP 403), so the download is manual."
        )

    # Outputs from no commit cannot be reproduced, and a superseded input
    # describes a sample that no longer exists; both are checked first.
    _git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty, "08_NRI.py")
    _inputs = stage_inputs(BASE_DIR)
    _declared = core_io.validate_inputs(_inputs, BASE_DIR)
    _stale = core_io.assert_inputs_not_stale(_inputs, BASE_DIR, force, "08_NRI.py")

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

    # Top 5 states by each component, side by side, to show how the coastal
    # and inland rankings differ from the combined indicator.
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

    # The printed lines carry no digest, git state or environment; the
    # manifest ties every consumer's NRI numbers to one input digest.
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
                         help="mark the run as deliberately dirty in the manifest; the "
                              "run is not refused. Results from such a run correspond to no "
                              "commit and must not be cited as reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="accepted so that every stage takes the same options; no "
                              "effect here, because the input declares no upstream file.")
    _args = _parser.parse_args()
    # Tee the console to the stage's one fixed log path (see core_io.Tee).
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
