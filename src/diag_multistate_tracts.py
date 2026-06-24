"""
diag_multistate_tracts.py
--------------------------
Untersucht alle Census Tracts in nfip_sfh_analysis.parquet, die mehr als einen
distinct propertyState-Wert über ihre Policies haben.

Für jeden solchen Tract wird geprüft:
  - Welche Staaten kommen vor, mit wie vielen Policies?
  - Was liefert MODE(propertyState)?
  - Was sagt das FIPS-Präfix (= der echte Staat laut Census-Kodierung)?
  - Stimmt MODE mit dem FIPS-Präfix überein? (Falls nicht: echter Fehler)

STATE_FIPS_TO_ABBR: vollständige Tabelle aller US-Staats-FIPS-Codes.
"""

import os
import sys

import duckdb
import pandas as pd

# --- Pfad zur analysierten NFIP-Parquet-Datei ---
BASE_DIR   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NFIP_PATH  = os.path.join(BASE_DIR, "data", "processed", "nfip_sfh_analysis.parquet")

if not os.path.exists(NFIP_PATH):
    print(f"FEHLER: Datei nicht gefunden:\n  {NFIP_PATH}")
    sys.exit(1)

# FIPS -> Staatskürzel (alle 50 Staaten + DC + Territorien)
STATE_FIPS_TO_ABBR = {
    "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA",
    "08": "CO", "09": "CT", "10": "DE", "11": "DC", "12": "FL",
    "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN",
    "19": "IA", "20": "KS", "21": "KY", "22": "LA", "23": "ME",
    "24": "MD", "25": "MA", "26": "MI", "27": "MN", "28": "MS",
    "29": "MO", "30": "MT", "31": "NE", "32": "NV", "33": "NH",
    "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND",
    "39": "OH", "40": "OK", "41": "OR", "42": "PA", "44": "RI",
    "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT",
    "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI",
    "56": "WY",
    # Territorien
    "60": "AS", "66": "GU", "69": "MP", "72": "PR", "78": "VI",
}

con = duckdb.connect()

# --- Schritt 1: Tracts mit mehr als einem distinct propertyState ---
df_multi = con.execute(f"""
    SELECT
        censusTract,
        COUNT(DISTINCT propertyState)  AS n_distinct_states,
        MODE(propertyState)            AS mode_state,
        COUNT(*)                       AS total_policies
    FROM read_parquet('{NFIP_PATH}')
    GROUP BY censusTract
    HAVING COUNT(DISTINCT propertyState) > 1
    ORDER BY n_distinct_states DESC, total_policies DESC
""").df()

# Zero-Padding sicherstellen (censusTract kann numerisch gespeichert sein)
df_multi["fips11"] = df_multi["censusTract"].astype(str).str.zfill(11)
df_multi["fips_state"] = df_multi["fips11"].str[:2]
df_multi["fips_state_abbr"] = df_multi["fips_state"].map(STATE_FIPS_TO_ABBR).fillna("?")

# Stimmt MODE mit FIPS-Präfix überein?
df_multi["mode_matches_fips"] = df_multi["mode_state"] == df_multi["fips_state_abbr"]

print("=" * 80)
print(f"  Tracts mit mehr als einem distinct propertyState: {len(df_multi):,}")
print("=" * 80)

n_mismatch = (~df_multi["mode_matches_fips"]).sum()
print(f"  davon: MODE stimmt mit FIPS-Präfix überein:    {df_multi['mode_matches_fips'].sum():,}")
print(f"  davon: MODE WEICHT vom FIPS-Präfix ab (Fehler?): {n_mismatch:,}")
print()

# --- Schritt 2: Policy-Verteilung pro Staat für jeden betroffenen Tract ---
tracts_list = df_multi["censusTract"].tolist()
placeholders = ", ".join(f"'{t}'" for t in tracts_list)

df_detail = con.execute(f"""
    SELECT
        censusTract,
        propertyState,
        COUNT(*) AS n_policies
    FROM read_parquet('{NFIP_PATH}')
    WHERE censusTract IN ({placeholders})
    GROUP BY censusTract, propertyState
    ORDER BY censusTract, n_policies DESC
""").df()

df_detail["fips11"]          = df_detail["censusTract"].astype(str).str.zfill(11)
df_detail["fips_state"]      = df_detail["fips11"].str[:2]
df_detail["fips_state_abbr"] = df_detail["fips_state"].map(STATE_FIPS_TO_ABBR).fillna("?")

# Zusammenführen — nur die Tract-Metadaten aus df_multi, ohne fips_state_abbr
# (die haben wir bereits in df_detail neu abgeleitet; doppelte Spalte vermeiden)
df_joined = df_detail.merge(
    df_multi[["censusTract", "mode_state", "mode_matches_fips"]],
    on="censusTract",
)

# --- Schritt 3: Ausgabe aller betroffenen Tracts ---
print(f"{'fips11':<13} {'FIPS':>5} {'MODE':<6} {'Match':<17} {'State':<6} {'Policies':>10}  {'% of tract':>11}")
print("-" * 78)

for tract, grp in df_joined.groupby("fips11", sort=False):
    mode_st    = grp["mode_state"].iloc[0]
    fips_st    = grp["fips_state_abbr"].iloc[0]
    match_flag = "OK" if grp["mode_matches_fips"].iloc[0] else "*** MISMATCH ***"
    total      = grp["n_policies"].sum()
    for _, row in grp.iterrows():
        pct = 100 * row["n_policies"] / total
        print(f"  {tract:<13} {fips_st:>5} {mode_st:<6} {match_flag:<17} "
              f"{row['propertyState']:<6} {row['n_policies']:>10,}  {pct:>10.1f}%")
    print()

# --- Schritt 4: Zusammenfassung der Mismatches (falls vorhanden) ---
mismatches = df_multi[~df_multi["mode_matches_fips"]]
if not mismatches.empty:
    print("=" * 80)
    print("  WARNUNG: MODE weicht vom FIPS-Präfix ab bei folgenden Tracts:")
    print("=" * 80)
    for _, row in mismatches.iterrows():
        print(f"  fips11={row['fips11']}  FIPS→{row['fips_state_abbr']}  "
              f"MODE={row['mode_state']}  Policies={row['total_policies']:,}")
else:
    print("=" * 80)
    print("  Keine echten Fehler: Bei allen Tracts stimmt MODE(propertyState)")
    print("  mit dem FIPS-Präfix überein. Der Fehler liegt jeweils nur im")
    print("  propertyState-Feld einzelner Policies, nicht im Tract selbst.")
    print("=" * 80)

con.close()
