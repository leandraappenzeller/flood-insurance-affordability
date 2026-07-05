"""
diag_multistate_tracts.py
--------------------------
Examines all census tracts in nfip_sfh_analysis.parquet that carry more than
one distinct propertyState value across their policies.

For each such tract it checks:
  - Which states appear, and with how many policies?
  - What does MODE(propertyState) return?
  - What does the FIPS prefix say (= the true state per Census coding)?
  - Does MODE agree with the FIPS prefix? (If not: a genuine error.)

STATE_FIPS_TO_ABBR: complete table of all US state FIPS codes.
"""

import os
import sys

import duckdb
import pandas as pd

# --- Path to the analysed NFIP parquet file ---
BASE_DIR   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NFIP_PATH  = os.path.join(BASE_DIR, "data", "processed", "nfip_sfh_analysis.parquet")

if not os.path.exists(NFIP_PATH):
    print(f"ERROR: File not found:\n  {NFIP_PATH}")
    sys.exit(1)

# FIPS -> state abbreviation (all 50 states + DC + territories)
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
    # Territories
    "60": "AS", "66": "GU", "69": "MP", "72": "PR", "78": "VI",
}

con = duckdb.connect()

# --- Step 1: tracts with more than one distinct propertyState ---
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

# Ensure zero-padding (censusTract may be stored numerically)
df_multi["fips11"] = df_multi["censusTract"].astype(str).str.zfill(11)
df_multi["fips_state"] = df_multi["fips11"].str[:2]
df_multi["fips_state_abbr"] = df_multi["fips_state"].map(STATE_FIPS_TO_ABBR).fillna("?")

# Does MODE agree with the FIPS prefix?
df_multi["mode_matches_fips"] = df_multi["mode_state"] == df_multi["fips_state_abbr"]

print("=" * 80)
print(f"  Tracts with more than one distinct propertyState: {len(df_multi):,}")
print("=" * 80)

n_mismatch = (~df_multi["mode_matches_fips"]).sum()
print(f"  of which: MODE agrees with FIPS prefix:        {df_multi['mode_matches_fips'].sum():,}")
print(f"  of which: MODE DIFFERS from FIPS prefix (error?): {n_mismatch:,}")
print()

# --- Step 2: policy distribution per state for each affected tract ---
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

# Merge — only the tract metadata from df_multi, without fips_state_abbr
# (already re-derived in df_detail above; avoid a duplicate column)
df_joined = df_detail.merge(
    df_multi[["censusTract", "mode_state", "mode_matches_fips"]],
    on="censusTract",
)

# --- Step 3: print all affected tracts ---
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

# --- Step 4: summary of mismatches (if any) ---
mismatches = df_multi[~df_multi["mode_matches_fips"]]
if not mismatches.empty:
    print("=" * 80)
    print("  WARNING: MODE differs from the FIPS prefix for the following tracts:")
    print("=" * 80)
    for _, row in mismatches.iterrows():
        print(f"  fips11={row['fips11']}  FIPS→{row['fips_state_abbr']}  "
              f"MODE={row['mode_state']}  Policies={row['total_policies']:,}")
else:
    print("=" * 80)
    print("  No genuine errors: for every tract, MODE(propertyState) agrees")
    print("  with the FIPS prefix. The error is only in the propertyState")
    print("  field of individual policies, not in the tract itself.")
    print("=" * 80)

con.close()
