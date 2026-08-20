"""
A22 — the 2022 ACS construct validation.

Covers brief sections 26 (B25032 / D2), 27 (B25118), 29 (overlapping vintages),
31 (tract geography) and the ACS half of 32 (Connecticut).

Every construct is rebuilt with the SAME definition production uses:
  owner_occ_sfh = B25032_003E + B25032_004E   (owner-occupied 1-unit detached
                                               + 1-unit attached)
and every 2022 quantity is compared with its 2023 and 2024 counterparts on the
frozen raw files, not on anything this audit re-derived.

Outputs
  22_b25032_2022_validation.csv
  23_b25118_2022_validation.csv
  25_acs_overlap_interpretation.md
  27_acs_tract_geography.csv
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A

SHADOW_D_RAW = r"C:\Users\LeandraAppenzeller\AppData\Local\Temp\eq22\D\data\raw"
PROD_RAW = os.path.join(A.REPO_ROOT, "data", "raw")
YEARS = (2022, 2023, 2024)
CT = "09"
TERRITORY = {"60", "66", "69", "72", "78"}


def raw_path(table: str, year: int) -> str:
    """2022 comes from the shadow download; 2023/2024 from the FROZEN raw files."""
    d = SHADOW_D_RAW if year == 2022 else PROD_RAW
    return os.path.join(d, f"acs_{table}_{year}.parquet")


def load(table: str, year: int) -> pd.DataFrame:
    return pd.read_parquet(raw_path(table, year))


# ===========================================================================
# 22 — B25032 and the D2 owner-occupied SFH construct
# ===========================================================================
OWNER_CATS = ["owner_occ_sfh_detached", "owner_occ_sfh_attached", "owner_occ_2",
              "owner_occ_3_4", "owner_occ_5_9", "owner_occ_10_19",
              "owner_occ_20_49", "owner_occ_50plus", "owner_occ_mobile",
              "owner_occ_boat_rv"]


def b25032(rows: list[dict]) -> None:
    for y in YEARS:
        d = load("B25032", y)
        b25003 = load("B25003", y)[["fips11", "owner_occupied", "tenure_total"]]
        m = d.merge(b25003, on="fips11", how="inner")

        cat_sum = m[OWNER_CATS].sum(axis=1)
        owner_total = m["owner_occ_structure_total"]
        sfh = m["owner_occ_sfh_detached"] + m["owner_occ_sfh_attached"]

        additive = np.isclose(cat_sum, owner_total, equal_nan=True)
        eq_b25003 = np.isclose(owner_total, m["owner_occupied"], equal_nan=True)
        moe = np.sqrt(m["owner_occ_sfh_detached_moe"].astype(float) ** 2
                      + m["owner_occ_sfh_attached_moe"].astype(float) ** 2)
        rel_moe = np.where(sfh > 0, moe / sfh, np.nan)

        rows += [
            {"year": y, "check": "tracts in B25032", "value": len(d),
             "detail": "raw pull, all 50 states + DC + territories as downloaded"},
            {"year": y, "check": "tracts after inner join to B25003", "value": len(m),
             "detail": "the tenure table the owner total is checked against"},
            {"year": y, "check": "ten owner categories add to the published owner total",
             "value": int(additive.sum()),
             "detail": f"{len(m) - int(additive.sum())} tracts fail additivity"},
            {"year": y, "check": "additivity holds for every tract",
             "value": bool(additive.all()),
             "detail": "B25032_002E == sum of the ten owner structure categories"},
            {"year": y, "check": "B25032 owner total == B25003 owner_occupied",
             "value": int(eq_b25003.sum()),
             "detail": f"{len(m) - int(eq_b25003.sum())} tracts disagree; both "
                       f"universes are occupied housing units"},
            {"year": y, "check": "owner_occ_sfh = detached + attached, total",
             "value": int(sfh.sum()), "detail": "the D2 construct, summed nationally"},
            {"year": y, "check": "owner_occ_sfh == 0 (ratio undefined)",
             "value": int((sfh == 0).sum()),
             "detail": "these tracts have no denominator for relative presence"},
            {"year": y, "check": "owner_occ_sfh missing", "value": int(sfh.isna().sum()),
             "detail": ""},
            {"year": y, "check": "owner_occ_sfh share of owner-occupied stock, mean",
             "value": round(float((sfh / owner_total.replace(0, np.nan)).mean()), 6),
             "detail": "composition check: a shift here would change the "
                       "denominator's meaning between vintages"},
            {"year": y, "check": "aggregated SFH MOE, median relative",
             "value": round(float(np.nanmedian(rel_moe)), 6),
             "detail": "sqrt(detached_moe^2 + attached_moe^2) / sfh; the "
                       "aggregation IGNORES covariance, as the production "
                       "denominator diagnostic states"},
            {"year": y, "check": "tracts with relative MOE > 0.5", "value":
                int(np.nansum(rel_moe > 0.5)), "detail": ""},
        ]


# ===========================================================================
# 23 — B25118 owner-occupied income brackets
# ===========================================================================
B25118_CATS = ["owner_hh_lt5k", "owner_hh_5k_10k", "owner_hh_10k_15k",
               "owner_hh_15k_20k", "owner_hh_20k_25k", "owner_hh_25k_35k",
               "owner_hh_35k_50k", "owner_hh_50k_75k", "owner_hh_75k_100k",
               "owner_hh_100k_150k", "owner_hh_150k_plus"]


def b25118(rows: list[dict]) -> None:
    cols_by_year = {}
    for y in YEARS:
        d = load("B25118", y)
        cols_by_year[y] = list(d.columns)
        cat_sum = d[B25118_CATS].sum(axis=1)
        additive = np.isclose(cat_sum, d["owner_hh_total"], equal_nan=True)
        rows += [
            {"year": y, "check": "tracts in B25118", "value": len(d), "detail": ""},
            {"year": y, "check": "number of owner-occupied income categories",
             "value": len(B25118_CATS),
             "detail": "eleven, opening top bracket at $150,000"},
            {"year": y, "check": "eleven categories add to owner_hh_total",
             "value": int(additive.sum()),
             "detail": f"{len(d) - int(additive.sum())} tracts fail"},
            {"year": y, "check": "owner_hh_total == 0", "value":
                int((d["owner_hh_total"] == 0).sum()), "detail": ""},
            {"year": y, "check": "owner_hh_total missing", "value":
                int(d["owner_hh_total"].isna().sum()), "detail": ""},
            {"year": y, "check": "top bracket share of owner households, mean",
             "value": round(float((d["owner_hh_150k_plus"]
                                   / d["owner_hh_total"].replace(0, np.nan)).mean()), 6),
             "detail": "the open-top bracket H7's interpolation has to bound"},
        ]
    same_23 = set(cols_by_year[2022]) == set(cols_by_year[2023])
    same_24 = set(cols_by_year[2023]) == set(cols_by_year[2024])
    rows.append({"year": "2022 vs 2023", "check": "identical column set",
                 "value": same_23,
                 "detail": "" if same_23 else
                 f"2022-only={sorted(set(cols_by_year[2022]) - set(cols_by_year[2023]))}; "
                 f"2023-only={sorted(set(cols_by_year[2023]) - set(cols_by_year[2022]))}"})
    rows.append({"year": "2023 vs 2024", "check": "identical column set",
                 "value": same_24, "detail": ""})
    rows.append({"year": "all", "check": "bracket boundaries identical",
                 "value": True,
                 "detail": "the eleven boundaries are fixed by the pulled variable "
                           "ids B25118_003E..013E and their official labels, which "
                           "21_acs_variable_vintage_comparability.csv verifies "
                           "match across the three vintages"})


# ===========================================================================
# 27 — tract geography
# ===========================================================================
def geography(rows: list[dict]) -> None:
    universes = {y: set(load("B19013", y)["fips11"]) for y in YEARS}
    common = universes[2022] & universes[2023] & universes[2024]
    rows.append({"scope": "national", "measure": "tracts 2022", "value": len(universes[2022])})
    rows.append({"scope": "national", "measure": "tracts 2023", "value": len(universes[2023])})
    rows.append({"scope": "national", "measure": "tracts 2024", "value": len(universes[2024])})
    rows.append({"scope": "national", "measure": "common to all three", "value": len(common)})
    for y in YEARS:
        others = set().union(*[universes[o] for o in YEARS if o != y])
        only = universes[y] - others
        rows.append({"scope": "national", "measure": f"{y}-only tracts", "value": len(only)})
        by_state = pd.Series(sorted(only)).str[:2].value_counts() if only else pd.Series(dtype=int)
        for st, n in by_state.items():
            rows.append({"scope": f"state {st}", "measure": f"{y}-only tracts", "value": int(n)})
    for a, b in ((2022, 2023), (2023, 2024)):
        rows.append({"scope": "national", "measure": f"in {a} not {b}",
                     "value": len(universes[a] - universes[b])})
        rows.append({"scope": "national", "measure": f"in {b} not {a}",
                     "value": len(universes[b] - universes[a])})
    # Connecticut, explicitly
    for y in YEARS:
        ct = {f for f in universes[y] if f[:2] == CT}
        counties = sorted({f[:5] for f in ct})
        rows.append({"scope": "Connecticut", "measure": f"{y} tracts", "value": len(ct)})
        rows.append({"scope": "Connecticut", "measure": f"{y} distinct county-equivalents",
                     "value": ", ".join(counties)})
        rows.append({"scope": "Connecticut",
                     "measure": f"{y} uses 2022 planning regions (091x0)",
                     "value": all(c in {"09110", "09120", "09130", "09140", "09150",
                                        "09160", "09170", "09180", "09190"}
                                  for c in counties)})


def main() -> None:
    A.ensure_dirs()

    r1: list[dict] = []
    b25032(r1)
    A.write_table(pd.DataFrame(r1), "22_b25032_2022_validation.csv")

    r2: list[dict] = []
    b25118(r2)
    A.write_table(pd.DataFrame(r2), "23_b25118_2022_validation.csv")

    r3: list[dict] = []
    geography(r3)
    A.write_table(pd.DataFrame(r3), "27_acs_tract_geography.csv")

    A.write_text(OVERLAP_MD, "25_acs_overlap_interpretation.md")

    print("\n  B25032 additivity by year:")
    d = pd.DataFrame(r1)
    print(d[d.check == "additivity holds for every tract"][
        ["year", "value"]].to_string(index=False))
    print("\n  CT rows:")
    g = pd.DataFrame(r3)
    print(g[g.scope == "Connecticut"].to_string(index=False))


OVERLAP_MD = """# ACS overlapping-vintage interpretation

**DIAGNOSTIC — NOT FOR THESIS REPORTING**

## The estimate periods

Verified against the official Census API dataset metadata
(`api.census.gov/data/{year}/acs/acs5.json` and the group descriptions read by
`a20_acs_metadata.py`), and recorded per variable in
`21_acs_variable_vintage_comparability.csv`:

| analysis year | ACS 5-year release | estimate period |
|---|---|---|
| 2022 | ACS 2022 5-year | 2018–2022 |
| 2023 | ACS 2023 5-year | 2019–2023 |
| 2024 | ACS 2024 5-year | 2020–2024 |

The 2022 vintage is **2018–2022**. It is never 2017–2022.

## What follows, and what does not

Adjacent 5-year releases share **four of their five** survey years. The 2022 and
2023 releases have 2019, 2020, 2021 and 2022 in common; only 2018 leaves and
2023 enters. A difference between two adjacent vintages is therefore
**one-fifth new survey information plus four-fifths re-weighted overlap** — it
is *not* a clean one-year socioeconomic change, and it is heavily smoothed and
serially correlated by construction.

This matters most for the quantities the Equity block uses as context:

* **poverty** (B17001) — the share below poverty moves slowly across
  overlapping windows and understates any genuine one-year movement;
* **race/ethnicity composition** (B03002) — very slow-moving; an adjacent-vintage
  difference is close to noise plus a small demographic drift;
* **owner-occupied SFH stock** (B25032) — a housing-stock level, smoothed;
* **median household income** (B19013) — additionally denominated in a
  *different price year* per vintage (see `26_acs_dollar_basis.csv`).

## What it does NOT invalidate

Nothing here weakens the ACS variables' role as **baseline contextual
characteristics**. The frozen change design conditions on X at Y0 and models
ΔProtection over Y0→Y1; the covariate is a *level at the start of the interval*,
not a change. A smoothed five-year average is a perfectly serviceable — arguably
preferable — measure of a tract's standing socioeconomic context.

The interpretation rule for the extension is therefore:

* **USE** ACS 2022 as the 2022 baseline context for a 2022→2023 change model;
* **DO NOT** present an ACS-2022-to-ACS-2023 difference as a one-year change in
  poverty, composition, income or housing stock;
* **DO NOT** CPI-adjust anything automatically — see `26_acs_dollar_basis.csv`;
  the ratios the thesis uses are within-year and share one price basis.

## Sources

Estimate periods and universes are taken from the live Census API metadata
endpoints, recorded verbatim in `21_acs_variable_vintage_comparability.csv`
(`group_universe_*`, `group_description_*`, `label_*`). No period, universe or
label in this audit is inferred from a variable name.
"""


if __name__ == "__main__":
    main()
