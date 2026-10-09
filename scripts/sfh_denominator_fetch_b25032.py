"""sfh_denominator_fetch_b25032.py - the B25032 audit fetch

PURPOSE   Pulls ACS 5-year B25032 (tenure by units in structure) per tract for
          2023 and 2024, estimates and MOEs, for the owner-occupied
          single-family denominator audit. Diagnostic only.
INPUTS    api.census.gov (B25032 and its official group metadata); config
OUTPUTS   output/tables/pipeline/nfip_sfh_denominator_audit/input/
          (b25032_retrieval.json and 03_b25032_official_metadata.csv are
          tracked)
RUN       python scripts/sfh_denominator_fetch_b25032.py - the one-off audit
          fetch, kept as its record (A-7); no stage reads its output
REGISTER  -

SUMMARY: DIAGNOSTIC retrieval of ACS 5-year B25032 (Tenure by Units in
         Structure) at census-tract level for 2023 and 2024, estimates AND
         margins of error.
Was: One API call per state per vintage against api.census.gov, cached beside
     the denominator audit together with the official group metadata.
Warum: The redesigned Equity analysis needs an owner-occupied SINGLE-FAMILY
     housing-stock denominator. B25003 (all owner-occupied units) is too broad;
     B25032 is the candidate that adds structure type. It is NOT in the
     project's ACS pipeline (verified in 04_acs_data_load.py), so it is pulled
     here as a diagnostic parallel universe only.
Ausnahme: DIAGNOSTIC ONLY. No production ACS loader, no data/processed file and
     no canonical output is touched. Writes only under
     output/tables/pipeline/nfip_sfh_denominator_audit/input/.
Buchhaltung: Agent run; provisional. Re-run by the author before citing.

Variable ids are NOT assumed: every category is located by matching the OFFICIAL
label text from /groups/B25032.json, and the run fails if a label does not match.
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import sys

import pandas as pd
import requests

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

import config  # noqa: E402

OUT_DIR = os.path.join(BASE_DIR, "output", "tables", "pipeline",
                       "nfip_sfh_denominator_audit", "input")
YEARS = (2023, 2024)

# The owner-occupied categories, keyed by the EXACT official label suffix.
OWNER_LABELS = {
    "1, detached": "own_1_detached",
    "1, attached": "own_1_attached",
    "2": "own_2",
    "3 or 4": "own_3_4",
    "5 to 9": "own_5_9",
    "10 to 19": "own_10_19",
    "20 to 49": "own_20_49",
    "50 or more": "own_50plus",
    "Mobile home": "own_mobile_home",
    "Boat, RV, van, etc.": "own_boat_rv_van",
}
OWNER_PREFIX = "Estimate!!Total:!!Owner-occupied housing units:"

STATE_FIPS = ("01", "02", "04", "05", "06", "08", "09", "10", "11", "12", "13",
              "15", "16", "17", "18", "19", "20", "21", "22", "23", "24", "25",
              "26", "27", "28", "29", "30", "31", "32", "33", "34", "35", "36",
              "37", "38", "39", "40", "41", "42", "44", "45", "46", "47", "48",
              "49", "50", "51", "53", "54", "55", "56")


def resolve_variables(year: int) -> tuple[dict[str, str], str, str, list[dict]]:
    """Locate every needed variable BY LABEL in the official group metadata."""
    url = f"https://api.census.gov/data/{year}/acs/acs5/groups/B25032.json"
    meta = requests.get(url, timeout=60).json()["variables"]
    by_label = {v["label"]: k for k, v in meta.items() if k.endswith("E")}

    owner_total = by_label.get(OWNER_PREFIX)
    table_total = by_label.get("Estimate!!Total:")
    if owner_total is None or table_total is None:
        raise AssertionError(
            f"{year}: could not locate B25032 totals by official label; "
            f"labels present: {sorted(by_label)[:5]} ...")

    resolved, rows = {}, []
    for suffix, name in OWNER_LABELS.items():
        label = f"{OWNER_PREFIX}!!{suffix}"
        var = by_label.get(label)
        if var is None:
            raise AssertionError(
                f"{year}: no B25032 variable carries the official label "
                f"{label!r}. Category names must not be guessed.")
        resolved[name] = var
        rows.append({"year": year, "variable_id": var, "audit_name": name,
                     "label": meta[var]["label"],
                     "concept": meta[var].get("concept"),
                     "predicate_type": meta[var].get("predicateType"),
                     "group": meta[var].get("group"),
                     "universe": meta[var].get("universe")})
    for var, name in ((table_total, "occupied_total"), (owner_total, "owner_total")):
        rows.append({"year": year, "variable_id": var, "audit_name": name,
                     "label": meta[var]["label"],
                     "concept": meta[var].get("concept"),
                     "predicate_type": meta[var].get("predicateType"),
                     "group": meta[var].get("group"),
                     "universe": meta[var].get("universe")})
    return resolved, owner_total, table_total, rows


def fetch_year(year: int) -> tuple[pd.DataFrame, list[dict]]:
    """B25032 per tract for one year, estimates and MOEs; (frame, metadata)."""
    resolved, owner_total, table_total, rows = resolve_variables(year)
    est = [table_total, owner_total] + list(resolved.values())
    moe = [v[:-1] + "M" for v in est]          # the MOE twin of each estimate
    names = ["occupied_total", "owner_total"] + list(resolved.keys())

    frames = []
    for i, st in enumerate(STATE_FIPS, 1):
        params = {"get": ",".join(["NAME"] + est + moe),
                  "for": "tract:*", "in": f"state:{st} county:*",
                  "key": config.CENSUS_API_KEY}
        r = requests.get(f"https://api.census.gov/data/{year}/acs/acs5",
                         params=params, timeout=180)
        r.raise_for_status()
        payload = r.json()
        df = pd.DataFrame(payload[1:], columns=payload[0])
        df["fips11"] = df["state"] + df["county"] + df["tract"]
        frames.append(df)
        if i % 10 == 0 or i == len(STATE_FIPS):
            print(f"  {year}: {i:2d}/{len(STATE_FIPS)} states", flush=True)

    raw = pd.concat(frames, ignore_index=True)
    out = pd.DataFrame({"fips11": raw["fips11"], "name": raw["NAME"]})
    for name, e, m in zip(names, est, moe, strict=True):
        out[name] = pd.to_numeric(raw[e], errors="coerce")
        out[f"{name}_moe"] = pd.to_numeric(raw[m], errors="coerce")
    out["acs_vintage"] = year
    return out, rows


def main() -> None:
    """Fetch both years; write the parquets, the metadata CSV and the retrieval record."""
    os.makedirs(OUT_DIR, exist_ok=True)
    meta_rows = []
    for year in YEARS:
        df, rows = fetch_year(year)
        meta_rows += rows
        path = os.path.join(OUT_DIR, f"input_b25032_{year}.parquet")
        df.to_parquet(path, index=False)
        print(f"  {year}: {len(df):,} tracts -> {os.path.relpath(path, BASE_DIR)}")
    pd.DataFrame(meta_rows).to_csv(
        os.path.join(OUT_DIR, "..", "03_b25032_official_metadata.csv"), index=False,
        lineterminator="\n")
    with open(os.path.join(OUT_DIR, "b25032_retrieval.json"), "w",
              encoding="utf-8", newline="\n") as fh:
        json.dump({"table": "B25032", "years": list(YEARS),
                   "dataset": "acs/acs5 (5-year detailed tables)",
                   "geography": "census tract (state x county x tract wildcard)",
                   "estimates_and_moe": True,
                   "retrieved_utc": _dt.datetime.now(_dt.UTC)
                   .isoformat(timespec="seconds")}, fh, indent=2)
    print("  metadata written to 03_b25032_official_metadata.csv")


if __name__ == "__main__":
    main()
