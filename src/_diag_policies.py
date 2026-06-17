"""Diagnostic: policy-count changes 2023→2024 and what the filters remove."""
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import YEARS, PROCESSED_DATA_DIR, MIN_POLICIES_PER_TRACT
import numpy as np
import pandas as pd
import duckdb

proc_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), PROCESSED_DATA_DIR)
nfip_path = os.path.join(proc_dir, "nfip_sfh_analysis.parquet")
con = duckdb.connect()

# ── Aggregate both years (policy count per tract) ────────────────────────────
dfs = {}
for year in YEARS:
    q = f"""
    SELECT censusTract AS fips11, COUNT(*) AS n_policies
    FROM read_parquet('{nfip_path}')
    WHERE policyEffectiveDate  <= '{year}-12-31'
      AND policyTerminationDate >= '{year}-01-01'
    GROUP BY censusTract
    """
    df = con.execute(q).df()
    df["fips11"] = df["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    dfs[year] = df

df23 = dfs[2023].rename(columns={"n_policies": "n_2023"})
df24 = dfs[2024].rename(columns={"n_policies": "n_2024"})
merged = df23.merge(df24, on="fips11", how="outer").fillna(0)
merged["n_2023"] = merged["n_2023"].astype(int)
merged["n_2024"] = merged["n_2024"].astype(int)

# Cross-year filter flag
valid = (
    set(merged.loc[merged["n_2023"] >= MIN_POLICIES_PER_TRACT, "fips11"]) |
    set(merged.loc[merged["n_2024"] >= MIN_POLICIES_PER_TRACT, "fips11"])
)
merged["passes_C"] = merged["fips11"].isin(valid)

sep = "=" * 65

# ── 1. Policy counts at each stage ──────────────────────────────────────────
print(f"\n{sep}")
print("POLICY COUNTS AT EACH STAGE")
print(sep)
print(f"{'':30} {'2023':>10} {'2024':>10} {'Diff':>10}")
print("-" * 65)
raw23, raw24 = merged.n_2023.sum(), merged.n_2024.sum()
print(f"{'Raw (all tracts):':<30} {raw23:>10,} {raw24:>10,} {raw24-raw23:>+10,}")

kept    = merged[merged.passes_C]
rem     = merged[~merged.passes_C]
k23, k24 = kept.n_2023.sum(), kept.n_2024.sum()
r23, r24 = rem.n_2023.sum(),  rem.n_2024.sum()
print(f"{'After filter C (kept):':<30} {k23:>10,} {k24:>10,} {k24-k23:>+10,}")
print(f"{'  (removed by C):':<30} {r23:>10,} {r24:>10,} {r24-r23:>+10,}")

# ── 2. Tract overlap ─────────────────────────────────────────────────────────
print(f"\n{sep}")
print("TRACT OVERLAP")
print(sep)
only23 = merged[(merged.n_2023 > 0) & (merged.n_2024 == 0)]
only24 = merged[(merged.n_2023 == 0) & (merged.n_2024 > 0)]
both   = merged[(merged.n_2023 > 0) & (merged.n_2024 > 0)]
print(f"Tracts only in 2023:    {len(only23):>6,}  |  {only23.n_2023.sum():>9,} policies")
print(f"Tracts only in 2024:    {len(only24):>6,}  |  {only24.n_2024.sum():>9,} policies")
print(f"Tracts in BOTH years:   {len(both):>6,}  |  2023={both.n_2023.sum():,}  2024={both.n_2024.sum():,}  diff={both.n_2024.sum()-both.n_2023.sum():+,}")

# ── 3. Only-2023 tracts: how many pass/fail filter C? ────────────────────────
print(f"\n{sep}")
print("TRACTS ONLY IN 2023 (0 policies in 2024)")
print(sep)
pass23 = only23[only23.n_2023 >= MIN_POLICIES_PER_TRACT]
fail23 = only23[only23.n_2023 <  MIN_POLICIES_PER_TRACT]
print(f"  Pass filter C (>=10): {len(pass23):>5,} tracts  {pass23.n_2023.sum():>8,} policies  → KEPT in analysis")
print(f"  Fail filter C (< 10): {len(fail23):>5,} tracts  {fail23.n_2023.sum():>8,} policies  → REMOVED")
print(f"  Size distribution of passing tracts:")
for label, lo, hi in [("10–49",10,50),("50–99",50,100),("100–499",100,500),("500+",500,int(9e9))]:
    s = pass23[(pass23.n_2023 >= lo) & (pass23.n_2023 < hi)]
    if len(s): print(f"    {label:<10}: {len(s):>4,} tracts  {s.n_2023.sum():>8,} policies")

# ── 4. Only-2024 tracts ──────────────────────────────────────────────────────
print(f"\n{sep}")
print("TRACTS ONLY IN 2024 (0 policies in 2023)")
print(sep)
pass24 = only24[only24.n_2024 >= MIN_POLICIES_PER_TRACT]
fail24 = only24[only24.n_2024 <  MIN_POLICIES_PER_TRACT]
print(f"  Pass filter C (>=10): {len(pass24):>5,} tracts  {pass24.n_2024.sum():>8,} policies  → KEPT")
print(f"  Fail filter C (< 10): {len(fail24):>5,} tracts  {fail24.n_2024.sum():>8,} policies  → REMOVED")

# ── 5. Year-over-year change for tracts in BOTH years ────────────────────────
print(f"\n{sep}")
print("YEAR-OVER-YEAR CHANGE (tracts present in both years)")
print(sep)
both = both.copy()
both["delta"]   = both.n_2024 - both.n_2023
both["pct_chg"] = (both.delta / both.n_2023 * 100).round(1)
buckets = [
    ("lost > 50%",     -1e9, -50),
    ("lost 10–50%",     -50, -10),
    ("stable ±10%",     -10,  10),
    ("gained 10–50%",    10,  50),
    ("gained > 50%",     50, 1e9),
]
print(f"  {'Bucket':<18} {'Tracts':>7} {'2023 policies':>14} {'2024 policies':>14} {'Delta':>10}")
print("  " + "-" * 65)
for label, lo, hi in buckets:
    s = both[(both.pct_chg > lo) & (both.pct_chg <= hi)]
    print(f"  {label:<18} {len(s):>7,} {s.n_2023.sum():>14,} {s.n_2024.sum():>14,} {s.delta.sum():>+10,}")

# ── 6. Are the only-2023 tracts likely 2010-vintage codes? ───────────────────
print(f"\n{sep}")
print("ARE 'ONLY-2023' TRACTS LIKELY 2010-VINTAGE FIPS CODES?")
print(sep)
acs_path23 = os.path.join(proc_dir, "acs_analysis_2023.parquet")
acs_fips = set(pd.read_parquet(acs_path23, columns=["fips11"])["fips11"].astype(str).str.zfill(11))
only23_pass = pass23.copy()
only23_pass["in_acs"] = only23_pass["fips11"].isin(acs_fips)
in_acs  = only23_pass[only23_pass.in_acs]
out_acs = only23_pass[~only23_pass.in_acs]
print(f"  Passing-filter only-2023 tracts with ACS match:    {len(in_acs):>4,} tracts  {in_acs.n_2023.sum():>8,} policies")
print(f"  Passing-filter only-2023 tracts WITHOUT ACS match: {len(out_acs):>4,} tracts  {out_acs.n_2023.sum():>8,} policies")
print(f"  → tracts without ACS match are likely 2010-vintage FIPS (dropped by filter D)")

print("\nDone.")
