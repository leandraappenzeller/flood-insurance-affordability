"""
SUMMARY: DIAGNOSTIC retrieval of ACS 2024 5-year B25118 (Tenure by Household
         Income) at census-tract level, owner-occupied categories only.
Was: One API call per state to api.census.gov/data/2024/acs/acs5, cached to
     output/diagnostics/h7_measurement/ together with the official metadata
     (variable ids, table title, universe, inflation basis, retrieval date).
Warum: The H7 measurement audit needs an owner-occupied income distribution as
     a PARALLEL UNIVERSE beside production's B19001 (all households). B25118 is
     closer to the NFIP owner-occupied policy population than B19001 is - but it
     is NOT that population, and nothing here may be called policyholder income.
Ausnahme: DIAGNOSTIC ONLY. Touches no canonical ACS loader, no data/raw, no
     data/processed file and no canonical output. Writes only under
     output/diagnostics/h7_measurement/.
Buchhaltung: Agent run for the H7 measurement audit; provisional, re-run by the
     author before anything is cited.

Variable numbers are NOT guessed: they are read back from the official
/groups/B25118.json metadata at run time and asserted against the labels.
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import sys

import pandas as pd
import requests

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE_DIR, "src"))
sys.path.insert(0, BASE_DIR)

import config  # noqa: E402  - Census API key, gitignored

OUT_DIR = os.path.join(BASE_DIR, "output", "diagnostics", "h7_measurement")
ACS_VINTAGE = 2024                       # ACS 2020-2024 5-year, per src/04 ACS_VINTAGE
API_ROOT = f"https://api.census.gov/data/{ACS_VINTAGE}/acs/acs5"
GROUP_URL = f"{API_ROOT}/groups/B25118.json"

# Owner-occupied income categories, in published order. Edges in USD; the top
# category is open ($150,000 or more) and gets NO invented upper edge here - the
# audit script decides how to treat it and says so.
B25118_OWNER_BRACKETS: tuple[tuple[str, str, float, float | None], ...] = (
    ("B25118_003E", "own_lt5k",       0.0,       5_000.0),
    ("B25118_004E", "own_5k_10k",     5_000.0,  10_000.0),
    ("B25118_005E", "own_10k_15k",   10_000.0,  15_000.0),
    ("B25118_006E", "own_15k_20k",   15_000.0,  20_000.0),
    ("B25118_007E", "own_20k_25k",   20_000.0,  25_000.0),
    ("B25118_008E", "own_25k_35k",   25_000.0,  35_000.0),
    ("B25118_009E", "own_35k_50k",   35_000.0,  50_000.0),
    ("B25118_010E", "own_50k_75k",   50_000.0,  75_000.0),
    ("B25118_011E", "own_75k_100k",  75_000.0, 100_000.0),
    ("B25118_012E", "own_100k_150k", 100_000.0, 150_000.0),
    ("B25118_013E", "own_150k_plus", 150_000.0, None),
)
TOTAL_VAR = "B25118_001E"                # all occupied housing units
OWNER_TOTAL_VAR = "B25118_002E"          # owner-occupied subtotal

# The 51 state FIPS present in the production FIAR panel (50 states + DC).
STATE_FIPS = ("01", "02", "04", "05", "06", "08", "09", "10", "11", "12", "13",
              "15", "16", "17", "18", "19", "20", "21", "22", "23", "24", "25",
              "26", "27", "28", "29", "30", "31", "32", "33", "34", "35", "36",
              "37", "38", "39", "40", "41", "42", "44", "45", "46", "47", "48",
              "49", "50", "51", "53", "54", "55", "56")


def fetch_metadata() -> dict:
    """Official variable metadata, so the variable ids are verified not assumed."""
    meta = requests.get(GROUP_URL, timeout=60).json()["variables"]
    checks = []
    for var, name, lo, hi in B25118_OWNER_BRACKETS:
        label = meta[var]["label"]
        ok = label.startswith("Estimate!!Total:!!Owner occupied:!!")
        checks.append({"variable": var, "audit_name": name, "label": label,
                       "edge_lo": lo, "edge_hi": hi,
                       "label_is_owner_occupied_category": ok})
        if not ok:
            raise AssertionError(
                f"{var} is labelled {label!r}, which is not an owner-occupied "
                f"income category of B25118. Variable ids must not be guessed.")
    return {
        "table": "B25118",
        "title": meta[OWNER_TOTAL_VAR]["concept"],
        "universe": meta[OWNER_TOTAL_VAR].get("universe"),
        "dataset": f"acs/acs5 {ACS_VINTAGE} (ACS {ACS_VINTAGE - 4}-{ACS_VINTAGE} 5-year)",
        "inflation_basis": f"{ACS_VINTAGE} inflation-adjusted dollars "
                           f"(from the table title)",
        "geography": "census tract (state x county x tract wildcard)",
        "total_variable": TOTAL_VAR,
        "owner_total_variable": OWNER_TOTAL_VAR,
        "owner_bracket_variables": [c["variable"] for c in checks],
        "retrieved_utc": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "api_root": API_ROOT,
        "variable_checks": checks,
        "note": ("Owner-occupied households are NOT NFIP policyholders. B25118 "
                 "is closer to the thesis's owner-occupied policy population "
                 "than B19001 (all households) but is not identical to it, and "
                 "nothing derived from it may be called policyholder income."),
    }


def fetch_state(state: str, variables: list[str]) -> pd.DataFrame:
    params = {"get": ",".join(["NAME"] + variables),
              "for": "tract:*", "in": f"state:{state} county:*",
              "key": config.CENSUS_API_KEY}
    r = requests.get(API_ROOT, params=params, timeout=120)
    r.raise_for_status()
    payload = r.json()
    df = pd.DataFrame(payload[1:], columns=payload[0])
    df["fips11"] = df["state"] + df["county"] + df["tract"]
    return df


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    meta = fetch_metadata()
    variables = [TOTAL_VAR, OWNER_TOTAL_VAR] + [v for v, _, _, _ in B25118_OWNER_BRACKETS]

    frames = []
    for i, st in enumerate(STATE_FIPS, 1):
        frames.append(fetch_state(st, variables))
        print(f"  [{i:2d}/{len(STATE_FIPS)}] state {st}: "
              f"{len(frames[-1]):,} tracts", flush=True)
    raw = pd.concat(frames, ignore_index=True)

    out = pd.DataFrame({"fips11": raw["fips11"], "name": raw["NAME"]})
    out["acs_total_occupied"] = pd.to_numeric(raw[TOTAL_VAR], errors="coerce")
    out["owner_total"] = pd.to_numeric(raw[OWNER_TOTAL_VAR], errors="coerce")
    for var, name, _lo, _hi in B25118_OWNER_BRACKETS:
        out[name] = pd.to_numeric(raw[var], errors="coerce")
    out["acs_vintage"] = ACS_VINTAGE

    path = os.path.join(OUT_DIR, "input_b25118_2024.parquet")
    out.to_parquet(path, index=False)
    with open(os.path.join(OUT_DIR, "input_b25118_2024_metadata.json"),
              "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)

    print()
    print(f"  tracts retrieved : {len(out):,}")
    print(f"  duplicate fips11 : {int(out['fips11'].duplicated().sum())}")
    print(f"  cached to        : {os.path.relpath(path, BASE_DIR)}")
    print(f"  title            : {meta['title']}")
    print(f"  universe         : {meta['universe']}")


if __name__ == "__main__":
    main()
