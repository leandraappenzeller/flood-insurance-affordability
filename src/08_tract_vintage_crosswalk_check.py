"""
08_TRACT_VINTAGE_CROSSWALK_CHECK.PY — Verify the "vintage mismatch" category
against the Census Bureau's own 2020-to-2010 tract relationship file
==============================================================================
INPUT:  data/processed/fiar_unmatched_tracts.csv          (07_fiar.py, Step D)
        data/raw/tab20_tract20_tract10_natl.txt           (Census Bureau
                     2020-to-2010 census tract relationship file — downloaded
                     manually, see CROSSWALK_SOURCE_URL below)
OUTPUT: console report only (no files written)

07_fiar.py's diagnose_unmatched_tracts() (Step D) classifies most ACS-match
failures as "vintage": the NFIP tract carries a 2010 Census tract code that
the ACS 2020-boundary tract universe no longer recognises. That
classification is inferred from the FIPS code alone (valid 5-digit county
prefix, invalid 11-digit tract suffix). This script checks it against ground
truth instead: the Census Bureau's own published crosswalk between every
2010 tract and the 2020 tract(s) it became.

For each tract classified "vintage", this script checks which column(s) of
the relationship file it appears in:
  - GEOID_TRACT_10 only  -- confirmed: a genuinely retired 2010 code. The
                             expected, dominant outcome.
  - GEOID_TRACT_20 only  -- RED FLAG: this would mean the code is actually a
                             still-valid 2020 tract, contradicting the
                             "vintage" label entirely. Checked on every run;
                             none have ever been found.
  - both columns         -- the code is valid AND unchanged across 2010 and
                             2020. Not a vintage mismatch at all, even though
                             07_fiar.py classified it as one (its
                             classifier only knows "is the county valid", not
                             "did THIS exact tract code change" — it cannot
                             see the crosswalk). Reported individually, never
                             folded into the "confirmed" count.
  - neither column       -- unexplained.

KNOWN OUTLIER (documented here so it is never silently lost): tract
36103146105 (Suffolk County, NY; 12 NFIP policies) falls in the "both
columns" case in BOTH 2023 and 2024 — verified 2026-06-19. Its 2010 and 2020
boundaries are identical, so it is not a vintage mismatch; why it is absent
from raw acs_B19013_{year}.parquet is unidentified (possibly zero ACS
population for this tract, possibly an upstream 04_acs_data_load.py gap —
not investigated further, since 12 policies has no material effect on the
analysis). This makes the true confirmation rate 3,552/3,553 (2023) and
3,549/3,550 (2024) -- 99.97%, not a clean 100%.

This script is verification-only. It does NOT implement the "rescue" idea
(area-weighted-averaging the successor tracts' ACS income to recover a value
for the retired 2010 code) — that is a separate, larger decision, left open
for later.

CROSSWALK_SOURCE_URL is a plain census.gov download (no access restriction
encountered); the ~18.7 MB file is just not committed to the repo (data/ is
gitignored) — download it once and place it at CROSSWALK_PATH if missing.
"""

# =============================================================
# SETUP
# =============================================================
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import RAW_DATA_DIR, PROCESSED_DATA_DIR

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR  = os.path.join(BASE_DIR, RAW_DATA_DIR)
PROC_DIR = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)

UNMATCHED_PATH = os.path.join(PROC_DIR, "fiar_unmatched_tracts.csv")

CROSSWALK_FILENAME = "tab20_tract20_tract10_natl.txt"
CROSSWALK_PATH      = os.path.join(RAW_DIR, CROSSWALK_FILENAME)
CROSSWALK_SOURCE_URL = (
    "https://www2.census.gov/geo/docs/maps-data/data/rel2020/tract/"
    "tab20_tract20_tract10_natl.txt"
)

print("Script started.")

if not os.path.exists(UNMATCHED_PATH):
    raise FileNotFoundError(
        f"{UNMATCHED_PATH} not found. Run 07_fiar.py first to generate it."
    )
if not os.path.exists(CROSSWALK_PATH):
    raise FileNotFoundError(
        f"{CROSSWALK_PATH} not found. Download the Census Bureau 2020-to-2010 "
        f"tract relationship file (national, pipe-delimited .txt, ~18.7 MB) "
        f"from {CROSSWALK_SOURCE_URL} and place it at this path."
    )


# =============================================================
# LOAD
# =============================================================

df_unmatched = pd.read_csv(UNMATCHED_PATH, dtype={"fips11": str})
df_unmatched["fips11"] = df_unmatched["fips11"].str.zfill(11)

rel = pd.read_csv(CROSSWALK_PATH, sep="|", dtype=str)
rel["GEOID_TRACT_10"] = rel["GEOID_TRACT_10"].str.zfill(11)
rel["GEOID_TRACT_20"] = rel["GEOID_TRACT_20"].str.zfill(11)
rel["AREALAND_PART"]  = rel["AREALAND_PART"].astype(float)

print(f"\nRelationship file: {len(rel):,} rows, "
      f"{rel['GEOID_TRACT_10'].nunique():,} distinct 2010 tracts, "
      f"{rel['GEOID_TRACT_20'].nunique():,} distinct 2020 tracts.")


# =============================================================
# VERIFY — for each year, which column(s) of the crosswalk does each
# "vintage" tract appear in? See the module docstring for what each
# of the four outcomes means and the one known, documented outlier.
# =============================================================

geoid_10_set = set(rel["GEOID_TRACT_10"])
geoid_20_set = set(rel["GEOID_TRACT_20"])

for year in sorted(df_unmatched["year"].unique()):
    vintage = df_unmatched[(df_unmatched["year"] == year) & (df_unmatched["category"] == "vintage")]
    vintage_fips = set(vintage["fips11"])

    retired_only = vintage_fips & geoid_10_set - geoid_20_set  # confirmed vintage mismatch
    current_only = vintage_fips & geoid_20_set - geoid_10_set  # red flag — should be empty
    unchanged    = vintage_fips & geoid_10_set & geoid_20_set  # valid + unchanged — not a vintage mismatch
    unexplained  = vintage_fips - geoid_10_set - geoid_20_set  # not found anywhere

    print(f"\n{'=' * 70}\n{year} — {len(vintage_fips):,} tracts classified 'vintage'\n{'=' * 70}")
    print(f"  Confirmed retired 2010 code (GEOID_TRACT_10 only): "
          f"{len(retired_only):,} / {len(vintage_fips):,} "
          f"({100 * len(retired_only) / len(vintage_fips):.2f}%)")

    if unchanged:
        for code in sorted(unchanged):
            row = vintage[vintage["fips11"] == code].iloc[0]
            print(f"  OUTLIER: {code} ({row['propertyState']}, {int(row['n_policies'])} policies) — "
                  f"boundary unchanged 2010->2020, so this is NOT a vintage mismatch despite the "
                  f"label; real cause unidentified. Excluded from the confirmed count above.")

    if current_only:
        print(f"  WARNING: {len(current_only):,} codes found ONLY as a CURRENT 2020 GEOID — "
              f"contradicts the 'vintage' label. Investigate before trusting this classification.")
        print(f"    Sample: {sorted(current_only)[:10]}")

    if unexplained:
        print(f"  NOT found in the crosswalk at all (unexplained): {len(unexplained):,}")
        print(f"    Sample: {sorted(unexplained)[:10]}")

    # How many 2020-vintage successor tracts does each confirmed code map to?
    sub = rel[rel["GEOID_TRACT_10"].isin(retired_only)]
    n_targets = sub.groupby("GEOID_TRACT_10")["GEOID_TRACT_20"].nunique()
    print(f"\n  Successor-tract count per confirmed retired code:")
    print(n_targets.value_counts().sort_index().rename("n_old_codes").to_string())

    # For codes with >1 successor, the area share of the largest single piece
    # (relevant if an area-weighted average is implemented later).
    multi = n_targets[n_targets > 1].index
    if len(multi):
        sub_multi = sub[sub["GEOID_TRACT_10"].isin(multi)].copy()
        sub_multi["share"] = sub_multi.groupby("GEOID_TRACT_10")["AREALAND_PART"].transform(
            lambda x: x / x.sum()
        )
        max_share = sub_multi.groupby("GEOID_TRACT_10")["share"].max()
        print(f"\n  Largest successor's land-area share, for the "
              f"{len(multi):,} codes split into >1 tract:")
        print(f"    mean={max_share.mean():.3f}  median={max_share.median():.3f}  "
              f"min={max_share.min():.3f}  max={max_share.max():.3f}")

print("\nScript finished.")
