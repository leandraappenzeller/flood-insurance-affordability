"""
14_ILLUSTRATION.PY — Concrete numbers & examples for the thesis storyline
=========================================================================
INPUT:  data/processed/nfip_sfh_analysis.parquet  (03_nfip_filters_applied.py)
OUTPUT: console only (no files) — copy the printed figures into the write-up.

A scratch/reporting script that surfaces absolute numbers and illustrative
examples to anchor the narrative (e.g. "the highest-premium tract pays $X").
Add one self-contained block per storyline point; nothing here feeds the
downstream pipeline.

Blocks:
  1. Top-N census tracts by MEDIAN premium (policyCost). Reported both raw
     (no policy-count floor -- dominated by 1-4 policy tracts whose "median" is
     one or two contracts) and with a >= MIN_POLICIES floor, which is the
     defensible "highest-premium tracts" list.
"""

# %%
# =============================================================
# SETUP
# =============================================================
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import PROCESSED_DATA_DIR, RAW_DATA_DIR, YEARS

import duckdb
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)
RAW_DIR  = os.path.join(BASE_DIR, RAW_DATA_DIR)
NFIP_PATH = os.path.join(PROC_DIR, "nfip_sfh_analysis.parquet").replace("\\", "/")

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)

print("Script started.")


# %%
# =============================================================
# BLOCK 1: top census tracts by median premium (policyCost)
# =============================================================
# The premium is policyCost. Median is taken per censusTract over every in-force
# policy row in the analysis file. A policy-count floor matters a lot here: most
# of the raw top tracts carry only 1-4 policies, so their median is essentially a
# single contract -- cite the >= floor list instead.

TOP_N = 10


def top_tracts_by_median_premium(min_policies: int = 1, top_n: int = TOP_N,
                                 year: "int | None" = None) -> pd.DataFrame:
    """Top *top_n* census tracts by median policyCost, keeping tracts with at
    least *min_policies* in-force policies. If *year* is given, only policies
    IN FORCE in that year are counted (effective on/before Dec 31, terminating
    on/after Jan 1) -- the same in-force definition used elsewhere in the
    pipeline."""
    where = ""
    if year is not None:
        where = (f"WHERE policyEffectiveDate  <= '{year}-12-31' "
                 f"AND policyTerminationDate >= '{year}-01-01'")
    con = duckdb.connect()
    df = con.execute(f"""
        SELECT censusTract,
               any_value(propertyState) AS state,
               any_value(countyCode)    AS county_fips,
               COUNT(*)                 AS n_policies,
               median(policyCost)       AS median_premium,
               min(policyCost)          AS min_premium,
               max(policyCost)          AS max_premium
        FROM read_parquet('{NFIP_PATH}')
        {where}
        GROUP BY censusTract
        HAVING COUNT(*) >= {min_policies}
        ORDER BY median_premium DESC, n_policies DESC
        LIMIT {top_n}
    """).df()
    con.close()
    return df


def _print_table(df: pd.DataFrame) -> None:
    show = df.copy()
    for col in ("median_premium", "min_premium", "max_premium"):
        show[col] = show[col].map(lambda v: f"${v:,.0f}")
    print(show.to_string(index=False))


def report_top_tracts(scope_label: str, year: "int | None" = None) -> None:
    """Print the three standard tables (raw / >=10 / >=30 policies) for one scope."""
    print(f"\n{'=' * 70}\nTop {TOP_N} census tracts by median premium — RAW (no policy floor) "
          f"[{scope_label}]\n{'=' * 70}")
    print("NOTE: most rows carry only 1-4 policies, so the 'median' is one/two contracts.")
    _print_table(top_tracts_by_median_premium(min_policies=1, year=year))
    for floor in (10, 30):
        print(f"\n{'=' * 70}\nTop {TOP_N} census tracts by median premium — >= {floor} policies "
              f"(robust) [{scope_label}]\n{'=' * 70}")
        _print_table(top_tracts_by_median_premium(min_policies=floor, year=year))


# 1a. all policy rows in the analysis file (both analysis years pooled)
report_top_tracts("all years pooled")

# 1b. only policies in force in the later analysis year (2024)
_LATER_YEAR = max(YEARS)
report_top_tracts(f"in force in {_LATER_YEAR}", year=_LATER_YEAR)


# %%
# =============================================================
# BLOCK 2: median household income + FIAR for the top-premium tracts
# =============================================================
# Income and FIAR are taken from the pipeline's fiar_tract_{year}.parquet (07_fiar.py),
# NOT from a raw B19013 join. That matters: a naive B19013 join misses ~2010-vintage
# tracts -- NFIP geocodes some policies to 2010 tract boundaries that no longer exist in
# the 2020 ACS (e.g. 12103028003 = 2010 Tract 280.03, split into 280.05/280.06). 07_fiar.py
# detects the vintage mismatch, rescues those tracts via the Census 2020<->2010 crosswalk,
# and imputes their income from the B19001 bracket distribution -- so fiar_tract has a real
# median_hh_income + FIAR_median where the raw 2020 B19013 has nothing. `in_2020_acs` flags
# which tracts came straight from B19013 vs. were crosswalk-rescued (imputed income).
# FIAR_median == median_premium / median_hh_income (verified), so it IS the affordability
# ratio for the tract -- no separate prem/income column needed.

MIN_POLICIES_BLOCK2 = 10


def attach_income_fiar(tracts: pd.DataFrame, year: int) -> pd.DataFrame:
    """Left-join the pipeline's tract income + FIAR_median (fiar_tract_{year}.parquet)
    and a raw-B19013 presence flag / tract name onto *tracts* (keyed by
    censusTract == fips11, both zero-padded to 11)."""
    fiar = pd.read_parquet(
        os.path.join(PROC_DIR, f"fiar_tract_{year}.parquet"),
        columns=["fips11", "median_hh_income", "FIAR_median"],
    )
    fiar["fips11"] = fiar["fips11"].astype(str).str.zfill(11)
    b19 = pd.read_parquet(
        os.path.join(RAW_DIR, f"acs_B19013_{year}.parquet"), columns=["fips11", "name"],
    )
    b19["fips11"] = b19["fips11"].astype(str).str.zfill(11)
    b19["in_2020_acs"] = True

    out = tracts.copy()
    out["censusTract"] = out["censusTract"].astype(str).str.zfill(11)
    out = out.merge(fiar, left_on="censusTract", right_on="fips11", how="left").drop(columns="fips11")
    out = out.merge(b19, left_on="censusTract", right_on="fips11", how="left").drop(columns="fips11")
    out["in_2020_acs"] = out["in_2020_acs"].fillna(False)
    return out


_top10_2024 = top_tracts_by_median_premium(min_policies=MIN_POLICIES_BLOCK2, year=_LATER_YEAR)
_with_income = attach_income_fiar(_top10_2024, year=_LATER_YEAR)

print(f"\n{'=' * 70}\nTop {TOP_N} tracts by median premium (in force {_LATER_YEAR}, "
      f">= {MIN_POLICIES_BLOCK2} policies) + median HH income & FIAR (fiar_tract_{_LATER_YEAR})\n{'=' * 70}")
_show = _with_income.copy()
_show["median_premium"] = _show["median_premium"].map(lambda v: f"${v:,.0f}")
_show["median_hh_income"] = _show["median_hh_income"].map(
    lambda v: "n/a" if pd.isna(v) else f"${v:,.0f}")
_show["FIAR_median"] = _show["FIAR_median"].map(lambda v: "n/a" if pd.isna(v) else f"{v * 100:.2f}%")
_show["income_source"] = _with_income["in_2020_acs"].map(
    lambda b: "2020 ACS" if b else "vintage-rescued (imputed)")
_show["name"] = _show["name"].fillna("2010-vintage tract (not in 2020 ACS)")
print(_show[["censusTract", "state", "county_fips", "n_policies", "median_premium",
             "median_hh_income", "FIAR_median", "income_source", "name"]].to_string(index=False))


# %%
# =============================================================
# BLOCK 3: the 10 tracts with the HIGHEST FIAR (affordability burden)
# =============================================================
# Mirror image of Block 2: instead of "highest premium, then look up burden", this
# sorts directly on the affordability ratio itself. Read straight from the pipeline's
# fiar_tract_{year}.parquet (07_fiar.py) -- FIAR_median == median_premium / median_hh_income,
# so a tract lands here either because the premium is very high, the median income is very
# low, or both. A policy-count floor matters as much as in Block 1/2: the raw top is
# dominated by 1-4 policy tracts whose "premium" (hence FIAR) is one or two contracts,
# so cite the >= floor list. FIAR_median is the headline CBO definition; FIAR_mean (Choi)
# is shown alongside for reference. The B19013 name / in_2020_acs flag is joined exactly
# as in Block 2 so vintage-rescued (imputed-income) tracts are visible.

MIN_POLICIES_BLOCK3 = 10
FIAR_DEF = "FIAR_median"  # headline (CBO); switch to "FIAR_mean" for the Choi definition


def top_tracts_by_fiar(year: int, min_policies: int = 1, top_n: int = TOP_N,
                       fiar_col: str = FIAR_DEF) -> pd.DataFrame:
    """Top *top_n* tracts by *fiar_col*, keeping tracts with >= *min_policies*
    policies, read from fiar_tract_{year}.parquet (07_fiar.py)."""
    fiar = pd.read_parquet(
        os.path.join(PROC_DIR, f"fiar_tract_{year}.parquet"),
        columns=["fips11", "propertyState", "n_policies", "median_premium",
                 "median_hh_income", "FIAR_median", "FIAR_mean"],
    )
    fiar = fiar[fiar["n_policies"] >= min_policies].copy()
    fiar = fiar.sort_values([fiar_col, "n_policies"], ascending=[False, False]).head(top_n)
    fiar = fiar.rename(columns={"fips11": "censusTract", "propertyState": "state"})
    fiar["censusTract"] = fiar["censusTract"].astype(str).str.zfill(11)
    return fiar.reset_index(drop=True)


def _print_fiar_table(df: pd.DataFrame) -> None:
    show = df.copy()
    show["median_premium"] = show["median_premium"].map(
        lambda v: "n/a" if pd.isna(v) else f"${v:,.0f}")
    show["median_hh_income"] = show["median_hh_income"].map(
        lambda v: "n/a" if pd.isna(v) else f"${v:,.0f}")
    for col in ("FIAR_median", "FIAR_mean"):
        show[col] = show[col].map(lambda v: "n/a" if pd.isna(v) else f"{v * 100:.2f}%")
    show["income_source"] = show["in_2020_acs"].map(
        lambda b: "2020 ACS" if b else "vintage-rescued (imputed)")
    show["name"] = show["name"].fillna("2010-vintage tract (not in 2020 ACS)")
    print(show[["censusTract", "state", "n_policies", "median_premium", "median_hh_income",
                "FIAR_median", "FIAR_mean", "income_source", "name"]].to_string(index=False))


for _floor in (1, MIN_POLICIES_BLOCK3):
    _note = "RAW (no policy floor)" if _floor == 1 else f">= {_floor} policies (robust)"
    _top = top_tracts_by_fiar(_LATER_YEAR, min_policies=_floor)
    # reuse Block 2's name / in_2020_acs join (needs the fiar_tract cols already present,
    # so pass a censusTract-only frame and keep only the name-side columns)
    _named = attach_income_fiar(_top[["censusTract"]], year=_LATER_YEAR)
    _top = _top.merge(_named[["censusTract", "name", "in_2020_acs"]], on="censusTract", how="left")
    print(f"\n{'=' * 70}\nTop {TOP_N} tracts by {FIAR_DEF} (in force {_LATER_YEAR}) — {_note}"
          f"\n{'=' * 70}")
    if _floor == 1:
        print("NOTE: most rows carry only 1-4 policies, so the premium (hence FIAR) is one/two contracts.")
    _print_fiar_table(_top)


print("\nScript finished.")
