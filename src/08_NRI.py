"""
08_NRI.PY — FEMA National Risk Index flood index (SINGLE canonical source)
==========================================================================
The ONE place the flood index is built. FEMA's National Risk Index (NRI)
estimates, for every US census tract, the Expected Annual Loss (EAL, $/yr) from
each of 18 natural hazards. This script defines the project's canonical flood
index as the sum of the three purely flood-related hazards and writes it once as
a reusable artifact; every other script that needs a tract's flood risk reads
that artifact instead of re-deriving it from the raw CSV with its own hazard list
(which had drifted — see CANONICAL DEFINITION).

CANONICAL DEFINITION
--------------------
    FLOOD_EALT = CFLD_EALT + IFLD_EALT + TSUN_EALT
        CFLD = Coastal Flooding — ocean / storm surge
        IFLD = Inland Flooding  — rivers, streams, heavy rain
               (older NRI releases called this RFLD "Riverine Flooding")
        TSUN = Tsunami
The three components are kept as columns, so a consumer that wants a subset
(e.g. coastal+inland only) can reconstruct it — but FLOOD_EALT (all three) is
the canonical index used across the project.

Hurricane (HRCN) is deliberately excluded: FEMA reports HRCN as a single EAL that
mixes wind with storm-surge (flood) damage and does not split them, so it is not
a clean flood figure — the flood-relevant part of hurricane risk is already in
CFLD (storm surge = coastal flooding) and IFLD (hurricane rainfall = inland).

EAL is additive, so a NULL hazard EAL means "no such exposure" and is COALESCEd
to 0 before summing (FEMA marks it "not applicable"). The RISKS 0-100 index is
NOT additive and is not part of this index.

UNIVERSE: the 51 standard analysis states (50 states + DC; STATEFIPS <= 56). US
territories (AS/GU/MP/PR/VI) are excluded — same universe as every consumer, and
what keeps the national percentile well-defined.

INPUT
-----
  data/raw/NRI_Table_CensusTracts.csv           FEMA NRI, Census Tract table
      (manual download — hazards.fema.gov is not reachable from this
      environment; see NRI_SOURCE_URL below for the download link)

OUTPUT
------
  data/processed/nri_flood_index_tract.parquet  one row per tract — the core
      reusable artifact: fips11, state_fips, STATEABBRV, STATE, the three
      component EALs, FLOOD_EALT (canonical), and flood_pctl_national (0-100)
  data/processed/nri_flood_index_state.parquet  one row per state (51+DC):
      component sums, FLOOD_EALT, n_tracts, FLOOD_EALT_per_tract, US share/rank,
      dominant flood hazard — convenience rollup for state-level consumers

CONSUMERS TO REPOINT AT THESE ARTIFACTS (later steps)
-----------------------------------------------------
  * 11_SQ3_comparison.py's load_fema_nri_state_eal (the FL/AZ subquestion): could
    read nri_flood_index_state.parquet (state_abbr = STATEABBRV, FLOOD_EALT,
    n_tracts, FLOOD_EALT_per_tract) instead of re-scanning the raw CSV.
  * 12_SQ4_equity.py (incl. its poverty-share illustration): currently uses CFLD+IFLD
    only — repointing to FLOOD_EALT adds the (small) tsunami component, per the
    canonical definition above.

DROPPED in the SQ1-SQ4 restructure (were descriptive NRI/flood reports):
  * 11_fema_nri_flood_risk.py — RISKR-rating / AFREQ / xlsx state report; its
    reusable state rollup is superseded by nri_flood_index_state.parquet.
  * 12_nfip_flood_risk_distribution.py — NFIP ratedFloodZone (SFHA) distribution.
  * 13_coastal_inland_comparison.py — its coastal-vs-inland FIAR test now lives
    in 11_SQ3_comparison.py PART 2.
"""

# =============================================================
# SETUP
# =============================================================
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import RAW_DATA_DIR, PROCESSED_DATA_DIR

import numpy as np
import pandas as pd
import duckdb

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR  = os.path.join(BASE_DIR, RAW_DATA_DIR)
PROC_DIR = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)
os.makedirs(PROC_DIR, exist_ok=True)

NRI_CSV_FILENAME = "NRI_Table_CensusTracts.csv"
NRI_CSV_PATH     = os.path.join(RAW_DIR, NRI_CSV_FILENAME)
NRI_SOURCE_URL   = (
    "https://hazards.fema.gov/nri/Content/StaticDocuments/DataDownload//"
    "NRI_Table_CensusTracts/NRI_Table_CensusTracts.zip"
)

# The three flood-related hazard prefixes summed into the canonical index.
# IFLD is the current FEMA name for what older NRI versions called RFLD.
FLOOD_HAZARD_PREFIXES: list[str] = ["CFLD", "IFLD", "TSUN"]
FLOOD_HAZARD_LABELS: dict[str, str] = {
    "CFLD": "Coastal Flooding (CFLD)",
    "IFLD": "Inland Flooding (IFLD)",
    "TSUN": "Tsunami (TSUN)",
}

# Output artifact filenames (relative to PROCESSED_DATA_DIR).
NRI_TRACT_INDEX_FILENAME = "nri_flood_index_tract.parquet"
NRI_STATE_INDEX_FILENAME = "nri_flood_index_state.parquet"

# Standard analysis universe: 50 states + DC. STATEFIPS 01..56 (territory codes
# 60/66/69/72/78 are all > 56), so a single numeric bound cleanly excludes them.
STATEFIPS_MAX = 56


# =============================================================
# NaN DIAGNOSTICS
# =============================================================

def print_nan_diagnostics(con: duckdb.DuckDBPyConnection, nri_path_sql: str) -> None:
    """Report how many tracts carry a NULL ('not applicable') EAL per flood
    hazard BEFORE it is COALESCEd to $0. A NULL EAL is a real observation (the
    hazard does not apply to that tract), not missing data — this makes the
    treatment explicit and auditable rather than silent."""
    null_select = ",\n        ".join(
        f"SUM(CASE WHEN {p}_EALT IS NULL THEN 1 ELSE 0 END) AS {p}_EALT_null"
        for p in FLOOD_HAZARD_PREFIXES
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
    for p in FLOOD_HAZARD_PREFIXES:
        n_null = int(row[f"{p}_EALT_null"])
        pct = 100 * n_null / n_total if n_total else 0.0
        print(f"  {p}_EALT: {n_null:,} NaN ({pct:.1f}% of tracts) — "
              f"treated as $0 EAL for that hazard in that tract.")


# =============================================================
# TRACT-LEVEL INDEX
# =============================================================

def build_tract_index(con: duckdb.DuckDBPyConnection, nri_path_sql: str) -> pd.DataFrame:
    """Build the canonical per-tract flood index (50 states + DC).

    Returns one row per tract: fips11 (11-char), state_fips (2-char),
    STATEABBRV, STATE, the three component EALs (NaN -> 0), FLOOD_EALT (their
    sum = canonical index), and flood_pctl_national (percentile rank of
    FLOOD_EALT across the whole 51-state universe, 0-100).
    """
    comp_select = ",\n        ".join(
        f"COALESCE({p}_EALT, 0) AS {p}_EALT" for p in FLOOD_HAZARD_PREFIXES
    )
    flood_sum_sql = " + ".join(f"COALESCE({p}_EALT, 0)" for p in FLOOD_HAZARD_PREFIXES)
    df = con.execute(f"""
        SELECT
            lpad(CAST(TRACTFIPS AS VARCHAR), 11, '0') AS fips11,
            lpad(CAST(STATEFIPS AS VARCHAR),  2, '0') AS state_fips,
            STATEABBRV,
            STATE,
            {comp_select},
            {flood_sum_sql} AS FLOOD_EALT
        FROM read_csv('{nri_path_sql}')
        WHERE CAST(STATEFIPS AS INTEGER) <= {STATEFIPS_MAX}
        ORDER BY fips11
    """).df()

    # National percentile of the canonical index. Flood EAL has an exact-zero
    # point mass (tracts with no modelled flood exposure); rank(pct) assigns
    # those tied ranks the average percentile, which is the intended behaviour.
    df["flood_pctl_national"] = df["FLOOD_EALT"].rank(pct=True) * 100.0
    return df


# =============================================================
# STATE-LEVEL ROLLUP
# =============================================================

def build_state_rollup(df_tract: pd.DataFrame) -> pd.DataFrame:
    """Roll the per-tract index up to state level (51 states + DC).

    One row per state: the three component EAL sums, FLOOD_EALT (sum), n_tracts,
    FLOOD_EALT_per_tract (size-normalised — the state TOTAL is partly just a
    function of how many tracts a state has), each state's share and rank in the
    US flood-EAL distribution, and the dominant flood hazard. Directly serves the
    state-level consumers (the FL/AZ subquestion's NRI loader in 11_SQ3_comparison.py).
    """
    comp_cols = [f"{p}_EALT" for p in FLOOD_HAZARD_PREFIXES]
    agg = {c: "sum" for c in comp_cols}
    grp = (
        df_tract.groupby(["STATEABBRV", "STATE", "state_fips"], as_index=False)
        .agg({**agg, "FLOOD_EALT": "sum", "fips11": "count"})
        .rename(columns={"fips11": "n_tracts"})
    )
    grp["FLOOD_EALT_per_tract"] = grp["FLOOD_EALT"] / grp["n_tracts"]
    grp["flood_us_share"] = grp["FLOOD_EALT"] / grp["FLOOD_EALT"].sum()
    grp["flood_us_rank"]  = grp["FLOOD_EALT"].rank(ascending=False, method="min").astype(int)
    # Dominant flood hazard = the component with the largest state-level EAL.
    grp["dominant_hazard"] = grp[comp_cols].idxmax(axis=1).str.replace("_EALT", "", regex=False)
    grp["dominant_hazard_label"] = grp["dominant_hazard"].map(FLOOD_HAZARD_LABELS)
    return grp.sort_values("FLOOD_EALT", ascending=False).reset_index(drop=True)


# =============================================================
# VERIFY
# =============================================================

def verify(con: duckdb.DuckDBPyConnection, nri_path_sql: str,
           df_tract: pd.DataFrame, df_state: pd.DataFrame) -> None:
    """Independent cross-checks against the raw CSV: the 51-state total vs. the
    all-tracts (incl. territories) total should differ only by the territory
    tracts, and Florida's coastal-flood EAL recomputed from raw must match the
    rollup exactly."""
    assert len(df_state) == 51, f"Expected 51 states+DC, got {len(df_state)}."

    us_incl_terr = con.execute(f"""
        SELECT SUM(COALESCE(CFLD_EALT,0)) + SUM(COALESCE(IFLD_EALT,0)) +
               SUM(COALESCE(TSUN_EALT,0)) AS flood_eal_all
        FROM read_csv('{nri_path_sql}')
    """).df().iloc[0]["flood_eal_all"]
    us_51 = df_state["FLOOD_EALT"].sum()
    gap_pct = 100 * (us_incl_terr - us_51) / us_incl_terr if us_incl_terr else 0.0
    print(f"\nUS flood EAL, 51 states+DC:        ${us_51:>18,.0f}")
    print(f"US flood EAL, incl. territories:   ${us_incl_terr:>18,.0f}")
    print(f"Gap (territories AS/GU/MP/PR/VI):  {gap_pct:.2f}%")

    fl_check = con.execute(f"""
        SELECT SUM(COALESCE(CFLD_EALT, 0)) AS cfld_sum
        FROM read_csv('{nri_path_sql}')
        WHERE STATEABBRV = 'FL'
    """).df().iloc[0]["cfld_sum"]
    fl_table = df_state.loc[df_state["STATEABBRV"] == "FL", "CFLD_EALT"].iloc[0]
    assert np.isclose(fl_check, fl_table), "Florida CFLD spot-check failed — aggregation bug."
    print(f"Spot-check FL coastal flooding EAL: rollup=${fl_table:,.0f}  "
          f"independent recompute=${fl_check:,.0f}  MATCH")

    # Sanity: FLOOD_EALT must equal the sum of its three components per tract.
    comp_cols = [f"{p}_EALT" for p in FLOOD_HAZARD_PREFIXES]
    resid = (df_tract["FLOOD_EALT"] - df_tract[comp_cols].sum(axis=1)).abs().max()
    assert resid < 1e-6, f"FLOOD_EALT != CFLD+IFLD+TSUN (max resid {resid})."


# =============================================================
# MAIN
# =============================================================

def main() -> None:
    print("Script started.")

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
    print(f"\nCanonical flood index = {' + '.join(f'{p}_EALT' for p in FLOOD_HAZARD_PREFIXES)}")
    print(f"Per-tract rows: {len(df_tract):,}  |  states: {len(df_state)}  |  "
          f"US flood EAL: ${df_state['FLOOD_EALT'].sum():,.0f}/yr")
    print("\nTop 5 states by FLOOD_EALT:")
    for _, r in df_state.head(5).iterrows():
        print(f"  {r['STATEABBRV']:<4} ${r['FLOOD_EALT']:>15,.0f}  "
              f"({100*r['flood_us_share']:.1f}% of US flood EAL)  "
              f"dominant: {r['dominant_hazard_label']}")

    # --- write artifacts ---
    tract_path = os.path.join(PROC_DIR, NRI_TRACT_INDEX_FILENAME)
    state_path = os.path.join(PROC_DIR, NRI_STATE_INDEX_FILENAME)
    df_tract.to_parquet(tract_path, index=False)
    df_state.to_parquet(state_path, index=False)
    print(f"\nSaved {len(df_tract):,} tracts to {NRI_TRACT_INDEX_FILENAME}")
    print(f"Saved {len(df_state)} states to {NRI_STATE_INDEX_FILENAME}")

    print("\nScript finished.")


if __name__ == "__main__":
    main()
